# Brief: China harvester ("Ore Loader")

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The harvester of the China army in an original real-time strategy game set in 2041, called the "Ore Loader".
It drives to a field of crystals, scoops them up, carries a small load in a hopper on its back, and tips it out
at the base. It has no weapon. It is cheap, light and quick to fill: smaller and lighter-looking than the other
armies' harvesters. The player sees it from far above (a camera at 50° down), so it must read at a glance:
a compact wheeled loader truck with a scoop at the front and a hopper at the back.

## Look: grounded modern military realism

The game is a sun-baked desert battlefield under a hard noon sun, with low saturation. The truck must look like a
real, used military utility vehicle of the same army as the China tank. It must NOT look like a toy, a cartoon or
sci-fi.

- Base paint: pale sand-grey (about #A8A08C), matte.
- Camouflage: a disruptive pattern of large angular blotches in dark olive (about #4E5138) and dark brown
  (about #5A4632) over the base, covering about 35–45 % of the cab, chassis and hopper. Soft edges, not pixel noise.
- Wear: soft, dark edge wear (scuffed paint showing dark metal, about #3A3833) along hard edges, the scoop lip and
  the hopper rim. NOT a white or light speckle. The scoop's cutting edge and inner face are worn bare dark steel.
- Dust and grime: a strong sand-coloured dust gradient toward the bottom (lower chassis, wheels, scoop), dirt in
  crevices, streaks under the hopper rim. The base must not look clean or near-white.
- Tyres, rubber, hoses: dark charcoal (#2A2B2A) with dust. Hydraulic rams: dull steel. Glass: dark green-blue.
- Saturation low everywhere. No bright colours, no glossy paint, no hazard stripes.

## Shape

- A short, forward-control cab (flat front, small windows with guards) at the front, slightly offset or narrow so
  the scoop arm can pass beside it, or a cab behind a front loader arm: an original layout, compact.
- A front scoop or collector: a bucket on two lift arms with hydraulic rams, low in front of the cab.
- A small open-top hopper on the back, with a sloped floor and a reinforced rim, about one third of the length.
  It tips backward on a hinge at its back end.
- Four or six chunky off-road wheels with deep tread, mudguards, a visible chassis frame, a fuel tank, a toolbox,
  an exhaust stack, grab handles, a spare wheel or a jerrycan rack.
- A low, light stance. Proportions realistic, not exaggerated.

## Hard rules

1. Original design. Copy no shape from any game, film or brand, and no real vehicle exactly. No logos, emblems,
   stars, flags, letters, numbers or markings of any kind. No text on the model.
2. Units: 1 Blender unit = 1 game tile. Length (front to back, scoop included) 1.8, width 0.95, height about 0.8.
3. Axes as glTF expects: the FRONT of the truck (the scoop) points along glTF +Z. In Blender (Z up) that is the -Y
   axis before export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre:
   the centre of the footprint, the lowest point of the wheels at height 0.
4. Triangles: 8,000 to 14,000 in total after export.
5. Named parts (object names in the GLB):
   - `OreLoader` — the root empty, parent of everything.
   - `Body` — cab, chassis, mudguards, details.
   - `Wheels` — all wheels, one object or several objects whose names start with `Wheel`.
   - `Bin` — the hopper. Put the object's origin on its tipping hinge at the back.
   - `Load` — a heap of crystals inside the hopper, a SEPARATE object and a child of `Bin`, so the game can show it
     when full and hide it when empty. The crystals are pale teal-green (about #59C7B8 to #8CF2D9), glassy, with a
     faint emission, in the material `Ore`.
   - `Scoop` — the front bucket with its lift arms, a separate object. Put its origin on the arms' pivot.
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the panels that take the army
   colour (the game tints it). Put `TeamColor` on a few panels visible from above: the cab roof and the hopper's
   outer side panels, about 10–20 % of the visible top area. Give it a mid-grey base colour with the same wear and
   dust as the rest. The other materials are named `Paint` (camouflaged body, textured), `Dark`, `Metal`, `Glass`
   and `Ore` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with the camouflage, panel lines, soft dark edge wear and dust, saved as JPEG
     (quality about 88);
   - optionally one 1024×1024 roughness map (JPEG).
   No other textures. Pack the images into the GLB. The whole GLB must be under 3 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `harvester.glb` in this folder (Y up, apply modifiers, include materials and packed
   images, no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender
   gives each image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have
   a `bufferView` and no `uri`.

## Deliverables in this folder

- `build_harvester.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `harvester.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in a hard noon sun on
  desert ground.
- `NOTES.md` — triangle count, size, file size, the names of objects and materials, what you could not do.
  Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the material names and the file size, and check that every image has a
`bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.
