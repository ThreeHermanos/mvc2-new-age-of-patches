/* Measured motion for the explorer's main scenes: what the game does that its data alone doesn't
   give the scene, measured in Flycast (tests/autotest/test_sim_trace.py) and written to
   measured_motion.json by tools/measure_motion.py. Applied after the contact rules (hitsim.ts):

   - paths: a move that carries its fighter (the Shoryuken's rise and fall, jumps, dashes, an
     assist's moves) follows its measured path, by the animation's own game frame, so a hit stop
     holds it where it is;
   - airHit: a fighter hit in the air, or launched, takes the game's air reaction to that attack
     on him (an s.LP's 13/10, an s.HP's launch through 13/12, 13/18 and 13/23; the recovery 13/30,
     the landing) from where he is, instead of the plan's knock; a standing fighter the Psy-Blade
     hits is launched by its later hit, out of his ground reaction, as measured; one an assist's
     ground hit launches (the Corridor on Magneto) takes the game's frames from the contact on;
   - thrown: the thrown fighter follows the thrower frame by frame (lifted at once, the throw's
     holds, the fling), placed against the thrower;
   - pace: a planned walk goes at the fighter's measured pace, up to the wall and to the farthest
     two points get apart;
   - walk: a fighter still holding the arrow after his guard stun or a ground hit walks that way
     at the measured speed, back (0/3) or, turned by a cross-up, forwards (0/2).

   After a measured stretch the scene goes on as planned, moved to where the stretch ends. */
import type { Actor, Scene, Seg } from './Duel';
import { segAt, poseAt } from './scene';
import { stanceOf, CROUCH, playPush } from './push';
import { STAGE } from './camera';
import { attackOut, untilLast } from './holdback';
import MM from './measured_motion.json';
import PMJ from './pair_motion.json';
import { blowPath } from './blow';
import { recordOf, type Contact } from './hitsim';
import { animAt, chain, dur } from '../moves/model';
import { airGuardBack, backJumpOf, calledIn, guardTime, jumpAir, jumpBackLimit, jumpGravity, jumpHeight, jumpX, REC_FALL, walkPace, guardBackAt, guardBackFrom } from './profile';

type Row = number[];
interface Measured {
  paths: Record<string, Record<string, [number, number][]>>;
  airHit: Record<string, { rows: Row[]; from?: [number, number]; after?: number }>;
  thrown: Record<string, Row[]>;
  walk: Record<string, { speed: Record<string, number>; defences: Record<string, 1 | -1 | 'back'> }>;
  pace?: Record<string, Record<string, number>>;
  apart?: number;
  pushBlock: { att: number[]; def: number[] } | Record<string, never>;
}
const M = MM as unknown as Measured;
/** the other characters' (tools/pair_motion.py): the moves that carry them, what those go on to, the throws
 *  they turn round for and how they fling the other fighter */
export interface PairMotion { paths: Measured['paths']; next: Record<string, Record<string, string>>; len?: Record<string, Record<string, number>>; turn: Record<string, string[]>; grab: Record<string, string>; fling: Record<string, Record<string, Row[]>> }
export const PM = PMJ as unknown as PairMotion;
/** Ryu thrown by a throw's animation ('44/15/0'), measured, from the catch on */
export const thrownRows = (key: string): Row[] | undefined => M.thrown[key];

/** a planned move carried further than this (dots) ends where the plan measured it; less (the
 *  Shoryuken's few dots) and it starts where the plan has it */
const PLACED = 30;
/** an assist's jump-in across, dots a frame (pl_assist_in_set: 640 units over 21 frames) */
const CALL_STEP = 640 * 0.6 / 21;

/** the plan's place of actor a at t, without the offsets */
const planned = (a: Actor, t: number) => {
  const p = poseAt({ ...a, dx: undefined, dy: undefined }, t);
  return p ? { x: p.x, y: p.y } : null;
};

/** the cell's own run, traced frame by frame through a hit (second.ts drawRuns, where its places were
 *  kept): the game's places for this very hit, which a move's measured rows only stand in for */
const ownRun = (d: Actor, at: number) => [6, 12].every(k => !!poseAt(d, at + k)?.s.traced);

/** a launch's or an air hit's rows from the game's code (blow.ts) where the attack's record gives
 *  one: the hit stop and the flight to the landing (1/3) or to lying (13/26), then the measured
 *  rows' own after their landing (the landing's frames, the down and the get-up), moved on from
 *  where the code lands him. The attacker's speed is its step in the scene on the contact frame
 *  (blow_spd_nml adds it), along the way he is knocked; y0 his height. Otherwise the measured rows */
function coded(rows: Row[], ct: Contact, att: Actor, d: Actor, away: 1 | -1, y0: number, air: boolean, crouch: boolean): Row[] {
  const pa = poseAt(att, ct.at), pb = poseAt(att, ct.at - 1);
  const r = pa && recordOf(att.C, pa.s.g, pa.s.i);
  if (!r || !pa) return rows;
  const c30 = animAt(d.C, 13, 30) ? chain(d.C, animAt(d.C, 13, 30)) : null;
  const b = blowPath({
    rec: r[1], att: att.C.id, def: d.C.id, air, crouch, y0,
    attVx: pb ? away * (pa.x - pb.x) : 0, attVy: pb ? pa.y - pb.y : 0,
    recoverLen: c30 ? c30.frames.reduce((n, f) => n + dur(f), 0) : undefined,
  }, rows.length + 60);
  if (!b) return rows;
  const out: Row[] = b.rows.map(q => [...q]);
  if (b.kind === 'open') return out.slice(0, rows.length);
  // the measured landing: its first row off the flight (the landing's 1/3, or lying, 13/26)
  const land = rows.findIndex(q => (q[0] !== 13 && !(q[0] === 1 && q[1] === 11)) || (q[0] === 13 && q[1] === 26));
  if (land < 0) return out;
  const end = out[out.length - 1], dx = end[3] - rows[land][3];
  return [...out, ...rows.slice(land + 1).map(([g, i, e, x, y]) => [g, i, e, x + dx, y])];
}

