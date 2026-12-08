// Two scans of source files, read as text:
// - Rts.Core may not use floating point, clocks, random sources of the platform, files, threads or the engine
//   (docs/unity/port-conventions.md, sections 4.3 and 12).
// - Rts.Run may not use the engine, clocks, random sources of the platform, threads, LINQ, System.Math or files
//   (docs/unity/unity-layer.md, section 7.1). It may use double and float. Only MapFiles.cs may use System.IO and
//   System.Security (it checks the SHA-256 of the map files and unpacks their pictures).
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace Rts.Port.Tests
{
    public static class PurityTest
    {
        private const string PATTERN_FLOAT = @"\bfloat\b";
        private const string PATTERN_DOUBLE = @"\bdouble\b";
        private const string PATTERN_MATH = @"\bMath\s*\.";
        private const string PATTERN_IO = @"\bSystem\s*\.\s*IO\b";
        private const string PATTERN_SECURITY = @"\bSystem\s*\.\s*Security\b";

        /// The one file of Rts.Run that may use System.IO and System.Security.
        private const string MAP_FILES = "MapFiles.cs";

        private static readonly string[] BANNED_CORE =
        {
            PATTERN_FLOAT, PATTERN_DOUBLE, @"\bdecimal\b", PATTERN_MATH, @"\bMathF\b",
            @"\bSystem\s*\.\s*Random\b", @"\bDateTime\b", @"\bStopwatch\b", @"\bGuid\b", @"\bEnvironment\b",
            @"\bGetHashCode\b", PATTERN_IO, @"\bSystem\s*\.\s*Threading\b", @"\bSystem\s*\.\s*Linq\b",
            @"\bUnityEngine\b", @"\bUnityEditor\b", @"\bdynamic\b", @"\bunsafe\b", @"\bstackalloc\b", @"\bParallel\b",
            @">>>",
        };

        /// Arithmetic of Rts.Run comes from Rts.Play.JsNumber: "Math." and "System.Math" (which also finds
        /// "using static System.Math;") are banned.
        private static readonly string[] BANNED_RUN =
        {
            @"\bUnityEngine\b", @"\bUnityEditor\b", @"\bDateTime\b", @"\bStopwatch\b", @"\bEnvironment\b", @"\bGuid\b",
            @"\bGetHashCode\b", @"\bSystem\s*\.\s*Threading\b", @"\bSystem\s*\.\s*Linq\b", @"\bSystem\s*\.\s*Random\b",
            @"\bMathF\b", PATTERN_MATH, @"\bSystem\s*\.\s*Math\b", @"\bdynamic\b", @"\bunsafe\b", @"\bstackalloc\b",
            @"\bParallel\b", @"\bdecimal\b", PATTERN_IO, PATTERN_SECURITY,
        };

        public static void Run(string root, Report report)
        {
            Scan(root, report, "Core", BANNED_CORE, CoreAllows);
            Scan(root, report, "Run", BANNED_RUN, RunAllows);
        }

        /// The play layer may use real numbers (docs/unity/port-conventions.md, section 12); JsNumber.cs wraps System.Math for it.
        private static bool CoreAllows(string relative, string pattern)
        {
            bool play = relative.Contains("/Core/Play/");
            if (play && (pattern == PATTERN_FLOAT || pattern == PATTERN_DOUBLE)) return true;
            return play && pattern == PATTERN_MATH && relative.EndsWith("JsNumber.cs", StringComparison.Ordinal);
        }

        private static bool RunAllows(string relative, string pattern)
        {
            return (pattern == PATTERN_IO || pattern == PATTERN_SECURITY) && FileName(relative) == MAP_FILES;
        }

        /// One check per source file of unity/Assets/Rts/<name>: it fails once for each banned pattern that the
        /// file holds outside comments and string literals. `allows` takes the path with "/" and a pattern.
        private static void Scan(string root, Report report, string name, string[] banned, Func<string, string, bool> allows)
        {
            string folder = Path.Combine(root, "unity", "Assets", "Rts", name);
            if (!Directory.Exists(folder))
            {
                report.Fail("unity/Assets/Rts/" + name, "the folder does not exist");
                return;
            }
            string[] files = Directory.GetFiles(folder, "*.cs", SearchOption.AllDirectories);
            Array.Sort(files, StringComparer.Ordinal);
            report.Note(files.Length + " source files under unity/Assets/Rts/" + name);
            foreach (string file in files)
            {
                string code = StripCommentsAndStrings(File.ReadAllText(file));
                string relative = file.Substring(root.Length).TrimStart(Path.DirectorySeparatorChar);
                string slashed = relative.Replace('\\', '/');
                bool clean = true;
                foreach (string pattern in banned)
                {
                    if (allows(slashed, pattern)) continue;
                    Match match = Regex.Match(code, pattern);
                    if (!match.Success) continue;
                    clean = false;
                    report.Fail(relative, "banned word \"" + match.Value + "\" at line " + LineOf(code, match.Index));
                }
                if (clean) report.Pass();
            }
        }

        private static string FileName(string slashed)
        {
            int slash = slashed.LastIndexOf('/');
            return slash < 0 ? slashed : slashed.Substring(slash + 1);
        }

        private static int LineOf(string text, int index)
        {
            int line = 1;
            for (int i = 0; i < index; i++)
            {
                if (text[i] == '\n') line += 1;
            }
            return line;
        }

        /// Replaces comments, string literals and character literals by spaces; line breaks stay, so line numbers hold.
        public static string StripCommentsAndStrings(string text)
        {
            StringBuilder result = new StringBuilder(text.Length);
            int i = 0;
            while (i < text.Length)
            {
                char c = text[i];
                char next = i + 1 < text.Length ? text[i + 1] : '\0';
                if (c == '/' && next == '/')
                {
                    while (i < text.Length && text[i] != '\n')
                    {
                        result.Append(' ');
                        i += 1;
                    }
                }
                else if (c == '/' && next == '*')
                {
                    result.Append("  ");
                    i += 2;
                    while (i < text.Length && !(text[i] == '*' && i + 1 < text.Length && text[i + 1] == '/'))
                    {
                        result.Append(text[i] == '\n' ? '\n' : ' ');
                        i += 1;
                    }
                    if (i < text.Length)
                    {
                        result.Append("  ");
                        i += 2;
                    }
                }
                else if (c == '@' && next == '"')
                {
                    result.Append("  ");
                    i += 2;
                    while (i < text.Length)
                    {
                        if (text[i] == '"' && i + 1 < text.Length && text[i + 1] == '"')
                        {
                            result.Append("  ");
                            i += 2;
                            continue;
                        }
                        if (text[i] == '"') break;
                        result.Append(text[i] == '\n' ? '\n' : ' ');
                        i += 1;
                    }
                    if (i < text.Length)
                    {
                        result.Append(' ');
                        i += 1;
                    }
                }
                else if (c == '"' || c == '\'')
                {
                    char quote = c;
                    result.Append(' ');
                    i += 1;
                    while (i < text.Length && text[i] != quote && text[i] != '\n')
                    {
                        if (text[i] == '\\' && i + 1 < text.Length)
                        {
                            result.Append("  ");
                            i += 2;
                            continue;
                        }
                        result.Append(' ');
                        i += 1;
                    }
                    if (i < text.Length && text[i] == quote)
                    {
                        result.Append(' ');
                        i += 1;
                    }
                }
                else
                {
                    result.Append(c);
                    i += 1;
                }
            }
            return result.ToString();
        }
    }
}
