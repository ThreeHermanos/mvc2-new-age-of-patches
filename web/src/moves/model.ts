/* The move viewer's data and what it works out from it. The data stays outside the app, made
   on your computer from your own disc and loaded beside the page at run time (docs/):
     sprites/index.js, sprites/PLxx.js   tools/sprite_dump.py: sprites, animations, boxes, hit records
     move_names.js                       special move and hit record names (decompilation)
     move_sequences.js (+ _hand.js)      tools/move_sequences.py: animations the move code chains
     anim_audit.js                       tools/anim_audit.py: what can play each animation */
import { showcasesOf } from './showcase';

/** [game frames (0 or 255: held), sprite (its number & 0x7fff; 0x8000: drawn from the texture set loaded for the
 *  character, sprite.c sprite_set_put: the same sprite), the 20 bytes in hex] */
export type Frame = [number, number, string];
export interface CharData {
  id: number; name: string;
  /** [offset in the pixels, width, height] */
  parts: [number, number, number][];
  /** 4-bit pixels, deflated, base64 */
  pixels: string;
  /** per sprite: [x, y, part, flags (1 flip up/down, 2 across), palette line (from the colour's first; older dumps: none)] */
  sprites: ([number, number, number, number, number?][] | null)[];
  /** 16 colours a row, 3 hex digits each */
  palettes: string[];
  /** per group: animation offsets (0: none) */
  groups: (number[] | null)[];
  /** by offset: [frames, the animation it goes on to (0: none)] */
  anims: Record<string, [Frame[], number]>;
  /** the zoom records a frame's byte 13 picks (SPR_PRM, 0 none): [width and height in
   *  thousandths, angle (0x10000 a turn), x and y of the centre it turns about, flip] */
  zoom?: [number, number, number, number, number, number][];
  /** timed frames no table and no animation reaches, by offset like anims; a third value: only a
   *  part another of these goes on to (older dumps: none) */
  leftover?: Record<string, [Frame[], number, number?]>;
  records: string[];
  frame_boxes: number[][];
  /** [centre x, half width, centre y, half height] */
  boxes: number[][];
  /** the animations of group 16 a thrower's hold tables can set */
  caught?: number[];
  /** his grip table (pl_data.h CATCH_POS): by victim, then grip: [x, y, group 16 animation, turned round, priority, rotation],
   *  x in dots in front of him, minus (tools/sprite_dump.py) */
  grips?: Record<string, Record<string, number[]>>;
}
type Where = Record<string, Record<string, string[] | null>>;
interface Audit {
  chars: Record<string, { self?: Where; effect?: Where }>;
  shared?: Where; opp?: Where;
  unknown: Record<string, { g: number | null; where: string; expr: string }[]>;
}
export type Step = [number, number, number?];
export type Part = Step | { rep: Part[]; counts: number[]; def: number } | { opts: Part[][]; counts: number[]; def: number }
  | { hold: Step; frames: [number, number] | null; once?: boolean };
/** [stick ('' at rest; 'super jump …' when only a super jump plays it), group, animation, hit record (-1: unknown)] */
export type NormalPlay = [string, number, number, number];
/** a move of the character's arcade move list (move_list.js, tools/move_list.py) */
export interface ListMove {
  section: string; name: string; input?: string; air?: boolean; level?: number | null;
  routine?: string; sp?: number | null;
  /** what it plays, in order; the first is the one to show */
  anims: [number, number][];
  /** a sequence of move_sequences.js that plays it: [section key, move index] */
  seq?: [string | number, number] | null;
  variants?: { label: string; anims: [number, number][] }[] | null;
  source?: string; note?: string;
}
/** a hit record the move code sets, and the cases that set it ('' when every case does) */
export type RecUse = [number, string];
export interface Sequence { name: string; note: string; variants: { label: string; note?: string; steps: Part[]; recs?: RecUse[] }[] }

declare global {
  interface Window {
    MVC2_SPRITE_INDEX?: [number, string][];
    MVC2_SPRITES?: Record<number, CharData>;
    MVC2_MOVE_NAMES?: Record<number, { sp: Record<string, string>; at: Record<string, string> }>;
    MVC2_SEQUENCES?: Record<number, Record<string, Sequence[]>>;
    MVC2_ANIM_AUDIT?: Audit;
    MVC2_NORMALS?: Record<number, Record<string, NormalPlay[]>>;
    MVC2_ANIM_RECS?: Record<number, Record<string, RecUse[]>>;
    MVC2_MOVE_LIST?: Record<number, ListMove[]>;
    MVC2_ANIM_GROUPS?: Record<number, AnimGroups>;
    MVC2_PALETTES?: Record<number, PalInfo>;
    MVC2_EFFECTS?: Record<number, Effect[]>;
    MVC2_OVERLAYS?: Record<number, Overlay[]>;
  }
}

/** a script beside the page; a missing one resolves too (the page says what it lacks) */
export const loadScript = (src: string) => new Promise<boolean>(res => {
  const s = document.createElement('script'); s.src = src;
  s.onload = () => res(true); s.onerror = () => { s.remove(); res(false); };
  document.head.appendChild(s);
});
/** the data that isn't per character, in order (the hand-read sequences replace generated ones);
 *  each file loads once */
let shared: Promise<void> | null = null;
export const loadShared = () => shared ??= (async () => {
  for (const f of ['move_names.js', 'move_sequences.js', 'move_sequences_hand.js', 'anim_audit.js', 'move_list.js', 'move_effects.js', 'palette_names.js', 'anim_groups.js', 'sprites/index.js']) await loadScript(f);
})();
const chars = new Map<number, Promise<CharData | null>>();
export function loadChar(i: number): Promise<CharData | null> {
  let p = chars.get(i);
  if (!p) {
    p = (async () => {
      if (!window.MVC2_SPRITES?.[i]) await loadScript(`sprites/PL${i.toString(16).toUpperCase().padStart(2, '0')}.js`);
      return window.MVC2_SPRITES?.[i] ?? null;
    })();
    chars.set(i, p);
  }
  return p;
}
export async function inflate(b64: string) {
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const st = new Blob([bin]).stream().pipeThrough(new DecompressionStream('deflate'));
  return new Uint8Array(await new Response(st).arrayBuffer());
}

export const BTN = ['LP', 'MP', 'HP', 'LK', 'MK', 'HK'];
export const ATCK = ['Stand LP', 'Stand MP', 'Stand HP', 'Stand LK', 'Stand MK', 'Stand HK', 'Crouch LP', 'Crouch MP', 'Crouch HP', 'Crouch LK', 'Crouch MK', 'Crouch HK', 'Jump LP', 'Jump MP', 'Jump HP', 'Jump LK', 'Jump MK', 'Jump HK'];
export const GROUPS = ['Standing and walking', 'Jumping', 'Dashing', 'Crouching', 'Turning round', 'Guarding', 'Guarding in the air', 'Standing punches', 'Standing kicks', 'Crouching punches', 'Crouching kicks', 'Jumping punches', 'Jumping kicks', 'Hit and knocked down', 'Dizzy', 'Throws', 'Being thrown', 'Getting up', 'Entrance', 'Win poses', 'Launcher and command normals', 'Special moves', 'Hyper combos', 'Effects', 'Team change', 'Group 25', 'Flying'];
const GUARD: Record<number, string> = { 0: 'Mid', 2: 'Overhead', 4: 'Low', 8: 'Unblockable' };
export const names = (C: CharData) => window.MVC2_MOVE_NAMES?.[C.id] ?? { sp: {}, at: {} };
export const recName = (C: CharData, k: number) => k < 18 ? ATCK[k] : (names(C).at[k] || '');

// ---- colours (palette_names.js): six colours of 8 lines, the status sets, the effect lines ----
export interface PalInfo { count: number; col_cnt: number; ef_first: number; subs: Record<string, [string, number]>; ef: Record<string, string> }
export const COLOURS = ['LP', 'LK', 'HP', 'HK', 'A1', 'A2'];
export const STATUS = ['Burning (dark)', 'Burning (light)', 'Shocked (dark)', 'Shocked (light)', 'Dark burning (dark)', 'Dark burning (light)', 'Kinetic charge (dark)', 'Kinetic charge (light)'];
export const palInfo = (C: CharData): PalInfo => window.MVC2_PALETTES?.[C.id]
  ?? { count: C.palettes.length, col_cnt: 1, ef_first: Math.min(C.palettes.length, 56), subs: {}, ef: {} };
/** The status colours as the game shows them (pl_char.c pl_color_set): the engine copies a
 *  status set over the body lines every frame, the dark and the light set on alternate game
 *  frames (game_timer0 & 1), so they flicker; 8 and 9 fill the body with one colour. */
