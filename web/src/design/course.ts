/* A fighter's way through the air, frame by frame, from the game's own speeds: a jump or a super
   jump, an air dash out of it, an air normal out of that, flight, and the fall to the floor. The
   any-pair scenes (pairscene.ts) draw an attacker's air setups by it.

   Each speed is in dots a frame, x along the way he faces, y up:
   - the super jump: sjump_spd_tbl (chrmove.c): off the floor on its 5th frame;
   - the 8-way air dash (pl_fly.c fly_start4: Magneto, Storm, Dhalsim): 12.5 along the stick's
     angle, 10 of a dot's height up or down it, slowed by 0.2 (0.16), its first frame moving him
     twice; 23 frames, never under 16 dots up; then he falls from rest;
   - an air normal out of the dash: he stays where he is on its first frame, then goes on at DASH_HIT_X
     across and at the dash's own speed down, falling faster by DASH_HIT_G (measured: Magneto's
     j.HK and j.LK out of the ↘ dash);
   - an attack's first contact in a super jump, or in the air dash out of one, leaves him three quarters of
     his speed up or down, once a jump (pl_sub.c pl_jump_hit_ck: attack type 2; a normal jump keeps it);
   - flight (s_pl2c.c fly_init, the same in the other fliers): up at 6, slowed by 0.125, for the
     take-off's length; then he hangs where he is until he moves or falls. */
import { SINK } from './blow';
import { jumpAir, jumpHeight, jumpX } from './profile';

/** one run of a single animation: a Track step's shape (pairscene.ts) */
export interface Run { at: number; n: number; an: [number, number]; e0?: number; x0: number; x1: number; y0: number; y1: number; arc: number; face: 1 | -1; traced: true }
export type Act =
  | { at: number; do: 'jump' | 'sjump'; dir: 'up' | 'fwd' }
  | { at: number; do: 'dash'; dir: 'fwd' | 'down' }
  | { at: number; do: 'fly' }
  | { at: number; do: 'hover' }
  | { at: number; do: 'hit'; an: [number, number]; n: number };

const SJUMP: Record<number, { v: number; g: number; x: number }> = { 0x2C: { v: 16, g: 0.375, x: 3 } };
/** frames on the floor at the start of a super jump */
const SJUMP_UP = 4;
const DASH_V = 12.5, DASH_VY = 10, DASH_A = 0.2, DASH_AY = 0.16, DASH_N = 23, DASH_FLOOR = 16;
const DASH_HIT_X = 4, DASH_HIT_G = 0.3125, FALL_G = 0.375;
/** pl_jump_hit_ck */
const HIT_SLOW = 0.75;
export const FLY_V = 6, FLY_G = 0.125;
/** a fall after his jump's own animation is over, and a landing: the animations */
const FALL: [number, number] = [1, 10];

/** plays the acts (in time order) of fighter id from x0, facing f, to his landing: the runs of
 *  animation, the frame he is first on the floor and where. preJump: his jump's frames on the floor; met: the frame his
 *  attack first meets someone */
