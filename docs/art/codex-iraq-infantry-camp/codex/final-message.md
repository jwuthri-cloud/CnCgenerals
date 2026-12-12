Built and verified the Iraq Infantry Camp in Blender 5.3.1. All five deliverables are in the working folder.

- [3D model](./infantry-camp.glb)
- [Finished camp preview](./preview.png)
- [Construction and destruction previews](./preview-states.png)
- [Rerunnable Blender script](./build_infantry_camp.py)
- [Technical notes](./NOTES.md)

| Verified specification | Result |
|---|---:|
| Footprint | 3.000 × 3.000 tiles |
| Maximum height | 1.136 tiles |
| Rubble height | 0.395 tiles |
| Total triangles | 15,140 |
| Materials | 5 |
| GLB size | 2.527 MB |
| TeamColor coverage | 11.1% |

Fresh Blender re-import passed all requested structural checks. Both textures are embedded without external URIs.

In-game state switching and team tinting remain untested.
