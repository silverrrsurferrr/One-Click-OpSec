"""Video disguises for One Click OpSec.

ASCII, Matrix and Pixelate are AC310 Studio's own effects, ported unchanged; the only
difference is that the number of text columns / blocks comes from the user's slider
(AC310's own level is the default). The other effects default to the same level of
detail and have a slider of their own. Blackout shows nothing of the camera at all.
"""
import os

import cv2
import numpy as np

import config

FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

# slider per effect: (default, minimum, maximum), in columns / blocks across the picture.
# ASCII / Matrix default 120 and Pixelate 96: exactly AC310 Studio's settings.
DETAIL = {
    "ascii": (120, 16, 160),
    "matrix": (120, 16, 160),
    "pixelate": (96, 8, 160),
    "silhouette": (120, 16, 160),
    "thermal": (120, 12, 160),
    "shatter": (120, 8, 160),
    "static": (120, 12, 160),
}


def detail_for(cfg, name):
    d, lo, hi = DETAIL.get(name, (120, 8, 160))
    try:
        return int(min(hi, max(lo, int((cfg.get("detail") or {}).get(name, d)))))
    except (TypeError, ValueError):
        return d


# ---------------------------------------------------------------- from AC310 Studio (fx.py)

def _posterize_lut(levels):
    x = np.arange(256)
    step = 255.0 / (levels - 1)
    return (np.round(x / step) * step).clip(0, 255).astype(np.uint8)


