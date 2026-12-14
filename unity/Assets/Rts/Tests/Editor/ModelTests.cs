// Tests of the model pipeline (docs/unity/unity-layer.md, section 4) against the facts of the browser build
// (docs/spike/engine-trial-spec.md, appendix A.2 and A.6).
//
// Rts.Editor.ModelPipeline.BuildAll() runs once for the fixture. For each of the 8 models of a match:
// the build is ok, the triangle count equals the table, and the fitted size is within 1% (rigid models)
// or 5% (soldiers). Then two checks of appendix A.6 on the generated prefabs: the pivot of the tank's
// turret (the front of the model is +x), and the side of each hand of the rocket soldier (no mirror).
//
// A model is found by its file, through models.json, so that the tests do not depend on the ids.
//
// Two tests of the prefabs of the match (docs/unity/unity-layer.md, sections 4 and 7.5): the order of
// ModelPipeline.TypesToBuild, and a prefab under Resources for every unit type of the match data.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

namespace Rts.Tests
{
    [TestFixture]
    public sealed class ModelTests
    {
        // The models of a match since the Look A swap (docs/spike/asset-spec.md, section 15).
        private const string TANK_FILE = "tank-codex/tank.glb";
        private const string ROCKET_SOLDIER_FILE = "usa-missile-team-codex/soldier.glb";

        // Appendix A.6: the pivot of the turret node (Turret) in the fitted tank, in tiles, from the middle
        // of the tank on the ground, with the front along +x. Measured in the Unity build (yaw 0); the pivot
        // is behind the middle (x < 0) and the gun points along +x in the model row picture.
        private static readonly Vector3 TURRET_PIVOT = new Vector3(-0.348f, 0.336f, 0.000f);
        private const float TURRET_TOLERANCE = 0.02f;

        private const string RIGHT_HAND = "hand.R";
        private const string LEFT_HAND = "hand.L";

        // The match types that the real units.json leaves to a plain box (UnitVisual.placeholder): the units of
        // milestone-1 slice 3 and 4 that have no model yet.
        private static readonly string[] BOX_TYPE_IDS =
        {
            // None left: slice 4's structures and the Generator Truck have their Codex models.
        };

        // The unit types of the match data, in the order of src/data/match-data.ts. The tests compare the order
        // read at run time with this list, so that a change of the data order shows.
        private static readonly string[] MATCH_TYPE_IDS =
        {
            "usa_headquarters", "usa_training_ground", "usa_vehicle_plant", "usa_fuel_cell_array",
            "usa_missile_battery", "usa_research_lab", "usa_oil_well", "usa_cargo_hauler",
            "usa_rifleman", "usa_missile_team", "usa_recon_car", "usa_strike_tank",
            "usa_repair_truck", "usa_long_rifle", "usa_missile_car", "usa_guided_howitzer",
            "usa_flight_line", "usa_attack_helicopter", "usa_strike_jet", "usa_glide_strike_silo", "usa_kite",
            "china_headquarters", "china_infantry_hall", "china_vehicle_works", "china_grid_station",
            "china_cannon_tower", "china_planning_bureau", "china_coal_mine", "china_ore_loader",
            "china_rifle_trooper", "china_rocket_trooper", "china_drone_launcher", "china_line_tank",
            "china_aa_missile_carrier", "china_mortar_crew", "china_drone_hangar", "china_strike_drone",
            "china_escort_drone", "china_spotter_drone", "china_drone_bomber", "china_swarm_launcher", "china_cover_drone",
            "soviet_headquarters", "soviet_muster_hall", "soviet_tank_works", "soviet_gun_emplacement",
            "soviet_engineering_bureau", "soviet_crypto_farm", "soviet_ore_carrier", "soviet_motor_rifleman",
            "soviet_rocket_gunner", "soviet_breakthrough_tank", "soviet_salvo_track", "soviet_aa_gun_track",
            "soviet_assault_gunner", "soviet_fighting_track", "soviet_rotor_pad", "soviet_assault_helicopter",
            "soviet_heavy_gunship", "soviet_siege_cannon", "iraq_headquarters", "iraq_infantry_camp",
            "iraq_motor_pool", "iraq_gun_post", "iraq_staff_college", "iraq_trade_bazaar",
            "iraq_generator_truck", "iraq_ore_runner", "iraq_patrol_soldier", "iraq_launcher_crew",
            "iraq_fast_attack_car", "iraq_cavalry_tank", "iraq_air_defence_truck", "iraq_recovery_crew",
            "iraq_wheel_gun", "iraq_jet_apron", "iraq_ground_attack_jet", "iraq_pursuit_jet",
            "iraq_scout_helicopter", "iraq_forward_post", "iraq_reserve_depot",
        };

