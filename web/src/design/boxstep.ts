/* The frame stepper's first part (docs/simulation-sources.md, section 4): contacts found the game's
   way, by each frame's boxes (hit.c hit_ck_side, hit_ck_work, box_ck), not taken from the plan's
   sparks as hitsim.ts takes them. For now it only reads a scene and reports where the boxes meet;
   tests/autotest/box_contacts.ts holds it against the explorer's planned contacts.
   - Each frame, each fighter with an attack box on his shown frame (the frame's atck_box, and
     atck_box2 when it isn't a throw's) against each fighter of the other side with hurt boxes
     (body_box0 to 3): they meet where the two overlap across (an equal edge counts: box_ck) and
     strictly up and down (allchars.ts reachOf: the ×2.142857 float scale decides an equal edge).
   - Nothing hits a fighter getting up, throwing or thrown, or an assist jumping in until the second
     frame after he lands (hittable: dm_flag, pl_main.c).
   - An attack hits once (hit_ck_side skips an attacker whose hit_flag is set: after its first
     contact it meets no one on later frames, though on that frame it may meet more than one
     fighter) until it is
     re-armed: a new animation, the boxes going out for a frame, or a new frame whose cg_type code
     is set and differs from the frame before (the move's own code clears hit_flag as the code
     comes: s_pl00.c stand_mk, s_pl08.c spin_move).
   - Shots: the projectile layers the scene draws (an effect's own frames, moveFx), with their
     frames' boxes, placed from their fighter along his facing; not Sentinel's rocket arm's head,
     which the hit check never sees with a box (shl34_03.c: hit_work_set only in its init). The pieces of one shot share its
     hit flag (hit.c: HIT_OWNER copies a piece's hit_flag to its owner), so all the layers of one
     effect of a fighter are one attacker, hitting each fighter once while any is out.
   - A fighter met this frame is out of the other attackers' checks (hit_ck_side: hit_box_no). */
import type { Scene } from './scene';
import { poseAt } from './scene';
import { slots } from './allchars';
/** a frame's cg_type, the code it passes the move's program (its second byte) */
const cgType = (f: [number, number, string]) => parseInt(f[2].substr(2, 2), 16);

/** shot: struck by a shot of the attacker's, not his body */
export interface BoxContact { at: number; att: number; def: number; shot?: true }

type Box = { f: number; b: number; lo: number; hi: number };
/** a box's place in the world: across from x along the facing, up from y */
const place = (bx: Box, x: number, y: number, face: number) => {
  const a = x + face * bx.b, c = x + face * bx.f;
  return { l: Math.min(a, c), r: Math.max(a, c), lo: y + bx.lo, hi: y + bx.hi };
};

/** pl_main.c: each frame dm_flag is set, and cleared while catch_ng_timer runs (counted down
 *  before the act, which may set it again) or while he throws or is thrown (PL_CATCH, PL_CAUGHT);
 *  hit_ck_side skips a fighter whose dm_flag is 0. act_get_up sets the timer to 1 each frame of a
 *  get-up (group 17), and act_change_assist to 2 each frame of an assist's jump in (group 1) to
 *  his landing, so he can't be hit until the second frame after it */
function hittable(S: Scene, j: number, t: number, g: number) {
  if (g === 17 || g === 15 || g === 16) return false;
  const a = S.actors[j];
  // thrown: he stays PL_CAUGHT (act 0x1F) through the fall and on the floor (13/x) until the get-up
  // (traces late_tech_call, thr1_tech_call: the Corridor passes him there)
  if (g === 13) for (let u = t - 1; u >= 0; u--) { const q = poseAt(a, u)?.s.g; if (q === 13) continue; if (q === 16) return false; break; }
  if (a.assist && [0, 1, 2].some(k => poseAt(a, t - k)?.s.g === 1)) return false;
  return true;
}

/** an effect piece the hit check sees: Sentinel's rocket arm's head (shl34_03.c, the piece its
 *  parts are part_of) enters it only in its init, before it has a box, so never strikes; its
 *  parts do */
const checked = (e: { effect: string; part_of?: number }) => !(e.effect === 'shl34_03_set' && e.part_of == null);

/** the pose at t of the act a segment starting at t cut, if it was still running then (its last
 *  frame where it ends on t) */
function cutPose(a: Scene['actors'][number], t: number) {
  const k = a.segs.findIndex(s => s.at === t), prev = a.segs[k - 1];
  if (k < 1 || !prev) return null;
  const run = prev.n + (prev.fz ?? []).reduce((n, [f, L]) => n + (f < t ? L : 0), 0);
  // (one the reaction cut ends on its frame; a get-up ending there is not his: he is free on it;
  // and a reaction going on is no cut)
  if (prev.at + run < t || prev.g === 17 || prev.g === 13) return null;
  // (one ending on t goes on to its next frame: a jab cut on the frame it comes out still strikes,
  // a trade)
  const ext = prev.at + run === t ? { ...prev, n: prev.n + 1 } : prev;
  const p = poseAt({ ...a, segs: a.segs.map((s, i) => i === k - 1 ? ext : s).filter((_, i) => i !== k) }, t);
  return p && p.fr && p.s === ext ? { p, sl: slots(a.C, p.fr) } : null;
}
/** a fighter's pose at t for the hit check: where a hit reaction starts on t, the act it cut (both
 *  of a trade are checked as they were before it) */
function checkedPose(a: Scene['actors'][number], t: number) {
  const p = poseAt(a, t), q = p && p.fr ? { p, sl: slots(a.C, p.fr) } : null;
  return q && q.p.s.g === 13 && q.p.s.at === t ? cutPose(a, t) ?? q : q;
}