def _glyph_atlas(chars, cell, color=(255, 255, 255)):
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype(os.path.join(FONTS, "consolab.ttf"), int(cell * 1.15))
    except OSError:
        font = ImageFont.load_default()
    tiles = []
    for ch in chars:
        im = Image.new("L", (cell, cell), 0)
        d = ImageDraw.Draw(im)
        bb = d.textbbox((0, 0), ch, font=font)
        d.text(((cell - (bb[2] - bb[0])) / 2 - bb[0], (cell - (bb[3] - bb[1])) / 2 - bb[1]), ch, fill=255, font=font)
        tiles.append(np.array(im))
    return np.stack(tiles)                                 # (n, cell, cell)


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
        self.matte = Matte()
        self.prev_motion = None

    def _get(self, key, fn):
        v = self.cache.get(key)
        if v is None:
            v = self.cache[key] = fn()
        return v

    def render(self, img, name, detail=None, size=(1280, 720)):
        """Disguised frame of `size`. `detail`: columns / blocks across (None = the default)."""
        w, h = size
        if img.shape[:2] != (h, w):
            img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
        d, lo, hi = DETAIL.get(name, (120, 8, 160))
        n = int(min(hi, max(lo, detail or d)))
        fn = getattr(self, "fx_" + name, None) or self.fx_blackout
        out = fn(img, n)
        if out.shape[:2] != (h, w):
            out = cv2.resize(out, (w, h), interpolation=cv2.INTER_NEAREST)
        return out

    # ------------------------------------------------------------ AC310 Studio: ASCII / Matrix
    def _ascii(self, img, green, n):
        h, w = img.shape[:2]
        cell = max(8, w // n)
        cols, rows = w // cell, h // cell
        chars = " .:-=+*#%@" if not green else " .:-=+*01ｱ#@"[:12].replace("ｱ", "7")
        atlas = self._get(("ascii", cell, chars), lambda: _glyph_atlas(chars, cell))
        small = cv2.resize(img, (cols, rows), interpolation=cv2.INTER_AREA)
        g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        g = cv2.equalizeHist(g)
        idx = (g.astype(np.int32) * (len(chars) - 1) // 255)
        tiles = atlas[idx]
        txt = tiles.transpose(0, 2, 1, 3).reshape(rows * cell, cols * cell)
        if green:
            out = np.zeros((rows * cell, cols * cell, 3), np.uint8)
            txt = cv2.convertScaleAbs(txt, alpha=1.5)
            out[..., 1] = txt
            out[..., 0] = txt // 3
            out[..., 2] = txt // 4
            glow = cv2.GaussianBlur(out, (0, 0), 3)
            out = cv2.add(out, glow)
        else:
            colr = cv2.resize(cv2.convertScaleAbs(small, alpha=1.35, beta=40), (cols * cell, rows * cell), interpolation=cv2.INTER_NEAREST)
            out = cv2.multiply(colr, cv2.cvtColor(txt, cv2.COLOR_GRAY2BGR), scale=1 / 110.0)
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_NEAREST)

    def fx_ascii(self, img, n):
        return self._ascii(img, False, n)

    def fx_matrix(self, img, n):
        return self._ascii(img, True, n)

    # ------------------------------------------------------------ AC310 Studio: Pixel art
    def fx_pixelate(self, img, n):
        h, w = img.shape[:2]
        b = max(6, w // n)
        sm = cv2.resize(img, (w // b, h // b), interpolation=cv2.INTER_AREA)
        sm = cv2.LUT(sm, _posterize_lut(10))
        return cv2.resize(sm, (w, h), interpolation=cv2.INTER_NEAREST)

    # ------------------------------------------------------------ Thermal
    def fx_thermal(self, img, n):
        h, w = img.shape[:2]
        rows = max(3, int(round(n * h / w)))
        g = self.bn.get(img, n, rows, ("th", n, rows), colour=False, levels=32, smooth=0.4, dither=0.0)
        g = cv2.equalizeHist(g)
        big = cv2.resize(g, (w // 2, h // 2), interpolation=cv2.INTER_CUBIC)
        big = cv2.GaussianBlur(big, (0, 0), max(0.8, w / 2 / n * 0.5))
        out = cv2.applyColorMap(big, cv2.COLORMAP_INFERNO)
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)

    # ------------------------------------------------------------ Shatter
    def _shards(self, n, w, h):
        """Voronoi shards around a jittered grid with n cells across. Returns remap tables that
        point every output pixel at its shard's cell in a cols x rows image, and an edge mask."""
        cols, rows = n, max(2, int(round(n * h / w)))
        rng = np.random.default_rng(1234 + n)
        jx = rng.uniform(0.15, 0.85, (rows, cols)); jy = rng.uniform(0.15, 0.85, (rows, cols))
        cw, ch = w / cols, h / rows
        lw, lh = min(w, cols * 6), min(h, rows * 6)           # computed at ~6 px per shard, then scaled
        yy, xx = np.mgrid[0:lh, 0:lw].astype(np.float32)
        px, py = (xx + 0.5) * (w / lw), (yy + 0.5) * (h / lh)
        gx = np.clip((px // cw).astype(int), 0, cols - 1); gy = np.clip((py // ch).astype(int), 0, rows - 1)
        best = np.full((lh, lw), np.inf, np.float32)
        bx = np.zeros((lh, lw), np.float32); by = np.zeros((lh, lw), np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cx = np.clip(gx + dx, 0, cols - 1); cy = np.clip(gy + dy, 0, rows - 1)
                d = (px - (cx + jx[cy, cx]) * cw) ** 2 + (py - (cy + jy[cy, cx]) * ch) ** 2
                m = d < best
                best[m] = d[m]; bx[m] = cx[m]; by[m] = cy[m]
        mapx = cv2.resize(bx, (w, h), interpolation=cv2.INTER_NEAREST)
        mapy = cv2.resize(by, (w, h), interpolation=cv2.INTER_NEAREST)
        lab = mapy * cols + mapx
        edge = (np.diff(lab, axis=0, prepend=lab[:1]) != 0) | (np.diff(lab, axis=1, prepend=lab[:, :1]) != 0)
        shade = np.where(edge, 0.6, 1.0).astype(np.float32)
        return cols, rows, mapx, mapy, cv2.merge([shade] * 3)

    def fx_shatter(self, img, n):
        h, w = img.shape[:2]
        cols, rows, mapx, mapy, shade = self._get(("sh", n, w, h), lambda: self._shards(n, w, h))
        small = self.bn.get(img, cols, rows, ("sh", cols, rows), colour=True, levels=24, smooth=0.4, dither=0.0)
        out = cv2.remap(small, mapx, mapy, cv2.INTER_NEAREST)
        return (out * shade).astype(np.uint8)

    # ------------------------------------------------------------ Static
    def fx_static(self, img, n):
        h, w = img.shape[:2]
        rows = max(3, int(round(n * h / w)))
        g = self.bn.get(img, n, rows, ("st", n, rows), colour=False, levels=32, smooth=0.2, dither=0.0).astype(np.float32)
        mot = np.zeros_like(g) if self.prev_motion is None or self.prev_motion.shape != g.shape else np.abs(g - self.prev_motion)
        mot = np.maximum(mot - 14.0, 0)            # ignore sensor noise: only real movement shows
        self.prev_motion = g
        acc = self.cache.get(("stacc", n, rows))
        acc = mot if acc is None or acc.shape != mot.shape else np.maximum(mot, acc * 0.82)
        self.cache[("stacc", n, rows)] = acc
        m = cv2.resize(np.clip(acc / 40.0, 0, 1), (w // 2, h // 2), interpolation=cv2.INTER_CUBIC).clip(0, 1)
        noise = self.rng.integers(0, 256, (h // 2, w // 2), dtype=np.uint8).astype(np.float32)
        v = noise * (0.30 + 0.70 * m)
        lines = self._get(("stl", h // 2), lambda: np.where(np.arange(h // 2) % 2 == 0, 1.0, 0.82).astype(np.float32)[:, None])
        v = np.clip(v * lines, 0, 255).astype(np.uint8)
        return cv2.resize(cv2.cvtColor(v, cv2.COLOR_GRAY2BGR), (w, h), interpolation=cv2.INTER_NEAREST)

    # ------------------------------------------------------------ Silhouette
    def fx_silhouette(self, img, n):
        h, w = img.shape[:2]
        m = self.matte(img)
        if m is None:
            return self.fx_static(img, n)
        rows = max(3, int(round(n * h / w)))
        small = cv2.resize(m, (n, rows), interpolation=cv2.INTER_AREA)
        prev = self.cache.get(("silm", n))
        if prev is not None and prev.shape == small.shape:
            small = prev * 0.5 + small * 0.5
        self.cache[("silm", n)] = small
        big = cv2.resize(small, (w // 2, h // 2), interpolation=cv2.INTER_CUBIC)
        big = cv2.GaussianBlur(big, (0, 0), 1.5)
        mask = (big > 0.5).astype(np.uint8) * 255
        bg = self._get(("silbg", w, h), lambda: np.dstack([np.linspace(30, 12, h // 2)[:, None].repeat(w // 2, 1)] * 3).astype(np.uint8))
        out = bg.copy()
        out[mask > 0] = (34, 38, 42)
        edge = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
        out[edge > 0] = (90, 255, 60)
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)

    # ------------------------------------------------------------ Blackout
    def fx_blackout(self, img, n=0):
        h, w = img.shape[:2]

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
