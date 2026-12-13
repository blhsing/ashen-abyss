"""Rest-space fittings for Soulbinder's six revenants. All dimensions in metres."""
import math
import numpy as np

import asm_parts as AP
import asm_weapons as AW
import kit_bones as KB
import kit_ice as KI
import monlib as M
from monlib import V, ellipsoid, tube, torus


def anatomy(A):
    # Bridge the gaps between the kit's discrete vertebrae. Let the core bend with the spine.
    pts = M.polyline(KB.SPINE_CTRL, 19)
    core = tube(pts, np.linspace(.019, .012, len(pts)), n=6)
    M.weights_by(core, core.v[:, 2], [(z, {b: 1.}) for z, b in (
        (1.025, 'pelvis'), (1.09, 'spine_01'), (1.17, 'spine_02'), (1.27, 'spine_03'),
        (1.44, 'spine_03'), (1.515, 'neck_01'), (1.59, 'Head'))])
    A.add(core, look='horn', smooth=60)
    # Costal cartilage returning to the breastbone, free lower ribs, small hooked xiphoid.
    for k in range(6):
        p = KB.rib_path(k, 1)[-1]
        end = V(.007, -min(.115, .064 + (1.43 - p[2]) * .33), max(1.232, p[2] + .012))
        A.add(tube([p, (p + end) * .5 + V(0, -.004, -.002), end],
                   [.008, .007, .005], n=4), 'spine_03', 'horn', mirror=True, smooth=60)
    A.add(tube([(0, -.111, 1.265), (0, -.117, 1.216), (.005, -.109, 1.189)],
               [.017, .010, .002], r2=.006, up=(1, 0, 0), n=5), 'spine_03', 'bone')
    A.add(tube([(.088, .022, .96), (.081, -.008, .921), (.041, -.042, .917), (.007, -.048, .905)],
               [.022, .016, .01, .013], n=6), 'pelvis', 'bone', mirror=True, smooth=52)
    if 'golem' not in A.id:
        # Acromion wraps the humeral head. Tie the shoulder blade to its moving socket.
        c = A.R.H('upperarm_l')
        A.add(tube([(.117, .085, 1.397), (.155, .067, 1.45), c+V(-.015, 0, .022),
                    c+V(.014, -.009, .024)], [.009, .014, .017, .012], n=7),
              'clavicle_l', 'bone', mirror=True, smooth=52)
        A.add(ellipsoid(.031, .029, .029, n=9, m=5).move(c), 'upperarm_l', 'bone', mirror=True, smooth=63)
        # Split distal humerus, hooked olecranon and tibial tubercle below the knee.
        e = A.R.H('lowerarm_l')
        for sign in (-1, 1):
            A.add(ellipsoid(.022, .014, .021, n=7, m=5).move(e+V(-.009, sign*.017, 0)),
                  'upperarm_l', 'bone', mirror=True, smooth=54)
        A.add(tube([e+V(-.026, .023, .018), e+V(.006, .02, .007), e+V(.052, .014, 0)],
                   [.009, .018, .01], n=6), 'lowerarm_l', 'bone', mirror=True, smooth=56)
        A.add(tube([(.089, -.019, .521), (.089, -.026, .473), (.089, -.006, .376)],
                   [.019, .011, .006], n=5), 'calf_l', 'bone', mirror=True, smooth=50)
        # The heel tuberosity needs a continuous bony bridge to the talus and cuboid.
        A.add(tube([(.089, .078, .031), (.089, .042, .051), (.092, .013, .057), (.095, -.019, .049)],
                   [.019, .021, .022, .017], n=7, r2=.02, up=(0, 0, 1)), 'foot_l', 'bone', mirror=True, smooth=52)
    # A dark orbital floor behind the inset lights keeps the eye socket legible in amber light.
    for p in A.C.parts:
        if p.look == 'eye' and p.bone == 'Head':
            for sign in (-1, 1):
                ix = p.v[:, 0] * sign > 0
                c = p.v[ix].mean(0)
                p.v[ix] = c + (p.v[ix] - c) * (.63, .82, .67)
    A.add(ellipsoid(.018, .009, .016, n=9, m=5).move(.031, -.071, 1.701),
          'Head', 'socket', mirror=True, smooth=80)


