/* The mods saved in this browser: one localStorage entry a mod, so saving one never rewrites
   another. */
import { store } from '../model';
import { readMod, type ModFile, type Read } from './mod';

const KEY = 'mvc2nap.mod.';
export interface Saved { id: string; read: Read }

const ids = (): string[] => {
  try { return Object.keys(localStorage).filter(k => k.startsWith(KEY)).map(k => k.slice(KEY.length)); } catch { return []; }
};
export const loadMod = (id: string): Read | null => ids().includes(id) ? readMod(store.get(KEY + id)) : null;
/** every saved mod, the last saved first */
export const listMods = (): Saved[] => ids().map(id => ({ id, read: readMod(store.get(KEY + id)) }))
  .sort((a, b) => b.read.saved.localeCompare(a.read.saved));
/** false: the browser refused (storage blocked or full) */
export const saveMod = (id: string, m: ModFile): boolean => store.set(KEY + id, m);
/** only the name changes: the saved patches stay as they are, loaded or not */
export const renameMod = (id: string, name: string): boolean => {
  const raw = store.get(KEY + id);
  return typeof raw === 'object' && raw !== null && store.set(KEY + id, { ...raw, name });
};
export const deleteMod = (id: string) => { try { localStorage.removeItem(KEY + id); } catch { /* storage blocked: nothing is saved */ } };
export const newId = (): string => {
  const have = ids();
  for (;;) {
    const id = [...crypto.getRandomValues(new Uint8Array(8))].map(b => (b % 36).toString(36)).join('');
    if (!have.includes(id)) return id;
  }
};
/** storage changed in another tab */
export const isModKey = (k: string | null) => k === null || k.startsWith(KEY);

/* ---- names: one mod a name ---- */

export const NAME_MAX = 60;
export const tidy = (n: string) => n.replace(/\s+/g, ' ').trim().slice(0, NAME_MAX);
const same = (a: string, b: string) => tidy(a).toLowerCase() === tidy(b).toLowerCase();
/** the name of another mod (not `but`) that already has this name: upper and lower case count as the same */
export const taken = (name: string, but?: string): string | undefined => listMods().find(m => m.id !== but && same(m.read.name, name))?.read.name;
/** why a name can't be used, or null */
export const nameError = (name: string, but?: string): string | null => {
  const other = tidy(name) && taken(name, but);
  return !tidy(name) ? 'Give the mod a name.' : other ? `You already have a mod called ${other}. Pick another name.` : null;
};
/** the name, or "name (2)", "name (3)"... when it is taken */
export const freeName = (name: string): string => {
  const base = tidy(name);
  if (!taken(base)) return base;
  for (let n = 2; ; n++) {
    const end = ` (${n})`, t = base.slice(0, NAME_MAX - end.length).trim() + end;
    if (!taken(t)) return t;
  }
};
