using Godot;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;

namespace AshenAbyss;

/// <summary>
/// --suite=chargen[:part+part…] (CHARGEN, slot 92): sex and face. Parts: save (round trip), migrate (saves from before
/// 0.5), stats (the sex-stat table, same gear), morph (every slider moves the head, within limits; every asset and preset
/// applies), colour, perf (morph apply timing), menu (the class select and the designer at the three text sizes, with
/// pictures in Y:\shots\chargen\ui\), world (a hero in town: model, portrait, gear sets, hide-helm, the designer panel
/// and the mirror). No part given = all of them.
/// </summary>
public sealed partial class TestSuite
{
    private const string ChargenShots = "Y:/shots/chargen/ui/";

    private IEnumerator ChargenSuite()
    {
        string part = _arg ?? "";
        bool all = part.Length == 0;
        var parts = part.Split('+');
        bool Has(string p) => all || parts.Contains(p);
        FaceManifest.Ensure();
        Log.Info("suite", $"chargen: manifest {FaceManifest.Source}, {FaceManifest.Morphs.Count} sliders, {FaceManifest.Presets.Count} presets; sex stats off={SexStats.Off}");
        if (Has("save")) yield return ChargenSave();
        if (Has("migrate")) yield return ChargenMigrate();
        if (Has("stats")) yield return ChargenStats();
        if (Has("morph")) yield return ChargenMorph();
        if (Has("colour")) yield return ChargenColour();
        if (Has("perf")) yield return ChargenPerf();
        if (Has("faceshots")) yield return ChargenFaceShots();
        if (Has("realshots")) yield return ChargenRealShots();
        if (Has("armour")) yield return ChargenArmour();
        if (Has("menu")) yield return ChargenMenu();
        if (Has("world")) yield return ChargenWorld();
    }

    // ───────────────────────── save ─────────────────────────

    private IEnumerator ChargenSave()
    {
        _section = "chargen save";
        var rng = new Random(92);
        foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
            foreach (var s in new[] { Sex.Male, Sex.Female })
            {
                var face = FaceManifest.Random(c, s, rng, rng.Next(3) == 0);
                face.SetOverlay("test_overlay", 0.4f);
                var d = Hero.NewCharacter("鏡中人", c, false, s, face);
                string json = SaveSystem.ToJson(d);
                var back = SaveSystem.FromJson(json);
                Check(back != null && back.Sex == s && back.Face != null && back.Face.Signature == face.Signature,
                    $"chargen save: {Names.ClassKey(c)} {HeroLook.Key(s)} round trip", back == null ? "unreadable" : $"sex {back.Sex}, face {(back.Face?.Signature == face.Signature ? "same" : "DIFFERENT")}");
            }
        // through a real slot file (92)
        var d2 = Hero.NewCharacter("鏡中人", ClassId.Hunter, false, Sex.Male, FaceManifest.Random(ClassId.Hunter, Sex.Male, rng));
        string sig = d2.Face.Signature;
        bool saved = SaveSystem.Save(92, d2);
        var loaded = SaveSystem.Load(92);
        Check(saved && loaded != null && loaded.Sex == Sex.Male && loaded.Face?.Signature == sig, "chargen save: slot 92 file round trip (male hunter)");
        SaveSystem.Delete(92);
        yield return null;
    }

    private IEnumerator ChargenMigrate()
    {
        _section = "chargen migrate";
        foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
        {
            var d = Hero.NewCharacter("舊存檔", c, false);
            var o = System.Text.Json.Nodes.JsonNode.Parse(SaveSystem.ToJson(d)) as System.Text.Json.Nodes.JsonObject;
            o.Remove("Sex"); o.Remove("Face");
            var back = SaveSystem.FromJson(o.ToJsonString());
            var want = HeroLook.NativeSex(c);
            Check(back != null && back.Sex == want && back.Face != null && back.Face.Preset == FaceManifest.DefaultId(c, want),
                $"chargen migrate: a 0.4 {Names.ClassKey(c)} save", back == null ? "unreadable" : $"sex {HeroLook.Key(back.Sex)} (want {HeroLook.Key(want)}), face {back.Face?.Preset}");
            // the migrated hero is shown with the class's own body and armour as before
            HeroLook.BodyFile(c, back?.Sex ?? want, out bool sb, out bool fits);
            Check(fits, $"chargen migrate: {Names.ClassKey(c)} keeps a body that fits", sb ? "sex body" : "0.4 body");
        }
        // armour by sex (CONTRACT §3): on a sex-specific body only pieces made for it; the 0.4 body keeps its own
        {
            var pick = new ArmorPick { Slot = "chest", Tier = 3, Rarity = Rarity.Rare };
            string own = GearCatalog.ResolveArmor(ClassId.Emberblade, pick, null);
            string sexed = GearCatalog.ResolveArmor(ClassId.Emberblade, pick, "f");
            bool sexFiles = GearCatalog.HasFile(GearCatalog.ArmorId(ClassId.Emberblade, "f", "chest", 3));
            Check(own != null && (sexFiles ? sexed?.Contains("_f_") == true : sexed == null), "chargen armour: the other body's mesh is never put on a sex-specific body",
                $"0.4 body -> {own}; female body -> {sexed ?? "none (hidden until ART-ARMOR delivers)"}");
        }
        // a damaged face record is repaired, not fatal
        var dd = Hero.NewCharacter("壞臉", ClassId.Emberblade, false);
        var oo = System.Text.Json.Nodes.JsonNode.Parse(SaveSystem.ToJson(dd)) as System.Text.Json.Nodes.JsonObject;
        oo["Face"] = System.Text.Json.Nodes.JsonNode.Parse("{\"Morph\":{\"jaw_width\":7.5},\"Overlays\":null}");
        var fixedD = SaveSystem.FromJson(oo.ToJsonString());
        Check(fixedD?.Face != null && fixedD.Face.Get("jaw_width") <= 1f && fixedD.Face.Overlays != null, "chargen migrate: damaged face record repaired");
        yield return null;
    }

