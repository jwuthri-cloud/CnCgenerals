# Paris street props · Kit 3, group 4

One unit equals one tile. In glTF, +Z faces the street and +Y is up. Each empty sits at the centre of the footprint at ground level.

| Binary | X × Z × height (tiles) | Triangles / limit | Bytes |
| --- | --- | ---: | ---: |
| [barricade.glb](barricade.glb) | 2.000 × 0.600 × 0.387 | 1,196 / 1,200 | 279,500 |
| [sandbags.glb](sandbags.glb) | 1.000 × 0.400 × 0.222 | 576 / 600 | 192,880 |
| [rubble-pile.glb](rubble-pile.glb) | 1.000 × 1.000 × 0.405 | 796 / 800 | 287,408 |

## Paris_Barricade

- The glTF bounding box runs from `(-1.000, 0.000, -0.300)` to `(1.000, 0.387, 0.300)` in XYZ order.
- `Paris_Barricade` is an unparented empty. Its only child is the mesh `Paris_Barricade_Body`.
- The mesh uses Fabric, Wood, Iron and Stone with one UV map and one embedded 1024 × 1024 base-colour JPEG at quality 88. The image has `bufferView` 4 and no `uri`.

## Paris_Sandbags

- The glTF bounding box runs from `(-0.500, 0.000, -0.200)` to `(0.500, 0.222, 0.200)` in XYZ order.
- `Paris_Sandbags` is an unparented empty. Its only child is the mesh `Paris_Sandbags_Body`.
- The mesh uses Fabric with one UV map and one embedded 1024 × 1024 base-colour JPEG at quality 88. The image has `bufferView` 4 and no `uri`.

## Paris_RubblePile

- The glTF bounding box runs from `(-0.500, 0.000, -0.500)` to `(0.500, 0.405, 0.500)` in XYZ order.
- `Paris_RubblePile` is an unparented empty. Its only child is the mesh `Paris_RubblePile_Body`.
- The mesh uses Stone, Brick, Burnt and Zinc with one UV map and one embedded 1024 × 1024 base-colour JPEG at quality 88. The image has `bufferView` 4 and no `uri`.

## Verification

Blender 5.3.1 re-imported each GLB into empty scene data in a fresh process. The triangle counts agree with the binary index counts. Each file passed the bounds, origin, hierarchy, material, UV, image and file size checks. No cameras, lights or animation are included.

[The preview](preview.png) shows the curved wall, barricade and rubble from left to right. The orthographic view looks down 50° from 25° to the right of the front. Grid lines on the asphalt are one tile apart.

All requested assets are included. The painted atlases carry the wear and contact shading. The bent zinc uses a two-sided surface to keep its folds inexpensive.

## Rebuild

Run this command in the asset folder. The script also starts the clean verification pass and renders the preview.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_defences.py
```
