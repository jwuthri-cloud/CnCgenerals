# Sound passes 1 and 2: system, cues and shortlist

The developer decided sound is in (docs/design/milestone-1.md, section 7). This page lists how the sound works, every
cue and where it comes from, and the candidate files. The developer approved all 16 downloads on 2026-12-13.

## How it works

- **Pure cues in the play layer.** `unity/Assets/Rts/Run/SoundCues.cs` diffs the snapshots the view already has
  (`MatchView.previous` and `latest`) for the viewer, and listens to the intents, notices, selection and HUD presses
  of `MatchApp`. It never reads the simulation. `FrameOutput.sounds` carries the frame's cues; the sim stays pure.
- **Weapon cues in the view layer.** `FxView` already decides when a shot flash, an impact and a death explosion are
  drawn; it calls `MatchAudio` at the same moment and place, so a flash and its sound go together.
- **One player.** `unity/Assets/Rts/Game/SoundPlayer.cs`: a pool of 32 sources (the project's real voice count),
  a voice limit and a minimum gap per cue (30 rifles do not stack), pitch and volume variation per play, the mixer
  group of each cue, and the player's volume per bus (Settings > Sound).
- **Clips.** Every clip in `unity/Assets/Rts/Audio/Resources/Rts/Sounds/<Cue>/` is a variant of that cue. A cue
  without clips plays a stand-in that `SoundSynth.cs` makes in code (licence `own`). A cue with neither is silent;
  nothing throws.
- **3D.** World sounds are positioned where they are drawn; the listener is on the match camera. Logarithmic rolloff:
  full level to 40 units (the camera sits about 50 to 70 units from the ground it looks at), then 1/distance, and
  the level holds beyond 320 units, so an off-screen fight is quiet but heard.
- **Menu.** The main menu's background match is silent; menu buttons click.

## Mixer layout

`unity/Assets/Rts/Audio/Resources/Rts/Audio/RtsMixer.mixer` (written as YAML: Unity has no public API to make a mixer; `SoundTests.TheMixerHasEveryGroup` loads it and checks every group):

```
Master
├── Music        (music loop, end-of-match sting)
├── SFX
│   ├── Weapons     (fire per damage type, bullet impacts)
│   ├── Explosions  (shell impacts, deaths)
│   ├── Units       (vehicle and aircraft selection and orders)
│   └── Buildings   (construction start and complete, building selection)
├── UI           (clicks, denied, alerts, research complete, capture point)
├── Voice        (infantry selection and order acknowledgements)
└── Ambience     (desert wind)
```

Volumes per bus (Master, Music, Effects, Voices, Interface, Ambience) are on Settings > Sound and apply in code, so
they work with or without the mixer.

## Cues

Pass 2 (2026-12-13): the developer found pass 1 awful, above all the same radio blip on every click. Selection and
orders now sound like what was clicked, by **sound class**, and are rate-limited in `SoundCues` (pure, tested):

- A selection plays only when it holds a unit that was not selected before: the same selection clicked again, a
  smaller one (a unit died or was dropped) and an empty one play nothing.
- A box of 20 plays **one** cue: the class most of the selection belongs to (a tie goes to the class seen first).
- Each selection cue plays at most once per `SELECT_COOLDOWN_MS` (2.5 s), each order cue once per
  `ORDER_COOLDOWN_MS` (1.5 s). A new unit of yours plays its class's selection cue (the old UnitReady), in the same
  cooldown.
- No stand-in is synthesised for a selection, an order or an event jingle: without a clip they are silent.
- UI clicks are at 0.15 and only for HUD and menu buttons (never a world click); Denied at 0.3. Default buses:
  Music 50, Interface 50, Voices 80 (Effects and Ambience 100); the music loop is at 0.15.

**Sound class** (`SoundCues.ClassOf`, from the type's role in the match data, never its id):

| Class | Rule | Types (examples) |
|---|---|---|
| Infantry | a unit, not a vehicle, not air | riflemen, rocket teams, crews |
| Vehicle | a vehicle under 330 hp | recon car, repair truck, missile car |
| Tank | a vehicle of 330 hp or more | strike tank, line tank, breakthrough tank, wheel gun |
| Helicopter / Jet | `air`, by `air.jet` | attack helicopter, strike jet, drones |
| Harvester | `harvester` | cargo hauler, ore loader |
| HQ | a structure that trains a harvester | every headquarters |
| Barracks | trains infantry | training ground, muster hall |
| Factory | trains vehicles | vehicle plant, tank works, motor pool |
| Airfield | has pads or trains aircraft | flight line, drone hangar, rotor pad |
| Power | gives power and does nothing else | fuel cell array, grid station |
| Tech | researches | research lab, planning bureau |
| Defence | a structure with a weapon | missile battery, cannon tower, gun post |
| Superweapon | `superweapon` | glide strike silo, swarm launcher, siege cannon |
| Income | `income` | oil well, coal mine, crypto farm, trade bazaar |
| None (silent) | anything else | Iraq forward post |

| Cue | When | Group | 3D | Voices | Gap ms |
|---|---|---|---|---|---|
| FireBullet | a unit with a `bullet` weapon fires (FxView) | Weapons | yes | 6 | 45 |
| FireCannon | `cannon` weapon fires | Weapons | yes | 4 | 90 |
| FireRocket | `rocket` weapon fires | Weapons | yes | 4 | 90 |
| FireBlast | `blast` weapon fires | Weapons | yes | 4 | 90 |
| FireFlak | `flak` weapon fires | Weapons | yes | 4 | 70 |
| ImpactBullet | a bullet lands | Weapons | yes | 4 | 60 |
| ImpactShell | a shell or rocket lands | Explosions | yes | 4 | 70 |
| ExplodeSmall | a unit dies (diameter under 2.5) | Explosions | yes | 4 | 80 |
| ExplodeLarge | a structure or a big unit dies | Explosions | yes | 2 | 200 |
| BuildStart | a new structure of yours appears under construction | Buildings | no | 1 | 250 |
| BuildDone | a structure of yours completes | Buildings | no | 1 | 400 |
| ResearchDone | an upgrade of yours goes to done | UI | no | 1 | 500 |
| Select&lt;Class&gt; | a selection with a new unit, of that main class; a new unit of yours | Voice (Infantry), Units, Buildings | no | 1 | 150 + cooldown |
| Move&lt;Class&gt; | move, stop, hold, guard, patrol, capture, a move waypoint | Voice (Infantry), Units | no | 1 | 150 + cooldown |
| Attack&lt;Class&gt; | attack, attack-move, force fire, attack ground, an attack waypoint | Voice (Infantry), Units | no | 1 | 150 + cooldown |
| Click | a menu button, an enabled HUD button, a rally point | UI | no | 2 | 60 |
| Denied | a disabled HUD button (no credits, requirement), a rejected order, cannot build here | UI | no | 1 | 400 |
| LowPower | your power level drops to short or blackout | UI | no | 1 | 6000 |
| PointTaken / PointLost | a capture point becomes yours / stops being yours | UI | no | 1 | 600 |
| Victory / Defeat | the match ends | Music | no | 1 | 5000 |
| Wind | loop for the whole match | Ambience | no | 1 | - |
| Music | loop, only if a clip exists (no stand-in) | Music | no | 1 | - |

## Shipped clips

77 clips, 12.1 MB as committed (16-bit mono WAV, the wind at 22.05 kHz, music as downloaded; Unity compresses them to
Vorbis on import, set by `unity/Assets/Rts/Editor/SoundImport.cs`). Each is in `unity/Assets/Rts/Audio/Resources/Rts/Sounds/`
with a byte-identical copy and a ledger entry under `public/assets/models/sounds/` (`node tools/check-assets.mjs`;
`SoundTests.EveryShippedSoundHasALedgerEntry` checks the hashes). Pass 2 clips were cut, layered, pitched and faded from
the approved downloads with local ffmpeg and numpy; the ledger's `changes` field says how for each. Nothing from a
download was run. Licences: CC-BY-3.0 25, CC-BY-4.0 26, CC0-1.0 26.

**Licence note:** the Gunshot Sounds page says CC0, but the pack's own `creativecommons.txt` says CC-BY 3.0
(Vincent Sevedge, 2009). The ledger follows CC-BY 3.0.

CC-BY credits: AntumDeluge, from a recording by InspectorJ (Freesound); Charlotte Duckett, edited by Iwan Gabovitch (qubodup); Hansjörg Malthaner; JoBrodie; Kresiek The Furry; KuraiWolf; LFA; Land Rover Defender Tunisie (YouTube); Michel Baradari (apollo-music.de); Vincent Sevedge (Tabasco on OpenGameArt); Work With Sounds / Konrad Gutkowski; Work With Sounds / Technical Museum of Slovenia; Work With Sounds / Torsten Nilsson; Work With Sounds / Werstas; congusbongus, from footstep-concrete.wav by swuing (Freesound); dklon; qubodup.

| Cue | Clip | From | Licence (author) |
|---|---|---|---|
| AttackHelicopter | `AttackHelicopter/rotor-1.wav` | Chinook helicopter flying over Greenwich in London; Stepper motor pack 1: nema17_10mm.wav | CC-BY-3.0 (JoBrodie; dklon) |
| AttackInfantry | `AttackInfantry/weapon-1.wav` | Equipment clicks II: equipmentclicks.wav; Footsteps on different surfaces: boots | CC-BY-3.0 (LFA; congusbongus, from footstep-concrete.wav by swuing (Freesound)) |
| AttackInfantry | `AttackInfantry/weapon-2.wav` | Equipment clicks II: equipmentclicks.wav; Footsteps on different surfaces: boots | CC-BY-3.0 (LFA; congusbongus, from footstep-concrete.wav by swuing (Freesound)) |
| AttackJet | `AttackJet/pass-1.wav` | WWS Saab J35D Draken passing two times | CC-BY-4.0 (Work With Sounds / Torsten Nilsson) |
| AttackTank | `AttackTank/servo-1.wav` | Stepper motor pack 1: nema17_10mm.wav; 7 mechanical clicks and buzzes; WWS Bedia diesel locomotive idling | CC-BY-4.0 (dklon; qubodup; Work With Sounds / Technical Museum of Slovenia) |
| AttackTank | `AttackTank/servo-2.wav` | Stepper motor pack 1: nema17_10mm.wav; 7 mechanical clicks and buzzes; WWS Bedia diesel locomotive idling | CC-BY-4.0 (dklon; qubodup; Work With Sounds / Technical Museum of Slovenia) |
| AttackVehicle | `AttackVehicle/rev-servo-1.wav` | Land Rover Defender - engine and exhaust sound; Stepper motor pack 1: nema17_10mm.wav | CC-BY-3.0 (Land Rover Defender Tunisie (YouTube); dklon) |
| BuildDone | `BuildDone/press-1.wav` | WWS Pressing | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| BuildDone | `BuildDone/slam-1.wav` | 100 CC0 metal and wood SFX: metal_slam_01.ogg | CC0-1.0 (rubberduck) |
| BuildStart | `BuildStart/hammer-1.wav` | 100 CC0 metal and wood SFX: hammer_01.ogg | CC0-1.0 (rubberduck) |
| BuildStart | `BuildStart/press-1.wav` | WWS Pressing | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| Click | `Click/switch-1.wav` | 51 UI sound effects (buttons, switches and clicks) | CC0-1.0 (Kenney (kenney.nl)) |
| Click | `Click/switch-2.wav` | 51 UI sound effects (buttons, switches and clicks) | CC0-1.0 (Kenney (kenney.nl)) |
| Defeat | `Defeat/deep-1.wav` | UI sound effects: button clicks, user feedback, notifications | CC0-1.0 (Robin Lamb) |
| Denied | `Denied/dum-1.wav` | UI sound effects: button clicks, user feedback, notifications | CC0-1.0 (Robin Lamb) |
| Denied | `Denied/negative-1.wav` | UI sound effects: button clicks, user feedback, notifications | CC0-1.0 (Robin Lamb) |
| ExplodeLarge | `ExplodeLarge/big-1.wav` | Big low frequency explosion boom: hjm-big_explosion_3.wav | CC-BY-4.0 (Hansjörg Malthaner) |
| ExplodeLarge | `ExplodeLarge/boom-7.wav` | Boom Pack 1: boom7.wav | CC-BY-3.0 (dklon) |
| ExplodeLarge | `ExplodeLarge/metal-1.wav` | Tiny naval battle sounds set | CC0-1.0 (qubodup (Iwan Gabovitch), from US military recordings) |
| ExplodeSmall | `ExplodeSmall/boom-1.wav` | Boom Pack 1: boom1.wav | CC-BY-3.0 (dklon) |
| ExplodeSmall | `ExplodeSmall/boom-4.wav` | Boom Pack 1: boom4.wav | CC-BY-3.0 (dklon) |
| ExplodeSmall | `ExplodeSmall/boom-6.wav` | Boom Pack 1: boom6.wav | CC-BY-3.0 (dklon) |
| ExplodeSmall | `ExplodeSmall/debris-1.wav` | Mechanical explosion | CC0-1.0 (Spring Spring) |
| FireBlast | `FireBlast/bang-1.wav` | 25 CC0 bang / firework SFX: bang_01.ogg | CC0-1.0 (rubberduck) |
| FireBlast | `FireBlast/thump-1.wav` | Muffled distant explosion | CC0-1.0 (Nenad Simic) |
| FireBullet | `FireBullet/rifle-1.wav` | Chaingun, pistol, rifle, shotgun shots | CC-BY-3.0 (Michel Baradari (apollo-music.de)) |
| FireBullet | `FireBullet/rifle-2.wav` | Chaingun, pistol, rifle, shotgun shots | CC-BY-3.0 (Michel Baradari (apollo-music.de)) |
| FireBullet | `FireBullet/sks-1.wav` | Gunshot Sounds: sks.wav | CC-BY-3.0 (Vincent Sevedge (Tabasco on OpenGameArt)) |
| FireBullet | `FireBullet/sks-2.wav` | Gunshot Sounds: sks.wav | CC-BY-3.0 (Vincent Sevedge (Tabasco on OpenGameArt)) |
| FireCannon | `FireCannon/cannon-1.wav` | Battle at Sea: cannon_fire_1.ogg | CC0-1.0 (Thimras) |
| FireCannon | `FireCannon/gun-1.wav` | Tiny naval battle sounds set | CC0-1.0 (qubodup (Iwan Gabovitch), from US military recordings) |
| FireCannon | `FireCannon/gun-2.wav` | Tiny naval battle sounds set | CC0-1.0 (qubodup (Iwan Gabovitch), from US military recordings) |
| FireFlak | `FireFlak/chaingun-1.wav` | Chaingun, pistol, rifle, shotgun shots | CC-BY-3.0 (Michel Baradari (apollo-music.de)) |
| FireFlak | `FireFlak/lmg-1.wav` | Light Machine Gun: lmg_fire01.mp3 | CC-BY-4.0 (KuraiWolf) |
| FireRocket | `FireRocket/missile-1.wav` | Missile Sound: missile.wav | CC0-1.0 (mikeask) |
| ImpactBullet | `ImpactBullet/crackle-1.wav` | Various sound effects: snd_bulletcrackle.wav | CC0-1.0 (Spring Spring) |
| ImpactBullet | `ImpactBullet/hit-1.wav` | Various sound effects: snd_bullethit.wav | CC0-1.0 (Spring Spring) |
| ImpactShell | `ImpactShell/boom-3.wav` | Boom Pack 1: boom3.wav | CC-BY-3.0 (dklon) |
| ImpactShell | `ImpactShell/wall-1.wav` | Battle at Sea: cannon_hit_wall_no_splash.ogg | CC0-1.0 (Thimras) |
| LowPower | `LowPower/alarm-1.wav` | Short alarm: alarm_0.ogg | CC0-1.0 (yd) |
| MoveHarvester | `MoveHarvester/rev-1.wav` | WWS Komatsu 941 harvester | CC-BY-4.0 (Work With Sounds / Werstas) |
| MoveHelicopter | `MoveHelicopter/rotor-1.wav` | Chinook helicopter flying over Greenwich in London | CC0-1.0 (JoBrodie) |
| MoveInfantry | `MoveInfantry/roger-1.wav` | Female soldier voice; Footsteps on different surfaces: boots | CC-BY-3.0 (Charlotte Duckett, edited by Iwan Gabovitch (qubodup); congusbongus, from footstep-concrete.wav by swuing (Freesound)) |
| MoveInfantry | `MoveInfantry/roger-2.wav` | Female soldier voice; Footsteps on different surfaces: boots | CC-BY-3.0 (Charlotte Duckett, edited by Iwan Gabovitch (qubodup); congusbongus, from footstep-concrete.wav by swuing (Freesound)) |
| MoveJet | `MoveJet/pass-1.wav` | WWS Saab J35D Draken passing two times | CC-BY-4.0 (Work With Sounds / Torsten Nilsson) |
| MoveTank | `MoveTank/rev-1.wav` | WWS Bedia diesel locomotive idling; 7 mechanical clicks and buzzes | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia; qubodup) |
| MoveTank | `MoveTank/rev-2.wav` | WWS Bedia diesel locomotive idling; 7 mechanical clicks and buzzes | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia; qubodup) |
| MoveVehicle | `MoveVehicle/rev-1.wav` | Land Rover Defender - engine and exhaust sound | CC-BY-3.0 (Land Rover Defender Tunisie (YouTube)) |
| MoveVehicle | `MoveVehicle/rev-2.wav` | Land Rover Defender - engine and exhaust sound | CC-BY-3.0 (Land Rover Defender Tunisie (YouTube)) |
| Music | `Music/emptycity.ogg` | EmptyCity background music: EmptyCity.ogg | CC0-1.0 (yd) |
| PointLost | `PointLost/low-1.wav` | UI sound effects: button clicks, user feedback, notifications | CC0-1.0 (Robin Lamb) |
| PointTaken | `PointTaken/ding-1.wav` | UI sound effects: button clicks, user feedback, notifications | CC0-1.0 (Robin Lamb) |
| ResearchDone | `ResearchDone/terminal-1.wav` | WWS UPS - uninterruptible power supply | CC-BY-4.0 (Work With Sounds / Torsten Nilsson) |
| SelectAirfield | `SelectAirfield/distant-jet-1.wav` | WWS Saab J35D Draken passing two times | CC-BY-4.0 (Work With Sounds / Torsten Nilsson) |
| SelectBarracks | `SelectBarracks/boots-1.wav` | Footsteps on different surfaces: boots; Equipment clicks II: equipmentclicks.wav | CC-BY-3.0 (congusbongus, from footstep-concrete.wav by swuing (Freesound); LFA) |
| SelectDefence | `SelectDefence/servo-1.wav` | Stepper motor pack 1: nema17_10mm.wav; 7 mechanical clicks and buzzes | CC-BY-3.0 (dklon; qubodup) |
| SelectFactory | `SelectFactory/press-1.wav` | WWS Pressing | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| SelectFactory | `SelectFactory/press-2.wav` | WWS Pressing | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| SelectHQ | `SelectHQ/ops-1.wav` | WWS Teleprinter typing; Radio noise 1: radio_noise_loop.wav | CC-BY-4.0 (Work With Sounds / Konrad Gutkowski; Kresiek The Furry) |
| SelectHQ | `SelectHQ/ops-2.wav` | WWS Teleprinter typing; Radio noise 1: radio_noise_loop.wav | CC-BY-4.0 (Work With Sounds / Konrad Gutkowski; Kresiek The Furry) |
| SelectHarvester | `SelectHarvester/diesel-1.wav` | WWS Komatsu 941 harvester | CC-BY-4.0 (Work With Sounds / Werstas) |
| SelectHarvester | `SelectHarvester/diesel-2.wav` | WWS Komatsu 941 harvester | CC-BY-4.0 (Work With Sounds / Werstas) |
| SelectHelicopter | `SelectHelicopter/rotor-1.wav` | Chinook helicopter flying over Greenwich in London | CC0-1.0 (JoBrodie) |
| SelectHelicopter | `SelectHelicopter/rotor-2.wav` | Chinook helicopter flying over Greenwich in London | CC0-1.0 (JoBrodie) |
| SelectIncome | `SelectIncome/pump-1.wav` | WWS Pneumatic pump | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| SelectInfantry | `SelectInfantry/ready-1.wav` | Female soldier voice; Equipment clicks II: equipmentclicks.wav | CC-BY-3.0 (Charlotte Duckett, edited by Iwan Gabovitch (qubodup); LFA) |
| SelectInfantry | `SelectInfantry/ready-2.wav` | Female soldier voice; Equipment clicks II: equipmentclicks.wav | CC-BY-3.0 (Charlotte Duckett, edited by Iwan Gabovitch (qubodup); LFA) |
| SelectJet | `SelectJet/whine-1.wav` | WWS Saab J35D Draken passing two times | CC-BY-4.0 (Work With Sounds / Torsten Nilsson) |
| SelectPower | `SelectPower/hum-1.wav` | WWS UPS - uninterruptible power supply | CC-BY-4.0 (Work With Sounds / Torsten Nilsson) |
| SelectSuperweapon | `SelectSuperweapon/siren-1.wav` | WWS Hand crank siren | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| SelectTank | `SelectTank/diesel-1.wav` | WWS Bedia diesel locomotive idling | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| SelectTank | `SelectTank/diesel-2.wav` | WWS Bedia diesel locomotive idling | CC-BY-4.0 (Work With Sounds / Technical Museum of Slovenia) |
| SelectTech | `SelectTech/terminal-1.wav` | WWS UPS - uninterruptible power supply | CC-BY-4.0 (Work With Sounds / Torsten Nilsson) |
| SelectVehicle | `SelectVehicle/idle-1.wav` | Land Rover Defender - engine and exhaust sound | CC-BY-3.0 (Land Rover Defender Tunisie (YouTube)) |
| SelectVehicle | `SelectVehicle/idle-2.wav` | Land Rover Defender - engine and exhaust sound | CC-BY-3.0 (Land Rover Defender Tunisie (YouTube)) |
| Victory | `Victory/chimes-1.wav` | UI sound effects: button clicks, user feedback, notifications | CC0-1.0 (Robin Lamb) |
| Wind | `Wind/desert-1.wav` | Wind loop: wind-01 | CC-BY-3.0 (AntumDeluge, from a recording by InspectorJ (Freesound)) |

