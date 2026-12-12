# USA Guided Howitzer

This original RTS model has a low tracked chassis, a tall rear turret with a central door and twin stowage shelves, and a long tube elevated 10°. The muzzle has two open-sided baffles. Each track has 62 shoes, six road wheels, a front sprocket and a rear idler. The roof carries a remote mount, a hooded sight, olive stowage and an offset antenna.

## Build

Review the script, then run it from this folder with Blender 5.3.1.

~~~sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_guided_howitzer.py
~~~

The script starts from an empty scene and writes `guided-howitzer.glb` beside itself. It reads the exported JSON and binary data, checks the hierarchy, pivots, materials, image embedding, size and triangles, then renders `preview.png` with Eevee. The 1024 × 512 preview pairs a front three-quarter view from 50° above with a right-side view from 4° above the sand to show ground contact. Temporary bake and render files stay in a working directory inside this folder and are removed automatically.

## Geometry and pivots

One Blender unit equals one game tile. The front points along Blender −Y and glTF +Z. Coordinates below are in Blender world space at the starting pose. Triangle counts are calculated from the mesh sections before execution.

| Node | Parent | Pivot in tiles | Expected triangles |
| --- | --- | --- | ---: |
| UsaGuidedHowitzer | Scene | (0, 0, 0), centre of the track footprint at ground level | 0 |
| Hull | UsaGuidedHowitzer | (0, 0, 0), fixed body, skirts, folded travel lock and rear blade | 2,040 |
| Tracks | UsaGuidedHowitzer | (0, 0, 0), both tracks and all wheels | 8,000 |
| Turret | UsaGuidedHowitzer | (0, 0.236, 0.402), vertical axis through the ring | 2,976 |
| Gun | Turret | (0, −0.217, 0.536), transverse axis through the trunnion | 1,328 |
| **Total** | | | **14,344** |

The gun's local translation relative to the turret is (0, −0.453, 0.134) in Blender. Its starting rotation is −10° about local X. The barrel overhang leaves the root centred between the tracks.

Expected size is 2.600 long × 1.100 wide × 0.850 high. Expected glTF bounds run from (−0.550, 0, −0.900) to (0.550, 0.850, 1.700). The validator transforms indexed vertices into world space and checks each dimension within 0.01 tile. It enforces the 0.95 height ceiling, 8,000–18,000 triangles and a file size below 3,000,000 bytes. The actual counts, bounds and byte size print on success.

## Materials

| Name | Use |
| --- | --- |
| Paint | Matte desert tan with paler upper faces |
| Dark | Rubber, deep recesses and muzzle interiors |
| Metal | Worn steel on links, fittings and fasteners |
| Canvas | Olive-drab stowage and selected hardware |
| Glass | Dull, dark sight and periscope panes |
| TeamColor | Plain sRGB #808080 on the two roof panels and the side inserts |

The colour bake uses one shared UV layout and one packed 1024 × 1024 JPEG. Smart UV Project lays out the broad surfaces. Small details share colour ramps along the bottom of the atlas. The script shades the pixels by height and distance from exposed polygon edges. The roof inserts cover roughly 13% of the top silhouette and remain directly tintable with the side panels.

If baking or the textured export fails, the script logs the error, removes the texture links and UV layers, and retries with six flat colours. The same geometry checks apply to that export. The preview uses whichever finish passed validation.
