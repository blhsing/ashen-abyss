using Godot;
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace AshenAbyss;

/// <summary>One slider of the face designer: a feature key driving the blend-shape pair fm_&lt;key&gt;_&lt;Neg&gt; / fm_&lt;key&gt;_&lt;Pos&gt;.</summary>
public sealed class MorphDef
{
    public string Key, Group, Label, NegLabel, PosLabel;
    public string Neg, Pos;                  // pole suffixes (blend shapes fm_<Key>_<Neg>, fm_<Key>_<Pos>)
    public float Default;
    public float PrettyMin = -0.45f, PrettyMax = 0.45f;     // 隨機 (attractive) range; 狂野 uses -1..+1
    public string ShapeNeg => $"fm_{Key}_{Neg}";
    public string ShapePos => $"fm_{Key}_{Pos}";
}

/// <summary>A face asset: a hair, beard or brow mesh, or an overlay texture.</summary>
public sealed class FaceAsset
{
    public string Id, Name, Sex = "mf";      // sex availability: "m", "f" or "mf"
    public string File, Node;                // the .glb and (optionally) the mesh node inside it
    public string Thumb;                     // thumbnail picture (null: the designer renders the mesh)
    public string Tex;                       // overlays: the texture (head UV space, alpha = coverage)
    public bool Fit;                         // taken from another body: fitted to the hero's head by the head bounds
    public bool For(Sex s) => Sex.Contains(HeroLook.Key(s));
}

public sealed class Swatch { public string Id, Name; public Color Color; }

public sealed class FacePreset
{
    public string Id, Name, Sex = "mf", Thumb;
    public FaceData Face;
    public bool For(Sex s) => Sex.Contains(HeroLook.Key(s));
}

/// <summary>
/// The face designer's data: sliders (blend-shape pairs), hair / beard / brow / overlay assets, colour palettes and
/// presets. Read from res://assets/chars/face/face_manifest.json (ART-CHAR, CONTRACT §1) when it exists; until then the
/// built-in placeholder set below is used: the sliders drive placeholder blend shapes made at run time (FaceRig.cs), the
/// hair, beards and brows are the ones of today's eight base bodies, fitted to each head. Switching to the art is a data
/// change: the same ids and the same API.
///
/// JSON schema (all keys optional except ids):
/// { "morphs":   [ { "key","group","label","neg","pos","negLabel","posLabel","default","pretty":[min,max] } ],
///   "hair"/"beards"/"brows"/"overlays": [ { "id","name","sex":"m|f|mf","file","node","thumb","tex" } ],
///   "palettes": { "hair"|"eye"|"skin": [ { "id","name","color":"#rrggbb" } ] },
///   "bodies":   [ { "file":"hero_x_f_base", "skinMean":"#rrggbb", "hairMean":"#rrggbb", "tintMask":"res://…png" } ],
///   "presets":  [ { "id","name","sex","morph":{key:value},"hair","beard","brows","hairColor","eyeColor","skin","overlays":{id:value} } ] }
/// </summary>
public static class FaceManifest
{
    public const string Path = "res://assets/chars/face/face_manifest.json";

    public static readonly List<MorphDef> Morphs = new();
    public static readonly List<FaceAsset> Hair = new(), Beards = new(), Brows = new(), Overlays = new();
    public static readonly List<Swatch> HairColors = new(), EyeColors = new(), SkinTones = new();
    public static readonly List<FacePreset> Presets = new();
    private static readonly Dictionary<string, (Color skin, Color hair, string mask)> Bodies = new();
    private static bool _loaded;
    /// <summary>True when the data came from ART-CHAR's manifest (false: the built-in placeholders).</summary>
    public static bool FromFile { get; private set; }
    public static string Source { get; private set; } = "";

    public static void Ensure() { if (!_loaded) Reload(); }

