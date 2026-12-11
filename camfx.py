"""Video disguises for One Click OpSec.

Safety rule: every filter starts from a *bottleneck*, the webcam frame shrunk to a few
dozen columns, smoothed over time and quantised. A filter draws its output only from
that bottleneck (plus noise and fixed patterns), never from the full-resolution frame,
so no filter can leak fine detail such as eyes, skin texture or the room behind you,
whatever it does afterwards. "max" uses the coarsest grids; "strong" is a little finer.

Silhouette is the one exception that looks at the full frame (to find your outline), but
its output is only a flat shape traced at a coarse resolution, never camera pixels.
"""
import math
import os
import time

import cv2
import numpy as np

import config

# columns in the bottleneck for each filter: (strong, max)
GRID = {
    "ascii": (64, 48),
    "matrix": (56, 40),
    "pixelate": (28, 20),
    "thermal": (32, 22),
    "shatter": (110, 64),     # number of shards
    "static": (40, 28),
    "silhouette": (120, 84),
}

COLORS = {"green": (90, 255, 60), "white": (235, 235, 235), "amber": (40, 176, 255)}   # BGR


def _glyph_atlas(chars, cw, ch):
    """One tile per character, white on black, cw x ch pixels."""
    tiles = []
    scale = ch / 26.0
    for c in chars:
        t = np.zeros((ch, cw), np.uint8)
        if c != " ":
            (tw, th), _ = cv2.getTextSize(c, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
            org = ((cw - tw) // 2, (ch + th) // 2)
            cv2.putText(t, c, org, cv2.FONT_HERSHEY_SIMPLEX, scale, 255, max(1, int(round(scale * 1.6))), cv2.LINE_AA)
        tiles.append(t)
    return np.stack(tiles)


class Bottleneck:
    """Shrinks frames to cols x rows, with temporal smoothing and dithered quantisation."""

    def __init__(self):
        self.ema = {}
        self.rng = np.random.default_rng()

    def get(self, img, cols, rows, key, colour=True, levels=12, smooth=0.45, dither=0.35):
        small = cv2.resize(img, (cols, rows), interpolation=cv2.INTER_AREA).astype(np.float32)
        if not colour:
            small = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        prev = self.ema.get(key)
        if prev is not None and prev.shape == small.shape:
            small = prev * smooth + small * (1 - smooth)
        self.ema[key] = small
        step = 255.0 / (levels - 1)
        noisy = small + self.rng.uniform(-step * dither, step * dither, small.shape).astype(np.float32)
        return (np.clip(np.round(noisy / step), 0, levels - 1) * step).astype(np.uint8)


class Matte:
    """MODNet person matte on its own (lazy) onnxruntime session."""

    def __init__(self):
        self.sess = None
        self.failed = False
        self.inp = None

    def _load(self):
        path = os.path.join(config.BASE, "models", "modnet.onnx")
        try:
            import onnxruntime as ort
            prov = [p for p in ("DmlExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
            so = ort.SessionOptions()
            so.log_severity_level = 3
            self.sess = ort.InferenceSession(path, so, providers=prov)
            self.inp = self.sess.get_inputs()[0].name
        except Exception:
            self.failed = True

    def __call__(self, img):
        # load on a background thread: the frame loop must never stall (the guard watches it)
        if self.sess is None and not self.failed and not getattr(self, "loading", False):
            import threading
            self.loading = True
            threading.Thread(target=self._load, daemon=True).start()
        if self.sess is None:
            return None
        x = cv2.resize(img, (512, 288), interpolation=cv2.INTER_AREA)
        x = cv2.cvtColor(x, cv2.COLOR_BGR2RGB).astype(np.float32)
        x = (x - 127.5) / 127.5
        x = x.transpose(2, 0, 1)[None]
        try:
            return self.sess.run(None, {self.inp: x})[0][0, 0]
        except Exception:
            self.failed = True
            return None


class VideoFX:
    def __init__(self):
        self.bn = Bottleneck()
        self.cache = {}
        self.rng = np.random.default_rng()
        self.t0 = time.time()
        self.matte = Matte()
        self.prev_motion = None

    def _get(self, key, fn):
        v = self.cache.get(key)
        if v is None:
            v = self.cache[key] = fn()
        return v

    def render(self, img, name, level="max", size=(1280, 720), ascii_color="green"):
        """Disguised frame of `size`. Never returns `img` or any full-resolution part of it."""
        w, h = size
        fn = getattr(self, "fx_" + name, None) or self.fx_blackout
        out = fn(img, w, h, 1 if level == "max" else 0, ascii_color)
        if out.shape[:2] != (h, w):
            out = cv2.resize(out, (w, h), interpolation=cv2.INTER_NEAREST)
        return out

    def _cols(self, name, lv):
        return GRID[name][lv]

    # ------------------------------------------------------------ ASCII
    def fx_ascii(self, img, w, h, lv, colour):
        cols = self._cols("ascii", lv)
        cw = max(4, w // cols)
        ch = int(cw * 1.9)
        rows = max(4, h // ch)
        chars = " .,:;-=+*oO8#"
        atlas = self._get(("ascii", cw, ch), lambda: _glyph_atlas(chars, cw, ch))
        g = self.bn.get(img, cols, rows, ("ascii", cols, rows), colour=False, levels=len(chars))
        g = cv2.equalizeHist(g)
        idx = (g.astype(np.int32) * (len(chars) - 1) + 127) // 255
        txt = atlas[idx].transpose(0, 2, 1, 3).reshape(rows * ch, cols * cw)
        c = COLORS.get(colour, COLORS["green"])
        out = np.zeros((rows * ch, cols * cw, 3), np.uint8)
        for i in range(3):
            out[..., i] = (txt.astype(np.uint16) * c[i] // 255).astype(np.uint8)
        out = cv2.add(out, cv2.GaussianBlur(out, (0, 0), 2.5) // 2)
        canvas = np.zeros((h, w, 3), np.uint8)
        oy, ox = (h - out.shape[0]) // 2, (w - out.shape[1]) // 2
        canvas[oy:oy + out.shape[0], ox:ox + out.shape[1]] = out
        return canvas

    # ------------------------------------------------------------ Matrix
    def fx_matrix(self, img, w, h, lv, colour):
        cols = self._cols("matrix", lv)
        cw = max(4, w // cols)
        ch = int(cw * 1.25)
        rows = max(4, h // ch)
        chars = "0123456789ABCDEFZ:+=*<>"
        atlas = self._get(("mx", cw, ch), lambda: _glyph_atlas(chars, cw, ch))
        st = self.cache.get(("mxs", cols, rows))
        if st is None:
            st = {"head": self.rng.uniform(-rows, rows, cols), "speed": self.rng.uniform(0.25, 0.8, cols),
                  "glyph": self.rng.integers(0, len(chars), (rows, cols)), "len": self.rng.uniform(6, rows * 0.9, cols)}
            self.cache[("mxs", cols, rows)] = st
        st["head"] += st["speed"]
        wrap = st["head"] - st["len"] > rows
        st["head"][wrap] = self.rng.uniform(-rows * 0.5, 0, wrap.sum())
        flip = self.rng.random((rows, cols)) < 0.04
        st["glyph"][flip] = self.rng.integers(0, len(chars), flip.sum())
        y = np.arange(rows)[:, None]
        d = st["head"][None, :] - y                         # distance behind each drop's head
        trail = np.where((d >= 0) & (d < st["len"][None, :]), 1.0 - d / st["len"][None, :], 0.0)
        g = self.bn.get(img, cols, rows, ("mx", cols, rows), colour=False, levels=8).astype(np.float32) / 255.0
        g = cv2.equalizeHist((g * 255).astype(np.uint8)).astype(np.float32) / 255.0
        bright = np.clip(trail * (0.18 + 0.95 * g) + 0.10 * g, 0, 1)
        head = (d >= 0) & (d < 1)
        txt = atlas[st["glyph"]].astype(np.float32).transpose(0, 2, 1, 3).reshape(rows * ch, cols * cw) / 255.0
        b = cv2.resize(bright, (cols * cw, rows * ch), interpolation=cv2.INTER_NEAREST)
        hd = cv2.resize(head.astype(np.float32), (cols * cw, rows * ch), interpolation=cv2.INTER_NEAREST)
        v = txt * b
        out = np.zeros((rows * ch, cols * cw, 3), np.float32)
        out[..., 1] = v * 255
        out[..., 0] = v * 70 + txt * hd * 200
        out[..., 2] = v * 40 + txt * hd * 200
        out[..., 1] = np.maximum(out[..., 1], txt * hd * 255)
        out = np.clip(out, 0, 255).astype(np.uint8)
        out = cv2.add(out, cv2.GaussianBlur(out, (0, 0), 3) // 2)
        canvas = np.zeros((h, w, 3), np.uint8)
        oy, ox = (h - out.shape[0]) // 2, (w - out.shape[1]) // 2
        canvas[oy:oy + out.shape[0], ox:ox + out.shape[1]] = out
        return canvas

    # ------------------------------------------------------------ Pixelate
    def fx_pixelate(self, img, w, h, lv, colour):
        cols = self._cols("pixelate", lv)
        rows = max(3, int(round(cols * h / w)))
        small = self.bn.get(img, cols, rows, ("px", cols, rows), colour=True, levels=6, smooth=0.6, dither=0.12)
        out = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
        gx = np.linspace(0, w, cols + 1).astype(int)[1:-1]
        gy = np.linspace(0, h, rows + 1).astype(int)[1:-1]
        out[:, gx] = (out[:, gx] * 0.75).astype(np.uint8)
        out[gy, :] = (out[gy, :] * 0.75).astype(np.uint8)
        return out

    # ------------------------------------------------------------ Thermal
    def fx_thermal(self, img, w, h, lv, colour):
        cols = self._cols("thermal", lv)
        rows = max(3, int(round(cols * h / w)))
        g = self.bn.get(img, cols, rows, ("th", cols, rows), colour=False, levels=10)
        g = cv2.equalizeHist(g)
        big = cv2.resize(g, (w // 4, h // 4), interpolation=cv2.INTER_CUBIC)
        big = cv2.GaussianBlur(big, (0, 0), max(1.0, w / 4 / cols * 0.6))
        out = cv2.applyColorMap(big, cv2.COLORMAP_INFERNO)
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)

    # ------------------------------------------------------------ Shatter
    def fx_shatter(self, img, w, h, lv, colour):
        n = self._cols("shatter", lv)
        sw, sh = 160, 90
        lab = self.cache.get(("sh", n))
        if lab is None:
            rng = np.random.default_rng(1234 + n)
            pts = np.stack([rng.uniform(0, sw, n), rng.uniform(0, sh, n)], 1).astype(np.float32)
            yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
            d = (xx[..., None] - pts[:, 0]) ** 2 + (yy[..., None] - pts[:, 1]) ** 2
            lab = d.argmin(2).astype(np.int32)
            big = cv2.resize(lab.astype(np.float32), (w, h), interpolation=cv2.INTER_NEAREST).astype(np.int32)
            edge = (np.diff(big, axis=0, prepend=big[:1]) != 0) | (np.diff(big, axis=1, prepend=big[:, :1]) != 0)
            self.cache[("sh", n)] = lab = (lab, big, edge)
        lab, big, edge = lab
        small = self.bn.get(img, sw, sh, ("sh", sw, sh), colour=True, levels=24, smooth=0.5).astype(np.float32)
        cnt = np.bincount(lab.ravel(), minlength=n).astype(np.float32) + 1e-6
        means = np.stack([np.bincount(lab.ravel(), small[..., i].ravel(), minlength=n) / cnt for i in range(3)], 1)
        means = (np.round(means / 51.0) * 51.0).clip(0, 255).astype(np.uint8)
        out = means[big]
        out[edge] = (out[edge] * 0.55).astype(np.uint8)
        return out

    # ------------------------------------------------------------ Static
    def fx_static(self, img, w, h, lv, colour):
        cols = self._cols("static", lv)
        rows = max(3, int(round(cols * h / w)))
        g = self.bn.get(img, cols, rows, ("st", cols, rows), colour=False, levels=16, smooth=0.2).astype(np.float32)
        mot = np.zeros_like(g) if self.prev_motion is None or self.prev_motion.shape != g.shape else np.abs(g - self.prev_motion)
        mot = np.maximum(mot - 24.0, 0)            # ignore dithering and sensor noise: only real movement shows
        self.prev_motion = g
        acc = self.cache.get(("stacc", cols, rows))
        acc = mot if acc is None or acc.shape != mot.shape else np.maximum(mot, acc * 0.82)
        self.cache[("stacc", cols, rows)] = acc
        m = cv2.resize(np.clip(acc / 40.0, 0, 1), (w // 2, h // 2), interpolation=cv2.INTER_CUBIC).clip(0, 1)
        noise = self.rng.integers(0, 256, (h // 2, w // 2), dtype=np.uint8).astype(np.float32)
        v = noise * (0.35 + 0.65 * m)
        lines = self._get(("stl", h // 2), lambda: np.where(np.arange(h // 2) % 2 == 0, 1.0, 0.82).astype(np.float32)[:, None])
        v = np.clip(v * lines, 0, 255).astype(np.uint8)
        return cv2.resize(cv2.cvtColor(v, cv2.COLOR_GRAY2BGR), (w, h), interpolation=cv2.INTER_NEAREST)

    # ------------------------------------------------------------ Silhouette
    def fx_silhouette(self, img, w, h, lv, colour):
        m = self.matte(img)
        if m is None:
            return self.fx_static(img, w, h, lv, colour)
        cols = self._cols("silhouette", lv)
        rows = max(3, int(round(cols * h / w)))
        small = cv2.resize(m, (cols, rows), interpolation=cv2.INTER_AREA)
        prev = self.cache.get(("silm", cols))
        if prev is not None and prev.shape == small.shape:
            small = prev * 0.5 + small * 0.5
        self.cache[("silm", cols)] = small
        big = cv2.resize(small, (w // 2, h // 2), interpolation=cv2.INTER_CUBIC)
        big = cv2.GaussianBlur(big, (0, 0), 3)
        mask = (big > 0.5).astype(np.uint8) * 255
        bg = self._get(("silbg", w, h), lambda: np.dstack([np.linspace(30, 12, h // 2)[:, None].repeat(w // 2, 1)] * 3).astype(np.uint8))
        out = bg.copy()
        c = COLORS.get(colour, COLORS["green"])
        out[mask > 0] = (34, 38, 42)
        edge = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
        out[edge > 0] = c
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)

    # ------------------------------------------------------------ Blackout
    def fx_blackout(self, img, w, h, lv, colour):
        def make():
            out = np.zeros((h, w, 3), np.uint8)
            s = h / 720.0
            txt = "Camera off"
            (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 1.1 * s, 2)
            cv2.putText(out, txt, ((w - tw) // 2, (h + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.1 * s, (110, 110, 110), max(1, int(2 * s)), cv2.LINE_AA)
            return out
        return self._get(("blk", w, h), make).copy()


def starting_card(w, h, text="Starting the camera…"):
    out = np.zeros((h, w, 3), np.uint8)
    s = h / 720.0
    (tw, th), _ = cv2.getTextSize(text.replace("…", "..."), cv2.FONT_HERSHEY_SIMPLEX, 1.0 * s, 2)
    cv2.putText(out, text.replace("…", "..."), ((w - tw) // 2, (h + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.0 * s,
                (120, 120, 120), max(1, int(2 * s)), cv2.LINE_AA)
    return out
