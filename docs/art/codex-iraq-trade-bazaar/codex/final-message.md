Built the original **Iraq Trade Bazaar** in Blender 5.3.1 and verified the exported GLB through a fresh re-import.

[Finished preview](./preview.png) · [Construction and destruction previews](./preview-states.png)

| Verified specification | Result |
|---|---:|
| Footprint | 3.0 × 3.0 tiles |
| Maximum height | 1.245 tiles |
| Rubble height | 0.384 tiles |
| Total triangles | 15,056 |
| GLB size | 2.59 MB |
| TeamColor coverage | 9.11% |
| Materials | 3 |

Both textures are embedded with `bufferView` and no `uri`. All required nodes and parent relationships passed verification.

**Deliverables**

- [trade-bazaar.glb](./trade-bazaar.glb)
- [build_trade_bazaar.py](./build_trade_bazaar.py)
- [preview.png](./preview.png)
- [preview-states.png](./preview-states.png)
- [NOTES.md](./NOTES.md)

The game must toggle the overlapping construction and destruction states as specified. No texture fallback was needed.
