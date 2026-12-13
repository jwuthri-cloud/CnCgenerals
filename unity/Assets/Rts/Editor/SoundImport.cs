// Import settings of the game's sounds (docs/audio/sound-shortlist.md), set here instead of by hand in each .meta:
// Vorbis; mono for every effect (3D sound needs mono); music streams; loops and long clips stay compressed in memory;
// short effects decompress on load so a shot starts with no decode cost.
using UnityEditor;
using UnityEngine;

namespace Rts.Editor
{
    public sealed class SoundImport : AssetPostprocessor
    {
        public const string FOLDER = "Assets/Rts/Audio/";

        private void OnPreprocessAudio()
        {
            if (!assetPath.StartsWith(FOLDER)) return;
            AudioImporter importer = (AudioImporter)assetImporter;
            bool music = assetPath.Contains("/Music/");
            bool long_ = music || assetPath.Contains("/Wind/") || assetPath.Contains("/ExplodeLarge/");
            importer.forceToMono = !music;
            importer.loadInBackground = music;
            AudioImporterSampleSettings settings = importer.defaultSampleSettings;
            settings.compressionFormat = AudioCompressionFormat.Vorbis;
            settings.quality = music ? 0.5f : 0.7f;
            settings.loadType = music ? AudioClipLoadType.Streaming : long_ ? AudioClipLoadType.CompressedInMemory : AudioClipLoadType.DecompressOnLoad;
            importer.defaultSampleSettings = settings;
        }
    }
}
