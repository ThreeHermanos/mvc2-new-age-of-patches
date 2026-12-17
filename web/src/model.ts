/* The selection (what the build command builds) and its rules. Every change goes through
   App's `act`, which hands a fresh copy (a draft) to a function that changes it in place
   with the helpers below. */
import { BYID, DEFAULT, G, O, ORDER, R, S, T, V, X, sRow, type CharSetting } from './data';

export interface Sel {
  /** checked feature ids */
  sel: Set<string>;
  /** picked by character: rc[feature] = the characters picked; a roster feature is checked
   *  while any of its characters is */
  rc: Record<string, Set<string>>;
  /** a roster's per-character styles: rsty[feature][character] = the style's index (missing: 0,
   *  or the character's own) */
  rsty: Record<string, Record<string, number>>;
  /** a roster's one style for the whole row: rkind[feature] = the index into its kinds */
  rkind: Record<string, number>;
  /** a roster's per-character settings: cv[feature][j][character] = the value picked (missing:
   *  the character's default) */
  cv: Record<string, Record<string, string>[]>;
  /** a row's version setting: vv[feature] = the feature id it builds */
  vv: Record<string, string>;
  /** a row's number settings: sv[setting id] = its value */
  sv: Record<string, number>;
  /** a row's on/off options: ov[feature] = the option feature ids in the build */
  ov: Record<string, Set<string>>;
  /** generated-feature settings: gv[feature][key] = value (starts at the original game's) */
  gv: Record<string, Record<string, number>>;
  /** two teams of three (Quick Start): team[feature] = six slots, side 1's point and assists then
   *  side 2's, each a character id with its assist type ('ryu', 'ryu:b', 'ryu:g'), or '' unpicked */
  team: Record<string, string[]>;
}

const mapKeys = <T>(o: object, f: (k: string) => T): Record<string, T> =>
  Object.fromEntries(Object.keys(o).map(k => [k, f(k)]));

/** everything at its start: the Default selection */
export const blank = (): Sel => {
  const d: Sel = {
    sel: new Set(DEFAULT),
    rc: mapKeys(R, () => new Set<string>()),
    rsty: Object.fromEntries(Object.keys(R).filter(f => R[f].styles).map(f => [f, {}])),
    rkind: Object.fromEntries(Object.keys(R).filter(f => R[f].kinds).map(f => [f, 0])),
    cv: Object.fromEntries(Object.keys(R).filter(f => R[f].csets).map(f => [f, R[f].csets!.map(() => ({}))])),
    vv: mapKeys(V, f => V[f].opts[0][0]),
    sv: mapKeys(S, f => S[f].default),
    ov: mapKeys(O, () => new Set<string>()),
    gv: mapKeys(G, f => Object.fromEntries(G[f].chars.map(c => [c[0], c[2]]))),
    team: mapKeys(T, () => ['', '', '', '', '', '']),
  };
  return d;
};

export const clone = (s: Sel): Sel => structuredClone(s);

/* ---- rules (on a draft) ---- */

/** checking a feature unchecks the features it conflicts with */
export const add = (d: Sel, f: string) => {
  d.sel.add(f);
  (X[f] ?? []).forEach(c => d.sel.delete(c));
  for (const r in R) if (!d.sel.has(r)) d.rc[r].clear();
};
/** a roster feature is checked while any of its characters is picked */
export const rSync = (d: Sel, f: string) => { d.rc[f].size ? add(d, f) : d.sel.delete(f); };
/** after checking or unchecking features: an unchecked roster has nobody picked, and a
 *  checked one with nobody picked gets its default characters */
export const fromSel = (d: Sel) => {
  for (const f in R) {
    if (!d.sel.has(f)) d.rc[f].clear();
    else if (!d.rc[f].size) R[f].default.forEach(c => d.rc[f].add(c));
  }
};
export const toggle = (d: Sel, f: string, on: boolean) => {
  on ? add(d, f) : d.sel.delete(f);
  /* a team feature checked with no team yet starts from six characters picked with Pick characters */
  if (on && T[f] && d.team[f].every(x => !x)) { const t = teamFromPick(f, pickedChars()); if (t) d.team[f] = t; }
  fromSel(d);
};

/** the characters last picked with Pick characters (gear menu), in the order they were picked */
export const pickedChars = (): string[] => {
  const p = store.get(SKEY.pick);
  return Array.isArray(p) ? p.filter((c): c is string => typeof c === 'string') : [];
};
/** a team feature's six slots from exactly six picked characters it accepts, in the order picked:
 *  side 1's point and assists, then side 2's (assist type alpha); null for any other count */