def tatters(A, arcs, cloth='rag'):
    # Same hip circumference for cloth and belting. Back panels hang clear of the sacrum.
    AP.rags(A, look=cloth, arcs=arcs, seed=A.seed, z=1.009, rx=.148, ry=.111, cy=.017, holes=.16)
    A.add(M.band((0, .017, .994), .149, .112, .054, .011, tilt_y=4, n=18),
          'pelvis', 'hide' if 'mage' not in A.id else cloth, smooth=38)
    A.add(torus(.028, .006, n=10, m=4, ry=.022).rot('x', 90).move(-.033, -.097, .997),
          'pelvis', 'brass')


def raider(A):
    tatters(A, [(-163, -99, .246), (-104, -63, .33), (37, 122, .21)], 'hide')
    pad(A, .8)
    # Diagonal sling pulled snug around the ribs. The reverse run goes under the scapula.
    sling = [(-.139, .016, 1.475), (-.112, -.07, 1.439), (-.058, -.113, 1.36),
             (.033, -.126, 1.272), (.125, -.066, 1.203), (.147, .014, 1.2),
             (.092, .086, 1.262), (-.054, .121, 1.365), (-.13, .09, 1.441)]
    A.add(tube(sling, .026, r2=.006, n=6, up=(1, 0, 0), closed=True, power=4),
          'spine_03', 'hide', smooth=38)
    for k in range(2):
        t = np.linspace(0, math.tau, 27, endpoint=False)
        rope = np.stack([.154*np.cos(t), .017+.116*np.sin(t),
                         .998 + .013*k + .023*np.cos(t + k*1.7)], axis=1)
        A.add(tube(rope, .008, n=5, closed=True), 'pelvis', 'rope', smooth=58)
    for i in (-1, 1):
        A.add(tube([(.071, -.085, 1.023), (.085, -.096, .985), (.073 + .017*i, -.117, .911),
                    (.078 + .029*i, -.126, .812 + i*.034)], [.011, .013, .007, .01], n=5), 'pelvis', 'rope')


def pad(A, scale):
    c = A.R.H('upperarm_r')
    A.add(ellipsoid(.069, .061, .047, n=10, m=6).scale(scale).move(c+V(.008, 0, .009)),
          'clavicle_r', 'strap', smooth=44)
    for j in (-1, 1):
        A.add(tube([c+V(.043, -.035, .016), c+V(.012, -.056, .039), c+V(-.032, -.026, .029)],
                   .006, n=5).move(0, .04*(1+j), 0), 'clavicle_r', 'brass', smooth=42)


def guard(A):
    pad(A, 1.)
    tatters(A, [(-144, -63, .43), (-65, -17, .24), (39, 147, .39)], 'madder')
    # Layered cross-body straps carrying the shoulder plate.
    for i in (-1, 1):
        A.add(tube([(-.185, -.002, 1.477), (-.104, -.094, 1.416), (-.039, -.12, 1.352),
                    (.069, -.113, 1.277), (.134, -.057, 1.229)], .017, r2=.005,
                   up=(1, 0, 1), n=6, power=3).move(0, 0, .014*i),
              'spine_03', 'strap', smooth=36)
    # Fitted to AW.shield's coffin outline. In hand coordinates the visible side is -Z.
    out = np.array([(-.162, -.495), (.162, -.495), (.270, .2178),
                    (.1782, .495), (-.1782, .495), (-.270, .2178)])
    ps = [(tube(np.c_[out, np.full(6, -.013)], .014, n=6, closed=True, power=3.4), 'iron', 28)]
    for x in (-.135, -.052, .052, .135):
        ps.append((tube([(x, -.488, -.018), (x, .488, -.018)], .0026, n=4), 'socket', 20))
    for y, xs in ((.218, (-.194, -.106, .106, .194)), (-.297, (-.13, .13)), (.433, (0,)), (-.432, (0,))):
        for x in xs:
            ps.append((ellipsoid(.013, .013, .009, n=6, m=4).move(x, y, -.027), 'brass', 36))
    # A split, downward pointed reliquary over the cross strap.
    ps.append((torus(.079, .011, n=16, m=5, ry=.108).move(0, .039, -.031), 'brass', 42))
    ps.append((M.prism([(0, -.052), (.045, .048), (0, .116), (-.045, .048)], -.051, -.025)
               .bevel(.006), 'iron', 25))
    ps.append((M.prism([(0, -.012), (.022, .05), (0, .084), (-.022, .05)], -.059, -.049), 'brass', 25))
    AW.emit(A, [(p.move(-.093, .015, -.05), lk, sm) for p, lk, sm in ps], 'lid', hand='l')


