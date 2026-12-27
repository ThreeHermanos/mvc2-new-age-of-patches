/* Checks every second-step scene of the wake-up explorer against its cell: the scene must open with
   the cell's own first step (web/src/design/engine.ts resolve), as the explorer plays it, before
   the second decision starts. Exits 1 on any mismatch.

     cd web && npx rolldown ../tests/autotest/second_scene_check.ts -o ../build/second_scene_check.mjs --format esm
     node ../build/second_scene_check.mjs

   For each explorer cell with a ② (every first decision, True Reversals off and on, the call off
   and on) and every pair of the second step's choices:
   - Ryu, from 16 frames before frame 1 to the end of the first beat, shows the same animation,
     facing and height as the cell's first step. The first beat ends with the light's hit stop
     after a block (frame 11: both are frozen, his guard is the first decision's) and on frame 4
     after a jump (the jump's own frames; the second decision is pressed from frame 5).
   - Magneto shows the same as the cell's first step up to the contact (the column's move).
   - After a block, Ryu's guard height for the rest of the stun is the second decision's (↓ held
     or not: act_guard_hold), and the block stun reads crouching or standing to match.

   Then the later steps (web/src/design/ThirdStep.tsx, wakeup3.json): every cell of a new second step
   (from each main cell that links to it) and of a third step (from each second-step cell, old or
   new, that links to it) is played as the explorer plays it (stepScene), and must
   - replay the earlier steps exactly: each fighter's segments before his own first free frame of
     the new step the same as the earlier step's own scene (animation, facing, position, height),
     frame by frame. A side still busy as the new step starts goes on with the earlier step's own
     move (the shared step was measured from another path, with that path's move);
   - start each side's part of the new step on his own free frame (the base's, shifted to this
     path), with the measured animation from there, and Ryu where the earlier step leaves him (no
     jump in his position beyond his own speed there).
*/
import type { Actor, Scene } from '../../web/src/design/Duel';
import { decisionAt } from '../../web/src/design/decision';
import { ATTACKS, DEFENCES, resolve, sceneOf, type Row, type Track } from '../../web/src/design/engine';
import { fallbackMoves, MAGNETO, RYU } from '../../web/src/design/frames';
import { poseAt } from '../../web/src/design/scene';
import { secondPlan, secondScene } from '../../web/src/design/second';
import { loadedFrom } from './node_loaded';
import { hitState, secondState, type SecondData } from '../../web/src/design/SecondStep';
import { mainNext, startOf, stepScene, twoNext, type ThirdData } from '../../web/src/design/ThirdStep';
import W2 from '../../web/src/design/wakeup2.json';
import W3 from '../../web/src/design/wakeup3.json';

const D = W2 as unknown as SecondData;
const F = fallbackMoves();
const at = (T: Track, t: number) => {
  let s = null;
  for (const q of T.steps) if (q.at <= t && t < q.at + q.n) s = q;
  return s ? { a: s.a, face: s.face, y: Math.round(T.pos(t).y) } : null;
};
const same = (p: ReturnType<typeof at>, q: ReturnType<typeof at>) => !p || !q ? p === q : p.a === q.a && p.face === q.face && Math.abs(p.y - q.y) <= 1;
const show = (p: ReturnType<typeof at>) => p ? `${p.a}${p.face < 0 ? '←' : '→'}${p.y ? ` y${p.y}` : ''}` : 'nothing';
const CROUCHED = new Set(['cguardHit', 'crouch', 'cguard']);
const DOWN = new Set(['cg', 'mash', 'fb', 'pb']);      // the second decisions that hold ↓ in the stun

let scenes = 0, cells = 0;
const bad: string[] = [];
/** after a hit: the animations each of Ryu's measured runs may show (second.ts drawRuns) */
const RUN_ANIMS: Record<string, string[]> = { hit: ['hitLo', 'hitHi', 'hitCr', 'floor', 'launchS', 'launchA', 'launchL', 'snapFly', 'knockS'], air: ['knock', 'fallK', 'launchS', 'launchA', 'launchL', 'snapFly', 'knockS', 'fallS', 'hitHi'], rec: ['airRec'], down: ['lying'], getup: ['getup'] };
const HURT = new Set(Object.values(RUN_ANIMS).flat());
let hitScenes = 0;
/** CELLS=a_d[_tr][_call],... (tools/simulate.py's stems): only those cells, while iterating. The
 *  full check (no CELLS) runs before anything is reported clean */
