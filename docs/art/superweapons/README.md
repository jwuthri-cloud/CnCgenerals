# Superweapon animations (visual-only preview)

The launch and strike animations of the four superweapons of `docs/design/milestone-1.md`, section 3.6. Since slice 10
the rules have the superweapons, and in a match `unity/Assets/Rts/Game/SuperweaponViews.cs` plays these animations for
each use the simulation starts, wound on so that the impacts come with the simulation's shots (the impact points of the
animation are its own seeded points near the target; projectiles are grey stand-ins in a match; the Reserve Depot shows
no convoy, because the simulation's own units appear). The preview below still plays them on their own.

- Effects: `unity/Assets/Rts/Game/SuperweaponFx.cs`. One instance plays one use: it takes the building's view, the target
  point, the ground and the match's `FxView`, and is advanced by the frame time. Node poses are functions of time and of
  the node names of the Codex models; particles go into the same `FxView` as the battle effects; impact points come
  from a seeded source. Slice 10 can start the same animation from the simulation.
- Preview: `unity/Assets/Rts/Game/SuperweaponPreview.cs`, a component next to a `MatchBoot`. It stops the match clock at
  the start of seed 4 on `spike-crossing` (watch mode), places the four buildings in the middle of the map and plays
  them one after another, in a loop, with the game camera. Editor menu: **Rts > Superweapons > Play preview**.
- Capture: the play-mode test `Rts.Tests.Play.SuperweaponCaptureTests` (marked Explicit, so the test round skips it)
  steps each animation at 30 frames a second, draws eight frames at 1920 x 1080 with the game camera (two of them
  close-ups at the closest zoom, over the building) and writes one 4 x 2 contact sheet per superweapon here, at half
  size. Run it from the repository root (Unity closed):

  ```
  <Unity 6000.3 editor> -batchmode -projectPath unity -runTests -testPlatform PlayMode \
    -testFilter Rts.Tests.Play.SuperweaponCaptureTests -testResults unity/Report/logs/superweapons.xml
  ```
- Projectiles: Codex models `usa-glide-body-codex`, `china-loitering-munition-codex` and `soviet-heavy-shell-codex`
  (`docs/art/codex-usa-glide-body/` and so on, under 2,000 triangles each). Without a model the effect falls back to a grey
  capsule.

## Contact sheets

Read left to right, then top to bottom. Times are seconds after the order.

Close-ups are marked *c*.

| Sheet | Frames at | What happens |
|---|---|---|
| `usa-glide-strike-silo-codex.jpg` | 1.5, 2.8 *c*, 3.3 *c*, 3.7, 7.5, 8.88, 9.6, 12 | `HatchL`/`HatchR` slide 0.8 out (0.3-1.7); `Missile` rises (1.6-3.0); ignition at 3.0 with a ground billow and a smoke column; out of view by about 6; 3 s marker at the target 6-9 (radius 2.5); the glide body dives in 8.5-9.0, steep, with a glowing trail; impact at 9.0: flash, shock ring, dust wave, dust column, scorch, light and camera shake |
| `china-swarm-launcher-codex.jpg` | 1.15 *c*, 1.7 *c*, 2.9, 4.8, 6.9, 10.6, 13, 16.2 | `Hatches` lift and `Crane` travels back (0-1); 24 munitions pop out in 4 volleys of 6 (1.0, 1.6, 2.2, 2.8) with puffs; they loiter as a loose swarm over the target (each at its own speed and radius, a few the other way round); marker 3-6 (radius 8); they pitch over and dive one by one, hits at 6.0 + 0.5 i (24 over 12 s) at seeded points within 8 tiles |
| `soviet-siege-cannon-codex.jpg` | 2.2, 3.0 *c*, 3.86, 5.0, 6.3, 7.86 *c*, 10.4, 15.0 | `Turret` turns to the target (0.3-2.3), `Gun` rises 12 degrees (1.3-2.8); shots at 3.8, 7.8, 11.8 (4 s apart): muzzle blast, smoke ring, recoil, dust round the pit, `Hoist` reloads; shells arc 2.2 s and land at 6, 10, 14 at seeded points within 3 tiles; marker 3-6; diesel smoke from `Smoke` throughout |
| `iraq-reserve-depot-codex.jpg` | 1.0, 2.3 *c*, 2.6, 4.2, 9.0 *c*, 10.5, 13.5, 17.5 | marker on the own Forward Post 0-3; `Nets` roll up (local Y to 0.12, 0.4-2.2); engine smoke at the sheds from 1.2; the battle group leaves from 2.0, one every 1.1 s: three Iraq tanks, two Launcher Crews (two soldiers each, walking, by about 17) and the Air Defence Truck, the vehicles with dust and exhaust, and they park round the Forward Post. No explosion |

## Known weak points

- At the game zoom the silo's sliding hatches and the swarm launcher's lifted covers are hard to see; the close-ups show
  them.
- The projectiles are small at the game zoom (as they should be): the trails carry them, the models show in close-ups.
- The battle group: the Iraq tank stands in for the Cavalry Tank; the Launcher Crews are `iraq-launcher-crew-codex` and the
  truck is the Codex `iraq-air-defence-truck-codex` (`docs/art/codex-iraq-air-defence-truck/`). There is no veteran badge.
- Lights are one point light for flashes and one for the missile exhaust.
