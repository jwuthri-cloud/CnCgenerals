// The two model lists of unity/Assets/Rts/Models/ (docs/unity/unity-layer.md, sections 4 and 5):
// models.json (one entry per model file) and units.json (which model draws which unit type).
// Parse refuses a field name that it does not know, so that a typing mistake shows. Every error names
// the file, the entry and the field.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using Rts.Sim;

namespace Rts.Game
{
    /// One model file and how it is fitted to the game. Sizes are in tiles; 0 means "not given".
    public sealed class ModelEntry
    {
        public string id;
        public string file; // relative to Assets/Rts/Models/, plain names joined by "/"
        public float lengthTiles; // the longer horizontal side of the fitted model; 0 when absent
        public float heightTiles; // the height of the fitted model; 0 when absent
        public float yawDegrees; // the turn about the up axis that makes the front point along +x of the game
        public string turret; // the node that turns with the aim; null when absent
        public string[] teamMaterials = new string[0]; // materials that take the army colour; empty when absent
        public string idleClip; // null when absent
        public string walkClip;
        public string fireClip;
    }

    /// A fault in models.json or units.json.
    public sealed class ManifestException : Exception
    {
        public ManifestException(string message) : base(message)
        {
        }
    }

    public sealed class ModelManifest
    {
        public const string MODELS_FILE = "models.json";
        public const string UNITS_FILE = "units.json";
        /// A model longer or taller than this is a mistake in the list, not a unit (as in the browser build).
        public const float MAX_SIZE_TILES = 64f;
        public const int MAX_ID_LENGTH = 64;

        private static readonly string[] MODELS_ROOT_KEYS = { "models" };
        private static readonly string[] UNITS_ROOT_KEYS = { "units" };
        private static readonly string[] ENTRY_KEYS = { "id", "file", "lengthTiles", "heightTiles", "yawDegrees", "turret", "teamMaterials", "clips" };
        private static readonly string[] CLIP_KEYS = { "idle", "walk", "fire" };
        private static readonly string[] MODEL_EXTENSIONS = { ".glb", ".gltf", ".fbx" };

        public List<ModelEntry> models = new List<ModelEntry>();
        /// The unit types of units.json, in the order of the text.
        public List<string> typeIds = new List<string>();
        private readonly Dictionary<string, string> modelOfType = new Dictionary<string, string>();

        /// Reads both lists. Throws a ManifestException that names the file, the entry and the field.
        public static ModelManifest Parse(string modelsJson, string unitsJson)
        {
            ModelManifest manifest = new ModelManifest();
            JsonValue modelsRoot = ParseText(modelsJson, MODELS_FILE);
            RequireObject(modelsRoot, MODELS_FILE, "the file");
            RefuseUnknownKeys(modelsRoot, MODELS_ROOT_KEYS, MODELS_FILE, "the file");
            JsonValue list = modelsRoot.Get("models");
            if (list == null || list.kind != JsonKind.Array) throw Fault(MODELS_FILE, "the file", "\"models\" must be an array");
            for (int i = 0; i < list.items.Count; i++)
            {
                ModelEntry entry = ReadEntry(list.items[i], "models[" + i.ToString(CultureInfo.InvariantCulture) + "]");
                if (manifest.Find(entry.id) != null) throw Fault(MODELS_FILE, "models[" + i.ToString(CultureInfo.InvariantCulture) + "]", "the id \"" + entry.id + "\" is used twice");
                manifest.models.Add(entry);
            }

            JsonValue unitsRoot = ParseText(unitsJson, UNITS_FILE);
            RequireObject(unitsRoot, UNITS_FILE, "the file");
            RefuseUnknownKeys(unitsRoot, UNITS_ROOT_KEYS, UNITS_FILE, "the file");
            JsonValue units = unitsRoot.Get("units");
            if (units == null || units.kind != JsonKind.Object) throw Fault(UNITS_FILE, "the file", "\"units\" must be an object");
            foreach (string typeId in units.keys)
            {
                string where = "units." + typeId;
                if (!IsValidTypeId(typeId)) throw Fault(UNITS_FILE, where, "a type name is made of a-z, 0-9 and \"_\"");
                JsonValue value = units.Get(typeId);
                if (value.kind != JsonKind.String) throw Fault(UNITS_FILE, where, "must be the id of a model of " + MODELS_FILE);
                if (manifest.Find(value.stringValue) == null)
                {
                    throw Fault(UNITS_FILE, where, "names the model \"" + value.stringValue + "\", which is not in " + MODELS_FILE);
                }
                manifest.typeIds.Add(typeId);
                manifest.modelOfType[typeId] = value.stringValue;
            }
            return manifest;
        }

