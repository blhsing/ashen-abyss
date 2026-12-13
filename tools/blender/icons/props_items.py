"""Item icons: weapons (from the heroes' own weapon meshes), armour tiers, jewellery, gems, uniques."""
import bpy, math, random
from mathutils import Vector, Euler
import iconlib as I
from iconlib import R
from registry import icon, reg

EMBER = (1.0, 0.42, 0.08)
CLASS_COL = dict(greatsword=(1.0, 0.45, 0.10), staff=(0.40, 0.65, 1.0), crossbow=(0.20, 0.90, 0.75), scythe=(0.62, 0.95, 0.62),
                 club=(0.50, 0.95, 0.30), gauntlet=(1.0, 0.52, 0.12), swordshield=(1.0, 0.80, 0.35), grimoire=(0.95, 0.22, 0.38))
WPN = dict(greatsword=("hero_emberblade", False), staff=("hero_astromancer", False), crossbow=("hero_hunter", True),
           scythe=("hero_soulbinder", False), club=("hero_wildsoul", False), gauntlet=("hero_forgebody", True),
           swordshield=("hero_lampknight", True), grimoire=("hero_pactbinder", True))


# ------------------------------------------------------------------------------------------------ weapons
def finish(o, tier, col, raster=False):
    """tier finishes on the baked hero materials: 3 = bright steel, no glow; 4 = ash-forged (black, ember seams);
    5 = ember-crowned (warm metal, strong glow in the class colour)"""
    for i, m in enumerate(o.data.materials):
        if m is None:
            continue
        nm = m.name.split("_")[0]
        if raster and nm == 'emis':
            import props_markers_kit as K
            if tier == 3:
                o.data.materials[i] = I.brass(amount=.24,rough=.36,edge=.38)
            elif tier >= 4:
                c = (1,.39,.055) if tier == 4 else col
                o.data.materials[i] = K.glow(c, 1.21 if tier == 4 else 1.56)
            else:
                o.data.materials[i] = I.tint_material(m,"low_"+str(col),mul=(.15,)*3,
                                                      emit=K.lin(col),emit_strength=.44)
            continue
        if tier <= 2:
            if nm == 'emis':
                o.data.materials[i] = I.tint_material(m, "t12", emit=col, emit_strength=0.25)
            continue
        if nm == 'emis':
            e = {3: (col, 0.5), 4: (EMBER, 3.2), 5: (col, 5.0)}[tier]
            o.data.materials[i] = I.tint_material(m, "t%d" % tier, emit=e[0], emit_strength=e[1])
        elif nm == 'metal':
            if tier == 4:
                o.data.materials[i] = I.tint_material(m, "t4", mul=(0.22, 0.22, 0.26), rough_add=0.12)
            elif tier == 5:
                o.data.materials[i] = I.tint_material(m, "t5", mul=(1.25, 1.02, 0.72), rough_add=-0.08)
        elif tier == 4 and nm in ('leather', 'cloth'):
            o.data.materials[i] = I.tint_material(m, "t4", mul=(0.45, 0.42, 0.42))


def weapon_parts(kind, tier, raster=False):
    char, has_off = WPN[kind]
    part = "wpn_%d" % min(tier, 3)
    main = I.weapon(char, part)
    off = I.weapon(char, part + "_off") if has_off else None
    col = CLASS_COL[kind]
    for o in (main, off):
        if o is not None:
            finish(o, tier, col, raster)
    return main, off


WIDEN = dict(greatsword=(2.04, .87, .002), staff=(2.62, .75, .008), scythe=(1.97, .79, .008), club=(1.5, 1.0, 0.0))   # widen, length, inflate


