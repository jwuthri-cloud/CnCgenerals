# Soviet breakthrough tank

Original 2041 heavy tank for an overhead RTS. The asset uses one game tile per Blender unit. All measurements below come from a fresh Blender 5.3.1 import of the delivered GLB.

## Geometry

| Node | Parent | Triangles |
| --- | --- | ---: |
| SovietTank | World | 0 |
| Hull | SovietTank | 7,486 |
| Tracks | SovietTank | 7,112 |
| Turret | SovietTank | 5,980 |
| Gun | Turret | 1,318 |
| **Total** | | **21,896** |

The model measures **3.0000 long × 1.3100 wide × 0.8980 high**. The 2.250-tile hull body runs from −1.125 to +1.125 on Blender Y. The tracks measure 1.300 across. The two rear fuel drums reach +1.305. The cast roof is 0.738 high, the roof armour reaches 0.748 and the machine gun reaches 0.8980.

The Blender bounding box runs from **(-0.6550, -1.6950, 0.0000)** to **(0.6550, 1.3050, 0.8980)**. The glTF Y-up bounds run from **(-0.6550, 0.0000, -1.3050)** to **(0.6550, 0.8980, 1.6950)**. The root lies at (0, 0, 0), centered between the track belts at ground level. Each belt encloses seven road wheels, one rear sprocket, one front idler and three return rollers.

| Pivot | Blender world, Z up | glTF translation relative to parent, Y up |
| --- | --- | --- |
| Turret ring | (0.0000, 0.1050, 0.4650) | (0.0000, 0.4650, -0.1050) |
| Gun trunnion | (0.0000, -0.3570, 0.5940) | (0.0000, 0.1290, 0.4620) |

Forward is −Y in Blender and +Z in the GLB. Rotate Turret around its local glTF Y axis and elevate Gun around its local X axis.

## Surfaces and export

The six materials are `Paint`, `TeamColor`, `Metal`, `Dark`, `Wood` and `Glass`. The neutral grey `TeamColor` covers the turret shoulder plates, rear stowage lid and five skirt sections per flank. It accounts for **19.4%** of the top silhouette, measured with downward rays on a 0.008-tile grid. Multiply this material’s glTF base-colour factor by the team tint to preserve the baked surface detail.

Both maps share one UV layout across all four meshes. The 2048 × 2048 base-colour bake carries the panel seams, dark edge wear, oxide streaks, dust, engine-deck oil, and contact shading. The 1024 × 1024 map stores roughness in green and metalness in blue. Both are embedded JPEGs at quality 85.

**GLB size** is 1,999,220 bytes (1.91 MiB). The exported scene contains the five listed nodes and four meshes. The 50° front three-quarter preview uses a separate desert ground, lighting and camera created after export.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py` from this directory. The script builds the meshes, bakes both images, exports the GLB, renders the preview, then starts a fresh Blender process for re-import checks. To run the checks alone, append `-- --verify`.

## Limitations

The contact shading is baked in the forward-facing rest pose and stays fixed when the turret turns.
