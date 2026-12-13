using Godot;
using System;
using System.Collections.Generic;
using System.Linq;

namespace AshenAbyss;

/// <summary>
/// CHARGEN 外觀 — the face designer (CONTRACT §4). A close-up of the hero's head on a stage of its own (neutral key,
/// two rims, a soft fill; its own World3D), grouped sliders from the face manifest (one blend-shape pair each, −1..+1),
/// hair / beard / brow pickers with thumbnails rendered from the hero's own head, colour swatches, presets, random faces
/// (an attractive range, or 狂野 anywhere), undo / redo, reset, turning the head, zoom, and a helm preview that shows the
/// hair hidden under it. Used by the class select (before a hero exists) and in town (the mirror, the inventory's 外觀
/// button), where it is free. Laid out in the 1920×1080 design space; every size comes from UiTheme.Fs / Px, and the
/// controls are built again when the text size changes.
/// </summary>
public partial class FaceDesigner : Control
{
    private const float Edge = 56f, ViewW = 860f, BarH = 116f;

    public ClassId Class { get; private set; }
    public Sex Sex { get; private set; }
    /// <summary>The face being edited (a working copy; the caller gets a clone on 完成).</summary>
    public FaceData Face { get; private set; }
    public CharModel Model => _model;
    public bool HelmPreview { get; private set; }
    public int UndoDepth => _undo.Count;
    public int RedoDepth => _redo.Count;
    public string Tab => _tabKeys.Count > 0 && _tab >= 0 && _tab < _tabKeys.Count ? _tabKeys[_tab] : "";
    public IReadOnlyList<string> TabKeys => _tabKeys;

    private Action<FaceData> _done;
    private Action _cancel;
    private FaceData _start, _reset;
    private GearSet _gearOn, _gearOff;
    private readonly List<FaceData> _undo = new(), _redo = new();
    private bool _wild;

    // 3D
    private SubViewportContainer _vpBox;
    private SubViewport _vp;
    private Node3D _pivot;
    private Camera3D _cam;
    private CharModel _model;
    private Vector3 _headAt = new(0, 1.65f, 0);
    private float _yaw = 0.35f, _yawGoal = 0.35f, _dist = 0.95f, _distGoal = 0.95f, _t;
    private bool _dragging;
    private readonly Dictionary<ulong, ShaderMaterial> _mats = new();
    private Thumbs _thumbs;

    // ui
    private Control _ui;
    private HFlowContainer _tabRow;
    private readonly List<string> _tabKeys = new();
    private readonly List<Button> _tabBtns = new();
    private int _tab;
    private ScrollContainer _scroll;
    private VBoxContainer _content;
    private Label _title, _sub, _status;
    private Button _undoBtn, _redoBtn, _helmBtn, _wildBtn;
    private readonly Dictionary<string, HSlider> _sliders = new();
    private readonly Dictionary<string, Label> _sliderVals = new();
    private bool _syncing;

    /// <summary>
    /// Opens the designer over <paramref name="host"/> (full rect). <paramref name="reset"/> is what 重設 returns to (the
    /// class's default face); <paramref name="gear"/> the look worn on the body (its helm is shown only in the helm preview).
    /// </summary>
    public static FaceDesigner Open(Control host, ClassId c, Sex s, FaceData face, FaceData reset, GearSet gear, Action<FaceData> done, Action cancel)
    {
        FaceManifest.Ensure();
        var d = new FaceDesigner { Name = "FaceDesigner", Class = c, Sex = s == Sex.Unset ? HeroLook.NativeSex(c) : s };
        d.Face = (face ?? FaceManifest.DefaultFace(c, d.Sex)).Clone();
        d._start = d.Face.Clone();
        d._reset = (reset ?? FaceManifest.DefaultFace(c, d.Sex)).Clone();
        d._done = done; d._cancel = cancel;
        d._gearOn = gear;
        if (gear != null)
        {
            // no weapons and no clothing in the close-up (a collar or hood hides the hair at the back): the bare body,
            // and in the helm preview only the worn helm
            d._gearOn = new GearSet { Class = gear.Class };
            d._gearOn.Armor[0] = gear.Armor[0];
        }
        d._gearOff = new GearSet { Class = c };
        d.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        d.MouseFilter = MouseFilterEnum.Stop;
        d.ProcessMode = ProcessModeEnum.Always;
        host.AddChild(d);
        FaceAssets.PrefetchAll();
        Log.Info("chargen", $"face designer opened: {Names.ClassKey(c)} {HeroLook.Key(d.Sex)} preset={d.Face.Preset ?? "custom"} ({FaceManifest.Source})");
        return d;
    }

    public override void _Ready()
    {
        Log.Guard("chargen", BuildStage);
        Log.Guard("chargen", BuildUi);
        UiTheme.TextScaleChanged += OnTextScale;
        MenuKit.OpenSound();
    }

    public override void _ExitTree()
    {
        UiTheme.TextScaleChanged -= OnTextScale;
    }

    private void OnTextScale(float old)
    {
        if (!IsInstanceValid(this)) return;
        Log.Guard("chargen", BuildUi);
    }

    // ───────────────────────── the head on its stage ─────────────────────────

