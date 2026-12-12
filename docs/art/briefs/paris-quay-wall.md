# Brief: Paris quay wall (river kit)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## The setting

An original real-time strategy game. This map is a compressed central Paris, fought over in a fictional war: the
city is damaged and empty (no people, no bodies, no blood, no animals). The Seine crosses the map. Its stone quays
and bridges are the river kit: the game's city placer puts the pieces on a grid of whole tiles, and the player sees
them from far above (a camera at about 50° down), hundreds of pieces at once. So the shapes must read at a glance
and the triangle budget is a hard limit.

## Look: overcast Paris, war-worn

- Overcast light, low saturation, matte everywhere. No glossy paint, no glow, no night lighting.
- Limestone cream (about #D6CBB0) going grey with soot (about #8E8778). Fine ashlar joints, slightly darker.
- Iron: dark green-black (about #2B302D), matte, a little rust at the joints.
- Road: asphalt (about #4A4C4F); pavements: limestone flags or cobbles (about #6E6A63).
- Wet stone near the water: a dark, green-grey band (about #4F5548) from the waterline (−5.25) down, and a softer
  flood stain up to about −4.3. Moss (dull green, about #5E6B45) only in the joints near the water.
- Wear: soft dark edge wear, soot streaks under copings and cornices, grime that gets darker toward the water.
  NOT a white or light speckle.
- War damage, light: shell scars and chipped edges, soot plumes, a few missing or broken balusters or coping stones.
  The piece stays whole and usable (roads stay clear).
- No text, letters, numbers, logos, emblems, flags, coats of arms, posters, faces or statues anywhere.

## Units, axes and the river section (shared by the whole kit)

- 1 Blender unit = 1 game tile, horizontally and vertically.
- The street is at height 0. The water surface of the Seine is at height −5.25. The river bed is not modelled.
- Axes as glTF expects: the model's +Z (glTF) is its "front". In Blender (Z up) glTF +Z is Blender −Y, and glTF +X is
  Blender +X, with the default "+Y up" export. Below, "height" is Blender Z (glTF Y).
- **The quay section.** Every quay and bridge abutment of the kit uses the same profile, so pieces meet without a
  step. Measured from the water edge of a land tile (the line where the land tile meets the water tile) back into
  the land:
  - coping stone and cordon line up with the water edge exactly (0.00);
  - the wall face is 0.06 behind the water edge, vertical, from the coping down to −5.60;
  - the parapet: 0.26 thick (from 0.06 to 0.32 behind the water edge, its face flush with the wall face), top of its coping at +0.30; the coping is
    0.06 thick and overhangs to the water edge;
  - a cordon (a rounded moulding band, about 0.10 high) runs along the face just below street level, its top at
    −0.25, projecting to the water edge;
  - stone courses: horizontal joints every 0.35 starting from 0.00 downward (−0.35, −0.70, … −5.60); blocks 0.50
    long, staggered half a block on every second course, the vertical joints on whole and half tiles, so the pattern
    repeats every 1.00 along the wall;
  - the street side of the parapet is a pavement at height 0.00 (a slab at least 0.05 thick, flagstones in the
    texture);
  - the wet band and flood stain of the look section on the wall face, at the heights given there.
- **Seamless tiling.** Neighbouring pieces meet at whole-tile lines. Everything that crosses such a line (coping,
  parapet, cordon, courses, pavement, the stains) must be identical on both sides: build those runs straight across
  the piece and end them exactly on the tile line, and make every texture effect that is not a function of height
  alone either repeat every 1.00 along the wall or fade to the same value within 0.10 of each end of a run. Do not
  cap the ends of runs with decorative returns.


## What it is

`quay-wall`: one tile of the Seine's stone quay. The placer puts one on each land tile next to the water, turned so
that its wall face looks at the water, in long straight rows (dozens in a row). It is the most repeated piece of the
river: it must tile seamlessly and stay inside 600 triangles.

## Shape

- Footprint 1 × 1: glTF x −0.5…+0.5, z −0.5…+0.5. The water side is +Z: the water edge of the tile is the line
  z = +0.5 (Blender y = −0.5).
- The quay section of the kit, exactly, across the whole width of the tile (x −0.5…+0.5): the pavement at 0 on the
  street side (z −0.5…+0.18), the parapet with its coping (top +0.30), the cordon, the wall face at z = +0.44 down to
  −5.60, the coping and cordon fronts on z = +0.50.
- The solid mass behind the face down to −5.60 may be a simple closed box (bottom face may be left out). The two ends
  (x = ±0.5) are flat cuts.
- One mooring ring: an iron ring (about 0.16 across, 8–10 sides, a thin tube) hanging from a small iron plate on the
  wall face at about −4.6, at x = 0, between the face and the water edge.
- Texture: the courses and the wet band and stains of the shared section; one or two shell chips on the coping and
  a soot streak, kept away from the ends (within x −0.35…+0.35) so the tiling stays seamless.
- Geometry budget guide: pavement, parapet, coping, cordon and face as a handful of boxes (~150 triangles), the ring
  and plate (~100), the rest for a few chamfers on the coping. Courses and joints are texture only.


## Hard rules

1. Original design. Copy no shape from any game (no C&C), film or brand, and no real bridge or quay exactly. No
   logos, emblems, flags, letters, numbers, statues or markings of any kind. No text.
2. The horizontal bounding box of the whole model is exactly 1.00 × 1.00 (glTF x × z), within ±0.02, and nothing sticks
   out. Pivot (origin of the root): the centre of the tile at street height 0 (the pavement top).
3. Triangles: at most 600 in total after export (count the triangulated mesh). This is a hard limit: put detail
   in the texture, not the geometry; no subdivision, no bevel modifiers with many segments; cylinders and rings 6 to
   12 sides.
4. Objects (names in the GLB): the root empty `Paris_QuayWall`, parent of everything; one mesh `Paris_QuayWall_Stone` for the stone and
   paving; optionally one mesh `Paris_QuayWall_Iron` for iron and steel parts. Nothing else. Apply all modifiers and
   transforms of the meshes (the root keeps its origin at the pivot).
5. Materials: at most 5, named from `Stone`, `Paving`, `Iron`, `Dark`, `Gilt` (only those the model needs). No
   `TeamColor`.
6. Texture: bake ONE base-colour texture for the whole model with one UV layout: a 1024×1024 JPEG (quality about 88)
   with the stone courses, joints, soot, edge wear, wet band and stains. No other textures. Pack it into the GLB. All
   materials share it (they may differ only in roughness/metallic factors). Keep the texel density even. If baking
   fails, fall back to flat colours and say so in NOTES.md.
7. Export one binary glTF: `quay-wall.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`. The GLB must be under 1.5 MB.

## Deliverables in this folder

- `build_quay_wall.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `quay-wall.glb` — the model.
- `preview.png` — one render made by the same script from about 50° above, front three-quarter (the +Z / water side
  toward the camera), under a soft overcast light, with a flat water plane at −5.25 (dull green-grey, about #56645E)
  over the whole view and a flat street plane at 0 on the land side. The preview planes are NOT in the GLB.
- `NOTES.md` — triangle count (total and per object), bounding box, file size, the names of objects, parents and
  materials, what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the material names and the file size, and check that every image has a
`bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.

