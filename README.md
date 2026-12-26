# Denzy Plane 2

Fun little plane for XP11+

# Installing

Unzip `DenzyPlane2-....zip` into X-Plane's `Aircraft` folder. It has the plugins for Linux and Windows.
Get it from Releases, or the newest build from Actions > a build > Artifacts (needs a GitHub login).
A copy of this repo flies too, but build the plugins first (see Building the plugins), or there is no tablet and almost no sound.

On a Mac there is no tablet and almost no sound, unless you build the plugins yourself (see Building the plugins). The code is written for it, but nobody has tried it yet.

# Flying

Flies like a small homebuilt (think BD-5): 70 hp, 410 lb empty, 720 lb max

- Start: BATT, ALT, AVION and FUEL P on, fuel selector BOTH, mixture and prop forward, throttle open a little,
  ignition key to BOTH, then hold the red START button. CTRL+E still works too
- With 1 notch of flaps, start raising the nose at 68kias. Lifts off around 80kias after 2550ft, 3400ft to clear 50ft (675 lb, 5300ft elevation)
- Climb at 95kias
- Cruise at 8500ft, prop full forward: 130ktas (114kias) at 65% throttle, 171ktas (151kias) at full throttle. Measured at 480 lb (no pilot weight), a bit slower when loaded
- Trim: flies level near zero trim at about 120kias with a 228 lb pilot. Slower needs some nose up, full throttle needs nose down
- With full flaps, approach at 80kias. Keep a little power on until just above the runway, it sinks fast at idle
- Stalls at 65kias clean (horn at 72, the right wing drops) and 62kias with gear and full flaps (horn at 63, it just sinks). Measured at 660 lb, add 3kt at 720 lb
- Going around: get the flaps and gear up early, it barely climbs with everything down
- Limits: flaps 100, gear 120, never exceed 190

The takeoff, cruise, approach and stall numbers were measured in X-Plane 11 with no wind. The limits are calculated

# Cockpit

- G1000 PFD + MFD. All bezel knobs, keys and softkeys work, including the autopilot keys (left side of either screen)
- Standby airspeed, horizon and altimeter (shows the height and the pressure setting in inches and hPa), compass, warning lights
- Panel: ignition key, battery / alternator / avionics / fuel pump / pitot heat, lights, gear, dimmers
- Left side: throttle, prop, mixture, flaps, pitch trim wheel, canopy handle
- Night: the FLOOD knob dims two lamps on the canopy frame, the strips over the consoles and the foot light. PANEL and AVIONICS dim the labels and the screens. The lamps need X-Plane's visual effects on high (HDR)
- Sun visor: click it to swing it down or up
- Right side: fuel selector and cut off, parking brake, radio volume (the breakers are just for looks)

If the screens are dark: BATT, ALT and AVION on

# Tablet

On an arm over the right knee. Click its edge or the round button to hold it up in front of you, click again to put it back

- Checklists: most items tick themselves when you do them, tap the others. The words are in `checklists.txt`
- Plane: switches, lights, canopy, gear, flaps, fuel tank and dimmers. It won't raise the gear on the ground, or lower gear and flaps when too fast
- Outside: put out or remove the chocks, tie-downs, covers, tow bar and pilot, one by one or all at once. Only when stopped with the engine off
- Flight: speed, height, fuel left, weight, wind and the speeds to remember
- AviTab: charts, maps and airports, if the AviTab plugin is installed
- Settings: rain drops on or off (Visual effects), how loud engine, wind, rain, wheels and clicks are (Sound), cabin lights, sun visor and headset (Cabin), brightness and taking the tablet off its arm (Tablet). Rain drops, sound, headset and tablet brightness are remembered

It has its own battery. For a key or joystick button: `denzy/tablet/hold`, `denzy/tablet/remove` (take it off its arm, or put it back) and `denzy/tablet/check_next` (tick the next item). They are in the aircraft menu too. Off its arm the holder stays: click that to put the tablet back.
The plugin in `plugins/DenzyTablet` draws it. It also does the clicking on chocks and covers, the sun visor, the headset and the dancer. Without the plugin those and the tablet are missing, the rest of the plane works as before.

# Looks

