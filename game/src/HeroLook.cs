using Godot;
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;

namespace AshenAbyss;

// ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
//  CHARGEN (character creation 0.5, tools/chargen/CONTRACT.md §4): the hero's sex and face.
//
//  Saved with the character: SaveData.Sex and SaveData.Face (a FaceData: the preset it started from, the slider values,
//  the hair / beard / brow ids, the colours and the overlay strengths). Old saves get the class's sex of 0.1–0.4 and
//  the default preset of that class and sex (HeroLook.Migrate, called by SaveSystem.Repair).
//
//  Sex stats (SexStats): small trade-offs that net to equal power; neither is strictly better. Applied in Hero.Recalc.
//  The face is applied to the model by CharModel.SetFace (FaceRig.cs); the assets and presets come from
//  FaceManifest (face_manifest.json of ART-CHAR, or the built-in placeholder set while that is missing).
// ═════════════════════════════════════════════════════════════════════════════════════════════════════════════════════

/// <summary>The hero's sex. Saves store the number; 0 = not set (a save from before 0.5: migrated to the class's own).</summary>
public enum Sex { Unset = 0, Male = 1, Female = 2 }

public sealed partial class SaveData
{
    /// <summary>CHARGEN: the hero's sex (0 in saves from before 0.5: HeroLook.Migrate fills in the class's own).</summary>
    public Sex Sex;
    /// <summary>CHARGEN: the hero's face (null in saves from before 0.5: the default preset of the class and sex).</summary>
    public FaceData Face;
}

/// <summary>
/// A hero's face. Slider values are −1..+1 per feature key of the manifest (one value drives the blend-shape pair
/// fm_&lt;key&gt;_&lt;neg&gt; / fm_&lt;key&gt;_&lt;pos&gt;). Asset ids: null = the body's own mesh, "" or "none" = none.
/// Colours: a palette id of the manifest or "#rrggbb"; null = the texture's own colour.
/// </summary>
public sealed class FaceData
{
    public int Ver = 1;
    public string Preset;
    public Dictionary<string, float> Morph = new();
    public string Hair, Beard, Brows;
    public string HairColor, EyeColor, SkinTone;
    public Dictionary<string, float> Overlays = new();

    public FaceData Clone() => new()
    {
        Ver = Ver, Preset = Preset, Morph = new Dictionary<string, float>(Morph ?? new()), Hair = Hair, Beard = Beard, Brows = Brows,
        HairColor = HairColor, EyeColor = EyeColor, SkinTone = SkinTone, Overlays = new Dictionary<string, float>(Overlays ?? new()),
    };

    public float Get(string key) => Morph != null && Morph.TryGetValue(key, out float v) ? v : 0f;
    public void Set(string key, float v)
    {
        Morph ??= new();
        v = Math.Clamp(v, -1f, 1f);
        if (MathF.Abs(v) < 0.005f) Morph.Remove(key); else Morph[key] = MathF.Round(v, 3);
    }
    public float Overlay(string id) => Overlays != null && Overlays.TryGetValue(id, out float v) ? v : 0f;
    public void SetOverlay(string id, float v)
    {
        Overlays ??= new();
        v = Math.Clamp(v, 0f, 1f);
        if (v < 0.005f) Overlays.Remove(id); else Overlays[id] = MathF.Round(v, 3);
    }

    /// <summary>A stable text of everything shown (cache key of the morph state and the overlay texture; equality).</summary>
    public string Signature
    {
        get
        {
            var sb = new System.Text.StringBuilder(160);
            if (Morph != null) foreach (var kv in Morph.OrderBy(k => k.Key, StringComparer.Ordinal)) sb.Append(kv.Key).Append('=').Append(kv.Value.ToString("0.###", CultureInfo.InvariantCulture)).Append(';');
            sb.Append('|').Append(Hair ?? "~").Append('|').Append(Beard ?? "~").Append('|').Append(Brows ?? "~");
            sb.Append('|').Append(HairColor ?? "~").Append('|').Append(EyeColor ?? "~").Append('|').Append(SkinTone ?? "~").Append('|');
            if (Overlays != null) foreach (var kv in Overlays.OrderBy(k => k.Key, StringComparer.Ordinal)) sb.Append(kv.Key).Append('=').Append(kv.Value.ToString("0.###", CultureInfo.InvariantCulture)).Append(';');
            return sb.ToString();
        }
    }

