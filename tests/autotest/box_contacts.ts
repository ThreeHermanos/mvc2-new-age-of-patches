/* The frame stepper's first check: in every first-level matrix cell, the contacts the boxes give
   each frame (web/src/design/boxstep.ts, the game's hit.c way) against the explorer's planned
   contacts (hitsim.ts, from the plan's sparks). Counts, by kind, the planned contacts the boxes
   find on the same frame, a frame or two off, or not at all, and the box contacts the plan has
   none for; lists the first few of each.
     cd web && npx rolldown ../tests/autotest/box_contacts.ts -o ../build/box_contacts.mjs --format esm
     node ../build/box_contacts.mjs [-v]
     CELL=sg_tjf AT=-2,20 node ../build/box_contacts.mjs   (one cell: its contacts and each frame) */
import { decisionAt } from '../../web/src/design/decision';
import { ATTACKS, DEFENCES, resolve, sceneOf } from '../../web/src/design/engine';
import { fallbackMoves } from '../../web/src/design/frames';
import { boxContacts } from '../../web/src/design/boxstep';
import { poseAt } from '../../web/src/design/scene';
import { slots } from '../../web/src/design/allchars';
import { loadedFrom } from './node_loaded';
import type { SecondData } from '../../web/src/design/SecondStep';
import type { ThirdData } from '../../web/src/design/ThirdStep';
import W2 from '../../web/src/design/wakeup2.json';
import W3 from '../../web/src/design/wakeup3.json';

const L = await loadedFrom(new URL('../docs/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const D = W2 as unknown as SecondData, T = W3 as unknown as ThirdData, F = fallbackMoves();
const verbose = process.argv.includes('-v');
const tally: Record<string, number> = {};
const seen: Record<string, string[]> = {};
const note = (k: string, line: string) => { tally[k] = (tally[k] ?? 0) + 1; (seen[k] ??= []).length < (verbose ? 100000 : 6) && seen[k].push(line); };
let cells = 0;
for (const call of [false, true]) for (const tr of [false, true]) for (const d of DEFENCES) for (const a of ATTACKS) {
  const out = resolve(a, d, { tr, F, call });
  const decide = decisionAt(D, T, a.id, d.id, tr, call), S = sceneOf(a, d, out, L, true, decide);
  cells++;
  const tag = `${d.id} vs ${a.id}${tr ? ' (TR)' : ''}${call ? ' (call)' : ''}`;
  const name = (k: number) => S.actors[k]?.C.name ?? k;
  const box = boxContacts(S), used = new Set<number>();
  if (process.env.CELL === `${d.id}_${a.id}${tr ? '_tr' : ''}${call ? '_call' : ''}`) {
    console.log(tag, 'planned', (S.contacts ?? []).map(c => `${name(c.att)}>${name(c.def)} ${c.kind} ${c.at - S.free + 1}`).join('; '));
    console.log(tag, 'boxes', box.map(c => `${name(c.att)}>${name(c.def)} ${c.at - S.free + 1}`).join('; '));
    const [f0, f1] = (process.env.AT ?? '-3,25').split(',').map(Number);
    const span = (bx: { f: number; b: number; lo: number; hi: number }, p: { x: number; y: number; s: { face: number } }) => { const u = p.x + p.s.face * bx.b, v = p.x + p.s.face * bx.f; return `${Math.min(u, v).toFixed(0)}..${Math.max(u, v).toFixed(0)}/${(p.y + bx.lo).toFixed(0)}..${(p.y + bx.hi).toFixed(0)}`; };
    if (process.env.BOXES) for (let f = f0; f <= f1; f++) console.log(f, S.actors.map(o => { const p = poseAt(o, f + S.free - 1); if (!p?.fr) return '-'; const sl = slots(o.C, p.fr); return `${o.C.name} atk ${sl.atk.map(b => span(b, p)).join(' ')} hurt ${sl.hurt.map(b => span(b, p)).join(' ')}`; }).join(' | '));
    else for (let f = f0; f <= f1; f++) console.log(f, S.actors.map(o => { const p = poseAt(o, f + S.free - 1); return p ? `${o.C.name} ${p.s.g}/${p.s.i}:${p.e} ${p.x.toFixed(0)},${p.y.toFixed(0)} f${p.s.face}${p.fr ? ' a' + slots(o.C, p.fr).atk.length + ' h' + slots(o.C, p.fr).hurt.length : ''}${p.layers.filter(l => l.kind === 'projectile').map(l => ` [${l.name} ${l.x.toFixed(0)},${l.y.toFixed(0)} sx${l.sx} a${slots(o.C, l.fr).atk.length}]`).join('')}` : '-'; }).join(' | '));
  }
  for (const c of (S.contacts ?? []).filter(c => c.kind !== 'throw')) {
    const k = box.findIndex((b, j) => !used.has(j) && b.att === c.att && b.def === c.def && Math.abs(b.at - c.at) <= 2);
    const who = `${name(c.att)} on ${name(c.def)}`;
    if (k < 0) { note(`planned ${c.kind}, no box contact`, `${tag}: ${who} at ${c.at - S.free + 1}`); continue; }
    used.add(k);
    const off = box[k].at - c.at;
    note(off === 0 ? `planned ${c.kind}, same frame` : `planned ${c.kind}, boxes ${off > 0 ? 'later' : 'earlier'}`, `${tag}: ${who} at ${c.at - S.free + 1}, boxes ${off > 0 ? '+' : ''}${off}`);
  }
  box.forEach((b, j) => { if (!used.has(j)) note('box contact the plan lacks', `${tag}: ${name(b.att)} on ${name(b.def)} at ${b.at - S.free + 1}`); });
}
console.log(`${cells} cells`);
for (const k of Object.keys(tally).sort()) {
  console.log(`${k}: ${tally[k]}`);
  if (!k.endsWith('same frame') || verbose) for (const l of seen[k]) console.log('   ', l);
}
