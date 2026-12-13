// Polls the mouse and the keyboard of the Input System into an Rts.Run.InputFrame, once per frame
// (docs/unity/unity-layer.md, sections 7.3 and 7.4: no callbacks, no input actions asset).
// It only copies values. The scale to client units and to wheel pixels is done by InputFrame in Rts.Run.
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.Controls;
using Rts.Run;

namespace Rts.Game
{
    public sealed class InputReader
    {
        private int scrollsLogged;

        /// The keys that the reader copies, with the browser's KeyboardEvent.code of each, in the order of the frame's lists.
        /// Only canonical Key names: the aliases (AltGr, LeftApple, LeftCommand, LeftWindows, RightApple,
        /// RightCommand, RightWindows) share a value with another name. Left out on purpose: None (the indexer
        /// throws on it), OEM1 to OEM5 (no fixed code), F13 to F24 and the media keys.
        private static readonly (Key key, string code)[] KEYS =
        {
            (Key.A, "KeyA"), (Key.B, "KeyB"), (Key.C, "KeyC"), (Key.D, "KeyD"), (Key.E, "KeyE"),
            (Key.F, "KeyF"), (Key.G, "KeyG"), (Key.H, "KeyH"), (Key.I, "KeyI"), (Key.J, "KeyJ"),
            (Key.K, "KeyK"), (Key.L, "KeyL"), (Key.M, "KeyM"), (Key.N, "KeyN"), (Key.O, "KeyO"),
            (Key.P, "KeyP"), (Key.Q, "KeyQ"), (Key.R, "KeyR"), (Key.S, "KeyS"), (Key.T, "KeyT"),
            (Key.U, "KeyU"), (Key.V, "KeyV"), (Key.W, "KeyW"), (Key.X, "KeyX"), (Key.Y, "KeyY"),
            (Key.Z, "KeyZ"),
            (Key.Digit0, "Digit0"), (Key.Digit1, "Digit1"), (Key.Digit2, "Digit2"), (Key.Digit3, "Digit3"),
            (Key.Digit4, "Digit4"), (Key.Digit5, "Digit5"), (Key.Digit6, "Digit6"), (Key.Digit7, "Digit7"),
            (Key.Digit8, "Digit8"), (Key.Digit9, "Digit9"),
            (Key.Space, "Space"), (Key.Enter, "Enter"), (Key.Tab, "Tab"), (Key.Escape, "Escape"),
            (Key.Backspace, "Backspace"),
            (Key.Backquote, "Backquote"), (Key.Quote, "Quote"), (Key.Semicolon, "Semicolon"), (Key.Comma, "Comma"),
            (Key.Period, "Period"), (Key.Slash, "Slash"), (Key.Backslash, "Backslash"),
            (Key.LeftBracket, "BracketLeft"), (Key.RightBracket, "BracketRight"), (Key.Minus, "Minus"),
            (Key.Equals, "Equal"),
            (Key.LeftArrow, "ArrowLeft"), (Key.RightArrow, "ArrowRight"), (Key.UpArrow, "ArrowUp"),
            (Key.DownArrow, "ArrowDown"),
            (Key.LeftShift, "ShiftLeft"), (Key.RightShift, "ShiftRight"),
            (Key.LeftCtrl, "ControlLeft"), (Key.RightCtrl, "ControlRight"),
            (Key.LeftAlt, "AltLeft"), (Key.RightAlt, "AltRight"),
            (Key.LeftMeta, "MetaLeft"), (Key.RightMeta, "MetaRight"), (Key.ContextMenu, "ContextMenu"),
            (Key.PageUp, "PageUp"), (Key.PageDown, "PageDown"), (Key.Home, "Home"), (Key.End, "End"),
            (Key.Insert, "Insert"), (Key.Delete, "Delete"),
            (Key.CapsLock, "CapsLock"), (Key.NumLock, "NumLock"), (Key.ScrollLock, "ScrollLock"),
            (Key.PrintScreen, "PrintScreen"), (Key.Pause, "Pause"),
            (Key.Numpad0, "Numpad0"), (Key.Numpad1, "Numpad1"), (Key.Numpad2, "Numpad2"), (Key.Numpad3, "Numpad3"),
            (Key.Numpad4, "Numpad4"), (Key.Numpad5, "Numpad5"), (Key.Numpad6, "Numpad6"), (Key.Numpad7, "Numpad7"),
            (Key.Numpad8, "Numpad8"), (Key.Numpad9, "Numpad9"),
            (Key.NumpadEnter, "NumpadEnter"), (Key.NumpadDivide, "NumpadDivide"),
            (Key.NumpadMultiply, "NumpadMultiply"), (Key.NumpadEquals, "NumpadEqual"),
            (Key.NumpadPlus, "NumpadAdd"), (Key.NumpadMinus, "NumpadSubtract"), (Key.NumpadPeriod, "NumpadDecimal"),
            (Key.F1, "F1"), (Key.F2, "F2"), (Key.F3, "F3"), (Key.F4, "F4"), (Key.F5, "F5"), (Key.F6, "F6"),
            (Key.F7, "F7"), (Key.F8, "F8"), (Key.F9, "F9"), (Key.F10, "F10"), (Key.F11, "F11"), (Key.F12, "F12"),
        };

