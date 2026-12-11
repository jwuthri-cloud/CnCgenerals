// Value types of UnityEngine that the Unity-side code uses. Declarations for the CI compile check only.
// Unity 6.3 also has overloads with "in" parameters (for example Vector3.Min(in Vector3, in Vector3)); a call
// without "in" picks the by-value overload, so only that one is declared.
using System;

namespace UnityEngine
{
    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/vector4
    // Only the constructor is used (the border of Sprite.Create).
    public struct Vector4
    {
        public float x;
        public float y;
        public float z;
        public float w;

        // .../unityengine/vector4/ctor
        public Vector4(float x, float y, float z, float w)
        {
            this.x = x;
            this.y = y;
            this.z = z;
            this.w = w;
        }
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/vector2
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Math/Vector2.cs
    public struct Vector2 : IEquatable<Vector2>, IFormattable
    {
        // .../unityengine/vector2/x, .../vector2/y (fields)
        public float x;
        public float y;

        // .../unityengine/vector2/ctor
        public Vector2(float x, float y)
        {
            this.x = x;
            this.y = y;
        }

        public bool Equals(Vector2 other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/vector3
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Math/Vector3.cs
    public struct Vector3 : IEquatable<Vector3>, IFormattable
    {
        public float x;
        public float y;
        public float z;

        public Vector3(float x, float y, float z)
        {
            this.x = x;
            this.y = y;
            this.z = z;
        }

        public static Vector3 zero => throw null;
        public static Vector3 up => throw null;
        public float magnitude => throw null;
        public Vector3 normalized => throw null;

        public static Vector3 Min(Vector3 lhs, Vector3 rhs) => throw null;
        public static Vector3 Max(Vector3 lhs, Vector3 rhs) => throw null;

        public static Vector3 operator +(Vector3 a, Vector3 b) => throw null;
        public static Vector3 operator -(Vector3 a, Vector3 b) => throw null;

        public bool Equals(Vector3 other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/quaternion
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Math/Quaternion.cs
    public struct Quaternion : IEquatable<Quaternion>, IFormattable
    {
        // .../unityengine/quaternion/ctor
        public Quaternion(float x, float y, float z, float w) => throw null;

        public static Quaternion identity => throw null;

        // .../unityengine/quaternion/euler
        public static Quaternion Euler(float x, float y, float z) => throw null;

        // .../unityengine/quaternion/angleaxis (the by-value overload)
        public static Quaternion AngleAxis(float angle, Vector3 axis) => throw null;

        // .../unityengine/quaternion/op-multiply (the page does not state the order of the product)
        public static Quaternion operator *(Quaternion lhs, Quaternion rhs) => throw null;

        // .../unityengine/quaternion/lookrotation (no default value for upwards on the page)
        public static Quaternion LookRotation(Vector3 forward, Vector3 upwards) => throw null;

        public bool Equals(Quaternion other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/matrix4x4
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Math/Matrix4x4.cs
    public struct Matrix4x4 : IEquatable<Matrix4x4>, IFormattable
    {
        public Vector3 MultiplyPoint3x4(Vector3 point) => throw null;

        public bool Equals(Matrix4x4 other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/color
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Math/Color.cs
    public struct Color : IEquatable<Color>, IFormattable
    {
        public float r;
        public float g;
        public float b;
        public float a;

        public Color(float r, float g, float b)
        {
            this.r = r;
            this.g = g;
            this.b = b;
            a = 1f;
        }

        // .../unityengine/color/ctor
        public Color(float r, float g, float b, float a)
        {
            this.r = r;
            this.g = g;
            this.b = b;
            this.a = a;
        }

        public static Color operator +(Color a, Color b) => throw null;
        public static Color operator *(Color a, float b) => throw null;

        public bool Equals(Color other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/color32
    // ("public struct Color32 : IEquatable<Color32>, IFormattable"). The fields r, g, b, a are left out: the code
    // does not read them.
    public struct Color32 : IEquatable<Color32>, IFormattable
    {
        // .../unityengine/color32/ctor
        public Color32(byte r, byte g, byte b, byte a) => throw null;

        // .../unityengine/color32/op-implicit ("public static implicit operator Color(Color32 c)")
        public static implicit operator Color(Color32 c) => throw null;

        public bool Equals(Color32 other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/ray ("public struct Ray : IFormattable")
    public struct Ray : IFormattable
    {
        // .../unityengine/ray/direction ("public Vector3 direction { readonly get; set; }")
        public Vector3 direction { readonly get => throw null; set => throw null; }

        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rect
    // Constructor: .../unityengine/rect/ctor, Rect(float x, float y, float width, float height)
    public struct Rect : IEquatable<Rect>, IFormattable
    {
        public Rect(float x, float y, float width, float height) => throw null;

        public bool Equals(Rect other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/bounds
    // Source: https://github.com/Unity-Technologies/UnityCsReference/blob/6000.3/Runtime/Export/Geometry/Bounds.cs
    public struct Bounds : IEquatable<Bounds>, IFormattable
    {
        // .../unityengine/bounds/ctor (the by-value overload)
        public Bounds(Vector3 center, Vector3 size) => throw null;

        public Vector3 size { get => throw null; set => throw null; }

        public bool Equals(Bounds other) => throw null;
        public string ToString(string format, IFormatProvider formatProvider) => throw null;
    }

    // https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/mathf
    public struct Mathf
    {
        // .../unityengine/mathf/max
        public static float Max(float a, float b) => throw null;
    }
}