    private void BuildStage()
    {
        _vpBox = new SubViewportContainer { Stretch = true, MouseFilter = MouseFilterEnum.Stop, Name = "View" };
        MenuKit.Place(_vpBox, 0, 0, 0, 1, Edge + 10, Edge + 10, Edge + ViewW - 10, -(BarH + 74));
        AddChild(_vpBox);
        _vp = new SubViewport
        {
            OwnWorld3D = true, TransparentBg = false, HandleInputLocally = false, Msaa3D = Viewport.Msaa.Msaa4X,
            RenderTargetUpdateMode = SubViewport.UpdateMode.WhenVisible, Size = new Vector2I(840, 860),
            PositionalShadowAtlasSize = 4096,          // the key and both rims cast shadows (a rim without one shines through the head)
        };
        _vpBox.AddChild(_vp);
        _vpBox.GuiInput += OnViewInput;

        var root = new Node3D { Name = "Stage" };
        _vp.AddChild(root);
        var env = new Godot.Environment
        {
            BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new Color(0.035f, 0.033f, 0.036f),
            AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = new Color(0.55f, 0.56f, 0.6f), AmbientLightEnergy = 0.22f,
            TonemapMode = Godot.Environment.ToneMapper.Aces, TonemapExposure = 1.0f, TonemapWhite = 6f,
        };
        root.AddChild(new WorldEnvironment { Environment = env });
        // a soft backdrop: a dark disc that falls off into the panel's black, so the hair edge reads against it
        var back = new MeshInstance3D
        {
            Mesh = new QuadMesh { Size = new Vector2(3.2f, 3.2f) }, Position = new Vector3(0, 1.62f, -0.9f),
            MaterialOverride = new StandardMaterial3D
            {
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                AlbedoTexture = new GradientTexture2D
                {
                    Gradient = new Gradient { Offsets = new[] { 0f, 1f }, Colors = new[] { new Color(0.16f, 0.14f, 0.13f, 1f), new Color(0.035f, 0.033f, 0.036f, 1f) } },
                    Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new Vector2(0.5f, 0.5f), FillTo = new Vector2(1f, 0.5f), Width = 256, Height = 256,
                },
            },
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        root.AddChild(back);
        // neutral key from the upper front-left, a warm-neutral fill, two near-white rims behind (CONTRACT: neutral key + rim)
        SpotLight3D Spot(string name, Color c, float e, Vector3 pos, Vector3 at, float angle, bool shadow)
        {
            var l = new SpotLight3D { Name = name, LightColor = c, LightEnergy = e, SpotRange = 6f, SpotAngle = angle, SpotAttenuation = 0.6f, ShadowEnabled = shadow, LightSpecular = name == "Key" ? 0.3f : 0.4f };      // a soft key: no hard white band down the nose
            l.ShadowBias = 0.02f; l.ShadowNormalBias = 0.8f; l.ShadowBlur = 1.2f;
            l.Transform = new Transform3D(Basis.LookingAt((at - pos).Normalized(), Vector3.Up), pos);
            root.AddChild(l);
            return l;
        }
        var head = new Vector3(0, 1.64f, 0);
        Spot("Key", new Color(1f, 0.97f, 0.93f), 2.4f, new Vector3(-1.1f, 2.3f, 1.6f), head, 30f, true);
        Spot("Fill", new Color(0.9f, 0.93f, 1f), 0.7f, new Vector3(1.4f, 1.7f, 1.5f), head, 32f, false);
        Spot("Rim", new Color(0.95f, 0.95f, 0.97f), 2.4f, new Vector3(0.75f, 2.05f, -1.65f), head, 28f, true);      // rims cast shadows: they stand behind the head and would shine through it (white bands on the far side of the nose)
        Spot("Rim2", new Color(0.92f, 0.94f, 1f), 1.8f, new Vector3(-0.8f, 1.95f, -1.6f), head, 28f, true);      // well behind the head: they catch the outline only
        // test switch --designer-lights=key,fill,rim,rim2 (the lights to keep; diagnostics of the look)
        string keep = Game.I?.ArgValue("designer-lights");
        if (!string.IsNullOrEmpty(keep))
            foreach (var l in root.GetChildren().OfType<SpotLight3D>()) l.Visible = keep.Split(',').Contains(l.Name.ToString().ToLowerInvariant());

        _pivot = new Node3D { Name = "Pivot" };
        root.AddChild(_pivot);
        _cam = new Camera3D { Fov = 24f, Near = 0.05f, Far = 20f, Current = true };
        root.AddChild(_cam);

        BuildModel();
        _thumbs = new Thumbs(this);
        AddChild(_thumbs.Viewport);
    }

    private void BuildModel()
    {
        if (_model != null && IsInstanceValid(_model)) { _pivot.RemoveChild(_model); _model.QueueFree(); }
        _mats.Clear();
        _model = CharModel.CreateHero(Class, Sex, Face);
        _pivot.AddChild(_model);
        ApplyGear();
        _model.Play("Idle_Loop");                  // a calm upright idle: the weapon stances lean and crouch out of the close-up
        Own(_model, _mats);
        // the camera looks at the head bone at rest
        if (_model.Skeleton != null)
        {
            int hb = _model.Skeleton.FindBone("Head");
            if (hb >= 0) _headAt = _model.Skeleton.GetBoneGlobalRest(hb).Origin + new Vector3(0, 0.055f, 0.02f);
        }
    }

    private void ApplyGear()
    {
        var g = HelmPreview ? _gearOn : _gearOff;
        if (g == null) g = new GearSet { Class = Class };
        _model.SetGear(g);
    }

    /// <summary>The level grades the shared character materials; the designer wears copies with a fixed neutral grade.</summary>
    internal static void Own(CharModel m, Dictionary<ulong, ShaderMaterial> mats)
    {
        foreach (var mi in GearCatalog.Walk(m).OfType<MeshInstance3D>())
        {
            if (mi.Mesh == null) continue;
            for (int s = 0; s < mi.Mesh.GetSurfaceCount(); s++)
            {
                if (mi.GetSurfaceOverrideMaterial(s) is not ShaderMaterial src || src.Shader == null) continue;
                if (!(src.Shader.ResourcePath.EndsWith("char.gdshader", StringComparison.Ordinal) || src.Shader.ResourceName == "char_hair") || mats.ContainsValue(src)) continue;
                if (!mats.TryGetValue(src.GetInstanceId(), out var own))
                {
                    own = (ShaderMaterial)src.Duplicate();
                    own.SetShaderParameter("grade_tint", new Vector3(0.78f, 0.78f, 0.78f));
                    own.SetShaderParameter("grade_desat", 0.06f);
                    own.SetShaderParameter("scene_rim", Vector3.Zero);
                    mats[src.GetInstanceId()] = own;
                }
                mi.SetSurfaceOverrideMaterial(s, own);
            }
        }
    }

    public override void _Process(double delta)
    {
        float dt = (float)delta;
        _t += dt;
        if (!_dragging) _yaw = Mathf.Lerp(_yaw, _yawGoal, 1f - Mathf.Exp(-dt * 8f));
        _dist = Mathf.Lerp(_dist, _distGoal, 1f - Mathf.Exp(-dt * 8f));
        if (_pivot != null) _pivot.Rotation = new Vector3(0, _yaw, 0);
        if (_cam != null)
        {
            // the lens follows the head bone (smoothed: the idle breathes, the close-up should not)
            if (_model?.Skeleton != null)
            {
                int hb = _model.Skeleton.FindBone("Head");
                if (hb >= 0)
                {
                    var hp = (_model.Skeleton.GlobalTransform * _model.Skeleton.GetBoneGlobalPose(hb)).Origin + new Vector3(0, 0.055f, 0);
                    hp = new Vector3(0f, hp.Y, 0.02f);
                    _headAt = _headSnap ? hp : _headAt.Lerp(hp, 1f - Mathf.Exp(-dt * 1.5f));
                    _headSnap = false;
                }
            }
            var at = _headAt + new Vector3(0, -0.01f + 0.004f * Mathf.Sin(_t * 0.6f), 0);
            float aspect = _vp != null && _vp.Size.Y > 0 ? _vp.Size.X / (float)_vp.Size.Y : 1f;
            float d = _dist / Mathf.Clamp(aspect, 0.6f, 1.4f) * 0.9f;
            var pos = at + new Vector3(0, 0.03f, d);
            _cam.Transform = new Transform3D(Basis.LookingAt((at - pos).Normalized(), Vector3.Up), pos);
        }
        // a hair or brow put on since the last frame wears the shared materials: the designer's own copies
        if (_model != null && _ownSig != _model.FaceReport + _model.GearSignature) { _ownSig = _model.FaceReport + _model.GearSignature; Own(_model, _mats); }
        if (_camLogged < 3 && _t > 0.5f * (_camLogged + 1) && _model?.Skeleton != null)
        {
            _camLogged++;
            int hb = _model.Skeleton.FindBone("Head");
            var pose = hb >= 0 ? _model.Skeleton.GlobalTransform * _model.Skeleton.GetBoneGlobalPose(hb) : Transform3D.Identity;
            Log.Info("chargen", $"designer camera {_cam?.GlobalPosition} looks at {_headAt}; head bone now {pose.Origin}; model at {_model.GlobalPosition}; skeleton xform {_model.Skeleton.GlobalTransform.Origin} scale {_model.Skeleton.GlobalTransform.Basis.Scale}; vp {_vp?.Size}");
        }
        _thumbs?.Tick();
    }
    private string _ownSig = "";
    private int _camLogged;
    private bool _headSnap = true;

    private void OnViewInput(InputEvent e)
    {
        if (e is InputEventMouseButton mb)
        {
            if (mb.ButtonIndex == MouseButton.Left) _dragging = mb.Pressed;
            else if (mb.Pressed && mb.ButtonIndex == MouseButton.WheelUp) _distGoal = Mathf.Clamp(_distGoal - 0.05f, 0.45f, 2.0f);
            else if (mb.Pressed && mb.ButtonIndex == MouseButton.WheelDown) _distGoal = Mathf.Clamp(_distGoal + 0.05f, 0.45f, 2.0f);
            _vpBox.AcceptEvent();
        }
        else if (e is InputEventMouseMotion mm && _dragging)
        {
            _yaw += mm.Relative.X * 0.012f;
            _yawGoal = _yaw;
            _vpBox.AcceptEvent();
        }
    }

    public void Turn(float rad) => _yawGoal += rad;

    // ───────────────────────── editing ─────────────────────────

    private void Push()
    {
        _undo.Add(Face.Clone());
        if (_undo.Count > 64) _undo.RemoveAt(0);
        _redo.Clear();
        SyncButtons();
    }

    /// <summary>Shows the working face on the model (the record is replaced, so the model sees a new face).</summary>
    private void Show()
    {
        Face = Face.Clone();
        _model?.SetFace(Face);
        SyncButtons();
    }

    public void SetMorph(string key, float v, bool record = true)
    {
        if (record) Push();
        Face.Set(key, v);
        Face.Preset = null;
        Show();
        SyncSliders();
    }

    public void SetAsset(string kind, string id)
    {
        Push();
        switch (kind) { case "hair": Face.Hair = id; break; case "beard": Face.Beard = id; break; case "brows": Face.Brows = id; break; }
        Face.Preset = null;
        Show();
        RefreshContent();
    }

    public void SetColour(string kind, string id)
    {
        Push();
        switch (kind) { case "skin": Face.SkinTone = id; break; case "hair": Face.HairColor = id; break; case "eye": Face.EyeColor = id; break; }
        Show();
        RefreshContent();
    }

    public void SetOverlay(string id, float v, bool record = true)
    {
        if (record) Push();
        Face.SetOverlay(id, v);
        Show();
    }

    public void LoadPreset(string id)
    {
        var p = FaceManifest.Preset(id);
        if (p?.Face == null) return;
        Push();
        Face = p.Face.Clone();
        Face.Preset = id;
        Show();
        SyncSliders();
        RefreshContent();
    }

    public void Randomise(bool wild)
    {
        Push();
        Face = FaceManifest.Random(Class, Sex, Rng.R, wild);
        Show();
        SyncSliders();
        RefreshContent();
        Status(wild ? "狂野隨機：五官不受常理約束。" : "隨機：在好看的範圍內變化。");
    }

    public void Reset()
    {
        Push();
        Face = _reset.Clone();
        Show();
        SyncSliders();
        RefreshContent();
        Status("已回到此職業的預設容貌。");
    }

    public void Undo()
    {
        if (_undo.Count == 0) return;
        _redo.Add(Face.Clone());
        Face = _undo[^1];
        _undo.RemoveAt(_undo.Count - 1);
        Show(); SyncSliders(); RefreshContent();
    }

    public void Redo()
    {
        if (_redo.Count == 0) return;
        _undo.Add(Face.Clone());
        Face = _redo[^1];
        _redo.RemoveAt(_redo.Count - 1);
        Show(); SyncSliders(); RefreshContent();
    }

    public void SetHelmPreview(bool on)
    {
        HelmPreview = on;
        if (_model != null) { ApplyGear(); Own(_model, _mats); }
        if (_helmBtn != null) _helmBtn.SetPressedNoSignal(on);
    }

    public void Finish()
    {
        var f = Face.Clone();
        Log.Info("chargen", $"face designer done: {Names.ClassKey(Class)} {HeroLook.Key(Sex)} {f}");
        MenuKit.CloseSound();
        var d = _done;
        QueueFree();
        if (d != null) Log.Guard("chargen", () => d(f));
    }

    public void Cancel()
    {
        Log.Info("chargen", "face designer cancelled");
        MenuKit.CloseSound();
        var c = _cancel;
        QueueFree();
        if (c != null) Log.Guard("chargen", c);
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (e is not InputEventKey k || !k.Pressed || k.Echo) return;
        if (k.Keycode == Key.Escape) { Cancel(); GetViewport().SetInputAsHandled(); }
        else if (k.CtrlPressed && k.Keycode == Key.Z) { if (k.ShiftPressed) Redo(); else Undo(); GetViewport().SetInputAsHandled(); }
        else if (k.CtrlPressed && k.Keycode == Key.Y) { Redo(); GetViewport().SetInputAsHandled(); }
    }

    // ───────────────────────── the controls ─────────────────────────

    private int Fs(int s) => UiTheme.Fs(s);
    private float Px(float p) => UiTheme.Px(p);

    private void BuildUi()
    {
        if (_ui != null && IsInstanceValid(_ui)) { RemoveChild(_ui); _ui.QueueFree(); }
        _sliders.Clear(); _sliderVals.Clear(); _tabBtns.Clear(); _tabKeys.Clear();
        _ui = new Control { Name = "Ui", MouseFilter = MouseFilterEnum.Ignore };
        _ui.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(_ui);
        MoveChild(_ui, 0);
        var dim = new ColorRect { Color = new Color(0.012f, 0.011f, 0.012f, 1f), MouseFilter = MouseFilterEnum.Ignore };
        dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        _ui.AddChild(dim);

        // the frame round the head
        var viewFrame = MenuKit.Frame(true);
        viewFrame.MouseFilter = MouseFilterEnum.Ignore;
        MenuKit.Place(viewFrame, 0, 0, 0, 1, Edge, Edge, Edge + ViewW, -(BarH + 64));
        _ui.AddChild(viewFrame);

        // the tools under the head: turn, front, zoom, helm preview
        var tools = MenuKit.HBox(10);
        tools.MouseFilter = MouseFilterEnum.Ignore;
        MenuKit.Place(tools, 0, 1, 0, 1, Edge, -(BarH + 56), Edge + ViewW, -(BarH + 4));
        tools.AddChild(MenuKit.Btn("◀ 轉動", () => Turn(-0.6f), MenuTone.Normal, Fs(20), Px(118)));
        tools.AddChild(MenuKit.Btn("正面", () => { _yawGoal = 0f; }, MenuTone.Normal, Fs(20), Px(88)));
        tools.AddChild(MenuKit.Btn("轉動 ▶", () => Turn(0.6f), MenuTone.Normal, Fs(20), Px(118)));
        tools.AddChild(MenuKit.Btn("拉近", () => _distGoal = Mathf.Clamp(_distGoal - 0.12f, 0.45f, 2.0f), MenuTone.Normal, Fs(20), Px(88)));
        tools.AddChild(MenuKit.Btn("拉遠", () => _distGoal = Mathf.Clamp(_distGoal + 0.12f, 0.45f, 2.0f), MenuTone.Normal, Fs(20), Px(88)));
        var gap0 = MenuKit.Spacer(); gap0.SizeFlagsHorizontal = SizeFlags.ExpandFill; tools.AddChild(gap0);
        _helmBtn = MenuKit.Check("頭盔預覽", HelmPreview, SetHelmPreview, Fs(22));
        _helmBtn.TooltipText = "戴上頭盔看看：頭盔蓋住的頭髮會隱藏。";
        _helmBtn.Disabled = _gearOn == null || _gearOn.Armor[0] == null;
        tools.AddChild(_helmBtn);

        // the editing panel
        var panel = MenuKit.Glass(0.84f);
        MenuKit.Place(panel, 0, 0, 1, 1, Edge + ViewW + 24, Edge, -Edge, -(BarH + 4));
        _ui.AddChild(panel);
        var col = MenuKit.VBox(8);
        panel.AddChild(MenuKit.Pad(col, 26, 18, 22, 16));
        var head = MenuKit.HBox(14);
        _title = MenuKit.Text("外觀", Fs(40), MenuKit.Ivory, MenuKit.TitleFont);
        MenuKit.Shadow(_title, new Color(0, 0, 0, 0.8f), 6, 2);
        head.AddChild(_title);
        _sub = MenuKit.Text($"{Names.Class(Class)}　·　{HeroLook.Name(Sex)}", Fs(22), Names.ClassColor(Class).Lerp(MenuKit.Ivory, 0.35f), MenuKit.UiFont);
        _sub.SizeFlagsVertical = SizeFlags.ShrinkEnd;
        head.AddChild(_sub);
        col.AddChild(head);
        col.AddChild(MenuKit.Rule(new Color(MenuKit.Line, 0.8f)));

        _tabRow = new HFlowContainer();
        _tabRow.AddThemeConstantOverride("h_separation", 6);
        _tabRow.AddThemeConstantOverride("v_separation", 6);
        col.AddChild(_tabRow);
        _tabKeys.Add("preset");
        foreach (var g in FaceManifest.Groups) _tabKeys.Add("g:" + g);
        _tabKeys.Add("hair"); _tabKeys.Add("colour");
        if (FaceManifest.Overlays.Any(o => o.For(Sex))) _tabKeys.Add("overlay");
        var seg = new MenuSeg(_tabKeys.Select(TabName).ToArray(), PickTab, Fs(20), Px(78));
        foreach (var b in seg.Buttons) { seg.Root.RemoveChild(b); _tabRow.AddChild(b); _tabBtns.Add(b); }
        _scroll = new ScrollContainer
        {
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, VerticalScrollMode = ScrollContainer.ScrollMode.Auto,
            SizeFlagsVertical = SizeFlags.ExpandFill, SizeFlagsHorizontal = SizeFlags.ExpandFill, FollowFocus = true,
        };
        col.AddChild(_scroll);
        _content = MenuKit.VBox(10);
        _content.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        var pad = MenuKit.Pad(_content, 2, 4, 14, 8);
        pad.SizeFlagsHorizontal = SizeFlags.ExpandFill;            // a scroll container gives its child only its minimum width otherwise
        _scroll.AddChild(pad);
        _status = MenuKit.Wrap("", Fs(20), MenuKit.Faint, 0f, MenuKit.UiFont);
        col.AddChild(_status);

        // the bar: random faces, history, reset; cancel and done
        var bar = MenuKit.HBox(12);
        bar.MouseFilter = MouseFilterEnum.Ignore;
        MenuKit.Place(bar, 0, 1, 1, 1, Edge, -(BarH - 18), -Edge, -38);
        _ui.AddChild(bar);
        bar.AddChild(MenuKit.Btn("隨機", () => Randomise(_wild), MenuTone.Normal, Fs(22), Px(128)));
        _wildBtn = MenuKit.Check("狂野", _wild, on => _wild = on, Fs(22), MenuKit.Blood);
        _wildBtn.TooltipText = "勾選後，隨機會讓每個五官在整個範圍內變化，不再只取好看的範圍。";
        bar.AddChild(_wildBtn);
        _undoBtn = MenuKit.Btn("復原", Undo, MenuTone.Normal, Fs(22), Px(112));
        _undoBtn.TooltipText = "Ctrl＋Z";
        bar.AddChild(_undoBtn);
        _redoBtn = MenuKit.Btn("重做", Redo, MenuTone.Normal, Fs(22), Px(112));
        _redoBtn.TooltipText = "Ctrl＋Y";
        bar.AddChild(_redoBtn);
        bar.AddChild(MenuKit.Btn("重設", Reset, MenuTone.Normal, Fs(22), Px(112)));
        var gap = MenuKit.Spacer(); gap.SizeFlagsHorizontal = SizeFlags.ExpandFill; bar.AddChild(gap);
        bar.AddChild(MenuKit.Btn("取消", Cancel, MenuTone.Normal, Fs(22), Px(140)));
        bar.AddChild(MenuKit.Btn("完成", Finish, MenuTone.Primary, Fs(24), Px(200)));

        _tab = Math.Clamp(_tab, 0, _tabKeys.Count - 1);
        PickTab(_tab);
        SyncButtons();
    }

    private static string TabName(string key) => key switch
    {
        "preset" => "預設", "hair" => "髮鬚", "colour" => "色彩", "overlay" => "妝容",
        _ => key.StartsWith("g:") ? key[2..] : key,
    };

    public void PickTab(int i)
    {
        _tab = Math.Clamp(i, 0, Math.Max(0, _tabKeys.Count - 1));
        for (int j = 0; j < _tabBtns.Count; j++) _tabBtns[j].SetPressedNoSignal(j == _tab);
        RefreshContent();
        if (_scroll != null) _scroll.ScrollVertical = 0;
    }

    public void PickTab(string key) { int i = _tabKeys.IndexOf(key); if (i >= 0) PickTab(i); }

    private void SyncButtons()
    {
        if (_undoBtn != null) _undoBtn.Disabled = _undo.Count == 0;
        if (_redoBtn != null) _redoBtn.Disabled = _redo.Count == 0;
    }

    private void Status(string text) { if (_status != null) _status.Text = text; }

    private void SyncSliders()
    {
        _syncing = true;
        foreach (var (k, s) in _sliders) if (IsInstanceValid(s)) s.Value = Face.Get(k);
        foreach (var (k, l) in _sliderVals) if (IsInstanceValid(l)) l.Text = ValText(Face.Get(k));
        _syncing = false;
    }

    private static string ValText(float v) => v == 0f ? "0" : (v > 0 ? "+" : "−") + MathF.Abs(v * 100f).ToString("0");

    private void RefreshContent()
    {
        if (_content == null) return;
        foreach (var c in _content.GetChildren()) { _content.RemoveChild(c); c.QueueFree(); }
        _sliders.Clear(); _sliderVals.Clear();
        string key = Tab;
        if (key == "preset") BuildPresets();
        else if (key.StartsWith("g:")) BuildSliders(key[2..]);
        else if (key == "hair") BuildAssets();
        else if (key == "colour") BuildColours();
        else if (key == "overlay") BuildOverlays();
    }

    private Label Section(string text)
    {
        var l = MenuKit.Text(text, Fs(24), MenuKit.Gold, MenuKit.TitleFont);
        _content.AddChild(l);
        return l;
    }

    private void BuildSliders(string group)
    {
        foreach (var m in FaceManifest.Morphs.Where(m => m.Group == group))
        {
            var row = MenuKit.HBox(10);
            var name = MenuKit.Text(m.Label, Fs(22), MenuKit.Ivory, MenuKit.UiFont);
            UiTheme.MinSize(name, 132, 0);
            row.AddChild(name);
            var neg = MenuKit.Text(m.NegLabel, Fs(20), MenuKit.Ash, MenuKit.UiFont);
            neg.HorizontalAlignment = HorizontalAlignment.Right;
            UiTheme.MinSize(neg, 56, 0);
            row.AddChild(neg);
            var s = MenuKit.Slider(-1, 1, 0.01, Px(240));
            s.SizeFlagsHorizontal = SizeFlags.ExpandFill;
            s.Value = Face.Get(m.Key);
            string k = m.Key;
            bool dragging = false;
            s.DragStarted += () => { dragging = true; Push(); };
            s.DragEnded += _ => dragging = false;
            s.ValueChanged += v =>
            {
                if (_syncing) return;
                if (!dragging) { _undo.Add(Face.Clone()); _redo.Clear(); }        // a key or a right click: one step each
                Face.Set(k, (float)v);
                Face.Preset = null;
                Show();
                if (_sliderVals.TryGetValue(k, out var vl)) vl.Text = ValText((float)v);
            };
            s.TooltipText = $"{m.Label}：{m.NegLabel} ↔ {m.PosLabel}（右鍵歸零）";
            s.GuiInput += e => { if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Right) { s.Value = 0; s.AcceptEvent(); } };
            row.AddChild(s);
            var pos = MenuKit.Text(m.PosLabel, Fs(20), MenuKit.Ash, MenuKit.UiFont);
            UiTheme.MinSize(pos, 56, 0);
            row.AddChild(pos);
            var val = MenuKit.Text(ValText(Face.Get(m.Key)), Fs(20), MenuKit.Gold, MenuKit.UiFont);
            val.HorizontalAlignment = HorizontalAlignment.Right;
            UiTheme.MinSize(val, 52, 0);
            row.AddChild(val);
            _content.AddChild(row);
            _sliders[k] = s; _sliderVals[k] = val;
        }
        var hint = MenuKit.Wrap("拖曳滑桿調整；在滑桿上按右鍵可歸零。拖曳左側畫面可轉動頭部，滾輪可拉近拉遠。", Fs(20), MenuKit.Faint, 0f, MenuKit.UiFont);
        _content.AddChild(hint);
        if (!FaceManifest.FromFile)
        {
            // honest about the placeholders: the shapes are approximations until the new heads arrive
            _content.AddChild(MenuKit.Wrap("目前為暫用的五官變形；新版頭部模型完成後，同樣的滑桿會套用更細緻的造型。", Fs(20), MenuKit.Faint, 0f, MenuKit.UiFont));
        }
    }

