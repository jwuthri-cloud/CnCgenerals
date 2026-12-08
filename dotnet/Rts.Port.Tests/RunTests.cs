// The test group "run": the tests of the parts of Rts.Run (docs/unity/unity-layer.md, section 7.7).
//
// Each part has one test class: a public static class whose name starts with "Run" and ends with "Test"
// (RunCameraTest, RunAppTest), with a method public static void Run(string root, Report report). This group finds
// the classes by reflection over this assembly, sorts them by name (ordinal order) and calls each one in its own try
// block: a class that throws is one failed check with its name and the exception, and the next class still runs.
// After each class one line gives its count of passed and failed checks.
// A public class with such a name but without that form is a failed check too, so that a test never drops out
// without a word. Reflection is allowed here, in the test project only; Rts.Run never uses it.
using System;
using System.Collections.Generic;
using System.Reflection;

namespace Rts.Port.Tests
{
    public static class RunTests
    {
        private const string PREFIX = "Run";
        private const string SUFFIX = "Test";

        public static void Run(string root, Report report)
        {
            List<Type> classes = new List<Type>();
            foreach (Type type in typeof(RunTests).Assembly.GetTypes())
            {
                if (!type.IsPublic || !type.IsClass) continue;
                if (type.Name.Length <= PREFIX.Length + SUFFIX.Length) continue;
                if (!type.Name.StartsWith(PREFIX, StringComparison.Ordinal) || !type.Name.EndsWith(SUFFIX, StringComparison.Ordinal)) continue;
                classes.Add(type);
            }
            classes.Sort((a, b) => string.CompareOrdinal(a.Name, b.Name));

            if (classes.Count == 0)
            {
                report.Note("no test class Run<Key>Test yet: nothing to run");
                return;
            }
            report.Note(classes.Count + " test classes: " + string.Join(", ", Names(classes)));

            foreach (Type type in classes)
            {
                report.StartPart();
                int passedBefore = report.GroupPassed();
                int failedBefore = report.GroupFailed();
                MethodInfo method = EntryOf(type);
                if (method == null)
                {
                    report.Fail(type.Name, "a test class must be a public static class with a method public static void Run(string root, Report report)");
                    continue;
                }
                try
                {
                    method.Invoke(null, new object[] { root, report });
                }
                catch (TargetInvocationException error)
                {
                    Exception inner = error.InnerException ?? error;
                    report.Fail(type.Name, "the test threw: " + inner);
                }
                catch (Exception error)
                {
                    report.Fail(type.Name, "the call of the test failed: " + error);
                }
                report.Note(type.Name + ": " + (report.GroupPassed() - passedBefore) + " passed, " + (report.GroupFailed() - failedBefore) + " failed");
            }
        }

        /// The method Run(string, Report) of a static class, or null.
        private static MethodInfo EntryOf(Type type)
        {
            bool isStatic = type.IsAbstract && type.IsSealed;
            if (!isStatic) return null;
            MethodInfo method = type.GetMethod("Run", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(string), typeof(Report) }, null);
            if (method == null || method.ReturnType != typeof(void)) return null;
            return method;
        }

        private static List<string> Names(List<Type> classes)
        {
            List<string> names = new List<string>();
            foreach (Type type in classes) names.Add(type.Name);
            return names;
        }
    }
}
