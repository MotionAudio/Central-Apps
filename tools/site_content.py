# The words on the website's product pages: the apps, their features, the sound plans and the FAQs.
# tools/make-site.py builds the pages from this. Write it the way docs/VOICE.md says: Sam's voice, plain and human.
# Keep every price, plan name, app name and menu path exact.

SUPPORT_EMAIL = "support@motionaudio.org"   # (the server's SUPPORT_EMAIL default; the Help page shows it)

PLATFORMS = {
    "pedal": "Built in to the Central Pedal",
    "mac": "Mac", "win": "Windows", "linux": "Linux", "ios": "iPhone and iPad", "android": "Android", "web": "Web browser",
}

APPS = [
    {
        "slug": "pedal", "name": "Central Pedal", "icon": "central-pedal", "manual": "/apps/central-pedal.html",
        "tag": "The pedal at the worship leader's feet",
        "lede": "A floor unit that plays your multitracks and pads, shows the band the lyrics and the chart, and runs your guitar or keys rig and a looper. It has a 7-inch touch screen, a 5-inch screen you can read from a step back, 8 footswitches, 14 knobs and 4 sliders, and a little screen beside each control that says what it does. We build and test each one. It's coming in the middle of 2027.",
        "who": ["Worship leader", "Keys player"], "platforms": ["pedal"],
        "buy": {"add": "pedal", "label": "Coming mid 2027", "soon": True, "list": True, "note": "It'll be $650, paid once, with the software already on it. The pedal never needs a key, and it keeps itself up to date."},
        "shot": "pedal-render-hero",
        "renders": ["pedal-render-front", "pedal-render-top", "pedal-render-screens", "pedal-render-right", "pedal-render-back"],
        "render_note": "These are renders of the rev E case, not photos, so the finish on the real one may look a little different. What's on the screens is the real Central Pedal software.",
        "groups": [
            ("On stage", [
                ("The song you're on", "LIVE shows the setlist, the song's key, tempo and time left, and each section as a button, in type big enough to read from where you stand."),
                ("Jump to any section", "Tap a section on the screen or step through them with a footswitch. Vamp keeps the section going until you let it go, and Safe Stop fades everything out instead of cutting it."),
                ("A label beside every control", "Each footswitch, knob and slider has a little screen next to it that says what it does right now. Give a switch a new job and its label changes too. There are 30 on top and 8 more on the back by the sockets."),
                ("Two screens", "The 7-inch is the touch screen. The 5-inch is for reading from a step back: the section and time left, the lyrics, the chart or the setlist. You can move any page from one screen to the other."),
                ("Lock it for the service", "One button locks the settings so nobody changes something by accident mid-song. Ready check looks over the setup before you start."),
                ("Scenes", "Save what's playing right now (the pads, the mix and your instrument) and bring it back later from the screen or a footswitch. It changes over smoothly, not with a jump."),
                ("A report afterwards", "After the service the pedal tells you what played, anything that stopped early, any dropouts and the hottest it got, so you know how it went."),
            ]),
            ("Tracks", [
                ("Multitracks with a click and cues", "Your stems play with a click and spoken cues like \"Verse\" and \"Build\". Each stem has its own fader with mute, solo and pan."),
                ("Your own songs", "Bring MP3s or WAVs on a USB stick, send them from Central Pedal Control, or add them from Central Tracks. If all you've got is a stereo mix, the stem splitter pulls it apart."),
                ("Any key, any tempo", "Play a song in a different key or at a different speed and it still sounds right. The chart changes with it."),
                ("It learns the song", "When a song comes in, the pedal finds the tempo, the beat grid, the key and the big hits, then lays out the sections. You can fix any of it in the song editor."),
                ("Songs flow into each other", "At the end of a song it can stop, load the next one, or go straight into it with no gap."),
            ]),
            ("Pads and effects", [
                ("Pads in all 12 keys", "With Central Pads and Central Pads Extra you get 82 of them. Some are warm, some airy, some are choir or strings, and six of them move in time with the song."),
                ("Morph, freeze and layer", "Stack up to four pads, blend slowly from one to another, or freeze the sound and let it hang while you talk."),
                ("Effects you can see", "Each pad has its own EQ, compressor, drive, filter, phaser, chorus, tremolo, width, delay and reverb, with an LFO to move them. The editor draws each effect while the pad plays."),
                ("Your own sounds", "Load an MP3 or WAV from a USB stick and it becomes a pad. The pedal works out what key it's in, so it stays in tune with every song."),
                ("Auto key", "Turn on Auto key and start playing. A few seconds in, the pedal hears what key your guitar or keyboard is in and moves the pads there. Stop for a moment between songs and it listens again for the next one. A song with tracks keeps its own key."),
                ("Textures underneath", "Two texture channels play under the pads. Think rain, vinyl crackle, or a drone that follows the key."),
            ]),
            ("Instrument and looper", [
                ("Plug in a guitar or bass", "INST A and B take a guitar or bass through real pedals, amps and cabinets. Every knob is on the screen, and you can put any of them on the pedal's own knobs. The tuner is one tap away."),
                ("Keys from a USB keyboard", "Play pianos and synths with up to eight layers, each with its own split, octave and velocity range."),
                ("Play any sound", "With Central Instrument, your guitar can sound like strings, brass, a piano or a synth. The pedal follows what you play, single notes or chords."),
                ("A looper with eight loops", "Record in time with the song or free, then reverse a loop, drop it to half speed or mute it."),
            ]),
            ("Charts and parts", [
                ("Chord charts in any key", "The chart follows the song's key and picks capo shapes for you. It can show Nashville numbers too. If a song has no chart, the pedal can listen to the tracks and write one."),
                ("A part for each player", "Sheet music, guitar and bass tab and a drum chart, written from the chart and from what each track really plays."),
                ("Lyrics on time", "The lyrics follow the song on the 5-inch, so the singers always see the line they're on and the one coming next."),
                ("Practice mixes", "A file of each song for each musician, with their part turned up or left out, slower to learn it, or in another key. They go on a USB stick."),
            ]),
            ("Controls", [
                ("Set the controls your way", "The 8 footswitches, 14 knobs and 4 sliders can each do whatever you want, with a second job when you hold them. MIDI controllers, a Stream Deck or a computer keyboard can learn any job too."),
                ("Touch select", "Give a knob the Touch select job, tap any setting on the screen, and that knob changes it. Handy for a pedal's knob mid-song."),
                ("Saved setups", "Save how you like everything under a name, like \"Sunday\" or \"Youth night\", and bring it all back with one tap."),
                ("Find anything", "Search finds a song, a setlist or any setting and takes you straight there."),
            ]),
            ("Connections", [
                ("Planning Center", "Open a Planning Center plan as a setlist. The songs come in with their keys, tempos, arrangements, charts and tracks."),
                ("CCLI SongSelect", "Bring in SongSelect lyrics and charts. With Central Control, the CCLI line goes on the lyric slides for you."),
                ("MIDI", "Follow MIDI clock for the tempo, and send MIDI to change patches or run lights on the beat. A MIDI keyboard plays the pads or your keys sounds."),
                ("ProPresenter", "Each section of a song can move ProPresenter to its slide, and loading a song can bring up its presentation. Turn it on in Settings under Songs & CCLI."),
                ("A backup pedal", "Give a second pedal the Backup job. It follows the first one without making a sound, and if the first one stops, it carries on from the same spot."),
                ("The I/O port", "A second network jack on the right side is for Central I/O. Plug it into the controller and every stem gets its own channel at the desk. Central I/O is coming in July 2027."),
            ]),
            ("Sound and power", [
                ("Six outputs", "Send the click and cues to the in-ears, the music to front of house and the pads somewhere else. You pick where each part goes in Settings."),
                ("A battery inside", "If someone kicks the power cable out mid-song, the pedal keeps playing. The POWER label on the back shows how much battery is left. It runs from a 45 W USB-C power supply."),
                ("With the rest of your team", "Central Control can get the lyrics and the chart from the pedal, and every track on its own channel over the network for the in-ear mixes. Central Pedal Control gets the songs ready at home and uploads them with the pedal's PIN."),
                ("It updates itself", "It gets every update for free and installs it the next time it starts, never while something is playing. Your songs and settings stay as they are. Each pedal is registered with me before it ships, and only registered pedals get updates."),
            ]),
        ],
        "specs": [
            ("Screens", "7-inch touch screen (1024 × 600) and a 5-inch screen (1280 × 720)"),
            ("Label screens", "38 small screens: 30 on top, 8 on the back"),
            ("Footswitches", "8 stomp switches along the front"),
            ("Knobs", "14. They turn all the way round, and press."),
            ("Sliders", "4, with 60 mm of travel"),
            ("Outputs", "6 × 1/4-inch jacks (OUT 1-2, 3-4, 5-6)"),
            ("Inputs", "2 × 1/4-inch instrument inputs (INST A and B)"),
            ("USB", "4 USB-A for keyboards, MIDI controllers, a Stream Deck and USB sticks"),
            ("Network", "Ethernet and Wi-Fi"),
            ("I/O port", "A second network jack on the right side, for Central I/O"),
            ("Power", "USB-C from a 45 W USB-C power supply, with a battery inside"),
            ("Inside", "A state-of-the-art chip"),
            ("Audio", "48 kHz, 24-bit"),
            ("Size", "About 19.6 × 10.5 inches (498 × 266 mm), sloped 10° toward you"),
        ],
        "screen_groups": [
            ("Playing", "The pages you use while the band plays.", ["pedal-live", "pedal-pads-play", "pedal-tracks", "pedal-instrument-electric", "pedal-instrument-keys", "pedal-looper", "pedal-mixer", "pedal-scenes"]),
            ("Pad editor", "Each pad has its own sound and effects. Most effects get a graph that moves while the pad plays.", ["pedal-pads", "pedal-pad-compressor", "pedal-pad-delay", "pedal-pad-reverb", "pedal-pad-keyboard"]),
            ("Lyrics and charts", "What the band reads. These look best on the 5-inch screen.", ["pedal-stage", "pedal-lyrics", "pedal-chart", "pedal-parts", "pedal-parts-bass", "pedal-parts-drums", "pedal-meters"]),
            ("Songs and setlists", "Getting songs ready during the week.", ["pedal-setlist", "pedal-song", "pedal-song-sections", "pedal-song-tempo", "pedal-song-flow", "pedal-addsongs", "pedal-practice", "pedal-stems"]),
            ("Setting it up", "Done once, then left alone.", ["pedal-firststart", "pedal-configure", "pedal-learn", "pedal-io", "pedal-screens", "pedal-settings", "pedal-settings-audio", "pedal-settings-wifi", "pedal-settings-screens", "pedal-settings-streamdeck", "pedal-settings-packages", "pedal-settings-midi", "pedal-report"]),
            ("On the 5-inch", "The second screen has no touch, so its pages are bigger and have nothing to press.", ["pedal-5-stage", "pedal-5-lyrics", "pedal-5-chart", "pedal-5-setlist", "pedal-5-live", "pedal-5-tracks", "pedal-5-pads", "pedal-5-instrument", "pedal-5-looper", "pedal-5-mixer", "pedal-5-meters", "pedal-5-parts", "pedal-5-scenes"]),
        ],
    },
    {
        "slug": "pedal-control", "name": "Central Pedal Control", "icon": "central-pedal-control", "manual": "/apps/central-pedal-control.html",
        "tag": "Get the pedal ready from home",
        "lede": "This is where the week's prep happens. Build the setlist, add songs and tracks, set up the pads and the instrument, and decide what each button on the pedal does. When you're done, press Upload and it all goes to the pedal.",
        "who": ["Worship leader", "Whoever gets the songs ready"], "platforms": ["mac", "win", "linux", "ios", "android"],
        "buy": {"add": "pedal-control", "label": "Add a Central Pedal Control key", "note": "Yours for good, on two devices, with all future updates. There's one in every church pack."},
        "shot": "pc-tracks", "shots": ["pc-live", "pc-tracks", "pc-pads", "pc-configure", "pc-io"],
        "groups": [
            ("Songs and setlists", [
                ("+ Add songs", "Add your own MP3s or WAVs, a multitrack, a Prime track, or anything from Central Tracks."),
                ("Sections and cues", "Mark where the verses and choruses are, then set the click, the count-in and the spoken cues."),
                ("Split a song into stems", "Got a stereo recording? The stem splitter pulls out drums, bass, keys and vocals so you can use them as stems."),
                ("Setlists", "Put the songs in order and set the key and tempo for each one. You can open plans from Planning Center too."),
            ]),
            ("Sound", [
                ("Pads and effects", "Choose each pad's sound, key and fade time. Add effects to any stem, pad or bus."),
                ("The instrument", "Set up the sound the pedal makes when you plug in a USB keyboard or a guitar."),
                ("Outputs", "Decide where the pedal's sound goes, whether that's the desk, the in-ears or both."),
            ]),
            ("Controls", [
                ("Configure and Learn", "Pick what each button, knob and pedal does, with a different job for a press and a hold. If you've wired your own controls, press Learn and then touch the control."),
                ("See LIVE before Sunday", "The LIVE tab shows exactly what the pedal's buttons will do during the service."),
                ("Saved setups", "Save the whole setup of the pedal and bring it back later with one tap."),
            ]),
            ("Upload and Download", [
                ("Upload", "Sends everything to the pedal over the church Wi-Fi."),
                ("Download", "Pulls the pedal's setup back to your computer, so you can edit it or keep a copy."),
                ("Runs on what you've got", "Mac, Windows, Linux, iPhone, iPad and Android."),
            ]),
        ],
    },
    {
        "slug": "control", "name": "Central Control", "icon": "central-control", "manual": "/apps/central-control.html",
        "tag": "The desk runs the whole service",
        "lede": "Central Control runs the room from the desk: lights, lyrics, slides, cameras, the stream, in-ears and the run sheet. If you have more than one computer back there, give each one its own jobs and they work together.",
        "who": ["Main admin", "Admin", "Production volunteer"], "platforms": ["mac", "win", "linux"],
        "buy": {"add": "admin", "label": "Add a Central Control key", "note": "One computer per key, with ten releases of updates. Every church pack comes with several."},
        "shot": "cc-lights", "shots": ["cc-service", "cc-lights", "cc-slides", "cc-lyrics", "cc-mix", "cc-inears", "cc-video", "cc-devices"],
        "groups": [
            ("Running the service", [
                ("Run sheets", "Answer a few questions and it puts together a timed run sheet. Press Next and the song, lyrics, lights, slides, camera and stream all move on together."),
                ("Pre-service check", "Half an hour before service it checks the pedals, computers, keys, outputs, mics, lights, cameras, screens and the stream. Anything that isn't right shows amber or red, with what to do about it."),
                ("Give each computer its jobs", "When you set up a computer, pick what it handles. That might be lyrics, lights, cameras, in-ears, tracks, the stream mix or slides."),
                ("Talk", "Hold Talk to speak into everyone's in-ears. Tap it quickly to leave it on."),
                ("Find anything", "Press Ctrl+P (⌘P on a Mac) and type. It finds songs, setlists, settings, presets, slide decks and actions like \"Start stream\"."),
            ]),
            ("Lights", [
                ("Your stage in 3D", "See each light where it hangs and where it's pointing, with haze and trusses. Screens and projectors show whatever the real screens are showing."),
                ("Your actual fixtures", "There are 2,272 real lights to choose from, by maker and model. If yours isn't there, you can make a profile for it."),
                ("Program each light", "Colour, brightness, position, zoom, gobo, strobe and effects, changed live."),
                ("Lights that follow the song", "Auto lights change with the song's sections on their own. If you'd rather describe a look, type it and the AI helper builds it."),
                ("Build my stage", "Answer a few questions and it builds the stage, the room and the seating. You can also trace over a floor plan or a photo."),
                ("Your room and seats", "Draw the auditorium and see how the light falls across the congregation."),
                ("Quick slots and simulate", "There are 10 quick slots and the worship leader's setlist. Simulate plays the whole set on screen without touching the real lights."),
            ]),
            ("Lyrics, slides and video", [
                ("Lyrics that follow the track", "The words move with the song. There are 61 backgrounds built in, moving and still, and you can pick one per song or per section. Central Utility brings that to 118."),
                ("A screen for the band", "The confidence monitor shows the current lines in yellow and the next ones in white, with chords, a clock and messages from the booth."),
                ("Design your own slides", "Use themes, templates, transitions and lower thirds. You can bring in pictures, PDFs and PowerPoint files."),
                ("Scripture in seconds", "Type \"John 3:16\" and you get the slides and a caption for the stream. Four Bible translations are built in."),
                ("Cameras and the stream", "Switch cameras for the room and the stream, with slides and lyrics laid over the top. It streams over RTMP, SRT and NDI."),
            ]),
            ("Sound and in-ears", [
                ("The mix", "The pedal's tracks come in as channels with meters and faders. One button records the whole service."),
                ("Up to 64 in-ear mixes", "Each musician picks a mix and then sets their own levels."),
                ("I/O", "One page shows what comes in, what this computer does with it and what goes out."),
            ]),
            ("After the service", [
                ("Automatic shorts", "The built-in AI finds strong moments in the sermon and high points in the worship, and cuts them into vertical clips with captions. Nothing goes out until you've looked at it and approved it."),
                ("Planning Center and CCLI", "Plans come in as setlists. The copyright line goes on screen by itself, and the CCLI report fills itself in."),
            ]),
        ],
    },
    {
        "slug": "usage", "name": "Central Usage", "icon": "central-usage", "manual": "/apps/central-usage.html",
        "tag": "Each musician's chart, sound and mix",
        "lede": "Central Usage is the app for the people on stage. Each musician and singer gets their own chord chart, the lyrics, their instrument sound and their own in-ear mix. It works at church and at home.",
        "who": ["Musician", "Singer"], "platforms": ["mac", "win", "linux", "ios", "android"],
        "buy": {"add": "user", "label": "Add a Central Usage key", "note": "Each key works on two devices, so a player can have one at church and one at home."},
        "shot": "cu-chart", "shots": ["cu-chart", "cu-lyrics", "cu-inears", "cu-instrument"],
        "groups": [
            ("Charts and lyrics", [
                ("A chart that keeps up", "It highlights where the band is in the song. It's in your key and your clef, and it shows your instrument's part."),
                ("The chart you read best", "Chords over the words, Nashville numbers, a lead sheet or notation."),
                ("Lyrics for the singers", "The words move along with the song and the next lines come up before you need them."),
            ]),
            ("Your sound", [
                ("Your own in-ear mix", "Turn the tracks and the band up or down from your own phone or tablet."),
                ("Play an instrument", "Plug in a keyboard or a guitar. There are 136 sounds built in, and the plans add more."),
                ("Plugins you already own", "On a computer you can use your own VST3, Audio Units, CLAP and LV2 plugins."),
            ]),
            ("Studio and controls", [
                ("Studio", "Record ideas and loops. It runs on the same engine as Central Production, and Open in Central Production takes your work straight there."),
                ("Learn any control", "MIDI pedals, footswitches, keyboards and Stream Deck all work. Press Learn and move the control."),
                ("Two people, one device", "User 1 and User 2 can share a computer, each with their own part and mix."),
                ("Change the colours", "You can change any colour in the app."),
            ]),
        ],
    },
    {
        "slug": "services", "name": "Central Services", "icon": "central-services", "manual": "/apps/central-services.html",
        "tag": "Who's serving, sorted",
        "lede": "Central Services is the church's schedule. It shows the services, who's been asked, who said yes, who's away and what's being played, and everyone has it on their phone.",
        "who": ["Everyone in the church", "Schedulers"], "platforms": ["web", "mac", "win", "linux", "ios", "android"],
        "buy": {"add": "services-slot", "label": "Add a Central Services slot", "note": "One slot per person on your teams, paid once. Every church pack comes with some."},
        "shot": "cs-schedule", "shots": ["cs-schedule", "cs-request", "cs-teams"],
        "groups": [
            ("Scheduling", [
                ("Services and requests", "Schedulers set up a service and ask people from the worship and production teams. Each person gets an email and taps yes or no."),
                ("My requests", "Everyone sees what they've been asked to do, and can leave a note if they can't make it."),
                ("Away", "People mark the dates they'll be away, and the schedulers can see them."),
            ]),
            ("Teams and setlists", [
                ("Teams", "See who serves where, and how many of your church's slots you've used."),
                ("Setlists", "Setlists you make in the apps show up here with their keys and tracks."),
                ("Slots, not keys", "Take someone off a team and their slot opens up for the next person."),
            ]),
        ],
    },
    {
        "slug": "production", "name": "Central Production", "icon": "central-production", "manual": None,
        "tag": "Make tracks, pads, sounds and plugins",
        "lede": "Central Production is a free studio for making your own sounds. Record a song, build a pad or an instrument from a few samples, or put together your own reverb. Then use it in your apps, or sell it on Make & sell.",
        "who": ["Anyone making sounds", "Worship leaders", "Creators"], "platforms": ["mac", "win", "linux", "web"],
        "buy": {"free": True, "label": "Open in your browser", "href": "/production/", "note": "It's free. If you have a sound plan, the better sounds show up inside it."},
        "shot": "production", "shots": ["production"],
        "groups": [
            ("Recording and editing", [
                ("Start from what you're making", "File → New project asks what you're making: a track, a loop, a sample, a pad, an instrument, a plugin or a pedal board."),
                ("Multitrack recording", "Count-in, punch in and out, and loop takes. Each track can use its own input on your audio interface, and it measures the latency for you."),
                ("Tempo and time signature", "Change them anywhere in the song. Loops follow your song's tempo and key."),
                ("Mixing and editing", "Sends, buses and automation, a piano roll, and a drum grid with quantize and humanize."),
            ]),
            ("Getting a song ready for the band", [
                ("Move sections around", "Drag the chorus in front of the verse and its music goes with it. You can repeat a section too, or take one out and the rest closes up."),
                ("A new key and tempo", "Key & tempo moves the whole song at once. The MIDI goes to the new key and the audio is re-pitched and stretched to fit. Drums keep their pitch."),
                ("A click and spoken cues", "Make click & guide tracks puts a click on its own track, and a voice that says \"Chorus\" or \"Bridge\" a bar before the section starts."),
                ("Know how loud it is", "The meter in the toolbar shows LUFS and the true peak while the song plays. Check the grade & loudness shows the stars Central Tracks will give your mix before you publish it."),
                ("Run it from a footswitch", "Under Controls, press Learn and then a footswitch, pad or knob on any MIDI controller. It can start and stop the song, record, jump to the next section or set a volume."),
            ]),
            ("Plugins", [
                ("Your VST3 and CLAP plugins, live", "They play on every track while the song plays. Turn a knob and you hear it about a fifth of a second later. You only need to freeze a track if your computer is working hard."),
                ("Play a keyboard through them", "Notes from a MIDI keyboard go through the track's plugins, with only a few milliseconds of delay."),
                ("Delays that stay in time", "Any delay can follow the song's tempo, even when the tempo changes. Pick the note you want, from a whole note down to a 1/32, dotted or triplet."),
                ("Build your own plugins", "Drag in blocks like a filter, delay, reverb or drive, add knobs and wire them up. If you'd rather write code, you can."),
                ("They work in the other apps", "A plugin you make plays on the pedal, in Central Control and Central Usage, on the website and in Production."),
            ]),
            ("Getting your work out", [
                ("Export", "Save as WAV or MP3, as stems, or as an SF2 or SFZ instrument. Plugin automation is included in what you export."),
                ("Straight to the Central Pedal", "Export for Central Pedal makes one zip with the parts, the click, the spoken guide, the chart and the sections. Central Pedal Control reads it as a multitrack, sections and all."),
                ("Install into my apps", "Puts what you made straight into Central Control and Central Usage on this computer."),
                ("Publish", "Send it to Make & sell or Central Tracks, and get paid when people use it."),
                ("Saved to your account", "The desktop app and the website open the same projects."),
            ]),
        ],
    },
]

