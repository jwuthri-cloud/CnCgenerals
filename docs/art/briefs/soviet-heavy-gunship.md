# Brief: Soviet Heavy Gunship

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.
Reference pictures in this folder: `ref-1-soviet-tank.jpg` (picture 1) and `ref-2-soviet-rotor-pad.jpg` (picture 2).

## What it is

The "Heavy Gunship" of the Soviet army in an original real-time strategy game set in 2041: a very tough,
very large armoured helicopter, a flying tank. A big twin-barrel autocannon fires at infantry and light vehicles.
It is the slowest and heaviest aircraft of the game.

The player sees it from far above (a camera at 50° down), mostly from the top, in flight. It must read at a
glance: its outline from above is what matters most.

## Look of the Soviet air arm: grounded modern military, NOT a toy, NOT sci-fi

Picture 1 is the Soviet tank and picture 2 the Soviet Rotor Pad, both already made and approved for this game: this
helicopter belongs to the same army (same olive steel, same weathering, same level of detail). The setting is 2041,
in a timeline where the Soviet Union never broke up: its army is the old heavy army with new tools. The game is a
sun-baked desert battlefield under a hard noon sun, with low saturation.

- Paint: faded dark olive-drab / steel-green (about #4A5038 to #565C44), sun-bleached to a lighter, greyer tone on
  the top surfaces. Matte: roughness about 0.75-0.85. A slightly lighter grey-green (about #6A6E58) on the bolted
  armour plates so they read as add-on plates.
- The Soviet tell from above: the darkest aircraft, heavy and boxy, wide armoured bodies with bolted plates and
  rivet rows, flat armoured glass panes (thick, dark green-tinted, in heavy frames, never a bubble), broad rotor
  blades, big box-shaped dust filters over the engine intakes.
- Weathering: rust streaks running down from bolts, hinges and the edges of the armour plates; exhaust soot
  blackening behind the engine exhausts; oil streaks on the engine cowlings; khaki dust heavier on the lower
  surfaces and the wheels. Edge wear SOFT and DARK (dark metal and rust showing through), never a white speckle.
- Metal parts (gun barrels, rotor hub, rocket tube mouths): dark gunmetal, worn, not chrome. Tyres dark grey rubber
  with dust.
- No text, no numbers, no emblems, no stars, no flags, no insignia of any real or fictional army, no stencils.

## The four air arms must be easy to tell apart from above

The player sees aircraft almost only from the top (a camera 50° down, an aircraft about 60 to 120 pixels long on
screen). Each army's aircraft share one look, and the four looks differ at a glance:

- **USA (Reach)**: flat coyote tan, one colour, with a few olive-drab panels. Crisp, faceted, angular surfaces with
  sharp chines, like cut plates: the cleanest, most refined outlines. Manned, with faceted flat-paned canopies.
- **China (Scale)**: pale sand-grey with large angular dark-olive and dark-brown blotches (like the China tank).
  All UNMANNED: no cockpit and no canopy anywhere; smooth blended bodies, small dark sensor windows.
- **Soviet (Steel)**: faded dark olive-drab, the darkest of the four. Heavy, boxy, armoured, bolted plates and
  rivets, flat armoured glass panes, broad rotor blades. Helicopters only.
- **Iraq (Stride)**: the palest: light desert sand with large soft-edged wavy bands of light brown. Slim, long,
  fast outlines. Manned, with clear canopies framed in dark grey.

## Shape

- A massive, WIDE armoured hull, clearly wider and longer than the Assault Helicopter: thick bolted armour plates,
  an armoured tub under the cockpit, a side-by-side armoured cockpit with small, thick flat panes in heavy frames.
- Two big armoured engine pods on both sides of the hull top, each with a box-shaped dust filter at the front and
  a large exhaust deflector at the back that turns the exhaust outward, soot around it.
- A SIX-blade main rotor with broad blades on a thick mast with a large hub. Rotor diameter about 2.15.
- A large chin turret with a TWIN-BARREL autocannon (two thick barrels side by side, muzzle brakes), as `Turret`
  and `Gun`.
- Two side sponsons (short, thick armoured boxes on the hull sides) holding ammunition drums, with a step on top.
  No rocket pods: it is a gun platform.
- A broad, short tailboom ending in a horizontal tailplane with TWIN FINS at its ends, and a four-blade tail rotor
  on the RIGHT side of the boom end.
- Fixed tricycle landing gear with large, heavy tyres on sturdy legs.
- Small details: armour bolts, rivet rows, grab handles, antennas, a searchlight, an armoured hatch on the roof.

## Hard rules

1. Original design. Copy no shape from any game (nothing from Command & Conquer, Red Alert, StarCraft or any other
   strategy game), film, kit or brand, and no real aircraft exactly (no Apache, Tiger, Comanche, Mi-24, Mi-28,
   Ka-50/52, Kiowa, A-10, Su-25, F-16, F-22, F-35, MiG, Mirage, Rafale, MQ-9, GJ-11 or any other). No logos, emblems,
   roundels, stars, flags, letters, numbers or markings of any kind. No text on the model.
2. Units: 1 Blender unit = 1 game tile. Overall length from the nose to the back of the tail 2.4; main rotor
   diameter 2.15 (the blades at rest, one blade pointing straight back along the tail); hull width with the
   sponsons about 0.75; height to the top of the rotor hub about 0.75. The longest horizontal side of the whole
   model is 2.4 (this is its `lengthTiles`).
3. Axes as glTF expects: the FRONT (the nose) points along glTF +Z. In Blender (Z up) that is the -Y axis before
   export with the default "+Y up" export option. Pivot (origin of the root) on the ground directly below the
   centre of mass (about the middle of the fuselage, under the rotor mast for a helicopter), with
   the bottom of the skids or wheels at height 0 (landed): nothing below height 0.
4. Triangles: 7,000 to 10,000 in total after export, all nodes together.
5. Named parts (object names in the GLB):
   - `SovietHeavyGunship` - the root empty, parent of everything.
   - `Body` - the fuselage and every fixed part not listed below, a child of the root.
   - `Rotor` - the main rotor (blades and hub), a separate child of `Body`, origin on the mast axis at the hub,
     so it spins about its own vertical axis.
   - `TailRotor` - the tail rotor, a separate child of `Body`, origin at its hub, on its spin axis (sideways).
   - `Turret` - the chin turret, a separate child of `Body`, origin on its vertical turning axis.
   - `Gun` - the twin autocannon, a child of `Turret`, origin on its elevation (pitch) axis, pointing straight
     forward at rest.
   Moving parts are separate objects with their origin on their axis, in their rest pose, with zero rotation.
6. Materials: at most 5. One is named exactly `TeamColor`: the panels that take the army colour (the game tints
   it): the tops of the two sponsons, the two dust-filter lids and the twin tail fins. About 8-12 % of the area seen from straight above, no more. Mid-grey base colour (about #9A9A9A)
   with the same wear and dust as the rest. Plain colour only: no emblem, no stripes pattern, no flag. The others
   are named `Paint` (the painted skin, textured), `Dark`, `Metal` and `Glass` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048x2048 base-colour texture with the paint scheme, panel lines, soft dark edge wear, soot and dust, saved
   as JPEG (`export_image_format='JPEG'`, quality about 88); optionally one roughness map of at most 1024x1024.
   No other textures. Pack the images into the GLB. The whole GLB must be under 4 MB. If baking fails, fall back
   to flat PBR colours and say so.
8. Export one binary glTF: `heavy-gunship.glb` in this folder (Y up, apply modifiers, keep the hierarchy and the names
   above, include materials, packed images and empties, no cameras, no lights, no animation). Export with
   `export_keep_originals=False`: with `True`, Blender gives each image both a `uri` and a `bufferView`, and the
   game refuses the file. Each image in the GLB must have a `bufferView` and no `uri`.

## Deliverables in this folder

- `build.py` - the full, rerunnable Blender script (builds the scene from empty and exports).
- `heavy-gunship.glb` - the model.
- `preview.png` - one render from 50° above, front three-quarter, made by the same script, in a hard noon sun on
  desert ground.
- `preview-top.png` - the same model seen from straight above (orthographic), on the same ground: the view the
  player sees most. Check that it reads as this aircraft and as this army.
- `NOTES.md` - triangle count (in all and per node), size, file size, the names of objects, parents and materials,
  the origins of the moving parts and empties, the `TeamColor` share of the top view, what you could not do. Write
  it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the origins of the moving parts and empties, the material names and
the file size, and check that every image has a `bufferView` and no `uri`. Use tolerances of about 0.03 for
sizes. Look at your top preview next to the reference pictures: if it reads as a toy (too clean, too saturated,
too rounded), as sci-fi, or not as the same army, fix it. Fix what does not match this brief.
