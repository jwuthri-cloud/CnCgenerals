# Iraq Air Defence Truck

`build_air_defence_truck.py` builds an original sand-painted 6×6 for an overhead RTS. It has a split windscreen, a hatch and two canvas roof bags, three axles, an upright spare, a low bed with four stowed corner jacks, a vented generator and a folding radar panel. Four square-section canisters form a 2×2 box raised 24° toward the cab. The collars, recessed tube faces, tread blocks, fasteners and stowage are modeled in the mesh.

## Run after review

Run this from the folder containing the script.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_air_defence_truck.py
```

The script clears the startup objects, builds the truck and writes `air-defence-truck.glb` next to the script. It reads the GLB back and checks the hierarchy, transforms, materials, embedded resources, dimensions, wheel contact, triangle count and file size. It then creates the preview lighting and sand and renders `preview.png` at 1024 × 512. The left view is 50° above the front three-quarter angle. The right view is broadside from 4° above level so the ground contact stays visible.

The script uses temporary JPEG and PNG files in this same folder and removes them after use. A new run replaces the two outputs. Blender has not been run for this handoff. Counts and dimensions below are estimates from the construction geometry.

## Geometry and pivots

One Blender unit equals one tile. The cab faces Blender −Y, which exports to glTF +Z. Blender +Z becomes glTF +Y. The expected footprint is 2.000 tiles long by 0.857 wide including mirrors. The tires touch height 0. The roof panel reaches 0.745 and the highest launcher rim reaches approximately 0.974.

All four meshes are direct children of the empty `IraqAirDefenceTruck`. Coordinates are in tiles, relative to the root. Both rotating parts turn about their local vertical axis. The elevation and the panel tilt are built into the vertices.

| Node | Contents | Blender pivot (X, Y, Z) | glTF pivot (X, Y, Z) | Expected triangles |
| --- | --- | --- | --- | ---: |
| `IraqAirDefenceTruck` | Ground center of the footprint | (0, 0, 0) | (0, 0, 0) | 0 |
| `Hull` | Cab, bed, chassis, running gear, fixed equipment and stowage | (0, 0, 0) | (0, 0, 0) | 3,628 |
| `Wheels` | Six road wheels and the spare, including hubs and treads | (0, 0, 0) | (0, 0, 0) | 6,280 |
| `Turret` | Rotating plate, cradle and four canisters | (0, 0.543, 0.378) | (0, 0.378, −0.543) | 2,280 |
| `Radar` | Folding mast and antenna above the fixed pedestal | (−0.226, −0.128, 0.590) | (−0.226, 0.590, 0.128) | 292 |

The expected total is **12,480 triangles**. The script reports the actual count from each exported primitive's index or vertex accessor. It requires 6,000–14,000 triangles and a file smaller than 3,000,000 bytes.

## Materials

| Name | Base sRGB | Use |
| --- | --- | --- |
| `Paint` | `#BCA67F` | Matte sand bodywork and fittings, roughness 0.81 |
| `Dark` | `#2B2C2A` | Rubber, running gear, recesses and radar face |
| `Metal` | `#565750` | Hardware, vent blades and clamps |
| `Canvas` | `#74714F` | Olive-khaki bags, net roll and can bodies |
| `Glass` | `#263840` | Dull glazing |
| `TeamColor` | `#808080` | Roof, door panels and launcher sides with narrow returns over the shoulders |

Smart UV Project lays out one UV set. A CPU color bake adds paler upper faces, soft dark edges and dust toward the ground. The first four materials share one packed 1024 × 1024 JPEG. Glass and the game-tinted panels keep constant colors. If the textured pass fails, the script prints the error, removes the texture links and UVs, and exports and validates all six flat finishes. The GLB contains no camera, lighting, ground or animation.
