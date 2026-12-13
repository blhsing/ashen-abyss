"""Soulbinder constructs in UAL rest space. Only the three golem specs enter this module."""
import math
import numpy as np

import monlib as M
import kit_bones as KB
import looks as L
import montex as MT
from monlib import V, ellipsoid, tube, horn, loft_z
from sb_retinue import anatomy


def coagulum(N, p):
    """Dry scab plates with wet channels. Colour, relief and ORM use the same tear boundaries."""
    warp = N.warp(.043, 8)
    island = N.noise(6.3, 4, .68, vec=warp)
    fold = N.noise(23, 4, .64, vec=warp)
    grain = N.noise(86, 3, .71)
    if MT.available('mud_crk'):
        crust = N.scan('mud_crk', size=.38, relief=.38)
        split = N.mapr(crust['hn'], -.36, -1.49)
    else:
        M.log('Soulbinder: mud_crk absent, using warped procedural crust')
        split = N.mapr(N.voro(38, 'DISTANCE_TO_EDGE', vec=warp), .06, 0.)
        crust = dict(det=(1., 1., 1.), h=grain)
    pool = N.math('MAXIMUM', N.cavity(.075, .52), N.math('MULTIPLY', split, .86))
    # Fresh strands stay moist, isolated tears collect fluid below the surrounding crust.
    if p.get('fresh'):
        wet = N.mapr(fold, .31, .57, .44, 1.)
    else:
        wet = N.math('MULTIPLY', pool, N.mapr(fold, .33, .56))
    col = N.ramp(island, [(.23, (.011, .004, .003)), (.429, (.038, .009, .006)),
                          (.528, (.078, .005, .009)), (.66, (.182, .013, .014)),
                          (.82, (.043, .008, .006))])
    col = N.detail(col, crust['det'], .62)
    fresh = N.mix(N.mapr(fold, .28, .69), (.091, .002, .006), (.34, .018, .014))
    if p.get('tendon'):
        fresh = N.mix(N.mapr(island, .29, .68), (.131, .028, .018), (.46, .216, .129))
    col = N.mix(wet, col, fresh)
    rough = N.mixf(wet, N.mapr(grain, .27, .67, .66, .94), N.mapr(grain, .33, .7, .14, .3))
    flakes = N.math('MULTIPLY', crust['h'], N.math('SUBTRACT', 1., wet))
    return L._out(N, p, col, rough, 0., [(flakes, 1.), (split, -.74), (grain, .41),
                                           (fold, 3.3), (island, 4.1)], .55)


def cinder(N, p):
    if all(MT.available(key) for key in ('rock_crk', 'burnt', 'basalt')):
        return L.k_rock(N, p)
    M.log('Soulbinder: incomplete basalt scan set, using procedural charcoal')
    grit = N.noise(37, 4, .68)
    crack = N.mapr(N.voro(14, 'DISTANCE_TO_EDGE', vec=N.warp(.054, 7)), .065, 0.)
    col = N.mix(N.mapr(grit, .36, .71), p['color'], p['ash'])
    col = N.mix(N.math('MULTIPLY', crack, N.mapr(grit, .45, .73)), col, p['heat'])
    return L._out(N, p, col, N.mapr(grit, .31, .66, .52, .93), .05,
                  [(grit, 2.5), (crack, -2.1)], .68)


L.KINDS['sb_coagulum'] = coagulum
L.KINDS['sb_cinder'] = cinder


def arms(A, side):
    return [A.R.H(b + side) for b in ('upperarm_', 'lowerarm_', 'hand_')]


def leg(A, side):
    return [A.R.H(b + side) for b in ('thigh_', 'calf_', 'foot_')]


def trunk(A, p, look, smooth=59):
    M.weights_by(p, p.v[:, 2], [(z, {b: 1.}) for z, b in [
        (.996, 'pelvis'), (1.098, 'spine_01'), (1.18, 'spine_02'), (1.32, 'spine_03')]])
    A.add(p, look=look, smooth=smooth)


def scar(p, amp, phase):
    """Break regular profiles with broad compression and finer, oblique ridges in object space."""
    x, y, z = p.v.T
    q = np.stack([np.sin(29*y+21*z+phase), np.sin(41*z-16*x-phase), np.cos(37*x+27*y)], axis=1)
    p.v += amp*(q + .46*np.sin(p.v[:, [1, 2, 0]]*91 + 2.6*q + phase))
    return p


def bead(A, bn, root, down, radius, look):
    """A tapering run with a heavy cooled end."""
    d = V(down)
    bend = V(.24, -.55, .14)*radius
    A.add(tube([root, root+.24*d+bend, root+.72*d, root+.9*d, root+d],
               radius*V(1.4, .73, .24, .52, .15), n=5), bn, look, smooth=58)


def feet(A, side, s, kind):
    # Heel and ball follow separate joints. Preserve a flat sole for the shared walk.
    x = A.R.H('foot_'+side)[0]
    p = loft_z([(0, x, .016, .069, .093, 2.6), (.022, x, 0, .081, .115, 2.8),
                (.057, x, -.011, .078, .117), (.112, x+.008*s, .03, .058, .077),
                (.162, x, .032, .052, .051)], n=10)
    scar(p, .006, s)
    p.v[:10, 2] = 0.
    p.v[:, 2] = np.maximum(p.v[:, 2], 0.)
    A.add(p, 'foot_'+side, kind, smooth=36)
    for i in (-1, 0, 1):
        d = i*.047
        length = .235 - abs(i+s*.49)*.032
        toe = tube([(x+.73*d, -.048, .069), (x+d, -.107, .048), (x+1.14*d, -length+.049, .032),
                    (x+1.37*d, -length, .016)], [.034, .032, .027, .009], n=6, up=(0, 0, 1),
                   power=3.4 if kind == 'cinder' else 2.)
        A.add(toe, 'ball_'+side, dict(cinder='rust', bone='horn', clot='claw')[kind], smooth=37)


