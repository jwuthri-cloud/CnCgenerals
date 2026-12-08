// The NUnit types that the edit-mode and play-mode tests use. Unity's test framework ships its own build of NUnit
// (com.unity.ext.nunit, "based on NUnit version 3.5":
// https://docs.unity3d.com/Packages/com.unity.ext.nunit@2.0/manual/index.html), and that package has no API
// reference. The shapes below follow the NUnit API reference on Microsoft Learn
// (https://learn.microsoft.com/en-us/dotnet/api/nunit.framework, an NUnitLite build of NUnit 3). Declarations for
// the CI compile check only.
using System;

namespace NUnit.Framework
{
    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.nunitattribute
    public abstract class NUnitAttribute : Attribute
    {
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.propertyattribute
    public class PropertyAttribute : NUnitAttribute
    {
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.dataattribute
    public abstract class DataAttribute : NUnitAttribute
    {
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.testfixtureattribute
    [AttributeUsage(AttributeTargets.Class, AllowMultiple = true, Inherited = true)]
    public class TestFixtureAttribute : NUnitAttribute
    {
        public TestFixtureAttribute() => throw null;
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.testattribute
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = false, Inherited = true)]
    public class TestAttribute : NUnitAttribute
    {
        public TestAttribute() => throw null;
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.testcaseattribute
    // Constructors: https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.testcaseattribute.-ctor
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = true, Inherited = false)]
    public class TestCaseAttribute : DataAttribute
    {
        public TestCaseAttribute(params object[] arguments) => throw null;
        public TestCaseAttribute(object arg) => throw null;
        public TestCaseAttribute(object arg1, object arg2) => throw null;
        public TestCaseAttribute(object arg1, object arg2, object arg3) => throw null;
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.setupattribute
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = false, Inherited = true)]
    public class SetUpAttribute : NUnitAttribute
    {
        public SetUpAttribute() => throw null;
    }

    // NUnit 3's one-time set-up attribute. The NUnitLite build on Microsoft Learn predates it, so no page of an
    // allowed source declares it. Unity's manual names it ("equivalent to the NUnit [OneTimeSetUp]"):
    // https://docs.unity3d.com/6000.3/Documentation/Manual/test-framework/reference-unitysetup-and-unityteardown.html
    [AttributeUsage(AttributeTargets.Method, AllowMultiple = false, Inherited = true)]
    public class OneTimeSetUpAttribute : NUnitAttribute
    {
        public OneTimeSetUpAttribute() => throw null;
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.timeoutattribute
    [AttributeUsage(AttributeTargets.Assembly | AttributeTargets.Class | AttributeTargets.Method, AllowMultiple = false, Inherited = false)]
    public class TimeoutAttribute : PropertyAttribute
    {
        public TimeoutAttribute(int timeout) => throw null;
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.categoryattribute
    [AttributeUsage(AttributeTargets.Assembly | AttributeTargets.Class | AttributeTargets.Method, AllowMultiple = true, Inherited = true)]
    public class CategoryAttribute : NUnitAttribute
    {
        public CategoryAttribute(string name) => throw null;
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.explicitattribute
    [AttributeUsage(AttributeTargets.Assembly | AttributeTargets.Class | AttributeTargets.Method, AllowMultiple = false, Inherited = false)]
    public class ExplicitAttribute : NUnitAttribute
    {
        public ExplicitAttribute(string reason) => throw null;
    }

    // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.assert
    public class Assert
    {
        protected Assert() => throw null;

        // https://learn.microsoft.com/en-us/dotnet/api/nunit.framework.assert.fail
        public static void Fail(string message) => throw null;
    }
}
