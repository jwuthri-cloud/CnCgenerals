# Soviet Heavy Gunship

Blender 5.3.1 · 1 tile per unit · binary glTF 2.0

The length runs from the forward ends of the barrels to the aft tips of the twin fins. The width includes all six blades at rest, with one pointing aft along the boom. The wheels touch the ground at Z = 0.

A fresh Blender import confirmed the dimensions and node hierarchy. The imported triangle count matches the GLB index buffers.

| Measurement | Result |
| --- | --- |
| Total triangles | 9,766 |
| File size | 1,457,136 bytes (1.457 MB) |
| Blender minimum XYZ | (-0.9530, -1.1760, 0.0000) |
| Blender maximum XYZ | (0.9530, 1.2240, 0.7500) |
| Width × length × height | 1.9060 × 2.4000 × 0.7500 tiles |
| lengthTiles | 2.4 |
| Main rotor swept diameter | 2.1498 tiles |
| Width across sponsons | 0.7539 tiles |
| Visible TeamColor area from above | 10.48% |

## Rig

World positions and parent offsets below use Blender coordinates. The root empty sits on the ground under the main mast. The nose points along −Y. In the exported file, (x, y, z) becomes (x, z, −y), the nose faces +Z and the vertical spin axes become Y. Starboard is −X for a crew facing Blender −Y. Every local rest rotation is zero and every scale is one.

| Object | Parent | Triangles | World origin | Local offset | Axis |
| --- | --- | ---: | --- | --- | --- |
| SovietHeavyGunship | — | 0 | (0.0000, 0.0000, 0.0000) | (0.0000, 0.0000, 0.0000) | — |
| Body | SovietHeavyGunship | 7,008 | (0.0000, 0.0000, 0.0000) | (0.0000, 0.0000, 0.0000) | — |
| Rotor | Body | 1,734 | (0.0000, 0.0000, 0.7030) | (0.0000, 0.0000, 0.7030) | Z |
| TailRotor | Body | 216 | (-0.1040, 1.0620, 0.4870) | (-0.1040, 1.0620, 0.4870) | X |
| Turret | Body | 248 | (0.0000, -0.8540, 0.2160) | (0.0000, -0.8540, 0.2160) | Z |
| Gun | Turret | 560 | (0.0000, -0.8920, 0.1600) | (0.0000, -0.0380, -0.0560) | X |

Body includes all fixed parts. Rotor carries the hub and six blades. TailRotor carries four blades. Gun inherits the chin swivel and pitches on its own lateral axis.

## Surfaces

Paint, Dark, Metal, Glass and TeamColor share one UV layout and a single 2,048 × 2,048 sRGB base-colour JPEG at quality 88. The JPEG occupies 798,715 bytes in bufferView 4. All five materials reference texture 0. The GLB contains no image URI. The script bakes the painted detail directly into the UV islands, including short-range occlusion, sun fade, seams, fasteners, wear, rust, soot, oil and dust. Each material uses a constant roughness. No optional roughness map was used.

A 1,700 × 1,700 orthographic depth test of the imported triangles counts the nearest visible material at each aircraft pixel. The calculation includes both rotors and excludes terrain and shadows. The neutral grey tint material covers the two sponson tops, both filter lids and the two tail fins.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The ground, sun and orthographic camera are created only for the PNGs. The GLB has no cameras, lights or animation. For the independent import test, run the same command with ` -- --check` appended.

## Scope

The approved aircraft supplied the paint swatches, surface bake and preview lighting. The airframe and moving parts use new geometry. This exterior game model uses opaque dark glazing and omits the cabin interior. The fine rivet rows and panel wear are baked. The larger fasteners, hinges and grab handles use geometry. The texture bake succeeded and all required export checks passed.
