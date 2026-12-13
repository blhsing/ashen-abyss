"""Loose lapidary stones and studio reflectors for small transparent props."""
import math
import random
import bpy
from mathutils import Vector
import iconlib as I
from registry import reg

# Transmittance palette in scene-linear space. Keep red and blue tails in the
# secondary colours so that a second pass through the pavilion still has hue.
STONES = {
    "ruby":     ((.98, .028, .052), 1.78, 8, 1.00, 1.00, 13),
    "sapphire": ((.048, .235, 1.), 1.77, 6, .82, 1.06, 29),
    "emerald":  ((.024, .91, .245), 1.61, 8, .75, 1.06, 47),
    "amethyst": ((.54, .068, .98), 1.56, 4, .77, 1.14, 61),
    "topaz":    ((1., .49, .023), 1.65, 3, 1., 1., 83),
}


def cards(center, radius):
    """Strip softboxes and negative fill. Camera and framing never see a card."""
    for pos, width, height, color, power in (
        ((-2.1, -2.4, 2.3), .85, 4.6, (1, .86, .68), 3.6),
        ((-1.4, -2.7, 2.6), .14, 3.6, (1, .89, .75), 5.4),
        ((2.5, 1.7, 1.3), .72, 4.1, (.57, .77, 1), 4.2),
        ((.6, 2.9, -.9), 3.1, 1.4, (.92, .96, 1), 1.85),
        ((-2.6, 1.6, .1), 1.6, 5., (0, 0, 0), 0),
        ((.4, -.7, -3.2), 4., .42, (1, .71, .45), 2.1),
    ):
        mat = I.emit(color, power, key="bounce%r" % (pos,))
        ob = I.obj("studio strip", [(x*width*radius, y*height*radius, 0)
                   for x, y in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],
                   [(0,1,2,3)], mat, False)
        ob.location = Vector(center) + Vector(pos)*radius
        ob.rotation_mode = 'QUATERNION'
        ob.rotation_quaternion = (-Vector(pos)).to_track_quat('Z', 'Y')
        ob["nofit"] = 1
        ob.visible_camera = ob.visible_shadow = ob.visible_diffuse = False


def jewel(col, ior, rough=.012, dispersion=.016, floor=.025):
    """Split the entering ray only, avoiding repeated stochastic RGB splits in TIR."""
    key = "lapidary" + repr((col, ior, rough, dispersion, floor))
    if key in I._MATS:
        return I._MATS[key]
    m, nt, b = I._pbr(key)
    nt.nodes.remove(b)
    new, link = nt.nodes.new, nt.links.new
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')

    def glass(rgb, index):
        g = new('ShaderNodeBsdfGlass')
        g.inputs['Color'].default_value = tuple(rgb) + (1,)
        g.inputs['IOR'].default_value = index
        g.inputs['Roughness'].default_value = rough
        return g.outputs[0]

    def add(a, b):
        n = new('ShaderNodeAddShader')
        link(a, n.inputs[0])
        link(b, n.inputs[1])
        return n.outputs[0]

    # Uncoloured front reflection, progressively deeper tint on internal paths.
    bulk = glass([v**.48 for v in col], ior)
    red = glass((1, 0, 0), ior-dispersion)
    green = glass((0, 1, 0), ior)
    blue = glass((0, 0, 1), ior+dispersion*1.35)
    split = new('ShaderNodeMixShader')
    link(new('ShaderNodeLightPath').outputs['Is Camera Ray'], split.inputs[0])
    link(bulk, split.inputs[1])
    link(add(add(red, green), blue), split.inputs[2])
    glow = new('ShaderNodeEmission')
    glow.inputs[0].default_value = tuple(col) + (1,)
    glow.inputs[1].default_value = floor
    link(add(split.outputs[0], glow.outputs[0]), out.inputs['Surface'])
    I._MATS[key] = m
    return m


