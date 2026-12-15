<div align="center">

# One Click OpSec
### Hide your face and voice in Discord, with one click

**8 camera disguises with a detail slider · 6 voice disguises · A kill switch that fails closed · Background-sound defence · No installer: in one free app for Windows that works with any webcam.**

[![Download for Windows](https://img.shields.io/badge/Download-Windows%20.zip-00e676?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/silverrrsurferrr/One-Click-OpSec/releases/latest)
[![Latest release](https://img.shields.io/github/v/release/silverrrsurferrr/One-Click-OpSec?style=for-the-badge&color=4d8dff)](https://github.com/silverrrsurferrr/One-Click-OpSec/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/silverrrsurferrr/One-Click-OpSec/total?style=for-the-badge&color=ff4dff)](https://github.com/silverrrsurferrr/One-Click-OpSec/releases)

![One Click OpSec: the main window](docs/app.png)

</div>

---

## Be on camera and on mic without being recognisable

**One Click OpSec** turns your camera picture into Matrix code, ASCII art, colour blocks, a heat camera and more, and rebuilds your voice into a synthetic one with no trace of your own pitch or tone. A slider sets how much detail gets through, from "clearly you" to "nobody could tell".

Download, unzip and run: there's no installer. Click **On** for the camera, the voice or both, then pick **One Click OpSec Camera** and **CABLE Output** in Discord. That's all.

- 🎭 **8 camera disguises:** Matrix, ASCII, Pixelate, Silhouette, Thermal, Shatter, Static and Blackout, each with its own **detail slider**
- 🎙️ **6 voice disguises:** Robot, Whisper, Deep, Alien, Radio and Synth choir
- 🔒 **Fails closed:** if anything goes wrong, Discord gets a black *Camera protected* card and silence, never your real face or voice
- ⚡ **Kill switch:** if OpSec crashes or freezes while it's on, Windows switches your real webcam and microphone **off**, so no app can fall back to them
- 🎚️ **Camera and voice switch on separately:** use one, the other or both
- ⌨️ **No accidents:** turning anything off means typing **turn off**; getting your devices back after the kill switch means typing **turn on**, with no restart needed
- ✈️ **Background-sound defence:** hum, rumble, traffic and aircraft noise are removed, and everything between your words is silenced, so sounds around you can't be used to work out where you are
- 📷 **Works with any webcam** and any microphone
- 🔄 **Updates itself** from this page, with the changelog shown before you accept, checked against GitHub's checksum
- 🧾 **No account, no ads, no telemetry.** Everything runs on your PC

---

## Features

### Camera disguises
![The camera disguises on a test pattern](docs/filters.png)

<sub>Top row: Matrix, ASCII, Pixelate, Silhouette (it shows static until it finds a person, and the test pattern has none). Bottom row: Thermal, Shatter, Static, Blackout. All at their default detail.</sub>

Each disguise draws your picture from a grid of text columns, blocks or shards. The **Detail** slider under the disguises sets how many there are across the picture: **fewer is harder to recognise**. Matrix, ASCII and Pixelate are the same effects as in [AC310 Studio](https://github.com/silverrrsurferrr/AOC-AC310-Studio).

| Disguise | What Discord sees | Default detail | Slider |
| --- | --- | --- | --- |
| **Matrix** | Glowing green code characters | 120 columns | 16–160 |
| **ASCII** | Text characters in your picture's colours | 120 columns | 16–160 |
| **Pixelate** | Colour blocks with coarse colours | 90 blocks | 8–160 |
| **Silhouette** | A flat outline where you are, on a plain background (AI cut-out) | 160 | 16–160 |
| **Thermal** | A heat camera | 90 | 12–160 |
| **Shatter** | Glass shards, each one a single flat colour | 90 shards | 8–160 |
| **Static** | TV static, with only your movement showing through | 160 | 12–160 |
| **Blackout** | A black screen. Nothing of the camera at all | – | – |

> **At the default detail, people who know you may still recognise you** in Matrix, ASCII, Pixelate, Thermal and Shatter. Move the slider to the left until they can't, or use Silhouette, Static or Blackout.

### Voice disguises
Your voice isn't pitch-shifted (that can often be undone). It's **rebuilt**: One Click OpSec keeps only the rough shape of each sound, throws your real pitch and intonation away, and plays the words back through a synthetic voice. Every speaker is also normalised to the same vocal-tract size, so a deep voice and a high voice come out the same.

| Voice | Sound |
| --- | --- |
| **Robot** | Flat one-note robot. No pitch, no intonation |
| **Whisper** | A breathy whisper with no voice pitch at all |
| **Deep** | A low synthetic voice with reshaped resonances |
| **Alien** | High, metallic and warbling |
| **Radio** | A one-note voice through a broken walkie-talkie |
| **Synth choir** | Your words sung by a three-note synth chord |

A noise gate silences everything between your words, and **Hear yourself** lets you listen to the result.

### Background-sound defence
The sounds around you can give away where you are: mains hum, traffic, or aircraft passing overhead, whose changing pitch can be matched to flight paths. One Click OpSec removes steady and slowly-changing background sound before your voice is rebuilt, cuts everything below the voice band, adds a little random variation to every frame, and silences you completely between words.

In testing, 60 Hz mains hum dropped by about 40 dB, to below the noise floor, and an aircraft tone gliding in pitch survived only while speaking, smeared and far too coarse to measure.

### Kill switch and fail-closed camera
Windows lets several apps share a webcam, so simply "holding" the camera can't stop Discord from opening it. One Click OpSec protects you in two layers instead:

1. **One Click OpSec Camera** is a real Windows camera that Discord picks. It only ever shows disguised frames; if they stop for more than half a second, it shows a black **Camera protected** card. It exists only while the camera disguise is on: turn it off (or restart the PC) and it disappears from Windows, so other apps get your real webcam as usual.
2. **The kill switch** watches the camera and voice disguises. If either one crashes, stops or freezes while it's on, Windows **switches your real webcam or microphone off** within seconds. Discord can't fall back to them, even if you pick them by mistake.

When that happens, the card turns red. Click **Turn back on…** and type **turn on**: your webcam or microphone comes back and the disguise restarts, **no restart needed**. (Restarting the PC also brings them back.)

---

## Download (no installer)

1. Go to **[Releases](https://github.com/silverrrsurferrr/One-Click-OpSec/releases/latest)** and download **`One-Click-OpSec-Windows.zip`**.
2. Unzip it anywhere and run **`One Click OpSec.exe`**. Nothing else to install.
3. Click **On** on the **Camera** card, the **Voice** card or both. Windows asks for permission each time you turn something on.
4. In Discord, open **Settings → Voice & Video**:
   - **Input device:** `CABLE Output (VB-Audio Virtual Cable)`
   - **Camera:** `One Click OpSec Camera`

**The camera needs nothing extra.** One Click OpSec Camera is part of the app: it is added to Windows automatically when you turn the camera on and taken out again when you turn it off.

**The voice is optional** and is the only part that adds something: the first time you turn the voice on, One Click OpSec downloads **[VB-CABLE](https://vb-audio.com/Cable/)**, a free virtual microphone by VB-Audio, straight from VB-Audio's website (its licence doesn't allow it to be bundled), and sets it up silently. Turning the voice on accepts VB-CABLE's licence. Your default microphone and speakers are put back the way they were afterwards.

**Requirements:** Windows 11 for One Click OpSec Camera (the voice disguise also works on Windows 10), any webcam and microphone, and an administrator account. The WebView2 runtime is built into Windows 11.

**Updating:** when a new version is out, an **Update** button appears at the top of the window. It shows what changed before you accept. Turn the camera and voice off first: updating replaces the app, which would stop your protection.

> **"Windows protected your PC"?** The exe isn't code-signed yet, so SmartScreen may warn you the first time. Click **More info → Run anyway**. The full source code is in this repository if you'd rather check it or build it yourself.

---

## What it can't hide

One Click OpSec hides what your face and voice look and sound like. It can't hide:

- **What you say and how you say it:** your words, accent, favourite phrases and the rhythm of your speech
- **Your face, at high detail:** the default detail keeps enough for people who know you to recognise you in most disguises; lower the slider
- **Your body shape and movement:** most disguises show how you move; use a low detail, Static or Blackout if that matters
- **Picking your real devices yourself:** while OpSec is on, Discord still lists your real webcam and mic. Choose **One Click OpSec Camera** and **CABLE Output**
- **Anything outside Discord's camera and microphone:** screen sharing, your username, your IP address

---

## FAQ

**Does it work with any webcam?**
Yes. It lists every camera Windows knows about; pick yours in the camera box.

**Does it work with apps other than Discord?**
Yes. Any app that lets you choose a camera and microphone can use **One Click OpSec Camera** and **CABLE Output**: Zoom, Microsoft Teams, Google Meet, OBS, Telegram, Signal and others.

**Why does it ask for administrator permission?**
To register its camera and set up VB-CABLE, and so the kill switch can switch your real webcam and microphone off if something goes wrong.

**How do I turn it off?**
Click the **On** button on the Camera or Voice card and type **turn off**. Each one turns off on its own.

**The kill switch tripped. How do I get my webcam back?**
Click **Turn back on…** on the red card and type **turn on**. No restart needed (restarting also brings them back).

**Is my real video or audio ever stored or sent anywhere?**
No. Frames and sound are processed in memory on your PC and only the disguised result is handed to Windows. The only internet requests are the update check to GitHub and, the first time you turn the voice on, the VB-CABLE download from vb-audio.com.

**Can someone undo the voice disguise?**
Your real pitch and intonation are never sent; the voice is rebuilt from a coarse outline at one fixed pitch, so there's nothing to undo. The words themselves stay understandable, which is the point.

---

## Build from source

```powershell
git clone https://github.com/silverrrsurferrr/One-Click-OpSec.git
cd One-Click-OpSec
pip install -r requirements.txt
python app.py
```

Build the app:

```powershell
pip install pyinstaller
native\build.bat          # builds the One Click OpSec Camera DLL (Visual Studio 2022 Build Tools + Windows 11 SDK)
python -m PyInstaller --noconfirm --windowed --name "One Click OpSec" --icon ui/icon.ico --add-data "ui;ui" --add-data "models;models" --add-binary "native/opseccam.dll;native" --hidden-import comtypes.stream --hidden-import guard --hidden-import worker --hidden-import camfx --hidden-import voicefx --hidden-import audiodefault --hidden-import updater --collect-binaries onnxruntime --collect-all _sounddevice_data --exclude-module tkinter app.py
```

<details>
<summary>Project layout</summary>

| File | Purpose |
| --- | --- |
| `app.py` | Entry point and process modes (window, `--guard`, `--rearm`, `--video`, `--voice`); the window's API |
| `guard.py` | Runs as administrator: setup, watches both disguises, and the kill switch |
| `worker.py` | The camera and voice disguise processes |
| `camfx.py` | Camera disguises |
| `voicefx.py` | Voice rebuilding, speaker normalisation and background-sound defence |
| `opseccam.py` | Registers and feeds One Click OpSec Camera |
| `native/opseccam.cpp` | One Click OpSec Camera: a fail-closed Media Foundation virtual camera (Windows 11) |
| `devices.py` | Lists cameras and microphones; finds the devices the kill switch protects |
| `audiodefault.py` | Reads and restores Windows' default microphone and speakers |
| `state.py` | Status files shared between the window and the guard |
| `updater.py` | Updates from GitHub releases with SHA-256 verification |
| `config.py` | Settings (`%APPDATA%\One Click OpSec\config.json`) |
| `models/` | MODNet portrait matting (Apache-2.0), used by Silhouette |
| `winframe.py` | Window resizing and snapping |
| `ui/` | Interface (HTML / CSS / JS) |

</details>

---

<sub>One Click OpSec is an independent project and is not affiliated with or endorsed by Discord Inc. or VB-Audio Software. Discord is a trademark of Discord Inc. VB-CABLE is made by VB-Audio Software, is downloaded from its website at setup and is not included here. Background removal: [MODNet](https://github.com/ZHKKKe/MODNet) (Apache-2.0). The screenshots use a test pattern in place of a camera feed. No tool can guarantee anonymity: read [What it can't hide](#what-it-cant-hide).</sub>

<sub>Keywords: anonymous webcam, hide face on Discord, Discord voice changer, Discord voice disguise, anonymous voice chat, webcam ASCII filter, Matrix webcam effect, pixelate webcam, webcam privacy filter, Matrix camera Discord, ASCII webcam Discord, portable webcam filter no install, anonymous video call, hide identity webcam, voice anonymizer Windows, robot voice Discord, virtual camera Windows 11, VB-CABLE voice changer, webcam kill switch, OpSec webcam, privacy voice changer, background noise removal Discord, hide location background noise.</sub>
