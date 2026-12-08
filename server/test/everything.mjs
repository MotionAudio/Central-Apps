// Everything (everything.js), through the API, against a stand-in GitHub: the owner and the people in STAFF_EMAILS see
// every release of both repos grouped by kind (drafts left out) and the manuals and drawings on the list (a folder's
// files, not its sub-folders); a private file comes as GitHub's short signed link, a public one as its download link,
// a manual as a file with its name; anyone else is refused, and so is a file that isn't on the list.
//   node test/everything.mjs postgres://.../ma [port]
import { spawn } from "node:child_process";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import pg from "pg";

const here = path.dirname(fileURLToPath(import.meta.url));
const db = process.argv[2] || "postgres://postgres@127.0.0.1:55432/ma", port = Number(process.argv[3] || 18951), base = "http://127.0.0.1:" + port;
const S = Date.now(), OWNER = "owner" + S + "@motion.test", STAFF = "staff" + S + "@motion.test", OTHER = "other" + S + "@motion.test";
let fails = 0;
const ok = (c, m, d) => { console.log((c ? "  ✓ " : "  ✗ ") + m + (c || d === undefined ? "" : "   -- " + JSON.stringify(d).slice(0, 400))); if (!c) fails++; };


// ---- a stand-in for GitHub's releases API
const ghCalls = [];
const SIGNED = "/signed/board.zip?sig=abc";
const gh = http.createServer((req, res) => {
  const u = new URL(req.url, "http://x"), send = (o, code) => { res.statusCode = code || 200; res.setHeader("Content-Type", "application/json"); res.end(JSON.stringify(o)); };
  if (req.headers.authorization !== "Bearer ghp_test") return send({ message: "Bad credentials" }, 401);
  if (u.pathname === "/repos/motionaudioorg-web/central-native/releases") return send(u.searchParams.get("page") === "1" ? [
    { tag_name: "boards-pad-pedal-rev-b", name: "Pad Pedal rev B: case and wiring", published_at: "2026-12-07T00:00:00Z", assets: [{ id: 11, name: "boards-pad-pedal-case.zip", size: 2400000 }] },
    { tag_name: "pedal-v11.0.0-11", name: "Central Pedal 11.0.0", published_at: "2026-12-01T00:00:00Z", assets: [{ id: 12, name: "central-pedal-11.0.0-11.zip", size: 840000000 }] },
    { tag_name: "draft-x", draft: true, assets: [] }] : []);
  if (u.pathname === "/repos/motionaudioorg-web/Central-Apps/releases") return send(u.searchParams.get("page") === "1" ? [
    { tag_name: "v10.8.0", name: "Central 10.8.0", published_at: "2026-12-02T00:00:00Z", assets: [{ id: 21, name: "CentralControl-10.8.0-amd64.deb", size: 140000000 }] }] : []);
  if (u.pathname === "/repos/motionaudioorg-web/central-native/releases/assets/11") {
    if (req.headers.accept === "application/octet-stream") { res.statusCode = 302; res.setHeader("Location", "http://127.0.0.1:" + gh.address().port + SIGNED); return res.end(); }
    return send({ id: 11, name: "boards-pad-pedal-case.zip", size: 2400000, browser_download_url: "https://github.com/motionaudioorg-web/central-native/releases/download/x/boards-pad-pedal-case.zip" });
  }
  if (u.pathname === "/repos/motionaudioorg-web/Central-Apps/releases/assets/21") return send({ id: 21, name: "CentralControl-10.8.0-amd64.deb", size: 140000000, browser_download_url: "https://github.com/motionaudioorg-web/Central-Apps/releases/download/v10.8.0/CentralControl-10.8.0-amd64.deb" });
  if (u.pathname === "/repos/motionaudioorg-web/central-native/contents/hardware/pad-pedal/case/stl") return send([{ type: "file", path: "hardware/pad-pedal/case/stl/pad-pedal-deck.stl", name: "pad-pedal-deck.stl", size: 1900000 }, { type: "dir", path: "hardware/pad-pedal/case/stl/x", name: "x" }]);
  if (u.pathname === "/repos/motionaudioorg-web/central-native/contents/docs/PAD-PEDAL.md") { res.setHeader("Content-Type", "text/markdown"); return res.end("# Central Pad Pedal\n"); }
  if (u.pathname.startsWith("/repos/") && u.pathname.includes("/contents/")) return send({ message: "Not Found" }, 404);
  return send({}, 404);
});
await new Promise((r) => gh.listen(0, "127.0.0.1", r));
const mails = [];
const stub = http.createServer((req, res) => { let b = ""; req.on("data", (d) => (b += d)); req.on("end", () => { mails.push(JSON.parse(b || "{}")); res.end('{"id":"x"}'); }); });
await new Promise((r) => stub.listen(0, "127.0.0.1", r));
const srv = spawn(process.execPath, [path.join(here, "..", "src", "index.js")], { env: Object.assign({}, process.env, { DATABASE_URL: db, PORT: String(port), STRIPE_SECRET_KEY: "", RESEND_API_KEY: "re_test", MAIL_FROM: "M <t@motion.test>",
  RESEND_API_URL: "http://127.0.0.1:" + stub.address().port + "/emails", PUBLIC_URL: base, ADMIN_EMAILS: "", OWNER_EMAILS: OWNER, REMINDERS: "off", STATUS_CHECKS: "off", CC_UPDATE_API: "http://127.0.0.1:9", R2_ENDPOINT: "",
  EVERYTHING_GITHUB_API: "http://127.0.0.1:" + gh.address().port, GITHUB_TOKEN: "ghp_test", STAFF_EMAILS: STAFF }), stdio: ["ignore", "pipe", "pipe"] });
