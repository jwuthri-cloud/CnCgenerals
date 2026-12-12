# USA Missile Battery

The intact model uses **7,420 triangles**. The GLB includes 1,730 for construction and 2,426 for destruction, bringing the total to **11,576 triangles**. The file is **4,229,412 bytes** (4.229 MB).

## Dimensions and orientation

One Blender unit equals one game tile. All three states occupy 2.000 × 2.000 tiles, centred at the ground origin. In Blender, X and Y each span −1 to +1 and Z spans 0 to 1.712. The intact launcher reaches 1.099 tiles. The barrier baskets stand about 0.41 to 0.48 tiles high. Scaffold reaches 0.910 and Rubble reaches 0.3413 tiles.

The front is −Y in Blender and +Z in the Y-up GLB. Four 0.170 × 0.170 × 0.997 canisters sit in two rows, with thin end flanges and flat inset closures. The stationary base ring is 1.040 tiles across. Its rotating deck spans 0.950 tiles.

| Pivot | Blender world XYZ | glTF world XYZ | Axis |
| --- | --- | --- | --- |
| MissileBattery | (0, 0, 0) | (0, 0, 0) | Ground centre |
| Turret | (0, −0.024, 0) | (0, 0, 0.024) | Yaw around Blender Z or glTF Y |
| Gun | (0, −0.024, 0.730) | (0, 0.730, 0.024) | Pitch around local X |

Gun has a local glTF translation of (0, 0.730, 0) under Turret. Its rest rotation is −20° around X, placing the front 20° above horizontal. The file has no animation, cameras or lights.

## Re-imported nodes

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| MissileBattery | — | 0 | — |
| Base | MissileBattery | 3,290 | Paint, Olive, Dark, Metal, TeamColor |
| Turret | MissileBattery | 1,912 | Paint, Dark, Metal, TeamColor |
| Gun | Turret | 1,416 | Paint, Dark, Metal, TeamColor |
| Masts | MissileBattery | 802 | Paint, Dark, Metal, TeamColor |
| Scaffold | MissileBattery | 1,730 | Paint, Olive, Dark, Metal |
| Rubble | MissileBattery | 2,426 | Paint, Olive, Dark, Metal |

Show Base, Turret, Gun and Masts together for the finished building. Show Scaffold alone during construction or Rubble alone after destruction. Generic glTF viewers can display all three states together until the application sets visibility.

## Surface and previews

One UV set uses a shared atlas. Related surfaces reuse texture regions. The script bakes the panel seams, wire mesh, gravel, wear and dust directly in texture space. It packs a 2048 × 2048 JPEG base colour, a 1024 × 1024 JPEG with roughness in green and metallic in blue, and a 1024 × 1024 tangent-space PNG normal map. TeamColor uses #9A9A9A before wear. Its exposed area is approximately 8.62% of the intact model in a 768 × 768 vertical ray sample.

Both previews use the imported GLB and a 50° downward orthographic camera with a warm sun. The sandy ground is render-only. The left side of preview-states.png shows construction and the right shows destruction.

## Rebuild and verify

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_missile-battery.py
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_missile-battery.py -- --check
```

The first command rebuilds all outputs. The second imports the saved GLB in a clean session and checks its hierarchy, pivots, bounds, triangle budget, UVs, materials, texture sizes and file size. The texture bake succeeded. No requested deliverable was omitted. In-game tinting and visibility switching remain untested in the game engine.
