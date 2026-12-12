# Paris_Facade2Damaged

Original 2 × 2 Paris street module. Built with Blender 5.3.1 and measured after importing the GLB in a clean Blender process.

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_damaged.py` in this folder to rebuild the GLB, verify it and render the preview.

## Export checks

**2,924 triangles** in `facade-2-damaged.glb`, **388,068 bytes**.

| Object | Parent | Triangles |
|---|---|---:|
| Paris_Facade2Damaged | None | 0 |
| Debris | Paris_Facade2Damaged | 330 |
| Ironwork | Paris_Facade2Damaged | 104 |
| Roof | Paris_Facade2Damaged | 751 |
| Walls | Paris_Facade2Damaged | 1,739 |

The root is an identity transform at the street-level footprint centre. Blender bounds are (−1, −1, 0) to (1, 1, 2.80). The street faces −Y in Blender and +Z in the Y-up GLB.

Materials are Dark, Iron, Stone, Trim, Zinc. They share one opaque 1024 × 1024 base-colour JPEG at quality 88. Verified one embedded image with a `bufferView` and no `uri`.

Both party-wall edges were checked on the re-imported geometry. The mansard runs through (depth, height) points (0.08, 1.90), (0.20, 2.36), (0.38, 2.50) and (2.00, 2.50). The main cornice reaches depth 0 at height 1.90 across the full width. Both slab tops reach each party wall at 0.80 and 1.44.

## Design and limits

The +0.25 dormer is gone. The −0.25 dormer stands exposed on a burnt wall plate. The right stack is a stump. The breached lower railing is split and folded downward. The attic and both impact cavities have closed dark backings.

The iron scrolls, window muntins, standing seams and masonry courses are painted into the atlas. Repeated details reuse texture patches. All geometry is static. The ground, camera and lights appear only in the preview.
