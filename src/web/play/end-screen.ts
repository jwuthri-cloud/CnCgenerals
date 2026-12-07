// End screen of the match page (docs/spike/play-spec.md, section 12): the result, the game time,
// units and structures left per player, and a button that loads the page again.

import type { MatchResult } from '../../match/match.ts';
import { formatClock } from '../../play/hud-model.ts';
import { button, element } from './dom.ts';
import { endResultKey, endTitle, playerName, teamColor } from './hud-text.ts';

export type EndScreen = { readonly root: HTMLElement; show(result: MatchResult): void };

export function createEndScreen(viewer: number | null): EndScreen {
  const root = element('div', 'play-end');
  root.id = 'end-screen';
  root.hidden = true;

  function show(result: MatchResult): void {
    const key = endResultKey(result, viewer);
    root.dataset.result = key;
    const card = element('div', 'play-panel play-end-card');
    const again = button('play-button play-again', 'Play again');
    again.dataset.action = 'play-again';
    again.addEventListener('click', () => window.location.reload());
    card.append(
      element('h1', 'play-end-title', endTitle(key)),
      element('p', 'play-end-time', `Game time ${formatClock(result.ticks)}`),
      playerTable(result, viewer),
      again,
    );
    root.replaceChildren(card);
    root.hidden = false;
  }

  return { root, show };
}

function playerTable(result: MatchResult, viewer: number | null): HTMLTableElement {
  const table = element('table', 'play-end-table');
  const head = element('tr', '');
  for (const text of ['Player', 'Units left', 'Structures left']) head.append(element('th', '', text));
  table.append(head);
  result.players.forEach((player, index) => {
    const row = element('tr', '');
    row.dataset.player = String(index);
    const name = element('td', 'play-end-player', index === viewer ? `${playerName(index)} (you)` : playerName(index));
    name.style.color = teamColor(index);
    row.append(name, element('td', '', String(player.units)), element('td', '', String(player.structures)));
    table.append(row);
  });
  return table;
}
