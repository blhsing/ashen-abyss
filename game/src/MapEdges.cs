using System;

namespace AshenAbyss;

/// <summary>
/// The one rule both maps (HudMinimap, MapUi) use to tell the two kinds of edge apart:
/// a REAL boundary is where an explored walkable cell meets an explored cell that cannot be walked (wall, cliff, water,
/// lava) or the edge of the map; it gets a crisp stone line. An UNEXPLORED boundary is where explored open ground meets
/// a cell the hero has not seen yet; there the ground fades softly into a cool fog — no line — so it reads as "more to
/// discover". Computed only when the fog of war changes, never per frame.
/// </summary>
public static class MapEdges
{
    /// <summary>How many unseen cells the fog fade reaches past the explored ground.</summary>
    public const int FogReach = 3;
    /// <summary>Brightness of the fog fade by distance in cells (0 = explored open ground).</summary>
    public static readonly float[] FogFall = { 1f, 0.6f, 0.32f, 0.12f };

    private static int[] _queue = Array.Empty<int>();

    /// <summary>
    /// Fills <paramref name="dist"/> (length W×H) with the distance in cells from explored open ground through unseen
    /// cells: 0 on explored open cells, 1..FogReach on unseen cells within reach, 255 elsewhere (explored walls too).
    /// <paramref name="seen"/> null means everything is explored. Not thread-safe (main thread only).
    /// </summary>
    public static void FogDistance(NavGrid g, bool[] seen, byte[] dist)
    {
        int w = g.W, h = g.H, n = w * h;
        var t = g.T;
        bool all = seen == null || seen.Length < n;
        if (_queue.Length < n) _queue = new int[n];
        var q = _queue;
        int head = 0, tail = 0;
        for (int i = 0; i < n; i++)
        {
            if (t[i] != NavGrid.Wall && (all || seen[i])) { dist[i] = 0; q[tail++] = i; }
            else dist[i] = 255;
        }
        if (all) return;
        while (head < tail)
        {
            int i = q[head++];
            int d = dist[i] + 1;
            if (d > FogReach) continue;
            int x = i % w, y = i / w;
            for (int k = 0; k < 4; k++)
            {
                int nx = x + (k == 0 ? -1 : k == 1 ? 1 : 0), ny = y + (k == 2 ? -1 : k == 3 ? 1 : 0);
                if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
                int j = ny * w + nx;
                if (seen[j] || dist[j] <= d) continue;
                dist[j] = (byte)d;
                q[tail++] = j;
            }
        }
    }

    /// <summary>Fog fade brightness (0..1) for a distance from <see cref="FogDistance"/>.</summary>
    public static float Fade(byte d) => d <= FogReach ? FogFall[d] : 0f;

    /// <summary>
    /// True when the side of explored floor cell (x, y) toward (x+dx, y+dy) is a real boundary: the neighbour is off
    /// the map, or explored and not walkable floor.
    /// </summary>
    public static bool Solid(NavGrid g, bool[] seen, int x, int y, int dx, int dy)
    {
        int nx = x + dx, ny = y + dy;
        if (!g.In(nx, ny)) return true;
        int j = ny * g.W + nx;
        return g.T[j] != NavGrid.Floor && (seen == null || seen.Length <= j || seen[j]);
    }
}
