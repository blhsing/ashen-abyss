using Godot;
using System;
using System.Collections.Generic;
using System.Linq;

namespace AshenAbyss;

/// <summary>
/// CHARGEN (CONTRACT §4 class-select redesign): every class can be either sex. The class list has a 男／女 toggle that
/// remembers the choice per class; the stage shows the hero of that class and sex in the class's signature look; the
/// class sheet has a 性別特質 panel with both sexes' trade-offs side by side (the chosen one lit); 外觀 (on the class
/// step and the name step) opens the face designer; the name step shows the chosen look. Sex and face go to the new game.
/// </summary>
public partial class MainMenu
{
    private readonly Sex[] _sexOf = new Sex[Names.ClassCount];
    private readonly Dictionary<(ClassId, Sex), FaceData> _faceOf = new();
    private MenuSeg _sexSeg;
    private Label _idLook;
    private readonly PanelContainer[] _sexCard = new PanelContainer[2];
    private readonly Label[] _sexTitle = new Label[2], _sexLines = new Label[2];
    private Label _sexNote, _sexFair;
    private FaceDesigner _designer;
    private Control _sexRow;
    private int _heroSex = -1;

    /// <summary>The sex chosen for a class on this screen (the class's own until the player picks the other).</summary>
    public Sex SexFor(ClassId c)
    {
        int i = (int)c;
        if (_sexOf[i] == Sex.Unset) _sexOf[i] = HeroLook.NativeSex(c);
        return _sexOf[i];
    }

    /// <summary>The face chosen for a class and sex on this screen (its default until the designer changed it).</summary>
    public FaceData FaceFor(ClassId c, Sex s) => _faceOf.TryGetValue((c, s), out var f) ? f : FaceManifest.DefaultFace(c, s);

    /// <summary>The designer when it is open over the creation screen (tests).</summary>
    public FaceDesigner Designer => _designer != null && IsInstanceValid(_designer) ? _designer : null;
    public ClassId ChosenClass => _cls;

    private void ResetLooks()
    {
        for (int i = 0; i < _sexOf.Length; i++) _sexOf[i] = Sex.Unset;
        _faceOf.Clear();
    }

    /// <summary>The 性別 toggle over the stage (centred in the gap between the class list and the class sheet).</summary>
    private Control BuildSexRow()
    {
        var col = MenuKit.VBox(4);
        col.MouseFilter = MouseFilterEnum.Ignore;
        var head = MenuKit.HBox(12);
        head.MouseFilter = MouseFilterEnum.Ignore;
        head.Alignment = BoxContainer.AlignmentMode.Center;
        var cap = MenuKit.Text("性別", UiTheme.Fs(24), MenuKit.Gold, MenuKit.TitleFont);
        MenuKit.Shadow(cap, new Color(0, 0, 0, 0.8f), 5, 1);
        cap.SizeFlagsVertical = SizeFlags.ShrinkCenter;
        head.AddChild(cap);
        _sexSeg = new MenuSeg(new[] { "男", "女" }, i => PickSex(i == 0 ? Sex.Male : Sex.Female, true), UiTheme.Fs(24), UiTheme.Px(120f));
        head.AddChild(_sexSeg.Root);
        col.AddChild(head);
        return col;
    }

