using Godot;
using System;
using System.Collections.Generic;
using System.Linq;

namespace AshenAbyss;

// ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
//  CHARGEN runtime (CONTRACT §4 "Runtime"): the hero's sex picks the base body, the face is applied to it.
//
//  Morphs: one slider value v (−1..+1) per feature key drives the blend shapes fm_<key>_<neg> (weight −v) and
//  fm_<key>_<pos> (weight v) on every face mesh (body_head, body_neck, hair, beard, brows). When a mesh has no fm_*
//  blend shapes (today's bodies), placeholder ones are made at run time from smooth fields round the facial landmarks
//  of the head (FaceFields below); hair, beard and brows get the same fields, so they stay on the skin. Vertices on the
//  border to the meshes that do not morph (the neck's collar line on the torso) do not move, so no crack opens.
//  When ART-CHAR's head with real blend shapes arrives, these are used instead: a data change.
//
//  Assets: hair, beard and brow meshes replace the mesh of the body's own "hair", "beard" and "brows" nodes (so a
//  helm's hides keep working), skinned with the hero's bind poses. A mesh taken from another body is fitted to this
//  head by the head bounds. Colours: the char shader's "recolor" instance value (skin tone on body_* meshes and the
//  skin carried by armour pieces; hair colour on hair, beard, brows); eye colour and overlays need ART-CHAR's tint
//  mask / overlay textures and are applied once they are listed in the manifest.
//
//  Caches: prepared meshes per body file and node (morph shapes are made once per body), fitted assets per asset and
//  body, blend-shape indices per mesh, overlay textures per signature. Setting a face only sets weights and instance
//  values (a few microseconds) unless an asset changes.
// ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════

public partial class CharModel
{
    /// <summary>CHARGEN: the sex the hero is shown as (Unset for every non-hero model).</summary>
    public Sex BodySex { get; private set; } = Sex.Unset;
    /// <summary>True when the base body is the sex-specific file of ART-CHAR (hero_&lt;class&gt;_&lt;m|f&gt;_base).</summary>
    public bool SexBody { get; private set; }
    /// <summary>False while the asked sex has no body yet and the class's 0.4 body stands in (CONTRACT §4 interim).</summary>
    public bool BodyFits { get; private set; } = true;
    /// <summary>The face shown (null: none applied, the body as it was exported).</summary>
    public FaceData Face { get; private set; }
    /// <summary>For logs and tests: what the last SetFace did.</summary>
    public string FaceReport { get; private set; } = "";
    /// <summary>True while assets of the face are still loading (they are put on as soon as they are there).</summary>
    public bool FacePending => _pendingFace != null;
    /// <summary>Time the last SetFace took, in microseconds.</summary>
    public ulong FaceUsec { get; private set; }

    private string _faceSig;
    private bool _maskSet;
    private FaceData _faceSrc;
    private FaceData _pendingFace;
    private bool _faceReady;
    private string _hairId = "~", _beardId = "~", _browsId = "~";
    private readonly Dictionary<string, MeshInstance3D> _faceMesh = new();     // head, neck, hair, beard, brows
    private readonly Dictionary<string, (Mesh mesh, Skin skin)> _ownFace = new();
    private Vector4 _skinRecolor = new(1, 1, 1, 0), _hairRecolor = new(1, 1, 1, 0), _iris = new(1, 1, 1, 0);
    private static readonly StringName PRecolor = "recolor", PIris = "iris", PRecolorRef = "recolor_ref";
    private readonly Dictionary<string, string> _assetFile = new();      // face node kind → the body file its mesh (and texture) came from

    /// <summary>A hero's model: the body of its class and sex, its face. Same id as before ("hero_&lt;class&gt;").</summary>
    public static CharModel CreateHero(ClassId c, Sex sex, FaceData face)
    {
        if (sex == Sex.Unset) sex = HeroLook.NativeSex(c);
        var m = new CharModel { ModelId = "hero_" + Names.ClassKey(c), Name = "Model", BodySex = sex };
        m.Build();
        if (face != null) Log.Guard("chargen", () => m.SetFace(face));
        return m;
    }

    public static CharModel CreateHero(Hero h) => h == null ? null : CreateHero(h.Class, HeroLook.SexOf(h.D), h.D.Face);

    /// <summary>The class of a hero model (null for anything else).</summary>
    public ClassId? HeroClass
    {
        get
        {
            if (ModelId == null || !ModelId.StartsWith("hero_", StringComparison.Ordinal)) return null;
            int i = Array.IndexOf(Names.ClassKeys, ModelId[5..]);
            return i < 0 ? null : (ClassId)i;
        }
    }

    /// <summary>The base body file to load (GearVisual.ResolveModular): by sex once ART-CHAR's bodies exist.</summary>
    private string BaseBodyId()
    {
        var c = HeroClass;
        if (c == null) return ModelId + "_base";
        if (BodySex == Sex.Unset) BodySex = HeroLook.NativeSex(c.Value);
        string id = HeroLook.BodyFile(c.Value, BodySex, out bool sb, out bool fits);
        SexBody = sb; BodyFits = fits;
        if (!fits && FaceWarned.Add(ModelId + HeroLook.Key(BodySex)))
            Log.Info("chargen", $"{ModelId} {HeroLook.Key(BodySex)}: no body of that sex yet (ART-CHAR), the class's 0.4 body stands in");
        return id;
    }
    private static readonly HashSet<string> FaceWarned = new();

    /// <summary>The armour sex key for this body: "m"/"f" on a sex-specific body, null on the 0.4 body (its own armour fits it).</summary>
    public string ArmorSexKey => SexBody ? HeroLook.Key(BodySex) : null;

    /// <summary>After the base body is instanced (PrepareModular): the face meshes get their morph shapes, missing asset nodes are added.</summary>
    private void PrepareFace()
    {
        if (!Modular || _phBase || Skeleton == null || HeroClass == null) return;
        ulong t0 = Time.GetTicksUsec();
        try
        {
            MeshInstance3D Find(string name) => _body.FirstOrDefault(m => IsInstanceValid(m) && FaceRigData.NodeKind(m.Name.ToString()) == name);
            var head = Find("head");
            if (head == null) return;
            foreach (var k in FaceRigData.Kinds)
            {
                var mi = Find(k);
                if (mi == null && k is "hair" or "beard" or "brows")
                {
                    // the body has none (a bald class, a woman's body without a beard): an empty node, so an asset can be put
                    // there later and a helm's hides apply to it like to the body's own
                    mi = new MeshInstance3D { Name = k, Skeleton = head.Skeleton, LodBias = 100f };
                    head.GetParent().AddChild(mi);
                    _body.Add(mi);
                }
                if (mi == null) continue;
                _faceMesh[k] = mi;
                _ownFace[k] = (mi.Mesh, mi.Skin);
            }
            var frame = FaceRigData.FrameOf(FileId, _body);
            foreach (var (k, mi) in _faceMesh)
            {
                if (mi.Mesh == null) continue;
                var prepared = FaceRigData.Prepared(FileId + "|" + mi.Name, mi.Mesh, k, frame);
                if (prepared != null && prepared != mi.Mesh) { mi.Mesh = prepared; _ownFace[k] = (prepared, mi.Skin); }
            }
            _faceReady = true;
        }
        catch (Exception e) { Log.Error("chargen", $"{ModelId}: preparing the face meshes failed (the face stays as exported)", e); }
        ulong us = Time.GetTicksUsec() - t0;
        if (us > 4000) Log.Info("chargen", $"{ModelId} ({FileId}): face meshes prepared in {us / 1000.0:0.0} ms");
    }