        /// Clears the frame and fills it from the devices that exist now. A missing mouse or keyboard leaves its
        /// fields empty: batch mode may have no devices. `camera` is the match camera: its size in pixels defines
        /// the client units. Call it in MatchBoot.Update before MatchApp.Frame.
        public void Read(InputFrame frame, Camera camera)
        {
            if (frame == null) throw new System.InvalidOperationException("InputReader.Read: the input frame is null; MatchBoot makes one at start");
            if (camera == null) throw new System.InvalidOperationException("InputReader.Read: the camera is null; pass the match camera");

            frame.Clear();
            frame.focused = Application.isFocused;
            frame.fullScreen = Screen.fullScreen;
            frame.edgeScroll = GameSettings.edgeScroll;
            frame.SetScreen(camera.pixelWidth, camera.pixelHeight);

            Mouse mouse = Mouse.current;
            if (mouse != null)
            {
                Vector2 position = mouse.position.ReadValue();
                frame.SetPointerFromScreen(position.x, position.y);
                Copy(mouse.leftButton, frame.left);
                Copy(mouse.rightButton, frame.right);
                Copy(mouse.middleButton, frame.middle);
                float scrollY = mouse.scroll.ReadValue().y;
                // The first scroll values of a run go to the log: their size on a Mac trackpad or Magic Mouse is not
                // documented (open-risks.md item 22), and the log lets a person report it.
                if (scrollY != 0 && scrollsLogged < 5)
                {
                    scrollsLogged++;
                    Debug.Log("InputReader: scroll y " + scrollY.ToString("R", System.Globalization.CultureInfo.InvariantCulture) + " (frame " + Time.frameCount + ")");
                }
                frame.SetWheelFromScroll(scrollY);
            }

            Keyboard keyboard = Keyboard.current;
            if (keyboard != null)
            {
                frame.shift = keyboard.shiftKey.isPressed;
                frame.ctrl = keyboard.ctrlKey.isPressed;
                frame.alt = keyboard.altKey.isPressed;
                frame.meta = keyboard.leftMetaKey.isPressed || keyboard.rightMetaKey.isPressed;
                for (int i = 0; i < KEYS.Length; i++)
                {
                    KeyControl control = keyboard[KEYS[i].key];
                    if (control.isPressed) frame.AddKeyHeld(KEYS[i].code);
                    if (control.wasPressedThisFrame) frame.AddKeyPressed(KEYS[i].code);
                }
            }
        }

        /// The three flags of one button. They are read every frame from the first one on: the ButtonControl page
        /// says that only the first reads may miss very fast inputs.
        private static void Copy(ButtonControl control, InputButton button)
        {
            button.held = control.isPressed;
            button.pressed = control.wasPressedThisFrame;
            button.released = control.wasReleasedThisFrame;
        }
    }
}