        /// The entry with this id, or null.
        public ModelEntry Find(string id)
        {
            for (int i = 0; i < models.Count; i++)
            {
                if (models[i].id == id) return models[i];
            }
            return null;
        }

        /// The model id of a unit type, or null when units.json gives the type no model.
        public string ModelOf(string typeId)
        {
            string modelId;
            return typeId != null && modelOfType.TryGetValue(typeId, out modelId) ? modelId : null;
        }

        /// Points a unit type to a model of the list; a new type goes to the end of units.json.
        public void SetModel(string typeId, string modelId)
        {
            if (!IsValidTypeId(typeId)) throw new ManifestException(UNITS_FILE + ": \"" + typeId + "\" is not a valid type name");
            if (Find(modelId) == null) throw new ManifestException(UNITS_FILE + ", units." + typeId + ": the model \"" + modelId + "\" is not in " + MODELS_FILE);
            if (!modelOfType.ContainsKey(typeId)) typeIds.Add(typeId);
            modelOfType[typeId] = modelId;
        }

        /// Adds an entry after checking it as Parse would.
        public void AddModel(ModelEntry entry)
        {
            string where = "models[" + models.Count.ToString(CultureInfo.InvariantCulture) + "]";
            if (entry == null || !IsValidId(entry.id)) throw Fault(MODELS_FILE, where, "the id must be lowercase words joined by \"-\"");
            if (!IsValidFile(entry.file)) throw Fault(MODELS_FILE, where, "the file must be plain names joined by \"/\" and end in .glb, .gltf or .fbx");
            if (Find(entry.id) != null) throw Fault(MODELS_FILE, where, "the id \"" + entry.id + "\" is used twice");
            models.Add(entry);
        }

        /// models.json as text, in the layout of the file in the repository.
        public string ModelsJson()
        {
            StringBuilder text = new StringBuilder();
            text.Append("{\n  \"models\": [");
            for (int i = 0; i < models.Count; i++)
            {
                ModelEntry entry = models[i];
                text.Append(i == 0 ? "\n" : ",\n");
                text.Append("    {\n");
                List<string> lines = new List<string>();
                lines.Add("\"id\": " + Quote(entry.id));
                lines.Add("\"file\": " + Quote(entry.file));
                if (entry.lengthTiles > 0f) lines.Add("\"lengthTiles\": " + Number(entry.lengthTiles));
                if (entry.heightTiles > 0f) lines.Add("\"heightTiles\": " + Number(entry.heightTiles));
                lines.Add("\"yawDegrees\": " + Number(entry.yawDegrees));
                if (entry.turret != null) lines.Add("\"turret\": " + Quote(entry.turret));
                if (entry.teamMaterials.Length > 0)
                {
                    StringBuilder names = new StringBuilder();
                    for (int k = 0; k < entry.teamMaterials.Length; k++)
                    {
                        if (k > 0) names.Append(", ");
                        names.Append(Quote(entry.teamMaterials[k]));
                    }
                    lines.Add("\"teamMaterials\": [" + names + "]");
                }
                if (entry.idleClip != null || entry.walkClip != null || entry.fireClip != null)
                {
                    List<string> clips = new List<string>();
                    if (entry.idleClip != null) clips.Add("\"idle\": " + Quote(entry.idleClip));
                    if (entry.walkClip != null) clips.Add("\"walk\": " + Quote(entry.walkClip));
                    if (entry.fireClip != null) clips.Add("\"fire\": " + Quote(entry.fireClip));
                    lines.Add("\"clips\": { " + string.Join(", ", clips.ToArray()) + " }");
                }
                for (int k = 0; k < lines.Count; k++)
                {
                    text.Append("      ").Append(lines[k]).Append(k + 1 < lines.Count ? ",\n" : "\n");
                }
                text.Append("    }");
            }
            text.Append(models.Count == 0 ? "]\n}\n" : "\n  ]\n}\n");
            return text.ToString();
        }