let log = ""; srv.stdout.on("data", (d) => (log += d)); srv.stderr.on("data", (d) => (log += d));
for (let i = 0; i < 150 && !/Motion Audio server on/.test(log); i++) await new Promise((r) => setTimeout(r, 100));
const j = async (method, p, body, tok) => { const r = await fetch(base + "/v1" + p, { method, headers: Object.assign({ "Content-Type": "application/json" }, tok ? { Authorization: "Bearer " + tok } : {}), body: body ? JSON.stringify(body) : undefined }); return { status: r.status, body: await r.json().catch(() => ({})) }; };
const waitMail = async (who, re) => { for (let i = 0; i < 50; i++) { const m = mails.filter((x) => x.to && x.to[0] === who && (!re || re.test(x.subject))).pop(); if (m) return m; await new Promise((r) => setTimeout(r, 100)); } return null; };
const codeIn = (m) => (m && (m.subject.match(/(\d{6})/) || m.text.match(/(\d{6})/)) || [])[1];
async function token(email, n) {
  const pw = "pass-" + S + "-" + n;
  await j("POST", "/signup", { email, password: pw, name: ["", "Sam", "Pat", "Lee"][n], device: "t" });
  const conf = await waitMail(email, /Confirm your email/), t = String((conf && conf.text) || "").match(/#confirm-([A-Za-z0-9_-]+)/);
  if (t) await j("POST", "/account/confirm", { token: t[1] });
  const before = mails.length;
  let st = (await j("POST", "/login", { email, password: pw, device: "t2" })).body;
  if (st.token && !st.step) return st.token;
  if (st.step === "phone") st = (await j("POST", "/login/phone", { ticket: st.ticket, phone: "555-01" + n + "-" + String(S).slice(-4) })).body;
  for (let i = 0; i < 50 && !mails.slice(before).some((x) => x.to && x.to[0] === email && /code/i.test(x.subject)); i++) await new Promise((r) => setTimeout(r, 100));
  const codes = mails.slice(before).filter((x) => x.to && x.to[0] === email && /code/i.test(x.subject)).map(codeIn);
  return (await j("POST", "/login/code", { ticket: st.ticket, code: codes[0], emailCode: codes[codes.length - 1], device: "t2" })).body.token;
}
try {
  const owner = await token(OWNER, 1), staff = await token(STAFF, 2), other = await token(OTHER, 3);
  ok((await j("GET", "/me", null, owner)).body.everything === true && (await j("GET", "/me", null, staff)).body.everything === true, "the owner and the staff list see Everything");
  ok((await j("GET", "/me", null, other)).body.everything === false, "someone else doesn't");
  ok((await j("GET", "/admin/everything", null, other)).status === 403, "...and can't read it");
  const ev = (await j("GET", "/admin/everything", null, staff)).body;
  const priv = (ev.repos || []).find((r) => r.id === "private"), pub = (ev.repos || []).find((r) => r.id === "public");
  ok(priv && !priv.error && priv.groups[0].id === "boards" && priv.groups[0].releases[0].files[0].name === "boards-pad-pedal-case.zip", "the private repo's board files, grouped (" + JSON.stringify(priv && priv.groups.map((g) => g.id)) + ")");
  ok(priv.groups.some((g) => g.id === "pedal") && !priv.groups.some((g) => g.releases.some((r) => r.tag === "draft-x")), "the pedal's SD cards; drafts left out");
  ok(pub && pub.groups.some((g) => g.id === "apps" && g.releases[0].files[0].name.startsWith("CentralControl")), "the public repo's apps");
  ok(priv.docs.some((d) => d.files.some((f) => f.name === "pad-pedal-deck.stl")) && priv.docs.some((d) => d.files.some((f) => f.path === "docs/PAD-PEDAL.md")), "the manuals and the case's STLs (folders listed, sub-folders left out)");
  const f = (await j("GET", "/admin/everything/file?repo=private&id=11", null, staff)).body;
  ok(f.url && f.url.endsWith(SIGNED), "a private file: GitHub's short signed link (" + f.url + ")");
  ok(((await j("GET", "/admin/everything/file?repo=public&id=21", null, owner)).body.url || "").startsWith("https://github.com/motionaudioorg-web/Central-Apps/releases/download/"), "a public file: its download link");
  const d = await fetch(base + "/v1/admin/everything/doc?repo=private&path=docs/PAD-PEDAL.md", { headers: { Authorization: "Bearer " + staff } });
  ok(d.ok && (await d.text()).startsWith("# Central Pad Pedal") && /attachment; filename="PAD-PEDAL.md"/.test(d.headers.get("content-disposition") || ""), "a manual comes down as a file");
  ok((await fetch(base + "/v1/admin/everything/doc?repo=private&path=src/main.cpp", { headers: { Authorization: "Bearer " + staff } })).status === 403, "a file that isn't on the list is refused");
  ok((await fetch(base + "/v1/admin/everything/doc?repo=private&path=../x", { headers: { Authorization: "Bearer " + staff } })).status === 400, "no climbing out of the repo");
} catch (e) { ok(false, "threw: " + (e && e.stack || e)); }
srv.kill(); gh.close(); stub.close();
console.log(fails ? "\n" + fails + " failed" : "\nall passed");
process.exit(fails ? 1 : 0);
