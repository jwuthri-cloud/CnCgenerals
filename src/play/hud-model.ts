// What the command bar and the top bar show, as pure functions of a snapshot (play-spec section 10).
// The button checks repeat checks of the simulation for display only; the simulation decides.

import {
  FP_ONE,
  FP_SHIFT,
  QUEUE_LIMIT,
  RESEARCH_DONE,
  RESEARCH_NONE,
  RESEARCH_QUEUED,
  POWER_AIM_ANY,
  POWER_AIM_KNOWN,
  POWER_AIM_UNITS,
  POWER_HEAL,
  POWER_JAM,
  POWER_SMOKE,
  POWER_STRIKE,
  SW_AIM_REINFORCE,
  TICKS_PER_SECOND,
  VISION_SEEN,
  type BuildDef,
  type UnitTypeDef,
} from '../sim/index.ts';
import { MATCH_DATA, MATCH_POWERS, MATCH_TYPE_NAMES, MATCH_UNIT_TYPES } from '../data/match-data.ts';
import { MEMORY_FIELDS, POWER_FIELDS, POWER_STATE_FIELDS, RANK_FIELDS, STRIKE_FIELDS, SUPERWEAPON_FIELDS, ZONE_FIELDS, type EntityRef, type Snapshot } from './protocol.ts';
import type {
  ButtonReason,
  ButtonState,
  FireButton,
  GroundPoint,
  MatchView,
  PlayerStats,
  PowerButton,
  PowerMarker,
  PowerView,
  QueueView,
  RankPanel,
  RingItem,
  SelectionSummary,
  StrikeMarker,
  SuperweaponCountdown,
} from './types.ts';

/** The shown name of every type of the match data, by type id (the faction files' `name`). */
export const TYPE_LABELS: Readonly<Record<string, string>> = Object.freeze(
  Object.fromEntries(MATCH_UNIT_TYPES.map((unitType, t) => [unitType.id, MATCH_TYPE_NAMES[t]])),
);

/** Hotkeys of the buttons by their position in a list (the Unity HUD's POSITION_HOTKEYS). */
const HOTKEYS = ['Z', 'X', 'C', 'V', 'B', 'N', 'M', 'Q', 'W', 'E', 'R', 'T', 'Y'] as const;
/** Ring diameter as a multiple of the unit's body radius. */
const RING_SCALE = 2.6;

export function labelOf(unitType: UnitTypeDef): string {
  const label = TYPE_LABELS[unitType.id];
  if (label === undefined) throw new Error(`hud: no label for type id ${JSON.stringify(unitType.id)}`);
  return label;
}

/** "Rifleman" -> "Riflemen", "Tank" -> "Tanks". */
function pluralOf(label: string): string {
  return label.endsWith('man') ? `${label.slice(0, -3)}men` : `${label}s`;
}

function typeAt(unitTypes: readonly UnitTypeDef[], typeIndex: number): UnitTypeDef {
  const unitType = unitTypes[typeIndex];
  if (unitType === undefined) throw new Error(`hud: unknown type index ${typeIndex}`);
  return unitType;
}

function buildOf(unitTypes: readonly UnitTypeDef[], typeIndex: number): BuildDef {
  const build = typeAt(unitTypes, typeIndex).build;
  if (build === undefined) throw new Error(`hud: type ${unitTypes[typeIndex].id} has no build block`);
  return build;
}

function checkPlayer(snapshot: Snapshot, player: number): void {
  if (!Number.isInteger(player) || player < 0 || player >= snapshot.credits.length) {
    throw new Error(`hud: player ${player} is not a player of the snapshot`);
  }
}

function checkRow(snapshot: Snapshot, row: number): void {
  if (!Number.isInteger(row) || row < 0 || row >= snapshot.count) {
    throw new Error(`hud: row ${row} is outside the snapshot (${snapshot.count} rows)`);
  }
}

function isStructureRow(snapshot: Snapshot, row: number, unitTypes: readonly UnitTypeDef[]): boolean {
  return typeAt(unitTypes, snapshot.typeIndex[row]).structure !== undefined;
}

/** Type indices of the complete structures the player owns. */
function completeStructureTypes(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[]): Set<number> {
  const owned = new Set<number>();
  for (let row = 0; row < snapshot.count; row++) {
    if (snapshot.owner[row] === player && snapshot.constructionLeft[row] === 0 && isStructureRow(snapshot, row, unitTypes)) {
      owned.add(snapshot.typeIndex[row]);
    }
  }
  return owned;
}

