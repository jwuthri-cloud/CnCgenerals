# USA cargo hauler

Original unarmed 8×8 ore hauler, built and verified with Blender 5.3.1. Units are game tiles.

## Export measurements

| Measurement | Value |
| --- | --- |
| Exported triangles | 15,805 |
| Length, bumper to tail | 3.0000 |
| Width over tyres | 1.1990 |
| Width over mirrors | 1.3020 |
| Cab roof, below hatch | 1.0140 |
| Container rim, including tint inserts | 1.0520 |
| Overall height, including whip | 1.2264 |
| Lowest tyre point | 0.0000 |
| GLB file size | 2,185,288 bytes (2.185 MB) |
| Visible top area using TeamColor | 8.6% |

The re-imported Blender bounding box runs from `(-0.6510, -1.5000, 0.0000)` to `(0.6510, 1.5000, 1.2264)` in XYZ order. The root lies at the ground centre of the footprint. The cab faces Blender −Y, which exports as glTF +Z.

## Nodes and material assignments

| Node | Parent | Triangles | Assigned materials |
| --- | --- | ---: | --- |
| Harvester | — | 0 | — |
| Body | Harvester | 5,223 | Dark, Metal, Olive, Paint, TeamColor |
| Wheels | Harvester | 6,176 | Dark, Paint |
| Bin | Harvester | 1,002 | Dark, Metal, Olive, TeamColor |
| Load | Bin | 1,874 | Ore |
| Scoop | Harvester | 1,530 | Dark, Metal, Paint |

The rear tipping hinge is at Blender XYZ `(0.0000, 1.3210, 0.5240)`, or glTF XYZ `(0.0000, 0.5240, -1.3210)`. Rotation around local −X raises the front. A 35° test tip in the re-import left the hinge fixed and carried the load upwards. Hide `Load` to expose the empty bin. The crane's slew pivot is at Blender XYZ `(0.3146, -0.3223, 0.5430)`.

## Surfaces and preview

All six materials use one non-overlapping UV atlas. The GLB embeds a 2048 × 2048 sRGB base colour JPEG, a 1024 × 1024 roughness/metallic map (green/blue channels) and a 2048 × 2048 tangent-space normal map. The bake includes paint chips, panel seams, local contact grime, dust, mud on the tyre shoulders and mineral grain. The neutral hatch and three rim inserts carry the team tint. Dark includes the laminated glass and lamp lenses through their own atlas regions.

The preview uses an orthographic camera pitched 50° down and a hard warm sun over sandy hardpan. The render set is excluded from the export. The eight road wheels form one mesh. The spare belongs to Body.

## Scope

The crane, grab, tailgate and hydraulic hardware are modelled in travel position. Bin tipping and crane slewing use the exported pivots. Individual boom joints, the tailgate and piston extension have no separate animation controls.

## Rebuild

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_hauler.py
```

The build launches a fresh headless Blender process to re-import the finished GLB, print measurements and write these notes.
