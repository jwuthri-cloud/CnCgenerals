# USA Attack Helicopter

Built in Blender 5.3.1. The GLB contains one aircraft, 9,106 triangles and five materials. File size is 1,413,508 bytes (1.414 MB).

## Dimensions and rest pose

One Blender unit is one game tile. The ground pivot is under the mast at (0, 0, 0). The nose is along Blender −Y, exported as glTF +Z with +Y up. To convert a position below into glTF, use (x, z, −y).

- Blender bounds run from (-0.84374, -0.73600, 0.00000) to (0.83076, 1.26400, 0.60100). Dimensions along X, Y and Z are (1.67450, 2.00000, 0.60100) tiles.
- Nose to aft tail rotor is 2.00000 tiles. The longest horizontal extent gives `lengthTiles = 2.0`.
- Main rotor sweep is 1.74988 tiles across, measured as twice the maximum horizontal radius. One blade rests over the tail. Five blades give a smaller static bounding box than the full sweep.
- The body measures 0.31336 across the engine deck. Span including tip fairings is 0.75204. Ground to hub cap is 0.60100.
- The skids touch the ground. The tail rotor is on the pilot’s right (Blender −X). The main rotor and turret have vertical pivot axes. The tail rotor and gun pivot about their local X axes. Every node has identity rotation and unit scale.

## Imported hierarchy and pivots

All coordinates are Blender XYZ in tiles. Local offsets are relative to the parent.

| Object | Parent | Triangles | World origin | Local offset | Materials |
|---|---|---:|---|---|---|
| UsaAttackHelicopter | — | 0 | (0.00000, 0.00000, 0.00000) | (0.00000, 0.00000, 0.00000) | — |
| Body | UsaAttackHelicopter | 7026 | (0.00000, 0.00000, 0.00000) | (0.00000, 0.00000, 0.00000) | Paint, Metal, Dark, Glass, TeamColor |
| Rotor | Body | 1352 | (0.00000, 0.00000, 0.56000) | (0.00000, 0.00000, 0.56000) | Metal, Dark, Paint |
| TailRotor | Body | 304 | (-0.05500, 1.12000, 0.38500) | (-0.05500, 1.12000, 0.38500) | Metal, Paint |
| Turret | Body | 232 | (0.00000, -0.56200, 0.15400) | (0.00000, -0.56200, 0.15400) | Metal, Paint |
| Gun | Turret | 192 | (0.00000, -0.57500, 0.10500) | (0.00000, -0.01300, -0.04900) | Dark, Metal |

## Surface and export checks

The single UV map uses one 2048 × 2048 sRGB base-colour JPEG at quality 88. The procedural bake includes the tan and olive finishes, panel gaps, fasteners, dark abrasion, exhaust deposits, dirt and oil traces. Roughness and metallic values are constants per material. The image occupies 822,569 bytes in bufferView 4 with no URI. All five materials share it.

The visible **TeamColor** area is **9.01%** (31,791 of 352,972 covered samples). This is a vertical orthographic depth test at 720 samples per tile on the imported triangles with the rotors at rest. It excludes the background, counts overlapping surfaces once and includes the rotors in the denominator. Grey panels cover the stub wings, the paired cowling doors and part of the fin.

The file contains no cameras, lights or animation. The sun, ground and cameras are added only for the two preview renders, after re-importing the GLB. Glass is opaque with a smoky reflective finish. Seats are indicated by the stepped canopy. Pod openings and the chin assembly are exterior game geometry only. There is no separate roughness map. No fallback materials were needed.

## Reproduction

Run these commands in this directory. The second command verifies the raw binary container and performs a new import in a separate factory-startup session. It refreshes this report.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python-exit-code 1 --python build.py -- check
```
