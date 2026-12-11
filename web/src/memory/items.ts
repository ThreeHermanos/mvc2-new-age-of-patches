/* What the memory map draws, worked out once from data.ts: every known place in RAM as an item
   with its range, the struct's byte owners, and the lookups the links use. */
import { CAT, F, DN, G, T, FN, ACT, ACTN, REG, WORK, PTS } from './data';
import { MODS, DSYM, PATCHED, CAVEX } from './dcmap';

export const hx = (n: number, w: number) => n.toString(16).toUpperCase().padStart(w, '0');
export const col = (c: string) => `var(${CAT[c][1]})`;
export const fmtSize = (n: number) => n >= 0x100000 ? (n / 0x100000).toFixed(n % 0x100000 ? 2 : 0) + ' MB'
  : n >= 0x400 ? (n / 0x400).toFixed(n % 0x400 ? 1 : 0) + ' KB' : n + ' byte' + (n > 1 ? 's' : '');
const hexOf = (c: string) => { const m = c.match(/8C[0-9A-F]{6}/i); return m ? parseInt(m[0], 16) : null; };
const addrOf = (c: string) => hexOf(c)!;

export const RAM_LO = 0x8C000000, RAM_HI = 0x8D000000, C0 = 0x8C268340, CS = 0x5A4;
export const SLOTS = [0, 1, 2, 3, 4, 5];

/** the tables list these by address */
export const GLOB = [...G].sort((a, b) => a[0] < b[0] ? -1 : 1);
export const FUNS = [...FN].sort((a, b) => a[0] < b[0] ? -1 : 1);

export interface Item {
  i: number; a: number; b: number; c: string; n: string; t: string;
  /** a point (a routine, a table, a pointer) drawn as a marker */
  mk?: boolean | number;
  src?: string; off?: number; dc?: number; dn?: string; guess?: number;
  link?: [string, string];
  /** the smallest range around it, and how deep that nests */
  p: Item | null; d: number;
}

type NewItem = Omit<Item, 'i' | 'p' | 'd'>;
const tsize = (t: string) => {
  const m = String(t).match(/[x×](\d+)/); const n = m ? +m[1] : 1;
  return (/8\b|^[us]8/.test(t) ? 1 : /16/.test(t) ? 2 : 4) * n;
};
const SLOTNAME = ['P1 point', 'P1 2nd', 'P1 3rd', 'P2 point', 'P2 2nd', 'P2 3rd'];