# who needs which app: (row label, then a mark for each app in APPS order). "yes" / "some" / "".
COMPARE = [
    ("Who uses it", ["Worship leader or keys", "Whoever gets the songs ready", "Main admin and admins", "Musicians and singers", "Everyone", "Anyone making sounds"]),
    ("Plays pads and tracks live", ["yes", "", "yes", "", "", ""]),
    ("Builds setlists and songs", ["yes", "yes", "yes", "", "some", "yes"]),
    ("Chord charts and lyrics", ["yes", "", "yes", "yes", "", ""]),
    ("Lights, slides, cameras and stream", ["", "", "yes", "", "", ""]),
    ("In-ear mixes", ["some", "", "yes", "yes", "", ""]),
    ("An instrument sound", ["yes", "yes", "yes", "yes", "", "yes"]),
    ("Scheduling the team", ["", "", "some", "", "yes", ""]),
    ("Makes tracks, pads and plugins", ["", "", "", "some", "", "yes"]),
    ("How you get it", ["Buy the pedal", "P key (in every pack)", "A key (in every pack)", "U key (in every pack)", "Slots (in every pack)", "Free"]),
]

# the sound plans (prices come from the server's /config; these are the words)
PLANS = [
    {"id": "keys", "name": "Central Keys", "tag": "Pianos, organs, mallets, pads and synths",
     "lede": "Two grand pianos, an upright and some FM pianos. Pipe organs and quieter organs. Vibraphone, marimba and bells. Eighteen stereo pads that each have their own sound, and real electric pianos - a Wurlitzer, a CP80 and a Pianet. Central Pads comes with it.",
     "highlights": ["Steinway B and Kawai grands, and soft versions that really are soft", "Sunday Pad, Ember Pad and Selah Strings, worship pads made from real recordings", "A Wurlitzer, a CP80 and a Pianet T, recorded for real (Greg Sullivan's), and AKAI's Pop Grand", "Presets set up for worship on every sound"],
     "kinds": ["preset", "sound"]},
    {"id": "instrument", "name": "Central Instrument", "tag": "Bass, guitar, strings, brass, drums and loops",
     "lede": "For the musicians who don't play keys. Basses, guitars, strings, brass, woodwinds and drum kits, plus 20 drum grooves and 8 ambient loops in every key. Central Pads comes with it.",
     "highlights": ["Real basses and guitars", "Orchestral strings and brass", "20 drum grooves, from a gospel shuffle to 6/8 Celtic toms", "Ambient loops in all 12 keys, like felt piano, guitar swells, a cello drone and harp"],
     "kinds": ["preset", "sound", "loops", "loop"]},
    {"id": "pads", "name": "Central Pads", "tag": "Pads in every key for the pad pedal",
     "lede": "96 pads in all 12 keys. There are 37 in Central Pads, Central Pads Extra adds 35 more plus six that move in time with the song, and Central Pads More 24 more. They're all true stereo and loop without a seam, and there are swells, risers and transitions to go with them. Every other plan includes it - and twelve plain pads come free with every app.",
     "highlights": ["Sunday Keys, the warm, airy pad most people start with", "Pads made from real piano, strings, harp and organ recordings", "Six moving pads that pulse with the song", "Swells, risers, downlifters and an arrival hit in every key", "Ambient loops and a room bed for the gaps between songs"],
     "kinds": ["pad", "loop", "loops", "sound"]},
    {"id": "plugins", "name": "Central Plugins", "tag": "Better effects on every track, pad and bus",
     "lede": "92 plugins, including EQs, compressors, reverbs, delays, a channel strip, a vocal chain, guitar and bass amps and a drum bus, for the stems, the pads, both buses, the mixer's channels and every track in Central Production. They work in all the apps. 30 of them come free with every app, and the plan gets you the other 62. Central Pads comes with it.",
     "highlights": ["Studio EQ, compressors, a channel strip, a vocal chain and a maximizer", "Halls, plates, a cathedral, spring, gated and shimmer reverbs", "Delays that follow the song's tempo, from analog to shimmer and ducking", "Airwindows classics like ButterComp, Pressure, Tube and Console", "Works in Central Production, Central Control, Central Usage and on the pedal"],
     "kinds": ["preset", "sound"]},
    {"id": "pedals", "name": "Central Pedals", "tag": "Guitar pedals and amp cabinets",
     "lede": "Guitar pedals for anything you can plug in with a 1/4\" or 1/8\" cable. You get 55 pedals of our own and 68 ready-made boards, with real cabinet impulse responses for the amp sound. Central Pads comes with it.",
     "highlights": ["Drives, fuzzes, modulation and ambient pedals", "28 cabinet and room impulse responses", "68 ready-made boards, five of them amps with cabinets", "Play through it on the pedal or in Central Usage"],
     "kinds": ["ir"]},
    {"id": "utility", "name": "Central Utility", "tag": "Backgrounds, slide themes, clicks and looks",
     "lede": "118 backgrounds for the church year, with 51 slide themes and lower thirds to match. It also has 14 click sounds, 24 lighting looks, countdowns and stream overlays. It's included in All plans and in every church bundle.",
     "highlights": ["Backgrounds for Advent, Christmas, Easter, Pentecost and ordinary Sundays", "A \"This Sunday\" suggestion that follows the church year", "14 click sounds, each with its own accent", "24 lighting looks, countdowns and stream overlays"],
     "kinds": []},
]

