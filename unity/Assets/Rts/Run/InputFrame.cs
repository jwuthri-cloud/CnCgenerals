// The mouse and the keys of one frame (docs/unity/unity-layer.md, 7.2 and 7.4). The display driver
// (Rts.Game.InputReader) fills it from the Input System, or a test writes the fields. Every conversion is here, so
// that it runs in CI: Unity screen pixels to client units (7.2), and the Input System's scroll to browser wheel
// pixels (src/render/match/camera.ts: 100 wheel pixels per notch, positive = zoom out).
using System;
using Rts.Sim;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    /// One mouse button in one frame, as the Input System reports it.
    public sealed class InputButton
    {
        public bool held;      // ButtonControl.isPressed when the frame was read
        public bool pressed;   // ButtonControl.wasPressedThisFrame: a press started since the last frame
        public bool released;  // ButtonControl.wasReleasedThisFrame: a press ended since the last frame

        public void Clear()
        {
            held = false;
            pressed = false;
            released = false;
        }
    }

    /// The mouse and keys of one frame. One object, reused: Clear() then fill. Tests write the fields.
    public sealed class InputFrame
    {
        /// The screen is always this many client units high (unity-layer.md 7.2). The one client-height constant.
        public const double CLIENT_HEIGHT = 1080;
        /// Most entries of keysHeld and keysPressed.
        public const int KEY_CAPACITY = 128;

        public bool focused;         // the game window has the focus (Application.isFocused)
        public bool fullScreen;      // the window is in full screen (Screen.fullScreen)
        public bool edgeScroll;      // the screen edge pans the camera (the setting GameSettings.edgeScroll), in a window too
        public double clientWidth;   // client units; 0 = unknown (a minimised window, or no SetScreen)
        public double clientHeight;  // CLIENT_HEIGHT, or 0 with clientWidth
        public bool pointerInside;   // a mouse exists and its position is inside the camera's pixel rectangle
        public double pointerX;      // client units from the left edge; may lie outside the screen while a button is held
        public double pointerY;      // client units from the top edge, y down
        public readonly InputButton left = new InputButton();
        public readonly InputButton right = new InputButton();
        public readonly InputButton middle = new InputButton();
        /// Wheel movement of this frame in browser wheel pixels: MatchCamera.WHEEL_TICK_PIXELS per notch;
        /// positive = the wheel turned toward the user = the camera moves away from the ground (zoom out).
        public double wheelPixels;
        public bool shift;           // either Shift key held now
        public bool ctrl;            // either Ctrl key held now
        public bool alt;             // either Alt (Option) key held now
        public bool meta;            // either Cmd (macOS) or Windows key held now
        /// KeyboardEvent.code names of the keys held now, in the order of the reader's table.
        public readonly string[] keysHeld = new string[KEY_CAPACITY];
        public int keysHeldCount;
        /// KeyboardEvent.code names of the keys whose press started this frame, in the order of the reader's table.
        public readonly string[] keysPressed = new string[KEY_CAPACITY];
        public int keysPressedCount;

        // The camera's size in pixels from the last SetScreen, for SetPointerFromScreen.
        private bool screenSet;
        private double screenPixelWidth;
        private double screenPixelHeight;

        /// pixelWidth * CLIENT_HEIGHT / pixelHeight, in this order. Throws unless both are finite and > 0.
        public static double ClientWidthOf(double pixelWidth, double pixelHeight)
        {
            if (!IsFinite(pixelWidth) || !IsFinite(pixelHeight) || !(pixelWidth > 0) || !(pixelHeight > 0))
            {
                throw new SimException("input: a screen size needs a finite width and height above 0, got " + pixelWidth + " x " + pixelHeight);
            }
            return pixelWidth * CLIENT_HEIGHT / pixelHeight;
        }

        /// Everything to false, 0 and empty; the screen size is unset until SetScreen.
        public void Clear()
        {
            focused = false;
            fullScreen = false;
            edgeScroll = false;
            clientWidth = 0;
            clientHeight = 0;
            pointerInside = false;
            pointerX = 0;
            pointerY = 0;
            left.Clear();
            right.Clear();
            middle.Clear();
            wheelPixels = 0;
            shift = false;
            ctrl = false;
            alt = false;
            meta = false;
            for (int i = 0; i < keysHeldCount; i++) keysHeld[i] = null;
            keysHeldCount = 0;
            for (int i = 0; i < keysPressedCount; i++) keysPressed[i] = null;
            keysPressedCount = 0;
            screenSet = false;
            screenPixelWidth = 0;
            screenPixelHeight = 0;
        }

        /// From the camera's size in pixels. Throws when a size is not finite or is negative.
        /// Both sizes above 0: clientWidth = ClientWidthOf(pixelWidth, pixelHeight), clientHeight = CLIENT_HEIGHT.
        /// A size of 0 (a minimised window): clientWidth = clientHeight = 0.
        public void SetScreen(double pixelWidth, double pixelHeight)
        {
            if (!IsFinite(pixelWidth) || !IsFinite(pixelHeight) || pixelWidth < 0 || pixelHeight < 0)
            {
                throw new SimException("input: a screen size must be finite and not negative, got " + pixelWidth + " x " + pixelHeight);
            }
            screenSet = true;
            screenPixelWidth = pixelWidth;
            screenPixelHeight = pixelHeight;
            if (pixelWidth > 0 && pixelHeight > 0)
            {
                clientWidth = ClientWidthOf(pixelWidth, pixelHeight);
                clientHeight = CLIENT_HEIGHT;
            }
            else
            {
                clientWidth = 0;
                clientHeight = 0;
            }
        }

        /// From a Unity screen position (pixels, origin at the bottom left). Throws before SetScreen, or when a value
        /// is not finite. pointerX = px * CLIENT_HEIGHT / pixelHeight; pointerY = (pixelHeight - py) * CLIENT_HEIGHT /
        /// pixelHeight; pointerInside = px and py inside [0, size]. The far edges count as inside: Unity puts the
        /// top-right corner of the window at (Screen.width, Screen.height). The top row then gives pointerY = 0, so
        /// the edge pan up still fires. With a size of 0: 0, 0 and outside.
        public void SetPointerFromScreen(double px, double py)
        {
            if (!screenSet) throw new SimException("input: SetPointerFromScreen needs SetScreen first");
            if (!IsFinite(px) || !IsFinite(py))
            {
                throw new SimException("input: a pointer position must be finite, got " + px + ", " + py);
            }
            if (!(screenPixelWidth > 0 && screenPixelHeight > 0))
            {
                pointerX = 0;
                pointerY = 0;
                pointerInside = false;
                return;
            }
            pointerX = px * CLIENT_HEIGHT / screenPixelHeight;
            pointerY = (screenPixelHeight - py) * CLIENT_HEIGHT / screenPixelHeight;
            pointerInside = px >= 0 && px <= screenPixelWidth && py >= 0 && py <= screenPixelHeight;
        }

        /// From the Input System's Mouse.scroll y of this frame (the default uniform range: 1 per notch, positive =
        /// the wheel turned away from the user). Throws when scrollY is not finite. 0 and -0 give +0.
        public void SetWheelFromScroll(double scrollY)
        {
            if (!IsFinite(scrollY)) throw new SimException("input: a scroll value must be finite, got " + scrollY);
            wheelPixels = scrollY == 0 ? 0 : -scrollY * MatchCamera.WHEEL_TICK_PIXELS;
        }

        /// Appends a code. Throws on null or "", and when KEY_CAPACITY codes are already in the list.
        public void AddKeyHeld(string code)
        {
            CheckCode(code, keysHeldCount, "held");
            keysHeld[keysHeldCount] = code;
            keysHeldCount++;
        }

        /// Appends a code. Throws on null or "", and when KEY_CAPACITY codes are already in the list.
        public void AddKeyPressed(string code)
        {
            CheckCode(code, keysPressedCount, "pressed");
            keysPressed[keysPressedCount] = code;
            keysPressedCount++;
        }

        /// Whether keysHeld[0 .. keysHeldCount) holds the code (ordinal compare).
        public bool IsHeld(string code)
        {
            for (int i = 0; i < keysHeldCount; i++)
            {
                if (string.Equals(keysHeld[i], code, StringComparison.Ordinal)) return true;
            }
            return false;
        }

        private static void CheckCode(string code, int count, string list)
        {
            if (string.IsNullOrEmpty(code)) throw new SimException("input: a key code must not be null or empty");
            if (count >= KEY_CAPACITY)
            {
                throw new SimException("input: the list of " + list + " keys is full (" + KEY_CAPACITY + " codes); cannot add " + code);
            }
        }
    }
}
