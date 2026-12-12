# USA Fuel Cell Array

This original facility pairs two ribbed power modules with two horizontal hydrogen receivers. Four roof fans sit under fixed guards. Cable trays feed the olive transformer behind the front gate. The tall whip and its stays form the USA silhouette.

## Export and scale

- Blender 5.3.1 exported `fuel-cell-array.glb` as binary glTF 2.0 with Y up. The gate, steps and transformer face glTF +Z, corresponding to Blender −Y.
- One unit equals one game tile. All three states have a flat 2.000 × 2.000 footprint. The root is at ground centre (0, 0, 0).
- The bounds in glTF coordinates run from (−1, 0, −1) to (1, 1.929, 1). The module roof decks reach 0.860 and the rails reach 0.972. The upper surfaces of the two receivers reach approximately 0.81 and 0.90.
- The working facility uses **9,067 triangles**. With the two alternate states included, the file has **11,966 triangles** and occupies **3,778,268 bytes**.
- The file contains no lights, cameras or animation tracks. Both preview images use an orthographic camera 50° above the horizontal, 27° to the right of the front. The sand and sun exist only in the render scene.

## Scene hierarchy

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| FuelCellArray | Scene root | 0 | Empty |
| Base | FuelCellArray | 8,451 | Paint, Olive, Dark, Metal, TeamColor |
| Masts | FuelCellArray | 256 | Paint, Olive, Dark, Metal |
| Fans | FuelCellArray | 0 | Empty |
| Fan1 | Fans | 90 | Dark, Metal |
| Fan2 | Fans | 90 | Dark, Metal |
| Fan3 | Fans | 90 | Dark, Metal |
| Fan4 | Fans | 90 | Dark, Metal |
| Scaffold | FuelCellArray | 1,258 | Paint, Olive, Metal |
| Rubble | FuelCellArray | 1,641 | Paint, Olive, Dark, Metal |

For normal play, show `Base`, `Masts` and `Fans` with its children. Hide `Scaffold` and `Rubble`. For construction or destruction, show only the corresponding alternate mesh under the root. All three states occupy the same space in the file. A generic glTF viewer may display them together. The states preview places the 0.939-high scaffold on the left and the 0.33046-high wreck on the right.

## Fan pivots

Spin the rotors about their local +Y axes in glTF or local +Z axes in Blender. Their parent has an identity transform. Each rotor contains the blades and hub. The fixed guards and shrouds belong to `Base`.

| Object | glTF (X, Y, Z) | Blender (X, Y, Z) |
|---|---|---|
| Fan1 | (−0.688, 0.888, −0.105) | (−0.688, 0.105, 0.888) |
| Fan2 | (−0.688, 0.888, −0.652) | (−0.688, 0.652, 0.888) |
| Fan3 | (−0.072, 0.888, −0.105) | (−0.072, 0.105, 0.888) |
| Fan4 | (−0.072, 0.888, −0.652) | (−0.072, 0.652, 0.888) |

## Shared texture set

All five materials use the same UV atlas on `TEXCOORD_0`. Three JPEGs are embedded in the GLB.

| Image | Resolution | Contents |
|---|---|---|
| Array_Albedo | 2048 × 2048 | sRGB paint, joints, edge chips, dust, streaks and short-range ambient occlusion |
| Array_Roughness | 1024 × 1024 | Linear roughness in the green channel |
| Array_Normal | 2048 × 2048 | Tangent-space relief for seams, fasteners, mesh, folded sheet and aggregate |

`TeamColor` uses an sRGB #9A9A9A base factor (0.32314 per linear RGB channel) multiplied by the weathered atlas. The two roof hatches and two intermediate strips cover 0.3291 square tiles, about 8.23% of the footprint. Preserve the texture when replacing the tint.

## Rebuild and verification

Run the first command from this folder to regenerate the GLB and both previews. The second command imports the saved file into a fresh Blender process and prints the hierarchy, triangle counts, bounds, materials, pivots and image sizes.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_fuel-cell-array.py
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 --python build_fuel-cell-array.py -- --verify
```

The Blender reimport passed the geometry, hierarchy, material and texture checks. No flat-colour fallback was needed. Verification covers the GLB and Blender previews. In-engine lighting, team tinting and runtime state switching were not tested.