## Shortlist (pass 2, the developer approved all 26 downloads on 2026-12-13)

Sources read on 2026-12-13. Every file answers a direct download with no account (checked with a HEAD request before the yes). Total download: about 30 MB; only short trimmed mono clips ship (estimate: under 6 MB). Each download
goes to its own new empty folder under `assets/incoming/` (git-ignored); 7z archives are listed and extracted with the
system `bsdtar`; cutting uses local ffmpeg and numpy; nothing from a download is run. Raw downloads were deleted after cutting.
Work With Sounds (WWS) files on Wikimedia Commons are real industrial and vehicle recordings.

**Voice:** no good male soldier acknowledgements exist under CC0 or CC-BY (the best set, VoiceBosch "Radio soldier",
is CC-BY-SA). V1 and V2 are auditions only: a line ships only if it is neutral and sounds grounded. Otherwise infantry
use gear, boots and breath (option a), or the developer records lines (option b).

| # | For cues | Page | File or pack | Licence (author) | Size |
|---|---|---|---|---|---|
| A1 | SelectInfantry, MoveInfantry, SelectBarracks (boots on gravel and concrete) | https://opengameart.org/content/footsteps-on-different-surfaces | `footsteps_0.zip` | CC-BY 3.0 (congusbongus; source credits in the pack) | 415 KB |
| A2 | SelectInfantry, AttackInfantry (gear and weapon handling) | https://opengameart.org/content/equipment-clicks-ii | `equipmentclicks.wav` | CC0 (LFA) | 499 KB |
| A3 | MoveInfantry (leather and cloth movement) | https://opengameart.org/content/footsteps-leather-cloth-armor | `footsteps.zip` | CC0, chosen of a dual licence (HaelDB) | 88 KB |
| B1 | SelectVehicle, MoveVehicle (light 4x4 start-up and revs) | https://commons.wikimedia.org/wiki/File:Land_Rover_Defender_-_engine_and_exhaust_sound_(YouTube_7xkpPsM_DWM).opus | the `.opus` file | CC-BY 3.0 (Land Rover Defender Tunisie); a YouTube track: checked by ear for music or speech before use | 840 KB |
| B2 | SelectTank, MoveTank (heavy diesel idle and rev) | https://commons.wikimedia.org/wiki/File:WWS_Bediadiesellocomotiveidling.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds) | 551 KB |
| B3 | AttackTank, AttackVehicle, SelectDefence (turret servo: motor whine, pitched down) | https://opengameart.org/content/stepper-motor-pack-1 | `nema17_10mm.wav` | CC-BY 3.0 (dklon) | 1.0 MB |
| B4 | AttackTank, SelectDefence (servo buzz and lock clicks) | https://opengameart.org/content/7-mechanical-clicks-and-buzzes | `mechanical.7z` | CC0 (qubodup) | 1.4 MB |
| C1 | SelectHelicopter, MoveHelicopter, AttackHelicopter (real military rotor) | https://commons.wikimedia.org/wiki/File:Chinook_helicopter_flying_over_Greenwich_in_London.ogg | the `.ogg` file | CC0 (JoBrodie) | 752 KB |
| C2 | SelectJet, MoveJet, AttackJet, SelectAirfield (real fighter jet passing) | https://commons.wikimedia.org/wiki/File:WWS_SaabJ35DDraken8211passingtwotimes.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds / Torsten Nilsson) | 719 KB |
| D1 | SelectHarvester, MoveHarvester (forestry harvester: heavy diesel and hydraulics) | https://commons.wikimedia.org/wiki/File:WWS_Komatsu941Harvester.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds / Werstas) | 1.2 MB |
| E1 | SelectHQ (teleprinter: an ops room) | https://commons.wikimedia.org/wiki/File:WWS_Teleprintertyping.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds) | 1.5 MB |
| E2 | SelectHQ, PointTaken, PointLost (scanner static under the teleprinter) | https://opengameart.org/content/radio-noise-1 | `radio_noise_loop.wav` | CC0 | 1.8 MB |
| E3 | SelectFactory, BuildStart, BuildDone (hydraulic forging press) | https://commons.wikimedia.org/wiki/File:WWS_Pressing.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds) | 760 KB |
| E4 | SelectPower (steady electrical hum) | https://commons.wikimedia.org/wiki/File:WWS_UPS8211uninterruptiblepowersupply.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds) | 1.8 MB |
| E5 | SelectTech, ResearchDone (computer beeps) | https://opengameart.org/content/9-sci-fi-computer-sounds-and-beeps | `sci-fi_computer_beeps.7z` | CC-BY 3.0 (Michel Baradari) | 1.3 MB |
| E6 | SelectSuperweapon (wind-up siren, low part only) | https://commons.wikimedia.org/wiki/File:WWS_Handcranksiren.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds) | 887 KB |
| E7 | SelectIncome (rhythmic pump) | https://commons.wikimedia.org/wiki/File:WWS_Pneumaticpump.ogg | the `.ogg` file | CC-BY 4.0 (Work With Sounds) | 1.0 MB |
| F1 | FireBullet, FireFlak (punchy rifle and chaingun shots) | https://opengameart.org/content/chaingun-pistol-rifle-shotgun-shots | `shots.7z` | CC-BY 3.0 (Michel Baradari) | 639 KB |
| F2 | FireCannon (big gun from US military footage) | https://opengameart.org/content/tiny-naval-battle-sounds-set | `qubodup-NavalBattleSoundSet-cc0_0.7z` | CC0 (qubodup) | 4.5 MB |
| F3 | ExplodeSmall, ExplodeLarge (explosion with metal debris) | https://opengameart.org/content/mechanical-explosion | `mechanical_explosion.wav` | CC0 | 522 KB |
| F4 | FireBlast (distant thump: mortar, artillery) | https://opengameart.org/content/muffled-distant-explosion | `NenadSimic - Muffled Distant Explosion.wav` | CC0 (Nenad Simic) | 908 KB |
| G1 | Wind (hand-edited seamless loop) | https://opengameart.org/content/wind-loop | `wind-01_0.ogg` | CC-BY 3.0 (AntumDeluge, from InspectorJ: both credited) | 570 KB |
| H1 | Click, Denied (recorded switches and clicks) | https://opengameart.org/content/51-ui-sound-effects-buttons-switches-and-clicks | `UI_SFX_Set.zip` | CC0 (Kenney) | 1.4 MB |
| H2 | ResearchDone, PointTaken, Victory, Defeat (soft instrument tones) | https://opengameart.org/content/ui-sound-effects-button-clicks-user-feedback-notifications | `ui_ogg.zip` | CC0 (Robin Lamb) | 231 KB |
| V1 | Audition only: infantry voice (radio-processed male unit lines, lines not listed on the page) | https://opengameart.org/content/sci-fi-rts-war-unit-sounds | `qubodup-rts_warsounds_v2.7z` | CC0 (qubodup) | 2.4 MB |
| V2 | Audition only: infantry voice ("Ready", "Roger", "Copy", "Affirmative", "On my way"; female) | https://opengameart.org/content/female-soldier-voice | `cduckett-SoldierVoice.7z` | CC-BY 3.0, chosen of a dual licence (Charlotte Duckett) | 1.8 MB |

