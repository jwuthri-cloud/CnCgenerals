// Tests of Rts.Game.ModelManifest (docs/unity/unity-layer.md, sections 4 and 5): the reader of the two
// model lists, on small texts, and on the two real files of Assets/Rts/Models/.
//
// The faults that the tests expect (a missing id, an unknown field, a unit that names a model that is not
// there) must make Parse throw. Any exception passes except one that shows a crash of the reader (a null
// reference, an index out of range); the message must name the unknown field or the missing model.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using NUnit.Framework;
using Rts.Game;
using Rts.Sim;

namespace Rts.Tests
{
    [TestFixture]
    public sealed class ManifestTests
    {
        // The example of docs/unity/unity-layer.md, section 4.
        private const string FULL_MODELS =
            "{\"models\": [{\"id\": \"soldier-rifle-jtoastie\", \"file\": \"soldier-rifle-jtoastie/soldier-rifle.glb\", "
            + "\"heightTiles\": 1.3, \"yawDegrees\": -90, \"turret\": \"Turret\", \"teamMaterials\": [\"Jacket\", \"Pants\"], "
            + "\"clips\": {\"idle\": \"idle\", \"walk\": \"walk\", \"fire\": \"fire\"}}, "
            + "{\"id\": \"tank-zsky\", \"file\": \"tank-zsky/tank.glb\", \"lengthTiles\": 2.3}]}";
        private const string FULL_UNITS = "{\"units\": {\"infantry_rifle\": \"soldier-rifle-jtoastie\", \"vehicle_tank\": \"tank-zsky\"}}";

        private const string MINIMAL_MODELS = "{\"models\": [{\"id\": \"box\", \"file\": \"box/box.glb\"}]}";
        private const string MINIMAL_UNITS = "{\"units\": {\"vehicle_tank\": \"box\"}}";

        private const double TOLERANCE = 1e-5;

        [Test]
        public void FullEntryKeepsEveryField()
        {
            ModelManifest manifest = ModelManifest.Parse(FULL_MODELS, FULL_UNITS);
            Check(manifest.models != null && manifest.models.Count == 2, "expected 2 models, found " + CountText(manifest.models));

            ModelEntry entry = manifest.Find("soldier-rifle-jtoastie");
            Check(entry != null, "Find(\"soldier-rifle-jtoastie\"): expected the entry, found null");
            CheckText("id", "soldier-rifle-jtoastie", entry.id);
            CheckText("file", "soldier-rifle-jtoastie/soldier-rifle.glb", entry.file);
            CheckNumber("lengthTiles", 0, entry.lengthTiles);
            CheckNumber("heightTiles", 1.3, entry.heightTiles);
            CheckNumber("yawDegrees", -90, entry.yawDegrees);
            CheckText("turret", "Turret", entry.turret);
            Check(entry.teamMaterials != null && entry.teamMaterials.Length == 2 && entry.teamMaterials[0] == "Jacket" && entry.teamMaterials[1] == "Pants",
                "teamMaterials: expected [Jacket, Pants], found " + ListText(entry.teamMaterials));
            CheckText("idleClip", "idle", entry.idleClip);
            CheckText("walkClip", "walk", entry.walkClip);
            CheckText("fireClip", "fire", entry.fireClip);

            ModelEntry tank = manifest.Find("tank-zsky");
            Check(tank != null, "Find(\"tank-zsky\"): expected the entry, found null");
            CheckNumber("lengthTiles of tank-zsky", 2.3, tank.lengthTiles);
            CheckNumber("heightTiles of tank-zsky", 0, tank.heightTiles);

            CheckText("ModelOf(\"infantry_rifle\")", "soldier-rifle-jtoastie", manifest.ModelOf("infantry_rifle"));
            CheckText("ModelOf(\"vehicle_tank\")", "tank-zsky", manifest.ModelOf("vehicle_tank"));
            CheckText("ModelOf of a type that units.json does not name", null, manifest.ModelOf("structure_headquarters"));
        }

