# Paris corner

Built and verified with Blender 5.3.1. The figures below come from a fresh factory-startup import of [corner.glb](corner.glb).

| Node | Parent | Triangles |
| --- | --- | ---: |
| `Paris_Corner` (empty) | None | 0 |
| `Walls` | `Paris_Corner` | 2,011 |
| `Roof` | `Paris_Corner` | 697 |
| `Ironwork` | `Paris_Corner` | 192 |
| `Shops` | `Paris_Corner` | 292 |
| `Dome` | `Paris_Corner` | 242 |
| **Total** | | **3,434** |

- The binary is **451,080 bytes** (440.5 KiB). It contains no cameras, lights or animations.
- In Blender the measured bounds in tiles are `(-1.000, -1.000, 0.000)` to `(1.000, 1.000, 2.800)`. In the Y-up GLB they are `(-1, 0, -1)` to `(1, 2.80, 1)`. The street fronts face glTF +Z and +X. The root has the identity transform at street level.
- `Stone`, `Zinc`, `Iron`, `Dark`, `Trim` share one 1024 × 1024 base-colour JPEG at quality 88. The single image is embedded in bufferView 4 (210,060 bytes) with no URI. Roughness is 0.91 and metallic is 0.
- On both party edges (Blender x = −1 and y = +1), the imported roof follows (depth, height) through (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The coping is flush. Checked the full cornice profile to (0, 1.90), string course, balcony slab faces and 0.09-high rails on both edges.
- All 98,113 samples of the underlying roof matched the lower of the two mansard sections within 0.00001 tiles. All 68,698 rays from inside the envelope reached a surface. The 28 upper windows measured 0.03 tiles deep at their centres.

## Modelling choices

The chamfer meets a zinc gable behind its dormer because the specified roof rises above the straight eaves there. The dome sits on the hip. The six straight-front dormer frames sit at depth 0.102 with glass at 0.105. This keeps the entire opening visible where the steep slope reaches depth 0.106 at height 2.00. The corner dormer projects from the zinc gable.

The building uses intersecting architectural parts and two-sided canvas. Glass damage, planks, louvres, chips and the iron pattern are painted into the atlas. Recesses, sills, hoods, corbels and tears in the canvas are modelled.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_corner.py` from this folder. The script paints the atlas, exports the mesh, launches a fresh Blender process to check the GLB, writes these notes and renders [preview.png](preview.png) from the imported asset. The camera looks down 50° from the crossing. Asphalt and lighting exist only in the render scene.
