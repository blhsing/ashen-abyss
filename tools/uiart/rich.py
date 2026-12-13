"""R • the banked sun. Geometry in x2 px. No registry mutations or Blender imports.

Keep the registry authoritative for sizes, state names, anchor points and post FX.
Large forms get dedicated castings. Smaller controls share the material palette
and retain their original silhouettes, in particular all tintable node masks.
"""
from math import cos, sin, pi, tau
import pieces as pc
from styles import Style, corners


def leaf(k, F, controls, width, z, mat='trim'):
    spine = k.bez(*controls, n=20)
    # The shoulder sits towards the root. Leave a finite edge at both tips.
    widths = [.32 + width * sin(pi*i/19)**.78 * (1.3 - .7*i/19) for i in range(20)]
    k.ribbon([F(p) for p in spine], widths, mat, z, min(4.5, width*.8))


def scroll(k, F, x, y, radius, z, hand=1, mat='bronze'):
    path = k.spiral(x, y, radius, .18*radius, -hand*pi/2, hand*1.65*pi, 36)
    k.tube([F(p) for p in path], radius*.21, mat, z=z, taper='out')


def sprout(k, F, x, y, length, width, z):
    """One asymmetrical spray of three flame leaves on a bent stalk."""
    def local(p):
        return F((x + length*p[0], y + width*p[1]))
    stem = k.bez((0, .12), (.31, -.96), (.63, .92), (1, -.24))
    k.tube([local(p) for p in stem], width*.18, 'bronze', z=z, taper='out')
    leaf(k, local, ((.03, .04), (.22, -.73), (.41, -.88), (.67, -.46)), width*.32, z+.2)
    leaf(k, local, ((.26, -.24), (.42, .40), (.48, .88), (.79, .65)), width*.28, z+.5, 'bronze')
    leaf(k, local, ((.51, .04), (.72, .30), (.84, .27), (1, -.30)), width*.26, z+.4)


def setting(k, x, y, r, z, stone='stone'):
    """Octagonal collet. Iron seat, burnished bezel, cut stone and four bent claws."""
    def octagon(s):
        return k.ngon(x, y, s*r, 8, pi/8)
    k.plate(octagon(1.72), z-2, z+2, .19*r, 'bar')
    k.solid(octagon(1.38), [(0,z+1), (.13*r,z+3.6), (.28*r,z+3.6),
                           (.4*r,z+2)], 'trim', cap=False, name='collet')
    k.gem(octagon(1.03), .54*r, stone, z=z+2, table=.52, girdle=.10*r)
    for a in (pi/4, 3*pi/4, 5*pi/4, 7*pi/4):
        k.tube([(x+r*t*cos(a), y+r*t*sin(a), z+dz)
                for t, dz in ((1.49,1), (1.24,3.9), (.91,4.4))],
               .15*r, 'bronze', taper=[1,1,.75])


def pin(k, p, r, z, mat='trim'):
    x, y = p
    k.plate(k.ngon(x,y,r*1.38,8,pi/8), z-1.6, z+.7, .65, 'bar')
    k.dome(x, y, r, r*.63, mat, z=z+.6, seg=14, rings=4)


