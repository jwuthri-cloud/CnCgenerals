# Ore Runner

A 2041 Iraqi army 4×4 ore harvester. The preview shows the removable load installed and the crane stowed for travel.

## Verified export

- 15,659 triangles, counted after importing the GLB into a fresh Blender 5.3.1 process. The indexed glTF primitives give the same count.
- 2,108,484 bytes (2.108 MB).
- Length 2.1000, width 0.9480 and height 0.9770 to the whip tip, in game tiles. The roof skin peaks at 0.8435 and the hatch hardware at 0.8659.
- Blender-space bounds, including the whip, run from (-0.4740, -1.0500, 0.0000) to (0.4740, 1.0500, 0.9770). The bonnet faces Blender −Y and glTF +Z. The root is at ground centre.
- The six materials share one baked 2048 × 2048 JPEG colour atlas at quality 88. It is embedded in a buffer view and has no URI. Roughness uses material constants.
- `TeamColor` covers approximately 12.0% of the visible vehicle surface in the preview projection. A 38° tip check confirmed that the hinge stays fixed and the load follows the bin.
- The GLB contains the vehicle meshes and their hierarchy. The sun, camera, ground and gravel belong to the preview scene.

## Object hierarchy

| Object | Parent | Triangles |
|---|---|---:|
| `OreRunner` | — | 0 |
| `Body` | OreRunner | 4,461 |
| `Wheel_FL` | OreRunner | 1,313 |
| `Wheel_FR` | OreRunner | 1,313 |
| `Wheel_RL` | OreRunner | 1,313 |
| `Wheel_RR` | OreRunner | 1,313 |
| `Wheel_Spare` | OreRunner | 372 |
| `Scoop` | OreRunner | 2,100 |
| `Bin` | OreRunner | 1,568 |
| `Load` | Bin | 1,906 |

The rear tip hinge is at (0.0000, 0.9530, 0.3490) in Blender coordinates and turns around local X. The crane slews around local Z at (0.2040, 0.0260, 0.3820). Each road wheel has its origin at its axle. Hiding `Load` reveals the scraped steel bin.

## Materials

`Paint`, `TeamColor`, `Dark`, `Metal`, `Glass`, `Ore`. `TeamColor` covers the cab roof skin, the three stamped fields on each outer bin wall and their worn upper flanges. The ore shader reuses its atlas colour for faint emission.

## Rebuild

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py
```

The script bakes and embeds the atlas, exports the binary glTF, launches a fresh Blender process for the checks, and renders the 50° orthographic preview from the imported GLB.

## Limitations

The ram and grab are modelled in their travel positions. The supplied articulation is at the wheel axles, bin hinge and crane turntable.
