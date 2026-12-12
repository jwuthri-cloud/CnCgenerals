# Paris boulevard trees

Kit 3, group 1. One Blender unit equals one game tile. All coordinates below use glTF X, Y, Z, with Y up. Each root sits at (0, 0, 0).

| Asset | Triangles / limit | Dimensions (X × Y × Z) | Bytes | Status |
| --- | ---: | --- | ---: | --- |
| `plane-tree.glb` | 1,458 / 1,500 | 1.4000 × 1.8000 × 1.4000 | 463,964 | Passed |
| `plane-tree-bare.glb` | 981 / 1,000 | 1.1772 × 1.4943 × 1.0958 | 351,940 | Passed |
| `plane-tree-fallen.glb` | 1,184 / 1,200 | 2.0000 × 0.5510 × 0.8880 | 376,912 | Passed |

## plane-tree.glb

Seven solid leaf clumps form the rounded crown. The pivot is at the trunk foot inside the iron grate.

- Bounds from `(-0.7000, 0.0000, -0.7000)` to `(0.7000, 1.8000, 0.7000)`.
- Materials include `Bark`, `Iron`, `Leaves`.
- One shared 1024 × 1024 JPEG in `bufferView` 4, with no `uri`.

| Object | Parent |
| --- | --- |
| `Paris_PlaneTree` | None (root empty) |
| `Paris_PlaneTree_Crown` | `Paris_PlaneTree` |
| `Paris_PlaneTree_Grate` | `Paris_PlaneTree` |
| `Paris_PlaneTree_Trunk` | `Paris_PlaneTree` |

## plane-tree-bare.glb

Two of the four main limbs have snapped. The broken top exposes splintered wood above a scorched trunk. The lower trunk and grate share the healthy tree’s profile. The pivot is at the trunk foot.

- Bounds from `(-0.5758, 0.0000, -0.5678)` to `(0.6014, 1.4943, 0.5280)`.
- Materials include `Bark`, `Iron`, `Wood`.
- One shared 1024 × 1024 JPEG in `bufferView` 4, with no `uri`.

| Object | Parent |
| --- | --- |
| `Paris_PlaneTreeBare` | None (root empty) |
| `Paris_PlaneTreeBare_Grate` | `Paris_PlaneTreeBare` |
| `Paris_PlaneTreeBare_Trunk` | `Paris_PlaneTreeBare` |

## plane-tree-fallen.glb

The standing stump and the split trunk end meet at −X. Four flattened clumps, including dry brown leaves, lie at +X. The pivot sits on the ground under the bounding-box centre.

- Bounds from `(-1.0000, 0.0000, -0.4440)` to `(1.0000, 0.5510, 0.4440)`.
- Materials include `Bark`, `Leaves`, `Wood`.
- One shared 1024 × 1024 JPEG in `bufferView` 4, with no `uri`.

| Object | Parent |
| --- | --- |
| `Paris_PlaneTreeFallen` | None (root empty) |
| `Paris_PlaneTreeFallen_Crown` | `Paris_PlaneTreeFallen` |
| `Paris_PlaneTreeFallen_Timber` | `Paris_PlaneTreeFallen` |

## Build and checks

Run the following from this directory with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_trees.py
```

The script paints each UV atlas procedurally and saves it at JPEG quality 88. Grate slots, leaf detail, peeling bark and scorching are painted. The broken edges and splinters are geometry.

A fresh Blender process re-imports each GLB into an empty scene and compares its triangles with the binary index counts. It checks the bounds, hierarchy, UV layers, materials and embedded image. Append `-- --check` to repeat verification alone or `-- --preview` to render the existing files.

The preview uses an orthographic camera 50° above horizontal and a one-tile grid. The asphalt, grid, lights and camera exist only in the preview.

All three imports passed. No texture fallback or omitted deliverables.
