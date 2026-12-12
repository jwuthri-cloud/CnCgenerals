Built and verified the **Iraq Motor Pool** in Blender 5.3.1. All five deliverables are in the current folder.

- [Model — motor-pool.glb](./motor-pool.glb)
- [Finished preview](./preview.png)
- [Construction and rubble previews](./preview-states.png)
- [Rerunnable Blender script](./build_motor_pool.py)
- [Technical notes](./NOTES.md)

| Verified measurement | Result |
|---|---:|
| Footprint | 3 × 3 tiles |
| Total triangles | 15,830 |
| Finished height | 1.4501 tiles |
| Rubble height | 0.3850 tiles |
| Materials | 5 |
| GLB size | 2.41 MB |

Fresh Blender re-import passed all checks, including hierarchy, pivots, dimensions, and embedded textures. Both images have a `bufferView` and no `uri`.

The inspection pit is recessed between the raised service banks to preserve the flat ground baseline. No texture fallback was necessary.
