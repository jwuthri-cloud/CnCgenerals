// The units and structures of the match (docs/unity/unity-layer.md, section 7, part "feed").
// The view keeps one copy of a generated prefab per entity key of Rts.Run.MatchFeed. It makes a copy when
// a key is first drawn, places it each frame, and takes it away when the key is no longer drawn.
// It holds no rule: positions, turns, colours, clips and slabs come from the feed.
using System.Collections.Generic;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    public sealed class EntityViews
    {
        private sealed class View
        {
            public long key;
            public int typeIndex;
            public bool structure;
            public GameObject root;
            public UnitVisual visual;
            public Transform turret;
            public Quaternion turretRest;
            public Vector3 turretAxis;
            public Animation clips;
            public int playing = -1;
            public bool coloured;
            public uint colour;
            public int stamp;
            public GameObject slab;
            public Renderer slabRenderer;
            public int slabMaterial = -1;
            /// The dirt apron around a structure (null without decals) and the slab side it was sized for.
            public UnityEngine.Rendering.Universal.DecalProjector apron;
            public float apronSide;
            /// An aircraft: from where the simulation puts a docked jet to the model's pad slot, at the ground; it fades
            /// out as the jet climbs, so a jet lands on, and takes off from, the slot of its building's model.
            public Vector3 padOffset;
        }

        private readonly Transform parent;
        private readonly string[] typeIds;
        private readonly GameObject[] prefabs;
        /// Per type index, the top of a structure's drawn model above its base at full size; 0 until a copy is made.
        public readonly float[] structureTop;
        /// Per type index, a unit model's drawn half length (its longest side on the ground, halved) and height,
        /// at its look scale; 0 until a copy is made. The picker and the hover ring use them.
        public readonly float[] unitRadius, unitHeight;
        // Indexed by the MatchMaterials index; only the slab entries are set.
        private readonly Material[] slabMaterials = new Material[MatchMaterials.COUNT];
        private readonly Dictionary<long, View> byKey = new Dictionary<long, View>();
        private readonly List<View> live = new List<View>();
        /// Per type index: the look scale and contact decal size of a unit model, measured on its first copy (0: not yet).
        private float[] unitScale;
        private Vector2[] unitFootprint;
        private int stamp;
        private bool disposed;

        /// Loads the prefab of every type id (MatchFeed.typeIds) and copies of the two slab materials.
        /// parent: an object at the origin with no turn and no scale.
        public EntityViews(Transform parent, string[] typeIds)
        {
            if (parent == null) throw new System.InvalidOperationException("EntityViews: the parent transform is null. MatchBoot must give the match root.");
            if (typeIds == null) throw new System.InvalidOperationException("EntityViews: the type ids are null. MatchBoot must give MatchApp.feed.typeIds.");
            this.parent = parent;
            this.typeIds = typeIds;
            prefabs = new GameObject[typeIds.Length];
            structureTop = new float[typeIds.Length];
            unitRadius = new float[typeIds.Length];
            unitHeight = new float[typeIds.Length];
            for (int t = 0; t < typeIds.Length; t++)
            {
                prefabs[t] = MatchResources.LoadPrefab(typeIds[t]);
            }
            try
            {
                // The look: a weathered concrete pad, not a black slab; a remembered structure's pad is darker.
                slabMaterials[MatchMaterials.SLAB] = LookModels.Pad(new Color(0.5f, 0.48f, 0.44f));
                slabMaterials[MatchMaterials.SLAB_REMEMBERED] = LookModels.Pad(new Color(0.26f, 0.25f, 0.24f));
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// The root of the live copy of an entity (MatchFeed.KeyOf), or null when it has none: the superweapon effects
        /// animate the nodes of a superweapon's model (SuperweaponViews).
        public Transform RootOf(long key)
        {
            View view;
            return byKey.TryGetValue(key, out view) && view.root != null ? view.root.transform : null;
        }

        /// Live copies (units and structures), for tests.
        public int Count
        {
            get { return live.Count; }
        }

        /// Once per frame, after MatchApp.Frame. Null units hide every copy (the feed part is off).
        /// animationSeconds: FrameOutput.animationSeconds, the shared clock of the clips.
        public void Apply(FeedUnits units, FeedStructures structures, double animationSeconds)
        {
            if (disposed) throw new System.InvalidOperationException("EntityViews: Apply after Dispose. MatchBoot must make a new view for a new match.");
            stamp++;
            if (units != null)
            {
                if (structures == null)
                {
                    throw new System.InvalidOperationException("EntityViews: units without structures. Both come from one MatchFeed; MatchBoot must pass FrameOutput.units and FrameOutput.structures together.");
                }
                // Structures first: a docked jet parks on a pad slot of its building's copy.
                for (int j = 0; j < structures.count; j++)
                {
                    View view = Take(structures.key[j], structures.typeIndex[j], true);
                    PlaceStructure(view, structures, j);
                    // The look only: the scaffold while built, the spinners of a structure in view.
                    view.visual.ShowConstruction(structures.construction[j] != MatchFeed.COMPLETE);
                    if (structures.current[j]) view.visual.Spin(animationSeconds);
                }
                for (int i = 0; i < units.count; i++)
                {
                    View view = Take(units.key[i], units.typeIndex[i], false);
                    PlaceUnit(view, units, i, animationSeconds);
                    if (units.altitude[i] > 0 || units.padHost[i] >= 0) PlaceAircraft(view, units, i, animationSeconds);
                }
            }
            RemoveOld();
        }

        /// Destroys every copy and the slab material copies.
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            for (int i = 0; i < live.Count; i++)
            {
                DestroyCopy(live[i]);
            }
            live.Clear();
            byKey.Clear();
            for (int m = 0; m < slabMaterials.Length; m++)
            {
                WorldViewParts.DestroyIfAlive(slabMaterials[m]);
            }
        }

        /// The copy of a key: found, or made now. Stamps it with this frame.
        private View Take(long key, int typeIndex, bool structure)
        {
            if (byKey.TryGetValue(key, out View view))
            {
                if (view.typeIndex != typeIndex || view.structure != structure)
                {
                    throw new System.InvalidOperationException("EntityViews: the key " + key + " changed its type from " + typeIds[view.typeIndex] + " to "
                        + TypeName(typeIndex) + ". MatchFeed must give one key per entity.");
                }
                if (view.stamp == stamp)
                {
                    throw new System.InvalidOperationException("EntityViews: the key " + key + " is drawn twice in one frame. MatchFeed must give each key once.");
                }
            }
            else
            {
                view = MakeCopy(key, typeIndex, structure);
                byKey.Add(key, view);
                live.Add(view);
            }
            view.stamp = stamp;
            return view;
        }

        private View MakeCopy(long key, int typeIndex, bool structure)
        {
            if (typeIndex < 0 || typeIndex >= prefabs.Length)
            {
                throw new System.InvalidOperationException("EntityViews: the type index " + typeIndex + " is outside the " + prefabs.Length
                    + " type ids that the view was made with. MatchBoot must give MatchApp.feed.typeIds.");
            }
            View view = new View();
            view.key = key;
            view.typeIndex = typeIndex;
            view.structure = structure;
            // The prefab root has no turn, so the new root has none either until it is placed.
            view.root = Object.Instantiate<GameObject>(prefabs[typeIndex], parent, false);
            try
            {
                LookModels.Apply(view.root, structure);
                if (!structure) { LookUnit(view); LookModels.Cargo(view.root); }
                view.visual = view.root.GetComponent<UnitVisual>();
                if (view.visual == null)
                {
                    throw new System.InvalidOperationException("EntityViews: the prefab " + typeIds[typeIndex] + " has no UnitVisual. Run " + MatchResources.MENU_MODELS + ".");
                }
                if (view.visual.turret != null)
                {
                    // The root's up axis in the space of the turret's parent, read while the root is not turned.
                    // The direction ignores the scale of the fitted model.
                    view.turret = view.visual.turret;
                    view.turretRest = view.turret.localRotation;
                    view.turretAxis = view.turret.parent.InverseTransformDirection(Vector3.up);
                }
                view.clips = PrepareClips(view.visual, typeIds[typeIndex]);
                if (structure)
                {
                    // The drawn top above the base, at full size: the overlay puts the bars of the type above it.
                    if (structureTop[typeIndex] == 0f) structureTop[typeIndex] = LookModels.BoundsOf(view.root).max.y - view.root.transform.position.y;
                    view.slab = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    view.slab.transform.SetParent(parent, false);
                    view.slabRenderer = view.slab.GetComponent<Renderer>();
                }
            }
            catch
            {
                DestroyCopy(view);
                throw;
            }
            return view;
        }

        /// The look of a unit copy: its smaller look scale and a soft dark blob on the ground under it.
        private void LookUnit(View view)
        {
            if (unitScale == null) { unitScale = new float[typeIds.Length]; unitFootprint = new Vector2[typeIds.Length]; }
            int t = view.typeIndex;
            if (unitScale[t] == 0f)
            {
                unitScale[t] = LookModels.UnitLookScale(view.root);
                Bounds bounds = LookModels.BoundsOf(view.root);
                unitFootprint[t] = new Vector2(bounds.size.x, bounds.size.z) * unitScale[t];
                unitRadius[t] = 0.5f * Mathf.Max(unitFootprint[t].x, unitFootprint[t].y);
                unitHeight[t] = bounds.size.y * unitScale[t];
            }
            view.root.transform.localScale = Vector3.one * unitScale[t];
            Vector2 foot = unitFootprint[t];
            float side = Mathf.Max(foot.x, foot.y);
            // Infantry gets a small round blob; a vehicle one as long as its body, a little wider than it.
            bool soldier = unitScale[t] == LookModels.INFANTRY_LOOK_SCALE;
            float w = soldier ? side * 1.6f : foot.x * 1.25f, l = soldier ? side * 1.6f : foot.y * 1.2f;
            LookModels.Decal(view.root.transform, LookMaterials.DECAL_CONTACT, w, l, 0.25f, 0.6f);
        }

        /// The Animation of the copy with the three clips added under the names of MatchFeed.CLIP_NAMES, or null
        /// when the prefab has no clips. The feed's clock drives the clip time, so each state has speed 0.
        private static Animation PrepareClips(UnitVisual visual, string typeId)
        {
            bool any = visual.idle != null || visual.walk != null || visual.fire != null;
            if (!any) return null;
            if (visual.idle == null || visual.walk == null || visual.fire == null || visual.clipPlayer == null)
            {
                throw new System.InvalidOperationException("EntityViews: the prefab " + typeId + " has clips, but they need idle, walk, fire and an Animation in UnitVisual.clipPlayer. Run "
                    + MatchResources.MENU_MODELS + ".");
            }
            Animation clips = visual.clipPlayer;
            clips.playAutomatically = false;
            for (int k = 0; k < MatchFeed.CLIP_NAMES.Length; k++)
            {
                string name = MatchFeed.CLIP_NAMES[k];
                clips.AddClip(ClipOf(visual, k), name);
                AnimationState state = clips[name];
                state.wrapMode = WrapMode.Loop;
                state.speed = 0f;
            }
            return clips;
        }

        private static AnimationClip ClipOf(UnitVisual visual, int clip)
        {
            switch (clip)
            {
                case MatchFeed.CLIP_IDLE: return visual.idle;
                case MatchFeed.CLIP_WALK: return visual.walk;
                case MatchFeed.CLIP_FIRE: return visual.fire;
                default:
                    throw new System.InvalidOperationException("EntityViews: no clip has the index " + clip + ". MatchFeed.CLIP_NAMES and the CLIP_* indices must agree.");
            }
        }

        private static void PlaceUnit(View view, FeedUnits units, int i, double animationSeconds)
        {
            view.root.transform.SetPositionAndRotation(
                new Vector3((float)units.x[i], (float)units.y[i], (float)units.z[i]),
                new Quaternion((float)units.rotX[i], (float)units.rotY[i], (float)units.rotZ[i], (float)units.rotW[i]));
            if (view.turret != null)
            {
                // Turns the rest pose of the turret about the body's up axis.
                view.turret.localRotation = Quaternion.AngleAxis((float)units.turretYawDegrees[i], view.turretAxis) * view.turretRest;
            }
            SetColour(view, units.colour[i]);
            if (view.clips != null) PlayClip(view, units.clip[i], units.clipPhase[i], animationSeconds);
        }

        /// The look of an aircraft on top of PlaceUnit: rotors turn while it is up, the gear shows near the ground, and a
        /// docked jet slides onto the pad slot of its building's model as it sinks (View.padOffset).
        private void PlaceAircraft(View view, FeedUnits units, int i, double animationSeconds)
        {
            float altitude = (float)units.altitude[i];
            if (units.padHost[i] >= 0 && byKey.TryGetValue(units.padHost[i], out View host) && units.pad[i] < host.visual.pads.Length)
            {
                Vector3 slot = host.visual.pads[units.pad[i]].position;
                view.padOffset = new Vector3(slot.x - (float)units.x[i], slot.y - ((float)units.y[i] - altitude), slot.z - (float)units.z[i]);
            }
            float onGround = 1f - Mathf.Clamp01(altitude / (float)AirPose.JET_HEIGHT);
            view.root.transform.position += view.padOffset * onGround;
            if (onGround == 0f) view.padOffset = Vector3.zero;
            if (altitude > 0f) view.visual.Spin(animationSeconds);
            view.visual.ShowGear(altitude < 0.8f);
        }

        private void PlaceStructure(View view, FeedStructures structures, int j)
        {
            view.root.transform.SetPositionAndRotation(
                new Vector3((float)structures.x[j], (float)structures.y[j], (float)structures.z[j]),
                Quaternion.identity);
            if (view.turret != null)
            {
                // A defence's turret slot: the rest pose turned about the up axis, as a unit's turret.
                view.turret.localRotation = Quaternion.AngleAxis((float)structures.turretYawDegrees[j], view.turretAxis) * view.turretRest;
            }
            // The parent has no scale, so the local scale is the world scale.
            view.root.transform.localScale = new Vector3(1f, (float)structures.grow[j], 1f);
            SetColour(view, structures.colour[j]);
            view.slab.transform.localPosition = new Vector3((float)structures.x[j], (float)structures.slabCentreY[j], (float)structures.z[j]);
            view.slab.transform.localScale = new Vector3((float)structures.slabSide[j], (float)structures.slabHeight[j], (float)structures.slabSide[j]);
            float side = (float)structures.slabSide[j];
            if (side != view.apronSide)
            {
                view.apronSide = side;
                if (view.apron == null) view.apron = LookModels.Decal(view.slab.transform.parent, LookMaterials.DECAL_DIRT, 1f, 1f, 0f, 1f);
                // A shallow box (0.6 above the ground to 1 below), so units driving past are not painted.
                if (view.apron != null) { view.apron.size = new Vector3(side * 1.8f, side * 1.8f, 1.6f); view.apron.pivot = new Vector3(0f, 0f, 0.8f); }
            }
            if (view.apron != null) view.apron.transform.localPosition = new Vector3((float)structures.x[j], (float)structures.y[j] + 0.6f, (float)structures.z[j]);
            int slabMaterial = structures.slabMaterial[j];
            if (slabMaterial != view.slabMaterial)
            {
                view.slabRenderer.sharedMaterial = SlabMaterial(view, slabMaterial);
                view.slabMaterial = slabMaterial;
            }
        }

        private static void SetColour(View view, uint colour)
        {
            if (view.coloured && view.colour == colour) return;
            view.visual.SetTeamColor(ToColor(colour));
            view.colour = colour;
            view.coloured = true;
        }

        /// Plays the clip of this frame and sets its time: the shared clock plus the copy's phase of the clip.
        private static void PlayClip(View view, int clip, double clipPhase, double animationSeconds)
        {
            if (clip < 0 || clip >= MatchFeed.CLIP_NAMES.Length)
            {
                throw new System.InvalidOperationException("EntityViews: the feed asks for the clip index " + clip + ", but MatchFeed.CLIP_NAMES has "
                    + MatchFeed.CLIP_NAMES.Length + " names. MatchFeed must give a MatchFeed.CLIP_* value.");
            }
            string name = MatchFeed.CLIP_NAMES[clip];
            if (clip != view.playing)
            {
                if (view.playing < 0) view.clips.Play(name, PlayMode.StopSameLayer);
                else view.clips.CrossFade(name, (float)MatchFeed.CLIP_FADE_SECONDS, PlayMode.StopSameLayer);
                view.playing = clip;
            }
            // The default clip of the import may have started on its own.
            if (!view.clips.IsPlaying(name)) view.clips.Play(name, PlayMode.StopSameLayer);
            AnimationState state = view.clips[name];
            // WrapMode.Loop wraps a time past the length of the clip.
            state.time = (float)(animationSeconds + clipPhase * state.length);
        }

        private Material SlabMaterial(View view, int material)
        {
            if (material < 0 || material >= slabMaterials.Length || slabMaterials[material] == null)
            {
                throw new System.InvalidOperationException("EntityViews: the structure " + typeIds[view.typeIndex] + " asks for the material index " + material
                    + ", which is not MatchMaterials.SLAB or MatchMaterials.SLAB_REMEMBERED.");
            }
            return slabMaterials[material];
        }

        /// Takes away every copy that was not drawn in this frame. Object.Destroy acts after this Update and
        /// before rendering, so a removed copy is never drawn.
        private void RemoveOld()
        {
            for (int i = live.Count - 1; i >= 0; i--)
            {
                View view = live[i];
                if (view.stamp == stamp) continue;
                DestroyCopy(view);
                byKey.Remove(view.key);
                int last = live.Count - 1;
                live[i] = live[last];
                live.RemoveAt(last);
            }
        }

        private string TypeName(int typeIndex)
        {
            return typeIndex >= 0 && typeIndex < typeIds.Length ? typeIds[typeIndex] : "type index " + typeIndex;
        }

        private static void DestroyCopy(View view)
        {
            WorldViewParts.DestroyIfAlive(view.root);
            WorldViewParts.DestroyIfAlive(view.slab);
            if (view.apron != null) WorldViewParts.DestroyIfAlive(view.apron.gameObject);
        }

        /// 0xRRGGBBAA sRGB as a Color (Color32 converts to Color).
        private static Color ToColor(uint rgba)
        {
            return new Color32((byte)(rgba >> 24), (byte)(rgba >> 16), (byte)(rgba >> 8), (byte)rgba);
        }
    }
}
