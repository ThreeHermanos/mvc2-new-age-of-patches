/* Holding back, frame by frame: a fighter holding ← (or ↙) walks back, or crouches, until the other
   side has an attack out, and guards while it is out (pl_guard_req_ck: proximity guard).

   - An attack is out when an animation frame of a fighter on the other side has cg_atck_flag
     (frame byte 10) & 0xE0 >= 0x80 (em_atck_out_ck). Moves flag their frames from the first
     start-up frame, and assists' attacks count like the point's.
   - The guard comes on the frame the attack is first out when the attacker is processed first (the
     first player, Ryu in the traces), else the frame after (it looks at the last frame's hit list).
   - Standing, he guards in 5/0 then holds 5/1; crouching, 5/4 then 5/5. Straight out of a guard
     stun with an attack out, the stun's own guard holds (5/3, crouching 5/7) until none is. With nothing out he walks
     back (0/3) at his measured pace, or crouches (3/1), up to the stage's end (the eye's walls hold
     him there: camera.ts playWalls). A guard stun ends in the guard's end (5/2, crouching 5/6) first (traced:
     six frames for Ryu, then the walk).
   - The plan's own events stay as planned: attacks, guard stun (a tinted guard), reactions, jumps
     and anything in the air. A hold only decides the frames where the plan has him standing,
     crouching, walking or holding a guard, and what comes after moves on with him.

   holds: which fighter (his place in the scene's actor list), from and to which plan frames, and
   whether he holds ↙. */
import type { Actor, Scene, Seg } from './Duel';
import { animAt, chain, dur } from '../moves/model';
import { poseAt, segAt } from './scene';
import { STAGE } from './camera';
import { walkPace } from './profile';

export interface Hold { k: number; from: number; to: number; low?: boolean;
  /** the side of the screen the stick is held to (-1: the left), as a script holds it: turned round by a
   *  cross-up he walks forward on it, and it guards nothing. None: always back */
  screen?: 1 | -1;
  /** the plan's frame he lets go of the stick on: from it he stands, the guard he is in ending */
  neutral?: number }


/** is fighter a's frame t an attack's (cg_atck_flag) */
export function attackOut(a: Actor, t: number) {
  const p = poseAt(a, t), b = p?.fr?.[2];
  return !!b && (parseInt(b.substr(20, 2), 16) & 0xe0) >= 0x80;
}

/** a planned segment a hold decides: standing, crouching, walking, or a guard held with no stun */
function holdable(s: Seg) {
  if (s.tint || (s.y0 ?? 0) > 0.5 || (s.y1 ?? 0) > 0.5 || s.arc) return false;
  return (s.g === 0 && (s.i === 0 || s.i === 2 || s.i === 3)) || (s.g === 3 && (s.i === 0 || s.i === 1))
    || (s.g === 5 && (s.i === 0 || s.i === 1 || s.i === 4 || s.i === 5));
}

/** the frames of animation g/i up to its last entry (pl_char_move ends it on reaching that entry) */
export function untilLast(a: Actor, g: number, i: number) {
  const p = animAt(a.C, g, i); if (!p) return 0;
  const fr = chain(a.C, p).frames;
  return fr.slice(0, -1).reduce((n, f) => n + dur(f), 0);
}

/** the length of animation g/i (game frames), for the guard's start before its hold */
function lengthOf(a: Actor, g: number, i: number) {
  const p = animAt(a.C, g, i);
  return p ? chain(a.C, p).frames.reduce((n, f) => n + dur(f), 0) : 0;
}

/** the frames an animation shows when its act runs it from the frame it is set on (a guard's start, 5/0 and
 *  5/4; the way down into a crouch, 3/0; a broken throw's flight, 13/32): to the end of its first entry
 *  with CG_END (frame byte 3, 0x80), less the frame it is set on (pl_char.c pl_char_move). Entries after it
 *  are never played */
