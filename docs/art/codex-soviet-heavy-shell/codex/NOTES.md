# Heavy shell

`build_heavy_shell.py` builds an original, unmarked RTS projectile with a long
curved nose, a small steel cap, a cylindrical body, a raised copper band and
a tapered tail ending in a flat steel base.

The shell is **0.6 game tiles long** and **0.1333 tiles wide** at the band,
giving a 4.5 to 1 length-to-width ratio. One Blender unit equals one tile.
The origin sits halfway between the two ends on the centerline. The nose
points along Blender −Y, which becomes +Z in the Y-up glTF export.

## Export

`heavy-shell.glb` contains one root empty named `HeavyShell` and one child
mesh object named `Body`. The expected count is **1,856 triangles**.
The 29 rings form 28 strips of 32 quads, giving 1,792 triangles. The two
flat end disks add 32 triangles each. The script checks the exported
index counts before rendering.

| Material | Use | sRGB | Metallic | Roughness |
| --- | --- | --- | ---: | ---: |
| `Paint` | Body, nose and tapered tail | #4E5245 | 0.10 | 0.71 |
| `Dark` | Fuze cap and base | #303538 | 0.58 | 0.56 |
| `Copper` | Raised rear band | #8A5A3C | 0.64 | 0.58 |

## Running the script

Run from this folder with Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_heavy_shell.py
```

Both outputs go beside the script. After export, Eevee renders
`preview.png` at 1024 × 512 on a sandy background under warm sunlight.
The upper view shows the side profile. The lower view looks down from
50° above and slightly toward the base. The two linked preview copies,
camera and lights are created after export and stay out of the GLB.