def long_bones(A, bn, a, b, radius, count, seed):
    """Offset head and neck, bowed diaphysis, flared distal end and paired condyles."""
    axis = M.unit(b-a)
    u = M.unit(np.cross(axis, (0, 1, 0)))
    v = np.cross(axis, u)
    rng = np.random.default_rng(seed)
    phase = rng.uniform(-.6, .6)
    bundle = []
    for i in range(count):
        t = phase + math.tau*i/count
        d = u*math.cos(t) + v*math.sin(t)
        tangent = np.cross(axis, d)
        root = a + (b-a)*rng.uniform(-.035, .098) + d*radius*.52
        end = b - (b-a)*rng.uniform(.004, .123) + d*radius*.77 + tangent*rng.uniform(-.021, .021)
        if i%2:
            end, root = root, end
        rad = rng.uniform(.0175, .0245) * (1.19 if 'lowerarm' in bn else 1.)
        pts = [M.lerp(root, end, f)+d*rad*off + tangent*rad*side for f, off, side in [
            (0, -.38, -.43), (.084, .66, -.09), (.21, .88, .15),
            (.55, .75, .37), (.81, .26, .16), (.932, .08, .05), (1, 0, 0)]]
        mat = ('bone', 'horn', 'tooth', 'bone')[(seed+i)%4]
        shaft = tube(pts, rad*V(.84, 1.43, 1., .74, .95, 1.64, 1.21),
                     r2=rad*V(.93, 1.18, .96, .88, .96, 1.23, .68), up=tangent, n=6 if i == 0 else 5)
        bundle.append((V(pts), rad))
        A.add(shaft, bn, mat, smooth=65)
        # The largest exposed shafts carry distinct epiphyses with an intercondylar notch.
        if i == 0 or (count >= 4 and i == 2):
            A.add(ellipsoid(1.35*rad, n=7, m=5).move(pts[0]), bn, mat, smooth=73)
            for sign in (-1, 1):
                p = ellipsoid(rad*.81, rad, rad*.97, n=6, m=4).tf(M.rot_to((1, 0, 0), tangent))
                A.add(p.move(end + tangent*sign*rad*.79), bn, mat, smooth=69)

    # Wrap around the actual bowed shafts. At each station solve the two neighbouring
    # supporting planes of the bundle so the rope bridges the hollows between shafts.
    mid = rng.uniform(.38, .64)
    path = []
    length = np.linalg.norm(b-a)
    for theta in np.linspace(0, 3.96*math.pi, 21):
        phi = theta+phase
        f = mid+.014*(theta-6.2)
        support = []
        for angle in (phi-.31, phi+.31):
            normal = u*math.cos(angle)+v*math.sin(angle)
            heights = []
            for pts, rad in bundle:
                along = (pts-a) @ axis / length
                offsets = (pts-a) @ normal
                if along[-1] < along[0]:
                    along, offsets = along[::-1], offsets[::-1]
                heights.append(np.interp(f, along, offsets)+.91*rad)
            support.append(max(heights))
        r = sum(support)/2/math.cos(.31)
        h = (support[1]-support[0])/2/math.sin(.31)
        path.append(M.lerp(a, b, f) + u*(r*math.cos(phi)-h*math.sin(phi))
                    + v*(r*math.sin(phi)+h*math.cos(phi)))
    A.add(tube(path, .01, r2=.007, n=3, up=axis), bn, 'rope', smooth=48)
    A.add(tube([path[11], path[1], path[2]+axis*.026, path[14], path[4]-axis*.019],
               [.012, .01, .008, .011, .003], n=4), bn, 'binding', smooth=42)


def scapula(A, w):
    # Concave blade with a thick glenoid root. The outer lip is an elongated mandible.
    rings, edge = [], []
    for x, y, back, depth in [(-.18, -.061, .029, .042), (-.05, -.151, .092, .061),
            (.045, -.204, .106, .056), (.14, -.234, .034, .043), (.26, -.258, -.011, .04),
            (.34, -.256, -.07, .028), (.43, -.213, -.143, .015), (.484, -.183, -.173, .003)]:
        edge.append(w+V(-x, y, 0))
        rings.append([w+V(-x, y+(back-y)*t, depth*z) for t, z in [
            (0, 0), (.11, .46), (.43, .25), (.76, 1.), (1, .16), (.79, -.81), (.39, -.24), (.09, -.49)]])
    A.add(M.loft(rings), 'lowerarm_r', 'bone', smooth=44)
    A.add(tube(edge, [.036, .028, .024, .026, .023, .018, .011, .002], n=7),
          'lowerarm_r', 'horn', smooth=50)
    for i, t in enumerate((1.15, 1.63, 2.07, 2.47, 2.82, 3.31, 3.64, 4.09, 4.47, 4.78, 5.36, 5.85)):
        c = M.lerp(edge[int(t)], edge[int(t)+1], t%1)
        d = V(-.009, -.048-.014*math.sin(i*3.2+.61), 0)
        A.add(tube([c, c+d*.57, c+d+V(-.017, 0, 0)], [.019, .013, .002], n=5),
              'lowerarm_r', 'tooth', smooth=46)
    for sign in (-1, 1):
        A.add(horn([w+V(.174, 0, sign*.049), w+V(-.03, .031, sign*.063),
                    w+V(-.22, -.05, sign*.038), w+V(-.421, -.167, sign*.009)],
                   .032, n=6), 'lowerarm_r', 'horn', smooth=51)