/** Live units that are not structures plus every queue entry of the player but research: what the unit cap counts. */
export function unitsTowardCap(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[]): number {
  let total = 0;
  for (let row = 0; row < snapshot.count; row++) {
    if (snapshot.owner[row] !== player) continue;
    // A tech building queues only research, which is not a unit (section 3.3).
    const structure = typeAt(unitTypes, snapshot.typeIndex[row]).structure;
    if (structure === undefined) total += 1;
    else if ((structure.researches?.length ?? 0) === 0) total += snapshot.queueLength[row];
  }
  return total;
}

function hotkeyAt(position: number): string {
  const hotkey = HOTKEYS[position];
  if (hotkey === undefined) throw new Error(`hud: no hotkey for button ${position + 1}; at most ${HOTKEYS.length} buttons fit`);
  return hotkey;
}

/** What the player pays now for the type: the snapshot's cost after production learning, else the list price. */
function costOf(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[], typeIndex: number): number {
  return snapshot.unitCosts?.[player * unitTypes.length + typeIndex] ?? buildOf(unitTypes, typeIndex).cost;
}

function button(
  unitTypes: readonly UnitTypeDef[],
  typeIndex: number,
  position: number,
  cost: number,
  reason: ButtonReason | null,
  missing: string[],
): ButtonState {
  const unitType = typeAt(unitTypes, typeIndex);
  const build = buildOf(unitTypes, typeIndex);
  return {
    typeIndex,
    id: unitType.id,
    label: labelOf(unitType),
    cost,
    seconds: Math.ceil(build.ticks / TICKS_PER_SECOND),
    hotkey: hotkeyAt(position),
    enabled: reason === null,
    reason,
    missing,
  };
}

function missingLabels(build: BuildDef, owned: ReadonlySet<number>, unitTypes: readonly UnitTypeDef[]): string[] {
  return build.requires.filter((required) => !owned.has(required)).map((required) => labelOf(typeAt(unitTypes, required)));
}

/**
 * Checks 3 and 4 of match-spec 4.4, in that order, after the superweapon limit (section 3.6: one per
 * player). With the match option `superweapons` off, superweapons have no button.
 */
export function buildButtons(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[]): ButtonState[] {
  checkPlayer(snapshot, player);
  const owned = completeStructureTypes(snapshot, player, unitTypes);
  const ownsSuperweapon = superweaponRows(snapshot).some((k) => snapshot.superweapons![k + 1] === player);
  const credits = snapshot.credits[player];
  const faction = factionOf(snapshot, player, unitTypes);
  if (faction === null) return [];
  const buttons: ButtonState[] = [];
  unitTypes.forEach((unitType, typeIndex) => {
    if (unitType.structure === undefined || unitType.build === undefined) return;
    if (faction !== undefined && unitType.faction !== undefined && unitType.faction !== faction) return;
    const superweapon = unitType.structure.superweapon !== undefined;
    if (superweapon && snapshot.superweaponsOff === true) return;
    const missing = missingLabels(unitType.build, owned, unitTypes);
    const cost = costOf(snapshot, player, unitTypes, typeIndex);
    let reason: ButtonReason | null = missing.length > 0 ? 'requires' : credits < cost ? 'credits' : null;
    if (superweapon && ownsSuperweapon) reason = 'limit';
    buttons.push(button(unitTypes, typeIndex, buttons.length, cost, reason, missing));
  });
  return buttons;
}

/** The headquarters: a structure that trains a harvester (each faction's start structure). */
export function isHeadquarters(unitType: UnitTypeDef, unitTypes: readonly UnitTypeDef[]): boolean {
  return unitType.structure?.produces.some((typeIndex) => typeAt(unitTypes, typeIndex).harvester !== undefined) ?? false;
}

/**
 * The build buttons the command bar shows for a selection: all of them with nothing selected or
 * the headquarters selected, none for units or another structure. Milestone 1 has no builder
 * units: structures go up within the build range, so they belong on the headquarters.
 * `structureRow` is the selected structure's row when the selection is a structure, else -1.
 */