export const IT: Item[] = (() => {
  const all: NewItem[] = [];
  const add = (o: NewItem) => { all.push(o); };
  REG.forEach(([a, b, c, n, d]) => add({ a, b, c, n, t: d }));
  WORK.forEach(([a, b, c, n]) => add({ a, b, c, n, t: '' }));
  for (let k = 0; k < 6; k++) {
    const a = 0x8C420000 + k * 0x150000;
    add({ a, b: a + 0x150000, c: 'anim', n: `data slot ${k}`, t: `Character data for ${SLOTNAME[k]} (slot = side × 3 + team position; struct +0x55C holds it).` });
    add({ a, b: a + 0x145000, c: 'anim', n: 'PLxx_DAT.BIN', t: 'The character data file, as long as that character\'s file (up to about 0x130000). Its sections are on the Data file tab; the struct points into it at +0x15C–+0x198 and +0x528.', link: ['#datfile', 'Data file layout'] });
    add({ a: a + 0x145000, b: a + 0x148000, c: 'anim', n: 'sprite set buffer', t: 'The loaded sprite set (+0x180).' });
    add({ a: a + 0x148000, b: a + 0x150000, c: 'anim', n: 'portrait', t: 'The player\'s portrait (+0x184).' });
    add({ a: 0x8CE30000 + k * 0x8000, b: 0x8CE38000 + k * 0x8000, c: 'team', n: `S_PLxx${'ABCDEF'[k]}`, t: `Character code slot ${k}: the code file is linked to run here (+0x554).` });
  }
  // the program's modules and the decomp's data names (dcmap.ts, made by tools/memory_map_data.py)
  const LIB = /lib|Shinobi|Kamui|CRI|network|NAOMI/;
  MODS.forEach(([a, b, m, f]) => add({ a, b, c: LIB.test(m) ? 'lib' : 'act', n: m, t: `${LIB.test(m) ? 'Library' : 'Game'} code from ${hx(a, 8)} (first routine: ${f}). Module and routine names from the decomp (gibletto/mvc2-naomi-dc).`, src: 'decomp' }));
  const SECT: Record<string, [string, string]> = { C: ['anim', 'constant'], D: ['anim', 'initialized data'], B: ['misc', 'zero-filled variable'], 'B$32': ['misc', '32-byte aligned variable'], CSG: ['lib', 'library constant'], DSG: ['lib', 'library data'], BSG: ['lib', 'library variable'] };
  DSYM.forEach(([a, z, n, s]) => { const [c, k] = SECT[s] || ['misc', s]; add({ a, b: a + Math.max(1, z), c, n, t: `A ${k} (section ${s}), ${fmtSize(z)} up to the next name. Name from the decomp's symbols_dc.txt.`, src: 'decomp' }); });
  CAVEX.forEach(([a, b, st, ov, ptr, home]) => add({ a, b, c: 'cave', n: home ? `cave: ${home.split(', ')[0]}${home.includes(',') ? ' …' : ''}` : 'free cave',
    t: `${b - a} bytes the build may place new code in (tools/caves.py: ${st}). Originally ${ov || 'unnamed code'}.` + (ptr ? ` The decomp lists pointers to it from ${ptr}: modem or network code the USA release never runs, or words that only look like addresses (docs/memory-layout.md goes through each).` : ' Nothing outside it points in (decomp pointers_dc.tsv).') + (home ? ` Holds ${home} (placed by address).` : '') + (st.includes('modem') ? ' RAM tripwire tests 2026-12-11 (attract, menus, shop, VMU, arcade, training, 2P versus): never ran.' : ''), src: 'tools/caves.py' }));
  PATCHED.forEach(([a, b, f, r]) => add({ a, b, c: 'patch', n: `changed: ${f}`, t: `${b - a} bytes of ${r} replaced by the ${f} feature (patches/${f}.patch).`, src: f }));
  PTS.forEach(([a, c, n, t, src]) => add({ a, b: a + 4, mk: 1, c, n, t, src }));
  for (let k = 0; k < 6; k++) {
    const base = C0 + k * CS;
    add({ a: base, b: base + CS, c: 'hit', n: `character struct ${k}`, t: `0x5A4 bytes. Commonly read as ${['P1 1st', 'P2 1st', 'P1 2nd', 'P2 2nd', 'P1 3rd', 'P2 3rd'][k]} (a guess).`, link: ['#char', 'Struct tab'] });
    F.forEach(f => add({ a: base + f[0], b: base + f[0] + Math.max(1, f[1]), c: f[4], n: f[3], t: f[5], src: f[6], off: f[0], dc: f[8], dn: DN[f[0]], link: ['#char+' + hx(f[0], 3), '+0x' + hx(f[0], 3) + ' in the Struct tab'] }));
  }
  GLOB.forEach(x => { const a = addrOf(x[0]); add({ a, b: a + (x[1] === 'struct' ? 4 : tsize(x[1])), mk: x[1] === 'struct', c: 'misc', n: x[2], t: x[3] + (x[1] ? ` (${x[1]})` : ''), src: x[4], link: ['#row-' + hx(a, 8), 'Row in Globals'], guess: x[5] }); });
  T.forEach(x => { const a = addrOf(x[0]); add({ a, b: a + 4, mk: 1, c: 'anim', n: x[1], t: x[2], src: x[3], link: ['#row-' + hx(a, 8), 'Row in Tables'] }); });
  const RT: Record<number, NewItem> = {};
  FUNS.forEach(x => { const a = addrOf(x[0]); RT[a] = { a, b: a + 2, mk: 1, c: 'act', n: x[1], t: x[2], src: x[3], link: ['#row-' + hx(a, 8), 'Row in Routines'] }; });
  ACT.forEach(([i, st, tk]) => {
    const nm = (ACTN[i] || [''])[0];
    ([[st, 'start'], [tk, 'tick']] as const).forEach(([h, w]) => {
      const a = parseInt(h, 16); const lab = `action ${i}${nm ? ' (' + nm + ')' : ''} ${w}`;
      if (RT[a]) { if (!RT[a].t.includes(lab)) RT[a].t += (RT[a].t ? '; ' : '') + lab; }
      else RT[a] = { a, b: a + 2, mk: 1, c: 'act', n: `action ${i} ${w}`, t: `Handler: ${lab}.`, link: ['#actions', 'Actions tab'] };
    });
  });
  Object.values(RT).forEach(add);
  // nesting: each item's parent is the smallest earlier-or-larger range around it
  const it: Item[] = all.map((x, i) => ({ ...x, i, p: null, d: 0 }));
  const bySize = [...it].sort((p, q) => (q.b - q.a) - (p.b - p.a) || p.i - q.i);
  bySize.forEach((x, k) => {
    let par: Item | null = null;
    for (let j = k - 1; j >= 0; j--) {
      const y = bySize[j];
      if (!y.mk && y !== x && y.a <= x.a && x.b <= y.b && (y.b - y.a > x.b - x.a || y.i < x.i)) {
        if (!par || (y.b - y.a) < (par.b - par.a)) par = y;
      }
    }
    x.p = par; x.d = par ? par.d + 1 : 0;
  });
  return it;
})();

