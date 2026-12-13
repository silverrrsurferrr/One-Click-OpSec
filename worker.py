"""The two workers the guard runs: camera disguise and voice disguise.

Both are fail-closed: whatever goes wrong, they send a safe card or silence, never the
real picture or voice. Each rewrites its status file several times a second from its
main loop; if that stops, the guard treats the worker as crashed or frozen.
"""
import threading
import time
import traceback

import os
import sys

import config
import state


def note(msg):
    print(time.strftime("%H:%M:%S ") + msg, file=sys.stderr, flush=True)


def crash_test(cfg, kind):
    """Lets the kill switch be tested: the worker dies the way a crash would."""
    if cfg.get("crash_test") == kind:
        note("crash test requested: exiting abruptly")
        os._exit(70)


def _admin():
    import ctypes
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


# ====================================================================== camera

class Grabber:
    """Reads the webcam on its own thread, so the frame loop never waits on the camera."""

    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None
        self.stamp = 0.0
        self.want = None           # (index, name)
        self.name = ""
        self.error = None
        self.stop = False
        threading.Thread(target=self._run, daemon=True, name="grab").start()

    def latest(self):
        with self.lock:
            return self.frame, self.stamp

    def _run(self):
        import cv2
        cap, have = None, None
        while not self.stop:
            want = self.want
            if want != have:
                if cap is not None:
                    cap.release()
                    cap = None
                with self.lock:
                    self.frame = None
                have = want
                if want is None:
                    time.sleep(0.2)
                    continue
                cap = cv2.VideoCapture(want[0], cv2.CAP_DSHOW)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                self.name = want[1]
                self.error = None if cap.isOpened() else "The webcam could not be opened"
            if cap is None or not cap.isOpened():
                time.sleep(0.5)
                have = None if cap is None else have
                if cap is not None and not cap.isOpened():
                    cap.release()
                    cap, have = None, None
                    time.sleep(1.5)
                continue
            ok, f = cap.read()
            if ok and f is not None:
                with self.lock:
                    self.frame, self.stamp = f, time.time()
                self.error = None
            else:
                self.error = "No picture from the webcam"
                time.sleep(0.1)
        if cap is not None:
            cap.release()


def pick_camera(name):
    import devices
    cams = devices.cameras()
    for i, n, _p in cams:
        if n == name:
            return i, n
    return (cams[0][0], cams[0][1]) if cams else None


def run_video(cfg_path):
    note(f"video worker starting (pid {os.getpid()}, admin={_admin()})")
    state.write("video", fps=0, camera="", filter="", watching=False, error=None, starting=True)
    import cv2  # noqa: F401  (load before the loop)
    import camfx
    import opseccam
    note("video imports done")
    settings = state.Settings(cfg_path)
    fx = camfx.VideoFX()
    writer = opseccam.Writer()
    grab = Grabber()
    cam_name = None
    fps, frames, t_fps = 0.0, 0, time.time()
    last_card = None
    t_cam_check = 0.0
    first = True
    while True:
        t0 = time.time()
        cfg = settings.get()
        crash_test(cfg, "video")
        if cfg["camera"] != cam_name or (grab.want is None and t0 - t_cam_check > 3):
            cam_name = cfg["camera"]
            t_cam_check = t0
            grab.want = pick_camera(cam_name)
        cons = writer.consumer()
        if cons:
            w, h = cons
            if w > 1280:
                w, h = 1280, int(h * 1280 / w) // 2 * 2
        else:
            w, h = 960, 540
        frame, stamp = grab.latest()
        err = None
        if frame is not None and t0 - stamp < 1.0:
            try:
                out = fx.render(frame, cfg["video_filter"], camfx.detail_for(cfg, cfg["video_filter"]), (w, h))
            except Exception:
                err = "Filter error: " + traceback.format_exc(limit=1).strip().splitlines()[-1]
                out = camfx.starting_card(w, h, "Camera protected")
        else:
            msg = grab.error or ("Starting the camera…" if grab.want else "No webcam found")
            err = None if msg.startswith("Starting") else msg
            if last_card is None or last_card[0] != (w, h, msg):
                last_card = ((w, h, msg), camfx.starting_card(w, h, msg))
            out = last_card[1]
        del frame                                    # nothing below may touch the raw frame
        if writer.ensure():
            writer.send(out)
        frames += 1
        if t0 - t_fps >= 1.0:
            fps, frames, t_fps = frames / (t0 - t_fps), 0, t0
        state.write("video", fps=round(fps, 1), camera=grab.name, filter=cfg["video_filter"],
                    watching=bool(cons), error=err)
        if first:
            note("video loop running")
            first = False
        # 30 fps while an app watches, 15 for the preview alone
        period = 1 / 30 if cons else 1 / 15
        dt = time.time() - t0
        if dt < period:
            time.sleep(period - dt)


