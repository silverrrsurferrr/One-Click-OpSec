<div align="center">

# One Click OpSec
### Hide your face and voice in Discord, with one click

**8 camera disguises · 6 voice disguises · A kill switch that fails closed · Background-sound defence: in one free app for Windows that works with any webcam.**

[![Download for Windows](https://img.shields.io/badge/Download-Windows%20.zip-00e676?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/silverrrsurferrr/One-Click-OpSec/releases/latest)
[![Latest release](https://img.shields.io/github/v/release/silverrrsurferrr/One-Click-OpSec?style=for-the-badge&color=4d8dff)](https://github.com/silverrrsurferrr/One-Click-OpSec/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/silverrrsurferrr/One-Click-OpSec/total?style=for-the-badge&color=ff4dff)](https://github.com/silverrrsurferrr/One-Click-OpSec/releases)

![One Click OpSec: the main window](docs/app.png)

</div>

---

## Be on camera and on mic without being recognisable

Most webcam filters are made to look good. **One Click OpSec** is made so nobody can tell who you are. Your camera picture is turned into ASCII art, falling code, big colour blocks or a heat blob, and your voice is rebuilt into a synthetic one with no trace of your own pitch or tone.

Pick a disguise, click **Turn on OpSec**, and choose **One Click OpSec Camera** and **CABLE Output** in Discord. That's all.

- 🎭 **8 camera disguises:** ASCII, Matrix, Pixelate, Silhouette, Thermal, Shatter, Static and Blackout, each at *Strong* or *Maximum*
- 🎙️ **6 voice disguises:** Robot, Whisper, Deep, Alien, Radio and Synth choir
- 🔒 **Fails closed:** if anything goes wrong, Discord gets a black *Camera protected* card and silence, never your real face or voice
- ⚡ **Kill switch:** if OpSec crashes or freezes while it's on, Windows switches your real webcam and microphone **off**, so no app can fall back to them
- ⌨️ **No accidents:** turning OpSec off means typing **off**; turning devices back on after the kill switch means typing **turn on**
- ✈️ **Background-sound defence:** hum, rumble, traffic and aircraft noise are removed, and everything between your words is silenced, so sounds around you can't be used to work out where you are
- 📷 **Works with any webcam** and any microphone
- 🔄 **Updates itself** from this page, with the changelog shown before you accept, checked against GitHub's checksum
- 🧾 **No account, no ads, no telemetry.** Everything runs on your PC

---

## Features

### Camera disguises
![The camera disguises on a test pattern](docs/filters.png)

Every disguise first shrinks your picture to a few dozen columns, then draws only from that tiny version. Even at its sharpest, the result can't carry the detail of a face: eyes, skin, tattoos or the posters on your wall never reach Discord.

| Disguise | What Discord sees |
| --- | --- |
| **ASCII** | Your picture redrawn as text characters (green, white or amber) |
| **Matrix** | Falling green code that only follows the rough shape of the scene |
| **Pixelate** | Huge colour blocks on a fixed grid, with coarse colours |
| **Silhouette** | A flat shape where you are, on a plain background (AI cut-out) |
| **Thermal** | A low-resolution heat-camera blob |
| **Shatter** | Large random glass shards, each one a single flat colour |
| **Static** | TV static, with only your movement showing through |
| **Blackout** | A black screen. Nothing of the camera at all |

**Strong** keeps a little more shape so people can see you moving and gesturing; **Maximum** uses the coarsest grid.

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

A **noise gate** silences everything between your words, and **Hear yourself** lets you listen to the result.

### Background-sound defence
The sounds around you can give away where you are: mains hum, traffic, or aircraft passing overhead, whose changing pitch can be matched to flight paths. One Click OpSec removes steady and slowly-changing background sound before your voice is rebuilt, cuts everything below the voice band, adds a little random variation to every frame, and silences you completely between words.

In testing, 60 Hz mains hum dropped by about 40 dB, to below the noise floor, and an aircraft tone gliding in pitch survived only while speaking, smeared and far too coarse to measure.

### Kill switch and fail-closed camera
Windows lets several apps share a webcam, so simply "holding" the camera can't stop Discord from opening it. One Click OpSec protects you in two layers instead:

1. **One Click OpSec Camera** is a real Windows camera that Discord picks. It only ever shows disguised frames; if they stop for more than half a second, it shows a black **Camera protected** card.
2. **The kill switch** watches the camera and voice disguises. If either one crashes, stops or freezes for 3 seconds while OpSec is on, Windows **switches your real webcam or microphone off**. Discord can't fall back to them, even if you pick them by mistake.

After the kill switch trips, click **Turn back on…** and type **turn on** to switch your devices back on and restart the disguise, or simply restart your PC.

---

## Download and install

1. Go to **[Releases](https://github.com/silverrrsurferrr/One-Click-OpSec/releases/latest)** and download **`One-Click-OpSec-Windows.zip`**.
2. Unzip it (for example to `C:\Program Files\One Click OpSec`) and run **`One Click OpSec.exe`**.
3. Pick your disguises and click **Turn on OpSec**. Windows asks for permission once each time you turn it on.
4. In Discord, open **Settings → Voice & Video**:
   - **Input device:** `CABLE Output (VB-Audio Virtual Cable)`
   - **Camera:** `One Click OpSec Camera`

The first time you turn it on, One Click OpSec installs its camera and downloads **[VB-CABLE](https://vb-audio.com/Cable/)**, a free virtual microphone by VB-Audio, straight from VB-Audio's website (its licence doesn't allow it to be bundled). By turning OpSec on, you accept VB-CABLE's licence. Your default microphone and speakers are put back the way they were afterwards.

**Requirements:** Windows 11 for One Click OpSec Camera (the voice disguise also works on Windows 10), any webcam and microphone, and an administrator account. The WebView2 runtime is built into Windows 11.

**Updating:** when a new version is out, an **Update** button appears at the top of the window. It shows what changed before you accept. Turn OpSec off first: updating replaces the app, which would stop your protection.

> **"Windows protected your PC"?** The exe isn't code-signed yet, so SmartScreen may warn you the first time. Click **More info → Run anyway**. The full source code is in this repository if you'd rather check it or build it yourself.

---

## What it can't hide

One Click OpSec hides what your face and voice look and sound like. It can't hide:

- **What you say and how you say it:** your words, accent, favourite phrases and the rhythm of your speech
- **Your body shape and movement:** Silhouette and Strong show how you move; use Maximum, Static or Blackout if that matters
- **Picking your real devices yourself:** while OpSec is on, Discord still lists your real webcam and mic. Choose **One Click OpSec Camera** and **CABLE Output**
- **Anything outside Discord's camera and microphone:** screen sharing, your username, your IP address

---

## FAQ

**Does it work with any webcam?**
Yes. It lists every camera Windows knows about; pick yours in the camera box.

**Does it work with apps other than Discord?**
Yes. Any app that lets you choose a camera and microphone can use **One Click OpSec Camera** and **CABLE Output**: Zoom, Microsoft Teams, Google Meet, OBS, Telegram, Signal and others.

**Why does it ask for administrator permission?**
To install its camera and VB-CABLE, and so the kill switch can switch your real webcam and microphone off if something goes wrong.

**How do I turn it off?**
Click **Turn off…** and type **off**. You can also turn just the camera or just the voice off with its switch.

**The kill switch tripped. How do I get my webcam back?**
Click **Turn back on…** and type **turn on**, or restart your PC. Either way, your webcam and microphone come back.

**Is my real video or audio ever stored or sent anywhere?**
No. Frames and sound are processed in memory on your PC and only the disguised result is handed to Windows. The only internet requests are the update check to GitHub and, the first time, the VB-CABLE download from vb-audio.com.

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
| `guard.py` | Runs as administrator: one-time setup, watches both disguises, and the kill switch |
| `worker.py` | The camera and voice disguise processes |
| `camfx.py` | Camera disguises |
| `voicefx.py` | Voice rebuilding, speaker normalisation and background-sound defence |
| `opseccam.py` | Installs and feeds One Click OpSec Camera |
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

<sub>Keywords: anonymous webcam, hide face on Discord, Discord voice changer, Discord voice disguise, anonymous voice chat, webcam ASCII filter, Matrix webcam effect, pixelate webcam, webcam privacy filter, anonymous video call, hide identity webcam, voice anonymizer Windows, robot voice Discord, virtual camera Windows 11, VB-CABLE voice changer, webcam kill switch, OpSec webcam, privacy voice changer, background noise removal Discord, hide location background noise.</sub>
