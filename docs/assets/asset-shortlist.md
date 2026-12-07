# 3D model shortlist (2026-12-07)

Question: which free 3D models can replace the placeholder shapes that the render spike builds in code?

Method: coding agents searched six sources (Quaternius, Kenney and KayKit packs; Poly Pizza; Sketchfab; OpenGameArt; itch.io and others) and listed 108 candidates. A second agent opened each candidate's page and tried to refute its licence and download claims (93 confirmed). A critic then attacked the first shortlist. After that I checked every model in the table below myself through the public Sketchfab data API and the Poly Pizza pages: licence, face count, description, tags, comments and the names of the texture files. Raw agent output: [evidence/asset-search-2026-12-07.json](evidence/asset-search-2026-12-07.json).

## 1. Rules

1. **Licence:** CC0, CC-BY or CC-BY-SA. No NC (non-commercial), no ND (no derivatives), no "standard", "editorial" or missing licence.
2. **Content:** the author's own design, or the author's own model of real-world hardware. No copy of a unit, building or character of an existing game, and no model taken out of a game. The licence label of an uploader cannot clear either of these.
3. **Format:** GLB or glTF 2.0.
4. **Author's wishes:** a model with the Sketchfab "NoAI" tag is left out.
5. **Provenance check for every pick:** the author says how the model was made, the texture file names look like the author's own work, and no comment says it comes from a game.

## 2. The linked Sketchfab collection: 0 of 65 models usable

All 65 models were read through the public data API.

