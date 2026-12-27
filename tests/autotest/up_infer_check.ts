/* The "up on frame 1, then a move" cells worked out from Magneto's (web/src/design/allchars.ts upCell) held
   against the ones played: every other attacker's setups against Ryu's rows (web/src/design/up_measured.json).

     cd web && npx rolldown ../tests/autotest/up_infer_check.ts -o ../build/up_infer_check.mjs --format esm
     node ../build/up_infer_check.mjs [--show]                                                              */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { PENDING, upCell, type Cell, type Profile } from '../../web/src/design/allchars';

const json = (f: string) => JSON.parse(readFileSync(join(process.cwd(), 'src', 'design', f), 'utf8'));
const chars = json('profiles.json').chars as Profile[], UP = json('up_measured.json') as Record<string, Record<string, { side: string; short: string; ev: { at?: number } }>>;
const by = (s: string) => chars.find(c => c.slug === s)!;
(globalThis as any).MVC2_NO_OWN_MEASURED = true;
const n: Record<string, number> = {}, off: Record<string, string[]> = {};
for (const [pair, cells] of Object.entries(UP)) {
  if (pair === 'first') continue;
  const [a, d] = pair.split('|'), A = by(a), D = by(d);
  const w = JSON.parse(readFileSync(join(process.cwd(), '..', 'tests', 'autotest', 'wakeup', `${a}.json`), 'utf8')).asAttacker.cells as Cell[];
  for (const [k, v] of Object.entries(cells)) {
    const [s, row] = k.split('|'), c = upCell(s, row, A, D, w.find(x => x.a === s && x.d === 'nj' && !x.tr));
    const same = c.short === PENDING ? 'left open' : c.side === v.side && c.short === v.short ? (c.ev as { at?: number }).at === v.ev.at ? 'same' : 'same, another frame' : 'wrong';
    n[same] = (n[same] ?? 0) + 1;
    if (same !== 'same') (off[`${same}: ${s} ${row}: ${c.side} ${c.short}, played ${v.side} ${v.short}`] ??= []).push(`${a} ${(c.ev as { at?: number }).at ?? ''}/${v.ev.at ?? ''}`);
  }
}
console.log(n);
if (process.argv.includes('--show')) for (const [k, l] of Object.entries(off).sort((x, y) => y[1].length - x[1].length)) console.log(`${String(l.length).padStart(4)} ${k}: ${l.slice(0, 14).join(', ')}`);