def cut(kind, tier, mat, r=.014):
    """Indexed, watertight girdle. Keep pavilion breaks and stars even when coplanar."""
    _, _, n, sx, sy, seed = STONES[kind]
    if tier == 1:
        return I.shard(r, mat, "cleavage", seed, 28, (.95, .82, 1.23))
    step = kind == "emerald"
    profile = []
    for i in range(n):
        a = math.pi/2 + math.tau*i/n
        if step:
            x, y = ((.61,1),(-.61,1),(-1,.72),(-1,-.72),(-.61,-1),(.61,-1),(1,-.72),(1,.72))[i]
        else:
            x, y = math.cos(a), math.sin(a)
        profile.append((x*sx, y*sy))
    if step:
        rings = [(.16,-.78),(.53,-.51),(.82,-.23),(1,-.045),(1,0),(.88,.132),(.72,.255),(.56,.33)]
    else:
        rings = [(.046,-.84),(.63,-.39),(1,-.042),(1,0),(.79,.19),(.48,.36)]
    verts, faces = [], []
    for k, (scale, z) in enumerate(rings):
        for i, (x, y) in enumerate(profile):
            j = (i+1) % n
            u, v = profile[j]
            verts.append((x*scale*r, y*scale*r, z*r))
            if not step:
                bow = {3:1.55, 4:1.18}.get(n, 1.024)
                # Gently bowed trillion sides. Offset alternating break heights.
                dz = (0, -.061, 0, 0, .053, 0)[k]
                verts.append(((x+u)*.5*scale*bow*r, (y+v)*.5*scale*bow*r, (z+dz)*r))
    q = n if step else n*2
    faces.append(tuple(reversed(range(q))))
    for k in range(len(rings)-1):
        for i in range(q):
            a = k*q+i
            b = k*q+(i+1)%q
            if step or k == 2:
                faces.append((a,b,b+q,a+q))
            elif (i+k)%2:
                faces.extend(((a,b,a+q),(b,b+q,a+q)))
            else:
                faces.extend(((a,b,b+q),(a,b+q,a+q)))
    faces.append(tuple(range(len(verts)-q, len(verts))))
    return I.obj(kind, verts, faces, mat, False)


def glint(point, size):
    """Tapered diffraction star pinned to the projected facet, never a floating spark."""
    p = Vector(point)
    view = Vector((0, -math.cos(I.R(I.CAM_PITCH)), math.sin(I.R(I.CAM_PITCH))))
    up = Vector((0, view.z, -view.y))
    # A facet chosen near the silhouette may lie on the far side of a tilted stone.
    p += view*.035
    vs = [p]
    for i in range(8):
        a = i*math.pi/4 + .24
        d = size*(.115 if i%2 else 1 if i%4 else .72)
        vs.append(p + d*(Vector((math.cos(a),0,0)) + up*math.sin(a)))
    o = I.obj("star", vs, [(0,i+1,(i+1)%8+1) for i in range(8)], I.emit((1,.89,.76), 2.2), False)
    o.visible_shadow = o.visible_glossy = o.visible_transmission = o.visible_diffuse = False
    o["nofit"] = 1


def build_gem(kind, tier):
    col, index, _, _, _, seed = STONES[kind]
    r = .014
    m = jewel(col, index, (.075,.018,.009)[tier-1], (.01,.018,.024)[tier-1], (.016,.029,.052)[tier-1])
    stone = cut(kind, tier, m, r)
    rot = (21, 17, seed) if tier == 1 else (56 if tier == 2 else 65, -15 if kind == "topaz" else 19, -13)
    I.place(stone, rot=rot)
    rng = random.Random(seed)
    # A small off-centre veil of mineral needles inside the cut.
    for j in range((9,5,3)[tier-1]):
        p = Vector((rng.uniform(-.21,.19), rng.uniform(-.09,.15), rng.uniform(-.16,.04)))*r
        v = Vector((.036, rng.uniform(.028,.115), .023))*r
        o = I.tube([p,p+v], [r*.009,r*.002], 5, I.glass((.68,.62,.56), .18), "rutile")
        o.parent = stone
    if tier == 3:
        heart = I.shard(.00178, I.emit(col, .67), "heart", seed, 14, squash=(1,1,.78))
        heart.location = (0,0,-.0036)
        heart.parent = stone
        bpy.context.view_layer.update()
        pts = [stone.matrix_world @ v.co for v in stone.data.vertices if v.co.z >= 0]
        for axis, length in (((-.8,-.25,1),.17), ((1,-.35,.2),.095)):
            p = max(pts, key=lambda v: v.dot(Vector(axis)))
            glint(p, r*length)
    cards((0,0,0), r)
    return dict(fill=.76, samples=128)


