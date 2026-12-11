// Types of the uGUI package (com.unity.ugui 2.0, the version of Unity 6.3) that the Unity-side code uses:
// the namespaces UnityEngine.UI and UnityEngine.EventSystems. Canvas, Font and the text enums live in the
// namespace UnityEngine and are in UnityEngine.Modules.cs. Declarations for the CI compile check only.
// The interfaces of the real classes (ICanvasElement, IClippable, IMaskable, IMaterialModifier, ILayoutElement and
// others) are left out: the code does not use them.
namespace UnityEngine.EventSystems
{
    // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.EventSystems.UIBehaviour.html
    // ("public abstract class UIBehaviour : MonoBehaviour")
    public abstract class UIBehaviour : MonoBehaviour
    {
    }
}

namespace UnityEngine.UI
{
    // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.Graphic.html
    // ("public abstract class Graphic : UIBehaviour, ICanvasElement")
    public abstract class Graphic : UnityEngine.EventSystems.UIBehaviour
    {
        public virtual Color color { get => throw null; set => throw null; }
        public virtual bool raycastTarget { get => throw null; set => throw null; }
    }

    // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.MaskableGraphic.html
    // ("public abstract class MaskableGraphic : Graphic, ICanvasElement, IClippable, IMaskable, IMaterialModifier")
    public abstract class MaskableGraphic : Graphic
    {
    }

    // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.Image.html
    // Members: .../UnityEngine.UI.Image.html#UnityEngine_UI_Image_sprite, _type, _fillMethod, _fillOrigin,
    // _fillClockwise, _fillAmount; the nested enums Type, FillMethod and Origin360.
    public class Image : MaskableGraphic
    {
        public Sprite sprite { get => throw null; set => throw null; }
        public Type type { get => throw null; set => throw null; }
        public FillMethod fillMethod { get => throw null; set => throw null; }
        public int fillOrigin { get => throw null; set => throw null; }
        public bool fillClockwise { get => throw null; set => throw null; }
        public float fillAmount { get => throw null; set => throw null; }

        public enum Type
        {
            Simple,
            Sliced,
            Tiled,
            Filled,
        }

        public enum FillMethod
        {
            Horizontal,
            Vertical,
            Radial90,
            Radial180,
            Radial360,
        }

        public enum Origin360
        {
            Bottom,
            Right,
            Top,
            Left,
        }
    }

    // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.Text.html
    public class Text : MaskableGraphic
    {
        public Font font { get => throw null; set => throw null; }
        public virtual string text { get => throw null; set => throw null; }
        public int fontSize { get => throw null; set => throw null; }
        public FontStyle fontStyle { get => throw null; set => throw null; }
        public TextAnchor alignment { get => throw null; set => throw null; }
        public HorizontalWrapMode horizontalOverflow { get => throw null; set => throw null; }
        public VerticalWrapMode verticalOverflow { get => throw null; set => throw null; }
        public bool supportRichText { get => throw null; set => throw null; }
    }

    // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.RawImage.html
    public class RawImage : MaskableGraphic
    {
        public Texture texture { get => throw null; set => throw null; }
        public Rect uvRect { get => throw null; set => throw null; }
    }

    // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.CanvasScaler.html
    // ("public class CanvasScaler : UIBehaviour")
    public class CanvasScaler : UnityEngine.EventSystems.UIBehaviour
    {
        public ScaleMode uiScaleMode { get => throw null; set => throw null; }
        public Vector2 referenceResolution { get => throw null; set => throw null; }
        public ScreenMatchMode screenMatchMode { get => throw null; set => throw null; }
        public float matchWidthOrHeight { get => throw null; set => throw null; }

        // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.CanvasScaler.ScaleMode.html
        public enum ScaleMode
        {
            ScaleWithScreenSize,
        }

        // https://docs.unity3d.com/Packages/com.unity.ugui@2.0/api/UnityEngine.UI.CanvasScaler.ScreenMatchMode.html
        public enum ScreenMatchMode
        {
            MatchWidthOrHeight,
        }
    }
}