    public static void Reload()
    {
        _loaded = true;
        Morphs.Clear(); Hair.Clear(); Beards.Clear(); Brows.Clear(); Overlays.Clear();
        HairColors.Clear(); EyeColors.Clear(); SkinTones.Clear(); Presets.Clear(); Bodies.Clear();
        FromFile = false;
        BuiltIn();
        try
        {
            if (Godot.FileAccess.FileExists(Path))
            {
                string text = Godot.FileAccess.GetFileAsString(Path);
                if (JsonNode.Parse(text, null, new JsonDocumentOptions { AllowTrailingCommas = true, CommentHandling = JsonCommentHandling.Skip }) is JsonObject o)
                {
                    ReadFile(o);
                    FromFile = true;
                }
            }
        }
        catch (Exception e) { Log.Error("chargen", $"{Path} unreadable: the built-in placeholder face set is used", e); }
        Source = FromFile ? Path : "built-in placeholders";
        Log.Info("chargen", $"face manifest: {Source}: {Morphs.Count} sliders, {Hair.Count} hair, {Beards.Count} beards, {Brows.Count} brows, {Overlays.Count} overlays, " +
            $"{HairColors.Count}/{EyeColors.Count}/{SkinTones.Count} colours, {Presets.Count} presets");
    }

    public static MorphDef Morph(string key) { Ensure(); return Morphs.FirstOrDefault(m => m.Key == key); }
    public static IEnumerable<string> Groups { get { Ensure(); return Morphs.Select(m => m.Group).Distinct(); } }
    public static FaceAsset Asset(List<FaceAsset> list, string id) => id == null ? null : list.FirstOrDefault(a => a.Id == id);
    public static FacePreset Preset(string id) { Ensure(); return id == null ? null : Presets.FirstOrDefault(p => p.Id == id); }
    public static IEnumerable<FacePreset> PresetsFor(Sex s) { Ensure(); return Presets.Where(p => p.For(s)); }

    public static Color? PaletteColor(string id)
    {
        Ensure();
        foreach (var l in new[] { HairColors, EyeColors, SkinTones }) foreach (var s in l) if (s.Id == id) return s.Color;
        return null;
    }

    public static (Color skin, Color hair)? BodyMean(string file) { Ensure(); return file != null && Bodies.TryGetValue(file, out var b) ? (b.skin, b.hair) : null; }
    /// <summary>The texture means of any body of the manifest (ART-CHAR bakes all skins at one reference tone, all hair grey).</summary>
    public static (Color skin, Color hair)? AnyBodyMean { get { Ensure(); foreach (var b in Bodies.Values) return (b.skin, b.hair); return null; } }
    public static string TintMask(string file) { Ensure(); return file != null && Bodies.TryGetValue(file, out var b) ? b.mask : null; }

    public static string DefaultId(ClassId c, Sex s) => $"default_{Names.ClassKey(c)}_{HeroLook.Key(s)}";

    /// <summary>The pretty default face of a class and sex (its preset; an empty face of that preset id while it is missing).</summary>
    public static FaceData DefaultFace(ClassId c, Sex s)
    {
        Ensure();
        if (s == Sex.Unset) s = HeroLook.NativeSex(c);
        var p = Preset(DefaultId(c, s));
        var f = p?.Face?.Clone() ?? new FaceData();
        f.Preset = DefaultId(c, s);
        return f;
    }

    // ───────────────────────── the built-in placeholder set ─────────────────────────

    private static void M(string group, string key, string label, string neg, string negLabel, string pos, string posLabel, float pretty = 0.45f) =>
        Morphs.Add(new MorphDef { Group = group, Key = key, Label = label, Neg = neg, NegLabel = negLabel, Pos = pos, PosLabel = posLabel, PrettyMin = -pretty, PrettyMax = pretty });