def _skull_mesh():
    """One closed carving, with the upper teeth fluted directly into the maxilla.

    Sections are (height, half-width, front, back) in units of 14 mm. The
    receding underside ends behind the teeth, with no mandibular arch.
    """
    sections = [
        (-.94, .321, -.862, -.51), (-.904, .369, -.889, -.46),
        (-.764, .395, -.876, -.395), (-.695, .413, -.852, -.29),
        (-.592, .43, -.794, -.13), (-.495, .505, -.764, .135),
        (-.416, .617, -.76, .49), (-.315, .755, -.786, .72),
        (-.234, .79, -.818, .813), (-.12, .711, -.83, .897),
        (.038, .707, -.835, .965), (.205, .79, -.857, .986),
        (.335, .818, -.834, .962),
    ]
    verts, faces, shade = [], [], []
    unit = .014

    def add(x, y, z, shadow=0.):
        verts.append((unit*x, unit*y, unit*z))
        shade.append(shadow)

    def fade(t):
        t = min(1., max(0., t))
        return t*t*(3.-2.*t)

    def carve(a, z, w, front, back):
        x = w*math.sin(a)
        y = (back+front-(back-front)*math.cos(a))*.5
        if abs(a) >= math.pi*.5:
            z += fade((-.80-z)/.14)*.016*math.sin(a)**2
            add(x,y,z)
            return
        u = abs(x)
        side = fade((math.pi*.5-abs(a))/.49)
        # Rounded trapezoidal orbits, higher at the temples. The projecting
        # rim is strongest along the brow and continues into the cheek.
        h = z+.028-.135*(u-.35)
        dx = (u-.355-.056*h)/(.268+.068*h)
        d = (abs(dx)**2.57+abs(h/.223)**2.57)**(1/2.57)
        bowl = fade((1.04-d)/.51)
        brow = math.exp(-((d-1.09)/.166)**2)
        y += side*(.346*bowl - (.046+.077*fade(h/.17))*brow)
        y -= side*.114*math.exp(-((u-.57)/.155)**2-((z+.276)/.113)**2)
        # Taper the bridge into a pear-shaped notch with a slight central spur.
        nh = (z+.388-.032*fade((-.38-z)/.115)*math.exp(-(u/.044)**2))/.167
        nasal = math.hypot(x/max(.049,.135-.066*nh), nh)
        nose = fade((1.05-nasal)/.44)
        y += .202*nose - .113*math.exp(-(x/.113)**2-((z+.176)/.268)**2)
        y -= .035*math.exp(-((nasal-1.04)/.18)**2)
        # Eight rounded, graduated teeth. Grooves die into the shoulder of
        # the carving. Preserve the thin return on the underside.
        phase = abs(a)/.314
        line = math.exp(-(min(phase%1,1-phase%1)/.142)**2)
        cut = line*fade((-.645-z)/.125)*fade((1.39-abs(a))/.22)
        y += .053*cut*fade((z+.94)/.046) - .014*fade((-.658-z)/.13)*math.cos(a)
        z += fade((-.80-z)/.14)*(.017*cut*math.cos(a)**2+.016*math.sin(a)**2)
        shadow = max(.94*fade((.97-d)/.32), .98*fade((.97-nasal)/.35), .69*cut)
        add(x,y,z,shadow)

    # Dense relief below the brow. Each horizontal section is monotone in X
    # along the face, so the recessed cuts cannot cross their own side walls.
    def slope(i, col):
        def diff(j):
            p,q = sections[j:j+2]
            return (q[col]-p[col])/(q[0]-p[0])
        if i == 0 or i == len(sections)-1:
            return diff(max(0,i-1))
        a,b = diff(i-1),diff(i)
        return 2*a*b/(a+b) if a*b > 0. else 0.

    n = 240
    for row, (lower, upper) in enumerate(zip(sections,sections[1:])):
        count = math.ceil((upper[0]-lower[0])/.0125)
        for j in range(0 if row == 0 else 1, count+1):
            # Monotone cubic profiles keep curved cheeks free of lathe bands.
            t = j/count
            dz = upper[0]-lower[0]
            z = lower[0]+t*dz
            w,front,back = [
                lower[c]+(upper[c]-lower[c])*fade(t)
                + dz*t*(1-t)*((1-t)*slope(row,c)-t*slope(row+1,c))
                for c in (1,2,3)]
            base = len(verts)
            for i in range(n):
                carve(math.tau*(i/n-.5), z,w,front,back)
            if base:
                for i in range(n):
                    a, b = base+i, base+(i+1)%n
                    faces.append((a-n,b-n,b,a))
    center = len(verts)
    add(0,-.665,-.95)
    faces.extend((center,(i+1)%n,i) for i in range(n))
    smooth_count = len(faces)
    highlight = None

    # Transition to broad kite and triangular crown facets. Use a fan per
    # sector to meet the dense forehead without a seam or overlapping shells.
    m = 16
    first = len(verts)
    for z, w, front, back, shift in (
            (.475,.811,-.781,.927,.5), (.715,.728,-.66,.808,0),
            (.906,.565,-.466,.633,.5), (1.026,.33,-.24,.419,0)):
        base = len(verts)
        if z == .715:
            highlight = base + m//2 - 1  # front-left junction
        for i in range(m):
            a = math.tau*((i+shift)/m-.5)
            add(w*math.sin(a),(back+front-(back-front)*math.cos(a))*.5,z)
        for i in range(m):
            a,b = base+i, base+(i+1)%m
            if base == first:
                bottom = first-1-n
                for j in range(i*n//m,(i+1)*n//m):
                    faces.append((bottom+j,bottom+(j+1)%n,a))
                faces.append((bottom+((i+1)*n//m)%n,b,a))
            else:
                p,q = a-m,b-m
                if shift:
                    faces.extend(((p,q,a),(q,b,a)))
                else:
                    faces.extend(((p,q,b),(p,b,a)))
    faces.append(tuple(range(len(verts)-m,len(verts))))
    return verts, faces, shade, smooth_count, verts[highlight]


def _smoky_quartz(tier):
    """Neutral smoke around a green volume, with hot spots in the carved orbits."""
    key = "soul_quartz_%d" % tier
    if key in I._MATS:
        return I._MATS[key]
    idx = tier-1
    m, nt, surface = I._pbr(key)
    new, link = nt.nodes.new, nt.links.new
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    tc = new('ShaderNodeTexCoord')
    local = tc.outputs['Object']  # metres, before the common turn and tilt
    noise = new('ShaderNodeTexNoise')
    link(tc.outputs['Generated'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value = 3.65
    noise.inputs['Detail'].default_value = 4.
    noise.inputs['Distortion'].default_value = .48

    def remap(value, lo, hi, start, end):
        node = new('ShaderNodeMapRange')
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True
        link(value,node.inputs[0])
        for socket, number in zip((1,2,3,4),(lo,hi,start,end)):
            node.inputs[socket].default_value = number
        return node.outputs[0]

    def falloff(position, center, inner, outer, peak):
        d = new('ShaderNodeVectorMath')
        d.operation = 'DISTANCE'
        link(position,d.inputs[0])
        d.inputs[1].default_value = center
        return remap(d.outputs['Value'],inner,outer,peak,0.)

    # The rear strip reads through the forehead and teeth. Attenuate that
    # whole lobe in rough stone, reserving sharp reflections for clear quartz.
    surface.inputs['Base Color'].default_value = (
        (.165,.145,.116,1), (.64,.62,.594,1), (.951,.966,.932,1))[idx]
    surface.inputs['Transmission Weight'].default_value = (.72,.936,1.)[idx]
    surface.inputs['IOR'].default_value = 1.548
    surface.inputs['Specular IOR Level'].default_value = (.16,.26,.43)[idx]
    rough = remap(noise.outputs['Fac'],.34,.66,
                  (.245,.066,.014)[idx],(.49,.142,.039)[idx])
    link(rough,surface.inputs['Roughness'])

    # Only the recessed portion of each orbit emits. Mirror X and discard Y
    # so the glow follows the socket walls, leaving the nose and teeth dark.
    shadow = new('ShaderNodeAttribute')
    shadow.attribute_name = 'carving_depth'
    front = new('ShaderNodeVectorMath')
    front.operation = 'MULTIPLY'
    link(local,front.inputs[0])
    front.inputs[1].default_value = (1.,0.,1.20)
    mirror = new('ShaderNodeVectorMath')
    mirror.operation = 'ABSOLUTE'
    link(front.outputs[0],mirror.inputs[0])
    eyes = falloff(mirror.outputs[0],(.00497,0.,0.),.00038,
                   (.0019,.00284,.00388)[idx],(.017,.40,2.65)[idx])
    recess = new('ShaderNodeBsdfPrincipled')
    recess.inputs['Base Color'].default_value = (.022,.022,.017,1)
    recess.inputs['Transmission Weight'].default_value = .53
    recess.inputs['Specular IOR Level'].default_value = .12
    recess.inputs['IOR'].default_value = 1.548
    recess.inputs['Roughness'].default_value = .24
    recess.inputs['Emission Color'].default_value = (
        (.56,.84,.092,1),(.29,1.,.072,1),(.215,1.,.083,1))[idx]
    link(eyes,recess.inputs['Emission Strength'])
    blend = new('ShaderNodeMixShader')
    link(shadow.outputs['Fac'],blend.inputs[0])
    link(surface.outputs[0],blend.inputs[1])
    link(recess.outputs[0],blend.inputs[2])
    link(blend.outputs[0],out.inputs['Surface'])

    # Neutral extinction over the 18–25 mm optical path. Keep green confined
    # to the luminous core instead of tinting every reflection and thin edge.
    absorption = new('ShaderNodeVolumeAbsorption')
    absorption.inputs['Color'].default_value = (.51,.495,.463,1)
    absorption.inputs['Density'].default_value = (153.,111.,34.)[idx]
    veil = new('ShaderNodeVolumePrincipled')
    veil.inputs['Color'].default_value = (.52,.51,.47,1)
    cloud = remap(noise.outputs['Fac'],.35,.64,
                  (6.,1.2,.22)[idx],(43.,8.,1.25)[idx])
    link(cloud,veil.inputs['Density'])

    # Expand the emitting volume as well as raising its radiance. A wider
    # upper-midrange patch survives the 64 px filter even where glints clip.
    core = falloff(local,(0.,-.0018,.00465),.0016,
                   (.0074,.0108,.0136)[idx],(5.,29.,84.)[idx])
    link(core,veil.inputs['Emission Strength'])
    ramp = new('ShaderNodeValToRGB')
    link(noise.outputs['Fac'],ramp.inputs[0])
    cr = ramp.color_ramp
    cr.elements[0].position = .32
    cr.elements[0].color = (.048,.162,.012,1)
    cr.elements[1].position = .68
    cr.elements[1].color = (.12,.42,.068,1)
    cr.elements.new(.48).color = (.094,.50,.041,1)
    cr.elements.new(.575).color = (.39,1.,.165,1)
    link(ramp.outputs[0],veil.inputs['Emission Color'])
    volume = new('ShaderNodeAddShader')
    link(absorption.outputs[0],volume.inputs[0])
    link(veil.outputs[0],volume.inputs[1])
    link(volume.outputs[0],out.inputs['Volume'])
    I._MATS[key] = m
    return m


def build_skull(tier):
    """One-piece carved skull in smoky quartz with buried needles of rutile."""
    verts, faces, shade, smooth_count, highlight = _skull_mesh()
    stone = I.obj("carved soul quartz",verts,faces,_smoky_quartz(tier),False)
    mesh = stone.data
    attr = mesh.attributes.new(name="carving_depth",type='FLOAT',domain='POINT')
    attr.data.foreach_set("value",shade)
    for p in mesh.polygons:
        p.use_smooth = p.index < smooth_count
    # Two irregular sprays inside the crown. Common seed keeps the first
    # needles in the same place as clarity increases and inclusions diminish.
    rng = random.Random(307)
    silk = I.glass((.74,.62,.39),.11,"skull rutile")
    for j in range((15,10,6)[tier-1]):
        s = -1 if j%2 else 1
        p = Vector((s*rng.uniform(.0027,.0061),rng.uniform(-.006,-.002),
                    rng.uniform(.0037,.0074)))
        v = Vector((-s*rng.uniform(.0009,.0038),rng.uniform(.0004,.0017),
                    rng.uniform(.0016,.0044)))
        needle = I.tube([p,p+v],[rng.uniform(.000055,.000115),.000012],5,silk,"rutile")
        needle.parent = stone
    I.place(stone,rot=(-9,0,19))
    cards((0,0,0),.017)
    if tier == 3:
        bpy.context.view_layer.update()
        # Seat the same star as the other flawless cuts on a crown junction.
        glint(stone.matrix_world @ Vector(highlight),.0022)
    print("ICON-SKULL tier=%d, closed carving, %d faces, 144 samples" % (tier,len(faces)))
    return dict(fill=.78, samples=144)


for _kind in STONES:
    for _tier in (1,2,3):
        reg("gem_%s_%d" % (_kind, _tier), "item", lambda k=_kind,t=_tier: build_gem(k,t))
for _tier in (1,2,3):
    reg("gem_skull_%d" % _tier, "item", lambda t=_tier: build_skull(t))