        /// units.json as text, in the layout of the file in the repository.
        public string UnitsJson()
        {
            StringBuilder text = new StringBuilder();
            text.Append("{\n  \"units\": {");
            for (int i = 0; i < typeIds.Count; i++)
            {
                text.Append(i == 0 ? "\n" : ",\n");
                text.Append("    ").Append(Quote(typeIds[i])).Append(": ").Append(Quote(modelOfType[typeIds[i]]));
            }
            text.Append(typeIds.Count == 0 ? "}\n}\n" : "\n  }\n}\n");
            return text.ToString();
        }

        /// Lowercase words of a-z and 0-9 joined by single "-", at most MAX_ID_LENGTH characters (the rule of the browser build).
        public static bool IsValidId(string id)
        {
            if (string.IsNullOrEmpty(id) || id.Length > MAX_ID_LENGTH) return false;
            if (id[0] == '-' || id[id.Length - 1] == '-') return false;
            for (int i = 0; i < id.Length; i++)
            {
                char c = id[i];
                bool plain = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9');
                if (c == '-')
                {
                    if (id[i - 1] == '-') return false;
                }
                else if (!plain)
                {
                    return false;
                }
            }
            return true;
        }

        /// Plain names joined by "/" (a name starts with a letter, a digit, "_" or "-", and holds only those and "."),
        /// ending in .glb, .gltf or .fbx. So a file cannot leave the Models folder.
        public static bool IsValidFile(string file)
        {
            if (string.IsNullOrEmpty(file)) return false;
            string[] segments = file.Split('/');
            for (int s = 0; s < segments.Length; s++)
            {
                string segment = segments[s];
                if (segment.Length == 0 || segment[0] == '.') return false;
                for (int i = 0; i < segment.Length; i++)
                {
                    char c = segment[i];
                    bool plain = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.';
                    if (!plain) return false;
                }
            }
            string lower = file.ToLowerInvariant();
            for (int e = 0; e < MODEL_EXTENSIONS.Length; e++)
            {
                if (lower.EndsWith(MODEL_EXTENSIONS[e], StringComparison.Ordinal)) return true;
            }
            return false;
        }

        /// A type name of the game data: a-z, 0-9 and "_".
        public static bool IsValidTypeId(string typeId)
        {
            if (string.IsNullOrEmpty(typeId)) return false;
            for (int i = 0; i < typeId.Length; i++)
            {
                char c = typeId[i];
                if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) return false;
            }
            return true;
        }

        private static ModelEntry ReadEntry(JsonValue value, string path)
        {
            RequireObject(value, MODELS_FILE, path);
            JsonValue idValue = value.Get("id");
            // Name the entry by its id in every later message, when the id is readable.
            if (idValue != null && idValue.kind == JsonKind.String) path += " (id \"" + idValue.stringValue + "\")";
            RefuseUnknownKeys(value, ENTRY_KEYS, MODELS_FILE, path);

            ModelEntry entry = new ModelEntry();
            entry.id = RequireString(value, "id", path);
            if (!IsValidId(entry.id)) throw FieldFault(path, "id", "must be lowercase words of a-z and 0-9 joined by \"-\", at most " + MAX_ID_LENGTH.ToString(CultureInfo.InvariantCulture) + " characters");
            entry.file = RequireString(value, "file", path);
            if (!IsValidFile(entry.file)) throw FieldFault(path, "file", "must be a path relative to Assets/Rts/Models/, plain names joined by \"/\", ending in .glb, .gltf or .fbx");

            bool hasLength = value.Has("lengthTiles");
            bool hasHeight = value.Has("heightTiles");
            if (hasLength && hasHeight) throw FieldFault(path, "heightTiles", "is not allowed together with lengthTiles: give one of them, or neither");
            if (hasLength) entry.lengthTiles = ReadSize(value, "lengthTiles", path);
            if (hasHeight) entry.heightTiles = ReadSize(value, "heightTiles", path);
            if (value.Has("yawDegrees"))
            {
                double yaw = ReadNumber(value.Get("yawDegrees"), path, "yawDegrees");
                if (yaw < -360.0 || yaw > 360.0) throw FieldFault(path, "yawDegrees", "must be between -360 and 360");
                entry.yawDegrees = (float)yaw;
            }
            if (value.Has("turret")) entry.turret = RequireString(value, "turret", path);
            if (value.Has("teamMaterials")) entry.teamMaterials = ReadNames(value.Get("teamMaterials"), path);
            if (value.Has("clips"))
            {
                JsonValue clips = value.Get("clips");
                string clipsPath = path + ", field \"clips\"";
                RequireObject(clips, MODELS_FILE, clipsPath);
                RefuseUnknownKeys(clips, CLIP_KEYS, MODELS_FILE, clipsPath);
                if (clips.Has("idle")) entry.idleClip = RequireString(clips, "idle", clipsPath);
                if (clips.Has("walk")) entry.walkClip = RequireString(clips, "walk", clipsPath);
                if (clips.Has("fire")) entry.fireClip = RequireString(clips, "fire", clipsPath);
            }
            return entry;
        }

