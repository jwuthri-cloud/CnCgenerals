# Iraq Generator Truck

`build_generator_truck.py` builds an original, unarmed 6×6 mobile diesel generator in its travel configuration. A spare tyre and strapped tarps occupy the gap between the armoured cab and the generator. Two service doors face the can rack. The opposite side carries the fuel tank and a fixed intake. A cable drum sits between the two retracted rear stabilisers.

## Model

One Blender unit equals one game tile. The truck measures **2.00 long × 0.85 wide × 0.80 high**. The mirrors set the width. The cab faces Blender −Y, which exports to glTF +Z with +Y up.

| GLB node | Parent | Contents | Expected triangles |
| --- | --- | --- | ---: |
| `IraqGeneratorTruck` | Scene | Empty at the ground centre of the footprint | 0 |
| `Hull` | `IraqGeneratorTruck` | Cab, chassis, bed, generator and fixed equipment | 8,748 |
| `Wheels` | `IraqGeneratorTruck` | Six road wheels and the spare, including rims and hubs | 5,512 |

All three pivots coincide at (0, 0, 0). The six road tyres touch the ground at height zero. The expected **14,260 triangles** come from the model geometry. The script reads the actual count from the exported GLB.

## Finish

| Material | Use |
| --- | --- |
| `Paint` | Matte desert sand on the body, housings and rims |
| `Dark` | Tyres, running gear, recesses and cable |
| `Metal` | Worn steel fittings, guards and grilles |
| `Canvas` | Olive and khaki stowage |
| `Glass` | Dark cab glazing and mirrors |
| `TeamColor` | Flat mid-grey (#808080) on the generator roof cover and two upper side panels |

The roof cover occupies roughly 16% of the overhead silhouette. The other five materials share one Smart UV Project layout and a 1024 × 1024 base-colour JPEG with dust, edge wear and local soot. If the texture pass fails, the script logs the error and exports flat colours.

## Outputs

The script writes `generator-truck.glb` beside itself and checks its JSON chunk for the hierarchy, materials, triangle count, orientation and bounds. It checks the file size against the 3 MB limit. Only then does it add a sandy ground and warm sun for `preview.png`. The 1024 × 512 Eevee preview pairs a front three-quarter view from 50° above the fuel-tank side with a near-level view of the service side.
