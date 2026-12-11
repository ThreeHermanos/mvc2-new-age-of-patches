/* The move viewer's data and what it works out from it. The data stays outside the app, made
   on your computer from your own disc and loaded beside the page at run time (docs/):
     sprites/index.js, sprites/PLxx.js   tools/sprite_dump.py: sprites, animations, boxes, hit records
     move_names.js                       special move and hit record names (decompilation)
     move_sequences.js (+ _hand.js)      tools/move_sequences.py: animations the move code chains
     anim_audit.js                       tools/anim_audit.py: what can play each animation */

/** [game frames (0 or 255: held), sprite (0x8000: a common effect sprite), the 20 bytes in hex] */
export type Frame = [number, number, string];
export interface CharData {
  id: number; name: string;
  /** [offset in the pixels, width, height] */
  parts: [number, number, number][];
  /** 4-bit pixels, deflated, base64 */
  pixels: string;
  /** per sprite: [x, y, part, flags (1 flip up/down, 2 across)] */
  sprites: ([number, number, number, number][] | null)[];
  /** 16 colours a row, 3 hex digits each */
  palettes: string[];
  /** per group: animation offsets (0: none) */
  groups: (number[] | null)[];
  /** by offset: [frames, the animation it goes on to (0: none)] */
  anims: Record<string, [Frame[], number]>;
  records: string[];
  frame_boxes: number[][];
  /** [centre x, half width, centre y, half height] */
  boxes: number[][];
  /** the animations of group 16 a thrower's hold tables can set */
  caught?: number[];
}
type Where = Record<string, Record<string, string[] | null>>;
interface Audit {
  chars: Record<string, { self?: Where; effect?: Where }>;
  shared?: Where; opp?: Where;
  unknown: Record<string, { g: number | null; where: string; expr: string }[]>;
}
export type Step = [number, number, number?];
export type Part = Step | { rep: Part[]; counts: number[]; def: number } | { opts: Part[][]; counts: number[]; def: number }
  | { hold: Step; frames: [number, number] | null };
/** [stick ('' at rest; 'super jump …' when only a super jump plays it), group, animation, hit record (-1: unknown)] */
export type NormalPlay = [string, number, number, number];
export interface Sequence { name: string; note: string; variants: { label: string; note?: string; steps: Part[] }[] }

declare global {
  interface Window {
    MVC2_SPRITE_INDEX?: [number, string][];
    MVC2_SPRITES?: Record<number, CharData>;
    MVC2_MOVE_NAMES?: Record<number, { sp: Record<string, string>; at: Record<string, string> }>;
    MVC2_SEQUENCES?: Record<number, Record<string, Sequence[]>>;
    MVC2_ANIM_AUDIT?: Audit;
    MVC2_NORMALS?: Record<number, Record<string, NormalPlay[]>>;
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
  for (const f of ['move_names.js', 'move_sequences.js', 'move_sequences_hand.js', 'anim_audit.js', 'sprites/index.js']) await loadScript(f);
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

// ---- animations ----
export const animAt = (C: CharData, g: number, i: number) => (C.groups[g] || [])[i] || 0;
/** an animation followed through what it goes on to, stopping at a loop */
export function chain(C: CharData, p: number) {
  const frames: Frame[] = [], seen = new Set<number>(); let loops = false;
  while (p && !seen.has(p) && C.anims[p]) {
    seen.add(p); const [fr, nx] = C.anims[p]; frames.push(...fr); p = nx; if (p && seen.has(p)) loops = true;
  }
  return { frames, loops };
}
export const fbox = (C: CharData, f: Frame) => {
  const n = parseInt(f[2].substr(36, 2), 16) | parseInt(f[2].substr(38, 2), 16) << 8;
  return C.frame_boxes[n] || [0, 0, 0, 0, 0, 0, 0, 0];
};
export const attackFlag = (f: Frame) => parseInt(f[2].substr(20, 2), 16);
export const hasHit = (C: CharData, f: Frame) => { const b = fbox(C, f); return (b[0] & 0x1fff) || (b[1] & 0x1fff); };
export const dur = (f: Frame) => f[0] === 0 || f[0] === 255 ? 1 : f[0];

// ---- the animation audit (anim_audit.js): what can play each animation ----
export interface Aud { by: Map<number, [string, string][]>; unk: Record<number, { g: number | null; where: string; expr: string }[]> }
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
  const from = (src: Where | undefined, how: string) => {
    for (const g in src || {}) for (const i in src![g]) { const p = animAt(C, +g, +i); (src![g][i] || ['']).forEach(w => add(p, how, w)); }
  };
  const ch = A.chars[C.id] || {};
  from(ch.self, 'its own code'); from(ch.effect, 'its effect objects'); from(A.shared, 'the shared engine code'); from(A.opp, 'a thrower\'s code');
  (C.caught || []).forEach(i => add(animAt(C, 16, i), 'a thrower\'s hold table', ''));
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
  return { by, unk };
}
export type AuditState = { state: 'used'; hits: [string, string][] } | { state: 'maybe' | 'unused'; unk: Aud['unk'][number] };
export function auditOf(C: CharData, A: Aud | null, g: number, i: number): AuditState | null {
  if (!A) return null; const p = animAt(C, g, i); if (!p) return null;
  const hits = A.by.get(p); if (hits) return { state: 'used', hits };
  return A.unk[g] ? { state: 'maybe', unk: A.unk[g] } : { state: 'unused', unk: [] };
}
export const auditClass = (C: CharData, A: Aud | null, g: number, i: number) => { const a = auditOf(C, A, g, i); return !a || a.state === 'used' ? '' : a.state; };
export function auditTitle(C: CharData, A: Aud | null, g: number, i: number) {
  const a = auditOf(C, A, g, i); if (!a) return '';
  if (a.state === 'used') return 'Played by ' + a.hits.map(([h, w]) => h + (w ? ' (' + w + ')' : '')).join('; ');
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
    if (!x.frames) return { kind: 'hold', x, L, counts: Array.from({ length: 12 }, (_, k) => k + 1), def: 1 };
    // the animation is set again each time it ends until the timer runs out: the last play is cut short
    const lo = Math.max(1, Math.ceil(x.frames[0] / L)), hi = Math.max(lo, Math.ceil(x.frames[1] / L));
    return { kind: 'hold', x, L, counts: Array.from({ length: hi - lo + 1 }, (_, k) => lo + k), def: lo };
  });
}
function expand(v: Sequence['variants'][number], cs: number[]) {
  const out: { s: Step; blk?: number; r?: number }[] = []; let b = 0;
  v.steps.forEach(x => {
    if (Array.isArray(x)) { out.push({ s: x }); return; }
    const n = cs[b], blk = b++;
    if ('rep' in x) { for (let r = 0; r < n; r++) flat(x.rep).forEach(s => out.push({ s, blk, r })); }
    else if ('opts' in x) (x.opts[x.counts.indexOf(n)] || []).forEach((s, r) => out.push({ s: s as Step, blk, r }));
    else for (let r = 0; r < n; r++) out.push({ s: x.hold, blk, r });
  });
  return out;
}
export const nearest = (list: number[], n: number) => list.reduce((a, c) => Math.abs(c - n) < Math.abs(a - n) ? c : a, list[0]);