        // Where the prefabs live (contract, section 5): the asset folder and the Resources path of the game.
        private const string PREFAB_FOLDER = "Assets/Rts/Generated/Resources/Rts/Prefabs/";
        private const string PREFAB_RESOURCES = "Rts/Prefabs/";

        /// The fields of one ModelBuildResult, copied so that the tests do not name its type.
        private sealed class BuiltModel
        {
            public string typeId;
            public string modelId;
            public string prefabPath;
            public bool ok;
            public bool placeholder;
            public string error;
            public long triangles;
            public double sizeX;
            public double sizeY;
            public double sizeZ;
        }

        private readonly List<BuiltModel> built = new List<BuiltModel>();
        private string buildFault;
        private Rts.Game.ModelManifest manifest;

        [OneTimeSetUp]
        public void BuildAllModels()
        {
            // A fault here is kept and reported by each test, so that every test still says what it expected.
            try
            {
                string models = File.ReadAllText(Path.Combine(Application.dataPath, "Rts", "Models", "models.json"));
                string units = File.ReadAllText(Path.Combine(Application.dataPath, "Rts", "Models", "units.json"));
                manifest = Rts.Game.ModelManifest.Parse(models, units);
                var results = Rts.Editor.ModelPipeline.BuildAll();
                foreach (var result in results)
                {
                    built.Add(new BuiltModel
                    {
                        typeId = result.typeId,
                        modelId = result.modelId,
                        prefabPath = result.prefabPath,
                        ok = result.ok,
                        placeholder = result.placeholder,
                        error = result.error,
                        triangles = result.triangles,
                        sizeX = result.sizeX,
                        sizeY = result.sizeY,
                        sizeZ = result.sizeZ,
                    });
                }
            }
            catch (Exception error)
            {
                buildFault = error.GetType().FullName + ": " + error.Message;
            }
        }

        // Appendix A.2: file, triangles (without the hidden Scaffold and Rubble), fitted length x height x width in tiles, and the tolerance of the size.
        [TestCase(TANK_FILE, 19804, 2.300, 0.809, 0.893, 0.01)]
        [TestCase("humvee-madtrollstudio/humvee.glb", 8148, 1.500, 0.640, 0.865, 0.01)]
        [TestCase("hauler-codex/hauler.glb", 15805, 2.200, 0.899, 0.955, 0.01)]
        [TestCase("hq-codex/hq.glb", 15338, 4.000, 2.922, 4.000, 0.01)]
        [TestCase("usa-infantry-codex/soldier.glb", 5904, 0.334, 0.700, 0.244, 0.05)]
        [TestCase(ROCKET_SOLDIER_FILE, 5978, 0.551, 0.700, 0.244, 0.05)]
        public void ModelBuildsWithTheTableValues(string file, int triangles, double length, double height, double width, double tolerance)
        {
            List<BuiltModel> results = ResultsOf(file);
            List<string> faults = new List<string>();
            foreach (BuiltModel result in results)
            {
                string name = "type " + result.typeId + " (model " + result.modelId + ", " + file + ")";
                if (!result.ok)
                {
                    faults.Add(name + ": expected ok, found the error: " + result.error);
                    continue;
                }
                if (result.triangles != triangles) faults.Add(name + ": expected " + triangles + " triangles, found " + result.triangles);
                CheckSize(faults, name, "length (x)", length, result.sizeX, tolerance);
                CheckSize(faults, name, "height (y)", height, result.sizeY, tolerance);
                CheckSize(faults, name, "width (z)", width, result.sizeZ, tolerance);
            }
            if (faults.Count > 0) Assert.Fail(string.Join("\n", faults.ToArray()));
        }