    // ───────────────────────── the sex-stat table ─────────────────────────

    private IEnumerator ChargenStats()
    {
        _section = "chargen stats";
        Log.Info("suite", $"sex stats: 男 {SexStats.Summary(Sex.Male)} | 女 {SexStats.Summary(Sex.Female)}");
        var ehpRatios = new List<float>(); var dpsRatios = new List<float>(); var powRatios = new List<float>();
        foreach (int level in new[] { 10, 30, 50 })
            foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
            {
                Hero Make(Sex s)
                {
                    var d = Hero.NewCharacter("秤", c, false, s);
                    d.Level = level;
                    int power = Math.Clamp(level * 10, 10, ItemDb.MaxPower);
                    var grng = new Random(90000 + level * 131);          // the same gear for both sexes and every class (--samegear)
                    ItemKind[] kinds = { ItemKind.Helm, ItemKind.Chest, ItemKind.Gloves, ItemKind.Pants, ItemKind.Boots, ItemKind.Amulet, ItemKind.Ring, ItemKind.Ring };
                    EquipSlot[] slots = { EquipSlot.Helm, EquipSlot.Chest, EquipSlot.Gloves, EquipSlot.Pants, EquipSlot.Boots, EquipSlot.Amulet, EquipSlot.Ring1, EquipSlot.Ring2 };
                    for (int i = 0; i < kinds.Length; i++) { var it = ItemDb.Generate(power, Rarity.Rare, c, kinds[i], grng); it.ReqLevel = Math.Min(it.ReqLevel, level); d.Equip[(int)slots[i]] = it; }
                    var wr = new Random(level * 7919 + (int)c);
                    var w = ItemDb.Generate(power, Rarity.Rare, c, ItemKind.Weapon, wr, ItemDb.Loadout(c).Starter); w.ReqLevel = Math.Min(w.ReqLevel, level);
                    d.Equip[(int)EquipSlot.MainHand] = w;
                    d.Equip[(int)EquipSlot.OffHand] = null;
                    return new Hero(d);
                }
                var m = Make(Sex.Male); var f = Make(Sex.Female);
                float Ehp(Hero h)
                {
                    float thru = (1f - Balance.ArmorDr(h.Armor, level)) * (1f - h.Res(Element.Physical) / 100f) * (1f - h.S[Stat.DmgReduction] / 100f);
                    return h.MaxLife / MathF.Max(0.05f, thru);
                }
                // sustained output: the basic-attack estimate × the share of time a spender can keep casting (resource rate)
                float Dps(Hero h) => InventoryUi.EstimateDps(h) * (1f + h.S[Stat.ResourceGen] / 100f * 0.5f);
                float em = Ehp(m), ef = Ehp(f), dm = Dps(m), df = Dps(f);
                ehpRatios.Add(em / ef); dpsRatios.Add(df / dm);
                float pm = MathF.Sqrt(em * dm), pf = MathF.Sqrt(ef * df);
                powRatios.Add(pf / pm);
                Log.Info("suite", $"sexstat {Names.ClassKey(c)} lv{level}: male life {m.MaxLife:0} armor {m.Armor:0} ehp {em:0} aps {m.SwingsPerSec:0.000} resgen {m.S[Stat.ResourceGen]:0.#}% dps~ {dm:0} | " +
                    $"female life {f.MaxLife:0} armor {f.Armor:0} ehp {ef:0} aps {f.SwingsPerSec:0.000} resgen {f.S[Stat.ResourceGen]:0.#}% dps~ {df:0} | male ehp x{em / ef:0.000}, female dps x{df / dm:0.000}, power f/m {pf / pm:0.000}");
            }
        float Avg(List<float> l) => l.Count == 0 ? 0 : l.Average();
        Log.Info("suite", $"sexstat summary: male ehp edge x{Avg(ehpRatios):0.000} (min {ehpRatios.Min():0.000} max {ehpRatios.Max():0.000}); female dps edge x{Avg(dpsRatios):0.000} (min {dpsRatios.Min():0.000} max {dpsRatios.Max():0.000}); power f/m x{Avg(powRatios):0.000} (min {powRatios.Min():0.000} max {powRatios.Max():0.000})");
        Check(ehpRatios.All(r => r > 1.0f) && dpsRatios.All(r => r > 1.0f), "chargen stats: each sex has its own edge (male tougher, female faster)");
        Check(powRatios.All(r => r > 0.97f && r < 1.03f), "chargen stats: neither sex is stronger overall (sqrt(ehp × dps) within 3 %)", $"{powRatios.Min():0.000}..{powRatios.Max():0.000}");
        yield return null;
    }

    // ───────────────────────── morphs, assets, presets ─────────────────────────

    private readonly Node3D _cgStage = new() { Name = "ChargenStage" };

    private CharModel ChargenModel(ClassId c, Sex s, FaceData f)
    {
        if (!_cgStage.IsInsideTree()) G.AddChild(_cgStage);
        var m = CharModel.CreateHero(c, s, f);
        _cgStage.AddChild(m);
        m.Position = new Vector3(400, -50, 400);       // far away under the floor: nothing to see, nothing in the way
        return m;
    }

