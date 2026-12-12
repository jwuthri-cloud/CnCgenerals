# USA Repair Truck

This original, unarmed 6×6 has a short armoured bonnet, a split windscreen, tandem rear axles and a folded service crane. The bed carries six roll-up lockers, a welding generator with coiled leads, a flat spare, two fuel cans, a tied tarp and a folded rear tow bar. The work lamps and amber beacons use dull, non-emissive surfaces.

## Build

Review `build_repair_truck.py` first. It clears the scene. Run it from this folder with Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_repair_truck.py
```

The script writes `repair-truck.glb` beside itself, reads back the GLB, then makes `preview.png`. The 1024 × 512 Eevee sheet pairs a front three-quarter view from 50° above with a broadside view from 4° above so the ground and tyre shadows remain visible. The sand, camera and lights are created after export.

## Scale and hierarchy

One Blender unit equals one game tile. The intended dimensions are 2.00 long, 0.85 wide across the mirrors and 0.80 high at the beacons. Blender −Y becomes glTF +Z. The tyre contact plane is Blender Z = 0 and glTF Y = 0.

All three meshes are direct children of the root empty. Coordinates below are in tiles relative to the root.

| Node | Contents | Blender pivot (X, Y, Z) | glTF pivot (X, Y, Z) | Expected triangles |
| --- | --- | --- | --- | ---: |
| `UsaRepairTruck` | Ground centre of the footprint | (0, 0, 0) | (0, 0, 0) | 0 |
| `Hull` | Chassis, cab, bed, spare carrier and fixed equipment | (0, 0, 0) | (0, 0, 0) | 4,910 |
| `Wheels` | Six road wheels with tread and hubs, plus the spare | (0, 0, 0) | (0, 0, 0) | 5,812 |
| `Crane` | Slew ring, pedestal, boom, hydraulics and hook | (0.154, 0.717, 0.383) | (0.154, 0.383, −0.717) | 1,288 |

The expected total is **12,010 triangles** by hand count. Blender has not been run for this review. The script reports the actual counts from glTF primitive accessors and checks the 6,000–14,000 range, bounds, pivots, hierarchy, material names, embedded images and file size. The crane turns around local Blender Z or glTF Y.

## Finishes

| Material | Use |
| --- | --- |
| `Paint` | Matte desert tan armour, pale top surfaces, wheel rims and painted lamp lenses |
| `Dark` | Tyres, frame, recesses, hoses and gaskets |
| `Metal` | Worn steel pins, steps, piston and fittings |
| `Canvas` | Olive stowage, welder enclosure, webbing and tarp |
| `Glass` | Dark cab glazing and mirrors |
| `TeamColor` | Plain #808080 grey on the cab roof, lower doors and shutter faces on both sides |

The roof panel targets roughly 13% of the visible plan area after fittings. The game can tint `TeamColor` independently. The other five finishes share a single Smart UV Project layout and an embedded 1024 × 1024 JPEG. A Python raster pass adds lower-body dust, soft edge shading and scattered chips. If baking or textured export fails, the script logs the exception and retries with flat colours.
