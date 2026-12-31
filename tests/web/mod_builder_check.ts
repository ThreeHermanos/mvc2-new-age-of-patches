/* Mod Builder's own rules, without a browser: the mod format (web/src/builder/mod.ts), the saved mods
   (library.ts) and the build command (web/src/model.ts). tests/web/test_mod_builder.py runs it and
   hands the commands it writes to the build. */
import { writeFileSync } from 'node:fs';
import { DEFAULT, G, O, ORDER, R, S, T, TM, V, X, sRow } from '../../web/src/data';
import { add, blank, command, fromSel, rSync, suggested, teamSwap, type Sel } from '../../web/src/model';
import { cloneWork, emptyWork, readMod, releaseNote, workOf, writeMod, writePatches, type Work } from '../../web/src/builder/mod';
import * as lib from '../../web/src/builder/library';
import { RELEASE, compareReleases } from '../../web/src/release';

/* the browser's storage, and one that refuses */
const kept = new Map<string, string>();
let full = false;
(globalThis as any).localStorage = new Proxy({
  getItem: (k: string) => kept.get(k) ?? null,
  setItem: (k: string, v: string) => { if (full) throw new Error('full'); kept.set(k, v); },
  removeItem: (k: string) => { kept.delete(k); },
}, { ownKeys: () => [...kept.keys()], getOwnPropertyDescriptor: (_, k) => kept.has(k as string) ? { enumerable: true, configurable: true, value: kept.get(k as string) } : undefined });

let n = 0;
const bad: string[] = [];
const ok = (name: string, cond: boolean, saw?: unknown) => { n++; if (!cond) bad.push(name + (saw === undefined ? '' : ': ' + JSON.stringify(saw))); };
const same = (name: string, a: unknown, b: unknown) => ok(name, JSON.stringify(a) === JSON.stringify(b), { saw: a, expected: b });
const json = <X,>(v: X): X => JSON.parse(JSON.stringify(v));

/* ---- every patch with every value each of its settings takes ---- */

const commands: Record<string, string> = {};
const SIX = Object.fromEntries(Object.keys(T).map(f => [f, T[f].slice(0, 6).map((c, i) => c[0] + ['', ':b', ':g'][i % 3])]));
const only = (f: string, change: (s: Sel) => void = () => {}): Work => {
  const w = emptyWork();
  w.members.add(f); add(w.s, f); fromSel(w.s);
  if (T[f]) w.s.team[f] = [...SIX[f]];
  change(w.s);
  return w;
};
/** saved, read back: nothing lost, the same patches, settings and command */
const trip = (name: string, w: Work) => {
  const was = command(w.s, 'py'), r = readMod(json(writeMod('a mod', w)));
  if (!r.ok) return ok(`${name} is read back`, false, r.why);
  same(`${name}: nothing couldn't be loaded`, r.issues, []);
  same(`${name}: the same command`, command(r.work.s, 'py'), was);
  same(`${name}: the same patches and settings`, writePatches(r.work), writePatches(w));
  commands[name] = was;
};

for (const f of ORDER) {
  trip(f, only(f));
  const r = R[f];
  if (r) {
    trip(`${f}, everyone`, only(f, s => { r.chars.forEach(c => s.rc[f].add(c[0])); rSync(s, f); }));
    for (const [c] of r.chars) trip(`${f}, ${c} alone`, only(f, s => { s.rc[f] = new Set([c]); rSync(s, f); }));
    r.styles?.forEach((st, k) => trip(`${f}, style ${st[0]}`, only(f, s => { r.chars.forEach(([c]) => { s.rc[f].add(c); s.rsty[f][c] = k; }); rSync(s, f); })));
    r.csets?.forEach((cs, j) => {
      const values = [...cs.options.map(o => String(o[1])), ...(cs.custom ? cs.custom.slice(0, 2).map(String) : [])];
      values.forEach(v => trip(`${f}, ${cs.name} ${v}`, only(f, s => { r.chars.forEach(([c]) => { s.rc[f].add(c); s.cv[f][j][c] = v; }); rSync(s, f); })));
    });
  }
  V[f]?.opts.forEach(o => trip(`${f}, version ${o[0]}`, only(f, s => { s.vv[f] = o[0]; })));
  sRow(f).forEach(k => [S[k].min, S[k].max].forEach(v => trip(`${f}, ${k} ${v}`, only(f, s => { s.sv[k] = v; }))));
  O[f]?.forEach(o => trip(`${f}, option ${o[0]}`, only(f, s => { s.ov[f].add(o[0]); })));
  if (G[f]) [G[f].min, G[f].max].forEach(v => trip(`${f}, all ${v}`, only(f, s => { G[f].chars.forEach(c => { s.gv[f][c[0]] = v; }); })));
  TM[f]?.forEach(([m]) => trip(`${f}, ${m}`, only(f, s => { s.tm[f] = m; })));
}
/* every patch at once, less the ones another can't be built with */
const all = emptyWork();
for (const f of ORDER) { all.members.add(f); if (!(X[f] ?? []).some(c => all.s.sel.has(c))) add(all.s, f); }
fromSel(all.s);
for (const f of Object.keys(T)) all.s.team[f] = [...SIX[f]];
trip('every patch', all);
trip('the default', workOf(blank()));
trip('the suggested Mayhem', workOf(suggested()));