TRACKS = {"id": "tracks", "name": "Central Tracks Unlimited", "tag": "Every track in the library, every month",
          "lede": "The whole library: pads, multitracks and Prime tracks, the 20 hymns we've arranged, and the sounds, pedal boards and clicks other teams have shared. Whatever you add goes into your setlist with its chart and lyrics."}

# the FAQ on the Pricing page
PRICING_FAQ = [
    ("Do I pay once or every year?", "Church packs, the pedal and the app keys are a one-time payment. Sound plans and Central Utility renew each year, and Central Tracks Unlimited is monthly. Tax is included in every price."),
    ("What's in a church pack?", "Central Control keys for your main admin and admins, Central Usage keys for your musicians, a Central Pedal Control key and Central Services slots for your team. The pedal isn't included, so you can start with the gear you already have."),
    ("Which sound plan do I need?", "It depends who's playing. Keys players want Central Keys, and the rest of the band wants Central Instrument. If you run the pad pedal, Central Pads covers it, and it comes with every other plan anyway. Central Plugins is for better effects, Central Pedals is for guitarists, and Central Utility is for lyric backgrounds and slide themes. If you're not sure, the helper above will pick for you."),
    ("How many devices does a sound plan work on?", "One package key works on three of your devices at the same time, as long as each one is a different app. For example, Central Usage, Central Control and your pedal."),
    ("What does a church bundle give us?", "A package key for each person on your team, with every sound plan, Central Pads and Central Utility, for a year. You hand the keys out on the Teams page and you can move one to someone else whenever you need to."),
    ("Do the apps stop working if we don't renew?", "No. Keys you've bought keep working. Central Control keys come with ten releases of updates, and you can renew for $20 whenever you like. Sound plans work for as long as the plan is active. If a plan runs out during a service, whatever is playing finishes the song first."),
    ("Can we try it first?", "Yes. Put a trial code in the cart, or use the demo church's keys from the Help Center to try all the apps."),
    ("What about refunds?", "If something isn't right, tell us within 30 days and we'll sort it out. The refund policy has the details."),
]

