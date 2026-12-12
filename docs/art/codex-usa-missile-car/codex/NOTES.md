# Missile Car (USA)

`build_missile_car.py` builds one original desert-tan 8×8 armoured tank hunter with a wedge nose, four pairs of treaded tyres, a left-side driver's hatch, and a compact rotating turret. Two raised pods flank the turret, each with two recessed square openings. The deck carries strapped olive stowage, a tow cable, guarded lights and a short antenna. There are no markings.

The script was written for review before execution. The dimensions and triangle counts below are design estimates. No Blender run or visual inspection has taken place.

## Run after review

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_missile_car.py
```

The script writes `missile-car.glb` and `preview.png` beside itself. It checks the exported GLB before adding any scenery. The 1024 × 512 Eevee preview pairs a 50° front three-quarter view with a broadside view from 5° above horizontal to show tyre contact on the sand.

## Geometry and pivots

One Blender unit equals one tile. The expected envelope is 2.00 tiles long, 0.80 wide and approximately 0.65 high including the antenna. Forward is Blender −Y and glTF +Z. The tyres meet Blender Z = 0, which becomes glTF Y = 0.

| Node | Parent | Blender origin (X, Y, Z) | glTF origin (X, Y, Z) | Expected triangles |
| --- | --- | --- | --- | ---: |
| `UsaMissileCar` | Scene | (0, 0, 0) | (0, 0, 0) | 0 |
| `Hull` | `UsaMissileCar` | (0, 0, 0) | (0, 0, 0) | 3,644 |
| `Wheels` | `UsaMissileCar` | (0, 0, 0) | (0, 0, 0) | 7,872 |
| `Turret` | `UsaMissileCar` | (0, 0.119, 0.416) | (0, 0.416, −0.119) | 1,632 |
| **Total** | | | | **13,148** |

The root is an empty at the footprint's ground centre. `Hull` includes the fixed lower turret ring and all stationary fittings. `Wheels` contains all eight tyres, rims and hubs in one mesh. Rotate `Turret` about local glTF Y at the bearing to move the turret, arms, pods, sight and smoke fittings together.

## Materials

| GLB material | Base sRGB | Use |
| --- | --- | --- |
| `Paint` | `#B19A74` | Matte armour, arch lips and pod shells |
| `Dark` | `#2E2F2C` | Tyres, recesses and openings |
| `Metal` | `#53534B` | Worn steel fittings, guards and cable |
| `Canvas` | `#5E6146` | Olive stowage, collars and louvres |
| `Glass` | `#1C2B30` | Sight, periscopes and lenses |
| `TeamColor` | `#808080` | Tintable turret roof, turret sides and upper hull side panels |

The first five finishes share one Smart UV Project layout. A CPU bake adds pale upper surfaces, low dust and soft wear on hard edges. The script packs the 1024 × 1024 image in memory for JPEG export. `TeamColor` stays untextured for the game tint. If the textured pass fails, the script prints the exception, removes the texture links and UVs, and retries with the flat palette.

The validator reads the GLB header, JSON and binary chunks. It checks the node hierarchy and pivots, six finishes, image embedding when applicable, triangle counts, ground contact, forward direction, dimensions within 0.01 tiles and a file size below 3 MB. A failed fallback check raises an error. A successful run prints the measured counts, bounds, file size and material mode.
