"""rb.sh hair_sheet.py male | female
Render the exported library on the neutral base. Write hair_r7_m.png / hair_r7_f.png
and individual lossless frames under SHOTS. Requires the same Pillow installation as imgio.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lookdev import *
from mathutils import Vector
from imgio import Image, ImageDraw, ImageFont, FONT
from presets import DEFAULTS
import glbcheck

STYLES = ("buzz", "crop", "swept", "slick", "undercut", "mohawk", "topknot", "bun", "halfup",
          "ponytail", "braid", "bob", "shoulder", "long", "wavy")
# yaw, pitch, focal point, horizontal field in metres
DETAIL = {
    "m": {"crop": (18, 11, (0., -.077, 1.744), .165),
          "swept": (26, 6, (.020, -.088, 1.735), .170),
          "shoulder": (132, 0, (.063, .068, 1.557), .181)},
    "f": {"bob": (32, 1, (.020, -.084, 1.739), .158),
          "braid": (174, 0, (0., .135, 1.551), .172),
          "wavy": (48, 0, (.073, -.036, 1.613), .192)}
}
W, H = 308, 406
GROUP = 3*W + 8
GAP = 14
ROW = H + 86
BG = (18, 19, 23)
PANEL = (51, 54, 61)
INK = (231, 226, 211)
GOLD = (241, 190, 104)
DIM = (166, 176, 192)


def audit(aid, data):
    """Read back the shipped asset, including the references after externalization."""
    js, _ = glbcheck.read(os.path.join(FACE, "hair_" + aid + ".glb"))
    nodes = [n for n in js["nodes"] if "mesh" in n]
    if len(nodes) != 1 or nodes[0]["name"] != "hair" or "skin" not in nodes[0]:
        raise RuntimeError("expected one skinned hair node in " + aid)
    mesh = js["meshes"][nodes[0]["mesh"]]
    if set(mesh.get("extras", {}).get("targetNames", [])) != set(data["shapes"]):
        raise RuntimeError("exported morph names differ from metadata in " + aid)
    for prim in mesh["primitives"]:
        mat = js["materials"][prim["material"]]
        if (mat["name"] != "hair_" + aid or mat.get("alphaMode") != "MASK"
                or mat.get("alphaCutoff", .5) != .5 or mat.get("doubleSided", False)):
            raise RuntimeError("check hair material in " + aid)
    refs = {im.get("uri", "") for im in js["images"]}
    for suffix in ("_c.png", "_n.jpg", "_orm.jpg"):
        image = "hairtex_" + aid + suffix
        if image not in refs or not os.path.isfile(os.path.join(FACE, image)):
            raise RuntimeError("missing reference or file " + image)


def main():
    sex = KIND_SEX[args()[0]]
    tag = "hair_r7_" + sex
    folder = os.path.join(SHOTS, "_frames", tag)
    os.makedirs(folder, exist_ok=True)
    reset_scene()
    setup_render(W, H, samples=32)
    face_stage(key=2.9, rim=1.65, fill=1.12)
    cam = make_camera()
    sc = bpy.context.scene
    sc.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.sensor_fit = 'AUTO'
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.resolution_percentage = 100
    hero = Hero("emberblade", sex, dict(morph={}, skin="sk_honey" if sex == "f" else "sk_wheat",
                                       eyeColor="ec_hazel", hairColor="hc_chestnut"))
    sheet = Image.new("RGB", (3*(GROUP+GAP)+GAP, 78+5*ROW+GAP+590+GAP), BG)
    draw = ImageDraw.Draw(sheet)
    fonts = {k: ImageFont.truetype(FONT, k) for k in (18, 23, 29)}

    def label(x, y, text, size=18, colour=INK):
        draw.text((x, y), text, font=fonts[size], fill=colour)

    label(GAP, 12, "ASHEN ABYSS   /   R7     " + sex.upper() + "     •     Neutral head    /    Chestnut", 29)
    label(GAP+GROUP+GAP, 23, "FRONT     /     PROFILE     /     BACK                       Gold marks class defaults", 18, GOLD)
    label(GAP+2*(GROUP+GAP), 23, "64 px     /     Hair silhouette and overhead view at 52°", 18, DIM)

    def frame(name, yaw, pitch, centre, span, width, height, mask=False):
        a, b = math.radians(yaw), math.radians(pitch)
        eye = Vector((math.sin(a)*math.cos(b), -math.cos(a)*math.cos(b), math.sin(b)))
        cam.location = Vector(centre) + eye * 2.
        cam.rotation_mode = 'QUATERNION'
        cam.rotation_quaternion = (-eye).to_track_quat('-Z', 'Y')
        cam.data.ortho_scale = float(span)
        key = bpy.data.objects.get("key")
        if key is not None:
            key.rotation_mode = 'QUATERNION'
            key.rotation_quaternion = rake_dir(yaw, 38., 30.).normalized().to_track_quat('-Z', 'Y')
        sc.render.resolution_x, sc.render.resolution_y = width, height
        path = os.path.join(folder, aid + "_" + name + ".png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        with Image.open(path) as raw:
            rgba = raw.convert("RGBA")
        alpha = rgba.getchannel("A")
        if not alpha.getbbox():
            raise RuntimeError("empty frame " + path)
        panel = Image.new("RGB", rgba.size, INK if mask else PANEL)
        panel.paste(BG if mask else rgba.convert("RGB"), (0, 0, width, height), alpha)
        return panel

    detail = {}
    checks = ("bob", "shoulder", "long", "halfup", "wavy")
    tones = ("hc_frost", "hc_flax", "hc_ink", "hc_copper")
    colours = Image.new("RGB", (4*416, len(checks)*446), BG)
    captions = ImageDraw.Draw(colours)
    for i, style in enumerate(STYLES):
        aid = sex + "_" + style
        with open(os.path.join(AWORK, "hair_" + aid + ".json"), encoding="utf8") as src:
            data = json.load(src)
        if data["id"] != aid or not data["shapes"] or data["triangles"] > 13000:
            raise RuntimeError("check hair metadata for " + aid)
        audit(aid, data)
        hero._swap("hair", aid)
        hair = hero.by.get("hair")
        if hair is None or not hair.data.shape_keys:
            raise RuntimeError("missing exported mesh or morphs for " + aid)
        set_keys(hair, {})
        mat = hair.data.materials[0]
        mat.use_backface_culling = True
        if style in checks:
            # Each pass starts from the original material so tints never stack.
            for j, tone in enumerate(tones):
                preview = mat.copy()
                hair.data.materials[0] = preview
                tint_hair_material(preview, colour_arg(tone))
                tile = frame(tone, -23, 6, (0., -.027, 1.655), .339, 410, 410)
                x2, y2 = 416*j, 446*checks.index(style)
                colours.paste(tile, (x2, y2))
                captions.text((x2+5, y2+412), aid+"    /    "+tone, font=fonts[18], fill=INK)
                hair.data.materials[0] = mat
                bpy.data.materials.remove(preview)
        tint_hair_material(mat, colour_arg("hc_chestnut"))
        lo, hi = np.array(data["bbox"])
        z = min(1.542, lo[2])
        centre = (0., .5*(lo[1]+hi[1]), .5*(hi[2]+z))
        span = max(.343, hi[2]-z+.046, (max(hi[:2]-lo[:2])+.035)*H/W)
        row, col = divmod(i, 3)
        x, y = GAP+col*(GROUP+GAP), 78+row*ROW
        for j, (name, yaw) in enumerate((("front", 0), ("side", 90), ("back", 180))):
            sheet.paste(frame(name, yaw, 0, centre, span, W, H), (x+j*(W+4), y))
        if style in DETAIL[sex]:
            detail[style] = frame("detail", *DETAIL[sex][style], GROUP, 540)
        # Same scale for every overhead tile. The isolated mask fits the full hair.
        game = frame("game", 35, 52, (0., .0, 1.665), .48, 192, 192)
        body = [o for o in hero.meshes if o != hair]
        for o in body:
            o.hide_render = True
        mask = frame("silhouette", 58, 3, centre, max(.38, span), 192, 192, True)
        for o in body:
            o.hide_render = False
        for j, tile in enumerate((mask, game)):
            sheet.paste(tile.resize((64, 64), Image.LANCZOS), (x+GROUP-136+j*72, y+H+6))
        classes = [pid.split("_")[1] for pid, face in DEFAULTS.items() if face["hair"] == aid]
        label(x, y+H+3, aid + "    " + data["zh"], 23, GOLD if classes else INK)
        label(x, y+H+37, " / ".join(classes) or "Library", 18, DIM)
        label(x+400, y+H+37, "{:,} tris     {}²     {} shapes".format(
            data["triangles"], data["tex"], len(data["shapes"])), 18, DIM)
        log("sheet", aid, i+1, "of", len(STYLES))
    hero.remove()
    for j, style in enumerate(DETAIL[sex]):
        x, y = GAP+j*(GROUP+GAP), 78+5*ROW+GAP
        label(x, y, "DETAIL    /    " + sex + "_" + style, 23, GOLD)
        sheet.paste(detail[style], (x, y+42))
    out = os.path.join(SHOTS, tag + ".png")
    sheet.save(out)
    log("hair sheet", out)
    comparison = os.path.join(SHOTS, tag + "_colours.png")
    colours.save(comparison)
    log("hair colours", comparison)


main()
