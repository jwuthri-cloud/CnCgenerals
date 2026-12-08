// Small pure functions against the values that Node wrote (dotnet/oracle/unit/cases.txt, made by
// tools/port/write-oracles.mjs). A line is: name arg arg ... => result result ...
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class UnitCasesTest
    {
        public static void Run(string root, Report report)
        {
            string path = Path.Combine(root, "dotnet", "oracle", "unit", "cases.txt");
            string[] lines = File.ReadAllLines(path);
            Dictionary<string, int> unknown = new Dictionary<string, int>();
            foreach (string line in lines)
            {
                if (line.Length == 0) continue;
                int arrow = line.IndexOf(" => ", StringComparison.Ordinal);
                string[] left = line.Substring(0, arrow).Split(' ');
                string name = left[0];
                long[] args = new long[left.Length - 1];
                for (int i = 0; i < args.Length; i++) args[i] = long.Parse(left[i + 1], CultureInfo.InvariantCulture);
                string expected = line.Substring(arrow + 4);
                string actual;
                try
                {
                    long[] results = Evaluate(name, args);
                    if (results == null)
                    {
                        int count;
                        unknown.TryGetValue(name, out count);
                        unknown[name] = count + 1;
                        continue;
                    }
                    actual = string.Join(" ", results);
                }
                catch (Exception error)
                {
                    actual = "exception " + error.GetType().Name + ": " + error.Message;
                }
                report.Check(actual == expected, line.Substring(0, arrow), "got " + actual + ", expected " + expected);
            }
            foreach (KeyValuePair<string, int> entry in unknown)
            {
                report.Fail(entry.Key, entry.Value + " cases have no C# function in UnitCasesTest.Evaluate");
            }
        }

        /// The results of the function `name`, or null when this test does not know the name.
        private static long[] Evaluate(string name, long[] a)
        {
            switch (name)
            {
                case "imul": return One(Js.Imul((int)a[0], (int)a[1]));
                case "clz32": return One(Js.Clz32((uint)a[0]));
                case "toInt32": return One(Js.ToInt32(a[0]));
                case "toUint32": return One(Js.ToUint32(a[0]));
                case "floorDiv": return One(Js.FloorDiv(a[0], a[1]));
                default: return PortedCases.Evaluate(name, a);
            }
        }

        public static long[] One(long value)
        {
            return new[] { value };
        }

        public static long[] Two(long first, long second)
        {
            return new[] { first, second };
        }
    }
}