def bone(A):
    anatomy(A)
    # The outer pelvis and cage replace the buried kit pieces. Preserve the rib end
    # positions for the cartilage from anatomy(), with a lighter inset thorax.
    for z in (1.026, 1.102, 1.18, 1.247, 1.316, 1.384, 1.452):
        y = .058 if z < 1.22 else .088
        A.add(KB.vertebra(.036, .054, .039, n=5).move(0, y, z),
              KB.spine_bone(z), 'horn', smooth=53)
    for j in range(6):
        A.add(tube(KB.rib_path(j, 1, 7), .013, r2=.007, n=4, up=(0, 0, 1)),
              'spine_03', 'bone', mirror=True, smooth=58)
    for s in (-1, 1):
        A.add(tube([(0, .054, 1.027), (s*.071, .073, 1.036), (s*.124, .023, .974),
                    (s*.086, .003, .926), (s*.041, -.056, .913)], [.032, .054, .04, .036, .019],
                   n=6), 'pelvis', 'horn', smooth=54)
    # A second copy of the already carved cranium, without the main head's movable jaw.
    cranium = max((p for p in A.C.parts if p.bone == 'Head' and p.look == 'bone'),
                  key=lambda p: p.v[:, 2].max()).copy().move(-KB.SKULL_ORIGIN)
    cranium = M.decimate(cranium, min(1., 236 / cranium.ntri))
    # Secondary thorax wound around the original, with a flared lower costal arch.
    for s, side in ((-1, 'r'), (1, 'l')):
        for k in range(1, 8):
            p = KB.rib_path(k, s, 8, wide=1.48, deep=1.39)
            u = np.linspace(0, 1, len(p))
            p[:, 2] += .063 - k*.012 - .055*np.sin(u*math.pi) + .025*s*u
            p[:, 0] *= 1.15 - .27*u
            p[-1] *= (.61, .84, 1)
            A.add(tube(p, .0155-.005*u, r2=.009, n=5, up=(0, 0, 1)), 'spine_03',
                  'horn' if k in (2, 6) else 'bone', smooth=47)
        # The costal ends converge on a second, bifurcated breastbone.
        A.add(tube([(s*.132, -.044, 1.478), (s*.04, -.128, 1.40), (s*.023, -.161, 1.314),
                    (s*.078, -.14, 1.213), (s*.151, -.044, 1.143)],
                   [.022, .026, .02, .024, .014], n=7), 'spine_03', 'bone', smooth=50)
        A.add(KB.seg((s*.043, .078, 1.184), (s*.048, .115, 1.489), .022, .018, n=6),
              'spine_03', 'horn', smooth=53)
        # Iliac fans on the shoulders with individually hooked tips.
        b = 'clavicle_'+side
        A.add(scar(ellipsoid(.113, .104, .079, n=9, m=6).move(s*.21, .036, 1.464), .01, s), b, 'bone', smooth=51)
        for j in range(4):
            x = .153+.045*j
            y = -.025+.037*j
            A.add(horn([(s*x, y, 1.426), (s*(x+.044), y-.03, 1.528),
                        (s*(x+.09), y+.027, 1.615-.025*j),
                        (s*(x+.089), y+.11, 1.75-.058*j+.016*s)],
                       .046-.004*j, r2=.024, n=7), b, 'tooth' if j == 0 else 'bone', smooth=49)

        # An inverted pelvic shield and a lower fan of floating ribs lock the two cages together.
        A.add(tube([(s*.055, .054, 1.025), (s*.144, .035, 1.092), (s*.2, -.026, 1.058),
                    (s*.171, -.063, .954), (s*.052, -.077, .911), (s*.006, -.067, .96)],
                   [.023, .044, .052, .043, .022, .019], r2=[.021, .025, .026, .024, .015, .011],
                   n=7, up=(0, 0, 1)), 'pelvis', 'bone', smooth=47)
        for j in range(3):
            z = 1.101+.045*j
            A.add(horn([(s*.016, .062, z-.066), (s*.106, .086, z-.014),
                        (s*(.166+.02*j), .002, z+.027), (s*.119, -.086, z+.055),
                        (s*.043, -.103, z+.013)], .025, r2=.017, n=6), 'spine_02', 'bone', smooth=45)

        a, e, w = arms(A, side)
        h, k, f = leg(A, side)
        for j, (start, end, name, radius, count) in enumerate([
                (a, e, 'upperarm_', .046, 3), (e, w, 'lowerarm_', .086, 5),
                (h, k, 'thigh_', .065, 4), (k, f, 'calf_', .049, 3)]):
            long_bones(A, name+side, start, end, radius, count, 41+7*s+j)
        for joint, bn, axis, size in [(e, 'lowerarm_', w-e, .062), (w, 'lowerarm_', w-e, .068),
                                      (h, 'thigh_', k-h, .059), (k, 'calf_', f-k, .061)]:
            vertebra = KB.vertebra(size, .082, .059, wings=.036, n=7)
            vertebra.tf(M.rot_to((0, 0, 1), axis)).move(joint)
            A.add(vertebra, bn+side, 'horn', smooth=47)
        # Skull kneecaps tilted outward and bedded into the proximal tibial heads.
        origin = k+V(.013*s, -.048, .009)
        A.add(cranium.copy().scale(.88).rot('z', 14*s).move(origin), 'calf_'+side, 'tooth', smooth=52)
        for sign in (-1, 1):
            A.add(ellipsoid(.017, .012, .017, n=6, m=4).move(.027*sign, -.06, -.004)
                  .rot('z', 14*s).move(origin), 'calf_'+side, 'socket')
        feet(A, side, s, 'bone')
        if s > 0:
            for i in range(-1, 3):
                d = V(0, .041*i-.021, 0)
                A.add(horn([w+d, w+d*1.3+V(.13, 0, .025), w+d*1.35+V(.2-.017*i*i, 0, -.038),
                            w+d+V(.17-.013*i*i, 0, -.119)], .034, n=6),
                      'hand_l', 'tooth', smooth=44)
        else:
            scapula(A, w)
    A.add(tube([(0, -.058, .895), (0, -.104, .977), (0, -.087, 1.079), (0, -.057, 1.182)],
               [.011, .041, .031, .009], r2=.023, up=(1, 0, 0), n=7), 'pelvis', 'horn', smooth=41)
    A.add(ellipsoid(.032, .03, .056, n=9, m=6).move(0, -.142, 1.331), 'spine_03', 'glow', smooth=80)


