"""hair_build.py <male|female> [style ids ... | all] [--size 1024]: hair styles of the face library for one sex.

-> game/assets/chars/face/hair_<id>.glb  (one skinned mesh `hair`, material `hair_<id>`, neutral grey strands)
   game/assets/chars/face/hairtex_<id>_c.png / _n.jpg / _orm.jpg (referenced by the .glb)
   _work/hair_<id>.json (triangles, under-helm flag ...)
ids are `m_<style>` / `f_<style>`.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exportlib import *
import hairlib as hl
from hairlib import Skull, Style, build_cap, build_fall, dir_of, az_el
import facepaint_colours as fc
import texlib as tx
import headlib as hd
import faceshape as fs

A = args()
KIND = A[0]
SEXK = KIND_SEX[KIND]
SIZE = 1024
if "--size" in A:
    SIZE = int(A[A.index("--size") + 1])

# -------------------------------------------------------------------------------------------------- the styles
# name (zh-TW), under-helm behaviour ("keep" = hugs the scalp, fits under any helm that fitted the bare head;
# "hide" = a helm that covers the scalp hides it), Style parameters
# Stable IDs, display names and helm policy. The preset shortlist lives in presets.py and is marked by hair_sheet.
F = KIND == "female"
# Offset crown joins for the five hanging silhouettes. Elevations at the ears stay above skin.
BOB_LINE = [(46, 20), (84, 24), (112, 18), (148, 7), (180, 2)]
LOB_LINE = [(49, 22), (85, 23), (111, 17), (146, 2), (180, -7)]
LONG_LINE = [(52, 24), (89, 21), (112, 18), (143, 6), (180, -2)]
WAVE_LINE = [(47, 23), (83, 26), (116, 19), (148, 2), (180, -8)]
STYLES = {
    "buzz": ("平頭", "keep", "mf", dict(pole=(180, 70), t=.0026, t_top=.0004, nv=12, nu=72, locks=40, lock_amp=0., t_edge=.0006)),
    "crop": ("短髮", "hide", "mf", dict(pole=(224, 68) if F else (192, 61), t=.006, t_top=.012 if F else .009, nv=16, nu=104, locks=32,
                                    lock_amp=.003, tousle=.003 if F else .005, bangs=(46, 23), flat_sides=(5, .003))),
    "swept": ("側分短髮", "hide", "mf", dict(pole=(253, 59) if F else (240, 66), t=.010, t_top=.011, nv=16, nu=108, locks=24,
                                         lock_amp=.0035, bangs=(43, 18), part=-.041 if F else -.031, sweep=1.13 if F else .80)),
    "undercut": ("鏟青", "hide", "mf", dict(pole=(185, 62), t=.011, t_top=.016 if F else .019, nv=18, nu=104,
                                        locks=24, lock_amp=.0020, flat_sides=(26 if F else 31, .0019), t_edge=.00065, sweep=-1.05 if F else -.56)),
    "slick": ("後梳", "hide", "mf", dict(pole=(160, 56) if F else (195, 53), t=.006, t_top=.006, nv=18, nu=112, locks=29,
                                      lock_amp=.0013, part=.035 if F else .045)),
    "mohawk": ("戰脊", "hide", "mf", dict(pole=(180, 70), t=.0023, nv=13, nu=84, lock_amp=0., t_edge=.0006,
                                       crest=(.053 if F else .062, .013 if F else .016))),
    "topknot": ("頂髻", "hide", "mf", dict(pole=(180, 81 if F else 72), t=.006, t_top=.004, nv=15, nu=88, locks=32,
                                       lock_amp=.0019, flat_sides=(-2, .0029) if F else (14, .0021), knot=dict(at=(180, 81 if F else 72), r=(.033,.036,.029) if F else (.030,.037,.023)))),
    "bob": ("齊頷短髮", "hide", "mf", dict(pole=(231, 69) if F else (158, 74), t=.010 if F else .012, t_top=.007, nv=13, nu=84,
                                       locks=21, part=-.024 if F else .011, lock_amp=.0027, hang=BOB_LINE,
                                       fall=dict(len_side=1.569 if F else 1.562, len_back=1.617 if F else 1.598,
                                                 t=.009 if F else .011, flare=.0, curl=.029 if F else .023, nv=14,
                                                 tips=.018 if F else .022, in_pull=.042))),
    "shoulder": ("及肩髮", "hide", "mf", dict(pole=(255, 59) if F else (244, 62), t=.011, t_top=.010, nv=13, nu=82,
                                          locks=21, part=-.043 if F else -.035, sweep=.74, lock_amp=.0036, hang=LOB_LINE,
                                          fall=dict(len_side=1.565, len_back=1.488 if F else 1.505, t=.013, flare=.002,
                                                    nv=14, tips=.021 if F else .029, in_pull=.11))),
    "long": ("披肩長髮", "hide", "mf", dict(pole=(180, 79), t=.009, t_top=.006, nv=13, nu=84, locks=23, part=0.,
                                         lock_amp=.0025, hang=LONG_LINE, fall=dict(len_side=1.539, len_back=1.234 if F else 1.267,
                                         t=.014, flare=.006, nv=17, tips=.015 if F else .022, in_pull=.11, back_from=116.))),
    "wavy": ("波浪長髮", "hide", "mf", dict(pole=(113, 66) if F else (132, 72), t=.014, t_top=.012, nv=12, nu=74,
                                         locks=18, part=.031 if F else .018, lock_amp=.003, hang=WAVE_LINE,
                                         sweep=-.85, card_sway=.7, fall=dict(len_side=1.540, len_back=1.370 if F else 1.394,
                                         t=.014, flare=.019, nv=22, tips=.022, in_pull=.07, wave=.023 if F else .019, back_from=117.))),
    "ponytail": ("馬尾", "hide", "mf", dict(pole=(180, 51 if F else 31), t=.0065, t_top=.005, nv=16, nu=100, locks=32, lock_amp=.0025,
                                        tail=dict(root=(180, 51 if F else 31), length=.354 if F else .273, r=.022 if F else .018))),
    "braid": ("長辮", "hide", "mf", dict(pole=(180, 6 if F else -5), t=.007, t_top=.004, nv=17, nu=104, locks=27, lock_amp=.003,
                                      braid=dict(root=(180, 6 if F else -5), length=.332 if F else .284, r=.021 if F else .024))),
    "bun": ("髮髻", "hide", "mf", dict(pole=(180, 13 if F else 27), t=.008, t_top=.004, nv=16, nu=96, locks=28, lock_amp=.003,
                                    bun=dict(at=(180, 13 if F else 27), r=(.051,.038,.041) if F else (.041,.034,.033)))),
    "halfup": ("半束髮", "hide", "mf", dict(pole=(180, 47 if F else 56), t=.010, t_top=.007, nv=13, nu=78,
                                       locks=22, lock_amp=.0025, hang=[(70, 18), (110, 17), (150, -2), (180, -11)],
                                       fall=dict(len_side=1.551, len_back=1.418 if F else 1.439, t=.013, flare=.006, nv=14,
                                                 tips=.025, in_pull=.13), bun=dict(at=(180, 47 if F else 56),
                                                 r=(.033,.028,.026) if F else (.026,.025,.024)))),
}
# strand cards of the styles without hanging hair (hanging styles always get them): short cuts in loose locks, tied hair in
# tight strips, none on shaved heads
CARD_MODE = {"buzz": None, "crop": "loose", "swept": "loose", "undercut": "tight", "slick": "tight", "mohawk": None, "topknot": "tight",
             "ponytail": "tight", "braid": "tight", "bun": "tight"}
NVAR = 5
ONLY = {"m": None, "f": None}        # every style is built for both sexes; the manifest says which sex lists it


def make_style(sk, sid):
    zh, under, sexes, kw = STYLES[sid]
    kw = dict(kw)
    crest = kw.pop("crest", None)
    st = Style(sid=sid, crest=crest, seed=101 + 17 * list(STYLES).index(sid) + int(F), **kw)
    has_fall = st.fall is not None and st.hang is not None
    extra = st.tail or st.braid or st.bun or st.knot or crest
    # texture layout: cap on top, fall under it, extras in a strip at the bottom, a small dark patch for ties
    v_ex = 0.20 if extra else 0.03
    # strand cards: the volume keeps the left two thirds of the atlas, the card pictures stand side by side on the right
    mode = st.cards or ("hang" if has_fall else CARD_MODE.get(sid))
    if mode == "none":
        mode = None
    UB = 0.66 if mode else .995
    # Pixel-exact cells prevent UV drift into the adjacent card when using --size.
    start = int(.672 * SIZE)
    r_card = (start / SIZE, .004, (start + NVAR * ((SIZE - 2 - start) // NVAR)) / SIZE, .996)
    lining = None
    if has_fall:
        # Share full horizontal fibre density. Reserve 26% of the vertical run for
        # the inward-facing side so we can tune its response independently.
        split = v_ex + .01 + .26*(.60 - v_ex)
        lining = (.005, v_ex + .01, UB, split)
        r_cap, r_fall = (.005, .62, UB, 1.), (.005, split+.010, UB, .61)
    else:
        r_cap, r_fall = (0.005, v_ex + 0.01, UB, 1.0), None
    r_ex = (0.06, 0.012, UB, v_ex)
    dark = (0.005, 0.005, 0.045, 0.02)
    cap = build_cap(sk, st)
    # Project the actual guard transition into UV space. Uniform V cuts left a
    # horizontal change in grain even where the side geometry followed the ear.
    guard = None
    if st.flat_sides is not None:
        az, el = az_el(cap["D"])
        if sid in ("topknot", "undercut"):
            guard = sstep(el - hl.fade_line(st, az), 16., -20.)
        else:
            guard = sstep(el - hl.fade_line(st, az), 12., -13.)
    objs = []
    oc = hl.grid_mesh("cap", cap["P"], True, r_cap, close_top=True)
    objs.append(oc)
    if has_fall:
        fa = build_fall(sk, st, cap)
        of = hl.grid_mesh("fall", fa["P"], False, r_fall)
        hl.line_fall(of, fa, r_fall, lining)
        objs.append(of)
    guides = hl.add_extras(sk, st, r_ex, objs, cap, fa if has_fall else None)
    J = fin.join(objs, "hair")
    # weld cap and fall along their shared row
    bm = bmesh.new()
    bm.from_mesh(J.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00002)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.to_mesh(J.data)
    bm.free()
    J.data.update()
    for p_ in J.data.polygons:
        p_.use_smooth = True
    hl.weight_hair(J, sk.arm)
    # for the frayed hair line of the texture: length of every cap column, where its end lies on bare skin, how far it frays
    Pc = cap["P"]
    cap_len = np.linalg.norm(Pc[1:] - Pc[:-1], axis=2).sum(0)
    a_abs = np.abs(((cap["edge_az"] + 180.0) % 360.0) - 180.0)
    fray = float(np.clip(st.t * 1.3 + 0.0045, 0.0065, 0.014)) * (1.0 - 0.5 * sstep(a_abs, 66.0, 78.0) * sstep(a_abs, 122.0, 110.0))
    fray = np.where(cap["bang"], np.minimum(fray, 0.009), fray)
    if sid in ("topknot", "undercut"):
        fray *= 1. - .59*guard[-1]*sstep(a_abs, 43., 97.)
    bare = (~cap["hang"]).astype(np.float32)
    cards = hl.build_cards(sk, st, cap, fa if has_fall else None, mode, r_card, NVAR, guides, 12980 - mk.tri_count(J)) if mode else None
    fall_info = None
    if has_fall:
        Pf = fa["P"]
        fall_info = dict(cols=[int(q) for q in fa["cols"]], length=float(np.linalg.norm(Pf[1:] - Pf[:-1], axis=2).sum(0).mean()), n=int(Pf.shape[1]))
    return J, dict(zh=zh, under=under, sexes=sexes, rects=dict(cap=r_cap, fall=r_fall, lining=lining, extra=r_ex if extra else None, dark=dark, card=r_card if cards is not None else None),
                   has_fall=has_fall, guard=guard, comb=cap["D"] if sid in ("slick", "undercut") else None, cap_len=cap_len, cap_bare=bare, cap_fray=fray, cards=cards, mode=mode if cards is not None else None, fall=fall_info)


# -------------------------------------------------------------------------------------------------- strand texture
def strands(w, h, seed, n=180, drift=3.0):
    """(h, w) 0..1: streaks along v (rows), slowly changing"""
    rng = np.random.RandomState(seed)

    def row(nn):
        a = rng.rand(nn + 1).astype(np.float32)
        a[-1] = a[0]
        x = np.linspace(0, nn, w, endpoint=False)
        i = np.floor(x).astype(int)
        f = x - i
        f = f * f * (3 - 2 * f)
        return a[i] * (1 - f) + a[i + 1] * f
    k = max(2, int(drift))
    keys = [0.55 * row(n) + 0.30 * row(n * 3) + 0.15 * row(n // 5 + 2) for _ in range(k + 1)]
    out = np.zeros((h, w), dtype=np.float32)
    for y in range(h):
        s = y / max(1, h - 1) * k
        i = min(k - 1, int(s))
        f = s - i
        f = f * f * (3 - 2 * f)
        out[y] = keys[i] * (1 - f) + keys[i + 1] * f
    return out


def _noise_row(rng, nn, w):
    a = rng.rand(nn + 1).astype(np.float32)
    a[-1] = a[0]
    x = np.linspace(0, nn, w, endpoint=False)
    i = np.floor(x).astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    return a[i] * (1 - f) + a[i + 1] * f


def strands_from(first, h, seed, n, keep=0.62, k=3):
    """(h, w) streaks that start as the row `first` (the strands of the cap's edge run on into the hanging hair) and
    wander slowly away from it"""
    rng = np.random.RandomState(seed)
    w = len(first)
    keys = [np.asarray(first, dtype=np.float32)]
    for _ in range(k):
        keys.append(keep * keys[0] + (1 - keep) * (0.55 * _noise_row(rng, n, w) + 0.30 * _noise_row(rng, n * 3, w) + 0.15 * _noise_row(rng, n // 5 + 2, w)))
    out = np.zeros((h, w), dtype=np.float32)
    for y in range(h):
        q = y / max(1, h - 1) * k
        i = min(k - 1, int(q))
        f = q - i
        f = f * f * (3 - 2 * f)
        out[y] = keys[i] * (1 - f) + keys[i + 1] * f
    return out


def card_texture(wc, hc, nvar, seed):
    """Five separate bundles. One fibre is about 1-2 texels wide. Warp brightness,
    cutout and normal height together so stray fibres never slide across their shading."""
    rng = np.random.RandomState(seed)
    G, A, H, T = np.zeros((4, hc, wc*nvar), dtype=np.float32)
    u = (np.arange(wc) + .5) / wc
    s = ((np.arange(hc) + .5) / hc)[:, None]
    def ramp(z):
        z = np.clip(z, 0., 1.)
        return z*z*(3.-2.*z)

    for k in range(nvar):
        sl = slice(k*wc, (k+1)*wc)
        phase = rng.uniform(0., math.tau)
        x = u + .017 * np.sin(6.*s + phase) + .012 * np.sin(9.*s + 14.*u + phase)
        # Distinct fibre centres, persistent colour and length down each strand.
        nf = int(.72 * wc)
        f = x * nf
        idx = np.clip(np.floor(f).astype(int), 0, nf-1)
        dist = np.abs(f - idx - .5)
        jitter, end, early, root, sheen, edge = rng.rand(6, nf)
        across = (idx + .5) / nf * 2. - 1.
        finish = .997 - .063 * np.abs(across)**1.45 - .079 * end[idx]**2
        finish -= .16 * (early[idx] < .14) * early[idx] / .14
        begin = .005 + .027 * root[idx]**2
        taper = ramp((s - begin)/.042) * ramp((finish - s)/.086)
        coverage = np.clip(.5 + (taper * .61 - dist) * 4., 0., 1.)
        coverage *= ramp((s - begin)/.012) * ramp((finish - s)/.014)
        A[:, sl] = coverage * (np.abs(across) < .97 - .24 * edge[idx]**2)
        band = np.exp(-((s - .40 - .07*np.sin(4.*x + phase) - .04*sheen[idx]) / .135)**2)
        G[:, sl] = (.85 + .147*sstep(s, 0., .32) + .075*s + .065*band) * (.99 - .036*across**2)
        H[:, sl] = np.clip(.51 + .51*(jitter[idx] - .5) + .22*np.cos(dist*math.tau)
                           + .072*np.sin(22.*x + phase + 2.*s), 0., 1.)
        T[:, sl] = np.clip(2.*x-1., -1., 1.)
    return G, A, H, T


def comb_field(grid, h, w, seed, slick):
    """Project longitudinal tracks across the back without a UV star at the pole."""
    rows, cols = grid.shape[:2]
    u = (np.arange(w)+.5) * cols / w
    i = u.astype(int)
    v = (1. - (np.arange(h)+.5)/h)[:, None]*(rows-1)
    j = v.astype(int)

    def sample(a):
        stripe = a[:, i]*(1.-(u-i)) + a[:, (i+1)%cols]*(u-i)
        return stripe[j[:,0]]*(1.-(v-j)) + stripe[j[:,0]+1]*(v-j)

    x, y, z = [sample(grid[..., k]) for k in range(3)]
    dx, dz = x+.16, z-.70
    swirl = np.exp(-(dx*dx+dz*dz)/.074) * sstep(y, .19, .55)
    flow = x + (.085 if slick else .17)*z + .04*np.sin(4.*z+1.7*x)
    flow += (.17*dz-.065*dx)*swirl + .013*np.sin(11.*x + 2.8*z)
    rng = np.random.RandomState(seed)
    fine = np.interp(flow, np.linspace(-1.5,1.5,737), rng.rand(737))
    locks = np.interp(flow, np.linspace(-1.5,1.5,92), rng.rand(92))
    return .72*fine + .28*locks, sstep(y, .06, .52)


def hair_textures(J, sid, info, size):
    """AO bake of the volume + strand synthesis in the grid layout (+ the card pictures) -> files in FACE, returns the material"""
    fin._setup_cycles()
    if not J.data.materials:
        J.data.materials.append(mats.plain_material())
    ao = np.clip(fin._bake(J, size, 'ao', 24, 0.10)[..., 0], 0, 1)
    H = np.full((size, size), 0.5, dtype=np.float32)
    shade = np.ones((size, size), dtype=np.float32)
    alpha = np.ones((size, size), dtype=np.float32)
    R = info["rects"]
    carded = info.get("mode") is not None
    seed0 = sum(ord(q) for q in sid) % 50

    def px(r):
        return int(r[0] * size), int(r[1] * size), int(math.ceil(r[2] * size)), int(math.ceil(r[3] * size))
    cap_edge_row = None
    for key, n, seed in (("cap", 230, 3), ("fall", 190, 5), ("extra", 120, 9)):
        r = R.get(key)
        if r is None:
            continue
        x0, y0, x1, y1 = px(r)
        w, h = max(2, x1 - x0), max(2, y1 - y0)
        v = np.linspace(0, 1, h)[:, None]                         # 0 = bottom of the rect = tips
        if key == "fall" and cap_edge_row is not None:
            # every column of the fall is a column of the cap: its strands start as the cap's strands end
            F = info["fall"]
            ncap = len(info["cap_len"])
            cols = np.unwrap(np.array(F["cols"], dtype=np.float64) / ncap * 2 * math.pi) / (2 * math.pi) * ncap
            kf = (np.arange(w) + 0.5) / w * (F["n"] - 1)
            cc = np.interp(kf, np.arange(F["n"]), cols) % ncap
            wcap = len(cap_edge_row)
            xc = cc / ncap * wcap - .5
            i0 = np.floor(xc).astype(int) % wcap
            fx = xc - np.floor(xc)
            first = cap_edge_row[i0] * (1 - fx) + cap_edge_row[(i0 + 1) % wcap] * fx
            S = strands_from(first, h, seed + seed0, n)
        else:
            S = strands(w, h, seed + seed0, n=n)
        # Retain the broad value grouping but break it up with persistent one-texel fibres.
        micro = np.random.RandomState(seed + seed0 + 80).rand(w).astype(np.float32)
        mix = .49 if key != "extra" else .36
        if key == "fall":
            mix *= sstep(np.linspace(0., 1., h)[:, None], 0., .08)
        S = (1. - mix) * S + mix * micro
        H[y0:y1, x0:x1] = S[::-1][:y1 - y0, :x1 - x0]            # rows run from the top of the rect (roots) down
        if key == "cap":
            cap_edge_row = S[-1].copy()
            sh = .855 + .145*sstep(v, 1., .68) + .06*np.exp(-((v - .47)/.17)**2)
            if info["mode"] == "tight":
                sh = .86 + .14*sstep(v, 0., .26) + .05*np.exp(-((v - .46)/.2)**2)
            if info["comb"] is not None:
                tracks, rear = comb_field(info["comb"], h, w, seed0+301, sid.endswith("_slick"))
                H[y0:y1, x0:x1] = H[y0:y1, x0:x1]*(1.-rear) + tracks*rear
                sh = sh*(1.-rear) + rear*(.99 + .035*np.sin(2.9*v))
            guard = info["guard"]
            if guard is not None or sid.endswith(("_mohawk", "_buzz")):
                if guard is None:
                    amount = 1.
                else:
                    rows, cols = guard.shape
                    u = (np.arange(w)+.5) * cols / w
                    i = u.astype(int)
                    y = (1.-v) * (rows-1)
                    j = np.minimum(y.astype(int), rows-2)
                    stripe = guard[:, i]*(1.-(u-i)) + guard[:, (i+1)%cols]*(u-i)
                    amount = stripe[j[:,0]]*(1.-(y-j)) + stripe[j[:,0]+1]*(y-j)
                grain = .32 + .36*np.random.RandomState(seed0).rand(h, w)
                H[y0:y1, x0:x1] = H[y0:y1, x0:x1]*(1.-amount) + amount*grain
                if sid.endswith(("_topknot","_undercut")):
                    sh = sh * (1. - .045*amount + .115*amount**2)
                else:
                    sh = sh * (1.-.10*amount*(1.-sstep(v, .04, .55)))
        elif key == "fall":
            sh = 1. + .044 * sstep(v, .7, .0)       # lighter towards the tips
        else:
            sh = np.ones_like(v)
        shade[y0:y1, x0:x1] = np.broadcast_to(sh, (h, w))[:y1 - y0, :x1 - x0]
        if key == "fall":
            # the lower edge ends in strands, and so does the edge next to the face (its upper corner is cut away at a slant)
            F = info["fall"]
            rs = np.random.RandomState(17 + seed0)
            one = rs.rand(w).astype(np.float32)
            lockn = strands(w, 2, 23 + seed0, n=26)[0]
            lockn = (lockn - lockn.min()) / max(1e-6, float(lockn.max() - lockn.min()))
            tipl = min(0.22, (0.023 if sid.endswith("_bob") else 0.030) / max(F["length"], 0.05)) * (0.10 + 0.50 * lockn + 0.40 * one ** 1.6)      # share of the length a strand ends early
            a_f = (v > tipl[None, :]).astype(np.float32)
            ecols = 3.2 * w / max(1, F["n"] - 1)                 # texels of 3.2 columns
            ends = np.minimum(np.arange(w), w - 1 - np.arange(w)) / ecols
            there = rs.rand(w) < np.clip(0.15 + 0.85 * ends, 0, 1)
            cut = 0.025 * np.clip(1.0 - ends, 0, 1) * (0.5 + 0.5 * rs.rand(w))
            a_f = a_f * there[None, :] * ((1.0 - v) > cut[None, :])
            alpha[y0:y1, x0:x1] = a_f[:y1 - y0, :x1 - x0]
    d = R["dark"]
    dx0, dy0, dx1, dy1 = int(d[0] * size), int(d[1] * size), int(math.ceil(d[2] * size)) + 1, int(math.ceil(d[3] * size)) + 1
    # fill the unbaked texels of the AO map from their surroundings so mip levels do not bleed black
    aof = ao.copy()
    aof[ao <= 0] = 1.0
    aosm = mats.blur(aof, 2)
    if info["has_fall"]:
        # Strip baked occlusion from the fall. Do not double-darken albedo and ORM.
        x0, y0, x1, y1 = px(R["fall"])
        aosm[y0:y1, x0:x1] = .96
        x0, y0, x1, y1 = px(R["cap"])
        k = sstep(np.linspace(0., 1., y1-y0)[:, None], .0, .22)
        aosm[y0:y1, x0:x1] = .96*(1.-k) + k*aosm[y0:y1, x0:x1]
    if info["has_fall"]:
        aosm = .91 + .09*np.clip(aosm, 0., 1.)
    grey = (0.48 + 0.46 * H) * shade * ((0.72 + 0.28 * aosm ** 0.9) if carded else (0.46 + 0.54 * aosm ** 0.9))
    # Neutral ribbing for the binding, kept separate from the shared strand field.
    grey[dy0:dy1, dx0:dx1] = .455 + .039*np.cos(np.linspace(0., 10.*math.pi, dy1-dy0))[:,None]
    aosm[dy0:dy1, dx0:dx1] = .94
    vis = ao > 0
    if carded:
        vis[:, px(R["card"])[0]:] = False
    vis[dy0:dy1, dx0:dx1] = False
    # coverage: the bare end of the cap frays into strands of uneven length (alpha scissor), the skin shows between them
    x0, y0, x1, y1 = px(R["cap"])
    w, h = max(2, x1 - x0), max(2, y1 - y0)
    nu = len(info["cap_len"])
    xi = (np.arange(w) + 0.5) / w * nu                      # column of a texel: column i sits at u = i / nu

    def per_col(a):
        a = np.asarray(a, dtype=np.float32)
        i0 = np.floor(xi).astype(int) % nu
        f = xi - np.floor(xi)
        return a[i0] * (1 - f) + a[(i0 + 1) % nu] * f
    seed = 11 + seed0
    lockn = strands(w, 2, seed, n=34)[0]
    # single strands of very uneven length (one texel is about a millimetre of hair line) on top of the slow wave of the locks
    one = np.random.RandomState(seed + 1).rand(w).astype(np.float32) ** 2.2
    lockn = (lockn - lockn.min()) / max(1e-6, float(lockn.max() - lockn.min()))
    nz_ = np.clip(0.30 * lockn + 0.70 * one, 0, 1)
    Lf = per_col(info["cap_fray"]) * (0.10 + 0.90 * nz_) * per_col(info["cap_bare"])        # metres a strand ends before the edge
    dist = (np.arange(h, dtype=np.float32)[:, None] + 0.5) / h * per_col(info["cap_len"])[None, :]  # metres from the edge (row 0 of the rect)
    soft = 0.0007
    alpha[y0:y1, x0:x1] = np.clip((dist - Lf[None, :]) / soft + 0.5, 0, 1)[:y1 - y0, :x1 - x0]
    # the card pictures
    cvis = np.zeros((size, size), dtype=bool)
    tilt = np.zeros((size, size), dtype=np.float32)
    if carded:
        x0, y0, x1, y1 = px(R["card"])
        wc = (x1 - x0) // NVAR
        hc = y1 - y0
        G, A, Hs, T = card_texture(wc, hc, NVAR, 41 + seed0)
        xe = x0 + wc * NVAR
        H[y0:y1, x0:xe] = Hs[::-1]
        grey[y0:y1, x0:xe] = ((0.50 + 0.44 * Hs) * G)[::-1]
        alpha[:, x0 - 1:] = 0.0
        alpha[y0:y1, x0:xe] = A[::-1]
        tilt[y0:y1, x0:xe] = T[::-1]
        aosm[:, x0 - 2:] = 1.0
        vv = ((np.arange(hc) + 0.5) / hc)[:, None]
        aosm[y0:y1, x0:xe] = np.broadcast_to(0.80 + 0.20 * sstep(vv, 0.0, 0.10), (hc, wc * NVAR))[::-1]
        cvis[y0:y1, x0:xe] = A[::-1] > 0.5
    if info["has_fall"]:
        # Preserve the hem cutout on both sides. Only compress along the fibre.
        a, b, c, d = px(R["fall"])
        x0, y0, x1, y1 = px(R["lining"])
        take = np.rint(np.linspace(b, d-1, y1-y0)).astype(int)
        for layer in (grey, H, alpha):
            layer[y0:y1, x0:x1] = layer[take, a:c]
        aosm[y0:y1, x0:x1] = 1.
        aosm[:, px(R["card"])[0]:] = np.maximum(.96, aosm[:, px(R["card"])[0]:])
    # Extend the atlas boundaries into their gutters before filtering. The fall and
    # crown are adjacent in 3D but have different parameterisations in the atlas.
    for key in ("cap", "fall", "lining", "extra"):
        if R[key] is None:
            continue
        x0, y0, x1, y1 = px(R[key])
        pad = min(4, int(size*.004))
        for layer in (grey, alpha, H, aosm):
            layer[y0-pad:y0, x0:x1] = layer[y0, x0:x1]
            layer[y1:min(size, y1+pad), x0:x1] = layer[y1-1, x0:x1]
            if key == "cap":
                layer[y0:y1, x0-pad:x0] = layer[y0:y1, x1-pad:x1]
                if x1 < size:
                    layer[y0:y1, x1:x1+pad] = layer[y0:y1, x0:x0+pad]
            else:
                layer[y0:y1, x0-pad:x0] = layer[y0:y1, x0:x0+1]
                if x1 < size:
                    layer[y0:y1, x1:x1+pad] = layer[y0:y1, x1-1:x1]
    # bring the mean of what shows to the library's hair mean (cards make most of the surface where there are any)
    lin = np.where(grey <= 0.04045, grey / 12.92, ((grey + 0.055) / 1.055) ** 2.4)
    target = ((fc.HAIR_MEAN[0] + 0.055) / 1.055) ** 2.4
    vb = vis & (alpha > 0.5)
    mean = float(lin[vb].mean())
    if cvis.any():
        # volume and cards each to the mean: match at the weld and between the locks
        xc0 = px(R["card"])[0]
        lin[:, xc0:] *= target / max(float(lin[cvis].mean()), 1e-4)
        lin[:, :xc0] *= target / max(mean, 1e-4)
        lin = np.clip(lin, 0, 1)
    else:
        lin = np.clip(lin * target / max(mean, 1e-4), 0, 1)
    if info["has_fall"]:
        # Soft shoulders in linear light, including transparent texels sampled by mips.
        # Leave contrast in the middles and the binding, reduce the extremes on fibres.
        cut = px(R["card"])[0]
        x0, y0, x1, y1 = px(R["lining"])
        ratio = lin / target
        ratio = 1. + .35*np.tanh((ratio-1.)/.48)
        inner = np.s_[y0-pad:y1+pad, x0-pad:x1+pad]
        ratio[inner] = 1.12 + .53*(ratio[inner]-1.)
        ratio[dy0:dy1, dx0:dx1] = lin[dy0:dy1, dx0:dx1]/target
        body = np.zeros_like(vb)
        for region in ("cap", "fall", "lining", "extra"):
            if R[region] is not None:
                l, btm, r, top = px(R[region])
                body[btm:top, l:r] = alpha[btm:top, l:r] > .5
        ratio[:, :cut] /= float(ratio[body].mean())
        ratio[:, cut:] /= float(ratio[cvis].mean())
        lin = target*ratio
    grey = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    col = np.stack([grey, grey, grey], axis=2)
    # normal from the strand height: streaks along v -> slope along u; a card is a little round across
    dh = np.zeros_like(H)
    dh[:, 1:-1] = (H[:, 2:] - H[:, :-2]) * 0.5
    dv = np.zeros_like(H)
    dv[1:-1] = (H[2:] - H[:-2]) * 0.5
    nx, ny = -dh * 1.62 + tilt * 0.10, -dv * 0.55
    if info["has_fall"]:
        nx *= .58
        ny *= .62
        # A mild rootward bias rolls the underside towards the soft overhead fill.
        nx[inner] *= .46
        ny[inner] += .24
    nz = np.ones_like(nx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([nx / ln * 0.5 + 0.5, ny / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5], axis=2)
    rough = .925 - .082*H if info["has_fall"] else .855 - .145*H
    orm = np.stack([np.clip(aosm, 0, 1), np.clip(rough, .2, 1.), np.zeros_like(H)], axis=2)
    base = os.path.join(FACE, "hairtex_%s" % sid)
    tx.save_png_rgba(np.concatenate([col, alpha[..., None]], axis=2), base + "_c.png")
    for old in (base + "_c.jpg", base + "_c.jpg.import"):
        if os.path.isfile(old):
            os.remove(old)
    mats.save_rgb(nrm, base + "_n.jpg", 92)
    mats.save_rgb(orm, base + "_orm.jpg", 88)
    m = mats.final_material("hair_%s" % sid, None, base + "_orm.jpg", base + "_n.jpg")
    nt = m.node_tree
    bs = next(n_ for n_ in nt.nodes if n_.type == 'BSDF_PRINCIPLED')
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = mats.load_img(base + "_c.png", 'sRGB')
    nt.links.new(t.outputs['Color'], bs.inputs['Base Color'])
    gt = nt.nodes.new('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = 0.5
    nt.links.new(t.outputs['Alpha'], gt.inputs[0])
    nt.links.new(gt.outputs[0], bs.inputs['Alpha'])
    try:
        m.blend_method = 'CLIP'
        m.alpha_threshold = 0.5
    except Exception:
        pass
    J.data.materials.clear()
    J.data.materials.append(m)
    return m


def asset_uri(name):
    n = name.split(".")[0]
    if n.startswith(("hairtex_", "beardtex_")):
        return "%s.%s" % (n, "png" if n.endswith("_c") else "jpg")
    return None


def main():
    ids = [a for a in A[1:] if not a.startswith("--") and not a.isdigit()]
    if not ids or ids == ["all"]:
        ids = list(STYLES.keys())
    sk = Skull(KIND)
    c = sk.c
    for o in (c.skin, c.eyes, c.brows):
        o.hide_render = True
    c.ref.hide_render = False                    # the head occludes the hair in the AO bake
    c.ref.data.materials.clear()
    c.ref.data.materials.append(mats.plain_material())
    # the head of the sex with its shape fields: the hair is made on the stock skull, moved to the neutral face, and gets
    # the shapes of the face that move it (hair line, temples, sideburns), so the skin never comes through it
    h = hd.Head(KIND, c=c)
    M0s = fs.morph_fields(h.lm)
    BW = hd.BASE_W[KIND]

    def base_disp(P):
        D = np.zeros_like(P)
        for k_, w_ in BW.items():
            D += M0s[k_](P) * w_
        return D * h.free(P)[:, None]
    h.apply_base(BW, hd.base_extra(KIND))
    h.build_morphs()
    for o in (h.obj, h.eyes):
        o.hide_render = True
    HAIR_KEYS = ('face_long', 'face_width', 'forehead', 'cheek_height', 'cheek_width', 'cheek', 'jaw_width', 'brow_ridge', 'brow_height')
    for sid0 in ids:
        t0 = time.time()
        sid = "%s_%s" % (SEXK, sid0)
        J, info = make_style(sk, sid0)
        size = SIZE if (info["has_fall"] or info["cards"] is not None) else max(512, SIZE // 2)
        mat = hair_textures(J, sid, info, size)
        if info["cards"] is not None:
            # the cards come on after the bake (they share their pictures, and would only darken the volume under them)
            J = fin.join([J, info["cards"]], "hair")
            J.data.materials.clear()                     # one surface: volume and cards share the material
            J.data.materials.append(mat)
            for p_ in J.data.polygons:
                p_.use_smooth = True
                p_.material_index = 0
            hl.weight_hair(J, sk.arm)
        P0 = get_co(J).astype(np.float64)
        P1 = P0 + base_disp(P0)
        set_co(J, P1)
        shapes = {}
        for k_ in fs.shape_names(head_only=True):
            if any(k_.startswith('fm_' + q + '_') for q in HAIR_KEYS):
                shapes[k_] = h.field_at(k_, P1)
        made = hd.add_shapes(J, shapes, eps=0.0004)
        if not made:                 # at least one, so the game keeps the file's own shapes and makes no placeholders
            kbig = max(shapes, key=lambda q: float(np.abs(shapes[q]).max()))
            made = hd.add_shapes(J, {kbig: shapes[kbig]}, eps=0.0)
        J.name = "hair"
        J.data.name = "hair"
        tris = mk.tri_count(J)
        if tris > 13000 or not np.isfinite(P1).all() or not made:
            raise RuntimeError("invalid hair geometry or morphs: %s (%d triangles)" % (sid, tris))
        path = os.path.join(FACE, "hair_%s.glb" % sid)
        export_glb_morph(path, [J], sk.arm)
        fix_glb(path, extras={"face_asset": "hair", "id": sid, "sex": SEXK, "under_helm": info["under"]}, uri_for=asset_uri, mask_materials=("hair_",))
        co = get_co(J)
        with open(os.path.join(AWORK, "hair_%s.json" % sid), "w", encoding="utf8") as f:
            json.dump(dict(id=sid, style=sid0, zh=info["zh"], sex=SEXK, under_helm=info["under"], triangles=tris, tex=size, shapes=made, cards=info["mode"],
                           bbox=[[round(float(v), 3) for v in co.min(0)], [round(float(v), 3) for v in co.max(0)]]), f, ensure_ascii=False, indent=1)
        log("HAIR %s: %d tris, tex %d, %d shapes, base moved it %.1f mm at most, z %.3f..%.3f, %.0fs" % (sid, tris, size, len(made), float(np.abs(P1 - P0).max()) * 1000, co[:, 2].min(), co[:, 2].max(), time.time() - t0))
        bpy.data.objects.remove(J, do_unlink=True)


main()