/** replaces actor a's frames t0 .. t0+rows-1 with measured ones ([g, i, e, x, y, face] each, in
 *  place), then goes on with the plan, moved to where they end */
function splice(a: Actor, t0: number, rows: [number, number, number, number, number, 1 | -1][], total: number) {
  const t1 = t0 + rows.length, before = a.segs.filter(s => s.at < t0);
  const live = segAt(a, t1), p1 = planned(a, t1), drawn = poseAt(a, t1);
  const later = a.segs.filter(s => s.at >= t1);
  if (before.length) { const b = before[before.length - 1]; b.n = Math.min(b.n, t0 - b.at); }
  const mid: Seg[] = rows.map(([g, i, e, x, y, face], j) => ({ at: t0 + j, n: 1, g, i, e0: e, hold: true, x0: x, y0: y, face }));
  const end = rows[rows.length - 1], shift = drawn ? end[3] - drawn.x : 0;
  const cont: Seg[] = [];
  if (live && live.at < t1 && p1 && live.at + live.n > t1) {
    const e1 = poseAt({ ...a, dx: undefined, dy: undefined }, t1)!.e;
    cont.push({ ...live, at: t1, n: live.at + live.n - t1, e0: e1, from: undefined, fz: undefined, x0: p1.x + shift,
      x1: live.x1 != null ? live.x1 + shift : undefined, y0: Math.max(0, end[4]), y1: live.y1 ?? 0, arc: undefined });
  }
  for (const s of later) { s.x0 += shift; if (s.x1 != null) s.x1 += shift; }
  a.segs = [...before, ...mid, ...cont, ...later];
  for (let t = t0; t < total; t++) { if (a.dx) a.dx[t] = t < t1 ? 0 : a.dx[t]; if (a.dy) a.dy[t] = 0; }
}