export function shownBuildButtons(
  snapshot: Snapshot,
  player: number,
  unitTypes: readonly UnitTypeDef[],
  selectionKind: 'none' | 'units' | 'structure',
  structureRow: number,
): ButtonState[] {
  if (selectionKind === 'units') return [];
  if (selectionKind === 'structure') {
    if (structureRow < 0) return [];
    checkRow(snapshot, structureRow);
    if (!isHeadquarters(typeAt(unitTypes, snapshot.typeIndex[structureRow]), unitTypes)) return [];
  }
  return buildButtons(snapshot, player, unitTypes);
}

/**
 * The player's faction: the faction of the type of its first own row (a player sees all its own
 * entities); undefined when that type carries no faction; null when the player has no entity
 * (it is defeated, or the snapshot is empty) and so builds nothing.
 */
function factionOf(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[]): number | undefined | null {
  for (let row = 0; row < snapshot.count; row++) {
    if (snapshot.owner[row] === player) return typeAt(unitTypes, snapshot.typeIndex[row]).faction;
  }
  return null;
}

/** Checks 4 to 7 of match-spec 4.5, in that order. Empty for a row that is not a complete structure of the player. */
export function trainButtons(
  snapshot: Snapshot,
  player: number,
  unitTypes: readonly UnitTypeDef[],
  maxUnitsPerPlayer: number,
  structureRow: number,
): ButtonState[] {
  checkPlayer(snapshot, player);
  checkRow(snapshot, structureRow);
  const structure = typeAt(unitTypes, snapshot.typeIndex[structureRow]).structure;
  if (structure === undefined || snapshot.owner[structureRow] !== player || snapshot.constructionLeft[structureRow] !== 0) return [];
  const owned = completeStructureTypes(snapshot, player, unitTypes);
  const credits = snapshot.credits[player];
  const queueFull = snapshot.queueLength[structureRow] >= QUEUE_LIMIT;
  const atCap = unitsTowardCap(snapshot, player, unitTypes) >= maxUnitsPerPlayer;
  const research = (structure.researches ?? []).map((u, position) => researchButton(snapshot, player, unitTypes, u, position, queueFull));
  if (research.length > 0) return research;
  return structure.produces.map((typeIndex, position) => {
    const build = buildOf(unitTypes, typeIndex);
    const missing = missingLabels(build, owned, unitTypes);
    const cost = costOf(snapshot, player, unitTypes, typeIndex);
    let reason: ButtonReason | null = null;
    if (missing.length > 0) reason = 'requires';
    // A jet needs a free pad of this building (section 3.5); a hand-made snapshot without pads has none to check.
    else if (typeAt(unitTypes, typeIndex).air?.jet === true && snapshot.freePads !== undefined && snapshot.freePads[structureRow] === 0) reason = 'pads-full';
    else if (credits < cost) reason = 'credits';
    else if (queueFull) reason = 'queue-full';
    else if (atCap) reason = 'unit-cap';
    return button(unitTypes, typeIndex, position, cost, reason, missing);
  });
}

/**
 * A research button of a tech building (section 3.3): the upgrade's name, cost, time and exact
 * effect text; disabled when researched, queued, too dear or the queue is full, in that order.
 */
function researchButton(
  snapshot: Snapshot,
  player: number,
  unitTypes: readonly UnitTypeDef[],
  u: number,
  position: number,
  queueFull: boolean,
): ButtonState {
  const upgrade = MATCH_DATA.upgrades[u];
  if (upgrade === undefined) throw new Error(`hud: unknown upgrade ${u}`);
  const research = snapshot.upgrades?.[player * MATCH_DATA.upgrades.length + u] ?? RESEARCH_NONE;
  let reason: ButtonReason | null = null;
  if (research === RESEARCH_DONE) reason = 'researched';
  else if (research === RESEARCH_QUEUED) reason = 'researching';
  else if (snapshot.credits[player] < upgrade.cost) reason = 'credits';
  else if (queueFull) reason = 'queue-full';
  return {
    typeIndex: unitTypes.length + u,
    id: upgrade.id,
    label: MATCH_DATA.upgradeNames[u],
    cost: upgrade.cost,
    seconds: Math.ceil(upgrade.ticks / TICKS_PER_SECOND),
    hotkey: hotkeyAt(position),
    enabled: reason === null,
    reason,
    missing: [],
    effect: MATCH_DATA.upgradeTexts[u],
  };
}

