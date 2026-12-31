/* The page's data, written by tools/patch_notes.py from patch_notes.xlsx, the generators
   and patches/features.txt. Don't edit notes.json by hand: run that script. */
import raw from './data/notes.json';

/** [kind, type, name, problem, fix, consequences, feature id] (New Age of Patches page) */
export type PatchRow = [string, string, string, string, string, string, string];
/** [kind, type, name, brief (the card), details (the Details dialog), feature id] (Marvelous Mayhem and Utility pages) */
export type MayhemRow = [string, string, string, string, string, string];

/** A per-character setting of a roster: a menu beside every character (Flight's takeoff,
 *  speed and flight time). A value other than the character's default adds
 *  `feature.<character><suffix>=value` to the command. */
export interface CharSetting {
  feature: string;
  suffix: string;
  name: string;
  default: string | number;
  options: [string, string | number][];
  /** a character's own default (what they start on), where it isn't `default` */
  own?: Record<string, string | number>;
  /** [min, max]: any whole number in this range can be typed in too ("Custom…") */
  custom?: [number, number];
  /** a start command menu (tools/start_commands.py): what its clash warnings need */
  start?: StartData;
}

/** A start command menu's data: the options' values are the shared list's numbers (0: the
 *  feature's default). */
export interface StartData {
  /** character -> the number their default is */
  dflt: Record<string, number>;
  /** character -> the number their default is while Flight gives them flight, where it differs */
  dfly?: Record<string, number>;
  /** the feature's own default, the number "Default" (0) is */
  base: number;
  /** character -> the numbers they have a move of their own on */
  moves: Record<string, number[]>;
  /** pairs of numbers that clash: the same buttons, one's motion inside the other's */
  overlap: [number, number][];
  /** Flight's command */
  flight: number;
}

/** A feature picked by character (Magic ROM, Air Dash, Flight, ...). */
export interface Roster {
  /** [key, character] that can be picked */
  chars: [string, string][];
  /** the characters the plain feature id builds */
  orig: string[];
  /** the feature id for every character (null: the plain id is every character) */
  all: string | null;
  /** the characters of the Recommended button (null: no button) */
  rec: string[] | null;
  /** picked when the feature is checked */
  default: string[];
  /** [key, character, why]: already have it, shown checked and locked */
  fixed?: [string, string, string][];
  /** [key, character, why]: can't take it, shown unchecked and locked */
  off?: [string, string, string][];
  /** [feature prefix, label]: a style per character, the first the row's own */
  styles?: [string, string][];
  /** character -> the style index their own ability already is (they start on it, and
   *  while they stay on it with every setting at its default they are left out of the build) */
  own?: Record<string, number>;
  csets?: CharSetting[];
}

/** A generated feature with a settings editor (custom stamina). */
export interface Generated {
  /** [key, character, original value] */
  chars: [string, string, number][];
  min: number;
  max: number;
  /** conflicting feature -> its value per character */
  presets: Record<string, number[]>;
}

/** Versions of one feature, picked by a setting on its row. */
export interface Variant {
  name: string;
  opts: [string, string][];
}

/** A number setting of a row, built by a generated feature. */
export interface RowSetting {
  row: string;
  feature: string;
  key: string;
  name: string;
  default: number;
  min: number;
  max: number;
  /** game frames a real second, for the estimated time */
  fps?: number;
  unit?: string;
  presets: [string, number][];
}

/** [feature id, label, explanation, on by default?]: an on/off option of a row, its own feature */
export type RowOption = [string, string, string, boolean?];

interface Notes {
  patches: PatchRow[];
  mayhem: MayhemRow[];
  /** the Utility page: conveniences, not gameplay changes */
  utility: MayhemRow[];
  /** the Basics dialog: [topic, text] */
  basics?: [string, string][];
  rosters: Record<string, Roster>;
  conflicts: Record<string, string[]>;
  generated: Record<string, Generated>;
  variants: Record<string, Variant>;
  rowSettings: Record<string, RowSetting>;
  rowOptions: Record<string, RowOption[]>;
  /** a feature that takes two teams of three (Quick Start): the characters it accepts, [id, name] */
  teams?: Record<string, [string, string][]>;
  /** where such a feature starts the game, [value, label]; the first is the default */
  teamModes?: Record<string, [string, string][]>;
}

const notes = raw as unknown as Notes;
export const R = notes.rosters;
export const BASICS = notes.basics ?? [];
export const X = notes.conflicts;
export const G = notes.generated;
export const V = notes.variants;
export const S = notes.rowSettings;
export const O = notes.rowOptions;
export const T = notes.teams ?? {};
export const TM = notes.teamModes ?? {};