def sinew(A, bn, path, radius, look='tendon', sag=.012):
    # Drawn between two torn margins, with wider, splayed roots.
    pts = M.polyline(path, 6)
    pts[:, 2] -= sag*np.sin(np.linspace(0, math.pi, len(pts)))
    A.add(tube(pts, radius*V(1.7, .83, .42, .6, .78, 1.31), n=4), bn, look, smooth=70)


def clot_limb(A, bn, a, b, radii, phase):
    """One continuous ragged sheath. Unequal longitudinal folds run across the joint bulges."""
    axis = M.unit(b-a)
    u = M.unit(np.cross((0, 1, 0), axis))
    v = np.cross(axis, u)
    t = np.linspace(0, math.tau, 17, endpoint=False)
    rings = []
    for j, rad in enumerate(radii):
        f = j/(len(radii)-1)
        phi = t + .29*math.sin(3*f+phase)
        r = rad*(1+.118*np.sin(5*t+phase)+.104*np.cos(3*t-2.1*f)+.068*np.sin(7*t+j))
        c = M.lerp(a, b, f*1.18-.09) + u*.017*math.sin(f*5+phase)
        rings.append(c + (r*np.cos(phi))[:, None]*u + (r*np.sin(phi))[:, None]*v)
    p = scar(M.loft(rings), .008, phase)
    A.add(p, bn, 'clot', smooth=56)
    for i in (3, 11, 14):
        fold = V(rings)[1:-1, i, :]
        A.add(tube(fold, np.linspace(.015, .005, len(fold)), n=5), bn,
              'tear' if i != 3 else 'clot', smooth=58)
    sinew(A, bn, [rings[1][10], rings[3][10], rings[-2][11]], .009)


