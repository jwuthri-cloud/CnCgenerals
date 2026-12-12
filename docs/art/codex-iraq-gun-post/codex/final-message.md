Completed all five deliverables and verified the GLB in a fresh Blender 5.3.1 session.

- [gun-post.glb](./gun-post.glb)
- [build_gun_post.py](./build_gun_post.py)
- [Finished preview](./preview.png)
- [Construction and rubble previews](./preview-states.png)
- [NOTES.md](./NOTES.md)

| Validation | Result |
|---|---:|
| Footprint | 2.000 × 2.000 tiles |
| Total triangles | 11,883 |
| Finished-state triangles | 8,122 |
| GLB size | 2.30 MB |
| Materials | 6 |
| Rubble height | 0.350 tiles |

Both textures are embedded without URIs. All required objects, parents and pivots passed validation. Estimated `TeamColor` coverage is 11% of the structure, excluding bare ground.

The three states overlap as requested, with visibility controlled by the game.
