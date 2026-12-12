# Loitering munition

`build_loitering_munition.py` builds one original, unmarked RTS model. It has a rounded sensor nose, a narrow light band, straight wings with dark edges and clipped tips, four fins in an X, and a two-blade pusher propeller.

One Blender unit equals one game tile. The model measures 0.500 tiles from nose to spinner, with a 0.0556-tile body diameter and a 0.400-tile wingspan. The nose points along Blender −Y and glTF +Z. The GLB uses +Y up.

## Scene and triangle budget

The root empty `LoiteringMunition` sits at the midpoint of the overall length on the body axis. Its two direct children account for **1,800 expected triangles**.

| Mesh | Parts | Expected triangles |
| --- | --- | ---: |
| `Body` | Fuselage and nose 1,100 · wings 256 · fins 144 | 1,500 |
| `Propeller` | Hub 188 · blades 112 | 300 |

Spin `Propeller` around its local Z axis in glTF, equivalent to local Y in Blender. Its origin lies at the hub center, 0.239 tiles aft of the root. The file contains no animation.

## Materials

All three materials use flat, nonmetallic PBR colors without textures.

| Name | sRGB | Roughness | Use |
| --- | --- | ---: | --- |
| `Paint` | `#7D8273` | 0.69 | Body, wing panels and tail fins |
| `Dark` | `#292F30` | 0.54 | Sensor, wing edges, rear collar and propeller |
| `Band` | `#B8B4A6` | 0.73 | Narrow ring behind the nose |

## Build

Run from this folder with Blender 5.3.1 after reviewing the script.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_loitering_munition.py
```

The script writes `loitering-munition.glb` next to itself and checks the exported hierarchy, material names and triangle counts. It then renders `preview.png` at 1024 × 512 in Eevee. The left view is side-on. The right view looks down from 50° above and slightly toward the nose. Both views use the same model at the same scale. The camera, lights and sandy backdrop exist only in the temporary preview scene.
