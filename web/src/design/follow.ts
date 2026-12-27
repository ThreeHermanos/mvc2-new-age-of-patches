/* The follow-up of a cell whose attacker gains: which normal he takes and when, by the rule the tests act
   it out with (tests/autotest/test_wakeup_all.py act_out, tools/autotest/runner.lua ops.punish): on the
   first frame he can start a move, his soonest normal that reaches the defender's stance (or the pose of
   the move he punishes), gets through his guard and is active before the deadline, walking in first when
   it must. Read from the scene as played without it, so that it starts from where both really are. */
import { reachOf, type Box, type Cell, type MoveInfo, type Profile } from './allchars';
import { walkPace } from './profile';
import { poseAt } from './scene';
import type { PairScene } from './pairscene';

/** the frames a press takes to show in the game (measured) */
const LAG = 2;
/** from: he lets go of his guard; walk: his first frame walking in (to the press); press, hit: the
 *  move's first frame and its first active one; how: what the defender is hit as */
export interface Follow { /** null: none of his normals comes in reach: he walks after the defender to the end */ m: MoveInfo | null; from: number; walk: number; press: number; hit: number; how: 'hi' | 'lo' | 'cr' | 'air';
  /** the hit stops of his own move before it, which the plan doesn't have yet (playRules puts them in, and
   *  keeps the press's own frame): his guard and his walk start this much sooner in the plan */
  lag?: number }
interface Want { start: number; by: number | null; pose: 'step' | 'rev' | null }

/** what the attacker follows up on (test_wakeup_all.py follow_up): a punish, or the low after a block */
function wantOf(cell: Cell, A: Profile): Want | null {
  const ev = cell.ev;
  if (cell.side !== 'M') return null;
  if (ev.k === 'punish') {
    const mash = cell.a === 'bait' && cell.d === 'mash';
    return { start: ev.from ?? (ev.blocked ?? 1) + 4, by: mash ? null : ev.at + 3, pose: mash ? null : cell.d === 'tech' ? 'step' : cell.d === 'srk' ? 'rev' : null };
  }
  if (ev.k === 'blk' && ev.then && A.low) return { start: cell.a === 'psy' ? 3 : ev.then - A.low.startup - 2, by: null, pose: null };
  return null;
}
/** does the cell's outcome have the attacker follow up? (a punish the game showed no follow-up for has none) */
export const follows = (cell: Cell) => cell.ev.k === 'punish' || cell.ev.k === 'blk' && !!cell.ev.then && cell.side === 'M';

export function followOf(S: PairScene, cell: Cell, A: Profile, D: Profile): Follow | null {
  const want = wantOf(cell, A); if (!want) return null;
  // (nothing of his comes in time: he goes after the defender all the same)
  return followBy(S, want, A, D) ?? (want.by != null ? followBy(S, { ...want, by: null }, A, D) : null);
}
function followBy(S: PairScene, want: Want, A: Profile, D: Profile): Follow | null {
  const mi = S.actors.findIndex(a => a.point && a.team === 1), ri = S.actors.findIndex(a => a.point && a.team === 0);
  const at = (k: number, f: number) => poseAt(S.actors[k], f + S.free - 1), end = S.total - S.free;
  /** what a fighter is in at frame f: free to start a move, guarding with or without its stun */
  const free = (f: number) => { const p = at(mi, f); if (!p || p.y > 0.5) return false; const { g, i } = p.s; return g === 0 || g === 3 || (g === 5 && [0, 1, 4, 5].includes(i)); };
  const stunned = (f: number) => { const p = at(mi, f); return !!p && p.s.g === 5 && ![0, 1, 4, 5].includes(p.s.i); };
  let f0 = Math.max(1, want.start); while (f0 < end && !free(f0)) f0++;
  // out of a guard stun his press meets his first free frame; free already, it shows LAG frames on
  let t0 = stunned(f0 - 1) ? f0 - LAG : f0, by = want.by;
  if (want.pose === 'rev') {
    // a reversal that leaves the ground is punished as it lands, one that stays down in its last frames
    let up = 1; while (up < end && (at(ri, up)?.y ?? 0) <= 0.5) up++;
    if (up < end) { let dn = up; while (dn < end && (at(ri, dn)?.y ?? 0) > 0.5) dn++; t0 = Math.max(t0, dn); by = null; }
    else t0 = Math.max(t0, (want.by ?? 0) - 8);
  }
  if (t0 >= end) return null;
  const gap = (f: number) => { const m = at(mi, f), r = at(ri, f); return m && r ? Math.abs(m.x - r.x) : Infinity; };
  const r0 = at(ri, t0); if (!r0) return null;
  const guarding = r0.s.g === 5 || r0.s.g === 6, stance = r0.y > 0.5 ? 'air' : r0.s.g === 3 || r0.s.g === 10 || r0.s.g === 9 || (r0.s.g === 5 && r0.s.i >= 4) ? 'crouch' : 'stand';
  const pace = walkPace(A.id, 'f'), hurt = stance === 'air' ? D.jump : stance === 'crouch' ? D.crouch : D.stand;
  const posed = want.pose === 'step' ? D.stepHP?.hurtA : want.pose === 'rev' ? D.rev?.m.hurtA : null, seen = new Set<string>();
  let best: { m: MoveInfo; reach: number; rank: number[] } | null = null;
  for (const m of [A.low, A.sLP, A.crLP, A.sHP, A.sHK, A.crHP]) {
    if (!m?.input || m.input.chain || ![5, 2].includes(m.input.stick) || m.input.btns.length !== 1 || seen.has(m.name) || !m.hit.length) continue;
    seen.add(m.name);
    if (guarding && !(m.guard === 'low' && stance === 'stand') && !(m.guard === 'overhead' && stance === 'crouch')) continue;
    const reach = Math.max(reachOf(m.hit, hurt as Box[]), stance === 'stand' && posed?.length ? reachOf(m.hit, posed) : -Infinity);
    if (reach === -Infinity) continue;
    const walk = Math.max(0, Math.ceil((gap(t0) - reach) / pace)), n = LAG + walk + m.startup;
    if (by != null && n > by - t0) continue;
    const rank = [n, walk ? 1 : 0, -reach], k = best ? rank.findIndex((v, i) => v !== best!.rank[i]) : 0;
    if (!best || k >= 0 && rank[k] < best.rank[k]) best = { m, reach, rank };
  }
  const chase: Follow = { m: null, from: t0, walk: t0 + LAG, press: end, hit: end, how: 'hi' };
  if (!best) return by == null && stance === 'air' ? chase : null;
  // he walks until it reaches: his walk shortens the gap from its first frame on
  let t = t0; while (t < end && gap(t) - Math.max(0, t - t0 - LAG + 1) * pace > best.reach) t++;
  const press = t + LAG, hit = press + best.m.startup - 1;
  if (hit > end - 10) return by == null ? chase : null;
  return { m: best.m, from: t0, walk: t0 + LAG, press, hit, how: stance === 'air' ? 'air' : best.m.guard === 'low' && stance === 'stand' ? 'lo' : stance === 'crouch' ? 'cr' : 'hi' };
}
