# Sound pass 1: system, cues and shortlist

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

38 clips, 5.4 MB as committed (16-bit mono WAV, music as downloaded; Unity compresses them to Vorbis on import, set by
`unity/Assets/Rts/Editor/SoundImport.cs`). Each is in `unity/Assets/Rts/Audio/Resources/Rts/Sounds/` with a
byte-identical copy and a ledger entry under `public/assets/models/sounds/` (`node tools/check-assets.mjs`;
`SoundTests.EveryShippedSoundHasALedgerEntry` checks the hashes). The clips were cut from the downloads with local
ffmpeg and numpy; nothing from a download was run.

**Licence note:** the Gunshot Sounds page says CC0, but the pack's own `creativecommons.txt` says CC-BY 3.0
(Vincent Sevedge, 2009). The ledger follows CC-BY 3.0.

CC-BY credits: Vincent Sevedge (Tabasco), KuraiWolf, dklon, Hansjörg Malthaner, needforbleed.

| Cue | Clip | From | Licence (author) |
|---|---|---|---|
| FireBullet | `FireBullet/sks-1.wav` | Gunshot Sounds: sks.wav | CC-BY-3.0 (Vincent Sevedge (Tabasco on OpenGameArt)) |
| FireBullet | `FireBullet/sks-2.wav` | Gunshot Sounds: sks.wav | CC-BY-3.0 (Vincent Sevedge (Tabasco on OpenGameArt)) |
| FireBullet | `FireBullet/sks-3.wav` | Gunshot Sounds: sks.wav | CC-BY-3.0 (Vincent Sevedge (Tabasco on OpenGameArt)) |
| FireBullet | `FireBullet/mosin-1.wav` | Gunshot Sounds: mosin.wav | CC-BY-3.0 (Vincent Sevedge (Tabasco on OpenGameArt)) |
| FireFlak | `FireFlak/lmg-1.wav` | Light Machine Gun: lmg_fire01.mp3 | CC-BY-4.0 (KuraiWolf) |
| FireCannon | `FireCannon/cannon-1.wav` | Battle at Sea: cannon_fire_1.ogg | CC0-1.0 (Thimras) |
| FireCannon | `FireCannon/cannon-2.wav` | 25 CC0 bang / firework SFX: cannon_02.ogg | CC0-1.0 (rubberduck) |
| FireRocket | `FireRocket/missile-1.wav` | Missile Sound: missile.wav | CC0-1.0 (mikeask) |
| FireBlast | `FireBlast/bang-1.wav` | 25 CC0 bang / firework SFX: bang_01.ogg | CC0-1.0 (rubberduck) |
| FireBlast | `FireBlast/bang-6.wav` | 25 CC0 bang / firework SFX: bang_06.ogg | CC0-1.0 (rubberduck) |
| ImpactBullet | `ImpactBullet/hit-1.wav` | Various sound effects: snd_bullethit.wav | CC0-1.0 (Spring Spring) |
| ImpactBullet | `ImpactBullet/crackle-1.wav` | Various sound effects: snd_bulletcrackle.wav | CC0-1.0 (Spring Spring) |
| ImpactShell | `ImpactShell/wall-1.wav` | Battle at Sea: cannon_hit_wall_no_splash.ogg | CC0-1.0 (Thimras) |
| ImpactShell | `ImpactShell/boom-3.wav` | Boom Pack 1: boom3.wav | CC-BY-3.0 (dklon) |
| ExplodeSmall | `ExplodeSmall/boom-1.wav` | Boom Pack 1: boom1.wav | CC-BY-3.0 (dklon) |
| ExplodeSmall | `ExplodeSmall/boom-4.wav` | Boom Pack 1: boom4.wav | CC-BY-3.0 (dklon) |
| ExplodeSmall | `ExplodeSmall/boom-6.wav` | Boom Pack 1: boom6.wav | CC-BY-3.0 (dklon) |
| ExplodeLarge | `ExplodeLarge/big-1.wav` | Big low frequency explosion boom: hjm-big_explosion_3.wav | CC-BY-4.0 (Hansjörg Malthaner) |
| ExplodeLarge | `ExplodeLarge/boom-7.wav` | Boom Pack 1: boom7.wav | CC-BY-3.0 (dklon) |
| Click | `Click/click-1.wav` | Interface Sounds: click_001.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| Click | `Click/tick-4.wav` | Interface Sounds: tick_004.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| Denied | `Denied/error-4.wav` | Interface Sounds: error_004.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| Denied | `Denied/error-8.wav` | Interface Sounds: error_008.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| Select | `Select/key-1.wav` | Transmission: transmissionStart.wav | CC-BY-3.0 (needforbleed) |
| AckMove | `AckMove/static-1.wav` | Misc/menu sci-fi sounds: walkie static.wav | CC0-1.0 (HaelDB) |
| AckAttack | `AckAttack/squelch-1.wav` | Transmission: transmissionEnd.wav | CC-BY-3.0 (needforbleed) |
| BuildStart | `BuildStart/slam-1.wav` | 100 CC0 metal and wood SFX: metal_slam_01.ogg | CC0-1.0 (rubberduck) |
| BuildStart | `BuildStart/hammer-1.wav` | 100 CC0 metal and wood SFX: hammer_01.ogg | CC0-1.0 (rubberduck) |
| BuildDone | `BuildDone/hit-11.wav` | Music Jingles: jingles_HIT11.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| UnitReady | `UnitReady/hit-1.wav` | Music Jingles: jingles_HIT01.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| ResearchDone | `ResearchDone/hit-3.wav` | Music Jingles: jingles_HIT03.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| PointTaken | `PointTaken/hit-9.wav` | Music Jingles: jingles_HIT09.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| PointLost | `PointLost/hit-10.wav` | Music Jingles: jingles_HIT10.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| Victory | `Victory/hit-15.wav` | Music Jingles: jingles_HIT15.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| Defeat | `Defeat/hit-5.wav` | Music Jingles: jingles_HIT05.ogg | CC0-1.0 (Kenney (kenney.nl)) |
| LowPower | `LowPower/alarm-1.wav` | Short alarm: alarm_0.ogg | CC0-1.0 (yd) |
| Wind | `Wind/wind-1.wav` | Wind: Wind.ogg | CC0-1.0 (IgnasD) |
| Music | `Music/emptycity.ogg` | EmptyCity background music: EmptyCity.ogg | CC0-1.0 (yd) |

## Shortlist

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