/** also: contacts played already (a second step's first level's) whose air guards go on here */
/** flights: hits send their fighter by flight.ts, not by the rows measured on Ryu (pairplay.ts) */
export function playMeasured<S extends Scene>(S: S, defence: string, also?: NonNullable<Scene['contacts']>, flights = false): S {
  const actors: Actor[] = S.actors.map(a => ({ ...a, segs: a.segs.map(s => ({ ...s })), dx: [...(a.dx ?? new Array(S.total).fill(0))], dy: new Array(S.total).fill(0) }));
  const total = S.total;

  // an assist comes in from behind its caller, facing the way he faces when it is called: towards
  // the other side's point (the plan always brings it in from the left): its moves mirrored about
  // where it lands
  actors.forEach(a => {
    if (!a.assist || !a.segs.length) return;
    const caller = actors.find(o => o.point && o.team === a.team), foe = actors.find(o => o.point && o.team !== a.team);
    const s0 = a.segs[0], pc = caller && poseAt(caller, s0.at), pf = foe && poseAt(foe, s0.at);
    // the caller faces the other side's point (the plan doesn't turn him after a cross-up)
    const f = pc && pf ? (pf.x >= pc.x ? 1 : -1) : undefined;
    if (!f || f === s0.face) return;
    const land = s0.x1 ?? s0.x0;
    for (const s of a.segs) {
      s.face = f;
      s.x0 = 2 * land - s.x0; if (s.x1 != null) s.x1 = 2 * land - s.x1;
    }
  });

  // the back jump held through a guard: holding ↖ (the jump turned into a guard on its first
  // frame), the fighter jumps back when the guard stun is over, in the air BACK_JUMP frames after
  // the stun's last frame (measured: the frame-1 throw's s.HP, guarded from 6 to 34, in the air
  // on 35). Measured, in the air: the air guard (6/0) for 7 frames, 6/1 for one, then 1/9; back
  // BACK_X dots a frame, on a parabola BACK_TOP high, BACK_HALF frames from the stun's last frame
  // to the top (profile.ts backJumpOf: a fighter with none measured keeps the plan's)
  if (defence === 'ub') actors.forEach(a => {
    if (a.assist) return;
    const bj = backJumpOf(a.C.id); if (!bj) return;
    const BACK_JUMP = bj.air, BACK_X = bj.x, BACK_TOP = bj.top, BACK_HALF = bj.half;
    const n = a.segs.length, last = a.segs[n - 1], prev = a.segs[n - 2];
    if (!last || !prev || last.g !== 5 || last.i !== 0 || prev.g !== 5 || prev.i !== 3 || last.at + BACK_JUMP >= total) return;
    prev.n += BACK_JUMP;
    const t0 = last.at + BACK_JUMP - 1, N = 2 * BACK_HALF, f = last.face;
    // the parabola from t0 between frames u and v (each piece's own arc: the whole one's, scaled)
    const piece = (u: number, v: number, g: number, i: number): Seg => {
      const c0 = u / N, c1 = v / N, y = (c: number) => 4 * BACK_TOP * c * (1 - c);
      // (traced: as measured, not the 1/9 path of a fall)
      return { ...last, at: t0 + u, n: v - u, g, i, e0: undefined, from: undefined, fz: undefined, hold: false, tint: undefined, traced: true,
        x0: last.x0 - f * BACK_X * u, x1: last.x0 - f * BACK_X * v, y0: y(c0), y1: y(c1), arc: BACK_TOP * (c1 - c0) ** 2 };
    };
    a.segs.splice(n - 1, 1, piece(1, 8, 6, 0), piece(8, 9, 6, 1), piece(9, N, 1, 9));
  });

  // paths: by the animation's game frame (the motion's: a hit stop's jump-code frames don't move
  // the fighter), the plan's own motion over that animation replaced
  actors.forEach((a, k) => {
    const table = M.paths[a.C.id] ?? (flights ? PM.paths[a.C.id] : undefined); if (!table) return;
    let carry = 0;
    for (let t = 0; t < total; t++) {
      const p = poseAt(a, t);
      if (!p) continue;
      // (a move out of a dash goes on with the dash's slide: its own '/dash' path)
      const sj = a.segs.indexOf(p.s), before = sj > 0 ? a.segs[sj - 1] : undefined;
      const path = (before?.g === 2 && before.at + before.n === p.s.at ? table[`${p.s.g}/${p.s.i}/dash`] : undefined) ?? table[`${p.s.g}/${p.s.i}`];
      if (!path || p.s.traced) { a.dx![t] += carry; continue; }
      const s = p.s, q = planned(a, t)!, e0 = poseAt(a, s.at)?.m ?? 0;
      const e1 = poseAt(a, s.at + Math.max(0, s.n - 1))?.m ?? e0;
      const last = path[path.length - 1];
      // a planned move that outlasts its measured path in the air goes on, in the game, into
      // another animation (a jump into an air dash): the plan's own motion stays
      if (e1 > path.length + 3 && Math.abs(last[1]) > 8) { a.dx![t] += carry; continue; }
      const at = (e: number) => path[Math.min(path.length - 1, Math.max(0, e))];
      // the plan's motion over the move gives way to the measured path from where the move starts.
      // A fighter's first move (an assist's jump-in, from off the screen) runs to where the plan
      // ends it; a move that leads to his own attack (a jump or dash in) and any move the plan
      // carries somewhere (its end is the measured place) start where they start and are eased
      // over their frames onto where the plan ends them
      let fix: number, dy: number;
      const leads = (S.contacts ?? []).some(c => c.att === k && c.at >= s.at + s.n - 1 && c.at - (s.at + s.n) < 40);
      const placed = s.x1 != null && Math.abs(s.x1 - s.x0) > PLACED;
      // a segment that goes on with the same animation (a jump's flight after its take-off) carries
      // on from the one before
      const j = a.segs.indexOf(s), prev = j > 0 ? a.segs[j - 1] : null;
      const continues = !!prev && prev.g === s.g && prev.i === s.i;
      let h = j;
      while (h > 0 && a.segs[h - 1].g === s.g && a.segs[h - 1].i === s.i && a.segs[h - 1].at + a.segs[h - 1].n === a.segs[h].at) h--;
      const head = a.segs[h], eh = poseAt(a, head.at)?.m ?? e0;
      const reaches = e1 < path.length;
      if (s === a.segs[0]) {
        fix = (s.x1 ?? s.x0) - s.face * (at(e1)[0] - at(p.m)[0]) - q.x;
        // (the plan's height on its last frame: an assist's jump-in ends a frame above the ground)
        dy = reaches ? planned(a, s.at + s.n - 1)!.y - (at(e1)[1] - at(p.m)[1]) - q.y : (s.y0 ?? 0) + at(p.m)[1] - at(e0)[1] - q.y;
      } else {
        // (a special carries him where it carries him: flights)
        const ease = !continues && !(flights && (s.g === 21 || s.g === 22)) && (leads || placed) && e1 > e0 ? (p.m - e0) / (e1 - e0) : 0;
        fix = s.x0 + s.face * (at(p.m)[0] - at(e0)[0]) - q.x;
        dy = (head.y0 ?? 0) + at(p.m)[1] - at(eh)[1] - q.y;
        if (ease) {
          fix += ease * ((s.x1 ?? s.x0) - (s.x0 + s.face * (at(e1)[0] - at(e0)[0])));
          if (reaches) dy += ease * ((s.y1 ?? s.y0 ?? 0) - ((head.y0 ?? 0) + at(e1)[1] - at(eh)[1]));
        }
      }
      a.dx![t] += carry + fix;
      a.dy![t] += dy;
      if (t + 1 >= total || segAt(a, t + 1) !== s) carry += fix;
    }
  });

  // a guard in the air: airGuard
  // (in time order: a later guard in the air starts from where an earlier one has him)
  if (actors.some(a => !a.assist)) for (const ct of [...(S.contacts ?? []), ...(also ?? [])].sort((u, v) => u.at - v.at)) airGuard(actors, ct, total, S.contacts, flights);

  // the air hits and the throws, from the contacts
  for (const ct of S.contacts ?? []) {
    const d = actors[ct.def], att = actors[ct.att];
    const p0 = poseAt(d, ct.at), pa = poseAt(att, ct.at), pw = poseAt(d, ct.at - 1);
    if (!p0 || !pa || (flights && ct.kind !== 'guard')) continue;
    // hit out of a measured path in the air (a Shoryuken's fall): where the path has him, the frame
    // before (the plan's reaction starts from the move's own place, on the floor)
    const pd = pw && p0.y <= 2 && pw.y > 8 && pw.s.g !== 13 && M.paths[d.C.id]?.[`${pw.s.g}/${pw.s.i}`] ? { ...p0, x: pw.x, y: pw.y } : p0;
    const dir: 1 | -1 = pa.s.face > 0 ? 1 : -1;
    const key = `${att.C.id}/${pa.s.g}/${pa.s.i}/${d.C.id}`, air = M.airHit[key], lift = M.airHit[`${key}/g`];
    const launched = !!ct.react && ct.react[0] === 13 && ct.react[1] >= 10;
    // launched away from the attacker, facing him
    const away: 1 | -1 = pd.x >= pa.x ? 1 : -1, faces = (-away) as 1 | -1;
    // crouching when it lands (or in the frames just before: a crouching move's last frames)
    const low = [1, 2, 3].some(k => { const q = poseAt(d, ct.at - k); return !!q && stanceOf(q.s.g, q.s.i, 0) === CROUCH; }), launch = M.airHit[`${key}/launch${low ? '/c' : ''}`] ?? M.airHit[`${key}/launch`];
    if (ct.kind === 'hit' && launch && !lift && !air && pd.y <= 2 && !ownRun(d, ct.at)) {
      // launched off the floor by an assist's hit (the Corridor): the game's frames from the contact,
      // hit stop and all, no nearer than that to the stage's end (the eye's walls are playWalls')
      // along the way the attacker faces (the push boxes keep him in front of it only later)
      const along: 1 | -1 = pa.s.face > 0 ? 1 : -1;
      splice(d, ct.at, coded(launch.rows, ct, att, d, along, 0, false, low).map(([g, i, e, x, y]) => {
        const X = Math.max(STAGE.lo, Math.min(STAGE.hi, pd.x + along * x));
        return [g, i, e, X, y, (-along) as 1 | -1];
      }), total);
    } else if (ct.kind === 'hit' && air && (pd.y > 2 || launched)) {
      if (!ownRun(d, ct.at)) splice(d, ct.at, coded(air.rows, ct, att, d, away, pd.y, pd.y > 2, false).map(([g, i, e, x, y]) => [g, i, e, pd.x + away * x, Math.max(0, pd.y + y), faces]), total);
    } else if (ct.kind === 'hit' && lift?.from && lift.after != null && !ownRun(d, ct.at)) {
      // launched by a later hit of the same move, out of the ground reaction, if he takes that one
      // (measured standing, 13/0; a crouching fighter's is his own, 13/6)
      const ground = (q: ReturnType<typeof poseAt>) => !!q && q.s.g === lift.from![0] && (q.s.i === lift.from![1] || q.s.i === 6);
      let t = ct.at;
      while (t < ct.at + 4 && !ground(poseAt(d, t))) t++;
      const q = poseAt(d, t);
      if (q && ground(q)) {
        // backwards from the way he faces in the reaction, from the floor; across, where a measured
        // run (second.ts, traced) draws the launch, its own places (the run is where the game had him)
        const p1 = poseAt(d, t + lift.after) ?? q, f = q.s.face, t1 = t + lift.after;
        const run = lift.rows.map((_, j) => { const r = poseAt(d, t1 + j); return r?.s.traced && r.s.g === 13 ? r.x : undefined; });
        // (past the run's end, on from its last place by the rows' own steps)
        let k0 = -1;
        splice(d, t1, lift.rows.map(([g, i, e, x, y], j) => {
          if (run[j] != null) k0 = j;
          const X = run[j] ?? (k0 >= 0 ? run[k0]! - f * (x - lift.rows[k0][3]) : p1.x - f * x);
          return [g, i, e, X, Math.max(0, y), f];
        }), total);
      } else if (pd.y <= 2) {
        // the plan launches him at once (a launcher's knock): the game's ground reaction first, held
        // where he was hit for as long as it measured, then the launch out of it
        const f = pd.s.face, [g0, i0] = lift.from;
        const all: [number, number, number, number, number, 1 | -1][] = [
          ...Array.from({ length: lift.after }, (): [number, number, number, number, number, 1 | -1] => [g0, i0, 0, pd.x, 0, f]),
          ...lift.rows.map(([g, i, e, x, y]): [number, number, number, number, number, 1 | -1] => [g, i, e, pd.x - f * x, Math.max(0, y), f]),
        ];
        // hit again in the air (an air combo after the launcher): the launch up to that hit, and the
        // plan's hit from where the launch has him
        const again = (S.contacts ?? []).find(o => o.def === ct.def && o.at > ct.at && o.kind === 'hit' && o.at < ct.at + all.length);
        const rows = again ? all.slice(0, again.at - ct.at) : all;
        splice(d, ct.at, rows, total);
        if (again) {
          // (where the launch has him on the hit's own frame: the plan from that hit on moves there
          // as one, each later segment as far from the first as planned)
          const end = all[again.at - ct.at], first = d.segs.find(s => s.at >= again.at);
          const dxx = first ? end[3] - first.x0 : 0;
          for (const s of d.segs) if (s.at >= again.at) {
            s.x0 += dxx; if (s.x1 != null) s.x1 += dxx;
            if (s === first) { const dy = end[4] - (s.y0 ?? 0); s.y0 = end[4]; if (s.y1 != null) s.y1 += dy; }
          }
          continue;
        }
        // he lands on his feet (the measured rows end standing): the plan's knockdown after it is
        // standing where he lands
        const t1 = ct.at + lift.after + lift.rows.length, last = lift.rows[lift.rows.length - 1], x1 = pd.x - f * last[3];
        for (const s of d.segs) if (s.at >= t1 && s.g === 13) Object.assign(s, { g: 0, i: 0, e0: undefined, from: undefined, hold: false, x0: x1, x1: undefined, y0: 0, y1: undefined, arc: undefined, tint: undefined, fz: undefined });
      }
    } else if (ct.kind === 'throw') {
      const rows = M.thrown[`${att.C.id}/${pa.s.g}/${pa.s.i}`];
      if (rows) splice(d, ct.at, rows.map(([g, i, e, x, y, f]) => [g, i, e, pa.x + dir * x, y, (f > 0 ? dir : -dir) as 1 | -1]), total);
    }
  }

  // the push block: the blocked attacker goes on with his attack (not a guard) and slides back by
  // guard_back_tbl (profile.ts GUARD_BACK; the walls stop him, camera.ts). The defender's own guard
  // slide, cut short where the push block starts, is hitsim.ts's
  const ct = defence === 'pb' ? (S.contacts ?? []).find(c => c.kind === 'guard' && S.actors[c.def]?.team === 0) : undefined;
  if (ct) {
    const a = actors[ct.att], pa = poseAt(a, ct.at);
    if (pa) {
      const back: 1 | -1 = pa.s.face > 0 ? -1 : 1, atk = pa.s;
      let moved = 0;
      for (const s of a.segs) {
        if (s.at < ct.at || flights) continue;
        const ex = (s.x1 ?? s.x0) - s.x0;
        s.x0 -= moved; if (s.x1 != null) s.x1 -= moved;
        if (s.g !== 5) continue;
        // a planned guard: his attack's frames instead, where he was, its planned motion taken out
        s.e0 = pa.e + Math.max(0, s.at - ct.at - ct.H);
        s.g = atk.g; s.i = atk.i; s.tint = undefined; s.hold = true; s.from = undefined; s.fz = undefined;
        if (s.x1 != null) s.x1 = s.x0;
        moved += ex;
      }
      const from = guardBackFrom(ct.at, ct.H);
      for (let t = ct.at; t < total; t++) a.dx![t] += back * guardBackAt(t - from + 1);
    }
  }

  // planned walks of a point with no contact of the walker's after them go at the fighter's pace
  // (profile.ts walkPace: measured, else walk_spd_tbl's), back (0/3) or forwards (0/2), up to the
  // stage's end (the eye's walls, which keep the two points at most 342 dots apart, are
  // playWalls'); what follows moves on with him
  actors.forEach((a, k) => {
    if (!a.point) return;
    const pace: Record<string, number> = { '0/2': walkPace(a.C.id, 'f'), '0/3': walkPace(a.C.id, 'b') };
    if ((S.contacts ?? []).some(c => c.def === k || c.att === k ? c.at >= (a.segs.find(s => s.g === 0 && (s.i === 2 || s.i === 3))?.at ?? Infinity) : false)) return;
    let shift = 0;
    for (const s of a.segs) {
      s.x0 += shift; if (s.x1 != null) s.x1 += shift;
      // (a measured run, pushed, keeps its own way: the game's pushes are in it)
      if (s.g !== 0 || (s.i !== 2 && s.i !== 3) || s.x1 == null || s.pushed) continue;
      const v = pace[`0/${s.i}`]; if (!v) continue;
      const way = s.i === 2 ? s.face : -s.face;
      const x1 = Math.max(STAGE.lo, Math.min(STAGE.hi, s.x0 + way * v * (s.n - 1)));
      shift += x1 - s.x1; s.x1 = x1;
    }
  });

  // the walk: the last stand after a guard or a ground hit, or the landing (1/x) of a guard in
  // the air, the arrow still held. It goes the arrow's way on the screen: back (0/3) when he faces
  // away from it, forwards (0/2) after a cross-up has turned him; a chicken guard's is back from
  // the way he faces ('back')
  actors.forEach(a => {
    const w = M.walk[a.C.id], arrow = w?.defences[defence]; if (!w || !arrow) return;
    const n = a.segs.length, last = a.segs[n - 1], prev = a.segs[n - 2];
    const k = a.segs.slice(0, n - 1).map(s => s.g).lastIndexOf(6), landed = prev?.g === 1 && k >= 0 && a.segs.slice(k + 1, n - 1).every(s => s.g === 1);
    if (!last || !prev || last.g !== 0 || last.i !== 0 || !(prev.g === 5 || (prev.g === 13 && prev.i <= 8) || landed)) return;
    const way = arrow === 'back' ? (-last.face) as 1 | -1 : arrow;
    const i = way === last.face ? 2 : 3, speed = w.speed[`0/${i}`]; if (!speed) return;
    const x1 = Math.max(STAGE.lo, Math.min(STAGE.hi, last.x0 + way * speed * last.n));
    const m = Math.max(1, Math.min(last.n, Math.round(Math.abs(x1 - last.x0) / speed)));
    a.segs[n - 1] = { ...last, i, n: m, x1, hold: false };
    if (m < last.n) a.segs.push({ ...last, at: last.at + m, n: last.n - m, x0: x1, x1: undefined });
  });
  // a jump held: holding ↑, ↗ or ↖ (nj, fj, ub), a point who lands free (the plan's last stand,
  // straight after his jump or his air guard) jumps again, and again on each landing to the scene's
  // end: the jump's landing (1/3, 1/4, 1/5 after 1/0, 1/1, 1/2) for its one frame, then act_jump with
  // the lever as it is (pl_act.c: ↑ straight up; ↗ and ↖ forwards or back by where the foe is now,
  // he faces him), its pre-jump on the ground and its flight by jump_spd_tbl (jumpHeight, jumpX),
  // landing on the frame after it. A forward jump that has crossed the foe turns first: a frame of
  // the walk back (0/3), facing him (measured). The eye's walls hold him (playWalls)
  // (a second step's scene, also given: its own runs have Ryu's jumps)
  if (!also && (defence === 'nj' || defence === 'fj' || defence === 'ub')) actors.forEach(a => {
    if (a.assist || a.team !== 0) return;
    // (an air guard's landing, 1/9 on the ground, airGuard: up held, the landing is the jump's own)
    while (a.segs.length > 2) {
      const [q, z] = a.segs.slice(-2);
      if (!(q.g === 1 && q.i === 9 && !(q.y0 ?? 0) && z.g === 0 && z.i === 0)) break;
      z.n += z.at - q.at; z.at = q.at; a.segs.splice(a.segs.length - 2, 1);
    }
    const n = a.segs.length, last = a.segs[n - 1], prev = a.segs[n - 2];
    if (!last || !prev || last.g !== 0 || last.i !== 0 || prev.g !== 1 || last.at >= total) return;
    const jumped = [...a.segs].reverse().find(s => s.g === 1 && s.i <= 2), foe = actors.find(o => o.point && o.team !== a.team);
    if (!jumped || !foe) return;
    // the arrow held, on the screen (↗: the way he faced on frame 1)
    const arrow = defence === 'nj' ? 0 : defence === 'fj' ? a.segs.find(s => s.g === 1 && s.i <= 2)!.face : -a.segs.find(s => s.g === 1 && s.i <= 2)!.face;
    const L0 = last.at, p = poseAt(a, L0 - 1); if (!p) return;
    let X = p.x;
    const segs: Seg[] = [], put = (t: number, g: number, i: number, e: number, x: number, y: number, face: 1 | -1) => {
      if (t < total) segs.push({ ...last, at: t, n: 1, g, i, e0: e, hold: true, from: undefined, fz: undefined, x0: x, x1: undefined, y0: y, y1: undefined, arc: undefined, traced: true, face });
    };
    let L = L0, i = jumped.i;
    while (L < total) {
      const fp = poseAt(foe, L), face: 1 | -1 = fp ? (fp.x >= X ? 1 : -1) : last.face;
      put(L, 1, 3 + i, 0, X, 0, face);
      let t = L + 1;
      const way = arrow === 0 ? 0 : arrow === face ? 1 : -1;
      if (defence === 'fj' && way < 0 && i === 1) put(t++, 0, 3, 0, X, 0, face);
      i = way === 0 ? 0 : way > 0 ? 1 : 2;
      const jd = way === 0 ? 'nj' : way > 0 ? 'fj' : 'ub', air = jumpAir(a.C.id, jd), vx = face * jumpX(a.C.id, jd);
      for (let e = 0; e < 3; e++) put(t + e, 1, i, e, X, 0, face);
      for (let k = 1; k <= air; k++) put(t + 2 + k, 1, i, 2 + k, X + vx * k, jumpHeight(a.C.id, k, jd) ?? 0, face);
      X += vx * air;
      L = t + 3 + air;
    }
    last.n = 0;
    a.segs = [...a.segs.slice(0, n - 1), ...segs];
    for (let t = L0; t < total; t++) { a.dx![t] = 0; a.dy![t] = 0; }
  });
  // a guard in the air with ↖ held (ub), no contact (pl_guard_req_ck, its air branch; pl_main.c
  // act_air_guard): from his jump's second frame in the air (the pre-jump's three and the take-off's
  // one before it: traced, thr4 ub, the s.HP out from before), on the frame an attack of the other
  // side is first out (em_atck_out_ck: holdback.ts attackOut) he guards: 6/0 until its
  // last entry (act_air_guard_start, pl_char_move; the guard taken the frame before it shows), then
  // 6/1 (act_air_guard_hold) for a frame at least and on while an attack is out, then back to the
  // jump's fall (1/9). The flight goes on (pl_jump_move). Traced: late ub, the cr.LK out on frame 5,
  // 6/0 5 to 11, 6/1 on 12, 1/9 from 13
  if (!also && defence === 'ub') actors.forEach(a => {
    if (a.assist || a.team !== 0) return;
    const foes = actors.filter(o => o.team !== a.team), g0 = untilLast(a, 6, 0) - 1;
    const mark = new Map<number, [number, number, number]>();
    // (in the air: his jump's frames after the pre-jump's three; the guard's start plays out whole,
    // then 6/1 for a frame at least, and on while an attack is out)
    let guard = -1, fell = -1;   // frames into the guard (-1: none yet; -2: over), into the fall
    for (let t = 0; t < total; t++) {
      const p = poseAt(a, t), sg = p?.s;
      if (!p || !sg || sg.g !== 1 || sg.i > 2 || sg.tint || p.e < (flights ? 5 : 4)) { guard = -1; fell = -1; continue; }
      const out = foes.some(o => attackOut(o, t));
      if (guard < 0 && out) { guard = 0; fell = -1; mark.set(t, [6, 0, 0]); continue; }
      if (guard >= 0) {
        guard++;
        mark.set(t, guard < g0 ? [6, 0, guard] : [6, 1, 0]);
        if (guard >= g0 && !out) guard = -2;
        continue;
      }
      if (guard === -2) mark.set(t, [1, 9, ++fell]);
    }
    if (!mark.size) return;
    const segs: Seg[] = [];
    for (const s of a.segs) {
      const hit = [...mark.keys()].some(t => t >= s.at && t < s.at + s.n);
      if (!hit) { segs.push(s); continue; }
      for (let t = s.at; t < s.at + s.n && t < total; t++) {
        const p = poseAt(a, t); if (!p) continue;
        const [g, i, e] = mark.get(t) ?? [s.g, s.i, p.e];
        segs.push({ ...s, at: t, n: 1, g, i, e0: e, hold: true, from: undefined, fz: undefined, x0: p.x - a.dx![t], x1: undefined,
          y0: p.y - a.dy![t], y1: undefined, arc: undefined, traced: true });
      }
    }
    a.segs = segs;
  });
  // an assist's jump-in (pl_act.c pl_assist_in_set, pl_main.c act_change_assist_move): it lands
  // calledIn (profile.ts: change_in_ofs_tbl) dots in front of its caller's place at the call, whatever it does next (all it does
  // after moves with it), across at CALL_STEP a frame to the landing, the frame after the
  // jump-in's last (the traces' path is pushed at its end by the other side: playPush pushes it).
  // The caller's place is where the pushes have put him by the call (his own assist pushing him
  // as it lands: Psylocke's blade on Ryu), so it is read from the scene as playPush plays it
  // (the assists called first land first: Psylocke's pushes reach Ryu before Captain's call)
  const order = actors.filter(a => a.assist && a.segs.length >= 2).sort((u, v) => u.segs[0].at - v.segs[0].at);
  order.forEach(a => {
    const [s0, s1] = a.segs;
    if (s0.g !== 1 || s0.i !== 1 || s1.at !== s0.at + s0.n) return;
    const ci = actors.findIndex(o => o.point && o.team === a.team);
    const pushed = ci >= 0 ? playPush({ ...S, actors: actors.map(o => ({ ...o, dx: [...o.dx!], dy: [...o.dy!] })) }).actors[ci] : null;
    const pc = pushed ? poseAt(pushed, s0.at - 1) : null, pl = poseAt(a, s1.at);
    if (!pl || !pc) return;
    const ofs = calledIn(a.C.id);
    if (ofs == null) return;
    const shift = pc.x + s0.face * ofs - pl.x, land = pl.x + shift;
    for (let t = 0; t < total; t++) a.dx![t] += shift;
    for (let t = s0.at; t < s1.at; t++) {
      const q = poseAt(a, t); if (!q) continue;
      a.dx![t] += land - s0.face * CALL_STEP * (s1.at - t) - q.x;
    }
  });
  return { ...S, actors };
}

