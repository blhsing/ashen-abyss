"""Hand-blown healing draught. Dimensions in metres, local Z along the neck."""
import math
import random
from math import cos, sin, tau
import iconlib as I
from iconlib import R
from registry import icon
from props_gems import cards

TILT = -14
# Inner wall, bottom to lip. The liquid is clipped against this same profile.
WALL = ((0,.0048),(.013,.004),(.021,.0058),(.029,.0108),(.035,.019),
        (.037,.027),(.0376,.034),(.036,.044),(.032,.053),(.026,.061),
        (.017,.069),(.011,.074),(.009,.080),(.009,.104))


def liquid(col, glow=1.2, key=None):
    key = key or "draught" + repr((col,glow))
    if key in I._MATS:
        return I._MATS[key]
    m, nt, b = I._pbr(key)
    b.inputs['Base Color'].default_value = tuple(col)+(1,)
    b.inputs['Roughness'].default_value = .042
    b.inputs['Transmission Weight'].default_value = .93
    b.inputs['IOR'].default_value = 1.347
    b.inputs['Emission Color'].default_value = (1,.009,.002,1)
    b.inputs['Emission Strength'].default_value = .17*glow
    absorption = nt.nodes.new('ShaderNodeVolumeAbsorption')
    absorption.inputs['Color'].default_value = (.97,.038,.016,1)
    absorption.inputs['Density'].default_value = 36
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    nt.links.new(absorption.outputs[0], out.inputs['Volume'])
    I._MATS[key] = m
    return m


def blown_glass():
    m = I.glass((.963,.99,.975), key="flint bottle")
    if m.get("dust"):
        return m
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    coords = nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    for scale, low, high, label in ((106,.24,.75,"strain"),(930,.54,.72,"dust")):
        noise = nt.nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = 2.2
        nt.links.new(coords, noise.inputs[0])
        f = nt.nodes.new('ShaderNodeMapRange')
        f.inputs[1].default_value = low
        f.inputs[2].default_value = high
        nt.links.new(noise.outputs[0], f.inputs[0])
        if label == "dust":
            f.inputs[3].default_value = .014
            f.inputs[4].default_value = .31
            nt.links.new(f.outputs[0], b.inputs['Roughness'])
        else:
            bump = nt.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = .24
            bump.inputs['Distance'].default_value = .00034
            nt.links.new(f.outputs[0], bump.inputs['Height'])
            nt.links.new(bump.outputs[0], b.inputs['Normal'])
    m["dust"] = 1
    return m


def fill_mesh(fillz, mat, n=96):
    """In the posed bottle the free surface is horizontal except for wetting at the rim."""
    verts = [(0,0,WALL[0][1]-.0001)]
    faces = []
    slope = math.tan(R(TILT))
    # The outer contact line lies 0.10 mm into the glass to avoid an air gap.
    for j in range(n):
        a = tau*j/n
        t = slope*cos(a)
        level = fillz+.0021
        for (ra,za),(rb,zb) in zip(WALL,WALL[1:]):
            if zb-t*(rb+.0001) >= level:
                f = (level+t*(ra+.0001)-za)/(zb-za-t*(rb-ra))
                edge = ra+f*(rb-ra)+.0001
                top = za+f*(zb-za)
                break
        # Resample the wet profile by height, preserving the thick glass foot.
        pts = [(r+.0001,z) for r,z in WALL[1:6]]
        for k in range(1,19):
            z = .027 + (top-.027)*k/18
            for (ra,za),(rb,zb) in zip(WALL[5:],WALL[6:]):
                if z <= zb+1e-9:
                    pts.append((ra+(rb-ra)*(z-za)/(zb-za)+.0001,z))
                    break
        for inset, lift in ((.00065,.00082),(.00155,.00026),(.0035,0),(.006,0)):
            r = edge-inset
            pts.append((r,fillz+t*r+lift))
        stride = len(pts)
        verts.extend((r*cos(a), r*sin(a), z) for r,z in pts)
    center = len(verts)
    verts.append((0,0,fillz))
    for j in range(n):
        a, b = 1+j*stride, 1+((j+1)%n)*stride
        faces.append((0,b,a))
        for k in range(stride-1):
            faces.append((a+k,b+k,b+k+1,a+k+1))
        faces.append((a+stride-1,b+stride-1,center))
    return I.obj("meniscus", verts, faces, mat)