    /// <summary>The 性別特質 block of the class sheet: both sexes side by side, the chosen one lit.</summary>
    private Control BuildSexPanel(float w)
    {
        var col = MenuKit.VBox(6);
        col.AddChild(MenuKit.Spacer(0, 4));
        var head = MenuKit.HBox(12);
        head.AddChild(MenuKit.Text("性別特質", UiTheme.Fs(26), MenuKit.Gold, MenuKit.TitleFont));
        var note = MenuKit.Text("創建後不能更改", UiTheme.Fs(20), MenuKit.Faint, MenuKit.UiFont);
        note.SizeFlagsVertical = SizeFlags.ShrinkEnd;
        head.AddChild(note);
        col.AddChild(head);
        var row = MenuKit.HBox(10);
        for (int i = 0; i < 2; i++)
        {
            var s = i == 0 ? Sex.Male : Sex.Female;
            var card = new PanelContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
            var v = MenuKit.VBox(2);
            _sexTitle[i] = MenuKit.Text($"{HeroLook.Name(s)}　{SexStats.TraitName(s)}", UiTheme.Fs(22), MenuKit.Ivory, MenuKit.TitleFont);
            v.AddChild(_sexTitle[i]);
            _sexLines[i] = MenuKit.Wrap(string.Join("\n", SexStats.Lines(s)), UiTheme.Fs(20), MenuKit.Ash, 0f, MenuKit.UiFont);
            v.AddChild(_sexLines[i]);
            card.AddChild(MenuKit.Pad(v, 14, 8, 12, 8));
            int idx = i;
            card.GuiInput += e => { if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left) { MenuKit.Click(); PickSex(idx == 0 ? Sex.Male : Sex.Female, true); } };
            card.MouseDefaultCursorShape = CursorShape.PointingHand;
            _sexCard[i] = card;
            row.AddChild(card);
        }
        col.AddChild(row);
        _sexNote = MenuKit.Wrap("", UiTheme.Fs(20), MenuKit.Ivory, w, MenuKit.BodyFont);
        col.AddChild(_sexNote);
        _sexFair = MenuKit.Wrap(SexStats.Fairness, UiTheme.Fs(20), MenuKit.Faint, w, MenuKit.UiFont);
        col.AddChild(_sexFair);
        return col;
    }

    /// <summary>The 外觀 row of the name step: the chosen look and the button to the designer.</summary>
    private Control BuildLookRow()
    {
        var col = MenuKit.VBox(4);
        col.AddChild(MenuKit.Text("外觀", UiTheme.Fs(20), MenuKit.Faint, MenuKit.UiFont));
        var row = MenuKit.HBox(10);
        _idLook = MenuKit.Text("", UiTheme.Fs(22), MenuKit.Ivory, MenuKit.TitleFont);
        _idLook.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        _idLook.SizeFlagsVertical = SizeFlags.ShrinkCenter;
        row.AddChild(_idLook);
        row.AddChild(Btn("調整外觀", OpenDesigner, MenuTone.Normal, 22, 150f));
        col.AddChild(row);
        return col;
    }

    private void FillSex(ClassId c)
    {
        var s = SexFor(c);
        _sexSeg?.Select(s == Sex.Male ? 0 : 1);
        Color cc = Names.ClassColor(c);
        for (int i = 0; i < 2; i++)
        {
            if (_sexCard[i] == null) continue;
            bool on = (i == 0) == (s == Sex.Male);
            _sexCard[i].AddThemeStyleboxOverride("panel", on
                ? MenuKit.Box(new Color(cc.R * 0.16f + 0.03f, cc.G * 0.16f + 0.03f, cc.B * 0.16f + 0.03f, 0.92f), cc.Lerp(MenuKit.Gold, 0.4f), 2, 3)
                : MenuKit.Box(new Color(0.04f, 0.037f, 0.035f, 0.7f), new Color(MenuKit.Line, 0.6f), 1, 3));
            _sexTitle[i].AddThemeColorOverride("font_color", on ? MenuKit.Gold.Lightened(0.15f) : MenuKit.Ash);
            _sexLines[i].AddThemeColorOverride("font_color", on ? MenuKit.Ivory : MenuKit.Faint);
        }
        bool interim = !HeroLook.HasSexBody(c, s) && s != HeroLook.NativeSex(c);
        if (_sexNote != null) _sexNote.Text = SexStats.Note(s) + (interim ? "\n（此性別的新模型製作中，舞台上暫以原模型示意。）" : "");
        UpdateLook();
    }

    private void UpdateLook()
    {
        if (_idLook == null) return;
        var s = SexFor(_cls);
        var f = FaceFor(_cls, s);
        var p = FaceManifest.Preset(f.Preset);
        string look = p == null ? "自訂容貌" : f.Preset == FaceManifest.DefaultId(_cls, s) ? "預設容貌" : p.Name;
        _idLook.Text = $"{HeroLook.Name(s)}　·　{look}";
    }

    /// <summary>The 男／女 toggle: the choice is kept per class; the stage shows the hero of that sex at once.</summary>
    public void PickSex(Sex s, bool flourish)
    {
        if (s == Sex.Unset || _busy) return;
        _sexOf[(int)_cls] = s;
        Log.Info("menu", $"sex {HeroLook.Key(s)} for {Names.ClassKey(_cls)}");
        FillSex(_cls);
        if (_heroClass != (int)_cls || _heroSex != (int)s) SetHero(_cls, flourish);
        if (_nameAuto) ApplySuggestedName();
        UpdatePlate();
    }

    // the class sheets suggest names of both sexes: the creation screen offers those that fit the chosen sex
    private static readonly HashSet<string> FemaleNames = new() { "布蕾妲", "瑟琳", "諾薇", "歐琳", "凱絲", "洛珂", "緹雅", "希妲", "薩菈", "苔莎", "葛蕾", "伊芙", "莎緹" };
    private static readonly HashSet<string> MaleNames = new() { "卡倫", "鐸恩", "艾恩", "墨瑞", "烏恩", "柯爾", "羅恩", "維克", "瑟菲爾", "赫岩", "鐵嵐" };

    /// <summary>Name suggestions for a class and sex: the class's own that fit the sex (or are neutral), then same-sex names of the other classes.</summary>
    private static string[] SuggestionsFor(ClassId c, Sex s)
    {
        var wrong = s == Sex.Female ? MaleNames : FemaleNames;
        var own = (MenuKit.Blurb(c).Suggestions ?? Array.Empty<string>()).Where(n => !wrong.Contains(n)).ToList();
        if (own.Count < 3)
            for (int i = 0; i < Names.ClassCount && own.Count < 4; i++)
                foreach (var n in MenuKit.Blurb((ClassId)i).Suggestions ?? Array.Empty<string>())
                    if ((s == Sex.Female ? FemaleNames : MaleNames).Contains(n) && !own.Contains(n) && own.Count < 4) own.Add(n);
        return own.ToArray();
    }

    /// <summary>外觀: the face designer for the chosen class and sex, over the creation screen.</summary>
    public void OpenDesigner()
    {
        if (_busy || Designer != null || _modalLayer == null) return;
        var c = _cls; var s = SexFor(c);
        var gear = GearSet.Showcase(c);
        _designer = FaceDesigner.Open(_modalLayer, c, s, FaceFor(c, s), FaceManifest.DefaultFace(c, s), gear,
            f =>
            {
                _faceOf[(c, s)] = f;
                _designer = null;
                if (_hero != null && IsInstanceValid(_hero) && _heroClass == (int)c && _heroSex == (int)s) _hero.SetFace(f);
                UpdateLook();
                StageVisible(true);
                FocusDefault();
            },
            () => { _designer = null; StageVisible(true); FocusDefault(); });
        StageVisible(false);
    }

    /// <summary>The brazier stage is not drawn while the designer covers it (it renders its own head).</summary>
    private void StageVisible(bool on)
    {
        if (_vp != null) _vp.RenderTargetUpdateMode = on ? SubViewport.UpdateMode.Always : SubViewport.UpdateMode.Disabled;
    }

    private static bool _prewarmed;
    private int _prewarmAt;

    /// <summary>
    /// While the title screen idles, the face meshes of the eight bodies get their morph shapes made, one body every few
    /// frames, so the first look at a class on the creation screen never waits for them.
    /// </summary>
    private void PrewarmFaces()
    {
        if (_prewarmed || _page != Page.Title) return;
        if (Engine.GetProcessFrames() % 6 != 0) return;
        if (_prewarmAt >= Names.ClassCount) { _prewarmed = true; Log.Info("chargen", $"face meshes prewarmed: {FaceRigData.PreparedCount} meshes in {FaceRigData.PrepareMs:0} ms total"); return; }
        var c = (ClassId)_prewarmAt++;
        Log.Guard("chargen", () => { var m = CharModel.CreateHero(c, HeroLook.NativeSex(c), FaceManifest.DefaultFace(c, HeroLook.NativeSex(c))); m.Free(); });
    }
}
