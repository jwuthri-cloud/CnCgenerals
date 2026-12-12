Built and verified the **Iraq Forward Post** in Blender 5.3.1.

- [Game model — forward-post.glb](./forward-post.glb)
- [Deployed preview](./preview.png)
- [Construction and rubble previews](./preview-states.png)
- [Rerunnable Blender script](./build_forward_post.py)
- [Technical notes](./NOTES.md)

| Verified specification | Result |
|---|---:|
| Footprint | 2.000 × 2.000 tiles |
| Maximum height | 1.760 tiles |
| Total triangles | 11,777 |
| GLB size | 2.03 MB |
| Materials | 6 |
| TeamColor coverage | 8.3% |

Fresh Blender re-import passed all requested checks. Both textures are embedded without external URIs.

The three states overlap as requested. In-engine state switching and team tinting remain untested.
