# USA Research Lab

Built and checked in Blender 5.3.1. The binary glTF is **4,442,424 bytes** and contains **15,032 triangles** across all three states. The operational lab uses 9,342 triangles.

## Placing the lab

One unit equals one tile. The 3 × 3 placement square is centred on the ground at the root origin. The airlock faces glTF +Z (Blender −Y). The measured footprint is **2.998239 × 2.999905** tiles. The module roofs reach 1.443, the radome reaches 1.972 and the highest whip reaches 2.596.

| Blender axis | Minimum | Maximum |
| --- | ---: | ---: |
| X | −1.499223 | 1.499016 |
| Y | −1.500000 | 1.499905 |
| Z | 0 | 2.596000 |

The GLB contains the three looks together. For normal operation show only `Base`, `Masts` and `Dish`. During construction show only `Scaffold` (height 1.514). After destruction show only `Rubble` (height 0.4714). A viewer that draws every mesh will show all three states superimposed.

| Object | Parent | Triangles | Assigned materials |
| --- | --- | ---: | --- |
| ResearchLab | Scene root | 0 | Empty |
| Base | ResearchLab | 7,092 | Paint, Dark, Glass, TeamColor, Metal, Olive |
| Masts | ResearchLab | 1,532 | Paint, Metal, Dark |
| Dish | ResearchLab | 718 | Metal, Dark, Paint |
| Scaffold | ResearchLab | 2,822 | Paint, Dark, Metal, Glass, TeamColor, Olive |
| Rubble | ResearchLab | 2,868 | Paint, TeamColor, Dark, Metal |

Only `Dish` moves. Rotate the dish and its mount about local +Y at **(−1.003, 1.908, −0.690)** in glTF. In Blender this is local +Z at **(−1.003, 0.690, 1.908)**. The other origins are at (0, 0, 0). The export has no animation, lights, cameras or preview ground.

## Finish

The six materials share one UV layout and three embedded images. Base colour is a 2048 × 2048 JPEG, roughness is a 1024 × 1024 JPEG in the green channel, and the tangent normal map is a 1024 × 1024 PNG. The script bakes seams, relief, staining, chipped paint and local occlusion procedurally. Each state has independent occlusion. The moving dish casts no baked shadow onto the truss.

Replace the neutral `#9A9A9A` base colour factor of `TeamColor` to tint the two wing hatches and the airlock hatch. The shared texture retains the weathering. A 400 × 400 overhead visibility test measured **9.515%** coverage of the operational model.

## Rebuild and verification

Run from this directory.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_research-lab.py
```

The script re-imports the GLB into an empty scene before rendering. To repeat the import checks independently in a fresh Blender process, run the same command with `-- --verify` appended. It prints counts, parentage, bounds, materials and image dimensions, and checks dish clearance every two degrees.

All requested maps and states are included. There was no flat-colour fallback. The in-engine tint, state switching and dish rotation remain runtime controls. Visual review used Blender and the supplied reference images.