# the Help page's FAQ: (group, [(question, answer)]) - written in Sam's voice (docs/VOICE.md)
HELP_FAQ = [
    ("Getting started", [
        ("Which apps do I need?", "Most churches use Central Control at the desk, Central Usage for the musicians, Central Services for the schedule and Central Pedal Control to get the pedal ready. A church pack has all four. Add the Central Pedal if you want pads and tracks on the floor. Apps → Compare goes through it app by app."),
        ("How do I set up the pedal?", "Plug in the power and your in-ears or the desk, and press the power button. The pedal's own touch screen walks you through joining your church's Wi-Fi, naming the pedal and signing in. After that, build a setlist in Central Pedal Control and press Upload. The setup guide in the Help Center has every step."),
        ("How do the apps find each other?", "On the same network they find each other by themselves. If your network keeps devices apart, type the pedal's address into Connect. You'll find it under Settings → About & power on the pedal."),
    ]),
    ("Keys and accounts", [
        ("Where are my keys?", "Under Account → My products. Every key you or your church owns is there, with the devices it's on and a Copy button. We emailed them to you as well."),
        ("How do I move a key to a new computer?", "On Account → My products, press Release next to the old device, then type the key into the app on the new one. A Central Control key is for one computer. Central Usage and Central Pedal Control keys work on two devices."),
        ("Can a sound plan go on more than one device?", "Yes, on three of your devices at once, as long as each is a different app. Central Usage, Central Control and your pedal would work. Three copies of Central Usage wouldn't."),
        ("How do renewals work?", "Central Control and Central Usage keys get ten releases of updates from when you buy them, so buying at 10.4 covers you up to 11.4. Renewing is $20 and adds ten more. If you don't renew, the apps keep working. They just stop updating. Sound plans and Central Utility renew every year and Central Tracks Unlimited every month, until you cancel."),
    ]),
    ("Plans and billing", [
        ("What's in each sound plan?", "Central Keys has the pianos, electric pianos, organs, mallets and pads. Central Instrument has basses, guitars, strings, brass, drums and loops. Central Pads is 96 pads in every key (twelve plainer ones come free with every app). Central Plugins adds 32 better effects, and Central Pedals has 55 pedals, amp cabinets and 68 ready-made boards. Every plan comes with Central Pads."),
        ("What is Central Utility?", "It's the pack for the screens and the desk: 118 backgrounds for the church year, 51 slide themes with matching lower thirds, 14 click sounds, 24 lighting looks, countdowns and stream overlays. It's $50 a year on its own, and it's included in All plans ($270) and in every church bundle."),
        ("What are church bundles?", "Every sound plan plus Central Utility for each person on your team, for less per person. They come in sizes of 4, 8, 12, 16 and 20 people."),
        ("Can I get a refund?", "If something isn't right, tell us within 30 days. The refund policy page has the details."),
        ("How do I cancel?", "Account → Billing opens Stripe's billing page, and you can cancel a plan or subscription there. It keeps working until the end of the time you've paid for."),
        ("What if a plan runs out in the middle of a service?", "Nothing cuts out mid-song. Anything from that plan that's already playing carries on until the song ends. After that it's bypassed and shows which plan it needs. You can't add anything new from that plan until you renew, and when you do, it all comes back on by itself."),
    ]),
    ("Sound and audio", [
        ("The pedal's headphone jack crackles and I can't hear the music.", "Open Settings → Sound → Output device and set Headphone jack buffer to Biggest. The pedal's own headphone jack needs a bigger buffer than a proper sound card. Test sound also turns it up by itself if it hears dropouts."),
        ("Can I use an audio interface?", "Yes, for inputs and outputs. Plug it in before you start and it shows up under Settings → Sound → Output device. Its outputs come after the headphone jack (1 and 2) and the DAC board (3 and 4)."),
        ("There's no sound at all.", "Open Settings → Sound → Test sound on the pedal and press 1. It plays a tone, works out where the sound stops and fixes what it can. If that doesn't do it, the No sound guide in the Help Center goes through the rest."),
    ]),
    ("Lights and video", [
        ("How do I add my real lights?", "In Central Control's Lighting tab, press Find a real light…. You can search 2,272 fixtures by maker and model. If yours isn't there, Make a profile… lets you type in its channels."),
        ("Can the lights follow the songs by themselves?", "Yes. The automatic lights follow each song's sections, and any scenes you've made fire where you put them. You can run a setlist on the 3D stage before Sunday to see how it looks."),
        ("How do I stream?", "Give one computer the Stream mix job on the Devices tab. Its Video tab sends the service to RTMP or SRT destinations, with slides, lyrics and lower thirds on top."),
    ]),
    ("Central Tracks and Make & sell", [
        ("Can I hear a track before I buy it?", "Yes. Every pad, loop, instrument and track has a 30-second preview, here on the website and in the apps."),
        ("How do I publish a track?", "On the home page, go to Central Tracks and press Publish your own track. For sounds, pads, instruments and plugins, use Make & sell. We check every upload before it goes live."),
        ("How do creators get paid?", "For tracks, you get 75% of each sale, plus a share of the subscriber pool when subscribers add your tracks. For Make & sell items, you get a share of each sound plan's money, based on downloads and the stars we give. We pay every month through Stripe."),
    ]),
    ("Planning Center and CCLI", [
        ("How do I connect Planning Center?", "A main admin opens Account → Planning Center & CCLI (or Settings in Central Control), presses Connect Planning Center, signs in and allows it. Until then, you can import a plan from a file."),
        ("Does it report to CCLI for us?", "It counts each time a song's words go up on a screen and fills in the report for you. Download the report from your Account page, in the layout CCLI asks for, and enter it on CCLI's site."),
    ]),
    ("Shorts and social media", [
        ("How are shorts made?", "Once a service recording is 10 minutes or longer, the built-in AI picks the strongest moments from the sermon and the worship and makes vertical clips with captions. You see every one before it's posted."),
        ("Where can shorts be posted?", "YouTube, Facebook, Instagram and TikTok, once you've connected each one in Central Control → Shorts → Settings. You can always download a clip and post it yourself."),
    ]),
    ("Troubleshooting", [
        ("An update failed.", "Open Settings → Software updates and press Try again, or download the newest version from Downloads. On Linux, an update waits for the computer's own updates to finish first, and it tells you why if it still can't install."),
        ("It says it can't reach the website.", "Check the device is online, then look at the status page to see whether sign-in or downloads are down. The apps keep working without the internet."),
        ("The pedal shows as offline.", "Make sure it's on and on the same Wi-Fi. Some networks keep devices apart, so ask for that to be allowed, plug in a cable, or type the pedal's address into Connect."),
    ]),
]

