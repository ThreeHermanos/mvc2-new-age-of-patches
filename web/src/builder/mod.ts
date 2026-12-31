/* A mod: a named set of patches with their settings. This file is its format: how it is
   written, and how it is read back with every part checked.

   Format 1 (JSON, the same in this browser's storage and in an exported file):
     { format: 'mvc2-mod', version: 1, release: the patch set it was saved with, name, saved,
       patches: [{ id, name, on, ...the settings its card has }] }
   Settings are written by name (a style's feature id, a setting's feature id), never by their
   place in a list, so a list that changes order can't change a mod.

   Reading never guesses. A newer format is refused whole. In a format this page reads, each
   patch and setting it doesn't know is left out and named, and the rest loads. A change to the
   format raises VERSION and adds a step to `upgrade`. */
import { BYID, G, O, ORDER, R, S, T, TM, V, X, sRow, type Roster } from '../data';
import { blank, changed, clone, csOk, fromSel, type Sel } from '../model';
import { RELEASE, compareReleases } from '../release';

export const FORMAT = 'mvc2-mod';
export const VERSION = 1;

/** an open mod's content: the patches in it, and the selection their cards work on. A patch in
 *  the mod is on (it goes into the build) while it is in s.sel */
export interface Work { members: Set<string>; s: Sel }

interface Entry {
  id: string;
  /** the patch's title when it was saved: only for telling the user about one this page lacks */
  name: string;
  on: boolean;
  /** a roster's picked characters */
  characters?: string[];
  /** character -> the feature id of their style */
  styles?: Record<string, string>;
  /** setting (its feature id and suffix) -> character -> value */
  settings?: Record<string, Record<string, string>>;
  /** the version's feature id */
  version?: string;
  /** number setting id -> value */
  numbers?: Record<string, number>;
  /** the option feature ids in the build */
  options?: string[];
  /** custom stamina: character -> value, where it isn't the original */
  values?: Record<string, number>;
  /** two teams of three */
  team?: string[];
  /** where those teams start: Training or Versus */
  mode?: string;
}
export interface ModFile {
  format: typeof FORMAT; version: number; release: string; name: string; saved: string; patches: Entry[];
}

/** something in a mod that couldn't be loaded: which patch, which part of it, and why */
export interface Issue { patch: string; what?: string; why: string }
export type Read =
  | { ok: true; name: string; release: string; saved: string; work: Work; issues: Issue[] }
  | { ok: false; name: string; saved: string; why: string };

/* names come from files and storage: only a table's own keys count ('constructor' isn't a patch) */
const has = (o: object, k: string) => Object.prototype.hasOwnProperty.call(o, k);
const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const str = (v: unknown) => typeof v === 'string' ? v : '';
/** a value as the user should see it, never long */
const show = (v: unknown) => { const t = typeof v === 'string' ? v : JSON.stringify(v) ?? String(v); return t.length > 60 ? t.slice(0, 57) + '...' : t; };

export const emptyWork = (): Work => { const s = blank(); s.sel.clear(); fromSel(s); return { members: new Set(), s }; };
/** a mod holding exactly what a selection of the patches page has checked */
export const workOf = (s: Sel): Work => ({ members: new Set(s.sel), s: clone(s) });
export const cloneWork = (w: Work): Work => ({ members: new Set(w.members), s: clone(w.s) });

/* ---- writing ---- */

const cKey = (cs: { feature: string; suffix: string }) => cs.feature + cs.suffix;
const pickKeys = <T>(o: Record<string, T>, keys: string[]): Record<string, T> =>
  Object.fromEntries(keys.filter(k => has(o, k)).map(k => [k, o[k]]));

function entry({ s }: Work, f: string): Entry {
  const e: Entry = { id: f, name: BYID[f].name, on: s.sel.has(f) };
  const r = R[f];
  if (r) {
    const chars = r.chars.map(c => c[0]);
    e.characters = chars.filter(c => s.rc[f].has(c));
    if (r.styles) e.styles = Object.fromEntries(Object.entries(pickKeys(s.rsty[f], chars)).map(([c, k]) => [c, r.styles![k][0]]));
    if (r.csets) e.settings = Object.fromEntries(r.csets.map((cs, j) => [cKey(cs), pickKeys(s.cv[f][j], chars)]));
  }
  if (V[f]) e.version = s.vv[f];
  if (sRow(f).length) e.numbers = Object.fromEntries(sRow(f).map(k => [k, s.sv[k]]));
  if (O[f]) e.options = O[f].map(o => o[0]).filter(id => s.ov[f].has(id));
  if (G[f]) e.values = Object.fromEntries(changed(s, f).map(([c]) => [c, s.gv[f][c]]));
  if (T[f]) e.team = [...s.team[f]];
  if (TM[f]) e.mode = s.tm[f];
  return e;
}
export const writePatches = (w: Work): Entry[] => ORDER.filter(f => w.members.has(f)).map(f => entry(w, f));
export const writeMod = (name: string, w: Work): ModFile =>
  ({ format: FORMAT, version: VERSION, release: RELEASE, name, saved: new Date().toISOString(), patches: writePatches(w) });