    private static Vector3[] BakedVerts(MeshInstance3D mi)
    {
        var baked = mi.BakeMeshFromCurrentBlendShapeMix();
        var l = new List<Vector3>();
        if (baked == null) return l.ToArray();
        for (int s = 0; s < baked.GetSurfaceCount(); s++) l.AddRange(baked.SurfaceGetArrays(s)[(int)Mesh.ArrayType.Vertex].AsVector3Array());
        return l.ToArray();
    }

    private IEnumerator ChargenMorph()
    {
        _section = "chargen morph";
        foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
            foreach (var s in new[] { Sex.Male, Sex.Female })
            {
                var m = ChargenModel(c, s, new FaceData());
                yield return null;
                var head = m.FaceMesh("head");
                if (!Check(head != null && head.Mesh != null, $"chargen morph: {Names.ClassKey(c)} {HeroLook.Key(s)} has a face head mesh", m.FileId)) { m.QueueFree(); continue; }
                var shapes = m.FaceShapes("head").ToHashSet();
                var baseV = BakedVerts(head);
                int ok = 0, bad = 0; var notes = new List<string>();
                foreach (var def in FaceManifest.Morphs)
                {
                    bool has = shapes.Contains(def.ShapePos) || m.FaceShapes("brows").Contains(def.ShapePos) || m.FaceShapes("neck").Contains(def.ShapePos);
                    if (!has) { bad++; notes.Add(def.Key + ":noshape"); continue; }
                    foreach (float v in new[] { 1f, -1f })
                    {
                        var f = new FaceData(); f.Set(def.Key, v);
                        m.SetFace(f);
                        // the largest movement of any face mesh vertex (head, or brows for brow_thick, or neck)
                        float max = 0f;
                        foreach (var kind in new[] { "head", "brows", "neck" })
                        {
                            var mi = m.FaceMesh(kind);
                            if (mi?.Mesh == null) continue;
                            var b0 = kind == "head" ? baseV : null;
                            var now = BakedVerts(mi);
                            if (b0 == null) { var save = m.Face; m.SetFace(new FaceData()); b0 = BakedVerts(mi); m.SetFace(f); }
                            for (int i = 0; i < Math.Min(now.Length, b0.Length); i++) max = MathF.Max(max, now[i].DistanceTo(b0[i]));
                        }
                        if (max >= 0.0008f && max <= 0.03f) ok++;
                        else { bad++; notes.Add($"{def.Key}{(v > 0 ? "+" : "-")}={max * 1000f:0.0}mm"); }
                    }
                }
                Check(bad == 0, $"chargen morph: {Names.ClassKey(c)} {HeroLook.Key(s)} every slider moves the face by 0.8–30 mm", $"{ok} ok{(bad > 0 ? ", " + string.Join(" ", notes.Take(12)) : "")}");
                // the border to the torso does not move (no cracks)
                {
                    var f = new FaceData();
                    foreach (var def in FaceManifest.Morphs) f.Set(def.Key, 1f);
                    m.SetFace(f);
                    var neck = m.FaceMesh("neck");
                    float worst = 0f;
                    if (neck?.Mesh != null)
                    {
                        var frame = FaceRigData.FrameOf(m.FileId, new[] { neck, head });
                        var cur = BakedVerts(neck); m.SetFace(new FaceData()); var b0 = BakedVerts(neck);
                        foreach (var p in frame.Seam)
                            for (int i = 0; i < b0.Length; i++) if (b0[i].DistanceSquaredTo(p) < 1e-8f) worst = MathF.Max(worst, cur[i].DistanceTo(b0[i]));
                    }
                    Check(worst < 0.0002f, $"chargen morph: {Names.ClassKey(c)} {HeroLook.Key(s)} collar seam stays shut with every slider at +1", $"{worst * 1000f:0.00} mm");
                }
                // every asset
                foreach (var (kind, list) in new[] { ("hair", FaceManifest.Hair), ("beard", FaceManifest.Beards), ("brows", FaceManifest.Brows) })
                    foreach (var a in list.Where(x => x.For(s)))
                    {
                        var f = new FaceData(); switch (kind) { case "hair": f.Hair = a.Id; break; case "beard": f.Beard = a.Id; break; default: f.Brows = a.Id; break; }
                        m.SetFace(f);
                        for (int w = 0; w < 120 && m.FacePending; w++) yield return null;
                        var mi = m.FaceMesh(kind);
                        bool shown = m.FaceAssetShown(kind) == a.Id;
                        bool meshOk = a.Id == "none" ? mi?.Mesh == null : mi?.Mesh != null;
                        string where = "";
                        if (meshOk && mi?.Mesh != null)
                        {
                            var aabb = mi.Mesh.GetAabb();
                            var hb = head.Mesh.GetAabb();
                            where = $"centre {aabb.GetCenter().Y:0.000} vs head {hb.GetCenter().Y:0.000}";
                            meshOk = aabb.GetCenter().DistanceTo(hb.GetCenter()) < 0.2f;
                        }
                        Check(shown && meshOk, $"chargen asset: {Names.ClassKey(c)} {HeroLook.Key(s)} {kind} {a.Id}", where);
                    }
                // presets
                int pOk = 0; var pBad = new List<string>();
                foreach (var p in FaceManifest.PresetsFor(s))
                {
                    m.SetFace(p.Face);
                    for (int w = 0; w < 120 && m.FacePending; w++) yield return null;
                    if (m.FaceReport.Contains("missing") || m.FaceReport.Contains("?")) pBad.Add(p.Id); else pOk++;
                }
                Check(pBad.Count == 0, $"chargen presets: {Names.ClassKey(c)} {HeroLook.Key(s)} every preset applies", $"{pOk} ok {string.Join(" ", pBad)}");
                m.QueueFree();
                yield return null;
            }
        Log.Info("suite", $"chargen: {FaceRigData.PreparedCount} prepared face meshes, {FaceRigData.PrepareMs:0} ms spent making placeholder shapes");
    }