# the best of each plan, each with its 30-second preview (matched by kind and name in the libraries index; the page
# finds the preview's address at /v1/libraries): (kind, name, preset-or-None, what it is)
PICKS = {
    "keys": [
        ("preset", "Sunday Grand", None, "The Steinway B, warm and even. The piano for most of a worship set."),
        ("preset", "Intimate Grand", None, "A softer grand for quiet verses, communion and prayer."),
        ("preset", "Felt Upright Ambient", None, "An upright with felt on the hammers, for close, ambient keys."),
        ("preset", "Sanctuary Organ", None, "Pipe organ for hymns, processions and big last choruses."),
        ("preset", "Quiet Prayer Organ", None, "A gentle organ that sits under someone praying."),
        ("preset", "Sunday Keys Pad", None, "The warm worship pad, to hold under your right hand."),
        ("preset", "Selah Strings", None, "Strings made from real recordings, for swells into the bridge."),
        ("preset", "Wurli Worship", None, "A real Wurlitzer electric piano, warm and a little barky, for modern worship."),
        ("preset", "Christmas Bells", None, "Bells for Advent, Christmas Eve and carols."),
        ("preset", "Pop Grand Worship", None, "The Pop Grand: the bright, even piano of a thousand records."),
    ],
    "instrument": [
        ("preset", "Upright Jazz Bass", None, "A plucked upright bass, round and woody."),
        ("preset", "Clean Hollowbody", None, "A clean hollowbody electric for gentle rhythm parts."),
        ("preset", "Worship Kit (brushes)", None, "A drum kit played with brushes, for quiet songs."),
        ("preset", "Studio Kit", None, "A tight studio drum kit for full-band songs."),
        ("preset", "Worship Harp", None, "A concert harp for intros, prayer and reflection."),
        ("preset", "Alto Sax Ballad", None, "Alto sax for gospel ballads and Christmas."),
        ("loop", "Worship Pocket", None, "The modern worship pocket: a fat kick, a cross-stick that becomes a snare, eighth hats."),
        ("loop", "Gospel Shuffle", None, "A shuffle with swing for gospel and old hymns."),
        ("loop", "6/8 Celtic Toms", None, "Rolling toms in 6/8 for Celtic hymns."),
        ("preset", "Bowed Psaltery Air", None, "A bowed psaltery, airy and unusual, for meditative moments."),
    ],
    "pads": [
        ("pad", "Worship", None, "The everyday worship pad: soft, wide and warm."),
        ("pad", "Sunday Keys", None, "Airy keys that fill the room without getting in the way."),
        ("pad", "Selah", None, "Strings and choir for a pause in the song."),
        ("pad", "Hope Rising", None, "The build into the last chorus: it rises for a whole loop and shimmers two octaves up."),
        ("pad", "Sunday Choir", None, "The worship choir bed: voices on \"aah\" and \"ooh\" over a soft synth, room left for the singer."),
        ("pad", "Frozen Piano", None, "A piano chord held forever, for prayer times."),
        ("pad", "Harp Wash", None, "Harp runs that blur into a pad."),
        ("pad", "Cathedral Organ", None, "A soft pipe organ chord, for liturgy and hymns."),
        ("loop", "Felt Piano", None, "A felt-piano ambient loop in every key, for between songs."),
        ("loop", "Cello Drone", None, "A low cello drone in every key."),
        ("sound", "Central Pads Swells", "Riser to Key 8s", "A riser into the next song's key, eight seconds long."),
    ],
    "plugins": [
        ("sound", "Central Plugins Textures", "Ambient Drone", "An ambient drone, made with the Central Plugins effects."),
        ("preset", "Plugins: Transitions (risers and swells)", None, "Risers, swells, reverse cymbals and an impact for getting from one song to the next."),
        ("preset", "Plugins: Ambient Drone Bed", None, "A drone bed to play under the whole song."),
    ],
    "pedals": [
        ("ir", "Central 2x12 Worship Smooth", None, "A smooth 2x12 cabinet. This is the classic worship guitar sound."),
        ("ir", "Central 1x12 Open Back", None, "An open-back 1x12 combo, airy and clear."),
        ("ir", "Central 4x12 Vintage", None, "A vintage 4x12 for bigger, crunchier parts."),
        ("ir", "Central 2x10 Tweed", None, "A tweed 2x10, warm and a little bright."),
        ("ir", "Central 4x12 Modern Tight", None, "A tight modern 4x12 for drive and rock."),
        ("ir", "Central Bass 4x10", None, "A 4x10 bass cabinet with punch."),
        ("ir", "Central Acoustic Dreadnought Body", None, "Makes a pickup sound like a dreadnought acoustic."),
        ("ir", "Central Acoustic Nylon Body", None, "A nylon-string body for classical and Spanish guitar."),
    ],
}

# what's free in every app, with no plan (the badge says "Free")
FREE = {
    "keys": ["A grand piano, an electric piano and an organ", "Starter pads and synths", "136 built-in instrument sounds in Central Usage"],
    "instrument": ["Starter bass, guitar and drum kit", "The click and count-in", "136 built-in instrument sounds in Central Usage"],
    "pads": ["A starter pad in every key on the pedal", "Swell and fade on the expression pedal"],
    "plugins": ["A basic EQ, compressor, reverb and delay on every stem, pad and bus", "Plugins you make yourself in Central Production"],
    "pedals": ["A starter drive, delay and reverb", "Your own VST3, AU, CLAP and LV2 plugins on a computer"],
    "utility": ["Plain and gradient backgrounds", "The default click", "Lyrics and slides with the built-in themes"],
}

# Central Utility's parts, in a line each
UTILITY_PARTS = [
    ("118 backgrounds", "Moving and still backgrounds for the seasons of the church year and for ordinary Sundays. There are some for youth and kids too."),
    ("51 slide themes and lower thirds", "Each theme matches a background and lays out a title, a verse and its reference. There's a lower third for the stream as well."),
    ("14 click sounds", "Wood block, rim, hi-hat, cowbell, clave, shaker, side stick, triangle, a plain tick and a few beeps. Each one has its own accent for the first beat."),
    ("24 lighting looks", "Ready-made looks for Central Control's lights, with names like Sunrise, Ocean and Ember."),
    ("Countdowns and stream overlays", "A countdown to put up before the service starts, and overlays for the stream."),
    ("\"This Sunday\"", "Central Control knows where we are in the church year and suggests a background and theme for this Sunday."),
]

# ---------------------------------------------------------------------------------------------- Central I/O (Kickstarter July 2027)
# Three boxes: a control box, input boxes (8 inputs) and output boxes (8 outputs), each in a rack version (they stack on
# spring pins that carry 48 V, ground and one gigabit chain, so a stack has no cables) and a standalone version (locking
# network jacks and its own power: the output box runs from a 20 V USB-C charger). All three come out together on Kickstarter in July 2027. The boxes are the
# same for every use; only the control box's software changes: The Pedal and The In-Ears from July 2027, and Central Wave
# as a software addition in February 2028. Still being designed: keep the words honest about that. No prices, and each
# moves to the products only when it's announced.
UPCOMING = {
    "tag": "What I'm building next: the Control Box",
    "lede": "The Control Box is the brain of Central I/O. It sits at your sound desk with the pedal and Central Control, and one box does three jobs: more outputs from the pedal, in-ear mixes for the band, and a mix for every speaker in the room. It comes out on Kickstarter in July 2027. None of it is for sale yet, and details will change before it ships.",
    "control_box": {
        "name": "The Control Box", "when": "Kickstarter, July 2027",
        "line": "One box at your sound desk. Its software decides what it does.",
        "text": [
            "The Control Box connects to your church network, your sound board and the Central Pedal, and it tells every input box and output box what to do. Inside is a state-of-the-art chip. The hardware is the same whatever you use it for. You pick its job by picking its software: The Pedal, The In-Ears or Central Wave.",
            "It's a black 1U box with gold lettering, only 140 mm deep, so it fits a shallow rack. One long 6.9-inch colour screen runs across the front. It shows what the box is doing, every channel's level and how fast each network link is running. A push-knob pages through it, and a USB-C port on the front lets you plug in a computer to set it up.",
        ],
        "features": [
            ("Three networks", "Locking network jacks (etherCON): NETWORK for the church network and your sound board, PEDAL for the Central Pedal. A third link runs to the input and output boxes: up through the stack on the rack version, or from a BOXES jack on the standalone."),
            ("Talks to your sound board", "AES67 to and from your sound board over the network. Dante boards work in their AES67 mode."),
            ("Up to 16 boxes", "Add input boxes and output boxes in any mix, up to 16, and set them all up from Central Control."),
            ("Plugins on every mix", "It shapes each mix with our own plugins or VST3 plugins you've installed, and you can change any of it by hand."),
            ("A label over every jack", "A small screen above each jack on the back shows what it's for and what's plugged in, like the pedal."),
            ("Set up from Central Control", "Plug it in and it shows up in Central Control, where you set up every box, every output and every mix."),
        ],
        "versions": [
            ("Rack", "19-inch, 1U and 140 mm deep. It sits at the bottom of a stack and powers every box on top through a row of spring pins on its lid, so there are no cables between the boxes. Before it turns the power on, it counts the boxes and checks the stack."),
            ("Standalone", "The same front, screen and software in a desktop box, 140 mm deep. It has its own locking power adapter and a locking BOXES jack for standalone input and output boxes, so it goes wherever a rack can't."),
        ],
        "hero": ("img/io/control-box-rack.webp", "The rack Control Box, a black 1U box with gold lettering and one long screen across its front showing eight in-ear mixes"),
        "shots": [
            ("img/io/control-box-back.webp", "The rack version's back: NETWORK, PEDAL and the mains, each jack with a small label screen above it", "The back of the rack version"),
            ("img/io/control-box-pins.webp", "The row of spring pins on the rack version's lid", "The spring pins the boxes stack on"),
            ("img/io/control-box-standalone.webp", "The standalone Control Box, a black desktop box with the same long screen", "The standalone version"),
            ("img/io/control-box-standalone-back.webp", "The standalone version's back: its locking power jack and the BOXES, PEDAL and NETWORK jacks", "The back of the standalone version"),
        ],
        "note": "Pictures are renders of the design. The finished box may look a little different.",
    },
    "uses": [
        {"id": "pedal", "name": "The Pedal", "when": "July 2027",
         "boxes": "The Control Box and an output box",
         "line": "Every channel the pedal plays, on its own output.",
         "text": "The pedal has six outputs on the back. With the Control Box, each stem, the click, the cues and the pads get their own output at the desk. Run one network cable from the pedal's I/O port to the Control Box, stack an output box on top, and spread the pedal's channels across it in Central Control.",
         "points": ["One network cable from the pedal to the Control Box", "8 outputs per output box", "Set up in Central Control, not at the box"],
         "shot": ("img/io/use-pedal.webp", "The Control Box's screen showing the pedal's 22 channels")},
        {"id": "in-ears", "name": "The In-Ears", "when": "July 2027",
         "boxes": "The Control Box and an output box, plus an input box for stage mics",
         "line": "The band's in-ear mixes, each musician running their own.",
         "text": "The Control Box builds up to 32 stereo in-ear mixes from your sound board (AES67, including Dante boards in AES67 mode), the pedal and the input box. Each musician sets their own mix from Central Usage on their phone, and the output box feeds the wired packs or the wireless transmitters.",
         "points": ["Up to 32 stereo mixes, each with its own EQ, compressor and reverb", "One output box covers four musicians in stereo", "The input box takes the stage mics and instruments"],
         "shot": ("img/io/use-inears.webp", "A rack stack: the Control Box at the bottom showing eight in-ear mixes, with two input boxes on top")},
        {"id": "wave", "name": "Central Wave", "when": "Software addition, February 2028",
         "boxes": "The same Control Box and output boxes. It's new software, not new hardware",
         "line": "Every speaker in the room its own mix, timing and EQ.",
         "text": "Place your speakers on a map of the room and plug one to eight measurement mics into your board. The Control Box measures the room and sets every speaker so the sound is even from the front row to the back wall. During the service it keeps listening and makes small changes, and anything it sets, you can change.",
         "points": ["One output per speaker or amp channel", "Measures the room with your own mics", "Follows the service, or stays where you left it"],
         "shot": ("img/io/use-wave.webp", "The Control Box's screen running Central Wave, with nine speakers")},
    ],
    "boxes": [
        {"id": "input-box", "name": "The Input Box", "when": "Kickstarter, July 2027",
         "line": "8 inputs, for mics, instruments and boards without AES67.",
         "text": "Plug an XLR or a 1/4-inch cable into each of its 8 combo jacks. You set the gain, the pad and phantom power from Central Control."},
        {"id": "output-box", "name": "The Output Box", "when": "Kickstarter, July 2027",
         "line": "8 outputs, for stems, in-ears or speakers.",
         "text": "Each output box adds 8 balanced XLR outputs. An output can carry one of the pedal's stems, an in-ear mix (stereo mixes use two) or the feed to one speaker."},
    ],
    "boxes_note": "Both come as a rack version that stacks on the Control Box, or a standalone one with its own power (the output box runs from a USB-C charger). They come out with the Control Box on Kickstarter in July 2027.",
}

