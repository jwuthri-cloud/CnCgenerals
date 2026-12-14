# Game design, milestone 1

Date: 2026-12-09, Iraq added 2026-12-11. Status: draft for the developer. No code. All numbers are **first guesses** for the first balance pass (section 9).

Sources: [reference-game-study.md](../research/reference-game-study.md) ("Twelve patterns to keep", "Ten pitfalls to avoid" and Part B), [handoff.md](../handoff.md) section 7, [match-spec.md](../spike/match-spec.md) (today's rules and data), and on the branch `unity`: `docs/unity/README.md` and `docs/unity/unity-layer.md`.

## 0. Scope and rules

**Milestone 1** is a skirmish: one person against one computer player, on a two-player map. The developer chose these systems on 2026-12-09: three distinct factions (USA, China, Soviet), and on 2026-12-11 a fourth, Iraq; a power grid, damage-type counters and upgrades; unit veterancy, player rank and rank powers; aircraft and anti-air; superweapons. This document adds the two that the chosen systems need: capture points and a computer player that obeys fog of war.

**Originality (handoff section 7, rule 1).** The study gives patterns; this document takes only patterns. Every name, unit, faction design and number here is the project's own. Two checks keep it so:

1. No name, unit, ability or number is copied from the reference game, its expansion, any mod of them (a Zero Hour mod on the developer's machine is off limits and was not opened), or other games of the same series. Red Alert has a Soviet side, so its names count too. Names avoided on purpose: Barracks, War Factory, Airfield, Airstrip, Command Center, Power Plant, Flak Track, Heavy Tank, Medium Tank, Light Tank, Rifle Infantry, Technical, Tank Hunter, Tunnel, Buggy, Raider, Ore Truck, Tank Destroyer, Interceptor, Oil Derrick, Oil Pump, Black Market, Marksman, Breacher, Mortar Team, Command Tank, Engineer, every reference unit and power name. For Iraq also: no ballistic-missile superweapon or missile-launcher truck (the reference game gave its insurgent-style faction both), and no real Iraqi unit, formation, weapon or operation name.
2. Units drawn from real hardware get generic names, and their models carry no national or maker's marks (asset-shortlist section 6).

Before names freeze, one agent checks every name of section 2 against the reference game, its mods and the Red Alert games, and lists clashes. The names below are **working names** (question Q9).

**What stays as today.** Map size and format, the tick rate (30 per second), fixed-point positions (1 tile = 1,024), integer-only rules, the build range around own structures (no builder units in milestone 1, question Q8), the production queue (paid at order, full refund on cancel, 5 entries), harvesters and finite resource nodes, and the defeat rule (a player with no counting structure is out).

## 1. Setting

**Recommendation: an alternate near future, 2041.** In this timeline the Soviet Union did not break up in 1991. It reformed late, kept its heavy industry, its army and its old doctrine, and by the 2030s it is a third great power next to the United States and China. This answers open question 3 of [tech-stack-decision.md](../research/tech-stack-decision.md): an alternate timeline, not a period setting. A period setting (a 1980s war) would rule out the modern look, drones and present-day hardware that the developer asked for; a "new Soviet Union" born after 2000 would need a long invented history. One change in 1991 explains the faction in one sentence.

**Why they fight.** Kolvara is a fictional land-locked republic in the high steppe where the three great powers meet. It holds the world's largest field of rare-earth ores (the magnets of every motor, turbine and missile of 2041) and the glacier rivers of the region. In 2041 its government falls. Each power sends a "stabilisation force" to protect its contracts and its border.

**Iraq.** Iraq's state rail and oil engineers built and run the Southern Corridor, the railway and pipeline that carry Kolvara's ores and fuel south toward the sea, and they know the dry steppe roads better than any foreign army. When the government falls, Iraq sends its own stabilisation force, a regular national army under its general staff, to protect the corridor and its workers. Emblem: two rivers meeting under a chevron, in sand and teal; no flag, eagle, star or script of the real state.

Incidents between the four forces grow into a limited war that is fought **only in Kolvara**: nuclear deterrence holds, so no side strikes another's homeland, and the superweapons are conventional theatre weapons.

**Why this setting (study pitfall 10).** Real nations as factions caused a ban, a censored edition and lasting criticism for the reference game. This setting keeps the developer's four nations but adds a light fictional layer: a fictional country as the only battlefield, no real city, no real leader or person, no real event after 1991, original emblems instead of national flags, and no side shown as evil. Each force follows orders to hold ground; the briefing text treats all four the same way.

**Tone (default, question Q1):** grounded near-future military, clean and readable, a little stylised to match the look. No gore, no civilians in the fight, no atrocities.

## 2. Factions

### 2.1 One stat model, four ways to do each job

All four factions share one stat model (study pattern 4): one damage table, one veterancy table, one bonus channel, one power rule. They differ in **which mechanism does each core job**.

| Job | USA: Reach | China: Scale | Soviet: Steel | Iraq: Stride |
|---|---|---|---|---|
| Identity | Few, expensive, precise units. Air power and research | Many cheap units. Mass production, drones, a big power grid | Heavy armour and artillery. Tough buildings, no power grid, units that harden in battle | The fastest units. Wheeled raids, forward bases, power on wheels, crews that learn together |
| Power | Small Fuel Cell Arrays. **Grace timer:** a deficit has no effect for its first 20 s | Large Grid Stations. **Surplus bonus:** supply at 150% of demand or more gives +15% production speed | **No power layer.** Every structure has its own generator. Immune to power raids and to the penalty; its structures cost more | **Mobile power:** no power structure. Generator Trucks give +45 while they have stood still for 3 s, 0 while moving. Power can follow the army, and a raid must hunt it |
| Income | Cargo Hauler: medium load, fast. **Contracts:** capture points and Oil Wells pay USA 50% more. **Oil Well** on an oil seep: high income, low HP | Ore Loader: small load, cheap, quick to fill. **Refining Line** upgrade: +25% per delivery. **Coal Mine** on open ground: modest income and +20 power | Ore Carrier: large load, slow, armoured. **Crypto Farm**, anywhere, on its own generator: its pay grows every minute it stands, up to a cap | Ore Runner: small load, the fastest harvester. **Any depot:** every complete Iraq structure is a drop-off, so a cheap Forward Post next to a node shortens every trip. **Trade Bazaar:** small steady income, plus 15% of the cost of every enemy unit Iraq destroys |
| Repair | **Repair Truck:** a support vehicle that repairs own vehicles near it | **Production learning:** no field repair; losses are cheap to replace (see unit growth) | **Field repair:** vehicles and infantry repair themselves out of combat, up to 50% of max HP | **Recovery:** the Recovery Crew (infantry) repairs vehicles; a destroyed Iraq vehicle returns 15% of its cost |
| Unit growth | **Research:** four player upgrades, the most of any faction | **Production learning:** every 5 units of one type trained cut that type's cost by 4%, down to −20% | **Hardening:** units gain veterancy from damage they survive, not only from kills | **Shared lessons:** when an Iraq unit earns kill XP, every other own armed unit within 4 tiles gains 25% of it |

Each faction mechanism is one data flag or one small rule, so the shared code stays one code path (study pattern 11, pitfall 3).

### 2.2 USA: Reach

The USA force fights far from home. It pays for quality: its units cost the most per unit of the two powered factions, and it wins by seeing first, striking precisely and repairing in the field.

| Kind | Working name | Role |
|---|---|---|
| Unit | Cargo Hauler | Harvester, 300 per load |
| Unit | Rifleman | Basic infantry |
| Unit | Missile Team | Infantry with guided missiles; hits ground **and** air |
| Unit | Recon Car | Fast wheeled scout, long sight |
| Unit | Strike Tank | Main battle tank: fast for its weight, costly |
| Unit | Repair Truck | Repairs own vehicles within 3 tiles; no weapon |
| Unit | Long Rifle | Sniper: very long range, kills infantry, long sight, weak against everything else |
| Unit | Field Engineer | Captures enemy structures, repairs own structures; no weapon *(phase 2)* |
| Unit | Missile Car | Wheeled tank hunter: long-range anti-tank missiles, light armour |
| Unit | Guided Howitzer | Precision artillery: small blast, long range, needs others to spot |
| Aircraft | Attack Helicopter | Hovers, stays in the field, rockets against ground |
| Aircraft | Strike Jet | Two heavy missiles per sortie, rearms on its pad |
| Aircraft | Tiltrotor | Carries 8 infantry; unarmed *(phase 2)* |
| Aircraft | Sky Picket | Unarmed radar plane: wide sight, reveals hidden units *(phase 2)* |
| Structure | Headquarters | Starting building, drop-off, trains Cargo Hauler, gives +30 power |
| Structure | Fuel Cell Array | Power +40 |
| Structure | Training Ground | Trains infantry |
| Structure | Vehicle Plant | Trains vehicles |
| Structure | Flight Line | Trains aircraft; 3 jet pads |
| Structure | Research Lab | Upgrades; needed for the superweapon |
| Structure | Missile Battery | Powered defence, hits ground and air |
| Structure | Oil Well | Income; only on an oil seep; low HP |
| Superweapon | Glide Strike Silo | One hypersonic glide warhead: very heavy damage in a small circle |

### 2.3 China: Scale

The China force wins by numbers and by industry: cheap units that get cheaper, a large grid that speeds production, and drones that strike from behind the line.

| Kind | Working name | Role |
|---|---|---|
| Unit | Ore Loader | Harvester, 200 per load, cheap |
| Unit | Rifle Trooper | Basic infantry, cheapest in the game |
| Unit | Rocket Trooper | Anti-tank infantry, ground only |
| Unit | Drone Launcher | Truck that launches strike drones: long-range splash fire, needs others to spot |
| Unit | Line Tank | Main battle tank: cheaper and lighter than the others |
| Unit | AA Missile Carrier | Anti-air vehicle, air only |
| Unit | Mortar Crew | Cheap indirect fire against infantry, needs others to spot |
| Unit | Drone Handler | Infantry with a small drone that spots and drops grenades *(phase 2)* |
| Unit | Relay Tank | Own tanks near it fire 15% faster; drones near it share its sight *(phase 2)* |
| Aircraft | Strike Drone | Cheap unmanned jet, three missiles per sortie |
| Aircraft | Escort Drone | Unmanned air-to-air jet, air only |
| Aircraft | Spotter Drone | Cheap unarmed hovering drone: spots for the Drone Launcher and Mortar Crew |
| Aircraft | Drone Bomber | Slow unmanned bomber: one run of 4 bombs along its flight line, then home |
| Structure | Headquarters | Starting building, drop-off, trains Ore Loader, 0 power |
| Structure | Grid Station | Power +100 |
| Structure | Infantry Hall | Trains infantry |
| Structure | Vehicle Works | Trains vehicles |
| Structure | Drone Hangar | Trains Strike Drones; 5 pads |
| Structure | Planning Bureau | Upgrades; needed for the superweapon |
| Structure | Cannon Tower | Powered defence, ground only |
| Structure | Coal Mine | Income and a little power; open ground |
| Superweapon | Swarm Launcher | Releases a swarm of loitering munitions that hunt enemy units |

### 2.4 Soviet: Steel

The Soviet force is the old army with new tools: the toughest tanks and buildings, the longest guns, no power grid to raid, and crews that get better the more fire they survive. It is slow, and each loss hurts.

| Kind | Working name | Role |
|---|---|---|
| Unit | Ore Carrier | Harvester, 500 per load, armoured, slow |
| Unit | Motor Rifleman | Basic infantry, tougher than the others |
| Unit | Rocket Gunner | Anti-tank infantry, ground only |
| Unit | Breakthrough Tank | Heavy tank: slow, the most hit points |
| Unit | Salvo Track | Rocket artillery: longest range, splash, minimum range, needs others to spot |
| Unit | AA Gun Track | Rapid-fire anti-air gun; also hits ground |
| Unit | Assault Gunner | Armoured infantry with a thermobaric launcher: splash against infantry |
| Unit | Sapper | Demolition charges on structures, clears mines *(phase 2)* |
| Unit | Fighting Track | Tracked autocannon carrier; carries 6 infantry in phase 2 |
| Aircraft | Assault Helicopter | Armoured helicopter, rockets against ground |
| Aircraft | Heavy Gunship | Very tough helicopter, autocannon against infantry and light vehicles |
| Aircraft | Lift Helicopter | Carries one vehicle or 8 infantry; unarmed *(phase 2)* |
| Structure | Headquarters | Starting building, drop-off, trains Ore Carrier |
| Structure | Muster Hall | Trains infantry |
| Structure | Tank Works | Trains vehicles |
| Structure | Rotor Pad | Trains helicopters; no pad limit |
| Structure | Engineering Bureau | Upgrades; needed for the superweapon |
| Structure | Crypto Farm | Income that grows each minute up to a cap; anywhere |
| Structure | Gun Emplacement | Unpowered defence, ground only |
| Superweapon | Siege Cannon | A giant gun: three shells that cover a wide area |

### 2.5 Iraq: Stride

The Iraq force fights the way it learned on the corridor roads: fast wheeled columns, power that moves with them and depots wherever the trucks stop. It wins by being where the enemy is not, and it trades badly in a head-on fight against heavy armour.

| Kind | Working name | Role |
|---|---|---|
| Unit | Ore Runner | Harvester, 170 per load, the fastest |
| Unit | Patrol Soldier | Basic infantry, the fastest on foot |
| Unit | Launcher Crew | Anti-tank infantry, ground only |
| Unit | Fast Attack Car | Fast wheeled raider with a machine gun, long sight |
| Unit | Cavalry Tank | Main battle tank: the fastest tank, lighter gun |
| Unit | Air Defence Truck | Long-range anti-air missiles, air only |
| Unit | Generator Truck | Gives power while parked; no weapon |
| Unit | Desert Scout | Hidden while standing still, long sight, light rifle *(phase 2)* |
| Unit | Recovery Crew | Infantry that repairs own vehicles; salvages wrecks for credits in phase 2 |
| Unit | Wheel Gun | 8-wheeled assault gun: big gun, fast, light armour |
| Aircraft | Ground Attack Jet | Cannon jet, four bursts per sortie, rearms on its pad |
| Aircraft | Pursuit Jet | Fast air-to-air jet, air only |
| Aircraft | Scout Helicopter | Light, fast, long sight, light guns |
| Structure | Headquarters | Starting building, drop-off, trains Ore Runner and Generator Truck, gives +20 power |
| Structure | Forward Post | Small cheap drop-off that extends the build range; does not count for survival |
| Structure | Infantry Camp | Trains infantry |
| Structure | Motor Pool | Trains vehicles |
| Structure | Jet Apron | Trains aircraft; 4 jet pads |
| Structure | Staff College | Upgrades; needed for the superweapon |
| Structure | Gun Post | Powered defence, ground only, quick to build |
| Structure | Trade Bazaar | Small income plus a share of the cost of enemy units destroyed |
| Superweapon | Reserve Depot | Calls a veteran battle group to an own Headquarters or Forward Post |

Sizes (units in milestone 1 / with phase 2, and structures): USA 11 / 14 and 9; China 11 / 13 and 9; Soviet 10 / 12 and 8; Iraq 12 / 13 and 9. Each has 2 to 4 aircraft and 1 superweapon. New units train in the existing buildings (infantry building, vehicle building, air building). Each faction has one income building (3.10). Iraq's power unit, the Generator Truck, is trained at the Headquarters, so it takes the place of a power structure in the tech order. Tech order for all four: Headquarters → infantry building → vehicle building → air building and tech building (both need the vehicle building) → superweapon (needs the tech building). Power structures, defences, income buildings and the Iraq Forward Post need only the Headquarters. Inside a building, the long-range or support units (Long Rifle, Guided Howitzer, Mortar Crew, Assault Gunner, Wheel Gun, Heavy Gunship, Drone Bomber) also need the tech building, so the first minutes stay simple.

### 2.6 Roster phases

The developer approved a larger roster on 2026-12-11. Units that only use systems milestone 1 already has (weapons, `indirect`, armour, helicopters, jets with pads) are in **milestone 1**. Units whose job needs a new system are in **phase 2**, after milestone 1; they keep their place in the tables so the art and the names can go ahead.

| Phase 2 unit | Faction | Needs this new system |
|---|---|---|
| Field Engineer | USA | Capturing structures; repairing structures |
| Tiltrotor | USA | Transports |
| Sky Picket | USA | Stealth and detection (its wide sight alone would fit milestone 1, but it has no job without hidden units) |
| Drone Handler | China | A unit that owns a second unit (its drone) |
| Relay Tank | China | Auras (a bonus to nearby units) and shared sight between units |
| Sapper | Soviet | Timed charges, mines |
| Lift Helicopter | Soviet | Transports, and carrying vehicles |
| Desert Scout | Iraq | Stealth and detection |
| Fighting Track (carrying only) | Soviet | Transports; it fights in milestone 1 |
| Recovery Crew (salvage only) | Iraq | Wrecks that stay on the map; it repairs in milestone 1 |

One milestone 1 change comes with this roster: **air-to-air** (section 3.5), because two fighters are in milestone 1.

## 3. Shared systems

### 3.1 Power grid: a clamped penalty

USA, China and Iraq (study pattern 3). Each player has two integers: **supply** (sum of complete power structures, the USA and Iraq Headquarters, and Iraq Generator Trucks that have stood still for 3 s) and **demand** (sum of complete consumers). A structure counts only when complete. Supply 0 and demand 0 is no deficit (study's edge-case pitfall).

| State | Condition | Production speed | Switched off |
|---|---|---|---|
| Normal | supply ≥ demand | 100% (China: 115% when supply ≥ 150% of demand) | nothing |
| Short | demand / 2 ≤ supply < demand | 75% | powered defences, the minimap, the superweapon countdown (paused) |
| Blackout | supply < demand / 2 | 60% | the same |

- "Production speed" applies to every queue, construction, upgrade research and nothing else. It never reaches 0, so a player can always rebuild (pattern 3).
- USA grace: when supply first drops below demand, a 20 s timer starts; the penalty applies only when it runs out. Power back to normal resets the timer. The HUD shows it.
- Integer rule: each queue keeps a progress counter that gains the speed percent (100, 75, 60 or 115) per tick and advances one build tick per 100.
- Iraq Generator Truck: its supply drops to 0 the tick it starts to move and comes back 3 s (90 ticks) after it stops. The HUD marks parked and moving trucks.
- The switch-off list is short and the HUD lists it in the power tooltip, so the real effect is visible (pitfall 5).

### 3.2 Damage types and armour

One axis (study pattern 5). Each weapon has one damage type and one of three target flags: **ground**, **air**, or **both**. A weapon never chooses a target its flag excludes. Each target has one armour class. Damage = weapon damage × percent ÷ 100, truncated, at least 1 (as today). Five blunt values only: **0, 20, 50, 100, 175**.

| Damage type → armour | Infantry | Light | Heavy | Structure | Air |
|---|---|---|---|---|---|
| Bullet (rifles, machine guns) | 100 | 50 | 20 | 20 | 50 |
| Cannon (tank guns, gun defences) | 20 | 100 | 100 | 50 | 0 |
| Rocket (guided missiles, rockets) | 20 | 100 | 175 | 50 | 100 |
| Blast (artillery, bombs, superweapons) | 175 | 100 | 50 | 175 | 0 |
| Flak (anti-air guns) | 50 | 50 | 20 | 20 | 175 |

- One lever per counter (pitfall 5): no extra scatter or hidden modifier against a class.
- Wrong-counter fights (pitfall 6): when a unit's damage against its target is 20% or less, the target shows an "ineffective" mark above it while being hit, and the unit card says "weak against". Example: a Rifleman does 2 damage per shot to a Strike Tank (12 × 20%, truncated), so one Rifleman needs about 120 s and five about 25 s.
- Splash (Blast weapons): full damage within the splash radius, nothing outside it; it hits all players' units except the firer's own (no friendly fire in milestone 1, for readability).
- Artillery-type weapons (`indirect`: Drone Launcher, Salvo Track, Guided Howitzer, Mortar Crew) may fire at any enemy that their owner sees within weapon range, not only within their own sight. They have a minimum range. This needs the vision of slice 1.

### 3.3 Upgrades

Player-wide, bought in the tech building, paid at order, refunded on cancel, one level each (no chains in milestone 1). Each one changes **one number** of a known group, and its button says the exact change (pitfall 5). Upgrade bonuses and veterancy bonuses add in one bonus channel: `final = base × (100 + sum of bonus percents) ÷ 100` (study pattern on additive bonuses).

| Faction | Upgrade | Cost | Time | Effect |
|---|---|---|---|---|
| USA | Smart Grid | 600 | 20 s | Fuel Cell Array +10 power |
| USA | Long-Range Optics | 1,000 | 30 s | All units +2 tiles sight |
| USA | Reactive Plating | 1,500 | 45 s | Vehicles and aircraft +15% max HP |
| USA | Precision Munitions | 1,800 | 50 s | Rocket weapons +12% damage |
| China | Refining Line | 1,000 | 30 s | +25% credits per harvester delivery |
| China | Datalink | 900 | 30 s | Drone Launcher and Cannon Tower +2 tiles range |
| China | Hardened Hulls | 1,200 | 40 s | Vehicles +15% max HP |
| Soviet | Thick Armour | 1,500 | 45 s | Heavy armour class +20% max HP |
| Soviet | Heavy Shells | 1,500 | 45 s | Cannon and Blast weapons +12% damage |
| Soviet | Field Kits | 800 | 30 s | Field repair cap 50% → 75% |
| Iraq | High-Output Generators | 600 | 20 s | Generator Truck +15 power |
| Iraq | All-Terrain Tyres | 1,000 | 30 s | Vehicles +10% speed |
| Iraq | Rangefinders | 1,200 | 40 s | Cannon weapons +1 tile range |

A max-HP upgrade keeps each unit's health ratio.

### 3.4 Veterancy and player rank

Two tracks fed by the same kills (study pattern 6).

**Unit veterancy.** Every unit with a weapon gains XP.

- XP for a kill = the victim's cost × (100 + 50 × victim's level) ÷ 100, to the unit that dealt the killing hit. Structures give their cost. Nothing under construction gives XP.
- Levels: Seasoned, Proven, Ace at 1×, 3× and 6× the unit's own cost in XP. One kill can skip a level.
- Each level: +15% max HP and +12% damage (bonus channel). A promotion heals 25% of max HP, so a promotion in a fight is felt (a deliberate choice, study pitfall on promotion).
- Soviet hardening: a Soviet unit also gains XP = damage it takes × its cost ÷ (2 × its max HP). Surviving one full health bar of damage is worth half a level 1.
- Iraq shared lessons: when an Iraq unit earns kill XP, every other own unit with a weapon within 4 tiles of the victim gains 25% of that XP (rounded down). A shared gain never passes XP on again.
- Shown as 1 to 3 chevrons over the unit and on its card.

**Player rank.** The player earns **merit** = the cost of every enemy unit and structure that the player's forces destroy.

| Rank | Merit | Command points gained |
|---|---|---|
| 1 | 0 | 0 |
| 2 | 2,000 | 1 |
| 3 | 6,000 | 1 |
| 4 | 12,000 | 1 |

Each faction has 4 powers; each costs 1 point, so a player owns at most 3 of the 4: a real choice. A bought power is ready at once. Cooldowns belong to the player, not to a building (pattern 6).

| Faction | Power | Needs rank | Cooldown | Effect |
|---|---|---|---|---|
| USA | Survey Kite | 2 | 100 s | An unarmed drone (air, 150 HP, sight 8) flies from the Headquarters to any point, stays there for 15 s, then leaves. It reveals along its path and can be shot down |
| USA | Supply Contract | 2 | 300 s | +600 credits at once |
| USA | Marked Strike | 3 | 300 s | After 3 s, 450 Blast within 1.5 tiles of a known point |
| USA | Sentry Posture | 4 | 270 s | All own units and defences +2 tiles sight and weapon range for 15 s |
| China | Militia Call-up | 2 | 170 s | 6 Rifle Troopers appear at the Headquarters |
| China | Rush Order | 2 | 210 s | All queues and construction at 1.5 times the speed for 30 s |
| China | Signal Jam | 3 | 300 s | Enemy units and defences within 6 tiles of a known point cannot fire for 8 s |
| China | Air Cover | 4 | 420 s | 2 Cover Drones (the Strike Drone's rocket on a hovering drone) appear over a known point, attack for 20 s, then leave |
| Soviet | Road March | 2 | 170 s | All own units +10% speed for 20 s |
| Soviet | Field Promotion | 2 | 330 s | Up to 6 selected units gain one level |
| Soviet | Smoke Screen | 3 | 300 s | For 12 s, tiles within 4 tiles of a known point are never "seen now" by the caster's enemies, and an enemy outside cannot target a unit inside |
| Soviet | Armoured Reserve | 4 | 480 s | A Breakthrough Tank appears at the Headquarters |
| Iraq | Raid Doctrine | 2 | 150 s | For 30 s, all own units +100% damage against harvesters and structures |
| Iraq | Route Survey | 2 | 150 s | Every enemy harvester is seen for 15 s, wherever it is |
| Iraq | Field Workshop | 3 | 120 s | Own units within 6 tiles of a known point regain 100% of max HP over 5 s |
| Iraq | Double Shift | 4 | 180 s | All own harvesters gather at triple speed for 60 s (unloading is instant in the simulation) |

Slice 9 (measured; `docs/unity/round-log.md`, "Slice 9 round"): four names changed after the name check (Precision Strike, Overwatch and Forced March are used in StarCraft II, Dawn of War III and Total War: Warhammer; Recon Drone is close to a Generals drone power), and the balance matrix (after merging the AI habits) moved these numbers from the first guesses: Supply Contract +1,500 every 210 s to +600 every 300 s; Precision Strike 600 Blast every 200 s to Marked Strike 450 every 300 s; Overwatch 20 s to Sentry Posture 15 s; Rush Order double speed to 1.5 times; Signal Jam 8 tiles for 12 s every 230 s to 6 tiles for 8 s every 300 s; Air Cover 4 drones for 30 s every 330 s to 2 for 20 s every 420 s; Forced March +40% to Road March +10%; Smoke Screen 6 tiles for 20 s every 230 s to 4 tiles for 12 s every 300 s; Armoured Reserve 2 tanks every 330 s to 1 every 480 s; Raid Doctrine rank 4, +40% for 25 s every 300 s to rank 2, +100% for 30 s every 150 s; Field Workshop 50% within 5 tiles every 220 s to 100% within 6 tiles every 120 s; Double Shift rank 2, double speed for 45 s to rank 4, triple speed for 60 s. Merit counts nothing for an entity under construction (as XP); a summoned unit that leaves gives nothing. The computer player buys in its faction's order: USA Survey Kite, Marked Strike, Sentry Posture; China Rush Order, Signal Jam, Air Cover; Soviet Road March, Smoke Screen, Armoured Reserve; Iraq Raid Doctrine, Field Workshop, Double Shift.

Area powers must target a point the player sees now or remembers (a known structure). The computer player obeys the same rule.

### 3.5 Aircraft and anti-air

- **Air layer.** An aircraft has the armour class Air, flies in a straight line, ignores blocked tiles and ground units, and is pushed apart only by other aircraft. It can be hit only by weapons with the flag *air* or *both*. Flight height is drawn, not simulated.
- **Helicopters** (USA Attack Helicopter, Soviet Assault Helicopter and Heavy Gunship, Iraq Scout Helicopter, and the China Spotter Drone, which moves like one) hover, stay in the field and have unlimited ammunition. They are built at any air building and need no pad.
- **Jets** (USA Strike Jet, China Strike Drone, Escort Drone and Drone Bomber, Iraq Ground Attack Jet and Pursuit Jet) have a clip. Each jet owns one pad of its air building; a jet can be ordered only while a pad is free (USA Flight Line 3 pads, China Drone Hangar 5, Iraq Jet Apron 4). After its clip is empty or its target dies, it flies home and rearms on the pad: 10 s for a full clip, less for a partial one. A jet on its pad is inside the building: it cannot be hit and dies with the building. A jet whose building is lost flies to another own air building with a free pad; with none, it circles the Headquarters and cannot rearm until a pad is free. (No slow death in milestone 1.)
- **Anti-air by faction.** USA: Missile Team, Missile Battery. China: AA Missile Carrier. Soviet: AA Gun Track. Iraq: Air Defence Truck, Pursuit Jet. China also has the Escort Drone.
- **Air-to-air.** Only weapons with the flag *air* on an aircraft hit aircraft: the Escort Drone and the Pursuit Jet. A fighter ordered onto an enemy aircraft flies to it and fires its clip; it never chooses a ground target. No dogfight movement: the same straight-line flight as every jet. The USA and the Soviet have no fighter, so their answer to aircraft stays on the ground.
- **Drone Bomber run.** The player gives a start point and a direction; it drops 4 bombs, 1.5 tiles apart, along that line, then flies home. Each bomb is a Blast splash. It is a unit with a clip of one run, not a power.
- No flares, lasers or jamming in milestone 1, and no "cannot be hit" window (study air pitfall).

### 3.6 Superweapons

One per faction (section 2), **at most one per player**, built only after the tech building.

- **Charge.** First charge 320 s after the building is complete; after each use, 280 s. The countdown pauses while its owner is Short or in Blackout (USA, China, Iraq).
- **Public.** Every player sees every superweapon's countdown in the top bar, hears a warning at 60 s and at 10 s, and sees the building through fog from the moment it is placed (study pattern 7). It reveals only its own footprint.
- **Use.** The owner targets any point; the effect starts after a 3 s warning marker that every player sees. Exception: the Iraq Reserve Depot targets one of its owner's own Headquarters or Forward Posts.

| Superweapon | Effect |
|---|---|
| Glide Strike Silo (USA) | 7,000 Blast within 2.5 tiles. Destroys most structures in the circle; a Headquarters survives |
| Swarm Launcher (China) | 24 munitions over 12 s. Each hits a seeded enemy unit (not structure) within 8 tiles of the target for 120 Rocket |
| Siege Cannon (Soviet) | 3 shells, 4 s apart, each 2,500 Blast within 3 tiles, at seeded points within 3 tiles of the target |
| Reserve Depot (Iraq) | 3 Cavalry Tanks, 2 Launcher Crews and 1 Air Defence Truck appear next to the chosen own structure, each already Seasoned. Units over the unit cap are not created. Worth about 3,700 credits; it wins by tempo, not by destroying a base |

- **Match option** `superweapons`: `on` (default, question Q5) or `off`. With `off` the superweapon structures are not in any build menu and the computer player ignores them.

### 3.7 Capture points

Neutral map objects (study pattern 1). They cannot be attacked and do not count for survival.

| Kind | While owned |
|---|---|
| Pump Station | 20 credits every 2 s (USA: 30). 300 credits once to the first player who captures it in the match |
| Radar Mast | Reveals a circle of 14 tiles around it |

- **Capture.** Any infantry unit ordered onto a point captures it by staying within 1 tile: 10 s for a neutral point, 20 s for an enemy point. Progress pauses while an enemy infantry unit is within 3 tiles, and resets when the capturer moves or takes damage. A progress ring shows it to every player who sees the point.
- **Maps.** `tools/make-map.mjs` places them with the map's point symmetry: per player 1 Pump Station near the base, and in the middle 1 Pump Station and 1 Radar Mast on each half.

### 3.8 Vision, and a computer player that obeys it

Today the fog is computed in the play layer (`src/play/sight.ts`) for drawing only, and the computer player reads the whole world. Milestone 1 moves vision into the simulation and makes the computer player use it (study pattern 8, pitfall 1).

**Vision rules (simulation).**

- Per player and per tile: never seen, remembered, or seen now. Each unit and complete structure reveals a circle of its sight radius to its owner. A seen tile stays "seen now" for 2 s after the last viewer leaves (no flicker).
- Remembered enemy structures stay as snapshots (type, position, owner, last known HP) until their tile is seen again. Moving units are never remembered.
- Sight (how far I reveal) and engage range (how far I shoot) stay separate numbers; static defences see exactly their weapon range (study vision pattern).
- Revealed to all: superweapons (section 3.6) and the 3 s target markers of powers and superweapons.
- The play layer's fog and remembered structures read this state; there is one computation, so the picture and the rules agree.

**Computer player rules.**

1. It reads enemies only through its own vision: units seen now, structures seen now or remembered. A test fails if any command of the computer player names a target that it does not see or remember.
2. Start positions are public map data (as for the person). Until it has seen an enemy structure it sends one fast unit to scout the enemy start; it attacks the nearest remembered enemy structure, else the enemy start.
3. Its build order, army mix, upgrades and powers come from **data per faction** (study pattern 10: primitives in code, strategy in data). As USA it puts Oil Wells on the free oil seeps inside its build range, nearest first.
4. **Power:** it keeps supply ≥ demand + one consumer, and builds a power structure before a consumer that would cause a deficit.
5. **Counters:** it counts the armour classes of enemy units it has seen in the last 120 s, and weights its training choice toward the unit with the best damage percent against that mix (a dot product with the armour table).
6. **Capture points:** early, one infantry unit to each neutral point within 25 tiles of its Headquarters; later it retakes lost points.
7. **Powers and superweapon:** buys powers in data order; casts an area power at the visible or remembered spot that maximises enemy value in the circle (a coarse grid search over what it knows); casts economy powers when ready. As Iraq it fires the Reserve Depot at its own Forward Post or Headquarters nearest to the nearest known enemy structure, and keeps Generator Trucks parked inside its base.
8. **Recovery:** it rebuilds a lost Headquarters, production building or power structure when credits allow (study pitfall: a rebuild budget of 0 kills the late game). Rule 12 gives the order and the budget.
9. **Difficulty:** one level in milestone 1 (question Q7). Levels later change behaviour, never unit stats.
10. **Regroup before attacking:** new units gather at the staging point and join an attack in groups of at least 6, and at least as many as the enemy combat units it knows of; an army that has stopped growing, or that is superior, attacks only with at least 6. No single unit walks into defences. Once the map is mined out it waits for 12 units at most, and 5 minutes later it goes all in.
11. **Defend the base:** an enemy ground unit seen near its structures (12 tiles) or near a harvester on its own half (6 tiles) is a threat. Without an attack the whole army answers; during an attack, the units within 20 tiles of the threat and all new units turn back, and a raid of at least half the attack's size calls the whole attack back. After the threat, the defenders regroup (rule 10).
12. **Rebuild:** lost key structures come back in this order: Headquarters, power while it is short, production and tech buildings, income buildings. The army keeps back their cost for 2 minutes at most, then spends again; only the first superweapon is saved for.
13. **A later, stronger first attack:** not before minute 5, with 12 to 18 units (seeded); the superiority rule waits for the first attack. Scouting stays one unit. The numbers of rules 10 to 13 are AI data (`src/ai/habits.ts`).

**Detection.** No stealth units in milestone 1, so no detection. When stealth comes, detection is per player (study pitfall 7).

### 3.9 Survival

A player is out when no structure that **counts for survival** is left. Counting: Headquarters, production buildings, tech buildings, superweapons, power structures. Not counting: defences, income buildings (Oil Well, Coal Mine, Crypto Farm, Trade Bazaar), Forward Post, Generator Trucks (units), capture points. Iraq has no power structure, so its count is Headquarters, production, tech and superweapon buildings. This keeps a beaten player from hiding a cheap building (study pitfall 8).

### 3.10 Income buildings

Each faction has one income building (developer, 2026-12-11). Each is worth about half of that faction's harvester and pays back its cost in 3 to 4 minutes, so a harvester stays the better buy and the income building is the safe, steady one. None counts for survival (3.9). Numbers in 4.2.

| Building | Faction | Rule |
|---|---|---|
| Oil Well | USA | Only on an **oil seep**. 10 credits every 2 s; Contracts make it 15. Low HP: a raid target |
| Coal Mine | China | Open ground. 15 credits every 2 s and +20 power supply |
| Crypto Farm | Soviet | Anywhere; own generator, no power value. 10 credits every 2 s, +2 for each full minute it has stood, up to 30. A new farm starts at 10 |
| Trade Bazaar | Iraq | 12 credits every 2 s. While Iraq owns at least one complete Trade Bazaar, it gets 10% of the cost of every enemy unit it destroys (structures give nothing). The share does not stack with more bazaars. A drop-off, like every Iraq structure |

- **Oil seeps.** A new 2 × 2 map feature. Units pass over it; only an Oil Well can stand on it, so no faction can block one with another building. Seeps are public map data, like start positions. `tools/make-map.mjs` places them with the map's point symmetry: 2 on each player's side and 2 in the middle (6 on a two-player map). A destroyed Oil Well frees its seep.
- **Integer rule.** Income comes as whole credits on the 2 s tick, as for the Pump Station. The Crypto Farm counts its own full minutes from completion.

## 4. Starting numbers (first guesses)

Units of measure as in the code: time in seconds (× 30 = ticks), speed in fixed-point units per tick (÷ 1,024 × 30 = tiles per second), sight and range in tiles. Cooldown in ticks. "Targets": G ground, A air, GA both.

**Match constants:** start credits 3,000; each player starts with one complete Headquarters and 2 of its faction's harvesters; unit cap per player 80 (as today); resource nodes as today (12,000 near, 20,000 in the middle).

**Match setting "Resources per deposit":** a whole percent from 10 to 400 of the map's amounts, default 100 (the map's own, so the match is the same as without the setting). Every node holds `floor(amount * percent / 100)`, at least 1: near and middle nodes keep their ratio. Presets Scarce 25, Low 50, Normal 100, High 200. Browser: `play.html?resources=50` and the start page; Unity: the setup screen before the match (Q24).

### 4.1 Units

| Faction | Unit | Cost | Build s | HP | Armour | Speed | Sight | Weapon: damage, type, range, cooldown, targets | Other |
|---|---|---|---|---|---|---|---|---|---|
| USA | Cargo Hauler | 700 | 12 | 450 | light | 80 | 5 | — | load 300, gather 75 ticks |
| USA | Rifleman | 120 | 5 | 100 | infantry | 50 | 7 | 12 Bullet, 5, 15, G | |
| USA | Missile Team | 300 | 8 | 90 | infantry | 42 | 8 | 45 Rocket, 7, 45, GA | |
| USA | Recon Car | 450 | 9 | 180 | light | 150 | 10 | 7 Bullet, 5, 8, G | |
| USA | Strike Tank | 1,000 | 15 | 480 | heavy | 72 | 9 | 75 Cannon, 8, 40, G | |
| USA | Repair Truck | 500 | 10 | 250 | light | 100 | 7 | — | repairs own vehicles within 3 tiles, 6 HP/s each |
| USA | Attack Helicopter | 1,300 | 18 | 330 | air | 130 | 9 | 26 Rocket, 6, 20, G | helicopter |
| USA | Strike Jet | 1,500 | 20 | 300 | air | 260 | 10 | 130 Rocket, 7, 15, G | jet, clip 2 |
| USA | Long Rifle | 400 | 10 | 80 | infantry | 44 | 11 | 60 Bullet, 10, 75, G | |
| USA | Missile Car | 800 | 13 | 260 | light | 110 | 9 | 70 Rocket, 10, 60, G | |
| USA | Guided Howitzer | 1,200 | 18 | 240 | light | 60 | 7 | 120 Blast, 13, 150, G | indirect, splash 1, min range 4 |
| USA | Field Engineer | 350 | 8 | 90 | infantry | 46 | 6 | — | phase 2: captures in 10 s; repairs structures 15 HP/s |
| USA | Tiltrotor | 1,400 | 20 | 450 | air | 200 | 8 | — | phase 2: helicopter, carries 8 infantry |
| USA | Sky Picket | 1,100 | 18 | 300 | air | 140 | 16 | — | phase 2: helicopter movement, reveals hidden units within 12 |
| China | Ore Loader | 350 | 7 | 320 | light | 96 | 5 | — | load 200, gather 45 ticks |
| China | Rifle Trooper | 100 | 4 | 90 | infantry | 50 | 7 | 11 Bullet, 5, 15, G | |
| China | Rocket Trooper | 200 | 6 | 80 | infantry | 42 | 7 | 40 Rocket, 6, 45, G | |
| China | Drone Launcher | 750 | 12 | 220 | light | 90 | 7 | 60 Blast, 11, 90, G | indirect, splash 1, min range 3 |
| China | Line Tank | 650 | 11 | 420 | heavy | 76 | 8 | 55 Cannon, 7, 40, G | |
| China | AA Missile Carrier | 650 | 10 | 240 | light | 96 | 9 | 40 Rocket, 9, 30, A | |
| China | Strike Drone | 900 | 14 | 200 | air | 220 | 10 | 70 Rocket, 7, 12, G | jet, clip 3 |
| China | Mortar Crew | 300 | 7 | 80 | infantry | 40 | 7 | 30 Blast, 9, 90, G | indirect, splash 1, min range 3 |
| China | Escort Drone | 700 | 11 | 160 | air | 300 | 10 | 35 Rocket, 8, 15, A | jet, clip 6 |
| China | Spotter Drone | 300 | 6 | 120 | air | 160 | 12 | — | helicopter movement |
| China | Drone Bomber | 1,600 | 24 | 450 | air | 140 | 8 | 120 Blast × 4 bombs, —, —, G | jet, clip 1 run, splash 1.5 per bomb |
| China | Drone Handler | 350 | 8 | 80 | infantry | 44 | 7 | drone: 20 Blast, 8, 60, G | phase 2: drone sight 9, splash 0.5 |
| China | Relay Tank | 1,000 | 15 | 450 | heavy | 72 | 10 | 45 Cannon, 7, 40, G | phase 2: aura 5 tiles |
| Soviet | Ore Carrier | 1,000 | 16 | 800 | heavy | 56 | 5 | — | load 500, gather 120 ticks |
| Soviet | Motor Rifleman | 110 | 5 | 120 | infantry | 46 | 7 | 12 Bullet, 5, 15, G | |
| Soviet | Rocket Gunner | 250 | 7 | 100 | infantry | 40 | 7 | 55 Rocket, 6, 60, G | |
| Soviet | Breakthrough Tank | 1,400 | 20 | 800 | heavy | 52 | 9 | 110 Cannon, 8, 55, G | |
| Soviet | Salvo Track | 1,100 | 16 | 260 | light | 64 | 7 | 90 Blast, 14, 150, G | indirect, splash 2, min range 5 |
| Soviet | AA Gun Track | 700 | 11 | 360 | light | 80 | 8 | 10 Flak, 7, 6, GA | |
| Soviet | Assault Helicopter | 1,600 | 22 | 650 | air | 100 | 9 | 45 Rocket, 6, 30, G | helicopter |
| Soviet | Assault Gunner | 450 | 10 | 180 | infantry | 38 | 7 | 45 Blast, 4, 60, G | splash 1 |
| Soviet | Fighting Track | 750 | 12 | 420 | light | 84 | 8 | 14 Bullet, 6, 10, G | phase 2: carries 6 infantry |
| Soviet | Heavy Gunship | 2,000 | 26 | 900 | air | 90 | 9 | 16 Bullet, 7, 8, G | helicopter |
| Soviet | Sapper | 400 | 9 | 110 | infantry | 44 | 6 | 400 Blast, 1, 300, G | phase 2: structures only, clears mines |
| Soviet | Lift Helicopter | 1,300 | 20 | 600 | air | 110 | 8 | — | phase 2: helicopter, carries 1 vehicle or 8 infantry |
| Iraq | Ore Runner | 550 | 10 | 350 | light | 110 | 5 | — | load 170, gather 60 ticks |
| Iraq | Patrol Soldier | 110 | 5 | 90 | infantry | 58 | 7 | 11 Bullet, 5, 15, G | |
| Iraq | Launcher Crew | 260 | 7 | 85 | infantry | 48 | 7 | 50 Rocket, 6, 55, G | |
| Iraq | Fast Attack Car | 400 | 8 | 170 | light | 160 | 9 | 9 Bullet, 5, 9, G | |
| Iraq | Cavalry Tank | 850 | 13 | 420 | heavy | 88 | 8 | 65 Cannon, 7, 40, G | |
| Iraq | Air Defence Truck | 650 | 10 | 230 | light | 104 | 10 | 45 Rocket, 10, 35, A | |
| Iraq | Generator Truck | 450 | 9 | 300 | light | 90 | 5 | — | +45 power after 3 s parked, 0 while moving |
| Iraq | Ground Attack Jet | 1,200 | 18 | 260 | air | 280 | 9 | 40 Cannon, 5, 10, G | jet, clip 4 |
| Iraq | Recovery Crew | 300 | 7 | 90 | infantry | 50 | 6 | — | repairs one own vehicle within 2 tiles, 8 HP/s |
| Iraq | Wheel Gun | 900 | 13 | 330 | light | 120 | 8 | 85 Cannon, 8, 50, G | |
| Iraq | Pursuit Jet | 1,000 | 16 | 220 | air | 320 | 10 | 50 Rocket, 8, 15, A | jet, clip 4 |
| Iraq | Scout Helicopter | 650 | 10 | 220 | air | 170 | 11 | 8 Bullet, 5, 8, G | helicopter |
| Iraq | Desert Scout | 250 | 7 | 70 | infantry | 60 | 11 | 8 Bullet, 5, 20, G | phase 2: hidden after 3 s still |

### 4.2 Structures

Footprint in tiles. Hit points are 5 times the first guesses since the slice 11 balance pass (section 4.5). Power: + supply, − demand. Soviet structures have no power value. Iraq supply comes from the Headquarters and Generator Trucks (4.1).

| Faction | Structure | Cost | Build s | HP | Footprint | Power | Notes |
|---|---|---|---|---|---|---|---|
| USA | Headquarters | 3,000 | 60 | 15,000 | 4 × 4 | +30 | drop-off; trains Cargo Hauler |
| USA | Fuel Cell Array | 400 | 10 | 3,000 | 2 × 2 | +40 | |
| USA | Training Ground | 500 | 15 | 6,000 | 3 × 3 | −10 | |
| USA | Vehicle Plant | 1,200 | 25 | 9,000 | 3 × 3 | −20 | |
| USA | Flight Line | 1,400 | 30 | 8,000 | 4 × 4 | −20 | 3 jet pads |
| USA | Research Lab | 1,500 | 30 | 7,000 | 3 × 3 | −30 | |
| USA | Missile Battery | 900 | 20 | 5,000 | 2 × 2 | −25 | 50 Rocket, 9, 45, GA; powered |
| USA | Oil Well | 1,600 | 25 | 2,500 | 2 × 2 | 0 | only on an oil seep; 15 credits every 2 s with Contracts |
| USA | Glide Strike Silo | 4,500 | 90 | 12,500 | 4 × 4 | −60 | |
| China | Headquarters | 3,000 | 60 | 16,000 | 4 × 4 | 0 | drop-off; trains Ore Loader |
| China | Grid Station | 900 | 18 | 5,000 | 3 × 3 | +100 | |
| China | Infantry Hall | 400 | 12 | 5,500 | 3 × 3 | −10 | |
| China | Vehicle Works | 1,000 | 22 | 9,000 | 3 × 3 | −20 | |
| China | Drone Hangar | 1,000 | 22 | 6,000 | 3 × 3 | −20 | 5 jet pads |
| China | Planning Bureau | 1,200 | 25 | 7,000 | 3 × 3 | −30 | |
| China | Cannon Tower | 600 | 15 | 6,000 | 2 × 2 | −25 | 45 Cannon, 8, 30, G; powered |
| China | Coal Mine | 1,600 | 25 | 6,000 | 3 × 3 | +20 | 15 credits every 2 s |
| China | Swarm Launcher | 4,500 | 90 | 12,500 | 4 × 4 | −60 | |
| Soviet | Headquarters | 3,000 | 60 | 19,000 | 4 × 4 | — | drop-off; trains Ore Carrier |
| Soviet | Muster Hall | 550 | 15 | 7,000 | 3 × 3 | — | |
| Soviet | Tank Works | 1,400 | 28 | 11,000 | 3 × 3 | — | |
| Soviet | Rotor Pad | 1,100 | 22 | 6,500 | 3 × 3 | — | helicopters only |
| Soviet | Engineering Bureau | 1,500 | 30 | 9,000 | 3 × 3 | — | |
| Soviet | Crypto Farm | 1,500 | 25 | 6,000 | 3 × 3 | — | 10 credits every 2 s, +2 per full minute, cap 30 |
| Soviet | Gun Emplacement | 700 | 15 | 8,000 | 2 × 2 | — | 60 Cannon, 8, 40, G |
| Soviet | Siege Cannon | 4,500 | 90 | 15,000 | 4 × 4 | — | |
| Iraq | Headquarters | 3,000 | 60 | 15,000 | 4 × 4 | +20 | drop-off; trains Ore Runner and Generator Truck |
| Iraq | Forward Post | 350 | 10 | 3,500 | 2 × 2 | −5 | drop-off; extends the build range; needs only the Headquarters |
| Iraq | Infantry Camp | 450 | 12 | 5,000 | 3 × 3 | −10 | drop-off |
| Iraq | Motor Pool | 1,100 | 22 | 8,000 | 3 × 3 | −20 | drop-off |
| Iraq | Jet Apron | 1,200 | 25 | 6,500 | 4 × 4 | −20 | drop-off; 4 jet pads |
| Iraq | Staff College | 1,300 | 28 | 6,500 | 3 × 3 | −30 | drop-off |
| Iraq | Gun Post | 550 | 12 | 5,000 | 2 × 2 | −20 | drop-off; 50 Cannon, 7, 35, G; powered |
| Iraq | Trade Bazaar | 1,300 | 20 | 4,500 | 3 × 3 | 0 | drop-off; 12 credits every 2 s; 10% of the cost of enemy units destroyed |
| Iraq | Reserve Depot | 4,500 | 90 | 12,500 | 4 × 4 | −60 | drop-off |

### 4.3 Sanity checks on the guesses (estimates, not measured)

- **Income per harvester**, nodes 8 to 10 tiles away: Cargo Hauler about 1,700 credits per minute, Ore Loader about 1,450, Ore Carrier about 2,000, Ore Runner about 1,300 (more with a Forward Post next to the node; loads after the slice 11 balance pass). Cost per credit-per-minute: China 0.24 (cheapest, most units to raid), USA 0.41, Iraq 0.42, Soviet 0.50 (most robust). A Pump Station (600 per minute, USA 900) is worth about half a harvester for USA and China and a third for the Soviet.
- **Income buildings** (per minute, against half a harvester; payback): Oil Well 450 for USA against 850, 3.6 min (two of them; 900 and 2,700 before the slice 11 balance pass); Coal Mine 450 plus 20 power (worth about 180 credits of Grid Station) against 550, 3.6 min; Crypto Farm 300 rising to 900 after 10 min against 1,000, 3.9 min (it earns 1,560 in its first 4 min); Trade Bazaar 360 against 750, 3.6 min, plus the share: destroying 2,000 credits of units a minute adds 200. Harvesters pay back in under 30 s, so no faction opens with an income building. The power numbers below leave the income buildings out (the Coal Mine only adds supply).
- **Power:** a full USA base (one of each structure, two Missile Batteries) needs 190 and has 30 + 40 per Fuel Cell Array, so 4 arrays. A full China base needs the same 190: 2 Grid Stations cover it, 3 give the surplus bonus (285 or more). A full Iraq base (one of each structure, two Gun Posts, one Forward Post) needs 185 and has 20 + 45 per parked Generator Truck, so 4 trucks (1,800 credits, as China's 2 Grid Stations).
- **Match length:** with 3,000 start credits a superweapon is complete at about minute 10 to 12 and fires first at about minute 16 to 17. The target is a 20 to 25 minute match (question Q4). Measured in the balance pass (section 4.5): median 12.8 minutes, a quarter of the matches past 19.
- **Counters:** Strike Tank against Line Tank, both firing from the start: the Strike Tank wins with about 30% HP left. Rocket Trooper against Strike Tank: 40 × 175% = 70 per 1.5 s, so 5 troopers kill it with their second volley; its gun does 15 per shot to infantry (Cannon 20%) and needs about 7 s per trooper.
- **Iraq against Soviet armour:** Cavalry Tank against Breakthrough Tank loses with the Soviet tank near 60% HP; it takes about four Cavalry Tanks (3,400) to beat two Breakthrough Tanks (2,800). Iraq should win on raids and position, not head-on.
- **New counters (larger roster).** Long Rifle against Rifle Trooper: 2 shots per trooper from 10 tiles, twice the trooper's range. Two Missile Cars (1,600) beat one Breakthrough Tank (1,400) when they open fire at 10 tiles; one alone loses. Wheel Gun against Line Tank: about even, the Wheel Gun ahead on range (8 against 7) and the Line Tank on cost. Heavy Gunship against Missile Team: one team needs about 30 s, five about 6 s; the gunship kills a team in under 2 s, so it is answered by Flak and the Missile Battery, not by a few teams. Pursuit Jet: one sortie (4 × 50 Rocket) kills one Strike Drone.

### 4.4 Four factions in a 1v1 milestone (balance note)

- **More pairings.** Four factions give 16 ordered pairings (10 without order, 4 of them mirrors) instead of 9. The CI matrix of slices 3 and 11 grows by about 78%: 16 × 10 seeds in slice 3, 16 × 20 = 320 matches in slice 11.
- **More ways to be broken.** Each faction must now hold 35% to 65% against three others, not two. Iraq adds a new axis (speed and raids) that hits the slow Soviet economy and China's cheap harvesters hardest; Gun Posts and Missile Batteries are its counter. The intended edges: Iraq raids well against China and the Soviet, trades badly into Soviet armour head-on, and is even with the USA.
- **Larger roster.** Milestone 1 grows from 30 to 44 units (56 with phase 2). Anti-air coverage: USA ground only (Missile Team, Missile Battery); China AA Missile Carrier and Escort Drone; Soviet AA Gun Track only, its weakest point; Iraq Air Defence Truck and Pursuit Jet. Counters added: Long Rifle and Assault Gunner hit China's mass infantry; Missile Car and Wheel Gun hit tanks at range from light hulls, so cannon tanks punish them up close; Guided Howitzer and Mortar Crew raise the value of spotting (Recon Car, Spotter Drone, Scout Helicopter); the Drone Bomber hits bases, Escort Drones and Flak answer it. Long-range units wait for the tech building (tech order, end of 2.5), so the opening stays the old, smaller roster.
- **Income buildings.** They make the late game richer and give each side a raid target that is not a harvester: the Oil Well dies fast (2,500 HP, the lowest of any structure) and sits on public seeps, the Crypto Farm rewards a Soviet player who holds still, the Trade Bazaar pays Iraq for the raids its roster is built for (with Raid Doctrine, a strong pair to watch in the balance pass). They need only the Headquarters, but their payback keeps them out of the first two minutes.
- **AI load.** One more data set of build order, army mix, upgrades and powers, and two new AI habits (park Generator Trucks; aim the Reserve Depot at a forward structure).
- **Cost to the milestone.** Iraq adds one roster (8 units, 8 structures) to art, AI data and tests, but no new shared system: its four mechanisms are flags on systems the other three already need.

### 4.5 Balance pass (slice 11, measured)

AI against AI, 16 pairings x 20 seeds on spike-crossing (`node tools/balance-matrix.mjs`; details and every changed number in `docs/unity/round-log.md`, "Balance pass").

- **Before:** USA won 107 of its 120 non-mirror matches; 5 of the 6 pairings were outside 35 to 65%; median length 6.2 minutes.
- **Cause:** the USA computer player never built its superweapon (its 2 Oil Wells at 2,700 were too dear to save for, and the superweapon waits for them), while the other three spent 4,500 on theirs around minute 4 and lost the fight that ended the match. USA aircraft were the second cause.
- **After:** every pairing between 38% and 55% (seeds 1 to 20); median 12.8 minutes, a quarter of the matches past 19. On seeds 21 to 40, Iraq against USA is 30% (the other five pairings 38% to 58%; median 12.3); over the 40 seeds every pairing is between 38% and 56%, Iraq against USA 41%.
- **Main levers:** every structure has 5 times its first-guess HP (a base outlasts one attack), and the superweapon damage against structures rises with it; the Oil Well costs 1,600 and pays 10; Iraq's refund (25% to 15%), bounty (15% to 10%) and Ore Runner load (200 to 170) come down; China's Ore Loader, Line Tank and Rocket Trooper improve; the USA Attack Helicopter and Strike Jet hit softer.
- **Two bugs found and fixed:** the computer player searched only the enemy start, so a last building out of sight of it was never found (now it searches waypoints on rings around the start); the Siege Cannon's seeded shell offsets did not turn with the far half of the map, which broke the half-turn symmetry of mirror matches.
- **One known stall:** USA against Iraq, seed 6: both sides spend the map, USA has no army left, and the Iraq computer player sends single soldiers into two Missile Batteries for 2 hours. It needs an AI habit (gather before attacking again).
- **Not reached:** the 20 to 25 minute target. One computer attack that breaks through still ends most matches; longer matches need AI habits (rebuilding, defending with production, later first attacks), not numbers.

**AI habits (after slice 11, measured; round log "AI habits").** The computer player regroups, defends, rebuilds and attacks later (section 3.8, rules 10 to 13).

- **Length:** median 18.4 minutes (seeds 1 to 20; 18.3 on 21 to 40), was 12.8; 15% of matches end between 20 and 25 minutes.
- **Balance:** seeds 1 to 20, every pairing between 38% and 60% except China against Soviet, 30% (a 5-point miss, accepted under the rule); seeds 21 to 40, China against USA 73%; over the 80 matches every pairing is between 35% and 66%.
- **Re-tuned numbers** (the fights come later, where the slice 11 China buffs and Iraq and USA nerfs went too far; partial reverts): China Line Tank 400 HP and 700 credits, Ore Loader load 170; Iraq refund 25%, bounty 15%, Ore Runner load 200; USA Attack Helicopter 360 HP, rocket 28; Soviet Assault Helicopter rocket 40.
- **The slice 11 stall is gone** (usa against iraq, seed 6).
- **Known open item: endgame stalls.** 7 of 640 matches still run at 90 minutes: the map is mined out, both bases hold (5 times the first-guess HP, defences), and the only income is the capture-point trickle. The pairing tests list three (usa against usa 6, usa against china 5, iraq against soviet 9). Slice 9's player powers are the natural lever; check these seeds again after it merges.

## 5. Data and code shape (constraints for the slices)

- **Data.** One file per faction (`src/data/factions/usa.ts`, `china.ts`, `soviet.ts`, `iraq.ts`) with one shared shape and strict validation (unknown or unused keys fail, study pitfall 2). Shared tables (damage types, armour, veterancy levels, power rule, rank thresholds) live in one shared file. Faction mechanisms are flags in the faction file (`powerModel: 'grace' | 'surplus' | 'none' | 'mobile'`, `dropOff: 'listed' | 'anyStructure'`, and so on), not copied code.
- **Simulation.** Integers only, no new allowed `Math` member, fixed iteration order (handoff rule 5). Percent math in integers, as in the damage formula today. Seeded points (swarm, siege shells) use the world's seeded generator.
- **Determinism checks.** Each slice that changes rules writes the golden fixtures again on purpose and says so in the spike log. The half-turn symmetry tests stay green for every slice (they need the faction choice mirrored, so symmetry tests run mirror matches: same faction on both sides).
- **Today's four test units** (`infantry_rifle`, `infantry_rocket`, `vehicle_scout`, `vehicle_tank`) stay as the fixture data of the existing tests until slice 3 replaces the match data.

## 6. Order of implementation: vertical slices

Each slice ends with a match that can be played in the Unity build and watched AI against AI in CI. For each slice: what changes in the **TypeScript rules** (the oracle: `src/sim/`, `src/data/`, `src/ai/`, `src/play/`, `src/match/`, `tools/make-map.mjs`) and in the **Unity layer** (`Rts.Core` port, `Rts.Run` decisions, `Rts.Game` copies, per unity-layer.md section 7). Every TypeScript change is ported to `Rts.Core` and passes the port's oracle check in CI before the slice counts as done.

Assumption (question Q10): new screen work (HUD panels, marks, rings) is written once, in `Rts.Run`, with its own tests; the browser page does not get a twin. The TypeScript side stays the oracle for rules and for the play model (`src/play/`).

| # | Slice | TypeScript rules (oracle) | Unity layer | Done when |
|---|---|---|---|---|
| 1 | **Vision in the simulation; AI obeys fog** | Per-player vision grid in `src/sim/` (seen now, remembered, 2 s linger), remembered structure snapshots, query functions. `src/play/sight.ts` reads it instead of computing its own. `src/ai/` reads enemies only through it; scouting rule. Units with `indirect` may acquire from owner vision (no such unit yet) | Port to `Rts.Core`. `Rts.Run` fog texture and remembered structures read the simulation's grid. No `Rts.Game` change | The AI-target test (3.8 rule 1) passes over 50 seeds; the AI still wins or loses every seed (no stall) |
| 2 | **Damage types, armour, target flags** | New 5 × 5 table and target flags (G, A, GA) in the shared data; weapon validation. Existing four units move to the new types | Port. `Rts.Run` overlay: "ineffective" mark; card text "weak against". Model slots unchanged | Table tests; fight-time tests for one right and one wrong counter |
| 3 | **Four factions, ground forces** | Faction files (harvesters, infantry, ground vehicles, Headquarters, infantry and vehicle buildings) and faction per player in the match config. Harvester shapes. Production learning (China), field repair (Soviet), Repair Truck (USA), recovery refund, Recovery Crew, any-structure drop-off and shared lessons (Iraq). Milestone 1 ground units of the larger roster (2.6). AI build order and army mix from faction data. Defeat rule of 3.9 | Port. Faction choice in the match config and the start screen. Model slots for every new type (placeholders allowed: `UnitVisual.placeholder`); ledger entries for real models. Command bar shows each faction's buttons | All 16 faction pairings end in CI over 10 seeds each; each faction's mechanism has a unit test |
| 4 | **Power grid and defences** | Power structures, supply and demand, the clamped penalty, switch-offs, USA grace, China surplus, Soviet none, Iraq Generator Trucks (parked-only supply). Structures may carry a weapon (defences); powered flag. Production progress in percent. AI power rule | Port. HUD power bar with grace timer and tooltip; minimap off when Short; defences drawn as structures with a turret slot | Power tests for each state and the 0/0 edge; an AI-vs-AI match where a raid on power is visible in the log |
| 5 | **Capture points** | Map object kind, capture order and progress, income, Radar Mast reveal, USA bonus. `make-map` places points and oil seeps symmetrically. AI capture rule | Port. Capture order cursor, progress ring, owner colour, models for Pump Station and Radar Mast | Capture tests (pause, reset, enemy point); maps regenerate byte-identical for the same arguments |
| 6 | **Tech buildings and upgrades** | Research Lab, Planning Bureau, Engineering Bureau, Staff College; upgrade queue; bonus channel; Refining Line; income buildings (Oil Well on seeps, Coal Mine, Crypto Farm, Trade Bazaar share). AI upgrade order | Port. Upgrade buttons with exact effect text; research progress on the building | Each upgrade changes exactly the number its text names (one test per upgrade) |
| 7 | **Veterancy** | XP, levels, promotion heal, Soviet hardening, Iraq shared lessons, bonus channel | Port. Chevrons over units and on cards; promotion effect | XP tests incl. level skip and hardening |
| 8 | **Aircraft and anti-air** | Air movement layer, air armour, target flags enforced, helicopters, then jets with pads, clip and rearm; air buildings; air-to-air weapons and the Drone Bomber run. AI builds and uses aircraft | Port. Flight height and bank in poses (`Rts.Run`), helicopter and jet models, pad slots on air buildings | Air tests (pads full, building lost, rearm time); AA counters aircraft in fight-time tests |
| 9 | **Player rank and powers** | Merit, ranks, points, 16 powers, player cooldowns, targeting rule (seen or remembered point). AI buys and casts powers (grid search) | Port. Rank panel, power buttons with cooldowns, targeting cursor and circle, warning markers | One test per power; AI casts only on known targets |
| 10 | **Superweapons** | 4 superweapons, one per player, charge and pause, public reveal and timers, warnings, `superweapons` option. AI builds and fires | Port. Countdown in the top bar for all players, warning texts, target marker, the four effects | Countdown and pause tests; with `off` no superweapon can be built |
| 11 | **Balance pass** | AI-vs-AI matrix: 16 pairings × 20 seeds; match length and win rates. Tune section 4 numbers | Playtest rounds in Unity (round log) | Every pairing wins between 35% and 65% for each side; median length within the target |

Why this order: slice 1 removes the worst pitfall (a cheating AI) while there is the least code to change, and slices 3 and 8 need its team vision. Slice 2 comes before the factions so that their rosters are written once against the final table. Slices 4 to 7 add one system each on top of playable factions. Aircraft (8) come before powers (9) because two powers spawn aircraft. Superweapons (10) come last because they depend on tech buildings, power and vision.

## 7. Not in milestone 1

Builder units (the build range stays), stealth and detection, transports and garrisons, capturing structures, auras, units that own drones, wrecks and salvage, mines and timed charges (these six carry the phase 2 units of 2.6), hero units, area denial (gas, fire, mines), walls, selling structures, multiple maps and player counts, more than one AI level, campaign, multiplayer. Each is a later decision.

Sound is in: the developer decided it after playing the build. The first pass is weapon fire and impacts per damage type, explosions, construction and production cues, short wordless acknowledgements, interface sounds, alerts, an end-of-match sting and desert wind (docs/audio/sound-shortlist.md).

## 8. Questions for the developer

Each question has a default. Work goes on with the default until the developer answers.

| # | Question | Default |
|---|---|---|
| Q1 | Tone and realism: grounded near-future military, or louder and pulpier? | Grounded, clean, a little stylised; no gore, no civilians |
| Q2 | Setting: alternate 2041 where the Soviet Union survived 1991, war only in the fictional Kolvara, Iraq there to guard the ore corridor it runs? | Yes |
| Q3 | Names on screen: the nation names "USA", "China", "Soviet Union", "Iraq" with original emblems and no real flags, or fictional bloc names over them? | Nation names, original emblems, no flags |
| Q4 | Target match length against the computer player? | 20 to 25 minutes |
| Q5 | Superweapons on or off by default in a skirmish? | On, one per player |
| Q6 | Faction signature styles: USA = Reach (air, research, precision), China = Scale (mass, drones, big grid), Soviet = Steel (heavy armour, artillery, no grid, hardening), Iraq = Stride (speed, mobile power, forward depots, shared XP)? | As written |
| Q7 | Computer player difficulty levels in milestone 1? | One level |
| Q8 | Keep building within a range of own structures in milestone 1, or add builder units now? | Keep the build range |
| Q9 | Unit names: plain working names as here, or flavour code names (to be checked for clashes)? | Working names until the clash check |
| Q10 | New screen parts only in the Unity build, with the TypeScript side as the rules oracle? | Yes |
| Q11 | Infantry as single soldiers (as today) or small squads? | Single soldiers |
| Q12 | Start credits 3,000, fixed, or a setting? | Fixed at 3,000 |
| Q13 | Iraq superweapon: a battle group called to a forward structure (Reserve Depot), or a strike like the other three? | Reserve Depot, kept clear of any missile superweapon |
| Q14 | Iraq in the first faction slice (slice 3), or added after slice 10 so the first three factions settle first? | Slice 3, with the other three |
| Q15 | The name check renamed 7 approved units (Marksman → Long Rifle, Tank Destroyer → Missile Car, Mortar Team → Mortar Crew, Command Tank → Relay Tank, Interceptor Drone → Escort Drone, Breacher → Assault Gunner, Iraq Interceptor → Pursuit Jet). Keep the new names? | Yes |
| Q16 | Relay Tank: a fire-rate aura on a China unit is close to the reference game's China fire-rate aura. Keep +15% fire rate, or use +1 tile range instead? | Keep as approved until phase 2 starts, then decide |
| Q17 | Air-to-air (Escort Drone, Pursuit Jet) in milestone 1, or move both fighters to phase 2 and keep "aircraft cannot hit aircraft"? | Milestone 1 |
| Q18 | Only China and Iraq get fighters; USA and Soviet answer aircraft from the ground. Intended? | Yes |
| Q19 | Long-range and support units (Long Rifle, Guided Howitzer, Mortar Crew, Assault Gunner, Wheel Gun, Heavy Gunship, Drone Bomber) also need the tech building? | Yes |
| Q20 | Drone Bomber: a line of bombs from a unit. An earlier review removed a Soviet bomb-line power as too close to the reference carpet bomb. Keep it as a unit? | Keep: a unit that can be shot down, not a power |
| Q21 | Trade Bazaar: a share of each kill is the same pattern as a cash-for-kills power the reference game gave the faction Iraq replaces. Keep it (as a building, 15%, not stacking)? | Keep |
| Q22 | Crypto Farm name: "Crypto Farm" (generic), or a plainer "Compute Farm"? | Crypto Farm |
| Q23 | Oil seeps are useful only to USA; other factions see them but cannot build on them. Fine, or should a captured seep pay any faction a little? | USA only |
| Q24 | Resources per deposit as a percent of the map's amounts (near and middle scale together), or one flat amount for every node? | Percent, 10 to 400, default 100 (decided with the setting) |

## 9. Limits

- Every number in sections 3 and 4 is a first guess, worked out on paper. None was played or simulated. The balance pass (slice 11) sets them.
- The income, power and fight-time estimates of section 4.3 are hand calculations from the table.
- The name clash check of section 0 has run only for the names added on 2026-12-11 (Iraq by hand; the larger roster by hand and web search against Generals, Zero Hour, Red Alert, the Tiberium games, StarCraft and Warhammer). It renamed Ore Truck and 7 roster names (Q15). Kept with a note: Field Engineer (the series has "Engineer" and "Combat Engineer", not this name), Sapper (found only in games outside the list), Heavy Gunship (the reference expansion has a gunship power, not this name). Income buildings: Oil Well, Coal Mine, Crypto Farm and Trade Bazaar found no clash (the series uses Oil Derrick and Oil Pump, both avoided; Black Market is a reference building, so Iraq uses Trade Bazaar). Mods were not searched one by one. The original three factions' names are still unchecked.