export const teamFromPick = (f: string, picked: string[]): string[] | null => {
  const ok = new Set(T[f].map(c => c[0]));
  return picked.length === 6 && picked.every(c => ok.has(c)) ? [...picked] : null;
};
/** drag and drop on a team row: the two slots trade places (character and assist type) */
export const teamSwap = (d: Sel, f: string, i: number, j: number) => {
  const t = d.team[f];
  [t[i], t[j]] = [t[j], t[i]];
};

/** Custom Combo plays best with extended ground combos for everyone: the copy button suggests
 *  them while Custom Combo is checked and they aren't on for every character */
export const GROUND_ALL = 'ground_combos';
export const groundTip = (s: Sel) => !!R.custom_combo && !!R[GROUND_ALL] && s.sel.has('custom_combo')
  && !(s.sel.has(GROUND_ALL) && R[GROUND_ALL].chars.every(([c]) => s.rc[GROUND_ALL].has(c)));
export const groundAll = (d: Sel) => {
  add(d, GROUND_ALL);
  R[GROUND_ALL].chars.forEach(([c]) => d.rc[GROUND_ALL].add(c));
  fromSel(d);
};

/* ---- reading the selection ---- */

export const styOf = (s: Sel, f: string, c: string): number => {
  const st = s.rsty[f];
  if (!st) return 0;
  if (c in st) return st[c];
  const own = R[f].own;
  return own && c in own ? own[c] : 0;
};
export const csDef = (f: string, j: number, c: string): string => {
  const cs = R[f].csets![j];
  return String(cs.own && c in cs.own ? cs.own[c] : cs.default);
};
export const csv = (s: Sel, f: string, j: number, c: string): string => s.cv[f][j][c] ?? csDef(f, j, c);
/** a value a setting accepts: one of its options, or a whole number in its custom range */
export const csOk = (cs: CharSetting, v: string) =>
  cs.options.some(o => String(o[1]) === v) || (!!cs.custom && /^\d+$/.test(v) && +v >= cs.custom[0] && +v <= cs.custom[1]);
/* ---- start commands (tools/start_commands.py): clashes between a character's commands ---- */

const STARTS: [string, number][] = Object.keys(R).flatMap(f =>
  (R[f].csets ?? []).flatMap((cs, j) => cs.start ? [[f, j] as [string, number]] : []));
/** Flight's start command for character c, or null without Flight for them */
const flightCmd = (s: Sel, c: string): number | null => {
  const j = R.flight?.csets?.findIndex(cs => cs.start) ?? -1;
  return j < 0 ? null : startCmd(s, 'flight', j, c);
};
/** whether start menu cs's default for c is its Flight default (dfly): Flight is on for them,
 *  on a command that collides with the menu's own default */
export const dflyOn = (s: Sel, cs: CharSetting, c: string): boolean => {
  const st = cs.start;
  if (!st?.dfly || !(c in st.dfly)) return false;   // first: Flight's own menu has no dfly
  const n = flightCmd(s, c);
  return n !== null && clashing(st, n, st.dflt[c] ?? st.base);
};
/** the command value v (a menu value; 0 the feature's default) gives character c on start menu cs */
const startOf = (s: Sel, cs: CharSetting, c: string, v: number): number => {
  const st = cs.start!;
  if (v) return v;
  return dflyOn(s, cs, c) ? st.dfly![c] : st.dflt[c] ?? st.base;
};
/** the command row f's start menu j gives character c, or null if c isn't picked there */
function startCmd(s: Sel, f: string, j: number, c: string): number | null {
  const cs = R[f].csets![j];
  if (!s.rc[f].has(c) || !(c in cs.start!.dflt)) return null;
  return startOf(s, cs, c, +csv(s, f, j, c));
}
const clashing = (st: { overlap: [number, number][] }, a: number, b: number) =>
  a === b || st.overlap.some(([x, y]) => (x === a && y === b) || (x === b && y === a));
export const cmdName = (cs: CharSetting, n: number) => String(cs.options.find(o => +o[1] === n)?.[0] ?? `command ${n}`);
const clashText = (cs: CharSetting, n: number, who: string, m: number) => n === m
  ? `collides with ${who} on ${cmdName(cs, n)}`
  : `collides with ${who}'s ${cmdName(cs, m)} (one motion is inside the other)`;
/** what menu value v (0: the feature's default) on row f's start menu j would collide with for
 *  character c: a move of their own, or another feature's start command (Flight's too) */
export const startClashes = (s: Sel, f: string, j: number, c: string, v?: number): string[] => {
  const cs = R[f].csets![j], st = cs.start!;
  const n = v === undefined ? startCmd(s, f, j, c) : startOf(s, cs, c, v);
  if (n === null) return [];
  const out: string[] = [];
  if (st.moves[c]?.includes(n)) out.push(`collides with a move of their own on ${cmdName(cs, n)}`);
  for (const [g, k] of STARTS) {
    if (g === f) continue;
    const m = startCmd(s, g, k, c);
    if (m !== null && clashing(st, n, m)) out.push(clashText(cs, n, BYID[g]?.name ?? g, m));
  }
  return out;
};

