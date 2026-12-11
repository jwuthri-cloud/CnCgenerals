# Brief: USA harvester (resource hauler)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_harvester.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.

## What it is

The harvester of the USA army in an original sci-fi real-time strategy game. It drives from a resource
field to the base, scoops up ore, carries it in a big bin on its back, and tips it out at the base.
It has no weapon. The player sees it from far above (a camera at 50° down), so it must read at a glance:
a chunky, heavy, wide industrial truck with a big open-top ore bin.

## Look (match the attached reference pictures)

The attached pictures show buildings already in the game. The harvester must look like it comes from the
same factory:

- Painted metal. Main hull: grey-silver steel panels with visible seams and vertical ribs, slightly worn.
- Frames, bumpers, edges of the bin and cab trim: orange paint (about #C8691E), worn at the edges.
- Accents: yellow-and-black hazard stripes (on the bumper and the bin lip), dark charcoal (#2A2C2E) for
  vents, grilles, tyres and undercarriage, light steel for pipes and hydraulic rams.
- Bevelled box shapes, panel lines, vents, rivet strips, hydraulic rams, pipes. Light wear and grime, not rust.
- Chunky, slightly exaggerated proportions: big wheels, thick bumpers, a low wide stance.

## Hard rules

1. Original design. Nothing from Command & Conquer or any other game, film or brand: no copied shapes,
   logos, letters or markings. No text on the model.
2. Units: 1 Blender unit = 1 game tile. Length (front to back) 3.0, width 1.5, height about 1.2 to 1.4.
3. Axes as glTF expects: the FRONT of the truck points along glTF +Z. In Blender (Z up) that is the -Y axis
   before export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre:
   the centre of the footprint, the lowest point of the wheels at height 0.
4. Triangles: 6,000 to 12,000 in total after export.
5. Named parts (object names in the GLB):
   - `Harvester` — the root empty, parent of everything.
   - `Body` — cab, chassis, engine, bumpers.
   - `Wheels` — all wheels (6 or 8) or tracks, one object or several objects whose names start with `Wheel`.
   - `Bin` — the ore bin (tips backward about a hinge at its back; put the object's origin on that hinge).
   - `Load` — a heap of glowing blue-green ore crystals inside the bin, a separate object, so the game can
     show it when full and hide it when empty.
   - `Scoop` — a front scoop or collector arm (optional but wanted).
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the panels that take the
   army colour (the game tints it). Put `TeamColor` on a few large, visible panels on top and sides of the
   cab and bin (about 15–25 % of the visible top area), and give it a mid-grey base colour.
   The other materials are named `Metal`, `Paint`, `Dark`, `Glass`, `Ore` (or a subset).
7. Textures: if you can, bake a 2048×2048 base-colour texture (and a normal or roughness map if you can)
   that shows panel lines, edge wear and grime, with one UV layout for the whole model (Smart UV Project is
   fine), and pack the images into the GLB. If baking fails, fall back to flat PBR colours and say so.
   Never more than 2 texture sets.
8. Export one binary glTF: `harvester.glb` in this folder (Y up, apply modifiers, include materials and
   packed images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_harvester.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `harvester.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script.
- `NOTES.md` — triangle count, size, the names of objects and materials, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count,
the bounding box, the object names and the material names, and fix what does not match this brief.
