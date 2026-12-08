// Makes the folders of an asset path, one level at a time (docs/unity/unity-layer.md, section 2).
// The editor scripts call it before they save an asset under Assets/Rts/Generated/.
using System;
using UnityEditor;

namespace Rts.Editor
{
    public static class AssetFolders
    {
        /// Makes every missing folder of a path that starts with "Assets", for example
        /// "Assets/Rts/Generated/Resources/Rts/Prefabs". Throws when the path is not under Assets
        /// or when a folder cannot be made.
        public static void Ensure(string path)
        {
            if (string.IsNullOrEmpty(path))
            {
                throw new InvalidOperationException("AssetFolders: the folder path is empty.");
            }
            string[] parts = path.Split('/');
            if (parts[0] != "Assets")
            {
                throw new InvalidOperationException("AssetFolders: the folder " + path + " is not under Assets.");
            }
            string current = parts[0];
            for (int i = 1; i < parts.Length; i++)
            {
                if (parts[i].Length == 0)
                {
                    throw new InvalidOperationException("AssetFolders: the folder path " + path + " has an empty name in it.");
                }
                string next = current + "/" + parts[i];
                if (!AssetDatabase.IsValidFolder(next))
                {
                    // CreateFolder gives the GUID of the new folder, or an empty text when it fails.
                    string guid = AssetDatabase.CreateFolder(current, parts[i]);
                    if (string.IsNullOrEmpty(guid) || !AssetDatabase.IsValidFolder(next))
                    {
                        throw new InvalidOperationException("AssetFolders: the folder " + next + " could not be made.");
                    }
                }
                current = next;
            }
        }
    }
}
