# USA Glide Strike Silo

Verified by importing `glide-strike-silo.glb` into a clean Blender 5.3.1 process.

- The GLB is **4,331,460 bytes** (4.33 MB) with **17,982 triangles** in all three states.
- The finished building uses 12,728 triangles. Scaffold uses 2,234 and Rubble uses 3,020.
- The footprint is 4 × 4 tiles. The highest point is 2.986 tiles above the slab. The Blender bounds run from (-2, -2, 0) to (2, 2, 2.986).
- Scaffold is 1.510 tiles high. Rubble is 0.554 tiles high.
- One unit equals one game tile. The front faces Blender −Y and glTF +Z. The GLB uses Y up.

## Hierarchy and materials

All eight meshes are direct children of the ground-centred empty. Material assignments are listed per mesh.

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| GlideStrikeSilo | — | 0 | — |
| Base | GlideStrikeSilo | 9,232 | Dark, Glass, Metal, Olive, Paint, TeamColor |
| HatchL | GlideStrikeSilo | 829 | Dark, Metal, Paint |
| HatchR | GlideStrikeSilo | 829 | Dark, Metal, Paint |
| Missile | GlideStrikeSilo | 218 | Dark, Metal, Paint |
| Radar | GlideStrikeSilo | 388 | Dark, Paint |
| Masts | GlideStrikeSilo | 1,232 | Dark, Metal, Paint |
| Scaffold | GlideStrikeSilo | 2,234 | Dark, Glass, Metal, Olive, Paint, TeamColor |
| Rubble | GlideStrikeSilo | 3,020 | Dark, Metal, Paint, TeamColor |

## Pivots and state selection

| Node | Blender XYZ | glTF XYZ |
|---|---|---|
| GlideStrikeSilo | (0, 0, 0) | (0, 0, 0) |
| HatchL | (-0.3765, -0.345, 1.2235) | (-0.3765, 1.2235, 0.345) |
| HatchR | (0.3765, -0.345, 1.2235) | (0.3765, 1.2235, 0.345) |
| Missile | (0, -0.345, 0) | (0, 0, 0.345) |
| Radar | (-0.655, 1.31, 1.51) | (-0.655, 1.51, -1.31) |

Each lid pivots at its own centre. Move HatchL by −0.8 along X and HatchR by +0.8 along X for the open pose. Both paths were checked against the imported fixed meshes at 41 positions. The Missile origin lies at its foot and its upward axis is glTF +Y. Radar is centred on the dome axis.

The GLB contains all three appearances. For the finished state, hide Scaffold and Rubble. For construction or destruction, show only the corresponding mesh. The application selects visibility. No animations, lights, ground scenery or cameras are exported.

## Finish and previews

The shared UV atlas includes a 2048 × 2048 JPEG base colour, a 1024 × 1024 roughness map in the green channel and a 1024 × 1024 tangent-space PNG normal map. The bake includes panel joints, edge wear, dirt, streaks and contact shading for each state.

TeamColor uses neutral #9A9A9A under the wear pass. The slide beds, entry canopy and one roof panel account for 10.5% of visible plan area by a 300 × 300 top-down ray test.

Both previews use the imported meshes and the same orthographic view at 50° elevation. The second view widens the framing for the two separate states. The sand and sunlight are render-only.

All requested meshes and textures are included. As with any static contact bake, shading on moving parts stays in the closed pose.

## Rebuild

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_glide-strike-silo.py
```