    /// <summary>The minimum feature list of CONTRACT §1, and today's hair as assets.</summary>
    private static void BuiltIn()
    {
        M("臉型", "face_long", "臉型長短", "round", "圓", "long", "長");
        M("臉型", "face_width", "臉寬", "narrow", "窄", "wide", "寬");
        M("臉型", "forehead", "額頭", "flat", "平", "round", "圓");      // poles as ART-CHAR ships them (fm_forehead_flat / _round)
        M("臉型", "cheek_height", "顴骨高度", "low", "低", "high", "高");
        M("臉型", "cheek_width", "顴骨寬度", "narrow", "窄", "wide", "寬");
        M("臉型", "jaw_width", "下顎寬度", "narrow", "窄", "wide", "寬");
        M("臉型", "chin_len", "下巴長度", "short", "短", "long", "長");
        M("臉型", "chin_width", "下巴寬度", "narrow", "窄", "wide", "寬");
        M("臉型", "chin_point", "下巴尖圓", "round", "圓", "pointed", "尖");
        M("眼睛", "eye_size", "眼睛大小", "small", "小", "big", "大", 0.55f);
        M("眼睛", "eye_spacing", "兩眼間距", "close", "近", "wide", "遠");
        M("眼睛", "eye_height", "眼睛高低", "down", "低", "up", "高");
        M("眼睛", "eye_tilt", "眼角", "down", "下垂", "up", "上揚");
        M("眼睛", "eye_depth", "眼窩深淺", "shallow", "淺", "deep", "深");
        M("眼睛", "eye_lid", "眼瞼", "open", "明亮", "heavy", "低垂");
        M("眉毛", "brow_height", "眉毛高低", "down", "低", "up", "高");
        M("眉毛", "brow_angle", "眉形", "down", "平緩", "up", "上挑");
        M("眉毛", "brow_thick", "眉毛粗細", "thin", "細", "thick", "粗");
        M("鼻子", "nose_len", "鼻長", "short", "短", "long", "長");
        M("鼻子", "nose_width", "鼻寬", "narrow", "窄", "wide", "寬");
        M("鼻子", "nose_bridge", "鼻樑", "low", "低", "high", "高");
        M("鼻子", "nose_tip", "鼻尖", "down", "下垂", "up", "上翹");
        M("鼻子", "nostril", "鼻翼", "narrow", "窄", "wide", "寬");
        M("嘴巴", "mouth_width", "嘴寬", "narrow", "窄", "wide", "寬");
        M("嘴巴", "lip_upper", "上唇", "thin", "薄", "full", "豐");
        M("嘴巴", "lip_lower", "下唇", "thin", "薄", "full", "豐");
        M("嘴巴", "mouth_corner", "嘴角", "down", "下垂", "up", "上揚");
        M("耳朵", "ear_size", "耳朵大小", "small", "小", "big", "大");
        M("耳朵", "ear_point", "耳尖", "round", "圓", "pointed", "尖", 0.3f);
        M("其他", "neck_width", "頸部粗細", "narrow", "細", "wide", "粗");
        M("其他", "age", "歲月", "smooth", "光潔", "weathered", "風霜", 0.3f);

        // today's eight base bodies carry five hair styles, one beard and two brow shapes (tools/chargen PROGRESS: mesh census)
        string F(string cls) => $"res://assets/chars/hero_{cls}_base.glb";
        Hair.Add(new FaceAsset { Id = "none", Name = "光頭", Sex = "mf" });
        Hair.Add(new FaceAsset { Id = "cls_emberblade", Name = "短髮", File = F("emberblade"), Node = "hair", Fit = true });
        Hair.Add(new FaceAsset { Id = "cls_pactbinder", Name = "及耳中髮", File = F("pactbinder"), Node = "hair", Fit = true });
        Hair.Add(new FaceAsset { Id = "cls_wildsoul", Name = "披肩長髮", File = F("wildsoul"), Node = "hair", Fit = true });
        Hair.Add(new FaceAsset { Id = "cls_hunter", Name = "束髮長辮", File = F("hunter"), Node = "hair", Fit = true });
        Hair.Add(new FaceAsset { Id = "cls_forgebody", Name = "頂髻", File = F("forgebody"), Node = "hair", Fit = true });
        Beards.Add(new FaceAsset { Id = "none", Name = "無鬍鬚", Sex = "mf" });
        Beards.Add(new FaceAsset { Id = "cls_emberblade", Name = "短鬚", Sex = "m", File = F("emberblade"), Node = "beard", Fit = true });
        Brows.Add(new FaceAsset { Id = "cls_emberblade", Name = "劍眉", File = F("emberblade"), Node = "brows", Fit = true });
        Brows.Add(new FaceAsset { Id = "cls_hunter", Name = "柳眉", File = F("hunter"), Node = "brows", Fit = true });
        Brows.Add(new FaceAsset { Id = "none", Name = "無眉", Sex = "mf" });

        void S(List<Swatch> l, string id, string name, string hex) => l.Add(new Swatch { Id = id, Name = name, Color = Color.FromHtml(hex) });
        S(HairColors, "hc_ink", "墨黑", "#17130f"); S(HairColors, "hc_umber", "深棕", "#3a2517"); S(HairColors, "hc_chestnut", "栗棕", "#5b3520");
        S(HairColors, "hc_copper", "赤銅", "#7c3b1b"); S(HairColors, "hc_ash_gold", "燼金", "#94743f"); S(HairColors, "hc_flax", "亞麻", "#b59a6c");
        S(HairColors, "hc_frost", "霜白", "#c8c3ba"); S(HairColors, "hc_iron", "鐵灰", "#5c5853"); S(HairColors, "hc_wine", "暗緋", "#561916"); S(HairColors, "hc_raven", "鴉青", "#1b2129");
        S(EyeColors, "ec_amber", "琥珀", "#a8641e"); S(EyeColors, "ec_umber", "深褐", "#4a2b17"); S(EyeColors, "ec_hazel", "榛綠", "#6b6331"); S(EyeColors, "ec_jade", "翠綠", "#3f7a4c");
        S(EyeColors, "ec_storm", "灰藍", "#5b7286"); S(EyeColors, "ec_ice", "冰藍", "#8fb3cf"); S(EyeColors, "ec_ash", "燼灰", "#7a7672"); S(EyeColors, "ec_ember", "燼紅", "#9c2e18");
        S(SkinTones, "sk_porcelain", "瓷白", "#efd2bf"); S(SkinTones, "sk_ivory", "象牙", "#e3bc9f"); S(SkinTones, "sk_apricot", "暖杏", "#d5a483"); S(SkinTones, "sk_honey", "蜜色", "#c08a64");
        S(SkinTones, "sk_wheat", "小麥", "#a5704d"); S(SkinTones, "sk_bronze", "古銅", "#875536"); S(SkinTones, "sk_umber", "深褐", "#683e27"); S(SkinTones, "sk_ebony", "烏木", "#482b1c");

        // presets: the default of every class and sex (until ART-CHAR's pretty faces land: softened, balanced proportions)
        // and seven more per sex
        foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
            foreach (var s in new[] { Sex.Male, Sex.Female })
                Presets.Add(new FacePreset { Id = DefaultId(c, s), Name = $"{Names.Class(c)}（預設）", Sex = HeroLook.Key(s), Face = DefaultBuiltIn(c, s) });
        P("m", "m_noble", "貴胄", ("jaw_width", 0.25f), ("chin_len", 0.15f), ("nose_bridge", 0.3f), ("cheek_height", 0.3f), ("brow_angle", 0.15f), hair: "cls_emberblade", beard: "none", hc: "hc_umber", sk: "sk_ivory");
        P("m", "m_ranger", "遊俠", ("face_long", 0.2f), ("eye_tilt", 0.2f), ("nose_len", 0.15f), ("cheek_width", -0.15f), ("mouth_corner", 0.15f), hair: "cls_pactbinder", beard: "cls_emberblade", hc: "hc_chestnut", sk: "sk_honey");
        P("m", "m_veteran", "老兵", ("jaw_width", 0.4f), ("brow_height", -0.2f), ("eye_depth", 0.35f), ("age", 0.55f), ("nose_width", 0.2f), hair: "cls_emberblade", beard: "cls_emberblade", hc: "hc_iron", sk: "sk_wheat");
        P("m", "m_youth", "少年", ("face_long", -0.2f), ("eye_size", 0.3f), ("chin_len", -0.15f), ("jaw_width", -0.25f), ("lip_lower", 0.15f), hair: "cls_pactbinder", beard: "none", hc: "hc_flax", sk: "sk_porcelain");
        P("m", "m_nomad", "荒原人", ("cheek_width", 0.3f), ("nose_bridge", 0.25f), ("eye_spacing", 0.15f), ("chin_width", 0.2f), hair: "cls_wildsoul", beard: "cls_emberblade", hc: "hc_ink", sk: "sk_bronze");
        P("m", "m_monk", "苦行者", ("face_long", 0.25f), ("cheek_height", 0.35f), ("eye_lid", 0.2f), ("lip_upper", -0.15f), hair: "none", beard: "none", hc: "hc_ink", sk: "sk_umber");
        P("m", "m_ashen", "灰燼之子", ("eye_size", 0.15f), ("eye_tilt", 0.3f), ("chin_point", 0.25f), ("ear_point", 0.35f), ("brow_angle", 0.3f), hair: "cls_hunter", beard: "none", hc: "hc_frost", sk: "sk_ebony");
        P("f", "f_noble", "貴女", ("eye_size", 0.35f), ("chin_point", 0.25f), ("jaw_width", -0.3f), ("lip_upper", 0.2f), ("lip_lower", 0.3f), ("nose_width", -0.2f), hair: "cls_hunter", hc: "hc_umber", sk: "sk_porcelain");
        P("f", "f_huntress", "女獵手", ("eye_tilt", 0.3f), ("cheek_height", 0.3f), ("face_long", 0.1f), ("nose_tip", 0.2f), hair: "cls_pactbinder", hc: "hc_copper", sk: "sk_honey");
        P("f", "f_warden", "守望者", ("jaw_width", 0.1f), ("brow_height", -0.1f), ("eye_depth", 0.2f), ("mouth_width", 0.1f), hair: "cls_emberblade", hc: "hc_ink", sk: "sk_wheat");
        P("f", "f_seer", "先知", ("eye_size", 0.45f), ("eye_spacing", 0.15f), ("face_long", 0.2f), ("ear_point", 0.4f), ("lip_lower", 0.2f), hair: "cls_wildsoul", hc: "hc_frost", sk: "sk_ivory");
        P("f", "f_sunborn", "日裔", ("cheek_width", 0.2f), ("lip_upper", 0.35f), ("lip_lower", 0.35f), ("nose_width", 0.1f), ("eye_size", 0.25f), hair: "cls_hunter", hc: "hc_ink", sk: "sk_umber");
        P("f", "f_valkyr", "戰姬", ("cheek_height", 0.4f), ("chin_len", 0.15f), ("nose_bridge", 0.3f), ("brow_angle", 0.25f), hair: "cls_forgebody", hc: "hc_ash_gold", sk: "sk_apricot");
        P("f", "f_shade", "影姝", ("eye_tilt", 0.4f), ("eye_lid", 0.25f), ("chin_point", 0.3f), ("face_width", -0.2f), ("mouth_corner", 0.2f), hair: "cls_wildsoul", hc: "hc_raven", sk: "sk_ebony");
    }