class StyleR(Style):
    key = 'R'
    title = 'Banked sun • black iron and aged brass'
    slot_cut = 12
    btn_cut = 10
    sub_bar = [(0,0),(0,5),(2,7),(5,7),(7,3),(11,3),(13,6),(15,6),(18,0)]
    sub_inlay = (7.3,3.2,3,1.6)
    tip_bar = [(0,0),(0,4),(2,6.5),(5,6.5),(7,3),(10.5,3),(12,6),(14,6),(16,0)]
    tip_inlay = (7.3,2.9,3,1.5)

    def mats(self, k):
        M = k.MATS
        scan = 'Metal038'
        try:
            for channel in ('rough', 'disp'):
                k.scan(scan, channel)
        except OSError:
            print('UIART R: Metal038 incomplete, using hammered procedural metal')
            scan = None

        def metal(role, base, edge, rough, wear, **kw):
            M[role] = k.mat_metal('R_'+role, base, rough=rough, edge=edge,
                                  edge_amt=wear, scan_set=scan, **kw)

        metal('bar', (.030,.029,.032), (.42,.38,.32), (.38,.60), .65,
              metal=.89, soot=.78, hammer=.74, bump=.8)
        metal('plate', (.053,.049,.047), (.54,.48,.38), (.33,.54), .78,
              metal=.88, soot=.75, hammer=.61, bump=.76)
        metal('stud', (.11,.10,.09), (.64,.57,.46), (.29,.51), .72,
              hammer=.25, bump=.55)
        metal('bronze', (.26,.123,.046), (.61,.36,.14), (.39,.64), .62,
              patina=(.022,.043,.034), patina_amt=.33, soot=.55, hammer=.42, bump=.65)
        metal('trim', (.62,.339,.096), (.94,.70,.33), (.27,.48), .61,
              patina=(.063,.056,.025), patina_amt=.26, soot=.45, hammer=.24, bump=.5)
        metal('trim_off', (.118,.079,.048), (.32,.217,.115), (.44,.69), .38,
              soot=.62, hammer=.23, bump=.45)
        for role, base in [('face',(.029,.024,.022)), ('face_hi',(.058,.038,.023)),
                           ('face_on',(.084,.033,.012)), ('face_dn',(.013,.012,.013)),
                           ('face_off',(.018,.017,.017))]:
            metal(role, base, (.32,.25,.17), (.55,.76), .40, hammer=.26,
                  metal=.32, spec=.16, bump=.37)
        M['stone'] = k.mat_ember('R_coal', strength=3.1, color=(1,.27,.036))
        M['trim_hi'] = k.mat_glow('R_gold', (1,.57,.19), .81)
        M['ember_lit'] = k.mat_glow('R_ember', (1,.255,.032), .97)
        M['floor'] = k.mat_field('R_hide', (.0035,.0028,.0026), rough=.94,
                                 scan_set='Leather014', spec=.033, bump=.32)

    def build(self, k, m):
        name = m['name']
        fn = MODELS.get(name)
        if fn:
            fn(k, self, m)
            if name not in ('plaque', 'hud_plate', 'boss_frame'):
                k.catcher()
        else:
            m['fn'](k, self, m)

    def sprig(self, k, F, u0, vm, ln, z):
        sprout(k, F, u0, vm, ln, min(11, ln*.12), z)

    def corner(self, k, T, bar_w, heavy=True, idx=0):
        # Shared thin corner shoe for cards, tooltip and panels.
        cap = [(0,0),(26,0),(34,6),(22,13),(15,15),(13,22),(6,34),(0,26)]
        k.plate(T(cap), 4, 9, 2, 'plate')
        pin(k, T((8,8)), 3.6, 9)
        for swap in (False, True):
            def F(p):
                return T((p[1],p[0]) if swap else p)
            leaf(k, F, ((13,9),(18,4),(23,4),(30,6)), 2.6, 9.1)

    def slot_inner(self, k, m):
        return k.offset(k.chamfer_rect(*pc.box(m), self.slot_cut), 7.7)


# Window. Spend 10 of the 28 padding pixels on metal, leaving a 48 px
# reveal inside the logical box. No grow or change to the 208 px caps.
MOULDING = [(0,0),(0,9),(3,13),(8,13),(10,11),(13.5,5),(37.5,5),
            (40,10),(43,10),(45,6),(52,6),(54,9),(56,7),(58,0)]


