// A JSON text as a tree, for values of unknown shape: the raw data, a map file
// (docs/unity/port-conventions.md, section 6). Written by hand, not ported from a TypeScript file.
//
// Limits against JSON.parse of JavaScript, on purpose:
// - A number counts as an integer only when its text has no fraction and no exponent and fits a long.
//   JavaScript also takes 1.0 and 1e3 as integers; the files of this project never write them.
// - An object keeps its keys in the order of the text. JavaScript moves keys that look like array
//   indices ("0", "17") to the front; the files of this project have no such keys.
using System;
using System.Collections.Generic;

namespace Rts.Sim
{
    public enum JsonKind
    {
        Null,
        Bool,
        Number,
        String,
        Array,
        Object,
    }

    public sealed class JsonValue
    {
        public JsonKind kind;
        public bool boolValue; // Bool
        public bool isInteger; // Number: the text is an integer that fits a long
        public long intValue; // Number, when isInteger
        public string numberText; // Number: the text as written
        public string stringValue; // String
        public List<JsonValue> items; // Array
        public List<string> keys; // Object: the keys in the order of the text
        private Dictionary<string, JsonValue> members; // Object

        public bool Has(string key)
        {
            return members != null && members.ContainsKey(key);
        }

        /// The member of an object, or null when the key is missing or this value is not an object.
        public JsonValue Get(string key)
        {
            if (members == null) return null;
            JsonValue value;
            return members.TryGetValue(key, out value) ? value : null;
        }

        /// Adds or replaces a member. A key that exists keeps its place in `keys`, as in JavaScript.
        public void Set(string key, JsonValue value)
        {
            if (kind != JsonKind.Object) throw new SimException("JsonValue.Set: not an object");
            if (!members.ContainsKey(key)) keys.Add(key);
            members[key] = value;
        }

        public static JsonValue Null()
        {
            return new JsonValue { kind = JsonKind.Null };
        }

        public static JsonValue Bool(bool value)
        {
            return new JsonValue { kind = JsonKind.Bool, boolValue = value };
        }

        public static JsonValue Integer(long value)
        {
            return new JsonValue { kind = JsonKind.Number, isInteger = true, intValue = value, numberText = value.ToString(System.Globalization.CultureInfo.InvariantCulture) };
        }

        public static JsonValue String(string value)
        {
            return new JsonValue { kind = JsonKind.String, stringValue = value };
        }

        public static JsonValue Array()
        {
            return new JsonValue { kind = JsonKind.Array, items = new List<JsonValue>() };
        }

        public static JsonValue Object()
        {
            return new JsonValue { kind = JsonKind.Object, keys = new List<string>(), members = new Dictionary<string, JsonValue>() };
        }

        /// Parses a JSON text. Throws a SimException with the position of the first fault.
        public static JsonValue Parse(string text)
        {
            if (text == null) throw new SimException("JsonValue.Parse: no text");
            int at = 0;
            SkipSpace(text, ref at);
            JsonValue value = ParseValue(text, ref at, 0);
            SkipSpace(text, ref at);
            if (at != text.Length) throw Fault(text, at, "text after the value");
            return value;
        }

        private const int MAX_DEPTH = 64;

        private static SimException Fault(string text, int at, string message)
        {
            return new SimException("JSON: " + message + " at character " + at.ToString(System.Globalization.CultureInfo.InvariantCulture));
        }

        private static void SkipSpace(string text, ref int at)
        {
            while (at < text.Length)
            {
                char c = text[at];
                if (c == ' ' || c == '\t' || c == '\n' || c == '\r') at += 1;
                else break;
            }
        }

        private static JsonValue ParseValue(string text, ref int at, int depth)
        {
            if (depth > MAX_DEPTH) throw Fault(text, at, "nesting is too deep");
            if (at >= text.Length) throw Fault(text, at, "the text ends early");
            char c = text[at];
            if (c == '{') return ParseObject(text, ref at, depth);
            if (c == '[') return ParseArray(text, ref at, depth);
            if (c == '"') return String(ParseString(text, ref at));
            if (c == 't') { Expect(text, ref at, "true"); return Bool(true); }
            if (c == 'f') { Expect(text, ref at, "false"); return Bool(false); }
            if (c == 'n') { Expect(text, ref at, "null"); return Null(); }
            if (c == '-' || (c >= '0' && c <= '9')) return ParseNumber(text, ref at);
            throw Fault(text, at, "unexpected character");
        }

        private static void Expect(string text, ref int at, string word)
        {
            if (at + word.Length > text.Length || string.CompareOrdinal(text, at, word, 0, word.Length) != 0)
            {
                throw Fault(text, at, "expected " + word);
            }
            at += word.Length;
        }