    private static void P(string sex, string id, string name, (string k, float v) a, (string k, float v) b, (string k, float v) c, (string k, float v) d,
        string hair = null, string beard = null, string hc = null, string sk = null) => P2(sex, id, name, new[] { a, b, c, d }, hair, beard, hc, sk);
    private static void P(string sex, string id, string name, (string k, float v) a, (string k, float v) b, (string k, float v) c, (string k, float v) d, (string k, float v) e,
        string hair = null, string beard = null, string hc = null, string sk = null) => P2(sex, id, name, new[] { a, b, c, d, e }, hair, beard, hc, sk);
    private static void P(string sex, string id, string name, (string k, float v) a, (string k, float v) b, (string k, float v) c, (string k, float v) d, (string k, float v) e, (string k, float v) f,
        string hair = null, string beard = null, string hc = null, string sk = null) => P2(sex, id, name, new[] { a, b, c, d, e, f }, hair, beard, hc, sk);

    private static void P2(string sex, string id, string name, (string k, float v)[] morphs, string hair, string beard, string hc, string sk)
    {
        var f = new FaceData { Preset = id, Hair = hair, Beard = beard ?? (sex == "f" ? "none" : null), HairColor = hc, SkinTone = sk };
        foreach (var (k, v) in morphs) f.Set(k, v);
        Presets.Add(new FacePreset { Id = id, Name = name, Sex = sex, Face = f });
    }

