# Paris street trees · Kit 3

One unit equals one game tile. The glTF files use Y up and +Z forward. Both standing trees pivot at the centre of the trunk foot. All three roots sit at the origin, with the lowest vertex at ground level.

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_trees.py` in this directory to rebuild the three GLBs, check the files, render the preview and refresh these measurements.

## plane-tree.glb

1,376 triangles of 1,500 allowed · 290 leaf cards · 445,424 bytes

The footprint and height (X × Z × Y) measure **1.4000 × 1.4000 × 1.8000** tiles. The glTF bounds (X, Y, Z) run from `(-0.7000, 0.0000, -0.7000)` to `(0.7000, 1.8000, 0.7000)`.

Six groups of crossed leaf cards surround five boughs and a central leader. The grate measures 0.306 × 0.306 × 0.010 tiles.

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| `Paris_PlaneTree` | — | — | — |
| `Paris_PlaneTree_Grate` | `Paris_PlaneTree` | 20 | Iron |
| `Paris_PlaneTree_Leaves` | `Paris_PlaneTree` | 580 | Leaves |
| `Paris_PlaneTree_Timber` | `Paris_PlaneTree` | 776 | Bark |

## plane-tree-bare.glb

971 triangles of 1,000 allowed · 0 leaf cards · 469,332 bytes

The footprint and height (X × Z × Y) measure **1.0645 × 0.8295 × 1.5031** tiles. The glTF bounds (X, Y, Z) run from `(-0.5139, 0.0000, -0.5032)` to `(0.5506, 1.5031, 0.3264)`.

Five primary limbs remain. Two limbs and the central leader have splintered ends. All foliage is stripped. The trunk foot and grate match the healthy tree.

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| `Paris_PlaneTreeBare` | — | — | — |
| `Paris_PlaneTreeBare_Grate` | `Paris_PlaneTreeBare` | 20 | Iron |
| `Paris_PlaneTreeBare_Timber` | `Paris_PlaneTreeBare` | 951 | Bark, Wood |

## plane-tree-fallen.glb

1,126 triangles of 1,200 allowed · 176 leaf cards · 520,600 bytes

The footprint and height (X × Z × Y) measure **2.0000 × 0.8800 × 0.5290** tiles. The glTF bounds (X, Y, Z) run from `(-1.0000, 0.0000, -0.4400)` to `(1.0000, 0.5290, 0.4400)`.

The short stump and sheared butt are at −X. The four flattened groups of green and browned leaves point toward +X. The pivot sits under the centre of the full footprint.

| Object | Parent | Triangles | Materials |
|---|---|---:|---|
| `Paris_PlaneTreeFallen` | — | — | — |
| `Paris_PlaneTreeFallen_Leaves` | `Paris_PlaneTreeFallen` | 352 | Leaves |
| `Paris_PlaneTreeFallen_Stump` | `Paris_PlaneTreeFallen` | 151 | Bark, Wood |
| `Paris_PlaneTreeFallen_Timber` | `Paris_PlaneTreeFallen` | 623 | Bark, Wood |

## Verification

Blender 5.3.1 re-imported each GLB into an empty scene in a fresh background process. The triangle counts match the glTF index buffers. Bounds include transparent card corners. Each model contains one UV set and one embedded 1024 × 1024 RGBA PNG. All materials share one base-colour texture. Each image has a `bufferView` and no `uri`.

The leaf material uses double-sided `MASK` with a cutoff of 0.5. The four sprays contain 10–13 lobed leaves each. Darker sprays shade the lower and inner branches. The crowns use cards throughout, with no solid filler.

The preview shows the imported models from 50° above, lit by a broad area light and a diffuse sky. Grid lines on the asphalt are one tile apart. The camera, lights and pavement appear only in the preview.

## Limitations

No requested files or model features were omitted. The grate slots and cast ribs are painted into the atlas. Verification covers Blender and the GLB structure. Unity and the game runtime were not tested.