    private Control Card(string key, string title, bool on, Action pick, FaceData thumbFace, float w = 168f, string thumbPath = null)
    {
        var b = new Button { ToggleMode = true, ButtonPressed = on, FocusMode = FocusModeEnum.All, MouseDefaultCursorShape = CursorShape.PointingHand, TooltipText = title };
        if (!MenuKit.Plate(b, 8f, 8f, 8f, 8f, Palette.Ember))
        {
            b.AddThemeStyleboxOverride("normal", MenuKit.Box(MenuKit.RowBg, new Color(MenuKit.Line, 0.6f), 1, 2, 6, 6));
            b.AddThemeStyleboxOverride("hover", MenuKit.Box(new Color(0.12f, 0.10f, 0.085f, 0.95f), Palette.Ember.Darkened(0.3f), 1, 2, 6, 6));
            b.AddThemeStyleboxOverride("pressed", MenuKit.Box(new Color(0.22f, 0.12f, 0.05f, 0.97f), Palette.Ember, 2, 2, 6, 6));
            b.AddThemeStyleboxOverride("hover_pressed", MenuKit.Box(new Color(0.25f, 0.14f, 0.06f, 0.97f), Palette.Ember.Lightened(0.15f), 2, 2, 6, 6));
        }
        b.AddThemeStyleboxOverride("focus", MenuKit.FocusBox());
        UiTheme.MinSize(b, w, w + 34);
        var v = MenuKit.VBox(4);
        v.MouseFilter = MouseFilterEnum.Ignore;
        MenuKit.Place(v, 0, 0, 1, 1, 8, 8, -8, -6);
        b.AddChild(v);
        var pic = new TextureRect
        {
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
            SizeFlagsVertical = SizeFlags.ExpandFill, MouseFilter = MouseFilterEnum.Ignore,
        };
        v.AddChild(pic);
        var name = UiTheme.Trimmed(MenuKit.Text(title, Fs(20), on ? MenuKit.Gold : MenuKit.Ivory, MenuKit.UiFont), false);
        name.HorizontalAlignment = HorizontalAlignment.Center;
        name.MouseFilter = MouseFilterEnum.Ignore;
        v.AddChild(name);
        // ART-CHAR's picture when the manifest names one; else the hero's own head is photographed with that face
        Texture2D given = !string.IsNullOrEmpty(thumbPath) && ResourceLoader.Exists(thumbPath) ? GD.Load<Texture2D>(thumbPath) : null;
        if (given != null) pic.Texture = given;
        else if (thumbFace != null) _thumbs.Request(key, thumbFace, tex => { if (IsInstanceValid(pic)) pic.Texture = tex; });
        b.Pressed += () => { MenuKit.Click(); Log.Guard("chargen", pick); };
        b.MouseEntered += MenuKit.Hover;
        return b;
    }

