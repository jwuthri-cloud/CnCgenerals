# Iraq Reserve Depot

`reserve-depot.glb` contains **19,645 triangles** in **3,057,232 bytes** (3.06 MB). The complete building uses 12,188 triangles.

| Mesh | Triangles |
| --- | ---: |
| `Base` | 9,992 |
| `Net` | 1,680 |
| `Nets` | 516 |
| `Scaffold` | 3,442 |
| `Rubble` | 4,015 |

## Placement and visibility

One Blender unit equals one tile. The empty `IraqReserveDepot` is the only root, centred at ground level. All five meshes and the empty `DropOff` are its direct children. The front faces Blender −Y and glTF +Z.

| Visible meshes | Width × depth × height in tiles |
| --- | --- |
| Base, Net and Nets | 4.000 × 4.000 × 2.785 |
| Scaffold alone | 4.000 × 4.000 × 1.148 |
| Rubble alone | 4.000 × 4.000 × 0.356 |
| All meshes combined | 4.000 × 4.000 × 2.785 |

Both the complete and combined Blender bounds run from (−2, −2, 0) to (2, 2, 2.785). The GLB intentionally contains overlapping states. The game should select one state before drawing. The comparison image shows construction on the left and destruction on the right.

`Nets` carries all three hanging curtains with one pivot at glTF (−0.090, 1.148, 1.088), centred across the slightly left-offset shed row. Scale local Y in glTF to raise them. The static `Net` mesh carries the roofs and sides. The unloading socket is at glTF (1.490, 0, 1.510). The last ramp levels off at the rear edge of the pad. Its recessed steel runout crosses the left margin of the pad. The socket remains at ground height under the thin pad surface.

## Surfaces

The six materials are `Canvas`, `Ground`, `Metal`, `Net`, `Paint`, `TeamColor`. The grey `TeamColor` cloth occupies 1.46 square tiles in plan (9.1% of the footprint) across three saddle panels and two small recognition cloths.

A procedural surface bake supplies one 2048 × 2048 sRGB JPEG at quality 88. Repeated parts share UV charts. Vertex colours add contact grime and dust. The 512 × 512 RGBA PNG carries both scrim colour and the cutout mask for the double-sided net. Both images have embedded buffer views and no URI. There is one UV set, with no external files, cameras, lights or animation in the export.

## Reproduction and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_reserve_depot.py` from this directory. Append ` -- --check` for the import audit alone. The normal build also launches this audit in a fresh Blender process.

Checked the GLB structure and re-imported in Blender 5.3.1. Mesh counts match the binary index buffers. Bounds, pivots, hierarchy, materials, UVs, image sizes and embedding passed. The bake succeeded. The asset has not been tested in the game engine.
