# Soviet Salvo Track

An original, unmarked tracked vehicle for a desert RTS. The low rear deck
leaves room for a rectangular pack of 24 recessed tubes in four rows of six.
The pack rises 18° towards the cab. Four transverse frames, a circular mount
and paired hydraulic rams support its silhouette. The cab has shuttered glass
and two rows of armour tiles. The stern carries two drums, a strapped log
and a pair of raised spades.

## Geometry and pivots

One Blender unit equals one tile. The front points along Blender −Y and
glTF +Z. The expected footprint is 2.70 tiles long by 1.10 wide, centred on
the root, with the bottom shoes at ground level. The calculated height is
approximately 0.955 tiles at the forward frame.

| GLB node | Contents | Blender pivot (X, Y, Z) | Expected triangles |
| --- | --- | --- | ---: |
| `SovietSalvoTrack` | Empty root at ground centre | (0, 0, 0) | 0 |
| `Hull` | Chassis, cab, skirts, antenna, drums, log and spades | (0, 0, 0) | 3,606 |
| `Tracks` | Both belts, shoes, seven road wheels per side, front sprockets and rear idlers | (0, 0, 0) | 6,120 |
| `Turret` | Turntable, cradle, rams, frame and tube pack | (0, 0.310, 0.286) | 6,520 |
| **Total** | | | **16,246** |

All three meshes are direct children of the empty. The turret pivot is at
the top of the turntable, at (0, 0.286, −0.310) in glTF. Rotate the whole
`Turret` around its local glTF Y axis. The elevation is fixed in the mesh.

## Materials

| Name | Use |
| --- | --- |
| `Paint` | Matte olive armour, wheel centres and sun-faded covers |
| `Dark` | Tube interiors, rubber, grille recesses and track backing |
| `Metal` | Worn steel rims, shoes, pins, hinges and straps |
| `Canvas` | Warm brown surface and cut ends of the log |
| `Glass` | Dull blue-black view ports and protected lamp lenses |
| `TeamColor` | Neutral mid-grey cab roof and wraparound panels on the pack |

The roof panel and shoulder strips together cover roughly 15% of the plan
view. The game can tint `TeamColor` independently. The other five materials
share one packed 1024 × 1024 base-colour JPEG. The script uses Smart UV
Project on large faces and reserves a strip of the same atlas for small
fittings. It bakes dust, sun fading, dark edge wear and rust below fasteners
on the CPU. A failed bake or textured export triggers a flat-colour retry.

## First run

The counts and dimensions above are calculated from the construction.
Blender has not been run. After review, run this command from this folder.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_salvo_track.py
```

The script writes `salvo-track.glb` beside itself, reads its JSON chunk and
checks the hierarchy, pivots, material assignments, embedded image when
present, triangle counts, transformed bounds and file size. The size tolerance
is 0.01 tiles and the file must be smaller than 3,000,000 bytes. A failed
final check raises an exception before the preview stage.

After validation, Eevee renders `preview.png` at 1024 × 512. The left view
looks down 50° from the front quarter. The right view is a level side
elevation. The sand, sun and camera exist only in the preview scene.
Temporary image files are created and removed in this folder.
