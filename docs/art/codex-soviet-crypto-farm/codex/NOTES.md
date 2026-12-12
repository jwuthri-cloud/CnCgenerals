# Soviet Crypto Farm

An original 3 × 3 tile diesel-powered server compound. The armored gate faces Blender −Y and glTF +Z. The root pivot is at ground center. One Blender unit equals one game tile.

## Export and verification

Blender 5.3.1 wrote `crypto-farm.glb` and re-imported it in a fresh process. The file is **2,207,736 bytes** (2.208 MB). The glTF index buffers and imported meshes both give **15,828 triangles** including all states. The finished state uses 10,882.

The finished dimensions are **3.000 × 3.000 × 2.140** in Blender XYZ, or **3.000 × 2.140 × 3.000** in glTF XYZ.

| State | Blender minimum | Blender maximum |
|---|---|---|
| All nodes | (-1.500, -1.500, 0.000) | (1.500, 1.500, 2.140) |
| Building + Fans | (-1.500, -1.500, 0.000) | (1.500, 1.500, 2.140) |
| Scaffold | (-1.476, -1.476, 0.000) | (1.476, 1.476, 1.452) |
| Rubble | (-1.467, -1.459, 0.000) | (1.467, 1.459, 0.811) |

## Nodes and pivots

Show one of the three root children at a time. The GLB includes all three at the origin. The counts below are for each node’s own geometry. All pivots are in tiles relative to the root.

| Node | Parent | Triangles | Blender XYZ | glTF XYZ |
|---|---|---:|---|---|
| `SovietCryptoFarm` | — | 0 | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) |
| `Building` | SovietCryptoFarm | 10,434 | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) |
| `Smoke` | Building | 0 | (-0.756, 0.945, 2.140) | (-0.756, 2.140, -0.945) |
| `Fans` | Building | 0 | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) |
| `Rotor_01` | Fans | 56 | (-0.944, -0.742, 0.827) | (-0.944, 0.827, 0.742) |
| `Rotor_02` | Fans | 56 | (-0.944, -0.267, 0.827) | (-0.944, 0.827, 0.267) |
| `Rotor_03` | Fans | 56 | (-0.944, 0.208, 0.827) | (-0.944, 0.827, -0.208) |
| `Rotor_04` | Fans | 56 | (-0.944, 0.208, 1.352) | (-0.944, 1.352, -0.208) |
| `Rotor_05` | Fans | 56 | (0.944, -0.742, 0.827) | (0.944, 0.827, 0.742) |
| `Rotor_06` | Fans | 56 | (0.944, -0.267, 0.827) | (0.944, 0.827, 0.267) |
| `Rotor_07` | Fans | 56 | (0.944, 0.208, 0.827) | (0.944, 0.827, -0.208) |
| `Rotor_08` | Fans | 56 | (0.944, 0.208, 1.352) | (0.944, 1.352, -0.208) |
| `Scaffold` | SovietCryptoFarm | 1,878 | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) |
| `Rubble` | SovietCryptoFarm | 3,068 | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) |

Rotate each impeller about local +Y in glTF (+Z in Blender). Its shroud and grille stay fixed. Rotors 03 and 07 sit below the stacked rear containers, leaving six directly visible. The swept impeller radii clear the housings. The smoke origin matches the center of the open chimney lip.

## Surface treatment

The six materials are `Concrete`, `Dark`, `Earth`, `Glass`, `Steel`, `TeamColor`. They share UV0, a 2048 × 2048 sRGB base color and a 1024 × 1024 linear roughness map (green channel). Both JPEGs are embedded at quality 88. The script bakes weathering directly into the atlas. Repeated parts reuse islands. The base color includes form lines, tie holes, staining, fractures, paint wear, rust and dust.

`TeamColor` covers **10.06%** of the visible top projection. This is the share of first surface hits on a 512 × 512 orthographic ray grid above the finished model. The neutral gray parts include the filter cassettes, service hatch, gate frame, corner pads and chimney bands.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The build regenerates both maps locally, exports the GLB and launches a second factory-startup Blender process to check it and render both 50° views. The comparison runs from finished to construction to rubble, left to right. The desert surface, lights and camera exist only on the preview stage.

No requested deliverables were omitted. State switching, spinning the impellers, applying the team tint and emitting smoke are left to the game. The GLB has no animation tracks.