    private IEnumerator ChargenColour()
    {
        _section = "chargen colour";
        var m = ChargenModel(ClassId.Lampknight, Sex.Female, new FaceData());
        yield return null;
        var f = new FaceData { SkinTone = "sk_umber", HairColor = "hc_frost" };
        m.SetFace(f);
        var head = m.FaceMesh("head"); var hair = m.FaceMesh("hair");
        var rc = head?.GetInstanceShaderParameter("recolor").AsVector4() ?? Vector4.Zero;
        var hc = hair?.GetInstanceShaderParameter("recolor").AsVector4() ?? Vector4.Zero;
        Check(rc.X < 0.9f && rc.W == 0f, "chargen colour: dark skin tone on the head (per-channel ratio)", $"{rc}");
        float href = hair?.GetInstanceShaderParameter("recolor_ref").AsSingle() ?? 0f;
        Check(hc.W > 0.5f && hc.X > 0.4f && href > 0f, "chargen colour: frost-white hair colour on the hair (target colour, scaled by the strand brightness)", $"{hc} ref {href:0.000}");
        // armour pieces that carry skin take the tone too
        m.SetGear(GearSet.Showcase(ClassId.Lampknight));
        yield return 0.3f;
        var skins = GearCatalog.Walk(m).OfType<MeshInstance3D>().Where(x => x.Name.ToString().EndsWith("_skin")).ToList();
        Check(skins.All(x => x.GetInstanceShaderParameter("recolor").AsVector4().X < 0.9f), "chargen colour: skin carried by armour pieces matches", $"{skins.Count} pieces");
        m.SetFace(new FaceData());
        var back = head?.GetInstanceShaderParameter("recolor").AsVector4() ?? Vector4.Zero;
        var defTone = FaceManifest.DefaultFace(ClassId.Lampknight, Sex.Female).SkinTone;
        var want = HeroLook.TryColor(defTone, out var dcol) ? HeroLook.Recolor(HeroLook.MeanOf(m.FileId).skin, dcol, false) : new Vector4(1, 1, 1, 0);
        Check(back.IsEqualApprox(want), "chargen colour: an open colour is the class default's again", $"{back} (default {defTone})");
        m.QueueFree();
    }

    private IEnumerator ChargenPerf()
    {
        _section = "chargen perf";
        var m = ChargenModel(ClassId.Astromancer, Sex.Female, new FaceData());
        yield return null;
        var rng = new Random(5);
        // morph-only changes (a slider drag): every frame of a drag
        ulong worst = 0, total = 0; int n = 200;
        var all = new List<ulong>();
        m.SetFace(FaceManifest.DefaultFace(ClassId.Astromancer, Sex.Female));     // warm-up (index caches)
        for (int i = 0; i < n; i++)
        {
            var f = FaceManifest.DefaultFace(ClassId.Astromancer, Sex.Female);
            foreach (var d in FaceManifest.Morphs) f.Set(d.Key, (float)(rng.NextDouble() * 2 - 1));
            ulong t0 = Time.GetTicksUsec();
            m.SetFace(f);
            ulong us = Time.GetTicksUsec() - t0;
            total += us; worst = Math.Max(worst, us); all.Add(us);
        }
        all.Sort();
        ulong p99 = all[(int)(all.Count * 0.99)];
        Log.Info("suite", $"chargen perf: morph apply mean {total / (double)n:0} µs, 99th percentile {p99} µs, worst {worst} µs over {n} faces");
        Check(p99 < 2000, "chargen perf: a slider change costs under 2 ms in 99 % of frames (no hitch)", $"mean {total / (double)n:0} µs, p99 {p99} µs, worst {worst} µs (a single garbage-collection pause can be the worst)");
        // asset swaps: the first one makes the fitted mesh (once per body), the next ones are cached
        var times = new List<ulong>();
        foreach (var h in FaceManifest.Hair.Where(x => x.For(Sex.Female)))
            for (int rep = 0; rep < 2; rep++)
            {
                var f = new FaceData { Hair = h.Id };
                ulong t0 = Time.GetTicksUsec();
                m.SetFace(f);
                for (int w = 0; w < 120 && m.FacePending; w++) yield return null;
                ulong us = Time.GetTicksUsec() - t0;
                if (rep == 1) times.Add(us);
                Log.Info("suite", $"chargen perf: hair {h.Id} {(rep == 0 ? "first" : "cached")} {us / 1000.0:0.0} ms");
                m.SetFace(new FaceData());
            }
        Check(times.Count == 0 || times.Max() < 6000, "chargen perf: a cached hair swap costs under 6 ms", times.Count > 0 ? $"worst {times.Max() / 1000.0:0.0} ms" : "");
        // a hero model with its face: creation time
        ulong c0 = Time.GetTicksUsec();
        var m2 = ChargenModel(ClassId.Astromancer, Sex.Female, FaceManifest.Random(ClassId.Astromancer, Sex.Female, rng));
        Log.Info("suite", $"chargen perf: a hero model with a random face built in {(Time.GetTicksUsec() - c0) / 1000.0:0.0} ms (face {m2.FaceUsec / 1000.0:0.00} ms)");
        m.QueueFree(); m2.QueueFree();
    }

