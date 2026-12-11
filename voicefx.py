"""Voice disguises for One Click OpSec.

Every filter *re-synthesises* the voice instead of bending it, so the original voice
never passes through:

1. Each 32 ms frame is analysed into a coarse spectral envelope (cepstral liftering):
   roughly which vowel or consonant is being said, without the fine detail that
   identifies a speaker.
2. That envelope is warped along the frequency axis so that *every* speaker ends up with
   the same vocal-tract length (speaker normalisation): a deep male and a high female
   voice come out alike. A small random offset is added once per session.
3. It is imposed on a synthetic source: a fixed-pitch buzz, noise, or a chord. The
   speaker's pitch and intonation are therefore discarded entirely.
4. Background defences: a low cut removes everything under 120 Hz (mains hum, which can
   date and locate a recording, and engine rumble); a steady-noise suppressor removes
   constant background before analysis; a noise gate silences everything between words.
   Because only a coarse envelope (about 700 Hz resolution) survives, narrow background
   tones, and the Doppler shift of aircraft, traffic or trains, cannot be carried at all.

Pitch-shifting alone can be reversed; this cannot, because the information that would
be needed (pitch contour, fine spectral detail, original phase) is never transmitted.

Processing runs at 16 kHz (plenty for speech, and what voice chat codecs keep anyway).
"""
import numpy as np

SR = 16000
N = 512            # frame (32 ms)
H = 128            # hop (8 ms): the block size the audio callback must use
LIFTER = 22        # cepstral coefficients kept: lower = coarser envelope = more anonymous
NOISE_SUB = 2.5    # how hard the steady background is removed
WOBBLE = 0.035     # per-frame random warp (fraction)

TARGET = 1000.0    # every voice is normalised to this long-term envelope centroid (Hz)

MODES = {
    # carrier pitches (Hz), target vocal-tract scale (x TARGET), vibrato (rate Hz, depth), extra
    "robot": {"f0": [112.0], "scale": 1.00, "vib": (0.0, 0.0)},
    "whisper": {"f0": [], "scale": 1.02, "vib": (0.0, 0.0)},
    "deep": {"f0": [84.0], "scale": 0.95, "vib": (0.35, 0.015)},
    "alien": {"f0": [210.0], "scale": 1.12, "vib": (5.5, 0.035), "ring": 30.0},
    "radio": {"f0": [132.0], "scale": 1.0, "vib": (0.0, 0.0), "band": (300.0, 3400.0)},
    "choir": {"f0": [130.8, 164.8, 196.0], "scale": 0.98, "vib": (5.0, 0.01)},
}


def _saw_table(size=4096):
    """One period of a band-limited sawtooth (harmonics up to 7.5 kHz at 70 Hz)."""
    t = np.arange(size) / size
    out = np.zeros(size)
    for k in range(1, 108):
        out += np.sin(2 * np.pi * k * t) / k
    return (out / np.abs(out).max()).astype(np.float32)


_TABLE = _saw_table()
_WIN = np.sqrt(np.hanning(N + 1)[:N]).astype(np.float32)       # sqrt-Hann: analysis x synthesis = Hann
_OLA = 2.0                                                    # Hann at 75 % overlap sums to 2