export function startOf(a: { C: Actor['C'] }, g: number, i: number) {
  const p = animAt(a.C, g, i), fr = p ? chain(a.C, p).frames : [], e = fr.findIndex(f => parseInt(f[2].substr(6, 2), 16) & 0x80);
  return Math.max(1, (e < 0 ? fr : fr.slice(0, e + 1)).reduce((n, f) => n + dur(f), 0) - 1);
}

/** a guard comes up on an attack's own frame when the attacker's side is played first on it, else the frame
 *  after: the two sides take turns (pl_team.c pl_list_set, game_timer0 & 1), the defender's first on the test's even
 *  frames. The assist's counts as the other side's do (traced: Psylocke's blade) */
const seenLate = (o: Actor, f: number) => o.point && o.team === 1 ? 1 - (Math.abs(f) & 1) : Math.abs(f) & 1;

/** whole: a guard with nothing blocked plays its start in full, holds a frame and then its end, whether or
 *  not the attack is still out (traced on every defender: 5/4, 5/5 for a frame, 5/6); when it comes up: seenLate. prev: the scene as last played, whose frames say when an attack is out (the
 *  plan's have no hit stops yet) */
export function playHold<S extends Scene & { free: number }>(S: S, holds: Hold[], whole = false, prev?: S): S {
  if (!holds.length) return S;
  const actors: Actor[] = S.actors.map(a => ({ ...a, segs: a.segs.map(s => ({ ...s })) }));
  const at = (f: number) => S.free - 1 + f;
  const H = holds.map(h => ({ ...h, t0: Math.max(0, at(h.from)), t1: Math.min(S.total, at(h.to) + 1), a: S.actors[h.k],
    shift: 0, guard: -1, walk: 0, end: -1, endLow: false, stun: -1, held: false, x: 0, out: [] as Seg[] }));
  /** the frame plan frame t of fighter k is played on in prev: the hit stops before it have moved it */
  const playedAt = (k: number, t: number) => {
    let s: Seg | null = null, z: Seg | null = null;
    for (const q of prev!.actors[k].segs) if (q.pt != null) { if (q.pt <= t) s = q; else if (!z) z = q; }
    const q = s ?? z; return q ? t + q.at - q.pt! : t;
  };
  const sees = (k: number, t: number) => S.actors.some((o, j) => {
    if (j === k || o.team == null || o.team === S.actors[k].team) return false;
    const T = prev ? playedAt(k, t) : t, a = prev ? prev.actors[j] : o;
    return attackOut(a, T - (whole ? seenLate(o, T - S.free + 1) : o.team === 0 ? 0 : 1));
  });
  const T0 = Math.min(...H.map(h => h.t0)), T1 = Math.max(...H.map(h => h.t1));
  for (let t = T0; t < T1; t++) {
    for (const h of H) {
      if (t < h.t0 || t >= h.t1) continue;
      const s = segAt(h.a, t); if (!s) continue;
      if (!holdable(s)) {
        // the plan's own: kept whole from its first frame, moved with him
        if (s.at === t || t === h.t0) h.out.push({ ...s, at: Math.max(s.at, t), n: s.at + s.n - Math.max(s.at, t), x0: s.x0 + h.shift, x1: s.x1 != null ? s.x1 + h.shift : undefined,
          ...(s.at < t ? { from: undefined, e0: (poseAt(h.a, t)?.e ?? 0) } : {}) });
        h.guard = -1; h.held = false;
        // a guard stun ends in the guard's end (5/2, crouching 5/6) before he walks again
        if (s.g === 5 && s.tint === 'guard') { h.end = 0; h.endLow = s.i >= 4; h.stun = poseAt(h.a, t)?.e ?? 0; } else { h.end = -1; h.stun = -1; }
        continue;
      }
      // from where he was the frame before when he held then (the plan's own walk is replaced)
      const p = poseAt(h.a, t)!, face = s.face, x = h.held ? h.x : p.x + h.shift;
      const turned = h.screen != null && face === h.screen, let_go = h.neutral != null && t >= at(h.neutral);
      const out = !turned && !let_go && sees(h.k, t);
      let g: number, i: number, e: number, nx = x;
      if (out && h.end === 0 && h.stun >= 0) {
        // straight out of a guard stun with an attack out, the stun's guard holds (act_guard_hold)
        g = 5; i = h.endLow ? 7 : 3; e = h.stun;
      } else if (out) {
        h.stun = -1;
        h.guard++;
        const [g0, i0, i1] = h.low ? [5, 4, 5] : [5, 0, 1], n0 = whole ? startOf(h.a, g0, i0) : lengthOf(h.a, g0, i0);
        g = g0; i = h.guard < n0 ? i0 : i1; e = h.guard < n0 ? h.guard : h.guard - n0;
      } else if (whole && h.end < 0 && h.guard >= 0 && h.guard < startOf(h.a, 5, h.low ? 4 : 0)) {
        h.guard++;
        const n0 = startOf(h.a, 5, h.low ? 4 : 0);
        g = 5; i = (h.low ? 4 : 0) + (h.guard < n0 ? 0 : 1); e = h.guard < n0 ? h.guard : 0;
        if (h.guard >= n0) { h.end = 0; h.endLow = !!h.low; }
      } else if (whole && h.end < 0 && h.guard >= 0) {
        g = 5; i = h.low ? 6 : 2; e = 0; h.end = 1; h.endLow = !!h.low;
      } else if (h.end >= 0 && h.end < lengthOf(h.a, 5, h.endLow ? 6 : 2)) {
        h.stun = -1;
        g = 5; i = h.endLow ? 6 : 2; e = h.end++;
      } else {
        h.guard = -1; h.end = -1;
        // (the plan's way down, 3/0, plays out)
        if (h.low && whole && s.g === 3 && s.i === 0) { g = 3; i = 0; e = p.e; }
        else if (h.low) { g = 3; i = 1; e = ++h.walk; }
        else if (let_go) { g = 0; i = 0; e = ++h.walk; }
        else {
          const v = turned ? -walkPace(h.a.C.id, 'f') : walkPace(h.a.C.id, 'b');
          g = 0; i = turned ? 2 : 3; e = ++h.walk;             // (shown a frame on: startOf)
          nx = Math.max(STAGE.lo, Math.min(STAGE.hi, x - face * v));
        }
      }
      h.shift = nx - p.x; h.held = true; h.x = nx;
      h.out.push({ at: t, n: 1, g, i, e0: e, hold: true, x0: nx, y0: 0, face, ...(whole ? { pt: t } : {}) });
    }
  }
  // each holder's segments: the plan's before the hold, the hold's, and the plan's after it moved on
  for (const h of H) {
    const a = actors[h.k];
    const before = a.segs.filter(s => s.at < h.t0).map(s => ({ ...s, n: Math.min(s.n, h.t0 - s.at) }));
    const after = a.segs.filter(s => s.at >= h.t1).map(s => ({ ...s, x0: s.x0 + h.shift, x1: s.x1 != null ? s.x1 + h.shift : undefined }));
    // a plan segment running past the hold's end carries on after it
    const last = segAt(S.actors[h.k], h.t1 - 1), cont: Seg[] = [];
    if (last && last.at + last.n > h.t1 && !after.some(s => s.at === h.t1) && h.t1 < S.total)
      cont.push({ ...last, at: h.t1, n: last.at + last.n - h.t1, x0: (poseAt(S.actors[h.k], h.t1)?.x ?? last.x0) + h.shift, x1: last.x1 != null ? last.x1 + h.shift : undefined, from: undefined });
    // the hold's last kept plan segment ends where the next one starts
    const mid = h.out.map((s, j) => (j + 1 < h.out.length && s.n > 1 ? { ...s, n: Math.min(s.n, h.out[j + 1].at - s.at) } : s));
    a.segs = [...before, ...mid, ...cont, ...after];
  }
  return { ...S, actors };
}