        [Test]
        public void TankTurretPivotShowsTheFrontAlongPlusX()
        {
            BuiltModel tank = FirstOkResult(TANK_FILE);
            GameObject root = PrefabUtility.LoadPrefabContents(tank.prefabPath);
            try
            {
                PlaceAtFacingZero(root);
                Rts.Game.UnitVisual visual = root.GetComponent<Rts.Game.UnitVisual>();
                if (visual == null) Assert.Fail(tank.prefabPath + ": expected a UnitVisual on the root, found none");
                if (visual.turret == null) Assert.Fail(tank.prefabPath + ": expected UnitVisual.turret to be the node Turret, found null");
                Vector3 pivot = visual.turret.position;
                bool near = Math.Abs(pivot.x - TURRET_PIVOT.x) <= TURRET_TOLERANCE
                    && Math.Abs(pivot.y - TURRET_PIVOT.y) <= TURRET_TOLERANCE
                    && Math.Abs(pivot.z - TURRET_PIVOT.z) <= TURRET_TOLERANCE;
                if (!near)
                {
                    string hint = Math.Abs(pivot.x + TURRET_PIVOT.x) <= TURRET_TOLERANCE ? " (x has the wrong sign: the front of the tank points along -x)" : "";
                    Assert.Fail("turret pivot of the tank: expected " + V(TURRET_PIVOT) + " tiles within " + N(TURRET_TOLERANCE) + ", found " + V(pivot) + hint);
                }
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }
        }

        [Test]
        public void RocketSoldierHandsAreNotMirrored()
        {
            BuiltModel soldier = FirstOkResult(ROCKET_SOLDIER_FILE);
            GameObject root = PrefabUtility.LoadPrefabContents(soldier.prefabPath);
            try
            {
                PlaceAtFacingZero(root);
                Rts.Game.UnitVisual visual = root.GetComponent<Rts.Game.UnitVisual>();
                if (visual == null) Assert.Fail(soldier.prefabPath + ": expected a UnitVisual on the root, found none");
                if (visual.idle == null) Assert.Fail(soldier.prefabPath + ": expected the clip idle on UnitVisual.idle, found null");

                // Frame 0 of idle. The paths of the clip are relative to the object that plays it. A clip
                // sampled on the wrong object changes nothing and gives no error, so the object is
                // found by the paths of the clip's curves.
                GameObject animated = FindAnimatedObject(root, visual.idle);
                if (animated == null)
                {
                    Assert.Fail(soldier.prefabPath + ": expected an object in the prefab under which the curve paths of the clip idle resolve, found none (first path: "
                        + FirstCurvePath(visual.idle) + ")");
                }
                visual.idle.SampleAnimation(animated, 0f);

                HandMeans hands = MeasureHands(root);
                if (hands.rightCount == 0 || hands.leftCount == 0)
                {
                    Assert.Fail("rocket soldier: expected vertices skinned mostly to " + RIGHT_HAND + " and " + LEFT_HAND + ", found "
                        + hands.rightCount + " and " + hands.leftCount + "; hand bones of the skin: " + hands.handBones);
                }
                double rightZ = hands.rightSum / hands.rightCount;
                double leftZ = hands.leftSum / hands.leftCount;
                // The launcher rests on the right shoulder, so the left hand on its front grip may also be right of
                // the middle; mirrored hands would put the right hand left of the left one.
                if (!(rightZ < 0 && rightZ < leftZ))
                {
                    Assert.Fail("rocket soldier, front along +x: expected the right hand at z < 0 and right of the left hand (smaller z); found right "
                        + N(rightZ) + " (" + hands.rightCount + " vertices), left " + N(leftZ) + " (" + hands.leftCount + " vertices)");
                }
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }
        }

        [Test]
        public void TypesToBuildListsMatchTypesThenOthers()
        {
            Rts.Game.ModelManifest lists = Rts.Game.ModelManifest.Parse(
                "{\"models\": [{\"id\": \"m\", \"file\": \"m/m.glb\"}]}",
                "{\"units\": {\"zz_extra\": \"m\", \"usa_strike_tank\": \"m\"}}");
            List<string> matchIds = new List<string>();
            foreach (Rts.Sim.UnitTypeDef type in Rts.Data.MatchDataModule.MATCH_UNIT_TYPES) matchIds.Add(type.id);
            List<string> expected = new List<string>(matchIds);
            expected.Add("zz_extra");

            List<string> faults = new List<string>();
            CompareLists(faults, "MatchDataModule.MATCH_UNIT_TYPES", new List<string>(MATCH_TYPE_IDS), matchIds);
            CompareLists(faults, "TypesToBuild(lists with zz_extra and usa_strike_tank)", expected, Rts.Editor.ModelPipeline.TypesToBuild(lists));
            CompareLists(faults, "TypesToBuild(null)", matchIds, Rts.Editor.ModelPipeline.TypesToBuild(null));
            if (faults.Count > 0) Assert.Fail(string.Join("\n", faults.ToArray()));
        }