class Voice:
    def __init__(self, mode="robot", gate=40, seed=None):
        rng = np.random.default_rng(seed)
        self.rng = rng
        self.jitter = float(rng.uniform(0.95, 1.05))           # per-session vocal-tract offset
        self.pitch_jitter = float(rng.uniform(0.94, 1.06))     # per-session pitch offset
        self.inbuf = np.zeros(N, np.float32)
        self.cbuf = np.zeros(N, np.float32)
        self.nbuf = np.zeros(N, np.float32)
        self.outbuf = np.zeros(N, np.float32)
        self.phase = []
        self.t = 0
        self.gain = 0.0
        self.level = 0.0                                       # input level 0..1 for the UI meter
        self.lp = 0.0
        self.centroid = TARGET                                 # running estimate of this speaker
        self.sm = None                                         # smoothed spectrum
        self.cur_min = None                                    # minimum-statistics noise floor:
        self.mins = []                                         # minima of the last ~1.5 s
        self.cur_n = 0
        self.agc = 1.0
        self.wob = 0.0
        self.set_mode(mode)
        self.set_gate(gate)
        bins = np.arange(N // 2 + 1, dtype=np.float32)
        self.bins = bins
        self.freqs = bins * SR / N
        self.lowcut = np.clip((self.freqs - 90.0) / 60.0, 0.0, 1.0).astype(np.float32)

    def set_mode(self, mode):
        self.mode = mode if mode in MODES else "robot"
        m = MODES[self.mode]
        self.f0 = [f * self.pitch_jitter for f in m["f0"]]
        self.scale = m["scale"] * self.jitter
        self.phase = [self.rng.uniform(0, 1) for _ in self.f0]

    def set_gate(self, gate):
        # gate 0..100 → threshold -62 .. -30 dBFS
        self.gate_db = -62.0 + 32.0 * max(0, min(100, gate)) / 100.0

    # ---------------------------------------------------------------- sources
    def _carrier(self):
        m = MODES[self.mode]
        n = np.arange(H, dtype=np.float32)
        tsec = (self.t + n) / SR
        out = np.zeros(H, np.float32)
        rate, depth = m["vib"]
        vib = 1.0 + depth * np.sin(2 * np.pi * rate * tsec) if depth else 1.0
        for i, f in enumerate(self.f0):
            inc = f * vib / SR
            ph = self.phase[i] + np.cumsum(np.broadcast_to(inc, (H,)))
            self.phase[i] = float(ph[-1] % 1.0)
            out += _TABLE[((ph % 1.0) * len(_TABLE)).astype(np.int64) % len(_TABLE)]
        return out

    # ---------------------------------------------------------------- one hop
    def process(self, block):
        """block: H float32 samples (-1..1) → H disguised samples. Never returns input samples."""
        block = np.asarray(block, np.float32).reshape(-1)[:H]
        if block.shape[0] < H:
            block = np.pad(block, (0, H - block.shape[0]))
        self.inbuf = np.concatenate([self.inbuf[H:], block])
        self.cbuf = np.concatenate([self.cbuf[H:], self._carrier()])
        self.nbuf = np.concatenate([self.nbuf[H:], self.rng.standard_normal(H).astype(np.float32) * 0.3])
        self.t += H

        x = self.inbuf * _WIN
        rms = float(np.sqrt(np.mean(self.inbuf[-H * 2:] ** 2)) + 1e-9)
        self.level = min(1.0, max(0.0, (20 * np.log10(rms) + 60) / 60))
        X = np.fft.rfft(x)
        mag = np.abs(X) + 1e-7
        # steady background (hum, fans, engines, a passing aircraft's drifting tone): the noise
        # floor is the minimum of the smoothed spectrum over the last ~1.5 s, and it is removed
        self.sm = mag.copy() if self.sm is None else self.sm * 0.6 + mag * 0.4
        self.cur_min = self.sm.copy() if self.cur_min is None else np.minimum(self.cur_min, self.sm)
        self.cur_n += 1
        if self.cur_n >= 16:
            self.mins = (self.mins + [self.cur_min])[-11:]
            self.cur_min, self.cur_n = None, 0
        floor = self.cur_min if self.cur_min is not None else self.sm
        for m_ in self.mins:
            floor = np.minimum(floor, m_)
        raw_e = float((mag ** 2).sum()) + 1e-12
        mag = np.maximum(mag - NOISE_SUB * floor, mag * 0.02) + 1e-7
        speech_rms = rms * float(np.sqrt((mag ** 2).sum() / raw_e))
        env_log = self._lifter(np.log(mag))
        # unvoiced (s, f, t, sh...) frames have their energy high up: use noise for those
        hi = mag[self.freqs > 3000].sum()
        uv = float(np.clip(hi / (mag.sum() + 1e-9) * 2.2 - 0.25, 0.0, 1.0))
        # speaker normalisation: learn this voice's long-term envelope centroid, then warp
        # every voice to the same target: env'(f) = env(f / warp)
        db_now = 20 * np.log10(speech_rms + 1e-9)
        if db_now > self.gate_db and uv < 0.5:
            band = (self.freqs > 250) & (self.freqs < 4000)
            e = np.exp(env_log[band])
            c = float((self.freqs[band] * e).sum() / (e.sum() + 1e-9))
            self.centroid += (c - self.centroid) * 0.02
        warp = float(np.clip(TARGET * self.scale / self.centroid, 0.72, 1.4))
        # per-frame random wobble (about 3 %): background tones can't be followed precisely enough
        # to measure a Doppler shift, and fine spectral detail can't be averaged back out
        self.wob += (self.rng.normal(0, 0.012) - self.wob * 0.2)
        warp *= 1.0 + float(np.clip(self.wob, -WOBBLE, WOBBLE))
        env_w = np.exp(np.interp(self.bins / warp, self.bins, env_log, right=env_log[-1]))
        env_w = env_w * self.lowcut                            # low cut: hum and rumble never reach the output
        band = MODES[self.mode].get("band")
        if band:
            env_w = env_w * np.clip((self.freqs - band[0]) / 150 + 0.02, 0, 1) * np.clip((band[1] - self.freqs) / 400 + 0.02, 0, 1)

        noise = np.fft.rfft(self.nbuf * _WIN)
        noise /= np.exp(self._lifter(np.log(np.abs(noise) + 1e-7)))
        if self.f0:
            C = np.fft.rfft(self.cbuf * _WIN)
            C /= np.exp(self._lifter(np.log(np.abs(C) + 1e-7)))
            src = C * (1 - uv) + noise * uv
        else:
            src = noise
        Y = src * env_w
        y = np.fft.irfft(Y, N).astype(np.float32) * _WIN / _OLA

        # noise gate with a little hold
        target = 1.0 if db_now > self.gate_db else 0.0
        k = 0.5 if target > self.gain else 0.06
        self.gain += (target - self.gain) * k
        y *= self.gain

        self.outbuf[:-H] = self.outbuf[H:]
        self.outbuf[-H:] = 0.0
        self.outbuf += y
        out = self.outbuf[:H].copy()
        out = self._post(out)
        # automatic level: every filter at the same loudness while speaking, then a soft limiter
        orms = float(np.sqrt(np.mean(out ** 2)) + 1e-9)
        if self.gain > 0.5 and orms > 1e-4:
            want = float(np.clip(0.1 / orms, 0.1, 30.0))
            self.agc += (want - self.agc) * (0.05 if want < self.agc else 0.01)
        out = out * self.agc
        return (np.tanh(out * 1.2) / 1.2).astype(np.float32)

    def _lifter(self, logmag):
        c = np.fft.irfft(logmag, N)
        c[LIFTER:N - LIFTER + 1] = 0.0
        return np.fft.rfft(c).real

    def _post(self, out):
        m = MODES[self.mode]
        if m.get("ring"):
            n = np.arange(H)
            out = out * (0.55 + 0.45 * np.sin(2 * np.pi * m["ring"] * (self.t - H + n) / SR)).astype(np.float32)
        if m.get("band"):
            out = np.tanh(out * 1.3) * 0.8                     # walkie-talkie drive
            lvl = float(np.sqrt(np.mean(out ** 2)) + 1e-6)
            out += (self.rng.random(H) < 0.006) * self.rng.uniform(-2.0, 2.0, H) * lvl * self.gain
        return out.astype(np.float32)


def process_signal(sig, mode="robot", gate=0, seed=1):
    """Offline helper (tests): whole signal at SR → disguised signal."""
    v = Voice(mode, gate, seed)
    out = []
    sig = np.asarray(sig, np.float32)
    for i in range(0, len(sig) - H + 1, H):
        out.append(v.process(sig[i:i + H]))
    return np.concatenate(out) if out else np.zeros(0, np.float32)
