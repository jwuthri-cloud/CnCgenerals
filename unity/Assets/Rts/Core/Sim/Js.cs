// Helpers that give the semantics of JavaScript where C# differs
// (docs/unity/port-conventions.md, sections 5 and 6). Written by hand, not ported from a TypeScript file.
using System;
using System.Collections.Generic;

namespace Rts.Sim
{
    /// The exception of the port. TS: throw new Error(text).
    public sealed class SimException : Exception
    {
        public SimException(string message) : base(message) { }
    }

    public static class Js
    {
        // ---- 32-bit arithmetic ----

        /// Math.imul: the low 32 bits of the product, as a signed value.
        public static int Imul(int a, int b)
        {
            return unchecked(a * b);
        }

        /// The signed 32-bit wrap of JavaScript (x | 0).
        public static int ToInt32(long x)
        {
            return unchecked((int)x);
        }

        /// The unsigned 32-bit wrap of JavaScript (x >>> 0).
        public static uint ToUint32(long x)
        {
            return unchecked((uint)x);
        }

        /// Math.clz32: the number of leading zero bits of a 32-bit value.
        public static int Clz32(uint x)
        {
            if (x == 0) return 32;
            int count = 0;
            while ((x & 0x80000000u) == 0)
            {
                x <<= 1;
                count += 1;
            }
            return count;
        }

        public static int Clz32(int x)
        {
            return Clz32(unchecked((uint)x));
        }

        // ---- division ----

        /// Math.floor(a / b) for any signs. C# division cuts toward zero.
        public static long FloorDiv(long a, long b)
        {
            if (b == 0) throw new SimException("FloorDiv: division by zero");
            long quotient = a / b;
            if (a % b != 0 && ((a < 0) != (b < 0))) quotient -= 1;
            return quotient;
        }

        public static int FloorDiv(int a, int b)
        {
            if (b == 0) throw new SimException("FloorDiv: division by zero");
            int quotient = a / b;
            if (a % b != 0 && ((a < 0) != (b < 0))) quotient -= 1;
            return quotient;
        }

        // ---- Math.abs, Math.min, Math.max ----

        public static int Abs(int x)
        {
            return x < 0 ? -x : x;
        }

        public static long Abs(long x)
        {
            return x < 0 ? -x : x;
        }

        public static int Min(int a, int b)
        {
            return a < b ? a : b;
        }

        public static long Min(long a, long b)
        {
            return a < b ? a : b;
        }

        public static int Max(int a, int b)
        {
            return a > b ? a : b;
        }

        public static long Max(long a, long b)
        {
            return a > b ? a : b;
        }

        /// The result of a comparator that JavaScript writes as a - b: -1, 0 or 1.
        public static int Compare(long a, long b)
        {
            return a < b ? -1 : (a > b ? 1 : 0);
        }

        // ---- sorting: JavaScript's sort is stable ----

        public static void StableSort<T>(T[] array, Comparison<T> compare)
        {
            if (array.Length < 2) return;
            T[] buffer = new T[array.Length];
            MergeSort(array, buffer, 0, array.Length, compare);
        }

        public static void StableSort<T>(List<T> list, Comparison<T> compare)
        {
            if (list.Count < 2) return;
            T[] array = list.ToArray();
            StableSort(array, compare);
            for (int i = 0; i < array.Length; i++) list[i] = array[i];
        }

        /// array.toSorted(compare): a sorted copy.
        public static List<T> Sorted<T>(IList<T> list, Comparison<T> compare)
        {
            T[] array = new T[list.Count];
            for (int i = 0; i < array.Length; i++) array[i] = list[i];
            StableSort(array, compare);
            return new List<T>(array);
        }

        private static void MergeSort<T>(T[] a, T[] buffer, int from, int to, Comparison<T> compare)
        {
            int length = to - from;
            if (length < 2) return;
            if (length <= 16)
            {
                // Insertion sort: an item moves left only past items that are greater, so equal items keep their order.
                for (int i = from + 1; i < to; i++)
                {
                    T item = a[i];
                    int j = i - 1;
                    while (j >= from && compare(a[j], item) > 0)
                    {
                        a[j + 1] = a[j];
                        j -= 1;
                    }
                    a[j + 1] = item;
                }
                return;
            }
            int middle = from + length / 2;
            MergeSort(a, buffer, from, middle, compare);
            MergeSort(a, buffer, middle, to, compare);
            int left = from;
            int right = middle;
            int k = from;
            while (left < middle && right < to)
            {
                // Take from the right run only when its item is smaller: equal items come from the left run first.
                if (compare(a[right], a[left]) < 0)
                {
                    buffer[k] = a[right];
                    right += 1;
                }
                else
                {
                    buffer[k] = a[left];
                    left += 1;
                }
                k += 1;
            }
            while (left < middle)
            {
                buffer[k] = a[left];
                left += 1;
                k += 1;
            }
            while (right < to)
            {
                buffer[k] = a[right];
                right += 1;
                k += 1;
            }
            for (int i = from; i < to; i++) a[i] = buffer[i];
        }