/** Label and ticks of a queue entry: a unit type, or types + u for the research of upgrade u. */
function entryOf(unitTypes: readonly UnitTypeDef[], entry: number): { label: string; ticks: number } {
  if (entry < unitTypes.length) return { label: labelOf(typeAt(unitTypes, entry)), ticks: buildOf(unitTypes, entry).ticks };
  const u = entry - unitTypes.length;
  const upgrade = MATCH_DATA.upgrades[u];
  if (upgrade === undefined) throw new Error(`hud: unknown queue entry ${entry}`);
  return { label: MATCH_DATA.upgradeNames[u], ticks: upgrade.ticks };
}

export function queueOf(snapshot: Snapshot, structureRow: number, unitTypes: readonly UnitTypeDef[]): QueueView {
  checkRow(snapshot, structureRow);
  const length = snapshot.queueLength[structureRow];
  const entries: QueueView['entries'] = [];
  for (let slot = 0; slot < length; slot++) {
    const typeIndex = snapshot.queueTypes[structureRow * QUEUE_LIMIT + slot];
    entries.push({ typeIndex, label: entryOf(unitTypes, typeIndex).label });
  }
  if (entries.length === 0) return { entries, progress: 0, waiting: false };
  const ticksLeft = snapshot.queueTicksLeft[structureRow];
  return {
    entries,
    progress: 1 - ticksLeft / entryOf(unitTypes, entries[0].typeIndex).ticks,
    waiting: ticksLeft === 0,
  };
}

/** Names of the veterancy levels 0 to 3 (section 3.4); level 0 has none. */
export const LEVEL_NAMES: readonly string[] = ['', 'Seasoned', 'Proven', 'Ace'];

/** Max hit points of a row: the snapshot's (with upgrades), else the type's. */
function maxHpOf(snapshot: Snapshot, row: number, unitType: UnitTypeDef): number {
  return snapshot.maxHp?.[row] ?? unitType.maxHp;
}

function summaryTitle(groups: SelectionSummary['groups']): string {
  if (groups.length === 0) return '';
  if (groups.length > 1) return `${groups.reduce((sum, group) => sum + group.count, 0)} units`;
  const [group] = groups;
  return group.count === 1 ? group.label : `${group.count} ${pluralOf(group.label)}`;
}

function singleDetails(snapshot: Snapshot, row: number, unitTypes: readonly UnitTypeDef[]): SelectionSummary['single'] {
  const unitType = typeAt(unitTypes, snapshot.typeIndex[row]);
  const constructionLeft = snapshot.constructionLeft[row];
  return {
    hp: snapshot.hp[row],
    maxHp: maxHpOf(snapshot, row, unitType),
    level: snapshot.level?.[row] ?? 0,
    levelName: LEVEL_NAMES[snapshot.level?.[row] ?? 0],
    cargo: unitType.harvester === undefined ? null : { carried: snapshot.cargo[row], capacity: unitType.harvester.capacity },
    construction: constructionLeft > 0 ? 1 - constructionLeft / buildOf(unitTypes, snapshot.typeIndex[row]).ticks : null,
  };
}

export function summarize(snapshot: Snapshot, rows: readonly number[], unitTypes: readonly UnitTypeDef[]): SelectionSummary {
  const byType = new Map<number, SelectionSummary['groups'][number]>();
  for (const row of rows) {
    checkRow(snapshot, row);
    const typeIndex = snapshot.typeIndex[row];
    const unitType = typeAt(unitTypes, typeIndex);
    let group = byType.get(typeIndex);
    if (group === undefined) {
      group = { typeIndex, label: labelOf(unitType), count: 0, hp: 0, maxHp: 0 };
      byType.set(typeIndex, group);
    }
    group.count += 1;
    group.hp += snapshot.hp[row];
    group.maxHp += maxHpOf(snapshot, row, unitType);
  }
  const groups = [...byType.values()].sort((a, b) => a.typeIndex - b.typeIndex);
  return {
    title: summaryTitle(groups),
    groups,
    single: rows.length === 1 ? singleDetails(snapshot, rows[0], unitTypes) : null,
  };
}

/** `units` counts live units that are not structures; `unitCap` is the match's cap. */
export function playerStats(snapshot: Snapshot, player: number, unitTypes: readonly UnitTypeDef[], maxUnitsPerPlayer: number): PlayerStats {
  checkPlayer(snapshot, player);
  let units = 0;
  let structures = 0;
  for (let row = 0; row < snapshot.count; row++) {
    if (snapshot.owner[row] !== player) continue;
    if (isStructureRow(snapshot, row, unitTypes)) structures++;
    else units++;
  }
  return { credits: snapshot.credits[player], units, unitCap: maxUnitsPerPlayer, structures, defeated: snapshot.defeated[player] === 1 };
}

