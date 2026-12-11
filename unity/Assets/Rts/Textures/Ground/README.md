# Ground textures

CC0 1.0 texture sets from ambientCG (https://ambientcg.com, licence: https://docs.ambientcg.com/license/, "All ambientCG assets are provided under the Creative Commons CC0 1.0 Universal License"). Downloaded on 2026-12-10 with the developer's yes. From each 1K-JPG archive only the colour map and the OpenGL normal map are kept (Ground054: the colour map only), renamed `<set>_Color.jpg` and `<set>_NormalGL.jpg`. The editor script `Assets/Rts/Editor/LookAssets.cs` sets their import (normal maps as normal maps) and builds the ground material of the shader `Rts/GroundSplat`.

| Set | Used as | Archive | Source | Archive size (bytes) |
|---|---|---|---|---|
| Grass001 | grass | Grass001_1K-JPG.zip | https://ambientcg.com/get?file=Grass001_1K-JPG.zip | 10710313 |
| Ground081 | gravel, dirt break-up | Ground081_1K-JPG.zip | https://ambientcg.com/get?file=Ground081_1K-JPG.zip | 5739942 |
| Rock063 | rock and slopes | Rock063_1K-JPG.zip | https://ambientcg.com/get?file=Rock063_1K-JPG.zip | 4979523 |
| Rock051 | cliff rock on steep faces | Rock051_1K-JPG.zip | https://ambientcg.com/get?file=Rock051_1K-JPG.zip | 8993166 |
| ScatteredLeaves008 | forest floor (leaf litter) | ScatteredLeaves008_1K-JPG.zip | https://ambientcg.com/get?file=ScatteredLeaves008_1K-JPG.zip | 9697948 |
| Ground054 | shore sand | Ground054_1K-JPG.zip | https://ambientcg.com/get?file=Ground054_1K-JPG.zip | 8674949 |

## Realistic look pass (2026-12-10)

Downloaded on 2026-12-10 with the developer's yes (CC0 from Poly Haven and ambientCG, up to 200 MB, 1K or 2K). Ground078 (an orange dirt) was removed: GravellySand replaces it. On 2026-12-11 the developer's art direction (a dry, khaki, sunlit battlefield) added GravellySand, DryGround01 and WitheredGrass, and ForestGround04 (downloaded the day before, 1113899 + 1326812 bytes) was dropped again.

Poly Haven (https://polyhaven.com, licence CC0 1.0: https://polyhaven.com/license). The 1K JPG colour map (`_diff_1k.jpg`) and OpenGL normal map (`_nor_gl_1k.jpg`) of each set, renamed `<Set>_Color.jpg` and `<Set>_NormalGL.jpg`. Sources: `https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/<id>/<id>_<map>_1k.jpg`.

| Set | Poly Haven id | Used as | Colour (bytes) | Normal (bytes) |
|---|---|---|---|---|
| SparseGrass | sparse_grass | most of the open grass | 955945 | 1440314 |
| GravellySand | gravelly_sand | dirt: sandy khaki earth (bases, tracks); the dirt apron decal | 1062525 | 1387739 |
| DryGround01 | dry_ground_01 | patches of cracked dry earth in the dirt | 604799 | 243523 |
| WitheredGrass | withered_grass | dry grass mixed into the open grass | 1138384 | 1472149 |
| BurnedGround01 | burned_ground_01 | old craters; the scorch decal | 1033112 | 366727 |
| AerialRocks02 | aerial_rocks_02 | rocks and wrecks (Rts/Triplanar) | 785923 | 1177932 |
| ConcreteFloor02 | concrete_floor_02 | structure pads and ruined walls (Rts/Triplanar) | 776097 | 192757 |

ambientCG (licence as above; ScatteredLeaves008, Rock051 and Ground054 came with the map pass, above), 1K-JPG archives from `https://ambientcg.com/get?file=<set>_1K-JPG.zip`:

| Set | Used as | Archive size (bytes) | Kept |
|---|---|---|---|
| LeafSet024 | the tree crowns (`../Foliage/LeafCanopy.png`) | 4744373 | made into LeafCanopy.png |
| Foliage001 | the grass tufts (`../Foliage/GrassTuft.png`) | 3899839 | made into GrassTuft.png |
| TireTracks001 | the tyre tracks decal (`../Decals/TyreTracks.png`) | 2752576 | made into TyreTracks.png |

Derived files (made by `tools/unity/derive-look-textures.py` from the maps above, still CC0): `Foliage/LeafCanopy.png` (the nine LeafSet024 leaves scattered in three shaded layers, tiling), `Foliage/GrassTuft.png` (Foliage001 blades fanned into a tuft), `Decals/DirtApron.png` (GravellySand, darkened, in a square ring), `Decals/ContactBlob.png` (a soft dark disc, no source), `Decals/Scorch.png` (BurnedGround01 in a ragged disc), `Decals/TyreTracks.png` (the TireTracks001 height map as a dark mark).