    /// <summary>
    /// Interim default faces: the class's own hair and colours (its textures), with softened proportions that read as
    /// more attractive (larger, slightly lifted eyes, a finer nose, fuller lips, a defined jaw for men and a softer one for
    /// women). ART-CHAR's presets of the same id replace these.
    /// </summary>
    private static FaceData DefaultBuiltIn(ClassId c, Sex s)
    {
        var f = new FaceData();
        bool native = s == HeroLook.NativeSex(c);
        if (s == Sex.Female)
        {
            f.Set("eye_size", 0.3f); f.Set("eye_tilt", 0.15f); f.Set("nose_width", -0.2f); f.Set("nose_tip", 0.15f);
            f.Set("lip_upper", 0.2f); f.Set("lip_lower", 0.25f); f.Set("jaw_width", -0.25f); f.Set("chin_point", 0.2f); f.Set("cheek_height", 0.2f);
            if (!native) { f.Beard = "none"; f.Hair = "cls_hunter"; }      // the new bodies come bald: a hair style until ART-CHAR's presets
        }
        else
        {
            f.Set("eye_size", 0.12f); f.Set("jaw_width", 0.2f); f.Set("chin_len", 0.1f); f.Set("nose_bridge", 0.2f); f.Set("cheek_height", 0.2f);
            f.Set("brow_height", -0.08f); f.Set("lip_lower", 0.1f);
            if (!native) f.Hair = "cls_emberblade";
        }
        return f;
    }