    // ───────────────────────── the class select and the designer ─────────────────────────

    private MainMenu Menu()
    {
        if (G.UiLayer == null) return null;
        foreach (var n in G.UiLayer.GetChildren()) if (n is MainMenu m && m.IsVisibleInTree()) return m;
        return null;
    }

    /// <summary>Controls of a tree that stick out of the window or lie on top of each other (labels and buttons only).</summary>
    private static List<string> LayoutFlags(Control root, Rect2 screen)
    {
        var flags = new List<string>();
        var items = new List<(Control c, Rect2 r)>();
        void Walk(Node n)
        {
            if (n is Control c && !c.IsVisibleInTree()) return;
            if (n is ScrollContainer) return;                          // what scrolls may run past its box
            if (n is Label or Button or HSlider or LineEdit)
            {
                var c2 = (Control)n;
                var r = c2.GetGlobalRect();
                if (r.Size.X > 1 && r.Size.Y > 1)
                {
                    if (!screen.Grow(1f).Encloses(r)) flags.Add($"off-screen {n.Name} '{(n as Label)?.Text ?? (n as Button)?.Text}' {r}");
                    items.Add((c2, r));
                }
            }
            foreach (var ch in n.GetChildren()) Walk(ch);
        }
        Walk(root);
        for (int i = 0; i < items.Count; i++)
            for (int j = i + 1; j < items.Count; j++)
            {
                var (a, ra) = items[i]; var (b, rb) = items[j];
                if (a.IsAncestorOf(b) || b.IsAncestorOf(a)) continue;
                var x = ra.Intersection(rb);
                if (x.Size.X > 4 && x.Size.Y > 4) flags.Add($"overlap '{(a as Label)?.Text ?? (a as Button)?.Text ?? a.Name}' / '{(b as Label)?.Text ?? (b as Button)?.Text ?? b.Name}'");
            }
        return flags;
    }

    private IEnumerator ChargenMenu()
    {
        _section = "chargen menu";
        yield return Until(() => Menu() != null, 30, "the title screen");
        var menu = Menu();
        if (menu == null) { Fail("chargen menu: no title screen (start the suite without --new)"); yield break; }
        string size = $"{G.GetViewport().GetVisibleRect().Size.X:0}x{G.GetViewport().GetVisibleRect().Size.Y:0}";
        string win = $"{DisplayServer.WindowGetSize().X}x{DisplayServer.WindowGetSize().Y}";
        foreach (int scale in new[] { 0, 1, 2 })
        {
            UiTheme.ApplyTextScale(scale);
            yield return 0.3f;
            foreach (var (c, s) in new[] { (ClassId.Emberblade, Sex.Female), (ClassId.Hunter, Sex.Male), (ClassId.Lampknight, Sex.Female), (ClassId.Soulbinder, Sex.Female) })
            {
                menu.Open($"class:{Names.ClassKey(c)}:{HeroLook.Key(s)}");
                yield return 1.6f;
                Check(menu.ChosenClass == c && menu.SexFor(c) == s, $"chargen menu: {Names.ClassKey(c)} {HeroLook.Key(s)} chosen at text size {scale}");
                var flags = LayoutFlags(menu, G.GetViewport().GetVisibleRect());
                Check(flags.Count == 0, $"chargen menu: class select layout at text size {scale} ({Names.ClassKey(c)} {HeroLook.Key(s)}, {win})", flags.Count == 0 ? "" : string.Join("; ", flags.Take(6)));
                G.HarnessShot($"{ChargenShots}class_{win}_s{scale}_{Names.ClassKey(c)}_{HeroLook.Key(s)}.png");
                yield return 0.4f;
            }
            // the other sex of the same class toggles the stage at once
            menu.PickSex(Sex.Male, true);
            yield return 0.8f;
            Check(menu.SexFor(menu.ChosenClass) == Sex.Male, $"chargen menu: sex toggle at text size {scale}");
            // the designer
            menu.Open("face");
            yield return 1.5f;
            var d = menu.Designer;
            if (!Check(d != null, $"chargen menu: 外觀 opens the face designer at text size {scale}")) continue;
            foreach (var tab in d.TabKeys.ToList())
            {
                d.PickTab(tab);
                yield return tab is "preset" or "hair" ? 4.0f : 0.6f;          // card pictures render a few per second
                var flags = LayoutFlags(d, G.GetViewport().GetVisibleRect());
                Check(flags.Count == 0, $"chargen designer: tab {tab} layout at text size {scale} ({win})", flags.Count == 0 ? "" : string.Join("; ", flags.Take(6)));
                G.HarnessShot($"{ChargenShots}designer_{win}_s{scale}_{tab.Replace(":", "_")}.png");
                yield return 0.3f;
            }
            Check(d.ThumbsRendered > 0, $"chargen designer: card pictures rendered", $"{d.ThumbsRendered}");
            // editing: a slider, undo, redo, random, wild, reset, helm preview
            var start = d.Face.Signature;
            d.SetMorph("eye_size", 0.8f);
            bool moved = d.Face.Get("eye_size") > 0.79f;
            d.Undo();
            bool undone = d.Face.Signature == start;
            d.Redo();
            bool redone = d.Face.Get("eye_size") > 0.79f;
            Check(moved && undone && redone, "chargen designer: slider, undo, redo");
            d.Randomise(false);
            bool pretty = FaceManifest.Morphs.All(m => d.Face.Get(m.Key) >= m.PrettyMin - 0.001f && d.Face.Get(m.Key) <= m.PrettyMax + 0.001f);
            Check(pretty, "chargen designer: 隨機 stays within the attractive ranges");
            d.Randomise(true);
            yield return 0.6f;
            G.HarnessShot($"{ChargenShots}designer_{win}_s{scale}_wild.png");
            yield return 0.3f;
            d.Reset();
            Check(d.Face.Signature == FaceManifest.DefaultFace(d.Class, d.Sex).Signature, "chargen designer: 重設 returns to the default");
            d.SetHelmPreview(true);
            yield return 1.0f;
            var hairMi = d.Model?.FaceMesh("hair");
            G.HarnessShot($"{ChargenShots}designer_{win}_s{scale}_helm.png");
            yield return 0.3f;
            Check(d.HelmPreview, "chargen designer: helm preview on", $"hidden {d.Model?.HiddenBody}");
            d.SetHelmPreview(false);
            d.LoadPreset(FaceManifest.PresetsFor(d.Sex).First(p => !p.Id.StartsWith("default_")).Id);
            yield return 0.5f;
            string chosen = d.Face.Signature;
            d.Finish();
            yield return 0.6f;
            Check(menu.FaceFor(menu.ChosenClass, menu.SexFor(menu.ChosenClass)).Signature == chosen, "chargen designer: 完成 gives the face to the class select");
            menu.Open("identity");
            yield return 1.0f;
            var idFlags = LayoutFlags(menu, G.GetViewport().GetVisibleRect());
            Check(idFlags.Count == 0, $"chargen menu: name step layout at text size {scale} ({win})", idFlags.Count == 0 ? "" : string.Join("; ", idFlags.Take(6)));
            G.HarnessShot($"{ChargenShots}identity_{win}_s{scale}.png");
            yield return 0.4f;
        }
        UiTheme.ApplyTextScale(0);
        Log.Info("suite", $"chargen menu: viewport {size}, window {win}");
    }

