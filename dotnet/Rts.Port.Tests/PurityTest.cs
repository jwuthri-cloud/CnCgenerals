// The source files of Rts.Core may not use floating point, clocks, random sources of the platform, files,
// threads or the engine (docs/unity/port-conventions.md, section 4.3). This test reads the files as text.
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

        private static readonly string[] BANNED =
        {
            PATTERN_FLOAT, PATTERN_DOUBLE, @"\bdecimal\b", PATTERN_MATH, @"\bMathF\b",
            @"\bSystem\s*\.\s*Random\b", @"\bDateTime\b", @"\bStopwatch\b", @"\bGuid\b", @"\bEnvironment\b",
            @"\bGetHashCode\b", @"\bSystem\s*\.\s*IO\b", @"\bSystem\s*\.\s*Threading\b", @"\bSystem\s*\.\s*Linq\b",
            @"\bUnityEngine\b", @"\bUnityEditor\b", @"\bdynamic\b", @"\bunsafe\b", @"\bstackalloc\b", @"\bParallel\b",
            @">>>",
        };

        public static void Run(string root, Report report)
        {
            string folder = Path.Combine(root, "unity", "Assets", "Rts", "Core");
            string[] files = Directory.GetFiles(folder, "*.cs", SearchOption.AllDirectories);
            Array.Sort(files, StringComparer.Ordinal);
            report.Note(files.Length + " source files under unity/Assets/Rts/Core");
            foreach (string file in files)
            {
                string code = StripCommentsAndStrings(File.ReadAllText(file));
                string relative = file.Substring(root.Length).TrimStart(Path.DirectorySeparatorChar);
                bool clean = true;
                // The play layer may use real numbers (docs/unity/port-conventions.md, section 12); JsNumber.cs wraps System.Math for it.
                bool play = relative.Replace('\\', '/').Contains("/Core/Play/");
                bool jsNumber = play && relative.EndsWith("JsNumber.cs", StringComparison.Ordinal);
                foreach (string pattern in BANNED)
                {
                    if (play && (pattern == PATTERN_FLOAT || pattern == PATTERN_DOUBLE)) continue;
                    if (jsNumber && pattern == PATTERN_MATH) continue;
                    Match match = Regex.Match(code, pattern);
                    if (!match.Success) continue;
                    clean = false;
                    report.Fail(relative, "banned word \"" + match.Value + "\" at line " + LineOf(code, match.Index));
                }
                if (clean) report.Pass();
            }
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
