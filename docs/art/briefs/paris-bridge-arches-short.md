# Brief: Paris short stone bridge, two arches with refuges (river kit)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_arches_short.py`.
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


## Bridges of the kit (shared rules)

- A bridge runs along glTF z (Blender −y … +y). Its footprint is the map's deck rectangle: W tiles wide (x) and L
  tiles long (z). The tiles at each end of the length are LAND (they sit in the rows of quay walls); the tiles in
  between are WATER.
- Deck: the top of the deck is at height 0 over the whole footprint and flush with the streets at both ends (no
  ramp, no hump above 0 on the road). The outermost tile on each side of the width is the parapet strip (units
  cannot walk there): a raised pavement (top at about +0.05) of limestone flags, with the balustrade or railing on
  its outer edge (top at about +0.30 to +0.35, like the quay parapets). The road between the two strips is asphalt
  with a narrow cobbled gutter on each side. Nothing stands on the road.
- Abutments: on each land end, the bridge's side walls and the face below the deck use the quay section of the kit,
  with the water edge on the line between the land tiles and the first water tile, so the quay rows on both sides of
  the bridge continue into it. The abutment wall face goes down to −5.60.
- Piers stand in the water and go down to −6.00 (below the water at −5.25: the game's water hides the foot). The
  cutwaters point up- and downstream, that is toward ±X, and stay inside the footprint (|x| ≤ W/2).
- Bounding box: horizontally exactly W × L (the cornices, cutwaters, refuges and lamps included); vertically from
  −6.00 to the top of the tallest lamp or pylon.
- Under the deck the arches must read from a 50° camera looking along the river: give the arch rings (voussoirs) a
  slightly proud band and soot in the soffits.
- Light war damage: a few balusters or coping stones missing on one side (a gap, no rubble on the road), shell scars
  on a spandrel, soot. The road stays clear.


## What it is

`bridge-arches-short`: a short, old stone bridge of two arches, in the spirit of the oldest Parisian stone bridges
(the Pont Neuf type, with half-round refuges over the piers), but an original design: no carved faces or masks, no
statues. Four tiles of road between two 1-tile parapet strips. The placer uses it for the short crossings to the
islands (four times on the map), so it is seen often.

## Shape

- Footprint 6 × 7: glTF x −3…+3, z −3.5…+3.5. Land tiles: z −3.5…−2.5 and +2.5…+3.5. Water: z −2.5…+2.5 (5 tiles).
- Two round (semicircular or nearly) arches over the water, one on each side of a central pier at z = 0. The pier is
  about 0.9 long (z) and has big pointed cutwaters on both river sides (−X and +X) that rise all the way to the deck
  and carry the refuges.
- The refuges: over the pier, on both sides, the parapet steps out into a half-round bay (a balcony of stone, the
  balustrade or parapet following the half circle) — the tell of the type. Keep them inside x = ±3.0: the straight
  parapet runs on x about ±2.7 and the refuge's half circle reaches ±3.0.
- The parapet: a solid stone parapet (not balusters) with a coping at about +0.32, on the outer edge of the 1-tile
  pavement strips (x ±2…±2.7). A heavy moulded cornice under it, carried on a row of plain square corbels (blank
  blocks, no faces).
- Abutments on the land ends: the quay section of the kit across the full width, its water edge on z = ±2.5.
- Arch rings of large voussoirs, proud of the spandrel; the arch crown soffit at about −0.6, springing at about
  −2.6; pier and abutment walls down to −6.00 / −5.60.
- One plain cast-iron lamp post on one refuge (a column with one lantern, about 0.9 tall).
- Damage: soot over one arch, a broken stretch of parapet coping, shell scars on one refuge.


## Hard rules

1. Original design. Copy no shape from any game (no C&C), film or brand, and no real bridge or quay exactly. No
   logos, emblems, flags, letters, numbers, statues or markings of any kind. No text.
2. The horizontal bounding box of the whole model is exactly 6.00 × 7.00 (glTF x × z), within ±0.02, and nothing sticks
   out. Pivot (origin of the root): the centre of the deck top, height 0.
3. Triangles: at most 5,000 in total after export (count the triangulated mesh). This is a hard limit: put detail
   in the texture, not the geometry; no subdivision, no bevel modifiers with many segments; cylinders and rings 6 to
   12 sides.
4. Objects (names in the GLB): the root empty `Paris_BridgeArchesShort`, parent of everything; one mesh `Paris_BridgeArchesShort_Stone` for the stone and
   paving; optionally one mesh `Paris_BridgeArchesShort_Iron` for iron and steel parts. Nothing else. Apply all modifiers and
   transforms of the meshes (the root keeps its origin at the pivot).
5. Materials: at most 5, named from `Stone`, `Paving`, `Iron`, `Dark`, `Gilt` (only those the model needs). No
   `TeamColor`.
6. Texture: bake ONE base-colour texture for the whole model with one UV layout: a 1024×1024 JPEG (quality about 88)
   with the stone courses, joints, soot, edge wear, wet band and stains. No other textures. Pack it into the GLB. All
   materials share it (they may differ only in roughness/metallic factors). Keep the texel density even. If baking
   fails, fall back to flat colours and say so in NOTES.md.
7. Export one binary glTF: `bridge-arches-short.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`. The GLB must be under 1.5 MB.

## Deliverables in this folder

- `build_bridge_arches_short.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `bridge-arches-short.glb` — the model.
- `preview.png` — one render made by the same script from about 50° above, looking along the river (from the +X side, a little toward +Z) so the arches and both
  ends show, under a soft overcast light, with a flat water plane at −5.25 (dull green-grey, about #56645E)
  over the whole view and a flat street plane at 0 on the land side. The preview planes are NOT in the GLB.
- `NOTES.md` — triangle count (total and per object), bounding box, file size, the names of objects, parents and
  materials, what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the material names and the file size, and check that every image has a
`bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.