    private GridContainer Grid(int columns)
    {
        var g = new GridContainer { Columns = columns, SizeFlagsHorizontal = SizeFlags.ExpandFill };
        g.AddThemeConstantOverride("h_separation", 10);
        g.AddThemeConstantOverride("v_separation", 10);
        _content.AddChild(g);
        return g;
    }

    private int Columns(float cardW) => Math.Max(2, (int)((Size.X - (Edge + ViewW + 24) - Edge - 70f) / (Px(cardW) + 10f)));

    private void BuildPresets()
    {
        Section("預設容貌");
        var grid = Grid(Columns(168));
        string own = FaceManifest.DefaultId(Class, Sex);
        var list = FaceManifest.PresetsFor(Sex).OrderBy(p => p.Id == own ? 0 : p.Id.StartsWith("default_") ? 2 : 1).ToList();
        foreach (var p in list)
        {
            string id = p.Id;
            var f = p.Face.Clone();
            string title = p.Id == own ? "預設" : p.Name;
            grid.AddChild(Card("preset:" + id, title, Face.Preset == id, () => LoadPreset(id), f, 168f, p.Thumb));
        }
    }

    private void BuildAssets()
    {
        void Pick(string kind, string title, List<FaceAsset> list, string current)
        {
            var avail = list.Where(a => a.For(Sex)).ToList();
            if (avail.Count == 0) return;
            Section(title);
            var grid = Grid(Columns(150));
            var own = Face.Clone();
            SetKind(own, kind, null);
            if (_model != null && _model.HasOwnFace(kind)) grid.AddChild(Card($"{kind}:own", "原本", current == null, () => SetAsset(kind, null), own, 150));
            foreach (var a in avail)
            {
                // a card without ART-CHAR's picture is photographed like theirs: the neutral head (reference skin tone, brown
                // hair, no beard) wearing only this asset
                var f = string.IsNullOrEmpty(a.Thumb) ? new FaceData { Hair = "none", Beard = "none", SkinTone = "#bd8f75", HairColor = "hc_umber", EyeColor = "ec_umber" } : Face.Clone();
                SetKind(f, kind, a.Id);
                string id = a.Id;
                grid.AddChild(Card($"{kind}:{a.Id}", a.Name, current == a.Id, () => SetAsset(kind, id), f, 150, a.Thumb));
            }
        }
        Pick("hair", "髮型", FaceManifest.Hair, Face.Hair);
        if (FaceManifest.Beards.Any(b => b.For(Sex) && b.Id != "none")) Pick("beard", "鬍鬚", FaceManifest.Beards, Face.Beard);
        Pick("brows", "眉形", FaceManifest.Brows, Face.Brows);
    }