# ====================================================================== voice

def run_voice(cfg_path):
    note(f"voice worker starting (pid {os.getpid()}, admin={_admin()})")
    state.write("voice", level=0, gate_open=False, filter="", mic="", error=None, running=False, starting=True)
    import collections

    import numpy as np
    import sounddevice as sd

    import devices
    import voicefx

    settings = state.Settings(cfg_path)
    cfg = settings.get()
    voice = voicefx.Voice(cfg["voice_filter"], cfg["gate"])
    lock = threading.Lock()
    out_q = collections.deque()
    mon_q = collections.deque()
    info = {"in_t": 0.0, "error": None}
    streams = []
    have = None

    def on_input(indata, frames, t, status):
        info["in_t"] = time.time()
        try:
            with lock:
                y = voice.process(indata[:, 0])
        except Exception:
            y = np.zeros(voicefx.H, np.float32)       # fail closed: silence
        out_q.append(y)
        while len(out_q) > 8:
            out_q.popleft()
        if mon_on[0]:
            mon_q.append(y)
            while len(mon_q) > 8:
                mon_q.popleft()

    def make_out(q):
        def on_output(outdata, frames, t, status):
            y = q.popleft() if q else None
            if y is None or len(y) != frames:
                outdata.fill(0)
            else:
                outdata[:] = y[:, None]
        return on_output

    mon_on = [False]

    def close():
        for s in streams:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
        streams.clear()

    def open_streams(mic, monitor):
        close()
        out_q.clear()
        mon_q.clear()
        sd._terminate()
        sd._initialize()
        cable = devices.find_audio(devices.CABLE_PLAY, output=True)
        mic_i = devices.find_audio(mic) if mic and "cable" not in mic.lower() else None
        if mic_i is None:
            # Windows default, but never a VB-CABLE device (that would record our own output)
            real = devices.microphones()
            mic_i = devices.find_audio(real[0]) if real else None
        if cable is None:
            return "VB-CABLE isn't installed yet (restart the PC if setup just installed it)"
        if mic_i is None or mic_i < 0:
            return "No microphone found"
        ws = sd.WasapiSettings(auto_convert=True)
        common = dict(samplerate=voicefx.SR, blocksize=voicefx.H, dtype="float32", latency="low", extra_settings=ws)
        o = sd.OutputStream(device=cable, channels=1, callback=make_out(out_q), **common)
        i = sd.InputStream(device=mic_i, channels=1, callback=on_input, **common)
        streams.extend([o, i])
        if monitor:
            try:
                api = devices._wasapi(sd)
                spk = sd.query_hostapis(api)["default_output_device"]
                m = sd.OutputStream(device=spk, channels=1, callback=make_out(mon_q), **common)
                streams.append(m)
            except Exception:
                pass
        for s in streams:
            s.start()
        info["mic"] = sd.query_devices(mic_i)["name"]
        return None

    note("voice imports done")
    t_retry = 0.0
    first = True
    while True:
        cfg = settings.get()
        crash_test(cfg, "voice")
        with lock:
            if cfg["voice_filter"] != voice.mode:
                voice.set_mode(cfg["voice_filter"])
            voice.set_gate(cfg["gate"])
        mon_on[0] = cfg["monitor"]
        want = (cfg["mic"], cfg["monitor"])
        now = time.time()
        stalled = streams and now - info["in_t"] > 3.0
        if (want != have or not streams or stalled) and now - t_retry > 3.0:
            t_retry = now
            try:
                info["error"] = open_streams(*want)
            except Exception as e:
                info["error"] = "Audio device error: " + str(e)[:120]
                close()
            have = want if not info["error"] else None
        state.write("voice", level=round(voice.level, 3), gate_open=voice.gain > 0.5, filter=voice.mode,
                    mic=info.get("mic", ""), error=info["error"], running=bool(streams) and not stalled)
        if first:
            note(f"voice loop running (error: {info['error']})")
            first = False
        time.sleep(0.1)