/** still on their own ability with every setting at its default: left out of the build */
export const isOwn = (s: Sel, f: string, c: string): boolean => {
  const r = R[f];
  return !!r.own && c in r.own && styOf(s, f, c) === r.own[c]
    && (!r.csets || r.csets.every((_, j) => csv(s, f, j, c) === csDef(f, j, c)));
};

const csIds = (s: Sel, f: string): string[] => !R[f].csets ? [] :
  R[f].chars.map(c => c[0]).filter(c => s.rc[f].has(c)).flatMap(c =>
    R[f].csets!.map((cs, j) => [cs, csv(s, f, j, c), j] as const)
      .filter(([, v, j]) => v !== csDef(f, j, c))
      .map(([cs, v]) => `${cs.feature}.${c}${cs.suffix}=${v}`));

/** the feature prefix a roster builds: its row's style (kinds), or its own id */
export const kindOf = (s: Sel, f: string): number => s.rkind[f] ?? 0;
const rIds = (s: Sel, f: string): string[] => {
  const p = R[f].kinds ? R[f].kinds![kindOf(s, f)][0] : f;
  const r = R[f], picked = r.chars.map(c => c[0]).filter(c => s.rc[f].has(c) && !isOwn(s, f, c));
  /* the plain id covers r.orig on the first style: when all of them are, it stands for them */
  const base = r.orig.every(c => picked.includes(c) && !styOf(s, f, c));
  const rest = base ? picked.filter(c => !r.orig.includes(c)) : picked;
  if (r.styles && picked.some(c => styOf(s, f, c))) {
    const k = styOf(s, f, picked[0]);
    if (picked.length === r.chars.length && picked.every(c => styOf(s, f, c) === k)) return [r.styles[k][0]];
    return [...(base ? [f] : []), ...rest.map(c => r.styles![styOf(s, f, c)][0] + '.' + c)];
  }
  if (r.all && picked.length === r.chars.length) return [r.all];
  return [...(base ? [p] : []), ...rest.map(c => p + '.' + c)];
};

/** a generated feature's characters changed from the original */
export const changed = (s: Sel, f: string) => G[f].chars.filter(c => s.gv[f][c[0]] !== c[2]);
const gIds = (s: Sel, f: string) => {
  const c = changed(s, f);
  return c.length ? c.map(x => `${f}.${x[0]}=${s.gv[f][x[0]]}`) : [f];
};
/** an option on by default (4th field) shows ticked while its id is left out */
export const oInv = (f: string, id: string) => !!(O[f].find(o => o[0] === id) ?? [])[3];
export const oOn = (s: Sel, f: string, id: string) => s.ov[f].has(id) !== oInv(f, id);
const oIds = (s: Sel, f: string) => O[f] ? O[f].map(o => o[0]).filter(id => s.ov[f].has(id)) : [];
/** a team feature goes into the build only with all six picked: FEATURE FEATURE.p1=A+B+C FEATURE.p2=D+E+F */
export const teamFull = (s: Sel, f: string) => s.team[f].every(Boolean);
const tIds = (s: Sel, f: string) => teamFull(s, f)
  ? [f, `${f}.p1=${s.team[f].slice(0, 3).join('+')}`, `${f}.p2=${s.team[f].slice(3).join('+')}`] : [];
const sIds = (s: Sel, f: string) => s.sv[f] !== S[f].default ? [`${S[f].feature}.${S[f].key}=${s.sv[f]}`] : [];

/** the command runs the patcher program (the release's mvc2-nap.exe / mvc2-nap: pasted into its window, or run in a terminal) or the Python script */
export const RUNNERS = { exe: './mvc2-nap', py: 'python tools/mvc2.py' } as const;
export type Runner = keyof typeof RUNNERS;

export const command = (s: Sel, runner: Runner): string => {
  const ids = ORDER.filter(i => s.sel.has(i)).flatMap(i => [
    ...(R[i] ? [...rIds(s, i), ...csIds(s, i)] : G[i] ? gIds(s, i) : T[i] ? tIds(s, i) : [V[i] ? s.vv[i] : i]),
    ...sRow(i).flatMap(k => sIds(s, k)),
    ...oIds(s, i),
  ]);
  return RUNNERS[runner] + ' build ' + (ids.length ? ids.join(' ') : 'none');
};

/* ---- saved selections (this browser only) ---- */

