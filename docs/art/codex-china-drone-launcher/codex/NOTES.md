# China Drone Launcher

`build_drone_launcher.py` creates one original, static RTS vehicle. The armoured cab sits ahead of two closely spaced front axles. Two rear axles carry a raised box with six closed rectangular caps in two rows of three. The box pitches up 28° toward the cab. The fixed equipment includes a small dish, a vented generator, four stowed legs, lockers and a strapped canvas roll.

## Scale and pivots

One Blender unit equals one tile. The target footprint is 2.20 tiles long and 0.90 wide. The highest point is 0.95 above the tyre contact plane. The nose points along Blender −Y and glTF +Z.

| Node | Contents | Blender pivot (X, Y, Z) | glTF pivot (X, Y, Z) |
| --- | --- | --- | --- |
| `ChinaDroneLauncher` | Empty root at ground centre | (0, 0, 0) | (0, 0, 0) |
| `Hull` | Cab, chassis, bed and fixed equipment | (0, 0, 0) | (0, 0, 0) |
| `Wheels` | All eight tyres, treads, rims and hubs | (0, 0, 0) | (0, 0, 0) |
| `Turret` | Turntable, supports and canister box | (0, 0.371, 0.439) | (0, 0.439, −0.371) |

The three mesh nodes are direct children of the root. The turret pivot lies at the top centre of the turntable. Its vertical axis is Blender Z and glTF Y. The 28° pitch is built into the mesh.

## Geometry and finishes

The expected total is **11,186 triangles** from the scripted profiles. The first run measures each Blender mesh and checks its count against the exported primitives.

| Material | Use |
| --- | --- |
| `Paint` | Matte sand-grey body, dark olive and brown angular camouflage |
| `Dark` | Tyres, recessed caps, seals and shadowed recesses |
| `Metal` | Worn steel rims, trim, steps and fittings |
| `Canvas` | Rear cargo roll |
| `Glass` | Dull smoked glazing and mirrors |
| `TeamColor` | Neutral mid-grey panels on the cab roof, doors and box sides for runtime tinting |

The CPU bake projects the painted surfaces together with Smart UV Project. It targets 40% camouflage coverage on those surfaces, darkens panel edges and adds low dust. Narrow strips in the same 1024 × 1024 JPEG carry the dust gradients for rubber and steel. If the bake or textured export fails, the script logs the exception and retries with flat colours. That fallback omits camouflage, dust and edge wear.

## Review and run

Run in Blender 5.3.1 from this folder. The script resets Blender to an empty scene.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_drone_launcher.py
```

The script writes `drone-launcher.glb` beside itself and reads its JSON chunk to check hierarchy, pivots, materials, triangle counts and transformed bounds. It enforces a 0.01-tile size tolerance and a file size below 3,000,000 bytes. Only after validation does it create the preview set and render `preview.png` at 1024 × 512. The left view looks down 50° from the front quarter. The right view is a level side elevation. Temporary JPEG and EXR files are removed after use.

The script has had a static review only. The exported counts, texture, dimensions, file size and preview await the first Blender run.
