// Rts/Superweapons/Play preview: a new empty scene with a MatchBoot and a SuperweaponPreview, then play mode. The four
// superweapon animations then play one after another, in a loop, on the match map with the game camera (visual only).
// The contact sheets come from the play-mode test Rts.Tests.Play.SuperweaponCaptureTests (docs/art/superweapons/README.md).
using Rts.Game;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Rts.Editor
{
    public static class SuperweaponMenu
    {
        [MenuItem("Rts/Superweapons/Play preview")]
        public static void PlayPreview()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            GameObject preview = new GameObject("Superweapon preview");
            preview.AddComponent<MatchBoot>();
            preview.AddComponent<SuperweaponPreview>();
            EditorApplication.EnterPlaymode();
        }
    }
}
