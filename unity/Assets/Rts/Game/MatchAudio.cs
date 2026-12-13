// The sound of one match: the listener on the match camera, the desert wind (and music, when a clip exists), the cues
// of the play layer (FrameOutput.sounds) and the weapon, impact and explosion cues of FxView, positioned where they
// are drawn. It reads what the views already show; nothing here reaches the simulation.
using System;
using Rts.Run;
using Rts.Sim;
using UnityEngine;

namespace Rts.Game
{
    public sealed class MatchAudio
    {
        private readonly SoundPlayer player;
        private readonly SoundCue[] fireCueOfType;
        private readonly AudioListener listener;
        private readonly AudioSource wind;
        private readonly AudioSource music;

        /// unitTypes: the match's types, for the damage type of each weapon.
        public MatchAudio(SoundPlayer player, Camera camera, UnitTypeDef[] unitTypes, string[] damageTypes)
        {
            if (player == null) throw new InvalidOperationException("MatchAudio: the sound player is null.");
            if (unitTypes == null || damageTypes == null) throw new InvalidOperationException("MatchAudio: the unit types or damage types are null.");
            this.player = player;
            fireCueOfType = new SoundCue[unitTypes.Length];
            for (int t = 0; t < unitTypes.Length; t++)
            {
                WeaponDef weapon = unitTypes[t].weapon;
                fireCueOfType[t] = weapon == null || weapon.damageType >= damageTypes.Length ? SoundCue.FireBullet : FireCue(damageTypes[weapon.damageType]);
            }
            // One listener: on the match camera, unless the scene already has one.
            if (camera != null && UnityEngine.Object.FindAnyObjectByType<AudioListener>() == null) listener = camera.gameObject.AddComponent<AudioListener>();
            AudioListener.volume = player.busVolume(SoundBus.Master);
            wind = player.StartLoop(SoundCue.Wind);
            music = player.StartLoop(SoundCue.Music);
        }

        /// The cue of a damage type of the match data.
        public static SoundCue FireCue(string damageType)
        {
            switch (damageType)
            {
                case "cannon": return SoundCue.FireCannon;
                case "rocket": return SoundCue.FireRocket;
                case "blast": return SoundCue.FireBlast;
                case "flak": return SoundCue.FireFlak;
                default: return SoundCue.FireBullet;
            }
        }

        /// The play layer's cues of this frame; they are heard the same everywhere.
        public void Apply(FrameOutput output)
        {
            AudioListener.volume = player.busVolume(SoundBus.Master);
            if (output.sounds == null) return;
            for (int i = 0; i < output.sounds.Count; i++) player.Play(output.sounds[i]);
        }

        /// FxView.shotSound: a shot of a unit of this type from `muzzle`.
        public void Shot(int typeIndex, Vector3 muzzle)
        {
            SoundCue cue = typeIndex >= 0 && typeIndex < fireCueOfType.Length ? fireCueOfType[typeIndex] : SoundCue.FireBullet;
            player.Play(cue, muzzle);
        }

        /// FxView.impactSound: shot kind 0 = bullet, else a shell or rocket.
        public void Impact(int kind, Vector3 at)
        {
            player.Play(kind == 0 ? SoundCue.ImpactBullet : SoundCue.ImpactShell, at);
        }

        /// FxView.blastSound: a death; a structure or a big unit gets the large explosion.
        public void Blast(Vector3 at, float size, bool structure)
        {
            player.Play(structure || size >= 2.5f ? SoundCue.ExplodeLarge : SoundCue.ExplodeSmall, at);
        }

        public void Dispose()
        {
            player.StopLoop(wind);
            player.StopLoop(music);
            if (listener != null) UnityEngine.Object.Destroy(listener);
        }
    }
}