    /// <summary>
    /// Shows this face (morph weights, hair, beard and brow meshes, colours). Cheap when nothing changed; an asset whose
    /// file is not loaded yet is read on the loader thread and put on when it is there (the rest applies at once).
    /// </summary>
    public void SetFace(FaceData f)
    {
        if (f == null || !_faceReady) { Face = f; return; }
        if (ReferenceEquals(f, _faceSrc) && _pendingFace == null) return;      // the same record as last time: nothing to do (a changed face is always a new record)
        _faceSrc = f;
        string sig = f.Signature;
        if (sig == _faceSig && _pendingFace == null) return;
        ulong t0 = Time.GetTicksUsec();
        Face = f.Clone();
        _faceSig = sig;
        var report = new List<string>();
        bool waiting = false;
        // an id the body cannot show (the body has no mesh of its own there, an unknown or other-sex asset) falls back to the
        // class default's: a hero is never bald or browless by accident
        var def = HeroClass is { } hcl ? FaceManifest.DefaultFace(hcl, BodySex) : null;
        waiting |= !SwapAsset("hair", Effective("hair", f.Hair, def?.Hair, FaceManifest.Hair), FaceManifest.Hair, ref _hairId, report);
        waiting |= !SwapAsset("beard", Effective("beard", f.Beard, def?.Beard, FaceManifest.Beards), FaceManifest.Beards, ref _beardId, report);
        waiting |= !SwapAsset("brows", Effective("brows", f.Brows, def?.Brows, FaceManifest.Brows), FaceManifest.Brows, ref _browsId, report);
        ApplyMorphs(f, report);
        ApplyColours(f, report);
        ApplyOverlays(f, report);
        _pendingFace = waiting ? f : null;
        if (waiting) SetProcess(true);
        FaceUsec = Time.GetTicksUsec() - t0;
        FaceReport = string.Join(", ", report) + (waiting ? " (assets loading)" : "");
        Log.Debug("chargen", $"{ModelId} face {f.Preset ?? "custom"}: {FaceReport} in {FaceUsec / 1000.0:0.00} ms");
    }

    /// <summary>True when the body has a mesh of its own for this face node (the new bodies have brows, no hair, no beard).</summary>
    public bool HasOwnFace(string kind) => _ownFace.TryGetValue(kind, out var o) && o.mesh != null;

    private string Effective(string kind, string id, string fallback, List<FaceAsset> list)
    {
        bool Valid(string x) => x == "" || x == "none" || (x != null && FaceManifest.Asset(list, x) is { } a && a.For(BodySex));
        if (id == null) return HasOwnFace(kind) ? null : Valid(fallback) ? fallback : null;
        if (Valid(id)) return id;
        if (FaceWarned.Add("asset:" + kind + id)) Log.Info("chargen", $"{ModelId} {HeroLook.Key(BodySex)}: {kind} '{id}' is not in the face manifest for this sex, the class default '{fallback}' is shown");
        return Valid(fallback) ? fallback : HasOwnFace(kind) ? null : "none";
    }

    /// <summary>Called while assets of a face are still loading (from TickGear).</summary>
    private void TickFace()
    {
        if (_pendingFace == null) return;
        var f = _pendingFace;
        _faceSig = null; _faceSrc = null;
        SetFace(f);
    }

    /// <summary>The meshes a face colour or morph is applied to, by kind (head, neck, hair, beard, brows).</summary>
    public MeshInstance3D FaceMesh(string kind) => _faceMesh.TryGetValue(kind, out var mi) && IsInstanceValid(mi) ? mi : null;

    /// <summary>Sets every morph pair; returns how many blend shapes were driven.</summary>
    private void ApplyMorphs(FaceData f, List<string> report)
    {
        int n = 0;
        foreach (var mi in _faceMesh.Values)
        {
            if (!IsInstanceValid(mi) || mi.Mesh == null) continue;
            var idx = FaceRigData.Indices(mi.Mesh);
            if (idx.Count == 0) continue;
            foreach (var m in FaceManifest.Morphs)
            {
                float v = f.Get(m.Key);
                if (idx.TryGetValue(m.ShapePos, out int ip)) { mi.SetBlendShapeValue(ip, MathF.Max(0f, v)); n++; }
                if (idx.TryGetValue(m.ShapeNeg, out int ineg)) { mi.SetBlendShapeValue(ineg, MathF.Max(0f, -v)); n++; }
            }
        }
        report.Add($"{n} shapes");
    }

    /// <summary>Puts a hair / beard / brow asset on (null = the body's own). False while its file is still loading.</summary>
    private bool SwapAsset(string kind, string id, List<FaceAsset> list, ref string shown, List<string> report)
    {
        if (!_faceMesh.TryGetValue(kind, out var mi) || !IsInstanceValid(mi)) return true;
        string want = string.IsNullOrEmpty(id) ? (id == "" ? "none" : null) : id;
        if (want == shown) return true;
        if (want == null)
        {
            var own = _ownFace.GetValueOrDefault(kind);
            mi.Skin = null; mi.Mesh = own.mesh; mi.Skin = own.skin;      // skin off first: a mesh is never checked against a skin of fewer bones
            _assetFile.Remove(kind);
            if (own.mesh != null) ConvertMaterials(mi);
            shown = null;
            report.Add($"{kind}:own");
            return true;
        }
        if (want == "none") { mi.Mesh = null; shown = "none"; report.Add($"{kind}:none"); return true; }
        var asset = FaceManifest.Asset(list, want);
        if (asset == null || string.IsNullOrEmpty(asset.File)) { report.Add($"{kind}:{want}?"); shown = want; return true; }
        if (!FaceAssets.Ready(asset.File)) { report.Add($"{kind}:{want}…"); return false; }
        var fitted = FaceAssets.Fitted(asset, FileId, _body, kind);
        if (fitted.mesh == null) { report.Add($"{kind}:{want} missing"); shown = want; return true; }
        mi.Skin = null; mi.Mesh = fitted.mesh; mi.Skin = fitted.skin;
        _assetFile[kind] = asset.File.GetFile().GetBaseName();
        ConvertMaterials(mi);
        mi.CastShadow = GeometryInstance3D.ShadowCastingSetting.On;
        mi.ExtraCullMargin = 1.5f;
        if (!_meshes.Contains(mi)) _meshes.Add(mi);
        mi.SetInstanceShaderParameter(PTint, new Vector3(_tint.R, _tint.G, _tint.B));
        mi.SetInstanceShaderParameter(PFrozen, _frozen);
        mi.SetInstanceShaderParameter(PDissolve, _dissolve);
        SetRim(_rim);
        shown = want;
        report.Add($"{kind}:{want}");
        return true;
    }

