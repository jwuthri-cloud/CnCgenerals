// A small JSON writer for the states files of the play-mode tests (unity/Report/play/*.json).
//
// The test round (tools/unity/run.mjs) reads these files and puts them into its report
// (docs/unity/unity-layer.md, sections 6 and 7.7). Members keep the order in which they are added.
// Texts are escaped as BatchEntry escapes its step files. Numbers have at most 6 decimals; NaN and the
// infinities are written as null.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;

namespace Rts.Tests.Play
{
    internal sealed class ReportJson
    {
        private readonly List<string> names = new List<string>();
        private readonly List<string> values = new List<string>();

        public void AddText(string key, string value)
        {
            AddRaw(key, Text(value));
        }

        public void AddBool(string key, bool value)
        {
            AddRaw(key, value ? "true" : "false");
        }

        public void AddNumber(string key, double value)
        {
            AddRaw(key, Number(value));
        }

        public void AddNull(string key)
        {
            AddRaw(key, "null");
        }

        public void AddObject(string key, ReportJson value)
        {
            AddRaw(key, value.ToJson());
        }

        public void AddObjects(string key, List<ReportJson> items)
        {
            StringBuilder array = new StringBuilder("[");
            for (int i = 0; i < items.Count; i++)
            {
                if (i > 0) array.Append(", ");
                array.Append(items[i].ToJson());
            }
            array.Append(']');
            AddRaw(key, array.ToString());
        }

        public void AddTexts(string key, IList<string> items)
        {
            StringBuilder array = new StringBuilder("[");
            for (int i = 0; i < items.Count; i++)
            {
                if (i > 0) array.Append(", ");
                array.Append(Text(items[i]));
            }
            array.Append(']');
            AddRaw(key, array.ToString());
        }

        /// Adds every member of `other`, in its order. A key that is already here throws.
        public void AddAll(ReportJson other)
        {
            for (int i = 0; i < other.names.Count; i++) AddRaw(other.names[i], other.values[i]);
        }

        public string ToJson()
        {
            StringBuilder json = new StringBuilder("{");
            for (int i = 0; i < names.Count; i++)
            {
                if (i > 0) json.Append(", ");
                json.Append(Text(names[i])).Append(": ").Append(values[i]);
            }
            return json.Append('}').ToString();
        }

        /// Writes the object and a line feed as UTF-8 without a byte order mark. Makes the folder when it is missing.
        public void WriteTo(string path)
        {
            string folder = Path.GetDirectoryName(Path.GetFullPath(path));
            if (!string.IsNullOrEmpty(folder)) Directory.CreateDirectory(folder);
            File.WriteAllText(path, ToJson() + "\n", new UTF8Encoding(false));
        }

        private void AddRaw(string key, string json)
        {
            if (names.Contains(key)) throw new InvalidOperationException("ReportJson: the key " + key + " is there twice");
            names.Add(key);
            values.Add(json);
        }

        /// A JSON string. A null text gives "".
        private static string Text(string value)
        {
            if (value == null) return "\"\"";
            StringBuilder text = new StringBuilder(value.Length + 2);
            text.Append('"');
            foreach (char c in value)
            {
                switch (c)
                {
                    case '"': text.Append("\\\""); break;
                    case '\\': text.Append("\\\\"); break;
                    case '\n': text.Append("\\n"); break;
                    case '\r': text.Append("\\r"); break;
                    case '\t': text.Append("\\t"); break;
                    case '\b': text.Append("\\b"); break;
                    case '\f': text.Append("\\f"); break;
                    default:
                        if (c < ' ' || c == '\u2028' || c == '\u2029')
                        {
                            text.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        }
                        else
                        {
                            text.Append(c);
                        }
                        break;
                }
            }
            text.Append('"');
            return text.ToString();
        }

        /// A JSON number with at most 6 decimals. NaN and the infinities give null.
        private static string Number(double value)
        {
            if (double.IsNaN(value) || double.IsInfinity(value)) return "null";
            return value.ToString("0.######", CultureInfo.InvariantCulture);
        }
    }
}
