// The differential test of the C# port (docs/unity/port-conventions.md, section 9).
//
//   dotnet run --project dotnet/Rts.Port.Tests -c Release -- --root <repository folder> [group ...]
//
// Groups: purity, json, unit, scenario, match, play, run. With no group, all of them run. The exit code is 0 when no check failed.
using System;
using System.Collections.Generic;
using System.IO;

namespace Rts.Port.Tests
{
    public static class Program
    {
        private static readonly string[] ALL_GROUPS = { "purity", "json", "unit", "scenario", "match", "play", "run" };

        public static int Main(string[] args)
        {
            string root = null;
            List<string> groups = new List<string>();
            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--root" && i + 1 < args.Length)
                {
                    root = args[i + 1];
                    i += 1;
                }
                else
                {
                    groups.Add(args[i]);
                }
            }
            if (root == null) root = FindRoot();
            if (groups.Count == 0) groups.AddRange(ALL_GROUPS);

            Report report = new Report(Path.Combine(root, "dotnet", "out"));
            foreach (string group in groups)
            {
                report.StartGroup(group);
                try
                {
                    if (group == "purity") PurityTest.Run(root, report);
                    else if (group == "json") JsonTest.Run(report);
                    else if (group == "unit") UnitCasesTest.Run(root, report);
                    else if (group == "scenario") ScenarioTest.Run(root, report);
                    else if (group == "match") MatchTest.Run(root, report);
                    else if (group == "play") PlayTest.Run(root, report);
                    else if (group == "run") RunTests.Run(root, report);
                    else report.Fail(group, "unknown group");
                }
                catch (Exception error)
                {
                    report.Fail(group + ": exception", error.ToString());
                }
                report.EndGroup();
            }
            return report.Summary();
        }

        /// The repository folder: the first folder above the program that has dotnet/oracle.
        private static string FindRoot()
        {
            string folder = AppContext.BaseDirectory;
            while (folder != null)
            {
                if (Directory.Exists(Path.Combine(folder, "dotnet", "oracle"))) return folder;
                DirectoryInfo parent = Directory.GetParent(folder);
                folder = parent == null ? null : parent.FullName;
            }
            throw new InvalidOperationException("no folder above the program has dotnet/oracle; pass --root");
        }
    }

    /// Counts and prints the checks. It prints the failures of a group, or of each part of a group, up to a limit, and one line per group.
    public sealed class Report
    {
        private const int MAX_PRINTED_FAILURES = 25;
        public readonly string outFolder;
        private string group = "";
        private int groupPassed;
        private int groupFailed;
        private int printedFailures;
        private int passed;
        private int failed;
        private readonly List<string> failedGroups = new List<string>();

        public Report(string outFolder)
        {
            this.outFolder = outFolder;
        }

        public void StartGroup(string name)
        {
            group = name;
            groupPassed = 0;
            groupFailed = 0;
            printedFailures = 0;
            Console.WriteLine("== " + name);
        }

        public void EndGroup()
        {
            Console.WriteLine((groupFailed == 0 ? "PASS " : "FAIL ") + group + ": " + groupPassed + " passed, " + groupFailed + " failed");
            if (groupFailed != 0) failedGroups.Add(group);
        }

        public void Pass()
        {
            groupPassed += 1;
            passed += 1;
        }

        public void Fail(string name, string detail)
        {
            groupFailed += 1;
            failed += 1;
            printedFailures += 1;
            if (printedFailures <= MAX_PRINTED_FAILURES) Console.WriteLine("  FAIL " + name + ": " + detail);
            else if (printedFailures == MAX_PRINTED_FAILURES + 1) Console.WriteLine("  (more failures of this part are not printed)");
        }

        /// Starts a part of a group (one test class of the group "run"): its failures are printed again up to the limit.
        public void StartPart()
        {
            printedFailures = 0;
        }

        /// The passed checks of the current group so far.
        public int GroupPassed()
        {
            return groupPassed;
        }

        /// The failed checks of the current group so far.
        public int GroupFailed()
        {
            return groupFailed;
        }

        public void Check(bool ok, string name, string detail)
        {
            if (ok) Pass();
            else Fail(name, detail);
        }

        public void Note(string text)
        {
            Console.WriteLine("  " + text);
        }

        /// Writes a file under dotnet/out, which the CI run keeps as an artifact.
        public void WriteArtifact(string name, string text)
        {
            Directory.CreateDirectory(outFolder);
            File.WriteAllText(Path.Combine(outFolder, name), text);
            Console.WriteLine("  wrote dotnet/out/" + name + " (" + text.Length + " characters)");
        }

        public int Summary()
        {
            Console.WriteLine("== total: " + passed + " passed, " + failed + " failed" + (failedGroups.Count == 0 ? "" : " (groups: " + string.Join(", ", failedGroups) + ")"));
            return failed == 0 ? 0 : 1;
        }
    }
}