def accent(kind,tier,main):
    """Small, asymmetric magic trails behind the two families with a shared high-tier mesh."""
    if tier < 4 or kind not in ("club","crossbow"):
        return
    import props_markers_kit as K
    L = main["length"]
    # Work in image space so an effect is always behind the object.
    center = main.matrix_world @ Vector((0,0,L*(.31 if kind=="club" else .075)))
    pitch = R(I.CAM_PITCH)
    behind = Vector((0, math.cos(pitch), -math.sin(pitch)))
    up = Vector((0,math.sin(pitch),math.cos(pitch)))
    center += behind*L
    if tier == 4:
        paths = [[(-.21,.025),(-.135,.02),(-.18,-.04),(-.085,-.075),(-.085,-.13),(.04,-.19)]]
        mat = K.glow((1,.39,.055),1.1)
    else:
        paths = []
        for a,span,r in ((-62,132,.212),(122,97,.19)):
            paths.append([(r*math.cos(R(a+span*i/20)), r*math.sin(R(a+span*i/20))) for i in range(21)])
        mat = K.glow(CLASS_COL[kind],1.25)
    for path in paths:
        points = [center+L*(Vector((x,0,0))+up*z) for x,z in path]
        widths = [L*(.001+.010*math.sin(math.pi*i/(len(path)-1))) for i in range(len(path))]
        trail = I.tube(points,widths,8,mat,"soul trail")
        trail.visible_shadow = trail.visible_diffuse = trail.visible_glossy = False


def build_weapon(kind, tier):
    main, off = weapon_parts(kind, tier, raster=True)
    if main is None:
        raise ValueError('missing hero icon mesh for %s tier %d' % (kind,tier))
    L = main.get("length", 1.0)
    if kind in WIDEN:
        w, zs, inf = WIDEN[kind]
        if inf:
            I.inflate(main, inf)
        if kind == "club" and tier > 3:
            w, zs = (1.85,.94) if tier == 4 else (2.08,.90)
        I.place(main, rot=(-8, 42, 0), scale=(w, w, zs))
    elif kind == "crossbow":
        I.inflate(main, 0.007)
        I.place(main, rot=(-14, (40,40,40,30,49)[tier-1], 0))
        if off is not None:
            bpy.data.objects.remove(off, do_unlink=True)
    elif kind == "swordshield":
        sl = off.get("length", 1.0) if off is not None else L*.65
        if off is not None:
            I.place(off, loc=(-L * 0.05, 0.06, 0), rot=(-8, -10, 0))
        k = sl * 1.3 / L
        I.place(main, loc=(sl * 0.16, -0.12, 0), rot=(-6, 38, 0), scale=(k * 1.5, k * 1.5, k))
    elif kind == "gauntlet":
        I.place(main, loc=(L * 0.40, 0, 0), rot=(-10, 14, 0))
        if off is not None:
            I.place(off, loc=(-L * 0.40, 0.06, L * 0.05), rot=(-10, -14, 0))
    elif kind == "grimoire":
        bl = off.get("length", 0.3) if off is not None else 0.3
        if off is not None:
            I.place(off, rot=(-14, -10, 0))
        k = bl * 1.45 / L
        I.place(main, loc=(bl * 0.30, -0.12, 0), rot=(-6, 44, 0), scale=(k * 1.6, k * 1.6, k))
    bpy.context.view_layer.update()
    accent(kind, tier, main)
    return dict(fill=.77, samples=56)


for _k in WPN:
    for _t in range(1, 6):
        reg("wpn_%s_%d" % (_k, _t), "item", (lambda k=_k, t=_t: build_weapon(k, t)))


# ------------------------------------------------------------------------------------------------ armour: helms
def _dark_inside(r=0.09, loc=(0, 0, 0.02), squash=(1, 1, 1.1)):
    m = I.emit((0, 0, 0), 0.0, key="void_black")
    o = I.ball(r, m, "inside", 3, squash); o.location = loc
    return o


def _rivets(n, rad, z, mat, r=0.0045, a0=0.0, a1=360.0):
    out = []
    for i in range(n):
        a = R(a0 + (a1 - a0) * (i + 0.5) / n)
        o = I.ball(r, mat, "rivet", 2); o.location = (rad * math.cos(a), rad * math.sin(a), z)
        out.append(o)
    return out