export function boxContacts(S: Scene, from = 0, to = S.total): BoxContact[] {
  const out: BoxContact[] = [];
  // per attack (a fighter's body, or one of his shots): the attack it is on (animation or shot
  // frame, and attack byte) and whom it has hit
  const on = new Map<unknown, { key: string; spent?: number }>();
  const lastFr = new Map<number, unknown>();
  for (let t = from; t < to; t++) {
    const poses = S.actors.map(a => checkedPose(a, t));
    const live = new Set<unknown>(), struck = new Set<number>();
    S.actors.forEach((a, k) => {
      const q = poses[k];
      if (!q) return;
      const face = q.p.s.face > 0 ? 1 : -1;
      // the body, then each shot out (an effect's layer: its frame's own boxes, placed from him
      // along his facing, turned as it is drawn)
      const srcs: { id: unknown; key: string; fresh: boolean; atk: ReturnType<typeof place>[] }[] = [];
      // (a new frame whose cg_type code differs from the one before re-arms the attack: the move's
      // code sets atck_no and clears hit_flag as the code comes, s_pl00.c's stand_mk reading and
      // clearing it, s_pl08.c spin_move when it changes)
      const last = lastFr.get(k) as [number, number, string] | undefined;
      const fresh = q.p.fr !== last && cgType(q.p.fr!) !== 0 && cgType(q.p.fr!) !== (last ? cgType(last) : 0);
      lastFr.set(k, q.p.fr);
      if (q.sl.atk.length) srcs.push({ id: k, key: `${q.p.s.g}/${q.p.s.i}`, fresh, atk: q.sl.atk.map(bx => place(bx, q.p.x, q.p.y, face)) });
      for (const l of q.p.layers) {
        if (l.kind !== 'projectile' || !l.fx || !checked(l.fx.e)) continue;
        const sl = slots(a.C, l.fr);
        if (!sl.atk.length) continue;
        const x = q.p.x + face * l.x, y = q.p.y + l.y, f = face * (l.sx < 0 ? -1 : 1);
        srcs.push({ id: `${k}/${l.name}`, key: '', fresh: false, atk: sl.atk.map(bx => place(bx, x, y, f)) });
      }
      for (const src of srcs) {
        live.add(src.id);
        let st = on.get(src.id);
        if (!st || st.key !== src.key || src.fresh) { st = { key: src.key }; on.set(src.id, st); }
        if (st.spent != null && st.spent < t) continue;
        S.actors.forEach((d, j) => {
          if (j === k || struck.has(j) || (a.team != null && a.team === d.team)) return;
          const r = poses[j];
          if (!r || !r.sl.hurt.length || !hittable(S, j, t, r.p.s.g)) return;
          const df = r.p.s.face > 0 ? 1 : -1;
          const hurt = r.sl.hurt.map(bx => place(bx, r.p.x, r.p.y, df));
          if (src.atk.some(u => hurt.some(h => u.l < h.r && h.l < u.r && u.lo < h.hi && h.lo < u.hi))) {
            st!.spent = t; struck.add(j);
            out.push({ at: t, att: k, def: j, ...(typeof src.id === 'string' ? { shot: true as const } : {}) });
          }
        });
      }
    });
    for (const id of [...on.keys()]) if (!live.has(id)) on.delete(id);
  }
  return out;
}

/** where a's attack meets d on frame t, for a spark: the middle of the overlap of a's boxes (his body's, else his
 *  shots') and d's hurt boxes as he was the frame before his reaction; with no overlap, d's front at the
 *  attack's height */
export function meetingPoint(a: Scene['actors'][number], d: Scene['actors'][number], t: number): { x: number; y: number } {
  const p = poseAt(a, t) ?? poseAt(a, t - 1), v = poseAt(d, t - 1) ?? poseAt(d, t);
  if (!p?.fr || !v?.fr) return { x: v?.x ?? 0, y: (v?.y ?? 0) + 60 };
  const face = p.s.face > 0 ? 1 : -1, atk = slots(a.C, p.fr).atk.map(b => place(b, p.x, p.y, face));
  if (!atk.length) for (const l of p.layers) {
    if (l.kind !== 'projectile' || !l.fx || !checked(l.fx.e)) continue;
    atk.push(...slots(a.C, l.fr).atk.map(b => place(b, p.x + face * l.x, p.y + l.y, face * (l.sx < 0 ? -1 : 1))));
  }
  const hurt = slots(d.C, v.fr).hurt.map(b => place(b, v.x, v.y, v.s.face > 0 ? 1 : -1));
  let l = Infinity, r = -Infinity, lo = Infinity, hi = -Infinity;
  for (const u of atk) for (const h of hurt) {
    const L = Math.max(u.l, h.l), R = Math.min(u.r, h.r), b = Math.max(u.lo, h.lo), c = Math.min(u.hi, h.hi);
    if (L <= R && b <= c) { l = Math.min(l, L); r = Math.max(r, R); lo = Math.min(lo, b); hi = Math.max(hi, c); }
  }
  if (l <= r) return { x: (l + r) / 2, y: Math.max(8, (lo + hi) / 2) };
  const y = atk.length ? atk.reduce((n, u) => n + (u.lo + u.hi) / 2, 0) / atk.length : v.y + 60;
  return { x: v.x + (p.x > v.x ? 12 : -12), y: Math.max(8, Math.min(v.y + 90, y)) };
}