    private static void SetKind(FaceData f, string kind, string id)
    {
        switch (kind) { case "hair": f.Hair = id; break; case "beard": f.Beard = id; break; case "brows": f.Brows = id; break; }
    }

    private void BuildColours()
    {
        void Swatches(string kind, string title, List<Swatch> list, string current, string note = null)
        {
            if (list.Count == 0) return;
            Section(title);
            if (note != null) _content.AddChild(MenuKit.Wrap(note, Fs(20), MenuKit.Faint, 0f, MenuKit.UiFont));
            var flow = new HFlowContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
            flow.AddThemeConstantOverride("h_separation", 8);
            flow.AddThemeConstantOverride("v_separation", 8);
            _content.AddChild(flow);
            var ownB = MenuKit.Btn("預設", () => SetColour(kind, null), current == null ? MenuTone.Primary : MenuTone.Normal, Fs(20), Px(96));
            ownB.TooltipText = "此職業預設容貌的顏色";
            UiTheme.MinSize(ownB, 96, 58);
            flow.AddChild(ownB);
            foreach (var s in list)
            {
                string id = s.Id;
                var b = new Button { FocusMode = FocusModeEnum.All, TooltipText = s.Name, MouseDefaultCursorShape = CursorShape.PointingHand };
                UiTheme.MinSize(b, 58, 58);
                bool on = current == id;
                var box = MenuKit.FlatBox(s.Color, on ? MenuKit.Gold : new Color(0.25f, 0.23f, 0.21f), on ? 3 : 1, 3);
                var hot = MenuKit.FlatBox(s.Color.Lightened(0.08f), Palette.Ember, 2, 3);
                b.AddThemeStyleboxOverride("normal", box);
                b.AddThemeStyleboxOverride("hover", hot);
                b.AddThemeStyleboxOverride("pressed", hot);
                b.AddThemeStyleboxOverride("focus", MenuKit.FocusBox());
                b.Pressed += () => { MenuKit.Click(); SetColour(kind, id); };
                b.MouseEntered += MenuKit.Hover;
                flow.AddChild(b);
            }
            var cur = list.FirstOrDefault(x => x.Id == current);
            _content.AddChild(MenuKit.Text("目前：" + (cur?.Name ?? "預設"), Fs(20), MenuKit.Ash, MenuKit.UiFont));
        }
        Swatches("skin", "膚色", FaceManifest.SkinTones, Face.SkinTone);
        Swatches("hair", "髮色", FaceManifest.HairColors, Face.HairColor, "髮色同時套用於眉毛與鬍鬚。");
        Swatches("eye", "瞳色", FaceManifest.EyeColors, Face.EyeColor, FaceManifest.TintMask(_model?.FileId) == null ? "瞳色會記錄下來，待新版頭部模型完成後顯示。" : null);
    }