/* ---- the default, off, and an empty mod ---- */

same('the default mod holds the default patches', [...workOf(blank()).members], DEFAULT);
same('an empty mod builds the original game', command(emptyWork().s, 'py'), 'python tools/mvc2.py build none');
{
  const w = only('flight');
  w.s.sel.delete('flight'); fromSel(w.s);
  const r = readMod(json(writeMod('off', w)));
  ok('a patch that is off stays in the mod', r.ok && r.work.members.has('flight') && !r.work.s.sel.has('flight'));
  const c = cloneWork(all);
  c.members.clear(); c.s.sel.clear();
  ok('a copy is its own', all.members.size > 0 && all.s.sel.size > 0);
}

/* ---- Quick Start's teams and mode ---- */

for (const f of Object.keys(T)) {
  const w = only(f), cmd = (x: Work) => command(x.s, 'py');
  ok('Training is the default, left out of the command', !cmd(w).includes('.mode='), cmd(w));
  w.s.tm[f] = 'versus';
  ok('Versus is in the command', cmd(w).endsWith(` ${f}.mode=versus`), cmd(w));
  w.s.team[f][4] = '';
  same('five characters: left out of the build', cmd(w), 'python tools/mvc2.py build none');
  const five = readMod(json(writeMod('five', w)));
  ok('five characters are kept in the mod', five.ok && five.issues.length === 0 && five.work.s.team[f].filter(Boolean).length === 5);
  const s = only(f).s, [a, b] = [s.team[f][0], s.team[f][5]];
  teamSwap(s, f, 0, 5);
  same('two places trade characters', [s.team[f][0], s.team[f][5]], [b, a]);
}

/* ---- what doesn't fit is named and the rest loads ---- */

const file = (patches: unknown[], more: object = {}) => ({ format: 'mvc2-mod', version: 1, release: RELEASE, name: 'm', saved: '', patches, ...more });
const read = (patches: unknown[], more?: object) => { const r = readMod(file(patches, more)); if (!r.ok) throw new Error(r.why); return r; };
const issues = (patches: unknown[]) => read(patches).issues.map(i => [i.patch, i.what ?? '', i.why].join(' | '));
{
  const r = read([{ id: 'no_such_patch', name: 'Old Patch', on: true }, { id: 'parry', on: true, characters: ['ryu'] }]);
  ok('an unknown patch is named and the rest loads', r.issues.length === 1 && r.issues[0].patch === 'Old Patch (no_such_patch)' && r.work.s.rc.parry.has('ryu'), r.issues);
}
same('a table\'s own words are not patches', issues([{ id: 'constructor' }, { id: '__proto__' }]).length, 2);
same('a patch twice', issues([{ id: 'tac' }, { id: 'tac' }]).length, 1);
same('entries that are not patches', issues([null, 5, 'tac', [], {}]).length, 5);
const BAD: [string, Record<string, unknown>, number][] = [
  ['an unknown character', { id: 'parry', characters: ['ryu', 'goku'] }, 1],
  ['nobody that loads: switched off', { id: 'parry', characters: ['goku'] }, 2],
  ['characters that are not a list', { id: 'parry', characters: 'ryu' }, 1],
  ['an unknown setting', { id: 'parry', characters: ['ryu'], color: 'red' }, 1],
  ['on that is not true or false', { id: 'parry', characters: ['ryu'], on: 'yes' }, 1],
  ['a stamina out of range', { id: 'stamina', values: { ryu: 99999 } }, 1],
  ['a mode that is not there', { id: 'quick_start', mode: 'arcade' }, 1],
  ['a team slot too many', { id: 'quick_start', team: ['ryu', 'ken', 'akuma', 'guile', 'dan', 'cable', 'storm'] }, 1],
  ['an assist type that is not there', { id: 'quick_start', team: ['ryu:z'] }, 1],
];
for (const [name, e, count] of BAD) if (ORDER.includes(e.id as string)) ok(name, issues([e]).length === count, issues([e]));
  else ok(`${name}: ${e.id} is on the page`, false);
