/* Writes web/src/design/ownsets.json: the moves each character's own wake-up setups use
   (web/src/design/ownsets.ts) that the bundled profiles (profiles.json) don't carry: the command
   grabs, teleports, flight start, double jump and projectile, read from the disc data beside the
   move viewer (docs/sprites/PLxx.js, made on your computer by tools/sprite_dump.py, and
   docs/move_sequences.js, move_list.js). Then, with the bundled profiles, it works out every
   attacker against every defender and writes tests/autotest/wakeup_own/<attacker>.json (the full
   matrix against Ryu, the counts against each defender), a summary to wakeup_own/index.json, and lists the
   cells where the theory disagrees with the measured all-pairs results (tests/autotest/wakeup_results).

     cd web && npx rolldown ../tests/autotest/wakeup_own.ts -o ../build/wakeup_own.mjs --format esm
     node ../build/wakeup_own.mjs ../docs src/design/profiles.json src/design/ownsets.json ../tests/autotest/wakeup_own

   Theory only: nothing here runs the game. */
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
import type { CharData, ListMove } from '../../web/src/moves/model';
import { moveOf, type MoveInfo, type Profile, type Measured } from '../../web/src/design/allchars';
import { readRec } from '../../web/src/design/frames';
import { DOUBLE_JUMP, FLIERS, GRABS, PASS_ATTACK, PASS_CROSS, PROJ, TELES, ownMatrixOf, tallyOf, type Extras } from '../../web/src/design/ownsets';

const [docs, profIn, out, dir] = process.argv.slice(2);
if (!docs || !profIn || !out) throw new Error('usage: node wakeup_own.mjs DOCS_DIR PROFILES_JSON OUT_JSON [REPORT_DIR]');
const win: Record<string, any> = {};
const load = (f: string) => { const p = join(docs, f); if (!existsSync(p)) return false; runInNewContext(readFileSync(p, 'utf8'), { window: win }); return true; };
for (const f of ['move_sequences.js', 'move_list.js']) if (!load(f)) console.warn(`missing ${f}`);
const charOf = (id: number): CharData | null => {
  if (!win.MVC2_SPRITES?.[id]) load(`sprites/PL${id.toString(16).toUpperCase().padStart(2, '0')}.js`);
  return win.MVC2_SPRITES?.[id] ?? null;
};
const bundle = JSON.parse(readFileSync(profIn, 'utf8')) as { psy: MoveInfo | null; chars: Profile[]; measured?: Measured };
const bySlug = new Map(bundle.chars.map(c => [c.slug, c]));

/** the hit record the move's sequence sets first (move_sequences.js recs), for its guard */
function recOf(id: number, m: ListMove): number {
  // a command normal names its record in the move list's note ("Hit record 0x19")
  const n = /Hit record 0x([0-9A-F]+)/i.exec(m.note ?? ''); if (n) return parseInt(n[1], 16);
  const s = m.seq; if (!s) return -1;
  const q = win.MVC2_SEQUENCES?.[id]?.[s[0]]?.[s[1]];
  for (const v of q?.variants ?? []) if (v.recs?.length) return v.recs[0][0];
  return -1;
}
/** a move of the list by name: its first variant's animations, or, for a grab, the one that misses
 *  (the catch is in its first animation) */
function extra(C: CharData, list: ListMove[], name: string, whole: boolean, air = false): { name: string; m: MoveInfo | null; why?: string } {
  const lm = list.find(x => x.name === name && (air || !x.air));
  if (!lm) return { name, m: null, why: 'not in the move list' };
  let anims = (lm.variants?.find(v => /miss/.test(v.label))?.anims ?? lm.anims) as [number, number][];
  // the double jump: its own animations, after the first jump's (1/1)
  if (air && anims[0]?.[0] === 1) anims = anims.slice(1);
  if (!anims.length) return { name, m: null, why: 'no animation' };
  const m = moveOf(C, name, whole ? anims : [anims[0]], recOf(C.id, lm));
  if (m && !m.rec) { const r = recOf(C.id, lm); if (r >= 0) m.rec = readRec(C.records[r]); }
  return { name, m };
}
const X: Extras = {};
for (const p of bundle.chars) {
  const C = charOf(p.id), list: ListMove[] | undefined = win.MVC2_MOVE_LIST?.[p.id];
  if (!C || !list) { console.warn(`no disc data for ${p.name}`); continue; }
  const e: Extras[string] = {};
  (GRABS[p.slug] ?? []).forEach((n, k) => { e[`grab${k}`] = extra(C, list, n, false); });
  if (TELES[p.slug]) e.tele = extra(C, list, TELES[p.slug], true);
  if (FLIERS[p.slug]) e.fly = extra(C, list, FLIERS[p.slug], false);
  if (DOUBLE_JUMP[p.slug]) e.dj = extra(C, list, DOUBLE_JUMP[p.slug], true, true);
  if (PROJ[p.slug]) e.proj = extra(C, list, PROJ[p.slug].name, false);
  // the air command normals (stick down, down-forward or forward) and air specials with a hit box of
  // their own (a projectile's boxes are its effect's, so it drops out): dives, drills, drops, and the
  // instant overheads the six plain air normals miss
  list.filter(m => m.air && !/second press/.test(m.name) && ((m.section === 'Command normals' && /^[↓↘→↙]/.test(m.input)) || m.section === 'Special moves'))
    .forEach((lm, k) => {
      const x = extra(C, list, lm.name, lm.section === 'Special moves', true);
      if (!x.m || !x.m.startup || !x.m.hit.length) return;
      const hit0 = (x.m.hitK?.[0] ?? x.m.hit.map((_, i) => i)).map(i => x.m!.hit[i]);
      e[`air${k}`] = { ...x, hit0, sec: lm.section, input: lm.input };
    });
  // Storm's dive (ownsets.ts 'la'): guarded high or low (measured)
  if (p.slug === 'storm') { e.la = extra(C, list, 'Lightning Attack', true); if (e.la.m) e.la.m.guard = 'mid'; }
  if (PASS_ATTACK[p.slug]) e.pass = extra(C, list, PASS_ATTACK[p.slug], true);
  if (PASS_CROSS[p.slug]) e.cross = extra(C, list, PASS_CROSS[p.slug], true);
  if (p.airDash === 'fwd') e.adash = extra(C, list, 'Air dash', false, true);
  // keep what the rules use: no animation boxes past the first few
  for (const v of Object.values(e)) if (v.m) v.m = { ...v.m, hitK: undefined, catchF: v.m.catchF.slice(0, 4) };
  if (Object.keys(e).length) X[p.slug] = e;
}
writeFileSync(out, JSON.stringify({ note: 'Made by tests/autotest/wakeup_own.ts from the disc data: the extra moves of web/src/design/ownsets.ts. Do not edit by hand.', moves: X }) + '\n');
console.log(`extras: ${out}`);