const CELLS = process.env.CELLS ? new Set(process.env.CELLS.split(',').map(s => s.trim()).filter(Boolean)) : null;
const wanted = (a: string, d: string, tr: boolean, call: boolean) => !CELLS || CELLS.has(`${a}_${d}${tr ? '_tr' : ''}${call ? '_call' : ''}`);
for (const call of [false, true]) for (const tr of [false, true]) for (const d of DEFENCES) for (const a of ATTACKS) {
  if (call && d.id === 'tag') continue;   // no raw tag with an assist on screen
  if (!wanted(a.id, d.id, tr, call)) continue;
  const st = secondState(a.id, d.id, call) ?? hitState(D, a.id, d.id, call, tr), S = st ? D.states[st] : null;
  if (!S) continue;
  cells++;
  const first = resolve(a, d, { tr, F, call }).plan;
  const jump = st === 'meaty_nj' || st === 'meaty_fj', hit = S.kind === 'hit';
  // after a hit the step takes Ryu over from the contact (his reaction is the measured one)
  const endR = jump ? 4 : hit ? S.contact - 1 : S.contact + 10, endM = S.contact;
  for (const [m, row] of Object.entries(S.cells)) for (const [r, c] of Object.entries(row)) {
    const o = secondPlan(S, m, r, c, null, d.id, tr);
    const tag = `${d.id} vs ${a.id}${tr ? ' (TR)' : ''}${call ? ' (call)' : ''} → ${m} / ${r}`;
    if (!o) { bad.push(`${tag}: no scene`); continue; }
    scenes++;
    const p = o.plan;
    for (let t = -16; t <= endR; t++) {
      const x = at(p.ryu, t), y = at(first.ryu, t);
      if (!same(x, y)) { bad.push(`${tag}: Ryu on frame ${t} shows ${show(x)}, the cell's first step ${show(y)}`); break; }
    }
    for (let t = -16; t <= endM; t++) {
      const x = at(p.mag, t), y = at(first.mag, t);
      if (!same(x, y)) { bad.push(`${tag}: Magneto on frame ${t} shows ${show(x)}, the cell's first step ${show(y)}`); break; }
    }
    if (hit) {
      // Ryu frame by frame against his measured runs (Flycast): hurt where he was hurt, in the
      // run's kind; no hurt animation while he was free (until his first free frame's answer)
      hitScenes++;
      for (const q of c.ryu ?? []) for (let t = q.f; t < q.f + q.n && t <= o.last; t++) {
        const x = at(p.ryu, t);
        if (q.k === 'free' || q.k === 'jump' ? x && HURT.has(x.a) : !x || !RUN_ANIMS[q.k].includes(x.a)) {
          bad.push(`${tag}: Ryu on frame ${t} shows ${show(x)}, measured ${q.k}`);
          break;
        }
      }
      // Psylocke on screen from her measured first frame, landed (0/0) on the logged attack frame
      // and in her blade from the frame after (the traces)
      if (c.psy?.attack != null) {
        const pin = p.psy && at(p.psy, c.psy.in), pl = p.psy && at(p.psy, c.psy.attack), pb = p.psy && at(p.psy, c.psy.attack + 1);
        if (!pin || pl?.a !== 'stand' || pb?.a !== 'blade') bad.push(`${tag}: Psylocke shows ${show(pin ?? null)} on ${c.psy.in}, ${show(pl ?? null)} on ${c.psy.attack} and ${show(pb ?? null)} on ${c.psy.attack + 1}, measured in, landed and her blade`);
      }
      continue;
    }
    if (!jump) {
      // the rest of the light's block stun: the height the second decision holds
      const t = S.contact + 11, x = at(p.ryu, t);
      const want = DOWN.has(r);
      if (t < S.free.ryu && x && c.k !== 'hitR' && x.a.endsWith('uardHit') && CROUCHED.has(x.a) !== want)
        bad.push(`${tag}: Ryu's guard stun on frame ${t} shows ${show(x)}; the second decision ${want ? 'holds ↓ (crouching)' : 'holds no ↓ (standing)'}`);
    }
  }
}
console.log(`${cells} cells with a second step, ${scenes} scenes checked (${hitScenes} after a hit, against the measured runs), ${bad.length} wrong`);

