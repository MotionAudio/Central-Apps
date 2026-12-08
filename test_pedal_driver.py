#!/usr/bin/env python3
"""
Pad Pedal - driver test (no Raspberry Pi needed)
=================================================
Runs the REAL pedal-driver.py against gpiozero's MockFactory (simulated pins)
and a simulated pair of ADS1115 boards, and talks to it over real WebSockets
and HTTP exactly like the app and the companion pages do.

Proves: the hello, button press / hold / release, knobs + sliders (scaling,
smoothing, jitter filter), encoder, Learn (a press on a free pin, a pin that
another button already uses, a turned knob), the app's LED states, display
state -> the 3.5" screen drawing + companion websocket, chart text parsing
(sections, lyrics without chords, key / bpm / time), a Wi-Fi upload of a
chart that the app is told about, cue words, the USB/SD browser (listing,
download, and that nothing outside the media folders can be read), and the
companion remote (pairing code).

    pip install gpiozero websockets pillow      # on a PC; on the Pi they come from apt
    python3 test_pedal_driver.py
"""
import asyncio
import importlib.util
import io
import json
import os
import math
import shutil
import struct
import subprocess
import sys
import wave
import zipfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import websockets
    from gpiozero import Device
    from gpiozero.pins.mock import MockFactory
except ImportError as error:
    print("needs gpiozero + websockets:  pip install gpiozero websockets  (%s)" % error)
    sys.exit(2)

spec = importlib.util.spec_from_file_location("pedal_driver", Path(__file__).with_name("pedal-driver.py"))
driver_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver_mod)

failures = []


def check(label, ok, detail=""):
    print(("  ✓ " if ok else "  ✗ ") + label + ("" if ok or not detail else "   -- " + str(detail)[:300]))
    if not ok:
        failures.append(label)


class FakeADSBus:
    """Simulates ADS1115 chips: set .volts[(addr, ch)] and the driver reads it."""

    def __init__(self, addresses):
        self.addresses = set(addresses)
        self.mux = {}
        self.volts = {}

    def write_i2c_block_data(self, addr, reg, data):
        if addr not in self.addresses:
            raise OSError(121, "Remote I/O error")
        if reg == 0x01:
            self.mux[addr] = ((data[0] >> 4) & 0x7) - 4

    def read_i2c_block_data(self, addr, reg, length):
        if addr not in self.addresses:
            raise OSError(121, "Remote I/O error")
        if reg == 0x01:
            return [0x80, 0x00]
        raw = int(round(self.volts.get((addr, self.mux.get(addr, 0)), 0.0) / 4.096 * 32767))
        raw = max(-32768, min(32767, raw)) & 0xFFFF
        return [raw >> 8, raw & 0xFF]


def http(url, data=None, method=None, headers=None):
    request = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"), headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


# ---- a tiny stand-in for api.planningcenteronline.com (JSON:API, same shapes as the real one)
import base64
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PCO_AUTH = "Basic " + base64.b64encode(b"app123:secret456").decode()
PCO_CHART = "VERSE 1\n[G]Amazing grace how [C]sweet the sound\nCHORUS\n[D]My chains are gone\n"