if (dir) {
  mkdirSync(dir, { recursive: true });
  const index: any[] = [];
  // measured cells per attacker|defender (wakeup_results/<att>_<def>.json): side by a|d|tr
  const res = join(dir, '..', 'wakeup_results');
  const measuredOf = (a: string, d: string): Record<string, string> | null => {
    const f = join(res, `${a}_${d}.json`); if (!existsSync(f)) return null;
    const j = JSON.parse(readFileSync(f, 'utf8')), o: Record<string, string> = {};
    // a passing cell: the game did what the explorer's verdict says; a failing one: it didn't
    for (const c of j.cells ?? []) o[`${c.a}|${c.d}|${c.tr ? 1 : 0}`] = c.pass ? c.explorer.side : 'FAIL';
    return o;
  };
  const contra: string[] = [];
  // every attacker against every defender: the full matrix against Ryu (<attacker>.json), the counts
  // against each defender (<attacker>.json's byDefender) and in total (index.json)
  const t0 = Date.now();
  for (const A of bundle.chars) {
    const byDefender: Record<string, ReturnType<typeof tallyOf> & { columns: string[] }> = {};
    const total = { M: 0, R: 0, N: 0, na: 0, unk: 0 };
    let ryuDoc: any = null;
    for (const D of bundle.chars) {
      const m = ownMatrixOf(A, D, bundle.psy, X, bundle.measured);
      const ms = measuredOf(A.slug, D.slug);
      if (ms) for (const c of m.cells) {
        const o = m.attacks.find(x => x.id === c.a); if (!o?.via) continue;
        const k = `${o.via}|${c.d}|${c.tr ? 1 : 0}`, got = ms[k];
        if (got && got !== c.side && (o.via === o.id || o.kind === 'flylo'))
          contra.push(`${A.slug} vs ${D.slug}: ${c.a} (as ${o.via}) vs ${c.d}${c.tr ? ' TR' : ''}: theory ${c.side}, ${got === 'FAIL' ? 'the game test failed' : `measured ${got}`}`);
      }
      const t = tallyOf(m);
      for (const k of ['M', 'R', 'N', 'na', 'unk'] as const) total[k] += t[k];
      byDefender[D.slug] = { ...t, columns: m.attacks.map(a => a.id) };
      if (D.slug === 'ryu') ryuDoc = { attacker: A.slug, defender: D.slug, knockdowns: m.kds,
        attacks: m.attacks.map(({ id, name, short, kind, via, first, timing, timingWhy, assumed, after, bad }) => ({ id, name, short, kind, via, first, timing, timingWhy, assumed, after, bad })),
        lacks: m.lacks, notCovered: m.notCovered, tally: t, cells: m.cells.map(c => ({ a: c.a, d: c.d, tr: c.tr, side: c.side, short: c.short, title: c.title, basis: c.basis, ev: c.ev })) };
    }
    writeFileSync(join(dir, `${A.slug}.json`), JSON.stringify({ ...ryuDoc, byDefender, total }, null, 1) + '\n');
    // the columns he has against any defender, and how many defenders each one fits against
    const fits: Record<string, number> = {};
    for (const b of Object.values(byDefender)) for (const id of b.columns) fits[id] = (fits[id] ?? 0) + 1;
    index.push({ attacker: A.slug,
      columns: ryuDoc.attacks.map((a: any) => `${a.short} [${a.kind}${a.timing === 'unknown' ? ', timing unknown' : a.timing === 'assumed' ? ', timing assumed' : ''}]`),
      fitsAgainst: fits, assumed: ryuDoc.attacks.filter((a: any) => a.assumed?.length).map((a: any) => `${a.short}: ${a.assumed.join('; ')}`),
      lacksVsRyu: ryuDoc.lacks.map((l: any) => `${l.name}: ${l.why}`), tallyVsRyu: ryuDoc.tally, total, notCovered: ryuDoc.notCovered });
  }
  console.log(`${bundle.chars.length}x${bundle.chars.length} pairs in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  writeFileSync(join(dir, 'index.json'), JSON.stringify({ note: 'Made by tests/autotest/wakeup_own.ts: each attacker\'s own columns (theory): totals over every defender, the columns and lacks against Ryu, and fitsAgainst: how many of the 56 defenders each column fits against.', index, contradictions: contra }, null, 1) + '\n');
  console.log(`${index.length} attackers; ${contra.length} cells where the theory disagrees with a measured result`);
  for (const l of contra.slice(0, 40)) console.log('  ' + l);
}
void readdirSync;
