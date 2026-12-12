# USA Vehicle Plant

The GLB measures **3.000 × 3.000 tiles** on the ground and **2.392 tiles** to the aerial tip. One Blender unit is one tile. The root is at ground centre. In Blender the bounds run from `(-1.5, -1.5, 0)` to `(1.5, 1.5, 2.392)`. The exit faces Blender −Y, which becomes +Z in the Y-up GLB.

Blender 5.3.1 re-imported the **4,248,300-byte** GLB in a fresh process and counted **14,552 triangles** across all states. The operating plant uses 8,068.

## Scene hierarchy

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| VehiclePlant | None | 0 | Root empty |
| Base | VehiclePlant | 6,550 | Paint, Olive, Dark, Metal, Glass, TeamColor |
| Door | VehiclePlant | 142 | Dark, Metal, Glass |
| Crane | VehiclePlant | 594 | Paint, Olive, Dark, Metal, TeamColor |
| Masts | VehiclePlant | 782 | Paint, Dark, Metal |
| Scaffold | VehiclePlant | 2,730 | Paint, Olive, Metal |
| Rubble | VehiclePlant | 3,754 | Paint, Dark, Metal |

The completed building uses `Base`, `Door`, `Crane` and `Masts` together. During construction show only `Scaffold` (1.310 high). After destruction show only `Rubble` (0.408 high). Each state includes its own flat pad. All six siblings are present in the file, so a viewer that shows every mesh will superimpose the three states.

## Pivots and travel

| Object | Blender XYZ | glTF XYZ | Placement |
| --- | --- | --- | --- |
| Door | (0, −0.528, 1.016) | (0, 1.016, 0.528) | Centre of the top roller, across X |
| Crane | (0, −1.226, 1.017) | (0, 1.017, 1.226) | Centre between the rails at the running surface |

The shutter is one panel with a top pivot. The game can retract it along glTF Y. Translate the whole bridge, trolley, block and hook along glTF Z. The runway stays with the building. Other origins coincide with the root. The model contains no animation, cameras or lights.

## Finish and dimensions

The hangar reaches 1.873 tiles at the capped ridge vents. The flanking workshops use stacked prefab sections with roof decks at 1.168 and integral guardrails reaching 1.409. The module height includes these rails. The lattice mast, reflector and stays form one stationary object.

All six materials share one UV layout and three embedded images. The 2048² sRGB JPEG contains colour, panel lines, dust, chips and local occlusion. The 1024² linear JPEG stores roughness in green. A 1024² tangent-space PNG carries relief for seams, tread, bolts, cage mesh and wear. The script bakes surface detail procedurally and traces contact shadows independently for each state.

`TeamColor` uses a neutral wear mask with an sRGB base factor of `#9A9A9A`. Tint this material on the two roof covers, crane cap and small entry shade. It covers 10.70% of the intact top view, measured with a 384 × 384 grid of vertical rays on the re-import.

## Rebuild and verify

Run in this directory with the bundled Python in Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_vehicle-plant.py
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 --python build_vehicle-plant.py -- check
```

The first command rebuilds the GLB and renders both previews from a re-import at 50° elevation. The second independently checks the exported geometry, hierarchy, pivots, materials, images and tint coverage. All requested assets were produced. In-game motion and tinting remain untested in the game engine.
