// Types of the Input System package (com.unity.inputsystem 1.20) that the Unity-side code uses. Declarations for
// the CI compile check only. The interfaces of the real classes (IInputStateCallbackReceiver, ITextInputReceiver)
// are left out: the code does not use them. Each property with "protected set" on its page keeps that setter.
namespace UnityEngine.InputSystem
{
    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.InputControl.html
    public abstract class InputControl
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.InputControl-1.html
    public abstract class InputControl<TValue> : InputControl where TValue : struct
    {
        public TValue ReadValue() => throw null;
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.InputDevice.html
    public class InputDevice : InputControl
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Pointer.html
    public class Pointer : InputDevice
    {
        public UnityEngine.InputSystem.Controls.Vector2Control position { get => throw null; protected set => throw null; }
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Mouse.html
    public class Mouse : Pointer
    {
        public static Mouse current => throw null;
        public UnityEngine.InputSystem.Controls.ButtonControl leftButton { get => throw null; protected set => throw null; }
        public UnityEngine.InputSystem.Controls.ButtonControl rightButton { get => throw null; protected set => throw null; }
        public UnityEngine.InputSystem.Controls.ButtonControl middleButton { get => throw null; protected set => throw null; }
        public UnityEngine.InputSystem.Controls.DeltaControl scroll { get => throw null; protected set => throw null; }
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Keyboard.html
    public class Keyboard : InputDevice
    {
        public static Keyboard current => throw null;
        public UnityEngine.InputSystem.Controls.KeyControl this[Key key] => throw null;
        public UnityEngine.InputSystem.Controls.ButtonControl shiftKey { get => throw null; protected set => throw null; }
        public UnityEngine.InputSystem.Controls.ButtonControl ctrlKey { get => throw null; protected set => throw null; }
        public UnityEngine.InputSystem.Controls.ButtonControl altKey { get => throw null; protected set => throw null; }
        public UnityEngine.InputSystem.Controls.KeyControl leftMetaKey => throw null;
        public UnityEngine.InputSystem.Controls.KeyControl rightMetaKey => throw null;
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Key.html
    // Only the names that the code uses. The page gives no values, so none are declared. Equals is a real member:
    // as an enum field it hides object.Equals.
    public enum Key
    {
        Space,
        Enter,
        Tab,
        Backquote,
        Quote,
        Semicolon,
        Comma,
        Period,
        Slash,
        Backslash,
        LeftBracket,
        RightBracket,
        Minus,
        Equals,
        A,
        B,
        C,
        D,
        E,
        F,
        G,
        H,
        I,
        J,
        K,
        L,
        M,
        N,
        O,
        P,
        Q,
        R,
        S,
        T,
        U,
        V,
        W,
        X,
        Y,
        Z,
        Digit1,
        Digit2,
        Digit3,
        Digit4,
        Digit5,
        Digit6,
        Digit7,
        Digit8,
        Digit9,
        Digit0,
        LeftShift,
        RightShift,
        LeftAlt,
        RightAlt,
        LeftCtrl,
        RightCtrl,
        LeftMeta,
        RightMeta,
        ContextMenu,
        Escape,
        LeftArrow,
        RightArrow,
        UpArrow,
        DownArrow,
        Backspace,
        PageDown,
        PageUp,
        Home,
        End,
        Insert,
        Delete,
        CapsLock,
        NumLock,
        PrintScreen,
        ScrollLock,
        Pause,
        NumpadEnter,
        NumpadDivide,
        NumpadMultiply,
        NumpadPlus,
        NumpadMinus,
        NumpadPeriod,
        NumpadEquals,
        Numpad0,
        Numpad1,
        Numpad2,
        Numpad3,
        Numpad4,
        Numpad5,
        Numpad6,
        Numpad7,
        Numpad8,
        Numpad9,
        F1,
        F2,
        F3,
        F4,
        F5,
        F6,
        F7,
        F8,
        F9,
        F10,
        F11,
        F12,
    }
}

namespace UnityEngine.InputSystem.Controls
{
    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Controls.AxisControl.html
    public class AxisControl : InputControl<float>
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Controls.ButtonControl.html
    public class ButtonControl : AxisControl
    {
        public bool isPressed => throw null;
        public bool wasPressedThisFrame => throw null;
        public bool wasReleasedThisFrame => throw null;
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Controls.KeyControl.html
    public class KeyControl : ButtonControl
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Controls.Vector2Control.html
    public class Vector2Control : InputControl<Vector2>
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.inputsystem@1.20/api/UnityEngine.InputSystem.Controls.DeltaControl.html
    public class DeltaControl : Vector2Control
    {
    }
}
