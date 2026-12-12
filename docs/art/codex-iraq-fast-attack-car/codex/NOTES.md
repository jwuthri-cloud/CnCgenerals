# Iraq Fast Attack Car

`build_fast_attack_car.py` builds one original open 4×4 for an overhead strategy game. It has a low sand-painted body, two seats, a folding windscreen frame, an open roll cage, a ring-mounted heavy machine gun with a split shield, and an upright rear spare. The deck carries two cans, two cases, a strapped canvas roll and side bags. There are no markings.

Run from this directory with Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_fast_attack_car.py
```

The script starts with an empty scene. It writes `fast-attack-car.glb` beside the script and validates the binary header and JSON chunk before rendering `preview.png`. The 1024 × 512 preview pairs a front three-quarter view from 50° above with a broadside view from 3° above the ground. The shallow angle keeps sand behind the whole silhouette. The preview camera, lights and sand are added after export.

## Scale and hierarchy

One Blender unit is one game tile. The construction helpers convert thousandths of a tile to Blender units. The intended envelope is **1.300 long × 0.650 wide × 0.550 high**, including the bull bar, spare, turret and antenna. The front faces Blender −Y and glTF +Z. The road tyres touch Blender Z = 0, which becomes glTF Y = 0.

| Node | Parent | Pivot in Blender tiles | Expected triangles |
| --- | --- | --- | ---: |
| `IraqFastAttackCar` | Scene | (0, 0, 0) at ground centre | Empty |
| `Hull` | `IraqFastAttackCar` | (0, 0, 0) | 4,216 |
| `Wheels` | `IraqFastAttackCar` | (0, 0, 0) | 3,140 |
| `Turret` | `IraqFastAttackCar` | (0, 0.040, 0.450) | 894 |

`Hull` contains the fixed body, running gear, cage, lower ring and stowage. `Wheels` contains the four road wheels and the spare as one mesh. The upper ring, mount, gun and shield turn together as `Turret`. Its glTF pivot is **(0, 0.450, −0.040)** with local +Y as the turning axis.

The **8,250-triangle** total is a hand estimate from the mesh construction. Blender has not been run for this handoff. On execution the script prints the counts and checks the exported primitive accessors against the 3,000–9,000 limit. It also checks the hierarchy, pivots, material assignments, bounds within 0.01 tile, orientation, ground contact and file size below 3,000,000 bytes.

## Materials

| Name | Use |
| --- | --- |
| `Paint` | Matte desert sand, with paler upper faces and darker recessed panels |
| `Dark` | Tyres, underbody, rubber and deep recesses |
| `Metal` | Worn dark steel, fittings and small hardware |
| `Canvas` | Olive and khaki kit, seats and webbing |
| `Glass` | Dull windscreen, mirrors and lamp lenses |
| `TeamColor` | Bonnet and both half doors, untextured sRGB #808080 for game tinting |

Smart UV Project packs all three meshes into one layout. A CPU bake adds dust near the ground, soft darkening along creases and subtle surface variation. Five materials share the embedded 1024 × 1024 JPEG. The tint panels are sized for roughly 15% of the overhead silhouette. If the textured pass fails, the script logs the error, removes the texture links and UVs, and repeats export and validation with the same six flat materials.
