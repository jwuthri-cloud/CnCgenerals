# Soviet Assault Helicopter

Blender 5.3.1 · 1 tile per unit · binary glTF 2.0

The exported model was imported into an empty scene. The triangle count was checked against the GLB index buffers. The dimensions include the blades in their rest position.

| Measurement | Result |
| --- | --- |
| Total triangles | 9,740 |
| File size | 1,390,180 bytes (1.390 MB) |
| Blender minimum XYZ | (-0.9399, -0.8148, 0.0000) |
| Blender maximum XYZ | (0.9328, 1.3852, 0.6500) |
| Width × length × height | 1.8727 × 2.2000 × 0.6500 tiles |
| Nominal lengthTiles | 2.2 |
| Main rotor swept diameter | 1.9485 tiles |
| Stub wing span including pods | 0.9599 tiles |
| Armoured cab width | 0.4588 tiles |
| Visible TeamColor area | 11.68% |

## Rig

World positions and parent offsets below use Blender coordinates. The root empty sits on the ground under the main mast. The nose points along −Y. In the exported file, (x, y, z) becomes (x, z, −y), the nose faces +Z and the vertical spin axes become Y. Starboard is −X for a crew facing Blender −Y. Every local rest rotation is zero and every scale is one.

| Object | Parent | Triangles | World origin | Local offset | Axis |
| --- | --- | ---: | --- | --- | --- |
| SovietAssaultHelicopter | — | 0 | (0.0000, 0.0000, 0.0000) | (0.0000, 0.0000, 0.0000) | — |
| Body | SovietAssaultHelicopter | 7,710 | (0.0000, 0.0000, 0.0000) | (0.0000, 0.0000, 0.0000) | — |
| Rotor | Body | 1,524 | (0.0000, 0.0000, 0.6110) | (0.0000, 0.0000, 0.6110) | Z |
| TailRotor | Body | 176 | (-0.0630, 1.2362, 0.4660) | (-0.0630, 1.2362, 0.4660) | X |
| Turret | Body | 188 | (0.0000, -0.6730, 0.1730) | (0.0000, -0.6730, 0.1730) | Z |
| Gun | Turret | 142 | (0.0000, -0.7050, 0.1470) | (0.0000, -0.0320, -0.0260) | X |

The Body carries the fixed structure. Rotor includes the hub and five blades with one pointing aft. TailRotor has three blades. Gun inherits the chin swivel and pitches on its own lateral axis.

## Surfaces

Paint, Dark, Metal, Glass and TeamColor share one UV layout and a single 2,048 × 2,048 sRGB base-colour JPEG at quality 88. The JPEG occupies 742,878 bytes in bufferView 4. The GLB contains no image URI. The script bakes the painted detail directly into the UV islands, including short-range occlusion, sun fade, seams, fasteners, wear, rust, soot, oil and dust. Each material uses a constant roughness. No optional roughness map was used.

A 1,700 × 1,700 orthographic depth test of the imported triangles counts the nearest visible material at each aircraft pixel. The calculation includes both rotors and excludes terrain and shadows. The neutral grey tint material covers the two wing panels, the two intake lids and the fin band.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The ground, sun and orthographic camera are created only for the PNGs. The GLB has no cameras, lights or animation. For the independent import test, run the same command with ` -- --check` appended.

The model is an exterior game asset. The dark glazing is opaque and the interior is not modelled. The small rivet rows and panel wear are baked to keep the asset within budget.

## Preview review

The front three-quarter view looks down 50° from the crew's right. The second image is a straight overhead orthographic view. I compared it with both supplied references and reviewed reductions to approximately 120, 90 and 60 pixels in aircraft length. The wide, split windscreen, five-blade outline and paired wing panels remain visible. At the smallest scale the pod pairs read as blocks, and the tail rotor appears edge-on from directly overhead.

The final GLB also passed an independent check of the position, normal, UV and index data. All triangles had nonzero geometric and UV area. All UV coordinates fell inside the shared atlas.