/* ---- reading ---- */

/** brings an older format up to VERSION, a step a version. Format 1 is the first */
const upgrade = (raw: Record<string, unknown>) => raw;

const MISSING = "It isn't in this release.";
/** the line above what couldn't be loaded, when the mod is from another release */
export const releaseNote = (release: string): string | null => {
  const c = compareReleases(release, RELEASE);
  return !c ? null : `It was saved with ${c > 0 ? 'a newer' : 'an older'} release of the patches (${release}). This page has ${RELEASE}`
    + (c > 0 ? ', so newer patches are missing here.' : ', and some patches may have been renamed or removed since.');
};

export function readMod(raw: unknown): Read {
  const name = isObj(raw) ? str(raw.name).trim() : '', saved = isObj(raw) ? str(raw.saved) : '';
  const no = (why: string): Read => ({ ok: false, name, saved, why });
  if (!isObj(raw) || raw.format !== FORMAT) return no("This isn't a Mod Builder mod, or its data is damaged.");
  const v = raw.version;
  if (typeof v !== 'number' || !Number.isInteger(v) || v < 1) return no(`Its format version (${show(v)}) isn't one that exists.`);
  if (v > VERSION) return no(`It uses mod format ${v}, and this page reads up to format ${VERSION}. Open it with a newer Mod Builder.`);
  const m = upgrade(raw);
  if (!name) return no('It has no name.');
  if (!Array.isArray(m.patches)) return no('It has no list of patches.');

  const release = str(m.release);
  const w = emptyWork(), issues: Issue[] = [];
  for (const e of m.patches as unknown[]) {
    if (!isObj(e) || !str(e.id)) { issues.push({ patch: show(e), why: "This entry isn't a patch." }); continue; }
    const id = str(e.id);
    if (!has(BYID, id)) { issues.push({ patch: str(e.name) ? `${show(e.name)} (${show(id)})` : show(id), why: MISSING }); continue; }
    if (w.members.has(id)) { issues.push({ patch: BYID[id].name, why: 'Listed twice. The first one was loaded.' }); continue; }
    w.members.add(id);
    readEntry(w, id, e, issues);
  }
  /* two that can't be built together: the first stays on, as when both are checked by hand */
  for (const f of ORDER) if (w.s.sel.has(f)) for (const c of X[f] ?? []) if (w.s.sel.has(c)) {
    w.s.sel.delete(c);
    issues.push({ patch: BYID[c].name, why: `It can't be combined with ${BYID[f].name}, so it is in the mod but switched off.` });
  }
  fromSel(w.s);
  return { ok: true, name, release, saved, work: w, issues };
}

const whyNoChar = (r: Roster, c: string) => {
  const l = [...(r.fixed ?? []), ...(r.off ?? [])].find(x => x[0] === c);
  return l ? `${l[2].replace(/\.$/, '')}.` : MISSING;
};

