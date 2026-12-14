/* Writes tests/autotest/sentinel_matrix.json: every cell of the explorer's Sentinel-against-Magneto
   set (web/src/design/sentinel.ts), for test_sentinel.py; and checks the set's move numbers still
   agree with the disc's (web/src/design/profiles.json). Run it again whenever the rules change:

     npx --prefix web rolldown tests/autotest/sentinel_matrix.ts -o build/sentinel_matrix.mjs --format esm
     node build/sentinel_matrix.mjs tests/autotest/sentinel_matrix.json
*/
import { writeFileSync } from 'node:fs';
import P from '../../web/src/design/profiles.json';
import { AT, FREE, GAP, KD_GAP, M, S, SENTINEL_MAGNETO as X } from '../../web/src/design/sentinel';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const prof = (slug: string): any => (P as any).chars.find((c: { slug: string }) => c.slug === slug);
const bad: string[] = [];
for (const [slug, set] of [['sentinel', S], ['magneto', M]] as const) {
  const p = prof(slug);
  for (const [k, m] of Object.entries(set)) {
    const q = p[k === 'crLK' ? 'low' : k];
    if (!q) { bad.push(`${slug} ${k}: not in profiles.json`); continue; }
    for (const [f, g] of [['st', 'startup'], ['act', 'active'], ['tot', 'total']] as const)
      if (m[f] !== q[g]) bad.push(`${slug} ${k} ${g}: ${m[f]} here, ${q[g]} on the disc`);
    if (m.dmg !== q.rec.damage) bad.push(`${slug} ${k} damage: ${m.dmg} here, ${q.rec.damage} on the disc`);
  }
}
if (bad.length) { console.error(bad.join('\n')); process.exit(1); }

const cells = [];
for (const tr of [false, true]) for (const d of X.defences) for (const a of X.attacks) {
  if (tr && !d.tr) continue;           // True Reversals only changes the reversal rows
  const c = X.judge(a.id, d.id, tr);
  cells.push({ a: a.id, d: d.id, tr, side: c.side, short: c.short, title: c.title, ev: c.ev, basis: c.basis, why: c.why });
}
const out = {
  note: 'Made by tests/autotest/sentinel_matrix.ts from web/src/design/sentinel.ts. Do not edit by hand.',
  attacker: X.attacker, defender: X.defender, kd: X.kd, knockdowns: X.knockdowns,
  attacks: X.attacks.map(a => ({ id: a.id, name: a.name, short: a.short, bad: !!a.bad })),
  defences: X.defences.map(d => ({ id: d.id, name: d.name, short: d.short, tr: !!d.tr })),
  lacks: X.lacks, dLacks: X.dLacks,
  timing: { free: FREE, gap: GAP, kd_gap_units: KD_GAP, at: AT },
  cells,
};
const path = process.argv[2];
if (!path) throw new Error('usage: node sentinel_matrix.mjs OUT.json');
writeFileSync(path, JSON.stringify(out, null, 1) + '\n');
console.log(`${cells.length} cells`);