    public override string ToString() => $"{Preset ?? "custom"} [{Signature}]";
}

public static class HeroLook
{
    /// <summary>The sex each class had up to 0.4 (its baked hero, its voice): male = emberblade, soulbinder, wildsoul, forgebody, pactbinder.</summary>
    public static Sex NativeSex(ClassId c) => c is ClassId.Astromancer or ClassId.Hunter or ClassId.Lampknight ? Sex.Female : Sex.Male;
    public static string Key(Sex s) => s == Sex.Female ? "f" : "m";
    public static string Name(Sex s) => s == Sex.Female ? "女" : "男";
    public static Sex Other(Sex s) => s == Sex.Female ? Sex.Male : Sex.Female;
    public static Sex Parse(string s) => s?.Trim().ToLowerInvariant() switch { "m" or "male" or "男" => Sex.Male, "f" or "female" or "女" => Sex.Female, _ => Sex.Unset };
    /// <summary>The sex a hero of this save is shown as (the class's own when the save does not say).</summary>
    public static Sex SexOf(SaveData d) => d == null ? Sex.Male : d.Sex == Sex.Unset ? NativeSex(d.Class) : d.Sex;

    /// <summary>
    /// Old saves (before 0.5): the class's sex of 0.1–0.4 and the default face of that class and sex. Also repairs a
    /// damaged face record (missing dictionaries, out-of-range values). Idempotent; called by SaveSystem.Repair.
    /// </summary>
    public static bool Migrate(SaveData d)
    {
        if (d == null) return false;
        bool changed = false;
        if (d.Sex != Sex.Male && d.Sex != Sex.Female) { d.Sex = NativeSex(d.Class); changed = true; }
        if (d.Face == null) { d.Face = FaceManifest.DefaultFace(d.Class, d.Sex); changed = true; }
        d.Face.Morph ??= new(); d.Face.Overlays ??= new();
        foreach (var k in d.Face.Morph.Keys.ToList()) { float v = d.Face.Morph[k]; if (float.IsNaN(v) || v < -1f || v > 1f) d.Face.Morph[k] = float.IsNaN(v) ? 0f : Math.Clamp(v, -1f, 1f); }
        foreach (var k in d.Face.Overlays.Keys.ToList()) { float v = d.Face.Overlays[k]; if (float.IsNaN(v) || v < 0f || v > 1f) d.Face.Overlays[k] = float.IsNaN(v) ? 0f : Math.Clamp(v, 0f, 1f); }
        if (changed) Log.Debug("chargen", $"save of {d.Name} ({Names.ClassKey(d.Class)}): sex {Key(d.Sex)}, face {d.Face.Preset ?? "custom"} (migrated from a save without them)");
        return changed;
    }

    /// <summary>The sex a new hero gets when the creator did not choose: --sex=m|f (tests, the balance harness), else the class's own.</summary>
    public static Sex DefaultSexFor(ClassId c)
    {
        var s = Parse(Game.I?.ArgValue("sex"));
        return s != Sex.Unset ? s : NativeSex(c);
    }

    // ── bodies ──

    /// <summary>
    /// The base body file of a class and sex: hero_&lt;class&gt;_&lt;m|f&gt;_base (ART-CHAR) when it exists; else the class's
    /// hero_&lt;class&gt;_base (the 0.4 body, which is the class's own sex). <paramref name="sexBody"/> tells whether the file is
    /// the sex-specific one; <paramref name="fits"/> whether it is of the asked sex at all (false: the interim stand-in body
    /// of the other sex, until ART-CHAR publishes it).
    /// </summary>
    public static string BodyFile(ClassId c, Sex s, out bool sexBody, out bool fits)
    {
        if (s == Sex.Unset) s = NativeSex(c);
        string k = Names.ClassKey(c);
        string id = $"hero_{k}_{Key(s)}_base";
        if (!_forceLegacyBody && ResourceLoader.Exists($"res://assets/chars/{id}.glb")) { sexBody = true; fits = true; return id; }
        sexBody = false;
        fits = s == NativeSex(c);
        return $"hero_{k}_base";
    }
    private static bool _forceLegacyBody => Game.I?.Arg("chargen-legacy-body") ?? false;