        [Test]
        public void EveryMatchTypeHasAPrefabUnderResources()
        {
            if (buildFault != null) Assert.Fail("expected ModelPipeline.BuildAll() and the model lists to work; found " + buildFault);
            List<string> faults = new List<string>();
            foreach (Rts.Sim.UnitTypeDef type in Rts.Data.MatchDataModule.MATCH_UNIT_TYPES)
            {
                string typeId = type.id;
                BuiltModel result = null;
                foreach (BuiltModel candidate in built)
                {
                    if (candidate.typeId == typeId) result = candidate;
                }
                if (result == null)
                {
                    faults.Add(typeId + ": expected a build result, found none among " + built.Count + " results");
                    continue;
                }
                string expectedPath = PREFAB_FOLDER + typeId + ".prefab";
                if (result.prefabPath != expectedPath) faults.Add(typeId + ": expected the prefab path " + expectedPath + ", found " + result.prefabPath);
                // Every match type but BOX_TYPE_IDS is named in the real units.json, so only those may be a box.
                bool boxType = Array.IndexOf(BOX_TYPE_IDS, typeId) >= 0;
                if (boxType && (!result.placeholder || !result.ok)) faults.Add(typeId + ": expected the plain box (ok, placeholder), found ok " + result.ok + ", placeholder " + result.placeholder + ", error: " + result.error);
                if (!boxType && result.placeholder) faults.Add(typeId + ": expected a prefab of its model, found a placeholder box (ok " + result.ok + ", error: " + result.error + ")");

                GameObject prefab = Resources.Load<GameObject>(PREFAB_RESOURCES + typeId);
                if (prefab == null)
                {
                    faults.Add(typeId + ": expected Resources.Load<GameObject>(\"" + PREFAB_RESOURCES + typeId + "\") to find the prefab, found null");
                    continue;
                }
                Rts.Game.UnitVisual visual = prefab.GetComponent<Rts.Game.UnitVisual>();
                if (visual == null) faults.Add(typeId + ": expected a UnitVisual on the root of the prefab, found none");
                else if (visual.typeId != typeId) faults.Add(typeId + ": expected UnitVisual.typeId " + typeId + ", found " + visual.typeId);
            }
            if (faults.Count > 0) Assert.Fail(string.Join("\n", faults.ToArray()));
        }

        private static void CompareLists(List<string> faults, string name, List<string> expected, List<string> found)
        {
            bool same = expected.Count == found.Count;
            for (int i = 0; same && i < expected.Count; i++) same = expected[i] == found[i];
            if (!same) faults.Add(name + ": expected [" + string.Join(", ", expected.ToArray()) + "], found [" + string.Join(", ", found.ToArray()) + "]");
        }

        /// The first non-empty transform path among the float curves of the clip, or null.
        private static string FirstCurvePath(AnimationClip clip)
        {
            foreach (EditorCurveBinding binding in AnimationUtility.GetCurveBindings(clip))
            {
                if (!string.IsNullOrEmpty(binding.path)) return binding.path;
            }
            return null;
        }

        /// The object on which the clip must be sampled: the object with the Animation component when the
        /// clip's first curve path resolves under it, else the first object (root first, depth first) under
        /// which that path resolves. When the clip has only curves on the object itself, the Animation
        /// object or the root. Null when no object fits.
        private static GameObject FindAnimatedObject(GameObject root, AnimationClip clip)
        {
            Animation player = root.GetComponentInChildren<Animation>(true);
            string path = FirstCurvePath(clip);
            if (path == null) return player != null ? player.gameObject : root;
            if (player != null && player.transform.Find(path) != null) return player.gameObject;
            foreach (Transform candidate in root.GetComponentsInChildren<Transform>(true))
            {
                if (candidate.Find(path) != null) return candidate.gameObject;
            }
            return null;
        }

        private sealed class HandMeans
        {
            public double rightSum;
            public int rightCount;
            public double leftSum;
            public int leftCount;
            public string handBones = "";
        }