export const STATUS_FX: { name: string; sets?: [number, number]; flash?: string; code: number }[] = [
  { name: 'Burning', sets: [0, 1], code: 3 },
  { name: 'Shocked', sets: [2, 3], code: 4 },
  { name: 'Dark burning', sets: [4, 5], code: 5 },
  { name: 'Kinetic charge', sets: [6, 7], code: 6 },
  { name: 'Struck flash (shocked and dark burning light)', sets: [3, 5], code: 7 },
  { name: 'White flash', flash: 'fff', code: 8 },
  { name: 'Red flash', flash: 'f00', code: 9 },
];
/** colour: the button's block (0-5); status: -1 none, 0-7 one status set held, 100+k STATUS_FX[k]
 *  as the game plays it; force: one palette for every cell (-1: each cell's own line) */
export type Col = { colour: number; status: number; force: number };
/** palette numbers past the data's: a flash fills the body with one colour */
export const FLASH = 1000;
/** the palette a sprite cell of this line is drawn with, on an even or odd game frame */
/** lines: the palette lines the game's code recolours for an animation nothing plays (linesOf).
 *  A line past a colour's 8 (Blackheart's 23/10 has 26) is the same line of a palette further
 *  along the game's window, another player's (sprite.c: col_no * 16 + the cell's line): it is
 *  drawn with the character's own, line & 7 */
export function palFor(C: CharData, col: Col, line: number, odd = false, lines?: AnimLines | null) {
  if (col.force >= 0) return col.force;
  const P = palInfo(C);
  if (col.status >= 0 && line < P.col_cnt) {
    if (col.status < 100) return 48 + col.status * P.col_cnt + line;
    const fx = STATUS_FX[col.status - 100];
    if (fx?.flash) return FLASH + col.status - 100;
    if (fx?.sets) return 48 + fx.sets[odd ? 1 : 0] * P.col_cnt + line;
  }
  const own = line < 8 ? line : line & 7, rc = lines?.[line]?.[col.colour] ?? lines?.[own]?.[col.colour];
  if (rc != null && rc < C.palettes.length) return rc;
  const i = col.colour * 8 + own;
  return i < C.palettes.length ? i : col.colour * 8;
}
/** whether the colours change from one game frame to the next */
export const flickers = (col: Col) => col.force < 0 && col.status >= 100 && !!STATUS_FX[col.status - 100]?.sets;
/** a palette's 16 colours as 48 hex digits, with the user's edits; a flash's is its colour */
export function palHex(C: CharData, edits: Edits, i: number) {
  if (i >= FLASH) { const fx = STATUS_FX[i - FLASH]; return '000' + (fx?.flash ?? 'fff').repeat(15); }
  return edits[i] ?? C.palettes[i] ?? C.palettes[0];
}
/** palettes the user has changed in the colour editor: palette number -> 48 hex digits */
export type Edits = Record<number, string>;
/** a palette's name: "HP colour, line 1: Hadouken" */
export function palName(C: CharData, i: number) {
  const P = palInfo(C);
  if (i < 48) { const l = i % 8, n = P.subs[l]?.[0]; return `${COLOURS[i >> 3]} colour, line ${l}${l === 0 && !n ? ': body' : n ? ': ' + n : ''}`; }
  if (i < P.ef_first) { const k = i - 48, set = Math.floor(k / P.col_cnt); return `Status: ${STATUS[set] ?? 'set ' + set}${P.col_cnt > 1 ? ' (body line ' + (k % P.col_cnt) + ')' : ''}`; }
  return `Effect line ${i - P.ef_first}${P.ef[i] ? ': ' + P.ef[i] : ''}`;
}
/** the palette lines the frames' sprites use, with how many cells */
export function linesUsed(C: CharData, frames: Frame[]) {
  const m = new Map<number, number>();
  frames.forEach(f => { const s = C.sprites[f[1] & 0x7fff]; if (s) s.forEach(c => m.set(c[4] ?? 0, (m.get(c[4] ?? 0) || 0) + 1)); });
  return m;
}

// ---- animations ----
export const animAt = (C: CharData, g: number, i: number) => (C.groups[g] || [])[i] || 0;
/** an animation followed through what it goes on to, stopping at a loop */
export function chain(C: CharData, p: number) {
  const frames: Frame[] = [], seen = new Set<number>(), at = new Map<number, number>(); let loops = false, loopAt = 0;
  const of = (q: number) => C.anims[q] ?? C.leftover?.[q];
  while (p && !seen.has(p) && of(p)) {
    seen.add(p); at.set(p, frames.length); const [fr, nx] = of(p)!; frames.push(...fr); p = nx;
    if (p && seen.has(p)) { loops = true; loopAt = at.get(p) || 0; }
  }
  // loopAt: the frame the chain goes back to (Iron Man's 22/1 loops on its firing block, not
  // the cannon's catch at its start)
  return { frames, loops, loopAt };
}
export const fbox = (C: CharData, f: Frame) => {
  const n = parseInt(f[2].substr(36, 2), 16) | parseInt(f[2].substr(38, 2), 16) << 8;
  return C.frame_boxes[n] || [0, 0, 0, 0, 0, 0, 0, 0];
};
export const attackFlag = (f: Frame) => parseInt(f[2].substr(20, 2), 16);
export const hasHit = (C: CharData, f: Frame) => { const b = fbox(C, f); return (b[0] & 0x1fff) || (b[1] & 0x1fff); };
/** how many frames an animation frame is shown: one of length 0 is passed over (pl_char_move and
 *  pl_char_set step on while cg_ctr is 0) */
export const dur = (f: Frame) => f[0] === 255 ? 1 : f[0];