def corner_cast(k, T):
    # Curved re-entrant scallops meet a short central cusp. Limit the
    # diagonal to v < 66 in casting space (56 from the logical edge).
    arm = [(0,0),(132,0),(147,9),(158,26),(141,42)]
    arm += k.bez((126,45),(115,47),(106,63),(85,52), n=9)
    arm += k.bez((80,50),(71,47),(64,55),(64,64), n=6)
    outline = arm + [(v,u) for u,v in arm[-2:0:-1]]
    k.solid(T(outline), [(0,7),(0,15),(2.7,18),(5,18),(7,15.5)], 'plate', name='spandrel')
    for swap in (False, True):
        def F(p):
            return T((p[1],p[0]) if swap else p)
        # Strap turns down over the lip and buries the cut ends of the braid.
        shoe = [(116,2),(134,2),(161,25),(137,48),(119,51),(132,26)]
        k.plate([F(p) for p in shoe], 9, 20, 2.8, 'bar')
        k.tube([F(p) for p in [(127,5),(144,25),(128,46)]], 2.3, 'bronze', z=20)
        pin(k, F((143,25)), 4, 21)
        # A narrow chase follows the shoulder to the seam under the strap.
        k.tube([F(p) for p in k.bez((36,7),(74,7),(99,11),(126,7))],
               1.65, 'bronze', z=17.4, taper='both')
        sprout(k, F, 46, 23, 83, 14, 16)
        scroll(k, F, 94, 40, 10, 17, mat='stud')
        k.tube([F(p) for p in k.bez((49,42),(69,30),(78,32),(94,30))],
               2.1, 'stud', z=17, taper='in')
    k.plate(T(k.rhombus(31,31,31,31)), 15, 20, 3, 'plate')
    setting(k, *T((31,31)), 12.8, 20)
    pin(k, T((56,56)), 3.7, 17, 'bronze')


def window(k, S, m):
    p = m['pad'] - 10
    w, h = m['w'], m['h']
    R = k.rect(p,p,w-p,h-p)
    k.solid(R, MOULDING, 'bar', cap=False, name='cavetto')
    pc.hair(k, R, 40, 10, 'bronze', w=3, h=1.3)
    for T in corners(p,p,w-p,h-p):
        corner_cast(k, T)
    # Four 64 px cycles per source tile. Lower the contrast of the
    # long runs with oxidised wire and blued iron instead of hot gold.
    beads, eyes = [], []
    for vertical, length, start in [(False,w,m['ml']), (True,h,m['mt'])]:
        for sign in (-1,1):
            def point(t, d):
                far = w if vertical else h
                v = p+d if sign == 1 else far-p-d
                return (v,t) if vertical else (t,v)
            lo = p+118
            for strand, mat in [(1,'bronze'), (-1,'trim_off')]:
                wire = []
                for t in range(lo,length-lo+1,2):
                    a = (t-start)*tau/64
                    wire.append((*point(t,25.5 + strand*7.4*sin(a)), 8.9 + strand*2.45*cos(a)))
                k.tube(wire, 2.15, mat, res=2)
            for t in pc.edge_marks(m, lo, length-lo, start, 256, 32):
                eyes.append(point(t,25.5))
            for t in pc.edge_marks(m, p+62, length-p-62, start, 256, 16):
                beads.append(point(t,48.5))
    k.multi_dome(eyes, 3.8, 4.1, 'trim', 5)
    k.multi_dome(beads, 3.2, 2.9, 'stud', 6)