/** the deepest, then smallest, item holding an address */
export function itemAt(a: number): Item | null {
  let best: Item | null = null;
  for (const x of IT) {
    if (a >= x.a && a < (x.mk ? x.a + 1 : x.b) && (!best || x.d > best.d || (x.d === best.d && x.b - x.a < best.b - best.a))) best = x;
  }
  return best;
}

/** which field each struct byte belongs to (the first listed) */
export const owner: (number | null)[] = (() => {
  const o: (number | null)[] = new Array(CS).fill(null);
  F.forEach((f, i) => { for (let k = 0; k < f[1]; k++) if (f[0] + k < CS && o[f[0] + k] == null) o[f[0] + k] = i; });
  return o;
})();

export type Tab = 'overview' | 'globals' | 'code' | 'char' | 'datfile' | 'actions' | 'inputs' | 'ids' | 'sources';
export const TABS: [string | null, [Tab, string][]][] = [
  ['RAM', [['overview', 'Overview'], ['globals', 'Globals'], ['code', 'Code & tables']]],
  ['Characters', [['char', 'Struct'], ['datfile', 'Data file'], ['actions', 'Actions'], ['inputs', 'Inputs'], ['ids', 'Ids']]],
  [null, [['sources', 'Sources']]],
];
export const isTab = (t: string): t is Tab => TABS.some(([, l]) => l.some(([k]) => k === t));

/** where a row-link goes: a struct byte, a row of one of the tables (its element id), or a tab */
export function findAddr(a: number): { tab: Tab; off?: number; row?: string } {
  if (a >= C0 && a < C0 + 6 * CS) return { tab: 'char', off: (a - C0) % CS };
  for (const [tab, list, id] of [['globals', GLOB, 'glob'], ['code', T, 'tab'], ['code', FUNS, 'fun']] as const) {
    const i = list.findIndex(x => hexOf(x[0]) === a);
    if (i >= 0) return { tab, row: `${id}-${i}` };
  }
  // the routine it is inside: the nearest listed routine below it, if close
  let best: [number, number] | null = null;
  FUNS.forEach((x, i) => { const v = hexOf(x[0]); if (v != null && v <= a && a - v < 0x800 && (!best || v > best[0])) best = [v, i]; });
  if (best) return { tab: 'code', row: `fun-${best[1]}` };
  const r = REG.findIndex(([lo, hi]) => a >= lo && a < hi);
  return r >= 0 ? { tab: 'overview', row: `reg-${r}` } : { tab: 'overview' };
}