// a guard in the air (pl_dmg.c, the guard's air branch; pl_main.c act_air_guard_hold): held
// through the hit stop, then back from the attacker at the knock-back's speed (airGuardBack) held
// to his jump's backward limit (pl_jump_move), which both pl_jump_move and back_move_wall add
// while the guard time lasts (twice the speed), and pl_jump_move alone after it; falling from
// where he was, his jump's gravity on a fall that starts from rest (a rising jump's speed is cut
// to none), in the air guard (6/2) for the guard time, then the hold (6/1) while an attack is out
// or else the jump's fall (1/9), until he lands, then the jump's landing (1/9) for 2 frames;
// up to the stage's end (camera.ts STAGE; the eye's walls are playWalls'); what the plan has him
// do on the ground goes on from there, moved with him
// (a scene cut short, a second step's first level ending on the contact: the frames it has, his
// slide gone; the second step plays the rest from the same contact)
export function airGuard(actors: Actor[], ct: NonNullable<Scene['contacts']>[number], total: number, contacts?: Scene['contacts'], carry = false) {
  if (ct.kind !== 'guard' || ct.rec == null) return;
  const d = actors[ct.def], att = actors[ct.att];
  if (!d || !att || d.assist) return;
  const p0 = poseAt(d, ct.at), pa = poseAt(att, ct.at), pw = poseAt(d, ct.at - 1);
  const rec = att.C.records?.[ct.rec];
  if (!p0 || !pa || !rec || p0.y <= 2 || p0.s.g !== 6) return;
  // in a super jump, or in the fall out of an air recovery (act_air_recover sets sjump_flag), the
  // super jump's limit holds the knock-back, and that fall keeps its own gravity (REC_FALL)
  const up = [...d.segs].reverse().find(s => s.at <= ct.at && (s.g === 1 || (s.g === 13 && s.i === 30)));
  const recovered = up?.g === 13, sjump = recovered || (up?.g === 1 && up.i >= 6 && up.i <= 8);
  const v = Math.min(airGuardBack(d.C.id, att.C.id, parseInt(rec.substr(18, 2), 16)), jumpBackLimit(d.C.id, sjump));
  const a = recovered ? REC_FALL.g : jumpGravity(d.C.id), gt = guardTime(rec), foe = actors.find(o => o.point && o.team !== d.team);
  const away: 1 | -1 = p0.x >= pa.x ? 1 : -1, face = (-away) as 1 | -1, t0 = ct.at + (ct.H ?? 0) + 1;
  // where the jump had him at the contact: the plan's guard pose there is its own; the jump goes
  // on by its last step less the fall (the contact's frame is the jump's, then the hit stop holds)
  const pw2 = poseAt(d, ct.at - 2);
  const yc = pw && pw2 && pw.s.g === 1 && pw.y > 2 ? Math.max(0, pw.y + (pw.y - pw2.y) - a) : p0.y;
  const vy0 = pw && pw2 && pw.y > pw2.y ? 0 : -0.375;
  const rows: [number, number, number, number, number, 1 | -1][] = [];
  let land = -1, fall = 0;
  for (let t = ct.at; t < Math.min(total, t0 + 120); t++) {
    const k = Math.max(0, t - t0), moving = t >= t0;
    const n = moving ? t - t0 + 1 : 0, y = yc + vy0 * k - a * k * (k + 1) / 2;
    // (up to the stage's end; the eye's walls are camera.ts playWalls')
    const x = Math.max(STAGE.lo, Math.min(STAGE.hi, p0.x + away * v * (Math.min(n, gt) * 2 + Math.max(0, n - gt))));
    if (y <= 0) { land = t; rows.push([1, 9, 0, x, 0, face], [1, 9, 1, x, 0, face]); break; }
    // the guard time over (act_air_guard_hold), the air guard held only while an attack of the
    // foe's is out (6/1), else the jump's fall (1/9) to the landing (traced: thr4 ub, 6/2 to frame
    // 40, the guard time's 18 after the hit stop, 1/9 on 41, landing on 42)
    if (n > gt) {
      const held = actors.some(o => o.team !== d.team && attackOut(o, t));
      rows.push(held ? [6, 1, 0, x, y, face] : [1, 9, fall++, x, y, face]);
    } else rows.push([6, 2, 0, x, y, face]);
  }
  const cut = land < 0;
  if (carry && !cut) {
    // (the plan has his landing, 1/5, and what he does from it: they start when he is down, moved whole)
    rows.splice(rows.length - 2, 2);
    const p = d.segs.find(s => s.at > ct.at && s.g === 1 && s.i >= 3 && s.i <= 5);
    if (p) {
      const dt = land - p.at, x = rows.length ? rows[rows.length - 1][3] : p0.x, mx = x + away * v - p.x0;
      d.segs = [...d.segs.filter(s => s.at < ct.at).map(s => ({ ...s, n: Math.min(s.n, ct.at - s.at) })),
        ...rows.map(([g, i, e, x, y, f], j): Seg => ({ at: ct.at + j, n: 1, g, i, e0: e, hold: true, x0: x, y0: y, face: f })),
        ...d.segs.filter(s => s.at >= p.at).map(s => ({ ...s, at: s.at + dt, x0: s.x0 + mx, x1: s.x1 != null ? s.x1 + mx : undefined }))];
      const k = actors.indexOf(d), later = (contacts ?? []).filter(c => c.at > ct.at && (c.def === k || c.att === k)).map(c => c.at), upto = Math.min(total, ...later);
      for (const w of [d.dx, d.dy]) if (w) for (let t = ct.at, was = w[Math.min(upto, w.length) - 1] ?? 0; t < w.length; t++) w[t] = t < upto ? 0 : w[t] - was;
      return;
    }
    rows.push([1, 9, 0, rows[rows.length - 1]?.[3] ?? p0.x, 0, face], [1, 9, 1, rows[rows.length - 1]?.[3] ?? p0.x, 0, face]);
  }
  // the plan's air frames after the contact give way to these; its first ground segment after
  // them starts when he is down, moved across with him
  if (!rows.length) return;
  const t1 = ct.at + rows.length, xl = rows[rows.length - 1][3];
  const airOf = (s: Seg) => s.g === 6 || s.g === 1 || (s.y0 ?? 0) > 2;
  // (the plan's own fall is its air frames up to its landing; a jump after that is his own)
  const down = d.segs.find(s => s.at >= ct.at && !airOf(s))?.at ?? Infinity;
  const before = d.segs.filter(s => s.at < ct.at), after = d.segs.filter(s => s.at >= ct.at && (s.at >= down || !airOf(s)) && s.at + s.n > t1);
  const live = d.segs.find(s => s.at < ct.at && s.at + s.n > ct.at);
  if (live) live.n = ct.at - live.at;
  const first = after[0];
  const was = first ? poseAt({ ...d, dx: undefined, dy: undefined }, Math.max(first.at, t1))?.x ?? xl : xl, shift = xl - was;
  for (const s of after) { s.x0 += shift; if (s.x1 != null) s.x1 += shift; }
  if (first && first.at > t1) { first.n += first.at - t1; first.at = t1; }
  else if (first && first.at < t1) { const trim = t1 - first.at; first.n -= trim; first.at = t1; first.e0 = undefined; }
  if (first) first.x0 = xl;
  // he lands facing the way he guarded, toward his foe: the plan's turn from crossing over in that
  // jump is gone, and a walk of it goes the other way
  const fl = foe && poseAt(foe, t1);
  if (first && first.face !== face && fl && (fl.x - xl) * face > 0) {
    if (first.x1 != null) first.x1 = first.x0 - (first.x1 - first.x0);
    first.face = face;
  }
  d.segs = [...before.filter(s => s.n > 0), ...rows.map(([g, i, e, x, y, f], j): Seg => ({ at: ct.at + j, n: 1, g, i, e0: e, hold: true, x0: x, y0: y, face: f })), ...after];
  // the slide the rules gave this guard goes: none to his next contact, and what comes after it
  // keeps only its own
  const k = actors.indexOf(d), later = (contacts ?? []).filter(c => c.at > ct.at && (c.def === k || c.att === k)).map(c => c.at);
  // (a scene cut short keeps none past it: the second step plays the rest, its later contacts too)
  const upto = cut ? Infinity : Math.min(total, ...later), n = Math.max(total, d.dx?.length ?? 0);
  for (const v of [d.dx, d.dy]) {
    if (!v) continue;
    const was = v[Math.min(upto, v.length) - 1] ?? 0;
    for (let t = ct.at; t < n && t < v.length; t++) v[t] = t < upto ? 0 : v[t] - was;
  }
}
