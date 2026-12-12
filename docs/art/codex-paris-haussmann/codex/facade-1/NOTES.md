# Paris one-bay facade

This intact 1 × 2 tile filler has two street bays, two full-width balconies, two dormers and one chimney. The left ground opening is boarded. Two upper panes are broken and a small chip is cut into the lower balcony.

## Export audit

Blender 5.3.1 imported `facade-1.glb` into an empty scene. The triangle counts below come from the imported meshes and agree with the GLB index counts.

| Object | Parent | Triangles |
| --- | --- | ---: |
| Paris_Facade1 | None | 0 |
| Ironwork | Paris_Facade1 | 48 |
| Roof | Paris_Facade1 | 576 |
| Walls | Paris_Facade1 | 922 |
| **Total** | | **1,546** |

- The binary is **311,348 bytes**. Its SHA-256 digest is `ee9310178bff40010c3148536d49f1027b238f7940e1e0f95d6596aa9d2b196c`.
- Blender world bounds are `(-0.5, -1.0, 0.0)` to `(0.5, 1.0, 2.8)` in tiles. The front faces −Y. The root empty has identity rotation and scale and is at (0, 0, 0).
- The glTF uses +Y up and faces +Z. Bounds are (−0.5, 0, −1) to (0.5, 2.8, 1).
- Dark, Iron, Stone, Trim, Zinc are opaque and nonmetallic. All use the same UV set and one 1024 × 1024 base-colour JPEG at quality 88. The image uses bufferView 4 with no URI. There are no other maps, cameras, lights or animations.
- Both x = ±0.5 edges passed profile checks. In (depth, height) the roof runs through (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The eaves reach depth 0 at height 1.90. The string course, slabs at 0.80 and 1.44, and both railings run to the party lines.
- The ten 0.20-wide recessed window planes and two 0.10-wide dormer windows passed the bay and elevation checks.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_facade_1.py` from this folder. Append ` -- --verify` to audit the existing GLB independently. The 50° orthographic preview uses the re-imported asset on a temporary asphalt plane.

## Limitations

No known omissions. The iron scrolls, glazing bars, broken glass, rear coping and standing seams use painted detail. The balcony panel is solid and the window recesses are closed behind the glass. The model has no furnished interior.
