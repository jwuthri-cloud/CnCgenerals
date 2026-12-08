// Checks of the hand-written JSON reader (unity/Assets/Rts/Core/Sim/JsonValue.cs) and of Js.Atob and Js.StableSort.
using System;
using System.Collections.Generic;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class JsonTest
    {
        public static void Run(Report report)
        {
            JsonValue value = JsonValue.Parse(
                " { \"name\" : \"spike\\n\\u0041\\\"x\\\\\" , \"width\":128, \"neg\": -7, \"big\": 9007199254740991, \"ratio\": 1.5, \"exp\": 1e3,"
                + " \"flag\": true, \"off\": false, \"none\": null, \"list\": [1, [2, 3], {\"k\": \"v\"}, []], \"empty\": {}, \"width\": 129 } ");
            report.Check(value.kind == JsonKind.Object, "object kind", value.kind.ToString());
            report.Check(string.Join(",", value.keys) == "name,width,neg,big,ratio,exp,flag,off,none,list,empty", "key order", string.Join(",", value.keys));
            report.Check(value.Get("name").stringValue == "spike\nA\"x\\", "string escapes", value.Get("name").stringValue);
            report.Check(value.Get("width").isInteger && value.Get("width").intValue == 129, "a repeated key keeps the last value", value.Get("width").numberText);
            report.Check(value.Get("neg").isInteger && value.Get("neg").intValue == -7, "negative integer", value.Get("neg").numberText);
            report.Check(value.Get("big").isInteger && value.Get("big").intValue == 9007199254740991L, "large integer", value.Get("big").numberText);
            report.Check(value.Get("ratio").kind == JsonKind.Number && !value.Get("ratio").isInteger, "a fraction is not an integer", value.Get("ratio").numberText);
            report.Check(value.Get("exp").kind == JsonKind.Number && !value.Get("exp").isInteger, "an exponent is not an integer", value.Get("exp").numberText);
            report.Check(value.Get("flag").kind == JsonKind.Bool && value.Get("flag").boolValue, "true", "");
            report.Check(value.Get("off").kind == JsonKind.Bool && !value.Get("off").boolValue, "false", "");
            report.Check(value.Get("none").kind == JsonKind.Null, "null", "");
            report.Check(value.Get("missing") == null && !value.Has("missing") && value.Has("none"), "missing key", "");
            JsonValue list = value.Get("list");
            report.Check(list.kind == JsonKind.Array && list.items.Count == 4, "array length", list.items.Count.ToString());
            report.Check(list.items[1].items[1].intValue == 3, "nested array", "");
            report.Check(list.items[2].Get("k").stringValue == "v", "object in array", "");
            report.Check(list.items[3].items.Count == 0 && value.Get("empty").keys.Count == 0, "empty array and object", "");

            string[] bad = { "", "{", "[1,]", "{\"a\":1,}", "{\"a\" 1}", "01", "1 2", "\"abc", "tru", "{'a':1}", "[1 2]", "-", "1.", "\"\\x\"" };
            foreach (string text in bad)
            {
                bool threw = false;
                try
                {
                    JsonValue.Parse(text);
                }
                catch (SimException)
                {
                    threw = true;
                }
                report.Check(threw, "bad JSON is refused", "accepted: " + text);
            }

            byte[] bytes = Js.Atob("AAEC/f7/");
            report.Check(bytes.Length == 6 && bytes[0] == 0 && bytes[1] == 1 && bytes[2] == 2 && bytes[3] == 253 && bytes[4] == 254 && bytes[5] == 255, "atob", BitConverter.ToString(bytes));
            byte[] unpadded = Js.Atob("AAE");
            report.Check(unpadded.Length == 2 && unpadded[0] == 0 && unpadded[1] == 1, "atob without padding", BitConverter.ToString(unpadded));
            byte[] padded = Js.Atob("AAE=");
            report.Check(padded.Length == 2 && padded[1] == 1, "atob with padding", BitConverter.ToString(padded));

            // A stable sort keeps the first order of items that compare as equal. 200 items, 7 keys.
            List<int[]> pairs = new List<int[]>();
            uint state = 12345;
            for (int i = 0; i < 200; i++)
            {
                state = unchecked(state * 1664525u + 1013904223u);
                pairs.Add(new[] { (int)(state >> 24) % 7, i });
            }
            int[][] asArray = pairs.ToArray();
            Js.StableSort(pairs, (a, b) => Js.Compare(a[0], b[0]));
            Js.StableSort(asArray, (a, b) => Js.Compare(a[0], b[0]));
            bool stable = true;
            for (int i = 1; i < pairs.Count; i++)
            {
                if (pairs[i - 1][0] > pairs[i][0]) stable = false;
                if (pairs[i - 1][0] == pairs[i][0] && pairs[i - 1][1] > pairs[i][1]) stable = false;
                if (asArray[i][0] != pairs[i][0] || asArray[i][1] != pairs[i][1]) stable = false;
            }
            report.Check(stable, "stable sort", "the order of equal items changed");
            List<int> sortedCopy = Js.Sorted(new[] { 5, 3, 9, 1 }, (a, b) => Js.Compare(a, b));
            report.Check(string.Join(",", sortedCopy) == "1,3,5,9", "sorted copy", string.Join(",", sortedCopy));
        }
    }
}
