# China Infantry Hall

A four-bay barracks with an open drill yard and a central sliding gate. The stairs reach the gallery at the right end. A fixed hoist serves the supply pallets at the left.

## Verified export

Blender 5.3.1 re-imported infantry-hall.glb in a separate factory-startup process. The table uses triangles counted on the imported meshes.

- 14,698 triangles in all states combined. The completed building uses 10,874.
- 2,028,104 bytes (1.93 MiB).
- Blender XYZ bounds from (-1.5, -1.5, 0) to (1.5, 1.5, 1.737) in tiles. Dimensions are (3, 3, 1.737).
- The scaffold stands 1.167 tiles high. The rubble reaches 0.486 tiles.
- All meshes are visible in the GLB. Hide Scaffold and Rubble for normal play. Each of those meshes can also be shown alone.
- Materials are Concrete, Glass, Paint, Roof, Steel, TeamColor.
- TeamColor covers 10.10% of the visible top area by 300 × 300 overhead ray samples. It includes the third roof slope from the left, the centre canopy and the gantry plates.
- The six materials share one 2048 × 2048 sRGB base-colour JPEG at quality 88 and one UV layout. The JPEG is embedded in bufferView 4 without a URI.
- Roughness uses material constants. The darker valley staining, sand, weathering and lane paint are baked into the colour map.
- The GLB contains no cameras, lights or animation.

## Mesh inventory

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaInfantryHall | — | 0 | — |
| Door | ChinaInfantryHall | 400 | Paint, Steel |
| Hall | ChinaInfantryHall | 1,812 | Concrete, Glass, Paint, Steel |
| Hall_Cistern | ChinaInfantryHall | 590 | Concrete, Paint, Roof, Steel |
| Hall_Gallery | ChinaInfantryHall | 1,272 | Concrete, Roof, Steel, TeamColor |
| Hall_Gantry | ChinaInfantryHall | 1,276 | Concrete, Steel, TeamColor |
| Hall_Roof | ChinaInfantryHall | 2,352 | Glass, Paint, Roof, Steel, TeamColor |
| Hall_Yard | ChinaInfantryHall | 3,172 | Concrete, Glass, Paint, Steel |
| Rubble | ChinaInfantryHall | 1,934 | Concrete, Paint, Roof, Steel, TeamColor |
| Scaffold | ChinaInfantryHall | 1,890 | Concrete, Paint, Steel |

## Coordinates and motion

ChinaInfantryHall is an empty at the centre of the foundation underside (0, 0, 0). The front is Blender −Y and glTF +Z. Each Blender unit is one tile.

Door is the moving mesh. Its bottom-centre pivot is (0, -1.441, 0.056) in Blender XYZ or (0, 0.056, 1.441) in glTF XYZ. Translate it +0.566 tiles along X to open. The full travel was checked against every fixed triangle. The hoist, cowl vents and building entrances are static.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

Append ` -- --verify` to inspect the existing file only. Both preview renders use a 50° downward view from the front right. The construction view is on the left in preview-states.png.

## Limitations

No required features were omitted. The optional roughness map was omitted.