export function course(id: number, preJump: number, x0: number, f: 1 | -1, acts: Act[], y0 = 0, met: number | null = null): { runs: Run[]; land: number; x: number } {
  const rows: { an: [number, number]; e: number; x: number; y: number }[] = [];
  const t0 = acts[0].at, R2 = Math.SQRT1_2;
  let x = x0, y = y0, vx = 0, vy = 0, ax = 0, ay = 0, an: [number, number] = [0, 4], e = 0, mode = '', since = 0, act: Act | null = null, airborne = y0 > 0, jy = 0, jx = 0;
  for (let t = t0; t < t0 + 200; t++) {
    if (met != null && t === met + 1 && acts.some(q => q.do === 'sjump' && q.at < t)) vy *= HIT_SLOW;
    const next = acts.find(q => q.at === t);
    if (next) {
      act = next; since = 0; e = next.do === 'hit' ? 0 : 1;             // (an act's animation has moved a frame when it first shows)
      if (next.do === 'jump') { mode = 'jump'; an = [1, next.dir === 'up' ? 0 : 1]; jy = y; jx = x; }
      else if (next.do === 'sjump') { mode = 'sjump'; an = [1, next.dir === 'up' ? 6 : 7]; }
      else if (next.do === 'dash') {
        mode = 'dash'; an = [26, next.dir === 'fwd' ? 8 : 7]; airborne = true;
        const d = next.dir === 'down';
        vx = d ? DASH_V * R2 : DASH_V; ax = d ? -DASH_A * R2 : -DASH_A; vy = d ? -DASH_VY * R2 : 0; ay = d ? DASH_AY * R2 : 0;
        x += f * vx; vx += ax; y += vy; vy += ay;                    // (the first frame moves him twice)
      } else if (next.do === 'fly') { mode = 'fly'; an = [26, 0]; vx = 0; ax = 0; vy = FLY_V; ay = -FLY_G; airborne = true; }
      else if (next.do === 'hover') { mode = 'hover'; an = [26, 1]; }
      else if (next.do === 'hit') { an = next.an; mode = mode === 'dash' ? 'dashhit' : mode === 'hover' || mode === 'fly' ? 'hoverhit' : mode; if (mode === 'jump' || mode === 'sjump') e = 0; }
    }
    const jt: number = mode === 'jump' || mode === 'sjump' ? t - acts.filter(q => (q.do === 'jump' || q.do === 'sjump') && q.at <= t).pop()!.at : 0;
    if (mode === 'jump') {
      const dir = (acts.filter(q => q.do === 'jump' && q.at <= t).pop() as { dir: string }).dir, k = jt - preJump + 2, jd = dir === 'up' ? 'nj' as const : 'fj' as const;
      if (k > 0) {
        airborne = true; const h = jumpHeight(id, k, jd) ?? 0; x = jx + f * jumpX(id, jd) * k; y = jy + Math.max(0, h);
        vx = jumpX(id, jd); vy = h - (jumpHeight(id, k - 1, jd) ?? 0); if (k > jumpAir(id, jd)) y = 0;
      }
    } else if (mode === 'sjump') {
      const S = SJUMP[id] ?? SJUMP[0x2C], fwd = (acts.filter(q => q.do === 'sjump' && q.at <= t).pop() as { dir: string }).dir === 'fwd';
      if (jt === SJUMP_UP) { vy = S.v; vx = fwd ? S.x : 0; airborne = true; }
      if (jt >= SJUMP_UP) { x += f * vx; y += vy; vy -= S.g; }
    } else if (mode === 'dash') {
      x += f * vx; vx += ax; y += vy; vy += ay;
      if (act?.do === 'dash' && act.dir === 'down' && y < DASH_FLOOR) y = DASH_FLOOR;
      if (since >= DASH_N) { mode = 'fall'; an = FALL; e = 1; y -= vy; vx = 0; vy = 0; since = 0; }
    } else if (mode === 'fall') { y += vy; vy -= FALL_G; }
    else if (mode === 'dashhit') {
      if (since === 0) { /* he stays where he is */ } else { x += f * DASH_HIT_X; y += vy; vy = since === 1 ? vy + DASH_AY * R2 : vy - DASH_HIT_G; }
    } else if (mode === 'fly') { x += f * vx; y += vy; vy += ay; }
    // (pl_land_ck: an air normal that has met no one sinks SINK dots past the floor before it lands)
    if (airborne && y <= (act?.do === 'hit' && !(met != null && t > met) ? -SINK : 0) && t > t0) return { runs: toRuns(rows, t0, f), land: t, x };
    rows.push({ an, e, x, y });
    since++; e++;
    // an air normal over in the air: the fall's animation, his motion unchanged
    if (act?.do === 'hit' && e >= (act as { n: number }).n) { act = null; an = mode === 'hoverhit' ? [26, 1] : FALL; e = 1; if (mode === 'hoverhit') mode = 'hover'; }
  }
  return { runs: toRuns(rows, t0, f), land: t0 + rows.length, x };
}

/** the rows as runs of one animation each: x a straight line, y a parabola through the run's start,
 *  middle and end (its speed changes evenly, so within half a dot) */
function toRuns(rows: { an: [number, number]; e: number; x: number; y: number }[], t0: number, face: 1 | -1): Run[] {
  const out: Run[] = [];
  /** the way across from row i to j is even: no row between is off the line by half a dot */
  const even = (i: number, j: number) => { for (let m = i + 1; m < j; m++) if (Math.abs(rows[m].x - (rows[i].x + (rows[j].x - rows[i].x) * (m - i) / (j - i))) > 0.5) return false; return true; };
  for (let i = 0; i < rows.length;) {
    let j = i;
    const flat = rows[i].y === 0 && rows[i + 1]?.y === 0;
    while (j + 1 < rows.length && rows[j + 1].an[0] === rows[i].an[0] && rows[j + 1].an[1] === rows[i].an[1] && rows[j + 1].e === rows[j].e + 1 && (!flat || rows[j + 1].y === 0) && even(i, j + 1)) j++;
    const n = j - i + 1, a = rows[i], b = rows[j], p = j > i ? rows[j - 1] : b;
    const x1 = n > 1 ? a.x + (b.x - a.x) * n / (n - 1) : a.x, m = i + (n >> 1), k = (m - i) / n;
    // y at the run's end, a frame past its last row: on from its last two steps
    const q = j - 2 >= i ? rows[j - 2] : null, y1 = n > 1 ? b.y + (b.y - p.y) + (q ? (b.y - p.y) - (p.y - q.y) : 0) : a.y;
    const arc = n > 2 ? (rows[m].y - (a.y + (y1 - a.y) * k)) / (4 * k * (1 - k)) : 0;
    out.push({ at: t0 + i, n, an: a.an, ...(a.e ? { e0: a.e } : {}), x0: a.x, x1, y0: a.y, y1, arc, face, traced: true });
    i = j + 1;
  }
  return out;
}
