// Short messages for the player (docs/spike/play-spec.md, section 12): each notice shows for
// 2 seconds; the same notice again while it shows starts its 2 seconds again.

import type { Notice } from '../../play/types.ts';
import { element } from './dom.ts';
import { noticeText } from './hud-text.ts';

const SHOW_MS = 2000;

export type Messages = { readonly root: HTMLElement; show(notice: Notice): void; dispose(): void };

export function createMessages(): Messages {
  const root = element('div', 'play-messages');
  root.setAttribute('role', 'status');
  const shown = new Map<Notice, { node: HTMLElement; timer: ReturnType<typeof setTimeout> }>();

  function show(notice: Notice): void {
    const current = shown.get(notice);
    if (current !== undefined) clearTimeout(current.timer);
    const node = current?.node ?? element('div', 'play-message', noticeText(notice));
    node.dataset.notice = notice;
    if (current === undefined) root.append(node);
    const timer = setTimeout(() => {
      node.remove();
      shown.delete(notice);
    }, SHOW_MS);
    shown.set(notice, { node, timer });
  }

  function dispose(): void {
    for (const { timer } of shown.values()) clearTimeout(timer);
    shown.clear();
    root.remove();
  }

  return { root, show, dispose };
}