    private void BuildOverlays()
    {
        Section("妝容與印記");
        foreach (var o in FaceManifest.Overlays.Where(o => o.For(Sex)))
        {
            var row = MenuKit.HBox(10);
            // ART-CHAR's picture of the mark on a face, so the row shows what the slider paints
            if (!string.IsNullOrEmpty(o.Thumb) && ResourceLoader.Exists(o.Thumb))
            {
                var pic = new TextureRect
                {
                    Texture = GD.Load<Texture2D>(o.Thumb), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                    StretchMode = TextureRect.StretchModeEnum.KeepAspectCovered, MouseFilter = MouseFilterEnum.Ignore,
                    SizeFlagsVertical = SizeFlags.ShrinkCenter, TooltipText = o.Name,
                };
                UiTheme.MinSize(pic, 64, 64);
                row.AddChild(pic);
            }
            var name = MenuKit.Text(o.Name, Fs(22), MenuKit.Ivory, MenuKit.UiFont);
            UiTheme.MinSize(name, 160, 0);
            row.AddChild(name);
            var s = MenuKit.Slider(0, 1, 0.01, Px(260));
            s.SizeFlagsHorizontal = SizeFlags.ExpandFill;
            s.Value = Face.Overlay(o.Id);
            string id = o.Id;
            bool dragging = false;
            s.DragStarted += () => { dragging = true; Push(); };
            s.DragEnded += _ => dragging = false;
            s.ValueChanged += v => { if (!_syncing) SetOverlay(id, (float)v, !dragging); };
            row.AddChild(s);
            _content.AddChild(row);
        }
    }

