# Paris block interior · roof fill

`roof-fill.glb` was re-imported into a fresh Blender 5.3.1 process. All figures below come from this file.

| Object | Parent | Triangles |
| --- | --- | ---: |
| `Paris_RoofFill` | None, root empty | 0 |
| `Roofs` | `Paris_RoofFill` | 420 |
| `Chimneys` | `Paris_RoofFill` | 957 |
| `Debris` | `Paris_RoofFill` | 114 |
| **Total** | | **1,491** |

- File size is **303,076 bytes** (296.0 KiB).
- Blender bounds in tiles are X [−1, 1], Y [−1, 1], Z [0, 2.794]. The root is at street level at (0, 0, 0) with identity rotation and unit scale. Export uses glTF +Y up.
- Each of the four 2.00 × 0.20 edge strips measures 0.400 square tiles of horizontal Zinc at Z = 2.40, including its corners. The walls run down to Z = 0. All higher geometry stays within the inner 1.60 × 1.60 square.
- Materials are Dark, Iron, Stone, Zinc. All four use the same UV set and one 1024 × 1024 sRGB JPEG at quality 88. The GLB has one image in a binary bufferView with no URI. Roughness is 0.86–0.93 and metallic is zero. There are no other maps, lights, cameras or animation in the GLB.

The 0.46 × 0.46 court ends at Z = 1.00. A pitched roof, a lean-to and a flat stairwell roof surround it. Five stacks include one broken stack on the scorched roof. Seven fallen brick and capstone fragments and a dislodged clay pot are grouped under `Debris`.

## Scope and limitations

There is no street elevation by design. The standing seams, court windows and missing glass are painted on opaque surfaces to save triangles. The shaft, roof slopes, lantern bars, flared pots and stepped break are modeled. Each pot has a dark disk within its rim. The ground and overcast lighting appear only in the preview.

Rebuild in this directory with `/opt/homebrew/bin/blender -b --factory-startup --python build_roof_fill.py`. The script launches a second background Blender to check the exported file and render the imported meshes.
