"""lookdev -- show the exported files the way the game shows them (Blender, EEVEE): a base body .glb with a face
(slider values -> blend shapes, hair / beard / brow assets, skin tone, hair colour, eye colour, overlays).

The recolouring repeats the game's shader maths (shaders/char.gdshader, FaceRig.cs):
  skin   : albedo(linear) * tone / reference tone, where the tint mask R is 1
  iris   : mix(albedo, luminance * eye colour * 2.2, tint mask G)
  overlay: alpha blend over the result (head only)
  hair   : luminance(albedo) * colour / mean luminance (hair, beard, brows)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acl import *
import faceshape as fs
import facepaint_colours as fc

LW = np.array((0.299, 0.587, 0.114), dtype=np.float32)


def s2l(x):
    x = np.clip(np.asarray(x, dtype=np.float32), 0.0, None)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def l2s(x):
    x = np.clip(np.asarray(x, dtype=np.float32), 0.0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-12), 1 / 2.4) - 0.055)


def img_pixels(img):
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(h, w, 4)


def new_image(name, arr, colorspace='sRGB'):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(arr[..., :3], 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def _resize(a, size):
    if a.shape[0] == size:
        return a
    if a.shape[0] > size:
        k = a.shape[0] // size
        return a.reshape(size, k, size, k, -1).mean(axis=(1, 3))
    k = size // a.shape[0]
    return np.repeat(np.repeat(a, k, axis=0), k, axis=1)


_FILE_CACHE = {}


def read_file(path):
    if path not in _FILE_CACHE:
        _FILE_CACHE[path] = mats.read_img(path)
    return _FILE_CACHE[path]


def colour_arg(v, default=None):
    """palette id | '#rrggbb' | (r, g, b) -> display-encoded rgb tuple"""
    if v is None:
        return default
    if isinstance(v, str):
        if v.startswith("#"):
            return tuple(int(v[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
        return fc.colour(v)
    return tuple(v)


def slider_weights(sl):
    """{key: -1..1} -> {shape name: 0..1}"""
    w = {}
    for key, neg, pos, *_ in fs.PAIRS:
        v = float((sl or {}).get(key, 0.0))
        if v > 0:
            w["fm_%s_%s" % (key, pos)] = min(1.0, v)
        elif v < 0:
            w["fm_%s_%s" % (key, neg)] = min(1.0, -v)
    return w


def set_keys(obj, w):
    if obj.data.shape_keys is None:
        return
    for b in obj.data.shape_keys.key_blocks:
        if b.name != "Basis":
            b.value = float(w.get(b.name, 0.0))


def tint_hair_material(mat, colour):
    nt = mat.node_tree
    bs = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bs is None:
        return
    lk = bs.inputs['Base Color'].links
    if not lk:
        return
    src = lk[0].from_socket
    bw = nt.nodes.new('ShaderNodeRGBToBW')
    nt.links.new(src, bw.inputs[0])
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.blend_type = 'MULTIPLY'
    mx.inputs[0].default_value = 1.0
    ml = float((s2l(fc.HAIR_MEAN) * LW).sum())
    lin = s2l(colour) / ml
    mx.inputs[7].default_value = (float(lin[0]), float(lin[1]), float(lin[2]), 1.0)
    nt.links.new(bw.outputs[0], mx.inputs[6])
    nt.links.new(mx.outputs[2], bs.inputs['Base Color'])


class Hero:
    """a base body file put together with a face"""

    def __init__(self, cls, sex, face=None, body_dir=OUT_CHARS, loc=(0, 0, 0)):
        self.cls, self.sex = cls, sex
        self.face = dict(face or {})
        path = os.path.join(body_dir, "hero_%s_%s_base.glb" % (cls, sex))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        objs = [o for o in bpy.data.objects if o not in before]
        self.arm = next(o for o in objs if o.type == 'ARMATURE')
        self.meshes = [o for o in objs if o.type == 'MESH' and o.parent is self.arm]
        for o in objs:
            if o is not self.arm and o not in self.meshes:
                bpy.data.objects.remove(o, do_unlink=True)
        for pb in self.arm.pose.bones:
            pb.custom_shape = None
        self.arm.location = loc
        self.by = {o.name.split(".")[0]: o for o in self.meshes}
        self.extra = []
        self.apply(self.face)

    # ---- face
    def _swap(self, kind, aid):
        """hair / beard / brows asset of the face library in place of the body's own node"""
        if aid is None:
            return
        old = self.by.pop(kind, None)
        if old is not None:
            self.meshes.remove(old)
            bpy.data.objects.remove(old, do_unlink=True)
        if aid in ("none", ""):
            return
        path = os.path.join(FACE, "%s_%s.glb" % ({"hair": "hair", "beard": "beard", "brows": "brow"}[kind], aid))
        if not os.path.isfile(path):
            log("lookdev: missing", path)
            return
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        got = None
        for o in new:
            if o.type == 'MESH' and got is None:
                got = o
            else:
                bpy.data.objects.remove(o, do_unlink=True)
        if got is not None:
            rebind(got, self.arm)
            got.name = kind
            self.by[kind] = got
            self.meshes.append(got)

    def apply(self, face):
        f = face or {}
        for kind in ("hair", "beard", "brows"):
            self._swap(kind, f.get(kind))
        w = slider_weights(f.get("morph"))
        for o in self.meshes:
            set_keys(o, w)
        # skin: one atlas for every body_* mesh
        skin_mat = None
        for o in self.meshes:
            for m in o.data.materials:
                if m is not None and m.name.startswith("skin_"):
                    skin_mat = m
        if skin_mat is not None:
            self._recolour_skin(skin_mat, f)
        hc = colour_arg(f.get("hairColor"))
        if hc is not None:
            done = set()
            for kind in ("hair", "beard", "brows"):
                o = self.by.get(kind)
                if o is None:
                    continue
                for i, m in enumerate(list(o.data.materials)):
                    if m is None:
                        continue
                    m2 = m.copy()
                    o.data.materials[i] = m2
                    tint_hair_material(m2, hc)
        for o in self.meshes:
            for m in o.data.materials:
                if m is not None:
                    m.use_backface_culling = True

    def _recolour_skin(self, mat, f):
        nt = mat.node_tree
        bs = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        tex = bs.inputs['Base Color'].links[0].from_node
        a = img_pixels(tex.image)[..., :3]
        size = a.shape[0]
        tm = _resize(read_file(os.path.join(FACE, "tint_mask_%s.png" % self.sex))[..., :3], size)
        lin = s2l(a)
        tone = colour_arg(f.get("skin"))
        if tone is not None:
            k = s2l(tone) / s2l(fc.R0)
            lin = lin * (1 - tm[..., 0:1]) + lin * k * tm[..., 0:1]
        eye = colour_arg(f.get("eyeColor"))
        if eye is not None:
            base_l = (s2l(a) * LW).sum(-1, keepdims=True)
            lin = lin * (1 - tm[..., 1:2]) + base_l * s2l(eye) * 2.2 * tm[..., 1:2]
        out = l2s(lin)
        for oid, v in (f.get("overlays") or {}).items():
            p = os.path.join(FACE, "ov_%s.png" % oid)
            if not os.path.isfile(p) or v <= 0:
                continue
            ov = _resize(read_file(p), size)
            al = np.clip(ov[..., 3:4] * float(v), 0, 1)
            out = out * (1 - al) + ov[..., :3] * al
        img = new_image("skin_look", out)
        tex.image = img

    # ---- pose / frame
    def pose(self, action, t=0.5):
        set_pose(self.arm, action, t)

    def head_pos(self):
        b = self.arm.pose.bones["Head"]
        return np.array(self.arm.matrix_world @ b.head)

    def remove(self):
        for o in self.meshes:
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.objects.remove(self.arm, do_unlink=True)


def hero_views(hero):
    """camera presets that follow the (posed) head: name -> (target, yaw, pitch, dist, lens)"""
    hp = hero.head_pos()
    ht = (float(hp[0]), float(hp[1]) - 0.025, float(hp[2]) + 0.097)
    base = hero.arm.location
    return {
        "face": (ht, 0, 2, 0.80, 85), "faceq": (ht, 30, 4, 0.80, 85), "faceq2": (ht, -30, 4, 0.80, 85), "faceside": (ht, 90, 0, 0.85, 85),
        "portrait": ((ht[0], ht[1], ht[2] - 0.07), 18, 6, 1.30, 85), "bust": ((ht[0], ht[1], ht[2] - 0.13), 20, 6, 1.9, 85),
        "back": (ht, 180, 4, 0.9, 85), "backq": (ht, 150, 6, 0.9, 85),
        "body": ((base[0], base[1], 0.93), 22, 8, 4.5, 62), "bodyback": ((base[0], base[1], 0.93), 202, 8, 4.5, 62),
        "game": ((base[0], base[1], 0.85), 35, 52, 20.0, 165.0), "game2": ((base[0], base[1], 0.9), 35, 52, 20.0, 330.0),
    }
