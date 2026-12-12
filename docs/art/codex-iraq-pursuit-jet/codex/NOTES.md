# Iraq Pursuit Jet

The landed aircraft measures **1.800 long × 1.050 wide × 0.480 high** in tiles. Its `lengthTiles` value is **1.8**. The GLB contains **8,672 triangles** and occupies **1,002,108 bytes**.

## Geometry and pivots

One Blender unit equals one tile. The nose points along Blender −Y and glTF +Z. The root is on the ground below the mid-fuselage. The imported Blender XYZ bounds run from (-0.525, -0.940, 0.000) to (0.525, 0.860, 0.480). All three tyres touch Z = 0.

| Object | Parent | Blender XYZ origin | Triangles |
| --- | --- | --- | ---: |
| `IraqPursuitJet` | — | (0.000, 0.000, 0.000) | 0 |
| `Body` | IraqPursuitJet | (0.000, 0.000, 0.000) | 7,080 |
| `Gear` | Body | (0.000, 0.120, 0.166) | 1,592 |
| `Exhaust` | Body | (0.000, 0.860, 0.200) | 0 |

All nodes have zero rotation and unit scale. `Gear` contains the wheels, legs, braces and open doors. Its pivot lies on the common main-leg attachment axis. Hide the whole node in flight. Its glTF XYZ origin is (0, 0.166, −0.120). The empty `Exhaust` sits at the centre of the nozzle exit, glTF (0, 0.200, −0.860), with the rearward direction along glTF −Z.

## Paint and coverage

The two meshes use one shared UV layout and five materials called `Paint`, `TeamColor`, `Dark`, `Metal` and `Glass`. A single 2048 × 2048 sRGB JPEG at quality 88 contains the base colours, soft camouflage, seams, fasteners, vent streaks, edge wear, dust and soot. All five materials use the same texture index. Image bufferView 4 is embedded and has no URI. The skin and team panels use roughness 0.79. The canopy has a smoke tint and alpha blending.

**9.38%** of the aircraft area seen from directly above uses `TeamColor`. That includes the outer delta panels, fin and single band on the spine. A 1,250 × 1,600 orthographic depth test on the re-imported meshes counts only the nearest surface at each aircraft pixel. It excludes shadows and the ground. The light brown mask covers approximately **30.8%** of visible two-tone paint before the small grain perturbations.

## Rebuild and verification

Run in this directory with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --check
```

The build creates the model, bakes the atlas, exports, clears the scene and renders both previews from the re-imported GLB. The sun, sky, sand and camera exist only in the preview scene. The second command repeats the binary and import checks in a fresh process and writes these measurements. It checks the packed JPEG, node hierarchy, origins, dimensions, triangle counts, materials, UV layout and team coverage.

## Scope

The build uses the approved air arm’s atlas and material helpers with new airframe geometry and panel layouts. The four stores and closed air brake are static parts of `Body`. The landing gear switches visibility as a unit. There is no retraction animation. The optional roughness texture is omitted because each material uses a constant roughness. Both previews show the landed configuration. Flight checks with `Gear` hidden used a scale of 60 and 120 pixels per aircraft length. At 60 pixels the silhouette, canopy and grey tips carry most of the detail.