        private static JsonValue ParseObject(string text, ref int at, int depth)
        {
            JsonValue result = Object();
            at += 1; // {
            SkipSpace(text, ref at);
            if (at < text.Length && text[at] == '}')
            {
                at += 1;
                return result;
            }
            for (;;)
            {
                SkipSpace(text, ref at);
                if (at >= text.Length || text[at] != '"') throw Fault(text, at, "expected a key");
                string key = ParseString(text, ref at);
                SkipSpace(text, ref at);
                if (at >= text.Length || text[at] != ':') throw Fault(text, at, "expected a colon");
                at += 1;
                SkipSpace(text, ref at);
                JsonValue value = ParseValue(text, ref at, depth + 1);
                result.Set(key, value);
                SkipSpace(text, ref at);
                if (at >= text.Length) throw Fault(text, at, "the text ends inside an object");
                if (text[at] == ',')
                {
                    at += 1;
                    continue;
                }
                if (text[at] == '}')
                {
                    at += 1;
                    return result;
                }
                throw Fault(text, at, "expected a comma or the end of the object");
            }
        }

        private static JsonValue ParseArray(string text, ref int at, int depth)
        {
            JsonValue result = Array();
            at += 1; // [
            SkipSpace(text, ref at);
            if (at < text.Length && text[at] == ']')
            {
                at += 1;
                return result;
            }
            for (;;)
            {
                SkipSpace(text, ref at);
                result.items.Add(ParseValue(text, ref at, depth + 1));
                SkipSpace(text, ref at);
                if (at >= text.Length) throw Fault(text, at, "the text ends inside an array");
                if (text[at] == ',')
                {
                    at += 1;
                    continue;
                }
                if (text[at] == ']')
                {
                    at += 1;
                    return result;
                }
                throw Fault(text, at, "expected a comma or the end of the array");
            }
        }

        private static string ParseString(string text, ref int at)
        {
            at += 1; // opening quote
            System.Text.StringBuilder builder = null;
            int start = at;
            for (;;)
            {
                if (at >= text.Length) throw Fault(text, at, "the text ends inside a string");
                char c = text[at];
                if (c == '"')
                {
                    string result = builder == null ? text.Substring(start, at - start) : builder.Append(text, start, at - start).ToString();
                    at += 1;
                    return result;
                }
                if (c < ' ') throw Fault(text, at, "a control character inside a string");
                if (c != '\\')
                {
                    at += 1;
                    continue;
                }
                if (builder == null) builder = new System.Text.StringBuilder();
                builder.Append(text, start, at - start);
                at += 1;
                if (at >= text.Length) throw Fault(text, at, "the text ends inside a string");
                char escape = text[at];
                at += 1;
                switch (escape)
                {
                    case '"': builder.Append('"'); break;
                    case '\\': builder.Append('\\'); break;
                    case '/': builder.Append('/'); break;
                    case 'b': builder.Append('\b'); break;
                    case 'f': builder.Append('\f'); break;
                    case 'n': builder.Append('\n'); break;
                    case 'r': builder.Append('\r'); break;
                    case 't': builder.Append('\t'); break;
                    case 'u':
                        if (at + 4 > text.Length) throw Fault(text, at, "a short \\u escape");
                        int code = 0;
                        for (int k = 0; k < 4; k++)
                        {
                            int digit = HexDigit(text[at + k]);
                            if (digit < 0) throw Fault(text, at + k, "a bad \\u escape");
                            code = code * 16 + digit;
                        }
                        builder.Append((char)code);
                        at += 4;
                        break;
                    default:
                        throw Fault(text, at - 1, "a bad escape");
                }
                start = at;
            }
        }

        private static int HexDigit(char c)
        {
            if (c >= '0' && c <= '9') return c - '0';
            if (c >= 'a' && c <= 'f') return c - 'a' + 10;
            if (c >= 'A' && c <= 'F') return c - 'A' + 10;
            return -1;
        }

        private static JsonValue ParseNumber(string text, ref int at)
        {
            int start = at;
            if (text[at] == '-') at += 1;
            if (at >= text.Length || text[at] < '0' || text[at] > '9') throw Fault(text, at, "expected a digit");
            if (text[at] == '0')
            {
                at += 1;
            }
            else
            {
                while (at < text.Length && text[at] >= '0' && text[at] <= '9') at += 1;
            }
            bool plainInteger = true;
            if (at < text.Length && text[at] == '.')
            {
                plainInteger = false;
                at += 1;
                if (at >= text.Length || text[at] < '0' || text[at] > '9') throw Fault(text, at, "expected a digit after the point");
                while (at < text.Length && text[at] >= '0' && text[at] <= '9') at += 1;
            }
            if (at < text.Length && (text[at] == 'e' || text[at] == 'E'))
            {
                plainInteger = false;
                at += 1;
                if (at < text.Length && (text[at] == '+' || text[at] == '-')) at += 1;
                if (at >= text.Length || text[at] < '0' || text[at] > '9') throw Fault(text, at, "expected a digit in the exponent");
                while (at < text.Length && text[at] >= '0' && text[at] <= '9') at += 1;
            }
            string numberText = text.Substring(start, at - start);
            JsonValue result = new JsonValue { kind = JsonKind.Number, numberText = numberText };
            if (plainInteger)
            {
                long value;
                if (long.TryParse(numberText, System.Globalization.NumberStyles.AllowLeadingSign, System.Globalization.CultureInfo.InvariantCulture, out value))
                {
                    result.isInteger = true;
                    result.intValue = value;
                }
            }
            return result;
        }
    }
}