// ---- the animation audit (anim_audit.js): what can play each animation ----
export interface Aud { by: Map<number, [string, string][]>; unk: Record<number, { g: number | null; where: string; expr: string }[]>; st: Map<number, 'unused' | 'undetermined'> }
const whereIs = (C: CharData, p: number) => {
  for (const [g, l] of C.groups.entries()) if (l) { const i = l.indexOf(p); if (i >= 0) return g + '/' + i; }
  return '';
};
const flat = (steps: Part[]): Step[] => {
  const o: Step[] = [];
  steps.forEach(x => {
    if (Array.isArray(x)) o.push(x); else if ('hold' in x) o.push(x.hold);
    else if ('rep' in x) o.push(...flat(x.rep)); else x.opts.forEach(q => o.push(...flat(q)));
  });
  return o;
};
export function buildAudit(C: CharData): Aud | null {
  const A = window.MVC2_ANIM_AUDIT; if (!A) return null;
  const by = new Map<number, [string, string][]>();
  const add = (p: number, how: string, where: string) => {
    if (!p) return; if (!by.has(p)) by.set(p, []);
    const l = by.get(p)!; if (l.length < 6 && !l.some(x => x[0] === how && x[1] === where)) l.push([how, where]);
  };
  const noShared = new Set(animGroups(C)?.no_shared || []);
  const from = (src: Where | undefined, how: string, skip?: Set<number>) => {
    for (const g in src || {}) if (!skip?.has(+g)) for (const i in src![g]) { const p = animAt(C, +g, +i); (src![g][i] || ['']).forEach(w => add(p, how, w)); }
  };
  const ch = A.chars[C.id] || {};
  from(ch.self, 'its own code'); from(ch.effect, 'its effect objects'); from(A.shared, 'the shared engine code', noShared); from(A.opp, 'a thrower\'s code', noShared);
  if (!noShared.has(16)) (C.caught || []).forEach(i => add(animAt(C, 16, i), 'a thrower\'s hold table', ''));
  // the animations read by hand from the code (anim_groups.js used)
  const G = animGroups(C);
  G?.used?.forEach(u => u.anims.forEach(([g, i]) => add(animAt(C, g, i), 'the code, read by hand', u.code)));
  for (const [k, l] of Object.entries(window.MVC2_NORMALS?.[C.id] || {})) l.forEach((n, j) => add(animAt(C, n[1], n[2]), 'a normal\'s button', normalName(k, n, j === 0)));
  for (const sec of Object.values(window.MVC2_SEQUENCES?.[C.id] || {})) for (const m of sec) for (const v of m.variants)
    flat(v.steps).forEach(([g, i]) => add(animAt(C, g, i), 'a move the sequence tool ran', m.name));
  // an animation that one in use continues into is in use
  let grew = true;
  while (grew) {
    grew = false;
    for (const p of [...by.keys()]) {
      let q = p; const seen = new Set<number>();
      while (q && C.anims[q] && !seen.has(q)) {
        seen.add(q); const nx = C.anims[q][1];
        if (nx && !by.has(nx)) { add(nx, 'the animation before it', whereIs(C, p)); grew = true; }
        q = nx;
      }
    }
  }
  const unk: Aud['unk'] = {};
  [...(A.unknown[C.id] || []), ...(A.unknown.shared || [])].forEach(u => {
    if (u.g == null || (u.g === 16 && C.caught)) return; (unk[u.g] = unk[u.g] || []).push(u);
  });
  // what the animation list sorted by other means (the move list, effects): its item
  G?.groups.forEach(gr => gr.items.forEach(it => it.anims.forEach(([g, i]) => { const p = animAt(C, g, i); if (p && !by.has(p)) add(p, 'the move', it.name); })));
  const st: Aud['st'] = new Map();
  // the animation list's unsorted entries are what nothing plays (it knows the engine's stores that
  // are overwritten before they show, like act_get_up's 17/1)
  G?.unsorted.forEach(u => { const p = animAt(C, u.anim[0], u.anim[1]); if (p) { by.delete(p); st.set(p, u.state || 'unused'); } });
  return { by, unk, st };
}
export type AuditState = { state: 'used'; hits: [string, string][] } | { state: 'maybe' | 'unused'; unk: Aud['unk'][number] };
export function auditOf(C: CharData, A: Aud | null, g: number, i: number): AuditState | null {
  if (!A) return null; const p = animAt(C, g, i); if (!p) return null;
  const hits = A.by.get(p); if (hits) return { state: 'used', hits };
  const s = A.st.get(p); if (s) return s === 'unused' ? { state: 'unused', unk: [] } : { state: 'maybe', unk: A.unk[g] || [] };
  return A.unk[g] ? { state: 'maybe', unk: A.unk[g] } : { state: 'unused', unk: [] };
}
export const auditClass = (C: CharData, A: Aud | null, g: number, i: number) => { const a = auditOf(C, A, g, i); return !a || a.state === 'used' ? '' : a.state; };
export function auditTitle(C: CharData, A: Aud | null, g: number, i: number) {
  const a = auditOf(C, A, g, i); if (!a) return '';
  if (a.state === 'used') return 'Played by ' + a.hits.map(([h, w]) => h + (w ? ' (' + w + ')' : '')).join('; ');
  const why = animGroups(C)?.unsorted.find(u => animAt(C, u.anim[0], u.anim[1]) === animAt(C, g, i))?.why;
  if (why) return (a.state === 'maybe' ? 'Undetermined: ' : 'Never played: ') + why;
  if (a.state === 'maybe') return 'Not found in the code, but this group is also set by a number the audit could not work out: ' + a.unk.slice(0, 3).map(u => u.expr + ' in ' + u.where).join('; ');
  return 'Not found: no code sets this animation and none continues into it';
}
/** every animation once ([group, entry] of its first entry), with nothing found playing it, or unclear */
export function auditLists(C: CharData, A: Aud) {
  const all = new Map<number, [number, number]>();
  C.groups.forEach((l, g) => (l || []).forEach((p, i) => { if (p && !all.has(p)) all.set(p, [g, i]); }));
  const un: [number, number][] = [], mb: [number, number][] = [];
  all.forEach(([g, i]) => { const s = auditClass(C, A, g, i); if (s === 'unused') un.push([g, i]); else if (s === 'maybe') mb.push([g, i]); });
  return { un, mb, total: all.size };
}

// ---- the normals: what each button plays (MVC2_NORMALS, from the character's atck_set routine) ----
export const ROWS = ['Stand', 'Crouch', 'Jump'];
/** 'row/pk/strength' → what that button plays, the stick at rest first; without the data, the
 *  numbering most characters use (group 7 + row × 2 + pk, entry = strength) */
export function normalGrid(C: CharData): Record<string, NormalPlay[]> {
  const N = window.MVC2_NORMALS?.[C.id]; if (N) return N;
  const o: Record<string, NormalPlay[]> = {};
  for (let r = 0; r < 3; r++) for (let pk = 0; pk < 2; pk++) for (let no = 0; no < 3; no++) {
    const g = 7 + r * 2 + pk; if (animAt(C, g, no)) o[`${r}/${pk}/${no}`] = [[r === 1 ? '↓' : '', g, no, r * 6 + pk * 3 + no]];
  }
  return o;
}
/** a normal's name: "Stand HP", "→ + Stand HP", "Super jump LP" */
export function normalName(key: string, n: NormalPlay, first: boolean) {
  const [r, pk, no] = key.split('/').map(Number), b = BTN[pk * 3 + no];
  const sj = n[0].startsWith('super jump'), st = n[0].replace(/^super jump ?/, '');
  return (first || !st ? '' : st + ' + ') + (sj ? 'Super jump' : ROWS[r]) + ' ' + b;
}
/** the buttons that play this animation (entries sharing it count): [name, hit record] */
export function normalsPlaying(C: CharData, g: number, i: number): [string, number][] {
  const p = animAt(C, g, i); if (!p) return [];
  const o: [string, number][] = [];
  for (const [k, l] of Object.entries(normalGrid(C))) l.forEach((n, j) => { if (animAt(C, n[1], n[2]) === p) o.push([normalName(k, n, j === 0), n[3]]); });
  return o;
}

// ---- a group's buttons: entries that play the same animation share one, labelled "17–19" or "4, 9" ----
export const spans = (ix: number[]) => {
  const r: [number, number][] = [];
  ix.forEach(i => { const l = r[r.length - 1]; if (l && l[1] + 1 === i) l[1] = i; else r.push([i, i]); });
  return r.map(([a, b]) => a === b ? '' + a : b === a + 1 ? a + ', ' + b : a + '–' + b).join(', ');
};
export function entries(C: CharData, gr: number, from = 0) {
  const seen = new Map<number, number[]>();
  (C.groups[gr] || []).forEach((p, i) => { if (i < from || !p) return; if (!seen.has(p)) seen.set(p, []); seen.get(p)!.push(i); });
  return [...seen.values()].map(ix => ({ ix, lab: spans(ix) }));
}
/** the entries sharing this one's animation, as its button shows them */
export const aliasOf = (C: CharData, gr: number, ix: number) => entries(C, gr).find(e => e.ix.includes(ix));

// ---- sequences: animations the move code plays one after another (move_sequences.js) ----
/* A step is [group, animation, first frame?], or a part the game can repeat:
   {rep:[steps], counts, def}   the steps played n times, n one of counts
   {opts:[[steps]...], counts, def}   opts[k] is the part when counts[k] animations play
   {hold:step, frames:[least, most]}   one animation played again and again while a timer of
       that many frames runs (null: the timer is set outside the move code)
   Each can be set to a count the game allows; def is what plays without pressing buttons. */
export const seqList = (C: CharData, key: string | number): Sequence[] => window.MVC2_SEQUENCES?.[C.id]?.[key] || [];
/** a variant that needs an animation this character does not have is a case the game never reaches */
export const seqOk = (C: CharData, v: Sequence['variants'][number]) => flat(v.steps).every(([g, i]) => animAt(C, g, i));
export const repeats = (v: Sequence['variants'][number]) => v.steps.some(x => !Array.isArray(x));
const animLen = (C: CharData, g: number, i: number, from?: number) => {
  const p = animAt(C, g, i); return p ? chain(C, p).frames.slice(from || 0).reduce((t, f) => t + dur(f), 0) : 1;
};
export type Blk = { kind: 'rep' | 'opts' | 'hold'; x: Exclude<Part, Step>; counts: number[]; def: number; L?: number };
function blocks(C: CharData, v: Sequence['variants'][number]): Blk[] {
  return v.steps.filter((x): x is Exclude<Part, Step> => !Array.isArray(x)).map(x => {
    if ('rep' in x) return { kind: 'rep', x, counts: x.counts, def: x.def };
    if ('opts' in x) return { kind: 'opts', x, counts: x.counts, def: x.def };
    const L = animLen(C, ...x.hold);
    // set once and played on (looping, or its last frame held) for the frames the code waits
    if (x.once && x.frames) {
      const [lo, hi] = x.frames;
      return { kind: 'hold', x, L, counts: Array.from({ length: hi - lo + 1 }, (_, k) => lo + k), def: lo };
    }
    if (!x.frames) return { kind: 'hold', x, L, counts: Array.from({ length: 12 }, (_, k) => k + 1), def: 1 };
    // the animation is set again each time it ends until the timer runs out: the last play is cut short
    const lo = Math.max(1, Math.ceil(x.frames[0] / L)), hi = Math.max(lo, Math.ceil(x.frames[1] / L));
    return { kind: 'hold', x, L, counts: Array.from({ length: hi - lo + 1 }, (_, k) => lo + k), def: lo };
  });
}
function expand(v: Sequence['variants'][number], cs: number[]) {
  const out: { s: Step; blk?: number; r?: number; len?: number }[] = []; let b = 0;
  v.steps.forEach(x => {
    if (Array.isArray(x)) { out.push({ s: x }); return; }
    const n = cs[b], blk = b++;
    if ('rep' in x) { for (let r = 0; r < n; r++) flat(x.rep).forEach(s => out.push({ s, blk, r })); }
    else if ('opts' in x) (x.opts[x.counts.indexOf(n)] || []).forEach((s, r) => out.push({ s: s as Step, blk, r }));
    else if (x.once) out.push({ s: x.hold, blk, r: 0, len: n });
    else for (let r = 0; r < n; r++) out.push({ s: x.hold, blk, r });
  });
  return out;
}
export const nearest = (list: number[], n: number) => list.reduce((a, c) => Math.abs(c - n) < Math.abs(a - n) ? c : a, list[0]);

