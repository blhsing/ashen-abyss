using Godot;

namespace AshenAbyss;

/// <summary>
/// CHARGEN: the mirror of 殘燈鎮 — an old ornate glass on a standing timber frame by the stash. Using it opens the face
/// designer (外觀); changing the face there is free (CONTRACT §4).
/// </summary>
public static class TownMirror
{
    public static Interactable Make(Vector2 pos, float facing)
    {
        var it = WorldObjects.Make("mirror", pos, "銅鏡", Palette.Gold, 2.4f, 2.3f, facing);
        it.Sub = "調整外觀（免費）";
        var wood = WorldObjects.Tex("dark_planks", new Color(0.24f, 0.16f, 0.1f));
        var stone = WorldObjects.Tex("big_blocks", new Color(0.36f, 0.35f, 0.34f));
        // a low stone footing, two timber posts and a beam, the glass hung between them
        Box(it, stone, new Vector3(0, 0.06f, 0), new Vector3(1.5f, 0.12f, 0.7f));
        Box(it, wood, new Vector3(-0.62f, 1.05f, 0), new Vector3(0.12f, 1.9f, 0.14f));
        Box(it, wood, new Vector3(0.62f, 1.05f, 0), new Vector3(0.12f, 1.9f, 0.14f));
        Box(it, wood, new Vector3(0, 2.02f, 0), new Vector3(1.44f, 0.12f, 0.18f));
        Box(it, wood, new Vector3(-0.62f, 0.2f, 0), new Vector3(0.2f, 0.16f, 0.6f));
        Box(it, wood, new Vector3(0.62f, 0.2f, 0), new Vector3(0.2f, 0.16f, 0.6f));
        var glass = WorldObjects.PropFit("mirror_ornate", 1.35f, 1.05f);
        if (glass != null)
        {
            glass.Position = new Vector3(0, 0.5f, 0.0f);
            it.AddChild(glass);
        }
        else
        {
            Box(it, WorldObjects.Flat(new Color(0.55f, 0.42f, 0.2f), 0.5f, 0.8f), new Vector3(0, 1.2f, 0), new Vector3(1.0f, 1.4f, 0.06f));
            Box(it, WorldObjects.Flat(new Color(0.42f, 0.44f, 0.46f), 0.06f, 1f), new Vector3(0, 1.2f, 0.035f), new Vector3(0.86f, 1.26f, 0.01f));
        }
        World.Grid?.AddObstacle(pos, 0.55f);
        it.OnUse = _ => Game.I?.Ui?.Open("face");
        return it;
    }

    private static void Box(Node3D parent, Material m, Vector3 pos, Vector3 size)
    {
        var mi = new MeshInstance3D { Mesh = new BoxMesh { Size = size }, MaterialOverride = m, Position = pos };
        parent.AddChild(mi);
    }
}