IO = {
    "name": "Central I/O",
    "tag": "Boxes for more outputs, more inputs and every speaker in the room",
    "soon": "Upcoming",
    "lede": "Central I/O is three boxes I'm designing to go with the pedal and Central Control. The control box does the thinking, input boxes take 8 inputs each and output boxes give you 8 outputs each. The boxes are the same whatever you use them for. Only the control box's software changes, and there are three uses: The Pedal (more outputs from the pedal), The In-Ears (the band's in-ear mixes) and Central Wave (a mix for every speaker in the room).",
    "status": "They're still being designed, so some details on these pages will change before they ship. All three boxes come out together on Kickstarter in July 2027, and Central Wave follows as a software addition in February 2028. Nothing here is for sale yet.",
    "boxes": [
        {"slug": "controller", "name": "Central I/O Control Box", "short": "Control Box", "when": "On Kickstarter in July 2027",
         "line": "The brain. It runs The Pedal, The In-Ears or Central Wave.",
         "text": "The control box connects to your church network, your sound board and the pedal, and it decides what every other box does. It has a state-of-the-art chip inside and runs one of three programs: The Pedal, The In-Ears or Central Wave. It shapes each mix with our own plugins or VST3 plugins you've installed, and you can change any of it by hand. One long colour screen across the front shows what it's doing, every channel's level and how fast each network link is running.",
         "specs": [("Computer", "A state-of-the-art chip with 8 GB of memory"), ("Software", "One of: The Pedal, The In-Ears, Central Wave (from February 2028)"),
                   ("Network", "Locking network jacks (etherCON): NETWORK for the church network and your sound board, PEDAL for the Central Pedal, and BOXES on the standalone version"),
                   ("Audio over the network", "AES67 to and from your sound board. Dante boards work in their AES67 mode"),
                   ("Boxes", "Up to 16 output and input boxes"),
                   ("Rack version", "Sits at the bottom of the stack and powers every box on top of it"),
                   ("Standalone version", "Its own locking power adapter for a wall outlet"),
                   ("On the front", "One long 6.9-inch colour screen with the status, every channel and each link's speed, a push-knob, and a USB-C port to connect a computer"),
                   ("On the back", "A small label screen over every jack, like the pedal")]},
        {"slug": "input-box", "name": "Central I/O Input Box", "short": "Input Box", "when": "On Kickstarter in July 2027",
         "line": "8 inputs, for mics, instruments and boards without AES67.",
         "text": "Each input box takes 8 inputs on combo jacks on the front, so you can plug in an XLR or a 1/4-inch cable. You set the gain, the pad and phantom power from Central Control. Most churches won't need one, because the control box can take the channels straight from an AES67 sound board (Dante boards in AES67 mode too). It's there for the band's mics and instruments on stage, and for boards that don't have a network card.",
         "specs": [("Inputs", "8 combo jacks on the front: XLR or 1/4-inch"), ("Preamps", "Gain, a pad and 48 V phantom power on each input, set from Central Control"), ("Audio", "48 kHz, 24-bit"),
                   ("Rack version", "Stacks with the other boxes, with no cables between them"), ("Standalone version", "Locking network jacks (NETWORK and THRU) and its own power adapter")]},
        {"slug": "output-box", "name": "Central I/O Output Box", "short": "Output Box", "when": "On Kickstarter in July 2027",
         "line": "8 outputs, for stems, in-ears or speakers.",
         "text": "Each output box (Central Output 8) adds 8 balanced outputs on XLR jacks. An output can carry one of the pedal's stems, an in-ear mix (stereo mixes use two) or the feed to one speaker. The control box tells each box what goes where, so you set it all up in Central Control instead of at the box.",
         "specs": [("Outputs", "8 balanced XLR outputs, line level (+18 dBu at full scale)"), ("Audio", "48 kHz, 24-bit"),
                   ("Rack version", "19-inch, 1U, 140 mm deep. Stacks on the control box or another box, with no cables between them"),
                   ("Standalone version", "Locking network jacks (NETWORK and THRU, to chain boxes) and USB-C power from a 20 V charger"),
                   ("Front", "A gold screen with its name and a meter for every output, and an identify button"),
                   ("Controls", "Routing, gain, mute and a label for each output, in Central Control")]}
    ],
    "versions": [
        ("Rack mount", "The rack boxes stack. Each one has a row of spring pins on top at the back, and pads underneath that land on the pins of the box below. The pins carry the power and one fast network link up through every box, so a stack needs no cables between the boxes, up to 16 of them. The control box goes at the bottom. It powers the whole stack and tells each box what it's for. Before it turns the power on it counts the boxes and checks the stack, so the pins don't spark when you set a box down."),
        ("Standalone", "A standalone box has its own power and locking network jacks. The output box runs from a 20 V USB-C charger, like a laptop's; the others have a locking power adapter for a normal wall outlet. Use one where a stack can't reach, like beside the side-fill speakers or on the stage for the band's inputs. Run a network cable from it back to the control box, or chain it from another standalone box, and it shows up in Central Control like the rest."),
    ],
    "versions_note": "You can mix the two. Keep a stack at the desk and put a standalone box wherever you need one.",
    # the three jobs, and what each box does in each one
    "uses": [
        {"id": "pedal", "title": "The Pedal: more outputs for the pedal",
         "intro": "The pedal has six outputs on the back. If you want each stem on its own channel at the desk, plug the pedal's I/O port into the control box and add output boxes.",
         "parts": [("Control Box", "Takes every channel the pedal sends over one network cable, the stems, the click, the cues and the pads, and sends each one to the output you pick. One press spreads them across your boxes."),
                   ("Output Box", "Gives you 8 more outputs per box. Put a stem, the click or the pads on each one and run them to the desk or the in-ear rack."),
                   ("Input Box", "You won't need one for this.")]},
        {"id": "in-ears", "title": "The In-Ears: in-ears for the band",
         "intro": "The control box builds the in-ear mixes. Each musician sets their own from Central Usage on their phone, and the output boxes send the mixes to the in-ear packs.",
         "parts": [("Control Box", "Mixes the board's channels and the pedal's tracks into up to 32 stereo in-ear mixes. Each one can have its own EQ, compressor and reverb, from our plugins or yours."),
                   ("Output Box", "Feeds the wired in-ear packs or the wireless transmitters. A stereo mix uses two outputs, so one box covers four musicians."),
                   ("Input Box", "Brings the stage mics and instruments in if you'd rather not take them from the board. With an AES67 board (or a Dante board in AES67 mode) you can skip it.")]},
        {"id": "wave", "title": "Central Wave: every speaker, every seat (a software addition, February 2028)",
         "intro": "Central Wave gives each speaker in your room its own mix, timing and EQ, so the sound is even and clear from the front row to the back wall.",
         "parts": [("Control Box", "You place your speakers, subs and fills on a map of the room. Plug one to eight measurement mics into your sound board, and the control box listens to the room and sets each speaker. During the service it keeps listening and makes small changes, and anything it does you can change by hand."),
                   ("Output Box", "One output per speaker or amp channel, so a box drives up to 8 speakers. Add boxes for bigger rooms."),
                   ("Input Box", "Only needed if your board has no AES67. Then you plug the board's left and right, and any channels you want, into an input box instead.")]},
    ],
}