    // ───────────────────────── thumbnails ─────────────────────────

    /// <summary>
    /// Pictures for the preset and asset cards: the hero's own head with that face, rendered one by one on a small stage
    /// of its own (a few frames each, never more than one per frame), cached for as long as the designer is open.
    /// </summary>
    private sealed class Thumbs
    {
        private readonly FaceDesigner _d;
        public readonly SubViewport Viewport;
        private readonly Node3D _pivot;
        private readonly Camera3D _cam;
        private CharModel _m;
        private readonly Dictionary<ulong, ShaderMaterial> _mats = new();
        private readonly Dictionary<string, Texture2D> _done = new();
        private readonly List<(string key, FaceData f, List<Action<Texture2D>> cb)> _queue = new();
        private int _phase, _wait;
        public int Rendered { get; private set; }

        public Thumbs(FaceDesigner d)
        {
            _d = d;
            Viewport = new SubViewport { OwnWorld3D = true, Size = new Vector2I(200, 200), PositionalShadowAtlasSize = 2048, RenderTargetUpdateMode = SubViewport.UpdateMode.Disabled, TransparentBg = false, Msaa3D = Godot.Viewport.Msaa.Msaa4X };
            var root = new Node3D();
            Viewport.AddChild(root);
            var env = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new Color(0.165f, 0.185f, 0.21f),      // the grey-blue of ART-CHAR's card pictures
                AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = new Color(0.6f, 0.6f, 0.62f), AmbientLightEnergy = 0.35f,
                TonemapMode = Godot.Environment.ToneMapper.Aces, TonemapWhite = 6f,
            };
            root.AddChild(new WorldEnvironment { Environment = env });
            var head = new Vector3(0, 1.64f, 0);
            void Spot(Color c, float e, Vector3 pos)
            {
                var l = new SpotLight3D { LightColor = c, LightEnergy = e, SpotRange = 6f, SpotAngle = 30f, ShadowEnabled = pos.Z < 0f, ShadowBias = 0.02f, ShadowNormalBias = 0.8f };      // the back light casts shadows (no light through the head)
                l.Transform = new Transform3D(Basis.LookingAt((head - pos).Normalized(), Vector3.Up), pos);
                root.AddChild(l);
            }
            Spot(new Color(1f, 0.97f, 0.93f), 2.4f, new Vector3(-1.1f, 2.3f, 1.6f));
            Spot(new Color(0.9f, 0.93f, 1f), 0.8f, new Vector3(1.4f, 1.7f, 1.5f));
            Spot(new Color(0.95f, 0.95f, 0.97f), 3f, new Vector3(1.1f, 2.1f, -1.3f));
            _pivot = new Node3D { Rotation = new Vector3(0, -0.42f, 0) };      // three-quarter, face to the right of the picture, like ART-CHAR's cards
            root.AddChild(_pivot);
            _cam = new Camera3D { Fov = 24f, Current = true };
            root.AddChild(_cam);
        }