// ---- a move: one animation (and what it goes on to) or a sequence ----
export interface SeqPart { g: number; i: number; from: number; at: number; n: number; blk?: number; r?: number; after?: boolean }
export interface Move {
  frames: Frame[]; loops: boolean;
  gr?: number; ix?: number;
  seq?: { s: Sequence; v: Sequence['variants'][number]; parts: SeqPart[]; B: Blk[]; cs: number[]; id: [string, number, number] };
  /** effects drawn with the move: each from game frame `at`, offset `pos` (facing right), its
   *  cells' palette lines moved by `pal` */
  fx?: FxLayer[];
  /** a move of the move list (its sequence, when it has one, is in seq too) */
  list?: { m: ListMove; n: number; v: number };
  /** an item of the animation catalogue */
  item?: { g: number; n: number; it: AnimItem };
  /** drawings played on their own, not one of the game's animations: a run of numbers, d game
   *  frames each, or the leftover timed frames at an offset */
  run?: { a: number; b: number; d: number } | { off: number };
  /** a showcase: a custom move (showcase.ts) */
  show?: { n: number; name: string; note: string };
  /** each frame's first game frame, the total, the first and past-the-last active game frames */
  starts: number[]; total: number; first: number; lastA: number; held: boolean;
  /** the frame the move has ended by: frames from here on are the character standing while
   *  its projectiles fly on (Sentinel Force's drones), not part of the move */
  after?: number;
  /** game frames marked no-cancel */
  ranges: [number, number][];
}
// ---- effects (move_effects.js, tools/move_effects.py): what each move's code spawns ----
export interface Effect {
  move: string; name: string; player: [number, number][];
  at: { anim: [number, number] | null; frame: number | null; event: string | null } | null;
  effect: string; anims: [number, number][]; hit_anims?: [number, number][];
  /** game units from the player, facing right, y up */
  pos: [number, number] | null; spd?: [number, number]; follows?: boolean;
  pal: number | null; pal_expr?: string; layer: 'front' | 'back' | null; note: string;
  /** the layer holds against every fighter, not only its maker: a draw priority of its own,
   *  nearer or further than every player's (disp.c prio_z) */
  layer_all?: boolean;
  /** the code sets the piece's own facing, away from the player when he faces right (disp_dir:
   *  Fatal Claw's slash behind him) */
  turned?: boolean;
  /** the code gives the piece a facing of its own that doesn't follow the player's (disp_dir set
   *  to a constant: Fatal Claw's slashes): with him facing left it faces as `turned` says for him
   *  facing right, so drawn mirrored relative to him the other way */
  fixed?: boolean;
  when?: string; delay?: number; anim_delay?: number; engine?: boolean; static?: boolean;
  /** projectile (flies off or hits), particle (only to be seen), body (part of the player); a label to show; what was assumed to place it */
  /** the same piece made at more than one place (game units); pos is the first */
  places?: [number, number][];
  kind?: 'projectile' | 'particle' | 'body'; label?: string; assumed?: string; afterimage?: boolean;
  /** keep playing its animations over (a showcase's) */
  loop?: boolean;
  /** what the piece did frame by frame from the call, as the code ran it (tools/move_effects.py) */
  tl?: Timeline;
  /** the move waits for this effect to say it is done: the player holds his animation as long as
   *  it lasts, or (a number) until that many frames after it is made, when it says so before its end */
  waits?: boolean | number;
  /** made by the code but never shown in the run (a mark for a case the move does not reach) */
  unseen?: boolean;
  /** made again every this many frames while the move stays in that animation (a timer the code resets) */
  every?: number;
  /** other courses the piece can take (random numbers drawn differently): the n-th time it is made, the n-th */
  tls?: Timeline[];
  /** made again at each mark of the animation its test waits for (the branch neither moves the state on nor sets an animation) */
  repeat?: boolean;
}
/** e: animation events in order, [frame, group, animation, from frame] a set and [frame, -n] n
 *  frames of stepping; v: [from, to) frames shown; p: [frame, x, y, dx, dy] places (game units) */
export interface Timeline { e: number[][]; v: [number, number][]; p: [number, number, number, number, number][];
  /** [frame, zoom record] the effect's code picked itself, over its frames' own (from then, until it sets an animation) */
  z?: [number, number][];
  /** [frame, x, y]: the size the piece is drawn at from then (its work's scale; 1 before the first) */
  s?: [number, number, number][];
  /** [frame, alpha]: how solid the piece is drawn from then (its work's alpha, sprite.c spr.trnsl;
   *  1 before the first) */
  a?: [number, number][] }
/** an effect the shared code keeps with the character all round, run against each of his
 *  animations: what it shows while that animation plays from its start */
export interface Overlay { effect: string; piece: number; label: string | null; layer: 'front' | 'back' | null; pal: number | null; anims: Record<string, Timeline> }
export type FxKind = 'projectile' | 'particle' | 'body';
/** which layer an effect is drawn in: the tool's kind, else whether it hits or flies */
const overlayName = (o: Overlay) => o.label && !/^Always-on effect$/.test(o.label) ? o.label : 'Overlay ' + o.effect.replace(/_set$/, '');
export const fxKind = (e: Effect): FxKind => e.kind ? (e.kind === 'projectile' ? 'projectile' : 'particle')
  : e.hit_anims?.length || /\bhits\b/.test(e.note) || (e.spd && !e.follows) ? 'projectile' : 'particle';
export const effectsOf = (C: CharData): Effect[] => window.MVC2_EFFECTS?.[C.id] || [];
/** game units to sprite dots (DOT_X(n) = n * 5/3, DOT_Y(n) = n * 15/7) */
const dots = (v: [number, number]): [number, number] => [v[0] * 3 / 5, v[1] * 7 / 15];
export interface FxLayer { e: Effect; name: string; kind: FxKind; placed: boolean; frames: Frame[]; starts: number[]; total: number; loops: boolean; at: number; pos: [number, number]; spd: [number, number]; pal: number; front: boolean;
  /** drawn mirrored: a piece the code turns away from the player (Effect.turned) */
  turned?: boolean;
  /** played from its timeline: each game frame from `at`, what it shows and where (dots), or null */
  seq?: ({ fr: Frame; x: number; y: number; sx?: number; sy?: number; alpha?: number } | null)[] }
/** a timeline played against the character's animations, for n frames: as pl_char.c steps them.
 *  openEnd: a timeline whose recording ended while the piece still showed keeps showing, its
 *  animation stepping on (a round-long overlay, Magneto's cape, through a stance longer than the
 *  recording) */
