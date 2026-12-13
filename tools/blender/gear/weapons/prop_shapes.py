"""Array-only geometry for the gear bake. All coordinates are in model space."""
import math
import numpy as np


def strips(rings, loop=False, ends=True):
    """Join matching cross sections, optionally closing the path itself."""
    v = np.asarray(rings, float)
    m, n = v.shape[:2]
    f = []
    for i in range(m if loop else m-1):
        a, b = i*n, ((i+1)%m)*n
        for j in range(n):
            k = (j+1)%n
            f.append((a+j, a+k, b+k, b+j))
    if ends and not loop:
        f.extend([tuple(reversed(range(n))), tuple(range((m-1)*n, m*n))])
    return v.reshape(-1, 3), f


def catenary(start, end, count, scale):
    """Equal arc-length stations on z = a cosh((x-b)/a)+c, in the local XZ view."""
    x, z = start
    dx, dz = np.subtract(end, start)
    a = abs(dx)*scale
    mid = math.asinh(dz/(2*a*math.sinh(abs(dx)/(2*a))))
    t0, t1 = mid-abs(dx)/(2*a), mid+abs(dx)/(2*a)
    t = np.arcsinh(np.linspace(math.sinh(t0), math.sinh(t1), count+1))
    return np.stack((x+np.sign(dx)*a*(t-t0), np.zeros_like(t), z+a*(np.cosh(t)-math.cosh(t0))), axis=1)


def garland(start, end, count, scale, wire):
    """Odd number of alternating links between two face-on eyes.
    Place the ends of each oval on either side of a shared contact point."""
    eye = .0095
    inset = eye - (.80 if count == 3 else .96)*wire
    p = catenary(start, end, count, scale)
    p[0] += inset*(p[1]-p[0])/np.linalg.norm(p[1]-p[0])
    p[-1] += inset*(p[-2]-p[-1])/np.linalg.norm(p[-2]-p[-1])
    for i, (a, b) in enumerate(zip(p, p[1:])):
        t = (b-a)/np.linalg.norm(b-a)
        side = np.array([0., 1., 0.]) if i%2 == 0 else np.array([-t[2], 0., t[0]])
        normal = np.cross(t, side)
        radius = 2.85*wire
        straight = np.linalg.norm(b-a)/2 + (1.29 if count == 3 else 1.14)*wire - radius
        rings = []
        for j in range(10):
            # Circular ends keep the crossing wires clear even on the short, tight turns.
            sign = 1 if j < 5 else -1
            angle = ((j%5)/4-.5)*math.pi
            radial = sign * (math.cos(angle)*t + math.sin(angle)*side)
            center = (a+b)/2 + sign*straight*t + radius*radial
            rings.append([center + wire*(math.cos(k*math.pi/3)*radial + math.sin(k*math.pi/3)*normal)
                          for k in range(6)])
        yield strips(rings, loop=True)


def lamina(path, variant, layer):
    """Matching strips of one flattened, crowned section, grain follows the path."""
    p = np.asarray(path)
    length = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    u = length/length[-1]
    width = np.interp(u, [0, .13, .5, .88, 1], [.022, .030, .026, .016, .012])
    depth = np.interp(u, [0, .13, .55, .9, 1], [.020, .023, .019, .012, .010])
    if variant == 1:
        width *= .92 + .036*np.sin(u*19)
        depth *= 1.04
    # Profile coordinates are (distance from belly, transverse fraction).
    profiles = (
        ((-.63,-.93), (.42,-1), (.42,1), (-.63,.93)),
        ((-.63,.93), (-.90,.72), (-1,0), (-.90,-.72), (-.63,-.93)),
        ((.42,-1), (.86,-.81), (1,0), (.86,.81), (.42,1)),
    )
    section = profiles[layer]
    rings, luv = [], []
    for i, (x, _, z) in enumerate(p):
        rings.append([(x+dx*depth[i], y*width[i], z) for dx, y in section])
        luv.extend([(y*.24 + .25 + .4*(dx > 0), length[i]) for dx, y in section])
    v, f = strips(rings)
    # Remove buried mating faces on both sides of the seams. The three parts form one shell.
    internal = (1, 3) if layer == 0 else (4,)
    f = [face for i, face in enumerate(f[:-2]) if i % len(section) not in internal] + f[-2:]
    if p[-1, 2] < p[0, 2]:
        f = [face[::-1] for face in f]
    return v, f, np.array(luv)


def plume(radius, height, phase, core=False):
    """Twisting teardrop with a swept tip and rounded root. Shared normalized flame axis."""
    rings = []
    n = 16
    for t in (.012, .045, .105, .19, .30, .42, .54, .65, .75, .84, .91, .962, .992):
        r = radius * 2.05 * math.sqrt(t) * (1-t)**1.23
        u = t * (.72 if core else 1)
        x = radius*u*(.43*math.sin(7*u+phase) + .32*u)
        y = radius*u*.21*math.sin(8*u-phase)
        pts = []
        for j in range(n):
            a = j*math.tau/n
            rr = r*(1+.085*math.sin(3*a-5*t+phase))*(.58 if core else 1)
            pts.append((x+rr*math.cos(a), y+.83*rr*math.sin(a), height*u))
        rings.append(pts)
    return strips(rings)


def panes(r, h, n, zb):
    """Glazed margins around open lancets. Keep a sightline if the runtime forces opaque shading."""
    v, f, uv = [], [], []
    for i in range(n):
        a = math.tau * (np.arange(2)+i+.5)/n
        p, q = .98*r*np.column_stack((np.cos(a), np.sin(a)))
        # Roof grime and lower shards vary by face. Inset edges hide behind the posts.
        for upper in (False, True):
            off = len(v)
            for j, u in enumerate((0, .11, .25, .47, .71, .89, 1)):
                x, y = p + (q-p)*u
                arch = (.31 if upper else .14)*abs(2*u-1)**3
                depth = (.16 if upper else .115) + arch + .022*math.sin(9*i + 3*j + n)
                for t in ((1-depth, 1) if upper else (0, depth)):
                    v.append((x, y, zb+h*t))
                    uv.append((.012+.976*(u if i%2 else 1-u), .012+.976*t))
                if j:
                    k = off + j*2
                    f.append((k-2, k, k+1, k-1))
    return np.array(v), f, np.array(uv)


def soot_rgba(size=128):
    """Top-down sRGB soot and amber reflections for the glTF base color and opacity."""
    y, x = (np.indices((size, size))+.5)/size
    dust = np.zeros_like(y)
    rng = np.random.default_rng(412)
    for freq, gain in ((6, .19), (15, .075), (32, .044), (91, .025)):
        grid = rng.uniform(-1, 1, (freq+1, freq+1))
        i, j = (y*freq).astype(int), (x*freq).astype(int)
        a, b = y*freq-i, x*freq-j
        dust += gain*((1-a)*((1-b)*grid[i, j]+b*grid[i, j+1]) + a*((1-b)*grid[i+1, j]+b*grid[i+1, j+1]))
    edges = abs(2*x-1)**7
    stain = np.clip(np.exp(-y*10) + .45*edges + dust + .18*y**9, 0, 1)
    shine = np.exp(-((x-.18-.08*y)/.022)**2)
    rgb = (1-stain[..., None])*[142, 113, 81] + stain[..., None]*[25, 18, 16] + shine[..., None]*68
    return np.dstack((rgb, 34 + 196*stain + 24*shine)).clip(0, 255).astype('uint8')
