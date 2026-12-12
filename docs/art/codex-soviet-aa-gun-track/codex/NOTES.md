# Soviet AA Gun Track

The script builds one original, unmarked RTS vehicle in Blender 5.3.1. It has a broad welded turret, two parallel raised guns, a round grey dish on a folded arm and a smaller rectangular front housing. The hull carries two rows of sloped armour blocks, segmented skirts, rear grilles and two banded drums. Each track has 59 separate shoes, six recessed road wheels, a front idler and a toothed rear sprocket.

## Build and outputs

Run from this directory in a fresh Blender session. The script clears the starting objects and materials.

~~~sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_aa_gun_track.py
~~~

The script writes both files beside itself. Running it again replaces them.

- **aa-gun-track.glb** contains the root and four meshes, with Y up and the nose facing +Z. The script reads back the GLB header and JSON, checks the hierarchy, pivots, materials, triangle counts and transformed bounds, and enforces the 3 MB limit. A failed model check stops the build before rendering.
- **preview.png** is a 1024 × 512 Eevee contact sheet on sand. The left view looks down 50° from the front quarter. The right view looks across the vehicle from the side, 4° above horizontal to show ground contact. The script reuses this path for the two stills before saving the joined image. The preview rig is created after export.

## Scale and pivots

One Blender unit equals one tile. The expected overall dimensions are 2.50 long, 1.10 wide and approximately 0.952 high. The root sits halfway between the tracks at ground level, centred along their contact length. The rear drums reach glTF Z = −1.020 and the raised muzzle ends reach Z = +1.480. The forward overhang accounts for the offset between the footprint centre and the full model's bounding-box centre.

The pivot columns give **world coordinates** in each convention. Counts are calculated from the mesh definitions before the first Blender run.

| Node | Parent | Blender pivot (X, Y, Z) | glTF pivot (X, Y, Z) | Expected triangles |
| --- | --- | --- | --- | ---: |
| SovietAaGunTrack | None | (0, 0, 0) | (0, 0, 0) | 0 |
| Hull | SovietAaGunTrack | (0, 0, 0) | (0, 0, 0) | 3,588 |
| Tracks | SovietAaGunTrack | (0, 0, 0) | (0, 0, 0) | 6,600 |
| Turret | SovietAaGunTrack | (0, 0, 0.460) | (0, 0.460, 0) | 3,180 |
| Guns | Turret | (0, −0.426, 0.554) | (0, 0.554, 0.426) | 1,920 |
| **Total** | | | | **15,288** |

Both radar shapes, the side boxes, smoke tubes and antenna move with **Turret** about the vertical axis through the ring. **Guns** contains both guns at 19° in the mesh. Its local glTF translation from the ring is (0, 0.094, 0.426), with the trunnion along X. There are no animation clips.

## Materials

| Name | Use |
| --- | --- |
| Paint | Matte faded olive plates, hubs and covers |
| Dark | Tyres, belt backing, recesses and shadows inside slots |
| Metal | Worn steel, shoes, collars, dish and hardware |
| Canvas | Khaki webbing across the side boxes |
| Glass | Dull dark lenses and observation ports |
| TeamColor | Plain neutral grey (#838383) on the broad roof inserts, side panels and lid strips |

The script runs Smart UV Project on the four meshes together. A CPU colour bake adds sun fading, low khaki dust, dark wear along face outlines and rust trails from selected fasteners. The five weathered finishes share a single embedded 1024 × 1024 JPEG. TeamColor stays untextured for game tinting. If projection, baking or textured export fails, the script logs the reason and exports the same geometry with six flat colours. The model checks still run.