        public void Request(string key, FaceData f, Action<Texture2D> cb)
        {
            if (_done.TryGetValue(key, out var t)) { cb(t); return; }
            var q = _queue.FindIndex(x => x.key == key);
            if (q >= 0) { _queue[q].cb.Add(cb); return; }
            _queue.Add((key, f, new List<Action<Texture2D>> { cb }));
        }

        public void Tick()
        {
            if (_queue.Count == 0) return;
            if (_m == null)
            {
                _m = CharModel.CreateHero(_d.Class, _d.Sex, null);
                _pivot.AddChild(_m);
                _m.SetGear(new GearSet { Class = _d.Class });      // bare shoulders, no weapon: the framing of ART-CHAR's card pictures
                _m.Play("Idle_Loop");
                _m.Pause(true);
                var at = new Vector3(0, 1.66f, 0);
                if (_m.Skeleton != null) { int hb = _m.Skeleton.FindBone("Head"); if (hb >= 0) at = _m.Skeleton.GetBoneGlobalRest(hb).Origin + new Vector3(0, 0.05f, 0.02f); }
                at += new Vector3(0, -0.06f, 0f);      // head and shoulders, as in ART-CHAR's cards
                var pos = at + new Vector3(0, 0.02f, 1.05f);
                _cam.Transform = new Transform3D(Basis.LookingAt((at - pos).Normalized(), Vector3.Up), pos);
                return;
            }
            var job = _queue[0];
            if (_phase == 0)
            {
                _m.SetFace(job.f);
                if (_m.FacePending) return;
                FaceDesigner.Own(_m, _mats);
                Viewport.RenderTargetUpdateMode = SubViewport.UpdateMode.Once;
                _phase = 1; _wait = 2;
                return;
            }
            if (--_wait > 0) return;
            Texture2D tex = null;
            try
            {
                var img = Viewport.GetTexture().GetImage();
                if (img != null && !img.IsEmpty()) tex = ImageTexture.CreateFromImage(img);
            }
            catch (Exception e) { Log.Debug("chargen", "thumbnail capture failed: " + e.Message); }
            _queue.RemoveAt(0);
            _phase = 0;
            if (tex != null) { _done[job.key] = tex; Rendered++; }
            foreach (var cb in job.cb) Log.Guard("chargen", () => cb(tex));
        }
    }

    /// <summary>Test diagnostics: how many card pictures were rendered and how many wait.</summary>
    public int ThumbsRendered => _thumbs?.Rendered ?? 0;
}

/// <summary>The in-game face designer (the mirror in 殘燈鎮, the inventory's 外觀 button): free, saved with the hero.</summary>
public partial class FaceDesignerPanel : UiPanel
{
    public override string Id => "face";
    public override bool Fullscreen => true;
    private FaceDesigner _d;

    public FaceDesignerPanel()
    {
        Name = "FacePanel";
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;
    }

    public override void OnOpen(object arg)
    {
        var h = Game.I?.Hero;
        if (h == null) { Game.I?.Ui?.Close(Id); return; }
        if (_d != null && IsInstanceValid(_d)) _d.QueueFree();
        var gear = GearSet.FromHero(h);
        // the helm preview shows the worn helm even while 頭盔：隱藏 is on
        var withHelm = GearSet.FromItems(h.Class, h.D.Equip.Where(i => i != null));
        if (withHelm.Armor[0] == null) withHelm = GearSet.Showcase(h.Class);
        _d = FaceDesigner.Open(this, h.Class, HeroLook.SexOf(h.D), h.D.Face, FaceManifest.DefaultFace(h.Class, HeroLook.SexOf(h.D)), MergeHelm(gear, withHelm),
            f =>
            {
                h.D.Face = f;
                h.Notify();
                Game.I?.SaveNow("face");
                Game.I?.Hud?.Toast("容貌已更新。", Palette.Ember);
                Game.I?.Ui?.Close(Id);
            },
            () => Game.I?.Ui?.Close(Id));
    }

    private static GearSet MergeHelm(GearSet worn, GearSet withHelm)
    {
        var g = new GearSet { Class = worn.Class, Main = worn.Main, Off = worn.Off };
        for (int i = 1; i < 5; i++) g.Armor[i] = worn.Armor[i];
        g.Armor[0] = withHelm.Armor[0];
        return g;
    }

    public override void OnClose()
    {
        if (_d != null && IsInstanceValid(_d)) _d.QueueFree();
        _d = null;
    }

    /// <summary>The designer on screen (tests).</summary>
    public FaceDesigner Designer => _d != null && IsInstanceValid(_d) ? _d : null;
}
