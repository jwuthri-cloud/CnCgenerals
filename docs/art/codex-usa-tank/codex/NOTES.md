# Desert main battle tank

Original fictional USA vehicle for a desert RTS. All dimensions are game tiles. The reference image informed the palette and lighting. Geometry, markings-free paint treatment, terrain and wear patterns were authored for this asset.

## Export measurements

Measured by importing the finished binary glTF into a fresh Blender 5.3.1 process.

| Property | Measured value |
| --- | --- |
| Triangles | 19,804 |
| GLB file size | 2,821,152 bytes (2.69 MiB) |
| Overall length, gun forward | 3.0000 |
| Hull length, including end flaps | 2.3020 |
| Maximum width, including tow cable fittings | 1.1655 |
| Width over skirts | 1.144 |
| Main turret roof at crown | 0.727 |
| Highest roof weapon detail | 0.8536 |
| Height including antenna tips | 1.0545 |
| Track contact height | 0.0000 |
| Blender world bounds, min / max | (-0.5760, -1.8490, 0.0000) / (0.5895, 1.1510, 1.0545) |
| glTF world bounds, min / max | (-0.5760, 0.0000, -1.1510) / (0.5895, 1.0545, 1.8490) |
| TeamColor overhead coverage | 10.69% of the tank silhouette, sampled on a 0.005-tile grid |

## Rig

| Node | Parent | Contents |
| --- | --- | --- |
| Tank | Scene | Ground-centred root at (0, 0, 0) |
| Hull | Tank | Fixed armour, deck, powerpack grilles, lighting and cable |
| Tracks | Tank | Both track runs, seven road wheels per side, idlers and sprockets |
| Turret | Tank | Rotating armour, hatches, optics, launchers, bustle and antennae |
| Gun | Turret | Mantlet, barrel, jacket, muzzle and reference sensor |
| MachineGun | Turret | Roof pintle, receiver, barrel and ammunition box |

The turret pivot is (0.0000, 0.1050, 0.4380) in Blender world coordinates and (0.0000, 0.4380, -0.1050) in glTF world coordinates. The trunnion is (0.0000, -0.4510, 0.5730) in Blender and (0.0000, 0.5730, 0.4510) in glTF. The roof pintle is (0.2850, 0.1100, 0.7220) in Blender. The root, turret and gun have identity rotations and unit scales in the authored pose. The gun points along Blender −Y and glTF +Z.

## Surface set and preview

The six materials are Paint, Olive, Dark, Metal, Glass and TeamColor. Every mesh uses the same UV atlas. TeamColor exposes an sRGB #9A9A9A base-colour factor. Setting that factor to the faction colour preserves the baked wear in its texture. The bustle lids and segmented fender strips carry this material.

The script raster-bakes surface colour, edge chips, dust buildup, local ambient occlusion, stamped details and roughness in mesh space. It includes a tangent-space normal bake. The 1024² surface map stores roughness in green and metallic in blue. All three images are embedded.

| Embedded image | Encoding | Pixels |
| --- | --- | --- |
| Stamped surface normals | PNG | 1024 × 1024 |
| Desert paint | JPEG | 2048 × 2048 |
| Surface roughness and metal | JPEG | 1024 × 1024 |

The 50° orthographic preview uses the exported asset on a procedural sandy surface. Its sun, sky, ground, gravel and camera exist only in the render scene.

## Rebuild

Run from this folder with Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_tank.py
```

The script writes the GLB and preview, then starts a fresh background Blender to verify the exported mesh and regenerate these notes. All requested asset components are included.
