# Brief: Paris quay wall with steps (river kit)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall_steps.py`.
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

`quay-wall-steps`: two tiles of the Seine's stone quay with a stone stair that goes down the wall face to a small
landing just above the water. The placer puts it in a row of `quay-wall` pieces (each 1 × 1, same section), so its
two ends must match them exactly. It is a variety piece seen a few times along each bank.

## Shape

- Footprint 2 × 1: glTF x −1.0…+1.0, z −0.5…+0.5. The water side is +Z: the water edge is the line z = +0.5
  (Blender y = −0.5).
- The quay section of the kit across the whole width: the pavement at 0 on the street side, the parapet with its
  coping (top +0.30), the cordon, the wall face at z = +0.44 down to −5.60, coping and cordon fronts on z = +0.50.
  At the two ends (x = ±1.0) the section is complete and identical to a plain quay wall for at least 0.25.
- The stair is cut INTO the wall (recessed): nothing may stick out past z = +0.50. An opening in the parapet (about
  0.35 wide, near one end, with plain square stone posts) leads from the pavement to the first flight. The stair goes
  down in two or three straight flights along the face, inside a recess about 0.35 deep (z from about +0.10 to
  +0.44), with a half-landing at each turn, to a bottom landing at −5.00 (0.25 above the water). It is steep (it
  drops 5 tiles over 2): that is fine. Steps as a stepped profile (one box per tread is too many: use one stepped
  strip per flight, about 10–14 treads, or a sloped flight with treads in the texture if the budget needs it).
- A simple iron handrail along the open side of each flight (a thin square bar on a few posts).
- One mooring ring at the bottom landing (as on `quay-wall`: an iron ring about 0.16 across, 8–10 sides, on a plate).
- Texture: the shared courses, wet band and stains; the treads worn darker in the middle; soot and a shell chip or
  two away from the ends.


## Hard rules

1. Original design. Copy no shape from any game (no C&C), film or brand, and no real bridge or quay exactly. No
   logos, emblems, flags, letters, numbers, statues or markings of any kind. No text.
2. The horizontal bounding box of the whole model is exactly 2.00 × 1.00 (glTF x × z), within ±0.02, and nothing sticks
   out. Pivot (origin of the root): the centre of the footprint at street height 0 (the pavement top).
3. Triangles: at most 1,200 in total after export (count the triangulated mesh). This is a hard limit: put detail
   in the texture, not the geometry; no subdivision, no bevel modifiers with many segments; cylinders and rings 6 to
   12 sides.
4. Objects (names in the GLB): the root empty `Paris_QuayWallSteps`, parent of everything; one mesh `Paris_QuayWallSteps_Stone` for the stone and
   paving; optionally one mesh `Paris_QuayWallSteps_Iron` for iron and steel parts. Nothing else. Apply all modifiers and
   transforms of the meshes (the root keeps its origin at the pivot).
5. Materials: at most 5, named from `Stone`, `Paving`, `Iron`, `Dark`, `Gilt` (only those the model needs). No
   `TeamColor`.
6. Texture: bake ONE base-colour texture for the whole model with one UV layout: a 1024×1024 JPEG (quality about 88)
   with the stone courses, joints, soot, edge wear, wet band and stains. No other textures. Pack it into the GLB. All
   materials share it (they may differ only in roughness/metallic factors). Keep the texel density even. If baking
   fails, fall back to flat colours and say so in NOTES.md.
7. Export one binary glTF: `quay-wall-steps.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`. The GLB must be under 1.5 MB.

## Deliverables in this folder

- `build_quay_wall_steps.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `quay-wall-steps.glb` — the model.
- `preview.png` — one render made by the same script from about 50° above, front three-quarter (the +Z / water side
  toward the camera), under a soft overcast light, with a flat water plane at −5.25 (dull green-grey, about #56645E)
  over the whole view and a flat street plane at 0 on the land side. The preview planes are NOT in the GLB.
- `NOTES.md` — triangle count (total and per object), bounding box, file size, the names of objects, parents and
  materials, what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the material names and the file size, and check that every image has a
`bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.