/** one patch's settings into the selection; what doesn't fit keeps its default and is named */
function readEntry({ s }: Work, f: string, e: Record<string, unknown>, issues: Issue[]) {
  const bad = (what: string, why: string) => { issues.push({ patch: BYID[f].name, what, why }); };
  const range = (min: number, max: number) => `Must be a whole number from ${min} to ${max}. The default was kept.`;
  const whole = (v: unknown, min: number, max: number): v is number => Number.isInteger(v) && (v as number) >= min && (v as number) <= max;
  const SHAPE = 'Not in a form this page can read. The default was kept.';
  /** a part of the entry: undefined when it is missing, reported when it has the wrong shape */
  const obj = (k: string, v: unknown): Record<string, unknown> => { if (isObj(v)) return v; if (v !== undefined) bad(k, SHAPE); return {}; };
  const arr = (k: string, v: unknown): unknown[] | undefined => { if (Array.isArray(v)) return v; if (v !== undefined) bad(k, SHAPE); return undefined; };

  let on = e.on !== false;
  if (e.on !== undefined && typeof e.on !== 'boolean') bad('on', 'Must be true or false. It was switched on.');
  const known = new Set(['id', 'name', 'on']);
  const r = R[f];
  if (r) {
    const names = new Map(r.chars), char = (c: string) => names.get(c) ?? c;
    known.add('characters');
    const list = arr('characters', e.characters);
    for (const c of list ?? []) {
      if (typeof c === 'string' && names.has(c)) s.rc[f].add(c);
      else bad(`character ${show(c)}`, typeof c === 'string' ? whyNoChar(r, c) : MISSING);
    }
    /* checked with nobody picked would get the default characters, which nobody asked for */
    if (on && list?.length && !s.rc[f].size) { on = false; bad('characters', 'None of them could be loaded, so it is in the mod but switched off.'); }
    if (r.styles) {
      known.add('styles');
      for (const [c, v] of Object.entries(obj('styles', e.styles))) {
        const k = r.styles.findIndex(x => x[0] === v);
        if (!names.has(c)) bad(`style of ${show(c)}`, whyNoChar(r, c));
        else if (k < 0) bad(`${char(c)}'s style ${show(v)}`, MISSING);
        else s.rsty[f][c] = k;
      }
    }
    if (r.csets) {
      known.add('settings');
      for (const [key, vals] of Object.entries(obj('settings', e.settings))) {
        const j = r.csets.findIndex(cs => cKey(cs) === key), cs = r.csets[j];
        if (!cs) { bad(`setting ${show(key)}`, MISSING); continue; }
        for (const [c, v] of Object.entries(obj(cs.name, vals))) {
          if (!names.has(c)) bad(`${cs.name} of ${show(c)}`, whyNoChar(r, c));
          else if (typeof v !== 'string' || !csOk(cs, v)) bad(`${char(c)}'s ${cs.name} ${show(v)}`, 'Not a value this setting takes. The default was kept.');
          else s.cv[f][j][c] = v;
        }
      }
    }
  }
  if (V[f]) {
    known.add('version');
    if (V[f].opts.some(o => o[0] === e.version)) s.vv[f] = e.version as string;
    else if (e.version !== undefined) bad(`${V[f].name} ${show(e.version)}`, MISSING + ' The default was kept.');
  }
  const nums = sRow(f);
  if (nums.length) {
    known.add('numbers');
    for (const [k, v] of Object.entries(obj('numbers', e.numbers))) {
      if (!nums.includes(k)) bad(`setting ${show(k)}`, MISSING);
      else if (!whole(v, S[k].min, S[k].max)) bad(`${S[k].name} ${show(v)}`, range(S[k].min, S[k].max));
      else s.sv[k] = v;
    }
  }
  if (O[f]) {
    known.add('options');
    for (const id of arr('options', e.options) ?? []) {
      if (O[f].some(o => o[0] === id)) s.ov[f].add(id as string);
      else bad(`option ${show(id)}`, MISSING);
    }
  }
  if (G[f]) {
    known.add('values');
    const g = G[f];
    for (const [c, v] of Object.entries(obj('values', e.values))) {
      const who = g.chars.find(x => x[0] === c);
      if (!who) bad(`value of ${show(c)}`, MISSING);
      else if (!whole(v, g.min, g.max)) bad(`${who[1]}'s value ${show(v)}`, range(g.min, g.max));
      else s.gv[f][c] = v;
    }
  }
  if (T[f]) {
    known.add('team');
    (arr('team', e.team) ?? []).forEach((v, i) => {
      if (v === '') return;
      if (i < 6 && typeof v === 'string' && T[f].some(c => c[0] === v.replace(/:[bg]$/, ''))) s.team[f][i] = v;
      else bad(`team slot ${i + 1} (${show(v)})`, i < 6 ? MISSING : 'There are only six slots.');
    });
  }
  if (TM[f]) {
    known.add('mode');
    if (TM[f].some(m => m[0] === e.mode)) s.tm[f] = e.mode as string;
    else if (e.mode !== undefined) bad(`mode ${show(e.mode)}`, MISSING + ' The default was kept.');
  }
  for (const k of Object.keys(e)) if (!known.has(k)) bad(`setting ${show(k)}`, MISSING);
  if (on) s.sel.add(f);
}
