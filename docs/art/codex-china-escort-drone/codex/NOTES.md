# China Escort Drone

`escort-drone.glb` is a static game asset. The figures below come from the exported file and Blender's glTF importer.

## Geometry

- **4,956 triangles** in total. The indexed GLB count matches the imported mesh.
- **1.050 tiles long × 0.800 wide × 0.220 high**. One Blender unit equals one game tile.
- Blender XYZ bounds run from (-0.40004, -0.52500, 0.00000) to (0.40004, 0.52500, 0.22006).
- **319,812 bytes** (0.320 MB).

| Node | Type | Parent | Triangles | Blender origin XYZ in tiles |
|---|---|---|---:|---|
| `ChinaEscortDrone` | empty | — | 0 | (0.00000, 0.00000, 0.00000) |
| `Body` | mesh | ChinaEscortDrone | 4,956 | (0.00000, 0.00000, 0.00000) |
| `Exhaust` | empty | Body | 0 | (0.00000, 0.52500, 0.09700) |

All node rotations are zero. The nose points along Blender −Y and glTF +Z. The ground pivot is below the fuselage midpoint. The three skid pads touch Z = 0. The nozzle exit empty is at glTF (0, 0.097, −0.525), facing aft along the model's −Z direction with no local rotation.

The six missile models, skids, fins and all remaining visible parts are fixed in `Body`. There are no moving pivots, animation tracks, cameras or lights in the GLB.

## Surface

- Materials are `Paint`, `TeamColor`, `Dark`, `Metal`, `Glass`.
- The olive and brown paint masks cover approximately 40.5% of the overhead silhouette before weathering. This measurement excludes the plain finish on the six missiles and their rails.
- **TeamColor covers 8.93%** of the visible overhead silhouette. A depth buffer counts only the frontmost material at each occupied pixel, excluding shadows and ground. Two triangular wingtip panels and the two canted fins carry the tint.
- One UV set and one embedded 1024 × 1024 base-colour JPEG, exported at quality 88. The image uses bufferView 4 and has no URI. All five materials sample the same atlas.
- Panel edges, angular camouflage, grime and soot are baked into the colour texture. Roughness and metalness use per-material constants. No flat-colour fallback was needed.

## Reproduction

Run these commands in this folder. The first builds, exports, reimports and renders both previews. The second checks the file independently in a fresh Blender process.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- --verify
```

The 50° front three-quarter and overhead orthographic previews use the imported asset on a temporary sunlit desert surface. No external textures, add-ons or source models are needed.

## Limitations

The chin intake, the sensor ball, the skid pads and part of the four underwing missiles are obscured from above. The optional roughness map is omitted. No required deliverable was skipped.