| Count | What |
|---|---|
| 65 | models in the collection |
| 57 | copies of units, buildings or logos of one strategy game series (the names, descriptions or tags say so) |
| 7 | real-world hardware made for mods of that series; none can be downloaded and none shows a licence |
| 1 | unclear; not downloadable |
| 51 | not downloadable at all (49 show no licence) |
| 14 | downloadable: 11 CC-BY (all 11 are copies of that series' units), 2 CC-BY-NC, 1 "Free Standard" |
| **0** | usable |

Several are also far too heavy for hundreds of units (35,000 to 745,000 faces).

## 3. Rejected after a closer look

"Seen" says who read the evidence: me (first-hand, 2026-12-07) or an agent (not re-checked by me).

| Model or set | Why | Seen |
|---|---|---|
| "(LOW POLY)" vehicle series by LM3D on Sketchfab (Abrams, Humvee, Bradley, T-90A, BMP, TOS-1), the first recommendation of the agents | The models look right, but the evidence says they were taken out of games. Measured: the texture files are named `Tex_0102_1.jpg`, `Tex_0051_0.jpg`, `AnyConv_com__texture_0006.jpg`, `AnyConv_com__p3dm_ru_main_dif.jpg` and `AnyConv_com__p3dm_ru_dif_Tex_0011_0.jpg`; the descriptions are empty; all six carry the NoAI tag. My reading of the names: `Tex_NNNN_N` is the pattern that tools which capture models from a running game write, and `p3dm_ru` is the name of a site known for models extracted from games. | me |
| "Modern Army Soldier with +24 pro Animations" | A commenter identifies the character as one from an existing game; the uploader answers that they took a model someone else had made. | agent |
| "Type 99 MBT" by philano | On hold: the author says "Modelled in Blender", a commenter says it is a tank from an existing game. Not settled. | description: me; comment: agent |
| "Mi-24 Hind" by Duane's Mind | On hold: two comments point at an existing game for its texture or look. | me |
| "Military Style Building (with animations)" by TampaJoey | NoAI tag. | me |
| "Low Poly Humvee" by duanesmind | The author says the textures probably came from an image search. | agent |
| "Rocket Artillery" by GhostNugget5686 | No sign of authorship: one-line description, no textures, published 15 minutes after the account was made. | description: me; timing: agent |
| "Low-poly Military Truck 2k" by Jungle Jim | Above budget (11,975 faces), and the author writes that the mesh glitches. | me |
| Quaternius, Kenney and KayKit kits (CC0, no login) | Clean and legal, but they are the toy look that was turned down. Kept as a fallback only. | agent |

## 4. First batch: two looks to compare

The clean candidates fall into two looks. The asset sheet will show both in the game's own light so that the look can be chosen by eye.

**Look A, realistic low-poly with painted textures** (closest to the linked collection, heavier, few models):

| # | Model | Author | Faces | Role | Source |
|---|---|---|---|---|---|
| A1 | Low Poly Abrams Free Model | Lasha-Georgy Bajadze (`gsr19891`) | 15,587 | USA main tank | [Sketchfab](https://sketchfab.com/3d-models/low-poly-abrams-free-model-ee925340fd0249bfac6f766c7eb81abd) |
| A2 | Low Poly M2 Bradley Free Model | Lasha-Georgy Bajadze (`gsr19891`) | 16,591 | USA troop carrier | [Sketchfab](https://sketchfab.com/3d-models/low-poly-m2-bradley-free-model-f5fbaf2aa97641b082e8d2acc91092a3) |
| A3 | T-72 Main Battle Tank - Low Poly (V1) | Vit Labs - VIT BIT (`vitlabs`) | 5,936 (3,594 at the top detail level) | Soviet main tank | [Sketchfab](https://sketchfab.com/3d-models/t-72-main-battle-tank-low-poly-v1-6299890721e14a64bede6f558ae0e4d6) |

A3 was built for strategy games: its description lists separate turret and gun pivots, a muzzle point and three detail levels.

**Look B, flat-colour low-poly** (one palette, 1,000 to 8,000 faces, many models in one style; two of the authors made theirs for a browser game with many units):

| # | Model | Author | Faces | Role | Source |
|---|---|---|---|---|---|
| B1 | M1 Abrams | Arthur C. Galuppo (`arthur80cristian`) | 1,548 | USA main tank | [Sketchfab](https://sketchfab.com/3d-models/m1-abrams-d325cb49878e4776b761c30aca315c45) |
| B2 | Humvee | madtrollstudio | 8,148 | USA light vehicle | [Poly Pizza](https://poly.pizza/m/Ebryot9iKM) |
| B3 | M939 Truck | J-Toastie | 7,710 | resource collector | [Poly Pizza](https://poly.pizza/m/y8lBpvMlim) |
| B4 | T-72 | ToporEnterprise (`lebedeventerprise`) | 977 | Soviet main tank | [Sketchfab](https://sketchfab.com/3d-models/t-72-d71852d8757942a0a5e955215b0ee172) |
| B5 | T-80B | Arthur C. Galuppo (`arthur80cristian`) | 2,294 | Soviet heavy tank | [Sketchfab](https://sketchfab.com/3d-models/t-80b-449fc951aa30435fa7149253e06c8465) |
| B6 | BTR-82A | ToporEnterprise (`lebedeventerprise`) | 986 | Soviet troop carrier | [Sketchfab](https://sketchfab.com/3d-models/btr-82a-cd1ba0c1f16f42aaac45234ced318605) |
| B7 | UAZ-469 SPG-9 | ToporEnterprise (`lebedeventerprise`) | 997 | Soviet light vehicle | [Sketchfab](https://sketchfab.com/3d-models/uaz-469-spg-9-11b4eed4d22e433fbc41c2c594720860) |
| B8 | Low Poly Lazar 3 Multipurpose Fighting Vehicle | Polyte | 8,686 | China troop carrier (stand-in: it is a Serbian vehicle) | [Sketchfab](https://sketchfab.com/3d-models/low-poly-lazar-3-multipurpose-fighting-vehicle-8408c2b2946d486b9cbf014c75f8686a) |

**Soldier and building** (both looks):

| # | Model | Author | Faces | Role | Source |
|---|---|---|---|---|---|
| C1 | Low Poly Soldier -Free | manoeldarochadeoliveira | 1,432, 5 animations | soldier for all three armies, recoloured | [Sketchfab](https://sketchfab.com/3d-models/low-poly-soldier-free-739772a9b0f14feeb4a4f1b45dadf4e3) |
| C2 | Factory Low-Poly | KIFIR (`kifir`) | 6,790 in four parts | vehicle factory | [Sketchfab](https://sketchfab.com/3d-models/factory-low-poly-7d3bc4d7ce6d48d9986a664d48f3cca1) |

Licences: every Sketchfab model above is CC-BY 4.0 (`http://creativecommons.org/licenses/by/4.0/`), none has the NoAI tag. The two Poly Pizza models show "Creative Commons Attribution"; the search agent read version 3.0 from the site's licence link.

More models by the same authors, for a second batch once a look is chosen: BTR-70 (ToporEnterprise); Leopard 2, AS332 Super Puma and Bell 412 helicopters (Arthur C. Galuppo); M1A1 Abrams [Low Poly] (HurrricaneZer0x, 3,240 faces).

## 5. Credit lines (ledger draft)

CC-BY needs the title, the author, the source and the licence, and a note when the model was changed. The final ledger (`assets/ledger.json`) will add the file hash and the download date.

- "Low Poly Abrams Free Model" and "Low Poly M2 Bradley Free Model" by Lasha-Georgy Bajadze, Sketchfab, CC BY 4.0.
- "T-72 Main Battle Tank - Low Poly (V1)" by Vit Labs - VIT BIT, Sketchfab, CC BY 4.0.
- "M1 Abrams" and "T-80B" by Arthur C. Galuppo, Sketchfab, CC BY 4.0.
- "T-72", "BTR-82A" and "UAZ-469 SPG-9" by ToporEnterprise, Sketchfab, CC BY 4.0.
- "Low Poly Lazar 3 Multipurpose Fighting Vehicle" by Polyte, Sketchfab, CC BY 4.0.
- "Low Poly Soldier -Free" by manoeldarochadeoliveira, Sketchfab, CC BY 4.0 (the author asks for no credit; it is given anyway).
- "Factory Low-Poly" by KIFIR, Sketchfab, CC BY 4.0.
- "Humvee" by madtrollstudio and "M939 Truck" by J-Toastie, Poly Pizza, CC BY 3.0.

## 6. Gaps

| Gap | Realistic way to fill it |
|---|---|
| No clean Chinese tank, and no Chinese light vehicle or troop carrier | Use a stand-in at first (B8, or a recoloured B5). Later: commission one, or build one in an AI model generator whose terms allow it. |
| One soldier model for three armies | Recolour per army. Its 5 animations are not named on the page; check that they cover idle, walk, shoot and die. |
| Base buildings: only generic factories and plain military blocks are free | Share buildings between the armies and vary colour and layout. Look for more after the look is chosen. |
| Look A covers only 3 vehicles | If look A wins, more models in that style will be hard to find for free. |
| Real names and marks | Models of real hardware get generic names in the game, and national or maker's marks are removed. |

## 7. Not verified yet

- The download formats and file sizes on Sketchfab: the site shows them only after login. Sketchfab normally offers its own glTF and GLB conversions for every downloadable model; this was not seen.
- The names of the soldier's 5 animations.
- How the models look in the game's light, palette and camera distance. That is what the asset sheet is for.
- The triangle counts are the sites' face counts, not measured.

## 8. How the files get here

Sketchfab downloads need a free Sketchfab account; Poly Pizza downloads do not. No file is downloaded without the developer's approval of this list. Files go to `assets/incoming/`, one folder per model, and enter the game only through the licence ledger.

## 9. Download status (2026-12-07)

The developer approved the download of the 13 models of section 4 on 2026-12-07.

| # | Model | Status | File | Measured with the project's reader |
|---|---|---|---|---|
| B2 | Humvee (madtrollstudio) | **In the game's assets** | `public/assets/models/humvee-madtrollstudio/humvee.glb`, 556,944 bytes, sha256 `7b00cd67…de8023` | 8,148 triangles, 1 material with a 285-byte PNG palette texture, no warnings |
| B3 | M939 Truck (J-Toastie) | **In the game's assets** | `public/assets/models/m939-truck-jtoastie/m939-truck.glb`, 685,984 bytes, sha256 `146c6fc6…794ae4` | 9,938 triangles (the site says 7.7k faces), 11 untextured materials, no warnings |
| A1 to A3, B1, B4 to B8, C1, C2 | the 11 Sketchfab models | Waiting: Sketchfab asks for a login before any download (seen first-hand: the download button opens the login form) | | |

Seen first-hand on both Poly Pizza pages: the licence link is `https://creativecommons.org/licenses/by/3.0/` (CC BY 3.0). Both files are GLB version 2 written by FBX2glTF v0.9.7 and need no glTF extension. Both models have their front on glTF's -X axis, so the manifest turns them by 90 degrees.

Roles in the match until the late evening of 2026-12-07: the Humvee draws the scout car, the truck draws the resource collector (`src/render/match/unit-models.ts`). Since that night the jeep and the pickup of the Zsky pack draw them (section 10.8), and the Humvee and the truck stay in the asset library. Since the evening of 2026-12-07 the tank and the three buildings are real models too (section 10.6), and since the late evening both soldiers (section 10.7). Every unit type and structure type of a match is now drawn by a real model (a soldier is the downloaded body with a weapon of the project; a structure still stands on a base slab built in code).

The developer answered "Not now" to the Sketchfab sign-in on 2026-12-07, so the 11 Sketchfab models stay on hold. Section 10 lists a second batch that needs no login.

Sizes (measured on 2026-12-07, see the spike log): a match with 5 model vehicles costs nothing measurable. 150 Humvees in the 500-unit benchmark scene about double the GPU time per frame (p50 11.0 ms against 5.4 ms; runs off screen, 3 each). So 8,000 to 10,000 triangles per vehicle is fine for a match of some dozens of vehicles and too much for hundreds. For the next picks, prefer the models of about 1,000 to 2,500 triangles (B1, B4 to B7), or add lighter versions for far views (levels of detail).

## 10. Second batch without login (candidates, 2026-12-07)

Question: which models for the tank, the soldier and the three base buildings can be downloaded without an account?

Method: I searched Poly Pizza (33 search words, 4 author profiles, about 80 model pages), looked at the preview pictures of 68 candidates myself, and then opened the pages of the picks on Poly Pizza, itch.io and OpenGameArt. Nothing was downloaded. Pictures: [tank candidates](evidence/poly-pizza-tank-candidates-2026-12-07.jpg), [soldier candidates](evidence/poly-pizza-soldier-candidates-2026-12-07.jpg).

### 10.1 Picks (the developer approved the download on 2026-12-07; status in section 10.5)

| # | File | Source | Size | Licence | Author | For |
|---|---|---|---|---|---|---|
| D1 | `military_vehicles_lp.zip` | [OpenGameArt "Vehicles Pack"](https://opengameart.org/content/vehicles-pack), file `https://opengameart.org/sites/default/files/military_vehicles_lp.zip` | 4,985,292 bytes | CC BY 4.0 | Zsky | tank now; light tank, helicopter, jeep and truck later |
| D2 | `military_base.zip` | [OpenGameArt "Military Base Pack"](https://opengameart.org/content/military-base-pack), file `https://opengameart.org/sites/default/files/military_base.zip` | 5,866,438 bytes | CC BY 4.0 | Zsky | headquarters, barracks, factory; props later |
| D3 | `soldier.glb` | [Poly Pizza "Soldier"](https://poly.pizza/m/9wbCF0iWpu), file `https://static.poly.pizza/140a0418-4b13-4f76-bee0-530ea05c9b6b.glb` | not read (the site says 3,346 triangles) | CC BY 3.0 | J-Toastie | both infantry types |

Seen first-hand on 2026-12-07:

- **D1, D2.** Both OpenGameArt pages name Zsky as the author, show CC-BY 4.0 and say "FBX, OBJ and BLEND formats". The sizes are the servers' `content-length` values (both files were last changed on 2021-06-02). The base pack page has the notice "Credit to this link https://www.patreon.com/Zsky is mandatory". D1 holds 9 vehicles: tank, light tank, helicopter, jeep, truck, ambulance car, military boat, military motorbike and bike. D2 holds "+20 models": living quarters, medic tents, a radio station with a dish, a sniper tower, containers, landing pads, barriers and a fuel tank. Pictures: [tank](evidence/poly-pizza-zsky-tank-2026-12-07.jpg), [vehicles pack](evidence/itch-zsky-military-vehicles-pack-2026-12-07.jpg), [base pack](evidence/itch-zsky-military-base-pack-2026-12-07.jpg).
- **Who made D1 and D2.** The author's own itch.io page of the vehicles pack says "Low Poly Models made by @Zsky_01" and links the author's Patreon, Twitter and Facebook. The same author has 311 models in one style on Poly Pizza. The single tank on Poly Pizza (2,796 triangles) has no comments. One tag of the base pack is the name of an existing game; the models are plain base objects (tents, containers, a dish), not units of that game.
- **D3.** The page links `https://creativecommons.org/licenses/by/3.0/`. The author writes: "A simple low poly soldier. Rigged with a mixamo idle animation." The file has one animation, named `mixamo.com`. No comments. J-Toastie also made the M939 truck that is in the game. Picture: [soldier](evidence/poly-pizza-jtoastie-soldier-2026-12-07.jpg).

### 10.2 Work that these files need

1. **A reader for OBJ files.** D1 and D2 have no glTF files, and the game reads only glTF. A project tool must turn OBJ and MTL text into GLB. Whether the tank's turret is a separate object in the OBJ file is not known before the download; without it the turret cannot turn.
2. **Walk and shoot clips for the soldier.** D3 has only a standing clip. The game's own clips must drive the model's skeleton. The standing clip comes from Mixamo: the game should not ship it; the ledger must say that the clip was removed.
3. **Credit.** CC BY 4.0 for D1 and D2 with the author's Patreon link; CC BY 3.0 for D3.

### 10.3 Held or rejected

| Model or set | Why |
|---|---|
| KolosStudios "Military Pack" on Poly Pizza (14 models: two soldiers with 1,785 and 1,077 triangles, a tank with 760, a military tent) | No sign of authorship: no description, all 14 models uploaded within one minute on the day the account was made (2022-02-06), and two web searches found no other trace of the author. The 3 comments on the soldier say nothing about where it comes from. The soldier has only one clip (`Armature|Standing`). This is the rule that rejected "Rocket Artillery" in section 3. |
| "Tank" by PabloLuna57 on Poly Pizza | Same triangle count (760) and look as the KolosStudios tank, uploaded in 2025 with the description "Prueba" (test): a second upload of that model. |
| Three soldiers by madtrollstudio | 7,104 to 10,834 triangles and no animation: too heavy for infantry. |
| Buildings on Poly Pizza | The six "Barracks" models are old-world houses, the depots are space-base parts, the rest are town houses. One clean fallback: "Factory" by Poly by Google, 538 triangles, CC BY 3.0, `https://poly.pizza/m/fCiJW5Qdgbf`. |
| Tanks by Quaternius (CC0, 6,058 to 11,402 triangles) | Clean, but 2 to 4 times heavier than the Zsky tank. |

### 10.4 Access problem on Poly Pizza

On the afternoon of 2026-12-07 Poly Pizza's file host answered my command-line header requests with HTTP 403 and `cf-mitigated: challenge` (a bot check). The same requests worked in the morning. Before that I had sent about 130 page requests in a few minutes from the browser pane, and one header request with a browser-like client name (a mistake; every other request uses the plain name `curl`). My reading, not proven: a rate rule. The bot check is not worked around. For D3 that leaves two ways: the same plain request later, or the developer clicks "Download" on the page. OpenGameArt answers plain requests (HTTP 200).

### 10.5 Download status (2026-12-07, evening)

The developer answered "Yes, download" for D1, D2 and D3.

| # | Status | File on disk (`assets/incoming/`, not in the repository) | Bytes | SHA-256 |
|---|---|---|---|---|
| D1 | **Downloaded** with the plain request | `zsky-vehicles-pack/military_vehicles_lp.zip` | 4,985,292 (equal to the size read before) | `da5e2caf8324b2ad5566c0813b76ae556c2707f13d8b6a783c511bcadd2e64e4` |
| D2 | **Downloaded** with the plain request | `zsky-military-base-pack/military_base.zip` | 5,866,438 (equal) | `d205090aa84763ea22dec5ba614171f954206e9f93b2a1780c702745a149bfa5` |
| D3 | **Downloaded by the developer** with the "Download" button of the page, after one plain request of mine at 19:21 UTC got HTTP 403 with `cf-mitigated: challenge` again (the bot check is not worked around). I copied the file from the developer's download folder. | `soldier-jtoastie/soldier.glb` | 720,836 | `68ad28b700b7b1b79688a19c03e7234e3e8a63c992749184ef743103d865fb5e` |

What the archives hold (listed before extraction; only the `OBJ/` folders and `License.txt` were extracted):

- D1: 54 entries, 28.9 MB unpacked: `BLEND/`, `FBX/`, `OBJ/` and `License.txt`. Nine OBJ files; `Aircraft.obj` is empty (83 bytes), so the helicopter exists only as FBX and BLEND.
- D2: 117 entries, 38.6 MB unpacked, same layout, 23 OBJ files.
- Both `License.txt` files say: "Low Poly Models made by @Zsky_01", "Attribution 4.0 International (CC BY 4.0)", "you can do anything but you must give me Credits", with the Patreon link `https://www.patreon.com/Zsky`.
- No archive entry is a link or leaves its folder. The OBJ files are plain text from Blender 2.90: triangles, one normal per face corner, colours in the MTL files, no texture.

Measured with a throwaway script (triangles; size in the file's own units):

| OBJ file | Triangles | Materials | Use |
|---|---|---|---|
| `Super_Tank.obj` | 2,796 | 7 | the tank (`tank-zsky`) |
| `Light_Tank.obj` | 3,088 | 5 | later |
| `Scout_Car.obj` (a pickup truck) | 1,820 | 7 | in the game since the night of 2026-12-07 (section 10.8); 4.5 times lighter than the Humvee, 5.5 times lighter than the M939 truck |
| `Jeep.obj` | 1,942 | 8 | in the game since the night of 2026-12-07 (section 10.8) |
| `AmbulanceCar.obj`, `MilitaryBoat.obj`, `Motor_Military.obj`, `Bike.obj` | 2,096 / 868 / 2,868 / 2,320 | | not planned |
| `RadioStation.obj` | 832 | 7 | headquarters (`radio-station-zsky`) |
| `Quarter.obj` | 784 | 6 | barracks (`quarter-zsky`) |
| `Storage.obj` | 1,028 | 6 | factory (`storage-zsky`) |
| `Refectory.obj`, `SniperTower.obj`, `MedicTent.obj`, `GateKeeperStation.obj`, `Bathroom.obj`, `GasTank.obj`, `HelicopterBase.obj`, `Container_01.obj`, `Container_02.obj` | 756 / 452 / 196 / 240 / 236 / 220 / 112 / 1,820 / 1,820 | | later (props, more structure types); the other 11 OBJ files of D2 were not measured |

The answer to the open point of section 10.2: the tank's turret is **not** an object of its own. The whole tank is one object, made of 42 pieces that share no vertex. A rule with two boxes picks the 14 pieces of the turret (544 triangles), so the conversion can split the turret off and it can turn. Contract: [asset-spec.md](../spike/asset-spec.md), section 11.

### 10.6 In the game (2026-12-07, evening)

| Model id | From | Draws | Triangles | GLB bytes | Army colour |
|---|---|---|---|---|---|
| `tank-zsky` | `Super_Tank.obj` (D1) | the tank; the turret turns | 2,796 | 132,868 | the material `Green_SuperTank` is painted |
| `radio-station-zsky` | `RadioStation.obj` (D2) | the headquarters | 832 | 44,304 | the body (`Green_RadioStation`) is painted |
| `quarter-zsky` | `Quarter.obj` (D2) | the barracks | 784 | 42,672 | the roof (`Orange_Quarter`) is painted |
| `storage-zsky` | `Storage.obj` (D2) | the factory | 1,028 | 37,468 | the walls (`Color_Storage.001`) are painted |

- The files are made by `node tools/convert-models.mjs` from the recipes in `assets/conversions.json`, which pin the SHA-256 of each OBJ and MTL file. The tool also writes the ledger entries (CC-BY-4.0, author "Zsky (https://www.patreon.com/Zsky)", the changes in words). Each GLB carries the credit in `asset.copyright`.
- Pictures: [the eight models on the asset sheet](evidence/asset-sheet-eight-models-2026-12-07.jpg); the same base in a match [before](../spike/evidence/play-page-blue-base-built-in-shapes-2026-12-07.jpg) and [after](../spike/evidence/play-page-blue-base-real-models-2026-12-07.jpg); [the other base under attack](../spike/evidence/play-page-red-base-real-models-2026-12-07.jpg).
- Checks and limits: [asset-spec.md](../spike/asset-spec.md), section 11.7.
- A credits screen in the game itself does not exist yet. The credit is in the ledger, in each GLB and on the asset sheet's labels; a shipped game needs it where a player can read it.

### 10.7 The soldier file (2026-12-07, late evening)

Read with the project's reader (no warning): GLB version 2 by FBX2glTF v0.9.7; 4,757 triangles and 9,488 vertices (the site says 3,346 triangles); 15 materials without textures; one skin of 40 joints with Mixamo names; rest pose a T-pose, 2.10 units tall; one animation named `mixamo.com` (6.9 s, 6,847 keys). The model carries no weapon. Picture: [rest pose from four sides](evidence/soldier-rest-pose-2026-12-07.png).

What the project does with it (contract: [asset-spec.md](../spike/asset-spec.md), section 12):

- The Mixamo clip is not shipped. The project makes its own clips (idle, walk, fire) in code, `tools/lib/soldier-rig.mjs`: a clip says where the weapon is, and a small solver puts the hands on it.
- The project adds its own weapons made of boxes: a rifle (72 triangles) for the rifle soldier and a launcher (60 triangles) for the rocket soldier. So one download gives two model files.
- I checked the poses by eye on frames that I drew from the baked clips with a small software renderer: [rifle soldier](evidence/soldier-rifle-clip-frames-2026-12-07.png), [rocket soldier](evidence/soldier-rocket-clip-frames-2026-12-07.png) (rows: idle, walk, fire; the uniform is painted blue as an army colour would be).

In the game:

| Model id | Draws | Triangles | GLB bytes | Army colour | Clips |
|---|---|---|---|---|---|
| `soldier-rifle-jtoastie` | the rifle soldier | 4,829 (body 4,757, rifle 72) | 512,852 | the materials `Jacket` and `Pants` are painted | idle, walk, fire (33, 14 and 12 frames at 30 per second) |
| `soldier-rocket-jtoastie` | the rocket soldier | 4,817 (body 4,757, launcher 60) | 502,520 | the same | the same |

- Both files are made by `node tools/convert-models.mjs` from the one download; the recipes pin its SHA-256. The ledger entries say CC-BY-3.0, author J-Toastie, and tell in words that the source's clip is removed and that the clips and the weapon are the project's own.
- A soldier is 1.3 tiles tall in a match. Its animation runs on the GPU from a texture of joint matrices, so all soldiers of one model are drawn in two draw calls in each pass.
- Pictures: [the ten models on the asset sheet](evidence/asset-sheet-ten-models-2026-12-07.jpg); [one soldier in three clips](evidence/asset-sheet-soldier-rifle-three-clips-2026-12-07.jpg); [soldiers in a match](../spike/evidence/play-page-real-soldiers-2026-12-07.jpg).
- Cost: in the benchmark scene with all 500 units drawn (200 soldiers, 150 Humvees, 150 tanks) a forced frame costs 5.27 ms with models against 2.99 ms with the shapes built in code (frames back to back, 4 runs each, development laptop, app window not in view). My reading, not measured: the GPU work is between 1.6 times (mean GPU time) and about 3 times (smallest GPU time of a run) the work of the shapes, so a weaker GPU may miss 60 frames per second with these models. The frame time on screen is not measured. Numbers and limits: [asset-spec.md](../spike/asset-spec.md), section 12.10.
- Where the triangles are in that scene: the Humvee (8,148 triangles) gives 47% of them, the two soldiers (4,829 and 4,817) give 37%, the tank (2,796) gives 16%. The jeep of the Zsky pack (1,942 triangles) in place of the Humvee removes 36% of all model triangles. Measured that night (section 10.8): the jeep saves 0.95 ms of a forced frame of 5.30 ms, 18%. A lighter soldier, or a lighter version for far views, would be the next step; no run has tested what that saves.

### 10.8 Jeep and pickup in the game (2026-12-07, night)

The developer chose to swap the Humvee and the truck for the two light vehicles of the pack D1, so that all vehicles have one look.

| Model id | From | Draws | Triangles | GLB bytes | Army colour |
|---|---|---|---|---|---|
| `jeep-zsky` | `Jeep.obj` (D1) | the scout car | 1,942 | 99,284 | the body (`DarkGreen_Jeep`, 570 triangles) is painted |
| `pickup-zsky` | `Scout_Car.obj` (D1), a pickup truck | the harvester | 1,820 | 95,040 | the body (`DarkGreen_ScoutCar`, 234 triangles) is painted |

- Made by `node tools/convert-models.mjs` from two more recipes in `assets/conversions.json`; the ledger entries say CC-BY-4.0, author "Zsky (https://www.patreon.com/Zsky)", titles "Jeep" and "Scout Car" (the author's names).
- The Humvee (B2) and the M939 truck (B3) stay in the manifest, in the ledger and on the asset sheet; no code of the match uses them. They can serve another faction.
- Pictures: [jeep](evidence/asset-sheet-jeep-zsky-2026-12-07.jpg), [pickup](evidence/asset-sheet-pickup-zsky-2026-12-07.jpg), [the twelve models on the asset sheet](evidence/asset-sheet-twelve-models-2026-12-07.jpg), [pickups in a match](../spike/evidence/play-page-pickup-harvesters-2026-12-07.jpg), [jeeps next to tanks](../spike/evidence/render-bench-jeeps-and-tanks-2026-12-07.jpg).
- Cost: in the benchmark scene with all 500 units a forced frame costs 4.35 ms with the jeep against 5.30 ms with the Humvee (frames back to back, 4 runs each, one session, development laptop, forced frames). The pickup against the truck is not measured: that scene has no harvester. Numbers and limits: [asset-spec.md](../spike/asset-spec.md), section 13.5.
- Credits that the game must show: Zsky (CC BY 4.0) and J-Toastie (CC BY 3.0) for what a match draws, and madtrollstudio (CC BY 3.0) as long as the Humvee file ships with the game. There is no credits screen yet.