- Liveries: Sunburst, Kenya and Bare Metal, next to the standard paint. Pick one under Customize in the aircraft menu
- A pilot sits in the seat, looks around and moves the stick, throttle and pedals with you. From inside you see the body and the hands, not the head
- A headset hangs on its hook on the right wall. Click it to put it on: engine, wind and rain get much quieter, and from outside you see the pilot wearing it. Click the empty hook to hang it back (`denzy/cabin/wear_headset`). The dancer on the glareshield leans in turns and swings after them. Click her to set her off
- Parked with the battery and engine off and the parking brake on, the pilot is gone and the chocks, tie-downs, tow bar, pitot cover and inlet plugs are out. Switch BATT on or release the brake and they go away, or choose yourself on the tablet
- Or click on them from outside to take them away, in an outside view or on foot with the WalkAround plugin

These are only for looks, they don't change how the plane flies

# Rain on the glass
In rain, drops land on the canopy and run down. In flight the wind pushes them back. They stay for a minute and a half after the rain.
- Only in the cockpit view, and only with OpenGL: with Vulkan or in VR there are no drops. You still hear the rain
- It costs frame rate, but only while there are drops (about 5 of 36 fps in heavy rain on the PC it was tried on). Switch it off on the tablet under Settings > Visual effects

It is drawn by [librain](https://github.com/skiselkov/librain) by Saso Kiselkov, in `plugins/DenzyRain`. Its licence is CDDL 1.0, see `plugins/DenzyRain/LICENSES.txt`.

# Sounds

Engine, exhaust, prop, starter, gear, flaps, tyres and wind are 3D: each sits at its place on the plane, and the cabin muffles them until the canopy opens.
Everything you can click makes its click where it is: switches, levers, the G1000, dimmers, trim, starter, autopilot disconnect and the tablet. The canopy latches, the gear doors thump shut, rain drums on the canopy, and a landing thuds at each wheel and makes the airframe creak: the harder, the louder.
The plugin in `plugins/DenzySound` plays them (on Linux it needs OpenAL installed). For louder or quieter use the tablet, Settings > Sound. It is kept in `plugins/DenzySound/volume.txt`: all, engine, wind, rain, wheels, clicks, 1 is normal.
It only makes sound, it does not touch how the plane flies.

X-Plane plays the stall horn from `sounds/`. The other files there are silent on purpose, so nothing plays twice.
Without the plugin run `python3 blender/make_sounds.py --no-plugin` and remove `plugins/DenzySound`.

They are generated by `python3 blender/make_sounds.py`. To use your own, replace a .wav and keep its name

# Editing the 3D model

`blender/build.py` makes everything in `objects/` and `DenzyPlane2_cockpit.obj` (anything clickable has to be in the cockpit one). Run it from the aircraft folder:

    blender -b --factory-startup -P blender/build.py

The pilot and the parked things are in `blender/extras.py`, the liveries are the paint schemes (`SCH`) in `blender/finish.py`.

To redo the menu icons after that: `blender -b blender/DenzyPlane2.blend -P blender/make_icon.py`

Add `-- --fast` for quick low-res textures. It overwrites `blender/DenzyPlane2.blend`, so change the script, not the .blend.
The Plane Maker shapes are only hidden, they still do the flying. If you resize wings there, change `build.py` to match. If you change the body or the gear in `build.py`, or the gear in Plane Maker, run `python3 blender/sync_acf.py --write` and then `build.py`: it fits the Plane Maker body to the 3D one and works out how the plane sits on its wheels.

# Building the plugins

With X-Plane closed, in the plane's folder:

    cmake -B build
    cmake --build build

They go straight to where X-Plane loads them, so a copy of this repo in the `Aircraft` folder is then ready to fly. Needs CMake 3.20 and a C compiler,
and the internet the first time, for the X-Plane SDK and OpenAL headers. On Windows use MinGW-w64 and add `-G "MinGW Makefiles"` to the first line.
`ctest --test-dir build` tries the tablet without X-Plane. `tools/package.sh` packs the plane into a zip.

GitHub does all of this for Linux and Windows on every push to main. To make a release: `git tag v1.0 && git push origin v1.0`

# Issues

- Expect some yaw in the takeoff roll
- A fixed aileron tab (Plane Maker, `_ailn_tab`) holds the wings level at cruise power. Expect a slight left roll at full power and a slight right roll at idle, like any small single
- In the outside view the tail can look cut off. X-Plane hides anything very close to the camera and this plane is tiny, just move the camera back
- The autopilot does not control the throttle. Keep about 95kias level and 80kias on approach, it lets go when the stall horn sounds
- Keep your hands off the yoke while the autopilot is on. It seems to trim against you, and the nose can drop when it disconnects

# License
MIT, see `LICENSE`. The code from others that draws the rain keeps its own licences, see `plugins/DenzyRain/LICENSES.txt`.