/** The power levels by code (POWER_NORMAL, POWER_SHORT, POWER_BLACKOUT of src/sim/constants.ts). */
const POWER_LEVELS = ['normal', 'short', 'blackout'] as const;
/** What a power level other than normal switches off (section 3.1), in the tooltip's order. */
export const POWER_SWITCH_OFFS: readonly string[] = ['Powered defences', 'Minimap', 'Superweapon countdown'];

export function powerView(snapshot: Snapshot, player: number): PowerView {
  checkPlayer(snapshot, player);
  const at = player * POWER_FIELDS;
  const [supply, demand, level, , graceTicks, speed, switchedOff] = snapshot.power.subarray(at, at + POWER_FIELDS);
  return {
    shown: supply > 0 || demand > 0,
    supply,
    demand,
    level: POWER_LEVELS[level],
    graceSeconds: Math.ceil(graceTicks / TICKS_PER_SECOND),
    speed,
    switchedOff: switchedOff === 1 ? POWER_SWITCH_OFFS : [],
    minimap: switchedOff === 0,
  };
}

// ---- Superweapons (section 3.6) ----

/** Offsets into snapshot.superweapons of each entry. */
function superweaponRows(snapshot: Snapshot): number[] {
  const list = snapshot.superweapons;
  const offsets: number[] = [];
  if (list !== undefined) for (let k = 0; k < list.length; k += SUPERWEAPON_FIELDS) offsets.push(k);
  return offsets;
}

function countdownState(charge: number, paused: number, building: number): SuperweaponCountdown['state'] {
  if (building > 0) return 'building';
  if (charge === 0) return 'ready';
  return paused === 1 ? 'paused' : 'charging';
}

/** Every superweapon of every player, for the top bar: public (section 3.6). In the snapshot's order. */
export function superweaponCountdowns(snapshot: Snapshot): SuperweaponCountdown[] {
  return superweaponRows(snapshot).map((k) => {
    const [, owner, typeIndex, charge, paused, building] = snapshot.superweapons!.subarray(k, k + SUPERWEAPON_FIELDS);
    return {
      owner,
      typeIndex,
      label: labelOf(typeAt(MATCH_UNIT_TYPES, typeIndex)),
      seconds: Math.ceil(charge / TICKS_PER_SECOND),
      state: countdownState(charge, paused, building),
    };
  });
}

/** The countdown warnings of section 3.6, in seconds of charge left. */
export const SUPERWEAPON_WARNING_SECONDS: readonly number[] = [60, 10];

/**
 * The warnings every player hears when a charging superweapon passes 60 s and 10 s left between two
 * snapshots, and when one is fired: "Enemy Glide Strike Silo: 60 seconds", "Our Siege Cannon: 10
 * seconds", "Enemy Swarm Launcher fired". In the snapshot's order.
 */
export function superweaponWarnings(previous: Snapshot | null, latest: Snapshot, viewer: number): string[] {
  if (previous === null) return [];
  const before = new Map<number, number>();
  for (const k of superweaponRows(previous)) before.set(previous.superweapons![k], previous.superweapons![k + 3]);
  const texts: string[] = [];
  for (const k of superweaponRows(latest)) {
    const [id, owner, typeIndex, charge, , building] = latest.superweapons!.subarray(k, k + SUPERWEAPON_FIELDS);
    const was = before.get(id);
    if (was === undefined || building > 0) continue;
    const who = owner === viewer ? 'Our' : 'Enemy';
    const label = labelOf(typeAt(MATCH_UNIT_TYPES, typeIndex));
    if (charge > was) texts.push(`${who} ${label} fired`);
    for (const seconds of SUPERWEAPON_WARNING_SECONDS) {
      const at = seconds * TICKS_PER_SECOND;
      if (was > at && charge <= at) texts.push(`${who} ${label}: ${seconds} seconds`);
    }
  }
  return texts;
}

