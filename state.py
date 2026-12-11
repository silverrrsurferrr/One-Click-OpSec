"""Status files shared by the guard, the workers and the window.

They live in %ProgramData%\\One Click OpSec, which the guard locks down so that only
administrators can write there and everyone can read. Each worker rewrites its file
several times a second; that is also its heartbeat for the guard.
"""
import json
import os
import subprocess
import time

import config

DIR = config.STATE_DIR


def path(name):
    return os.path.join(DIR, name + ".json")


def write(name, **data):
    data["t"] = time.time()
    data["pid"] = os.getpid()
    try:
        os.makedirs(DIR, exist_ok=True)
        tmp = path(name) + f".{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        for i in range(10):
            try:
                os.replace(tmp, path(name))
                return
            except PermissionError:          # the window is reading it this instant
                time.sleep(0.005 * (i + 1))
    except OSError as e:
        import sys
        print(f"status write failed: {e}", file=sys.stderr, flush=True)


def read(name):
    for i in range(4):                       # a writer may be swapping the file this instant
        try:
            with open(path(name), "r", encoding="utf-8-sig") as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            time.sleep(0.01 * (i + 1))
    return {}


def age(name):
    d = read(name)
    return time.time() - d["t"] if d.get("t") else None


def lock_down():
    """Admins and SYSTEM may write, everyone may read (run by the elevated guard)."""
    os.makedirs(DIR, exist_ok=True)
    q = dict(capture_output=True, creationflags=0x08000000)
    # the folder: only SYSTEM and Administrators write, Users read (inherited by every file)
    subprocess.run(["icacls", DIR, "/inheritance:r", "/remove:g", "*S-1-1-0", "*S-1-5-19",
                    "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX",
                    "/C", "/Q"], **q)
    # every file and subfolder: no ACL of its own, just the folder's
    subprocess.run(["icacls", os.path.join(DIR, "*"), "/reset", "/T", "/C", "/Q"], **q)


def boot_time():
    """When Windows last started (seconds since the epoch, to the nearest few seconds)."""
    import ctypes
    ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_uint64
    return round(time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000.0, -1)


class Settings:
    """Re-reads the settings file when it changes."""

    def __init__(self, cfg_path):
        self.path = cfg_path
        self.mtime = None
        self.cfg = config.load(cfg_path)

    def get(self):
        try:
            m = os.path.getmtime(self.path)
        except OSError:
            m = None
        if m != self.mtime:
            self.mtime = m
            self.cfg = config.load(self.path)
        return self.cfg
