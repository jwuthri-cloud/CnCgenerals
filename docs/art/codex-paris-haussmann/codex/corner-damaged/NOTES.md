# Paris_CornerDamaged

Measured in a fresh Blender 5.3.1 background session after importing `corner-damaged.glb`.

| Object | Parent | Triangles |
|---|---|---:|
| `Paris_CornerDamaged` | — | 0 |
| `Walls` | `Paris_CornerDamaged` | 1,595 |
| `Roof` | `Paris_CornerDamaged` | 980 |
| `Ironwork` | `Paris_CornerDamaged` | 274 |
| `Debris` | `Paris_CornerDamaged` | 566 |
| **Total** | | **3,415** |

- The GLB is 440,244 bytes. Its Blender bounds run from `(-1.000, -1.000, 0.000)` to `(1.000, 1.000, 2.800)` in tiles.
- The identity root is at street level at the footprint centre. Blender −Y and +X face the streets. The GLB is Y up, with the main street facing +Z.
- The five materials are `Dark`, `Iron`, `Stone`, `Trim`, `Zinc`. Each uses the same 1024 × 1024 JPEG at quality 88. The sole image has bufferView 4 and no URI.
- There are no cameras, lights or animation in the GLB. The 50° preview uses the imported mesh.

## Tiling checks

At x = −1 and y = +1 the cornice reaches depth 0 at height 1.90. The roof passes through (depth, height) pairs (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The script checks the junction vertices and samples the roof surface over the first 0.30 tiles in from both edges. The two balcony slabs reach those edges at 0.80 and 1.44.

## Damage and simplifications

The chamfer and adjacent front bay have lost their dormers with the collapsed roof. Five dormers survive. The blast joins two burnt window openings into a closed recess. The missing cornice and hanging rail are confined to the corner. The iron scrolls, shutter louvres, window divisions, joints and zinc seams are painted. There are no playable interiors.

Rebuild with `/opt/homebrew/bin/blender -b --factory-startup --python build_corner_damaged.py`. The script launches a second factory session for the checks and render.
