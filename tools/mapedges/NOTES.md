# MAP-EDGES notes (minimap + full map: wall boundary vs unexplored fade)
Files: HudMinimap.cs, HudGlobe.cs (map shader), MapUi.cs, new MapEdges.cs.
Shots: Y:\tools\mapedges\shots.ps1 -Prefix before|after -> Y:\shots\mapquest\edges\<prefix>_s<0|1|2>_*.png (slot 90).
2026-11-25: implemented. MapEdges.cs (new): FogDistance BFS (fade 3 cells into unseen) + Solid() rule.
Minimap: map_tex padded 1 texel (map edge = rock), new edge_tex (RG8: fog fade, explored rock); shader draws the stone
line by distance to the floor iso-line in design px (line_w = 1.7 x TextScale) only where both sides are explored.
Full map: BakeArea paints dithered cool-mist fade + grained rock; BakeEdges() makes merged vector segments drawn with
DrawMultiline at 2 x TextScale px. Legend rows 牆壁／邊界 and 未探索 replace 灰霧. Before run s0 had 1 flaky FAIL (dungeon objective pin) — pre-existing.
Crop helper: crop.ps1. Nothing left running.
2026-11-25 follow-up: legend pinned below the side scroll (MapUi BuildAreaPage sideCol), two columns + full-width colour key; suite 22/22 x3 sizes, ERR=0. Shots legend_s*_*.png.