        private static float ReadSize(JsonValue entry, string key, string path)
        {
            double size = ReadNumber(entry.Get(key), path, key);
            if (!(size > 0.0) || size > MAX_SIZE_TILES)
            {
                throw FieldFault(path, key, "must be above 0 and at most " + MAX_SIZE_TILES.ToString(CultureInfo.InvariantCulture) + " tiles");
            }
            return (float)size;
        }

        private static double ReadNumber(JsonValue value, string path, string key)
        {
            if (value == null || value.kind != JsonKind.Number) throw FieldFault(path, key, "must be a number");
            if (value.isInteger) return value.intValue;
            double number;
            if (!double.TryParse(value.numberText, NumberStyles.Float, CultureInfo.InvariantCulture, out number) || double.IsNaN(number) || double.IsInfinity(number))
            {
                throw FieldFault(path, key, "must be a finite number");
            }
            return number;
        }

        private static string[] ReadNames(JsonValue value, string path)
        {
            if (value == null || value.kind != JsonKind.Array) throw FieldFault(path, "teamMaterials", "must be an array of material names");
            string[] names = new string[value.items.Count];
            for (int i = 0; i < names.Length; i++)
            {
                JsonValue item = value.items[i];
                string key = "teamMaterials[" + i.ToString(CultureInfo.InvariantCulture) + "]";
                if (item.kind != JsonKind.String || item.stringValue.Length == 0) throw FieldFault(path, key, "must be a material name");
                for (int k = 0; k < i; k++)
                {
                    if (names[k] == item.stringValue) throw FieldFault(path, key, "names \"" + item.stringValue + "\" twice");
                }
                names[i] = item.stringValue;
            }
            return names;
        }

        private static string RequireString(JsonValue owner, string key, string path)
        {
            JsonValue value = owner.Get(key);
            if (value == null) throw FieldFault(path, key, "is missing");
            if (value.kind != JsonKind.String || value.stringValue.Length == 0) throw FieldFault(path, key, "must be a text that is not empty");
            return value.stringValue;
        }

        private static JsonValue ParseText(string text, string file)
        {
            if (text == null) throw new ManifestException(file + ": no text");
            try
            {
                return JsonValue.Parse(text);
            }
            catch (SimException error)
            {
                throw new ManifestException(file + ": " + error.Message);
            }
        }

        private static void RequireObject(JsonValue value, string file, string path)
        {
            if (value == null || value.kind != JsonKind.Object) throw Fault(file, path, "must be a JSON object");
        }

        private static void RefuseUnknownKeys(JsonValue value, string[] allowed, string file, string path)
        {
            foreach (string key in value.keys)
            {
                if (Array.IndexOf(allowed, key) < 0)
                {
                    throw Fault(file, path, "unknown field \"" + key + "\" (known fields: " + string.Join(", ", allowed) + ")");
                }
            }
        }

        private static ManifestException Fault(string file, string path, string message)
        {
            return new ManifestException(file + ", " + path + ": " + message);
        }

        private static ManifestException FieldFault(string path, string key, string message)
        {
            return new ManifestException(MODELS_FILE + ", " + path + ", field \"" + key + "\": " + message);
        }

        private static string Number(float value)
        {
            // "R": the shortest text that reads back as the same float, with a "." in every culture.
            return value.ToString("R", CultureInfo.InvariantCulture);
        }

        private static string Quote(string value)
        {
            StringBuilder text = new StringBuilder(value.Length + 2);
            text.Append('"');
            for (int i = 0; i < value.Length; i++)
            {
                char c = value[i];
                if (c == '"') text.Append("\\\"");
                else if (c == '\\') text.Append("\\\\");
                else if (c < ' ') text.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                else text.Append(c);
            }
            text.Append('"');
            return text.ToString();
        }
    }
}
