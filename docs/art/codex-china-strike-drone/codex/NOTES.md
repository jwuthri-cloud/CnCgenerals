# China Strike Drone

`strike-drone.glb` is a static game asset. The figures below come from the exported file and Blender's glTF importer.

## Geometry

- **5,660 triangles** in total. The indexed GLB count matches the imported mesh.
- **1.250 tiles long × 1.050 wide × 0.290 high**. One Blender unit equals one game tile.
- Blender XYZ bounds run from (-0.52500, -0.62500, 0.00000) to (0.52500, 0.62500, 0.29032).
- **339,312 bytes** (0.339 MB).

| Node | Type | Parent | Triangles | Blender origin XYZ in tiles |
|---|---|---|---:|---|
| `ChinaStrikeDrone` | empty | — | 0 | (0.00000, 0.00000, 0.00000) |
| `Body` | mesh | ChinaStrikeDrone | 5,660 | (0.00000, 0.00000, 0.00000) |
| `Exhaust` | empty | Body | 0 | (0.00000, 0.62500, 0.12500) |

All node rotations are zero. The nose points along Blender −Y and glTF +Z. The ground pivot is below the fuselage midpoint. The three skid pads touch Z = 0. The nozzle exit empty is at glTF (0, 0.125, −0.625), facing aft along the model's −Z direction with no local rotation.

The three missile models, skids, fins and all remaining visible parts are fixed in `Body`. There are no moving pivots, animation tracks, cameras or lights in the GLB.

## Surface

- Materials are `Paint`, `TeamColor`, `Dark`, `Metal`, `Glass`.
- **TeamColor covers 10.19%** of the visible overhead silhouette. A depth buffer counts only the frontmost material at each occupied pixel, excluding shadows and ground. The grey panels run across the two wingtips and the outboard portions of both V-tail fins.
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

The belly missile and chin window are mostly hidden from overhead by design. The optional roughness map is omitted. No required deliverable was skipped.