def blood(A):
    # The leading ridge belongs to the left scapula, the right side slumps into the torn flank.
    # Collapsed front wall leaves room for the ribs. The dorsal ridge breaks the top-down silhouette.
    rows = [(.865, -.025, .04, .102, .098), (.945, 0, .025, .198, .143),
            (1.028, -.016, .008, .214, .14), (1.102, -.036, .021, .154, .119),
            (1.167, -.024, .038, .172, .132), (1.232, -.008, .048, .226, .158),
            (1.324, .005, .059, .263, .159), (1.399, .012, .063, .272, .184),
            (1.46, .006, .067, .266, .183), (1.528, .049, .087, .219, .164),
            (1.598, .076, .118, .154, .111), (1.635, .087, .118, .081, .064)]
    body = loft_z(rows, n=28, mod=lambda t, z: 1+.096*np.sin(t*8+z*11)+.081*np.sin(t*5-z*4))
    x, y, z = body.v.T
    body.v[:, 1] += np.where(y < 0, .069*np.exp(-((x-.082)/.155)**2-((z-1.326)/.127)**2), 0)
    trunk(A, scar(body, .014, .42), 'clot', smooth=54)
    # Large exposed section of spinal column. Each neural process projects through the crust.
    for j, (y, z) in enumerate([(.147, 1.056), (.149, 1.126), (.179, 1.192), (.209, 1.255),
                                (.224, 1.321), (.247, 1.386), (.249, 1.454), (.239, 1.515), (.194, 1.577)]):
        p = KB.vertebra(.039, .062, .063+.012*math.sin(j), wings=.038, n=6)
        p.rot('x', 15-4*j).rot('z', 11*math.sin(j*2)).move(.027*math.sin(j*.72), y, z)
        A.add(p, 'spine_03' if z > 1.2 else KB.spine_bone(z), 'bone', smooth=47)
    # Pulled tissue across the exposed spine and over the crest of the hump.
    for i, z in enumerate((1.21, 1.318, 1.475, 1.535)):
        y = .209 if i == 0 else .243
        sinew(A, 'spine_03', [(-.154, y-.066, z-.043), (-.021, y+.045, z),
                               (.094, y+.003, z+.047), (.183, y-.062, z+.034)],
              .011 if i != 2 else .019, 'tear' if i % 2 else 'tendon', .024)
    A.add(scar(tube([(0, .034, 1.44), (0, .043, 1.523), (.015, .021, 1.637),
                     (.024, .047, 1.716), (.022, .037, 1.769)],
                    [.114, .102, .071, .085, .041], n=14), .011, .9), 'neck_01', 'clot', smooth=62)
    # Stringy torn collar pulled around the exposed half of the skull.
    for i in (-1, 1):
        sinew(A, 'Head', [(i*.059, -.048, 1.682), (i*.049, -.063, 1.598),
                           (i*.067, -.071, 1.495)], .018, 'tear')
    # Intercostal tissue beneath a ragged opening. Distinct lengths and orientations of snapped ribs.
    for j in range(6):
        z = 1.492-.049*j
        r = .214-.009*(j-2)**2
        pts = [(.063, .157, z), (r*.87, .099, z+.008), (r+.026, .008, z-.021),
               (r, -.096, z-.056), (.116, -.145, z-.071), (.026+.026*math.sin(j*4), -.154, z-.113)]
        if j in (1, 4):
            pts[-1] = (.092, -.185, z-.077)
        A.add(tube(pts, [.021, .022, .017, .016, .014, .006], r2=.011,
                   up=(0, 0, 1), n=6), 'spine_03', 'bone', smooth=51)
    A.add(scar(loft_z([(1.142, .05, -.082, .03, .05), (1.223, .07, -.057, .085, .061),
                       (1.305, .098, -.071, .093, .072), (1.415, .066, -.067, .116, .059)],
                      n=13), .008, .7), 'spine_03', 'tear', smooth=62)
    for j in range(5):
        x = -.154+.031*j
        path = [(x-.062, -.029, 1.485), (x, -.131, 1.426), (x+.029, -.171, 1.345-.019*j),
                (x*.55, -.121, 1.237-.013*j), (x*.41, -.074, 1.123)]
        A.add(tube(path, [.046, .054, .029, .014, .032], n=7), 'spine_03',
              'tear' if j == 2 else 'clot', smooth=59)
    for i in range(7):
        x = .019+.018*i
        sinew(A, 'spine_03', [(x-.09, -.142, 1.414-.038*i),
                               (x, -.179, 1.423-.041*i), (x+.057, -.143, 1.376-.04*i)],
              .006+.003*(i%2), 'tear' if i%3 else 'tendon', .017+.012*(i%3))
    for i in range(4):
        bead(A, 'spine_03', V(-.102+.061*i, -.119, 1.242+.019*i), (.017, -.019, -.077-.033*(i%3)), .012, 'tear')

    for s, side in ((1, 'l'), (-1, 'r')):
        a, e, w = arms(A, side)
        h, k, f = leg(A, side)
        # A torn shelf pulled over the shoulder, highest on the left. The upper edges run into the nape.
        bn = 'clavicle_'+side
        mantle = loft_z([(1.279, s*.205, .012, .087, .059),
                         (1.361, s*.211, .008, .129, .107), (1.453, s*.231, .032, .146, .155),
                         (1.521+.027*s, s*.21, .029, .171, .155),
                         (1.58+.052*s, s*.166, .076, .149, .121),
                         (1.617+.07*s, s*.132, .111, .076, .069)], n=19,
                        mod=lambda t, z: 1+.126*np.sin(5*t+z*8)+.095*np.cos(8*t+z*14))
        A.add(scar(mantle, .015, 1.2*s), bn, 'clot', smooth=52)
        for j in range(4 if s > 0 else 2):
            x = .151+.044*j
            z = 1.591+.064*s-.023*j
            A.add(horn([(s*x, .021, z-.121), (s*(x+.022), .004, z-.026),
                        (s*(x+.057), .04, z+.065), (s*(x+.042), .115, z+.124-.019*j)],
                       .031, r2=.019, n=6), bn, 'bone', smooth=42)
        for j in range(4):
            x = s*(.106+.048*j)
            sinew(A, bn, [(s*.076, .034, 1.565), (x, -.101, 1.507+.027*s),
                          (x+.066*s, -.096, 1.381-.018*math.sin(j))],
                  .019 if j != 1 else .008, 'tear' if j != 1 else 'tendon', .033)
        # Collapsed curtains of torn hide hang off the outer margin in separate tongues.
        for j in range(3):
            x = s*(.204+.039*j)
            z = 1.459+.039*s-.016*j
            c = V(x, -.092, z)
            tip = c + V(s*.032, -.016, -.169-.042*math.sin(5*j+s))
            p = tube([c+V(0, .012, .071), c, M.lerp(c, tip, .42)+V(.01, -.024, 0), tip],
                     [.046, .036, .025, .004], r2=[.021, .016, .009, .003], up=(1, 0, 0), n=6)
            A.add(p, bn, 'clot' if j != 1 else 'tear', smooth=54)
            bead(A, bn, tip+V(0, 0, .029), (.007*s, -.008, -.061), .008, 'tear')
        for start, end, name, radii in [
                (a, e, 'upperarm_', [.096, .137, .116, .135, .093, .091, .077]),
                (e, w, 'lowerarm_', [.077, .104, .153, .147, .164, .112, .104, .082]),
                (h, k, 'thigh_', [.089, .115, .126, .112, .103, .076, .079, .059]),
                (k, f, 'calf_', [.056, .081, .094, .082, .067, .054, .059, .048])]:
            clot_limb(A, name+side, start, end, radii, s*(start[0]+start[2]*4))
        # Laid-open shin, and bridging strands anchored to both sides of the knee.
        A.add(KB.seg(k+V(.026*s, -.059, .028), f+V(.03*s, -.036, -.01), .02, .013, n=6),
              'calf_'+side, 'bone', smooth=54)
        for j in (-1, 1):
            p = tube([k+V(.038*j, -.068, .103), k+V(.053*j, -.081, .03),
                      k+V(.059*j, -.074, -.057), k+V(.044*j, -.058, -.163)],
                     [.024, .008, .014, .029], n=6)
            M.weights_by(p, p.v[:, 2], [(k[2]-.059, {'calf_'+side: 1.}), (k[2]+.067, {'thigh_'+side: 1.})])
            A.add(p, look='tear', smooth=63)
        # Oversized hooked digits continue beyond the wrist along the fist's striking axis.
        hand = 'hand_'+side
        A.add(scar(tube([w-V(.052*s, 0, 0), w+V(.044*s, 0, 0), w+V(.139*s, 0, -.014)],
                        [.083, .113, .076], n=13, r2=[.085, .135, .113],
                        up=(0, 0, 1)), .012, s), hand, 'clot', smooth=61)
        for j in range(4):
            v = (j-1.5)/1.5
            base = w + V(.089*s, .083*v, .009*v)
            reach = .296 - .079*v*v + .025*s
            mid = base + V(reach*s*.55, .053*v, -.023)
            tip = base + V(reach*s, .061*v, -.112-.021*v)
            A.add(scar(tube([base, (mid+base)*.5+V(0, 0, .016), mid, tip],
                            [.046, .035, .042, .021], n=8), .005, j), hand, 'clot', smooth=61)
            A.add(horn([mid, tip, tip+V(-s*.042, -.012*v, -.074), tip+V(-s*.123, -.038*v, -.147)],
                       .033, n=7), hand, 'claw', smooth=50)
            sinew(A, hand, [base, mid+V(0, 0, .035), tip], .012, 'tear')
            if j:
                sinew(A, hand, [prev, mid], .009, 'tear', .058-.011*j)
            prev = mid
            if j in (1, 3):
                bead(A, hand, tip, (s*(.063+.017*j), .008, -.032), .011, 'tear')
        A.add(horn([w, w+V(.052*s, -.145, -.027), w+V(.093*s, -.158, -.108),
                    w+V(.17*s, -.09, -.215)], .056, n=8), hand, 'clot', smooth=61)
        feet(A, side, s, 'clot')