    private void ApplyColours(FaceData f, List<string> report)
    {
        var mean = HeroLook.MeanOf(FileId);
        // a colour left open is the class default's (ART-CHAR's hair textures are neutral grey: "the texture's own" would be grey)
        var dc = HeroClass is { } hcl2 ? FaceManifest.DefaultFace(hcl2, BodySex) : null;
        string skinId = f.SkinTone ?? dc?.SkinTone, hairId = f.HairColor ?? dc?.HairColor, eyeId = f.EyeColor ?? dc?.EyeColor;
        _skinRecolor = HeroLook.TryColor(skinId, out var sk) ? HeroLook.Recolor(mean.skin, sk, false) : new Vector4(1, 1, 1, 0);
        _hairRecolor = HeroLook.TryColor(hairId, out var hc) ? HeroLook.Recolor(mean.hair, hc, true) : new Vector4(1, 1, 1, 0);
        _iris = HeroLook.TryColor(eyeId, out var ec) ? new Vector4(ec.SrgbToLinear().R, ec.SrgbToLinear().G, ec.SrgbToLinear().B, 1f) * new Vector4(2.2f, 2.2f, 2.2f, 1f) : new Vector4(1, 1, 1, 0);
        string mask = FaceManifest.TintMask(FileId);
        if (mask != null && !_maskSet && ResourceLoader.Exists(mask))
        {
            // ART-CHAR's tint mask belongs to the body file: set once on its (shared) skin materials
            _maskSet = true;
            var tex = GD.Load<Texture2D>(mask);
            foreach (var mi in _body)
                if (IsInstanceValid(mi) && mi.Mesh != null && mi.Name.ToString().StartsWith("body_", StringComparison.Ordinal))
                    for (int s = 0; s < mi.Mesh.GetSurfaceCount(); s++)
                        if (mi.GetActiveMaterial(s) is ShaderMaterial sm) { sm.SetShaderParameter("tone_mask", tex); sm.SetShaderParameter("tone_mask_on", 1f); }
        }
        foreach (var mi in _body) if (IsInstanceValid(mi)) ApplyRecolor(mi);
        foreach (var mi in _gearMeshes) if (IsInstanceValid(mi)) ApplyRecolor(mi);
        report.Add($"skin {skinId ?? "own"}, hair colour {hairId ?? "own"}, eyes {eyeId ?? "own"}{(FaceManifest.TintMask(FileId) == null ? " (no tint mask: eyes not tinted)" : "")}");
    }

    /// <summary>The skin or hair colour of the face on one mesh (body regions, hair nodes, an armour piece's carried skin).</summary>
    private static Shader _hairShader;
    private static bool _hairShaderTried;

    /// <summary>
    /// Hair, beard and brow strands: the char shader with a blended fringe instead of an alpha cut-out (depth pre-pass:
    /// the solid core writes depth, the frayed ends blend). Smooth at every quality and with no MSAA (the gameplay view
    /// has none), where alpha-to-coverage would do nothing. Made once from char.gdshader's own code.
    /// </summary>
    private static Shader HairShader
    {
        get
        {
            if (_hairShaderTried) return _hairShader;
            _hairShaderTried = true;
            var src = GD.Load<Shader>("res://shaders/char.gdshader");
            string code = src?.Code ?? "";
            const string mode = "render_mode depth_draw_opaque,", cut = "if (a.a < alpha_cut) discard;";
            if (!code.Contains(mode) || !code.Contains(cut)) { Log.Warn("chargen", "char.gdshader changed: hair keeps the alpha cut-out (no soft fringe)"); return null; }
            code = code.Replace(mode, "render_mode depth_prepass_alpha,").Replace(cut, "vec2 tx = 1.0 / vec2(textureSize(albedo_tex, 0)); vec2 rr = max(fwidth(UV) * 0.75, tx * 1.5); float sa = (a.a * 2.0 + texture(albedo_tex, UV + vec2(rr.x, 0.0)).a + texture(albedo_tex, UV - vec2(rr.x, 0.0)).a + texture(albedo_tex, UV + vec2(0.0, rr.y)).a + texture(albedo_tex, UV - vec2(0.0, rr.y)).a) / 6.0; sa = smoothstep(0.08, 0.92, sa * albedo.a); if (sa < 0.03) discard; ALPHA = sa;");
            _hairShader = new Shader { Code = code, ResourceName = "char_hair" };
            return _hairShader;
        }
    }

    /// <summary>Puts the soft-fringe shader on the cut-out materials of a hair, beard or brow mesh (shared materials: once each).</summary>
    private static void SoftEdges(MeshInstance3D mi)
    {
        if (mi.Mesh == null || HairShader == null) return;
        for (int s = 0; s < mi.Mesh.GetSurfaceCount(); s++)
        {
            if (Log.Verbose) Log.Debug("chargen", $"soft fringe? {mi.Name} s{s}: {mi.GetSurfaceOverrideMaterial(s)?.GetType().Name} {(mi.GetSurfaceOverrideMaterial(s) as ShaderMaterial)?.Shader?.ResourcePath} cut {(mi.GetSurfaceOverrideMaterial(s) as ShaderMaterial)?.GetShaderParameter("alpha_cut")}");
            if (mi.GetSurfaceOverrideMaterial(s) is not ShaderMaterial sm || sm.Shader == HairShader) continue;
            if (!sm.Shader.ResourcePath.EndsWith("char.gdshader", StringComparison.Ordinal)) continue;
            if (sm.GetShaderParameter("alpha_cut").AsSingle() <= 0f) continue;
            sm.Shader = HairShader;
            Log.Debug("chargen", $"soft fringe on {mi.Name} surface {s} ({sm.ResourceName})");
        }
    }

    private void ApplyRecolor(MeshInstance3D mi)
    {
        string n = mi.Name.ToString().ToLowerInvariant();
        string kind = FaceRigData.NodeKind(n);
        bool hair = kind is "hair" or "beard" or "brows";
        bool skin = !hair && (n.StartsWith("body_") || n.EndsWith("_skin"));
        if (!hair && !skin) return;
        if (hair) SoftEdges(mi);
        var rc = hair ? _hairRecolor : _skinRecolor;
        if (hair && rc.W > 0f) rc.W = kind == "hair" ? 0.6f : 0.25f;      // contrast kept: strands of hair; brows and beards stay soft
        mi.SetInstanceShaderParameter(PRecolor, rc);
        // hair colour is scaled against the brightness of the texture the mesh wears (an asset may come from another body)
        float rref = hair && _hairRecolor.W > 0f ? HeroLook.HairRef(HeroLook.MeanOf(_assetFile.TryGetValue(kind, out var af) ? af : FileId).hair) : 0f;
        mi.SetInstanceShaderParameter(PRecolorRef, rref);
        if (kind == "head") mi.SetInstanceShaderParameter(PIris, _iris);
    }

    /// <summary>Called by ApplyGear: armour pieces that carry skin take the face's skin tone.</summary>
    private void RecolorGear(List<MeshInstance3D> fresh)
    {
        if (!_faceReady) return;
        foreach (var mi in fresh) if (IsInstanceValid(mi)) ApplyRecolor(mi);
    }

