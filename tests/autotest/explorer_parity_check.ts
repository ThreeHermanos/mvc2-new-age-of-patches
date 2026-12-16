/* Checks that the wake-up explorer's second-step scenes are the simulation's: for each pair it plays
   the step as the explorer does (SecondStep.tsx secondSceneOf, second.ts secondScene, given the
   explorer's first level ended on its decision frame) and as the media simulation does
   (secondsim.ts secondSim, which tools/simulate.py and the round clips draw), and compares every
   fighter frame by frame: the sprite shown, and the place (dots). Exits 1 where they differ.

     cd web && npx rolldown ../tests/autotest/explorer_parity_check.ts -o ../build/explorer_parity_check.mjs --format esm
     node ../build/explorer_parity_check.mjs PAIRS.json

   PAIRS.json: [[state, magneto's choice, ryu's choice], ...] (the round cases and the fixed
   samples); without it, every pair of every state. PARITY_TOL: the dots a place may differ by
   (default 1). DECIDE=1: each differing pair's first-level end in both. */
import { readFileSync } from 'node:fs';
import type { Actor } from '../../web/src/design/Duel';
import { decisionAt } from '../../web/src/design/decision';
import { ATTACKS, DEFENCES, resolve, sceneOf } from '../../web/src/design/engine';
import { fallbackMoves } from '../../web/src/design/frames';
import { poseAt } from '../../web/src/design/scene';
import { secondScene } from '../../web/src/design/second';
import { secondSim } from '../../web/src/design/secondsim';
import type { SecondData } from '../../web/src/design/SecondStep';
import type { ThirdData } from '../../web/src/design/ThirdStep';
import { loadedFrom } from './node_loaded';
import W2 from '../../web/src/design/wakeup2.json';
import W3 from '../../web/src/design/wakeup3.json';

const D = W2 as unknown as SecondData, T = W3 as unknown as ThirdData;
const F = fallbackMoves();
const TOL = Number(process.env.PARITY_TOL ?? 1);
const L = await loadedFrom(new URL('../docs/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));

const file = process.argv[2];
const pairs: [string, string, string][] = file ? JSON.parse(readFileSync(file, 'utf8'))
  : Object.entries(D.states).flatMap(([st, S]) => Object.entries(S.cells).flatMap(([m, row]) => Object.keys(row).map(r => [st, m, r] as [string, string, string])));

const key = (a: Actor) => `${a.C.id}${a.assist ? 'a' : ''}`;
const sprite = (a: Actor, t: number) => { const p = poseAt(a, t); return p ? { id: p.fr ? JSON.stringify(p.fr) : null, x: p.x, y: p.y } : null; };
const nm = (a: Actor) => `${a.C.name}${a.assist ? ' (assist)' : ''}`;
let bad = 0, frames = 0, wrongSpr = 0;
const worst: [number, string][] = [];
for (const [st, m, r] of pairs) {
  const S = D.states[st]; if (!S?.cells[m]?.[r]) { console.log(`${st} ${m} ${r}: no such cell`); bad++; continue; }
  const a = ATTACKS.find(x => x.id === S.a)!, d = DEFENCES.find(x => x.id === S.d)!;
  const tr = S.kind === 'hit' ? !!(S as { tr?: boolean }).tr : false, call = !!S.call;
  const sim = secondSim(D, st, m, r, L, undefined, tr);
  const decide = decisionAt(D, T, a.id, d.id, tr, call);
  const S1 = decide != null ? sceneOf(a, d, resolve(a, d, { tr, F, call }), L, false, decide, true) : null;
  const ex = secondScene(D, st, m, r, L, d.id, tr, S1);
  if (!sim || !ex) { console.log(`${st} ${m} ${r}: ${sim ? '' : 'no simulation'} ${ex ? '' : 'no explorer scene'}`); bad++; continue; }
  const n = Math.min(sim.total, ex.total);
  let off = 0, spr = 0, cnt = 0, first = '';
  for (const A of sim.actors) {
    const B = ex.actors.find(b => key(b) === key(A));
    if (!B) { first ||= `${nm(A)} missing in the explorer`; off = Infinity; continue; }
    for (let t = 0; t < n; t++) {
      const p = sprite(A, t), q = sprite(B, t);
      if (!p && !q) continue;
      cnt++;
      if (!p || !q) { spr++; first ||= `${nm(A)} frame ${t}: ${p ? 'only the simulation' : 'only the explorer'} shows him`; continue; }
      if (p.id !== q.id) { spr++; first ||= `${nm(A)} frame ${t}: sprite ${q.id} in the explorer, ${p.id} in the simulation`; }
      const dd = Math.hypot(p.x - q.x, p.y - q.y);
      if (dd > off) off = dd;
      if (dd > TOL) first ||= `${nm(A)} frame ${t}: ${dd.toFixed(1)} dots apart`;
    }
  }
  frames += cnt; wrongSpr += spr;
  const tag = `${st} ${m} ${r}${process.env.DECIDE ? ` (decide: simulation ${sim.decide}, explorer ${decide}, joined ${sim.joined} / ${ex.start})` : ''}`;
  if (spr || off > TOL) { bad++; worst.push([spr + off, `${tag}: ${spr}/${cnt} sprites differ, ${off.toFixed(1)} dots at most (${first})`]); }
}
worst.sort((u, v) => v[0] - u[0]);
for (const [, s] of worst.slice(0, Number(process.env.SHOW ?? 20))) console.log(s);
console.log(`${pairs.length} pairs, ${frames} fighter frames: ${wrongSpr} sprites differ; ${bad} pairs differ`);
process.exit(bad ? 1 : 0);