/** The public marker of every superweapon use under way, in world units. */
export function strikeMarkers(snapshot: Snapshot): StrikeMarker[] {
  const list = snapshot.strikes;
  const markers: StrikeMarker[] = [];
  if (list === undefined) return markers;
  for (let k = 0; k < list.length; k += STRIKE_FIELDS) {
    const [owner, typeIndex, x, y, ticks, shotsLeft] = list.subarray(k, k + STRIKE_FIELDS);
    const sw = typeAt(MATCH_UNIT_TYPES, typeIndex).structure?.superweapon;
    if (sw === undefined) throw new Error(`hud: type ${typeIndex} is not a superweapon`);
    // A reinforce shows the footprint of the structure it targets; a strike, what it can reach.
    const reach = sw.aim === SW_AIM_REINFORCE ? 2 * FP_ONE : sw.radius + sw.spread;
    markers.push({
      owner,
      typeIndex,
      x: x / FP_ONE,
      z: y / FP_ONE,
      radius: reach / FP_ONE,
      seconds: Math.ceil(ticks / TICKS_PER_SECOND),
      shotsLeft,
      started: sw.aim !== SW_AIM_REINFORCE && shotsLeft < sw.shots,
    });
  }
  return markers;
}

/** The fire button of a selected own superweapon structure; null for any other row. */
export function fireButton(snapshot: Snapshot, player: number, row: number): FireButton | null {
  checkPlayer(snapshot, player);
  checkRow(snapshot, row);
  if (snapshot.owner[row] !== player) return null;
  const k = superweaponRows(snapshot).find((at) => snapshot.superweapons![at] === snapshot.id[row]);
  if (k === undefined) return null;
  const [, , typeIndex, charge, paused, building] = snapshot.superweapons!.subarray(k, k + SUPERWEAPON_FIELDS);
  const state = countdownState(charge, paused, building);
  const sw = typeAt(MATCH_UNIT_TYPES, typeIndex).structure!.superweapon!;
  return {
    label: sw.aim === SW_AIM_REINFORCE ? 'Call reserves' : 'Fire',
    enabled: state === 'ready',
    seconds: Math.ceil(charge / TICKS_PER_SECOND),
    reason: state === 'ready' ? null : state,
    reinforce: sw.aim === SW_AIM_REINFORCE,
  };
}

// ---- Player rank and rank powers (section 3.4) ----

/** Hotkeys of the four power buttons, in data order (docs/unity/README.md, controls). */
export const POWER_HOTKEYS: readonly string[] = ['F5', 'F6', 'F7', 'F8'];

/** The viewer's rank panel; rank 1 with nothing when the snapshot has no ranks. */
export function rankPanel(snapshot: Snapshot, player: number): RankPanel {
  checkPlayer(snapshot, player);
  const merits = MATCH_DATA.rankMerit;
  const ranks = snapshot.ranks;
  const merit = ranks === undefined ? 0 : ranks[player * RANK_FIELDS];
  const rank = ranks === undefined ? 1 : ranks[player * RANK_FIELDS + 1];
  return {
    rank,
    topRank: merits.length,
    merit,
    nextMerit: rank < merits.length ? merits[rank] : null,
    points: ranks === undefined ? 0 : ranks[player * RANK_FIELDS + 2],
  };
}

const AIM_NAMES: readonly PowerButton['aim'][] = ['none', 'any', 'known', 'units'];

/** The rank powers of the viewer's faction, in data order; none while the viewer has no entity. */
export function powerButtons(snapshot: Snapshot, player: number): PowerButton[] {
  checkPlayer(snapshot, player);
  const faction = factionOf(snapshot, player, MATCH_UNIT_TYPES);
  if (faction === null || faction === undefined) return [];
  const panel = rankPanel(snapshot, player);
  const buttons: PowerButton[] = [];
  MATCH_POWERS.forEach((def, power) => {
    if (def.faction !== faction) return;
    const at = (player * MATCH_POWERS.length + power) * POWER_STATE_FIELDS;
    const owned = snapshot.powers !== undefined && snapshot.powers[at] === 1;
    const cooldown = owned ? snapshot.powers![at + 1] : 0;
    let state: PowerButton['state'];
    if (owned) state = cooldown === 0 ? 'ready' : 'cooldown';
    else if (panel.rank < def.rank) state = 'rank';
    else state = panel.points > 0 ? 'buy' : 'points';
    const aimed = def.aim === POWER_AIM_ANY || def.aim === POWER_AIM_KNOWN;
    buttons.push({
      power,
      id: def.id,
      label: MATCH_DATA.powerNames[power],
      text: MATCH_DATA.powerTexts[power],
      hotkey: POWER_HOTKEYS[buttons.length] ?? '',
      rank: def.rank,
      state,
      seconds: Math.ceil(cooldown / TICKS_PER_SECOND),
      cooldownSeconds: Math.ceil(def.cooldownTicks / TICKS_PER_SECOND),
      aim: AIM_NAMES[def.aim],
      radius: aimed ? markerRadius(power) : 0,
    });
  });
  return buttons;
}