def helm_shell(mat, h=0.135, r=0.108, thick=0.004, low=-0.035):
    prof = [(0.0, h), (r * 0.35, h * 0.965), (r * 0.66, h * 0.83), (r * 0.88, h * 0.58), (r * 0.985, h * 0.26), (r, 0.0), (r * 1.01, low)]
    o = I.lathe(prof, 48, mat, "helm_shell")
    I.solid(o, thick)
    return o


@icon("helm_3")
def helm_3():
    """守望者頭盔: steel sallet with a riveted brow band, a visor with an eye slit and a low crest"""
    from props_armor import Shell, inside, steel3
    st = steel3(rough=.38, edge=.42)
    br = I.brass(amount=.39)
    parts = [helm_shell(st, thick=.007, low=.002), inside(.098,(0,0,-.006))]
    brow = Shell([(.002,.111,.116),(.009,.116,.12),(.028,.115,.118),(.035,.11,.112)])
    parts += [brow.mesh(br,56,thick=.006), brow.ring(.006,.0028,st)]
    parts += brow.rivets(.02,14,st,.004,off=.0015)
    # Project the face below the sight slit, with a folded breathing ridge.
    V = Shell([(-.129,.084,.09),(-.112,.098,.107),(-.071,.113,.127),
               (-.032,.117,.124),(-.019,.114,.119)],
              bump=lambda a,z: .022*max(0,1-abs(a)/65)**2)
    parts += [V.mesh(st,48,thick=.0065,a0=-95,a1=95),
              V.ring(-.02,.0032,br,.001,-95,95),
              V.ring(-.126,.004,st,0,-95,95),
              V.line([(0,-.12),(0,-.022)],.0032,st,.001)]
    for side in (-1,1):
        # Inset dark vent mouths with raised punched rims.
        for j in range(4):
            a = side*(15+10*j)
            z = -.099 + .006*j
            parts.append(V.line([(a,z),(a,z+.032)],.0048,br,.0003))
            parts.append(V.line([(a,z+.002),(a,z+.030)],.00345,I.leather((.009,.006,.004)),.003))
        hinge = I.cone(.017,.015,.015,br,"pivot")
        I.place(hinge,(side*.107,0,-.019),(0,side*90,0))
        parts += [hinge, I.place(I.ball(.0075,st),(side*.122,0,-.019))]
        parts.append(I.place(I.box(.007,.023,.036,st,"lug",.002),(side*.112,0,-.002)))
    tail = Shell([(-.122,.133,.165,.023),(-.087,.119,.134,.011),(.008,.109,.112)])
    parts += [tail.mesh(st,40,thick=.007,a0=87,a1=273),tail.ring(-.121,.004,br,0,87,273)]
    parts.append(I.tube([(0,-.104,.035),(0,-.092,.078),(0,-.07,.113),
                         (0,0,.139),(0,.07,.113),(0,.1,.065)],.0075,10,br,"comb"))
    g = I.group(parts); I.place(g, rot=(0, 0, 32))
    return dict(fill=0.80)


# ------------------------------------------------------------------------------------------------ armour: chests
def torso(mat, w=1.0, thick=0.005, name="torso", power=2.5):
    S = [((0, 0, 0.00), 0.150 * w, 0.108), ((0, 0, 0.09), 0.158 * w, 0.115), ((0, -0.006, 0.20), 0.186 * w, 0.132),
         ((0, -0.004, 0.30), 0.190 * w, 0.126), ((0, 0, 0.365), 0.150 * w, 0.100), ((0, 0.004, 0.40), 0.088, 0.078), ((0, 0.006, 0.425), 0.074, 0.070)]
    ax = (Vector((1, 0, 0)), Vector((0, 1, 0)))
    o = I.loft([(c, rx, ry, ax, power) for (c, rx, ry) in S], 40, mat, name)
    I.solid(o, thick)
    return o


