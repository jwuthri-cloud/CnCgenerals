# Soviet Fighting Track

An original tracked infantry carrier for a desert RTS. The low, forward turret leaves the raised rear deck clear for two troop hatches. The hull has six road wheels per side, individual track shoes, skirt armour, side ports, paired rear doors, a strapped timber log and a canvas roll. The vehicle is unmarked and has no crew or passengers.

## Build

Run from this folder after reviewing the script. It clears the scene and replaces the two output files in the script's directory.

~~~sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_fighting_track.py
~~~

- `fighting-track.glb` contains one vehicle with four rigid meshes under one empty. It has no animation, lights or cameras.
- `preview.png` combines two Eevee views at 1024 × 512. The left view looks down 50° from the front quarter. The right view shows the profile with the front to the left.

## Scale and pivots

One Blender unit equals one game tile. The design is **2.400 long × 1.050 wide × about 0.830 high**, from muzzle to rear retaining bands and from the tread contact plane to the antenna tip. The root sits at the footprint centre on the ground. Forward is Blender −Y and glTF +Z. Up is Blender +Z and glTF +Y.

The table gives rest-pose pivots in **world coordinates**, in tiles. Triangle counts are construction estimates pending the first export.

| Node | Parent | Blender XYZ | glTF XYZ | Expected triangles |
|---|---|---|---|---:|
| `SovietFightingTrack` | Scene | (0, 0, 0) | (0, 0, 0) | 0 |
| `Hull` | `SovietFightingTrack` | (0, 0, 0) | (0, 0, 0) | 5,068 |
| `Tracks` | `SovietFightingTrack` | (0, 0, 0) | (0, 0, 0) | 7,632 |
| `Turret` | `SovietFightingTrack` | (0, −0.255, 0.510) | (0, 0.510, 0.255) | 1,772 |
| `Gun` | `Turret` | (0, −0.517, 0.637) | (0, 0.637, 0.517) | 604 |
| **Total** | | | | **15,076** |

`Turret` turns about the vertical ring axis. `Gun` pitches around local X at the trunnion, with the coaxial detail attached. Its translation relative to `Turret` is (0, −0.262, 0.127) in Blender and (0, 0.127, 0.262) in glTF.

## Materials

| Name | Use |
|---|---|
| `Paint` | Faded olive armour, hatches and wheel centres |
| `Dark` | Rubber, seams, recesses and grille backing |
| `Metal` | Worn steel, track shoes, fittings and barrel |
| `Canvas` | Khaki bundle and weathered timber |
| `Glass` | Dull lenses, vision blocks and sight windows |
| `TeamColor` | Uniform sRGB #808080 on the turret cheeks and lids, troop hatches and upper side panels |

The script uses Smart UV Project on the larger surfaces across all four meshes. It bakes height-dependent dust, sun fading, dark edge wear and rust runs into one shared 1024 × 1024 base-colour atlas. Small fittings sample colour swatches along its edge. `Glass` and `TeamColor` stay untextured. If the bake or JPEG embedding fails, the script logs the error and retries with six flat materials.

## Verification

The script reads the GLB header, JSON and binary data before rendering. It checks the hierarchy, pivots, material assignments, triangle counts, forward direction, ground contact, dimensions within 0.01 tile and a file size below 3 MB. It samples the uppermost exported triangles from directly above to check 12–18% team-colour coverage. The textured path also checks the embedded JPEG dimensions. The console reports the measured bounds, counts, coverage and file size.

The script has not been run before review. No measured export or render results are available yet.