    private ShaderMaterial _overlayMat;
    /// <summary>How many complexion layers the char shader blends at once.</summary>
    public const int OverlaySlots = 6;
    private void ApplyOverlays(FaceData f, List<string> report)
    {
        var head = FaceMesh("head");
        if (head == null || head.Mesh == null) return;
        var layers = FaceManifest.Overlays.Where(o => o.Tex != null && f.Overlay(o.Id) > 0.005f).Select(o => (o, f.Overlay(o.Id))).ToList();
        if (layers.Count == 0)
        {
            if (_overlayMat != null && head.GetSurfaceOverrideMaterial(0) is ShaderMaterial cur0 && cur0.HasMeta("face_overlays")) cur0.SetShaderParameter("overlay_on", 0f);
            _overlayMat?.SetShaderParameter("overlay_on", 0f);
            return;
        }
        // the shader blends up to six layers itself (no picture is composed on the CPU, so a strength slider never stalls):
        // the six strongest when more are chosen
        layers = layers.OrderByDescending(l => l.Item2).Take(OverlaySlots).ToList();
        // one copy of the head's skin material per hero with overlays (textures stay shared). A copy made from it (the
        // portrait's, the designer's) carries the mark and is updated in place, so its own grading stays.
        var cur = head.GetSurfaceOverrideMaterial(0) as ShaderMaterial;
        ShaderMaterial mat;
        if (cur != null && cur.HasMeta("face_overlays")) mat = cur;
        else
        {
            var src = cur ?? head.GetActiveMaterial(0) as ShaderMaterial;
            if (src == null) return;
            mat = (ShaderMaterial)src.Duplicate();
            mat.SetMeta("face_overlays", true);
            head.SetSurfaceOverrideMaterial(0, mat);
        }
        _overlayMat = mat;
        var amt = new float[OverlaySlots];
        for (int i = 0; i < OverlaySlots; i++)
        {
            Texture2D t = null;
            if (i < layers.Count) { t = FaceAssets.OverlayTex(layers[i].o.Tex); amt[i] = t != null ? layers[i].Item2 : 0f; }
            mat.SetShaderParameter("overlay_tex" + i, t);
        }
        mat.SetShaderParameter("overlay_a", new Vector4(amt[0], amt[1], amt[2], amt[3]));
        mat.SetShaderParameter("overlay_b", new Vector2(amt[4], amt[5]));
        mat.SetShaderParameter("overlay_on", 1f);
        report.Add($"overlays {string.Join("+", layers.Select(l => $"{l.o.Id}:{l.Item2:0.##}"))}");
    }

    /// <summary>Test diagnostics: the blend-shape names of a face mesh.</summary>
    public IEnumerable<string> FaceShapes(string kind)
    {
        var mi = FaceMesh(kind);
        if (mi?.Mesh is not ArrayMesh am) yield break;
        for (int i = 0; i < am.GetBlendShapeCount(); i++) yield return am.GetBlendShapeName(i);
    }

    /// <summary>Test diagnostics: the asset id shown on a face node (null = own, "none").</summary>
    public string FaceAssetShown(string kind) => kind switch { "hair" => _hairId, "beard" => _beardId, "brows" => _browsId, _ => null };
}

/// <summary>Placeholder morph shapes and the caches of prepared face meshes.</summary>
public static class FaceRigData
{
    public static readonly string[] Kinds = { "head", "neck", "hair", "beard", "brows" };

    /// <summary>The face-mesh kind of a body node name (body_head → head, hair.001 → hair), or null.</summary>
    public static string NodeKind(string node)
    {
        string n = (node ?? "").ToLowerInvariant();
        if (n.StartsWith("body_")) n = n[5..];
        int dot = n.IndexOf('.');
        if (dot > 0) n = n[..dot];
        return n is "head" or "neck" or "hair" or "beard" or "brows" ? n : null;
    }

    /// <summary>Facial landmarks of a head, in the body's mesh space.</summary>
    public sealed class Frame
    {
        public Vector3 Min, Max;
        public float S, BrowY, EyeY, NoseY, MouthY, ChinY, EyeX, EyeZ, ZF, ZB, D, W, EarY, EarZ, NeckZ;
        public Vector3[] Seam = Array.Empty<Vector3>();        // vertices on the border to meshes that do not morph
        public Vector3 Center => (Min + Max) * 0.5f;
        public Vector3 Size => Max - Min;
    }

    private static readonly Dictionary<string, Frame> Frames = new();
    private static readonly Dictionary<string, Mesh> PreparedCache = new();
    private static readonly Dictionary<ulong, Dictionary<string, int>> IndexCache = new();
    public static int PreparedCount => PreparedCache.Count;
    public static double PrepareMs;
    private static readonly System.Diagnostics.Stopwatch _sw = new();
    /// <summary>The last WithShapes: ms computing the fields, ms building the mesh, shapes made.</summary>
    public static (double compute, double build, int shapes) LastSplit;

    /// <summary>
    /// Forgets the prepared face meshes and fitted assets (CharModel.TrimCache, when a level of another theme is built):
    /// they reference their bodies' textures, which the trim means to release. Live models keep the meshes they wear; the
    /// next new hero of a body makes them again (about 50 ms, during the level load).
    /// </summary>
    public static void TrimCache()
    {
        int n = PreparedCache.Count;
        PreparedCache.Clear(); IndexCache.Clear();
        FaceAssets.TrimCache();
        if (n > 0) Log.Debug("chargen", $"face caches trimmed ({n} prepared meshes)");
    }

    /// <summary>Blend-shape name → index of a mesh (cached).</summary>
    public static Dictionary<string, int> Indices(Mesh mesh)
    {
        ulong id = mesh.GetInstanceId();
        if (IndexCache.TryGetValue(id, out var d)) return d;
        d = new Dictionary<string, int>();
        if (mesh is ArrayMesh am) for (int i = 0; i < am.GetBlendShapeCount(); i++) d[am.GetBlendShapeName(i)] = i;
        IndexCache[id] = d;
        return d;
    }

    private static Vector3[] Verts(Mesh m)
    {
        var l = new List<Vector3>();
        if (m == null) return Array.Empty<Vector3>();
        for (int s = 0; s < m.GetSurfaceCount(); s++)
        {
            var a = m.SurfaceGetArrays(s);
            if (a.Count > (int)Mesh.ArrayType.Vertex) l.AddRange(a[(int)Mesh.ArrayType.Vertex].AsVector3Array());
        }
        return l.ToArray();
    }

    private static Aabb Bounds(Vector3[] v)
    {
        if (v.Length == 0) return new Aabb();
        Vector3 mn = v[0], mx = v[0];
        foreach (var p in v) { mn = mn.Min(p); mx = mx.Max(p); }
        return new Aabb(mn, mx - mn);
    }

    /// <summary>The landmarks of a body's head (cached per body file).</summary>
    public static Frame FrameOf(string file, IEnumerable<MeshInstance3D> body)
    {
        if (file != null && Frames.TryGetValue(file, out var f)) return f;
        var list = body.Where(GodotObject.IsInstanceValid).ToList();
        Mesh MeshOf(string kind) => list.FirstOrDefault(m => NodeKind(m.Name.ToString()) == kind)?.Mesh;
        var head = Bounds(Verts(MeshOf("head")));
        var brows = Verts(MeshOf("brows"));
        f = new Frame { Min = head.Position, Max = head.End };
        float h = MathF.Max(0.05f, head.Size.Y);
        f.S = h / 0.236f;
        f.BrowY = brows.Length > 0 ? Bounds(brows).GetCenter().Y : f.Min.Y + 0.585f * h;
        f.EyeY = f.BrowY - 0.020f * f.S; f.NoseY = f.BrowY - 0.050f * f.S; f.MouthY = f.BrowY - 0.081f * f.S; f.ChinY = f.BrowY - 0.118f * f.S;
        f.ZF = f.Max.Z; f.ZB = f.Min.Z; f.D = MathF.Max(0.05f, f.ZF - f.ZB); f.W = MathF.Max(0.03f, f.Max.X);
        f.EyeX = 0.032f * f.S; f.EyeZ = f.ZF - 0.038f * f.S;
        f.EarY = f.EyeY - 0.01f * f.S; f.EarZ = f.ZB + 0.42f * f.D; f.NeckZ = f.ZB + 0.40f * f.D;
        // the border to the meshes that do not morph: vertices of the face meshes that lie on a vertex of any other region
        var fixedPos = new HashSet<(int, int, int)>();
        static (int, int, int) Q(Vector3 p) => ((int)MathF.Round(p.X * 2000f), (int)MathF.Round(p.Y * 2000f), (int)MathF.Round(p.Z * 2000f));
        foreach (var m in list)
        {
            string k = NodeKind(m.Name.ToString());
            if (k != null || !m.Name.ToString().StartsWith("body_", StringComparison.OrdinalIgnoreCase)) continue;
            foreach (var p in Verts(m.Mesh)) fixedPos.Add(Q(p));
        }
        var seam = new List<Vector3>();
        foreach (var kind in new[] { "head", "neck" })
            foreach (var p in Verts(MeshOf(kind))) if (fixedPos.Contains(Q(p))) seam.Add(p);
        // thin out: a seam point every ~4 mm is plenty for the fade distance
        var thin = new List<Vector3>();
        foreach (var p in seam) if (thin.All(q => q.DistanceSquaredTo(p) > 0.004f * 0.004f)) thin.Add(p);
        f.Seam = thin.ToArray();
        if (file != null) Frames[file] = f;
        Log.Info("chargen", $"head frame {file}: y {f.Min.Y:0.000}..{f.Max.Y:0.000} brow {f.BrowY:0.000} eye {f.EyeY:0.000} mouth {f.MouthY:0.000} chin {f.ChinY:0.000} front {f.ZF:0.000} scale {f.S:0.00}, seam {f.Seam.Length} points");
        return f;
    }

    /// <summary>
    /// The mesh with morph shapes: the mesh itself when it already has fm_* blend shapes (ART-CHAR's head), else a copy
    /// with placeholder shapes from the fields (cached per key). Null when it cannot be made (the mesh stays as it is).
    /// </summary>
    public static Mesh Prepared(string key, Mesh src, string kind, Frame f)
    {
        if (src == null) return null;
        if (PreparedCache.TryGetValue(key, out var done)) return done;
        if (src is ArrayMesh sa) for (int i = 0; i < sa.GetBlendShapeCount(); i++) if (sa.GetBlendShapeName(i).ToString().StartsWith("fm_", StringComparison.Ordinal)) { PreparedCache[key] = src; return src; }
        var sw = System.Diagnostics.Stopwatch.StartNew();
        var m = WithShapes(src, kind, f, null);
        PrepareMs += sw.Elapsed.TotalMilliseconds;
        Log.Debug("chargen", $"placeholder shapes {key}: {LastSplit.shapes} shapes, fields {LastSplit.compute:0.0} ms, mesh {LastSplit.build:0.0} ms");
        PreparedCache[key] = m ?? src;
        return m ?? src;
    }

    /// <summary>True when the mesh carries delivered face shapes (fm_*).</summary>
    public static bool HasFaceShapes(Mesh m)
    {
        if (m is not ArrayMesh am) return false;
        for (int i = 0; i < am.GetBlendShapeCount(); i++) if (am.GetBlendShapeName(i).ToString().StartsWith("fm_", StringComparison.Ordinal)) return true;
        return false;
    }

    /// <summary>Copy of a mesh with its own blend shapes, bone indices remapped (null when the copy fails: the caller falls back).</summary>
    public static ArrayMesh CopyRemapped(ArrayMesh src, Func<int, int> remapBone)
    {
        try
        {
            var outMesh = new ArrayMesh { BlendShapeMode = src.BlendShapeMode, ResourceName = src.ResourceName };
            for (int i = 0; i < src.GetBlendShapeCount(); i++) outMesh.AddBlendShape(src.GetBlendShapeName(i));
            for (int s = 0; s < src.GetSurfaceCount(); s++)
            {
                var a = src.SurfaceGetArrays(s);
                if (remapBone != null && a[(int)Mesh.ArrayType.Bones].VariantType != Variant.Type.Nil)
                {
                    var b = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
                    for (int i = 0; i < b.Length; i++) b[i] = remapBone(b[i]);
                    a[(int)Mesh.ArrayType.Bones] = b;
                }
                var bs = src.SurfaceGetBlendShapeArrays(s);
                var fmt = src.SurfaceGetFormat(s);
                Mesh.ArrayFormat flags = fmt & Mesh.ArrayFormat.FlagUse8BoneWeights;
                outMesh.AddSurfaceFromArrays(src.SurfaceGetPrimitiveType(s), a, bs, null, flags);
                outMesh.SurfaceSetMaterial(s, src.SurfaceGetMaterial(s));
                outMesh.SurfaceSetName(s, src.SurfaceGetName(s));
            }
            return outMesh;
        }
        catch (Exception e) { Log.Error("chargen", $"copying the face asset mesh '{src.ResourceName}' with its own shapes failed: placeholder shapes are made instead", e); return null; }
    }

    /// <summary>Copy of a mesh (positions moved by <paramref name="move"/> first, when given) with placeholder morph shapes.</summary>
    public static ArrayMesh WithShapes(Mesh src, string kind, Frame f, Func<Vector3, Vector3> move, Func<int, int> remapBone = null)
    {
        _sw.Restart();
        int ns = src.GetSurfaceCount();
        if (ns == 0) return null;
        var surf = new List<Godot.Collections.Array>();
        var verts = new List<Vector3[]>();
        for (int s = 0; s < ns; s++)
        {
            var a = src.SurfaceGetArrays(s);
            var v = a[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            if (move != null) { for (int i = 0; i < v.Length; i++) v[i] = move(v[i]); a[(int)Mesh.ArrayType.Vertex] = v; }
            if (remapBone != null && a[(int)Mesh.ArrayType.Bones].VariantType != Variant.Type.Nil)
            {
                var b = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
                for (int i = 0; i < b.Length; i++) b[i] = remapBone(b[i]);
                a[(int)Mesh.ArrayType.Bones] = b;
            }
            surf.Add(a); verts.Add(v);
        }
        // which features move this mesh at all (a blend shape belongs to the whole mesh: every surface carries it)
        var shapes = new List<(string name, Vector3[][] delta)>();
        // the fade to the fixed border, once per vertex (it does not depend on the feature)
        var fade = new float[ns][];
        if (f != null) for (int s = 0; s < ns; s++) { fade[s] = new float[verts[s].Length]; for (int i = 0; i < verts[s].Length; i++) fade[s][i] = Fade(verts[s][i], f); }
        if (f != null)
            foreach (var m in FaceManifest.Morphs)
            {
                if (!FaceFields.Known(m.Key)) continue;
                var pos = new Vector3[ns][];
                float max = 0f;
                for (int s = 0; s < ns; s++)
                {
                    var v = verts[s];
                    var d = new Vector3[v.Length];
                    for (int i = 0; i < v.Length; i++) { d[i] = fade[s][i] > 0f ? FaceFields.Field(m.Key, v[i], f, kind) * fade[s][i] : Vector3.Zero; max = MathF.Max(max, d[i].LengthSquared()); }
                    pos[s] = d;
                }
                if (max < 1e-8f) continue;          // under 0.1 mm everywhere: this mesh does not take part
                shapes.Add((m.ShapePos, pos));
                var neg = new Vector3[ns][];
                for (int s = 0; s < ns; s++) { neg[s] = new Vector3[pos[s].Length]; for (int i = 0; i < pos[s].Length; i++) neg[s][i] = -pos[s][i]; }
                shapes.Add((m.ShapeNeg, neg));
            }
        double computeMs = _sw.Elapsed.TotalMilliseconds;
        var outMesh = new ArrayMesh { BlendShapeMode = Mesh.BlendShapeMode.Normalized, ResourceName = src.ResourceName };
        foreach (var (name, _) in shapes) outMesh.AddBlendShape(name);
        for (int s = 0; s < ns; s++)
        {
            var a = surf[s];
            Godot.Collections.Array<Godot.Collections.Array> bs = null;
            if (shapes.Count > 0)
            {
                bs = new Godot.Collections.Array<Godot.Collections.Array>();
                var baseV = verts[s];
                foreach (var (_, delta) in shapes)
                {
                    var t = new Godot.Collections.Array();
                    t.Resize((int)Mesh.ArrayType.Max);
                    var tv = new Vector3[baseV.Length];
                    for (int i = 0; i < tv.Length; i++) tv[i] = baseV[i] + delta[s][i];
                    t[(int)Mesh.ArrayType.Vertex] = tv;
                    if (a[(int)Mesh.ArrayType.Normal].VariantType != Variant.Type.Nil) t[(int)Mesh.ArrayType.Normal] = a[(int)Mesh.ArrayType.Normal];
                    if (a[(int)Mesh.ArrayType.Tangent].VariantType != Variant.Type.Nil) t[(int)Mesh.ArrayType.Tangent] = a[(int)Mesh.ArrayType.Tangent];
                    bs.Add(t);
                }
            }
            Mesh.ArrayFormat flags = 0;
            if (src is ArrayMesh am)
            {
                var fmt = am.SurfaceGetFormat(s);
                flags = fmt & Mesh.ArrayFormat.FlagUse8BoneWeights;
                for (int c = 0; c < 4; c++)
                {
                    int shift = (int)Mesh.ArrayFormat.FormatCustomBase + c * (int)Mesh.ArrayFormat.FormatCustomBits;
                    flags |= (Mesh.ArrayFormat)((long)fmt & ((long)Mesh.ArrayFormat.FormatCustomMask << shift));
                }
            }
            outMesh.AddSurfaceFromArrays(src is ArrayMesh pm ? pm.SurfaceGetPrimitiveType(s) : Mesh.PrimitiveType.Triangles, a, bs, null, flags);
            outMesh.SurfaceSetMaterial(s, src.SurfaceGetMaterial(s));
            if (src is ArrayMesh am2) outMesh.SurfaceSetName(s, am2.SurfaceGetName(s));
        }
        LastSplit = (computeMs, _sw.Elapsed.TotalMilliseconds - computeMs, shapes.Count);
        return outMesh;
    }

    /// <summary>0 on the border to the meshes that do not morph, 1 from 3 cm away (scaled with the head).</summary>
    private static float Fade(Vector3 p, Frame f)
    {
        if (f.Seam.Length == 0) return 1f;
        float best = float.MaxValue;
        foreach (var q in f.Seam) { float d = q.DistanceSquaredTo(p); if (d < best) best = d; }
        float r = 0.03f * f.S;
        return Mathf.SmoothStep(0f, r, MathF.Sqrt(best));
    }
}

/// <summary>
/// The placeholder morphs: for each feature a smooth displacement field (metres, the "+" pole; the "−" pole is its
/// negative) round the landmarks of the head. Mirrored across the face (fields use |x| and sign(x)). Amplitudes are a
/// few millimetres, scaled with the head: the slider's full range is a clear but believable change.
/// </summary>
public static class FaceFields
{
    private static readonly HashSet<string> Keys = new()
    {
        "face_long", "face_width", "forehead", "cheek_height", "cheek_width", "jaw_width", "chin_len", "chin_width", "chin_point",
        "eye_size", "eye_spacing", "eye_height", "eye_tilt", "eye_depth", "eye_lid", "brow_height", "brow_angle", "brow_thick",
        "nose_len", "nose_width", "nose_bridge", "nose_tip", "nostril", "mouth_width", "lip_upper", "lip_lower", "mouth_corner",
        "ear_size", "ear_point", "neck_width", "age",
    };
    public static bool Known(string key) => Keys.Contains(key);

    private static float G(float ax, float y, float z, float cx, float cy, float cz, float sx, float sy, float sz)
    {
        float dx = (ax - cx) / sx, dy = (y - cy) / sy, dz = (z - cz) / sz;
        return MathF.Exp(-(dx * dx + dy * dy + dz * dz));
    }
    /// <summary>Smooth step that is 0 at <paramref name="a"/> and 1 at <paramref name="b"/> (either may be the larger).</summary>
    private static float Ss(float a, float b, float x)
    {
        if (a == b) return x >= b ? 1f : 0f;
        float t = Math.Clamp((x - a) / (b - a), 0f, 1f);
        return t * t * (3f - 2f * t);
    }

    public static Vector3 Field(string key, Vector3 p, FaceRigData.Frame f, string kind)
    {
        float s = f.S, x = p.X, ax = MathF.Abs(x), sg = x < 0f ? -1f : 1f, y = p.Y, z = p.Z;
        float front = Ss(f.ZB + 0.45f * f.D, f.ZB + 0.75f * f.D, z);
        switch (key)
        {
            case "face_long":
            {
                float w = Ss(f.EyeY, f.ChinY - 0.01f * s, y) * Ss(f.ZB + 0.25f * f.D, f.ZB + 0.5f * f.D, z) * (y < f.EyeY ? 1f : 0f);
                return new Vector3(-x * 0.06f * w, -0.010f * s * w, 0f);
            }
            case "face_width":
            {
                float w = MathF.Exp(-MathF.Pow((y - (f.MouthY + 0.012f * s)) / (0.05f * s), 2f)) * Ss(f.ZB + 0.2f * f.D, f.ZB + 0.5f * f.D, z);
                return new Vector3(x * 0.07f * w, 0f, 0f);
            }
            case "forehead":
            {
                float w = Ss(f.BrowY + 0.005f * s, f.BrowY + 0.05f * s, y) * Ss(f.ZB + 0.5f * f.D, f.ZB + 0.8f * f.D, z);
                return new Vector3(0f, 0.007f * s * w, 0.002f * s * w);
            }
            case "cheek_height":
            {
                float g = G(ax, y, z, 0.045f * s, f.EyeY - 0.018f * s, f.ZF - 0.05f * s, 0.018f * s, 0.014f * s, 0.02f * s);
                return new Vector3(0f, 0.004f * s * g, 0.0015f * s * g);
            }
            case "cheek_width":
            {
                float g = G(ax, y, z, 0.045f * s, f.EyeY - 0.018f * s, f.ZF - 0.05f * s, 0.018f * s, 0.016f * s, 0.022f * s);
                return new Vector3(sg * 0.005f * s * g, 0f, 0f);
            }
            case "jaw_width":
            {
                float g = G(ax, y, z, 0.055f * s, f.ChinY + 0.012f * s, f.ZB + 0.55f * f.D, 0.03f * s, 0.022f * s, 0.04f * s);
                return new Vector3(sg * 0.007f * s * g, 0f, 0f);
            }
            case "chin_len":
            {
                float g = G(ax, y, z, 0f, f.ChinY, f.ZF - 0.03f * s, 0.03f * s, 0.02f * s, 0.03f * s) * (y < f.MouthY ? 1f : 0f);
                return new Vector3(0f, -0.006f * s * g, 0f);
            }
            case "chin_width":
            {
                float g = G(ax, y, z, 0f, f.ChinY, f.ZF - 0.03f * s, 0.03f * s, 0.02f * s, 0.03f * s);
                return new Vector3(x * 0.3f * g, 0f, 0f);
            }
            case "chin_point":
            {
                float g = G(ax, y, z, 0f, f.ChinY - 0.004f * s, f.ZF - 0.022f * s, 0.015f * s, 0.015f * s, 0.02f * s);
                return new Vector3(-x * 0.15f * g, -0.002f * s * g, 0.004f * s * g);
            }
            case "eye_size":
            {
                float g = G(ax, y, z, f.EyeX, f.EyeY, f.EyeZ, 0.016f * s, 0.011f * s, 0.02f * s);
                return new Vector3(sg * (ax - f.EyeX) * 0.35f * g, (y - f.EyeY) * 0.35f * g, 0.001f * s * g);
            }
            case "eye_spacing":
            {
                float g = G(ax, y, z, f.EyeX, f.EyeY, f.EyeZ, 0.02f * s, 0.016f * s, 0.025f * s);
                return new Vector3(sg * 0.003f * s * g, 0f, 0f);
            }
            case "eye_height":
            {
                float g = G(ax, y, z, f.EyeX, f.EyeY, f.EyeZ, 0.02f * s, 0.014f * s, 0.025f * s);
                return new Vector3(0f, 0.003f * s * g, 0f);
            }
            case "eye_tilt":
            {
                float g = G(ax, y, z, f.EyeX, f.EyeY, f.EyeZ, 0.02f * s, 0.012f * s, 0.025f * s);
                return new Vector3(0f, (ax - f.EyeX) * 0.25f * g, 0f);
            }
            case "eye_depth":
            {
                float g = G(ax, y, z, f.EyeX, f.EyeY, f.EyeZ, 0.018f * s, 0.014f * s, 0.02f * s);
                return new Vector3(0f, 0f, -0.003f * s * g);
            }
            case "eye_lid":
            {
                float g = G(ax, y, z, f.EyeX, f.EyeY + 0.006f * s, f.EyeZ, 0.016f * s, 0.006f * s, 0.02f * s);
                return new Vector3(0f, -0.0025f * s * g, 0f);
            }
            case "brow_height":
            {
                float g = G(ax, y, z, 0.032f * s, f.BrowY, f.EyeZ - 0.002f * s, 0.03f * s, 0.012f * s, 0.03f * s);
                return new Vector3(0f, 0.004f * s * g, 0f);
            }
            case "brow_angle":
            {
                float g = G(ax, y, z, 0.032f * s, f.BrowY, f.EyeZ - 0.002f * s, 0.03f * s, 0.012f * s, 0.03f * s);
                return new Vector3(0f, 0.12f * (ax - 0.02f * s) * g, 0f);
            }
            case "brow_thick":
                return kind == "brows" ? new Vector3(0f, (y - f.BrowY) * 0.4f, 0.0005f * s) : Vector3.Zero;
            case "nose_len":
            {
                float g = G(ax, y, z, 0f, f.NoseY + 0.005f * s, f.ZF - 0.006f * s, 0.014f * s, 0.022f * s, 0.03f * s) * Ss(f.EyeY, f.NoseY, y);
                return new Vector3(0f, -0.004f * s * g, 0.001f * s * g);
            }
            case "nose_width":
            {
                float g = G(ax, y, z, 0f, f.NoseY + 0.004f * s, f.ZF - 0.01f * s, 0.02f * s, 0.014f * s, 0.03f * s);
                return new Vector3(x * 0.3f * g, 0f, 0f);
            }
            case "nose_bridge":
            {
                float g = G(ax, y, z, 0f, f.EyeY - 0.006f * s, f.ZF - 0.022f * s, 0.01f * s, 0.016f * s, 0.02f * s);
                return new Vector3(0f, 0f, 0.003f * s * g);
            }
            case "nose_tip":
            {
                float g = G(ax, y, z, 0f, f.NoseY + 0.002f * s, f.ZF, 0.01f * s, 0.008f * s, 0.012f * s);
                return new Vector3(0f, 0.003f * s * g, -0.001f * s * g);
            }
            case "nostril":
            {
                float g = G(ax, y, z, 0.012f * s, f.NoseY - 0.002f * s, f.ZF - 0.012f * s, 0.008f * s, 0.007f * s, 0.012f * s);
                return new Vector3(sg * 0.003f * s * g, 0f, 0f);
            }
            case "mouth_width":
            {
                float g = G(ax, y, z, 0f, f.MouthY, f.ZF - 0.025f * s, 0.03f * s, 0.012f * s, 0.03f * s);
                return new Vector3(x * 0.25f * g, 0f, 0f);
            }
            case "lip_upper":
            {
                float g = G(ax, y, z, 0f, f.MouthY + 0.006f * s, f.ZF - 0.022f * s, 0.018f * s, 0.005f * s, 0.015f * s);
                return new Vector3(0f, 0.0008f * s * g, 0.0025f * s * g);
            }
            case "lip_lower":
            {
                float g = G(ax, y, z, 0f, f.MouthY - 0.007f * s, f.ZF - 0.024f * s, 0.017f * s, 0.006f * s, 0.015f * s);
                return new Vector3(0f, -0.0008f * s * g, 0.0025f * s * g);
            }
            case "mouth_corner":
            {
                float g = G(ax, y, z, 0.022f * s, f.MouthY, f.ZF - 0.03f * s, 0.007f * s, 0.007f * s, 0.015f * s);
                return new Vector3(0f, 0.002f * s * g, 0f);
            }
            case "ear_size":
            {
                float cx = f.W - 0.008f * s;
                float g = G(ax, y, z, cx, f.EarY, f.EarZ, 0.02f * s, 0.03f * s, 0.025f * s) * Ss(f.W - 0.02f * s, f.W - 0.005f * s, ax);
                return new Vector3(sg * (ax - cx + 0.01f * s) * 0.3f * g, (y - f.EarY) * 0.3f * g, (z - f.EarZ) * 0.3f * g);
            }
            case "ear_point":
            {
                float w = G(ax, y, z, f.W - 0.008f * s, f.EarY + 0.012f * s, f.EarZ, 0.02f * s, 0.03f * s, 0.025f * s)
                    * Ss(f.W - 0.02f * s, f.W - 0.005f * s, ax) * Ss(f.EarY, f.EarY + 0.03f * s, y);
                return new Vector3(sg * 0.003f * s * w, 0.012f * s * w, -0.004f * s * w);
            }
            case "neck_width":
            {
                float w = Ss(f.ChinY - 0.005f * s, f.ChinY - 0.03f * s, y) * (kind is "neck" or "head" or "hair" or "beard" ? 1f : 0f);
                return new Vector3(x * 0.12f * w, 0f, (z - f.NeckZ) * 0.12f * w);
            }
            case "age":
            {
                float g1 = G(ax, y, z, 0.04f * s, f.MouthY + 0.01f * s, f.ZF - 0.045f * s, 0.015f * s, 0.015f * s, 0.02f * s);
                float g2 = G(ax, y, z, 0.045f * s, f.BrowY, f.EyeZ - 0.01f * s, 0.015f * s, 0.01f * s, 0.02f * s);
                float g3 = G(ax, y, z, 0.045f * s, f.ChinY + 0.008f * s, f.ZF - 0.05f * s, 0.015f * s, 0.012f * s, 0.02f * s);
                return new Vector3(-sg * 0.0025f * s * g1, -0.002f * s * (g2 + g3), -0.0015f * s * g1);
            }
        }
        return Vector3.Zero;
    }
}

/// <summary>Face asset files (hair, beard, brow meshes; overlay textures): loaded on the loader thread, fitted per body, cached.</summary>
public static class FaceAssets
{
    private sealed class Src
    {
        public readonly Dictionary<string, (Mesh mesh, string[] binds)> Nodes = new();
        public FaceRigData.Frame Frame;
        public string FirstMesh;
    }
    private static readonly Dictionary<string, Src> Sources = new();
    private static readonly Dictionary<string, (ArrayMesh mesh, Skin skin)> FittedCache = new();
    private static readonly HashSet<string> Requested = new();

    public static void TrimCache() { Sources.Clear(); FittedCache.Clear(); OverlayTexs.Clear(); Requested.Clear(); }

    private static readonly Dictionary<string, Texture2D> OverlayTexs = new();
    /// <summary>An overlay picture (cached; null when the file is missing).</summary>
    public static Texture2D OverlayTex(string path)
    {
        if (string.IsNullOrEmpty(path)) return null;
        if (OverlayTexs.TryGetValue(path, out var t)) return t;
        try { t = ResourceLoader.Exists(path) ? GD.Load<Texture2D>(path) : null; }
        catch (Exception e) { Log.Error("chargen", $"overlay picture {path} unreadable", e); }
        if (t == null) Log.Warn("chargen", $"overlay picture {path} missing");
        OverlayTexs[path] = t;
        return t;
    }

    /// <summary>True when the file can be used now; otherwise starts loading it on the loader thread.</summary>
    public static bool Ready(string file)
    {
        if (Sources.ContainsKey(file) || ResourceLoader.HasCached(file)) return true;
        if (!ResourceLoader.Exists(file)) return true;              // missing: Fitted reports it
        if (Requested.Add(file)) { ResourceLoader.LoadThreadedRequest(file); return false; }
        var st = ResourceLoader.LoadThreadedGetStatus(file);
        if (st == ResourceLoader.ThreadLoadStatus.InProgress) return false;
        return true;
    }

    /// <summary>Starts loading every asset file of the manifest in the background (the face designer opens).</summary>
    public static void PrefetchAll()
    {
        FaceManifest.Ensure();
        foreach (var l in new[] { FaceManifest.Hair, FaceManifest.Beards, FaceManifest.Brows })
            foreach (var a in l) if (!string.IsNullOrEmpty(a.File)) Ready(a.File);
    }

    private static Src Source(string file)
    {
        if (Sources.TryGetValue(file, out var s)) return s;
        s = new Src();
        Sources[file] = s;
        PackedScene ps = null;
        try
        {
            if (Requested.Contains(file) && ResourceLoader.LoadThreadedGetStatus(file) == ResourceLoader.ThreadLoadStatus.Loaded) ps = ResourceLoader.LoadThreadedGet(file) as PackedScene;
            ps ??= ResourceLoader.Exists(file) ? GD.Load<PackedScene>(file) : null;
        }
        catch (Exception e) { Log.Error("chargen", $"face asset file {file} could not be loaded", e); }
        if (ps == null) return s;
        var inst = ps.Instantiate<Node3D>();
        var body = new List<MeshInstance3D>();
        foreach (var n in GearCatalog.Walk(inst))
        {
            if (n is not MeshInstance3D mi || mi.Mesh == null) continue;
            var sk = mi.GetNodeOrNull<Skeleton3D>(mi.Skeleton);
            var skin = mi.Skin;
            string[] binds = Array.Empty<string>();
            if (skin != null)
            {
                binds = new string[skin.GetBindCount()];
                for (int i = 0; i < binds.Length; i++)
                {
                    string nm = skin.GetBindName(i).ToString();
                    if (string.IsNullOrEmpty(nm) && sk != null) { int b = skin.GetBindBone(i); if (b >= 0 && b < sk.GetBoneCount()) nm = sk.GetBoneName(b); }
                    binds[i] = nm;
                }
            }
            else if (sk != null)
            {
                binds = new string[sk.GetBoneCount()];
                for (int i = 0; i < binds.Length; i++) binds[i] = sk.GetBoneName(i);
            }
            string name = mi.Name.ToString();
            s.Nodes[name] = (mi.Mesh, binds);
            string kind = FaceRigData.NodeKind(name);
            if (kind != null && !s.Nodes.ContainsKey(kind)) s.Nodes[kind] = (mi.Mesh, binds);
            s.FirstMesh ??= name;
            body.Add(mi);
        }
        if (body.Any(m => FaceRigData.NodeKind(m.Name.ToString()) == "head")) s.Frame = FaceRigData.FrameOf(file.GetFile().GetBaseName(), body);
        inst.Free();
        return s;
    }

    /// <summary>
    /// The asset's mesh made for a body: fitted to its head (assets taken from another body), with the placeholder morph
    /// shapes of that head, and a skin with the body's bind poses (bones by name). Cached per asset and body file.
    /// </summary>
    public static (ArrayMesh mesh, Skin skin) Fitted(FaceAsset a, string bodyFile, List<MeshInstance3D> body, string kind)
    {
        string key = a.Id + "|" + a.File + "|" + (a.Node ?? "") + "→" + bodyFile;
        if (FittedCache.TryGetValue(key, out var got)) return got;
        var sw = System.Diagnostics.Stopwatch.StartNew();
        var src = Source(a.File);
        (Mesh mesh, string[] binds) node = default;
        if (a.Node != null) src.Nodes.TryGetValue(a.Node, out node);
        if (node.mesh == null && src.FirstMesh != null) node = src.Nodes[src.FirstMesh];
        if (node.mesh == null) { FittedCache[key] = (null, null); Log.Warn("chargen", $"face asset {a.Id}: no mesh '{a.Node}' in {a.File}"); return (null, null); }
        var frame = FaceRigData.FrameOf(bodyFile, body);
        Func<Vector3, Vector3> move = null;
        if (a.Fit && src.Frame != null)
        {
            var sc = src.Frame.Center; var ss = src.Frame.Size; var dc = frame.Center; var ds = frame.Size;
            var k = new Vector3(ds.X / MathF.Max(0.01f, ss.X), ds.Y / MathF.Max(0.01f, ss.Y), ds.Z / MathF.Max(0.01f, ss.Z));
            move = p => dc + (p - sc) * k;
        }
        // the skin: the bones the asset is weighted to, with this body's bind poses (taken from its own skins by name)
        var bindOf = new Dictionary<string, Transform3D>();
        Skeleton3D skel = null;
        foreach (var mi in body)
        {
            if (!GodotObject.IsInstanceValid(mi) || mi.Skin == null) continue;
            skel ??= mi.GetNodeOrNull<Skeleton3D>(mi.Skeleton);
            for (int i = 0; i < mi.Skin.GetBindCount(); i++)
            {
                string nm = mi.Skin.GetBindName(i).ToString();
                if (string.IsNullOrEmpty(nm) && skel != null) { int b = mi.Skin.GetBindBone(i); if (b >= 0 && b < skel.GetBoneCount()) nm = skel.GetBoneName(b); }
                if (!string.IsNullOrEmpty(nm) && !bindOf.ContainsKey(nm)) bindOf[nm] = mi.Skin.GetBindPose(i);
            }
        }
        var skin = new Skin();
        var map = new Dictionary<int, int>();
        int headIdx = -1;
        Transform3D Pose(string nm)
        {
            if (bindOf.TryGetValue(nm, out var t)) return t;
            int b = skel?.FindBone(nm) ?? -1;
            return b >= 0 ? skel.GetBoneGlobalRest(b).AffineInverse() : Transform3D.Identity;
        }
        int Remap(int i)
        {
            if (map.TryGetValue(i, out int j)) return j;
            string nm = i >= 0 && i < node.binds.Length ? node.binds[i] : null;
            if (string.IsNullOrEmpty(nm) || (skel != null && skel.FindBone(nm) < 0)) nm = "Head";      // unknown bone: rides on the head
            for (int k2 = 0; k2 < skin.GetBindCount(); k2++) if (skin.GetBindName(k2).ToString() == nm) { map[i] = k2; return k2; }
            skin.AddNamedBind(nm, Pose(nm));
            j = skin.GetBindCount() - 1;
            if (nm == "Head") headIdx = j;
            map[i] = j;
            return j;
        }
        // an asset that brings its own fm_* shapes (ART-CHAR) keeps them: they follow the real head exactly; only its bones are
        // remapped. One without (today's bodies) gets the placeholder fields of this head.
        ArrayMesh mesh = FaceRigData.HasFaceShapes(node.mesh) ? FaceRigData.CopyRemapped((ArrayMesh)node.mesh, node.binds.Length > 0 ? Remap : null) : null;
        mesh ??= FaceRigData.WithShapes(node.mesh, kind, frame, move, node.binds.Length > 0 ? Remap : null);
        if (node.binds.Length == 0) { skin.AddNamedBind("Head", Pose("Head")); }
        got = (mesh, skin);
        FittedCache[key] = got;
        Log.Info("chargen", $"face asset {a.Id} ({kind}) made for {bodyFile}{(a.Fit ? " (fitted to the head)" : "")}: {mesh?.GetBlendShapeCount() ?? 0} shapes, {skin.GetBindCount()} binds, {sw.Elapsed.TotalMilliseconds:0.0} ms");
        return got;
    }

}
