# Ore Loader

Original light, unarmed four-wheel crystal harvester. One Blender unit equals one game tile.

## Verified export

- Blender 5.3.1, fresh factory-startup glTF import.
- 13,922 triangles. Binary glTF size 1,598,968 bytes (1.599 MB).
- Length 1.80265, width 0.95000, height 0.80142 tiles.
- Blender bounds (-0.47500, -0.90000, 0.00000) to (0.47500, 0.90265, 0.80142).
- Scoop forward is Blender −Y and glTF +Z. The root origin is at ground centre.
- Single UV layer on every mesh. No animation, cameras or lights in the GLB.

## Scene graph

| Object | Parent | Triangles |
|---|---|---:|
| `OreLoader` | — | 0 |
| `Body` | OreLoader | 3,666 |
| `Wheel_FL` | OreLoader | 1,516 |
| `Wheel_FR` | OreLoader | 1,516 |
| `Wheel_RL` | OreLoader | 1,516 |
| `Wheel_RR` | OreLoader | 1,516 |
| `Scoop` | OreLoader | 1,928 |
| `Bin` | OreLoader | 1,084 |
| `Load` | Bin | 1,180 |

The bin hinge is at Blender (0, 0.783, 0.389). The scoop arms pivot at (0, −0.044, 0.446). Both rotate about their local X axis. Hide or show the entire load through the `Load` node.

## Materials and finish

`Paint`, `TeamColor`, `Dark`, `Metal`, `Glass`, `Ore`.
The grey roof stampings and folded hopper side covers use `TeamColor`, covering 11.5% of the top-view silhouette. The game can multiply the base colour by its team tint. The crystal heap uses `Ore` with faint emission.

The shared base-colour atlas is a baked 2048 × 2048 sRGB JPEG, quality 88. The image is embedded in buffer view 4 (798,656 bytes) and has no URI. Roughness and metallic response use per-material factors.

All required export checks passed.

## Rebuild

Run from this directory. The script also renders the 50° front three-quarter preview.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py
```