    // ───────────────────────── ART-CHAR's manifest ─────────────────────────

    private static void ReadFile(JsonObject o)
    {
        static string Str(JsonNode n, string k) => n?[k] is JsonValue v && v.TryGetValue(out string s) ? s : null;
        static float Num(JsonNode n, string k, float def) => n?[k] is JsonValue v && v.TryGetValue(out double d) ? (float)d : def;
        if (o["morphs"] is JsonArray ms && ms.Count > 0)
        {
            Morphs.Clear();
            foreach (var m in ms)
            {
                string key = Str(m, "key");
                if (string.IsNullOrEmpty(key)) continue;
                var def = new MorphDef
                {
                    Key = key, Group = Str(m, "group") ?? "其他", Label = Str(m, "label") ?? key, Neg = Str(m, "neg") ?? "neg", Pos = Str(m, "pos") ?? "pos",
                    NegLabel = Str(m, "negLabel") ?? "−", PosLabel = Str(m, "posLabel") ?? "＋", Default = Num(m, "default", 0f),
                };
                if (m["pretty"] is JsonArray pr && pr.Count == 2) { def.PrettyMin = (float)pr[0].GetValue<double>(); def.PrettyMax = (float)pr[1].GetValue<double>(); }
                Morphs.Add(def);
            }
        }
        void Assets(string key, List<FaceAsset> list)
        {
            if (o[key] is not JsonArray arr || arr.Count == 0) return;
            list.Clear();
            foreach (var a in arr)
            {
                string id = Str(a, "id");
                if (string.IsNullOrEmpty(id)) continue;
                list.Add(new FaceAsset { Id = id, Name = Str(a, "name") ?? id, Sex = Str(a, "sex") ?? "mf", File = Str(a, "file"), Node = Str(a, "node"), Thumb = Str(a, "thumb"), Tex = Str(a, "tex") });
            }
        }
        Assets("hair", Hair); Assets("beards", Beards); Assets("brows", Brows); Assets("overlays", Overlays);
        if (o["palettes"] is JsonObject pal)
            foreach (var (key, list) in new[] { ("hair", HairColors), ("eye", EyeColors), ("skin", SkinTones) })
            {
                if (pal[key] is not JsonArray arr || arr.Count == 0) continue;
                list.Clear();
                foreach (var s in arr)
                {
                    string id = Str(s, "id"), hex = Str(s, "color");
                    if (id == null || hex == null) continue;
                    try { list.Add(new Swatch { Id = id, Name = Str(s, "name") ?? id, Color = Color.FromHtml(hex) }); } catch { }
                }
            }
        if (o["bodies"] is JsonArray bodies)
            foreach (var b in bodies)
            {
                string file = Str(b, "file");
                if (file == null) continue;
                Color sk = Color.FromHtml(Str(b, "skinMean") ?? "#7d5d48"), ha = Color.FromHtml(Str(b, "hairMean") ?? "#37312b");
                Bodies[file] = (sk, ha, Str(b, "tintMask"));
            }
        if (o["presets"] is JsonArray ps)
            foreach (var p in ps)
            {
                string id = Str(p, "id");
                if (string.IsNullOrEmpty(id)) continue;
                var f = new FaceData { Preset = id, Hair = Str(p, "hair"), Beard = Str(p, "beard"), Brows = Str(p, "brows"), HairColor = Str(p, "hairColor"), EyeColor = Str(p, "eyeColor"), SkinTone = Str(p, "skin") };
                if (p["morph"] is JsonObject mo) foreach (var kv in mo) if (kv.Value is JsonValue v && v.TryGetValue(out double d)) f.Set(kv.Key, (float)d);
                if (p["overlays"] is JsonObject ov) foreach (var kv in ov) if (kv.Value is JsonValue v && v.TryGetValue(out double d)) f.SetOverlay(kv.Key, (float)d);
                Presets.RemoveAll(x => x.Id == id);           // the art's preset replaces the built-in one of the same id
                Presets.Add(new FacePreset { Id = id, Name = Str(p, "name") ?? id, Sex = Str(p, "sex") ?? "mf", Face = f, Thumb = Str(p, "thumb") });
            }
    }