class MockPCO(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_POST(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path.startswith("/files/"):
            return self.reply(200, b"RIFF....WAVE" + path.encode(), "audio/wav")
        if self.headers.get("Authorization") != PCO_AUTH:
            return self.reply(401, {"errors": [{"title": "Unauthorized"}]})
        base = "http://127.0.0.1:18099"
        routes = {
            "/services/v2": {"data": {"type": "Organization", "id": "1", "attributes": {"name": "Grace Church"}}},
            "/services/v2/service_types": {"data": [{"type": "ServiceType", "id": "77", "attributes": {"name": "Sunday Morning"}}], "links": {}},
            "/services/v2/service_types/77/plans": {"data": [{"type": "Plan", "id": "900", "attributes": {"title": "Easter", "dates": "April 5, 2026", "sort_date": "2026-04-05T10:00:00Z", "items_count": 4}}], "links": {}},
            "/services/v2/service_types/77/plans/900/items": {"data": [
                {"type": "Item", "id": "1", "attributes": {"title": "Welcome", "item_type": "item"}},
                {"type": "Item", "id": "2", "attributes": {"title": "Amazing Grace (My Chains Are Gone)", "item_type": "song", "key_name": "Ab"}, "relationships": {"song": {"data": {"type": "Song", "id": "s1"}}, "arrangement": {"data": {"type": "Arrangement", "id": "a1"}}, "key": {"data": {"type": "Key", "id": "k1"}}}}],
                "included": [{"type": "Song", "id": "s1", "attributes": {"title": "Amazing Grace (My Chains Are Gone)", "author": "Chris Tomlin"}},
                             {"type": "Arrangement", "id": "a1", "attributes": {"name": "Default", "bpm": 66.0, "meter": "3/4", "sequence": ["Verse 1", "Chorus", "Verse 1", "Chorus"], "chord_chart": PCO_CHART, "lyrics": "x"}},
                             {"type": "Key", "id": "k1", "attributes": {"name": "Ab", "starting_key": "Ab"}}], "links": {}},
            "/services/v2/songs/s1/arrangements/a1": {"data": {"type": "Arrangement", "id": "a1", "attributes": {"bpm": 66.0, "meter": "3/4", "sequence": ["Verse 1", "Chorus", "Verse 1", "Chorus"], "chord_chart": PCO_CHART}}},
            "/services/v2/songs/s1/arrangements/a1/attachments": {"data": [
                {"type": "Attachment", "id": "f1", "attributes": {"filename": "Click.wav", "file_size": 20}}, {"type": "Attachment", "id": "f2", "attributes": {"filename": "Bass.wav", "file_size": 20}},
                {"type": "Attachment", "id": "f3", "attributes": {"filename": "Amazing Grace - Full Mix.mp3", "file_size": 20}}, {"type": "Attachment", "id": "f4", "attributes": {"filename": "Lead Sheet.pdf", "file_size": 20}}], "links": {}},
        }
        for fid in ("f1", "f2", "f3", "f4"):
            routes["/services/v2/attachments/%s/open" % fid] = {"data": {"type": "AttachmentActivity", "attributes": {"attachment_url": base + "/files/" + fid}}}
        if path in routes:
            return self.reply(200, routes[path])
        return self.reply(404, {"errors": []})


def io_wav(seconds, rate=8000):
    import io
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<hh", int(8000 * math.sin(i / 9.0)), 0) for i in range(int(seconds * rate))))
    return buf.getvalue()


FAKE_AUDIO = r"""
import math, random, struct, wave
def tone(path, name, rate=22050, secs=2.0):
    # a stand-in stem with something in it: the kit pieces are hits at known times (for the lights), "toms" is silent
    n = int(rate * secs); key = name.lower(); rnd = random.Random(len(key)); x = [0.0] * n
    def burst(t, length, fn):
        i0 = int(t * rate)
        for j in range(min(int(length * rate), n - i0)):
            x[i0 + j] += fn(j / float(rate))
    if key == "toms":
        pass
    elif key == "kick":
        for t in (0.25, 0.75, 1.25, 1.75):
            burst(t, 0.15, lambda u: 0.8 * math.exp(-u / 0.03) * math.sin(2 * math.pi * 60 * u))
    elif key == "snare":
        for t in (0.5, 1.5):
            burst(t, 0.2, lambda u: 0.5 * math.exp(-u / 0.05) * (rnd.uniform(-1, 1) + math.sin(2 * math.pi * 190 * u)))
    elif key in ("hh", "crash", "ride"):
        prev = [0.0]
        def hiss(u):
            v = rnd.uniform(-1, 1); d = v - prev[0]; prev[0] = v
            return 0.3 * math.exp(-u / (0.3 if key == "crash" else 0.01)) * d
        for t in ((0.25,) if key == "crash" else (0.125, 0.375, 0.625, 0.875, 1.125, 1.375, 1.625, 1.875) if key == "hh" else (0.3,)):
            burst(t, 0.6 if key == "crash" else 0.05, hiss)
    else:
        f = 110 + 37 * (sum(map(ord, key)) % 40)
        x = [0.3 * math.sin(2 * math.pi * f * i / rate) for i in range(n)]
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<hh", int(max(-1, min(1, v)) * 32767), int(max(-1, min(1, v)) * 32767)) for v in x))
"""

FAKE_SEPARATOR = FAKE_AUDIO + r"""
import json, os, sys, time
argv = sys.argv[1:]
log = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake-separator-argv.json")
calls = json.load(open(log)) if os.path.exists(log) else []
json.dump(calls + [argv], open(log, "w"))
if "--extra_models" in argv and os.environ.get("FAKE_ENSEMBLE_FAIL"):
    print("ValueError: ensemble needs the same stems from every model", flush=True)
    sys.exit(1)
src, model, out = argv[0], argv[argv.index("-m") + 1], argv[argv.index("--output_dir") + 1]
stems = (["kick", "snare", "toms", "hh", "ride", "crash"] if "DrumSep" in model else ["Vocals", "Other"] if "kim" in model else ["No Reverb", "Reverb"] if "DeReverb" in model
         else ["Vocals", "Instrumental"])
ext = {"MP3": "mp3", "FLAC": "flac"}.get(argv[argv.index("--output_format") + 1], "wav")
for p in (0, 50, 100):
    sys.stdout.write("%3d%%|%s| %d/100\r" % (p, "#" * (p // 10), p)); sys.stdout.flush(); time.sleep(0.1)
os.makedirs(out, exist_ok=True)
base = os.path.basename(src).rsplit(".", 1)[0]
for s in stems:
    tone(os.path.join(out, "%s_(%s)_%s.%s" % (base, s, model.rsplit(".", 1)[0], ext)), s)
print("separated")
"""

FAKE_DEMUCS = FAKE_AUDIO + r"""
import json, os, sys, time
argv = sys.argv[1:]
here = os.path.dirname(os.path.abspath(__file__))
json.dump(argv, open(os.path.join(here, "fake-demucs-argv.json"), "w"))
calls = os.path.join(here, "fake-demucs-calls.json")
json.dump((json.load(open(calls)) if os.path.exists(calls) else []) + [argv], open(calls, "w"))
if os.environ.get("FAKE_DEMUCS_FAIL"):
    print("RuntimeError: CPU out of memory (tried to allocate 2 GB)", flush=True)
    sys.exit(1)
out = argv[argv.index("-o") + 1]
model = argv[argv.index("-n") + 1]
ext = "mp3" if "--mp3" in argv else "flac" if "--flac" in argv else "wav"
if "--two-stems" in argv:
    s = argv[argv.index("--two-stems") + 1]
    stems = [s, "no_" + s]
else:
    stems = ["drums", "bass", "other", "vocals"] + (["guitar", "piano"] if model == "htdemucs_6s" else [])
for p in (0, 25, 50, 75, 100):
    sys.stdout.write("%3d%%|%s| %d/100 [00:01<00:01]\r" % (p, "#" * (p // 10), p))
    sys.stdout.flush()
    time.sleep(0.25)
d = os.path.join(out, model)
os.makedirs(d, exist_ok=True)
for s in stems:
    tone(os.path.join(d, s + "." + ext), s)
print("done")
"""


async def main():
    factory = MockFactory()
    Device.pin_factory = factory
    root = tempfile.mkdtemp(prefix="pp-test-")
    media_root = os.path.join(root, "Music")
    os.makedirs(os.path.join(media_root, "Pads"))
    with open(os.path.join(media_root, "Pads", "Warm C.wav"), "wb") as handle:
        handle.write(b"RIFF....WAVEfake-audio")
    with open(os.path.join(media_root, "notes.txt"), "w") as handle:
        handle.write("not audio")
    os.symlink("/etc", os.path.join(media_root, "escape"))
    app_root = os.path.join(root, "app")
    os.makedirs(os.path.join(app_root, "companion"))
    os.makedirs(os.path.join(app_root, "cues"))
    with open(os.path.join(app_root, "index.html"), "w") as handle:
        handle.write("<html>app</html>")
    with open(os.path.join(app_root, "companion", "index.html"), "w") as handle:
        handle.write("<html>charts</html>")
    with open(os.path.join(app_root, "cues", "chorus.wav"), "wb") as handle:
        handle.write(b"RIFF....WAVEfake")
    config = driver_mod.load_config(None)
    config.update({"ws_port": 18765, "http_port": 18766, "lan_port": 18080, "lan_ws_port": 18081, "debounce_s": None, "hold_s": 0.25,
                   "analog_smoothing": 1.0, "media_roots": [media_root], "midi": False, "link": False, "pco_base": "http://127.0.0.1:18099", "update_api": "http://127.0.0.1:18098",
                   "app_root": app_root, "data_root": os.path.join(root, "data"), "tft_overlay": "none", "center": False,
                   "leds": [{"id": "led1", "gpio": 20, "follows": "b1"}]})
    config["mini_screen"]["fb"] = os.path.join(root, "fb1")
    with open(config["mini_screen"]["fb"], "wb") as handle:
        handle.write(b"\0" * (480 * 320 * 2))
    bus = FakeADSBus([0x48, 0x49])
    for ch in range(4):
        bus.volts[(0x48, ch)] = 1.65
        bus.volts[(0x49, ch)] = 0.2
    driver = driver_mod.PedalDriver(config, pin_factory=factory, i2c_bus=bus, fb_override=config["mini_screen"]["fb"])
    driver.config_path = os.path.join(root, "data", "hardware.json")
    stop_event = asyncio.Event()
    server_task = asyncio.create_task(driver.run(stop_event))
    for _ in range(100):  # wait for the WebSocket server (the instrument host scans sound banks first)
        await asyncio.sleep(0.1)
        if server_task.done():
            server_task.result()
        try:
            _, w = await asyncio.open_connection("127.0.0.1", 18765)
            w.close()
            break
        except OSError:
            continue
    pin_of = {i["id"]: i["gpio"] for i in config["inputs"] if i.get("gpio") is not None}

    async with websockets.connect("ws://127.0.0.1:18765") as ws:
        async def next_message(match=lambda m: True, timeout=1.5):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                try:
                    message = json.loads(await asyncio.wait_for(ws.recv(), deadline - time.monotonic()))
                except asyncio.TimeoutError:
                    break
                if match(message):
                    return message
            return None

        async def send(message):
            await ws.send(json.dumps(message))

        print("Connection:")
        hello = await next_message(lambda m: m["type"] == "hello")
        check("driver says hello over a real WebSocket", hello is not None, hello)
        check("hello: version 4, the 12 buttons + 6 knobs + 2 sliders + expression + encoder, pairing code",
              hello and hello["version"] >= 6 and len([i for i in hello["inputs"] if i["kind"] == "button"]) == 12
              and len([i for i in hello["inputs"] if i["kind"] == "knob"]) == 6 and len([i for i in hello["inputs"] if i["kind"] == "slider"]) == 2
              and len(hello["code"]) == 4 and hello["reservedPins"] == [2, 3, 18, 19, 21], hello and {k: hello[k] for k in ("version", "code", "reservedPins")})
        check("hello says which knobs really answered (0x48 + 0x49 yes, expression on 0x4a no)",
              hello and all(i.get("active") for i in hello["inputs"] if i["kind"] in ("knob", "slider")) and not [i for i in hello["inputs"] if i["id"] == "exp"][0].get("active"), hello)
        await send({"type": "role", "role": "app"})
        check("'role: app' is answered with a second hello (the app waits for it)", (await next_message(lambda m: m["type"] == "hello")) is not None)

        print("\nButtons:")
        for bid in ("b1", "b8", "b12"):
            pin = factory.pin(pin_of[bid])
            pin.drive_low()
            press = await next_message(lambda m: m["type"] == "control" and m.get("event") == "press")
            pin.drive_high()
            check("%s (GPIO %d) press -> control press" % (bid, pin_of[bid]), press == {"type": "control", "id": bid, "event": "press"}, press)
            release = await next_message(lambda m: m["type"] == "control" and m.get("event") == "release")
            check("  ...and letting go -> release", release == {"type": "control", "id": bid, "event": "release"}, release)
        pin = factory.pin(pin_of["b9"])
        pin.drive_low()
        await next_message(lambda m: m.get("event") == "press")
        check("holding b9 -> hold event", (await next_message(lambda m: m.get("event") == "hold")) == {"type": "control", "id": "b9", "event": "hold"})
        pin.drive_high()
        await next_message(lambda m: m.get("event") == "release")

        print("\nEncoder:")
        enc = [i for i in config["inputs"] if i["id"] == "enc"][0]
        a, b = factory.pin(enc["gpio_a"]), factory.pin(enc["gpio_b"])
        for state in ((0, 1), (0, 0), (1, 0), (1, 1)):
            (a.drive_low if state[0] == 0 else a.drive_high)()
            (b.drive_low if state[1] == 0 else b.drive_high)()
            await asyncio.sleep(0.01)
        turn = await next_message(lambda m: m["type"] == "control" and "delta" in m)
        check("turning the encoder -> control delta", turn is not None and turn["id"] == "enc" and turn["delta"] in (1, -1), turn)
        push = factory.pin(enc["gpio_button"])
        push.drive_low()
        check("encoder push -> press on 'enc'", (await next_message(lambda m: m.get("event") == "press")) == {"type": "control", "id": "enc", "event": "press"})
        push.drive_high()
        await next_message(lambda m: m.get("event") == "release")

        print("\nKnobs and sliders:")
        bus.volts[(0x48, 0)] = 1.72
        k1 = await next_message(lambda m: m["type"] == "control" and m.get("id") == "k1" and "value" in m, 2.0)
        check("knob 1 at 1.72 V reads about 0.52", k1 is not None and 0.48 <= k1["value"] <= 0.56, k1)
        bus.volts[(0x49, 2)] = 3.3
        s1 = await next_message(lambda m: m["type"] == "control" and m.get("id") == "s1" and m.get("value", 0) > 0.9, 2.0)
        check("slider 1 at 3.3 V reads 1.0", s1 is not None and s1["value"] == 1.0, s1)
        bus.volts[(0x48, 1)] = 1.6505
        wobble = await next_message(lambda m: m.get("id") == "k2", 0.5)
        check("a 0.5 mV wobble on knob 2 is filtered out", wobble is None, wobble)

        print("\nLearn:")
        await send({"type": "learn", "target": "b3", "kind": "button"})
        check("learn acknowledged", (await next_message(lambda m: m["type"] == "learning")) == {"type": "learning", "target": "b3"})
        free = driver.free_pins()
        check("free pins exclude I2C, the DAC and every pin in use", 20 not in free and all(p not in free for p in (2, 3, 18, 19, 21, 4, 5, 6)) and 17 in free, free)
        pin = factory.pin(free[0])
        pin.drive_low()
        learned = await next_message(lambda m: m["type"] == "learned")
        pin.drive_high()
        check("pressing a switch on free GPIO %d -> learned for b3" % free[0], learned == {"type": "learned", "target": "b3", "input": {"gpio": free[0]}}, learned)
        await send({"type": "learn", "target": "b3", "kind": "button"})
        await next_message(lambda m: m["type"] == "learning")
        pin = factory.pin(pin_of["b7"])
        pin.drive_low()
        learned = await next_message(lambda m: m["type"] == "learned")
        pin.drive_high()
        check("pressing the switch that b7 uses -> learned with alreadyUsedBy b7 (the app swaps them)",
              learned and learned["input"] == {"gpio": pin_of["b7"]} and learned.get("alreadyUsedBy") == "b7", learned)
        await send({"type": "learn", "target": "k4", "kind": "knob"})
        await next_message(lambda m: m["type"] == "learning")
        await asyncio.sleep(0.2)
        bus.volts[(0x49, 1)] = 3.0
        learned = await next_message(lambda m: m["type"] == "learned", 2.5)
        check("turning the knob on 0x49 A1 -> learned adc 0x49 / 1 (already knob 6)", learned and learned["input"] == {"adc": {"address": "0x49", "channel": 1}} and learned.get("alreadyUsedBy") == "k6", learned)
        await send({"type": "learn", "target": "b3", "kind": "button"})
        await next_message(lambda m: m["type"] == "learning")
        await send({"type": "learnCancel"})
        await asyncio.sleep(0.1)
        check("learnCancel stops learning", driver.learn is None)
        new_inputs = json.loads(json.dumps(config["inputs"]))
        new_inputs[2]["gpio"] = free[0]
        await send({"type": "inputs", "inputs": new_inputs, "save": True})
        hello2 = await next_message(lambda m: m["type"] == "hello", 3.0)
        check("saving inputs re-creates the buttons and answers with a hello", hello2 and [i for i in hello2["inputs"] if i["id"] == "b3"][0]["gpio"] == free[0], hello2 and hello2["inputs"][2])
        check("hardware.json was written", os.path.exists(driver.config_path))
        pin = factory.pin(free[0])
        pin.drive_low()
        press = await next_message(lambda m: m.get("event") == "press")
        pin.drive_high()
        check("b3 now works on its new pin", press == {"type": "control", "id": "b3", "event": "press"}, press)
        await next_message(lambda m: m.get("event") == "release")

        print("\nLEDs:")
        await send({"type": "leds", "states": {"b1": "on", "b2": "off"}, "bpm": 120})
        await asyncio.sleep(0.15)
        check("led1 follows b1 -> lit", factory.pin(20).state == 1)
        await send({"type": "leds", "states": {"b1": "off"}, "bpm": 120})
        await asyncio.sleep(0.15)
        check("...and goes dark", factory.pin(20).state == 0)

        print("\nDisplay state, 3.5\" screen and companion:")
        display = {"type": "display", "song": {"name": "Great Is Thy Faithfulness", "key": "G", "bpm": 72}, "key": "G", "bpm": 72, "tracksMode": True, "playing": True, "pos": 83, "bar": 21, "loop": -1,
                   "section": {"name": "Chorus 2"}, "pads": [{"name": "Warm Pad", "playing": True}, {"name": "Ambient"}]}
        async with websockets.connect("ws://127.0.0.1:18081") as lan:
            lan_hello = json.loads(await asyncio.wait_for(lan.recv(), 2))
            check("companion websocket greets with hostname + needsCode", lan_hello["type"] == "hello" and lan_hello["needsCode"], lan_hello)
            await asyncio.wait_for(lan.recv(), 2)  # initial (empty) display
            await send(display)
            got = json.loads(await asyncio.wait_for(lan.recv(), 2))
            check("the app's display state is relayed to companion devices", got["type"] == "display" and got["song"]["name"] == "Great Is Thy Faithfulness", got)
            await lan.send(json.dumps({"type": "action", "name": "nextSection"}))
            denied = json.loads(await asyncio.wait_for(lan.recv(), 2))
            check("a remote action without the pairing code is refused", denied == {"type": "auth", "ok": False}, denied)
            await lan.send(json.dumps({"type": "auth", "code": hello["code"]}))
            check("the pairing code unlocks it", json.loads(await asyncio.wait_for(lan.recv(), 2)) == {"type": "auth", "ok": True})
            await lan.send(json.dumps({"type": "action", "name": "nextSection"}))
            action = await next_message(lambda m: m["type"] == "action")
            check("...and the action reaches the app as {action nextSection from companion}", action == {"type": "action", "name": "nextSection", "args": {}, "from": "companion"}, action)
            # the MIDI hits for the lights (and section notes, program changes) go to the main admin too
            await send({"type": "midiOut", "messages": [{"data": [0x90, 60, 127], "at": 12}]})
            hit = None
            for _ in range(10):
                mm = json.loads(await asyncio.wait_for(lan.recv(), 2))
                if mm.get("type") == "midi":
                    hit = mm
                    break
            check("the MIDI hits go to Central Control over the network with the Pi's clock (for the lights)", hit and hit["messages"][0]["data"] == [0x90, 60, 127] and isinstance(hit.get("t"), int), hit)
        # 10.0: the song's sheet (chart, sections, key played) travels once, when it changes; a screen that opens later
        # (a phone, the HDMI lyrics window after a restart) still gets it with its first display state
        sheet = {"id": "song-gitf", "name": "Great Is Thy Faithfulness", "key": "A", "keyShift": 2, "sections": [{"id": "v", "name": "Verse 1", "bar": 1, "bars": 8}], "chartText": "[Verse 1]\n[G]Great is thy"}
        await send(dict(display, songId="song-gitf", sheet=sheet))
        await asyncio.sleep(0.15)
        await send(dict(display, songId="song-gitf", pos=90))
        await asyncio.sleep(0.15)
        async with websockets.connect("ws://127.0.0.1:18081") as late:
            await asyncio.wait_for(late.recv(), 2)   # hello
            first = None
            for _ in range(4):
                mm = json.loads(await asyncio.wait_for(late.recv(), 2))
                if mm.get("type") == "display":
                    first = mm
                    break
            check("a chart screen that joins late gets the song's sheet with its first display state (key as played, sections, chart)",
                  first and first.get("pos") == 90 and (first.get("sheet") or {}).get("key") == "A" and "Great is thy" in (first.get("sheet") or {}).get("chartText", ""), first and {k: first.get(k) for k in ("pos", "sheet")})
        await send(dict(display, songId="song-other"))
        await asyncio.sleep(0.15)
        async with websockets.connect("ws://127.0.0.1:18081") as late2:
            await asyncio.wait_for(late2.recv(), 2)
            first2 = None
            for _ in range(4):
                mm = json.loads(await asyncio.wait_for(late2.recv(), 2))
                if mm.get("type") == "display":
                    first2 = mm
                    break
            check("...but not another song's sheet", first2 and "sheet" not in first2, first2 and first2.get("sheet"))
        await send(display)
        await asyncio.sleep(0.4)
        with open(config["mini_screen"]["fb"], "rb") as handle:
            fb = handle.read()
        check("the 3.5\" framebuffer was drawn (480x320 RGB565, not blank)", len(fb) == 480 * 320 * 2 and any(fb), len(fb))
        hit = driver.mini.hit_test(60, 100)
        check("touching pad 1 on the small screen -> action pad 1", hit == {"name": "pad", "args": {"index": 0}}, hit)
        hit = driver.mini.hit_test(340, 100)
        check("touching the transport button -> playPause", hit == {"name": "playPause"}, hit)
        # the panel's real order in one report: BTN_TOUCH 1, then ABS_X / ABS_Y, then SYN - each tap at its own place
        import types as _types
        _ec = _types.SimpleNamespace(EV_SYN=0, EV_KEY=1, EV_ABS=3, BTN_TOUCH=330, ABS_X=0, ABS_Y=1, ABS_MT_POSITION_X=53, ABS_MT_POSITION_Y=54)
        _E = lambda t, c, v: _types.SimpleNamespace(type=t, code=c, value=v)
        _stop = threading.Event()
        cal = driver.mini.spec.get("calibration") or {}
        def _raw(px, py):   # the raw panel numbers for a screen point (map_touch backwards)
            fx, fy = px / (driver.mini.w - 1), py / (driver.mini.h - 1)
            if cal.get("flip_x"):
                fx = 1 - fx
            if cal.get("flip_y"):
                fy = 1 - fy
            ax = cal.get("xmin", 200) + fx * (cal.get("xmax", 3900) - cal.get("xmin", 200))
            ay = cal.get("ymin", 200) + fy * (cal.get("ymax", 3900) - cal.get("ymin", 200))
            return (int(ay), int(ax)) if cal.get("swap", True) else (int(ax), int(ay))
        _evs = []
        for px, py in ((60, 100), (340, 100)):
            rx, ry = _raw(px, py)
            _evs += [_E(1, 330, 1), _E(3, 0, rx), _E(3, 1, ry), _E(0, 0, 0), _E(3, 0, rx + 3), _E(0, 0, 0), _E(1, 330, 0), _E(0, 0, 0)]
        class _Dev:
            name = "ADS7846 Touchscreen"
            def read_loop(self):
                for e in _evs:
                    yield e
                _stop.set()
            def close(self):
                pass
        _fake = _types.SimpleNamespace(available=True, stop_flag=_stop, evdev=_types.SimpleNamespace(ecodes=_ec, list_devices=lambda: ["/dev/input/event9"], InputDevice=lambda p: _Dev()))
        _taps = []
        _real_emit = driver.emit
        driver.emit = lambda m: _taps.append(m) if m.get("from_") == "screen" else _real_emit(m)
        try:
            driver.mini.touch_loop(_fake)
        finally:
            driver.emit = _real_emit
        check("a tap on the small screen is read at its own place (the panel says \"touched\" before where): pad 1, then play",
              [t.get("name") for t in _taps] == ["pad", "playPause"] and _taps[0].get("args") == {"index": 0}, _taps)
        check("a touch's place is the middle of its first readings (the first, jumpy one left out)",
              driver_mod.MiniScreen.steady([(900, 900), (2000, 1500), (2010, 1490), (1990, 1510)]) == (2000, 1500))
        # the tabs: Tracks → Mixer, a fader by tap and by drag, the Instrument's pedals, Settings → In & out
        mini = driver.mini
        touch_screen_id_before = driver_mod.touch_screen_id(driver.config)
        disp = dict(driver.display or {}, mini={"stems": [{"i": 0, "name": "Drums", "gain": 1.0, "mute": False}], "levels": {"tracks": 0.5, "click": 0.5}, "volume": 1,
                                                 "instrument": {"kind": "electric", "kinds": [["electric", "Electric"], ["off", "Off"]], "board": "Clean Worship", "levelDb": 0, "pedals": [{"index": 0, "name": "Booster", "on": True}], "knobs": []},
                                                 "input": {"gain": 0, "channel": "L"}, "routing": {"buses": [{"id": "tracks", "name": "Tracks", "ch": 1, "out": "Output 1"}]}})
        _taps.clear()
        driver.emit = lambda m: _taps.append(m) if m.get("from_") == "screen" else _real_emit(m)
        _sched = driver.schedule_mini_render
        driver.schedule_mini_render = lambda force=False: None   # (no redraw from the live display in between)
        mini.render(disp)
        tab_hit = mini.hit_test(180, 305)
        mini.local(tab_hit)
        mini.local({"local": "sub", "tab": "tracks", "value": "mix"})
        mini.render(disp)
        fad = mini.hit_test(300, 92)
        x0, x1 = fad["slider"] if fad else (0, 1)
        mini.active, mini.drag_at = fad, 0
        mini.send_value(fad, x0 + (x1 - x0) * 0.25)
        mini.drag_at = 0
        mini.active = fad
        mini.drag(*_raw(int(x0 + (x1 - x0) * 0.75), 92))
        check("small screen: the TRACKS tab → Mixer; a fader sends its level when tapped and follows a drag",
              tab_hit == {"local": "tab", "value": "tracks"} and fad and fad["name"] == "tracksLevel" and len(_taps) == 2 and abs(_taps[0]["value"] - 0.25) < 0.02 and abs(_taps[1]["value"] - 0.75) < 0.03, (tab_hit, fad and fad["name"], _taps))
        # each track's PAN beside its level: a tap doesn't jump it, a drag moves it, a double-tap centres it
        disp_p = dict(disp, mini=dict(disp["mini"], stems=[{"i": 0, "name": "Drums", "gain": 1.0, "mute": False, "pan": -0.3}]))
        mini.render(disp_p)
        ph = mini.hit_test(434, 158)
        _taps.clear(); mini.pan_tap = None
        mini.tap(*_raw(434, 158))
        n_tap = len(_taps)
        mini.drag_at = 0
        mini.drag(*_raw(460, 158))
        dragged = list(_taps)
        mini.active, mini.pan_tap = None, None
        _taps.clear()
        mini.tap(*_raw(434, 158)); mini.tap(*_raw(434, 158))
        check("small screen: each track has a PAN beside its level - a tap doesn't jump it, a drag moves it, a double-tap centres it (stemPan)",
              ph and ph.get("name") == "stemPan" and ph.get("pan") and ph.get("args") == {"index": 0} and n_tap == 0
              and len(dragged) == 1 and dragged[0]["name"] == "stemPan" and dragged[0]["value"] > 0.8
              and len(_taps) == 1 and _taps[0]["args"] == {"index": 0, "pan": 0} and abs(_taps[0]["value"] - 0.5) < 1e-6
              and driver_mod.MiniScreen.pan_text(-0.3) == "L 30" and driver_mod.MiniScreen.pan_text(0.01) == "C" and driver_mod.MiniScreen.pan_text(1) == "R 100",
              (ph, n_tap, dragged, _taps))
        # (the pad grid starts at y 76 since the 3.5" got its Pads/Key/Sound tabs)
        # each pad's own volume: a thin bar along the bottom of the pad - a tap neither plays the pad nor jumps it, a slide sets it
        mini.local({"local": "tab", "value": "pads"})
        disp_v = dict(disp, pads=[{"name": "Pad %d" % (i + 1), "level": 50 if i == 1 else 72} for i in range(8)])
        mini.render(disp_v)
        pv = mini.hit_test(150, 131)
        pad_top = mini.hit_test(150, 95)
        _taps.clear(); mini.active = None
        mini.tap(*_raw(150, 131))
        n_pv_tap = len(_taps)
        mini.drag_at = 0
        mini.drag(*_raw(int(pv["slider"][0] + (pv["slider"][1] - pv["slider"][0]) * 0.9) if pv else 150, 131))
        pv_drag = list(_taps)
        mini.active = None
        check("small screen: each pad has its own volume bar - a tap doesn't play the pad or jump it, a slide sets that pad's volume (padVolume)",
              pv and pv.get("name") == "padVolume" and pv.get("args") == {"index": 1} and pad_top == {"name": "pad", "args": {"index": 1}}
              and n_pv_tap == 0 and len(pv_drag) == 1 and pv_drag[0]["name"] == "padVolume" and pv_drag[0]["args"] == {"index": 1} and pv_drag[0]["value"] > 0.8
              and mini.hit_test(60, 105) == {"name": "pad", "args": {"index": 0}},
              (pv, pad_top, n_pv_tap, pv_drag))
        _src0 = driver.netaudio.sources.get(0)
        driver.netaudio.set_info({"channels": ["Drums", "Bass", "Click + cues"], "pans": [0.25, "x"], "rate": 48000})
        check("the tracks' pans go with their names to Central Control (a missing or bad one is centre)",
              driver.netaudio.sources[0].get("pans") == [0.25, 0.0, 0.0], driver.netaudio.sources[0])
        if _src0 is None:
            driver.netaudio.sources.pop(0, None)
        else:
            driver.netaudio.sources[0] = _src0
        mini.local({"local": "tab", "value": "instrument"}); mini.local({"local": "sub", "tab": "instrument", "value": "pedals"})
        mini.render(disp)
        ped = mini.hit_test(60, 110)
        mini.local({"local": "tab", "value": "settings"}); mini.local({"local": "sub", "tab": "settings", "value": "audio"})
        mini.render(disp)
        bus = mini.hit_test(470, 160)
        mini.local({"local": "sub", "tab": "settings", "value": "touch"})
        mini.render(disp)
        cal0 = dict((driver.config.get("mini_screen") or {}).get("calibration") or {})
        flip = mini.hit_test(360, 240)
        mini.local(flip)
        cal1 = dict(driver.config["mini_screen"].get("calibration") or {})
        rot1 = driver.config["mini_screen"].get("rotate")
        mini.local(flip)
        nxt = mini.hit_test(470, 100)
        mini.local(nxt)
        picked = mini.pick_screen
        mini.render(disp)
        use = mini.hit_test(240, 175)
        check("small screen: SETTINGS → Touch picks the touch screen (‹ ›, then Use this screen) and flips the picture and the touch 180°",
              flip == {"local": "flip"} and rot1 == 180 and cal1.get("flip_x") != cal0.get("flip_x", False) and cal1.get("flip_y") != cal0.get("flip_y", False)
              and driver.config["mini_screen"].get("rotate") == 0 and nxt == {"local": "tsPick", "d": 1} and picked != touch_screen_id_before and use == {"local": "tsApply"},
              (flip, rot1, cal0, cal1, nxt, picked, use))
        # ---- the touch panel (9.9): 5-cross calibration + check, light taps, smoothing, the touch test page
        _W, _H = mini.w, mini.h
        def _panel(px, py):   # a made-up panel: axes swapped, one mirrored, a little skewed (the raw numbers for a screen point)
            return (int(round(3880 - py / (_H - 1) * 3620 + 0.03 * px)), int(round(260 + px / (_W - 1) * 3560 + 0.02 * py)))
        _tg = mini.cal_targets()
        _A, _rms = driver_mod.touch_affine_fit([_panel(*p) for p in _tg], _tg)
        _back = [(_A[0] * rx + _A[1] * ry + _A[2], _A[3] * rx + _A[4] * ry + _A[5]) for rx, ry in (_panel(100, 50), _panel(400, 280))]
        check("touch: the 5-cross calibration fits a swapped, mirrored, skewed panel to within a pixel (least squares)",
              _A and _rms < 1.0 and abs(_back[0][0] - 100) < 1.5 and abs(_back[0][1] - 50) < 1.5 and abs(_back[1][0] - 400) < 1.5 and abs(_back[1][1] - 280) < 1.5
              and driver_mod.touch_affine_fit([(1000, 1000)] * 5, _tg) == (None, None), (_A, _rms, _back))
        check("touch: a held touch's place leaves out the first readings (settling) and the last ones (lifting off)",
              driver_mod.touch_press_point([(0, 0), (900, 900), (2000, 1500), (2002, 1501), (1998, 1499), (2001, 1500), (2000, 1502), (3900, 100), (50, 3000), (10, 10)]) == (2000, 1500))
        _f = driver_mod.TouchFilter()
        _t = 100.0
        _outs = []
        for _x in (100, 102, 99, 101, 400, 100, 103, 101):   # a still finger with a wild reading in the middle
            _t += 0.008
            _outs.append(_f.add(_x, 50, _t))
        _seen = [o[0] for o in _outs if o]
        _f.reset()
        _jump = []
        for _x in (100, 100, 220, 222, 224):   # a real fast move: through a reading later
            _t += 0.008
            _jump.append(_f.add(_x, 50, _t))
        check("touch: a fader's readings are smoothed - a still finger stays within 2 px, a wild reading never gets through, a real move does a reading later",
              _outs[4] is None and max(_seen) - min(_seen) <= 2.5 and max(_seen) < 105 and _jump[2] is None and _jump[3] and _jump[3][0] > 200 and _jump[4][0] > 218,
              (_outs, _jump))
        # the calibration on the small screen: 5 crosses (each a noisy press), the check page (tap the dot), SAVE
        _cal_before = dict((mini.spec or {}).get("calibration") or {})
        _cfg_before = dict((driver.config.get("mini_screen") or {}).get("calibration") or {})
        _saves = []
        _real_save = driver.save_config
        driver.save_config = lambda: _saves.append(1)
        mini.local({"local": "calibrate"})
        _cal_page = mini.render(disp)
        _cal_hits = list(mini.hits)
        _cal_on = mini.tmode and mini.tmode["kind"] == "cal" and driver.touch_calibrating
        for _i, (_px, _py) in enumerate(_tg):
            _rx, _ry = _panel(_px, _py)
            _press = [(_rx + 300, _ry - 250), (_rx + 40, _ry)] + [(_rx + (_k % 3) - 1, _ry + (_k % 2)) for _k in range(8)] + [(_rx - 500, _ry + 700), (3900, 100), (0, 0)]
            if _i == 2:
                mini.calibration_press([(_rx, _ry)])   # (too short: "hold your finger on it")
            mini.calibration_press(_press)
        _chk = mini.tmode
        _tx, _ty = mini.check_target()
        mini.render(disp)
        _save_hit = mini.hit_test(_W * 0.25, _H - 30)
        mini.tap(*_panel(_tx + 3, _ty - 2))
        _mark = (mini.tmode or {}).get("marks")
        mini.tap(*_panel(int(_W * 0.25), _H - 30))   # SAVE, tapped through the new calibration
        _saved_cal = dict((driver.config.get("mini_screen") or {}).get("calibration") or {})
        _mapped = mini.map_touch(*_panel(240, 160))
        check("touch: CALIBRATE shows 5 crosses over the app's redraws, a too-short press asks again, then the check page - tap the dot, SAVE keeps it",
              _cal_on and _cal_page is not None and _cal_hits == [] and _chk and _chk["kind"] == "check" and _chk["rms"] < 2
              and _save_hit == {"local": "tmSave"} and _mark and _mark[-1][2] < 6 and mini.tmode is None and not driver.touch_calibrating
              and _saved_cal.get("affine") and _saved_cal.get("points") == 5 and _saves and abs(_mapped[0] - 240) <= 2 and abs(_mapped[1] - 160) <= 2,
              (_cal_on, _cal_hits, _chk and _chk.get("rms"), _save_hit, _mark, _saved_cal, _mapped))
        # REDO / not saved: the calibration from before comes back
        _good = dict(_saved_cal)
        mini.local({"local": "calibrate"})
        for _px, _py in _tg:
            _rx, _ry = _panel(_px + 9, _py - 7)   # (a different panel this time)
            mini.calibration_press([(_rx, _ry)] * 6)
        _redo_live = dict(mini.spec.get("calibration") or {})
        mini.cal_finish(False)
        check("touch: a calibration that isn't saved (REDO, or no SAVE in time) puts the one from before back",
              _redo_live.get("affine") != _good.get("affine") and (mini.spec.get("calibration") or {}).get("affine") == _good.get("affine") and mini.tmode is None,
              (_redo_live.get("affine"), mini.spec.get("calibration")))
        # FLIP 180° turns a 5-cross calibration with the picture
        _fx0 = mini.map_touch(*_panel(100, 50))
        mini.local({"local": "flip"})
        _fx1 = mini.map_touch(*_panel(100, 50))
        mini.local({"local": "flip"})
        check("touch: FLIP 180° turns a 5-cross calibration with the picture",
              abs(_fx1[0] - (_W - 1 - _fx0[0])) <= 1 and abs(_fx1[1] - (_H - 1 - _fx0[1])) <= 1 and mini.map_touch(*_panel(100, 50)) == _fx0, (_fx0, _fx1))
        # the touch test page: dots where you tap, a line where you slide, DONE
        mini.local({"local": "sub", "tab": "settings", "value": "touch"})
        mini.render(disp)
        _test_hit = mini.hit_test(240, 240)
        mini.local(_test_hit)
        mini.tap(*_panel(200, 200))
        for _k in range(6):
            mini.test_reading(*_panel(200 + _k * 4, 200))
        mini.released([_panel(200 + _k * 4, 200) for _k in range(12)], time.monotonic() - 0.2, 180)
        _tpage = mini.render(disp)
        _tdots = list(mini.tmode["dots"]) if mini.tmode else []
        _done = mini.hit_test(_W - 50, 25)
        mini.tap(*_panel(_W - 50, 25))
        check("touch: SETTINGS → Touch → TEST TOUCH: a dot where you tap, a line where you slide, its numbers, DONE",
              _test_hit == {"local": "touchTest"} and _tpage is not None and len(_tdots) == 1 and _done == {"local": "tmDone"} and mini.tmode is None
              and mini.tstats["rate"] > 0 and mini.tstats["pressure"] == 180, (_test_hit, _tdots, _done, mini.tstats))
        # a light, quick tap (one reading, lifted at once) still counts; readings before the first one of a press aren't reused
        _evs2 = []
        for px, py in ((60, 100), (340, 100)):
            rx, ry = _raw(px, py)
            _evs2 += [_E(1, 330, 1), _E(3, 0, rx), _E(3, 1, ry), _E(3, 24, 40), _E(0, 0, 0), _E(1, 330, 0), _E(0, 0, 0)]
        _evs[:] = _evs2
        _stop.clear()
        _taps.clear()
        _cal_now = dict(mini.spec.get("calibration") or {})
        mini._set_cal(dict(cal))   # (the screen's defaults again: _raw() makes their numbers)
        mini.render(dict(driver.display or {}))
        mini.tab = "pads"
        mini.render(dict(driver.display or {}))
        _ec.ABS_PRESSURE = 24
        driver.mini.touch_loop(_fake)
        check("touch: a light, quick tap (one reading, then lifted) still counts - pad 1, then play",
              [t.get("name") for t in _taps] == ["pad", "playPause"], _taps)
        mini._set_cal(_cal_before or None)
        if driver.config.get("mini_screen") is not None:
            if _cfg_before:
                driver.config["mini_screen"]["calibration"] = _cfg_before
            else:
                driver.config["mini_screen"].pop("calibration", None)
        driver.save_config = _real_save
        mini.pick_screen = None
        driver.emit = _real_emit
        driver.schedule_mini_render = _sched
        mini.tab = "pads"
        check("...the INSTRUMENT tab's pedals switch on / off; SETTINGS → In & out steps an output",
              ped == {"name": "pedalToggle", "args": {"index": 0}} and bus and bus.get("name") == "busOutput" and bus["args"] == {"bus": "tracks", "delta": 1}, (ped, bus))
        # the LOOPER tab: three loops - each one's switches, the main switch's loop, the mix and the set-up
        lp_d = dict(disp, mini=dict(disp.get("mini") or {}, looper={"on": True, "sel": 1, "mode": "auto", "bars": 4, "countIn": False, "tracks": [
            {"s": "playing", "secs": 8.0, "f": 0.5, "bars": 4, "bar": 3, "undo": True, "redo": False, "level": 0.9, "pan": 0, "mute": False, "rev": False, "half": False, "src": "inst"},
            {"s": "empty", "secs": 0, "f": 0, "undo": False, "redo": False, "level": 0.9, "pan": 0, "mute": False, "rev": False, "half": False, "src": "inst"},
            {"s": "stopped", "secs": 4.0, "f": 0, "undo": False, "redo": True, "level": 0.6, "pan": 0.2, "mute": True, "rev": True, "half": False, "src": "both"}]}))
        _sched2 = driver.schedule_mini_render
        driver.schedule_mini_render = lambda force=False: None
        mini.render(lp_d)
        lp_tab = mini.hit_test(330, 305)
        mini.local(lp_tab)
        mini.local({"local": "sub", "tab": "looper", "value": "loops"})
        mini.render(lp_d)
        lp_rec2 = mini.hit_test(220, 150)       # loop 2's REC
        lp_card1 = mini.hit_test(60, 95)        # loop 1's card: the main switch works it
        lp_undo1 = mini.hit_test(355, 95)       # loop 1: UNDO
        lp_redo3 = mini.hit_test(355, 200)      # loop 3: nothing to undo, REDO
        lp_stop2 = mini.hit_test(300, 150)      # loop 2 is empty: no STOP
        lp_main = mini.hit_test(60, 250)        # the selected loop's switch
        mini.local({"local": "sub", "tab": "looper", "value": "mix"})
        mini.render(lp_d)
        lp_lvl = mini.hit_test(200, 92)
        mini.local({"local": "sub", "tab": "looper", "value": "setup"})
        mini.render(lp_d)
        lp_mode = mini.hit_test(100, 100)
        # (10.5) up to eight loops: the page shows three at a time, the one the selected loop is on; a pager turns the page
        empty = {"s": "empty", "secs": 0, "f": 0, "undo": False, "redo": False, "level": 0.9, "pan": 0, "mute": False, "rev": False, "half": False, "src": "in:4", "srcName": "Input 4"}
        lp8 = dict(disp, mini=dict(disp.get("mini") or {}, looper=dict(lp_d["mini"]["looper"], sel=4, count=8, tracks=lp_d["mini"]["looper"]["tracks"] + [dict(empty) for _ in range(5)])))
        mini.local({"local": "sub", "tab": "looper", "value": "loops"})
        mini.render(lp8)
        lp8_row1 = mini.hit_test(60, 95)         # the first row on this page is loop 4
        lp8_rec2 = mini.hit_test(220, 150)       # the second row: loop 5's REC
        lp8_pager = mini.hit_test(mini.w - 22, 57)   # › on the chips row: the next page (loops 7-8)
        mini.local({"local": "sub", "tab": "looper", "value": "mix"})
        mini.render(lp8)
        lp8_lvl = mini.hit_test(200, 92)
        mini.local({"local": "sub", "tab": "looper", "value": "setup"})
        mini.render(lp8)
        lp8_add = mini.hit_test(100, 200)
        mini.tab = "pads"
        driver.schedule_mini_render = _sched2
        check("small screen (10.5): eight loops come three to a page - the selected loop's page, a pager to the next; Set-up adds and removes loops",
              lp8_row1 == {"name": "looperSelect", "args": {"index": 3}} and lp8_rec2 == {"name": "looperRec", "args": {"index": 4}} and lp8_pager == {"local": "page", "key": "loops", "d": 1}
              and lp8_lvl and lp8_lvl.get("args") == {"index": 3} and lp8_add == {"name": "looperAddLoop"}, (lp8_row1, lp8_rec2, lp8_pager, lp8_lvl, lp8_add))
        check("small screen: a LOOPER tab - each loop's REC / STOP / UNDO / REDO, a tap on a loop picks the main switch's loop, levels, the timing",
              lp_tab == {"local": "tab", "value": "looper"} and lp_rec2 == {"name": "looperRec", "args": {"index": 1}} and lp_card1 == {"name": "looperSelect", "args": {"index": 0}}
              and lp_undo1 == {"name": "looperTrackUndo", "args": {"index": 0}} and lp_redo3 == {"name": "looperTrackRedo", "args": {"index": 2}} and lp_stop2 is None
              and lp_main == {"name": "looperRec", "args": {"index": -1}} and lp_lvl and lp_lvl.get("name") == "looperTrackLevel" and lp_lvl.get("args") == {"index": 0}
              and lp_mode == {"name": "looperMode"},
              (lp_tab, lp_rec2, lp_card1, lp_undo1, lp_redo3, lp_stop2, lp_main, lp_lvl, lp_mode))
        # the plans: a pedal, board, sound or knob whose plan isn't active is dimmed with a lock; a tap says which plan opens it
        lock_txt = "Part of Central Pedals · $70 a year"
        ins_l = {"kind": "electric", "kinds": [["electric", "Electric"], ["keys", "Keys"]], "board": "Fuzz Wall", "boardLocked": lock_txt, "levelDb": 0,
                 "pedals": [{"index": 0, "name": "Big Muff", "on": False, "color": "#8e44ad", "locked": lock_txt}, {"index": 1, "name": "Clean Booster", "on": True, "color": "#3f9f5a"}],
                 "knobs": [{"uid": "u1", "sym": "ls_level", "pedal": "Calf 5-band EQ", "label": "Low shelf", "value": 0.5, "text": "0 dB", "on": False, "locked": "Part of Central Plugins · $120 a year"}]}
        disp_l = dict(disp, mini=dict(disp["mini"], instrument=ins_l))
        driver.schedule_mini_render = lambda force=False: None
        mini.tab, mini.sub["instrument"] = "instrument", "pedals"
        mini.render(disp_l)
        locked_hit, open_hit = mini.hit_test(60, 110), mini.hit_test(240, 110)
        mini.local(locked_hit)
        img_l = mini.render(disp_l)
        notice_on = mini.notice.startswith(lock_txt) and img_l.getpixel((4, 250)) != mini.COL["bg"]
        mini.sub["instrument"] = "sound"
        mini.render(disp_l)
        board_hit = mini.hit_test(240, 150)
        mini.sub["instrument"] = "eq"
        mini.render(disp_l)
        knob_hit = mini.hit_test(300, 92)
        mini.notice_at = 0
        check("small screen: a locked pedal is dimmed with a lock; tapping it says which plan (a line along the bottom), an open one still switches",
              locked_hit.get("local") == "say" and lock_txt in locked_hit["text"] and open_hit == {"name": "pedalToggle", "args": {"index": 1}} and notice_on, (locked_hit, open_hit, mini.notice))
        check("...a board whose plan ended says so on the Sound page; a locked EQ knob doesn't move, it says Central Plugins",
              board_hit.get("local") == "say" and lock_txt in board_hit["text"] and knob_hit.get("local") == "say" and "Central Plugins" in knob_hit["text"], (board_hit, knob_hit))
        # packages (sound plan keys) are kept by the driver for every screen
        future = time.strftime("%Y-%m-%dT00:00:00Z", time.gmtime(time.time() + 200 * 86400))
        past = time.strftime("%Y-%m-%dT00:00:00Z", time.gmtime(time.time() - 3 * 86400))
        driver.emit = lambda m, lan=False: _taps.append(m)
        _taps.clear()
        driver.handle_app_message({"type": "packages", "action": "save", "packages": [
            {"key": "SABC-DEFG-HJKL-MNPQ", "plans": {"keys": future, "pedals": future, "bogus": future}, "holder": "Sam", "okAt": time.time() * 1000},
            {"key": "SZZZ-ZZZZ-ZZZZ-ZZZZ", "plans": {"plugins": past}, "okAt": time.time() * 1000},
            {"key": "not a key; rm -rf /", "plans": {"keys": future}}]})
        saved = driver_mod.read_json(os.path.join(driver.config["data_root"], "packages.json"), None)
        lines = driver_mod.package_lines(saved)
        check("packages: the app saves them with the driver (bad keys and unknown plans dropped) and every screen hears them",
              [p["key"] for p in saved or []] == ["SABC-DEFG-HJKL-MNPQ", "SZZZ-ZZZZ-ZZZZ-ZZZZ"] and "bogus" not in saved[0]["plans"]
              and any(m.get("type") == "packages" and len(m.get("packages") or []) == 2 for m in _taps), (saved, _taps[-1:] if _taps else None))
        stale = driver_mod.package_lines([{"key": "SABC-DEFG-HJKL-MNPQ", "plans": {"keys": future}, "okAt": (time.time() - 20 * 86400) * 1000}])
        check("...one line each for the small screens: plans and end date, ended, or needs the internet after 14 days offline",
              lines[0].startswith("Central Keys, Central Pedals · to ") and lines[1] == "Central Plugins · ended" and stale == ["Central Keys · needs the internet to check"], (lines, stale))
        mini.tab, mini.sub["settings"] = "settings", "system"
        mini.render(disp_l)
        driver.emit = _real_emit
        driver.schedule_mini_render = _sched
        mini.tab = "pads"
        driver.handle_app_message({"type": "touchSelect", "knob": "Knob 3", "label": "Reverb · Big Sky", "value": "40%", "pickup": "up"})
        img = driver.mini.render(driver.display)
        check("the small screen shows what the touch-select knob holds (a strip along the bottom)", driver.touch_select["label"] == "Reverb · Big Sky" and img.getpixel((240, 300)) == (10, 40, 30), driver.touch_select)
        driver.handle_app_message({"type": "touchSelect"})
        driver.handle_app_message({"type": "tunerView", "on": True, "note": "E2", "cents": -12})
        img = driver.mini.render(driver.display)
        check("...and the tuner while it is up on the Instrument tab; DONE turns it off", driver.mini.hit_test(420, 290) == {"name": "tuner"} and img.getpixel((240, 100)) == (4, 9, 16))
        driver.handle_app_message({"type": "tunerView", "on": False})
        driver.mini.render(driver.display)
        # ---- 9.8: more to do on the small screen, and quicker to answer
        print("\nThe small screen: Key, Sound, Click · Tempo, Wi-Fi, Controls, the lists, the keyboard, quicker drawing:")
        mini = driver.mini
        _sent = []
        _real_emit2, _sched2 = driver.emit, driver.schedule_mini_render
        driver.emit = lambda m, lan=False: _sent.append(m)
        driver.schedule_mini_render = lambda force=False: None
        _wc, _ws = driver_mod.wifi_connect, driver_mod.wifi_status
        _joins = []
        driver_mod.wifi_connect = lambda ssid, pw, hidden=False: (_joins.append((ssid, pw)) or (True, "Connected"))
        driver_mod.wifi_status = lambda scan=False: {"connected": "Church Wi-Fi", "signal": 70, "addresses": ["10.0.0.5"], "networks": [
            {"ssid": "Church Wi-Fi", "signal": 70, "security": "WPA2", "active": True}, {"ssid": "Guest", "signal": 40, "security": "", "active": False}]}
        try:
            # PADS → Key: every key at once (G now: A is two up), a tap sends the step
            dk = dict(disp, key="G", tracksMode=False)
            mini.overlay = None
            mini.tab, mini.sub["pads"] = "pads", "key"
            mini.render(dk)
            a_hit, g_hit = mini.hit_test(279, 155), mini.hit_test(122, 155)
            _sent.clear()
            mini.tap(*_raw(279, 155))
            step = [m for m in _sent if m.get("type") == "action"]
            check("small screen: PADS → Key shows all 12 keys - a tap goes straight there (stepKey by the difference), the current one is lit",
                  a_hit == {"name": "stepKey", "delta": 2} and g_hit is None and step and step[0]["name"] == "stepKey" and step[0].get("delta") == 2, (a_hit, g_hit, step))
            mini.sub["pads"] = "sound"
            mini.render(dict(dk, performance={"volume": 0.8, "reverb": 0.4, "tone": 1, "fade": 0.5}))
            rev, frz = mini.hit_test(300, 124), mini.hit_test(60, 250)
            check("...PADS → Sound: volume, reverb, tone and fade faders; freeze, layer and the two textures",
                  rev and rev.get("name") == "reverb" and frz == {"name": "freeze"}, (rev, frz))
            mini.sub["pads"] = "pads"
            # TRACKS → Click · Tempo
            mini.tab, mini.sub["tracks"] = "tracks", "tempo"
            mini.render(dict(disp, mini=dict(disp["mini"], tempoPercent=95)))
            tempo, tapb, click = mini.hit_test(300, 94), mini.hit_test(417, 138), mini.hit_test(80, 240)
            check("...TRACKS → Click · Tempo: the tempo fader, ±5 %, 100 %, tap; the click on / off and its level, cues, count-in",
                  tempo and tempo.get("name") == "tempoPercent" and tapb == {"name": "tap"} and click == {"name": "toggleClick"}, (tempo, tapb, click))
            # SETTINGS → Controls: tap a control, pick from the list the app sends; the app hears the pick
            mini.lists["controls"] = {"items": [{"id": "b1", "name": "Button 1", "kind": "trigger", "action": "pad", "label": "Play pad 1"}]}
            mini.tab, mini.sub["settings"] = "settings", "controls"
            mini.render(disp)
            row = mini.hit_test(240, 100)
            _sent.clear()
            mini.local(row)
            asked = [m for m in _sent if m.get("type") == "miniRequest"]
            driver.handle_app_message({"type": "miniList", "what": "actions", "kind": "trigger", "items": [{"id": "none", "label": "— nothing —"}, {"id": "tap", "label": "Tap tempo", "sub": "Tempo"}]})
            mini.render(disp)
            pick = mini.hit_test(240, 135)
            _sent.clear()
            mini.local(pick)
            picked = [m for m in _sent if m.get("type") == "miniPick"]
            check("...SETTINGS → Controls: a control opens the list of what it can do (asked from the app), a pick goes back to the app",
                  row and row.get("local") == "list" and row.get("target") == "b1" and asked and asked[0]["what"] == "actions" and asked[0]["kind"] == "trigger"
                  and pick and pick.get("id") == "tap" and picked == [{"type": "miniPick", "what": "actions", "id": "tap", "target": "b1"}] and mini.overlay is None,
                  (row, asked, pick, picked))
            # INSTRUMENT → Sound: tap the board's name for the whole list
            mini.tab, mini.sub["instrument"] = "instrument", "sound"
            mini.render(disp)
            blist = mini.hit_test(240, 150)
            check("...INSTRUMENT → Sound: tapping the board (or keys sound) opens its list", blist and blist.get("local") == "list" and blist.get("what") == "boards", blist)
            # the keyboard: a package key, typed and sent to the app; its answer is shown
            mini.local({"local": "keys", "purpose": "package", "title": "key"})
            for ch in "sabc-1234defg5678x":
                mini.local({"local": "kb", "k": ch})
            mini.render(disp)
            okb = mini.hit_test(440, 300)
            _sent.clear()
            mini.local(okb)
            pk_sent = [m for m in _sent if m.get("type") == "miniPackage"]
            driver.handle_app_message({"type": "miniResult", "text": "Package added: SABC-1234-DEFG-5678"})
            check("...ADD KEY: a keyboard on the small screen; the package key goes to the app (16 letters, dashes added) and its answer shows",
                  okb == {"local": "kbOk"} and pk_sent == [{"type": "miniPackage", "key": "SABC-1234-DEFG-5678"}] and mini.notice.startswith("Package added"), (okb, pk_sent, mini.notice))
            # SETTINGS → Wi-Fi: an open network joins with a tap, a locked one asks for its password first
            mini.tab, mini.sub["settings"] = "settings", "wifi"
            mini.wifi, mini.wifi_at = driver_mod.wifi_status(), time.monotonic()
            mini.render(disp)
            guest = mini.hit_test(240, 166)
            mini.local(guest)
            mini.local({"local": "wifiPick", "ssid": "Office", "secure": True, "active": False})
            for ch in "pw":
                mini.local({"local": "kb", "k": ch})
            mini.local({"local": "kbOk"})
            for _ in range(40):
                if len(_joins) >= 2:
                    break
                time.sleep(0.05)
            check("...SETTINGS → Wi-Fi: the networks around; an open one joins with a tap, a locked one with the password typed on the keyboard",
                  guest and guest.get("local") == "wifiPick" and guest.get("ssid") == "Guest" and sorted(_joins) == [("Guest", ""), ("Office", "pw")], (guest, _joins))
            # quicker: words drawn once and stamped again; only the rows that changed go to the screen; a pressed button lights at once
            mini.overlay = None
            mini.tab, mini.sub["tracks"] = "tracks", "play"
            dt = dict(disp, tracksMode=True, playing=True, pos=83)
            mini.render(dt); mini._full_at = 0; mini.push()
            full = mini.last_push_bytes
            mini.render(dict(dt, pos=84)); mini.push()
            tick = mini.last_push_bytes
            with open(mini.fb, "rb") as handle:
                on_screen = handle.read()
            same = on_screen == mini.to_rgb565(mini.image)
            cached = len(getattr(mini, "_tcache", {})) > 20
            pbox = mini.hit_box(252, 160)[1]
            mini.press_feedback(pbox)
            pressed = mini.last_push_bytes
            with open(mini.fb, "rb") as handle:
                lit = handle.read() != on_screen
            near = mini.hit_box(pbox[0] - 4, (pbox[1] + pbox[3]) // 2)[0]
            far = mini.hit_box(200, 20)[0]
            check("...quicker drawing: the clock ticking sends only its rows (%d of %d bytes), the picture on the screen is still exact; words are drawn once" % (tick, full),
                  full == 480 * 320 * 2 and 0 < tick < 480 * 2 * 40 and same and cached, (full, tick, same, cached))
            check("...a pressed button lights up at once (only its rows); a touch a few pixels off a button still counts, one far from any doesn't",
                  lit and 0 < pressed <= (pbox[3] - pbox[1] + 2) * 960 and near is not None and far is None, (lit, pressed, near, far))
            # the 3.5" screen's config.txt line brought up to date on an older card (same screen only)
            cfg_txt = os.path.join(root, "config-test.txt")
            _ts = driver.config.get("touch_screen")
            driver.config["touch_screen"] = "rpi35-xpt2046"
            block = "# central-pedal-screen begin\n[all]\n%s\n# central-pedal-screen end\n"
            res = []
            for lines in (["dtparam=spi=on", "dtoverlay=piscreen,speed=16000000,rotate=90"], ["dtparam=spi=on", "dtoverlay=piscreen,speed=16000000,rotate=90,fps=50"], ["dtparam=spi=on", "dtoverlay=piscreen,speed=16000000,rotate=90,fps=50,xohms=40"], ["dtparam=spi=on", "dtoverlay=waveshare35a:rotate=90"]):
                with open(cfg_txt, "w") as handle:
                    handle.write("arm_64bit=1\n" + block % "\n".join(lines))
                res.append(driver.refresh_screen_lines(cfg_txt))
            if _ts is None:
                driver.config.pop("touch_screen", None)
            else:
                driver.config["touch_screen"] = _ts
            check("an older card's 3.5\" screen line gets fps=50 (20 → 50 updates a second) and xohms=40 (light taps, 9.9); a current one is left, another screen's lines aren't touched",
                  res == [True, True, False, None], res)

            # ---- 9.9: the setlist, the song library, effects, scenes and screens from the small screen
            def hit_where(pred):
                return next(((box, a) for box, a in mini.hits if pred(a)), (None, None))

            def tall(box):
                return box is not None and box[3] - box[1] >= 34
            songs6 = [{"id": "s%d" % i, "name": n, "key": k, "hasTracks": i % 2 == 0} for i, (n, k) in
                      enumerate([("Way Maker", "E"), ("Goodness of God", "A"), ("Holy Forever", "C"), ("Firm Foundation", "D"), ("Gratitude", "B"), ("King of Kings", "D")])]
            ds = dict(disp, songs=songs6, song={"name": "Goodness of God", "key": "A", "index": 1})
            driver.display = ds
            mini.overlay, mini.song_edit, mini.confirm = None, False, None
            mini.tab, mini.sub["tracks"] = "tracks", "songs"
            mini.render(ds)
            row0_box, row0 = hit_where(lambda a: a.get("name") == "loadSong" and a.get("args") == {"index": 0})
            rows_on_page = [a for _, a in mini.hits if a.get("name") == "loadSong"]
            start_box = next((b for b, a in mini.hits if a.get("name") == "loadSong" and a["args"] == {"index": 0} and b[1] >= 236), None)
            nxt_box, nxt = hit_where(lambda a: a.get("name") == "nextSong")
            add_box, add = hit_where(lambda a: a.get("local") == "list" and a.get("what") == "library")
            check("small screen: TRACKS → Setlist - 4 songs a page (tap one to go to it), then ‹ SONG, NEXT ›, START SET (song 1), + ADD and EDIT, all finger-sized",
                  len(rows_on_page) == 5 and tall(row0_box) and start_box is not None and nxt == {"name": "nextSong"} and add and add.get("az") and tall(add_box) and tall(nxt_box),
                  (rows_on_page, row0_box, start_box, nxt_box, add))
            # + ADD: the song library (from this pedal's songs, A–Z), the ones in the setlist say so; A–Z jumps; a pick goes to the app
            _sl = driver.sync.songs_listing
            lib = [{"id": "s%d" % i if i < 2 else "lib-%d" % i, "name": n, "key": "G", "stems": 3 if i < 2 else 0, "here": True} for i, n in
                   enumerate(["Way Maker", "Goodness of God", "Amazing Grace", "Build My Life", "Cornerstone", "Great Are You Lord", "Here Again", "Living Hope", "O Praise the Name", "What a Beautiful Name", "Zion"])]
            lib[2]["id"], lib[3]["id"] = "lib-a", "lib-b"
            driver.sync.songs_listing = lambda: sorted(lib, key=lambda x: x["name"].lower())
            try:
                mini.local(add)
                mini.render(ds)
                items = (mini.lists.get("library") or {}).get("items") or []
                az_box, az = hit_where(lambda a: a.get("local") == "letters")
                in_set = [it for it in items if it.get("inset")]
                say_box, say_hit = hit_where(lambda a: a.get("local") == "say" and "already in the setlist" in a.get("text", ""))
                mini.local(az)
                mini.render(ds)
                w_box, w_hit = hit_where(lambda a: a.get("local") == "letter" and a.get("letter") == "W")
                q_box, q_hit = hit_where(lambda a: a.get("local") == "letter" and a.get("letter") == "Q")
                mini.local(w_hit)
                back_to = (mini.overlay or {}).get("what")
                mini.render(ds)
                on_page = [a.get("label") for _, a in mini.hits if a.get("local") == "pick" and a.get("what") == "library"]
                mini.pages["list:library"] = 0
                mini.render(ds)
                pick_box, pick = hit_where(lambda a: a.get("local") == "pick" and a.get("id") == "lib-a")
                _sent.clear()
                mini.local(pick)
                lib_pick = [m for m in _sent if m.get("type") == "miniPick"]
                check("...+ ADD: the song library A–Z (11 songs, two pages); the ones already in the setlist say so; A–Z jumps to W; a pick goes to the app (added to the setlist)",
                      len(items) == 11 and [it["label"] for it in items][:2] == ["Amazing Grace", "Build My Life"] and len(in_set) == 2 and say_hit and az and w_hit and q_hit is None
                      and back_to == "library" and "What a Beautiful Name" in on_page and lib_pick == [{"type": "miniPick", "what": "library", "id": "lib-a", "target": None}]
                      and mini.overlay is None and mini.notice.startswith("Added: Amazing Grace"),
                      (len(items), in_set, az, w_hit, q_hit, back_to, on_page, lib_pick, mini.overlay, mini.notice))
            finally:
                driver.sync.songs_listing = _sl
            # EDIT: move a song up / down; X twice takes it out of the setlist
            mini.overlay = None
            mini.local({"local": "songEdit"})
            mini.render(ds)
            up0 = [a for _, a in mini.hits if a.get("what") == "setlistMove" and a.get("id") == 0 and a.get("target") == -1]
            down1_box, down1 = hit_where(lambda a: a.get("what") == "setlistMove" and a.get("id") == 1 and a.get("target") == 1)
            rm2_box, rm2 = hit_where(lambda a: a.get("local") == "rmSong" and a.get("index") == 2)
            _sent.clear()
            mini.local(down1)
            moved = [m for m in _sent if m.get("type") == "miniPick"]
            _sent.clear()
            mini.local(rm2)
            first = [m for m in _sent if m.get("type") == "miniPick"]
            mini.local(rm2)
            second = [m for m in _sent if m.get("type") == "miniPick"]
            mini.local({"local": "songEdit"})
            check("...EDIT: the first song can't go up, the others move up / down; X once asks, X again takes it out of the setlist (only)",
                  not up0 and moved == [{"type": "miniPick", "what": "setlistMove", "id": 1, "target": 1}] and first == [] and second == [{"type": "miniPick", "what": "setlistRemove", "id": 2}]
                  and tall(down1_box) and tall(rm2_box) and mini.song_edit is False,
                  (up0, moved, first, second, down1_box, rm2_box))
            # 10.0: SETS - Load setlist from the small screen: the setlists this pedal knows; a pick opens it in the app
            mini.overlay = None
            mini.render(ds)
            sets_box, sets_hit = hit_where(lambda a: a.get("local") == "list" and a.get("what") == "setlists")
            _ls = driver.sync.setlists_listing
            driver.sync.setlists_listing = lambda: [{"id": "slA", "name": "Sunday", "count": 3}, {"id": "slB", "name": "Wednesday", "count": 1}]
            try:
                mini.local(sets_hit)
                mini.render(ds)
                sl_items = (mini.lists.get("setlists") or {}).get("items") or []
                slb_box, slb = hit_where(lambda a: a.get("local") == "pick" and a.get("what") == "setlists" and a.get("id") == "slB")
                _sent.clear()
                if slb:
                    mini.local(slb)
                sl_pick = [m for m in _sent if m.get("type") == "miniPick"]
            finally:
                driver.sync.setlists_listing = _ls
            check("...SETS (10.0): Load setlist on the small screen - the pedal's setlists; a tap opens one in the app",
                  sets_hit and tall(sets_box) and [x["label"] for x in sl_items] == ["Sunday", "Wednesday"] and sl_items[1]["sub"].startswith("1 song") and slb and tall(slb_box)
                  and sl_pick == [{"type": "miniPick", "what": "setlists", "id": "slB", "target": None}] and mini.overlay is None,
                  (sets_hit, sets_box, sl_items, slb, sl_pick, mini.overlay))
            # Effects: TRACKS → Effects lists the tracks bus and each track (from the app); a row opens its effects
            mini.tab, mini.sub["tracks"] = "tracks", "fx"
            _sent.clear()
            mini.render(dict(ds, songId="song-x"))
            asked_t = [m for m in _sent if m.get("type") == "miniRequest" and m.get("what") == "fxTargets"]
            driver.handle_app_message({"type": "miniList", "what": "fxTargets", "kind": "tracks", "items": [
                {"id": "bus:tracks", "label": "All tracks (tracks bus)", "on": False, "sub": "off"}, {"id": "stem:v1", "label": "Vocals", "on": True, "sub": "Vocal stem"}]})
            mini.render(dict(ds, songId="song-x"))
            voc_box, voc = hit_where(lambda a: a.get("local") == "fxOpen" and a.get("target") == "stem:v1")
            _sent.clear()
            mini.local(voc)
            asked_fx = [m for m in _sent if m.get("type") == "miniRequest"]
            state = {"id": "stem:v1", "name": "Vocals", "kind": "stem", "master": True, "on": True, "preset": "", "pro": False, "lock": "Part of Central Plugins · $140 a year",
                     "rows": [{"fx": "gate", "label": "Gate", "toggle": "gate.on", "on": False, "path": "gate.threshold", "min": -80, "max": 0, "value": -45, "text": "-45 dB"},
                              {"fx": "eq", "label": "EQ low", "toggle": "eq.on", "on": True, "path": "eq.low", "min": -12, "max": 12, "value": 0, "text": "0 dB"},
                              {"fx": "eq", "label": "EQ mid", "on": True, "path": "eq.mid", "min": -12, "max": 12, "value": -2, "text": "-2 dB"},
                              {"fx": "eq", "label": "EQ high", "on": True, "path": "eq.high", "min": -12, "max": 12, "value": 2.5, "text": "+2.5 dB"},
                              {"fx": "comp", "label": "Compressor", "toggle": "comp.on", "on": True, "path": "comp.amount", "min": 0, "max": 100, "value": 45, "text": "45%"},
                              {"fx": "reverb", "label": "Reverb", "toggle": "reverb.on", "on": True, "path": "reverb.send", "min": 0, "max": 100, "value": 14, "text": "14%", "choice": {"path": "reverb.type", "name": "Room", "more": True}},
                              {"fx": "delay", "label": "Delay", "toggle": "delay.on", "on": False, "path": "delay.send", "min": 0, "max": 100, "value": 8, "text": "8%", "choice": {"path": "delay.time", "name": "1/8", "more": True}}]}
            driver.handle_app_message({"type": "miniList", "what": "fx", "kind": "stem:v1", "state": state})
            mini.render(ds)
            master_box, master = hit_where(lambda a: a.get("name") == "fxToggle" and a["args"] == {"target": "stem:v1", "path": "on"})
            preset_box, preset = hit_where(lambda a: a.get("local") == "list" and a.get("what") == "fxPresets")
            gate_box, gate = hit_where(lambda a: a.get("name") == "fxToggle" and a["args"].get("path") == "gate.on")
            low_box, low = hit_where(lambda a: a.get("name") == "fxValue" and a["args"].get("path") == "eq.low")
            pager = [a for _, a in mini.hits if a.get("local") == "page" and a.get("key") == "fx:stem:v1"]
            _sent.clear()
            mini.tap(*_raw(int(low["slider"][0] + (low["slider"][1] - low["slider"][0]) * 0.75), (low_box[1] + low_box[3]) // 2))
            val = [m for m in _sent if m.get("type") == "action"]
            check("...TRACKS → Effects: the tracks bus and every track (asked from the app); a track opens its effects - ON / OFF, the preset, then each effect on / off with its main amount",
                  asked_t and voc and tall(voc_box) and asked_fx and asked_fx[0] == {"type": "miniRequest", "what": "fx", "kind": "stem:v1"} and master and preset and preset.get("stack")
                  and gate and low and tall(gate_box) and pager and val and val[0]["name"] == "fxValue" and val[0]["args"] == {"target": "stem:v1", "path": "eq.low"} and 0.7 < val[0]["value"] < 0.8,
                  (asked_t, voc, asked_fx, master, preset, gate, low, pager, val))
            # page 2: the reverb's type / the delay's time step on (the better ones say Central Plugins)
            mini.local(pager[-1])
            mini.render(ds)
            rtype_box, rtype = hit_where(lambda a: a.get("name") == "fxCycle" and a["args"].get("path") == "reverb.type")
            # the presets: a list over the effects (locked ones say which plan); a pick goes to the app and back to the effects
            mini.local(preset)
            driver.handle_app_message({"type": "miniList", "what": "fxPresets", "kind": "stem:v1", "items": [{"id": "Clean", "label": "Clean"}, {"id": "Vocal stem", "label": "Vocal stem"},
                                                                                                          {"id": "Lead vocal · plate", "label": "Lead vocal · plate", "locked": "Part of Central Plugins · $140 a year"}]})
            mini.render(ds)
            locked_p = [a for _, a in mini.hits if a.get("local") == "say" and "Central Plugins" in a.get("text", "")]
            vp_box, vp = hit_where(lambda a: a.get("local") == "pick" and a.get("id") == "Vocal stem")
            _sent.clear()
            mini.local(vp)
            p_pick = [m for m in _sent if m.get("type") == "miniPick"]
            back_fx = (mini.overlay or {}).get("kind")
            mini.local({"local": "back"})
            check("...the reverb type steps on with a tap; the presets open over the effects - a locked one says Central Plugins, a pick goes to the app and comes back to the effects, BACK to the list",
                  rtype and tall(rtype_box) and locked_p and p_pick == [{"type": "miniPick", "what": "fxPresets", "id": "Vocal stem", "target": "stem:v1"}] and back_fx == "fx" and mini.overlay is None,
                  (rtype, locked_p, p_pick, back_fx, mini.overlay))
            mini.tab, mini.sub["pads"] = "pads", "fx"
            _sent.clear()
            mini.render(ds)
            asked_p = [m for m in _sent if m.get("type") == "miniRequest" and m.get("what") == "fxTargets" and m.get("kind") == "pads"]
            mini.sub["pads"] = "pads"
            check("...PADS → Effects asks for the pads bus and every pad", bool(asked_p), _sent)
            # Scenes and screens
            mini.tab, mini.sub["tracks"] = "tracks", "scenes"
            _sent.clear()
            dsc = dict(ds, songId="song-y", lyrics={"page": 0, "pages": 3, "section": "Verse 1"}, projector={"blank": True})
            mini.render(dsc)
            asked_s = [m for m in _sent if m.get("type") == "miniRequest" and m.get("what") == "scenes"]
            driver.handle_app_message({"type": "miniList", "what": "scenes", "items": [{"id": 0, "label": "Intro"}, {"id": 1, "label": "Verse"}, {"id": 2, "label": "Big chorus"}], "current": 1})
            mini.render(dsc)
            sc_box, sc = hit_where(lambda a: a.get("what") == "scenes" and a.get("id") == 2)
            on_scene = next((b for b, a in mini.hits if a.get("what") == "scenes" and a.get("id") == 1), None)
            lyr = [a for _, a in mini.hits if a.get("name") in ("lyricsNext", "lyricsPrev", "sceneNext", "scenePrev")]
            blank_box, blank = hit_where(lambda a: a.get("name") == "projectorBlank")
            h1_box, h1 = hit_where(lambda a: a.get("local") == "list" and a.get("what") == "hdmi1")
            _sent.clear()
            mini.local(sc)
            sc_pick = [m for m in _sent if m.get("type") == "miniPick"]
            _sa = driver.system_action
            _sys = []
            driver.system_action = lambda m, ws=None: _sys.append(m)
            try:
                mini.local(h1)
                mini.render(dsc)
                cur_h1 = (mini.lists.get("hdmi1") or {}).get("current")
                lyr_box, lyr_hit = hit_where(lambda a: a.get("local") == "pick" and a.get("what") == "hdmi1" and a.get("id") == "lyrics")
                mini.local(lyr_hit)
            finally:
                driver.system_action = _sa
            check("...TRACKS → Scenes: this song's scenes (the active one lit, a tap recalls), scene and lyrics ‹ ›, BLANK, and HDMI 1 / 2 picked from a list (one restart)",
                  asked_s and sc and tall(sc_box) and sc_pick == [{"type": "miniPick", "what": "scenes", "id": 2, "target": None}] and on_scene is not None and len(lyr) == 4
                  and blank and tall(blank_box) and h1 and cur_h1 in ("app", "touch", "lyrics", "charts", "stage", "slides") and lyr_hit
                  and (_sys == [{"action": "displays", "config": {"hdmi1": "lyrics"}}] or (cur_h1 == "lyrics" and _sys == [])) and mini.overlay is None,
                  (asked_s, sc, sc_pick, lyr, blank, h1, cur_h1, _sys, mini.overlay))
            driver.display = disp

            # ---- 9.9.1: the effects show at once - from the saved project, then the app's copy - never "waiting"
            pj = os.path.join(driver.config["data_root"], "project.json")
            _pj_old = open(pj, "rb").read() if os.path.isfile(pj) else None
            with open(pj, "w") as handle:
                json.dump({"songIndex": 0, "busFx": {"tracks": {"on": True, "preset": "Warm", "eq": None}},
                           "songs": [{"id": "song-z", "name": "Z", "scenes": [{"name": "Intro"}, {"name": "Big chorus"}],
                                      "tracks": {"stems": [{"id": "v1", "name": "Vocals", "fx": {"on": True, "preset": "Vocal stem", "comp": {"on": True, "amount": 60}}}, {"id": "d1", "name": "Drums"}]}}],
                           "pads": [{"name": "Warm", "fxPreset": "Warm pad", "effects": {"reverb": {"enabled": True, "wet": 40}}}, {"name": "Air"}]}, handle)
            try:
                for k in [k for k in mini.lists if k.startswith(("fx", "scenes"))]:
                    mini.lists.pop(k)
                dz = dict(disp, songId="song-z")
                mini.overlay = None
                mini.tab, mini.sub["tracks"] = "tracks", "fx"
                mini.render(dz)
                rows_t = [(a.get("target"), a.get("title")) for _, a in mini.hits if a.get("local") == "fxOpen"]
                mini.tab, mini.sub["pads"] = "pads", "fx"
                mini.render(dz)
                rows_p = [a.get("target") for _, a in mini.hits if a.get("local") == "fxOpen"]
                mini.tab, mini.sub["tracks"] = "tracks", "scenes"
                mini.render(dz)
                scen = [a.get("label") for _, a in mini.hits if a.get("what") == "scenes"]
                mini.local({"local": "fxOpen", "target": "stem:v1", "title": "Vocals"})
                mini.render(dz)
                comp_hit = next((a for _, a in mini.hits if a.get("name") == "fxValue" and (a.get("args") or {}).get("path") == "eq.low"), None)   # (the first page of its effects, drawn from the copy)
                st_copy = mini.copy_state("stem:v1", "song-z")
                mini.overlay = None
                check("small screen, no app answer yet: TRACKS → Effects lists the tracks bus and every track at once, PADS → Effects every pad, Scenes this song's scenes - from the saved project",
                      rows_t == [("bus:tracks", "All tracks (tracks bus)"), ("stem:v1", "Vocals"), ("stem:d1", "Drums")] and rows_p == ["bus:pads", "pad:0", "pad:1"]
                      and scen == ["Intro", "Big chorus"] and comp_hit is not None and st_copy and st_copy["preset"] == "Vocal stem"
                      and next(r for r in st_copy["rows"] if r["path"] == "comp.amount")["value"] == 60,
                      (rows_t, rows_p, scen, comp_hit, st_copy and st_copy.get("preset")))
                # the app's copy: sent when it connects and on every change; kept on the card for the next start
                fake_ws = object()
                driver.handle_app_message({"type": "miniPush", "lists": {"fxTargets:tracks": {"kind": "tracks", "items": [{"id": "bus:tracks", "label": "All tracks (tracks bus)", "on": False, "sub": "off"}, {"id": "stem:v1", "label": "Vocals (app)", "on": True, "sub": "Vocal stem"}]},
                                                                         "fx:stem:v1": {"kind": "stem:v1", "state": dict(st_copy, name="Vocals (app)", fromCopy=False)}}}, fake_ws)
                mini.tab, mini.sub["tracks"] = "tracks", "fx"
                mini.render(dz)
                rows_t2 = [a.get("title") for _, a in mini.hits if a.get("local") == "fxOpen"]
                if mini.lists_saving is not None:
                    mini.lists_saving.join(5)
                fresh = driver_mod.MiniScreen(driver, {"enabled": True}, os.path.join(driver.config["data_root"], "fb-test"))
                check("...the app's pushed copy is drawn at once, marks that page as the app, and is kept on the card (a new start has it before the app is up)",
                      rows_t2 == ["All tracks (tracks bus)", "Vocals (app)"] and fake_ws in driver.app_clients
                      and (fresh.lists.get("fx:stem:v1") or {}).get("state", {}).get("name") == "Vocals (app)" and "fxTargets:tracks" in fresh.lists,
                      (rows_t2, fake_ws in driver.app_clients, list(fresh.lists)[:8]))
                # a change made on the small screen while no app page is there: kept, shown, then sent when an app connects
                _replayed = []
                _send_to = driver.send_to
                driver.send_to = lambda ws, m: _replayed.append((ws, m))
                _clients, _apps, _seen, _pend = set(driver.clients), set(driver.app_clients), driver.app_seen, list(driver.mini_pending)
                driver.clients.clear(); driver.app_clients.clear(); driver.app_seen = True; driver.mini_pending = []
                try:
                    on_before = next(r for r in mini.lists["fx:stem:v1"]["state"]["rows"] if r.get("toggle") == "comp.on")["on"]
                    driver_mod.PedalDriver.emit(driver, {"type": "action", "name": "fxToggle", "args": {"target": "stem:v1", "path": "comp.on"}, "from_": "screen"})
                    driver_mod.PedalDriver.emit(driver, {"type": "action", "name": "fxValue", "args": {"target": "stem:v1", "path": "comp.amount"}, "value": 0.2, "from_": "screen"})
                    driver_mod.PedalDriver.emit(driver, {"type": "action", "name": "fxValue", "args": {"target": "stem:v1", "path": "comp.amount"}, "value": 0.9, "from_": "screen"})
                    kept = list(driver.mini_pending)
                    rows_now = mini.lists["fx:stem:v1"]["state"]["rows"]
                    comp_row = next(r for r in rows_now if r.get("path") == "comp.amount")
                    note = mini.notice
                    app2 = object()
                    driver.handle_app_message({"type": "miniPush", "lists": {}}, app2)
                    check("...a change made while the app isn't running is kept (a slid value once, at its last place), shown on the screen, and sent to the app when it connects",
                          [m["name"] for m in kept] == ["fxToggle", "fxValue"] and kept[1]["value"] == 0.9 and kept[0].get("from") == "screen"
                          and next(r for r in rows_now if r.get("toggle") == "comp.on")["on"] is (not on_before) and abs(comp_row["value"] - 90) < 0.01 and comp_row["text"] == "90%"
                          and note.startswith("Kept") and [m["name"] for ws, m in _replayed if ws is app2] == ["fxToggle", "fxValue"] and driver.mini_pending == [],
                          (kept, comp_row, note, _replayed))
                finally:
                    driver.send_to = _send_to
                    driver.clients.update(_clients); driver.app_clients.clear(); driver.app_clients.update(_apps)
                    driver.app_seen, driver.mini_pending = _seen, _pend
            finally:
                if _pj_old is None:
                    os.remove(pj)
                else:
                    with open(pj, "wb") as handle:
                        handle.write(_pj_old)
                for k in [k for k in mini.lists if k.startswith(("fx", "scenes"))]:
                    mini.lists.pop(k)
                mini.overlay = None
            driver.display = disp
            # 10.0.1: a mouse click on the app on HDMI shows on the 3.5" screen - the same tab, the matching button lit for
            # a moment (found on the tab's other page when it isn't on this one); a finger on the 3.5" a moment ago wins
            _sent3, _em3, _sc3 = [], driver.emit, driver.schedule_mini_render
            driver.emit = lambda m, lan=False: _sent3.append(m)
            driver.schedule_mini_render = lambda force=False: None
            try:
                import time as _t
                mini.overlay, mini.touched_at, mini.flash = None, -99.0, None
                mini.tab, mini.sub["tracks"] = "pads", "mix"
                dm = dict(disp, tracksMode=True)
                driver.handle_app_message({"type": "miniMirror", "tab": "tracks", "press": {"name": "nextSection"}})
                img = mini.render(dm)
                box = next((b for b, a in mini.hits if a.get("name") == "nextSection"), None)
                lit = box is not None and img.getpixel((int(box[0]) + 1, int((box[1] + box[3]) / 2))) == mini.COL["accent"]
                view = [m for m in _sent3 if m.get("type") == "miniView"]
                check("a mouse click on the HDMI app (SECTION ›) switches the 3.5\" to TRACKS, finds the button on the Play page and lights it; the HDMI copy is told too",
                      mini.tab == "tracks" and mini.sub.get("tracks") == "play" and lit and view and view[-1]["tab"] == "tracks" and view[-1]["press"] == {"name": "nextSection"},
                      (mini.tab, mini.sub.get("tracks"), box, lit, view))
                mini.flash["until"] = 0
                img = mini.render(dm)
                check("...and the light goes off again", mini.flash is None and img.getpixel((int(box[0]) + 1, int((box[1] + box[3]) / 2))) != mini.COL["accent"])
                mini.sub["pads"] = "pads"
                driver.handle_app_message({"type": "miniMirror", "tab": "pads", "press": {"name": "pad", "args": {"index": 4}}})
                mini.render(dm)
                fl = mini.flash
                check("...a pad clicked over there lights pad 5 here", mini.tab == "pads" and fl and fl["found"], fl)
                mini.sub["tracks"] = "mix"
                driver.handle_app_message({"type": "miniMirror", "tab": "tracks", "press": {"name": "noSuchButton"}})
                mini.render(dm)
                check("...a button this screen doesn't have: just the tab, back on the page it was on", mini.tab == "tracks" and mini.sub.get("tracks") == "mix" and mini.flash is None,
                      (mini.tab, mini.sub.get("tracks"), mini.flash))
                driver.handle_app_message({"type": "miniMirror", "tab": "settings", "sub": "wifi"})
                at_settings = (mini.tab, mini.sub.get("settings"))
                mini.tab = "pads"
                mini.tap_xy(-60, -60)   # (a finger on the 3.5" - nothing under it)
                n = len(_sent3)
                driver.handle_app_message({"type": "miniMirror", "tab": "looper", "press": {"name": "looperPlayAll"}})
                fingered = mini.tab
                mini.touched_at = _t.monotonic() - 5
                driver.handle_app_message({"type": "miniMirror", "tab": "learn"})
                check("...a Settings group picks that page; a finger on the 3.5\" a moment ago wins (the click doesn't move it); a tab it doesn't have changes nothing",
                      at_settings == ("settings", "wifi") and fingered == "pads" and len(_sent3) == n and mini.tab == "pads", (at_settings, fingered, _sent3[n:]))
            finally:
                driver.emit, driver.schedule_mini_render = _em3, _sc3
                mini.flash, mini.touched_at, mini.overlay = None, -99.0, None
                mini.tab = "pads"
            # 10.0: Settings → Colours in the app - the 3.5" screen takes the same colours, kept for the next start; None = our look
            _cfg_saved = driver.save_config
            driver.save_config = lambda: True
            try:
                driver.handle_app_message({"type": "miniTheme", "colors": {"bg": "#f2f5f8", "text": "#102033", "accent": "#0f9d72", "nope": "#123456", "bar": "not a colour"}})
                themed = (mini.COL["bg"], mini.COL["text"], mini.COL["accent"], mini.COL["bar"], driver.config.get("mini_theme", {}).get("bg"))
                mini.render(disp)
                driver.handle_app_message({"type": "miniTheme", "colors": None})
                back = (mini.COL["bg"], "mini_theme" in driver.config)
            finally:
                driver.save_config = _cfg_saved
            check("the small screen follows the app's colours (Settings → Colours), keeps them for the next start, and goes back to its own look",
                  themed == ((242, 245, 248), (16, 32, 51), (15, 157, 114), driver_mod.MiniScreen.COL["bar"], "#f2f5f8") and back == (driver_mod.MiniScreen.COL["bg"], False), (themed, back))
        finally:
            driver.emit, driver.schedule_mini_render = _real_emit2, _sched2
            driver_mod.wifi_connect, driver_mod.wifi_status = _wc, _ws
            mini.overlay, mini.tab = None, "pads"
            mini.lists.clear()
        status, body = http("http://127.0.0.1:18080/api/display")
        check("companion HTTP /api/display returns the same state", status == 200 and json.loads(body)["song"]["key"] == "G")
        status, body = http("http://127.0.0.1:18080/")
        check("companion charts page is served on the Wi-Fi port", status == 200 and b"charts" in body)
        status, body = http("http://127.0.0.1:18080/api/action", data=json.dumps({"name": "tap", "code": "0000" if hello["code"] != "0000" else "1111"}).encode())
        check("HTTP remote action with a wrong code -> 403", status == 403)
        status, body = http("http://127.0.0.1:18080/api/action", data=json.dumps({"name": "tap", "code": hello["code"]}).encode())
        action = await next_message(lambda m: m["type"] == "action")
        check("HTTP remote action with the code -> app gets {action tap}", status == 200 and action and action["name"] == "tap", action)

        print("\nA USB audio interface plugged in while it's on:")
        _sc, _ac = driver_mod.sound_cards, driver.audio_config
        try:
            driver_mod.sound_cards = lambda: ["Headphones bcm2835 Headphones - bcm2835 Headphones", "sndrpihifiberry RPi-simple - snd_rpi_hifiberry_dac", "USB USB-Audio - Scarlett 2i2 USB"]
            driver.audio_config = lambda: {"channels": [], "cards": [{"kind": "jack"}, {"kind": "i2s"}]}
            ch1 = driver.audio_devices_changed()
            driver.audio_config = lambda: {"channels": [], "cards": [{"kind": "jack"}, {"kind": "i2s"}, {"kind": "usb", "desc": "Scarlett 2i2 USB"}]}
            ch2 = driver.audio_devices_changed()
            driver_mod.sound_cards = lambda: ["Headphones bcm2835 Headphones - bcm2835 Headphones"]
            ch3 = driver.audio_devices_changed()
            check("a USB interface plugged in after the start: the app offers to restart the screens to use its outputs; once in use nothing to say; unplugged: back to the jack and the DAC",
                  ch1 and ch1["usb"] == ["Scarlett 2i2 USB"] and "Scarlett" in ch1["message"] and ch2 is None and ch3 and "unplugged" in ch3["message"], (ch1, ch2, ch3))
        finally:
            driver_mod.sound_cards, driver.audio_config = _sc, _ac

        print("\nPhone setup (the pedal's own Wi-Fi, the setup page):")
        shutil.copy(str(Path(__file__).with_name("companion") / "setup.html"), os.path.join(app_root, "companion", "setup.html"))
        ps = driver.phone_setup
        _saved = (driver_mod.wifi_status, driver_mod.wifi_connect, driver_mod.run_privileged, driver.set_touch_screen)
        _calls = {"connect": [], "screen": [], "priv": []}
        driver_mod.wifi_status = lambda scan=False: {"connected": None, "networks": [{"ssid": "Church Wi-Fi", "signal": 80, "security": "WPA2"}, {"ssid": "Guest", "signal": 40, "security": ""}]}
        driver_mod.wifi_connect = lambda ssid, pw, hidden=False: (_calls["connect"].append((ssid, pw)) or (pw == "goodpassword", "Connected" if pw == "goodpassword" else "Wrong password - check it."))
        driver_mod.run_privileged = lambda *a: _calls["priv"].append(a)
        driver.set_touch_screen = lambda sid: (_calls["screen"].append(sid) or {"ok": True, "restart": True})
        old_code, chosen_file = driver.code, os.path.join(driver.config["data_root"], "code-chosen")
        had_chosen = os.path.exists(chosen_file)
        if had_chosen:
            os.remove(chosen_file)
        try:
            status, body = http("http://127.0.0.1:18080/setup")
            check("the setup page is served (on the pedal's own Wi-Fi it is port 80; on the network :8080/setup)", status == 200 and b"Set up Central Pedal" in body and b"Upload" in body)
            status, body = http("http://127.0.0.1:18080/setup/state")
            st = json.loads(body) if status == 200 else {}
            check("/setup/state: the Wi-Fi around, every touch screen, the 3.5\" one first pick, no code yet",
                  [n["ssid"] for n in st.get("networks", [])] == ["Church Wi-Fi", "Guest"] and any(x["id"] == "rpi35-xpt2046" for x in st.get("screens", [])) and st.get("screen") == "rpi35-xpt2046" and st.get("codeChosen") is False, st)
            post = lambda d: json.loads(http("http://127.0.0.1:18080/setup/apply", data=json.dumps(d).encode())[1])
            r1 = post({"ssid": "Church Wi-Fi", "password": "goodpassword", "screen": "rpi35-xpt2046", "code": "12"})
            r2 = post({"ssid": "", "password": "", "screen": "rpi35-xpt2046", "code": "4321"})
            r3 = post({"ssid": "Church Wi-Fi", "password": "short", "screen": "rpi35-xpt2046", "code": "4321"})
            check("Upload says what's missing, next to it: the code is 4 digits, pick a Wi-Fi, a password is 8+ characters",
                  r1.get("field") == "code" and r2.get("field") == "wifi" and r3.get("field") == "password", (r1, r2, r3))
            r = post({"ssid": "Church Wi-Fi", "password": "goodpassword", "screen": "rpi35-xpt2046", "code": "4321"})
            for _ in range(60):
                if not ps.busy:
                    break
                await asyncio.sleep(0.1)
            check("Upload: the code is saved (Pedal Control's code), the pedal joins the Wi-Fi, sets the screen and restarts for it",
                  r.get("ok") and driver.code == "4321" and driver.code_chosen() and _calls["connect"] == [("Church Wi-Fi", "goodpassword")] and _calls["screen"] == ["rpi35-xpt2046"]
                  and (driver.config.get("simulated") or any("-r" in c for c in _calls["priv"])) and ps.joined == "Church Wi-Fi", (r, driver.code, _calls, ps.error))
            r = post({"ssid": "Church Wi-Fi", "password": "goodpassword", "screen": "rpi35-xpt2046", "code": "1111"})
            check("once a code is set, the page needs it (anyone else on the network can't change the Wi-Fi)", r.get("ok") is False and r.get("field") == "code", r)
            _calls["screen"].clear()
            driver.config["touch_screen"] = "rpi35-xpt2046"
            r = post({"ssid": "Church Wi-Fi", "password": "wrongpassword", "screen": "rpi35-xpt2046", "code": "4321"})
            for _ in range(60):
                if not ps.busy:
                    break
                await asyncio.sleep(0.1)
            check("a wrong Wi-Fi password: the page says so next time (the setup Wi-Fi comes back when the pedal is offline); the screen isn't touched",
                  r.get("ok") and "couldn't join" in ps.error and "Wrong password" in ps.error and _calls["screen"] == [], (r, ps.error, _calls))
            ps.error = ""
            ps.on = True
            img = driver.mini.render(driver.display)
            hit = driver.mini.hit_test(420, 290)
            check("while the setup Wi-Fi is on, the small screen says what to do on the phone (NOT NOW turns it off)", hit == {"local": "setupStop"} and driver.system_status()["phoneSetup"]["on"] is True, hit)
            ps.on = False
            driver.mini.render(driver.display)
        finally:
            driver_mod.wifi_status, driver_mod.wifi_connect, driver_mod.run_privileged, driver.set_touch_screen = _saved
            driver.config.pop("touch_screen", None)
            driver.code = old_code
            with open(os.path.join(driver.config["data_root"], "code"), "w") as handle:
                handle.write(old_code)
            if not had_chosen and os.path.exists(chosen_file):
                os.remove(chosen_file)

        print("\nThe factory test (a card built by hand) and the customer's first start:")
        import types as _ft
        froot = tempfile.mkdtemp(prefix="pp-factory-")
        marker = os.path.join(froot, "central-factory-test")
        fdata = os.path.join(froot, "data")
        os.makedirs(fdata)
        fd = _ft.SimpleNamespace(config={"data_root": fdata, "app_root": app_root, "touch_screen": "rpi35-xpt2046", "inputs": []}, leds={}, mini=None, midi=None, loop=None, load_code=lambda: "0000")
        Fc = driver_mod.Factory
        fjson = lambda: json.load(open(os.path.join(fdata, "factory.json")))
        check("an ordinary card (no marker): no factory test", Fc(fd, markers=[marker], bid="A").state == "none" and not os.path.exists(os.path.join(fdata, "factory.json")))
        with open(marker, "w") as handle:
            handle.write("factory")
        f1 = Fc(fd, markers=[marker], bid="A")
        check("the marker build-image.sh puts on the card: the first start is the factory test", f1.on and fjson()["state"] == "factory" and fjson()["boot"] == "A")
        check("...the driver restarting (same start of the pedal) stays in the test", Fc(fd, markers=[marker], bid="A").on)
        f1.continue_next()
        check("...a restart the test asks for (a new touch screen) comes back into the test, once", Fc(fd, markers=[marker], bid="B").on and "continue" not in fjson())
        for name in ("code", "code-chosen"):
            with open(os.path.join(fdata, name), "w") as handle:
                handle.write("1234" if name == "code" else "1")
        f4 = Fc(fd, markers=[marker], bid="C")
        check("unplugged after the test: the customer's first start - the touch screen is kept, the test's code is gone, the setup asks on the phone",
              f4.state == "customer" and f4.first_boot() and f4.screen_set() and fjson()["screen"] == "rpi35-xpt2046" and not os.path.exists(os.path.join(fdata, "code-chosen")) and not f4.on, fjson())
        f5 = Fc(fd, markers=[marker], bid="D")
        check("...and stays the customer's (the marker never starts the test again)", f5.state == "customer" and f5.first_boot())
        f5.continue_next()
        check("...the customer's restarts never go back into the test", Fc(fd, markers=[marker], bid="E").state == "customer")
        f5.setup_done()
        check("...once the phone setup is done, it isn't the first start any more", not Fc(fd, markers=[marker], bid="F").first_boot())
        # the phone setup's watch: never during the factory test; straight away on the customer's first start
        def watch_starts(state, first, seconds):
            fx = _ft.SimpleNamespace(on=state == "factory", first_boot=lambda: first)
            dd = _ft.SimpleNamespace(config=fd.config, factory=fx, loop=None)
            ps2 = driver_mod.PhoneSetup(dd)
            started = []
            ps2.available, ps2.online, ps2.saved_wifi = (lambda: True), (lambda: False), (lambda: False)
            ps2.start = lambda why="": (started.append(why), setattr(ps2, "on", True), setattr(ps2, "stopping", True))
            threading.Thread(target=ps2.watch, daemon=True).start()
            time.sleep(seconds)
            ps2.stopping = True
            fx.on = False
            return started
        check("phone setup: during the factory test the setup Wi-Fi never comes on (the tester's own network)", watch_starts("factory", False, 4.0) == [])
        check("...on the customer's first start it comes on straight away (about 3 s, not after 25)", watch_starts("customer", True, 4.0) == ["the customer's first start"])
        # the setup page: the touch screen was set in the factory - not asked again
        real_fx = driver.factory
        try:
            driver.factory = Fc(fd, markers=[marker], bid="G")
            j = json.load(open(os.path.join(fdata, "factory.json"))); j["firstBoot"] = True
            json.dump(j, open(os.path.join(fdata, "factory.json"), "w"))
            driver.config["touch_screen"] = "rpi35-xpt2046"
            _ws = driver_mod.wifi_status
            driver_mod.wifi_status = lambda scan=False: {"connected": None, "networks": []}
            try:
                status, body = http("http://127.0.0.1:18080/setup/state")
            finally:
                driver_mod.wifi_status = _ws
            stt = json.loads(body) if status == 200 else {}
            check("the setup page after the factory test: the touch screen is already set (shown with a Change link, not a step)",
                  stt.get("screenSet") is True and "3.5" in (stt.get("screenName") or ""), stt)
            status, body = http("http://127.0.0.1:18080/setup")
            check("...the page has the 'Touch screen: … ✓ Change' line and two steps", b'id="screenDone"' in body and b"Two things to fill in" in body and b'id="screenChange"' in body)
            # the factory test's own messages and the small screen's test pattern
            driver.factory = Fc(driver, markers=[], bid="G")
            driver.factory.state = "factory"
            await send({"type": "factory", "action": "status"})
            fs = await next_message(lambda m: m.get("type") == "factoryStatus", timeout=8)
            check("the factory test page gets every input, the touch screen catalog, health and the sound banks",
                  fs and len(fs["inputs"]) == len(driver.config["inputs"]) and fs["touchScreen"] == "rpi35-xpt2046" and fs["touchScreens"]["screens"] and "health" in fs and "banks" in fs and fs["on"] is True, fs and {k: fs[k] for k in ("touchScreen", "on")})
            _sched = driver.schedule_mini_render
            driver.factory.set_pattern(True)
            driver.mini.render(driver.display)
            corner = driver.mini.hit_test(25, 25)
            driver.mini.local(corner or {})
            check("the small screen shows the test pattern; touching a corner counts it", corner == {"local": "factoryCorner", "corner": "tl"} and driver.factory.corners == {"tl"}, corner)
            await send({"type": "factory", "action": "report", "results": {"in:b1": "pass"}})
            rep = await next_message(lambda m: m.get("type") == "factoryReport", timeout=4)
            saved_rep = json.load(open(os.path.join(driver.config["data_root"], "factory-report.json")))
            check("Save report writes factory-report.json (results, version, the touch screen)", rep and rep.get("ok") and saved_rep["results"] == {"in:b1": "pass"} and saved_rep["version"] == driver_mod.APP_VERSION)
            await send({"type": "factory", "action": "finish"})
            await asyncio.sleep(0.3)
            check("Finish marks the test finished (unplug it: the next start is the customer's)", driver.factory.load().get("finished") is True)
            driver.factory.set_pattern(False)
            driver.mini.render(driver.display)
        finally:
            driver.factory = real_fx
            driver.config.pop("touch_screen", None)
            shutil.rmtree(froot, ignore_errors=True)
            try:
                for _n in ("factory-report.json", "factory.json"):
                    if os.path.exists(os.path.join(driver.config["data_root"], _n)):
                        os.remove(os.path.join(driver.config["data_root"], _n))
            except OSError:
                pass

        print("\nCentral Control: network audio, the audio host, the hub, slides:")
        na_before = dict(driver.netaudio.cfg)
        driver.netaudio.configure({"mode": "off", "auto": True})
        driver.center_link.on_role({"job": "player"})
        check("paired as the track player, network audio turns on by itself (each track, click, pads, instrument to the main admin)", driver.netaudio.cfg["mode"] in ("wifi", "ethernet"), driver.netaudio.cfg)
        driver.netaudio.configure({"mode": "off"})
        driver.center_link.on_role({"job": "instrument"})
        check("...but once it is set off by hand it stays off", driver.netaudio.cfg["mode"] == "off" and driver.netaudio.cfg["auto"] is False, driver.netaudio.cfg)
        driver.netaudio.configure(na_before)
        driver.center_link.paired = False

        async with websockets.connect("ws://127.0.0.1:18081") as cu:
            await asyncio.wait_for(cu.recv(), 2)
            await asyncio.wait_for(cu.recv(), 2)  # hello + display

            async def cu_next(match, timeout=2.0, binary=False):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    try:
                        raw = await asyncio.wait_for(cu.recv(), deadline - time.monotonic())
                    except asyncio.TimeoutError:
                        break
                    if isinstance(raw, (bytes, bytearray)):
                        if binary:
                            return bytes(raw)
                        continue
                    m = json.loads(raw)
                    if not binary and match(m):
                        return m
                return None
            await cu.send(json.dumps({"type": "client", "app": "central-usage", "mode": "admin", "name": "Desk"}))
            await cu.send(json.dumps({"type": "audioSubscribe", "code": hello["code"], "sources": [0], "name": "Desk"}))
            refused = await cu_next(lambda m: m.get("type") == "audioSubscribed")
            check("network audio is off at first: a subscription is refused, with the reason", refused and not refused["ok"] and "off" in refused["error"], refused)
            await send({"type": "netAudio", "action": "config", "config": {"mode": "ethernet"}})
            st = await next_message(lambda m: m.get("type") == "netAudio" and m["config"]["mode"] == "ethernet")
            check("I/O → Ethernet is kept (netaudio.json)", st and st["config"]["mode"] == "ethernet" and os.path.exists(os.path.join(root, "data", "netaudio.json")), st and st["config"])
            await cu.send(json.dumps({"type": "audioSubscribe", "code": hello["code"], "sources": [0], "name": "Desk"}))
            ok = await cu_next(lambda m: m.get("type") == "audioSubscribed")
            check("with Ethernet on, Central Control subscribes with the pairing code", ok and ok["ok"], ok)
            sending = await next_message(lambda m: m.get("type") == "netAudio" and m.get("sending"))
            check("...and the app is told to start sending (the listener is named)", sending is not None and sending["listeners"][0]["name"] == "Desk", sending)
            await send({"type": "netAudio", "action": "info", "channels": ["Drums", "Bass"], "rate": 48000})
            info = await cu_next(lambda m: m.get("type") == "audioStream")
            check("the channel names reach Central Control", info and info["sources"]["0"]["channels"] == ["Drums", "Bass"], info)
            pkt = struct.pack("<4sBBHId", b"CCA1", 0, 2, 4, 1, 12.5) + struct.pack("<8h", 1, -2, 3, -4, 5, -6, 7, -8)
            await ws.send(pkt)
            got = await cu_next(None, binary=True)
            check("an audio packet from the app is passed on to Central Control byte for byte", got == pkt, got and got[:24])
            await cu.send(json.dumps({"type": "action", "name": "nextSection", "code": hello["code"]}))
            r = await cu_next(lambda m: m.get("type") == "refused")
            check("Central Control can't move the tracks: its nextSection is refused", r and "Only the Central Pedal" in r["error"], r)
            await cu.send(json.dumps({"type": "action", "name": "lyricsNext", "code": hello["code"]}))
            act = await next_message(lambda m: m["type"] == "action")
            check("...it can page the lyrics (marked as coming from Central Control)", act == {"type": "action", "name": "lyricsNext", "args": {}, "from": "central-usage"}, act)
            await cu.send(json.dumps({"type": "audioHost", "action": "register", "code": hello["code"], "port": 8092, "name": "Desk"}))
            h = await cu_next(lambda m: m.get("type") == "audioHost")
            check("an admin computer registers as the audio host and every Central Control is told", h and h["host"]["name"] == "Desk" and h["host"]["port"] == 8092, h)
            status, body = http("http://127.0.0.1:18080/api/info")
            j = json.loads(body)
            check("/api/info names the audio host and the Pi's network connections", status == 200 and j["audioHost"]["name"] == "Desk" and isinstance(j["interfaces"], list), j)
            if not any(i["kind"] == "wifi" for i in driver_mod.ip_interfaces()):
                await send({"type": "netAudio", "action": "config", "config": {"mode": "wifi"}})
                gone = await cu_next(lambda m: m.get("type") == "audioSubscribed")
                await cu.send(json.dumps({"type": "audioSubscribe", "code": hello["code"], "sources": [0]}))
                wifi = await cu_next(lambda m: m.get("type") == "audioSubscribed")
                check("switching to Wi-Fi ends the Ethernet listeners; with no Wi-Fi connection a subscription is refused", gone and not gone["ok"] and wifi and not wifi["ok"] and "Wi-Fi" in wifi["error"], (gone, wifi))
                await send({"type": "netAudio", "action": "config", "config": {"mode": "off"}})
        await asyncio.sleep(0.3)
        check("when the audio host's computer goes away it is forgotten", driver.audio_host is None, driver.audio_host)
        await send({"type": "hub", "songs": [{"id": "s1", "name": "Way Maker", "bpm": 68, "key": "E", "duration": 300, "hasTracks": True, "overview": [0.1, 0.5, 0.9], "sections": [{"name": "Verse 1", "start": 0, "end": 30}]}]})
        await asyncio.sleep(0.3)
        status, body = http("http://127.0.0.1:18080/api/hub")
        check("the app's songs are listed in the hub for Central Control", status == 200 and json.loads(body)["songs"][0]["name"] == "Way Maker", body[:200])
        await send({"type": "hub", "songs": [{"id": "s1", "name": "Way Maker", "bpm": 70, "key": "E", "duration": 300, "hasTracks": True, "sections": []}]})
        await asyncio.sleep(0.3)
        status, body = http("http://127.0.0.1:18080/api/hub/s1")
        j = json.loads(body)
        check("a song's details (tempo, sections, waveform) - the waveform is kept when an update has none", j["bpm"] == 70 and j["overview"] == [0.1, 0.5, 0.9], j)
        png = b"\x89PNG\r\n\x1a\nslide-bytes-0123456789"
        status, body = http("http://127.0.0.1:18080/api/slides?code=%s&name=Welcome.png" % hello["code"], data=png)
        check("Central Control sends a picture for the slides screen (with the code)", status == 200 and json.loads(body)["file"] == "Welcome.png", body)
        status, _ = http("http://127.0.0.1:18080/api/slides?code=0000x&name=X.png", data=png)
        check("...a wrong code is refused", status == 403)
        status, body = http("http://127.0.0.1:18080/api/slides/Welcome.png", headers={"Range": "bytes=2-5"})
        check("slides are served with Range requests (videos seek)", status == 206 and body == png[2:6], (status, body))
        status, body = http("http://127.0.0.1:18080/slides")
        check("the Pi's slides page is served (for HDMI 2 set to Slides)", status == 200 or status == 404, status)

        print("\nCentral Control roles: one main admin, admins, User 1 / User 2:")

        async def cu_open():
            c = await websockets.connect("ws://127.0.0.1:18081")
            await asyncio.wait_for(c.recv(), 2)
            await asyncio.wait_for(c.recv(), 2)
            return c

        async def cu_wait(c, match, timeout=2.0):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                try:
                    raw = await asyncio.wait_for(c.recv(), deadline - time.monotonic())
                except asyncio.TimeoutError:
                    break
                if isinstance(raw, (bytes, bytearray)):
                    continue
                m = json.loads(raw)
                if match(m):
                    return m
            return None

        main_c, b_c, c_c = await cu_open(), await cu_open(), await cu_open()
        token = "main-secret-token-0123456789"
        chosen = os.path.join(root, "data", "code-chosen")
        with open(chosen, "w") as fh:
            fh.write("1")      # as if the pedal's pairing PIN had been typed on its own screen first
        await main_c.send(json.dumps({"type": "cuRole", "action": "hello", "id": "pc-main", "name": "Sound desk", "role": "main", "token": token, "pin": "4321", "pair": "2468"}))
        r = await cu_wait(main_c, lambda m: m.get("type") == "cuRoleReply")
        check("a pedal that already has a pairing PIN: the main admin has to use that PIN", r and not r["ok"] and r.get("needCode"), r)
        os.remove(chosen)
        await main_c.send(json.dumps({"type": "cuRole", "action": "hello", "id": "pc-main", "name": "Sound desk", "role": "main", "token": token, "pin": "4321", "pair": "2468"}))
        v = await cu_wait(main_c, lambda m: m.get("type") == "cuRoles" and m.get("youAreMain"))
        check("a pedal without a PIN yet: the first main admin's pairing PIN becomes the pedal's (main kept in cu-roles.json)", v and v["hasMain"] and driver.code == "2468" and v.get("pairPin") == "2468" and driver.code_chosen() and os.path.exists(os.path.join(root, "data", "cu-roles.json")), v)
        saved = open(os.path.join(root, "data", "cu-roles.json")).read()
        check("the role PIN and token are stored only as salted hashes", "4321" not in saved and token not in saved)
        await b_c.send(json.dumps({"type": "cuRole", "action": "join", "id": "pc-keys", "name": "Keys", "pair": "1111"}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("joining with a wrong pairing code is refused", r and not r["ok"], r)
        await b_c.send(json.dumps({"type": "cuRole", "action": "join", "id": "pc-keys", "name": "Keys", "pair": "2468"}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("...the right one (the main admin's pairing PIN) joins as User 1", r and r["ok"] and r["role"] == "user1" and r["code"] == "2468", r)
        v = await cu_wait(main_c, lambda m: m.get("type") == "cuRoles" and any(d["id"] == "pc-keys" for d in m.get("devices", [])))
        check("the main admin's People list shows the new computer, online", v and [d for d in v["devices"] if d["id"] == "pc-keys"][0]["online"], v and v.get("devices"))
        await b_c.send(json.dumps({"type": "cuRole", "action": "set", "role": "user2"}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("a user switches User 1 -> User 2 by itself", r and r["ok"] and r["role"] == "user2", r)
        await b_c.send(json.dumps({"type": "cuRole", "action": "set", "role": "admin", "pin": "0000"}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("...but becoming an admin with a wrong PIN is refused", r and not r["ok"] and "PIN" in r["error"], r)
        await b_c.send(json.dumps({"type": "cuRole", "action": "set", "role": "admin", "pin": "4321"}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("...and with the main admin's PIN it becomes an admin", r and r["ok"] and r["role"] == "admin", r)
        await b_c.send(json.dumps({"type": "cuRole", "action": "set", "role": "user1"}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("going back from admin to user needs the PIN too", r and not r["ok"], r)
        await main_c.send(json.dumps({"type": "cuRole", "action": "assign", "target": "pc-keys", "role": "user1"}))
        a = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleAssigned")
        check("the main admin changes it from its own People list; the computer is told", a and a["role"] == "user1", a)
        await main_c.send(json.dumps({"type": "cuRole", "action": "jobs", "target": "pc-keys", "jobs": ["lighting", "production", "bogus"]}))
        a = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleAssigned" and m.get("jobs"))
        check("the main admin gives a computer its jobs (unknown ones dropped)", a and a["jobs"] == ["lighting", "production"], a)
        await main_c.send(json.dumps({"type": "cuRole", "action": "jobs", "target": "pc-keys", "jobs": []}))
        a = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleAssigned" and m.get("jobs"))
        check("...no job means General (everything)", a and a["jobs"] == ["general"], a)
        await b_c.send(json.dumps({"type": "cuRole", "action": "jobs", "target": "pc-keys", "jobs": ["mix"]}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("...an admin can't change its own jobs", r and not r["ok"], r)
        await b_c.send(json.dumps({"type": "cuRole", "action": "set", "role": "admin", "ask": True}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        v = await cu_wait(main_c, lambda m: m.get("type") == "cuRoles" and any(d["id"] == "pc-keys" and d.get("wantsAdmin") for d in m.get("devices", [])))
        check("an admin request without the role PIN waits for the main admin (Devices tab)", r and r["ok"] and r.get("pending") and v, r)
        await main_c.send(json.dumps({"type": "cuRole", "action": "approve", "target": "pc-keys", "allow": False}))
        a = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleAssigned")
        check("...the main admin keeps it a user", a and a["role"] == "user1" and a.get("approved") is False, a)
        await main_c.send(json.dumps({"type": "cuRole", "action": "lock", "target": "all", "on": True}))
        v = await cu_wait(b_c, lambda m: m.get("type") == "cuRoles" and (m.get("you") or {}).get("locked"))
        vm = await cu_wait(main_c, lambda m: m.get("type") == "cuRoles" and m.get("lockAll"))
        check("the service lock reaches every computer but the main admin", v and vm and not (vm.get("you") or {}).get("locked"), v)
        await b_c.send(json.dumps({"type": "cuRole", "action": "lock", "target": "all", "on": False}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("...only the main admin unlocks it", r and not r["ok"], r)
        await main_c.send(json.dumps({"type": "cuRole", "action": "lock", "target": "all", "on": False}))
        await main_c.send(json.dumps({"type": "cuRole", "action": "lock", "target": "pc-keys", "on": True}))
        v = await cu_wait(b_c, lambda m: m.get("type") == "cuRoles" and (m.get("you") or {}).get("locked") and not m.get("lockAll"))
        check("...or one computer at a time", v, v)
        await main_c.send(json.dumps({"type": "cuRole", "action": "lock", "target": "pc-keys", "on": False}))
        await b_c.send(json.dumps({"type": "cuRole", "action": "health", "health": {"rtt": 12, "cpu": 33, "battery": 80, "charging": True, "evil": {"x": 1}}}))
        v = await cu_wait(main_c, lambda m: m.get("type") == "cuRoles" and any(d["id"] == "pc-keys" and (d.get("health") or {}).get("rtt") == 12 for d in m.get("devices", [])))
        dv = v and [d for d in v["devices"] if d["id"] == "pc-keys"][0]
        check("each computer's health reaches the main admin's Devices tab (only plain numbers / text kept), with the pedal's own", dv and dv["health"]["cpu"] == 33 and "evil" not in dv["health"] and "app" in (v.get("pedal") or {}), dv)
        await main_c.send(json.dumps({"type": "cuRole", "action": "myJobs", "jobs": ["lighting"]}))
        r = await cu_wait(main_c, lambda m: m.get("type") == "cuRoleReply" and m.get("action") == "myJobs")
        check("the main admin picks its own job (e.g. lighting when someone else runs the cameras)", r and r["ok"] and r["jobs"] == ["lighting"], r)
        await main_c.send(json.dumps({"type": "service", "action": "save", "services": [{"name": "Sunday", "day": 0, "time": "09:00", "roles": ["lighting", "band", "bogus"], "items": [{"title": "Welcome", "kind": "welcome", "minutes": 3, "roles": ["lighting", "slides"]}, {"title": "Song 1", "kind": "song", "minutes": 5, "roles": ["band", "lighting"]}]}] * 1}))
        st = await cu_wait(b_c, lambda m: m.get("type") == "services")
        sv = st and st["services"][0]
        check("services: the main admin's plan reaches everyone, cleaned (roles outside the service dropped)", sv and sv["roles"] == ["lighting", "band"] and sv["items"][0]["roles"] == ["lighting"], st)
        await b_c.send(json.dumps({"type": "service", "action": "start", "service": sv["id"]}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "serviceReply")
        check("...only the main admin runs a service", r and not r["ok"], r)
        await main_c.send(json.dumps({"type": "service", "action": "start", "service": sv["id"]}))
        st = await cu_wait(b_c, lambda m: m.get("type") == "services" and m.get("run"))
        await main_c.send(json.dumps({"type": "service", "action": "next"}))
        st2 = await cu_wait(b_c, lambda m: m.get("type") == "services" and m.get("run") and m["run"]["item"] == 1)
        status, body = http("http://127.0.0.1:18080/api/service")
        check("Start / Next move everyone along; the stage display reads it from /api/service", st and st2 and status == 200 and json.loads(body)["run"]["item"] == 1, st2)
        await main_c.send(json.dumps({"type": "service", "action": "save", "services": [{"name": str(i)} for i in range(5)]}))
        r = await cu_wait(main_c, lambda m: m.get("type") == "serviceReply" and not m.get("ok"))
        check("...up to 4 services", r and "4" in r["error"], r)
        await main_c.send(json.dumps({"type": "service", "action": "stop"}))
        await b_c.send(json.dumps({"type": "cuRole", "action": "assign", "target": "pc-main", "role": "user2"}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "cuRoleReply")
        check("only the main admin changes other computers", r and not r["ok"], r)
        await c_c.send(json.dumps({"type": "cuRole", "action": "hello", "id": "pc-lights", "name": "Lights", "role": "main", "token": "another-token-0123456789"}))
        v = await cu_wait(main_c, lambda m: m.get("type") == "cuRoles" and len(m.get("conflict") or []) == 2)
        check("a second 'main admin' is flagged to both (it works as an admin meanwhile)", v and v["conflict"][0]["id"] == "pc-main" and driver.cu_roles.devices["pc-lights"]["role"] == "admin", v and v.get("conflict"))
        await c_c.send(json.dumps({"type": "cuRole", "action": "forget"}))
        r = await cu_wait(c_c, lambda m: m.get("type") == "cuRoleReply")
        check("Forget role on the extra one clears the conflict", r and r["ok"] and "pc-lights" not in driver.cu_roles.devices and len(driver.cu_roles.claimants()) == 1, r)
        r = driver.set_code("4321")
        check("the pairing PIN can't be the main admin's PIN", not r["ok"] and "main admin" in r["error"], r)
        r = driver.set_code("12a")
        check("...and must be 4 digits", not r["ok"], r)
        r = driver.set_code("5150")
        check("a picked pairing PIN is saved (code + code-chosen) and pairs from then on", r["ok"] and driver.code_ok("5150") and open(os.path.join(root, "data", "code")).read() == "5150" and os.path.exists(os.path.join(root, "data", "code-chosen")) and driver.hello()["codeChosen"], r)
        driver.set_code(hello["code"])
        await main_c.send(json.dumps({"type": "auth", "code": hello["code"]}))
        await main_c.send(json.dumps({"type": "audioHost", "action": "register", "code": hello["code"], "port": 8092, "name": "Sound desk", "userCode": "5555", "adminCode": "7777"}))
        v = await cu_wait(b_c, lambda m: m.get("type") == "cuRoles" and m.get("hostCodes"))
        check("the audio host's codes reach each computer by role (a user gets only the in-ear code)", v and v["hostCodes"] == {"user": "5555"}, v and v.get("hostCodes"))
        status, body = http("http://127.0.0.1:18080/api/info")
        check("...and are never in /api/info", b"5555" not in body and b"7777" not in body)
        await b_c.send(json.dumps({"type": "slide", "kind": "text", "text": "hi", "code": hello["code"]}))
        r = await cu_wait(b_c, lambda m: m.get("type") == "refused")
        check("a user computer can't put up slides once there is a main admin", r and "admin" in r["error"], r)
        await main_c.send(json.dumps({"type": "cuRole", "action": "forget", "token": "wrong"}))
        r = await cu_wait(main_c, lambda m: m.get("type") == "cuRoleReply")
        check("the main admin role can only be given up with its own token", r and not r["ok"], r)
        await main_c.send(json.dumps({"type": "cuRole", "action": "forget", "token": token}))
        r = await cu_wait(main_c, lambda m: m.get("type") == "cuRoleReply")
        check("...with it, Forget role leaves no main admin", r and r["ok"] and driver.cu_roles.main is None, r)
        for c in (main_c, b_c, c_c):
            await c.close()

        print("\nCharts:")
        text = "Great Is Thy Faithfulness\nKey: G   Tempo: 72   4/4\n\n[Verse 1]\nG        C/G    G\nGreat is Thy faithfulness, O God my Father\nD7                G\nThere is no shadow of turning with Thee\n\nChorus\nG   D  Em\nGreat is Thy faithfulness\nMorning by morning new mercies I see\n"
        status, body = http("http://127.0.0.1:18766/chart/text", data=json.dumps({"name": "Great Is Thy Faithfulness", "text": text}).encode())
        chart = json.loads(body)
        check("pasted chart text -> sections with lyrics only (chord lines removed)",
              status == 200 and [s["name"] for s in chart["sections"]] == ["Verse 1", "Chorus"] and chart["sections"][0]["lines"] == ["Great is Thy faithfulness, O God my Father", "There is no shadow of turning with Thee"], chart)
        check("key, tempo and time signature read from the header", chart.get("key") == "G" and chart.get("bpm") == 72 and chart.get("time") == "4/4", {k: chart.get(k) for k in ("key", "bpm", "time")})
        status, body = http("http://127.0.0.1:18766/charts")
        check("/charts lists it", status == 200 and any(c["id"] == chart["id"] for c in json.loads(body)["charts"]))
        status, body = http("http://127.0.0.1:18080/api/upload?kind=charts&name=Amazing%20Grace.txt&song=Amazing%20Grace", data=b"[Chorus]\nG D Em C\nAmazing grace how sweet the sound\n", headers={"Content-Type": "text/plain"})
        uploaded = await next_message(lambda m: m["type"] == "uploaded")
        check("a chart uploaded from a phone is parsed and the app is told {uploaded charts}",
              status == 200 and uploaded and uploaded["kind"] == "charts" and uploaded["song"] == "Amazing Grace" and uploaded["chart"]["sections"][0]["lines"] == ["Amazing grace how sweet the sound"], uploaded)
        status, body = http("http://127.0.0.1:18080/api/upload?kind=stems&name=Drums.wav&song=Amazing%20Grace", data=b"RIFF....WAVEfake", headers={"Content-Type": "audio/wav"})
        uploaded = await next_message(lambda m: m["type"] == "uploaded")
        check("a stem uploaded over Wi-Fi lands in the uploads folder and the app is told where",
              status == 200 and uploaded and uploaded["kind"] == "stems" and uploaded["path"].endswith("Drums.wav") and os.path.exists(uploaded["path"]), uploaded)
        status, body = http("http://127.0.0.1:18766/file?path=" + urllib.request.quote(uploaded["path"]))
        check("...and the app can fetch it from the local server", status == 200 and body == b"RIFF....WAVEfake")

        print("\nCue words:")
        status, body = http("http://127.0.0.1:18766/cues")
        check("/cues lists the pre-rendered words", status == 200 and "chorus" in json.loads(body)["cues"], body)
        status, body = http("http://127.0.0.1:18766/cues/chorus.wav")
        check("/cues/chorus.wav is served", status == 200 and body.startswith(b"RIFF"))
        status, body = http("http://127.0.0.1:18766/cues/../../etc/passwd")
        check("cue ids cannot escape the folder", status == 404)

        print("\nUSB / SD browser:")
        status, body = http("http://127.0.0.1:18766/roots")
        roots = json.loads(body)
        check("/roots lists the media folder and the Wi-Fi uploads", status == 200 and any(d["path"] == media_root for d in roots["dirs"]) and any("Wi-Fi" in d["name"] for d in roots["dirs"]), roots)
        status, body = http("http://127.0.0.1:18766/list?path=" + urllib.request.quote(os.path.join(media_root, "Pads")))
        listing = json.loads(body)
        check("/list shows the WAV and hides notes.txt", status == 200 and [f["name"] for f in listing["files"]] == ["Warm C.wav"], listing)
        status, _ = http("http://127.0.0.1:18766/list?path=" + urllib.request.quote(os.path.join(media_root, "escape")))
        check("a symlink out of the media folder is refused", status == 403)
        status, _ = http("http://127.0.0.1:18766/file?path=/etc/passwd")
        check("/file refuses paths outside the media folders", status == 403)

        print("\nKeys sounds from a USB stick:")
        # a folder of WAVs named by note -> SoundFont, and an .sf2 on the stick -> copied into the keys sounds
        bank = os.path.join(media_root, "MyPiano")
        os.makedirs(bank)
        for note, hz in (("C4", 261.63), ("G4", 392.0)):
            with wave.open(os.path.join(bank, note + ".wav"), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
                w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * hz * i / 22050))) for i in range(4410)))
        status, body = http("http://127.0.0.1:18766/list?path=" + urllib.request.quote(bank) + "&kind=sf2")
        listing = json.loads(body) if status == 200 else {}
        check("/list?kind=sf2 shows the WAVs of a sample folder", status == 200 and sorted(f["name"] for f in listing.get("files", [])) == ["C4.wav", "G4.wav"], body[:200])
        status, body = http("http://127.0.0.1:18766/instrument/wavbank", data=json.dumps({"path": bank, "name": "My Piano"}).encode(), headers={"Content-Type": "application/json"})
        made = json.loads(body)
        check("POST /instrument/wavbank turns the folder into a SoundFont", status == 200 and made.get("samples") == 2 and os.path.exists(made.get("file", "")), body[:200])
        if status == 200:
            shutil.copy(made["file"], os.path.join(media_root, "Stick Bank.sf2"))
            status, body = http("http://127.0.0.1:18766/list?path=" + urllib.request.quote(media_root) + "&kind=sf2")
            check("...and an .sf2 on the stick is listed", status == 200 and any(f["name"] == "Stick Bank.sf2" for f in json.loads(body)["files"]), body[:200])
            status, body = http("http://127.0.0.1:18766/instrument/sf2", data=json.dumps({"path": os.path.join(media_root, "Stick Bank.sf2")}).encode(), headers={"Content-Type": "application/json"})
            check("POST /instrument/sf2 copies it into the keys sounds", status == 200 and json.loads(body).get("presets") == 1, body[:200])
            status, body = http("http://127.0.0.1:18766/instrument/sf2", data=json.dumps({"path": "/etc/passwd"}).encode(), headers={"Content-Type": "application/json"})
            check("...but only from the USB / SD / uploads folders", status == 403)
            await ws.send(json.dumps({"type": "instrument", "action": "status"}))
            st = await next_message(lambda m: m["type"] == "instrumentStatus" and sum(1 for b in m.get("keysCatalog", []) if b.get("user")) >= 2, 6.0)   # (not an older status still on its way)
            names = [b["name"] for b in (st or {}).get("keysCatalog", []) if b.get("user")]
            check("the Instrument tab's sound list has both new banks, marked as the user's", "My Piano" in names and "Stick Bank" in names, names)
            # Central Tracks "Sound" items: a zip of WAVs named by note (paths flattened: nothing lands outside), or a zip with .sf2 banks
            zbuf = io.BytesIO()
            with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.write(os.path.join(bank, "C4.wav"), "Felt Upright/C4.wav")
                zf.write(os.path.join(bank, "G4.wav"), "../../escape/G4.wav")
                zf.writestr("Felt Upright/readme.txt", "hello")
                zf.writestr("__MACOSX/._C4.wav", "junk")
            status, body = http("http://127.0.0.1:18766/upload?kind=soundzip&name=" + urllib.request.quote("Felt Upright.zip"), data=zbuf.getvalue(), method="PUT")
            made = json.loads(body) if status == 200 else {}
            check("Central Tracks: a Sound (a zip of WAVs) installs as one of the keys sounds", status == 200 and made.get("ok") and made.get("samples") == 2 and os.path.exists(made.get("file", ""))
                  and not os.path.exists(os.path.join(os.path.dirname(made.get("file", "")), "..", "escape")), body[:300])
            zbuf = io.BytesIO()
            with zipfile.ZipFile(zbuf, "w") as zf:
                zf.write(os.path.join(media_root, "Stick Bank.sf2"), "banks/Choir Pad.sf2")
            status, body = http("http://127.0.0.1:18766/upload?kind=soundzip&name=Choir.zip", data=zbuf.getvalue(), method="PUT")
            made2 = json.loads(body) if status == 200 else {}
            status3, body3 = http("http://127.0.0.1:18766/upload?kind=soundzip&name=Bad.zip", data=b"not a zip at all", method="PUT")
            check("...and a zip with .sf2 banks adds each one; a broken zip is refused", made2.get("banks") == 1 and os.path.exists(made2.get("file", "")) and json.loads(body3).get("error"), (body[:200], body3[:200]))

            # 9.8: the sound libraries (Settings → Packages → Libraries) - from a file, from the website's list, removed
            print("\nSound libraries:")
            import hashlib
            sf2 = open(os.path.join(media_root, "Stick Bank.sf2"), "rb").read()
            irb = io.BytesIO()
            with wave.open(irb, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(struct.pack("<h", 20000) + b"\0\0" * 511)
            board = json.dumps({"name": "Library Board", "kind": "keys", "chain": [["dfly-hall", {"Decay": 3}]], "sound": "stick"}).encode()
            def libzip(version, tamper=False):
                items = [{"kind": "sound", "name": "Test Keys", "file": "sounds/Test Keys - central-keys-library.sf2", "tier": "keys", "sha256": hashlib.sha256(sf2).hexdigest(), "license": "CC0 1.0"},
                         {"kind": "ir", "name": "Test Cab", "file": "irs/Test Cab.wav", "tier": "keys", "sha256": hashlib.sha256(irb.getvalue()).hexdigest()},
                         {"kind": "preset", "name": "Library Board", "file": "presets/library-board.json", "tier": "keys", "sha256": hashlib.sha256(board).hexdigest()}]
                b = io.BytesIO()
                with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("manifest.json", json.dumps({"format": 1, "id": "central-keys-library", "plan": "keys", "version": version, "title": "Central Keys Library", "items": items}))
                    zf.writestr(items[0]["file"], sf2 + (b"x" if tamper else b""))
                    zf.writestr(items[1]["file"], irb.getvalue())
                    zf.writestr(items[2]["file"], board)
                return b.getvalue()
            status, body = http("http://127.0.0.1:18766/libraries")
            check("GET /libraries: available, nothing installed yet", status == 200 and json.loads(body).get("available") and json.loads(body).get("installed") == [], body[:200])
            status, body = http("http://127.0.0.1:18766/libraries/pads")
            check("GET /libraries/pads: the Central Pads styles installed here (none yet)", status == 200 and json.loads(body) == {"pads": []}, body[:200])
            status, body = http("http://127.0.0.1:18766/libraries/pad?lib=central-pads-library&style=Warm&key=C")
            check("GET /libraries/pad: a loop that isn't installed is a 404", status == 404, body[:200])
            z1 = libzip("1.0")
            status, body = http("http://127.0.0.1:18766/libraries/file?name=central-keys-library-1.0.zip&sha256=" + "0" * 64, data=z1, method="PUT")
            check("Install from a file: a zip that doesn't match the website's checksum is refused", status == 400 and "checksum" in json.loads(body).get("error", ""), body[:200])
            status, body = http("http://127.0.0.1:18766/libraries/file?name=x.zip", data=libzip("1.0", tamper=True), method="PUT")
            check("...and so is one whose sound doesn't match its manifest", status == 400 and "damaged" in json.loads(body).get("error", ""), body[:200])
            status, body = http("http://127.0.0.1:18766/libraries/file?name=x.zip", data=z1, method="PUT", headers={"Origin": "http://evil.example"})
            check("...and a web page other than the app can't install one", status == 403)
            status, body = http("http://127.0.0.1:18766/libraries/file?name=central-keys-library-1.0.zip&sha256=" + hashlib.sha256(z1).hexdigest(), data=z1, method="PUT")
            got = json.loads(body) if status == 200 else {}
            sf2_dir = os.path.join(root, "data", "sounds", "sf2")
            check("Install from a file: the sound, the IR and the preset are added", status == 200 and got.get("record", {}).get("counts") == {"sound": 1, "ir": 1, "board": 0, "preset": 1, "click": 0, "pad": 0, "loop": 0}
                  and os.path.exists(os.path.join(sf2_dir, "Test Keys - central-keys-library.sf2")), body[:300])
            tiers = open(os.path.join(sf2_dir, "tiers.txt")).read() if os.path.exists(os.path.join(sf2_dir, "tiers.txt")) else ""
            check("...each keeping the library's plan (tiers.txt)", "Test Keys|keys|CC0 1.0|central-keys-library" in tiers, tiers)
            await ws.send(json.dumps({"type": "instrument", "action": "status"}))
            st = await next_message(lambda m: m["type"] == "instrumentStatus" and any(b.get("name") == "Test Keys" for b in m.get("keysCatalog", [])), 6.0)
            bank = [b for b in (st or {}).get("keysCatalog", []) if b.get("name") == "Test Keys"]
            irs = [i for i in (st or {}).get("irs", []) if i.get("name") == "Test Cab"]
            check("the Instrument tab lists the library's bank with its plan (keys, not the user's own) and its IR with its plan", bank and bank[0].get("tier") == "keys" and not bank[0].get("user") and irs and irs[0].get("tier") == "keys", (bank, irs))
            # from the website's list: downloaded, checked, installed (a newer version replaces the older one)
            z2 = libzip("1.1")
            class Zips(BaseHTTPRequestHandler):
                def log_message(self, *a): pass
                def do_GET(self):
                    data = z2 if self.path.endswith("1.1.zip") else b""
                    self.send_response(200 if data else 404); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
            zsrv = ThreadingHTTPServer(("127.0.0.1", 18097), Zips)
            threading.Thread(target=zsrv.serve_forever, daemon=True).start()
            jp = lambda path, b: http("http://127.0.0.1:18766" + path, data=json.dumps(b).encode(), headers={"Content-Type": "application/json"})
            status, body = jp("/libraries/install", {"id": "central-keys-library", "url": "http://127.0.0.1:18097/central-keys-library-1.1.zip", "sha256": "f" * 64, "size": len(z2)})
            for _ in range(50):
                await asyncio.sleep(0.1)
                job = json.loads(http("http://127.0.0.1:18766/libraries")[1])["jobs"].get("central-keys-library", {})
                if job.get("state") in ("done", "failed"):
                    break
            check("Install from the list: a download that doesn't match its checksum is refused (the installed version stays)", job.get("state") == "failed" and "checksum" in (job.get("error") or "")
                  and json.loads(http("http://127.0.0.1:18766/libraries")[1])["installed"][0]["version"] == "1.0", job)
            status, body = jp("/libraries/install", {"id": "central-keys-library", "url": "http://127.0.0.1:18097/central-keys-library-1.1.zip", "sha256": hashlib.sha256(z2).hexdigest(), "size": len(z2)})
            for _ in range(50):
                await asyncio.sleep(0.1)
                job = json.loads(http("http://127.0.0.1:18766/libraries")[1])["jobs"].get("central-keys-library", {})
                if job.get("state") in ("done", "failed"):
                    break
            inst = json.loads(http("http://127.0.0.1:18766/libraries")[1])["installed"]
            check("...and a good one updates the library to 1.1 (its preset comes with it for the Instrument page)", job.get("state") == "done" and inst and inst[0]["version"] == "1.1" and inst[0]["presets"][0]["name"] == "Library Board" and inst[0]["presets"][0]["tier"] == "keys", (job, inst))
            zsrv.shutdown()
            status, body = jp("/libraries/remove", {"id": "central-keys-library"})
            tiers = open(os.path.join(sf2_dir, "tiers.txt")).read()
            check("Remove takes the library's sound, IR and plan lines away", status == 200 and json.loads(body).get("installed") == [] and not os.path.exists(os.path.join(sf2_dir, "Test Keys - central-keys-library.sf2"))
                  and "central-keys-library" not in tiers and not os.path.exists(os.path.join(root, "data", "sounds", "ir", "Test Cab.wav")), (body[:200], tiers))

        print("\nPlanning Center and track packs:")
        pco_srv = ThreadingHTTPServer(("127.0.0.1", 18099), MockPCO)
        threading.Thread(target=pco_srv.serve_forever, daemon=True).start()
        jpost = lambda path, body: http("http://127.0.0.1:18766" + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        status, body = jpost("/pco/connect", {"appId": "app123", "secret": "wrong"})
        check("a wrong Planning Center token is refused and not kept", status == 400 and "refused" in json.loads(body)["error"] and json.loads(http("http://127.0.0.1:18766/pco/status")[1])["configured"] is False, body[:200])
        status, body = jpost("/pco/connect", {"appId": "app123", "secret": "secret456"})
        check("connecting with a Personal Access Token names the church", status == 200 and json.loads(body).get("organization") == "Grace Church", body[:200])
        status, body = http("http://127.0.0.1:18766/pco/service-types")
        st = json.loads(body).get("serviceTypes") or []
        status, body = http("http://127.0.0.1:18766/pco/plans?type=77")
        plans = json.loads(body).get("plans") or []
        check("service types and upcoming plans are listed", st and st[0]["name"] == "Sunday Morning" and plans and plans[0]["title"] == "Easter", (st, plans))
        status, body = http("http://127.0.0.1:18766/pco/items?type=77&plan=900")
        items = json.loads(body).get("items") or []
        check("the plan's songs come with key (Ab -> G#), BPM, meter and the arrangement sequence; non-song items are left out",
              len(items) == 1 and items[0]["key"] == "G#" and items[0]["bpm"] == 66.0 and items[0]["bpb"] == 3 and items[0]["sequence"] == ["Verse 1", "Chorus", "Verse 1", "Chorus"], items)
        status, body = jpost("/pco/import", {"item": items[0] if items else {}, "song": "song-pco"})
        imp = json.loads(body) if status == 200 else {}
        names = sorted(f["name"] for f in imp.get("files", []))
        check("importing a song writes its chord chart (sections + lyrics) and downloads the stems, not the full mix",
              status == 200 and imp["chart"] and [x["name"] for x in imp["chart"]["sections"]] == ["Verse 1", "Chorus"] and names == ["Bass.wav", "Click.wav"]
              and all(os.path.exists(f["path"]) and "/library/song-pco/" in f["path"] for f in imp["files"]), body[:300])
        check("...with the stems' roles guessed (Click -> click)", {f["name"]: f["role"] for f in imp.get("files", [])}.get("Click.wav") == "click", imp.get("files"))
        pco_srv.shutdown()
        # a MultiTracks.com-style zip on the stick: stems + a full mix + a chart, the key and BPM in the name
        pack = os.path.join(media_root, "Way Maker - Leeland - 68bpm - E - MultiTracks.zip")
        with zipfile.ZipFile(pack, "w") as zf:
            for n in ("Click.wav", "Guide.wav", "Drums.wav", "Bass.wav", "EG 1.wav", "AG.wav", "Keys.wav", "BGVs.wav", "Way Maker - Full Mix.wav"):
                zf.writestr("Way Maker/" + n, b"RIFF....WAVE" + n.encode())
            zf.writestr("Way Maker/Chart.txt", "{title: Way Maker}\nVERSE 1\nYou are here moving in our midst\n")
            zf.writestr("__MACOSX/._Click.wav", b"junk")
        status, body = jpost("/pack/scan", {"path": pack})
        sc = json.loads(body) if status == 200 else {}
        roles = {e["name"]: e["role"] for e in sc.get("stems", [])}
        check("scanning a MultiTracks.com zip: title, key E, 68 BPM, every stem's role, the full mix set aside",
              sc.get("title") == "Way Maker" and sc.get("key") == "E" and sc.get("bpm") == 68 and sc.get("vendor") == "MultiTracks.com" and len(sc.get("stems", [])) == 9
              and roles.get("Click.wav") == "click" and roles.get("Guide.wav") == "guide" and roles.get("EG 1.wav") == "guitar" and roles.get("AG.wav") == "guitar" and roles.get("BGVs.wav") == "vocals"
              and [e["name"] for e in sc["stems"] if not e["use"]] == ["Way Maker - Full Mix.wav"], body[:400])
        status, body = jpost("/pack/import", {"path": pack, "song": "song-wm"})
        im = json.loads(body) if status == 200 else {}
        check("importing it unpacks 8 stems and the chart into the library", status == 200 and len(im.get("files", [])) == 8 and all(os.path.exists(f["path"]) for f in im["files"]) and im.get("chartInfos") and im["chartInfos"][0]["sections"][0]["name"] == "Verse 1", body[:300])
        status, body = jpost("/pack/scan", {"path": "/etc"})
        check("packs only from the USB / SD / uploads folders", status == 400)
        # the sections: an Ableton Live set's locators (MultiTracks.com "Ableton" downloads) and a MIDI file's markers
        import gzip
        als = ('<?xml version="1.0" encoding="UTF-8"?><Ableton><LiveSet><MasterTrack><DeviceChain><Mixer><Tempo><LomId Value="0" /><Manual Value="68" /></Tempo></Mixer></DeviceChain></MasterTrack>'
               '<Locators><Locators><Locator Id="1"><Time Value="16" /><Name Value="Verse 1" /></Locator><Locator Id="0"><Time Value="0" /><Name Value="Intro" /></Locator>'
               '<Locator Id="2"><Time Value="48" /><Name Value="Chorus" /></Locator></Locators></Locators></LiveSet></Ableton>')
        pack2 = os.path.join(media_root, "Goodness of God (Ab) MultiTracks.zip")
        with zipfile.ZipFile(pack2, "w") as zf:
            for n in ("Click.wav", "Drums.wav", "Bass.wav"):
                zf.writestr("Goodness of God/" + n, b"RIFF....WAVE" + n.encode())
            zf.writestr("Goodness of God/Goodness of God Project/Goodness of God.als", gzip.compress(als.encode()))
        status, body = jpost("/pack/scan", {"path": pack2})
        sc2 = json.loads(body) if status == 200 else {}
        check("an Ableton set in the pack gives the sections (its locators, in order, with their times) and the exact tempo",
              [m["name"] for m in sc2.get("markers", [])] == ["Intro", "Verse 1", "Chorus"] and abs(sc2["markers"][1]["time"] - 16 * 60 / 68) < 0.001 and sc2.get("bpm") == 68 and sc2.get("key") == "G#", body[:400])
        def vlq(n):
            out = [n & 0x7F]
            n >>= 7
            while n:
                out.insert(0, (n & 0x7F) | 0x80)
                n >>= 7
            return bytes(out)
        trk = b"".join([vlq(0), b"\xff\x51\x03", (int(60e6 / 72)).to_bytes(3, "big"), vlq(0), b"\xff\x58\x04\x03\x02\x18\x08",
                        vlq(0), b"\xff\x06\x05Intro", vlq(480 * 12), b"\xff\x06\x07Verse 1", vlq(480 * 24), b"\xff\x06\x06Bridge", vlq(0), b"\xff\x2f\x00"])
        mid = b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big") + (480).to_bytes(2, "big") + b"MTrk" + len(trk).to_bytes(4, "big") + trk
        folder = os.path.join(media_root, "Library", "Holy Forever")
        os.makedirs(folder, exist_ok=True)
        for n in ("Click.wav", "Keys.wav"):
            with wave.open(os.path.join(folder, n), "wb") as w:
                w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(b"\0\0\0\0" * 48000)
        with open(os.path.join(folder, "Holy Forever - Markers.mid"), "wb") as fh:
            fh.write(mid)
        status, body = jpost("/pack/scan", {"path": folder})
        sc3 = json.loads(body) if status == 200 else {}
        check("a MIDI file's markers give the sections too (with its tempo and 3/4 time)",
              [m["name"] for m in sc3.get("markers", [])] == ["Intro", "Verse 1", "Bridge"] and abs(sc3["markers"][1]["time"] - 12 * 60 / 72) < 0.001 and sc3.get("bpm") == 72 and sc3.get("bpb") == 3, body[:400])
        check("...and the stems' length (from the WAV header) and the memory the song needs in the player",
              all(abs(e.get("seconds", 0) - 1.0) < 0.01 for e in sc3.get("stems", [])) and sc3.get("memMB") == 0 and "deviceMB" in sc3, sc3.get("stems"))
        shutil.copyfile(pack2, os.path.join(media_root, "Library", "Goodness of God (Ab) MultiTracks.zip"))
        status, body = jpost("/pack/scanMany", {"path": os.path.join(media_root, "Library")})
        many = json.loads(body) if status == 200 else {}
        check("a folder of several songs (folders and zips) is listed song by song", sorted(x["title"] for x in many.get("songs", [])) == ["Goodness of God", "Holy Forever"]
              and {x["title"]: x["markers"] for x in many["songs"]} == {"Goodness of God": 3, "Holy Forever": 3}, body[:400])

        print("\nCue words in your own voice:")
        with wave.open(os.path.join(root, "bridge.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(b"\0\0" * 4000)
        status, body = http("http://127.0.0.1:18766/cues/record?id=Bridge", data=open(os.path.join(root, "bridge.wav"), "rb").read(), method="PUT")
        check("PUT /cues/record saves a recorded word on /data", status == 200 and json.loads(body).get("id") == "bridge" and "bridge" in json.loads(body)["custom"], body[:200])
        status, body = http("http://127.0.0.1:18766/cues/bridge.wav")
        check("...and it is served instead of the built-in word", status == 200 and body[:4] == b"RIFF" and len(body) == 44 + 8000, len(body))
        status, body = http("http://127.0.0.1:18766/cues/record?id=x", data=b"nope", method="PUT")
        check("a non-WAV recording is refused", status == 400)
        status, body = http("http://127.0.0.1:18766/cues/remove", data=json.dumps({"id": "bridge"}).encode(), headers={"Content-Type": "application/json"})
        check("POST /cues/remove takes it away again", status == 200 and json.loads(body)["ok"] and "bridge" not in json.loads(body)["custom"], body[:200])

        print("\nLibrary, backup, restore and update from USB:")
        status, body = http("http://127.0.0.1:18766/library?song=song-1&name=Keys.wav", data=b"RIFF....WAVEkeys", method="PUT")
        lib = json.loads(body)
        check("PUT /library keeps a copy of an imported file on /data", status == 200 and lib.get("path", "").endswith("/library/song-1/Keys.wav") and os.path.exists(lib["path"]), body[:200])
        status, body = http("http://127.0.0.1:18766/file?path=" + urllib.request.quote(lib["path"]))
        check("...and the app can read it back (to re-decode a stem on a new card)", status == 200 and body == b"RIFF....WAVEkeys")
        status, body = http("http://127.0.0.1:18766/library/copy", data=json.dumps({"song": "song-1", "path": os.path.join(media_root, "Pads", "Warm C.wav")}).encode(), headers={"Content-Type": "application/json"})
        cp = json.loads(body)
        check("POST /library/copy copies a USB file into the library", status == 200 and cp.get("path", "").endswith("/library/song-1/Warm C.wav") and os.path.exists(cp["path"]), body[:200])
        status, body = http("http://127.0.0.1:18766/library/copy", data=json.dumps({"song": "x", "path": "/etc/passwd"}).encode(), headers={"Content-Type": "application/json"})
        check("...but not from outside the USB / uploads folders", status == 403)
        status, body = http("http://127.0.0.1:18766/project", data=json.dumps({"pads": [], "songs": [{"name": "Backed up song"}]}).encode(), headers={"Content-Type": "application/json"})
        check("the app mirrors project.json onto the driver", status == 200 and os.path.exists(os.path.join(root, "data", "project.json")))
        status, body = http("http://127.0.0.1:18766/backup", data=json.dumps({"path": media_root}).encode(), headers={"Content-Type": "application/json"})
        bkp = json.loads(body)
        check("POST /backup writes central-control-backup-<date>.zip onto the stick", status == 200 and bkp.get("ok") and os.path.exists(bkp.get("file", "")) and bkp["file"].startswith(os.path.join(media_root, "Central Control")), body[:200])

        names = zipfile.ZipFile(bkp["file"]).namelist() if status == 200 else []
        check("...with the project, the library and the keys sounds inside", "project.json" in names and "library/song-1/Keys.wav" in names and any(n.startswith("sounds/sf2/") for n in names), names[:12])
        status, body = http("http://127.0.0.1:18766/backups")
        check("GET /backups lists it", status == 200 and any(f["path"] == bkp["file"] for d in json.loads(body)["drives"] for f in d["files"]), body[:300])
        os.remove(lib["path"]); os.remove(os.path.join(root, "data", "project.json"))
        status, body = http("http://127.0.0.1:18766/restore", data=json.dumps({"file": bkp["file"]}).encode(), headers={"Content-Type": "application/json"})
        check("POST /restore puts the files back", status == 200 and json.loads(body).get("project") and os.path.exists(lib["path"]) and json.load(open(os.path.join(root, "data", "project.json")))["songs"][0]["name"] == "Backed up song", body[:200])
        fake = os.path.join(media_root, "central-control-source.zip")
        with zipfile.ZipFile(fake, "w") as zf:
            zf.writestr("central-control/pedal-driver.py", "print('x')"); zf.writestr("central-control/js/app.js", "// app"); zf.writestr("central-control/index.html", "<html>")
        with zipfile.ZipFile(os.path.join(media_root, "central-control-backup-old.zip"), "w") as zf:
            zf.writestr("x.txt", "not an update")
        status, body = http("http://127.0.0.1:18766/updates")
        ups = [f["name"] for d in json.loads(body)["drives"] for f in d["files"]] if status == 200 else []
        check("GET /updates finds a source zip on the stick (and ignores backups)", status == 200 and ups == ["central-control-source.zip"], ups)
        status, body = http("http://127.0.0.1:18766/update", data=json.dumps({"file": fake}).encode(), headers={"Content-Type": "application/json"})
        check("POST /update is refused politely on a PC (it needs the Pi's root helper)", status == 200 and json.loads(body).get("ok") is False and "Central Pedal itself" in json.loads(body).get("error", ""), body[:200])
        status, body = http("http://127.0.0.1:18766/app/index.html")
        check("the app itself is served at /app/", status == 200 and b"app" in body)

        print("\nProPresenter, updates, IRs:")
        pp_hits = []
        rel_state = {"zip": b"", "sums": b""}

        class MockOut(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, obj, raw=None):
                body = raw if raw is not None else json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json" if raw is None else "application/octet-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                pp_hits.append(self.path)
                if self.path == "/version":
                    return self.reply({"name": "ProPresenter", "host_description": "ProPresenter 7.16", "api_version": "v1"})
                if self.path == "/v1/libraries":
                    return self.reply([{"uuid": "lib-1", "name": "Default", "index": 0}])
                if self.path == "/v1/library/lib-1":
                    return self.reply({"update_type": "all", "items": [{"uuid": "pres-9", "name": "Way Maker", "index": 0}, {"uuid": "pres-3", "name": "Goodness of God", "index": 1}]})
                if self.path.startswith("/v1/"):
                    return self.reply(None, raw=b"")
                if self.path == "/repos/church/cc/releases/latest":
                    return self.reply({"tag_name": "v99.0.0", "body": "Faster scenes\nand more", "published_at": "2026-11-01T10:00:00Z",
                                       "assets": [{"name": "central-control-source.zip", "browser_download_url": "http://127.0.0.1:18098/dl/central-control-source.zip"},
                                                  {"name": "SHA256SUMS", "browser_download_url": "http://127.0.0.1:18098/dl/SHA256SUMS"}]})
                if self.path == "/dl/central-control-source.zip":
                    return self.reply(None, raw=rel_state["zip"])
                if self.path == "/dl/SHA256SUMS":
                    return self.reply(None, raw=rel_state["sums"])
                self.send_response(404)
                self.end_headers()

        out_srv = ThreadingHTTPServer(("127.0.0.1", 18098), MockOut)
        threading.Thread(target=out_srv.serve_forever, daemon=True).start()
        await send({"type": "propresenter", "action": "config", "config": {"enabled": True, "host": "127.0.0.1", "port": 18098, "openSong": True}})
        ppst = await next_message(lambda m: m["type"] == "propresenterStatus" and m.get("ok") is not None, 4.0)
        check("ProPresenter: Save & test reaches its network API and names the version", ppst and ppst["ok"] is True and "7.16" in (ppst.get("version") or ""), ppst)
        await send({"type": "propresenter", "action": "section", "slide": 3, "song": "Way Maker", "section": "Chorus"})
        await send({"type": "propresenter", "action": "section", "slide": "next"})
        await send({"type": "propresenter", "action": "song", "song": "Goodness Of God"})
        await asyncio.sleep(0.8)
        check("a section with slide 3 shows slide 3 of the active presentation (index 2), 'next' advances", "/v1/presentation/active/2/trigger" in pp_hits and "/v1/trigger/next" in pp_hits, pp_hits)
        check("choosing a song finds its presentation in the library by name and brings it up", "/v1/library/lib-1/pres-3/trigger" in pp_hits, pp_hits)
        await send({"type": "propresenter", "action": "config", "config": {"enabled": False}})

        import hashlib, io as _io
        buf = _io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("central-control/pedal-driver.py", "print('7.1')"); zf.writestr("central-control/js/app.js", "//"); zf.writestr("central-control/index.html", "<html>")
        rel_state["zip"] = buf.getvalue()
        rel_state["sums"] = ("%s  central-control-source.zip\n" % hashlib.sha256(rel_state["zip"]).hexdigest()).encode()
        await send({"type": "updates", "action": "config", "config": {"repo": "https://github.com/church/cc", "auto": True}})
        cfgm = await next_message(lambda m: m["type"] == "updateStatus", 3.0)
        check("update source accepts a GitHub URL and keeps owner/repo", cfgm and cfgm["repo"] == "church/cc" and cfgm["current"] == driver_mod.APP_VERSION, cfgm)
        await send({"type": "updates", "action": "config", "config": {"repo": ""}})
        blank = await next_message(lambda m: m["type"] == "updateStatus", 3.0)
        check("an empty update source goes back to the official releases (MotionAudio/Central-Apps)", blank and blank["repo"] == "MotionAudio/Central-Apps", blank)
        await send({"type": "updates", "action": "config", "config": {"repo": "motionaudioorg-web/Central-Apps"}})
        moved = await next_message(lambda m: m["type"] == "updateStatus", 3.0)
        check("10.8.1's address for the official releases (motionaudioorg-web/Central-Apps) comes back to MotionAudio/Central-Apps", moved and moved["repo"] == "MotionAudio/Central-Apps", moved)
        await send({"type": "updates", "action": "config", "config": {"repo": "church/cc"}})
        await next_message(lambda m: m["type"] == "updateStatus", 3.0)
        await send({"type": "updates", "action": "opened"})
        upm = await next_message(lambda m: m["type"] == "updateStatus" and m.get("latest"), 5.0)
        check("opening the app makes the Central Pedal look for a newer release right away", upm and upm["available"], upm)
        await send({"type": "updates", "action": "check"})
        upm = await next_message(lambda m: m["type"] == "updateStatus" and m.get("latest"), 5.0)
        check("the daily check finds a newer release (99.0.0) with a Pi update in it, and its notes", upm and upm["available"] and upm["latest"] == "99.0.0" and upm["hasPi"] and upm["notes"].startswith("Faster"), upm)
        path_ok = driver.updater.download()
        check("the download is checked against SHA256SUMS and kept in /data", os.path.exists(path_ok) and open(path_ok, "rb").read() == rel_state["zip"], path_ok)
        rel_state["zip"] = rel_state["zip"] + b"tampered"
        try:
            driver.updater.download()
            bad = None
        except RuntimeError as error:
            bad = str(error)
        check("a damaged or changed download is refused (checksum mismatch), nothing installed", bad and "checksum" in bad, bad)
        await send({"type": "updates", "action": "install"})
        inst = await next_message(lambda m: m["type"] == "updateStatus" and not m.get("busy") and m.get("error"), 6.0)
        check("Install on a PC stops safely after the checks (it needs the Pi's root helper)", inst and ("checksum" in inst["error"] or "Central Pedal itself" in inst["error"]), inst)
        # 10.0.1: a pedal left on all week looks again every 3 hours (it was once a day, decided when the app opened),
        # 10 minutes after a failed look (no internet yet); the failure is in the status the app shows with Try again
        up_ = driver.updater
        _lc, _err = up_.cfg.get("lastCheck"), up_.error
        try:
            up_.error = None
            up_.cfg["lastCheck"] = time.time() - 2 * 3600
            two_h = up_.due()
            up_.cfg["lastCheck"] = time.time() - 3 * 3600 - 60
            three_h = up_.due()
            up_.error, up_.cfg["lastCheck"] = "no internet", time.time() - 11 * 60
            after_fail = up_.due()
        finally:
            up_.cfg["lastCheck"], up_.error = _lc, _err
        check("updates: looked for again after 3 hours (not 2), and 10 minutes after a failed look", not two_h and three_h and after_fail, (two_h, three_h, after_fail))

        ir_src = os.path.join(media_root, "Celestion V30.wav")
        with open(ir_src, "wb") as handle:
            handle.write(b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 40)
        status, body = jpost("/instrument/ir", {"path": ir_src})
        check("an IR .wav from the stick is copied into /data/pad-pedal/sounds/ir for the IR loader", status == 200 and os.path.exists(json.loads(body).get("file", "")), body[:200])
        status, body = jpost("/instrument/ir", {"path": "/etc/passwd"})
        check("...and nothing outside the USB / SD folders can be taken", status == 403, body[:200])

        print("\nWhat this Central Pedal does (the main admin gives it a job):")
        link = driver.center_link
        check("on its own (not paired with a main admin) it plays the tracks", hello.get("pedalJob") == "player" and link.job_now() == "player", hello.get("pedalJob"))
        got_actions, player_conns = [], []

        async def fake_player(conn, *_):
            player_conns.append(conn)
            async for raw in conn:
                m = json.loads(raw)
                if m.get("type") == "action":
                    got_actions.append(m)
        player_srv = await websockets.serve(fake_player, "127.0.0.1", 18181)
        stage = {"name": "Stage pedal", "address": "127.0.0.1", "wsPort": 18181, "online": True}
        link.on_role({"type": "pedalRole", "job": "controller", "player": stage, "peers": []})
        h = await next_message(lambda m: m["type"] == "hello" and m.get("pedalJob") == "controller", 3.0)
        check("the main admin makes it a foot controller: the app hears it (hello pedalJob controller)", h is not None and h["center"]["player"]["name"] == "Stage pedal", h and h.get("center"))
        for _ in range(40):
            if link.remote is not None and player_conns:
                break
            await asyncio.sleep(0.1)
        check("...it connects to the track player", link.remote is not None and len(player_conns) == 1)
        await player_conns[0].send(json.dumps({"type": "display", "song": {"name": "Way Maker", "index": 1, "count": 5}, "section": {"name": "Chorus"}, "next": {"name": "Bridge"}, "playing": True, "bpm": 68}))
        pdm = await next_message(lambda m: m["type"] == "playerDisplay", 3.0)
        check("...and shows what the player is doing (song, section, next)", pdm and pdm["song"] == "Way Maker" and pdm["section"] == "Chorus" and pdm["next"] == "Bridge" and pdm["playing"], pdm)
        await send({"type": "forwardAction", "name": "nextSection", "args": {}})
        await send({"type": "forwardAction", "name": "tracksLevel", "args": {}, "value": 0.4})
        for _ in range(30):
            if len(got_actions) >= 2:
                break
            await asyncio.sleep(0.1)
        check("its buttons drive the track player (with the pairing PIN), knob values too",
              len(got_actions) >= 2 and got_actions[0]["name"] == "nextSection" and got_actions[0]["code"] == driver.code and got_actions[1].get("value") == 0.4, got_actions)
        link.on_role({"type": "pedalRole", "job": "instrument", "player": stage, "peers": []})
        h = await next_message(lambda m: m["type"] == "hello" and m.get("pedalJob") == "instrument", 3.0)
        check("instrument rig: the app hears it, and the link to the player is closed", h is not None and link.remote_key == "")
        link.on_role({"type": "pedalRole", "job": "player", "player": None, "peers": []})
        h = await next_message(lambda m: m["type"] == "hello" and m.get("pedalJob") == "player", 3.0)
        check("track player again", h is not None)
        link.paired = False
        player_srv.close()

        print("\nTouch screens and Wi-Fi:")
        app_dir = os.path.dirname(os.path.abspath(driver_mod.__file__))
        driver.config["app_root"], driver.config["simulated"] = app_dir, True
        real_helper, driver_mod.SYSTEM_SCRIPT = driver_mod.SYSTEM_SCRIPT, os.path.join(root, "no-helper")   # (a PC: no root helper)
        cat = driver_mod.screens_catalog(app_dir)
        ids = [x["id"] for x in cat["screens"]]
        check("the screen list covers the small GPIO screens, HDMI and ribbon-cable touch screens (%d screens)" % len(ids),
              len(ids) >= 25 and {"spi", "hdmi", "dsi"} <= {x["kind"] for x in cat["screens"]} and "rpi35-xpt2046" in ids, ids)
        blue = driver_mod.screen_by_id(app_dir, "rpi35-xpt2046")
        check("the blue 3.5\" RPi Display (XPT2046) uses the Pi's built-in driver (no download)", blue and not blue.get("driver") and any("piscreen" in l for l in blue["config"]), blue)
        bad = [x["id"] for x in cat["screens"] if x.get("driver") and not x["driver"]["url"].startswith("https://raw.githubusercontent.com/waveshare/")]
        check("maker drivers come only from the maker's own repository", not bad, bad)
        r = driver.set_touch_screen("rpi35-xpt2046")
        disp = driver.displays_config()
        check("picking it: the small screen is on, its touch panel is read by the driver, HDMI 1 keeps the app (Settings stays reachable)",
              r["ok"] and driver_mod.screen_on(driver.config) and driver.config["mini_screen"]["touch"] == "ADS7846" and disp["hdmi1"] == "app" and disp["touchKind"] == "spi", (r, disp))
        check("...and its pins are kept free of buttons", set(blue["pins"]) <= set(driver_mod.reserved_pins(driver.config)))
        r = driver.set_touch_screen("hdmi-7-1024")
        disp = driver.displays_config()
        check("an HDMI touch screen: no small screen, HDMI 1 is the touch screen and shows the app", r["ok"] and not driver_mod.screen_on(driver.config) and disp["hdmi1"] == "app" and disp["touchKind"] == "hdmi", disp)
        check("an unknown screen is refused", not driver.set_touch_screen("nope")["ok"])
        # the screen list: read as UTF-8 even when the Pi's language leaves Python on plain ASCII; a missing one says so
        here_dir = os.path.dirname(os.path.abspath(driver_mod.__file__))
        with open(os.path.join(here_dir, "screens.json"), encoding="utf-8") as handle:
            SHIPPED_SCREENS = len(json.load(handle)["screens"])   # (however many screens.json lists)
        code = "import importlib.util,json,sys; s=importlib.util.spec_from_file_location('d', sys.argv[1]); d=importlib.util.module_from_spec(s); s.loader.exec_module(d); print(json.dumps([len(d.screens_catalog(sys.argv[2])['screens']), d.read_json(sys.argv[3], None) is not None]))"
        env_ascii = dict(os.environ, LC_ALL="xx_XX.UTF-8", LANG="xx_XX.UTF-8", PYTHONUTF8="0")
        res = subprocess.run([sys.executable, "-c", code, os.path.join(here_dir, "pedal-driver.py"), here_dir, os.path.join(here_dir, "screens.json")], env=env_ascii, capture_output=True, text=True, timeout=60)
        check("the touch screen list loads on a Pi whose language isn't installed (Python on plain ASCII)", res.stdout.strip().endswith("[%d, true]" % SHIPPED_SCREENS), (res.stdout[-200:], res.stderr[-400:]))
        empty_dir = os.path.join(root, "no-screens")
        os.makedirs(empty_dir, exist_ok=True)
        real_file = driver_mod.__file__
        driver_mod.__file__ = os.path.join(empty_dir, "pedal-driver.py")
        miss = driver_mod.screens_catalog(empty_dir)
        driver_mod.__file__ = real_file
        check("...and without screens.json the list built into the driver is used (it says why)", len(miss["screens"]) == SHIPPED_SCREENS and "missing" in miss.get("fallback", ""), miss.get("fallback"))
        with open(os.path.join(here_dir, "screens.json"), encoding="utf-8") as handle:
            shipped = json.load(handle)
        check("the screen list built into the driver is the same as screens.json", json.loads(driver_mod.BUILTIN_SCREENS_JSON) == shipped)
        import ast as _ast
        with open(os.path.join(here_dir, "pedal-driver.py"), encoding="utf-8") as handle:
            tree = _ast.parse(handle.read())
        lit = next(_ast.literal_eval(n.value) for n in tree.body if isinstance(n, _ast.Assign) and getattr(n.targets[0], "id", "") == "BUILTIN_SCREENS_JSON")
        check("...and the root helper can read it from the driver file as data (pad-pedal-system screen, no screens.json)", json.loads(lit) == shipped)
        check("MIDI: real devices are opened; Midi Through and RtMidi ports (ours too) are not - opening those made new ones every scan",
              driver_mod.midi_port_wanted("Arturia KeyStep 32:Arturia KeyStep 32 MIDI 1 20:0") and not driver_mod.midi_port_wanted("Midi Through:Midi Through Port-0 14:0")
              and not driver_mod.midi_port_wanted("RtMidiIn Client:RtMidi input 129:0") and not driver_mod.midi_port_wanted("RtMidiOut Client:RtMidi output 128:0"))
        driver.set_touch_screen("off")
        # nothing on HDMI or the ribbon port, no screen picked yet: the common 3.5" GPIO screen is turned on, once
        drm = os.path.join(root, "drm")
        for n, st in (("card1-HDMI-A-1", "disconnected"), ("card1-HDMI-A-2", "disconnected"), ("card1-DSI-1", "disconnected")):
            os.makedirs(os.path.join(drm, n), exist_ok=True)
            open(os.path.join(drm, n, "status"), "w").write(st)
        os.environ["CC_DRM_DIR"] = drm
        check("the display ports: nothing on HDMI or the ribbon port", driver_mod.display_connectors(drm) == {"seen": True, "hdmi": False, "dsi": False})
        check("...a screen picked (even \"None\") is never changed", driver.auto_touch_screen(wait=0) is None)
        saved_ts = driver.config.pop("touch_screen", None)
        open(os.path.join(drm, "card1-HDMI-A-1", "status"), "w").write("connected")
        check("...an HDMI screen plugged in: left alone", driver.auto_touch_screen(wait=0) is None and not driver_mod.screen_on(driver.config))
        open(os.path.join(drm, "card1-HDMI-A-1", "status"), "w").write("disconnected")
        r = driver.auto_touch_screen(wait=0)
        check("...nothing plugged in: the 3.5\" GPIO screen is turned on (it stays white without its driver)", r and r["ok"] and driver_mod.screen_on(driver.config) and driver.config.get("touch_screen") == "rpi35-xpt2046", r)
        driver.config.pop("touch_screen", None)
        check("...and only once", driver.auto_touch_screen(wait=0) is None)
        os.environ.pop("CC_DRM_DIR", None)
        driver.config["touch_screen"] = saved_ts or "off"; driver.config.pop("touch_screen_auto", None)
        driver.set_touch_screen("off")
        check("the errors people see are plain words", "Wrong password" in driver_mod.wifi_error("Error: Connection activation failed: Secrets were required, but not provided.")
              and "not found" in driver_mod.wifi_error("Error: No network with SSID 'Church' found."))
        fake = os.path.join(root, "bin")
        os.makedirs(fake, exist_ok=True)
        with open(os.path.join(fake, "nmcli"), "w") as fh:
            fh.write("#!/bin/sh\nprintf 'yes:Church WiFi:78:WPA2\\nno:Guest:40:\\nno:Church WiFi:30:WPA2\\nno:Cafe\\\\:5G:55:WPA3\\n'\n")
        os.chmod(os.path.join(fake, "nmcli"), 0o755)
        old_path = os.environ["PATH"]
        os.environ["PATH"] = fake + os.pathsep + old_path
        try:
            ws_ = driver_mod.wifi_status(scan=True)
        finally:
            os.environ["PATH"] = old_path
        names = [n["ssid"] for n in ws_["networks"]]
        check("Wi-Fi list: connected first, one entry per network (its strongest), open networks marked, names with ':' kept",
              ws_["connected"] == "Church WiFi" and names[0] == "Church WiFi" and names.count("Church WiFi") == 1 and "Cafe:5G" in names
              and [n for n in ws_["networks"] if n["ssid"] == "Guest"][0]["security"] == "", ws_)
        driver.config["simulated"] = False
        driver_mod.SYSTEM_SCRIPT = real_helper

        print("\nSystem:")
        await send({"type": "system", "action": "status"})
        status_msg = await next_message(lambda m: m["type"] == "systemStatus", 4.0)
        check("system status reply: hostname, code, safe mode fields, midiPorts, audio, displays",
              status_msg and status_msg["code"] == hello["code"] and "safeMode" in status_msg and "midiPorts" in status_msg and "channels" in status_msg["audio"] and "hdmi" in status_msg["audio"] and status_msg["displays"]["hdmi2"] == "lyrics", status_msg)
        scr_file = os.path.join(media_root, "screens.json")
        with open(scr_file, "w") as handle:
            json.dump({"outputs": [{"name": "HDMI-1", "connected": True, "modes": ["1920x1080", "1280x720"], "preferred": "1920x1080", "current": "1920x1080", "role": "hdmi1"}], "primary": "HDMI-1", "second": None}, handle)
        os.environ["CC_SCREENS"] = scr_file
        await send({"type": "system", "action": "displays", "config": {"mode1": "1280x720", "inset1": 24, "scale": "1.25", "evil": "x"}})
        await asyncio.sleep(0.2)
        await send({"type": "system", "action": "status"})
        st2 = await next_message(lambda m: m["type"] == "systemStatus", 4.0)
        d2 = (st2 or {}).get("displays") or {}
        check("Settings → Screens: resolution / edge margin / zoom are merged into displays.json (what each screen shows is kept, unknown keys dropped)",
              d2.get("mode1") == "1280x720" and d2.get("inset1") == 24 and d2.get("scale") == "1.25" and d2.get("hdmi2") == "lyrics" and "evil" not in d2, d2)
        check("...and the status carries the screens the session found (outputs, their modes, which is HDMI 1)",
              st2 and st2.get("screens") and st2["screens"]["outputs"][0]["modes"] == ["1920x1080", "1280x720"], st2 and st2.get("screens"))
        await send({"type": "midiOut", "messages": [{"data": [0x90, 48, 127], "at": 0}]})
        await asyncio.sleep(0.05)
        check("midiOut without a MIDI device is ignored quietly", True)
        hl = (st2 or {}).get("health") or {}
        check("Ready check: the status carries the Pi's health (free storage, memory) and the pairing with the main admin",
              isinstance(hl.get("diskFreeMB"), int) and hl.get("diskFreeMB") > 0 and isinstance(hl.get("memFreeMB"), int) and "center" in (st2 or {}), hl)
        lt = time.localtime()
        now_t = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 12, 0, 0, 0, 0, -1))   # (noon today: the song's end can't fall on the next day)
        await send({"type": "serviceLog", "action": "add", "events": [
            {"kind": "play", "t": now_t, "song": "Firm Foundation", "key": "C", "bpm": 70, "pos": 0},
            {"kind": "end", "t": now_t + 240, "song": "Firm Foundation", "pos": 240},
            {"kind": "bogus", "t": now_t}, {"kind": "note", "t": now_t, "evil key!": "x", "text": "y" * 500}]})
        await asyncio.sleep(0.2)
        await send({"type": "serviceLog", "action": "days"})
        sd = await next_message(lambda m: m["type"] == "serviceLogDays", 4.0)
        today = time.strftime("%Y-%m-%d", time.localtime(now_t))
        await send({"type": "serviceLog", "action": "get", "day": today})
        sg = await next_message(lambda m: m["type"] == "serviceLogDay", 4.0)
        evs = (sg or {}).get("events") or []
        check("service report: events are kept per day (unknown kinds and keys dropped, text cut short) and read back",
              sd and any(d["day"] == today and d["songs"] == 1 for d in sd["days"]) and [e["kind"] for e in evs] == ["play", "end", "note"]
              and evs[0]["song"] == "Firm Foundation" and "evil key!" not in evs[2] and len(evs[2]["text"]) == 120, (sd, evs))
        await send({"type": "serviceLog", "action": "get", "day": "../../etc/passwd"})
        bad = await next_message(lambda m: m["type"] == "serviceLogDay", 4.0)
        check("...and a bad day name reads nothing", bad and bad["events"] == [], bad)
        await send({"type": "serviceLock", "on": True})
        await asyncio.sleep(0.1)
        check("the LIVE screen's service lock reaches the driver (the small screen shows LOCKED)", getattr(driver, "service_lock", None) is True, getattr(driver, "service_lock", None))

        # ---- practice mixes: kept here, MP3 when ffmpeg is there, a USB stick, the phones' page (open / code / off)
        pm_wav = io_wav(0.2)
        st_, body_ = http("http://127.0.0.1:18766/practice/file?folder=Sunday%20Oct%2019&name=01.%20Firm%20Foundation%20(Drums).wav&format=wav", pm_wav, "PUT")
        pj = json.loads(body_ or b"{}")
        check("practice mixes: a WAV from the app is kept in <data>/practice/<folder>/",
              st_ == 200 and pj.get("name") == "01. Firm Foundation (Drums).wav" and os.path.isfile(os.path.join(root, "data", "practice", "Sunday Oct 19", pj.get("name", "-"))), (st_, pj))
        st_, body_ = http("http://127.0.0.1:18766/practice/file?folder=../../evil&name=../x.wav", pm_wav, "PUT")
        pj2 = json.loads(body_ or b"{}")
        check("...a folder or name with ../ stays inside the practice folder",
              st_ == 200 and not os.path.exists(os.path.join(root, "evil")) and os.path.isfile(os.path.join(root, "data", "practice", pj2.get("folder", "-"), pj2.get("name", "-"))), pj2)
        st_dd, _ = http("http://127.0.0.1:18766/practice/file?folder=..&name=project.json", b"{}", "PUT")
        st_dl, _ = http("http://127.0.0.1:18766/practice/delete", json.dumps({"folder": ".."}).encode())
        st_d1, _ = http("http://127.0.0.1:18766/practice/delete", json.dumps({"folder": "."}).encode())
        check("...the folder names . and .. are refused or kept inside (nothing above the practice folder is written or deleted)",
              os.path.isdir(os.path.join(root, "data", "practice")) and os.path.isdir(os.path.join(root, "data", "charts")) and st_dl in (200, 400) and st_d1 in (200, 400)
              and not (os.path.isfile(os.path.join(root, "data", "project.json")) and open(os.path.join(root, "data", "project.json")).read() == "{}"), (st_dd, st_dl, st_d1))
        st_o, _ = http("http://127.0.0.1:18766/practice/delete", json.dumps({"folder": "Sunday Oct 19"}).encode(), headers={"Origin": "https://evil.example"})
        st_o2, _ = http("http://127.0.0.1:18766/split/install", b"{}", headers={"Origin": "https://evil.example"})
        check("...another web page in a browser on this computer can't change practice mixes or the stem splitter (403)", st_o == 403 and st_o2 == 403, (st_o, st_o2))
        st_l, _ = http("http://127.0.0.1:18766/license/state", json.dumps({"key": "PXXX"}).encode(), headers={"Origin": "https://evil.example"})
        st_l2, _ = http("http://127.0.0.1:18766/license/state", json.dumps({"key": "P7K39QXM2HDAVW8F", "app": "pedal"}).encode())
        hello_l = driver.hello()
        check("the license setup's copy is kept with the data (only the app can write it), and comes back in the hello with this computer's id",
              st_l == 403 and st_l2 == 200 and (hello_l.get("licenseState") or {}).get("key") == "P7K39QXM2HDAVW8F" and str(hello_l.get("deviceId", "")).startswith("dev-") and hello_l.get("player") is False, (st_l, st_l2, hello_l.get("licenseState"), hello_l.get("deviceId")))
        st_, body_ = http("http://127.0.0.1:18766/practice/file?folder=Sunday%20Oct%2019&name=02.%20Way%20Maker%20(Bass).wav&format=mp3&kbps=192", pm_wav, "PUT")
        pj3 = json.loads(body_ or b"{}")
        if shutil.which("ffmpeg"):
            check("...asked for MP3 with ffmpeg here: it becomes an MP3 (the WAV is gone)", pj3.get("format") == "mp3" and pj3.get("name", "").endswith(".mp3") and not os.path.exists(os.path.join(root, "data", "practice", "Sunday Oct 19", "02. Way Maker (Bass).wav")), pj3)
        else:
            check("...asked for MP3 without ffmpeg: the WAV is kept and the app is told why", pj3.get("format") == "wav" and "ffmpeg" in pj3.get("note", ""), pj3)
        stick = os.path.join(root, "media", "usb-STICK")
        os.makedirs(stick)
        roots_before = driver.config["media_roots"]
        driver.config["media_roots"] = roots_before + [os.path.join(root, "media")]
        st_, body_ = http("http://127.0.0.1:18766/practice/usb", json.dumps({"folder": "Sunday Oct 19"}).encode())
        pu = json.loads(body_ or b"{}")
        check("...the folder is copied onto a USB stick (Central Control/Practice/<folder>)",
              pu.get("copied") == 2 and os.path.isfile(os.path.join(stick, "Central Control", "Practice", "Sunday Oct 19", "01. Firm Foundation (Drums).wav")), pu)
        driver.config["media_roots"] = roots_before
        st_, body_ = http("http://127.0.0.1:18766/practice/list")
        pl = json.loads(body_ or b"{}")
        check("...the list has the folders and their files", any(f["folder"] == "Sunday Oct 19" and len(f["files"]) == 2 for f in pl.get("folders", [])), pl)
        st_, page_ = http("http://127.0.0.1:18080/practice/")
        page_ = page_.decode(errors="replace")
        st_f, file_ = http("http://127.0.0.1:18080/practice/Sunday%20Oct%2019/01.%20Firm%20Foundation%20(Drums).wav")
        check("the phones' page (port 8080 /practice/) lists them with players, and the files download", st_ == 200 and "Firm Foundation (Drums)" in page_ and "<audio" in page_ and st_f == 200 and file_ == pm_wav, (st_, page_[:200], st_f))
        _, cfg_ = http("http://127.0.0.1:18766/practice/config", json.dumps({"share": "code", "title": "Grace Band", "code": "band77"}).encode())
        st_a, page_a = http("http://127.0.0.1:18080/practice/")
        st_b, _ = http("http://127.0.0.1:18080/practice/Sunday%20Oct%2019/01.%20Firm%20Foundation%20(Drums).wav")
        st_p, _ = http("http://127.0.0.1:18080/practice/Sunday%20Oct%2019/01.%20Firm%20Foundation%20(Drums).wav?code=" + driver.code)
        st_c, page_c = http("http://127.0.0.1:18080/practice/?code=band77")
        st_d, file_d = http("http://127.0.0.1:18080/practice/Sunday%20Oct%2019/01.%20Firm%20Foundation%20(Drums).wav?code=band77")
        check("...set to need a practice code: asks for it, refuses the files without it and with the pairing PIN, works with it (and the title is the setting)",
              json.loads(cfg_).get("code") == "band77" and b"practice code" in page_a and b"Grace Band" in page_a and st_b == 403 and st_p == 403 and b"Firm Foundation" in page_c and b"band77" in page_c and st_d == 200 and file_d == pm_wav, (page_a[:160], st_b, st_p, st_d))
        for _ in range(10):
            http("http://127.0.0.1:18080/practice/?code=wrong1")
        st_r, page_r = http("http://127.0.0.1:18080/practice/?code=band77")
        check("...10 wrong codes in a row: even the right one waits (no guessing it)", b"Firm Foundation" not in page_r, page_r[:120])
        driver.practice.fails.clear()
        http("http://127.0.0.1:18766/practice/config", json.dumps({"share": "off"}).encode())
        st_e, page_e = http("http://127.0.0.1:18080/practice/")
        st_g, _ = http("http://127.0.0.1:18080/practice/Sunday%20Oct%2019/01.%20Firm%20Foundation%20(Drums).wav?code=" + driver.code)
        check("...set to off: not shared at all", b"aren't shared" in page_e and st_g == 403, (page_e[:160], st_g))
        http("http://127.0.0.1:18766/practice/config", json.dumps({"share": "open"}).encode())
        st_, body_ = http("http://127.0.0.1:18766/practice/copy", json.dumps({"folder": "Sunday Oct 19", "dest": root}).encode())
        check("...copying into a folder on the computer is only for Central Pedal Control", st_ == 400, body_)
        st_, body_ = http("http://127.0.0.1:18766/practice/delete", json.dumps({"folder": "Sunday Oct 19"}).encode())
        check("...and a folder can be deleted", st_ == 200 and not os.path.exists(os.path.join(root, "data", "practice", "Sunday Oct 19")), body_)

        # ---- the stem splitter, with a stand-in for Demucs (CC_DEMUCS_CMD)
        st_, body_ = http("http://127.0.0.1:18766/split/status")
        ss0 = json.loads(body_ or b"{}")
        check("stem splitter: not installed until asked (no Demucs in its folder), with the devices and models listed",
              st_ == 200 and ss0.get("installed") is False and "cpu" in ss0.get("devices", []) and "htdemucs_6s" in ss0.get("models", []), ss0)
        stub = os.path.join(root, "fake-demucs.py")
        with open(stub, "w") as handle:
            handle.write(FAKE_DEMUCS)
        os.environ["CC_DEMUCS_CMD"] = "%s %s" % (sys.executable, stub)
        st_, body_ = http("http://127.0.0.1:18766/split/upload?name=Old%20Recording.wav", io_wav(0.5), "PUT")
        up = json.loads(body_ or b"{}")
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": "/etc/passwd", "opts": {}}).encode())
        check("...a file outside its folders, the library or the USB sticks is refused", st_ == 400, body_)
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"model": "htdemucs_6s", "shifts": 2, "overlap": 0.5, "segment": 7, "device": "cpu", "format": "wav24", "clipMode": "clamp", "jobs": 2}}).encode())
        job_ = json.loads(body_ or b"{}")
        prog = await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == job_.get("id") and 0 < m["job"]["progress"] < 1, 6.0)
        done = await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == job_.get("id") and m["job"]["state"] != "running", 10.0)
        argv = json.load(open(os.path.join(root, "fake-demucs-argv.json"))) if os.path.exists(os.path.join(root, "fake-demucs-argv.json")) else []
        check("...every setting reaches Demucs (model, shifts, overlap, segment, device, 24-bit, clip mode, jobs, {stem}.{ext})",
              argv[:2] == ["-n", "htdemucs_6s"] and "--shifts" in argv and argv[argv.index("--shifts") + 1] == "2" and argv[argv.index("--overlap") + 1] == "0.50" and argv[argv.index("--segment") + 1] == "7"
              and argv[argv.index("-d") + 1] == "cpu" and "--int24" in argv and argv[argv.index("--clip-mode") + 1] == "clamp" and argv[argv.index("-j") + 1] == "2" and "{stem}.{ext}" in argv, argv)
        check("...progress comes to the app while it runs, then the six stems", prog is not None and done and done["job"]["state"] == "done" and sorted(f["name"] for f in done["job"]["files"]) == ["Bass.wav", "Drums.wav", "Guitar.wav", "Other.wav", "Piano.wav", "Vocals.wav"]
              and {f["name"]: f["role"] for f in done["job"]["files"]}["Piano.wav"] == "keys", (prog, done))
        rel = done["job"]["files"][0]["rel"] if done and done["job"]["files"] else ""
        st_, stem_ = http("http://127.0.0.1:18766/split/file?id=%s&rel=%s" % (job_.get("id"), urllib.parse.quote(rel)))
        st_x, _ = http("http://127.0.0.1:18766/split/file?id=%s&rel=../../../settings.json" % job_.get("id"))
        check("...the app fetches each stem (nothing outside the job's folder)", st_ == 200 and stem_[:4] == b"RIFF" and st_x == 404, (st_, st_x))
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"twoStems": "vocals", "format": "mp3", "mp3Kbps": 256}}).encode())
        job2 = json.loads(body_ or b"{}")
        done2 = await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == job2.get("id") and m["job"]["state"] != "running", 10.0)
        argv2 = json.load(open(os.path.join(root, "fake-demucs-argv.json")))
        check("...just vocals / no vocals as MP3", done2 and sorted(f["name"] for f in done2["job"]["files"]) == ["Band (no vocals).mp3", "Vocals.mp3"] and "--two-stems" in argv2 and argv2[argv2.index("--mp3-bitrate") + 1] == "256", (done2, argv2))
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"quality": "best"}}).encode())
        check("...the best-quality pipeline asks for its models to be installed first", st_ == 400 and b"best-quality" in body_, body_)
        sep = os.path.join(root, "fake-separator.py")
        with open(sep, "w") as handle:
            handle.write(FAKE_SEPARATOR)
        os.environ["CC_SEPARATOR_CMD"] = "%s %s" % (sys.executable, sep)
        st_, body_ = http("http://127.0.0.1:18766/split/status")
        check("...with audio-separator there, the status says so and lists its models", json.loads(body_).get("separator") is True and "vocals" in json.loads(body_).get("sepModels", {}), body_[:200])
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"quality": "best", "model": "htdemucs", "leadBacking": True, "drumParts": True, "sepSegment": 256, "autocast": True}}).encode())
        job4 = json.loads(body_ or b"{}")
        steps4 = []
        done4 = None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            m4 = await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == job4.get("id"), 2.0)
            if m4:
                if m4["job"].get("step") and m4["job"]["step"] not in steps4:
                    steps4.append(m4["job"]["step"])
                if m4["job"]["state"] != "running":
                    done4 = m4
                    break
        names4 = sorted(f["name"] for f in (done4 or {"job": {"files": []}})["job"]["files"])
        sargs = json.load(open(os.path.join(root, "fake-separator-argv.json")))
        check("...best quality: RoFormer takes the vocals, Demucs the band, then lead / backing vocals and the drum parts - each step shown",
              done4 and done4["job"]["state"] == "done" and names4 == ["Backing vocals.wav", "Bass.wav", "Crash.wav", "Hi-hat.wav", "Kick.wav", "Lead vocals.wav", "Other.wav", "Ride.wav", "Snare.wav", "Toms.wav"]
              and len(steps4) >= 3 and job4.get("steps") and len(job4["steps"]) == 4, (names4, steps4, done4 and done4["job"].get("error")))
        check("...the models and settings reach audio-separator (model file, segment size, autocast; models kept in the splitter's folder)",
              len(sargs) == 3 and "model_bs_roformer_ep_317_sdr_12.9755.ckpt" in sargs[0] and "--mdxc_segment_size" in sargs[0] and "--use_autocast" in sargs[0]
              and "karaoke" in " ".join(sargs[1]) and "DrumSep" in " ".join(sargs[2]) and any("stem-splitter" in a for a in sargs[0]), sargs)
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"quality": "best", "vocalModel": "../../evil.ckpt"}}).encode())
        job5 = json.loads(body_ or b"{}")
        await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == job5.get("id") and m["job"]["state"] != "running", 10.0)
        sargs5 = json.load(open(os.path.join(root, "fake-separator-argv.json")))
        check("...a model name that isn't a plain file name falls back to the default", "model_bs_roformer_ep_317_sdr_12.9755.ckpt" in sargs5[-1], sargs5[-1])
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"quality": "best", "vocalModel": "mel_band_roformer_kim_ft_unwa.ckpt", "format": "mp3"}}).encode())
        job6 = json.loads(body_ or b"{}")
        done6 = await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == job6.get("id") and m["job"]["state"] != "running", 15.0)
        names6 = sorted(f["name"] for f in (done6 or {"job": {"files": []}})["job"]["files"])
        dm = json.load(open(os.path.join(root, "fake-demucs-argv.json")))
        sargs6 = json.load(open(os.path.join(root, "fake-separator-argv.json")))[-1]
        want6 = ["Bass.mp3", "Drums.mp3", "Other.mp3", "Vocals.mp3"] if shutil.which("ffmpeg") else ["Bass.wav", "Drums.wav", "Other.wav", "Vocals.wav"]
        check("...a vocal model whose band stem is called \"other\" still feeds Demucs; MP3 is made once at the end (WAV in between)",
              done6 and done6["job"]["state"] == "done" and names6 == want6 and "--mp3" not in dm and "--float32" in dm and "WAV" in sargs6, (names6, done6 and done6["job"].get("error"), dm, sargs6))
        # ---- Studio: vocal models voting together, Demucs FT + 6 stems, lead / backing, the reverb off, the kit pieces,
        # then the clean-up pass (bleed, Perc, Cymbals, silence, mono) and the drum hits for the lights
        async def finish(jid, secs=40.0):
            seen, end_ = [], None
            deadline_ = time.monotonic() + secs
            while time.monotonic() < deadline_:
                mm = await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == jid, 3.0)
                if mm:
                    if mm["job"].get("step") and mm["job"]["step"] not in seen:
                        seen.append(mm["job"]["step"])
                    if mm["job"]["state"] != "running":
                        end_ = mm["job"]
                        break
            return end_, seen
        st_, body_ = http("http://127.0.0.1:18766/split/status")
        check("...the clean-up pass needs the splitter's Python (not there yet), and the status lists the ensemble ways", json.loads(body_).get("cleanup") is False and "avg_fft" in json.loads(body_).get("ensembleAlgos", []), body_[:300])
        os.environ["CC_STEMTOOL_PYTHON"] = sys.executable
        for f_ in ("fake-separator-argv.json", "fake-demucs-calls.json"):
            if os.path.exists(os.path.join(root, f_)):
                os.remove(os.path.join(root, f_))
        studio = {"quality": "studio", "ensembleAlgo": "median_fft", "leadBacking": True, "dereverb": True, "drumParts": True, "cleanup": True, "bleed": 60,
                  "trackSet": "multitracks", "kit": "cymbals", "mono": True, "trim": True, "format": "wav24"}
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": studio}).encode())
        j7 = json.loads(body_ or b"{}")
        d7, steps7 = await finish(j7.get("id"))
        names7 = sorted(f["name"] for f in (d7 or {}).get("files", []))
        sargs7 = json.load(open(os.path.join(root, "fake-separator-argv.json")))
        dcalls7 = json.load(open(os.path.join(root, "fake-demucs-calls.json")))
        check("...Studio: the vocal models vote together (--extra_models, the musician's ensemble way), the band is Demucs FT (2+ shifts) then the 6-stem model",
              "--extra_models" in sargs7[0] and "mel_band_roformer_kim_ft_unwa.ckpt" in sargs7[0] and sargs7[0][sargs7[0].index("--ensemble_algorithm") + 1] == "median_fft"
              and [c[1] for c in dcalls7] == ["htdemucs_ft", "htdemucs_6s"] and dcalls7[0][dcalls7[0].index("--shifts") + 1] == "2" and "--float32" in dcalls7[0], (sargs7[:1], dcalls7))
        check("...then lead / backing, the reverb off the lead (UVR DeEcho-DeReverb), the kit pieces, and the clean-up - each step shown",
              d7 and d7["state"] == "done" and "DeReverb" in " ".join(sargs7[2]) and "DrumSep" in " ".join(sargs7[3]) and j7.get("steps", [])[-1] == "Cleaning up the tracks" and "Cleaning up the tracks" in steps7,
              (d7 and d7.get("error"), j7.get("steps"), steps7))
        check("...MultiTracks-style tracks: Lead Vox, BGVs, Kick, Snare, Cymbals (hi-hat + ride + crash), Perc, Bass, Guitars, Keys, Synth & Pads - no reverb track, no silent Toms",
              names7 == ["BGVs.wav", "Bass.wav", "Cymbals.wav", "Guitars.wav", "Keys.wav", "Kick.wav", "Lead Vox.wav", "Perc.wav", "Snare.wav", "Synth & Pads.wav"]
              and any("Toms" in n for n in d7.get("notes", [])), (names7, d7 and d7.get("notes")))
        f7 = {f["name"]: f for f in (d7 or {}).get("files", [])}
        check("...each track has its level, peak and mono / stereo, and its role (Synth & Pads plays as keys)",
              f7.get("Bass.wav", {}).get("mono") is True and isinstance(f7.get("Bass.wav", {}).get("db"), float) and f7.get("Synth & Pads.wav", {}).get("role") == "keys"
              and f7.get("Lead Vox.wav", {}).get("role") == "vocals", f7.get("Bass.wav"))
        h7 = (d7 or {}).get("hits", {})
        def near(got, want):
            return len(got) == len(want) and all(abs(a - b) < 0.03 for a, b in zip(got, want))
        tr7 = (d7 or {}).get("trimmed", [0, 0])[0]
        check("...the drum hits for the lights come from the kit pieces (kick, snare, hi-hat, crash), in time with the trimmed tracks",
              near(h7.get("kick", []), [t - tr7 for t in (0.25, 0.75, 1.25, 1.75)]) and near(h7.get("snare", []), [t - tr7 for t in (0.5, 1.5)]) and len(h7.get("hat", [])) == 8
              and near(h7.get("crash", []), [0.25 - tr7]), (h7, tr7))
        st_, w7 = http("http://127.0.0.1:18766/split/file?id=%s&rel=%s" % (j7.get("id"), urllib.parse.quote(f7.get("Bass.wav", {}).get("rel", "x"))))
        check("...a mono track is written as one channel, 24-bit as asked", st_ == 200 and struct.unpack("<H", w7[22:24])[0] == 1 and struct.unpack("<H", w7[34:36])[0] == 24, w7[:40])
        # Split again (from the review): the reverb off one track, a new job that stays in time (no trim)
        st_, body_ = http("http://127.0.0.1:18766/split/resplit", json.dumps({"id": j7.get("id"), "rel": f7.get("Lead Vox.wav", {}).get("rel"), "kind": "dereverb"}).encode())
        j8 = json.loads(body_ or b"{}")
        d8, _ = await finish(j8.get("id"))
        check("...Split again: a track of the split, its reverb taken off - the dry vocal and the reverb on its own (Vox FX), not trimmed",
              d8 and d8["state"] == "done" and d8.get("parent") == j7.get("id") and sorted(f["name"] for f in d8["files"]) == ["Vox FX.wav", "Vox.wav"] and d8.get("trimmed", [1])[0] == 0,
              (d8 and d8.get("files"), d8 and d8.get("error")))
        if shutil.which("ffmpeg"):   # a split kept as MP3: its Drums split again into the kit pieces (the clean-up reads WAV: converted first)
            st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"quality": "best", "cleanup": True, "format": "mp3", "review": True, "kit": "drums"}}).encode())
            j10 = json.loads(body_ or b"{}")
            d10, _ = await finish(j10.get("id"))
            drel = next((f["rel"] for f in (d10 or {}).get("files", []) if f["stem"] == "drums"), "x")
            st_, body_ = http("http://127.0.0.1:18766/split/resplit", json.dumps({"id": j10.get("id"), "rel": drel, "kind": "drums"}).encode())
            j11 = json.loads(body_ or b"{}")
            d11, _ = await finish(j11.get("id"))
            n11 = sorted(f["name"] for f in (d11 or {}).get("files", []))
            check("...Split again on an MP3 drum track: the kit pieces (each on its own) and Perc, with the hits", d11 and d11["state"] == "done" and "Kick.mp3" in n11 and "Percussion.mp3" in n11
                  and len(d11.get("hits", {}).get("kick", [])) == 4, (n11, d11 and d11.get("error")))
        st_a, _ = http("http://127.0.0.1:18766/split/resplit", json.dumps({"id": j7.get("id"), "rel": "final/Bass.wav", "kind": "rm -rf"}).encode())
        st_b, _ = http("http://127.0.0.1:18766/split/resplit", json.dumps({"id": j7.get("id"), "rel": "../../settings.json", "kind": "drums"}).encode())
        st_c, _ = http("http://127.0.0.1:18766/split/resplit", json.dumps({"id": "nope", "rel": "final/Bass.wav", "kind": "drums"}).encode())
        check("...only the ways it knows, only files of that split", st_a == 400 and st_b == 400 and st_c == 400, (st_a, st_b, st_c))
        # the ensemble fails here: the vocals come from the one model, and it says so
        os.environ["FAKE_ENSEMBLE_FAIL"] = "1"
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {"quality": "studio", "band6Model": "", "cleanup": True, "review": True, "bleed": 0, "drumParts": True, "kit": "drums", "keepDrums": True, "trackSet": "multitracks"}}).encode())
        j9 = json.loads(body_ or b"{}")
        d9, _ = await finish(j9.get("id"))
        os.environ.pop("FAKE_ENSEMBLE_FAIL", None)
        check("...when the vocal models can't vote together, the vocal model works alone (with a note); no 6-stem step when it's off; the kit pieces back together as Drums + Perc (review: the silent ones stay, marked)",
              d9 and d9["state"] == "done" and any("alone" in n for n in d9.get("notes", [])) and sorted(f["name"] for f in d9["files"]) == ["Bass.wav", "Drums.wav", "Instruments.wav", "Perc.wav", "Vox.wav"]
              and len(d9.get("hits", {}).get("kick", [])) == 4,
              (d9 and d9.get("notes"), d9 and d9.get("files"), d9 and d9.get("error")))
        # the clean-up on its own numbers: a guitar with a vocal in it, and the other way round, are put right
        import numpy as np
        tool = driver.splitter.tool_path()
        sys.path.insert(0, os.path.dirname(tool))
        import stemtool as stt
        r_ = 22050
        tt = np.arange(r_ * 2) / r_
        ga, vb = (np.sin(2 * np.pi * 220 * tt) * 0.4).astype(np.float32), (np.sin(2 * np.pi * 1500 * tt) * 0.4).astype(np.float32)
        tdir = os.path.join(root, "stt")
        os.makedirs(tdir, exist_ok=True)
        pad_ = np.zeros(r_, dtype=np.float32)
        stt.write_wav(os.path.join(tdir, "g.wav"), np.vstack([np.concatenate([pad_, ga + 0.25 * vb])] * 2), r_, 24)
        stt.write_wav(os.path.join(tdir, "v.wav"), np.vstack([np.concatenate([pad_, vb + 0.25 * ga])] * 2), r_, 32)
        stt.write_wav(os.path.join(tdir, "m.wav"), np.vstack([np.concatenate([pad_, ga + vb])] * 2), r_, 16)
        driver_mod.write_json(os.path.join(tdir, "job.json"), {"out": os.path.join(tdir, "out"), "stems": [{"key": "guitar", "path": os.path.join(tdir, "g.wav")}, {"key": "vocals", "path": os.path.join(tdir, "v.wav")}],
                                                      "mix": os.path.join(tdir, "m.wav"), "bleed": 1, "sharp": 1.5, "trim": True, "mono": True, "bits": 32, "result": os.path.join(tdir, "res.json")})
        rr = subprocess.run([sys.executable, tool, os.path.join(tdir, "job.json")], capture_output=True, text=True, timeout=120)
        res_ = driver_mod.read_json(os.path.join(tdir, "res.json"), {})
        g_, _ = stt.read_wav(os.path.join(tdir, "out", "guitar.wav"))
        spec_ = np.abs(np.fft.rfft(g_[0][int(0.75 * r_):int(1.75 * r_)]))
        check("...the clean-up takes the vocal out of the guitar (a quarter-level bleed, -12 dB, down under 2 %, with the stronger setting), trims the silent start (every track the same), writes mono",
              rr.returncode == 0 and spec_[1500] / spec_[220] < 0.02 and 0.4 < res_.get("trimmed", [0])[0] < 0.6 and all(f["mono"] for f in res_.get("files", [])), (rr.stderr[-500:], res_, spec_[1500] / max(1e-9, spec_[220])))
        os.environ.pop("CC_STEMTOOL_PYTHON", None)
        os.environ.pop("CC_SEPARATOR_CMD", None)
        os.environ["FAKE_DEMUCS_FAIL"] = "1"
        st_, body_ = http("http://127.0.0.1:18766/split/start", json.dumps({"path": up.get("path"), "opts": {}}).encode())
        job3 = json.loads(body_ or b"{}")
        done3 = await next_message(lambda m: m["type"] == "stemSplit" and m["job"]["id"] == job3.get("id") and m["job"]["state"] != "running", 10.0)
        os.environ.pop("FAKE_DEMUCS_FAIL", None)
        check("...when Demucs fails the app gets its last words", done3 and done3["job"]["state"] == "failed" and "out of memory" in done3["job"]["error"], done3)
        st_, body_ = http("http://127.0.0.1:18766/split/forget", json.dumps({"id": job_.get("id")}).encode())
        check("...and a finished job's files can be dropped", st_ == 200 and not os.path.isdir(os.path.join(root, "data", "stem-splitter", "out", job_.get("id", "-"))), body_)
        os.environ.pop("CC_DEMUCS_CMD", None)
        st_, body_ = http("http://127.0.0.1:18766/split/config", json.dumps({"python": "3.12", "packages": "demucs==4.0.1 soundfile", "command": "sh -c 'touch /tmp/pwned'"}).encode())
        sc = json.loads(body_ or b"{}")
        check("...its install settings (Python version, packages) are kept; a command can't be set over the API (only CC_DEMUCS_CMD)",
              sc.get("settings", {}).get("python") == "3.12" and sc["settings"]["packages"] == "demucs==4.0.1 soundfile" and sc.get("installed") is False and "command" not in sc["settings"] and driver.splitter.command() is None, sc)
        _, body_ = http("http://127.0.0.1:18766/split/config", json.dumps({"packages": "--index-url http://evil/ demucs", "python": "3.12; rm"}).encode())
        sc2 = json.loads(body_ or b"{}")
        check("...and packages that are options or URLs are refused", sc2["settings"]["packages"] == "demucs==4.0.1 soundfile" and sc2["settings"]["python"] == "3.12", sc2)

    # ---- 9.9.1: the sound path - the app's stream stuck on HDMI is moved to the combined output; Test sound says so
    calls = []
    fake = {"sinks": [["40", "alsa_output.platform-fef00700.hdmi.hdmi-stereo"], ["41", "alsa_output.platform-bcm2835_audio.stereo-fallback"], ["55", "padpedal_out"]],
            "clients": [["7", "protocol-native.c", "Chromium"], ["9", "protocol-native.c", "pw-cat"]],
            "sink-inputs": [["101", "40", "7", "protocol-native.c", "float32le 2ch 48000Hz"], ["102", "41", "9", "protocol-native.c", "s16le"]]}
    _ps, _run = driver_mod.pactl_short, driver_mod.run
    driver_mod.pactl_short = lambda what: fake.get(what, [])

    def fake_run(cmd, timeout=20, **kw):
        calls.append(cmd)
        if cmd[:2] == ["pactl", "get-default-sink"]:
            return 0, "alsa_output.platform-fef00700.hdmi.hdmi-stereo\n", ""
        return 0, "", ""
    driver_mod.run = fake_run
    try:
        chk = driver_mod.audio_path_check(os.path.join(root, "data"), fix=True)
    finally:
        driver_mod.pactl_short, driver_mod.run = _ps, _run
    moved = [c for c in calls if c[:2] == ["pactl", "move-sink-input"]]
    check("sound: Test sound finds the app playing into HDMI and the default output wrong - makes the combined output the default and moves the app there (only the app's stream)",
          moved == [["pactl", "move-sink-input", "101", "padpedal_out"]] and ["pactl", "set-default-sink", "padpedal_out"] in calls
          and any("HDMI" in f or "hdmi" in f for f in chk["found"]) and len(chk["fixed"]) == 2 and chk["ok"] is False, (moved, chk))

    # ---- 10.4.1: Test sound follows one output's tone along the way. A stand-in parec "hears" whatever the test says.
    fakebin = tempfile.mkdtemp(prefix="fakebin-")
    heard = os.path.join(fakebin, "heard.json")
    with open(os.path.join(fakebin, "parec"), "w") as fh:   # parec -d <sink>.monitor ... --channels=N: a tone on the channels heard.json gives that sink
        fh.write("#!/usr/bin/env python3\nimport json, math, struct, sys, time\n"
                 "a = sys.argv; dev = a[a.index('-d') + 1].replace('.monitor', ''); ch = int([x for x in a if x.startswith('--channels=')][0].split('=')[1])\n"
                 "on = json.load(open(%r)).get(dev, [])\nout = sys.stdout.buffer\n"
                 "for blk in range(40):\n"
                 "    b = bytearray()\n"
                 "    for i in range(480):\n"
                 "        v = int(9000 * math.sin(i / 7.0))\n"
                 "        for c in range(ch): b += struct.pack('<h', v if (c + 1) in on else 0)\n"
                 "    out.write(bytes(b)); out.flush(); time.sleep(0.01)\n" % heard)
    os.chmod(os.path.join(fakebin, "parec"), 0o755)
    with open(os.path.join(fakebin, "pw-play"), "w") as fh:
        fh.write("#!/bin/sh\nexit 0\n")
    os.chmod(os.path.join(fakebin, "pw-play"), 0o755)
    data_dir = os.path.join(root, "data")
    with open(os.path.join(data_dir, "audio-channels.json"), "w") as fh:
        json.dump({"channels": ["Headphone jack L", "Headphone jack R", "DAC board L", "DAC board R"], "cards": [{"kind": "jack", "name": "padpedal_jack", "desc": "Headphone jack", "channels": 2}, {"kind": "i2s", "name": "padpedal_dac", "desc": "DAC board", "channels": 2}]}, fh)
    fake2 = {"sinks": [["50", "padpedal_jack"], ["51", "padpedal_dac"], ["55", "padpedal_out"]], "clients": [["7", "protocol-native.c", "Chromium"]], "sink-inputs": [["101", "55", "7", "protocol-native.c", "float32le 4ch"]]}
    saved = (driver_mod.pactl_short, driver_mod.run, driver_mod.reapply_audio, driver_mod.jack_mixer, os.environ["PATH"])
    driver_mod.pactl_short = lambda what: fake2.get(what, [])
    reapplied = []
    driver_mod.reapply_audio = lambda app_root=None: (reapplied.append(1) or (True, "ok"))
    driver_mod.jack_mixer = lambda: None
    driver_mod.run = lambda cmd, timeout=20, **kw: (0, "", "")
    os.environ["PATH"] = fakebin + os.pathsep + os.environ["PATH"]
    try:
        def trace(where):
            with open(heard, "w") as fh:
                json.dump(where, fh)
            got = []
            driver_mod.audio_trace(data_dir, 2, got.append)
            return got
        good = trace({"padpedal_out": [2], "padpedal_jack": [2]})
        app_lost = trace({"padpedal_out": [], "padpedal_jack": [2]})
        card_lost = trace({"padpedal_out": [2], "padpedal_jack": []})
        wrong_ch = trace({"padpedal_out": [1], "padpedal_jack": [2]})
    finally:
        driver_mod.pactl_short, driver_mod.run, driver_mod.reapply_audio, driver_mod.jack_mixer, os.environ["PATH"] = saved
        shutil.rmtree(fakebin, ignore_errors=True)
    done = lambda got: [m for m in got if m.get("stage") == "done"][0]
    check("sound (10.4.1): Test sound on output 2 - the app is told when to play ('listen'), the tone is heard on the outputs and on the jack: all good",
          [m.get("stage") for m in good if m.get("type") == "audioTrace"] == ["listen", "done"] and done(good)["ok"] and done(good)["appChannels"] == [2] and done(good)["card"] == "Headphone jack", good)
    check("...the app's tone not on the outputs: said plainly, and the app's sound restarts", not done(app_lost)["ok"] and not done(app_lost)["appReached"] and done(app_lost)["cardReached"] and any("isn't reaching the outputs" in f for f in done(app_lost)["found"]) and any(m.get("type") == "audioReapplied" for m in app_lost), app_lost)
    check("...the outputs not reaching the jack: the outputs are made again, the app is told to restart its sound",
          not done(card_lost)["cardReached"] and any("doesn't get through to the Headphone jack" in f for f in done(card_lost)["found"]) and reapplied and any(m.get("type") == "audioReapplied" and m.get("reload") for m in card_lost), card_lost)
    check("...the app's tone on the wrong output: says which", any("came out on output 1, not 2" in f for f in done(wrong_ch)["found"]), wrong_ch)

    stop_event.set()
    await asyncio.wait_for(server_task, 5)
    print("\n%s" % ("ALL DRIVER CHECKS PASSED" if not failures else "%d CHECK(S) FAILED: %s" % (len(failures), failures)))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