def crest(k, S, m):
    x, y = m['anchor']
    small = m['name'] == 'crest_small'
    y += 9 if small else 0
    scale = .51 if small else 1
    for side in (-1,1):
        def F(p):
            return (x+side*p[0]*scale, y+p[1]*scale)
        reach = 182 if small else 239
        wing = [(22,0),(76,-4),(107,6),(reach-25,6),(reach,22),
                (reach-36,39),(101,39),(73,47),(35,41)]
        k.solid([F(p) for p in wing], [(0,0),(0,10),(2*scale,13),
                                      (5*scale,13),(7*scale,11)], 'plate', name='mantle')
        sprout(k, F, 53, 22, reach-84, 14, 12)
        pin(k, F((reach-25,22)), 5*scale, 12)
    # Shorter on the vertical axis. No ray or pendant below the window's inner lip.
    for i in range(1,12):
        a = -i*pi/12
        r = (1.0 if i%2 == 0 else .79)*scale
        root = (x+36*scale*cos(a),y+36*scale*sin(a))
        tip = (x+153*r*cos(a),y+81*r*sin(a))
        dx,dy = -sin(a)*8*scale, cos(a)*8*scale
        k.gem([(root[0]+dx,root[1]+dy),tip,(root[0]-dx,root[1]-dy)],
              5, 'bronze' if i%2 else 'plate', z=5, table=.19)
    k.solid(k.ngon(x,y,49*scale,64), [(0,0),(0,14),(4*scale,18),
            (9*scale,18),(12*scale,14)], 'plate', name='eclipse')
    k.tube(k.ngon(x,y,39*scale,64), 2.25*scale, 'trim', z=17, cyclic=True)
    k.multi_dome(k.ngon(x,y,32*scale,16), 2.6*scale, 2, 'bronze', 14)
    setting(k, x, y, 16*scale, 15)


def modal(k, S, m):
    out = k.rect(*pc.box(m))
    k.solid(out, [(0,0),(0,7),(3,10),(7,10),(10,4),(21,4),
                  (24,10),(29,10),(34,0)], 'bar', cap=False)
    pc.hair(k,out,13,4,'bronze',w=5,h=2.8)
    for T in corners(*pc.box(m)):
        k.plate(T([(0,0),(36,0),(50,15),(32,29),(29,32),(15,50),(0,36)]),
                7,13,3,'plate')
        setting(k,*T((17,17)),7.7,13)
        for p in ((38,14),(14,38)):
            pin(k,T(p),3.3,13)


def well(k, S, m):
    out = k.rect(*pc.box(m))
    k.solid(out, [(0,0),(0,3),(2,5),(5,5),(7,2),(10,0)], 'bar', cap=False)
    pc.hair(k, out, 6, 2.3, 'bronze', w=2.6)
    for T in corners(*pc.box(m)):
        pin(k,T((6,6)),3.2,5,'stud')


def cartouche(k, S, m):
    """Title, banner and menu variants. Entire scroll and stone inside each end cap."""
    x0,y0,x1,y1 = pc.box(m)
    name = m['name']
    hot = name.endswith('hover')
    menu = name.startswith('menu')
    cy, half = m['h']/2, (y1-y0)/2
    reach = m['ml']-x0-m['blend']-2
    out = pc.spear(x0,x1,cy,half,.53*reach)
    k.solid(out, [(0,0),(0,6),(2.6,9),(6,9),(8,6),(11,4)], 'plate', cap=False)
    k.floor(k.offset(out,10.5), 'face_hi' if hot else ('face' if menu else 'face_dn'), z=4)
    pc.hair(k,out,9,5.6,'trim_hi' if hot else 'trim',w=2.8)
    for side,x in ((1,x0),(-1,x1)):
        def F(p):
            return (x+side*p[0], cy+p[1])
        end = [(0,0),(.55,-.85),(.98,-.70),(.75,-.4),(.96,0),
               (.75,.4),(.98,.70),(.55,.85)]
        k.plate([F((u*reach,v*half)) for u,v in end], 4,11,2.6,'bar')
        for hand in (1,-1):
            scroll(k,F,.62*reach,hand*.45*half, .19*min(reach,half),12.3,hand)
            leaf(k,F,((.2*reach,0),(.26*reach,hand*half*.22),
                      (.35*reach,hand*half*.48),(.56*reach,hand*half*.69)),
                 .087*reach,11.2)
        setting(k,*F((.54*reach,0)), .16*reach,12,'stone' if hot or not menu else 'bronze')


