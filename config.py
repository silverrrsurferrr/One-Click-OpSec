"""Settings for One Click OpSec, stored as JSON in %APPDATA%\\One Click OpSec.

The elevated guard and its workers are given this file's path on their command line,
so they read the same settings as the window that started them.
"""
import copy
import json
import os
import sys

APP_NAME = "One Click OpSec"
APP_ID = "OneClickOpSec"
VERSION = "1.1.1"
REPO = "silverrrsurferrr/One-Click-OpSec"
RELEASE_ASSET = "One-Click-OpSec-Windows.zip"

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
CONFIG = os.path.join(DATA, "config.json")
# Shared between the window (normal rights) and the guard (admin): status, heartbeats, logs.
STATE_DIR = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), APP_NAME)

VIDEO_FILTERS = [
    # id, name, what it does
    ("matrix", "Matrix", "Green code characters"),
    ("ascii", "ASCII", "Coloured text characters"),
    ("pixelate", "Pixelate", "Colour blocks"),
    ("silhouette", "Silhouette", "A flat outline (AI)"),
    ("thermal", "Thermal", "A heat camera"),
    ("shatter", "Shatter", "Glass shards"),
    ("static", "Static", "TV static, movement only"),
    ("blackout", "Blackout", "A black screen"),
]

VOICE_FILTERS = [
    ("robot", "Robot", "Flat one-note robot. No pitch, no intonation"),
    ("whisper", "Whisper", "A breathy whisper with no voice pitch at all"),
    ("deep", "Deep", "A low synthetic voice with reshaped resonances"),
    ("alien", "Alien", "High, metallic and warbling"),
    ("radio", "Radio", "A one-note voice through a broken walkie-talkie"),
    ("choir", "Synth choir", "Your words sung by a three-note synth chord"),
]

DEFAULTS = {
    "video_on": False,          # camera disguise wanted (each part is turned on on its own)
    "camera": "",               # webcam name ("" = first real webcam)
    "video_filter": "matrix",
    "detail": {},               # per effect: text columns / blocks across (missing = the default)
    "mic": "",                  # microphone name ("" = Windows default)
    "voice_filter": "robot",
    "voice_on": False,
    "monitor": False,           # hear yourself in your headphones
    "gate": 40,                 # noise gate, 0..100
    "seen_intro": False,
}


def _merge(cfg, defaults):
    for k, v in defaults.items():
        if k not in cfg or type(cfg[k]) is not type(v) and not (isinstance(v, str) and cfg[k] is None):
            cfg[k] = copy.deepcopy(v)
    return cfg


def load(path=None):
    try:
        with open(path or CONFIG, "r", encoding="utf-8-sig") as f:   # tolerate a BOM
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {}
    cfg = _merge(cfg if isinstance(cfg, dict) else {}, DEFAULTS)
    if cfg["video_filter"] not in [f[0] for f in VIDEO_FILTERS]:
        cfg["video_filter"] = "matrix"
    if cfg["voice_filter"] not in [f[0] for f in VOICE_FILTERS]:
        cfg["voice_filter"] = "robot"
    return cfg


def save(cfg, path=None):
    path = path or CONFIG
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=1)
    os.replace(tmp, path)


def exe_command(*args):
    """Command line that starts this app (frozen exe or script)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return [pyw if os.path.exists(pyw) else sys.executable, os.path.join(BASE, "app.py"), *args]
