# USA Strike Jet

The imported aircraft has **8,176 triangles** and five materials. The file `strike-jet.glb` is **1,465,488 bytes** (1.465 MB).

## Scale and pose

One Blender unit equals one game tile. The landed aircraft measures **2.100 long × 1.400 wide × 0.500 high**. Use `lengthTiles = 2.1`. The bounding box in Blender XYZ runs from (-0.70000, -1.12000, 0.00000) to (0.70000, 0.98000, 0.50000). The nose points along Blender −Y, which becomes glTF +Z with +Y up. All three tyres touch Z = 0. The root is at ground level under the central fuselage.

## Nodes and origins

World and local positions are in Blender XYZ. Every parent has its origin at zero, with identity rotation and unit scale. Convert positions to glTF with (x, z, −y).

| Object | Parent | Triangles | World origin | Local offset | Materials |
|---|---|---:|---|---|---|
| UsaStrikeJet | — | 0 | (0.00000, 0.00000, 0.00000) | (0.00000, 0.00000, 0.00000) | — |
| Body | UsaStrikeJet | 5812 | (0.00000, 0.00000, 0.00000) | (0.00000, 0.00000, 0.00000) | Paint, Metal, Glass, Dark, TeamColor |
| Gear | Body | 2244 | (0.00000, 0.14400, 0.16100) | (0.00000, 0.14400, 0.16100) | Dark, Paint, Metal |
| Exhaust | Body | 0 | (0.09800, 0.98000, 0.22100) | (0.09800, 0.98000, 0.22100) | — |
| Exhaust2 | Body | 0 | (-0.09800, 0.98000, 0.22100) | (-0.09800, 0.98000, 0.22100) | — |
| TailplaneLeft | Body | 60 | (0.21600, 0.72800, 0.22200) | (0.21600, 0.72800, 0.22200) | Paint |
| TailplaneRight | Body | 60 | (-0.21600, 0.72800, 0.22200) | (-0.21600, 0.72800, 0.22200) | Paint |

- `Gear` groups all three struts, wheels and open doors. Its origin lies on the main hinge line. Hide this node in flight.
- The two all-moving tailplanes are separate children of `Body`, each with its origin at its inboard pivot along local X. Both rest at zero rotation.
- `Exhaust` is on the pilot’s left and `Exhaust2` on the right. The unrotated empties are centred on the rear rims at glTF (+0.098, 0.221, −0.980) and (−0.098, 0.221, −0.980). Aft is glTF −Z.

## Finish and export

**TeamColor** covers **9.51%** of the top view (61,565 of 647,640 visible aircraft samples). The check uses a vertical orthographic depth buffer at 720 samples per tile on the imported mesh. It excludes terrain and shadows and counts only the nearest surface. The tint regions are the outer wing panels, both canted fins and the band immediately aft of the canopy.

All five materials use the same UV map and a single 2048 × 2048 sRGB JPEG at quality 88. The image is embedded in bufferView 4 (914,516 bytes) with no URI. The bake includes sun fade, abrasion, panel gaps, fasteners, oil traces, soot and dust. Paint and TeamColor have roughness 0.78. Roughness and metallic values are constant per material. The base-colour bake succeeded.

## Scope

The smoked panes use an opaque, reflective finish like the supplied reference. The cockpit has no interior. The two underwing stores and closed air brakes are fixed to the body. Gear visibility and tailplane rotation are left to the game. The GLB contains no animation, lights, ground or cameras. Both previews use the re-imported GLB on a temporary desert surface in Blender.

## Rebuild and verify

Run in this directory with Blender 5.3.1. The second command checks the binary container, re-imports in a fresh process, measures the result and refreshes this report.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- check
```
