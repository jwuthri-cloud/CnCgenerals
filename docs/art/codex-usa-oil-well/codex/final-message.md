Built and verified the USA Oil Well in Blender 5.3.1. All five deliverables are in the current folder.

- [3D model](./oil-well.glb)
- [Main preview](./preview.png)
- [Construction and rubble previews](./preview-states.png)
- [Blender build script](./build_oil-well.py)
- [Technical notes](./NOTES.md)

**Fresh Blender re-import passed all checks.**

| Measurement | Result |
|---|---:|
| Footprint | 2.000 × 2.000 |
| Maximum height | 1.566 |
| Total triangles | 11,776 |
| GLB size | 3.76 MB |
| Materials | 6 |
| TeamColor coverage | 9.95% |

The GLB includes all three states and packed color, roughness, and normal maps.

The beam and crank have separate rotation pivots. The pitman arms remain attached to the beam as permitted, so a fully articulated pumping animation would require additional linkage logic.