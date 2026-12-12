Built and verified the **USA Training Ground** in Blender 5.3.1. All five deliverables are in the requested folder.

- [3D model](./training-ground.glb)
- [Finished preview](./preview.png)
- [Construction and rubble previews](./preview-states.png)
- [Rerunnable Blender script](./build_training-ground.py)
- [Technical notes](./NOTES.md)

| Verified specification | Result |
|---|---:|
| Footprint | 3 × 3 tiles |
| Maximum height | 2.185 tiles |
| Total triangles | 14,941 |
| Materials | 6 |
| TeamColor coverage | 8.67% |
| GLB size | 4.02 MB |

A fresh Blender import passed all geometry, hierarchy and texture checks. The model includes packed colour, roughness and normal maps. In-game lighting and state switching remain untested.