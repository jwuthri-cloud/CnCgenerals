# Brief: USA Attack Helicopter

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.
Reference pictures in this folder: `ref-1-usa-tank.png` (picture 1) and `ref-2-usa-flight-line.png` (picture 2).

## What it is

The "Attack Helicopter" of the USA army in an original real-time strategy game set in 2041. It hovers, stays in
the field and fires rockets at ground targets. The USA army fights with few, expensive, precise units; this is one
of them.

The player sees it from far above (a camera at 50° down), mostly from the top, in flight. It must read at a
glance: its outline from above is what matters most.

## Look of the USA air arm: grounded modern military, NOT a toy, NOT sci-fi

Picture 1 is the USA tank and picture 2 the USA Flight Line, both already made and approved for this game: this
aircraft belongs to the same army (same tan paint, same wear, same level of detail). The game is a sun-baked desert
battlefield under a hard noon sun, with low saturation.

- Paint: flat coyote tan / khaki, ONE colour (about #A89270 to #9C8762), matte (roughness about 0.7-0.85),
  sun-bleached a little lighter on the top surfaces. Olive drab (about #5E6146) on a few panels only: weapon pods,
  intake lips, an access panel or two. Dark gunmetal (about #2E2F2C) for the gun, the exhausts, rotor hubs, tyres,
  sensor windows and antennas. Canopy glass: dark smoky green-grey, slightly reflective, framed in tan.
- The USA tell from above: faceted, angular surfaces with sharp chines along the fuselage sides (flat facets
  meeting at crisp edges, NOT round tubes), clean outlines, nothing hanging loose.
- Wear: soft dark edge wear on leading edges, panel edges and walkways (never a white speckle), exhaust soot
  streaks, dust and grime heavier on the lower surfaces and the landing gear, faint oil streaks behind access
  panels. Readable panel lines, fastener rows, small access hatches. No rust.
- No text, no numbers, no emblems, no stars, no roundels, no flags, no insignia, no stripes of national colours,
  no warning stencils.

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

- A narrow, faceted fuselage: flat side panels meeting at sharp chines, a sharp faceted nose. Tandem two-seat
  cockpit (the gunner in front, the pilot behind and higher), under ONE faceted canopy of flat panes.
- Engines buried in the fuselage behind the mast, under faceted cowlings with flush grilles on top and two angled
  exhaust slots pointing up and outward (no round podded nacelles).
- A five-blade main rotor on a short faceted mast fairing. Rotor diameter about 1.75 (see the hard rules).
- Two short faceted stub wings with a slight downward slope (anhedral), each carrying ONE large rocket pod
  (a faceted pod with many small tube mouths at its front) and a small sensor fairing at the wing tip.
- A three-barrel rotary cannon in a small chin turret under the nose (`Turret` and `Gun`).
- A long faceted tailboom with a swept, slightly canted fin at the end, an open four-blade tail rotor on the RIGHT
  side of the fin, and a small horizontal stabiliser.
- Landing gear: a pair of SKIDS on two cross tubes, not wheels.
- Small details: antennas, a sensor window above the nose, steps, access panels, a wire cutter above the canopy.

## Hard rules

1. Original design. Copy no shape from any game (nothing from Command & Conquer, Red Alert, StarCraft or any other
   strategy game), film, kit or brand, and no real aircraft exactly (no Apache, Tiger, Comanche, Mi-24, Mi-28,
   Ka-50/52, Kiowa, A-10, Su-25, F-16, F-22, F-35, MiG, Mirage, Rafale, MQ-9, GJ-11 or any other). No logos, emblems,
   roundels, stars, flags, letters, numbers or markings of any kind. No text on the model.
2. Units: 1 Blender unit = 1 game tile. Overall length from the nose to the back of the tail rotor 2.0; main
   rotor diameter 1.75 (the blades at rest, one blade pointing straight back along the tail); fuselage width
   without the wings about 0.3, span of the stub wings with pods about 0.75; height to the top of the rotor hub
   about 0.6. The longest horizontal side of the whole model is 2.0 (this is its `lengthTiles`).
3. Axes as glTF expects: the FRONT (the nose) points along glTF +Z. In Blender (Z up) that is the -Y axis before
   export with the default "+Y up" export option. Pivot (origin of the root) on the ground directly below the
   centre of mass (about the middle of the fuselage, under the rotor mast for a helicopter), with
   the bottom of the skids or wheels at height 0 (landed): nothing below height 0.
4. Triangles: 6,000 to 10,000 in total after export, all nodes together.
5. Named parts (object names in the GLB):
   - `UsaAttackHelicopter` - the root empty, parent of everything.
   - `Body` - the fuselage and every fixed part not listed below, a child of the root.
   - `Rotor` - the main rotor (blades and hub), a separate child of `Body`, origin on the mast axis at the hub,
     so it spins about its own vertical axis.
   - `TailRotor` - the tail rotor, a separate child of `Body`, origin at its hub, on its spin axis (sideways).
   - `Turret` - the chin turret, a separate child of `Body`, origin on its vertical turning axis.
   - `Gun` - the rotary cannon, a child of `Turret`, origin on its elevation (pitch) axis, pointing straight
     forward at rest.
   Moving parts are separate objects with their origin on their axis, in their rest pose, with zero rotation.
6. Materials: at most 5. One is named exactly `TeamColor`: the panels that take the army colour (the game tints
   it): the top of the stub wings, the cowling panels behind the mast and a band on the tail fin. About 8-12 % of the area seen from straight above, no more. Mid-grey base colour (about #9A9A9A)
   with the same wear and dust as the rest. Plain colour only: no emblem, no stripes pattern, no flag. The others
   are named `Paint` (the painted skin, textured), `Dark`, `Metal` and `Glass` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048x2048 base-colour texture with the paint scheme, panel lines, soft dark edge wear, soot and dust, saved
   as JPEG (`export_image_format='JPEG'`, quality about 88); optionally one roughness map of at most 1024x1024.
   No other textures. Pack the images into the GLB. The whole GLB must be under 4 MB. If baking fails, fall back
   to flat PBR colours and say so.
8. Export one binary glTF: `attack-helicopter.glb` in this folder (Y up, apply modifiers, keep the hierarchy and the names
   above, include materials, packed images and empties, no cameras, no lights, no animation). Export with
   `export_keep_originals=False`: with `True`, Blender gives each image both a `uri` and a `bufferView`, and the
   game refuses the file. Each image in the GLB must have a `bufferView` and no `uri`.

## Deliverables in this folder

- `build.py` - the full, rerunnable Blender script (builds the scene from empty and exports).
- `attack-helicopter.glb` - the model.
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