export type Page = 'nap' | 'mm' | 'util';
/** the sets of patches, in the order the pages and Mod Builder show them */
export const PAGES: [Page, string][] = [['nap', 'New Age of Patches'], ['mm', 'Marvelous Mayhem'], ['util', 'Utility']];
export const PAGE_NAME = Object.fromEntries(PAGES) as Record<Page, string>;

export interface Item {
  page: Page;
  kind: string;
  type: string;
  name: string;
  id: string;
  /** the card's short text */
  summary: string;
  problem?: string;
  fix?: string;
  cons?: string;
  brief?: string;
  details?: string;
  /** everything searchable, lower case */
  text: string;
}

/** the number settings of a row (their ids, in order) */
export const sRow = (row: string) => Object.keys(S).filter(k => S[k].row === row);

export const items: Item[] = [
  ...notes.patches.map(([kind, type, name, problem, fix, cons, id]) =>
    ({ page: 'nap' as const, kind, type, name, problem, fix, cons, id, summary: fix, text: '' })),
  ...([['mm', notes.mayhem], ['util', notes.utility]] as const).flatMap(([page, rows]) =>
    rows.map(([kind, type, name, brief, details, id]) => ({ page, kind, type, name, brief, details, id, summary: brief, text: '' }))),
];
for (const it of items) {
  it.text = [it.type, it.name, it.problem, it.fix, it.cons, it.brief, it.details, it.id,
    ...(R[it.id] ? R[it.id].chars.map(c => c[1]) : []),
    ...(G[it.id] ? G[it.id].chars.map(c => c[1]) : []),
    ...(V[it.id] ? V[it.id].opts.flat() : []),
    ...sRow(it.id).map(k => S[k].name),
    ...(O[it.id] ? O[it.id].map(o => o[1]) : []),
  ].filter(Boolean).join('\n').toLowerCase();
}
export const BYID: Record<string, Item> = Object.fromEntries(items.map(i => [i.id, i]));

/** A card that holds several features, each still checked on its own: every Marvelous
 *  Mayhem feature of the Character type (one character's own ability) goes on it. */
export const GROUP = { id: 'group:abilities', name: 'Special character abilities', type: 'Character', kind: 'chr' } as const;
export const inGroup = (it: Item) => it.page === 'mm' && it.kind === 'chr';
/** a character ability's commands, facing right: [command in arrows, when it works]. The
 *  group card shows them under the ability's name when expanded. */
export const INPUT: Record<string, [string, string?][]> = {
  blackheart_dash_cancel: [['→→ / ←← / LP+HP', 'any dash, then act once he reappears']],
  samurai_teleport: [['→↓↘ + LK/HK', 'with Toki-Rai on']],
  captain_shield_throws: [['↓↙← + LP/HP', 'low, on the ground'], ['↓↙← + LP/HP', 'up and forward, in the air']],
  dan_air_buraiken: [['↓↙← + LK+HK', 'in the air']],
  chun_li_shichisei: [['↓↘→ + LK+HK', 'in the air']],
  sakura_haru_ichiban: [['↓↘→ + LK+HK'], ['↓↙←↓↙← + LK/HK', 'in her dark form']],
  colossus_lift: [['↓↙← + LP/HP', 'next to the opponent, standing or knocked down'],
    ['←↓↙ + LP/HP', 'anti-air: the opponent in the air']],
  dhalsim_counter: [['←↓↙ + LP/HP', 'medium counter, on the ground'], ['←↓↙ + LK/HK', 'low counter, on the ground'],
    ['←↓↙ + LP/HP/LK/HK', 'air counter, in the air']],
  morrigan_shower: [['↓↙← + LP+HP', 'on the ground or in the air'], ['LP / HP', 'mashed before the second burst: up to 20 bats'], ['↓↙← + LP+HP', "during a partner's hyper: a delayed hyper combo"]],
  rogue_steal_moves: [['↓↘→ + LK/HK', 'stolen from Ken, Cammy or either Wolverine'], ['360 + LP/HP', 'stolen from Zangief'],
    ['LP, LP, →, LK, HP', 'stolen from Akuma'], ['→ + HP', 'stolen from Juggernaut']],
};
/** the build order of feature ids */
export const ORDER = items.map(i => i.id);
/** the Default selection: New Age of Patches only */
export const DEFAULT = items.filter(i => i.page === 'nap').map(i => i.id);

/** every character any roster lists, [key, name], A to Z */
export const CH: [string, string][] = (() => {
  const m = new Map<string, string>();
  for (const f in R) {
    const r = R[f];
    for (const [c, n] of [...r.chars, ...(r.fixed ?? []), ...(r.off ?? [])]) m.set(c, n);
  }
  return [...m].sort((a, b) => a[1].localeCompare(b[1]));
})();
export const CHN: Record<string, string> = Object.fromEntries(CH);