def pauldron(mat, side=1, r=0.085, z=0.335, x=0.205, lames=3, trim=None):
    out = []
    for k in range(lames):
        s = 1.0 - 0.13 * k
        o = I.lathe([(0.0, r * 0.62), (r * 0.5, r * 0.55), (r * 0.9, r * 0.25), (r, 0.0)], 28, mat, "pauldron")
        I.solid(o, 0.004)
        o.scale = (s * 1.05, s * 0.95, s * 0.8)
        o.location = (side * (x + 0.012 * k), 0, z - 0.035 * k)
        o.rotation_euler = (0, R(side * (28 + 16 * k)), 0)
        out.append(o)
        if trim is not None and k == 0:
            t = I.torus(r * 0.99, 0.0045, trim, "ptrim", 36, 8)
            t.scale = o.scale; t.location = o.location; t.rotation_euler = o.rotation_euler
            out.append(t)
    return out


@icon("chest_4")
def chest_4():
    """灰鑄板甲: ash-forged black cuirass, layered pauldrons, ember light in the seams"""
    from props_armor import Shell, pauldron as shoulder, inside, seam, buckle, on
    ash = I.ashplate(color=(.062,.064,.075), edge=.42, rough=.415)
    edge = I.steel(amount=.36,color=(.18,.16,.14),rough=.44)
    fire = seam(1.24)
    S = Shell([(0,.148,.109),(.095,.158,.116),(.21,.187,.134,-.006),
               (.30,.191,.124,-.004),(.366,.15,.099),(.405,.086,.078),(.426,.075,.07)],
              power=2.45, bump=lambda a,z:.011*max(0,1-abs(a)/38)**2)
    parts = [S.mesh(ash,64,thick=.009), inside(.069,(0,0,.399),(1,1,.5)),
             S.ring(.425,.006,edge), S.band(.398,.422,edge,.002,.007),
             S.line([(0,.038),(0,.39)],.008,edge,.001)]
    for side in (-1,1):
        parts += shoulder(ash,side,trim=edge,thick=.008)
        path = [(side*a,z) for a,z in ((3,.073),(5,.192),(5,.274),(23,.319),(58,.344))]
        parts += [S.line(path,.008,edge,.001), S.line(path,.0036,fire,.007)]
        parts.append(S.line([(side*58,.31),(side*32,.245),(side*13,.154)],.005,edge,.001))
        for a,z in ((58,.306),(32,.245),(13,.154)):
            parts.append(I.place(I.ball(.005,edge),S.pt(side*a,z,.006)))
    for k in range(2):
        z = -.048*k
        F = Shell([(z-.058,.17+.014*k,.126+.011*k),(z,.151+.012*k,.113+.009*k)],power=2.4)
        parts += [F.mesh(ash,48,thick=.008),F.ring(z-.056,.0045,edge)]
        parts += F.rivets(z-.044,12,edge,.004,off=.001)
    parts += [S.band(.002,.041,I.leather(),.006,.006),
              on(S,buckle(edge,.043,.037,.004),0,.021,.011)]
    parts += S.rivets(.02,14,edge,.004,off=.007)
    p = S.pt(0,.246,.013)
    parts.append(I.place(I.torus(.020,.006,edge),p,(90,0,0)))
    parts.append(I.place(I.shard(.019,I.ember((1,.11,.01),1.8,78,.28),"coal",7,24),p))
    g = I.group(parts); I.place(g, rot=(0, 0, 26))
    return dict(fill=0.82)


# ------------------------------------------------------------------------------------------------ jewellery
def band(mat, Rm=0.0105, r=0.0017, flat=1.0):
    o = I.torus(Rm, r, mat, "band", 64, 12)
    o.scale = (1, 1, flat)
    return o