    /// <summary>True when ART-CHAR has published a body of this class and sex.</summary>
    public static bool HasSexBody(ClassId c, Sex s) { BodyFile(c, s, out bool sb, out _); return sb; }

    // ── voices (VOICE §5) ──

    private static readonly Dictionary<string, string> VoiceCache = new();

    /// <summary>
    /// The recording to play for a voice line: a hero line (hero_&lt;class&gt;_&lt;what&gt;) of the hero being played is looked
    /// up as hero_&lt;class&gt;_&lt;m|f&gt;_&lt;what&gt; for the hero's sex first (VOICE's ids); when that file does not exist yet, the
    /// line of the class's 0.4 voice is played (the same id as before). Any other line is returned unchanged.
    /// </summary>
    public static string VoiceFor(string voiceId, Func<string, bool> exists)
    {
        if (string.IsNullOrEmpty(voiceId) || !voiceId.StartsWith("hero_", StringComparison.Ordinal)) return voiceId;
        var h = Game.I?.Hero;
        if (h == null) return voiceId;
        string ck = Names.ClassKey(h.Class);
        string prefix = "hero_" + ck + "_";
        if (!voiceId.StartsWith(prefix, StringComparison.Ordinal)) return voiceId;
        string rest = voiceId[prefix.Length..];
        if (rest.StartsWith("m_", StringComparison.Ordinal) || rest.StartsWith("f_", StringComparison.Ordinal)) return voiceId;   // already sexed
        string want = prefix + Key(SexOf(h.D)) + "_" + rest;
        if (!VoiceCache.TryGetValue(want, out var got))
        {
            got = exists(want) ? want : voiceId;
            VoiceCache[want] = got;
            if (got == voiceId && SexOf(h.D) != NativeSex(h.Class)) Log.Debug("chargen", $"voice '{want}' not recorded yet: playing '{voiceId}' (the class's 0.4 voice)");
        }
        return got;
    }

    // ── colours ──

    public static bool TryColor(string spec, out Color c)
    {
        c = Colors.White;
        if (string.IsNullOrWhiteSpace(spec)) return false;
        if (spec.StartsWith('#')) { try { c = Color.FromHtml(spec); return true; } catch { return false; } }
        var pc = FaceManifest.PaletteColor(spec);
        if (pc.HasValue) { c = pc.Value; return true; }
        return false;
    }

    /// <summary>sRGB means (0..255) of each class body's skin and hair albedo (measured from the textures, tools/chargen/scripts/texmean.ps1).</summary>
    private static readonly (Color skin, Color hair)[] TexMean =
    {
        (C8(125, 93, 72), C8(55, 49, 43)), (C8(136, 99, 74), C8(106, 103, 101)), (C8(128, 96, 73), C8(42, 37, 34)), (C8(111, 96, 86), C8(59, 51, 43)),
        (C8(116, 88, 69), C8(78, 76, 72)), (C8(133, 97, 72), C8(41, 37, 36)), (C8(140, 102, 76), C8(74, 58, 42)), (C8(126, 96, 77), C8(42, 37, 39)),
    };
    private static Color C8(int r, int g, int b) => new(r / 255f, g / 255f, b / 255f);

    /// <summary>The mean skin / hair colour of a body file's textures (the class body's when the file is unknown).</summary>
    public static (Color skin, Color hair) MeanOf(string bodyFile)
    {
        var m = FaceManifest.BodyMean(bodyFile);
        if (m.HasValue) return m.Value;
        // a face asset file of ART-CHAR (hair_<id>, beard_<id>, …): its textures share the reference means of the bodies
        if (bodyFile != null && !bodyFile.StartsWith("hero_", StringComparison.Ordinal) && FaceManifest.AnyBodyMean is { } any) return any;
        for (int i = 0; i < Names.ClassCount; i++)
            if (bodyFile != null && bodyFile.StartsWith("hero_" + Names.ClassKeys[i] + "_", StringComparison.Ordinal)) return TexMean[i];
        return TexMean[0];
    }