def reaper(A):
    tatters(A, [(-156, -98, .42), (-102, -55, .59), (-62, -26, .29), (32, 135, .49)])
    ps = AW.shaft(.396, .829, r=.019, n=9, wraps=2)
    for y, size, length in [(-.39, .031, .047), (.57, .024, .031), (.737, .034, .128), (.819, .045, .029)]:
        ps.append((tube([(0, y-length/2, 0), (0, y+length/2, 0)], size, n=9), 'iron', 35))
    # Forged crescent. Cross-sections follow the curve normal, with a heavy back and fine inner bevel.
    rings, ridge = [], []
    for t in (0, .07, .13, .24, .37, .49, .51, .526, .62, .74, .86, .94, 1.):
        c = V(-.062 + .704*t, .792 + .26*t - .47*t*t - .15*t**4, 0)
        n = M.unit((-.26 + .94*t + .6*t**3, .704, 0))
        w = .058 * (1-t**1.72) + .0014
        h = V(0, 0, .013*(1-.76*t))
        edge = .46 if t == .51 else 1.
        rings.append([c-n*w*edge, c+n*.21*w+h, c+n*w+h*.41, c+n*w-h*.41, c+n*.21*w-h])
        ridge.append(c+n*w)
    ps += [(M.loft(rings), 'blade', 29), (tube(ridge[:-3], np.linspace(.011, .003, len(ridge)-3), n=5), 'iron', 42)]
    for x in (.0, .085):
        ps.append((ellipsoid(.016, .016, .023 if x else .038, n=7, m=4).move(x, .794+.28*x, 0), 'brass', 36))
    AW.emit(A, ps, 'gleaner')


def shadow(A):
    tatters(A, [(-172, -106, .63), (-114, -39, .74), (-44, 29, .51), (23, 158, .68)])
    # Split streamers are bound to the cowl opening, then trail on the chest.
    for s in (-1, 1):
        top = np.array([(s*(.079+t*.031), -.095+.043*t, 1.614) for t in np.linspace(0, 1, 5)])
        strip = M.hang(top, .38+.048*s, rows=8, rag=.3, wave=.009, tatter=.32, seed=26+s)
        t = np.clip((1.614-strip.v[:, 2])/.32, 0., 1.)
        strip.v[:, 0] += s*(.11*t-.041*t*t)
        strip.v[:, 1] -= .088*np.sin(t*1.85)
        A.add(strip, 'Head', 'hood', sway=('spine_03', t))
    # Narrow binding follows the actual torn hood opening.
    rim = A.refs['hood'].v[:24]
    A.add(tube(rim, .005, n=4, closed=True), 'Head', 'madder', smooth=42)
    for k in (-1, 1):
        A.add(tube([(k*.105, -.086, 1.472), (k*.062, -.151, 1.396), (0, -.177, 1.368)],
                   .0045, n=5), 'spine_03', 'brass')
    A.add(torus(.028, .006, n=11, m=4).rot('x', 90).move(0, -.177, 1.354), 'spine_03', 'brass')
    ps = [(ellipsoid(.066, .066, .06, n=14, m=8), 'eclipse', 85),
          (torus(.071, .0075, n=22, m=5), 'glow', 65),
          (torus(.094, .009, n=20, m=5).rot('y', 56), 'brass', 45)]
    for i in (-1, 1):
        ps.append((tube([(0, i*.09, 0), (i*.026, i*.058, .045), (.018*i, i*.025, .062)],
                        [.016, .009, .0018], n=6), 'brass', 42))
    focus(A, ps)


