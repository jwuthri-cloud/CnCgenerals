// The short notices of the match HUD with a given clock. Hand-written: src/web/play/messages.ts uses the page
// and setTimeout, so this class keeps its rules and takes the time from the caller.
// Rules of messages.ts: each notice shows for SHOW_MS (lines 1-2, 8); the same notice again while it shows
// starts its time again and keeps its place (lines 17-28); a new notice goes to the end (line 22).
using System;
using System.Collections.Generic;
using Rts.Sim;

namespace Rts.Run
{
    /// The notices shown now: at most one entry per notice, in the order of first show.
    public sealed class HudMessages
    {
        public const double SHOW_MS = 2000;

        private readonly List<string> notices = new List<string>();
        private readonly List<string> texts = new List<string>();
        private readonly List<double> endsMs = new List<double>();

        /// The entries shown now.
        public int count
        {
            get { return notices.Count; }
        }

        /// "rejected" or "cannot-place".
        public string NoticeAt(int index)
        {
            CheckIndex(index);
            return notices[index];
        }

        /// HudTextModule.NoticeText of the notice at `index`.
        public string TextAt(int index)
        {
            CheckIndex(index);
            return texts[index];
        }

        /// Shows a notice until nowMs + SHOW_MS. A notice already shown keeps its place and gets the new end time.
        /// The text is checked at once: HudTextModule.NoticeText throws on an unknown notice.
        public void Show(string notice, double nowMs)
        {
            CheckTime(nowMs);
            string text = HudTextModule.NoticeText(notice);
            double endMs = nowMs + SHOW_MS;
            int index = notices.IndexOf(notice);
            if (index >= 0)
            {
                endsMs[index] = endMs;
                return;
            }
            notices.Add(notice);
            texts.Add(text);
            endsMs.Add(endMs);
        }

        /// Removes every entry whose end time is at or before nowMs: setTimeout fires at or after its time.
        public void Expire(double nowMs)
        {
            CheckTime(nowMs);
            for (int i = 0; i < notices.Count;)
            {
                if (endsMs[i] <= nowMs)
                {
                    notices.RemoveAt(i);
                    texts.RemoveAt(i);
                    endsMs.RemoveAt(i);
                }
                else
                {
                    i += 1;
                }
            }
        }

        private void CheckIndex(int index)
        {
            if (index < 0 || index >= notices.Count)
            {
                throw new SimException("hud messages: no entry " + index + ", " + notices.Count + " shown");
            }
        }

        /// A time that is not finite would never expire, or would expire everything.
        private static void CheckTime(double nowMs)
        {
            if (double.IsNaN(nowMs) || double.IsInfinity(nowMs))
            {
                throw new SimException("hud messages: the time must be finite, got " + nowMs);
            }
        }
    }
}