def flask(col=(.98,.045,.025), fillz=.049, glow=1.1):
    body = [(0,.002),(.012,0),(.021,.001),(.031,.007),(.0375,.016),(.040,.026),
            (.0405,.034),(.039,.045),(.035,.054),(.028,.063),(.019,.071),
            (.013,.077),(.012,.082),(.0125,.096),(.015,.097),(.016,.099),
            (.016,.104),(.014,.106),(.010,.106)]
    parts = [I.lathe(body+list(reversed(WALL)),96,blown_glass(),"rolled lip"),
             fill_mesh(max(.041,min(.063,fillz)),liquid(col,glow))]
    rng = random.Random(322)
    air = I.glass((1,.96,.92), .008, "trapped air")
    air.node_tree.nodes.get("Principled BSDF").inputs['IOR'].default_value = 1.34
    for j in range(14):
        # Reverse the boundary normals for air inside liquid.
        o = I.ball(rng.uniform(.00032,.00142), air, "bubble", 2)
        o.data.flip_normals()
        o.location = (rng.uniform(-.017,.014),rng.uniform(-.026,-.018),rng.uniform(.022,.035))
        parts.append(o)
    # Tiny amber crescent at the punt and a reflection just under the liquid line.
    pts = I.arc_pts(.031,-137,-67,18,z=.016,plane="XY")
    parts.append(I.tube(pts,[.00007+.00078*sin(math.pi*k/18) for k in range(19)],
                        6,I.emit((1,.18,.021),1.3),"caustic"))
    cork = I.lathe([(0,.096),(.0092,.096),(.0095,.106),(.012,.107),
                    (.0128,.118),(.011,.120),(0,.12)],32,I.wood((.32,.15,.061)),"cork")
    parts.append(I.displace(cork,.00068,.002))
    wax = I.look('wax',"oxblood seal",color=(.27,.014,.008),soot=.17)
    parts.append(I.lathe([(0,.120),(.0128,.117),(.0136,.119),(.012,.122),(0,.121)],40,wax,"seal"))
    for a, end in ((-136,.108),(-93,.101),(-66,.111),(12,.106)):
        line = [(r*cos(R(a)),r*sin(R(a)),z) for r,z in
                ((.011,.12),(.0127,.116),(.0124,.109 if end<.109 else .113),(.016 if end<.106 else .012,end))]
        parts.append(I.tube(line,[.003,.0028,.0019,.0012],9,wax,"wax"))
    brass, hide = I.brass(), I.leather()
    for z,r,t,m in ((.078,.014,.0023,brass),(.083,.0136,.0015,hide),(.086,.0136,.0017,hide)):
        parts.append(I.place(I.torus(r,t,m),loc=(0,0,z)))
    # A frayed stamped tag clears the curved shoulder and hangs off the right knot.
    parts.append(I.tube([(.006,-.013,.086),(.011,-.014,.082),(.013,-.019,.073),
                         (.017,-.022,.069)],.00115,8,hide,"thong"))
    paper = I.cloth((.49,.32,.15))
    tag = I.extrude([(-.008,.001),(-.003,.006),(.005,.005),(.009,.001),
                     (.009,-.016),(.005,-.019),(.001,-.017),(-.001,-.020),(-.008,-.018)],
                    .001,paper,"tag",.00026)
    parts.append(I.place(tag,(.017,-.023,.067),(-22,-9,20)))
    eye = I.torus(.002,.00058,brass,seg=20)
    eye.parent = tag
    I.place(eye,(0,-.00062,.002),(90,0,0))
    stamp = I.extrude([(0,.005),(.003,0),(0,-.005),(-.003,0)],.0003,hide,"stamp")
    stamp.parent = tag
    stamp.location = (0,-.00063,-.008)
    return parts


@icon("potion","misc")
def potion():
    """Healing draught, with a tilted vessel and a level meniscus."""
    I.place(I.group(flask()),rot=(0,TILT,20))
    cards((-.009,0,.045),.053)
    return dict(fill=.77,samples=128)