ok('a bad mode keeps the default', read([{ id: 'quick_start', mode: 'arcade' }]).work.s.tm.quick_start === 'training');
{
  const [a, b] = Object.entries(X).flatMap(([f, l]) => l.map(c => [f, c])).find(([f, c]) => ORDER.includes(f) && ORDER.includes(c)) ?? [];
  if (a && b) {
    const r = read([a, b].map(id => ({ id, on: true, ...(R[id] ? { characters: [R[id].chars[0][0]] } : {}) })));
    ok('two that can\'t be combined: both stay, one is switched off', r.work.members.size === 2 && r.work.s.sel.size === 1 && r.issues.length === 1, r.issues);
  }
}
for (const [name, raw] of Object.entries({
  'nothing': null, 'a list': [], 'another format': { format: 'other' }, 'no version': file([], { version: undefined }),
  'version 0': file([], { version: 0 }), 'a newer format': file([], { version: 2 }), 'no name': file([], { name: '  ' }), 'no patches': file([], { patches: {} }),
})) ok(`${name} is refused with a reason`, (r => !r.ok && r.why.length > 0)(readMod(raw)));

/* ---- releases ---- */

ok('this release has no note', releaseNote(RELEASE) === null);
ok('an older release says so', !!releaseNote('0.1.0')?.includes('an older'));
ok('a newer release says so', !!releaseNote('99.0.0')?.includes('a newer'));
ok('0.10 is newer than 0.9', compareReleases('0.10.0', 'v0.9.9-alpha') > 0);
ok('an unknown release has no note', releaseNote('') === null);

/* ---- the saved mods ---- */

{
  const w = only('tac'), id = lib.newId(), put = (i: string, name: string, saved: string) => lib.saveMod(i, { ...writeMod(name, w), saved });
  ok('a mod is saved', put(id, 'My Mod', '2026-01-01') && lib.listMods().length === 1);
  put('b', 'Newer', '2026-02-01');
  same('the last saved comes first', lib.listMods().map(m => m.read.name), ['Newer', 'My Mod']);
  ok('a name is taken in any case', !!lib.nameError('  my   MOD ') && !!lib.nameError(''));
  ok('its own name is free to the mod', lib.nameError('My Mod', id) === null);
  same('a free name', [lib.freeName('My Mod'), lib.freeName('Other')], ['My Mod (2)', 'Other']);
  ok('a long name still fits with its number', lib.freeName('x'.repeat(200)).length <= lib.NAME_MAX);
  ok('renaming keeps the patches', lib.renameMod(id, 'Renamed') && (r => !!r && r.ok && r.name === 'Renamed' && r.work.members.has('tac'))(lib.loadMod(id)));
  kept.set('mvc2nap.mod.x', '{broken');
  ok('a damaged mod is listed, not lost', lib.listMods().some(m => m.id === 'x' && !m.read.ok));
  full = true;
  ok('storage that refuses is reported', put('c', 'No room', '') === false);
  full = false;
  lib.deleteMod(id);
  ok('a deleted mod is gone', lib.loadMod(id) === null && kept.has('mvc2nap.mod.b'));
  ok('only mods are mods', lib.isModKey('mvc2nap.mod.b') && !lib.isModKey('mvc2nap.teams'));
}

if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify(commands));
console.log(`mod builder: ${n} checks, ${bad.length} failed`);
bad.slice(0, 40).forEach(b => console.log('  FAIL ' + b.slice(0, 400)));
process.exit(bad.length ? 1 : 0);