        // ---- arrays ----

        /// new Int32Array(length).fill(value)
        public static int[] Filled(int length, int value)
        {
            int[] a = new int[length];
            if (value != 0)
            {
                for (int i = 0; i < length; i++) a[i] = value;
            }
            return a;
        }

        /// new Uint8Array(length).fill(value)
        public static byte[] FilledBytes(int length, byte value)
        {
            byte[] a = new byte[length];
            if (value != 0)
            {
                for (int i = 0; i < length; i++) a[i] = value;
            }
            return a;
        }

        /// new Uint16Array(length).fill(value)
        public static ushort[] FilledUshorts(int length, ushort value)
        {
            ushort[] a = new ushort[length];
            if (value != 0)
            {
                for (int i = 0; i < length; i++) a[i] = value;
            }
            return a;
        }

        public static int[] Copy(int[] a)
        {
            int[] copy = new int[a.Length];
            for (int i = 0; i < a.Length; i++) copy[i] = a[i];
            return copy;
        }

        public static byte[] Copy(byte[] a)
        {
            byte[] copy = new byte[a.Length];
            for (int i = 0; i < a.Length; i++) copy[i] = a[i];
            return copy;
        }

        public static ushort[] Copy(ushort[] a)
        {
            ushort[] copy = new ushort[a.Length];
            for (int i = 0; i < a.Length; i++) copy[i] = a[i];
            return copy;
        }

        public static string[] Copy(string[] a)
        {
            string[] copy = new string[a.Length];
            for (int i = 0; i < a.Length; i++) copy[i] = a[i];
            return copy;
        }

        /// array.indexOf(value): the first index, or -1.
        public static int IndexOf(int[] a, int value)
        {
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i] == value) return i;
            }
            return -1;
        }

        public static int IndexOf(List<int> a, int value)
        {
            for (int i = 0; i < a.Count; i++)
            {
                if (a[i] == value) return i;
            }
            return -1;
        }

        public static int IndexOf(byte[] a, int value)
        {
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i] == value) return i;
            }
            return -1;
        }

        public static int IndexOf(ushort[] a, int value)
        {
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i] == value) return i;
            }
            return -1;
        }

        public static int IndexOf(string[] a, string value)
        {
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i] == value) return i;
            }
            return -1;
        }

        public static int IndexOf(List<string> a, string value)
        {
            for (int i = 0; i < a.Count; i++)
            {
                if (a[i] == value) return i;
            }
            return -1;
        }

        /// array.includes(value)
        public static bool Includes(int[] a, int value)
        {
            return IndexOf(a, value) >= 0;
        }

        public static bool Includes(List<int> a, int value)
        {
            return IndexOf(a, value) >= 0;
        }

        public static bool Includes(byte[] a, int value)
        {
            return IndexOf(a, value) >= 0;
        }

        public static bool Includes(ushort[] a, int value)
        {
            return IndexOf(a, value) >= 0;
        }

        public static bool Includes(string[] a, string value)
        {
            return IndexOf(a, value) >= 0;
        }

        public static bool Includes(List<string> a, string value)
        {
            return IndexOf(a, value) >= 0;
        }

        // ---- text ----

        /// atob(text): the bytes of a base64 text. Like JavaScript, it accepts a text without padding.
        public static byte[] Atob(string text)
        {
            System.Text.StringBuilder clean = new System.Text.StringBuilder(text.Length + 3);
            for (int i = 0; i < text.Length; i++)
            {
                char c = text[i];
                if (c == ' ' || c == '\t' || c == '\n' || c == '\f' || c == '\r') continue;
                if (c == '=') break;
                clean.Append(c);
            }
            if (clean.Length % 4 == 1) throw new SimException("Atob: the text is not base64");
            while (clean.Length % 4 != 0) clean.Append('=');
            try
            {
                return Convert.FromBase64String(clean.ToString());
            }
            catch (FormatException)
            {
                throw new SimException("Atob: the text is not base64");
            }
        }
    }
}
