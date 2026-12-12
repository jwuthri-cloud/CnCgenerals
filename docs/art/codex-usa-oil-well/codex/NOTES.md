# USA Oil Well

An original expeditionary pump station built in Blender 5.3.1. The single GLB contains the working station and both alternate states.

## Verified export

| Measurement | Result |
| --- | --- |
| GLB file size | 3,757,564 bytes (3.76 MB) |
| Footprint, all three states | 2.000 × 2.000 tiles |
| Height in service | 1.566 tiles to the whip |
| Height under construction | 1.042 tiles |
| Height after destruction | 0.267866 tiles |
| Working station | 8,998 triangles |
| All states combined | 11,776 triangles |

One Blender unit equals one tile. The root is at the center of the ground plane. Blender bounds run from `(-1, -1, 0)` to `(1, 1, 1.566)`. In the Y-up GLB they run from `(-1, 0, -1)` to `(1, 1.566, 1)`. The wellhead and approach face Blender −Y, which exports as glTF +Z.

## Nodes and material assignments

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| `OilWell` | Scene root | 0 | Empty |
| `Base` | `OilWell` | 6,372 | Paint, Dark, Metal, Olive, Glass, TeamColor |
| `Beam` | `OilWell` | 1,692 | Paint, TeamColor, Dark, Metal |
| `Crank` | `OilWell` | 608 | Paint, Dark, Metal |
| `Masts` | `OilWell` | 326 | Dark, Paint, Glass, Metal, TeamColor |
| `Scaffold` | `OilWell` | 1,412 | Paint, Dark, Metal, TeamColor |
| `Rubble` | `OilWell` | 1,366 | Paint, Dark, Metal, Olive |

**Visibility** — Show `Base`, `Beam`, `Crank` and `Masts` together for the working station. Show only `Scaffold` during construction or only `Rubble` after destruction. Each alternate mesh has its own pad. A generic viewer may show all states together until the game sets visibility.

## Motion

| Node | Blender pivot (X, Y, Z) | glTF pivot (X, Y, Z) |
| --- | --- | --- |
| `Beam` | (−0.115, −0.260, 1.128) | (−0.115, 1.128, 0.260) |
| `Crank` | (0.447, −0.260, 0.495) | (0.447, 0.495, 0.260) |

Both shafts run along Blender Y, corresponding to glTF −Z for the same positive rotation. The beam starts 3° above horizontal at the horsehead. A side-view linkage calculation sampled every 0.25° of crank travel gives a beam pitch of −12.55° to +15.02° from horizontal and a peak height of 1.5645 tiles rounded up. The antenna remains the highest point.

**Rig limitation** — The pitmans belong to `Beam`. The straight bridle runs and polished rod belong to `Base`. Their connections align in the supplied pose. Independent rigid rotations cannot keep the pitmans on the crank pins or translate the rod through a complete stroke. The asset contains no animation, constraints, cameras or lights.

## Surface bake and previews

All six materials share one UV layout and three embedded images. The script evaluates paint, wear, dust, concrete joints, oil, cage fabric and gravel directly in the UV atlas. Oil darkens the pad and lowers its roughness. No flat-color fallback was needed.

| Image | Format | Use |
| --- | --- | --- |
| `Station_Albedo` | 2048 × 2048 JPEG | sRGB base color |
| `Station_RoughnessMetallic` | 1024 × 1024 JPEG | Roughness in green and metallic in blue |
| `Station_Normal` | 1024 × 1024 PNG | Tangent-space surface relief |

`TeamColor` uses an sRGB #9A9A9A tint on the tank lid and rim, beam panels and telemetry cover. A 480 × 480 overhead ray test on the working station measured 9.95% coverage of the visible footprint.

Both previews render the imported GLB with a 50° downward orthographic camera and warm direct sunlight. The sand outside the footprint is part of the preview scene. The construction state is on the left in `preview-states.png`.

## Rebuild and check

Run these commands in this folder. The second starts a fresh Blender process, imports the binary, prints the hierarchy, materials, bounds and counts, and checks the texture set, tint, coverage and motion envelope.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_oil-well.py
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 --python build_oil-well.py -- --verify
```

