# China Drone Hangar

Four barrel vaults span a low corrugated hall. Glazed channels drain between the bays. A projecting control cabin overlooks the apron. The travelling portal is parked above the first of five empty cradles.

## Verified export

Blender 5.3.1 re-imported `drone-hangar.glb` into an empty scene in a separate process. The mesh triangle counts agree with the GLB index counts.

- **15,587 triangles** across all states, including 11,738 in the finished building.
- **2,081,472 bytes** (1.99 MiB).
- Bounds in Blender run from (-1.500, -1.500, 0.000) to (1.500, 1.500, 1.792). Dimensions are (3.000, 3.000, 1.792) tiles.
- The foundation is 3 × 3 × 0.04 tiles. The vault crowns are at 1.041 tiles. Rubble reaches 0.411 tiles.
- The ground-centred root faces Blender −Y, exported as glTF +Z with +Y up.
- Six materials share the HQ finish. Dark hardware uses Steel. The curved sheets have deeper edge grime, sand accumulation in the valleys and rust runoff.
- TeamColor covers 9.0% of the complete footprint viewed from above, measured on a 300 × 300 grid. It covers the third roof bay from the left and panels on the crane.
- A single 2048 × 2048 sRGB base-colour JPEG at quality 88 uses one UV layout. Image buffer view 4 contains the JPEG with no URI. Roughness uses material constants.
- The GLB has no cameras, lights, desert staging or animation.

The travel check sampled 45 crane positions at 0.05-tile intervals from Pad1 to Pad5. Only the rail heads met the crane. All triangles have nonzero area in the mesh and on the UV atlas.

## Scene hierarchy

Both alternate states are visible on export. Hide Scaffold and Rubble for the finished building. To display either alternate state, show only that mesh under the root.

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| ChinaDroneHangar | — | 0 | — |
| Crane | ChinaDroneHangar | 2,216 | Paint, Steel, TeamColor |
| Hall | ChinaDroneHangar | 2,160 | Concrete, Glass, Paint, Steel |
| Hall_Apron | ChinaDroneHangar | 2,572 | Concrete, Steel |
| Hall_Roof | ChinaDroneHangar | 3,300 | Glass, Paint, Roof, Steel, TeamColor |
| Hall_Service | ChinaDroneHangar | 1,490 | Concrete, Glass, Paint, Steel |
| Pad1 | ChinaDroneHangar | 0 | — |
| Pad2 | ChinaDroneHangar | 0 | — |
| Pad3 | ChinaDroneHangar | 0 | — |
| Pad4 | ChinaDroneHangar | 0 | — |
| Pad5 | ChinaDroneHangar | 0 | — |
| Rubble | ChinaDroneHangar | 1,897 | Concrete, Paint, Roof, Steel, TeamColor |
| Scaffold | ChinaDroneHangar | 1,952 | Concrete, Paint, Steel |

## Pivots and sockets

All positions are in tiles. Crane travels along X. Its origin is centred between the legs at ground height. The fixed rails are in Hall_Apron. Pad1 through Pad5 are unrotated ground-level empties ordered from left to right as seen from the front.

| Object | Blender XYZ | glTF XYZ |
|---|---|---|
| ChinaDroneHangar | (0.000, 0.000, 0.000) | (0.000, 0.000, 0.000) |
| Crane | (-1.100, -0.840, 0.000) | (-1.100, 0.000, 0.840) |
| Pad1 | (-1.100, -0.910, 0.000) | (-1.100, 0.000, 0.910) |
| Pad2 | (-0.550, -0.910, 0.000) | (-0.550, 0.000, 0.910) |
| Pad3 | (0.000, -0.910, 0.000) | (0.000, 0.000, 0.910) |
| Pad4 | (0.550, -0.910, 0.000) | (0.550, 0.000, 0.910) |
| Pad5 | (1.100, -0.910, 0.000) | (1.100, 0.000, 0.910) |

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build.py`

The script bakes the atlas, exports the GLB, verifies it in a second factory-startup Blender process and renders both PNGs. Both use a 50° elevation and the same bearing. The states preview shows construction on the left and demolition on the right.

All required elements were built and verified.