    /// <summary>Close-ups for the review of the placeholder morphs: every slider group at −1 and +1, every hair, both sexes.</summary>
    private IEnumerator ChargenFaceShots()
    {
        _section = "chargen faceshots";
        yield return Until(() => Menu() != null, 30, "the title screen");
        var menu = Menu();
        if (menu == null) { Fail("chargen faceshots: no title screen"); yield break; }
        string only = Game.I.ArgValue("faceshots");
        foreach (var (c, s) in new[] { (ClassId.Emberblade, Sex.Male), (ClassId.Hunter, Sex.Female), (ClassId.Emberblade, Sex.Female), (ClassId.Hunter, Sex.Male) })
        {
            if (only != null && !only.Contains(Names.ClassKey(c) + "_" + HeroLook.Key(s))) continue;
            menu.Open($"class:{Names.ClassKey(c)}:{HeroLook.Key(s)}");
            yield return 1.2f;
            menu.Open("face");
            yield return 1.5f;
            var d = menu.Designer;
            if (d == null) { Fail("chargen faceshots: no designer"); continue; }
            d.PickTab(1);
            string tag = $"{Names.ClassKey(c)}_{HeroLook.Key(s)}";
            G.HarnessShot($"{ChargenShots}face_{tag}_default.png"); yield return 0.4f;
            foreach (var yaw in new[] { 0.0f, 1.2f })
            {
                foreach (var g in FaceManifest.Groups)
                    foreach (float v in new[] { -1f, 1f })
                    {
                        var f = new FaceData();
                        foreach (var m in FaceManifest.Morphs.Where(m => m.Group == g)) f.Set(m.Key, v);
                        d.Reset();
                        foreach (var kv in f.Morph) d.SetMorph(kv.Key, kv.Value, false);
                        d.Turn(yaw - 0.35f);
                        yield return 0.6f;
                        G.HarnessShot($"{ChargenShots}face_{tag}_{(yaw > 0 ? "side_" : "")}{g}_{(v > 0 ? "pos" : "neg")}.png"); yield return 0.3f;
                        d.Turn(0.35f - yaw);
                    }
                if (yaw > 0) break;
            }
            d.Reset();
            foreach (var h in FaceManifest.Hair.Where(x => x.For(s)))
            {
                d.SetAsset("hair", h.Id);
                yield return 0.8f;
                G.HarnessShot($"{ChargenShots}face_{tag}_hair_{h.Id}.png"); yield return 0.3f;
            }
            d.Reset();
            d.SetColour("skin", "sk_ebony"); d.SetColour("hair", "hc_frost");
            yield return 0.6f;
            G.HarnessShot($"{ChargenShots}face_{tag}_colours.png"); yield return 0.3f;
            d.Cancel();
            yield return 0.5f;
        }
    }

