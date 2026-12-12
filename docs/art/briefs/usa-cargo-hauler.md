# Brief: USA Cargo Hauler (resource harvester truck)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_hauler.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.

## What it is

The harvester of the USA army in an original real-time strategy game set in a present-day desert war. It
drives from a resource field to the base, loads ore, carries it in a container on its back and tips it out at
the base. It has no weapon. Medium load, fast for its size. The player sees it from far above (a camera about
50° down, the truck about 120 pixels long on screen), so it must read at a glance: a heavy, armoured,
eight-wheeled military truck with an armoured cab and a big open-top ore container.

It belongs to the same army as the USA main battle tank in the second attached picture: same paint, same
wear, same kind of detail. It must NOT look like the other armies' harvesters:
- not tan camouflage, not six wheels, no front scoop (that is another army's truck);
- not tracked, no dozer blade (another army);
- not a light, small, fast pickup (another army).
So: plain (not camouflage) paint, EIGHT wheels on four axles, an armoured cab, and a loader crane.

## Look: grounded modern military

Not a toy, not sci-fi, not industrial. It must look like a real, used, present-day Western heavy military
truck, but its exact shape is your own design (see the hard rules).

- Paint: flat desert tan / khaki (about #B59E76 to #A89270), low saturation, matte, on the cab, chassis
  and fenders. The ore container in olive drab (about #5E6146). Dark gunmetal (about #2E2F2C) for tyres,
  undercarriage, grilles, exhaust, hydraulic cylinders' bodies, crane grab. Steel (about #8A8A84, worn) only
  for hydraulic rods, hinges and the container floor edge.
- Wear: chipped and worn paint on the edges, heavy dust and dried mud toward the bottom (tyres, wheel wells,
  chassis rails, lower cab and container sides are the dirtiest), lighter sun-bleached top surfaces, soot at
  the exhaust. No rust.
- Readable panel lines, armour-plate seams, bolt rows, lifting eyes, tow hooks, headlight guards, grab
  handles, a spare tyre, jerry cans or stowage boxes, mirrors.
- No orange, no yellow, no hazard stripes, no emblems, no text, no numbers.
- The first attached picture is the game at its current look: sun-baked desert ground under a hard noon sun.
  The truck must sit in that light without looking bright or plastic. Keep colours muted.

### Shape (in the spirit of a modern Western heavy 8x8 military truck)

- Cab at the front: a flat-fronted armoured cab with small thick windows (dark glass with armour frames),
  a short bonnet or none, a roof hatch, mirrors on armoured arms, a heavy front bumper with a winch and tow
  eyes, mud flaps.
- Chassis: four axles, two steering at the front and two at the back, big off-road tyres with a chunky tread
  (modelled or textured), visible wheel hubs, flat fenders over the wheels, side stowage boxes, fuel tank,
  steps to the cab.
- Behind the cab: a folding loader crane (knuckle boom) folded flat, with a clamshell or orange-peel grab
  (dark gunmetal) at its end. This is how the truck loads ore.
- Ore container on the back: a strong open-top box with sloped sides and a reinforced top rim, ribs on the
  sides, a rear tailgate. It tips backward about a hinge at its back (hook-lift / dump style), with a
  hydraulic ram under its front end.
- Load: a heap of ore in the container: rough angular rocks and crystals in a muted grey-blue-green mineral
  colour (about #6F8C86, slightly brighter than the rest, a little emissive at most, not neon).

## Hard rules

1. Original design. Nothing copied from Command & Conquer or any other game, film, kit or brand: no copied
   shapes from a specific real truck model either (take the general idea, not the exact outline of a known
   vehicle). No text, no numbers, no insignia, no flags.
2. Units: 1 Blender unit = 1 game tile. Length (front bumper to rear) 3.0, width over the tyres about 1.2,
   height to the cab roof about 1.0 (container rim and crane may go up to about 1.15; mirrors, antenna and
   hatch rims do not count, keep them under 1.3).
3. Axes as glTF expects: the FRONT of the truck points along glTF +Z. In Blender (Z up) that is the -Y axis,
   with the default "+Y up" export option. Pivot of the root at the ground centre of the footprint: the centre
   of the bounding box seen from above, the lowest point of the tyres at height 0.
4. Triangles: 12,000 to 16,000 in total after export (aim at about 15,000).
5. Named parts (object names in the GLB):
   - `Harvester` — the root empty, parent of everything.
   - `Body` — cab, chassis, fenders, bumpers, stowage, everything that is not listed below.
   - `Wheels` — all eight wheels: one object, or several objects whose names start with `Wheel`.
   - `Bin` — the ore container (its object origin on the tipping hinge at its back, at the hinge height).
   - `Load` — the ore heap inside the container, a separate object, a child of `Bin`, so the game can show
     it when full and hide it when empty.
   - `Scoop` — the loader crane with its grab, a separate object (origin at the crane's base pivot).
6. Materials: at most 6. One must be named exactly `TeamColor`: the parts that take the army colour (the game
   tints them). Put it on a few panels that read from above: for example the cab roof panel and a stripe on
   the top rim of the container. About 8–12 % of the visible top area, no more: the truck must stay
   tan and olive. Give it a light grey base colour (#9A9A9A) and the same wear as the rest. The other
   materials are named `Paint`, `Olive`, `Dark`, `Metal`, `Glass`, `Ore` (pick at most 5 of them; the ore
   may share a material if you need the slot, for example with vertex colour or the baked texture).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048×2048 base colour that shows the panel lines, edge wear, dust and grime, and a 1024×1024 roughness map.
   A normal map (1024 or 2048) for panel lines and bolts is welcome if you can bake it. Pack the images into
   the GLB. Export the colour images as JPEG (glTF export option `export_image_format='JPEG'`), the normal map
   may stay PNG. The whole GLB must stay under 5 MB. If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `hauler.glb` in this folder (Y up, apply modifiers, keep the object hierarchy and
   the names above, include materials and packed images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_hauler.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `hauler.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, under a hard warm sun on a sandy ground,
  made by the same script.
- `NOTES.md` — triangle count, size, file size, the names of objects and materials with their parents, the
  `Bin` hinge position, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names with their parents and the material names, and fix what does not match this
brief. Look at your preview next to the tank picture: if the truck reads as a toy (too clean, too saturated,
too rounded) or not as the same army as the tank, fix it.
