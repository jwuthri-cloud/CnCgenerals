# Brief: China Drone Bomber

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.
Reference pictures in this folder: `ref-1-china-tank.png` (picture 1) and `ref-2-china-drone-hangar.png` (picture 2).

## What it is

The "Drone Bomber" of the China army in an original real-time strategy game set in 2041: a slow, large unmanned
bomber, the largest drone of the China army. It flies one run along a line, drops four bombs from its internal bay,
then flies home to the Drone Hangar (picture 2).

The player sees it from far above (a camera at 50° down), mostly from the top, in flight. It must read at a
glance: its outline from above is what matters most.

## Look of the China air arm: grounded modern military, NOT a toy, NOT sci-fi

Picture 1 is the China tank and picture 2 the China Drone Hangar, both already made and approved for this game:
this drone belongs to the same army (same camouflage, same wear, same level of detail). The game is a sun-baked
desert battlefield under a hard noon sun, with low saturation.

- Paint: pale sand-grey base (about #A8A08C), matte (roughness about 0.7-0.85), with a disruptive pattern of large
  ANGULAR blotches in dark olive (about #4E5138) and dark brown (about #5A4632) covering about 35-45 % of the top
  surfaces, soft-edged, not pixel noise: the same scheme as the China tank.
- The China tell from above: UNMANNED. No cockpit, no canopy, no windows for a crew anywhere. A smooth, blended
  body that flows into the wing; a small dark sensor window (dark green-blue glass, a flat diamond or a small
  faceted ball) under or on the nose; a short whip antenna and a flush satellite-link bump on the spine.
- Dark charcoal (about #2A2B2A) for the intake mouth, the exhaust, the sensor housing and small rubber parts. Small
  metal parts: dark worn steel.
- Wear: soft dark edge wear on leading edges and panel edges (never a white speckle), exhaust soot, dust and grime
  heavier on the lower surfaces, faint streaks behind vents. Readable panel lines and access hatches.
- No text, no numbers, no emblems, no stars, no roundels, no flags, no insignia, no warning stencils.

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

- A broad, deep, unmanned central body (NO canopy) with a rounded blunt nose, a dark sensor ball under the nose,
  and two long bomb-bay doors on the belly (closed, part of `Body`).
- A long, STRAIGHT, high-mounted, tapered wing with a high aspect ratio (it is wider than the aircraft is long).
- TWIN TAIL BOOMS running back from the wing, joined at their ends by a horizontal tailplane, with a fin on each
  boom.
- Two turbofan engine pods mounted ON TOP of the inner wing, one each side of the body, with dark intakes and
  round nozzles, soot behind them.
- Landing gear down (a nose wheel and two main wheels under the body, doors open), as a separate node `Gear` so
  the game can hide it in flight.
- Small details: a large satellite-link dome on the spine, antennas, access panels, vents.
- It must read as the heaviest drone: the wide straight wing, the twin booms and the two pods are its outline.

## Hard rules

1. Original design. Copy no shape from any game (nothing from Command & Conquer, Red Alert, StarCraft or any other
   strategy game), film, kit or brand, and no real aircraft exactly (no Apache, Tiger, Comanche, Mi-24, Mi-28,
   Ka-50/52, Kiowa, A-10, Su-25, F-16, F-22, F-35, MiG, Mirage, Rafale, MQ-9, GJ-11 or any other). No logos, emblems,
   roundels, stars, flags, letters, numbers or markings of any kind. No text on the model.
2. Units: 1 Blender unit = 1 game tile. Wingspan 2.0; overall length from the nose to the back of the tail
   booms about 1.45; height on its gear about 0.45. The longest horizontal side of the whole model is 2.0 (this is
   its `lengthTiles`).
3. Axes as glTF expects: the FRONT (the nose) points along glTF +Z. In Blender (Z up) that is the -Y axis before
   export with the default "+Y up" export option. Pivot (origin of the root) on the ground directly below the
   centre of mass (about the middle of the fuselage, under the rotor mast for a helicopter), with
   the bottom of the wheels at height 0 (landed, gear down): nothing below height 0.
4. Triangles: 5,000 to 9,000 in total after export, all nodes together.
5. Named parts (object names in the GLB):
   - `ChinaDroneBomber` - the root empty, parent of everything.
   - `Body` - the fuselage and every fixed part not listed below, a child of the root.
   - `Gear` - the landing gear (all legs, wheels and their doors), a separate child of `Body`.
   - `Exhaust` and `Exhaust2` - EMPTIES at the centre of the left and the right engine nozzle exit, children of
     `Body`, not rotated (a later engine-glow effect starts there and points backward).
   Moving parts are separate objects with their origin on their axis, in their rest pose, with zero rotation.
6. Materials: at most 5. One is named exactly `TeamColor`: the panels that take the army colour (the game tints
   it): the outer wing panels (tips) and the tailplane between the booms. About 8-12 % of the area seen from straight above, no more. Mid-grey base colour (about #9A9A9A)
   with the same wear and dust as the rest. Plain colour only: no emblem, no stripes pattern, no flag. The others
   are named `Paint` (the painted skin, textured), `Dark`, `Metal` and `Glass` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048x2048 base-colour texture with the paint scheme, panel lines, soft dark edge wear, soot and dust, saved
   as JPEG (`export_image_format='JPEG'`, quality about 88); optionally one roughness map of at most 1024x1024.
   No other textures. Pack the images into the GLB. The whole GLB must be under 4 MB. If baking fails, fall back
   to flat PBR colours and say so.
8. Export one binary glTF: `drone-bomber.glb` in this folder (Y up, apply modifiers, keep the hierarchy and the names
   above, include materials, packed images and empties, no cameras, no lights, no animation). Export with
   `export_keep_originals=False`: with `True`, Blender gives each image both a `uri` and a `bufferView`, and the
   game refuses the file. Each image in the GLB must have a `bufferView` and no `uri`.

## Deliverables in this folder

- `build.py` - the full, rerunnable Blender script (builds the scene from empty and exports).
- `drone-bomber.glb` - the model.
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