/** World units of the circle drawn for power `power`: its radius, or the spread of the units it summons. */
function markerRadius(power: number): number {
  const def = MATCH_POWERS[power];
  return (def.radius > 0 ? def.radius : 2 * FP_ONE) / FP_ONE;
}

const ZONE_KINDS: Readonly<Record<number, PowerMarker['kind']>> = { [POWER_STRIKE]: 'strike', [POWER_JAM]: 'jam', [POWER_SMOKE]: 'smoke', [POWER_HEAL]: 'heal' };

/** Every power effect at a point under way, in cast order: public to every player. */
export function powerMarkers(snapshot: Snapshot): PowerMarker[] {
  const list = snapshot.zones;
  const markers: PowerMarker[] = [];
  if (list === undefined) return markers;
  for (let k = 0; k < list.length; k += ZONE_FIELDS) {
    const [owner, power, x, y, left, age] = list.subarray(k, k + ZONE_FIELDS);
    const def = MATCH_POWERS[power];
    const kind = ZONE_KINDS[def.kind];
    if (kind === undefined) throw new Error(`hud: power ${def.id} leaves no zone`);
    markers.push({
      owner,
      power,
      label: MATCH_DATA.powerNames[power],
      kind,
      x: x / FP_ONE,
      z: y / FP_ONE,
      radius: def.radius / FP_ONE,
      seconds: Math.ceil(Math.max(0, left) / TICKS_PER_SECOND),
      age,
      length: age + Math.max(0, left),
    });
  }
  return markers;
}

/**
 * The viewer knows the fixed-point point (x, y) as the simulation's targeting rule reads it: the
 * tile under it is seen now, or it lies on a remembered enemy structure. The page checks before it
 * sends; the simulation decides. A point on a tile boundary counts on its lower tile here.
 */
export function knowsPoint(snapshot: Snapshot, player: number, x: number, y: number, width: number, height: number): boolean {
  const tileX = x >> FP_SHIFT;
  const tileY = y >> FP_SHIFT;
  if (tileX < 0 || tileY < 0 || tileX >= width || tileY >= height) return false;
  if (snapshot.vision[player * width * height + tileY * width + tileX] === VISION_SEEN) return true;
  const memory = snapshot.memory;
  for (let k = 0; k < memory.length; k += MEMORY_FIELDS) {
    if (memory[k] !== player) continue;
    const type = typeAt(MATCH_UNIT_TYPES, memory[k + 3]);
    const side = type.structure?.footprint ?? 0;
    const left = (memory[k + 5] - type.radius) >> FP_SHIFT;
    const top = (memory[k + 6] - type.radius) >> FP_SHIFT;
    if (tileX >= left && tileX < left + side && tileY >= top && tileY < top + side) return true;
  }
  return false;
}

/** Game time as "m:ss". */
export function formatClock(tick: number): string {
  if (!Number.isInteger(tick) || tick < 0) throw new Error(`hud: tick must be a non-negative integer, got ${tick}`);
  const seconds = Math.floor(tick / TICKS_PER_SECOND);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

const ringPosition: GroundPoint = { x: 0, z: 0 };

/** A ring per selected unit at its interpolated position; a square per selected structure. Gone entities are skipped. */
export function selectionRings(view: MatchView, selection: readonly EntityRef[], unitTypes: readonly UnitTypeDef[], alpha: number): RingItem[] {
  const snapshot = view.latest;
  if (snapshot === null) return [];
  const rings: RingItem[] = [];
  for (const ref of selection) {
    const row = view.rowOf(ref);
    if (row < 0) continue;
    const unitType = typeAt(unitTypes, snapshot.typeIndex[row]);
    view.positionOf(row, alpha, ringPosition);
    const footprint = unitType.structure?.footprint;
    rings.push(
      footprint === undefined
        ? { x: ringPosition.x, z: ringPosition.z, size: (RING_SCALE * unitType.radius) / FP_ONE, square: false }
        : { x: ringPosition.x, z: ringPosition.z, size: footprint, square: true },
    );
  }
  return rings;
}