export const SKEY = {
  last: 'mvc2nap.last', pref: 'mvc2nap.preferred', runner: 'mvc2nap.runner',
  pick: 'mvc2nap.picked', only: 'mvc2nap.only',
};
export const store = {
  get: (k: string): unknown => { try { return JSON.parse(localStorage.getItem(k) ?? 'null'); } catch { return null; } },
  set: (k: string, v: unknown): boolean => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch { return false; } },
};

/** the saved form (the same as the old page's, so saved selections keep working) */
export const snap = (s: Sel) => ({
  sel: [...s.sel],
  rc: Object.fromEntries(Object.entries(s.rc).map(([f, c]) => [f, [...c]])),
  rsty: s.rsty, rkind: s.rkind, cv: s.cv, vv: s.vv, sv: s.sv,
  ov: Object.fromEntries(Object.entries(s.ov).map(([f, c]) => [f, [...c]])),
  gv: s.gv, team: s.team,
});

type Saved = Partial<{
  sel: unknown[]; rc: Record<string, unknown[]>; rsty: Record<string, Record<string, unknown>>; rkind: Record<string, unknown>;
  cv: Record<string, Record<string, unknown>[]>; vv: Record<string, unknown>; sv: Record<string, unknown>;
  ov: Record<string, unknown[]>; gv: Record<string, Record<string, unknown>>; team: Record<string, unknown[]>;
}>;

/** a saved selection may be from an older page: anything it names that no longer exists is skipped */
export const restore = (raw: unknown): Sel | null => {
  const s = raw as Saved | null;
  if (!s || !Array.isArray(s.sel)) return null;
  const d = blank();
  d.sel.clear();
  s.sel.filter((f): f is string => typeof f === 'string' && !!BYID[f]).forEach(f => d.sel.add(f));
  for (const f of [...d.sel]) if (d.sel.has(f)) (X[f] ?? []).forEach(c => d.sel.delete(c));
  for (const f in R) {
    const keys = new Set(R[f].chars.map(c => c[0]));
    (s.rc?.[f] ?? []).filter((c): c is string => typeof c === 'string' && keys.has(c)).forEach(c => d.rc[f].add(c));
  }
  for (const f in d.cv) {
    const src = s.cv?.[f] ?? [];
    R[f].csets!.forEach((cs, j) => {
      Object.entries(src[j] ?? {}).forEach(([c, v]) => { if (typeof v === 'string' && csOk(cs, v)) d.cv[f][j][c] = v; });
    });
  }
  for (const f in d.rsty) {
    const src = s.rsty?.[f] ?? {}, n = R[f].styles!.length;
    /* 0 counts too: a character whose own style isn't the first can be set to the first */
    R[f].chars.forEach(([c]) => { const v = src[c]; if (Number.isInteger(v) && (v as number) >= 0 && (v as number) < n) d.rsty[f][c] = v as number; });
  }
  for (const f in d.rkind) { const v = s.rkind?.[f]; if (Number.isInteger(v) && (v as number) >= 0 && (v as number) < R[f].kinds!.length) d.rkind[f] = v as number; }
  for (const f in V) { const o = s.vv?.[f]; if (V[f].opts.some(x => x[0] === o)) d.vv[f] = o as string; }
  for (const f in O) {
    const ok = new Set(O[f].map(o => o[0]));
    (s.ov?.[f] ?? []).filter((id): id is string => typeof id === 'string' && ok.has(id)).forEach(id => d.ov[f].add(id));
  }
  for (const f in S) { const v = s.sv?.[f]; d.sv[f] = Number.isInteger(v) && (v as number) >= S[f].min && (v as number) <= S[f].max ? v as number : S[f].default; }
  for (const f in G) {
    const g = G[f], src = s.gv?.[f] ?? {};
    g.chars.forEach(([k, , o]) => { const v = src[k]; d.gv[f][k] = Number.isInteger(v) && (v as number) >= g.min && (v as number) <= g.max ? v as number : o; });
  }
  for (const f in T) {
    const ok = new Set(T[f].map(c => c[0])), src = s.team?.[f] ?? [];
    d.team[f] = d.team[f].map((_, i) => {
      const v = src[i];
      return typeof v === 'string' && ok.has(v.replace(/:[bg]$/, '')) ? v : '';
    });
  }
  fromSel(d);
  return d;
};

/** Suggested Marvelous Mayhem: New Age of Patches + Magic ROM (recommended characters) + Universal Cancel */
export const suggested = (): Sel => {
  const d = blank();
  ['magic_rom', 'universal_cancel'].forEach(f => { if (BYID[f]) add(d, f); });
  R.magic_rom?.rec?.forEach(c => d.rc.magic_rom.add(c));
  fromSel(d);
  return d;
};