    // ───────────────────────── random faces ─────────────────────────

    /// <summary>
    /// A random face for a class and sex: every slider within its attractive range (wild: anywhere in −1..+1), a hair,
    /// beard (men) and colours of the palettes. Starts from the class's default preset so the hero stays recognisable.
    /// </summary>
    public static FaceData Random(ClassId c, Sex s, Random rng, bool wild = false)
    {
        Ensure();
        var f = wild ? new FaceData() : DefaultFace(c, s);
        f.Preset = null;
        foreach (var m in Morphs)
        {
            float v = wild ? (float)(rng.NextDouble() * 2.0 - 1.0) : m.PrettyMin + (float)rng.NextDouble() * (m.PrettyMax - m.PrettyMin);
            // an attractive face keeps most features near the default: half of them move only a little
            if (!wild && rng.NextDouble() < 0.5) v *= 0.35f;
            if (!wild) v = Math.Clamp(f.Get(m.Key) * 0.5f + v * 0.6f, m.PrettyMin, m.PrettyMax);
            f.Set(m.Key, v);
        }
        // a style of the list (the class default's kept now and then); bald only as a wild roll (or the list's own "none" for men)
        var def = DefaultFace(c, s);
        var hair = Hair.Where(a => a.For(s) && (wild || s == Sex.Male || a.Id != "none")).ToList();
        if (hair.Count > 0) f.Hair = rng.NextDouble() < 0.25 ? def.Hair : hair[rng.Next(hair.Count)].Id;
        var brows = Brows.Where(a => a.For(s) && a.Id != "none").ToList();
        if (brows.Count > 0) f.Brows = rng.NextDouble() < 0.3 ? def.Brows : brows[rng.Next(brows.Count)].Id;
        var beards = Beards.Where(a => a.For(s)).ToList();
        f.Beard = s == Sex.Female ? "none" : beards.Count > 0 && rng.NextDouble() < 0.6 ? beards[rng.Next(beards.Count)].Id : "none";
        if (HairColors.Count > 0) f.HairColor = rng.NextDouble() < 0.25 ? null : HairColors[rng.Next(HairColors.Count)].Id;
        if (EyeColors.Count > 0) f.EyeColor = EyeColors[rng.Next(EyeColors.Count)].Id;
        if (SkinTones.Count > 0) f.SkinTone = rng.NextDouble() < 0.2 ? null : SkinTones[rng.Next(SkinTones.Count)].Id;
        f.Overlays.Clear();
        foreach (var o in Overlays.Where(a => a.For(s)))
            if (rng.NextDouble() < (wild ? 0.4 : 0.15)) f.SetOverlay(o.Id, (float)(wild ? rng.NextDouble() : 0.2 + rng.NextDouble() * 0.4));
        return f;
    }
}