def claws(mat, n=4, r=0.0042, h=0.006, z=0.0, wire=0.0006):
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        p0 = Vector((r * 0.55 * math.cos(a), r * 0.55 * math.sin(a), z))
        p1 = Vector((r * math.cos(a), r * math.sin(a), z + h * 0.6))
        p2 = Vector((r * 0.72 * math.cos(a), r * 0.72 * math.sin(a), z + h))
        out.append(I.tube([p0, p1, p2], wire, 6, mat, "claw"))
    return out


def ring_pose(parts, tilt=62, yaw=28):
    """ring axis along Y would hide the band: tip it forward so the hoop reads as an ellipse with the bezel on top"""
    g = I.group(parts)
    I.place(g, rot=(tilt, 0, yaw))
    return g


@icon("ring_4")
def ring_4():
    """燼晶指環: gold hoop, claw setting, a glowing ember crystal"""
    from props_armor_jewel import wide_band
    from props_gems import jewel, cards
    gd, iron = I.gold(amount=.38, rough=.37), I.ashplate(edge=.43)
    parts = [wide_band(iron,.0105,.0032,.0023,.00054)]
    for z in (-.0031,.0031):
        parts.append(I.place(I.torus(.01145,.00063,gd), (0,0,z)))
    for j in range(19):
        a = R(-49+278*j/18)
        p = (.0121*math.cos(a),.0121*math.sin(a),0)
        parts.append(I.place(I.box(.0011,.002,.002,gd,"stud",.0002),p,(45,0,math.degrees(a))))
    bez = [I.lathe([(0,0),(.0032,0),(.0053,.0028),(.0054,.0038),(.0044,.0041),
                    (.002,.0018),(0,.0018)],32,gd,"basket")]
    bez += claws(gd,6,.00515,.0051,.0019,.00065)
    st = I.crystal(.00455,.0104,6,.39,jewel((1,.17,.014),1.78,.019,.02,.134),
                   "fire opal",base_tip=.24)
    st.location = (0,0,.00185)
    b = I.group(bez + [st])
    I.place(b,loc=(0,-.01155,0),rot=(90,0,0))
    for s in (-1,1):
        parts.append(I.tube([(s*.008,-.008,0),(s*.0054,-.0113,0),(s*.003,-.014,0)],
                            [.0015,.0025,.0016],12,gd,"shoulder"))
    I.place(I.group(parts+[b]),rot=(-55,0,27))
    cards((0,0,.08),.24)  # metal and assembly are enlarged 14x before the shot
    return dict(fill=.78,samples=112)


# Legacy point-set helpers for the other prop builders.


# ------------------------------------------------------------------------------------------------ gems
GEM_COL = dict(ruby=(0.95, 0.06, 0.05), sapphire=(0.08, 0.25, 1.0), topaz=(1.0, 0.62, 0.05), emerald=(0.05, 0.8, 0.18),
               amethyst=(0.55, 0.12, 0.95), skull=(0.85, 0.83, 0.75))


def cut_round(r=0.012, sides=8, table=0.55, crown=0.32, pav=0.78):
    pts = []
    for i in range(sides):
        a = 2 * math.pi * i / sides
        pts.append((r * table * math.cos(a), r * table * math.sin(a), r * crown))
        a2 = a + math.pi / sides
        pts.append((r * math.cos(a2), r * math.sin(a2), 0.0))
        pts.append((r * math.cos(a2), r * math.sin(a2), -r * 0.06))
    pts.append((0, 0, -r * pav))
    return pts


def cut_step(rx=0.012, ry=0.009, crown=0.3, pav=0.7, corner=0.25):
    pts = []
    for (k, z) in ((0.5, crown), (0.78, crown * 0.55), (1.0, 0.0), (1.0, -0.05), (0.62, -pav * 0.55), (0.2, -pav)):
        x, y = rx * k, ry * k; c = min(x, y) * corner * 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                pts.append((sx * (x - c), sy * y, rx * z)); pts.append((sx * x, sy * (y - c), rx * z))
    return pts