def button(k, S, m):
    name = m['name']
    tab = name.startswith('tab')
    hot = name.endswith(('hover','_on'))
    off = name.endswith('disabled')
    x0,y0,x1,y1 = pc.box(m)
    out = pc.tab_outline(m,10) if tab else k.chamfer_rect(*pc.box(m), S.btn_cut)
    z = 2.3 if name == 'btn_pressed' else 4.8
    face = {'btn_pressed':'face_dn','btn_disabled':'face_off','tab':'face_dn',
            'tab_on':'face_on'}.get(name, 'face_hi' if hot else 'face')
    k.solid(out, [(0,0),(0,5),(2.3,7.3),(5.5,7.3),(8,z)], 'trim_off' if off else 'bar', cap=False)
    k.floor(k.offset(out,7.8),face,z=z)
    pc.hair(k,out,8,z,'trim_hi' if hot else ('trim_off' if off or tab else 'bronze'),w=2.7)
    for i,T in enumerate(corners(x0,y0,x1,y1)):
        if tab and i in (0,1):
            k.plate(T([(11,-6),(21,-6),(21,10),(16,15),(11,10)]),4,9,1.6,'plate')
            pin(k,T((16,7)),2.7,9)
        elif not tab:
            pin(k,T((9,9)),3,6,'trim_off' if off else 'stud')
    if hot:
        k.tube([(x0+13,y1-3.7),(x0+24,y1-3.7),(x1-24,y1-3.7),(x1-13,y1-3.7)],
               1.65,'ember_lit',z=7.2,taper=[.2,1,1,.2])


def close(k, S, m):
    hot = m['name'] == 'close_hover'
    z = 3 if m['name'] == 'close_pressed' else 6
    k.solid(k.ngon(44,44,36,56), [(0,0),(0,6),(3,9),(7,9),(10,z)], 'plate', cap=False)
    k.floor(k.ngon(44,44,27,56),'face_on' if hot else 'face_dn',z=z)
    k.tube(k.ngon(44,44,29,56),1.65,'trim_hi' if hot else 'bronze',z=9,cyclic=True)
    for p in k.ngon(44,44,31.5,4):
        pin(k,p,2.5,9,'stud')
    for sign in (-1,1):
        poly = k.xf(k.chamfer_rect(-21,-3.4,21,3.4,2), dx=44,dy=44,rot=sign*pi/4)
        k.plate(poly,z-.6,z+2.6+.25*sign,1.45,'trim_hi' if hot else 'trim')


def scroll_bar(k, S, m):
    track = m['name'] == 'scroll_track'
    hot = m['name'].endswith('hover')
    h = m['h']
    out = k.chamfer_rect(2,1,22,h-1,5)
    k.solid(out, [(0,0),(0,3),(2,5),(3.5,5),(5,2)],'bar',cap=False)
    k.floor(k.offset(out,4.8),'floor' if track else ('trim' if hot else 'bronze'),z=2)
    if not track:
        k.tube([(12,7),(12,h-7)],1.9,'ember_lit' if hot else 'trim',z=2.6)
        for y in (7,h-7):
            k.dome(12,y,3,2,'stone',z=3)


def slot(k, S, m):
    skill = m['name'].startswith('skill')
    pressed = m['name'].endswith('pressed')
    out = k.chamfer_rect(*pc.box(m),13 if skill else S.slot_cut)
    # Both enamel overlays sit down in the same 7.5..11.5 channel.
    k.solid(out, [(0,0),(0,5),(2,7),(5,7),(7.5,3),(11.5,3),
                  (13,5),(14.4,5),(16,1.5)], 'bar', cap=False, name='rebate')
    k.floor(k.offset(out,15.8),'floor',z=1.5)
    pc.hair(k,out,7.8,3,'ember_lit' if pressed else ('trim' if skill else 'trim_off'),w=3.3)
    for T in corners(*pc.box(m)):
        k.plate(T([(1,14),(14,1),(24,1),(16,6),(6,16),(1,24)]),4,8,1.5,'plate')
        k.dome(*T((9,9)),2.9,2.1,'trim' if skill else 'bronze',z=8)