        [Test]
        public void EntryWithOnlyIdAndFileGetsTheDefaults()
        {
            ModelManifest manifest = ModelManifest.Parse(MINIMAL_MODELS, MINIMAL_UNITS);
            Check(manifest.models != null && manifest.models.Count == 1, "expected 1 model, found " + CountText(manifest.models));
            ModelEntry entry = manifest.Find("box");
            Check(entry != null, "Find(\"box\"): expected the entry, found null");
            CheckText("id", "box", entry.id);
            CheckText("file", "box/box.glb", entry.file);
            CheckNumber("lengthTiles (absent)", 0, entry.lengthTiles);
            CheckNumber("heightTiles (absent)", 0, entry.heightTiles);
            CheckNumber("yawDegrees (absent)", 0, entry.yawDegrees);
            CheckText("turret (absent)", null, entry.turret);
            Check(entry.teamMaterials != null && entry.teamMaterials.Length == 0,
                "teamMaterials (absent): expected an empty array, found " + ListText(entry.teamMaterials));
            CheckText("idleClip (absent)", null, entry.idleClip);
            CheckText("walkClip (absent)", null, entry.walkClip);
            CheckText("fireClip (absent)", null, entry.fireClip);
            CheckText("ModelOf(\"vehicle_tank\")", "box", manifest.ModelOf("vehicle_tank"));
        }

        [Test]
        public void MissingIdThrows()
        {
            string models = "{\"models\": [{\"file\": \"box/box.glb\"}]}";
            ExpectThrow(models, "{\"units\": {}}", "an entry without id", null);
        }

        [Test]
        public void UnknownFieldThrows()
        {
            // A misspelt field must not be dropped without a word: "lenghtTiles" for "lengthTiles".
            string models = "{\"models\": [{\"id\": \"box\", \"file\": \"box/box.glb\", \"lenghtTiles\": 2}]}";
            ExpectThrow(models, MINIMAL_UNITS, "an entry with the unknown field lenghtTiles", "lenghtTiles");
        }

        [Test]
        public void UnitThatNamesAMissingModelThrows()
        {
            string units = "{\"units\": {\"vehicle_tank\": \"no-such-model\"}}";
            ExpectThrow(MINIMAL_MODELS, units, "a unit that names the model no-such-model, which models.json does not have", "no-such-model");
        }

        [Test]
        public void RealListsGiveAModelToEveryTypeOfAMatch()
        {
            ModelManifest manifest = ParseRealFiles();
            List<string> faults = new List<string>();
            foreach (UnitTypeDef type in Rts.Data.MatchDataModule.MATCH_UNIT_TYPES)
            {
                string modelId = manifest.ModelOf(type.id);
                bool placeholder = Array.IndexOf(PLACEHOLDER_TYPE_IDS, type.id) >= 0;
                if (modelId == null)
                {
                    if (!placeholder) faults.Add("type " + type.id + ": units.json names no model");
                    continue;
                }
                if (placeholder) faults.Add("type " + type.id + ": has a model now; take it off PLACEHOLDER_TYPE_IDS");
                if (manifest.Find(modelId) == null) faults.Add("type " + type.id + ": models.json has no entry " + modelId);
            }
            Check(faults.Count == 0, "expected a model for each of the " + Rts.Data.MatchDataModule.MATCH_UNIT_TYPES.Length
                + " types of the match data but the placeholders; faults:\n" + string.Join("\n", faults.ToArray()));
        }

        /// The match types that units.json leaves to a plain box (UnitVisual.placeholder) until their models come:
        /// the units of milestone-1 slice 3 and slice 4 without a model (as ModelTests.BOX_TYPE_IDS).
        private static readonly string[] PLACEHOLDER_TYPE_IDS =
        {
            // Milestone-1 slice 4: the power structures, the defences and the Generator Truck.
            "usa_fuel_cell_array", "usa_missile_battery", "china_grid_station", "china_cannon_tower",
            "soviet_gun_emplacement", "iraq_gun_post", "iraq_generator_truck",
        };