export function playTimeline(C: CharData, tl: Timeline, n: number, openEnd = false) {
  const ops: [number, number[]][] = [];
  tl.e.forEach(ev => { if (ev.length === 2) { for (let k = 0; k < -ev[1]; k++) ops.push([ev[0] + k, []]); } else ops.push([ev[0], ev]); });
  let p = 0, fi = 0, ctr = 0, oi = 0;
  const cur = () => C.anims[p]?.[0]?.[fi];
  const adv = () => { const a = C.anims[p]; if (!a) return; if (fi + 1 < a[0].length) fi++; else if (a[1] && C.anims[a[1]]) { p = a[1]; fi = 0; } ctr = cur()?.[0] ?? 1; };
  const set = (g: number, i: number, st: number) => {
    p = animAt(C, g, i); if (!p || !C.anims[p]) { p = 0; return; }
    fi = Math.max(0, Math.min(st, C.anims[p][0].length - 1)); ctr = cur()![0];
    for (let k = 0; !ctr && k < 256; k++) adv();
  };
  const step = () => { if (!p) return; ctr = (ctr - 1) & 0xff; for (let k = 0; !ctr && k < 256; k++) adv(); };
  const out: ({ fr: Frame; x: number; y: number; sx?: number; sy?: number; alpha?: number } | null)[] = [];
  let zi = 0, zv = -1, si = 0, sx = 1, sy = 1, ai = 0, al = 1;
  const end = Math.max(0, ...ops.map(o => o[0] + 1), ...tl.v.map(r => r[1]));
  const vis = tl.v.map(r => [r[0], r[1]]);
  if (openEnd && vis.length && vis[vis.length - 1][1] >= end) vis[vis.length - 1][1] = Infinity;
  for (let f = 0; f < n; f++) {
    while (oi < ops.length && ops[oi][0] <= f) { const o = ops[oi++][1]; if (o.length) { set(o[1], o[2], o[3]); zv = -1; } else step(); }
    if (openEnd && f >= end) step();
    while (tl.z && zi < tl.z.length && tl.z[zi][0] <= f) zv = tl.z[zi++][1];
    while (tl.s && si < tl.s.length && tl.s[si][0] <= f) { sx = tl.s[si][1]; sy = tl.s[si++][2]; }
    while (tl.a && ai < tl.a.length && tl.a[ai][0] <= f) al = tl.a[ai++][1];
    const shown = vis.some(([a, b]) => f >= a && f < b);
    let fr = p ? cur() : null;
    if (!shown || !fr) { out.push(null); continue; }
    if (zv >= 0) fr = [fr[0], fr[1], fr[2].slice(0, 26) + zv.toString(16).padStart(2, '0') + fr[2].slice(28)] as Frame;
    let sg = tl.p[0]; tl.p.forEach(q => { if (q[0] <= f) sg = q; });
    const x = sg ? sg[1] + sg[3] * (f - sg[0]) : 0, y = sg ? sg[2] + sg[4] * (f - sg[0]) : 0;
    out.push({ fr, x: x * 3 / 5, y: y * 7 / 15, ...(sx !== 1 || sy !== 1 ? { sx, sy } : {}), ...(al !== 1 ? { alpha: al } : {}) });
  }
  return out;
}
/** a layer's frame and place at game frame t of the move, or null before it starts or after it ends */
export function fxFrame(L: FxLayer, t: number) {
  if (L.seq) return t - L.at >= 0 ? L.seq[t - L.at] ?? null : null;
  let e = t - L.at; if (e < 0) return null;
  if (e >= L.total) { if (!L.loops || !L.total) return null; }
  const k0 = L.loops && L.total ? e % L.total : e;
  let k = 0; L.starts.forEach((s, j) => { if (k0 >= s) k = j; });
  return { fr: L.frames[k], x: L.pos[0] + L.spd[0] * e, y: L.pos[1] + L.spd[1] * e };
}
/** the frame of these frames where an effect's condition is first met: its own frame count, the
 *  animation's end, or the frame whose mark (cg_type, cg_prm) the code waits for */