def separator(k, S, m):
    x0,y0,x1,y1 = pc.box(m)
    y = m['h']/2
    k.tube([(x0+3,y),(x1-3,y)],1.4,'bronze',z=1.7)
    for x,side in ((x0,1),(x1,-1)):
        if m['name']=='header_line' and side<0:
            continue
        def F(p):
            return (x+side*p[0],y+p[1])
        r = 5.7 if m['name']=='header_line' else 3.8
        k.gem(k.rhombus(*F((8,0)),r*1.24,r),3.5,'trim',z=2)
        leaf(k,F,((13,0),(18,-4),(22,-1),(29,0)),2.1,2.7)


def rosette(k, S, m):
    cx,cy = m['anchor']
    large = m['name']=='title_rule'
    size = 1 if large else .55
    for hand in (-1,1):
        def F(p):
            return (cx+hand*p[0]*size,cy+p[1]*size)
        k.tube([F((17,0)),F((115,0)),F((548 if large else 169,0))],
               2 if large else 1.5,'bronze',z=2,taper=[1,.8,.1])
        sprout(k,F,25,0,128,15,3)
    for i in range(8):
        a = i*pi/4
        k.gem(k.xf(k.rhombus(size*21,0,10*size,6*size),dx=cx,dy=cy,rot=a),
              3.6,'bronze',z=3)
    setting(k,cx,cy,size*11,6)


def dial(k, S, m):
    """Fit the same glass and map discs as A. The one globe asset serves both sides."""
    globe = m['name']=='globe_rim'
    c = m['w']/2
    inner = 142 if globe else 210
    r = inner+36
    pc.ring(k,c,c,r,[(0,0),(0,8),(3,12),(8,12),(10,6),(23,6),(26,13),
                     (30,13),(33,8),(36,0)], 'bar', n=160)
    k.tube(k.ngon(c,c,r-26,160),1.9,'trim',z=12,cyclic=True)
    def polar(a, radius):
        return (c+radius*cos(a), c+radius*sin(a))
    if globe:
        # Linked ovals are sunk into the annulus. Quarter-turn saddles hide the joints.
        for i in range(48):
            a = i*tau/48
            chain = [(*polar(a+.079*cos(t),r-16.5+4.9*sin(t)),9+1.7*cos(t))
                     for t in (j*tau/28 for j in range(28))]
            k.tube(chain,1.75,'bronze',cyclic=True,res=2)
        for side in (-1,1):
            # Curved flame wings forged around the outside of the bowl.
            def F(p):
                a = p[0]
                return (c+side*(r+p[1])*cos(a), c+(r+p[1])*sin(a))
            for i,(a,b,h) in enumerate(((.53,-.92,29),(.87,-.37,37),(1.29,.44,32))):
                t = a-b
                controls = ((a,-4),(a-t*.31,h*.75),(b+t*.23,h*.25),(b,h))
                leaf(k,F,controls,11-i,5+i*2,'plate')
                leaf(k,F,controls,3.6,9.4+i*2,'bronze')
            # Split tips and a short inward curl above the two side lugs.
            leaf(k,F,((-.10,10),(-.35,25),(-.46,4),(-.69,11)),6.1,11,'plate')
            def local(p):
                return F((.53 + p[0]/181, 12 + p[1]))
            scroll(k,local,0,0,11,14,side,'bronze')
    else:
        # Compass scale. Suppress the graduations under the four clamps.
        for i in range(64):
            if i%16 == 0:
                continue
            a = i*tau/64
            major = i%4 == 0
            k.tube([polar(a,r-11),polar(a,r-(22 if major else 17))],
                   1.95 if major else 1.4,'trim' if major else 'stud',z=7)
        k.multi_dome(k.ngon(c,c,r-5,8,pi/8),3,2.5,'bronze',12)
    for i in range(4):
        a = -pi/2+i*pi/2
        reach = 28 if i==0 else 16
        def F(p):
            u,v = p
            return (c+u*cos(a)-v*sin(a),c+u*sin(a)+v*cos(a))
        clasp = [(inner,0),(inner+12,-16),(r-3,-18),(r+reach,0),
                 (r-3,18),(inner+12,16)]
        k.solid([F(p) for p in clasp],[(0,6),(0,14),(3,17),(6,17),(8,15)],'plate')
        if i == 0:
            setting(k,*F((r-10,0)),9.6,16)
        else:
            pin(k,F((r-14,0)),6,16)
        for side in (-1,1):
            k.gem([F((r-8,side*14)), F((r+reach*.62,side*25)),
                   F((r-15,side*29))],5,'bronze',z=12)