    /// <summary>
    /// The char-shader "recolor" instance value (rgb = multiplier in linear light, a = how much the texture is first
    /// desaturated) that turns a texture of mean colour <paramref name="mean"/> into <paramref name="target"/>.
    /// Skin keeps the texture's own variation (a = 0, per channel ratio); hair is desaturated first (a = 1).
    /// </summary>
    /// <summary>The mean brightness (linear) of a hair texture: the reference the char shader's hair colour is scaled against.</summary>
    public static float HairRef(Color mean) { var ml = mean.SrgbToLinear(); return MathF.Max(0.005f, ml.R * 0.299f + ml.G * 0.587f + ml.B * 0.114f); }

    public static Vector4 Recolor(Color mean, Color target, bool hair)
    {
        var ml = mean.SrgbToLinear(); var tl = target.SrgbToLinear();
        if (hair)
        {
            float lum = MathF.Max(0.01f, ml.R * 0.299f + ml.G * 0.587f + ml.B * 0.114f);
            return new Vector4(tl.R, tl.G, tl.B, 1f);         // the shader scales it by (brightness / HairRef)^0.6: the strands keep a softened contrast
        }
        return new Vector4(Math.Clamp(tl.R / MathF.Max(0.01f, ml.R), 0.05f, 4f), Math.Clamp(tl.G / MathF.Max(0.01f, ml.G), 0.05f, 4f), Math.Clamp(tl.B / MathF.Max(0.01f, ml.B), 0.05f, 4f), 0f);
    }
}

/// <summary>
/// The sex trade-offs (CONTRACT §4): small and balanced, neither strictly better. 男「剛健」: more life and armour;
/// 女「靈敏」: more resource generation and attack speed. Sized with the fair harness (tools/chargen/PROGRESS_CHARGEN.md):
/// the male gain in effective life matches the female gain in damage per second. --sexstats=0 turns them off (measurement).
/// </summary>
public static class SexStats
{
    public const float MaleLifePct = 4f, MaleArmorPct = 4f;
    public const float FemaleResGenPct = 6f, FemaleAtkSpdPct = 3f;

    private static bool? _off;
    public static bool Off => _off ??= Game.I != null && Game.I.ArgValue("sexstats") == "0";

    public static string TraitName(Sex s) => s == Sex.Female ? "靈敏" : "剛健";

    /// <summary>Adds the stat lines of the sex to a hero's stat block (Hero.Recalc, before the derived values).</summary>
    public static void Apply(Hero h)
    {
        if (Off || h?.D == null) return;
        if (HeroLook.SexOf(h.D) == Sex.Female) { h.S.Add(Stat.ResourceGen, FemaleResGenPct); h.S.Add(Stat.AttackSpeed, FemaleAtkSpdPct); }
        else h.S.Add(Stat.LifePct, MaleLifePct);
    }

    /// <summary>The armour multiplier of the sex (applied to the hero's total armour).</summary>
    public static float ArmorMul(SaveData d) => Off || d == null || HeroLook.SexOf(d) == Sex.Female ? 1f : 1f + MaleArmorPct / 100f;

    /// <summary>The bonuses as short lines (「生命上限 +4%」), for the class select and the character sheet.</summary>
    public static IEnumerable<string> Lines(Sex s)
    {
        if (s == Sex.Female) { yield return $"資源產生 +{FemaleResGenPct:0}%"; yield return $"攻擊速度 +{FemaleAtkSpdPct:0}%"; }
        else { yield return $"生命上限 +{MaleLifePct:0}%"; yield return $"護甲 +{MaleArmorPct:0}%"; }
    }

    public static string Summary(Sex s) => string.Join("、", Lines(s));

    /// <summary>One sentence for the class select: what the choice trades.</summary>
    public static string Note(Sex s) => s == Sex.Female
        ? "身形輕盈，出手更快、資源回復更足；以輸出換取些許體魄。"
        : "骨架厚實，更耐得住打擊；以體魄換取些許出手速度。";

    public const string Fairness = "兩者整體強度相當，只是取向不同：一者較耐打，一者輸出略高。";
}
