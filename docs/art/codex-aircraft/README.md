# The eleven milestone-1 aircraft, made by Codex (GPT-6.3 Astra) in Blender

Date: 2026-12-12. The aircraft of `docs/design/milestone-1.md` (sections 2.2 to 2.5, air rules in 3.5, stats in 4.1),
one brief each in `docs/art/briefs/`, one report each in `docs/art/codex-<faction>-<id>/`. Phase-2 aircraft
(Tiltrotor, Sky Picket, Lift Helicopter) are not made.

| Faction | Aircraft | Model id | lengthTiles | Triangles | MB | Moving parts and empties |
|---|---|---|---|---|---|---|
| USA | Attack Helicopter | `usa-attack-helicopter-codex` | 2.0 | 9,106 | 1.41 | Rotor, TailRotor, Turret, Gun |
| USA | Strike Jet | `usa-strike-jet-codex` | 2.1 | 8,176 | 1.47 | Gear, Exhaust, Exhaust2 |
| China | Strike Drone | `china-strike-drone-codex` | 1.25 | 5,660 | 0.34 | Exhaust |
| China | Escort Drone | `china-escort-drone-codex` | 1.05 | 4,956 | 0.32 | Exhaust |
| China | Spotter Drone | `china-spotter-drone-codex` | 0.8 | 4,406 | 0.32 | Props (Prop1-4), Turret (camera) |
| China | Drone Bomber | `china-drone-bomber-codex` | 2.0 | 8,412 | 0.70 | Gear, Exhaust, Exhaust2 |
| Soviet | Assault Helicopter | `soviet-assault-helicopter-codex` | 2.2 | 9,740 | 1.39 | Rotor, TailRotor, Turret, Gun |
| Soviet | Heavy Gunship | `soviet-heavy-gunship-codex` | 2.4 | 9,766 | 1.46 | Rotor, TailRotor, Turret, Gun |
| Iraq | Ground Attack Jet | `iraq-ground-attack-jet-codex` | 1.9 | 7,214 | 0.92 | Gear, Exhaust, Exhaust2 |
| Iraq | Pursuit Jet | `iraq-pursuit-jet-codex` | 1.8 | 8,672 | 1.00 | Gear, Exhaust |
| Iraq | Scout Helicopter | `iraq-scout-helicopter-codex` | 1.6 | 7,964 | 1.03 | Rotor, TailRotor, Turret, Gun |

All: front along glTF +Z, the root on the ground below the centre of mass, wheels, skids or belly skids at height 0,
five materials (`Paint`, `Dark`, `Metal`, `Glass`, `TeamColor`), `TeamColor` 8.9 to 11.7 % of the top view (Codex's
depth-buffer count), one baked JPEG base colour (2048, or 1024 for the three small drones) in a `bufferView`, no `uri`.
`lengthTiles` is the longer horizontal side of the whole model (the wingspan for the Drone Bomber).

## How they were made

One Codex run per aircraft (`codex exec -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -s workspace-write`) in
an empty folder outside git, with the faction's tank and air building as pictures. The first aircraft of each
faction (USA Attack Helicopter, China Strike Drone, Soviet Assault Helicopter, Iraq Ground Attack Jet) was made
first; the others got its script and previews as the style reference of the same air arm. Every run finished with
its own checks passing; no hand fix. Each script was read before it was used: only `bpy`, `mathutils` and the
standard library, writing only in its own folder.

## The four air arms from above

- USA: flat coyote tan, faceted chined surfaces, olive weapon pods, framed flat-pane canopies.
- China: unmanned (no canopy anywhere), sand-grey with angular olive and brown blotches like the China tank.
- Soviet: the darkest, faded olive, boxy bolted armour, broad rotor blades, box dust filters.
- Iraq: pale sand with soft light-brown bands, slim outlines, dark anti-glare panels and clear canopies.

## Pictures (rendered with `tools/art/render_views.py`, each model at its `lengthTiles`)

- `<faction>-top.jpg`, `<faction>-rts50.jpg`, `<faction>-front34.jpg`: each faction's aircraft next to its tank
  (USA 2.3, China 2.2, Soviet 2.8, Iraq 2.2 tiles). `<faction>-top-game-size.jpg` and `-rts50-game-size.jpg`: the
  same scaled to about 40-50 pixels per tile (an estimate from the camera framing, not measured in the game).
- `all-top.jpg`, `all-rts50.jpg`, `all-front34.jpg`: all eleven in a row (USA, China, Soviet, Iraq);
  `all-top-game-size.jpg`: the top row cropped, about 50 pixels per tile.

## Weak points

- USA and Iraq are both tan: the Iraq light-brown bands are low contrast, so at game size a USA and an Iraq
  helicopter can be told apart by shape more than by colour.
- Iraq Ground Attack Jet: the forward fuselage is pinched thin ahead of the intakes; it reads as a long neck.
- China Drone Bomber: the body and nose are bulbous and the wing is mid-set, a little toy-like next to the others.
- Untinted `TeamColor` reads near-white in the renders; the game tints it.
- The game does not use them yet: no unit types, no rotor spin, no gear hiding, no engine glow.
