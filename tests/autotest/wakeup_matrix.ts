/* Writes tests/autotest/wakeup_matrix.json: every cell of the design page's wake-up explorer
   (web/src/design/engine.ts), so test_wakeup.py can check the game against it. Run it again
   whenever the explorer's rules change:

     cd web && npx rolldown ../tests/autotest/wakeup_matrix.ts -o ../build/wakeup_matrix.mjs --format esm
     node ../build/wakeup_matrix.mjs ../tests/autotest/wakeup_matrix.json
*/
import { writeFileSync } from 'node:fs';
import { ATTACKS, BLOCK_ADV, DEFENCES, SRK_LAND, resolve } from '../../web/src/design/engine';
import { fallbackMoves } from '../../web/src/design/frames';

const F = fallbackMoves();
const cells = [];
// call: Ryu also calls Captain Commando as he gets up (the explorer's call switch)
for (const call of [false, true]) for (const tr of [false, true]) for (const d of DEFENCES) for (const a of ATTACKS) {
  if (call && d.id === 'tag') continue;   // no raw tag with an assist on screen
  const o = resolve(a, d, { tr, F, call });
  cells.push({ a: a.id, d: d.id, tr, call, side: o.side, short: o.short, title: o.title, ev: o.ev, cap: o.cap ?? null });
}
const out = {
  note: 'Made by tests/autotest/wakeup_matrix.ts from web/src/design/engine.ts. Do not edit by hand.',
  attacks: ATTACKS.map(a => ({ id: a.id, name: a.name, short: a.short })),
  defences: DEFENCES.map(d => ({ id: d.id, name: d.name, short: d.short })),
  cells,
  // the move data the explorer uses (the disc's, as frames.ts falls back to it): test_framedata.py
  // measures each in the game against these
  block_adv: BLOCK_ADV,
  srk_land: SRK_LAND,
  moves: Object.fromEntries(Object.entries(F).map(([k, m]) => [k, { startup: m.startup, active: m.active, total: m.total, inv: m.inv ?? null, rec: m.rec ?? null }])),
};
const path = process.argv[2];
if (!path) throw new Error('usage: node wakeup_matrix.mjs OUT.json');
writeFileSync(path, JSON.stringify(out, null, 1) + '\n');
console.log(`${cells.length} cells`);