function spawnAt(fr: Frame[], st: number[], ev: string | null, frame: number | null, len: number, pass = len) {
  if (frame != null) return frame;
  if (!ev) return 0;
  // (the end of its first play: one set once and played on ends then, Sentinel Force's 21/22)
  len = Math.min(len, pass);
  // the animation's end: pl_char_move < 0, or written !( pl_char_move >= 0 )
  const end = (/pl_char_move\(pl_w\) < 0/.test(ev) && !/!\( pl_char_move\(pl_w\) < 0/.test(ev)) || /!\( pl_char_move\(pl_w\) >= 0 \)/.test(ev);
  const byte = /cg_type/.test(ev) ? 1 : /cg_prm/.test(ev) ? 0 : -1;
  if (byte < 0) return end ? len : 0;
  const v = (f: Frame) => parseInt(f[2].substr(byte * 2, 2), 16);
  const eq = ev.match(/cg_\w+ == (\d+)/), and = ev.match(/cg_\w+ & (\d+)/), not = /!pl_w->cg_(type|prm)\b/.test(ev);
  const k = fr.findIndex(f => eq ? v(f) === +eq[1] : and ? (v(f) & +and[1]) !== 0 : not ? v(f) === 0 : v(f) !== 0);
  return k < 0 ? (end ? len : 0) : st[k];
}
/** every frame an effect is made at: the first its test is met, or for one made at each mark
 *  (Storm's Lightning Storm, a ring of sparks each time 21/4 reaches its mark), all of them */
function spawnsAt(fr: Frame[], st: number[], e: Effect, len: number, pass = len) {
  const ev = e.at?.event ?? null, first = spawnAt(fr, st, ev, e.at?.frame ?? null, len, pass);
  if (e.every) {       // made again each time a timer runs out (Magneto's Magnetic Tempest: a rock every 2 frames)
    const out: number[] = [];
    for (let t = first; t < len && out.length < 64; t += e.every) out.push(t);
    return out.length ? out : [first];
  }
  if (!e.repeat || !ev || e.at?.frame != null) return [first];
  const byte = /cg_type/.test(ev) ? 1 : /cg_prm/.test(ev) ? 0 : -1;
  if (byte < 0) return [first];
  const v = (f: Frame) => parseInt(f[2].substr(byte * 2, 2), 16);
  const eq = ev.match(/cg_\w+ == (\d+)/), and = ev.match(/cg_\w+ & (\d+)/), not = /!pl_w->cg_(type|prm)\b/.test(ev);
  const out: number[] = [];
  fr.forEach((f, k) => { if (out.length < 32 && (eq ? v(f) === +eq[1] : and ? (v(f) & +and[1]) !== 0 : not ? v(f) === 0 : v(f) !== 0)) out.push(st[k]); });
  return out.length && !not ? out : [first];
}
/** the effects a move's animations spawn, as layers: parts are the animations in the move, each from frame `at` of it */
export function moveFx(C: CharData, frames: Frame[], starts: number[], total: number, parts: { g: number; i: number; at: number; n: number; from?: number; after?: boolean }[], extra: Effect[] = []): FxLayer[] {
  const out: FxLayer[] = [], seen = new Set<string>();
  const E = [...effectsOf(C).filter(e => e.anims.length && !e.engine && !e.unseen), ...extra];
  const inMove = new Set(parts.map(p => animAt(C, p.g, p.i)));
  parts.forEach(pt => {
    const pp = animAt(C, pt.g, pt.i); if (!pp) return;
    const fr = frames.slice(pt.at, pt.at + pt.n), st = starts.slice(pt.at, pt.at + pt.n).map(x => x - starts[pt.at]);
    const len = pt.at + pt.n < frames.length ? starts[pt.at + pt.n] - starts[pt.at] : total - starts[pt.at];
    const pass = chain(C, pp).frames.slice(pt.from || 0).reduce((t, f) => t + dur(f), 0) || len;
    // what the character's round-long effects show with this animation (his cape, his flames...)
    (window.MVC2_OVERLAYS?.[C.id] || []).forEach(o => {
      const tl = o.anims[pt.g + '/' + pt.i]; if (!tl) return;
      const seq = playTimeline(C, tl, Math.max(0, len), true);
      if (!seq.some(Boolean)) return;
      const e: Effect = { move: 'overlay', name: o.label || 'Overlay', player: [[pt.g, pt.i]], at: null, effect: o.effect,
        anims: tl.e.filter(x => x.length > 2).map(x => [x[1], x[2]] as [number, number]).filter((a, k, l) => l.findIndex(b => b[0] === a[0] && b[1] === a[1]) === k),
        pos: [0, 0], pal: o.pal, layer: o.layer, note: 'kept with the character all round by the shared code; shows what his animation\'s frames ask for', kind: 'body', label: overlayName(o), tl };
      out.push({ e, name: e.label!, kind: 'body', placed: true, frames: [], starts: [], total: 0, loops: false, at: starts[pt.at], pos: [0, 0], spd: [0, 0], pal: o.pal || 0, front: o.layer !== 'back', seq });
    });
    // one scenario of each effect (the first: no button held, the ground...): the others
    // ("button held") place the same pieces longer or elsewhere, and would draw over them
    const when = new Map<string, string>();
    if (pt.after) return;         // standing once the move is over: only the round-long effects
    E.forEach(e => {
      // the animation the call is made in; any it can be made in when the move has not that one
      // (Iron Man's Unibeam: one entry for L's 21/0 and H's 21/1)
      const a = e.at?.anim && inMove.has(animAt(C, ...e.at.anim)) ? [e.at.anim] : e.player;
      if (!a.some(([g, i]) => animAt(C, g, i) === pp)) return;
      const wk = e.move + '|' + e.effect + '|' + JSON.stringify(e.at?.anim);
      if (e.when != null) { if (!when.has(wk)) when.set(wk, e.when); else if (when.get(wk) !== e.when) return; }
      spawnsAt(fr, st, e, len, pass).forEach((off, n) => {
      // made again and again with random numbers drawn differently: each time another course
      const tl = n && e.tls?.length ? e.tls[(n - 1) % e.tls.length] : e.tl;
      const t1 = Math.max(0, starts[pt.at] + off);
      const t0 = tl ? t1 : t1 + (e.delay || 0) + (e.anim_delay || 0);
      // the same effect twice (from two scenarios) is drawn once; pieces of one effect (a beam's
      // trail: the same setter and animation at the same time) differ in their timelines, or in
      // their facing (Fatal Claw's two slashes, one turned each way)
      const key = [e.effect, JSON.stringify(e.anims), JSON.stringify(e.pos), t0, tl ? JSON.stringify([tl.v, tl.p[0], tl.e[0]]) : '', e.turned ? 'turned' : ''].join('|'); if (seen.has(key)) return; seen.add(key);
      const fs: Frame[] = []; let loops = false;
      e.anims.forEach(([g, i]) => { const q = animAt(C, g, i); if (q) { const c = chain(C, q); fs.push(...c.frames); loops = c.loops; } });
      if (!fs.length) return;
      let t = 0; const ss = fs.map(f => { const s = t; t += dur(f); return s; });
      if (tl) {         // played as the code ran it: its own animations, shown and placed frame by frame
        // (one the move waits on plays to its end: waitHolds lengthens the move to match)
        const seq = playTimeline(C, tl, Math.max(0, total - t0, e.waits ? Math.max(0, ...tl.v.map(r => r[1])) : 0));
        if (seq.some(Boolean)) out.push({ e, name: e.label || e.name, kind: fxKind(e), placed: true, frames: fs, starts: ss, total: t,
          loops: false, at: t0, pos: dots(e.pos || [0, 0]), spd: [0, 0], pal: e.pal || 0, front: e.layer !== 'back', seq, ...(e.turned ? { turned: true } : {}) });
        return;
      }
      (e.places?.length ? e.places : [e.pos]).forEach(at => out.push({ e, name: e.label || e.name, kind: fxKind(e), placed: !!at, frames: fs, starts: ss, total: t,
        loops: loops || !!e.spd || !!e.loop, at: t0, pos: dots(at || [0, 0]), spd: dots(e.spd || [0, 0]), pal: e.pal || 0, front: e.layer !== 'back', ...(e.turned ? { turned: true } : {}) }));
      });
    });
  });
  return out;
}
/** what each effect animation is: names of the moves that spawn it, by animation offset */
export function effectNames(C: CharData) {
  const m = new Map<number, string[]>();
  effectsOf(C).forEach(e => [...e.anims, ...(e.hit_anims || [])].forEach(([g, i], j) => {
    const p = animAt(C, g, i); if (!p) return; const l = m.get(p) || []; const n = e.name.replace(/ \((hyper|the shared code)\)$/, '') + (e.when ? ' (' + e.when + ')' : '') + (j >= e.anims.length ? ' on hit' : '');
    if (!l.includes(n) && l.length < 4) l.push(n); m.set(p, l);
  }));
  return m;
}
export type Pick = { t: 'anim'; gr: number; ix: number } | { t: 'seq'; key: string; n: number; k: number; cs?: string }
  | { t: 'spr'; a: number; b: number; d: number } | { t: 'left'; off: number }
  | { t: 'list'; n: number; v: number; cs?: string } | { t: 'show'; n: number } | { t: 'grp'; g: number; n: number; cs?: string };
export const moveList = (C: CharData): ListMove[] => window.MVC2_MOVE_LIST?.[C.id] || [];
// ---- the animation catalogue (anim_groups.js, tools/anim_groups.py): every animation sorted the way a player thinks of the character ----
export interface AnimItem { name: string; anims: [number, number][]; source: string; note?: string }
/** an animation the game plays that the catalogue's sorting can't place, read by hand from the code
 *  (tools/anim_verdicts.json): where and how the game plays it, and the move that does (item:
 *  [group index, item index] of the catalogue) or the played animation it is shown with */
export interface UsedRec { anims: [number, number][]; kind: string; text: string; code: string; item?: [number, number]; with?: [number, number] }
/** palette line -> the file palette it takes in each colour (LP..A2; null: the line's own) */
export type AnimLines = Record<string, (number | null)[]>;
export interface AnimGroups { groups: { name: string; items: AnimItem[] }[]; used?: UsedRec[]; unsorted: { anim: [number, number]; state?: 'unused' | 'undetermined'; why: string; ref?: 'code'; dup?: [number, number]; lines?: AnimLines; lines_from?: string }[]; no_shared?: number[] }
export const animGroups = (C: CharData): AnimGroups | null => window.MVC2_ANIM_GROUPS?.[C.id] ?? null;
export const USED_KINDS: Record<string, string> = {
  move: 'Moves', effect: 'Effects', throw: 'Throws', assist: 'Assists', win: 'Win poses', intro: 'Intros',
  system: 'Stances and engine', shared: 'Same frames as a played entry',
};
/** the hand-read record of an animation (entries sharing its frames count) */
export function usedOf(C: CharData, gr: number, ix: number): UsedRec | null {
  const p = animAt(C, gr, ix); if (!p) return null;
  return animGroups(C)?.used?.find(u => u.anims.some(([a, b]) => animAt(C, a, b) === p)) ?? null;
}
/** the animation an unplayed one duplicates (the same pictures: tools/anim_groups.py pictures), or null */
export function dupOf(C: CharData, gr: number, ix: number): [number, number] | null {
  const p = animAt(C, gr, ix); if (!p) return null;
  return animGroups(C)?.unsorted.find(u => u.dup && animAt(C, u.anim[0], u.anim[1]) === p)?.dup ?? null;
}
/** the palette lines an unplayed animation takes: those the game's code recolours where it plays
 *  the same pictures (ef_color_set; tools/anim_groups.py recolour_unsorted), and where they come from */
export function linesOf(C: CharData, gr: number, ix: number): { lines: AnimLines; from: string } | null {
  const p = animAt(C, gr, ix); if (!p) return null;
  const u = animGroups(C)?.unsorted.find(u => u.lines && animAt(C, u.anim[0], u.anim[1]) === p);
  return u?.lines ? { lines: u.lines, from: u.lines_from || '' } : null;
}
/** the unplayed animations that duplicate this one */
export function dupsOf(C: CharData, gr: number, ix: number): [number, number][] {
  const p = animAt(C, gr, ix); if (!p) return [];
  return animGroups(C)?.unsorted.filter(u => u.dup && animAt(C, u.dup[0], u.dup[1]) === p).map(u => u.anim) ?? [];
}
/** the duplicates of a list of animations, once each */
export const dupsOfAll = (C: CharData, anims: [number, number][]) => {
  const seen = new Set<number>(), o: [number, number][] = [];
  anims.forEach(([g, i]) => { const p = animAt(C, g, i); if (p && !seen.has(p)) { seen.add(p); o.push(...dupsOf(C, g, i)); } });
  return o;
};
/** the hand-read records of the animations a catalogue item's move also plays */
export const usedOfItem = (C: CharData, g: number, n: number): UsedRec[] =>
  animGroups(C)?.used?.filter(u => u.item && u.item[0] === g && u.item[1] === n) ?? [];
/** the catalogue's item an animation belongs to (its first home), by animation offset */
export function itemOfAnim(C: CharData, gr: number, ix: number): AnimItem | null {
  const G = animGroups(C), p = animAt(C, gr, ix); if (!G || !p) return null;
  for (const g of G.groups) for (const it of g.items) if (it.anims.some(([a, b]) => animAt(C, a, b) === p)) return it;
  return null;
}
/** what a move of the list plays: its sequence when it has one, else its animations one after another */
export function listMove(C: CharData, m: ListMove, v: number): { s: Sequence; v: Sequence['variants'][number]; id: [string, number, number] } | null {
  if (m.seq && !m.variants?.length) {
    const [key, n] = m.seq, s = seqList(C, key)[n];
    if (s && s.variants[v] && seqOk(C, s.variants[v])) return { s, v: s.variants[v], id: [String(key), n, v] };
  }
  const anims = (m.variants?.length ? m.variants[v]?.anims : m.anims) || [];
  const steps = anims.filter(([g, i]) => animAt(C, g, i)) as Step[];
  if (!steps.length) return null;
  // a sequence the code gives for the same animations: its holds and lengths (the animation
  // list's Magnetic Tempest: 22/17 played on for 96 frames, not once)
  const sig = (l: Step[]) => l.map(x => x[0] + '/' + x[1]).filter((x, k, a) => !k || a[k - 1] !== x).join(' ');
  const want = sig(steps);
  for (const [key, list] of Object.entries(window.MVC2_SEQUENCES?.[C.id] || {}))
    for (let n = 0; n < list.length; n++) {
      const k = list[n].variants.findIndex(x => seqOk(C, x) && sig(flat(x.steps)) === want);
      if (k >= 0) return { s: list[n], v: list[n].variants[k], id: [key, n, k] };
    }
  return { s: { name: m.name, note: m.note || '', variants: [{ label: m.variants?.[v]?.label || '', steps }] }, v: { label: m.variants?.[v]?.label || '', steps }, id: ['list', -1, v] };
}

function analyse(C: CharData, m: Omit<Move, 'starts' | 'total' | 'first' | 'lastA' | 'held' | 'ranges'>): Move {
  let t = 0, first = -1, lastA = -1, held = false; const cancel: [number, number][] = [], starts: number[] = [];
  m.frames.forEach(f => {
    starts.push(t); const d = dur(f); if (f[0] === 255 || f[0] === 0) held = true; const a = attackFlag(f);
    if (hasHit(C, f)) { if (first < 0) first = t; lastA = t + d; }
    if (a & 0x20) cancel.push([t + 1, t + d]); t += d;
  });
  const ranges = cancel.reduce<[number, number][]>((o, r) => { const l = o[o.length - 1]; if (l && l[1] + 1 >= r[0]) l[1] = r[1]; else o.push([r[0], r[1]]); return o; }, []);
  return { ...m, starts, total: t, first, lastA, held, ranges };
}
export function buildMove(C: CharData, p: Pick, extra: Effect[] = []): Move | null {
  if (p.t === 'show') {
    const sc = showcasesOf(C)[p.n]; if (!sc || sc.base.t === 'show') return null;
    const m = buildMove(C, sc.base, sc.extra); return m && { ...m, show: { n: p.n, name: sc.name, note: sc.note } };
  }
  if (p.t === 'left') return C.leftover?.[p.off] ? analyse(C, { run: { off: p.off }, ...chain(C, p.off) }) : null;
  if (p.t === 'spr') {
    // no zoom record and no boxes (box record 0xffff is past the table): only the picture
    const frames: Frame[] = [];
    for (let n = p.a; n <= p.b; n++) if (C.sprites[n]?.length) frames.push([p.d, n, '0'.repeat(36) + 'ffff']);
    return frames.length ? analyse(C, { run: { a: p.a, b: p.b, d: p.d }, frames, loops: true }) : null;
  }
  if (p.t === 'anim') {
    const a = animAt(C, p.gr, p.ix); if (!a) return null;
    const m = analyse(C, { gr: p.gr, ix: p.ix, ...chain(C, a) });
    m.fx = moveFx(C, m.frames, m.starts, m.total, [{ g: p.gr, i: p.ix, at: 0, n: m.frames.length }], extra);
    return m;
  }
  let s: Sequence | undefined, v: Sequence['variants'][number] | undefined, id: [string, number, number], list: Move['list'];
  let item: Move['item'];
  if (p.t === 'grp') {
    const it = animGroups(C)?.groups[p.g]?.items[p.n]; if (!it) return null;
    const r = listMove(C, { name: it.name, note: it.note || '', anims: it.anims } as ListMove, 0); if (!r) return null;
    ({ s, v, id } = r); item = { g: p.g, n: p.n, it };
  } else if (p.t === 'list') {
    const m = moveList(C)[p.n]; if (!m) return null; const r = listMove(C, m, p.v); if (!r) return null;
    ({ s, v, id } = r); list = { m, n: p.n, v: p.v };
  } else { s = seqList(C, p.key)[p.n]; v = s?.variants[p.k]; id = [p.key, p.n, p.k]; }
  if (!s || !v) return null;
  const B = blocks(C, v), want = (p.cs || '').split('.').map(Number);
  const cs = B.map((b, j) => p.cs && Number.isInteger(want[j]) ? nearest(b.counts, want[j]) : b.def);
  const frames: Frame[] = [], parts: SeqPart[] = [];
  expand(v, cs).forEach(({ s: [g, i, from], blk, r, len }) => {
    const a = animAt(C, g, i); if (!a) return; const ch = chain(C, a);
    const c = len ? playFor(ch, from || 0, len) : ch.frames.slice(from || 0);
    parts.push({ g, i, from: from || 0, at: frames.length, n: c.length, blk, r }); frames.push(...c);
  });
  if (!frames.length) return null;
  let m = analyse(C, { frames, loops: false, list, item, seq: { s, v, parts, B, cs, id } });
  m.fx = moveFx(C, m.frames, m.starts, m.total, parts, extra);
  const w = waitHolds(C, m.frames, parts, m.fx, m.starts, m.total);
  if (w) {
    m = analyse(C, { frames: w.frames, loops: false, list, item, seq: { s, v, parts: w.parts, B, cs, id } });
    m.fx = moveFx(C, m.frames, m.starts, m.total, w.parts, extra);
  }
  return afterMove(C, m, extra);
}
/** projectiles that fly on once the move is over (Sentinel Force's drones, made as it ends; Iron
 *  Man's Smart Bombs): the character stands for as long as the last is out, up to two seconds.
 *  The move's own figures (total, recovery) leave these frames out. */
function afterMove(C: CharData, m: Move, extra: Effect[]) {
  const stand = animAt(C, 0, 0);
  if (!m.seq || !m.fx || !stand) return m;
  const withTail = (n: number) => {
    const fr = playFor(chain(C, stand), 0, n);
    const parts = [...m.seq!.parts, { g: 0, i: 0, from: 0, at: m.frames.length, n: fr.length, after: true }];
    const frames = [...m.frames, ...fr], starts = [...m.starts];
    let t = m.total; fr.forEach(f => { starts.push(t); t += dur(f); });
    return { parts, frames, starts, t, fx: moveFx(C, frames, starts, t, parts, extra) };
  };
  // with room after it, for a projectile made as the move ends
  let over = 0;
  withTail(120).fx.forEach(L => {
    if (L.kind !== 'projectile' || !L.seq || !L.e.tl) return;
    let k = L.seq.length - 1; while (k >= 0 && !L.seq[k]) k--;
    if (k >= 0) over = Math.max(over, L.at + k + 1 - m.total);
  });
  const n = Math.min(120, over);
  if (n < 4) return m;
  const w = withTail(n);
  return { ...m, frames: w.frames, starts: w.starts, after: m.frames.length, seq: { ...m.seq, parts: w.parts }, fx: w.fx } as Move;
}
/** an animation from frame `from` played for n frames: on round its loop, or its last frame held */
function playFor(c: { frames: Frame[]; loops: boolean; loopAt?: number }, from: number, n: number, skip = 0) {
  // n game frames of the animation from frame `from`, the first `skip` of them left out
  const out: Frame[] = []; let t = -skip, k = Math.min(from, c.frames.length - 1);
  while (t < n && c.frames.length) {
    const f = c.frames[k], last = k === c.frames.length - 1 && !c.loops, d = Math.min(last ? n - t : dur(f), n - t);
    if (t + d > 0) { const d2 = Math.min(d, t + d); out.push(d2 === dur(f) ? f : [d2, f[1], f[2]]); }
    t += d;
    k = k + 1 < c.frames.length ? k + 1 : (c.loopAt || 0);
  }
  return out;
}
/** a move that waits for one of its effects to say it is done (Chun-Li's Kikoushou: until the
 *  ball clears lw->kikoushou_shot_flag) holds the animation it is in for as long as the effect
 *  lasts, which the move's sequence (played once) does not: that animation played on, looping
 *  if it loops, else its last frame held */
function waitHolds(C: CharData, frames: Frame[], parts: SeqPart[], fx: FxLayer[], starts: number[], total: number) {
  const ext = new Map<number, number>();
  const startOf = (j: number) => j < parts.length ? starts[parts[j].at] : total;
  fx.forEach(L => {
    if (!L.e.waits || !L.seq) return;
    let k = L.seq.length - 1; while (k >= 0 && !L.seq[k]) k--;
    if (k < 0) return;
    const end = L.at + (typeof L.e.waits === 'number' ? Math.min(L.e.waits, k + 1) : k + 1), a = L.e.at?.anim;
    let pi = -1;
    parts.forEach((p, j) => { if (startOf(j) <= L.at && (pi < 0 || !a || (p.g === a[0] && p.i === a[1]))) pi = j; });
    if (pi < 0) return;
    const over = end - startOf(pi + 1);
    if (over > 0) ext.set(pi, Math.max(ext.get(pi) || 0, over));
  });
  if (!ext.size) return null;
  const out: Frame[] = [], np: SeqPart[] = [];
  parts.forEach((p, j) => {
    const fr = frames.slice(p.at, p.at + p.n), add: Frame[] = [], x = ext.get(j) || 0;
    if (x) {
      const q = animAt(C, p.g, p.i), c = q ? chain(C, q) : null;
      if (c && c.loops && c.frames.length) add.push(...playFor(c, 0, x, fr.reduce((t, f) => t + dur(f), 0)));
      else for (let t = 0; t < x;) { const f = fr[fr.length - 1], d = Math.min(200, x - t); add.push([d, f[1], f[2]]); t += d; }
    }
    np.push({ ...p, at: out.length, n: fr.length + add.length }); out.push(...fr, ...add);
  });
  return { frames: out, parts: np };
}
/** the sequence part a frame belongs to */
export const seqPart = (m: Move, k: number) => { const P = m.seq!.parts; let r = P[0]; P.forEach(p => { if (k >= p.at) r = p; }); return r; };
/** the counts in a sequence's address, when they aren't the defaults */
export const seqCounts = (m: Move) => m.seq!.cs.every((c, j) => c === m.seq!.B[j].def) ? undefined : m.seq!.cs.join('.');

/** what a hit record says, [label, value] */
export function hitRows(rec: string): [string, string | number][] {
  const b = rec.match(/../g)!.map(x => parseInt(x, 16));
  const lv = (b[3] >> 4) & 7, flags = b[18], shc = b[14];
  const fl = ([[2, 'no chip'], [4, 'no weight'], [8, 'no scaling'], [16, 'not a combo hit'], [32, 'no KO'], [64, 'launcher'], [128, 'ends air combo']] as const)
    .filter(([m]) => flags & m).map(x => x[1]);
  return [
    ['Damage', b[0]], ['Guard', GUARD[b[2] & 0x0f] ?? ('0x' + (b[2] & 15).toString(16))],
    ['Class', b[2] & 0x20 ? 'Hyper' : b[2] & 0x10 ? 'Special' : 'Normal'],
    ['Strength (0x' + b[3].toString(16) + ')', lv],
    ['Hit stop', b[5]], [b[20] ? 'Guard stun' : 'Guard stun (game default: 18, 14 or 11 by strength)', b[20] || 'default'],
    ['Air recovery after', b[6]], ['Down time', b[7]],
    ['Stun (anti-infinite)', b[4]], ['Meter gain', (shc & 0x40) ? 'none' : (shc & 0x3f)],
    ['Knock-back power @ angle', b[9] + ' @ ' + (b[8] << 24 >> 24)],
    ['Reaction', b[1] & 0x1f],
    ['Hit rules', fl.join(', ') || '—'], ['Hits counted', b[24] || 1],
  ];
}

/** the move's title, as the old page wrote it */
export function moveTitle(C: CharData, m: Move) {
  if (m.show) return m.show.name + '  (showcase)';
  if (m.run) return 'off' in m.run ? 'Leftover frames' : m.run.a === m.run.b ? `Drawing ${m.run.a}` : `Drawings ${m.run.a}–${m.run.b}`;
  if (m.item) return m.item.it.name;
  if (m.list) return `${m.list.m.name}${m.seq?.v.label ? ' (' + m.seq.v.label + ')' : ''}${m.list.m.input ? '  ' + m.list.m.input : ''}`;
  if (m.seq) return `${m.seq.s.name}${m.seq.s.variants.length > 1 ? ' (' + m.seq.v.label + ')' : ''}  (sequence)`;
  const gr = m.gr!, ix = m.ix!;
  let title = GROUPS[gr] || 'Group ' + gr;
  if (gr === 21 || gr === 22) title = `${gr === 21 ? 'Special' : 'Hyper'} ${ix}`;
  const al = aliasOf(C, gr, ix); const many = al && al.ix.length > 1;
  if (many && (gr === 21 || gr === 22)) title = `${gr === 21 ? 'Special' : 'Hyper'} ${al.lab}`;
  const nb = normalsPlaying(C, gr, ix); if (nb.length) title = nb.map(x => x[0]).join(', ');
  // the catalogue's name, read from the code that plays it; else the effects', else the move list's
  const it = nb.length ? null : itemOfAnim(C, gr, ix); if (it) title = it.name;
  const fx = effectNames(C).get(animAt(C, gr, ix)); if (fx && !nb.length && !it) title = 'Effect: ' + fx.join(', ');
  if (!nb.length && !fx && !it) {
    // the move of the move list that plays it
    const p = animAt(C, gr, ix);
    for (const lm of moveList(C)) {
      if (lm.section === 'Normals' || lm.section === 'Movement' && gr >= 7) continue;
      const v = lm.variants?.find(v => v.anims.some(([g, i]) => animAt(C, g, i) === p));
      if (v || lm.anims.some(([g, i]) => animAt(C, g, i) === p)) { title = lm.name + (v && lm.variants!.length > 1 ? ` (${v.label})` : ''); break; }
    }
  }
  return `${title}  (group ${gr}, ${many ? `entries ${al.lab}` : `animation ${ix}`})`;
}
/** the hit record the code sets for the normal that plays this animation, or none */
/** the hit records the selected move uses, as its code sets them (move_sequences.js): a
 *  sequence's own, else those of the animation shown (the normal buttons that play it, then the
 *  moves whose code plays it) */
export function movesRecs(C: CharData, m: Move): RecUse[] {
  if (m.seq?.v.recs?.length) return m.seq.v.recs;
  const a: [number, number] | undefined = m.gr != null && m.ix != null ? [m.gr, m.ix] : m.list?.m.anims[0];
  if (!a) return [];
  const out: RecUse[] = [];
  for (const [nm, r] of normalsPlaying(C, a[0], a[1])) if (r >= 0) {
    const o = out.find(x => x[0] === r); if (o) o[1] += '; ' + nm; else out.push([r, nm]);
  }
  for (const [g, i] of animKeys(C, a[0], a[1]))
    for (const [r, cs] of window.MVC2_ANIM_RECS?.[C.id]?.[g + '/' + i] || []) if (!out.some(x => x[0] === r)) out.push([r, cs]);
  return out.filter(([r]) => C.records[r] != null);
}
/** every group/index that holds the same animation as g/i (the data shares some) */
function animKeys(C: CharData, g: number, i: number): [number, number][] {
  const p = animAt(C, g, i); if (!p) return [[g, i]];
  const out: [number, number][] = [[g, i]];
  C.groups.forEach((l, g2) => l?.forEach((q, i2) => { if (q === p && (g2 !== g || i2 !== i)) out.push([g2, i2]); }));
  return out;
}

/** how the game sizes, turns and mirrors a frame's sprite (disp.c, sprite.c sprite_put): the
 *  frame's zoom record (byte 13), or null when it has none. The parts scale about the
 *  position; with an angle they turn about the position moved by the record's centre. */
export function frameZoom(C: CharData, f: Frame): { zx: number; zy: number; ang: number; ox: number; oy: number; flip: boolean } | null {
  const n = parseInt(f[2]?.substr(26, 2) || '0', 16), z = n ? C.zoom?.[n] : null;
  if (!z || (z[0] === 1000 && z[1] === 1000 && !z[2] && !z[5])) return null;
  return { zx: z[0] / 1000, zy: z[1] / 1000, ang: z[2] * Math.PI * 2 / 65536, ox: z[3], oy: z[4], flip: !!(z[5] & 1) };
}

/** the canvas transform for a frame's zoom record, put after moving to the sprite's position */
export function applyZoom(ctx: { scale(x: number, y: number): void; translate(x: number, y: number): void; rotate(a: number): void }, z: ReturnType<typeof frameZoom>) {
  if (!z) return;
  if (z.flip) ctx.scale(-1, 1);
  // the game turns the sprite in its world's units, where a dot is 5/3 wide and 15/7 tall: a
  // sprite turned a quarter is 9/7 as wide in dots (Cyclops's Optic Blast: the beam's pieces,
  // 26 dots across unturned, meet at 32)
  if (z.ang) { ctx.translate(z.ox * z.zx, z.oy * z.zy); ctx.scale(3 / 5, 7 / 15); ctx.rotate(-z.ang); ctx.scale(5 / 3, 15 / 7); ctx.scale(z.zx, z.zy); ctx.translate(-z.ox, -z.oy); }
  else ctx.scale(z.zx, z.zy);
}