**What came of it:** E5 holds arcade game effects (boing, teleport, flag pick-up) despite its name, so it ships nothing:
the tech building gets the UPS hum with three quiet terminal beeps made in code. V1 is sci-fi ship and artillery
lines, so it ships nothing. From V2 only the neutral radio takes "Ready" (select) and "Roger" (move) ship, layered over
gear and boots; infantry attack orders are weapon handling and a step, without a voice. The tank's tracks are faint
mechanical clicks under the diesel (no track recording exists under CC0/CC-BY).

Direct links: OpenGameArt files are `https://opengameart.org/sites/default/files/<file>`; Commons files are
`https://upload.wikimedia.org/wikipedia/commons/<hash path>/<file>` as linked from each file page.

**No CC0/CC-BY source found:** male voice lines, tank track clank, radar antenna rotation, a drill-sergeant shout, ops-room
chatter with voices, a real mortar firing, a dry tank cannon (F2 is a naval gun, shaped down). Left out: CC-BY-SA and
GPL-only packs, the 194 MB Free Firearm Sound Library, public-domain marks not stated as CC0.

## Shortlist (pass 1, downloaded and approved 2026-12-13)

Sources read on 2026-12-13. Every one downloads directly, without an account. Licences were read on each page.
Sizes are the download sizes; only short trimmed mono clips ship (estimate: under 4 MB in all). Downloads go to
`assets/incoming/<pack>/` (git-ignored), one new empty folder each; trimming and conversion use local ffmpeg; nothing
from a download is run.

