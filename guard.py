"""The guard: the one part of One Click OpSec that runs as administrator.

Started by "Turn on" (one UAC prompt). It:
1. adds One Click OpSec Camera to Windows (and takes it out again when the camera is turned
   off), and installs VB-CABLE for the voice
   (downloaded from vb-audio.com, signature checked, installed silently);
2. runs the camera and voice workers and watches their heartbeats;
3. is the kill switch: if a worker crashes, is killed or freezes, it switches the real
   webcam (or microphone) off in Windows until the next restart, so no app can fall back
   to it. A Windows task started at the next boot switches them back on.

Turning a part off on purpose (typing "turn off" in the window) stops its worker without
tripping anything. When both parts are off, the guard exits.
"""
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

import config
import state

NO_WINDOW = 0x08000000
GRACE = 30.0            # seconds a new worker has to report in
TIMEOUT = 3.0           # heartbeat older than this = frozen
RESTORE_TASK = "One Click OpSec Restore"
CLEANUP_TASK = "One Click OpSec Camera Cleanup"     # the name is also in native/opseccam.cpp
VB_PAGE = "https://vb-audio.com/Cable/"
VB_FALLBACK = "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack46.zip"
VB_SIGNER = "BUREL VINCENT"


def log(msg):
    try:
        os.makedirs(state.DIR, exist_ok=True)
        with open(os.path.join(state.DIR, "guard.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def run(cmd, timeout=60):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return -1, str(e)


# ---------------------------------------------------------------- setup

# One Click OpSec Camera is in Windows' camera list only while the camera disguise is on. Windows
# lists it before the real webcam, so left behind it would block apps that open the first camera.
# If the guard is killed it stays (fail closed) until the next restart, when a task removes it.

def ensure_camera():
    import opseccam
    ok = opseccam.installed() and not opseccam.needs_update()
    if not ok:
        log("adding One Click OpSec Camera")
        try:
            ok = opseccam.elevated_install() == 0
        except Exception as e:
            log(f"adding the camera failed: {e}")
    if ok:
        rundll = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "rundll32.exe")
        code, out = run(["schtasks", "/create", "/tn", CLEANUP_TASK, "/sc", "onstart", "/ru", "SYSTEM", "/rl", "HIGHEST",
                         "/f", "/tr", f'{rundll} "{opseccam.INSTALLED_DLL}",OPSEC_BootCleanup'])
        if code:
            log(f"cleanup task: {code} {out.strip()[:200]}")
    return ok


def remove_camera():
    """Take the camera out of Windows again. True when it's gone."""
    import opseccam
    try:
        if opseccam.installed():
            log(f"removing One Click OpSec Camera: {opseccam.elevated_remove()}")
        gone = not opseccam.installed()
    except Exception as e:
        log(f"removing the camera failed: {e}")
        gone = False
    if gone:
        run(["schtasks", "/delete", "/tn", CLEANUP_TASK, "/f"])
    return gone


def cable_installed():
    code, out = run(["powershell", "-NoProfile", "-Command",
                     "@(Get-PnpDevice -Class MEDIA -PresentOnly -EA SilentlyContinue | "
                     "Where-Object FriendlyName -like '*VB-Audio Virtual Cable*').Count"])
    try:
        return int(out.strip().splitlines()[-1]) > 0
    except (ValueError, IndexError):
        return False


def _vb_url():
    try:
        req = urllib.request.Request(VB_PAGE, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
        packs = re.findall(r"https://download\.vb-audio\.com/Download_CABLE/VBCABLE_Driver_Pack(\d+)\.zip", html)
        if packs:
            n = max(int(p) for p in packs)
            return f"https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack{n}.zip"
    except Exception as e:
        log(f"vb-audio page: {e}")
    return VB_FALLBACK


def ensure_cable(report, defaults=None):
    if cable_installed():
        return True
    work = os.path.join(state.DIR, "vbcable")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    url = _vb_url()
    report("Downloading VB-CABLE from vb-audio.com…")
    log(f"downloading {url}")
    zpath = os.path.join(work, "pack.zip")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r, open(zpath, "wb") as f:
        f.write(r.read())
    xdir = os.path.join(work, "x")
    with zipfile.ZipFile(zpath) as z:
        for m in z.infolist():
            if m.filename.startswith(("/", "\\")) or ".." in m.filename.replace("\\", "/").split("/"):
                raise RuntimeError("unexpected file in the VB-CABLE download")
        z.extractall(xdir)
    setup = os.path.join(xdir, "VBCABLE_Setup_x64.exe")
    if not os.path.exists(setup):
        raise RuntimeError("the VB-CABLE download has no installer")
    code, out = run(["powershell", "-NoProfile", "-Command",
                     f"$s=Get-AuthenticodeSignature -LiteralPath '{setup}'; \"$($s.Status)|$($s.SignerCertificate.Subject)\""])
    status, _, subject = out.strip().partition("|")
    if status != "Valid" or VB_SIGNER not in subject.upper():
        raise RuntimeError(f"VB-CABLE installer signature check failed ({status})")
    report("Installing VB-CABLE…")
    log("running VB-CABLE setup")
    code, out = run([setup, "-i", "-h"], timeout=240)
    log(f"VB-CABLE setup exit {code}")
    ok = False
    for _ in range(20):
        if cable_installed():
            ok = True
            break
        time.sleep(1)
    # VB-CABLE makes itself the default microphone/speaker: put the user's choices back
    if defaults:
        for _ in range(6):
            time.sleep(1)
            try:
                import audiodefault
                audiodefault.restore(defaults)
            except Exception as e:
                log(f"restoring default devices: {e}")
    return ok


# ---------------------------------------------------------------- kill switch

class KillSwitch:
    def __init__(self):
        self.disabled = []

    def trip(self, ids, why):
        ids = [i for i in ids if i and i not in self.disabled]
        log(f"KILL SWITCH ({why}): disabling {ids}")
        for dev in ids:
            code, out = run(["pnputil", "/disable-device", dev], timeout=30)
            log(f"  pnputil disable {dev}: {code} {out.strip()[:200]}")
            self.disabled.append(dev)
        self._restore_task()

    def _restore_task(self):
        if not self.disabled:
            return
        cmd = os.path.join(state.DIR, "restore.cmd")
        lines = ["@echo off"] + [f'pnputil /enable-device "{d}"' for d in self.disabled]
        lines += [f'schtasks /delete /tn "{RESTORE_TASK}" /f', 'del "%~f0"']
        with open(cmd, "w", encoding="ascii", newline="") as f:
            f.write("\r\n".join(lines) + "\r\n")
        code, out = run(["schtasks", "/create", "/tn", RESTORE_TASK, "/sc", "onstart", "/ru", "SYSTEM",
                         "/rl", "HIGHEST", "/f", "/tr", f'"{cmd}"'])
        log(f"  restore task: {code} {out.strip()[:200]}")


def rearm():
    """After the user typed "turn on": switch the tripped devices back on and cancel the restart task.

    Runs elevated. The running guard (if any) sees rearm.json and restarts the parts that tripped."""
    import re
    ids = []
    cmd = os.path.join(state.DIR, "restore.cmd")
    try:
        with open(cmd, encoding="ascii") as f:
            ids += re.findall(r'/enable-device "([^"]+)"', f.read())
    except OSError:
        pass
    g = state.read("guard")
    for kind in g.get("tripped", []):
        dev = (g.get("ids") or {}).get(kind)
        if dev and dev not in ids:
            ids.append(dev)
    log(f"RE-ARM requested by the user: enabling {ids}")
    for dev in ids:
        code, out = run(["pnputil", "/enable-device", dev], timeout=30)
        log(f"  pnputil enable {dev}: {code} {out.strip()[:200]}")
    code, out = run(["schtasks", "/delete", "/tn", RESTORE_TASK, "/f"])
    log(f"  restore task removed: {code}")
    try:
        os.remove(cmd)
    except OSError:
        pass
    state.write("rearm", ids=ids)


# ---------------------------------------------------------------- supervision

class Worker:
    def __init__(self, kind, cfg_path):
        self.kind = kind
        self.cfg_path = cfg_path
        self.proc = None
        self.started = 0.0
        self.tripped = False
        self.seen = False          # has reported in at least once
        self.last_ok = 0.0         # time of its last status report
        self.failed = None         # never started: an error, not a kill-switch trip

    def start(self):
        cmd = config.exe_command("--" + self.kind, "--config", self.cfg_path)
        if not getattr(sys, "frozen", False):
            cmd[0] = cmd[0].replace("pythonw.exe", "python.exe")
        try:
            os.remove(state.path(self.kind))
        except OSError:
            pass
        self.seen = False
        self.failed = None
        self.last_ok = 0.0
        self.proc = subprocess.Popen(cmd, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=open(os.path.join(state.DIR, self.kind + ".err"), "w"))
        self.started = time.time()
        log(f"{self.kind} worker started (pid {self.proc.pid})")

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        log(f"{self.kind} worker stopped on purpose")

    def problem(self):
        """None, or why this worker counts as crashed/frozen."""
        if self.proc is None:
            return None
        if self.proc.poll() is not None:
            if not self.seen:
                self.failed = f"exited with code {self.proc.returncode} while starting"
                log(f"{self.kind} worker {self.failed} (not tripping: it never ran)")
                self.proc = None
                return None
            return f"exited with code {self.proc.returncode}"
        d = state.read(self.kind)
        if d.get("pid") == self.proc.pid and "t" in d:
            self.last_ok = max(self.last_ok, d["t"])
            if not self.seen:
                self.seen = True
                log(f"{self.kind} worker reported in after {time.time() - self.started:.1f} s")
        if not self.seen:
            if time.time() - self.started > GRACE and not self.failed:
                self.failed = "didn't start"
                log(f"{self.kind} worker didn't start within {GRACE:.0f} s (not tripping: it never ran)")
            return None
        # one unreadable status file is not a crash: only silence longer than TIMEOUT is
        a = time.time() - self.last_ok
        return f"silent for {a:.1f} s" if a > TIMEOUT else None


def run_guard(cfg_path):
    import ctypes
    if not ctypes.windll.shell32.IsUserAnAdmin():
        return 5
    mutex = ctypes.windll.kernel32.CreateMutexW(None, True, "Global\\OneClickOpSecGuard")
    if ctypes.windll.kernel32.GetLastError() == 183:          # already running
        return 0
    state.lock_down()                      # also repairs files an older version locked badly
    boot = state.boot_time()
    phase = {"v": "setup", "msg": ""}

    def report(msg):
        phase["msg"] = msg
        state.write("guard", phase=phase["v"], message=msg, boot=boot, tripped=[])

    settings = state.Settings(cfg_path)
    cfg = settings.get()
    report("Starting…")
    _cam["ok"] = cam_ok = ensure_camera() if cfg["video_on"] else not remove_camera()
    cable_ok = _setup_cable(report) if cfg["voice_on"] else cable_installed()
    log(f"setup: camera {cam_ok}, cable {cable_ok}")
    state.lock_down()                      # after setup: admins write, everyone reads

    kill = KillSwitch()
    workers = {"video": Worker("video", cfg_path), "voice": Worker("voice", cfg_path)}
    ids = {"video": None, "voice": None}
    tripped = []
    phase["v"] = "on"
    t_ids_box = [0.0, time.time()]          # [last device-id refresh, last re-arm handled]
    while True:
        try:
            if _supervise_once(settings, workers, ids, tripped, kill, boot, cable_ok, t_ids_box):
                break
        except Exception:
            import traceback
            log("guard loop error:\n" + traceback.format_exc())
            time.sleep(1)
        time.sleep(0.25)
    ctypes.windll.kernel32.ReleaseMutex(mutex)
    return 0


def _setup_cable(report):
    """Install VB-CABLE if needed (keeping the user's default devices). True when it's there."""
    try:
        defaults = None
        try:
            import audiodefault
            defaults = audiodefault.get_defaults()
        except Exception as e:
            log(f"reading default devices: {e}")
        return ensure_cable(report, defaults)
    except Exception as e:
        log(f"VB-CABLE setup failed: {e}")
        return False


_ids_busy = {"v": False}
_late = {"cable": None}         # VB-CABLE result when voice is turned on after the guard started


_cam = {"ok": False, "want": None}      # is One Click OpSec Camera in Windows; last wanted state


def _supervise_once(settings, workers, ids, tripped, kill, boot, cable_ok, t_ids_box):
    """One pass of the supervision loop. Returns True when the guard should exit."""
    import devices
    if True:
        cfg = settings.get()
        want = {"video": cfg["video_on"], "voice": cfg["voice_on"]}
        if _late["cable"] is not None:
            cable_ok = _late["cable"]
        if want["voice"] and not cable_ok and not _late.get("busy") and _late.get("tried") is not True:
            # voice turned on while only the camera was running: set up VB-CABLE on the side,
            # so the camera stays supervised meanwhile
            import threading
            _late.update(tried=True, busy=True, msg="Setting up VB-CABLE…")
            log("voice turned on later: setting up VB-CABLE")

            def setup():
                ok = _setup_cable(lambda m: _late.__setitem__("msg", m))
                _late.update(cable=ok, busy=False, msg=None)
            threading.Thread(target=setup, daemon=True).start()
        if not want["voice"]:
            _late["tried"] = False
        r = state.read("rearm").get("t", 0)
        if r > t_ids_box[1]:
            t_ids_box[1] = r
            if tripped:
                log(f"re-armed: restarting {tripped}")
                for w in workers.values():
                    if w.tripped:
                        w.tripped, w.proc, w.seen, w.failed = False, None, False, None
                tripped.clear()
                kill.disabled.clear()
                t_ids_box[0] = 0.0
        if not any(want.values()):
            for w in workers.values():
                w.stop()
            remove_camera()
            state.write("guard", phase="off", message="Turned off", boot=boot, tripped=tripped)
            log("both parts turned off: guard exiting")
            return True
        # which real devices the kill switch would turn off (refreshed every few seconds)
        # (on the side: the lookup takes a couple of seconds and must not stall the heartbeat)
        if time.time() - t_ids_box[0] > 5 and not _ids_busy["v"]:
            t_ids_box[0] = time.time()
            _ids_busy["v"] = True
            import threading

            def refresh(cam_name=cfg["camera"], mic_name=cfg["mic"]):
                try:
                    import comtypes
                    comtypes.CoInitialize()
                    cams = devices.cameras()
                    cam = next((n for _i, n, _p in cams if n == cam_name), cams[0][1] if cams else "")
                    try:
                        real = devices.microphones()
                        mic = mic_name if mic_name in real else (real[0] if real else "")
                    except Exception:
                        mic = ""
                    c_id, m_id = devices.pnp_ids(cam, mic)
                    ids["video"] = c_id or ids["video"]
                    ids["voice"] = m_id or ids["voice"]
                except Exception as e:
                    log(f"device lookup: {e}")
                finally:
                    _ids_busy["v"] = False
            threading.Thread(target=refresh, daemon=True).start()
        if want["voice"] and not cable_ok and _late.get("busy"):
            want = dict(want, voice=False)          # start the voice worker once VB-CABLE is ready
        if want["video"] and not _cam["ok"] and _cam["want"] is not True:
            _cam["ok"] = ensure_camera()        # camera turned on while only the voice was running
        _cam["want"] = want["video"]
        for kind, w in workers.items():
            if w.tripped:
                continue
            if want[kind] and not w.running() and w.proc is None and not w.failed:
                w.start()
            elif not want[kind] and w.proc is not None:
                w.stop()
                if kind == "video":
                    _cam["ok"] = not remove_camera()
            why = w.problem() if want[kind] else None
            if why:
                w.tripped = True
                tripped.append(kind)
                try:
                    w.proc.kill()
                except Exception:
                    pass
                kill.trip([ids[kind]], f"{kind} {why}")
        msg = "Protected" if not tripped else "Kill switch tripped"
        if _late.get("busy") and _late.get("msg"):
            msg = _late["msg"]
        if want["video"] and not _cam["ok"]:
            msg = "One Click OpSec Camera could not be added"
        failed = {k: w.failed for k, w in workers.items() if w.failed}
        state.write("guard", phase="on", message=msg, boot=boot, tripped=tripped,
                    camera_ok=_cam["ok"], cable_ok=cable_ok, ids=ids, want=want, failed=failed)
    return False