    /// <summary>
    /// The 16 class × sex default faces (ART-CHAR's presets) in the designer and in the inventory portrait (the hero
    /// dressed in t3 armour without the helm and the class's starter weapon). Pictures in Y:\shots\chargen\ui\real\.
    /// </summary>
    private IEnumerator ChargenRealShots()
    {
        _section = "chargen realshots";
        const string dir = "Y:/shots/chargen/ui/real/";
        System.IO.Directory.CreateDirectory(dir);
        yield return Until(() => Menu() != null, 30, "the title screen");
        var menu = Menu();
        if (menu == null) { Fail("chargen realshots: no title screen"); yield break; }
        foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
            foreach (var s in new[] { Sex.Male, Sex.Female })
            {
                string tag = $"{Names.ClassKey(c)}_{HeroLook.Key(s)}";
                string onlyRs = Game.I.ArgValue("realshots");
                if (!string.IsNullOrEmpty(onlyRs) && !onlyRs.Split(',').Contains(tag)) continue;
                menu.Open($"class:{Names.ClassKey(c)}:{HeroLook.Key(s)}");
                yield return 1.2f;
                menu.Open("face");
                yield return 2.5f;
                var d = menu.Designer;
                if (!Check(d != null && d.Face.Preset == FaceManifest.DefaultId(c, s), $"chargen realshots: {tag} designer opens on the default preset", d?.Face.Preset))
                { d?.Cancel(); continue; }
                var m = d.Model;
                Check(m != null && m.SexBody && m.FaceMesh("hair")?.Mesh != null, $"chargen realshots: {tag} sex body with hair", $"{m?.FileId} {m?.FaceReport}");
                d.PickTab("hair");
                yield return 1.0f;
                G.HarnessShot($"{dir}designer_{tag}.png"); yield return 0.3f;
                d.Turn(1.1f);
                yield return 1.0f;
                G.HarnessShot($"{dir}designer_{tag}_side.png"); yield return 0.3f;
                d.Cancel();
                yield return 0.4f;
            }
        // the inventory portrait of each default hero
        var back = new ColorRect { Color = new Color(0.03f, 0.028f, 0.027f), MouseFilter = Control.MouseFilterEnum.Ignore };
        back.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        G.UiLayer.AddChild(back);
        var portrait = new HeroPortrait3D();
        portrait.Position = new Vector2(660, 100); portrait.Size = new Vector2(600, 880);
        back.AddChild(portrait);
        var label = MenuKit.Text("", 28, MenuKit.Ivory, MenuKit.TitleFont);
        label.Position = new Vector2(660, 40);
        back.AddChild(label);
        foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
            foreach (var s in new[] { Sex.Male, Sex.Female })
            {
                string tag = $"{Names.ClassKey(c)}_{HeroLook.Key(s)}";
                string onlyRs = Game.I.ArgValue("realshots");
                if (!string.IsNullOrEmpty(onlyRs) && !onlyRs.Split(',').Contains(tag)) continue;
                var h = new Hero(Hero.NewCharacter("鏡中人", c, false, s));
                var lo = ItemDb.Loadout(c);
                Dress(h, 3, 0x1E, lo.Starter, lo.StarterOff);
                label.Text = $"{Names.Class(c)}　{HeroLook.Name(s)}　{FaceManifest.Preset(h.D.Face.Preset)?.Name}";
                portrait.SetHero(h);
                yield return 2.5f;
                var pm = portrait.Model;
                Check(pm != null && pm.BodySex == s && pm.Face?.Preset == FaceManifest.DefaultId(c, s), $"chargen realshots: {tag} portrait wears the default face", $"{pm?.FileId} {pm?.GearReport}");
                G.HarnessShot($"{dir}portrait_{tag}.png"); yield return 0.3f;
            }
        portrait.Unload();
        back.QueueFree();
        yield return 0.3f;
    }

    /// <summary>
    /// ART-ARMOR's sexed sets on all 16 heroes: every slot of t1..t4 resolves to a piece of the hero's own sex
    /// (arm_&lt;class&gt;_&lt;sex&gt;_…, the original sex through its aliases), never the other body's; portraits of t4 (with the
    /// helm) and t2 (without) in Y:\shots\chargen\ui\real\armour\.
    /// </summary>
    private IEnumerator ChargenArmour()
    {
        _section = "chargen armour";
        const string dir = "Y:/shots/chargen/ui/real/armour/";
        System.IO.Directory.CreateDirectory(dir);
        GearCatalog.Reload();
        var back = new ColorRect { Color = new Color(0.03f, 0.028f, 0.027f), MouseFilter = Control.MouseFilterEnum.Ignore };
        back.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        G.UiLayer.AddChild(back);
        var portrait = new HeroPortrait3D { Position = new Vector2(660, 100), Size = new Vector2(600, 880) };
        back.AddChild(portrait);
        var label = MenuKit.Text("", 28, MenuKit.Ivory, MenuKit.TitleFont);
        label.Position = new Vector2(660, 40);
        back.AddChild(label);
        foreach (ClassId c in Enum.GetValues(typeof(ClassId)))
            foreach (var s in new[] { Sex.Male, Sex.Female })
            {
                string tag = $"{Names.ClassKey(c)}_{HeroLook.Key(s)}", sk = HeroLook.Key(s), k = Names.ClassKey(c);
                // resolution of every slot and tier on the sex body
                var missing = new List<string>();
                foreach (var slot in GearSet.ArmorSlots)
                    for (int t = 1; t <= 4; t++)
                    {
                        string id = GearCatalog.ResolveArmor(c, new ArmorPick { Slot = slot, Tier = t, Rarity = Rarity.Rare }, sk);
                        if (id != $"arm_{k}_{sk}_{slot}_t{t}") missing.Add($"{slot}_t{t}->{id ?? "none"}");
                    }
                Check(missing.Count == 0, $"chargen armour: {tag} has its own piece for every slot and tier", string.Join(" ", missing.Take(8)));
                var h = new Hero(Hero.NewCharacter("鏡中人", c, false, s));
                var lo = ItemDb.Loadout(c);
                foreach (var (tier, mask, name) in new[] { (4, 0x1F, "t4"), (2, 0x1E, "t2") })
                {
                    Dress(h, tier, mask, lo.Starter, lo.StarterOff);
                    label.Text = $"{Names.Class(c)}　{HeroLook.Name(s)}　{name}";
                    portrait.SetHero(h);
                    yield return 2.5f;
                    var pm = portrait.Model;
                    string rep = pm?.GearReport ?? "";
                    bool own = pm != null && pm.SexBody && !rep.Contains("none") && !rep.Contains($"arm_{k}_{HeroLook.Key(HeroLook.Other(s))}_");
                    Check(own, $"chargen armour: {tag} {name} worn in the portrait", rep);
                    G.HarnessShot($"{dir}{tag}_{name}.png"); yield return 0.3f;
                }
            }
        portrait.Unload();
        back.QueueFree();
        yield return 0.3f;
    }