| # | For cues | Page | File or pack | Licence (author) | Size |
|---|---|---|---|---|---|
| 1 | FireBullet | https://opengameart.org/content/gunshot-sounds | `sounds.zip` (SKS, Mosin Nagant rifle recordings) | CC0 (Tabasco) | 5.5 MB |
| 2 | FireFlak (machine gun) | https://opengameart.org/content/light-machine-gun | `lmg_fire01.mp3` | CC-BY 4.0 (KuraiWolf) | 79 KB |
| 3 | FireCannon, ImpactShell | https://opengameart.org/content/battle-at-sea | `cannon_fire_1.ogg`, `cannon_hit_wall_no_splash.ogg` | CC0 (Thimras) | 180 + 114 KB |
| 4 | FireRocket | https://opengameart.org/content/missile-sound | `missile.wav` | CC0 (mikeask) | 475 KB |
| 5 | FireBlast | https://opengameart.org/content/25-cc0-bang-firework-sfx | `25-CC0-bang-sfx.zip` | CC0 (rubberduck) | 1.4 MB |
| 6 | ImpactBullet | https://opengameart.org/content/various-sound-effects-0 | `snd_bullethit.wav`, `snd_bulletcrackle.wav` | CC0 (Spring Spring) | 64 + 136 KB |
| 7 | ExplodeSmall | https://opengameart.org/content/boom-pack-1 | `boom_pack.zip` (9 explosions) | CC-BY 3.0 (dklon) | 586 KB |
| 8 | ExplodeLarge | https://opengameart.org/content/big-low-frequency-explosion-boom | `hjm-big_explosion_3.wav` | CC-BY 4.0, chosen of a dual licence (Hansjörg Malthaner) | 441 KB |
| 9 | Click, Denied | https://opengameart.org/content/interface-sounds | `kenney_interfaceSounds.zip` (Kenney Interface Sounds) | CC0 (Kenney) | 0.83 MB |
| 10 | Select, AckMove, AckAttack | https://opengameart.org/content/transmission | `transmissionStart.wav`, `transmissionEnd.wav` | CC-BY 3.0 (needforbleed) | 8 + 90 KB |
| 11 | Select, Ack* (static layer) | https://opengameart.org/content/miscmenu-sci-fi-sounds | `hio.zip` (walkie static only) | CC0, chosen of a dual licence (HaelDB) | 342 KB |
| 12 | BuildStart | https://opengameart.org/content/100-cc0-metal-and-wood-sfx | `100-CC0-wood-metal-SFX.zip` | CC0 (rubberduck) | 2 MB |
| 13 | BuildDone, UnitReady, ResearchDone, PointTaken, PointLost, Victory, Defeat | https://opengameart.org/content/85-short-music-jingles | `jingleSounds_Kenney.zip` (Kenney Music Jingles) | CC0 (Kenney) | 1.1 MB |
| 14 | LowPower | https://opengameart.org/content/short-alarm | `alarm_0.ogg` | CC0 (yd) | 27 KB |
| 15 | Wind | https://opengameart.org/content/wind | `wind.zip` | CC0 (IgnasD) | 264 KB |
| 16 | Music (optional, quiet) | https://opengameart.org/content/emptycity-background-music | `EmptyCity.ogg` | CC0 (yd) | 2 MB |

