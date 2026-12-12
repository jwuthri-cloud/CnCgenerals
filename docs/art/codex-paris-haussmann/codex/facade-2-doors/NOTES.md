# Paris carriage entrance · facade-2-doors

The original modular facade was built in Blender 5.3.1. All measurements below are from a fresh import of `facade-2-doors.glb`.

| Object | Parent | Triangles |
| --- | --- | ---: |
| `Paris_Facade2Doors` (empty) | None | 0 |
| `Walls` | `Paris_Facade2Doors` | 2,095 |
| `Roof` | `Paris_Facade2Doors` | 640 |
| `Ironwork` | `Paris_Facade2Doors` | 44 |
| `Door` | `Paris_Facade2Doors` | 96 |
| **Total** | | **2,875** |

- The GLB is **414,568 bytes** (404.9 KiB).
- Blender XYZ bounds are **(-1.0, -1.0, 0.0) to (1.0, 1.0, 2.8)** in game tiles. The root transform is identity at the centre of the footprint at street level. The street faces −Y in Blender and +Z in the Y-up GLB.
- The materials are `Stone`, `Zinc`, `Iron`, `Dark`, `Trim`. All five use one UV set and one 1024 × 1024 base-colour JPEG (210,530 bytes, quality 88). The sole image has a `bufferView` and no `uri`. Roughness is 0.88–0.92 and metallic is zero.
- There are no cameras, lights or animations in the GLB. The overcast render uses the re-imported mesh, a 50° downward orthographic view from the street and a separate asphalt plane.

## Fit checks

Both lot lines at x = ±1 have the same checked roof section in (depth, height) coordinates. It runs from (0.08, 1.90) through (0.20, 2.36) and (0.38, 2.50) to (2.00, 2.50). The projecting cornice spans the full width at depths 0.00–0.08 and heights 1.80–1.90. The top outer edge is exactly at depth 0.00 and height 1.90. The slab tops are at 0.80 and 1.44, with rail tops at 0.89 and 1.53.

The import checks include both end profiles, horizontal edges, sixteen recessed upper openings, four dormers, two chimney positions and six pot tips. All 55,296 exterior coverage probes passed. The tests sample the outer shell, including the dark passage. Intersecting architectural details are separate surfaces within the four meshes.

## Representation and limits

The right leaf opens inward by 29°. The passage is capped in shadow. Window damage, the balcony scrollwork, grille bars and zinc seams are painted into the opaque atlas. The back coping is flush with the wall and roof. No requested deliverable was omitted.

## Rebuild and verify

Run from this directory.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_doors.py
```

The script starts a second factory-startup Blender process to verify the binary, import it, write these notes and render `preview.png`. To repeat just the measurements on the existing GLB, append `-- check` to the command.
