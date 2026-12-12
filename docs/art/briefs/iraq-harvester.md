# Brief: Iraq harvester ("Ore Runner")

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The harvester of the Iraqi army in an original real-time strategy game set in 2041, called the "Ore Runner".
Iraq is a regular national army, like the other armies in the game. The Ore Runner drives to a field of ore
crystals, picks them up with a short loader crane, carries a medium load in a tipping bin on its back, and tips it
out at any Iraq building. It has no weapon. It is the FASTEST harvester in the game: a light, quick, unarmoured
wheeled army truck, not a heavy industrial machine.

The player sees it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a
glance: a long, low, fast 4×4 army truck with a bonneted cab at the front, a small folding crane with a grab
behind the cab, and an open tipping bin on the back.

It must look clearly different from the other armies' harvesters: the China Ore Loader (a short, compact
six-wheeled loader in tan camouflage with a scoop at the front) and the Soviet Ore Carrier (a huge olive tracked
armoured hauler with a front collector blade). So: NO front scoop, NO blade, NO tracks, NO camouflage pattern,
NO armour plates. Iraq's signature is the plain sand colour, the long bonnet, the crane with its grab, and a
fast, light stance.

The attached pictures are the game as it looks now (khaki desert ground, hard noon sun, low saturation) and the
Iraq main battle tank of the same army. The Ore Runner must look like it comes from the same army and the same
motor pool as that tank: the same sand paint, the same matte finish.

## Look: grounded modern military realism, NOT a toy, NOT sci-fi

- Paint: desert sand / light tan (about #B8A27A to #C4AE86), the same as the Iraq tank, sun-faded to a paler,
  greyer tone on top surfaces. One colour, no camouflage pattern. Matte: roughness about 0.75–0.85.
- Weathering must be CLEARLY visible from far above (the Iraq tank came out too clean; do more here):
  - a strong khaki-brown dust gradient from the bottom up: wheels, chassis, lower cab and lower bin clearly dirtier
    than the roof;
  - dark grime in crevices and panel lines, oil stains around the engine and the crane base;
  - streaks running down the bin sides from the rim;
  - SOFT, DARK edge wear (dark metal showing through) on hard edges, the bin rim, the grab jaws and the tailgate;
    never a white or bright speckle;
  - the inside of the bin and the grab jaws are scraped bare dark steel.
- Tyres: dark charcoal (#2A2B2A), deep off-road tread, caked with khaki dust. Rims: sand paint, dusty.
- Metal parts (crane rams, pins, tow hooks, exhaust): dull dark steel and gunmetal, not chrome.
- Canvas (cab roof cover if any, tarp roll): olive-drab and khaki, rough.
- Glass: dark green-blue, slightly dusty.
- Low saturation everywhere. No bright colours, no glossy paint, no hazard stripes.
- No text, no numbers, no emblems, no flags, no insignia, no slogans, in any script. Nothing painted on.
- A regular, well-kept army truck. NOT a militia vehicle, NOT a pickup "technical", NO improvised or welded-on
  armour, NO mounted gun.

## Shape

- Running gear: 4 large off-road wheels (4×4) with single tyres and deep tread, high ground clearance, visible
  suspension and axles, mudguards over each wheel. A long wheelbase.
- A conventional bonneted cab at the front (engine under a sloped bonnet ahead of the cab, like a modern military
  utility truck): a two-door cab with a flat windscreen, a brush guard / grille guard on the front, headlights with
  guards, side mirrors, a roof hatch, a short whip antenna.
- Behind the cab: a compact loader crane (knuckle-boom) on a slewing base, folded in its travel position, with a
  small clamshell grab at the tip. The crane is a SEPARATE object (see below).
- On the back, about 40 % of the length: an open-top tipping bin with sloped sides, a reinforced rim and a tailgate;
  it tips backward on a hinge at its back end, lifted by a hydraulic ram under its front.
- Details: a chassis frame, a fuel tank and a toolbox on the sides between the wheels, an exhaust stack behind the
  cab, jerry can holders, a spare wheel, grab handles, steps up to the cab, tow hooks, a rolled tarp on the bin
  front. Not overloaded with stowage: it must still look light and quick.
- A low, light, slightly forward-leaning stance. Realistic proportions, not exaggerated.

## Hard rules

1. Original design. Copy no shape from any game, film, kit or brand, and no real vehicle exactly. No logos,
   emblems, letters, numbers or markings of any kind.
2. Units: 1 Blender unit = 1 game tile. Length (front bumper to the rear of the bin) 2.1, width about 0.95,
   height about 0.85 (to the cab roof; the antenna may stick out higher).
3. Axes as glTF expects: the FRONT of the truck (bonnet) points along glTF +Z. In Blender (Z up) that is the -Y
   axis before export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre:
   the centre of the footprint, the lowest point of the wheels at height 0.
4. Triangles: 10,000 to 16,000 in total after export.
5. Named parts (object names in the GLB):
   - `OreRunner` — the root empty, parent of everything.
   - `Body` — cab, bonnet, chassis, mudguards, tanks, details.
   - `Wheels` — all wheels, one object or several objects whose names start with `Wheel`.
   - `Bin` — the tipping bin. Put the object's origin on its tipping hinge at the back.
   - `Load` — a heap of ore inside the bin, a SEPARATE object and a child of `Bin`, so the game can show it when
     full and hide it when empty: rough raw ore chunks with some muted blue-green crystals, faintly glowing, not
     neon, in the material `Ore`.
   - `Scoop` — the loader crane with its grab, a separate child of the root. Put its origin on the crane's
     slewing pivot (vertical axis at the base).
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the panels that take the army
   colour (the game tints it). Put `TeamColor` on a few panels visible from above: the cab roof and the bin's outer
   side panels, about 10–20 % of the visible top area. Give it a mid-grey base colour with the same wear and dust
   as the rest. The other materials are named `Paint` (textured body), `Dark`, `Metal`, `Glass` and `Ore` (or a
   subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with panel lines, soft dark edge wear, grime and the dust gradient, saved as
     JPEG (quality about 88);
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