Direct links: https://opengameart.org/sites/default/files/sounds.zip, https://opengameart.org/sites/default/files/lmg_fire01.mp3, https://opengameart.org/sites/default/files/cannon_fire_1.ogg, https://opengameart.org/sites/default/files/cannon_hit_wall_no_splash.ogg,
https://opengameart.org/sites/default/files/missile.wav, https://opengameart.org/sites/default/files/25-CC0-bang-sfx.zip, https://opengameart.org/sites/default/files/snd_bullethit.wav, https://opengameart.org/sites/default/files/snd_bulletcrackle.wav, https://opengameart.org/sites/default/files/boom_pack.zip,
https://opengameart.org/sites/default/files/hjm-big_explosion_3.wav, https://opengameart.org/sites/default/files/kenney_interfaceSounds.zip, https://opengameart.org/sites/default/files/transmissionStart.wav, https://opengameart.org/sites/default/files/transmissionEnd.wav,
https://opengameart.org/sites/default/files/hio.zip, https://opengameart.org/sites/default/files/100-CC0-wood-metal-SFX.zip, https://opengameart.org/sites/default/files/jingleSounds_Kenney.zip, https://opengameart.org/sites/default/files/alarm_0.ogg, https://opengameart.org/sites/default/files/wind.zip, https://opengameart.org/sites/default/files/EmptyCity.ogg.

