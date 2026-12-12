# Iraq Scout Helicopter

The exported mesh contains **7,964 triangles** and occupies **1,032,864 bytes**. One Blender unit equals one game tile. The landed model faces Blender −Y and glTF +Z.

## Dimensions and rig

The re-imported helicopter measures **1.600 tiles long × 1.400 wide × 0.480 high** with the blades at rest. Set `lengthTiles` to 1.6. Blender XYZ bounds run from (-0.700, -0.700, 0.000) to (0.700, 0.900, 0.480). The fixed airframe spans 1.5885 tiles from nose to tail. The cabin shell measures 0.260 across, the rotor spans 1.400 and the hub reaches Z = 0.480. The skid bottoms and the root under the mast are at Z = 0.

| Object | Parent | Blender world XYZ | glTF local XYZ | Triangles | Materials |
| --- | --- | --- | --- | ---: | --- |
| `IraqScoutHelicopter` | — | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) | 0 | — |
| `Body` | IraqScoutHelicopter | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) | 6,124 | Dark, Glass, Metal, Paint, TeamColor |
| `Rotor` | Body | (0.000, 0.000, 0.459) | (0.000, 0.459, 0.000) | 1,152 | Dark, Metal |
| `TailRotor` | Body | (0.052, 0.753, 0.262) | (0.052, 0.262, -0.753) | 184 | Dark, Metal |
| `Turret` | Body | (0.000, -0.589, 0.121) | (0.000, 0.121, 0.589) | 304 | Dark, Metal, Paint |
| `Gun` | Turret | (0.000, -0.613, 0.088) | (0.000, -0.033, 0.024) | 200 | Dark |

All six nodes have zero rest rotation and unit scale. The main rotor and chin pivots turn around Blender Z, glTF Y. The port rotor and pitch pivot turn around X in both coordinate systems. The open tail rotor is on the pilot’s left. One main blade rests along the tail. The Gun origin in the glTF column is relative to Turret.

## Surface and top view

The mid-grey `TeamColor` panels cover **10.03%** of the visible aircraft from above. They include both horizontal tailplane halves, a band around the swept fin and the upper engine covers. The measurement uses a 1,500 × 1,800 orthographic depth test on the re-imported triangles with the rotors in place. It excludes sand, sky and shadows. The light brown mask covers approximately 29.9% of the visible two-tone paint.

All five materials use a single UV set and share one packed 2048 × 2048 sRGB JPEG at quality 88. The image has bufferView 4 and no URI. The bake includes panel seams, fasteners, soft edge darkening, exhaust soot and dust. Paint and TeamColor use roughness 0.79. The glazing uses alpha-blended smoke tint.

## Reproduction and checks

Run from this folder with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check
```

The first command builds, bakes, exports and re-imports the GLB, then renders both views from that import. The second starts a fresh process to check the saved binary and imported scene. It verifies dimensions, ground contact, pivots, hierarchy, triangle counts, materials, UV bounds, texture embedding and file size. Only the previews use the sun, sky, sand plane and cameras.

## Limits

The optional roughness map is omitted. Each material uses a constant roughness. Moving nodes are delivered in their rest pose without animation. Fine surface wear and most fasteners are baked into the colour image.
