"""Shared skin finish in rest-space metres. NumPy only, also imported inside Blender."""
import numpy as np
from facepaint_colours import R0


def sstep(x, a, b):
    t = np.clip((np.asarray(x, dtype=np.float32) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _hash3(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(np.float32) / 65535.0


def vnoise(P, scale, seed=0, octaves=1, gain=0.5):
    """value noise 0..1 of points P (..., 3) (object space metres * scale)"""
    out = np.zeros(P.shape[:-1], dtype=np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        Q = P * (scale * (2 ** o))
        i = np.floor(Q)
        f = (Q - i).astype(np.float32)
        f = f * f * (3 - 2 * f)
        ix, iy, iz = i[..., 0], i[..., 1], i[..., 2]
        acc = 0.0
        for dx in (0, 1):
            wx = f[..., 0] if dx else 1 - f[..., 0]
            for dy in (0, 1):
                wy = f[..., 1] if dy else 1 - f[..., 1]
                for dz in (0, 1):
                    wz = f[..., 2] if dz else 1 - f[..., 2]
                    acc = acc + _hash3(ix + dx, iy + dy, iz + dz, seed + o * 17) * wx * wy * wz
        out += acc * amp
        tot += amp
        amp *= gain
    return out / tot


def microstructure(pos):
    """Same fields across UV cuts. Keep sub-texel pores in the baked relief,
    use pore clusters (~1.2 mm) for a small colour and roughness variation."""
    flush = vnoise(pos, 49.0, 11, 2) - 0.5
    grain = vnoise(pos, 830.0, 13) - 0.5
    tint = 1 + flush[:, None] * np.array((0.029, -0.011, -0.020), np.float32)
    return tint * (1 + 0.031 * grain[:, None]), 0.046 * flush + 0.082 * grain


def soften_normal(normal, strength):
    """Reduce normal-map slope, including grazing or reversed bake outliers."""
    n = normal * 2 - 1
    n[:, :2] *= np.asarray(strength, np.float32)[..., None]
    n[:, 2] = np.maximum(n[:, 2], 0.72)
    return 0.5 + 0.5 * n / np.linalg.norm(n, axis=1, keepdims=True)


def hand_flush(pos, joints):
    """Soft vascular colour around the finger joints in the stock T-pose."""
    weight = np.zeros(len(pos), np.float32)
    if not len(joints):
        return weight
    hands = np.abs(pos[:, 0]) > np.min(np.abs(joints[:, 0])) - 0.045
    points = pos[hands]
    d2 = np.full(len(points), np.inf, np.float32)
    for joint in joints:
        np.minimum(d2, np.sum((points - joint) ** 2, axis=1), out=d2)
    weight[hands] = np.exp(-0.5 * d2 / 0.013 ** 2)
    return weight


def finish_body(bake, pos, median, chin_z, joints):
    """Compress deep baked shadows before recolouring. Keep authored variation
    on the limbs and torso. Protect the entire neck, collar and shoulder cap,
    including the stock head that remains beneath the head-layer feather."""
    ref = np.array(R0, np.float32)
    colour = bake["color"]
    orm = bake["orm"]
    normal = bake["normal"]
    # Process the margins too. Limit peak memory on 2K production atlases.
    for row in range(0, len(pos), 96):
        rows = slice(row, row + 96)
        p = pos[rows].reshape(-1, 3)
        rgb = colour[rows].reshape(-1, 3)
        material = orm[rows].reshape(-1, 3)
        n = normal[rows].reshape(-1, 3)
        collar = sstep(p[:, 2], chin_z - 0.27, chin_z - 0.13) * sstep(np.abs(p[:, 0]), 0.37, 0.22)
        grain, rough = microstructure(p)
        # A single luminance curve preserves form without turning achromatic
        # dirt blue when the reference tone is divided out. Limit chroma separately.
        ratio = rgb / median
        light = ratio @ np.array((0.30, 0.59, 0.11), np.float32)
        width = 0.36 - 0.24 * collar
        value = width * np.tanh((light - 1) * (0.80 - 0.31 * collar) / width)
        hue = (0.088 - 0.060 * collar)[:, None] * np.tanh((ratio - light[:, None]) / 0.12)
        rgb[:] = ref * (1 + value[:, None] + hue) * grain
        rgb *= 1 + np.minimum(value, 0)[:, None] * np.array((-0.12, 0.03, 0.10), np.float32)
        rgb *= 1 + hand_flush(p, joints)[:, None] * np.array((0.045, -0.042, -0.046), np.float32)
        np.clip(rgb, 0, 1, out=rgb)
        material[:, 0] = 1 - (0.36 - 0.26 * collar) * (1 - np.clip(material[:, 0], 0, 1))
        material[:, 1] = np.clip(0.65 + 0.42 * (material[:, 1] - 0.56) + rough, 0.55, 0.83)
        material[:, 2] = 0
        n[:] = soften_normal(n, 0.72 - 0.35 * collar)
    return colour
