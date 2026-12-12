# Brief: Ore Deposit (harvestable resource node, desert maps), 4 depletion stages

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_ore_deposit.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The harvestable resource of an original real-time strategy game set in 2041, on its desert maps. The army
harvester trucks drive to an **Ore Deposit**, dig ore out of it, carry it home and tip it out for money. A deposit is
finite: it shrinks as the trucks dig, and at the end it is an empty, scraped pit.

The Ore Deposit is an exposed mineral outcrop in the desert: broken rock shelves streaked with dull metallic ore,
heaps of loose ore, drill holes and blast scars, and a little abandoned mining gear. It must read at a glance from far
above as **"the place the trucks go to dig"**: an open-cast mining spot, not a decoration.

The player sees it from far above (a camera at 50° down) on a sun-baked khaki desert map at noon (the first attached
picture is the game now; the small white-cyan specks on it are the OLD resource that this model replaces: far too
small, and the wrong idea). The second attached picture is one of the harvester trucks, which is about 2.1 long:
the deposit must look right next to it, at the same scale and in the same matte, dusty, worn finish.

## Look: grounded modern realism, NOT a toy, NOT sci-fi

- NO crystals, NO glow, NO emission, NO cyan, blue, green or purple gems, NO glassy or shiny surfaces. This is
  real ore in real rock, as in an open-cast iron or copper mine.
- Host rock: weathered sandstone and grey-brown rock (about #8C7A62 to #A08C70 on top, #6E6352 in the shade),
  layered and fractured into broken shelves and blocks with sharp, flat fracture faces.
- Ore: dull metallic veins and lumps in the rock and in the heaps: rusty iron red-brown (#6B3A26 to #8A4A2E),
  dark grey-black metallic (#3A3836, slightly metallic 0.3–0.5, roughness 0.55–0.7) and a little dull copper green
  (#4F6B55, low saturation, only as stains and crusts, never as a dominant colour). The loose ore in the heaps is
  clearly DARKER and REDDER than the host rock, so the heaps read against the desert from far away.
- Signs of mining: rows of drill holes in the shelf tops, dark blast scars and soot, fresh pale fracture faces,
  scraped tyre and bucket marks on the floor, spilled ore along the tracks.
- Abandoned mining gear (small, a few pieces, it must not look like a building): a short rusted conveyor stub on
  legs, a small winch frame or A-frame with a pulley, two or three rusty drums, a few timber boards. Rust and faded
  paint only (dull ochre or grey-green), no bright colours, no hazard stripes.
- Matte everywhere (roughness 0.75–0.95, except the dark metallic ore lumps), low saturation, dust settled on every
  top surface.
- No text, no numbers, no emblems, no signs, no flags, no lights.

## Layout and size

- Units: 1 Blender unit = 1 game tile. The whole deposit fits inside a 3.0 × 3.0 square centred on the origin
  (x and glTF z from -1.5 to 1.5). Its outline is irregular and natural, not a square: a rough rounded blob about
  2.8 across, with a few chunks spilling out to the edge of the square.
- Ground: the lowest point is at height 0; a thin ground apron (a flat disc of dark disturbed earth and gravel, about
  0.01–0.02 thick, edges blended with small stones) lies under everything, so the deposit sits on the terrain. Keep
  it inside the 3.0 square.
- Height: the tallest rock shelf about 0.7–0.9 high. Heaps of loose ore 0.15–0.4.
- The trucks stop about 1.5 from the centre, coming from ANY direction, and their front reaches to about 0.5 from the
  centre. So keep a ring between about 0.6 and 1.3 from the centre mostly LOW (under 0.2: worked floor, scattered
  chunks, spilled ore, tracks), and put the main mass in two places:
  - the centre (radius under about 0.6): the main ore heap and dig face, where the trucks' scoops dig;
  - one corner region (one side only, beyond about 1.0 from the centre): the tall broken rock shelf with the veins
    and drill holes, as a backdrop.
  Put the abandoned gear in another corner, low.
- No front: the game turns each deposit by a different angle.

## The 4 stages (same place, same origin, same footprint)

Build four complete versions of the deposit. Each is a separate group, and the game shows exactly ONE at a time:

1. `Full` — rich and fresh: a big central ore heap (about 0.4 high, 1.1 across) against a dig face, the tall rock
   shelf whole and thick with veins, several smaller heaps, plenty of spilled ore.
2. `TwoThirds` — worked: the central heap lower (about 0.28), a bite taken out of the dig face, the shelf cut back by
   one step with new drill holes and a blast scar, fewer small heaps, more tracks.
3. `OneThird` — nearly worked out: only a low remnant heap (about 0.15) in a shallow worked hollow, the shelf cut
   down to low stumps with blast scars, sparse ore, the floor mostly scraped bare.
4. `Empty` — exhausted: a scraped pit. A low spoil berm (about 0.1–0.15 high) of grey waste rock around a dark, flat,
   scraped floor (at about 0.01) with bucket and tyre marks, a few grey waste boulders, NO ore colour left
   (grey and dun only), the abandoned gear still there. It must clearly read as "nothing left here".

The stages share the ground apron style and the gear, but each stage is a complete, standalone group (do not rely on
another stage being shown). The difference between stages must be OBVIOUS from far above: the amount of dark red
ore and the height of the central heap.

## Hard rules

1. Original design. Copy no shape from any game, film or kit. No logos, letters, numbers or markings.
2. Axes as glTF expects: glTF +Y up. In Blender (Z up) model normally and export with the default "+Y up" option.
   Pivot (origin of the root) at the ground centre: the centre of the 3.0 square, height 0.
3. Triangles: 4,000 to 12,000 PER STAGE after export (all four together 16,000 to 48,000).
4. Named parts (object names in the GLB):
   - `OreDeposit` — the root empty, parent of the four stages.
   - `Full`, `TwoThirds`, `OneThird`, `Empty` — one empty per stage, child of the root, at the origin with no
     rotation and scale 1. Every mesh of a stage is a child of its stage empty (one or a few mesh objects per stage).
   - No other children of the root. No `Scaffold`, no `Rubble`.
5. Materials. At most 6 materials, for example `Rock` (the textured atlas), `Ore` (the dark metallic lumps),
   `Ground`, `Rust`. No `TeamColor`. No emission on any material.
6. Textures: bake ONE texture set shared by the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with the rock layers, the ore veins and stains, the dust on top surfaces, the
     soot of the blast scars and the dark crevices, saved as JPEG (quality about 88);
   - optionally one 1024×1024 roughness map (JPEG).
   No other textures. Pack the images into the GLB. The whole GLB must be under 5 MB.
   If baking fails, fall back to flat PBR colours with vertex-colour variation and say so.
7. Export one binary glTF: `ore_deposit.glb` in this folder (Y up, apply modifiers, include materials and packed
   images, no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives
   each image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`. glTF has no "hidden" flag: export all four stages visible; the game hides three.

## Deliverables in this folder

- `build_ore_deposit.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `ore_deposit.glb` — the model.
- `preview.png` — one render from 50° above of the four stages side by side, left to right Full, TwoThirds,
  OneThird, Empty (move them apart only for this render), in a hard noon sun on khaki desert ground, with a simple
  box of 2.1 × 0.95 × 0.85 next to the Full stage for the truck scale.
- `NOTES.md` — the triangle count per stage and in total, the size, the file size, the names of objects and
  materials, what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count per stage,
the bounding box, the object names and parents, the material names and the file size, and check that every image has
a `bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.
