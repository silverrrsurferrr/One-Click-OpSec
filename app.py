"""One Click OpSec: a disguised webcam and voice for Discord, with a kill switch.

Processes:
  (no args)          the window (normal rights). It never opens the webcam or microphone:
                     its preview reads back the frames One Click OpSec Camera is showing.
  --guard --config P the guard (administrator, one UAC prompt per "Turn on"): setup,
                     supervision and the kill switch. Runs until turned off or restart.
  --rearm --config P after a kill-switch trip, on the user's typed "turn on": switch the
                     real devices back on (administrator), then run the guard if it isn't running.
  --video --config P camera worker (started by the guard)
  --voice --config P voice worker (started by the guard)
"""
import ctypes
import os
import sys

import camfx
import config


def _arg(name):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


def _fresh_pages():
    """Make the window load this version's own pages. WebView2 keeps cached copies per address, and
    pywebview serves every app from one fixed port without cache headers, so after an update the old
    version's pages could keep running. Returns a free port of our own; nothing is cached any more."""
    import socket
    from webview import http
    plain = http.bottle.static_file

    def static_file(*a, **k):
        r = plain(*a, **k)
        r.set_header("Cache-Control", "no-store")
        return r
    http.bottle.static_file = static_file
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_ui():
    import base64
    import threading
    import time

    import webview

    import devices
    import opseccam
    import state
    import winframe

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW(None, False, "Local\\OneClickOpSecWindow")
    if ctypes.get_last_error() == 183:
        hwnd = ctypes.windll.user32.FindWindowW(None, config.APP_NAME)
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        return

    cfg = config.load()
    if not os.path.exists(config.CONFIG):
        config.save(cfg)
    lock = threading.RLock()

    SETTABLE = {"camera": str, "video_filter": str, "mic": str, "voice_filter": str, "monitor": bool,
                "gate": int, "seen_intro": bool}

    import updater
    upd = updater.Updater()
    threading.Thread(target=upd.check, daemon=True).start()     # one request to GitHub per launch

    class Api:
        def __init__(self):
            self._window = None
            self._frame = winframe.Frame(config.APP_NAME)

        # ---------------------------------------------- data
        def init(self):
            return {
                "cfg": cfg,
                "version": config.VERSION,
                "video_filters": [{"id": i, "name": n, "desc": d} for i, n, d in config.VIDEO_FILTERS],
                "voice_filters": [{"id": i, "name": n, "desc": d} for i, n, d in config.VOICE_FILTERS],
                "detail": {k: {"default": d, "min": lo, "max": hi} for k, (d, lo, hi) in camfx.DETAIL.items()},
                "win11": opseccam.supported(),
                **self.devices(),
            }

        def devices(self):
            try:
                cams = [n for _i, n, _p in devices.cameras()]
            except Exception:
                cams = []
            try:
                mics = devices.microphones()
            except Exception:
                mics = []
            return {"cameras": cams, "mics": mics, "camera_installed": opseccam.installed(),
                    "cable": devices.cable_present()}

        def status(self, want_preview=True):
            g = state.read("guard")
            boot = state.boot_time()
            alive = bool(g) and time.time() - g.get("t", 0) < 6 and abs(g.get("boot", 0) - boot) < 30
            out = {"guard": g if alive else None, "cfg": {k: cfg[k] for k in ("video_on", "voice_on")}}
            for k in ("video", "voice"):
                d = state.read(k)
                out[k] = d if alive and d and time.time() - d.get("t", 0) < 3 else None
            # a kill switch that tripped earlier this boot stays tripped until restart
            out["tripped"] = g.get("tripped", []) if g and abs(g.get("boot", 0) - boot) < 30 else []
            out["preview"] = None
            if want_preview:
                try:
                    f = opseccam.read_frame()
                    if f is not None:
                        import cv2
                        h, w = f.shape[:2]
                        f = cv2.resize(f, (640, int(640 * h / w)), interpolation=cv2.INTER_AREA)
                        ok, jpg = cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 72])
                        if ok:
                            out["preview"] = "data:image/jpeg;base64," + base64.b64encode(jpg.tobytes()).decode()
                except Exception:
                    pass
            return out

        def set_detail(self, effect, value):
            """Text columns / blocks across for one effect (None = back to the default)."""
            if effect not in camfx.DETAIL:
                return False
            with lock:
                d = dict(cfg.get("detail") or {})
                if value is None:
                    d.pop(effect, None)
                else:
                    _d, lo, hi = camfx.DETAIL[effect]
                    d[effect] = int(min(hi, max(lo, int(value))))
                cfg["detail"] = d
                config.save(cfg)
            return True

        def set(self, key, value):
            if key not in SETTABLE:
                return False
            with lock:
                cfg[key] = SETTABLE[key](value)
                config.save(cfg)
            return True

        # ---------------------------------------------- on / off
        def turn_on(self, parts):
            """parts: list of "video"/"voice" to switch on. Starts the guard (UAC) if needed."""
            with lock:
                for p in parts:
                    if p in ("video", "voice"):
                        cfg[p + "_on"] = True
                config.save(cfg)
            st = self.status(False)
            if st["guard"]:
                return "on"
            r = opseccam.run_elevated("--guard", "--config", config.CONFIG, wait=False)
            return "starting" if r else "cancelled"

        def restore(self, typed):
            """Undo a kill-switch trip without restarting. Needs the typed words "turn on"."""
            if " ".join((typed or "").lower().split()) != "turn on":
                return "refused"
            r = opseccam.run_elevated("--rearm", "--config", config.CONFIG, wait=False)
            return "starting" if r else "cancelled"

        def turn_off(self, part, typed):
            """Turn the camera or voice disguise off. Needs the typed words "turn off"."""
            if " ".join((typed or "").lower().split()) != "turn off":
                return False
            with lock:
                if part in ("video", "all"):
                    cfg["video_on"] = False
                if part in ("voice", "all"):
                    cfg["voice_on"] = False
                config.save(cfg)
            return True

        def open_url(self, url):
            allowed = ("https://vb-audio.com/", "https://support.discord.com/")
            if any(url.startswith(a) for a in allowed):
                os.startfile(url)

        # ---------------------------------------------- updates
        def update_state(self):
            return upd.state()

        def update_check(self):
            return upd.check()

        def update_install(self):
            """Shows Windows' permission prompt; on success the app closes and the new version opens."""
            def go():
                if upd.install():
                    os._exit(0)
            threading.Thread(target=go, daemon=True).start()
            return True

        # ---------------------------------------------- window
        def win_min(self):
            self._frame.minimize()

        def win_drag(self):
            from System import Action
            self._window.native.BeginInvoke(Action(self._frame.drag_now))

        def win_max(self):
            self._frame.toggle_max()

        def win_close(self):
            self._window.destroy()

    api = Api()
    win = webview.create_window(config.APP_NAME, os.path.join(config.BASE, "ui", "index.html"), js_api=api,
                                **winframe.fit(1120, 740, 480, 420), frameless=True,
                                easy_drag=False, background_color="#050607")
    api._window = win
    win.events.shown += lambda: api._frame.attach()
    webview.start(debug="--debug" in sys.argv, private_mode=False, http_port=_fresh_pages(),
                  storage_path=os.path.join(config.DATA, "webview"))
    os._exit(0)


def main():
    args = sys.argv[1:]
    cfg_path = _arg("--config") or config.CONFIG
    if "--guard" in args or "--rearm" in args:
        import guard
        try:
            if "--rearm" in args:
                guard.rearm()
            code = guard.run_guard(cfg_path)
        except Exception:
            import traceback
            guard.log("guard crashed: " + traceback.format_exc())
            code = 9
        sys.exit(code)
    if "--video" in args or "--voice" in args:
        import worker
        (worker.run_video if "--video" in args else worker.run_voice)(cfg_path)
        return
    run_ui()


if __name__ == "__main__":
    main()