// ---- a move: one animation (and what it goes on to) or a sequence ----
export interface SeqPart { g: number; i: number; from: number; at: number; n: number; blk?: number; r?: number }
export interface Move {
  frames: Frame[]; loops: boolean;
  gr?: number; ix?: number;
  seq?: { s: Sequence; v: Sequence['variants'][number]; parts: SeqPart[]; B: Blk[]; cs: number[]; id: [string, number, number] };
  /** each frame's first game frame, the total, the first and past-the-last active game frames */
  starts: number[]; total: number; first: number; lastA: number; held: boolean;
  /** game frames marked no-cancel */
  ranges: [number, number][];
}
export type Pick = { t: 'anim'; gr: number; ix: number } | { t: 'seq'; key: string; n: number; k: number; cs?: string };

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
export function buildMove(C: CharData, p: Pick): Move | null {
  if (p.t === 'anim') {
    const a = animAt(C, p.gr, p.ix); if (!a) return null;
    return analyse(C, { gr: p.gr, ix: p.ix, ...chain(C, a) });
  }
  const s = seqList(C, p.key)[p.n], v = s?.variants[p.k]; if (!v) return null;
  const B = blocks(C, v), want = (p.cs || '').split('.').map(Number);
  const cs = B.map((b, j) => p.cs && Number.isInteger(want[j]) ? nearest(b.counts, want[j]) : b.def);
  const frames: Frame[] = [], parts: SeqPart[] = [];
  expand(v, cs).forEach(({ s: [g, i, from], blk, r }) => {
    const a = animAt(C, g, i); if (!a) return; const c = chain(C, a).frames.slice(from || 0);
    parts.push({ g, i, from: from || 0, at: frames.length, n: c.length, blk, r }); frames.push(...c);
  });
  if (!frames.length) return null;
  return analyse(C, { frames, loops: false, seq: { s, v, parts, B, cs, id: [p.key, p.n, p.k] } });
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
  if (m.seq) return `${m.seq.s.name}${m.seq.s.variants.length > 1 ? ' (' + m.seq.v.label + ')' : ''}  (sequence)`;
  const gr = m.gr!, ix = m.ix!;
  let title = GROUPS[gr] || 'Group ' + gr;
  if (gr === 21 || gr === 22) title = `${gr === 21 ? 'Special' : 'Hyper'} ${ix}`;
  const al = aliasOf(C, gr, ix); const many = al && al.ix.length > 1;
  if (many && (gr === 21 || gr === 22)) title = `${gr === 21 ? 'Special' : 'Hyper'} ${al.lab}`;
  const nb = normalsPlaying(C, gr, ix); if (nb.length) title = nb.map(x => x[0]).join(', ');
  return `${title}  (group ${gr}, ${many ? `entries ${al.lab}` : `animation ${ix}`})`;
}
/** the hit record the code sets for the normal that plays this animation, or none */
export const recOf = (C: CharData, p: Pick) => p.t === 'anim' ? (normalsPlaying(C, p.gr, p.ix).find(x => x[1] >= 0)?.[1] ?? -1) : -1;