# the instructions, one per box: (heading, [paragraphs or ("steps", [..])]) - how it's planned to work
IO_GUIDES = {
    "controller": [
        ("Before you start", ["You'll need the control box, a network cable to your church network or your sound board's network, and a computer with Central Control on it. Setting it up takes about fifteen minutes."]),
        ("Set up the rack version", [("steps", ["Mount the control box at the bottom of your rack. Leave the space above it free for the boxes.",
                                                 "Plug the power cord into the back and into the wall. Don't turn it on yet.",
                                                 "Set each output box and input box on top, one at a time. Push each one back until it clicks onto the pins of the box below.",
                                                 "Plug the jack marked NETWORK into your church network or the switch your sound board's network card uses.",
                                                 "Turn the control box on. It counts the boxes on the stack, checks them, and then turns the stack on. Its screen lists each box.",
                                                 "Open Central Control and go to I/O. The control box and every box on it show up there."]),
                                     "If a box is missing from the list, turn the control box off, lift that box and set it down again so it clicks onto the pins."]),
        ("Set up the standalone version", [("steps", ["Plug its power adapter into the wall and into the control box, and twist the plug to lock it.",
                                                       "Run a network cable from NETWORK to your church network or your board's network switch.",
                                                       "Plug a standalone output or input box into BOXES, or a network switch with your standalone boxes on it.",
                                                       "Open Central Control and go to I/O. The control box and its boxes show up there."])]),
        ("Connect the pedal", ["Run a network cable from the pedal's I/O port to the control box's jack marked PEDAL. In Central Control, under I/O, the pedal's channels show up as inputs to the control box. Press Spread the pedal to put each one on its own output, box by box, or send any of them to any output yourself."]),
        ("Connect a computer", ["Plug a computer into the USB-C port on the front, marked SETUP. It shows up as a network connection and Central Control finds the control box on it, so you can set it up on the bench or where there's no network yet."]),
        ("Run the in-ears", [("steps", ["In Central Control, open In-ears.",
                                        "Press Add a mix for each musician. Pick which output box and which two outputs each mix goes to.",
                                        "Choose the channels for each mix: the board's channels over AES67, the pedal's tracks and any input box channels.",
                                        "Each musician opens Central Usage on their phone and turns their own mix up or down."]),
                             "Every mix can have its own EQ, compressor and reverb. Add them from the mix's plugin list. Our plugins are there, and so are any VST3 plugins installed on the control box."]),
        ("Turn on Central Wave", ["Central Wave comes in February 2028 as new software for the same control box. Install it on the control box, and then:",
                                  ("steps", ["In Central Control, go to Settings → Central Wave and turn it on. A Central Wave tab appears.",
                                             "Draw your room, then place each speaker, sub and fill where it really hangs and point it where it really points.",
                                             "Tell it which output box output feeds each speaker.",
                                             "Plug your measurement mics into your sound board and send them to the control box over AES67. One mic works. Up to eight gives a better picture of the room.",
                                             "Press Measure the room. The control box plays test sounds through each speaker, listens, and sets each speaker's level, timing and EQ.",
                                             "Press Follow the service if you want it to keep listening and make small changes while the band plays."]),
                                  "Anything Central Wave sets, you can change. Click a speaker to change its level, delay or EQ yourself. Lock it and Central Wave leaves it alone."]),
        ("When something's wrong", ["If the screen says a box didn't answer, turn the control box off and reseat that box on the pins. If it still doesn't show, try it in a different spot in the stack.",
                                    "If Central Control can't find the control box, check that the cable is in NETWORK, not PEDAL, and that the computer is on the same network.",
                                    "If there's no sound from the board's channels, check that your board's AES67 output (on a Dante board, its AES67 mode) is routed to the control box in your board's own software."]),
    ],
    "output-box": [
        ("What it is", ["The output box is Central Output 8. It gives you 8 balanced line outputs on XLR jacks. The control box tells it what to play, so you set it up in Central Control rather than at the box.",
                        ("shot", "io-output8-rack-front"),
                        "It comes two ways. The rack version stacks on the control box with no cables between the boxes. The standalone version is the same box without the rack ears, with its own network jacks and USB-C power on the back, for wherever a stack can't reach.",
                        ("shots", ["io-output8-rack-stack", "io-output8-standalone-front", "io-output8-rack-back", "io-output8-standalone-back"]),
                        "These are renders of the case design, not photos. The details may still change before it ships."]),
        ("What's on it", [("table", ("Part", "Details"), [
            ("Outputs", "8 balanced, male XLR, line level (0 dBFS is +18 dBu). They stay muted while the box powers up and down, so there's no thump in the speakers."),
            ("Audio", "48 kHz, 24-bit, from the control box over the network."),
            ("Front", "A gold screen with the box's name and a meter and label for every output, the 8 outputs, and an ID button with a green light."),
            ("Rack version", "19-inch, 1U, 140 mm (5\u00bd inches) deep. Power and the network come up through the spring pins, so the back is bare."),
            ("Standalone version", "374 x 52 x 140 mm (about 14\u00be x 2 x 5\u00bd inches), on stick-on feet. On the back: NETWORK and THRU on locking etherCON jacks, and USB-C POWER."),
            ("Power", "Rack: from the control box, through the pins. Standalone: a USB-C charger with USB Power Delivery at 20 V, 25 W or more (most laptop chargers)."),
        ])]),
        ("Before you start", ["You'll need a Central I/O Control Box, because the output box gets its audio and its instructions from it. Setting up a box takes a few minutes."]),
        ("Set up the rack version", [("steps", ["Turn the control box off.",
                                                 "Set the box on top of the control box, or on another box, and push it back until it drops onto the pins. Up to 16 boxes stack on one control box, output and input boxes in any order.",
                                                 "Turn the control box on. It counts the boxes, then turns them on one by one.",
                                                 "Screw the box's ears to the rack.",
                                                 "In Central Control, open I/O. The box shows up with its 8 outputs."]),
                                     "The pins carry the box's power and the network, so the only cables are the ones from the outputs to your desk, amps or in-ear packs."]),
        ("Set up the standalone version", [("steps", [("Plug a USB-C charger into USB-C POWER.", "It has to do USB Power Delivery at 20 V, 25 W or more. Most laptop chargers do. A phone charger that only gives 5 V or 9 V won't, and the screen says POWER LOW."),
                                                       "Run a network cable from NETWORK to the control box's BOXES jack, or to a network switch on it.",
                                                       "To add another standalone box, run a cable from this box's THRU to the next box's NETWORK.",
                                                       "In Central Control, open I/O. The box shows up with its 8 outputs."]),
                                           "The network jacks are etherCON, so a normal network cable plugs straight in, and a locking etherCON cable won't get pulled out on stage."]),
        ("The screen", [("shot", "io-output8-screen"),
                        ("list", [("Top line:", "the box's name (you set it in Central Control), the network speed (1 GB is right) and its slot in the stack. A standalone box says STANDALONE."),
                                  ("Second line:", "what the control box is running (Pedal, In-Ears or Wave) and the clock. CLOCK LOCKED means the box is playing in time with the control box."),
                                  ("Meters:", "one for each output, with its label from Central Control, or its number if it hasn't got one. MUT on a meter means that output is muted.")])]),
        ("The ID button", ["Press ID on the front and the screen and the green light next to the button flash for 10 seconds. The box flashes in Central Control too, so you can tell which box is which.",
                           "The green light stays on while the box is locked to the control box's clock and taking orders from it."]),
        ("Route, label and mute the outputs", ["Everything is in Central Control under I/O.",
                                               ("list", [("Route an output:", "click it and pick what plays on it: a pedal channel, an in-ear mix, a speaker in Central Wave, or a source straight from another box."),
                                                         ("Gain and mute:", "each output has its own gain, from -60 to +12 dB, and a Mute button."),
                                                         ("Labels:", "name each output, like Main L or Wedge 1. The first 5 letters show under its meter on the box.")])]),
        ("Use it for the pedal", ["Press Spread the pedal and every channel the pedal sends goes to the next output, across your boxes in stack order: box 1's 8 outputs, then box 2's. Pick a first output before you press it to start somewhere else. You can also pick an output and choose a channel for it, like Drums, Bass or Click. Run a cable from each output to the desk."]),
        ("Use it for in-ears", ["In Central Control, open In-ears and pick this box for a mix. A stereo mix takes two outputs next to each other, so one box feeds four stereo packs, or eight mono ones. Plug wired in-ear packs or wireless transmitters into the outputs."]),
        ("Use it for Central Wave", ["In the Central Wave tab, click a speaker on the room map and pick which output feeds it. Each output feeds one speaker or amp channel, so one box drives up to 8. Add boxes for bigger rooms."]),
        ("When something's wrong", [("table", ("The screen says", "What to do"), [
            ("NO NETWORK or NO LINK", "Standalone: check the cable in NETWORK, and that its other end is in the control box's BOXES jack. Rack: push the box back onto the pins."),
            ("WAITING FOR AN ADDRESS", "Nothing on the network is handing out addresses yet. Check that the control box is on."),
            ("LOOKING FOR THE CONTROLLER", "The box is on the network but hasn't heard from the control box. Check that the control box is on and on the same network."),
            ("NO CLOCK, CLOCK LISTENING or CLOCK SETTLING", "The box is finding the control box's clock. It should say CLOCK LOCKED within a few seconds. If it stays like this, check the network cable."),
            ("POWER LOW", "Standalone: use a USB-C charger that gives 20 V, 25 W or more. Rack: the control box's power is low, so check the control box."),
        ]),
                                    ("list", [("An output is silent:", "look at its meter on the box and in Central Control. If the meter moves, check the cable and whatever it's plugged into. If it doesn't, check what's routed to that output and that it isn't muted."),
                                              ("A hum or buzz:", "these are balanced outputs, so use balanced cables (XLR or TRS) all the way to the amp or the desk."),
                                              ("A box doesn't show up in Central Control:", "press ID on it. If the screen doesn't flash, it has no power.")])]),
    ],
    "input-box": [
        ("Before you start", ["You'll need a Central I/O Control Box, because the input box sends its audio to it. Most churches with an AES67 sound board (or a Dante board in AES67 mode) won't need an input box at all."]),
        ("Set up the rack version", [("steps", ["Turn the control box off.",
                                                 "Set the input box on the stack and push it back until it clicks onto the pins.",
                                                 "Turn the control box on. It checks the new box and turns it on.",
                                                 "In Central Control, open I/O. The new box shows up with its 8 inputs."])]),
        ("Set up the standalone version", [("steps", ["Plug its power adapter into a wall outlet and into the box, and twist the plug to lock it.",
                                                       "Run a network cable from the box's NETWORK jack to the control box's BOXES jack (or chain it from another box's THRU).",
                                                       "Put the box on stage, near the mics and instruments it takes.",
                                                       "In Central Control, open I/O. The box shows up with its 8 inputs."])]),
        ("Set the gain and phantom power", ["In Central Control, under I/O, click an input to set its gain and pad. Turn on 48 V phantom power only for condenser mics and DI boxes that need it. Speak or play into each one and set the gain so the meter peaks in the yellow, not the red."]),
        ("Use it for the pedal", ["You don't need an input box for the pedal's outputs. If you want a mic or an instrument in the pedal's in-ear mixes, plug it into the input box and pick it as a channel in Central Control."]),
        ("Use it for in-ears", ["Plug the stage mics and instruments into the input box. In Central Control, open In-ears and add those inputs to the mixes. The band hears them, and you can still send them to your sound board over the network."]),
        ("Use it for Central Wave", ["If your sound board has no AES67, plug its left and right outputs, and any channels you want Central Wave to mix, into the input box. In the Central Wave tab, pick those inputs as the board's mix."]),
        ("When something's wrong", ["If an input's meter doesn't move, check the cable and the gain. A condenser mic needs phantom power.",
                                    "If you hear a hum, try the pad, check the cable, and move the cable away from power cords."]),
    ],
}

