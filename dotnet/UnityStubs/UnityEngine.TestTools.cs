// Types of the Unity Test Framework package (com.unity.test-framework 1.6) that the play-mode tests use.
// Declarations for the CI compile check only.
using System;

namespace UnityEngine.TestTools
{
    // https://docs.unity3d.com/Packages/com.unity.test-framework@1.6/api/UnityEngine.TestTools.UnityTestAttribute.html
    // ("public class UnityTestAttribute : CombiningStrategyAttribute, IImplyFixture, ISimpleTestBuilder, ITestBuilder,
    // IApplyToTest"). The base CombiningStrategyAttribute of NUnit and the interfaces are left out: the code does not
    // use them, and the base is not in the NUnit reference that NUnit.Framework.cs follows.
    [AttributeUsage(AttributeTargets.Method)]
    public class UnityTestAttribute : Attribute
    {
        public UnityTestAttribute() => throw null;
    }

    // https://docs.unity3d.com/Packages/com.unity.test-framework@1.6/api/UnityEngine.TestTools.UnityTearDownAttribute.html
    // ("public class UnityTearDownAttribute : NUnitAttribute"; the page lists no constructor). The method returns
    // IEnumerator.
    [AttributeUsage(AttributeTargets.Method)]
    public class UnityTearDownAttribute : NUnit.Framework.NUnitAttribute
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.test-framework@1.6/api/UnityEngine.TestTools.LogAssert.html
    // ("public static class LogAssert"; "public static bool ignoreFailingMessages { get; set; }").
    public static class LogAssert
    {
        public static bool ignoreFailingMessages { get => throw null; set => throw null; }
    }
}