def stud(A, bone, point, normal, r=.014):
    p = M.revolve([(r, -.009), (1.12*r, .002), (.81*r, .009), (.46*r, .012)], n=6)
    A.add(p.tf(M.rot_to((0, 0, 1), normal)).move(point), bone, 'iron', smooth=32)


def plate(A, bn, shape, depth, mat, pins=(), curve=0., center=0., gauge=.026):
    """Hammered plate from a hand-cut outline in XZ. Front and rivet seats share the same crown."""
    def surface(x, z):
        return depth + curve*(x-center)**2 + .004*np.sin(42*x+27*z) + .002*np.cos(77*x-51*z)
    p = M.prism(shape, -gauge, 0).bevel(min(.005, gauge*.25)).rot('x', 90)
    p.v[:, 1] += surface(p.v[:, 0], p.v[:, 2])
    A.add(p, bn, mat, smooth=27)
    for x, z in pins:
        stud(A, bn, (x, surface(x, z), z), (2*curve*(x-center), -1, 0))


def kiln(A):
    # Deep hood of iron scale. The top is a broken, open bowl, with the light physically inside.
    head = 'Head'
    t = np.linspace(0, math.tau, 15, endpoint=False)
    rings = []
    crest = .022*np.cos(5*t)+.013*np.sin(3*t+.7)
    for z, rx, ry, rise in [(1.51, .071, .084, 0), (1.558, .105, .105, 0),
                             (1.69, .124, .111, 0), (1.743, .126, .124, .6),
                             (1.769, .118, .118, 1), (1.765, .093, .093, 1),
                             (1.701, .079, .077, 0)]:
        rings.append(np.stack([rx*np.cos(t), -.003+ry*np.sin(t), z+rise*crest], axis=1))
    A.add(M.loft(rings), head, 'rust', smooth=32)
    A.add(scar(ellipsoid(.081, .082, .031, n=11, m=5).move(0, -.004, 1.716), .007, 1),
          head, 'fire', smooth=41)
    # Cast death mask with a split brow and a jagged vertical rent instead of a visor.
    plate(A, head, [(-.092, 1.71), (.072, 1.725), (.087, 1.645), (.028, 1.554),
                    (-.052, 1.572)], -.14, 'fire', curve=3., gauge=.033)
    plate(A, head, [(-.123, 1.689), (-.096, 1.758), (-.018, 1.773), (.103, 1.726),
                    (.118, 1.677), (.045, 1.703), (.006, 1.673), (-.017, 1.682), (-.058, 1.666)],
          -.17, 'iron', [(-.059, 1.722), (.064, 1.712)], curve=4.7, gauge=.046)
    plate(A, head, [(-.124, 1.696), (-.063, 1.649), (-.023, 1.663), (-.008, 1.616),
                    (-.022, 1.584), (.012, 1.543), (-.04, 1.529), (-.106, 1.591)],
          -.166, 'rust', [(-.073, 1.616)], curve=4.5, gauge=.048)
    plate(A, head, [(.119, 1.706), (.092, 1.577), (.035, 1.531), (.011, 1.582),
                    (.028, 1.605), (.005, 1.639), (.038, 1.667), (.069, 1.66)],
          -.161, 'iron', [(.067, 1.612)], curve=3.9, gauge=.042)
    A.add(tube([(-.014, -.17, 1.71), (0, -.186, 1.659), (-.015, -.179, 1.623)],
               [.023, .015, .006], n=5), head, 'iron', smooth=29)
    for j in (-1, 1):
        bead(A, head, V(.08*j, -.121, 1.604), (.012*j, -.011, -.073+.021*j), .012, 'cinder')


def cuff(A, bn, a, b, s):
    # Cross-sectional forge scale under two curved shells; their broken edges reveal a forked hot weld.
    axis = M.unit(b-a)
    u = M.unit(np.cross(axis, (0, 1, 0)))
    front = np.cross(axis, u)
    ts = [.009, .146, .258, .391, .547, .61, .745, .916, 1.025]
    radii = [.099, .129, .134, .141, .149, .146, .151, .145, .118]
    split = np.array([.23, .03, -.18, .07, -.34, -.32, -.02, -.16, -.1])*s
    def point(i, theta, dr=0., dt=0.):
        r = radii[i] + dr + .006*math.cos(3*theta+i*.68)
        return M.lerp(a, b, ts[i]+dt) + r*(math.cos(theta)*front + math.sin(theta)*u)
    # A narrow skin of incandescent iron below the fracture; no emissive circumferential bands.
    A.add(M.loft([[point(i, x+split[i], -.009) for x in (-.175, 0, .175)]
                  for i in range(9)], cap0=False, cap1=False, closed_ring=False), bn, 'weld', smooth=41)
    for sign in (-1, 1):
        shell = []
        for i, q in enumerate(split):
            gap = .024+.07*(.5+.5*math.sin(4.1*i+s))
            side = np.linspace(q+sign*gap, sign*(math.pi+.023), 9)
            outside = [point(i, x, .006*sign, .025*math.sin(4*x+s)) for x in side]
            inside = [point(i, x, -.022, .025*math.sin(4*x+s)) for x in side[::-1]]
            shell.append(outside+inside)
        # Close the ends across the wall thickness, avoiding cap fans across the hollow cuff.
        p = M.loft(shell, cap0=False, cap1=False)
        for off in (0, 18*(len(ts)-1)):
            p.f.extend((off+j, off+j+1, off+16-j, off+17-j) for j in range(8))
        A.add(p, bn, 'rust' if sign*s > 0 else 'iron', smooth=32)
        for i in (1, 4, 7):
            q = split[i]+sign*.356
            stud(A, bn, point(i, q, .007*sign), front*math.cos(q)+u*math.sin(q), .015)
    for j in range(3):
        bead(A, bn, point(6, 1.13+j*.49), axis*(.097+.031*j)+u*.019, .022, 'cinder')