        /// The world z of every vertex whose largest skin weight is on a hand joint, summed per hand.
        private static HandMeans MeasureHands(GameObject root)
        {
            HandMeans hands = new HandMeans();
            List<string> handBones = new List<string>();
            SkinnedMeshRenderer[] renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            if (renderers.Length == 0) Assert.Fail("rocket soldier: expected a SkinnedMeshRenderer in the prefab, found none");
            foreach (SkinnedMeshRenderer renderer in renderers)
            {
                Mesh shared = renderer.sharedMesh;
                if (shared == null) continue;
                Transform[] bones = renderer.bones;
                foreach (Transform bone in bones)
                {
                    if (bone != null && bone.name.Contains("Hand") && !handBones.Contains(bone.name)) handBones.Add(bone.name);
                }
                BoneWeight[] weights = shared.boneWeights;
                if (weights.Length == 0) continue;

                // The baked points are relative to the renderer's transform, without its scale (useScale true):
                // TransformPoint then applies its position, rotation and scale.
                Mesh baked = new Mesh();
                try
                {
                    renderer.BakeMesh(baked, true);
                    Vector3[] points = baked.vertices;
                    int count = Math.Min(points.Length, weights.Length);
                    for (int i = 0; i < count; i++)
                    {
                        int boneIndex = LargestBone(weights[i]);
                        if (boneIndex < 0 || boneIndex >= bones.Length || bones[boneIndex] == null) continue;
                        string boneName = bones[boneIndex].name;
                        bool right = IsJoint(boneName, RIGHT_HAND);
                        if (!right && !IsJoint(boneName, LEFT_HAND)) continue;
                        double z = renderer.transform.TransformPoint(points[i]).z;
                        if (right)
                        {
                            hands.rightSum += z;
                            hands.rightCount += 1;
                        }
                        else
                        {
                            hands.leftSum += z;
                            hands.leftCount += 1;
                        }
                    }
                }
                finally
                {
                    UnityEngine.Object.DestroyImmediate(baked, false);
                }
            }
            hands.handBones = handBones.Count == 0 ? "(none)" : string.Join(", ", handBones.ToArray());
            return hands;
        }

        /// True for the joint of the file ("mixamorig:RightHand"), and for the same joint when an importer
        /// changed the prefix: the name ends with the part after the colon ("RightHand"). Finger joints
        /// ("mixamorig:RightHandIndex1") do not match.
        private static bool IsJoint(string boneName, string joint)
        {
            if (boneName == joint) return true;
            int colon = joint.IndexOf(':');
            string bare = colon < 0 ? joint : joint.Substring(colon + 1);
            return boneName.EndsWith(bare, StringComparison.Ordinal);
        }

        /// The bone index with the largest of the four weights; the first one on a tie.
        private static int LargestBone(BoneWeight weight)
        {
            int index = weight.boneIndex0;
            float best = weight.weight0;
            if (weight.weight1 > best) { index = weight.boneIndex1; best = weight.weight1; }
            if (weight.weight2 > best) { index = weight.boneIndex2; best = weight.weight2; }
            if (weight.weight3 > best) { index = weight.boneIndex3; best = weight.weight3; }
            return best > 0f ? index : -1;
        }

        /// The game places a unit of facing 0 with the identity rotation: its front then points along +x.
        private static void PlaceAtFacingZero(GameObject root)
        {
            root.transform.position = Vector3.zero;
            root.transform.rotation = Quaternion.identity;
        }

        /// Every build result of the model whose file is `file`; fails when there is none.
        private List<BuiltModel> ResultsOf(string file)
        {
            if (buildFault != null) Assert.Fail("expected ModelPipeline.BuildAll() and the model lists to work; found " + buildFault);
            string modelId = null;
            foreach (Rts.Game.ModelEntry entry in manifest.models)
            {
                if (entry.file != null && entry.file.Replace('\\', '/') == file) modelId = entry.id;
            }
            if (modelId == null) Assert.Fail("expected an entry for the file " + file + " in models.json, found none");
            List<BuiltModel> results = new List<BuiltModel>();
            foreach (BuiltModel result in built)
            {
                if (result.modelId == modelId) results.Add(result);
            }
            if (results.Count == 0) Assert.Fail("expected a type of units.json that uses the model " + modelId + " (" + file + "), found none among " + built.Count + " build results");
            return results;
        }

        private BuiltModel FirstOkResult(string file)
        {
            foreach (BuiltModel result in ResultsOf(file))
            {
                if (result.ok && !string.IsNullOrEmpty(result.prefabPath)) return result;
            }
            Assert.Fail("expected an ok build with a prefab for " + file + ", found none");
            return null;
        }

        private static void CheckSize(List<string> faults, string name, string axis, double expected, double found, double tolerance)
        {
            if (Math.Abs(found - expected) > tolerance * expected)
            {
                faults.Add(name + ": expected " + axis + " " + N(expected) + " tiles within " + N(tolerance * 100) + "%, found " + N(found));
            }
        }

        private static string N(double value)
        {
            return value.ToString("0.####", CultureInfo.InvariantCulture);
        }

        private static string V(Vector3 value)
        {
            return "(" + N(value.x) + ", " + N(value.y) + ", " + N(value.z) + ")";
        }
    }
}
