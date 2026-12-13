"""UAL choreography. Metres, Z up, +X anatomical left, -Y forward, degrees.
The solver is independent of bpy so FK and contact tests can run with ordinary NumPy.
"""
import json
import struct
import numpy as np
from math import cos, sin, pi, radians, sqrt

FPS = 30
I = np.eye(3)
X, Y, Z = I
F = -Y
v = lambda *a: np.array(a, dtype=float)
norm = np.linalg.norm


def unit(x):
    return x / max(1e-10, norm(x))


def turn(axis, degrees):
    x, y, z = unit(axis)
    skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    a = radians(degrees)
    return I + sin(a)*skew + (1-cos(a))*(skew @ skew)


def rot(q):
    x, y, z, w = unit(q)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y)],
                     [2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x)],
                     [2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)]])


def axes(z, x):
    z = unit(z)
    y = unit(np.cross(z, x))
    return np.column_stack((np.cross(y, z), y, z))


class Rig:
    """Read uncompressed Blender GLB tracks in their original joint frames."""
    def __init__(self, path):
        with open(path, 'rb') as f:
            magic, ver, size, length, kind = struct.unpack('<4s4I', f.read(20))
            assert magic == b'glTF' and ver == 2
            doc = self.doc = json.loads(f.read(length))
            f.read(8)
            self.bin = f.read()
        nodes = doc['nodes']
        self.parent, self.offset, self.local = {}, {}, {}
        self.p, self.r = {}, {}
        def visit(i, parent, pos, basis):
            node = nodes[i]
            n = node['name']
            self.parent[n] = parent
            d = self.offset[n] = np.array(node.get('translation', (0, 0, 0)))
            r = self.local[n] = rot(node.get('rotation', (0, 0, 0, 1)))
            self.p[n] = pos + basis @ d
            self.r[n] = basis @ r
            for j in node.get('children', []):
                visit(j, n, self.p[n], self.r[n])
        visit(next(i for i, n in enumerate(nodes) if n['name']=='root'),
              None, v(0,0,0), turn(X,90))
        assert len(self.p) == 65 and norm(self.r['root']-I) < 1e-5
        self.anim = {a['name']: a for a in doc['animations']}

    def acc(self, i):
        a = self.doc['accessors'][i]
        b = self.doc['bufferViews'][a['bufferView']]
        assert a['componentType']==5126 and 'byteStride' not in b
        d = {'SCALAR':1, 'VEC3':3, 'VEC4':4}[a['type']]
        return np.frombuffer(self.bin, '<f4', d*a['count'],
                             b.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,d)

    def tracks(self, clip):
        a = self.anim[clip]
        for c in a['channels']:
            t = c['target']
            s = a['samplers'][c['sampler']]
            yield (self.doc['nodes'][t['node']]['name'], t['path'],
                   self.acc(s['input'])[:,0]*FPS, self.acc(s['output']))


    def prepare_hands(self):
        self.curl = {}
        n = int(round(float(next(self.tracks('Sword_Idle'))[2][-1])))
        self.sword = next(sample_export(self,'Sword_Idle',n))
        for n, path, t, q in self.tracks('Punch_Jab'):
            if path == 'rotation' and n.startswith(('thumb','index','middle','ring','pinky')):
                # Rest-relative joint deltas, no forearm or hand motion copied.
                a = rot(q[0]) @ self.local[n].T
                c = (np.trace(a)-1)*.5
                self.curl[n] = (v(a[2,1]-a[1,2],a[0,2]-a[2,0],a[1,0]-a[0,1]),
                                np.degrees(np.arccos(np.clip(c,-1,1))))


# Intervals, velocity vector, contact intervals per step. The last key closes the loop.
CLIPS = {
    'Walk_Bwd_Loop': (34, 1.12*Y, 19),
    'Jog_Bwd_Loop': (22, 2.65*Y, 9),
    'Strafe_L_Walk_Loop': (20, .90*X, 11),
    'Strafe_R_Walk_Loop': (20, -.90*X, 11),
    'Strafe_L_Jog_Loop': (16, 1.85*X, 6),
    'Strafe_R_Jog_Loop': (16, -1.85*X, 6),
    'Jog_Slow_Loop': (22, 3.0*F, 8),
    'Bow_Idle_Loop': (96, 0*X, 0),
    'Bow_Attack': (28, 0*X, 0),
    'Bow_Draw': (26, 0*X, 0),
    'Bow_Aim_Loop': (60, 0*X, 0),
    'Bow_Shoot': (23, 0*X, 0),
    'Staff2H_Idle_Loop': (102, 0*X, 0),
    'Staff2H_Cast': (32, 0*X, 0),
    'Staff2H_Jog_Loop': (22, 3.0*F, 8),
    'TwoHand_Swing_A': (33, 0*X, 0),
    'TwoHand_Swing_B': (30, 0*X, 0),
    'LeftHand_Swing': (21, 0*X, 0),
    'TwoHand_Idle_Loop': (90, 0*X, 0),
    'TwoHand_Jog_Loop': (22, 3.0*F, 8),
}
CONTACT = {'TwoHand_Swing_A':17, 'TwoHand_Swing_B':15, 'LeftHand_Swing':10}
RELEASE = {'Bow_Attack': 14, 'Bow_Shoot': 3, 'Staff2H_Cast': 14}
SIDES = ((1,'l'),(-1,'r'))


def smooth(x):
    x = min(1., max(0., x))
    return x*x*(3-2*x)


def curve(f, keys):
    """Hermite breakdowns with shape-preserving tangents and eased ends."""
    if f <= keys[0][0]:
        return v(*keys[0][1:])
    if f >= keys[-1][0]:
        return v(*keys[-1][1:])
    a = np.array(keys, float)
    i = next(j for j in range(len(a)-1) if f <= a[j+1,0])
    dt = np.diff(a[:,0])
    slope = np.diff(a[:,1:],axis=0)/dt[:,None]
    def tangent(j):
        if j in (0,len(a)-1):
            return 0
        b,c = slope[j-1],slope[j]
        return np.where(b*c > 0, 2*b*c/np.where(b+c==0,1,b+c), 0)
    u = (f-a[i,0])/dt[i]
    return ((1-smooth(u))*a[i,1:] + smooth(u)*a[i+1,1:] +
            dt[i]*u*(1-u)*((1-u)*tangent(i)-u*tangent(i+1)))