Total download: about 15.8 MB. CC-BY credits (ledger and credits): KuraiWolf, dklon, Hansjörg Malthaner, needforbleed.

### Considered and left out

- **Account needed:** Freesound (not needed: every cue is covered above).
- **Wrong licence:** CC-BY-SA or GPL-only packs (Q009 weapons, 9 explosion sounds, Red Eclipse, WWVi, dklon engines,
  Gobusto alarm, tx-alert, air-raid siren, bart's big guns); OGA-BY only (Urizen UI); public-domain marks that are
  not stated as CC0 (some Wikimedia gunshot and explosion files).
- **Too big:** The Free Firearm Sound Library (CC0, 194 MB), Frequency Static (42 MB a file), 68 Workshop Sounds
  (24.6 MB), 150 Combat Sound Effects (38 MB, a compilation).
- **Poor fit:** echoey or synthetic gunshot sets, a wailing siren, real wartime recordings.
- **Spare options if a pick sounds wrong:** Kenney Impact Sounds and Sci-Fi Sounds (CC0), Michel Baradari's
  2 High Quality Explosions (CC-BY 3.0, .7z), qubodup's voiceless RTS radio templates (CC0, .7z), Gravity Sound
  warnings on Wikimedia Commons (CC-BY 4.0), a heavy engine loop (CC-BY 3.0, Nayckron).
