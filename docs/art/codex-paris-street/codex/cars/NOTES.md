# Paris street wrecks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_cars.py` from this folder. The script builds all three assets and launches a fresh Blender process to audit the binaries and render the lineup.

## Geometry and files

All measurements are in tiles. The coordinate order below is glTF X, Y, Z with Y vertical. Each identity root sits at the ground centre of its complete bounding box. The front points along +Z.

| GLB | Triangles | Bytes | Width × height × length | Body roll |
| --- | ---: | ---: | --- | ---: |
| `car-wreck-a.glb` | 943 | 218,296 | 0.59797 × 0.43010 × 1.30000 | 2.25° |
| `car-wreck-b.glb` | 937 | 210,204 | 0.62184 × 0.40222 × 1.45000 | 1.8° |
| `car-wreck-c.glb` | 1,017 | 252,580 | 0.63002 × 0.58743 × 1.45000 | 2.4° |

### A · Hatchback with a sprung, twisted bonnet and exposed engine bay

- Bounds from `(-0.29898, 0.00000, -0.65000)` to `(0.29898, 0.43010, 0.65000)`.
- `Paris_CarWreckA` is the sole unparented empty. Its only child is the mesh `Paris_CarWreckA_Body`.
- `Burnt` uses one 1024 × 1024 base-colour JPEG in bufferView 4, with no URI.

### B · Saloon with collapsed roof skin and the right rear door torn away

- Bounds from `(-0.31092, 0.00000, -0.72500)` to `(0.31092, 0.40222, 0.72500)`.
- `Paris_CarWreckB` is the sole unparented empty. Its only child is the mesh `Paris_CarWreckB_Body`.
- `Burnt` uses one 1024 × 1024 base-colour JPEG in bufferView 4, with no URI.

### C · Panel van with a sagging rear door and an empty load bay

- Bounds from `(-0.31501, 0.00000, -0.72500)` to `(0.31501, 0.58743, 0.72500)`.
- `Paris_CarWreckC` is the sole unparented empty. Its only child is the mesh `Paris_CarWreckC_Body`.
- `Burnt` uses one 1024 × 1024 base-colour JPEG in bufferView 4, with no URI.

## Verification

Blender 5.3.1 re-imported each GLB into an empty scene. The imported triangle counts matched the binary indices. Each model has one UV set, one matte double-sided material and four ground contacts. The script checked the root, parent links, size limits, ground plane, embedded image and absence of cameras, lights and animation.

All requested model features are included. The thin panels and glass fragments use two-sided faces. Rim perforations, soot, seams and oxidation are painted into the atlas. The raised bonnet and hanging rear door are fixed poses.

`preview.png` shows A, B and C from left to right, looking down 50° onto a one-tile asphalt grid. The staging exists only in the render.
