# Notre-Dame de Paris

This static landmark was built in Blender 5.3.1 and measured after import into a separate factory-startup process. Counts agree with the triangle indices in the binary glTF.

## Export

- **21,977 triangles** across five meshes, using 87.9% of the 25,000 triangle budget.
- **2,385,080 bytes** for `notre_dame.glb` including the texture.
- Size in glTF order (x, height, z) is **6.000 × 6.000 × 9.000** tiles. The minimum is (-3.0, 0.0, -4.5) and the maximum is (3.0, 6.0, 4.5).
- The origin is at street level at the centre of the paving. One unit is one tile. The west entrance looks toward +Z and the apse toward −Z.
- The flat west towers reach 4.012 and 4.012 tiles. The spire reaches 6.000 tiles.
- One 2048 × 2048 JPEG (858,206 bytes, quality setting 88) is stored in bufferView 4. The image has no URI. All four matte materials sample this atlas on the first and only UV set.
- There are no cameras, lights, animations or external files required at runtime.

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| Paris_NotreDame | — | 0 | — |
| Base | Paris_NotreDame | 786 | Paving, Stone |
| Cathedral | Paris_NotreDame | 13,111 | Stone, Dark, Lead |
| Cathedral.FlyingButtresses | Paris_NotreDame | 4,872 | Stone |
| Roof | Paris_NotreDame | 1,398 | Lead, Dark |
| Spire | Paris_NotreDame | 1,810 | Dark, Lead |

## Construction and limits

The script draws and bakes the colour atlas procedurally. Repeated bays and carved profiles share UV regions. The window tracery, louvres, recessed decorative panels, joints, scars and surface dirt use the colour map. The archivolts, rose surrounds, flying arches, raised coping, broken roof, open spire and fallen stone use geometry. The design is an original exterior for the strategy camera. It has no accessible interior or individually sculpted figures.

The overcast lighting and grey paving outside the rectangular plinth belong only to the previews.

## Rebuild and verify

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_notre_dame.py` in this folder. The build exports, launches a fresh Blender to re-import and verify the GLB, updates this file and renders both previews. Run the same command with ` -- --check` appended for the import check alone.
