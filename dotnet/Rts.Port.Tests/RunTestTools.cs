// What the test class of a part of Rts.Run needs to check its code against the TypeScript code
// (docs/unity/unity-layer.md, section 7.7). The part file tools/port/run-oracles/<key>.mjs writes
// dotnet/oracle/run/<key>.txt; the class Run<Key>Test reads that file, writes the same sections from the C# code and
// compares them, one check per section.
//
// The file format and the classes are those of the play layer's test (PlayTest.cs), used here as they are:
// - OracleText, OracleSection: the oracle file, read as sections of lines.
// - ProducedText, SectionOut: the text that the C# test writes; SectionOut.Case writes "<input> => <output>" and
//   gives "throws" when the code throws.
// - Lines: the number and list formats (N, R, B, Join, NumberList, RealList, Runs, Bits) and the parsers of the
//   input parts (InputOf, IsCase, Int, Long, Real, Bool, Ints, Bytes, Reals, Keys).
// - PlayTest.Compare: the comparison and its report (internal for this file; it was private).
// These classes are internal, so a test class may use them only in its private or internal members.
using System;
using System.IO;
using System.Text.RegularExpressions;

namespace Rts.Port.Tests
{
    internal static class RunTestTools
    {
        private static readonly Regex KEY = new Regex("^[a-z][a-z0-9-]*$");

        /// dotnet/oracle/run/<key>.txt under the repository folder.
        public static string OraclePath(string root, string key)
        {
            if (key == null || !KEY.IsMatch(key)) throw new ArgumentException("a part key is lower case, such as \"camera\"; got \"" + key + "\"");
            return Path.Combine(root, "dotnet", "oracle", "run", key + ".txt");
        }

        /// The oracle file of a part. A missing file or a file without a section is one failed check and gives null.
        public static OracleText ReadOracle(string root, string key, Report report)
        {
            string path = OraclePath(root, key);
            string name = key + ".txt";
            if (!File.Exists(path))
            {
                report.Fail(name, "no oracle file dotnet/oracle/run/" + name + "; run node tools/port/write-run-oracles.mjs");
                return null;
            }
            OracleText oracle = OracleText.Read(path);
            if (oracle.sections.Count == 0)
            {
                report.Fail(name, "the oracle file has no section");
                return null;
            }
            return oracle;
        }

        /// The usual check. For each section of the oracle, in order, `produce` writes the same section from the C#
        /// code: it reads the lines of the oracle section, copies the lines that define inputs with SectionOut.Line,
        /// and writes each case with SectionOut.Case. An exception stops only its own section. Then one check per
        /// section. `tolerant` lets integers differ by 2 micro-units (only for a computation that may differ in the
        /// last bits, as the square root of a sum).
        public static void CheckSections(string root, string key, Report report, Action<OracleSection, SectionOut> produce, bool tolerant = false)
        {
            OracleText oracle = ReadOracle(root, key, report);
            if (oracle == null) return;
            ProducedText produced = new ProducedText();
            foreach (OracleSection section in oracle.sections)
            {
                SectionOut output = produced.Section(section.header);
                try
                {
                    produce(section, output);
                }
                catch (Exception error)
                {
                    output.fault = error;
                }
            }
            Compare(report, key, oracle, produced, tolerant);
        }

        /// For a test that writes its sections itself (when its sections do not follow the oracle's one by one, as a
        /// whole match): one check per oracle section against `produced`. Read the oracle with ReadOracle first.
        public static void Compare(Report report, string key, OracleText oracle, ProducedText produced, bool tolerant = false)
        {
            PlayTest.Compare(report, key + ".txt", oracle, produced, tolerant, new ExceptionLog());
        }
    }
}
