"""imgio -- image helpers for the offline (no Blender) painters and contact sheets: numpy + Pillow.
Arrays are float (H, W, C) with ROW 0 = v 0 (bottom of the picture), like the baked maps; files are written top row
first as usual.   Run with Blender's bundled Python:
   "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" <script>
"""
import os, sys
import numpy as np
from skin_detail import sstep, vnoise, _hash3
sys.path.insert(0, os.path.join(os.environ["LOCALAPPDATA"], "AshenAbyssTools", "pylibs"))
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT = r"C:\Windows\Fonts\msjh.ttc"


def to_img(a):
    """float array (row 0 = bottom) -> PIL image"""
    a = np.clip(np.asarray(a), 0.0, 1.0)
    b = (a[::-1] * 255.0 + 0.5).astype(np.uint8)
    if b.ndim == 2:
        return Image.fromarray(b, "L")
    return Image.fromarray(b, "RGBA" if b.shape[2] == 4 else "RGB")


def save(a, path, quality=92):
    im = to_img(a)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path.lower().endswith((".jpg", ".jpeg")):
        im.convert("RGB").save(path, quality=quality, subsampling=0)
    else:
        im.save(path, optimize=True)
    return path


def load(path, size=None):
    """-> float (H, W, C) row 0 = bottom, values as stored"""
    im = Image.open(path)
    if im.mode not in ("RGB", "RGBA", "L"):
        im = im.convert("RGBA")
    if size is not None and im.size != tuple(size):
        im = im.resize(tuple(size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32) / 255.0
    return a[::-1].copy()


def resize(a, size):
    """float array -> resized (w, h) with Lanczos"""
    c = a.shape[2] if a.ndim == 3 else 1
    chans = []
    for k in range(c):
        ch = a[..., k] if a.ndim == 3 else a
        im = Image.fromarray(ch[::-1].astype(np.float32), "F").resize(tuple(size), Image.LANCZOS)
        chans.append(np.asarray(im)[::-1])
    return np.stack(chans, axis=2) if a.ndim == 3 else chans[0]


def blur(a, r):
    """gaussian-like blur (radius r px) of (H, W[, C]), edges clamped"""
    if r <= 0:
        return a
    out = a.astype(np.float32)
    k = 2 * int(r) + 1
    for _ in range(2):
        for ax in (0, 1):
            pad = [(0, 0)] * out.ndim
            pad[ax] = (int(r) + 1, int(r))
            c = np.cumsum(np.pad(out, pad, mode='edge'), axis=ax, dtype=np.float64)
            hi = np.take(c, np.arange(k, k + out.shape[ax]), axis=ax)
            lo = np.take(c, np.arange(0, out.shape[ax]), axis=ax)
            out = ((hi - lo) / k).astype(np.float32)
    return out


def lin2srgb(x):
    x = np.clip(x, 0.0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-12), 1 / 2.4) - 0.055)


def srgb2lin(x):
    x = np.clip(x, 0.0, None)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def cell_noise(P, scale, seed=0):
    """(distance to the nearest random point, a random value of that cell) for points P (..., 3)"""
    Q = P * scale
    i = np.floor(Q)
    best = np.full(P.shape[:-1], 9.0, dtype=np.float32)
    val = np.zeros(P.shape[:-1], dtype=np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz
                px = cx + _hash3(cx, cy, cz, seed)
                py = cy + _hash3(cx, cy, cz, seed + 1)
                pz = cz + _hash3(cx, cy, cz, seed + 2)
                d = np.sqrt((Q[..., 0] - px) ** 2 + (Q[..., 1] - py) ** 2 + (Q[..., 2] - pz) ** 2).astype(np.float32)
                m = d < best
                best = np.where(m, d, best)
                val = np.where(m, _hash3(cx, cy, cz, seed + 3), val)
    return best, val


def sheet(cells, cols, cell, labels=None, pad=4, bg=(18, 18, 20), font_size=20, title=None):
    """contact sheet from PIL images / paths; labels drawn under each cell (zh-TW capable font) -> PIL image"""
    font = ImageFont.truetype(FONT, font_size)
    lh = font_size + 10 if labels else 0
    th = font_size + 16 if title else 0
    rows = (len(cells) + cols - 1) // cols
    W = cols * (cell[0] + pad) + pad
    Hh = rows * (cell[1] + lh + pad) + pad + th
    can = Image.new("RGB", (W, Hh), bg)
    dr = ImageDraw.Draw(can)
    if title:
        dr.text((pad + 2, 4), title, font=font, fill=(235, 225, 200))
    for i, c in enumerate(cells):
        if c is None:
            continue
        im = Image.open(c) if isinstance(c, str) else c
        im = im.convert("RGB")
        if im.size != tuple(cell):
            im = im.resize(tuple(cell), Image.LANCZOS)
        r, q = divmod(i, cols)
        x = pad + q * (cell[0] + pad)
        y = th + pad + r * (cell[1] + lh + pad)
        can.paste(im, (x, y))
        if labels and i < len(labels) and labels[i]:
            dr.text((x + 3, y + cell[1] + 2), str(labels[i]), font=font, fill=(225, 220, 205))
    return can