def focus(A, ps):
    # Spells open the fingers. Mount the cage to the back of the hand via a metacarpal band.
    wrist = A.R.H('hand_r') + V(-.053, 0, 0)
    A.add(torus(.028, .007, n=12, m=5, ry=.048).rot('y', 90).move(wrist), 'hand_r', 'brass')
    A.add(tube([wrist + V(0, 0, .02), wrist + V(0, 0, .066)],
               [.034, .044], n=9), 'hand_r', 'brass', smooth=37)
    for p, look, sm in ps:
        A.add(p.move(wrist + V(0, 0, .118)), 'hand_r', look, smooth=sm)


def frost(A):
    tatters(A, [(-153, -106, .49), (-108, -67, .56), (36, 126, .69)])
    for side, s in (('l', 1), ('r', -1)):
        A.add(ellipsoid(.064, .046, .036, n=9, m=5).move(s*.155, .005, 1.456),
              'clavicle_'+side, 'ice2', smooth=28)
    # Icicles on the windward shin and forearm follow the underlying bones.
    for bn, end, count in [('calf_l', 'foot_l', 6), ('lowerarm_l', 'hand_l', 4)]:
        for j in range(count):
            t = .19 + .124*j
            c = M.lerp(A.R.H(bn), A.R.H(end), t) + V(.012, -.013, 0)
            A.add(KI.crystal(c, (.48+.33*math.cos(j), -.31, -.93), .052+.017*math.sin(j*2),
                             .013, spin=.83*j), bn, 'ice2')
    # Ice follows the temporal ridges. Unequal windward and leeward fans.
    for i, (x, h) in enumerate([(-.062, .16), (-.036, .106), (0, .072), (.039, .094), (.059, .131)]):
        A.add(KI.crystal(V(x, -.041, 1.753), (x*9, .31, 1), h, .021, spin=.71*i), 'Head', 'ice2')
    ps = [(KI.crystal(V(0, 0, -.063), (0, 0, 1), .202, .045, n=6), 'glow', 18)]
    for k in range(5):
        t = k*math.tau/5
        d = V(math.cos(t), math.sin(t), 0)
        ps.append((KI.crystal(d*.029 - V(0, 0, .069), d*.38 + V(0, 0, 1),
                              .121 + .028*math.sin(4*t), .026, spin=t), 'ice', 20))
    focus(A, ps)


def augur(A):
    tatters(A, [(-128, -71, .62), (-73, -32, .38), (26, 134, .54)], 'linen')
    for k, a in enumerate(np.linspace(-math.pi, math.pi, 15, endpoint=False)):
        dz = .031*math.sin(5*a) - .104*max(0, -math.sin(a))**4
        p = M.loft_z([(1.296+dz, 0, -.155, .006, .004), (1.367, 0, -.139, .043, .013),
                      (1.461, 0, -.105, .046, .02), (1.526, .009, -.075, .024, .011)], n=7)
        p.v[:, 0] *= 1. + .16*math.cos(a)**2
        p.v[:, 1] -= .017 + .01*np.sin(np.pi*(p.v[:, 2]-1.367)/.16)
        p.rot('z', math.degrees(a)+90).scale((1.65, 1.14, 1))
        A.add(p, 'spine_03', 'bone' if k % 4 else 'horn', smooth=48)
    A.add(M.band((0, 0, 1.514), .17, .117, .026, .009), 'spine_03', 'brass', smooth=30)
    ps = [(KB.seg((0, -.254, 0), (0, .31, 0), .015, .019, n=7), 'horn', 48),
          (tube([(0, .278, 0), (0, .337, 0), (0, .43, 0), (0, .63, 0)],
                [.023, .052, .038, .001], r2=[.02, .022, .016, .001], up=(1, 0, 0), n=6), 'tooth', 34)]
    for i in (-1, 1):
        ps.append((M.horn([(0, .41, 0), (i*.048, .327, 0), (i*.066, .23, 0)], .023, n=6), 'bone', 44))
        ps.append((tube([(0, .302, i*.018), (0, .37, i*.022), (0, .52, i*.01)], [.006, .009, .002], n=5), 'glow', 46))
    AW.emit(A, ps, 'marrow')


def extra(A):
    anatomy(A)
    {'raider': raider, 'guard': guard, 'reaper': reaper, 'mage_shadow': shadow,
     'mage_frost': frost, 'mage_bone': augur}[A.id[7:]](A)