# ---------------------------------------------------------------------------------------------- Projects (/projects/)
# Every project in one place with when it comes out (decided Nov 17 2026: its own tab beside Upcoming, which stays the
# Control Box page). The apps are out now; the pedal, the three Central I/O boxes and Central Wave carry their estimates,
# taken from the Upcoming page so the dates stay in one place. A card is an app (by slug, from APPS) or its own entry
# with a picture: "shot" names one in img/apps/shots.json, "img" is (file, alt).
_CB, _USES = UPCOMING["control_box"], {u["id"]: u for u in UPCOMING["uses"]}
PROJECTS = {
    "title": "Every project, and when it's coming",
    "lede": "Here's everything I'm working on at Motion Audio in one place. The apps are out now. The pedals and the Central I/O boxes are still being built, so their dates are my best estimate, and I'll change them here if they move.",
    "now": {"title": "Out now", "text": "You can download these today. Central Production is free and runs in your browser.",
            "apps": ["pedal-control", "control", "usage", "services", "production"], "chip": "Out now"},
    "coming": {"title": "Coming", "text": "None of these are for sale yet, and some details will change before they ship."},
    "groups": [
        {"when": "Mid 2027", "note": "", "items": [
            {"id": "central-pedal", "name": "Central Pedal", "icon": "central-pedal", "chip": "Coming mid 2027", "shot": "pedal-render-hero",
             "line": "The pedal at the worship leader's feet. It plays your tracks and pads, shows the band the chart and the lyrics, and runs your guitar or keys rig, all from 8 footswitches and a 7-inch touch screen.",
             "href": "/apps/pedal/", "go": "See what it does"},
            {"id": "pad-pedal", "name": "Central Pad Pedal", "chip": "Coming mid 2027", "shot": "pad-pedal-render-hero",
             "line": "Just pads. Four footswitches, a volume slider and a small touch screen: start a pad in any key, step through the songs, fade it out. The same pads as the Central Pedal.",
             "href": "/pad-pedal/", "go": "See the pad pedal"}]},
        {"when": "July 2027", "note": "All three Central I/O boxes come out together on Kickstarter.", "items": [
            {"id": "control-box", "name": "Central I/O Control Box", "chip": "On Kickstarter, July 2027", "img": ("img/io/hero-control-box.webp", "The Control Box from the front left on a black studio floor: a black 1U rack box with one long screen showing eight in-ear mixes, a gold PAGE knob and CENTRAL in gold, a warm gold glow behind it."),
             "line": "The brain of Central I/O, at your sound desk. It puts every channel the pedal plays on its own output (The Pedal) and builds the band's in-ear mixes (The In-Ears).",
             "href": "/upcoming/", "go": "See the Control Box"},
            {"id": "input-box", "name": "Central I/O Input Box", "chip": "On Kickstarter, July 2027", "img": ("img/io/hero-input-box.webp", "The Input Box from the front right on a black studio floor: a black 1U rack box with eight combo inputs numbered 1 to 8 in gold, a small screen with eight level meters and CENTRAL INPUT BOX 8 IN."),
             "line": "8 inputs, for mics, instruments and sound boards without AES67. You set the gain, the pad and phantom power from Central Control.",
             "href": "/io/#spec-input-box", "go": "See the specs"},
            {"id": "output-box", "name": "Central I/O Output Box", "chip": "On Kickstarter, July 2027", "img": ("img/io/hero-output-box.webp", "The Output Box straight on, on a black studio floor: a black 1U rack box with a gold-on-black screen of eight output meters and eight outputs marked OUT 1 to OUT 8."),
             "line": "8 balanced outputs, for the pedal's stems, in-ear mixes or the speakers in the room.",
             "href": "/io/#spec-output-box", "go": "See the specs"}]},
        {"when": "February 2028", "note": "A software addition for the Control Box.", "items": [
            {"id": "central-wave", "name": "Central Wave", "chip": "Coming February 2028", "img": _USES["wave"]["shot"],
             "line": "Every speaker in the room gets its own mix, timing and EQ. It's new software for the same Control Box.",
             "href": "/upcoming/#wave", "go": "How it works"}]},
    ],
    "note": "The dates are estimates and can move. I'll keep this page up to date.",
}


# (10.3) Central Pad Pedal: the pads-only pedal - its own page, /pad-pedal/ (make-site.py pad_pedal). Not for sale yet:
# no price, no buy button, just the email list.
PAD_PEDAL = {
    "name": "Central Pad Pedal",
    "when": "Coming mid 2027",
    "title": "A pedal that only does pads",
    "lede": "Pick a key, press Start, and a pad fades in under the band. Press Next and it moves to the next song's key. "
            "That's the whole idea. It has the same pads as the Central Pedal, and it plays your own from a USB stick.",
    "intro": [
        "A lot of worship leaders don't need tracks, charts or a guitar rig at their feet. They need a pad that's in the right key and "
        "doesn't cut out between songs. So I built a smaller pedal that does just that.",
        "It has four footswitches, one slider for the volume and a 5-inch touch screen for everything else. You can set it up in a "
        "couple of minutes and forget about it for the rest of the service.",
    ],
    "features": [
        ("Four footswitches", "Previous, Start, Stop and Next, in that order along the front. The screen shows what each one will do before you press it."),
        ("Any key, no list needed", "With no song list, Previous and Next move the pad down or up a half step. Tap the key on the screen to jump straight to one."),
        ("Or make a song list", "Add the songs for Sunday, each with its own key and pad. Then Previous and Next step through them."),
        ("Nothing cuts out", "Changing the key, the song or the pad fades across. Stop fades out, and pressing Stop again cuts it right away."),
        ("A real volume slider", "One 60 mm slider on top for the level, so you're not digging through a menu mid-song."),
        ("The Central Pedal's pads", "The same built-in pads as the Central Pedal, Central Pads with a sound plan, and your own pad files from a USB stick. One file is enough: it plays in every key."),
        ("Two outputs", "Left/mono and right on ¼-inch jacks, straight to your sound board."),
        ("Plug in and play", "The pedal itself needs no account and no key. Wi-Fi is only for updates and Central Pads downloads."),
    ],
    "shots": ["pad-pedal-screen-playing", "pad-pedal-screen-songs", "pad-pedal-screen-keys"],
    "price": "It'll be $250, paid once, with its software already on it. It never needs a key.",
    "note": "It isn't for sale yet, and some details will change before it ships.",
}
