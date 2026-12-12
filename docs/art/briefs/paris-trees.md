# Brief: Paris street props, trees (Kit 3, group 1 of 4)

You build THREE original low-poly 3D game props with Blender 5.3.1, headless, from one Python script that you write
(`build_trees.py`). They line the boulevards and quays of a war-damaged central Paris: London plane trees, the
classic Paris street tree (tall straight trunk with mottled, peeling olive-grey and cream bark; a broad rounded crown
of dull green leaves).

## The models

| File | Root empty | What | Size (glTF x × z × height) | Triangles |
|---|---|---|---|---|
| `plane-tree.glb` | `Paris_PlaneTree` | A healthy street plane tree: a straight trunk (about 0.09 thick) clear of branches up to about 0.7, then a few thick limbs into a broad, slightly irregular rounded crown made of 4–7 overlapping leaf clumps. A small square cast-iron tree grate (about 0.3 × 0.3, flat, 0.01 high) at its foot. | crown exactly 1.4 × 1.4, total height 1.8 (±0.05) | ≤ 1,500 |
| `plane-tree-bare` | `Paris_PlaneTreeBare` | The same tree stripped by shellfire: no leaves or a few scorched clumps, the trunk scarred, three to five limbs, two of them snapped with splintered ends, the top broken off. Same grate. | at most 1.2 × 1.2, height 1.4–1.6 | ≤ 1,000 |
| `plane-tree-fallen` | `Paris_PlaneTreeFallen` | A plane tree lying on the ground: the trunk along x, a torn root plate or a splintered stump end at -x, the crushed crown (fewer, flattened leaf clumps, some brown) at +x. A short splintered stump stays upright at the -x end. | exactly 2.0 (x) long, at most 0.9 (z) wide, at most 0.6 high | ≤ 1,200 |

For `plane-tree` and `plane-tree-bare` the pivot is the centre of the trunk's foot. For `plane-tree-fallen` it is
the centre of the bounding box on the ground. The FRONT (+Z) does not matter much for trees: keep them symmetric
enough to be turned any way. The leaf clumps must not be one smooth ball: break the outline, show gaps of sky.

## Look: overcast Paris, damaged and empty

The game is an original real-time strategy game set in 2041. This map is central Paris during a fictional war: the
city is damaged and **empty**. No people, no bodies, no blood, no animals. The player sees the props from far above
(a camera at 50° down), drawn hundreds of times, so they must read at a glance and stay cheap.

- Overcast light, low saturation, matte everywhere. No glossy paint, no glow, no bright colours, no hazard stripes.
- Palette: limestone cream (about #D6CBB0) going grey with soot (#8E8778), zinc (#7C848B), slate (#4E5459), dark
  green-black cast iron (#2B302D), plane-tree bark olive-grey (#7F7A63) with paler patches, dull green leaves
  (#5E6B45), asphalt (#4A4C4F), cobbles (#6E6A63), burnt metal dark brown-grey with rust (#5A4A3E, #3A3633).
- Wear: soft dark edge wear and grime toward the ground; soot and scorch where it fits. NOT a white or light speckle.

## Hard rules (every model of this brief)

1. Original design. Copy no shape from any game (no C&C), film or brand. No logos, badges, emblems, flags, letters,
   numbers, licence plates, posters or markings of any kind. No text. Panels and signs are blank.
2. Units: 1 Blender unit = 1 game tile, horizontally and vertically. The ground is at height 0. Each model's size is
   given below; its horizontal bounding box (all parts) must match the given x and z sizes within ±0.02 where the
   brief says "exactly", and must not exceed them otherwise. Nothing sticks out.
3. Axes as glTF expects: the model's FRONT faces glTF +Z. In Blender (Z up) that is the -Y axis, before export with
   the default "+Y up" option. glTF x = Blender x. Pivot (origin of the root empty) at the ground centre: the centre
   of the footprint, the lowest point at height 0 (nothing below 0).
4. Each model is its own scene content and its own GLB: one root empty named exactly as given below (for example
   `Paris_Bench`), parent of all its meshes; mesh objects named `<Root>_<Part>` (for example `Paris_Bench_Body`).
   Few objects: join static parts into one to three meshes per model.
5. Triangles: keep to each model's budget, counted after export (triangulated). Use low-poly shapes; the texture does
   the detail.
6. Materials: at most 5 per model, short names (`Iron`, `Stone`, `Wood`, `Bark`, `Leaves`, `Metal`, `Burnt`, `Glass`,
   `Fabric`, `Ground`…). Leaves may use alpha-blend or alpha-clip cards only if they read from above; solid low-poly
   leaf clumps are fine and safer.
7. Texture: ONE base-colour texture per model, 1024×1024, one UV layout (Smart UV Project is fine), baked or painted
   procedurally with the grain, seams, edge wear, soot and grime, saved as JPEG (quality about 88) and shared by that
   model's materials. No other textures. If baking fails, fall back to flat PBR colours and say so. Each GLB under
   1 MB.
8. Export one binary glTF per model (Y up, apply modifiers, include materials and packed images, no cameras, no
   lights, no animation, only that model's objects: use `use_selection=True` or one scene per model). Export with
   `export_keep_originals=False`: with `True` Blender gives each image both a `uri` and a `bufferView`, and the game
   refuses the file. Each image in each GLB must have a `bufferView` and no `uri`.

## Deliverables in this folder

- `build_trees.py` — one full, rerunnable Blender script that builds every model of this brief from empty and
  exports them. Blender 5.3.1: `/opt/homebrew/bin/blender -b --factory-startup --python build_trees.py`.
  Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender. The script
  uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.
- One `<model>.glb` per model, named as in the table below.
- `preview.png` — one render of all models of this brief side by side, from 50° above, front three-quarter, under a
  soft overcast light on grey asphalt ground, with a 1-tile grid or a 1 × 1 tile marker for scale.
- `NOTES.md` — per model: triangle count, bounding box (glTF axes), file size, object names and parents, materials;
  what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import every GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the material names and the file size, and check that every image has a
`bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.