    // ───────────────────────── in the world ─────────────────────────

    private IEnumerator ChargenWorld()
    {
        _section = "chargen world";
        // a woman emberblade (the other sex of the class) with a chosen face, in town
        var face = FaceManifest.PresetsFor(Sex.Female).First(p => p.Id == "f_valkyr").Face.Clone();
        yield return Until(() => G.State != Game.GameState.Loading, 90, "the previous load");
        G.HarnessNext("town", 20, true, 0, true, -1);
        G.NewGame(92, "鏡中人", ClassId.Emberblade, false, Sex.Female, face);
        yield return Until(() => G.State == Game.GameState.Play && G.Player != null && G.Level != null && G.Level.Built, 120, "the hero in town");
        yield return 1.0f;
        var p = G.Player; var h = G.Hero;
        Check(h.D.Sex == Sex.Female && h.D.Face.Signature == face.Signature, "chargen world: the new hero keeps the chosen sex and face");
        Check(p.Model.BodySex == Sex.Female && p.Model.Face?.Signature == face.Signature, "chargen world: the world model wears them", $"{p.Model.FileId} fits={p.Model.BodyFits} {p.Model.FaceReport}");
        Check(h.S[Stat.ResourceGen] >= SexStats.FemaleResGenPct - 0.01f || SexStats.Off, "chargen world: 靈敏 applies", $"resgen {h.S[Stat.ResourceGen]:0.#}");
        // the inventory portrait
        G.Ui.Open("inventory");
        yield return 1.5f;
        var portrait = GearCatalog.Walk(G.Ui).OfType<HeroPortrait3D>().FirstOrDefault(x => x.IsVisibleInTree());
        Check(portrait?.Model != null && portrait.Model.BodySex == Sex.Female && portrait.Model.Face?.Signature == face.Signature, "chargen world: the inventory portrait wears the face");
        G.HarnessShot($"{ChargenShots}world_inventory.png");
        yield return 0.4f;
        // hide-helm: the face and hair show
        GearAdapter.SetHideHelm(h, true);
        yield return 0.8f;
        G.HarnessShot($"{ChargenShots}world_inventory_hidehelm.png");
        yield return 0.4f;
        GearAdapter.SetHideHelm(h, false);
        G.Ui.CloseAll();
        yield return 0.5f;
        // the designer panel in town: change the hair and the skin, keep it
        G.Ui.Open("face");
        yield return 2.5f;
        var panel = G.Ui.Find("face") as FaceDesignerPanel;
        var d = panel?.Designer;
        if (Check(d != null, "chargen world: 外觀 opens in town"))
        {
            G.HarnessShot($"{ChargenShots}world_designer.png");
            yield return 0.3f;
            d.SetAsset("hair", "cls_wildsoul");
            d.SetColour("skin", "sk_bronze");
            yield return 1.0f;
            string want = d.Face.Signature;
            d.Finish();
            yield return 1.0f;
            Check(h.D.Face.Signature == want && p.Model.Face?.Signature == want, "chargen world: the new face is on the hero and the model", p.Model.FaceReport);
            var back = SaveSystem.Load(92);
            Check(back?.Face?.Signature == want, "chargen world: and in the save");
        }
        // the mirror
        var mirror = Interactable.All.FirstOrDefault(i => i.Kind == "mirror");
        Check(mirror != null, "chargen world: the mirror stands in town", mirror == null ? "" : $"at ({mirror.Pos2.X:0.0}, {mirror.Pos2.Y:0.0})");
        if (mirror != null)
        {
            p.Teleport(mirror.Pos2 + new Vector2(0f, 2.2f).Rotated(-mirror.Rotation.Y));
            yield return 1.2f;
            G.HarnessShot($"{ChargenShots}world_mirror.png");
            yield return 0.3f;
            mirror.Use(p);
            yield return 1.5f;
            Check(G.Ui.IsOpen("face"), "chargen world: the mirror opens the designer");
            G.Ui.CloseAll();
            yield return 0.5f;
        }
        // a gear set swap keeps the face
        p.Model.SetGear(GearSet.Make(ClassId.Emberblade, 2, "sword2", null));
        yield return 0.6f;
        Check(p.Model.Face != null && p.Model.FaceMesh("hair") != null, "chargen world: the face survives a gear change", p.Model.GearReport);
        G.HarnessShot($"{ChargenShots}world_town.png");
        yield return 0.4f;
        SaveSystem.Delete(92);
    }
}