def phase(name, f, side):
    n, vel, d = CLIPS[name]
    lead = -1 if vel[0]<0 else 1
    return (f - (0 if side==lead else n//2)) % n


# Unload, travel, plant for the strike, unload again and recover to guard.
# Lift-off and touchdown keys themselves still belong to the planted foot.
STEPS = {'TwoHand_Swing_A':(9,15,24,31,.135),
         'TwoHand_Swing_B':(7,13,22,28,.115)}


def step(name,f):
    a,b,c,d,length = STEPS[name]
    u = min(1.,max(0.,(f-a)/(b-a)))
    v = min(1.,max(0.,(f-c)/(d-c)))
    return length*(smooth(u)-smooth(v)), .055*sin(pi*u)**2+.043*sin(pi*v)**2


def planted(name,f,s):
    d = CLIPS[name][2]
    if name in STEPS and s==1:
        a,b,c,e,_ = STEPS[name]
        return not (a<f<b or c<f<e)
    return not d or phase(name,f,s)<=d


def foot(g, name, f, s, k):
    n, vel, d = CLIPS[name]
    t = phase(name,f,s)
    side, back, jog = bool(vel[0]), vel[1]>0, d<11
    yaw = s*(7 if side else 5)
    width = (.273 if jog else .234) if side else (.114 if back else .083)
    pos = v(s*width,.035 + (.041*s*np.sign(vel[0]) if side else 0),0)
    if not d:
        bow = name.startswith('Bow')
        yaw = (6 if s==1 else -33) if bow else s*14
        pos = v(s*(.208 if bow else .181),.036-s*(.129 if bow else .088),0)
        if name in STEPS and s==1:
            travel,lift = step(name,f)
            pos += F*travel+lift*Z
        pitch = 0
    else:
        # Roll about heel or ball, then articulate the toes back to the floor.
        land, leave = ((13,17) if jog else (7,10)) if side else (
            ((23,-6) if jog else (18,-9)) if back else (-7,32))
        if t <= d:
            u = t/d
            pos += vel*(d/2-t)/FPS
            pitch = land*(1-smooth(u/.39)) + leave*smooth((u-.58)/.42)
        else:
            u = (t-d)/(n-d)
            # Match -ground velocity at both ends of flight.
            pos += vel/FPS*(d*(smooth(u)-.5) - (n-d)*u*(1-u)*(1-2*u)*np.exp(-14*u*(1-u)))
            if side:
                lift = (.078 if jog else .047)*sin(pi*u)**2
                pos += F*(.049 if jog else .032)*sin(pi*u)**2
                pitch = curve(u,[(0,leave),(.33,17 if jog else 10),(.77,0),(1,land)])[0]
            elif back:
                lift = (.151 if jog else .076)*sin(pi*u)**2*(1+.18*sin(2*pi*u))
                pos += X*s*.036*sin(pi*u)**2
                pitch = curve(u,[(0,leave),(.3,4),(.7,31 if jog else 22),(1,land)])[0]
            else:
                lift = .178*sin(pi*u)**2*(1+.22*sin(2*pi*u))
                pos += X*s*.031*sin(pi*u)**2
                pitch = curve(u,[(0,leave),(.28,49),(.64,11),(.91,-10),(1,land)])[0]
            lift += (.011 if jog else .005)*sin(2*pi*u)**2
            pos += lift*Z
    flat = turn(Z,yaw)
    r = flat @ turn(X,pitch)
    ankle = g.p['foot_'+k]
    pivot = g.p['ball_'+k]-ankle if pitch>=0 else v(0,.038,-ankle[2])
    target = pos + ankle[2]*Z + (flat-r) @ pivot
    ground = min(smooth(min(t-d,n-t)/3.6),lift/.088) if d and t>d else 0
    toe = flat @ turn(X,min(pitch,0)+max(pitch,0)*ground)
    return target,r,toe


def grip(s, staff=False):
    # GearGrips.Hand / Staff in the original hand joint's frame.
    a = axes(v(.04*s,.17,.99),Y)
    if staff:
        a = a @ turn(Y,-46) @ turn(X,30)
    return v(.031*s,.103,-.004), a


class Pose:
    def __init__(self,g):
        self.g = g
        self.p, self.r = {'root':g.p['root']}, {'root':g.r['root']}
        self.reach = {}

    def start(self,n):
        par = self.g.parent[n]
        return self.p[par]+self.r[par]@self.g.offset[n]

    def set(self,n,delta):
        self.p[n] = self.start(n)
        self.r[n] = delta @ self.g.r[n]

    def solve(self,a,b,c,target,pole,arm=False):
        g = self.g
        start = self.start(a)
        d = target-start
        length = norm(d)
        l1,l2 = norm(g.offset[b]),norm(g.offset[c])
        self.reach[a] = length-l1-l2
        along = unit(d)
        bend = unit(pole - along*(along@pole))
        length = min(length,l1+l2-.001)
        m = (length**2+l1*l1-l2*l2)/(2*length)
        joint = start + m*along + sqrt(max(0,l1*l1-m*m))*bend
        for n,nxt,vec in ((a,b,joint-start),(b,c,start+along*length-joint)):
            # Align the flexion plane as well as the segment direction.
            d0 = g.p[nxt]-g.p[n]
            frame = axes(vec, -bend if arm else bend) @ axes(d0,F).T
            self.set(n,frame)

    def fingers(self,s,k,amount):
        for n,(axis,angle) in self.g.curl.items():
            if n.endswith(k):
                parent = self.g.parent[n]
                self.p[n] = self.start(n)
                self.r[n] = self.r[parent] @ turn(axis,amount*angle) @ self.g.local[n]

    def complete(self):
        for n,par in self.g.parent.items():
            if n not in self.p:
                self.p[n] = self.start(n)
                self.r[n] = self.r[par] @ self.g.local[n]
        return self

    def local_delta(self,n):
        if n=='root':
            return I
        return self.g.local[n].T @ self.r[self.g.parent[n]].T @ self.r[n]


# Bow beats: chest turn, pitch, sink, transfer, raise, tension,
# trailing hand's release travel, limb recoil, finger closure.
READY = (-16, 3, 0, 0, 0, 0, 0, 0, .42)
AIM = (-53, 1, -.015, .024, 1, 1, 0, 0, .88)
DRAW = [(0,*READY), (4,-12,5,-.021,-.024,.10,0,0,0,.29),
        (9,-19,4,-.026,-.01,.39,0,0,0,.77),
        (14,-34,2,-.012,.012,.84,.28,0,0,.87),
        (21,-54,.6,-.014,.026,1.012,.98,0,0,.91), (24,*AIM),(26,*AIM)]
SHOOT = [(0,*AIM),(2,*AIM),(3,-53,1,-.015,.024,1,1,.06,1,.36),
         (6,-56,0,-.009,.032,1,1,1,5,.17),
         (10,-51,1,-.017,.026,.93,.94,.88,-2,.25),
         (16,-28,4,-.024,.007,.49,.42,.22,0,.36), (23,*READY)]

# Normal attack. Preserve the charged-shot poses but give the quick shot its
# own anticipation, anchor, finger break and trailing shoulder recovery.
QUICK = [(0,*READY),(2,-13,5,-.016,-.014,.1,0,0,0,.29),
         (5,-20,4,-.024,-.008,.4,0,0,0,.74),
         (8,-36,2,-.009,.014,.86,.32,0,0,.87),
         (12,-54,.7,-.014,.026,1.008,1,0,0,.91),(13,*AIM),
         (14,-53,1,-.015,.024,1,1,.085,1,.36),
         (16,-56,0,-.008,.033,1,1,.96,5,.17),
         (19,-50,1,-.017,.026,.93,.94,.83,-2,.25),
         (24,-27,4,-.023,.007,.44,.37,.19,0,.36),(28,*READY)]

# Staff dimensions in metres. Keep a fixed floor pivot for breathing.
STAFF_BUTT, STAFF_TOP, STAFF_SECOND = 1.18, .60, -.204
STAFF_GRASP = (8,18)
# Chest yaw/pitch, compression, transfer, right grip xyz, forward pitch, cant.
REST = (8,4,0,0,-.34,-.336,1.18,4,2)
CAST = [(0,*REST),(4,1,6,-.03,-.021,-.255,-.355,1.206,7,13),
        (8,-14,7,-.072,-.065,-.113,-.303,1.176,8,16),
        (10,-21,6,-.091,-.082,-.134,-.244,1.15,4,18),
        (11,-19,6,-.087,-.071,-.141,-.266,1.165,6,19),
        (13,-4,8,-.054,-.004,-.144,-.49,1.215,20,19),
        (14,6,11,-.045,.058,-.074,-.603,1.237,28,17),
        (16,8,16,-.047,.115,-.056,-.697,1.256,31,15),
        (18,9,15,-.053,.112,-.059,-.692,1.249,30,15),
        (21,9,10,-.039,.065,-.085,-.56,1.236,22,16),
        (24,4,6,-.027,.008,-.145,-.414,1.198,13,15),
        (28,6,5,-.017,0,-.286,-.346,1.191,6,9),(32,*REST)]


def staff_frame(name,f,a,lag,phase0):
    if name=='Staff2H_Jog_Loop':
        incline=24+2.5*sin(2*phase0-.88)
        direction=turn(Y,-6+2*lag)@turn(X,incline)@Z
        # Keep the trailing end outside the right leg on the knee drive.
        return v(-.405+.022*lag,-.325+.045*cos(a-.6),1.205+.028*sin(2*phase0-.98)),direction
    *_,x,y,z,angle,cant=curve(f,CAST) if name=='Staff2H_Cast' else REST
    direction=turn(Y,cant+.65*lag)@turn(X,angle+.85*lag)@Z
    point=v(x,y,z)
    if name=='Staff2H_Idle_Loop':
        pivot=v(x,y,0)-STAFF_BUTT*(turn(Y,2)@turn(X,4)@Z)*v(1,1,0)
        point=pivot+STAFF_BUTT*direction
    else:
        # No drift of the butt across the floor as the staff lifts or settles.
        point[2]-=(1-smooth(min(f,32-f)/4))*STAFF_BUTT*(1-cos(radians(4))*cos(radians(2)))
    return point,direction


# Load, drive from pelvis, accelerate across the centre plane, absorb, recover.
# hip/chest yaw, chest pitch, sink, lateral and forward transfer,
# grip relative to neck, weapon direction, arc weight.
HOME = (4,12,5,0,0,0,-.066,-.384,-.277,-.67,-.38,.74,0)
CLEAVE = [
    (0,*HOME),(4,-7,3,7,-.037,-.036,-.02,-.118,-.323,-.33,-.82,-.34,.56,0),
    (9,-23,-29,1,-.012,-.068,-.054,-.297,-.232,.015,-.64,.08,.97,.12),
    (12,-16,-39,-3,.026,-.062,-.057,-.32,-.214,.17,-.49,.48,1,.24),
    (14,4,-27,1,.017,-.01,-.015,-.291,-.315,.153,-.61,.13,.96,.46),
    (16,19,0,11,-.025,.036,.052,-.151,-.497,.028,-.51,-.76,.61,.88),
    (17,24,16,15,-.047,.061,.082,-.088,-.502,-.104,0,-1,-.06,1),
    (19,28,43,20,-.071,.095,.111,.204,-.413,-.189,.65,-.53,-.55,.96),
    (22,24,52,19,-.072,.098,.094,.289,-.329,-.203,.85,-.26,-.47,.8),
    (25,16,39,13,-.05,.064,.071,.217,-.357,-.206,.74,-.54,-.29,.64),
    (29,3,13,6,-.017,.006,.018,-.007,-.401,-.301,-.12,-.94,.42,.12),
    (33,*HOME)]
SWEEP = [
    (0,*HOME),(4,-12,-1,7,-.033,-.033,-.027,-.128,-.344,-.297,-.87,-.36,.38,0),
    (8,-28,-38,6,-.054,-.075,-.061,-.319,-.213,-.16,-.95,.23,.19,.11),
    (10,-16,-49,4,-.045,-.064,-.057,-.357,-.161,-.127,-.84,.48,.14,.2),
    (12,6,-32,7,-.034,-.011,-.002,-.339,-.305,-.134,-1,.04,.09,.54),
    (14,21,1,10,-.026,.046,.054,-.163,-.498,-.138,-.66,-.75,.025,.94),
    (15,26,20,11,-.029,.065,.074,-.088,-.498,-.132,0,-1,0,1),
    (17,31,51,12,-.041,.092,.093,.25,-.384,-.102,.91,-.5,.075,1),
    (20,26,65,10,-.057,.083,.086,.344,-.229,-.09,.97,.076,.20,.89),
    (23,14,49,9,-.05,.047,.061,.274,-.309,-.138,.9,-.34,.24,.7),
    (27,2,15,6,-.013,.003,.013,.028,-.419,-.281,-.14,-.84,.53,.13),
    (30,*HOME)]


# Frame, left roll / swivel, right roll / swivel. Parallel-transport each palm
# down the arc so a vertical or horizontal pass never changes the reference axis.
ROLL_A=[(0,0,0,0,0),(4,-34,34,0,0),(8,-74,60,16,0),(12,-60,58,15,0),
        (15,-60,60,19,0),(16,-65,55,25,0),(17,-90,30,32,0),(18,-118,5,48,6),
        (20,-135,0,95,39),(22,-135,0,120,60),(23,-135,0,116,55),
        (25,-132,0,43,0),(27,-92,24,-18,-30),(30,-45,30,-45,-23),
        (32,-11,12,-48,0),(33,0,0,0,0)]
ROLL_B=[(0,0,0,0,0),(4,-49,61,0,0),(7,-61,90,12,0),(11,-45,90,15,0),
        (13,-48,88,6,0),(14,-76,60,0,-5),(15,-117,30,-15,-30),
        (16,-135,4,-34,-60),(18,-135,0,-60,-90),(22,-135,0,-60,-90),
        (24,-121,0,-60,-84),(26,-94,0,-62,-31),(29,-60,0,-76,-3),(30,0,0,0,0)]


def swing_grip(g,name,f,s,point,pose,pole):
    keys,rolls = (CLEAVE,ROLL_A) if name.endswith('_A') else (SWEEP,ROLL_B)
    if not hasattr(g,'frames'):
        g.frames={}
    if (name,s) not in g.frames:
        frames=[]
        for i in range(keys[-1][0]+1):
            a=curve(i,keys)[9:12]
            frames.append(axes(a,F+(.32 if s<0 else -.54)*X if i in (0,keys[-1][0]) else frames[-1][:,0]))
        g.frames[name,s]=frames
    basis=g.frames[name,s][f]
    l,lp,r,rp=curve(f,rolls)
    roll,swivel=(l,lp) if s>0 else (r,rp)
    basis=turn(basis[:,2],roll)@basis
    delta,mount=grip(s)
    arm=pose.start('upperarm_l' if s>0 else 'upperarm_r')
    direct=point-basis@mount.T@delta-arm
    return basis,turn(direct,swivel)@turn(Z,curve(f,keys)[1]-12)@pole

def frame(g,name,f):
    n,vel,d = CLIPS[name]
    if name.endswith('_Loop'):
        f %= n
    if name=='LeftHand_Swing':
        return offhand(g,f)
    swing = name.startswith('TwoHand_Swing')
    pose = Pose(g)
    a = 2*pi*f/n
    side = bool(vel[0])
    back = vel[1]>0
    jog = 0<d<11
    bow,staff,blade = (name.startswith(x) for x in ('Bow','Staff','TwoHand'))
    lead = -1 if vel[0]<0 else 1
    # During loading the unsupported side drops. Chest and gaze recover in sequence.
    phase0 = a-pi*d/n
    weight = lead*cos(phase0)
    impact = -cos(2*phase0+.43)
    breath = sin(a) if name.endswith('Idle_Loop') else 0.
    lag = (sin(a-.45)+sin(.45)) if name.endswith('Idle_Loop') else 0.
    sink,transfer = 0.,0.
    if d:
        lean = 9 if jog and not side else 5
        hipyaw = (2.4 if side else (6 if back else -8))*lead*cos(a-.15)
        roll = -(2.3 if jog else 3.3)*weight
        yaw = -hipyaw*.68 + 1.2*lead*sin(a-.44)
        pitch = lean + (1.7 if jog else .8)*sin(2*phase0+.38)
        if staff or blade:
            yaw = yaw*.48 + (7 if staff else 12)
        base = (.809 if jog else .837) if side else (.827 if jog else .863)
        sway = (.018 if jog else .039)*weight
        if side:
            sway += (.018 if jog else .015)*lead*cos(phase0-.32) + lead*.012*sin(2*phase0)
        pelvis = v(sway,.044+.009*sin(2*phase0-.22),base+(.023 if jog else .014)*impact)
    else:
        yaw,pitch = (12,5) if blade else REST[:2]
        if bow:
            values = curve(f,DRAW) if name=='Bow_Draw' else (
                curve(f,SHOOT) if name=='Bow_Shoot' else READY)
            if name=='Bow_Attack':
                values=curve(f,QUICK)
            yaw,pitch,sink,transfer,raise_b,draw,follow,kick,curl = values
        if name=='Bow_Aim_Loop':
            yaw,pitch,sink,transfer,raise_b,draw,follow,kick,curl = AIM
            pitch += .32*sin(a)
            sink -= .004*(1-cos(a))
            kick += .45*sin(a)
            draw -= .009*(1-cos(a))
        if staff:
            yaw,pitch,sink,transfer,*_ = curve(f,CAST) if name=='Staff2H_Cast' else REST
        yaw += 1.55*breath
        pitch -= 1.1*lag
        hipyaw = (-6 if bow else 4)+1.2*breath
        roll = 1.6-1.2*breath
        pelvis = v(-.021+.020*breath+transfer*.58,.042-transfer+.007*lag,.851+sink+.006*breath)
        if swing:
            hipyaw,yaw,pitch,sink,shift,transfer,x,y,z,ax,ay,az,arc = curve(
                f,CLEAVE if name.endswith('_A') else SWEEP)
            pelvis = v(-.021+shift,.042-transfer,.851+sink)
            # Lower body changes direction before the rib cage. Carry more
            # weight onto the planted lead foot, then recoil out of the lunge.
            beat = CONTACT[name]
            load,drive,recover = curve(f-beat,[(-14,0,0,0),(-7,1,0,0),
                (-4,.85,.16,0),(0,0,.92,0),(3,0,1,0),(6,0,.68,.15),
                (10,0,0,1),(n-beat,0,0,0)])
            hipyaw += 8*load-4*recover
            pelvis += v(-.017*load-.021*recover,-.041*drive+.025*recover,
                        -.021*load-.017*drive-.024*recover)
            roll -= 39*shift
    feet = [(s,k,*foot(g,name,f,s,k)) for s,k in SIDES]
    pelvis_r = turn(Z,hipyaw) @ turn(Y,roll) @ turn(X,pitch*.36)
    # Soft ceiling on hip elevation from BOTH fixed ankles. Preserve a knee bend
    # through terminal extension, even on the outer step of the shuffle.
    for s,k,ankle,r,toe in feet:
        delta = pelvis_r @ (g.p['thigh_'+k]-g.p['pelvis'])
        reach = norm(g.offset['calf_'+k])+norm(g.offset['foot_'+k])-.012
        xy = (pelvis+delta-ankle)[:2]
        ceiling = ankle[2]-delta[2]+sqrt(max(0,reach**2-xy@xy))
        gap = pelvis[2]-ceiling
        pelvis[2] -= .5*(gap+sqrt(gap*gap+.00015))
    if d:
        # Millimetre breakdowns around the two extension minima. The shuffle
        # has asymmetric loading and needs a full-cycle curve.
        if side:
            settle = ([-7,-6,-3,0,1,1,0,-1,-2,0,2,2,1,-3,-7,-8]
                      if jog else [-5,-6,-4,-1,1,2,2,1,0,0,0,-1,0,1,2,1,0,-2,-4,-5])
        elif back:
            settle = ([-12,-4,0,1,2,2,1,-1,-8,-15,-18] if jog
                      else [-6,-5,-4,-5,-4,-2,-1,1,1,1,1,1,1,0,-2,-5,-7])
        else:
            settle = [-11,-4,0,1,2,1,0,-1,-9,-16,-17]
        pelvis[2] += settle[f%len(settle)]*.001
    pose.p['pelvis'] = pelvis
    pose.r['pelvis'] = pelvis_r @ g.r['pelvis']
    for s,k,ankle,r,toe in feet:
        pose.solve('thigh_'+k,'calf_'+k,'foot_'+k,ankle,F+s*X*(.16 if side else (.22 if not d else .11)))
        pose.set('foot_'+k,r)
        pose.set('ball_'+k,toe)

    for i,t in enumerate((.22,.62,1.)):
        twist = hipyaw*(1-t)+yaw*t
        tilt = roll*(1-1.52*t) + (np.sign(vel[0])*3.2*t if side else 0)
        bend = pitch*(.36+.64*t) - (.55*t*sin(2*phase0-.23) if d else 0)
        pose.set('spine_0'+str(i+1),turn(Z,twist) @ turn(Y,tilt) @ turn(X,bend))
    gaze = (1.4*lead*sin(a-.77) if d else .85*lag)
    for joint,t in [('neck_01',.61),('Head',1.)]:
        pose.set(joint,turn(Z,yaw*(1-t)+gaze*t) @ turn(Y,tilt*(1-.9*t)) @
                 turn(X,pitch*(1-.80*t)+(.64*sin(2*phase0-.56) if d else 0)))
    for s,k in SIDES:
        push = 9 if bow or staff or blade else 4
        shrug = (1.55*sin(2*phase0-.58) if d else 1.2*lag)
        if bow:
            push += 6*draw if s==1 else 14*raise_b-27*draw
            shrug += (6 if s==1 else 3)*raise_b
        if staff and not d:
            if name=='Staff2H_Cast':
                shrug += curve(f,[(0,0),(10,-2),(16,7),(24,1),(32,0)])[0]
                if s>0:
                    push+=curve(f,[(0,0),(8,8),(14,21),(19,21),(24,9),(32,0)])[0]
        pose.set('clavicle_'+k,turn(Z,yaw-s*push) @ turn(X,pitch) @
                 turn(Y,tilt-s*shrug))

    def hold(s,point,basis,pole,amount=1,staff_mount=False):
        k = 'l' if s>0 else 'r'
        offset, mount = grip(s,staff_mount)
        hand = basis @ mount.T
        target = point-hand@offset
        b = 'lowerarm_'+k
        pose.solve('upperarm_'+k,b,'hand_'+k,target,pole,True)
        # Split pronation between forearm and wrist without moving the wrist.
        axis = unit(pose.r[b]@g.offset['hand_'+k])
        ref = pose.r[b] @ g.local['hand_'+k] @ Z
        desired = hand @ Z
        cross = axis @ np.cross(ref,desired)
        dot = ref@desired - (ref@axis)*(desired@axis)
        twist = np.degrees(np.arctan2(cross,dot))
        pose.r[b] = turn(axis,.66*twist*(1-arc if swing else 1)) @ pose.r[b]
        pose.set('hand_'+k,hand @ g.r['hand_'+k].T)
        pose.fingers(s,k,amount)

    chest = pose.p['neck_01']
    if bow:
        # Interpolate in the chest's translating frame. The face anchor follows
        # the head while the left arm continues through the release.
        point = chest + curve(raise_b,[(0,.348,-.355,-.464),(.4,.11,-.512,-.254),
                                      (.86,-.003,-.64,.01),(1.02,-.031,-.671,.048)])
        point += v(-.008*draw,-.098*draw,.004*lag-.003*kick)
        axis = turn(Y,36*(1-raise_b)+5) @ turn(X,37*(1-raise_b)-kick) @ Z
        basis = axes(axis,F+(.13*(1-raise_b)-.15)*X)
        hold(1,point,basis,v(1,.42,-.88),.96)
        start = chest+v(-.278,-.30,-.355)
        pinch = point - .135*basis[:,0] + .039*axis
        anchor = pose.p['Head'] + v(-.093,-.091,-.002)
        touch = smooth((f-2)/7) if name=='Bow_Draw' else (
            1-smooth((f-10)/12) if name=='Bow_Shoot' else int(name=='Bow_Aim_Loop'))
        if name=='Bow_Attack':
            touch = smooth(f/5)*(1-smooth((f-19)/9))
        right = (1-touch)*start+touch*((1-draw)*pinch+draw*anchor)
        right += v(-.105,.135,-.016)*follow + sin(pi*touch)*v(-.086,-.079,.057)
        hold(-1,right,axes(Z+.22*X+(.52*(1-touch))*F,F+(.45+.35*touch)*X),v(-1,.62,-.93+1.04*draw),curl)
    elif staff:
        point,axis=staff_frame(name,f,a,lag,phase0)
        cast=name=='Staff2H_Cast'
        closed=smooth((f-1)/7)*(1-smooth((f-STAFF_GRASP[1])/9)) if cast else 0.
        drive=curve(f,[(0,0),(10,0),(15,1),(19,.97),(25,0)])[0] if cast else 0.
        hold(-1,point,axes(axis,F+(.54+.69*closed)*X),
             v(-.58,.55,-.03+.69*closed+.46*drive),staff_mount=True)
        free=chest+v(.272+.018*lag,-.195,-.465+.022*lag)
        if d:
            free=chest+v(.246-.032*lag,-.306+.14*cos(a-.28),-.364+.061*sin(a-.62))
        other=(1-closed)*free + closed*(point+STAFF_SECOND*axis)
        other += sin(pi*closed)*v(.02,-.093,.106)
        left_axis=unit((1-closed)*v(-.14,-.57,1)+closed*axis)
        hold(1,other,axes(left_axis,F-(.35+.86*closed)*X),v(1,.38,-1.12),.32+.67*closed)
    elif blade:
        if d:
            lag = .92*sin(a-.56)
            dx,dy,dz = .025*lag,.024*cos(a-.58),.027*sin(2*phase0-1.1)
            tx,ty = .049*lag,.065*cos(a-.54)
        else:
            dx=dy=dz=tx=ty=0
        point = chest+v(-.066+dx,-.384+dy,-.277+dz+.014*lag)
        axis = unit(v(-.67+tx,-.38+ty,.74+.052*lag))
        other = point-.228*axis
        basis = axes(axis,F+.32*X)
        off_axis = axes(axis,F-.54*X)
        if swing:
            point = chest+v(x,y,z)
            axis = unit(v(ax,ay,az))
            other = point-.228*axis
            basis,rp=swing_grip(g,name,f,-1,point,pose,v(-1,.47,-1.25))
            off_axis,lp=swing_grip(g,name,f,1,other,pose,v(1,.38,-1.17))
            hold(-1,point,basis,rp)
            hold(1,other,off_axis,lp)
            return pose.complete()
        hold(-1,point,basis,v(-1,.47,-1.25))
        hold(1,other,off_axis,v(1,.38,-1.17))
    else:
        for s,k in SIDES:
            # Shoulder leads, elbow opens as it trails, hands drag across the beat.
            sign = s*lead*(-1 if back else 1)
            amp = (15 if jog else 10) if side else (29 if jog else 19)
            swing = amp*sign*cos(a-.22)
            flare = 14 if side else 9
            elbow = (76 if jog else 33)-sign*(13 if jog else 9)*cos(a-.67)
            base = turn(Z,yaw*.66) @ turn(Y,s*(90-flare))
            pose.set('upperarm_'+k,turn(X,swing+(.36*elbow)) @ base)
            fore = turn(Z,-s*(14 if jog else 6)) @ turn(X,swing-.64*elbow)
            pose.set('lowerarm_'+k,fore @ base)
            pose.set('hand_'+k,fore @ turn(X,6*sign*sin(a-.85)) @ base)
            pose.fingers(s,k,(.79 if jog else .42)+.052*sign*sin(a-.6))
    return pose.complete()


def sample_export(rig, name, count=None):
    """Evaluate the exported joint channels, independent of Blender's pose cache."""
    data = {}
    n = CLIPS[name][0] if count is None else count
    for bone,path,t,val in rig.tracks(name):
        if path=='scale':
            assert np.max(abs(val-1))<.0001, (name,bone,'animated scale')
            continue
        assert np.max(abs(t-t.round()))<.002, (name,'off-grid time')
        assert len(t)==n+1 and np.allclose(t,np.arange(n+1),atol=.002), (name,bone,path,t)
        data[bone,path] = val.astype(float)
    for i in range(n+1):
        pose = Pose(rig)
        for b,par in rig.parent.items():
            q = data.get((b,'rotation'))
            loc = data.get((b,'translation'))
            r = rig.local[b] if q is None else rot(q[i])
            d = rig.offset[b] if loc is None else loc[i]
            parent_r = pose.r[par] if par else turn(X,90)
            pose.p[b] = (pose.p[par] if par else 0) + parent_r@d
            pose.r[b] = parent_r@r
        yield pose


def measure(name, poses):
    """Track a fixed material point for BOTH samples of each planted interval.
    Use heel while rolling on the heel and metatarsal during forefoot support.
    Compare with prescribed world travel, never fit away the peak residual.
    """
    n,vel,d = CLIPS[name]
    assert len(poses)==n+1
    g = poses[0].g
    worst, speeds, gap, grip_error = [], [], [], []
    knee = []
    for s,k in SIDES:
        ankle = 'foot_'+k
        ball = 'ball_'+k
        heel_local = g.r[ankle].T @ v(0,.038,-g.p[ankle][2])
        def heel(p):
            return p.p[ankle]+p.r[ankle]@heel_local
        flex = []
        for i,p in enumerate(poses):
            u = unit(p.p['calf_'+k]-p.p['thigh_'+k])
            l = unit(p.p[ankle]-p.p['calf_'+k])
            flex.append(np.degrees(np.arccos(np.clip(u@l,-1,1))))
            if i==n or not planted(name,i+.5,s):
                continue
            q = poses[i+1]
            if max(p.p[ball][2],q.p[ball][2])>g.p[ball][2]+.00001:
                delta = heel(q)-heel(p)
            else:
                delta = q.p[ball]-p.p[ball]
            travel = -delta[:2]*FPS
            worst.append((norm(travel-vel[:2]),k,i))
            speeds.append(travel@unit(vel[:2]))
        knee.extend(abs(np.diff(flex)))
    for i,p in enumerate(poses):
        gap.append(min(p.p[b+'_l'][0]-p.p[b+'_r'][0] for b in ('foot','ball','ball_leaf')))
        if name.startswith('TwoHand') or (name=='Staff2H_Cast' and STAFF_GRASP[0]<=i<=STAFF_GRASP[1]):
            staff = name.startswith('Staff')
            center, basis = grip(-1,staff)
            expected = p.p['hand_r']+p.r['hand_r']@(center+basis[:,2]*(STAFF_SECOND if staff else -.228))
            actual = p.p['hand_l']+p.r['hand_l']@grip(1)[0]
            grip_error.append(norm(actual-expected))
        assert norm(p.p['root'])<1e-5 and norm(p.r['root']-I)<.0001
    if name.endswith('_Loop'):
        check_join(poses[0],poses[-1],name)
    slide,side,index = max(worst)
    result = (f'{name:23} {n:3}f {n/FPS:.4f}s  speed={np.mean(speeds):.5f} m/s'
              f'  max_slide={slide:.6f} m/s ({side} f{index}->{index+1}, {len(worst)} intervals)'
              f'  min_lateral={min(gap)*1000:.1f}mm  knee_step={max(knee):.1f}deg'
              f'  grip_gap={max(grip_error,default=0)*1000:.2f}mm')
    if name.startswith('Strafe'):
        peak=max(norm(p.p['foot_l']-p.p['foot_r']) for p in poses)
        result += f'  max_ankle_span={peak:.4f}m'
        assert peak < (.80 if 'Walk' in name else .95),result
    if name.startswith('Staff'):
        cr,mr = grip(-1,True)
        centers = np.array([p.p['hand_r']+p.r['hand_r']@cr for p in poses])
        axes_z = np.array([p.r['hand_r']@mr[:,2] for p in poses])
        bottom = centers-STAFF_BUTT*axes_z
        tilt = np.degrees(np.arccos(np.clip(axes_z[:,2],-1,1)))
        result += f'  tilt={min(tilt):.1f}..{max(tilt):.1f}deg'
        assert min(bottom[:,2])>-.001, (name,'floor',min(bottom[:,2]))
        if name=='Staff2H_Idle_Loop':
            assert max(norm(bottom-bottom[0],axis=1))<.001 and abs(bottom[0,2])<.001
        elif name=='Staff2H_Jog_Loop':
            assert min(tilt)>20 and max(tilt)<30
        else:
            head = centers+STAFF_TOP*axes_z
            drive = (head[16]-head[10])@F
            assert drive>.65 and head[14,1]<-.85
            result += f'  two_hands=f{STAFF_GRASP[0]}-{STAFF_GRASP[1]}  head_drive={drive:.3f}m'
    if name in STEPS:
        a,b,c,e,length = STEPS[name]
        lead = [p.p['foot_l'] for p in poses]
        actual = (lead[b]-lead[a])@F
        assert abs(actual-length)<.0001 and norm(lead[e]-lead[0])<.0001
        for start,end in ((a,b),(c,e)):
            assert all(lead[j][2]>lead[start][2]+.002 for j in range(start+1,end)),name
        result += f'  lead_step={actual:.3f}m f{a}-{b} plant={b}-{c} return={c}-{e}'
    if name in RELEASE:
        if name.startswith('Bow'):
            # Detect the first fast opening of the drawing fingers.
            b = 'middle_01_r'
            q = [p.local_delta(b) for p in poses]
            event = next(i for i in range(1,len(q)) if norm(q[i]-q[i-1])>.45)
            assert event==RELEASE[name],(name,event)
        result += f'  release={RELEASE[name]/FPS:.5f}s'
    if name in CONTACT:
        # A point on the blade must cross model X=0, in front of the actor,
        # in the striking direction. Ignore the opposite crossing on recovery.
        off = name=='LeftHand_Swing'
        s,bone = (1,'hand_l') if off else (-1,'hand_r')
        center,basis = grip(s)
        ref = center+basis[:,2]*(.55 if off else .85)
        blade = [p.p[bone]+p.r[bone]@ref for p in poses]
        if off:
            assert max(abs((p.r[bone]@basis[:,2])[2]) for p in poses[8:17])<.25
            assert all((p.r[bone]@basis[:,0])@unit(blade[j+1]-blade[j-1])>.75
                       for j,p in enumerate(poses) if 9<=j<=11)
        hits = []
        for j,(a,b) in enumerate(zip(blade,blade[1:])):
            if s*a[0]>0>=s*b[0] and max(a[1],b[1])<-.85:
                hits.append(j+a[0]/(a[0]-b[0]))
        assert len(hits)==1 and abs(hits[0]-CONTACT[name])<.1,(name,hits)
        result += f'  crossing=f{hits[0]:.4f}  contact={CONTACT[name]/FPS:.5f}s'
    print(result,flush=True)
    assert min(gap)>.14 and slide<.005 and max(grip_error,default=0)<.001, result
    return result


def check_join(p,q,label):
    err = max(max(norm(p.r[b]-q.r[b]),norm(p.p[b]-q.p[b])) for b in p.r)
    assert err<.0002, (label,'pose discontinuity',err)


def audit(g, exported=False):
    if not exported:
        g.prepare_hands()
    else:
        assert set(g.anim)==set(CLIPS) and len(g.doc['animations'])==len(CLIPS)
    endpoints,lines = {},[]
    for name,(n,_,_) in CLIPS.items():
        poses = list(sample_export(g,name)) if exported else [frame(g,name,i) for i in range(n+1)]
        lines.append(measure(name,poses))
        endpoints[name] = poses[0],poses[-1]
    for seq in [('Bow_Idle_Loop','Bow_Attack','Bow_Idle_Loop'),
                ('Bow_Idle_Loop','Bow_Draw','Bow_Aim_Loop','Bow_Shoot','Bow_Idle_Loop'),
                ('Staff2H_Idle_Loop','Staff2H_Cast','Staff2H_Idle_Loop'),
                ('TwoHand_Idle_Loop','TwoHand_Swing_A','TwoHand_Idle_Loop',
                 'TwoHand_Swing_B','TwoHand_Idle_Loop'),('LeftHand_Swing','LeftHand_Swing')]:
        for a,b in zip(seq,seq[1:]):
            check_join(endpoints[a][1],endpoints[b][0],a+' / '+b)
    if not exported:
        check_join(g.sword,endpoints['LeftHand_Swing'][0],'Sword_Idle')
    return lines


# The source idle sits low. Rise out of it into a split stance, lead the
# descending stroke with the pelvis and recover without a vertical blade flip.
# f / hip / thorax / rise / transfer / blend / palm XYZ / blade XYZ
LEFT = [(0,0,0,0,0,0,.343,-.414,.772,-.79,-.42,.455),
        (3,20,23,.062,-.016,.65,.413,-.306,1.008,.11,-.96,.36),
        (6,32,54,.103,-.042,1,.516,-.143,1.238,.86,-.42,.27),
        (7,25,57,.096,-.034,1,.539,-.127,1.254,.92,-.37,.2),
        (8,10,45,.087,-.008,1,.50,-.304,1.224,.85,-.52,.12),
        (9,-3,22,.073,.024,1,.316,-.517,1.174,.59,-.81,.035),
        (10,-12,-1,.059,.062,1,0,-.61,1.115,0,-1,-.048),
        (12,-17,-21,.053,.088,1,-.228,-.471,1.036,-.77,-.63,-.16),
        (14,-14,-23,.058,.079,1,-.27,-.386,.997,-.88,-.48,-.17),
        (17,-2,-9,.073,.029,.84,.104,-.429,1.023,-.64,-.74,.088),
        (19,3,3,.041,.006,.34,.279,-.398,.91,-.72,-.59,.29),
        (21,0,0,0,0,0,.343,-.414,.772,-.79,-.42,.455)]


def blend_r(a,b,t):
    # Polar projection keeps interpolated frames rigid.
    u,_,vt=np.linalg.svd((1-t)*a+t*b)
    return u@vt


def offhand(g,f):
    home=g.sword
    if f in (0,21):
        return home
    hip,yaw,rise,push,w,x,y,z,ax,ay,az=curve(f,LEFT)
    p=Pose(g)
    p.p['pelvis']=home.p['pelvis']+v(.32*push,-push,rise)
    p.r['pelvis']=turn(Z,hip)@home.r['pelvis']
    for s,k in SIDES:
        a,b,c='thigh_'+k,'calf_'+k,'foot_'+k
        # Transport the original knee plane, keeping the authored thigh twist.
        pole=home.p[b]-.5*(home.p[a]+home.p[c])
        p.solve(a,b,c,home.p[c],pole)
        for j,nxt in ((a,b),(b,c)):
            ref=axes(home.p[nxt]-home.p[j],pole)@axes(g.p[nxt]-g.p[j],F).T@g.r[j]
            p.r[j]=p.r[j]@ref.T@home.r[j]
        for j in (c,'ball_'+k):
            p.p[j]=p.start(j)
            p.r[j]=home.r[j]
    for j,angle in [('spine_01',.65*hip+.35*yaw),('spine_02',.38*hip+.62*yaw),
                    ('spine_03',yaw),('neck_01',.42*yaw),('Head',.11*yaw),
                    ('clavicle_l',yaw-7*w),('clavicle_r',yaw*.77),
                    ('upperarm_r',yaw*.62),('lowerarm_r',yaw*.45),('hand_r',yaw*.37)]:
        p.p[j]=p.start(j)
        p.r[j]=turn(Z,angle)@home.r[j]
    # Keep the main weapon outside the slash and the guard near the ribs.
    for j in ('upperarm_r','lowerarm_r','hand_r'):
        p.p[j]=p.start(j)
    close=smooth(min(f/5,(21-f)/5))
    guard=v(-.308+.018*sin(f*.42),-.206-.025*cos(f*.36),1.152+.026*cos(f*.52))
    cr,mr=grip(-1)
    rh=axes(v(-.45,-.48,.89),F-.48*X)@mr.T
    p.solve('upperarm_r','lowerarm_r','hand_r',guard-rh@cr,v(-.41,.77,-1),True)
    p.r['hand_r']=rh
    for j in ('upperarm_r','lowerarm_r','hand_r'):
        p.p[j]=p.start(j)
        p.r[j]=blend_r(home.r[j],p.r[j],close)

    a,b,c='upperarm_l','lowerarm_l','hand_l'
    center,mount=grip(1)
    axis=unit(v(ax,ay,az))
    tangent=unit(-np.cross(Z,axis))
    roll,swivel=curve(f,[(0,135,30),(3,65,20),(6,4,36),(8,0,49),(10,0,65),
                          (12,5,73),(14,16,66),(17,78,44),(21,135,30)])
    hand=turn(axis,roll)@axes(axis,tangent)@mount.T
    target=v(x,y,z)-hand@center
    pole=turn(target-p.start(a),swivel)@v(1,.56,-1.02)
    p.solve(a,b,c,target,pole,True)
    mix=smooth(min(f/4,(21-f)/5))
    for j in (a,b):
        p.p[j]=p.start(j)
        p.r[j]=blend_r(turn(Z,yaw)@home.r[j],p.r[j],mix)
    p.p[c]=p.start(c)
    p.r[c]=blend_r(turn(Z,yaw)@home.r[c],hand,mix)
    # Share the roll into and out of the cutting plane with the forearm.
    # The axis passes through the wrist so the contact position stays exact.
    pronation=curve(f,[(0,0),(2,-18),(4,-69),(7,-106),(9,-112),
                       (12,-95),(15,-85),(17,-51),(19,-10),(21,0)])[0]
    p.r[b]=turn(p.r[b]@g.offset[c],pronation)@p.r[b]
    for j in g.curl:
        par=g.parent[j]
        src=home.r[par].T@home.r[j]
        p.p[j]=p.start(j)
        if j.endswith('_r'):
            p.r[j]=p.r[par]@src
        else:
            axis,amount=g.curl[j]
            p.r[j]=p.r[par]@blend_r(src,turn(axis,amount)@g.local[j],w)
    return p.complete()