def iron(A):
    chest = 'spine_03'
    # Collapsed clinker body showing between mismatched scrap plates.
    body = loft_z([(.846, .022, .046, .123, .109), (.949, 0, .026, .207, .151),
                   (1.061, -.025, .033, .184, .146), (1.161, .027, .028, .158, .131),
                   (1.251, .021, .049, .247, .172), (1.379, -.019, .047, .274, .196),
                   (1.472, -.011, .053, .291, .178), (1.557, .03, .067, .193, .156),
                   (1.592, -.017, .038, .139, .116)], n=18, mod=lambda t,z: 1+.076*np.sin(7*t+14*z))
    trunk(A, scar(body, .013, .5), 'cinder', 34)
    kiln(A)
    # Cast throat embedded under the brow and cheeks.
    A.add(scar(loft_z([(1.459, 0, .006, .126, .124), (1.553, 0, .008, .107, .109),
                       (1.606, 0, .012, .079, .084)], n=12), .009, .8), 'neck_01', 'cinder', smooth=31)
    # The breast has a torn, underlit joint. A jagged dark tongue interrupts the upper fire.
    plate(A, chest, [(-.136, 1.52), (.098, 1.501), (.119, 1.374), (.074, 1.263),
                     (-.031, 1.222), (-.096, 1.343)], -.169, 'weld', curve=.7, gauge=.051)
    plate(A, chest, [(-.283, 1.462), (-.201, 1.531), (-.109, 1.549), (-.047, 1.503),
                     (-.012, 1.46), (-.045, 1.406), (.019, 1.379), (-.005, 1.358),
                     (.007, 1.348), (-.044, 1.291), (-.039, 1.223), (-.169, 1.246), (-.254, 1.321)],
          -.202, 'iron', [(-.208, 1.448), (-.099, 1.474), (-.176, 1.297), (-.074, 1.327)], curve=1.24, gauge=.045)
    plate(A, chest, [(-.072, 1.535), (.083, 1.493), (.196, 1.524), (.256, 1.461),
                     (.219, 1.292), (.122, 1.244), (-.029, 1.207), (-.014, 1.294), (.037, 1.346),
                     (.013, 1.358), (.067, 1.382), (-.019, 1.416), (.008, 1.456)],
          -.194, 'rust', [(.101, 1.435), (.187, 1.466), (.072, 1.299)], curve=1.14, gauge=.047)
    plate(A, 'spine_02', [(-.191, 1.225), (-.109, 1.269), (.052, 1.195), (.162, 1.207),
                          (.124, 1.089), (-.059, 1.114), (-.148, 1.081)],
          -.154, 'rust', [(-.119, 1.193), (.104, 1.159)], curve=1.36, gauge=.047)
    # Cold bridges break up the main seam. Narrow offshoots emerge from under the scale.
    plate(A, chest, [(-.129, 1.473), (-.043, 1.484), (-.002, 1.462), (.059, 1.453),
                     (-.049, 1.441), (-.089, 1.431)], -.206, 'rust', curve=.82)
    A.add(tube([(.022, -.196, 1.378), (.078, -.195, 1.376), (.095, -.189, 1.401),
                (.113, -.181, 1.404), (.148, -.164, 1.428)],
               [.006, .004, .007, .003, .001], n=5), chest, 'weld', smooth=38)
    # Sagging black links across the chest and back. Pins disappear into iron at both ends.
    for path in [[(-.241, -.093, 1.474), (-.149, -.187, 1.337), (-.081, -.214, 1.288),
                  (.036, -.217, 1.248), (.149, -.18, 1.257), (.213, -.104, 1.364)],
                 [(-.236, .152, 1.424), (-.151, .229, 1.312), (.042, .254, 1.293),
                  (.186, .204, 1.384), (.24, .123, 1.467)]]:
        A.add(M.chain(path, link=.061, r=.0085, w=.66, n=8, m=4), chest, 'iron', smooth=43)
    for j in range(4):
        x = -.181+j*.093
        p = loft_z([(1.226, x+.049, .162, .021, .043), (1.352, x, .228, .074, .037, 3.),
                    (1.49+.015*j, x+.01, .201, .057, .041, 3.), (1.512+.019*j, x, .167, .031, .022)], n=7)
        A.add(scar(p, .009, j), chest, 'rust' if j%2 else 'iron', smooth=27)
    for i in range(6):
        x = -.128+i*.051
        bead(A, chest, V(x, -.174+x*x, 1.265+.019*math.cos(4*i)), (.014, .012, -.068-.032*math.sin(i*2)),
             .016+.005*math.sin(i*3), 'weld' if i == 3 else 'cinder')

    for s, side in ((1, 'l'), (-1, 'r')):
        a, e, w = arms(A, side)
        h, k, f = leg(A, side)
        for start, end, bn, radii in [
                (a, e, 'upperarm_', [.113, .115, .084, .093, .074]),
                (e, w, 'lowerarm_', [.089, .107, .113, .096, .09]),
                (h, k, 'thigh_', [.10, .112, .089, .072, .082]),
                (k, f, 'calf_', [.08, .103, .071, .067, .064])]:
            p = tube([M.lerp(start, end, t) for t in (-.124, .21, .56, .87, 1.11)], radii, n=12, power=2.62)
            A.add(scar(p, .012, s*.6+start[2]), bn+side, 'cinder', smooth=37)
        cuff(A, 'lowerarm_'+side, e, w, s)
        # Mismatched shoulder slabs. The taller striking side has a cloven, upturned rim.
        bn = 'upperarm_'+side
        for j in range(2 if s > 0 else 3):
            c = a + V(s*(.019+.065*j), .018, .049-.034*j)
            p = loft_z([(-.115, 0, 0, .128, .149, 2.7), (-.06, 0, 0, .144, .178, 2.8),
                        (.047, 0, -.016, .121, .164, 3.4), (.114-.031*s, -.018*s, .027, .114, .135, 2.8),
                        (.136-.039*s, -.023*s, .031, .067, .075)], n=11)
            p.v[:, 2] += .021*np.cos(p.v[:, 0]*36 + 1.7*j)
            p.rot('y', s*(18+19*j)).move(c)
            A.add(scar(p, .009, j), bn, 'iron' if (j+s)%3 else 'rust', smooth=27)
            stud(A, bn, c+V(.03*s, -.176, -.021), (0, -1, 0), .018)
        if s < 0:
            for j in range(5):
                y = -.115+.056*j
                height = [.042, .11, .055, .145, .093][j]
                p = tube([a+V(-.051, y, .082), a+V(-.106, y, .143), a+V(-.139, y+.028, .142+height)],
                         [.059, .044, .012], n=6, power=3.)
                A.add(scar(p, .007, j), bn, 'cinder' if j%2 else 'rust', smooth=29)
        else:
            A.add(M.chain([a+V(-.102, -.126, .021), a+V(-.004, -.171, .014),
                           a+V(.109, -.156, -.006), a+V(.202, -.07, -.038), a+V(.192, .051, -.043)],
                          link=.059, r=.009, w=.71, n=7), bn, 'iron', smooth=41)
        # Knuckles are rough iron cast into a clenched mass of slag.
        bn = 'hand_'+side
        A.add(scar(tube([w-V(s*.035, 0, 0), w+V(.073*s, 0, -.004), w+V(.145*s, 0, -.022)],
                        [.082, .115, .095], n=11, power=2.75), .012, s), bn, 'cinder', smooth=32)
        for j in range(4):
            c = w+V(.118*s, (j-1.5)*.058, .014*math.sin(j))
            p = tube([c+V(-.048*s, 0, .067), c+V(.039*s, 0, .056), c+V(.074*s, 0, -.012),
                      c+V(.043*s, 0, -.079), c+V(-.037*s, 0, -.072)],
                     [.034, .047, .034, .029, .021], n=7, power=2.8)
            A.add(scar(p, .005, j), bn, 'rust' if j == 2 else 'iron', smooth=31)
        A.add(tube([w+V(.019*s, -.082, .013), w+V(.075*s, -.131, -.019), w+V(.129*s, -.091, -.078)],
                   [.033, .052, .037], n=7), bn, 'iron', smooth=37)
        # Suspended hip scraps and mismatched greaves, split over the leading knee.
        plate(A, 'pelvis', [(s*x, z+.029*s) for x,z in ((.021, 1.071), (.188, 1.091), (.218, .941),
                         (.196, .885), (.149, .891), (.107, .808), (.032, .849))],
              -.146, 'iron' if s < 0 else 'rust', [(s*.081, 1.024+.029*s)], curve=1.66, gauge=.044)
        x = k[0]
        plate(A, 'calf_'+side, [(x+s*dx, z) for dx,z in ((-.083, .521), (-.022, .614), (.067, .558),
                         (.106, .445), (.062, .207+.072*s), (-.011, .149+.05*s), (-.067, .289))],
              -.106, 'rust' if s < 0 else 'iron', [(x+.032*s, .505), (x-.028*s, .352)],
              center=x, curve=5.4, gauge=.047)
        # Recess the lower edge into the shin and bind the greave through a tilted iron hoop.
        shin = 'calf_'+side
        A.add(tube([(x, -.05, .451), (x, -.052, .304), (x, -.041, .184)],
                   [.055, .058, .041], n=8, power=2.8), shin, 'cinder', smooth=36)
        A.add(M.band((x, .001, .342+.062*s), .094, .113, .032, .014, tilt_y=13*s, n=14),
              shin, 'rust', smooth=28)
        for j in (0, 1, 2):
            bead(A, shin, V(x+s*(.052-.022*j), -.085, .29+.042*s),
                 (-.017*s, .024, -.088+.016*math.cos(j*3)), .018-.003*j, 'cinder')
        feet(A, side, s, 'cinder')
    sockets(A)


def sockets(A):
    """Four additive non-deforming leaf bones. Inherit parent axes for the gear offsets.
    Keep M.RIG as-is so every existing weight column still refers to the canonical joint."""
    import bpy
    arm = A.C.arm
    anchors = {'fuse_arm_r': ('hand_r', M.grip_frame('r')[:3, 3]),
               'fuse_arm_l': ('lowerarm_l', M.lerp(*arms(A, 'l')[1:], .57) + V(0, 0, .135)),
               'fuse_torso': ('spine_03', V(0, -.204, 1.383)),
               'fuse_head': ('Head', V(0, -.022, 1.798))}
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bones = arm.data.edit_bones
        for name, (parent, xyz) in anchors.items():
            src = bones[parent]
            pin = bones.new(name)
            pin.parent = src
            pin.use_connect = False
            pin.use_deform = False
            pin.head = tuple(xyz)
            pin.tail = tuple(xyz + .048*M.unit(np.array(src.tail)-np.array(src.head)))
            pin.roll = src.roll
            M.log('Soulbinder socket', name, 'parent', parent, 'rest', xyz.round(4).tolist())
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def extra(A):
    {'bone': bone, 'blood': blood, 'iron': iron}[A.id.split('_')[-1]](A)
