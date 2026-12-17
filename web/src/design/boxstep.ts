/* The frame stepper's first part (docs/simulation-sources.md, section 4): contacts found the game's
   way, by each frame's boxes (hit.c hit_ck_side, hit_ck_work, box_ck), not taken from the plan's
   sparks as hitsim.ts takes them. For now it only reads a scene and reports where the boxes meet;
   tests/autotest/box_contacts.ts holds it against the explorer's planned contacts.
   - Each frame, each fighter with an attack box on his shown frame (the frame's atck_box, and
     atck_box2 when it isn't a throw's) against each fighter of the other side with hurt boxes
     (body_box0 to 3): they meet where the two overlap across (an equal edge counts: box_ck) and
     strictly up and down (allchars.ts reachOf: the ×2.142857 float scale decides an equal edge).
   - A fighter getting up (group 17) has no dm_flag (act_get_up), so nothing hits him.
   - An attack hits once (hit_ck_side skips an attacker whose hit_flag is set) until its attack is
     a new one: here, a new animation, a frame whose attack byte changes, or the boxes going out
     for a frame. */
import type { Scene } from './scene';
import { poseAt } from './scene';
import { slots } from './allchars';
import { attackFlag } from '../moves/model';

export interface BoxContact { at: number; att: number; def: number }

type Box = { f: number; b: number; lo: number; hi: number };
/** a box's place in the world: across from x along the facing, up from y */
const place = (bx: Box, x: number, y: number, face: number) => {
  const a = x + face * bx.b, c = x + face * bx.f;
  return { l: Math.min(a, c), r: Math.max(a, c), lo: y + bx.lo, hi: y + bx.hi };
};

export function boxContacts(S: Scene, from = 0, to = S.total): BoxContact[] {
  const out: BoxContact[] = [];
  // per attacker: the attack it is on (animation and attack byte) and whom it has hit
  const on = new Map<number, { key: string; hit: Set<number> }>();
  for (let t = from; t < to; t++) {
    const poses = S.actors.map(a => { const p = poseAt(a, t); return p && p.fr ? { p, sl: slots(a.C, p.fr) } : null; });
    S.actors.forEach((a, k) => {
      const q = poses[k];
      if (!q || !q.sl.atk.length) { on.delete(k); return; }
      const key = `${q.p.s.g}/${q.p.s.i}/${attackFlag(q.p.fr!)}`;
      let st = on.get(k);
      if (!st || st.key !== key) { st = { key, hit: new Set() }; on.set(k, st); }
      const face = q.p.s.face > 0 ? 1 : -1;
      const atk = q.sl.atk.map(bx => place(bx, q.p.x, q.p.y, face));
      S.actors.forEach((d, j) => {
        if (j === k || st!.hit.has(j) || (a.team != null && a.team === d.team)) return;
        // (getting up he can't be hit: act_get_up clears dm_flag each frame, and hit_ck_side skips a
        // fighter whose dm_flag is 0)
        const r = poses[j]; if (!r || !r.sl.hurt.length || r.p.s.g === 17) return;
        const df = r.p.s.face > 0 ? 1 : -1;
        const hurt = r.sl.hurt.map(bx => place(bx, r.p.x, r.p.y, df));
        if (atk.some(u => hurt.some(h => u.l <= h.r && h.l <= u.r && u.lo < h.hi && h.lo < u.hi))) {
          st!.hit.add(j);
          out.push({ at: t, att: k, def: j });
        }
      });
    });
  }
  return out;
}
