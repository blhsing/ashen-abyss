"""Tomb lettering. Linear data generated in memory, no external images."""
import numpy as np

# Scribe's cells, foot upwards. Hooked stems, split bowls and hanging lozenges.
SIGNS = (
    (((-3, 8), (0, 6), (3, 9)), ((0, 6), (1, 2), (-2, 0), (-3, 3))),
    (((-3, 7), (0, 9), (3, 6), (-1, 3), (0, 0)), ((-3, 4), (2, 1))),
    (((-3, 9), (-2, 5), (2, 2), (0, 0), (-2, 2)), ((-2, 5), (3, 7), (2, 9))),
    (((-3, 2), (-1, 8), (3, 6), (0, 4), (3, 1)), ((-1, 2), (0, 0))),
    (((0, 9), (3, 5), (0, 2), (-3, 5), (0, 9)), ((0, 2), (-1, 0))),
    (((-3, 6), (-1, 9), (0, 5), (3, 3), (1, 0)), ((-3, 2), (0, 5), (3, 7))),
    (((-3, 8), (1, 6), (-1, 3), (2, 0)), ((1, 6), (3, 9)), ((-1, 3), (-3, 4))),
    (((-2, 9), (2, 7), (-2, 4), (2, 1), (3, 3)), ((-2, 4), (-3, 1))),
)
VERSES = ((2, 5, 1, 4, 0, 6, 3, 1, 7, 4), (4, 3, 6, 7, 2, 1, 4, 5, 0, 2))


def fields(side, seed, width=160, height=2560):
    """R incision, G scorch, B heat. Use distance union to avoid hotspots at joints."""
    rng = np.random.default_rng(seed + 101 * side)
    stroke = np.zeros((height, width))
    power = np.zeros_like(stroke)
    x = (np.arange(width) + .5) / width
    sizes = np.array([1.12, .84, 1, .79, 1.23, .95, .9, 1.08, .85, 1.13])
    bounds = .038 + .924 * np.r_[0, sizes.cumsum()] / sizes.sum()
    for i, sign in enumerate(VERSES[side]):
        a, b = bounds[i:i+2]
        rows = slice(int(a * height), int(b * height))
        y = ((np.arange(rows.start, rows.stop)[:, None] + .5) / height - a) / (b-a)
        u = (x - .50 + rng.uniform(-.033, .033)) * 10 + .065 * np.sin(27*y + 8*x)
        v = (y - .5) * 12.5 + 4.5 + .048 * np.sin(42*x - 19*y)
        d = np.full_like(u, 100.)
        for path in SIGNS[sign]:
            for (ax, ay), (bx, by) in zip(path, path[1:]):
                dx, dy = bx - ax, by - ay
                t = np.clip(((u-ax)*dx + (v-ay)*dy) / (dx*dx + dy*dy), 0, 1)
                r = rng.uniform(.85, 1.10) * (.74 + .31*np.sin(np.pi*t))
                d = np.minimum(d, np.hypot(u-ax-t*dx, v-ay-t*dy) / r)
        d *= 1 + .055*np.sin(49*x+33*y) + .04*np.cos(85*y-72*x)
        stroke[rows] = np.clip(1-d/1.12, 0, 1)
        heat = .83 + .11*np.cos(8*y+sign) + .055*np.sin(24*x+19*y)
        power[rows] = (np.exp(-2.25*d*d) + .125*np.exp(-.62*d*d)) * heat * rng.uniform(.82, 1.08)
    char = np.sqrt(np.clip(power * 3.5, 0, 1))
    return np.stack((stroke, char, np.minimum(power, 1), np.ones_like(power)), axis=-1).astype('f')


def wing(width, thickness, height, side):
    """Solid stone return, recessed between two raised arrises and sloping towards the flank."""
    span = np.array([width, thickness * .74, 0.])
    inward = np.array([-span[1], span[0], 0.]) / np.linalg.norm(span)
    rim = [span*t + inward*d for t, d in
           ((0, 0), (.056, 0), (.105, .007), (.895, .007), (.944, 0), (1, 0))]
    rim.extend([(width, thickness*.88, 0), (width-.01, thickness, 0),
                (-.016, thickness-.003, 0), (-.016, .004, 0)])
    n = len(rim)
    verts = np.vstack([rim, np.array(rim) + (0, 0, height)])
    faces = [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
    faces.extend([tuple(reversed(range(n))), tuple(range(n, 2*n))])
    if side == 0:
        verts[:, 0] *= -1
        faces = [f[::-1] for f in faces]
    return verts, faces


def carve(N, p, result, distance):
    """Project in the posed panel frame. One field drives relief, albedo, ORM and RGB emission."""
    import bpy
    v = p['panel'].v
    origin = v[2]
    across, up = v[3]-origin, v[len(v)//2+2]-origin
    normal = np.cross(across, up)
    delta = N.new('ShaderNodeVectorMath', operation='SUBTRACT')
    N.set(delta.inputs[0], N.coord())
    N.set(delta.inputs[1], origin)

    def dot(axis):
        d = N.new('ShaderNodeVectorMath', operation='DOT_PRODUCT')
        N.set(d.inputs[0], delta.outputs[0])
        N.set(d.inputs[1], axis)
        return d.outputs['Value']

    uv = N.new('ShaderNodeCombineXYZ')
    for i, vec in enumerate((across, up)):
        N.set(uv.inputs[i], dot(vec / np.dot(vec, vec)))
    depth = dot(normal / np.linalg.norm(normal))
    face = N.mapr(N.math('ABSOLUTE', depth), .001, .005, 1, 0)
    data = fields(p['side'], p['seed'])
    H, W = data.shape[:2]
    im = bpy.data.images.new('effigy_cut_%d' % p['side'], W, H, alpha=False, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    tex = N.new('ShaderNodeTexImage', image=im, extension='CLIP')
    N.set(tex.inputs[0], uv.outputs[0])
    cut, scorch, heat = [N.math('MULTIPLY', c, face) for c in N.sep(tex.outputs[0])]
    result['height'] = N.math('SUBTRACT', result['height'], N.math('MULTIPLY', cut, .010 / distance))
    result['color'] = N.mix(scorch, result['color'], N.mix(cut, (.068, .023, .009), (.012, .005, .003)))
    result['rough'] = N.mixf(scorch, result['rough'], .63)
    result['emit'] = (p['emit'], p['strength'])
    result['emask'] = heat
    # Full linear RGB with falloff. Do not attenuate by the AO exclusion mask a second time.
    wall = N.mix(N.mapr(heat, 0, .37), (0, 0, 0), (.95, .087, .006))
    result['emission_rgb'] = N.mix(N.mapr(heat, .29, .93), wall, p['emit'])