        [Test]
        public void RealListsNameFilesThatExist()
        {
            ModelManifest manifest = ParseRealFiles();
            Check(manifest.models != null && manifest.models.Count > 0, "expected at least one model in models.json, found " + CountText(manifest.models));
            List<string> faults = new List<string>();
            foreach (ModelEntry entry in manifest.models)
            {
                if (string.IsNullOrEmpty(entry.file))
                {
                    faults.Add("model " + entry.id + ": no file");
                    continue;
                }
                string path = Path.Combine(ModelsFolder(), entry.file);
                if (!File.Exists(path)) faults.Add("model " + entry.id + ": the file Assets/Rts/Models/" + entry.file + " does not exist");
            }
            Check(faults.Count == 0, "expected every model file to exist; faults:\n" + string.Join("\n", faults.ToArray()));
        }

        private static string ModelsFolder()
        {
            // Application.dataPath is the Assets folder of the project in the editor.
            return Path.Combine(UnityEngine.Application.dataPath, "Rts", "Models");
        }

        private static ModelManifest ParseRealFiles()
        {
            string modelsPath = Path.Combine(ModelsFolder(), "models.json");
            string unitsPath = Path.Combine(ModelsFolder(), "units.json");
            Check(File.Exists(modelsPath), "expected the file Assets/Rts/Models/models.json, found none");
            Check(File.Exists(unitsPath), "expected the file Assets/Rts/Models/units.json, found none");
            try
            {
                return ModelManifest.Parse(File.ReadAllText(modelsPath), File.ReadAllText(unitsPath));
            }
            catch (Exception error)
            {
                Assert.Fail("expected the real lists to parse; Parse threw " + error.GetType().FullName + ": " + error.Message);
                return null;
            }
        }

        /// Parse must throw. When `mustName` is not null, the message must contain it.
        private static void ExpectThrow(string modelsJson, string unitsJson, string what, string mustName)
        {
            Exception caught = null;
            try
            {
                ModelManifest.Parse(modelsJson, unitsJson);
            }
            catch (Exception error)
            {
                caught = error;
            }
            Check(caught != null, "expected Parse to throw on " + what + "; it returned a manifest");
            // These exceptions are faults of the reader, not a refusal of the text.
            bool crash = caught is NullReferenceException || caught is IndexOutOfRangeException || caught is InvalidCastException
                || caught is KeyNotFoundException || caught is ArgumentOutOfRangeException;
            Check(!crash, "expected Parse to refuse " + what + " with a clear error; it crashed with " + caught.GetType().FullName + ": " + caught.Message);
            if (mustName != null)
            {
                string message = caught.Message ?? "";
                Check(message.Contains(mustName), "expected the error on " + what + " to name " + mustName + "; the message was: " + message);
            }
        }

        private static void Check(bool condition, string message)
        {
            if (!condition) Assert.Fail(message);
        }

        private static void CheckText(string field, string expected, string found)
        {
            if (expected != found) Assert.Fail(field + ": expected " + TextOrNull(expected) + ", found " + TextOrNull(found));
        }

        private static void CheckNumber(string field, double expected, double found)
        {
            if (Math.Abs(expected - found) > TOLERANCE) Assert.Fail(field + ": expected " + N(expected) + ", found " + N(found));
        }

        private static string TextOrNull(string text)
        {
            return text == null ? "null" : "\"" + text + "\"";
        }

        private static string ListText(string[] items)
        {
            return items == null ? "null" : "[" + string.Join(", ", items) + "]";
        }

        private static string CountText(List<ModelEntry> models)
        {
            return models == null ? "null" : models.Count.ToString(CultureInfo.InvariantCulture);
        }

        private static string N(double value)
        {
            return value.ToString("R", CultureInfo.InvariantCulture);
        }
    }
}
