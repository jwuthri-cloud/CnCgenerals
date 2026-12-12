# Brief: Salvage Dump (harvestable resource node, Paris city map), 4 depletion stages

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_salvage_dump.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The harvestable resource of an original real-time strategy game set in 2041, on its city map: a war-damaged Paris
(cream limestone apartment blocks with grey zinc roofs, quays, bridges, dusty squares). There is no ore in a city, so
the army harvester trucks dig in a **Salvage Dump** instead: a heap of rubble, scrap metal, broken stone and crates
that the war swept into a cleared square. The trucks scoop it up, carry it home and tip it out for money. A dump is
finite: it shrinks as the trucks dig, and at the end it is a swept, empty square.

It must read at a glance from far above as **"the place the trucks go to dig"**: a big, busy, dark heap of debris on
a cleared patch of paving, not a ruined building and not a decoration.

The player sees it from far above (a camera at 50° down) at noon (the first attached picture is the Paris map now;
the small white-cyan specks on the open dirt squares are the OLD resource that this model replaces: far too small,
and the wrong idea). The second attached picture is one of the harvester trucks, which is about 2.1 long: the dump
must look right next to it, at the same scale and in the same matte, dusty, worn finish.

## Look: grounded modern realism, NOT a toy, NOT sci-fi

- NO crystals, NO glow, NO emission, NO cyan or blue gems, NO glassy or shiny surfaces.
- The cleared square: old grey-beige paving (stone setts and broken asphalt patches, about #8E877A to #A39B8B), dusty,
  cracked, with dark oil stains, as a flat irregular pad under everything.
- The heap mixes, in a believable dump:
  - broken cream limestone blocks and cornice pieces from the city's facades (#CBBF9F to #B5A685, chipped, sooty);
  - grey concrete slabs and lumps with bent rusty rebar sticking out;
  - scrap metal: rusty steel beams and girders, crushed sheet metal, a flattened car shell (no brand, no plates),
    tangled cable, pipe sections, a few grey zinc roof sheets (#7D8285);
  - wooden crates (some broken open), pallets and timber;
  - brick and gravel spill at the foot of the heap.
  The scrap metal and rust (#5E3A26 to #7A4B30, dark steel #3C3B39) must be clearly DARKER than the paving, so the
  heap reads against the pale city from far away.
- A little gear (small, it must not look like a building): one rusty open skip container, a few barrier blocks or
  crowd barriers pushed aside, two or three drums. Rust and faded paint only (dull grey-green or ochre), no bright
  colours, no hazard stripes.
- Matte everywhere (roughness 0.75–0.95, a little metallic 0.3–0.5 only on bare scrap), low saturation, dust settled on
  every top surface, soot on some stones.
- No text, no numbers, no emblems, no signs, no street names, no flags, no lights.

## Layout and size

- Units: 1 Blender unit = 1 game tile. The whole dump fits inside a 3.0 × 3.0 square centred on the origin
  (x and glTF z from -1.5 to 1.5). The paving pad is a rough, broken-edged square about 2.9 across; the debris
  outline on it is irregular, with a few pieces spilling to the edge.
- Ground: the lowest point is at height 0; the paving pad is about 0.01–0.02 thick under everything.
- Height: the top of the main heap about 0.6–0.8 (a girder or a slab may poke up to about 0.9).
- The trucks stop about 1.5 from the centre, coming from ANY direction, and their front reaches to about 0.5 from the
  centre. So keep a ring between about 0.6 and 1.3 from the centre mostly LOW (under 0.2: spilled gravel, bricks,
  loose scrap, tyre tracks), and put the main mass in two places:
  - the centre (radius under about 0.6): the main heap, where the trucks' scoops dig;
  - one corner region (one side only, beyond about 1.0 from the centre): a second, taller pile of big stone blocks
    and girders, as a backdrop.
  Put the skip and the barriers in another corner, low.
- No front: the game turns each dump by a different angle.

## The 4 stages (same place, same origin, same footprint)

Build four complete versions of the dump. Each is a separate group, and the game shows exactly ONE at a time:

1. `Full` — a big, rich heap (about 0.6–0.8 high, 1.3 across) full of scrap and stone, the corner pile whole, lots of
   spill.
2. `TwoThirds` — worked: the central heap lower (about 0.4), a scoop bite out of one side, the corner pile half taken,
   tracks through the spill.
3. `OneThird` — nearly gone: only a low remnant heap (about 0.2) of mostly gravel and a few scrap pieces, the corner
   pile down to a few blocks, the paving mostly swept.
4. `Empty` — exhausted: a swept square. The bare paving pad with dark scrape marks, tyre tracks and dust, a thin ring
   of gravel and grit pushed to the edges, two or three broken blocks, NO scrap heap left, the empty skip and the
   barriers still there. It must clearly read as "nothing left here".

The stages share the paving pad style and the gear, but each stage is a complete, standalone group (do not rely on
another stage being shown). The difference between stages must be OBVIOUS from far above: the size of the dark heap.

## Hard rules

1. Original design. Copy no shape from any game, film or kit. No logos, letters, numbers or markings.
2. Axes as glTF expects: glTF +Y up. In Blender (Z up) model normally and export with the default "+Y up" option.
   Pivot (origin of the root) at the ground centre: the centre of the 3.0 square, height 0.
3. Triangles: 4,000 to 12,000 PER STAGE after export (all four together 16,000 to 48,000).
4. Named parts (object names in the GLB):
   - `SalvageDump` — the root empty, parent of the four stages.
   - `Full`, `TwoThirds`, `OneThird`, `Empty` — one empty per stage, child of the root, at the origin with no
     rotation and scale 1. Every mesh of a stage is a child of its stage empty (one or a few mesh objects per stage).
   - No other children of the root. No `Scaffold`, no `Rubble`.
5. Materials. At most 6 materials, for example `Debris` (the textured atlas), `Scrap` (bare metal),
   `Paving`, `Rust`. No `TeamColor`. No emission on any material.
6. Textures: bake ONE texture set shared by the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with the stone, concrete, rust, wood and paving, the dust on top surfaces, the soot
     and the dark crevices, saved as JPEG (quality about 88);
   - optionally one 1024×1024 roughness map (JPEG).
   No other textures. Pack the images into the GLB. The whole GLB must be under 5 MB.
   If baking fails, fall back to flat PBR colours with vertex-colour variation and say so.
7. Export one binary glTF: `salvage_dump.glb` in this folder (Y up, apply modifiers, include materials and packed
   images, no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives
   each image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`. glTF has no "hidden" flag: export all four stages visible; the game hides three.

## Deliverables in this folder

- `build_salvage_dump.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `salvage_dump.glb` — the model.
- `preview.png` — one render from 50° above of the four stages side by side, left to right Full, TwoThirds,
  OneThird, Empty (move them apart only for this render), in a hard noon sun on grey-beige paving, with a simple
  box of 2.1 × 0.95 × 0.85 next to the Full stage for the truck scale.
- `NOTES.md` — the triangle count per stage and in total, the size, the file size, the names of objects and
  materials, what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count per stage,
the bounding box, the object names and parents, the material names and the file size, and check that every image has
a `bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.