/* ---------- the later steps ---------- */
const T = W3 as unknown as ThirdData;
// the explorer's own scenes: the character data from docs/ (engine.ts sceneOf's rules read it)
const L = await loadedFrom(new URL('../docs/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const segAt = (a: Actor | undefined, t: number) => {
  let s = null;
  for (const q of a?.segs ?? []) if (q.at <= t && t < q.at + q.n) s = q;
  if (!s) return null;
  const k = Math.min(1, Math.max(0, (t - s.at) / Math.max(1, s.n)));
  return { g: s.g, i: s.i, face: s.face, x: Math.round(s.x0 + ((s.x1 ?? s.x0) - s.x0) * k), y: Math.round((s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k) };
};
/** what the player shows on frame t: the animation, its frame, facing and place, with the
 *  offsets (dx, dy) and the hit stops (places to a hundredth: a cut segment's place can differ
 *  from the whole one's by a rounding error) */
const shownAt = (a: Actor | undefined, t: number) => {
  const p = a ? poseAt(a, t) : null;
  if (!p) return null;
  const r = (v: number) => Math.round(v * 100) / 100 + 0;
  return { g: p.s.g, i: p.s.i, e: p.e, face: p.s.face, x: r(p.x), y: r(p.y) };
};
const who = (S: Scene, id: number) => S.actors.find(a => a.C === L.chars[id].C);
let later = 0, joins = 0;
const seam: number[] = [];
const gapOff: number[] = [];
const bad3: string[] = [];
/** the spliced scene against the earlier one, before the cut; then the measured step from it */
function check3(tag: string, S0: (Scene & { free: number }), rows0: Row[], b: string, t: number) {
  const B = T.bases[b];
  for (const [m, row] of Object.entries(B.cells)) for (const [r, c] of Object.entries(row)) {
    const S = stepScene(T, L, b, m, r, S0, rows0, t), tg = `${tag} → ${b} ${m} / ${r}`;
    if (!S) { bad3.push(`${tg}: no scene`); continue; }
    later++;
    // each side takes the step over on its own free frame (the base's, shifted to this path):
    // a side still busy as the step starts goes on with the earlier step's move until then
    const dt = t - startOf(B), T0 = t + S0.free - 1;
    const own = { [RYU]: B.free.ryu + dt + S0.free - 1, [MAGNETO]: B.free.magneto + dt + S0.free - 1 };
    for (const id of [RYU, MAGNETO]) {
      const name = id === RYU ? 'Ryu' : 'Magneto', TX = own[id], fX = id === RYU ? B.free.ryu : B.free.magneto;
      // the earlier step's sprites to his own frame; its places to the step's start (from there the
      // side taken over second is carried to where the step's track has him: ThirdStep.tsx spliceScene)
      for (let f = 0; f < TX; f++) {
        const x = shownAt(who(S, id), f), y = shownAt(who(S0, id), f);
        if (x && y && f >= T0) { x.x = y.x; }
        if (JSON.stringify(x) !== JSON.stringify(y)) { bad3.push(`${tg}: ${name} on scene frame ${f} shows ${JSON.stringify(x)}, the earlier step ${JSON.stringify(y)}`); break; }
      }
      // no jump through the join: a frame's move is no more than the most either step has on one
      // frame there, and a carry adds at most a few dots a frame
      for (let f = Math.max(1, T0 - 1); f <= TX + 1; f++) {
        const p = shownAt(who(S, id), f - 1), q = shownAt(who(S, id), f), p0 = shownAt(who(S0, id), f - 1), q0 = shownAt(who(S0, id), f);
        const r = shownAt(who(S, id), f + 1), own = Math.max(p0 && q0 ? Math.abs(q0.x - p0.x) : 0, q && r ? Math.abs(r.x - q.x) : 0);
        if (p && q && Math.abs(q.x - p.x) > own + 12) { bad3.push(`${tg}: ${name} jumps from ${p.x} to ${q.x} on scene frame ${f}`); break; }
      }
      const k = (id === RYU ? c.track?.ryu : c.track?.mag)?.segs.find(q => q[0] <= fX && fX < q[0] + q[1]), x = segAt(who(S, id), TX);
      if (!k || !x || x.g !== k[2] || x.i !== k[3]) bad3.push(`${tg}: ${name} on its first frame of the new step shows ${JSON.stringify(x)}, measured ${k?.slice(2, 4)}`);
    }
    // no jump: on his first frame of the new step Ryu stands where the earlier step has him on that
    // frame (his speed may change there: a shared situation measures him from its own path)
    const TR = own[RYU];
    const e = segAt(who(S0, RYU), TR), r1 = segAt(who(S, RYU), TR);
    // how far the shared situation's distance is from this path's (reported, not a failure)
    const m0 = segAt(who(S0, MAGNETO), T0), m1 = segAt(who(S, MAGNETO), T0);
    if (e && m0 && r1 && m1) { gapOff.push(Math.abs(Math.abs(m1.x - r1.x) - Math.abs(m0.x - e.x))); if (process.env.GAPS) console.log(`GAP ${b} ${Math.abs(m0.x - e.x)} ${Math.abs(m1.x - r1.x)} ${tag}`); }
  }
}
for (const call of [false, true]) for (const tr of [false, true]) for (const d of DEFENCES) for (const a of ATTACKS) {
  if (call && d.id === 'tag') continue;   // no raw tag with an assist on screen
  if (!wanted(a.id, d.id, tr, call)) continue;
  const st = secondState(a.id, d.id, call) ?? hitState(D, a.id, d.id, call, tr), S = st ? D.states[st] : null;
  const out = resolve(a, d, { tr, F, call });
  if (!S) {
    // a new second step, and the third steps its cells lead to
    const b = mainNext(T, a.id, d.id, tr, call);
    if (!b) continue;
    const tag = `${d.id} vs ${a.id}${tr ? ' (TR)' : ''}${call ? ' (call)' : ''}`;
    const S1 = sceneOf(a, d, out, L, false, decisionAt(D, T, a.id, d.id, tr, call));
    check3(tag, S1, out.rows, b, startOf(T.bases[b]));
    for (const [m, row] of Object.entries(T.bases[b].cells)) for (const [r, c] of Object.entries(row)) {
      if (!c.next || !c.free?.ryu || !c.free.magneto) continue;
      const S2 = stepScene(T, L, b, m, r, S1, out.rows, startOf(T.bases[b]));
      if (S2) check3(`${tag} → ${b} ${m} / ${r}`, S2, S2.rows, c.next, Math.min(c.free.ryu, c.free.magneto));
    }
    continue;
  }
  // the step as the explorer plays it: the first level (sceneOf, ended on its decision frame),
  // then the step from that frame (second.ts secondScene: secondsim.ts sceneFrom)
  // (the join's first level ends on the decision itself: engine.ts sceneOf atDecision)
  const decide = decisionAt(D, T, a.id, d.id, tr, call), S1 = sceneOf(a, d, out, L, false, decide, true);
  const tag0 = `${d.id} vs ${a.id}${tr ? ' (TR)' : ''}${call ? ' (call)' : ''}`;
  for (const [m, row] of Object.entries(S.cells)) for (const [r, c] of Object.entries(row)) {
    const S2 = secondScene(D, st!, m, r, L, d.id, tr, decide != null ? S1 : null), tg = `${tag0} → ${m} / ${r}`;
    if (!S2) { bad3.push(`${tg}: no scene`); continue; }
    joins++;
    if (decide != null) {
      // no repeat: the step opens on the first level's last frame, and up to it shows the first level
      const J = S1.total - 1;
      if (S2.start !== J) bad3.push(`${tg}: the step opens on scene frame ${S2.start}, the first level ends on ${J}`);
      for (const id of [RYU, MAGNETO]) for (let f = 0; f < J; f++) {
        const x = shownAt(who(S2, id), f), y = shownAt(who(S1, id), f);
        if (JSON.stringify(x) !== JSON.stringify(y)) { bad3.push(`${tg}: ${id === RYU ? 'Ryu' : 'Magneto'} on scene frame ${f} shows ${JSON.stringify(x)}, the first level ${JSON.stringify(y)}`); break; }
      }
      // no gap: where each stands on the join frame, against the first level's last frame (reported)
      for (const id of [RYU, MAGNETO]) {
        const x = shownAt(who(S2, id), J), y = shownAt(who(S1, id), J);
        if (x && y) seam.push(Math.abs(x.x - y.x) + Math.abs(x.y - y.y));
      }
    }
    const b = twoNext(T, st!, m, r);
    if (!b || c.free?.ryu == null || c.free.magneto == null) continue;
    const o = secondPlan(S, m, r, c, null, d.id, tr);
    if (!o) continue;
    const rows2: Row[] = [{ label: 'Ryu', spans: o.plan.ryu.spans }, { label: 'Magneto', spans: o.plan.mag.spans }];
    check3(tg, S2, rows2, b, Math.min(c.free.ryu, c.free.magneto));
  }
}
console.log(`joins of the first level and the second step: ${joins} checked; later steps: ${later} scenes checked; ${bad3.length} wrong`);
seam.sort((x, y) => x - y);
if (seam.length) console.log(`  each side's place where the second step takes over, against the first level's last frame, in dots: median ${seam[seam.length >> 1]}, 90% within ${seam[Math.floor(seam.length * 0.9)]}, most ${seam[seam.length - 1]}`);
gapOff.sort((x, y) => x - y);
if (gapOff.length) console.log(`  the shared situation's distance against the earlier step's own, in dots: median ${gapOff[gapOff.length >> 1]}, 90% within ${gapOff[Math.floor(gapOff.length * 0.9)]}, most ${gapOff[gapOff.length - 1]}`);
for (const b of bad3) console.log(`  ${b}`);
bad.push(...bad3);
const seen = new Map<string, number>();
for (const b of bad) { const k = b.replace(/ → \S+ \/ \S+:/, ':'); seen.set(k, (seen.get(k) ?? 0) + 1); }
for (const [k, n] of seen) console.log(`  ${k}${n > 1 ? `  (${n} scenes)` : ''}`);
process.exit(bad.length ? 1 : 0);