def hud(k, S, m):
    # Keep the repeated middle entirely clear of medallions and end caps.
    pc.hud_plate(k,S,m)
    for T in corners(*pc.box(m)):
        k.plate(T([(0,12),(12,0),(62,0),(46,9),(19,10),(10,17),(0,17)]),
                6,13,2,'plate')
        pin(k,T((12,9)),4.3,13)
        leaf(k,T,((20,5),(32,1),(37,9),(52,3)),2.7,13)


def boss(k, S, m):
    pc.boss_frame(k,S,m)
    for T in corners(*pc.box(m)):
        # Paired sprigs grow out of the end shields along the upper and lower rails.
        leaf(k,T,((45,7),(62,1),(67,16),(102,7)),4.3,10,'bronze')
        leaf(k,T,((72,9),(86,4),(95,6),(110,3)),2.8,11,'trim')
        pin(k,T((40,10)),3.8,15,'stud')


def xp(k, S, m):
    x0,y0,x1,y1 = pc.box(m)
    y = m['h']/2
    out = pc.spear(x0,x1,y,14,14)
    k.solid(out,[(0,0),(0,4),(1.7,6),(3,6),(4,3),(6.6,1)],'bar',cap=False)
    pc.hair(k,out,3.8,3.3,'bronze',w=2.5)
    for x in (x0+16,x1-16):
        k.plate(k.rhombus(x,y,13,12),3,7,2,'plate')
        pin(k,(x,y),4.4,7)
    for x in pc.edge_marks(m,x0+40,x1-40,m['ml'],m['px'],m['px']):
        for v in (y0,y1):
            k.gem(k.rhombus(x,v,4,5),3,'trim',z=5)


def plaque(k, S, m):
    pc.plaque(k,S,m)
    for T in corners(*pc.box(m)):
        pin(k,T((8,8)),2.9,6,'bronze')


def tracker(k, S, m):
    pc.tracker(k,S,m)
    for T in corners(*pc.box(m)):
        pin(k,T((4,4)),3,4)
        leaf(k,T,((8,2),(13,0),(17,6),(24,2)),2.2,4)


# Keys here only select relief builders. No replacement entries in PIECES.
MODELS = {
    'hud_plate': hud, 'window': window, 'crest': crest, 'crest_small': crest, 'modal': modal,
    'well': well, 'nameplate': cartouche, 'banner': cartouche, 'plaque': plaque,
    'menu_plate': cartouche, 'menu_plate_hover': cartouche,
    'boss_frame': boss, 'globe_rim': dial, 'minimap_ring': dial, 'xp_frame': xp, 'tracker': tracker,
    'rule': separator, 'header_line': separator, 'rule_gem': rosette, 'title_rule': rosette,
    **dict.fromkeys(('btn','btn_hover','btn_pressed','btn_disabled','tab','tab_hover','tab_on'),button),
    **dict.fromkeys(('close','close_hover','close_pressed'),close),
    **dict.fromkeys(('scroll_track','scroll_grab','scroll_grab_hover'),scroll_bar),
    **dict.fromkeys(('slot','skill_slot','skill_slot_pressed'),slot),
}
