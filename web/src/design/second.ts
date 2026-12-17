/* The second step's scenes: a blocked light of Magneto's (the first step, the explorer's own cell,
   engine.ts), then his second choice against Ryu's, played out the way the sub-matrix cell
   measured it (wakeup2.json, from tests/autotest/test_wakeup2.py). Times are the explorer's
   frames: 1 is Ryu's first free frame after the knockdown, and the light is blocked on it.

   What decides the cell (who is hit, blocks or is thrown, and on which frame; the damage; who is
   free when) is the cell's. How each side's choice was played (when Magneto's chain, walk, jump
   or throw starts, when Ryu's answer comes out) is test_wakeup2.py's inputs, with the start
   frames its runs logged where the input alone doesn't fix them (START). The rest is drawing:
   positions and distances are a sketch, not measured.

   With Ryu's assist call ('<id>+call' states) Captain Commando jumps in from frame 1, lands on 23
   and starts the Captain Corridor; what it did in each cell is the cell's measured fate (cap,
   wakeup2_results.py corridor_fate): it hits Magneto, he blocks it, it touches no one, Captain is
   hit before it is active, or he leaves without attacking. */
import { ANIM, ATTACKS, DEFENCES, GUARDED, HIT_SHOWN, LEAVE_END, PSY_DROP, PSY_RISE, PSY_TOP, SRK_LAND, SRK_X, Track, type Step, resolve, type Plan, type Row } from './engine';
import { MAGNETO, RYU, fallbackMoves, guardHeldOf, guardStunOf, timing, type Loaded, type MoveData, type Timing } from './frames';
import type { Scene, Spark } from './Duel';
import { poseAt, type Actor, type Seg } from './scene';
import { GUARD_BACK, REC_FALL, assistInFrames, guardBackAt, guardBackFrom, walkPace } from './profile';
import { animAt, chain, dur, type CharData } from '../moves/model';
import type { SecondCell, SecondData, SecondState } from './SecondStep';
import { secondSim } from './secondsim';
import { HIT_STOP as GRAB_STOP } from './hitsim';

/* ---------- the moves the second step adds, timed from the disc when it is there ---------- */
type Def = { id: number; g: number; i: number; t: Timing };
const d = (id: number, g: number, i: number, startup: number, active: number, total: number, inv?: number): Def =>
  ({ id, g, i, t: { startup, active, total, ...(inv ? { inv } : {}) } });
/** fallbacks: as the disc's frames give them */
const DEFS = {
  magCrLK: d(MAGNETO, 10, 0, 2, 4, 14), magSLK: d(MAGNETO, 8, 0, 7, 6, 22),
  magCrMK: d(MAGNETO, 10, 1, 3, 8, 31), magSMK: d(MAGNETO, 8, 1, 7, 7, 32),
  magCrHK: d(MAGNETO, 10, 2, 7, 24, 30), magCrHKEnd: d(MAGNETO, 10, 3, 1, 15, 23),
  magSHK: d(MAGNETO, 8, 2, 7, 20, 42), magSHP: d(MAGNETO, 7, 2, 6, 7, 36), magCrHP: d(MAGNETO, 9, 2, 7, 8, 39),
  magJLK: d(MAGNETO, 12, 0, 3, 10, 23), magJDLK: d(MAGNETO, 12, 3, 3, 11, 22), ryuJHK: d(RYU, 20, 5, 8, 6, 21),   // the jump-out's j.HK: hit record 0x19, filed under 20/5
  ryuCrLP: d(RYU, 9, 0, 4, 3, 15), ryuCrMP: d(RYU, 9, 1, 7, 4, 20), ryuSHP: d(RYU, 7, 2, 9, 3, 27),
  ryuSrk: d(RYU, 21, 2, 4, 14, 40, 13), ryuJump: d(RYU, 1, 0, 0, 0, 46),
  // the heavy Hadoken: the fireball (21/12) leaves his hand and flies 9 dots a frame (move_effects)
  ryuFireH: d(RYU, 21, 1, 0, 0, 46),
  // Magneto's answers to the assist call
  magEM: d(MAGNETO, 21, 16, 0, 0, 60), magShock0: d(MAGNETO, 22, 0, 0, 0, 24), magShock1: d(MAGNETO, 22, 1, 0, 0, 12),
  magShock2: d(MAGNETO, 22, 2, 0, 0, 64), magSnap: d(MAGNETO, 21, 22, 13, 3, 39),
  // the happy-birthday chain (cr.LP or cr.LK, LP again: the cr.MP) and Flight's take-off
  magCrLP: d(MAGNETO, 9, 0, 3, 3, 14), magCrMP: d(MAGNETO, 9, 1, 5, 4, 27), magFly: d(MAGNETO, 20, 2, 0, 0, 12),
};
type K = keyof typeof DEFS;
function movesOf(L: Loaded | null): Record<K, MoveData> {
  const out = {} as Record<K, MoveData>;
  for (const k of Object.keys(DEFS) as K[]) {
    const { id, g, i, t } = DEFS[k], c = L?.chars[id], disc = c ? timing(c.C, g, i) : null;
    out[k] = { ...t, ...(disc && (disc.startup || !t.startup) ? disc : disc ? { total: disc.total } : {}), anim: [g, i], fromDisc: !!disc };
  }
  return out;
}

/* ---------- how each choice was played (test_wakeup2.py) ---------- */
const GROUND = new Set(['meaty', 'slp']);
/** the light Ryu blocked on frame 1 */
export const LIGHT: Record<string, string> = { meaty: 'cr.LK', slp: 's.LP', tjf: '↓+LK', tjx: 'j.HK', late: 'late cr.LK', crhp: 'cr.HP',
  thr1: 's.HP', thr4: 's.HP', psy: 'Psy-Blade (Psylocke)', dashpsy: 'Psy-Blade (Psylocke)' };
/** after a hit (test_wakeup_hit.py): his own light still out, so the heavies chain to it (CHAIN_H),
 *  and LK again is the cr.MK (CHAIN_LK); Magneto behind Ryu, so his tri-jump comes down on him (BEHIND) */
export const CHAIN_H = new Set(['meaty', 'late', 'slp']), CHAIN_LK = new Set(['meaty', 'late']), BEHIND = new Set(['tjx', 'dashpsy']);
/** mag2(): →+HP this many frames after Magneto's free frame (after a ground light) or Ryu's
 *  (after a tri-jump) */
const THROW_AT: Record<string, number> = { meaty: 10, slp: 10, tjf: 7, tjx: 7 };
/** mag2(): the second tri-jump's super jump, after his free frame; then the air dash and the j.LK */
const TJ_START: Record<string, number> = { meaty: 0, slp: 0, tjf: 3, tjx: 12 };
const TJ_DASH = 10, TJ_KICK = 15;
/** a launch's first animation after the hit stop (pl_dmg.c dm_blow_set: timer0 2 standing, 10 from
 *  dm_air_char_set; the snapback's stop 4, measured: test_wakeup_hit.py meaty_lo+call snap and crmpsnap) */
const LAUNCH_STOP = 4, LAUNCH_STAND = 2, LAUNCH_AIR = 10;
/** a snapback's flight, how much faster it falls each frame (pl_dm.c dm_snap_init: acc.y
 *  −1.4732143 units, 15/7 units a dot) */
const SNAP_FALL = -1.4732143 * 7 / 15;
/** the options whose snapback hits Ryu on the point: the snapback's flight (dm_snap) */
const SNAPPED = new Set(['snap', 'crmpsnap']);
/** the most frames from a hit to the launch it starts (the air run after it) */
const LAUNCH_NEAR = 12;
/** Captain's hurt steps (a launch relabels them) */
const CAP_HURT = new Set(['hitHi', 'hitUp', 'knock', 'fallK', 'launchS', 'launchA', 'launchL', 'knockS', 'fallS']);
/** the tri-jump's frames from the ↓ (measured, test_wakeup_hit.py late_lo+call tj): ↓ crouches 2 frames
 *  (3/1), the super jump's start 3 (1/6, on the ground), its rise 5 (1/6, 15.4 dots a frame), the air
 *  dash down-forward 5 (26/7, from 47.7 dots down 6.7 a frame; across TJ_DASH_IN on its first frame,
 *  then TJ_DASH_X a frame), the j.LK from
 *  21 dots down 6.3 a frame (outside its hit stop) to the landing on TJ_LAND, landing 21 (1/4), the
 *  crouch's start TJ_CROUCH (3/0, held down). The super jump, the air dash and the crouch show their
 *  first frame a tick short (set and stepped on the same frame) */
const TJ_SQUAT = 2, TJ_RISE = 5, TJ_LAND = 29, TJ_LANDING = 21, TJ_CROUCH = 11, TJ_DASH_IN = 18, TJ_DASH_X = 8.4;
/** mag2(): the shimmy walks back until this many frames after Ryu is free, then holds ↙ (a
 *  crouching guard); it never attacks */
const SHIMMY_PAST = 0;
/** ryu2(): the Shoryuken's motion again every 8 frames from his free frame, LP on it and 2 later */
const SRK_TRIES = [0, 2, 8, 10, 16, 18, 24, 26];
/** the frames the runs logged (the attack number changing in each run's log), where the inputs
 *  alone don't fix them: after a ground light the chain comes out on frame 12; after a tri-jump
 *  a heavy starts 2 frames after his free frame and a light 3 (the press on the free frame is
 *  lost), and the medium chained to that light 12 frames after it, standing (s.MK, also for
 *  the cr.MK input); Ryu's first jab of the mash starts on frame 26 */
const START = { chain: 12, heavy: 2, light: 3, medium: 12, jab: 26 };

/* ---------- the assist call (test_wakeup2.py MAG2_CALL, mag2()) ---------- */
/** Captain Commando, called on frame 1, jumps in from frame 2 and lands on 23 (assistInFrames:
 *  pl_assist_in_set's fall, 21 frames; measured 23); his Corridor is active 14 frames after it starts */
export const CAP_LAND = 2 + assistInFrames(), CORRIDOR_ACTIVE = 14;
/** the Corridor's shot is placed this far ahead of him (its effect's data, move_effects.js) */
const CORRIDOR_REACH = 88;
/** the drawing's stage edge, dots from the middle (scene.ts VIEW shows ±230) */
const EDGE = 215;
/** the farthest from the middle a hit assist goes, dots: the screen's edge stops him (measured:
 *  Captain Commando in a happy birthday, where Ryu's snapback flight goes on) */
export const CAP_EDGE = 211;
/** mag2(): the normal at Captain, pressed as he lands; the Shockwave's motion (each ends 4 frames
 *  later, on the button) */
/** a cancel pressed in the hit stop of a blocked heavy starts this many frames after the contact
 *  (test_wakeup_cancel.py's probes) */
const CANCEL_START = 11;
/** Flight's take-off (s_pl2c.c fly_init): 6 dots up on its first frame, 0.125 less each frame, for
 *  the 25 frames of 26/0 */
/** Flight (measured): the take-off's frames (26/0, act 21) and the height it settles at, in dots */
const FLY_TAKEOFF = 24, FLY_REST = 128, FLY_RISE = [4.8, 4.8, 4.31, 3.78, 3.30];
const CAP_HIT_AT = 24, CAP_LK_AT = 31, SHOCK_AT = 15, MOTION = 4;
/** the Shockwave's flash (test_wakeup2.py: it flashes on 36) */
const SHOCK_FLASH = 36;
const CALL_ANSWERS = new Set(['capmk', 'caphp', 'shock', 'snap']);

/** Magneto's attacks of each choice: animation, move, name, how high it hits (spark height) */
const ATK: Record<string, { k: K; a: string; name: string; y: number }> = {
  crmk: { k: 'magCrMK', a: 'crMK', name: 'cr.MK', y: 22 }, crhk: { k: 'magCrHK', a: 'crHK', name: 'cr.HK', y: 18 },
  smk: { k: 'magSMK', a: 'sMK', name: 's.MK', y: 55 }, shk: { k: 'magSHK', a: 'sHK', name: 's.HK', y: 60 },
  shp: { k: 'magSHP', a: 'sHP', name: 's.HP', y: 74 }, crhp: { k: 'magCrHP', a: 'crHP', name: 'cr.HP', y: 70 },
  crlk: { k: 'magCrLK', a: 'crLK', name: 'cr.LK', y: 20 }, slk: { k: 'magSLK', a: 'sLK', name: 's.LK', y: 50 },
  jlk: { k: 'magJLK', a: 'jLK', name: 'j.LK', y: 70 }, jdlk: { k: 'magJDLK', a: 'jDLK', name: '↓+LK', y: 58 }, shpThrow: { k: 'magSHP', a: 'sHP', name: 's.HP', y: 74 },
  shockwave: { k: 'magShock0', a: 'shock0', name: 'Magnetic Shockwave', y: 60 }, snapback: { k: 'magSnap', a: 'snap', name: 'snapback', y: 60 },
  disruptor: { k: 'magEM', a: 'em', name: 'EM Disruptor', y: 60 },
  crlp: { k: 'magCrLP', a: 'crLP', name: 'cr.LP', y: 30 }, crmp: { k: 'magCrMP', a: 'crMP', name: 'cr.MP', y: 30 },
};
/** the first step's attacks (engine.ts ANIM names): one starting after the light's contact is a
 *  follow-up of the first step's own scene */
const FOLLOW_UPS = new Set(['crLK', 'crMK', 'sLP', 'sHP', 'launch', 'throw', 'jLK', 'jHK']);
/** a logged normal's ATK entry, by its attack number (ATCK_NO: 0 s.LP ... 17 j.HK) */
const NORMAL: Record<number, keyof typeof ATK> = { 2: 'shp', 3: 'slk', 4: 'smk', 5: 'shk', 6: 'crlp', 7: 'crmp', 8: 'crhp', 9: 'crlk', 10: 'crmk', 11: 'crhk', 15: 'jlk', 18: 'jdlk' };
/** his specials and hypers by attack number (ATCK_NO, act 21 or 29): the EM Disruptor, the
 *  Magnetic Shockwave, the snapback */
const SPECIAL: Record<number, keyof typeof ATK> = { 48: 'disruptor', 52: 'shockwave', 63: 'snapback' };
/** the rows Magneto plays as his runs measured them (mag_runs), not by the scene's rules: the
 *  happy-birthday follow-ups after a hit with the call, and every row of a cancel state */
const TRACED_MAG = new Set(['snap', 'shock', 'em', 'crmpsnap']);
export const tracedMag = (S: SecondState, m: string, c: SecondCell) => !!c.mag?.length && (S.kind === 'cancel' || (S.kind === 'hit' && (TRACED_MAG.has(m) || psyFollows(m, c))));
/** Magneto's follow-up once Psylocke's blade has launched Ryu (test_wakeup_hit.py PSY_FU): the A1
 *  chain going on into a super jump and j.LK (close), the snapback where the blade hit Captain
 *  Commando too (the happy birthday), or the dash and cr.LK as Ryu lands (far, the 'pfu' row after
 *  her own call's hit); played as his runs measured it */
const psyFollows = (m: string, c: SecondCell) => m === 'pfu' || (m === 'psy' && (c.mag ?? []).some(q => q.act === 13 || q.act === 10 || (q.act === 29 && q.atk === 63)));
/** Ryu's logged moves of a kind: his normals by attack number, his Shoryuken (act 21, 51 and 52) */
const ryuAt = (c: SecondCell, test: (act: number, n: number) => boolean) => (c.moves?.ryu ?? []).filter(([, a, n]) => test(a, n)).map(([f]) => f);
const isSrk = (a: number, n: number) => a === 21 && (n === 51 || n === 52);
/** the Hadoken's attack numbers (the heavy one: 49) */
const isFire = (a: number, n: number) => a === 21 && n >= 47 && n <= 49;
/** the frame of animation g/i that `el` game frames into it show (each frame's duration) */
function frameAt(C: CharData | undefined, g: number, i: number, el: number) {
  const p = C ? animAt(C, g, i) : null; if (!C || !p) return 0;
  const fs = chain(C, p).frames;
  let n = 0;
  for (let k = 0; k < fs.length; k++) { if (n >= el) return k; n += dur(fs[k]); }
  return fs.length;
}
/** the ATK entries that are parts of other choices, not choices of their own */
const PARTS = ['crlk', 'slk', 'jlk', 'shpThrow', 'shockwave', 'snapback', 'disruptor'];

/** Magneto hit by Captain Commando's Corridor (its measured fate), not by Ryu */
export const corridorHits = (c: SecondCell) => c.k === 'hitM' && c.cap?.fate === 'hit' && c.cap.at != null && c.cap.at === c.at;

type Atk = { at: number; k: K; a: string; name: string; y: number; chained?: boolean };
type Out = { plan: Plan; last: number };

/** Magneto's cr.HK slide in dots (s_pl2c.c kick_move: spd.x DOT_X(5), acc.x −DOT_X(0.125), the
 *  position moved before the speed, until the speed reaches 0) */
const CR_HK_SLIDE = (() => { let v = 5, x = 0; while (v > 0) { x += v; v -= 0.125; } return x; })();
/** how many frames from its start animation g/i has its attack flag on (cg_atck_flag, frame byte 10) */
function flaggedFor(C: CharData, g: number, i: number) {
  const p = animAt(C, g, i); if (!p) return 0;
  let t = 0, n = 0;
  for (const f of chain(C, p).frames) { t += dur(f); if ((parseInt(f[2].substr(20, 2), 16) & 0xe0) >= 0x80) n = t; }
  return n;
}

/** the second step of state `st`: Magneto's choice m against Ryu's r, with its timeline rows
 *  (each fighter's frames, as resolve() gives the first step's) */
/** after a hyper combo's or snapback's stop the other side holds this much longer: the hit stop the
 *  stop's last frame gives it (measured), unless a hit lands on it first */
export const STOP_HOLD = 10;

/** where segment q puts its actor at frame t (dots, y up; no dx/dy), how far into its motion (k)
 *  and its frames of motion so far (its hit stops left out) */
function segPlace(q: Seg, t: number) {
  let el = t - q.at;
  for (const [f, L] of q.fz ?? []) el -= Math.min(Math.max(0, t - f), L);
  const k = Math.min(1, Math.max(0, el / Math.max(1, q.n)));
  const y0 = q.y0 ?? 0, y1 = q.y1 ?? y0;
  return { x: q.x0 + ((q.x1 ?? q.x0) - q.x0) * k, y: y0 + (y1 - y0) * k + (q.arc ? 4 * q.arc * k * (1 - k) : 0), k, el };
}

/** actor a held through a stop from frame s for n frames (vs_sys_work.game_stop, measured: every
 *  fighter holds his place, his animation frame and his counters). Magneto's side moves again on
 *  the frame after it, the other side STOP_HOLD frames later unless a hit lands on it first (its
 *  hit segment starts then). A point's segments are its measured runs, whose frames count the
 *  stop's: the segment it is in at s is held and then plays its rest, ending where it ended. An
 *  assist's are the plan's: the one it is in is held and then plays all of its rest, and what it
 *  does next waits as long (up to a hit on it, which is measured) */
/** a track's steps of the kinds `only` across [t0, t1) shown as animation a from its start at t0,
 *  split where they cross t0 and t1 (the motion and the arc kept: a parabola's piece is one); hit: a
 *  hit lands on t0; own: each step keeps its own animation frame; stop: the hit stop's frames, which
 *  hold the animation (a piece after the first goes on from where the stop left it) */
function relabelSteps(T: Track, t0: number, t1: number, a: string, only: Set<string>, hit = false, own = false, stop = 0) {
  T.steps = T.steps.flatMap((s): Step[] => {
    const b = s.at + s.n;
    if (b <= t0 || s.at >= t1 || !only.has(s.a)) return [s];
    const A = s.arc ?? 0, X = (k: number) => s.x0 + ((s.x1 ?? s.x0) - s.x0) * k;
    const Y = (k: number) => (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + 4 * A * k * (1 - k);
    const piece = (u: number, v: number, lab: string, o: Partial<Step>): Step[] => {
      if (v <= u) return [];
      const k0 = (u - s.at) / s.n, k1 = (v - s.at) / s.n;
      return [{ ...s, at: u, n: v - u, a: lab, x0: X(k0), x1: X(k1), y0: Y(k0), y1: Y(k1), arc: A * (k1 - k0) ** 2, ...o }];
    };
    const u = Math.max(s.at, t0), v = Math.min(b, t1);
    // (hit: its first piece is the hit's, flashed, where the contact finds him)
    // (own: each step's animation from its own start; after a hit, what it was showing starts over,
    // as the reaction's timer sets it again)
    return [...piece(s.at, u, s.a, {}), ...piece(u, v, a, { from: undefined, e0: own ? (s.e0 ?? 0) + u - s.at : Math.max(0, u - t0 - (u > t0 ? stop : 0)), ...(hit && u === t0 ? { tint: 'hit' as const } : {}) }),
      ...piece(v, b, s.a, hit ? { from: undefined, e0: 0 } : {})];
  });
}

/** a track's steps of the kinds `only` still from f to h, where they are on f, and from there on to
 *  where they were going (a stop's hold that a hit ends: the measured run's line counts the frozen
 *  frames, so the motion it puts before the hit plays after it) */
function stillUntil(T: Track, f: number, h: number, only: Set<string>) {
  T.steps = T.steps.flatMap((s): Step[] => {
    const b = s.at + s.n;
    if (b <= f || s.at >= h || !only.has(s.a)) return [s];
    const A = s.arc ?? 0, X = (k: number) => s.x0 + ((s.x1 ?? s.x0) - s.x0) * k;
    const Y = (k: number) => (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + 4 * A * k * (1 - k);
    const u = Math.max(s.at, f), v = Math.min(b, h), ku = (u - s.at) / s.n, x = X(ku), y = Y(ku);
    const out: Step[] = [];
    if (u > s.at) out.push({ ...s, n: u - s.at, x1: x, y1: y, arc: A * ku ** 2 });
    out.push({ ...s, at: u, n: v - u, x0: x, x1: x, y0: y, y1: y, arc: 0, ...(u > s.at ? { from: undefined, e0: u - s.at } : {}) });
    if (b > v) out.push({ ...s, at: v, n: b - v, x0: x, y0: y, arc: A * (1 - ku) ** 2, from: undefined, e0: v - s.at });
    return out;
  });
}

/** a launch (pl_dmg.c dm_blow_set) on a fighter's air run q, from the cell's hits on Ryu (Captain
 *  launched by the same hits goes alike): standing, his hit animation for the strength
 *  (dm_char_set: a heavy's 13/2) for LAUNCH_STAND frames after the hit stop; in a hit's stun, the air
 *  one (dm_air_char_set: a heavy's 13/12, Psylocke's blade 13/10) for LAUNCH_AIR; then the flight's
 *  (dm_07: 13/17; a snapback on the point, dm_snap: 13/34, on through the run). A hit in the air (a
 *  juggle) is the air one again, from its frame. Psylocke's blade from the ground (dm_spark) keeps the
 *  ground's hit animation (dm_char_set) until he leaves the ground. Not one in a stop's hold, and a stop it reaches ends
 *  it there: the run's line counts the frozen frames, so a piece starting in the hold would start
 *  off his held place (holdStops holds what is showing). */
function launches(T: Track, q: { f: number; n: number }, c: SecondCell, only: Set<string>, snapped: boolean) {
  const hits = c.hits ?? [];
  const h0 = [...hits].reverse().find(([t]) => t <= q.f);
  // (one in the hold after it, the defender's STOP_HOLD, ends the hold there, holdActor: he is still
  // where the stop found him, and the run's motion before it plays from the hit on)
  const held = (t: number) => (c.stop ?? []).some(([f, k]) => t >= f && t < f + k);
  const inAir = hits.filter(([t]) => t > q.f && t < q.f + q.n && !held(t));
  for (const [h] of inAir) {
    const st = (c.stop ?? []).find(([f, k]) => h >= f + k && h < f + k + STOP_HOLD);
    if (st) stillUntil(T, Math.max(st[0], q.f), h, only);
  }
  // Psylocke's blade's flight (dm_spark): its first frame off the ground still the hit, then 13/16
  // up and 13/21 down (measured: meaty_lo+call psy, Ryu and Captain alike)
  if (h0?.[1] === 3) {
    relabelSteps(T, q.f, q.f + q.n, 'knockS', new Set(['knock']), false, true);
    relabelSteps(T, q.f, q.f + q.n, 'fallS', new Set(['fallK']), false, true);
    relabelSteps(T, q.f, q.f + 1, 'hitHi', new Set(['knockS']));
  }
  for (const [h, by] of h0 == null ? inAir : [h0, ...inAir]) {
    // (Psylocke's blade from the ground is dm_spark: the ground's hit animation, dm_char_set)
    if (by === 3 && h === h0?.[0]) continue;
    const stun = hits.some(([t]) => t < h);
    const e = Math.min(h + LAUNCH_STOP + (stun ? LAUNCH_AIR : LAUNCH_STAND), ...(c.stop ?? []).map(([f]) => f).filter(f => f > h));
    relabelSteps(T, h, e, !stun ? 'launchS' : by === 3 ? 'launchL' : 'launchA', only, true, false, LAUNCH_STOP);
    if (snapped && h === hits[hits.length - 1][0]) relabelSteps(T, e, q.f + q.n, 'snapFly', only);
  }
}

function holdActor(a: Actor, s: number, n: number): Actor {
  const segs = a.segs, k0 = segs.reduce((j, q, i) => q.at <= s ? i : j, -1);
  if (k0 < 0) return a;
  const after = segs.slice(k0 + 1), hit = after.find(q => q.tint === 'hit');
  let E = s + n + (a.team === 1 ? 0 : STOP_HOLD);
  if (hit && hit.at >= s + n && hit.at < E) E = hit.at;
  const L = E - s, q = segs[k0], at = segPlace(q, s), p = poseAt(a, s);
  // the dots added a frame (a hit's shake and slide, the push apart) hold too, and go on from there:
  // what they gained in the hold is taken off after it
  const hold = (d?: number[]) => {
    if (!d) return d;
    const at = (t: number) => d[Math.max(0, Math.min(t, d.length - 1))], gain = at(E) - at(s);
    return d.map((v, t) => t <= s ? v : t < E ? at(s) : v - gain);
  };
  a = { ...a, dx: hold(a.dx), dy: hold(a.dy) };
  const natural = q.n - at.el;                         // its frames of motion still to play
  const rest = (k: number) => ({ arc: q.arc ? q.arc * (1 - k) ** 2 : undefined });
  const tint = q.tintN != null ? (q.tintN - at.el > 0 ? { tint: q.tint, tintN: q.tintN - at.el } : { tint: undefined, tintN: undefined }) : {};
  const held = (m: number, x1: number | undefined, y1: number | undefined, arc: number | undefined, fzs: [number, number, boolean][]): Seg =>
    ({ ...q, ...tint, at: s, n: Math.max(1, m), from: undefined, e0: p?.e ?? q.e0, x0: at.x, x1, y0: at.y, y1, arc, fz: [[s, L, false], ...fzs] });
  // a segment starting inside the hold is the plan's (a run's can't: the trace counts the frozen
  // frames, and a hit on it starts the hold's end): from here it plays as the plan's, all later
  if (a.assist || after.some(z => z.at > s && z.at < E && z.tint !== 'hit')) {
    // the rest of what it was doing, then the plan's next steps, all L frames later; a hit on it
    // (measured) and what follows the hit keep their frames
    const later = (z: Seg) => !hit || z.at < hit.at;
    const fzs = (q.fz ?? []).filter(z => z[0] >= s).map(z => [z[0] + L, z[1], z[2]] as [number, number, boolean]);
    const B = held(natural, q.x1, q.y1, rest(at.k).arc, fzs);
    const moved = after.filter(later).map(z => ({ ...z, at: z.at + L, fz: z.fz?.map(f => [f[0] + L, f[1], f[2]] as [number, number, boolean]) }))
      .filter(z => !hit || z.at < hit.at);
    return { ...a, segs: [...segs.slice(0, k0 + 1), B, ...moved, ...after.filter(z => !later(z))].sort((u, v) => u.at - v.at) };
  }
  // a point: a measured run counts the stop's frames, so its motion and animation play out in the
  // frames before and after the hold, reaching its measured place on its last frame
  // (a hit stop it is in is held too: its rest plays after the hold)
  type Fz = [number, number, boolean];
  const fz: Fz[] = (q.fz ?? []).flatMap(([f, k, att]): Fz[] => f < s && f + k > s ? [[f, s - f, att], [E, f + k - s, att]] : [[f, k, att]]);
  const B: Seg = { ...q, n: Math.max(1, s - q.at + Math.max(0, q.at + q.n - E)), fz: [...fz, [s, L, false] as Fz].sort((u, v) => u[0] - v[0]) };
  return { ...a, segs: [...segs.slice(0, k0), B, ...after] };
}

/** a step's scene with its cell's measured stops (SecondCell.stop) held (holdActor), the stage and
 *  Ryu's side dim through them (Scene.dim), and the hyper combo's background (SecondCell.bg) as
 *  Scene.bg. off: the scene frame of the cell's frame 0 (the lead less 1) */
export function holdStops<T extends Scene>(S: T, c: SecondCell, off: number): T {
  const stops = (c.stop ?? []).map(([f, n]) => [f + off, n] as const);
  const bg = (c.bg ?? []).map(([f, n]) => ({ at: f + off, n }));
  if (!stops.length && !bg.length) return S;
  let actors = S.actors;
  for (const [s, n] of stops) actors = actors.map(a => holdActor(a, s, n));
  return { ...S, actors, dim: [...(S.dim ?? []), ...stops.map(([at, n]) => ({ at, n, team: 0 as const }))], ...(bg.length ? { bg } : {}) };
}

export function secondScene(D: SecondData, st: string, m: string, r: string, L: Loaded, d0?: string, tr = false,
  S1?: (Scene & { free: number }) | null): (Scene & { free: number; rows: Row[]; start?: number }) | null {
  const S = D.states[st], c = S?.cells[m]?.[r];
  if (!S || !c) return null;
  const o = secondPlan(S, m, r, c, L, d0, tr);
  if (!o) return null;
  const p = o.plan, rows: Row[] = [{ label: 'Ryu', spans: p.ryu.spans }, { label: 'Magneto', spans: p.mag.spans }];
  if (p.cap) rows.push({ label: 'Captain Commando', spans: p.cap.spans });
  if (p.psy) rows.push({ label: 'Psylocke', spans: p.psy.spans });
  // the step as the simulation plays it (secondsim.ts: the game's contact rules, measured motion,
  // push boxes): the explorer shows what the videos show. The first level plays on to the frame
  // before the step's first input (the game plays the first level's cell until then); the step
  // starts on its decision frame, where the explorer's first level (S1) ends
  const S2 = secondSim(D, st, m, r, L, d0, tr);
  return S2 ? { ...S2, rows, start: S1 ? S1.total - 1 : S2.joined } : null;
}


/** d0: the explorer cell's own first decision (several cells share a state: ← guard and ↖ against
 *  the s.LP, → guard and ↗ against the cross-up); the scene opens with that cell's first step */
export function secondPlan(S: SecondState, m: string, r: string, c: SecondCell, L: Loaded | null, d0?: string, tr = false): Out | null {
  const a = ATTACKS.find(x => x.id === S.a), dd = DEFENCES.find(x => x.id === (d0 ?? S.d));
  if (!a || !dd) return null;
  if (JUMPS.has(S.d) && S.kind !== 'hit') return jumpPlan(S, m, r, c, L);
  const F = L?.moves ?? fallbackMoves(), MV = movesOf(L);
  // the first step's contact's hit stop: its record's (the same on hit and on guard, pl_dmg.c), or a
  // throw's grab freeze (the thrower's catch set-up, hitsim.ts)
  const HIT_STOP = S.a.startsWith('thr') ? GRAB_STOP : F[GUARDED[S.a] ?? 'magCrLK']?.rec?.hitstop ?? GRAB_STOP;
  // the first step: the explorer's own cell (after a block no special is in it, so True Reversals
  // changes nothing; after a hit it can: the buffered Shoryuken is what was hit)
  const first = resolve(a, dd, S.kind === 'hit' ? { tr, F, call: !!S.call } : { tr: false, F }).plan;
  const R = first.ryu, M = first.mag;
  const sparks: Spark[] = first.sparks.filter(s => s.at <= S.contact);
  const labels: Plan['labels'] = [];
  const hit = S.kind === 'hit';
  const rf = S.free.ryu, mf = S.free.magneto, ground = hit ? CHAIN_H.has(S.a) : GROUND.has(S.a);
  const rx0 = R.pos(S.contact).x;
  const say = (at: number, n: number, text: string) => labels.push({ at, n, text });
  say(-16, 17, `Step 1: Magneto's ${LIGHT[S.a]}, timed for frame 1.`);
  say(1, 10, hit ? `Frame 1: the ${LIGHT[S.a]} hits Ryu.` : `Frame 1: Ryu blocks the ${LIGHT[S.a]}.`);

  /* ---------- Magneto ---------- */
  const atks: Atk[] = [];
  const A = (at: number, x: keyof typeof ATK, chained?: boolean): Atk => ({ at, ...ATK[x], chained });
  // the normals the run logged (attack numbers, ATCK_NO): the scene plays them on those frames
  const logged = (c.moves?.mag ?? []).filter(([, act]) => act === 20).map(([f, , n]) => NORMAL[n] ? A(f, NORMAL[n]) : null);
  if ((m === 'capmk' || m === 'caphp' || m === 'psy' || m === 'pfu' || (m in ATK && !PARTS.includes(m))) && logged.length && logged.every(Boolean))
    logged.forEach((k, j) => atks.push({ ...k!, chained: j > 0 || ground }));
  else if (m === 'capmk' || m === 'caphp') {
    // pressed as Captain lands: a cr.HP; the cr.MK chained to the light if Magneto is still in it
    // (after the meaty cr.LK), else a cr.LK as Captain can be hit, the cr.MK chained to it
    const f0 = Math.max(mf, CAP_HIT_AT);
    if (m === 'caphp') atks.push(A(f0, 'crhp'));
    else if (mf >= f0) atks.push(A(f0, 'crmk', true));
    else atks.push(A(CAP_LK_AT, 'crlk'), A(CAP_LK_AT + START.medium, 'crmk', true));
  } else if (m in ATK && !PARTS.includes(m)) {
    if (ground) atks.push(A(START.chain, m as keyof typeof ATK, true));
    else if (m === 'crmk' || m === 'smk') {
      // after a tri-jump: the light from his first frame on the ground, the medium chained to it
      const l = mf + START.light;
      atks.push(A(l, m === 'crmk' ? 'crlk' : 'slk'), A(l + START.medium, m, true));
    } else atks.push(A(mf + START.heavy, m as keyof typeof ATK));
  }
  const optAt = atks[0]?.at ?? mf;
  // the first step's light ends here: a follow-up the first step's own scene gives him after it
  // (after the s.LP, the chained cr.MK) is not this step's
  const follow = M.steps.find(q => q.at > S.contact && FOLLOW_UPS.has(q.a))?.at ?? Infinity;
  const cut = Math.max(S.contact + 1, Math.min(optAt, mf, follow));
  const mp = M.cut(cut);
  const side: 1 | -1 = mp.x >= rx0 ? 1 : -1, toward = (-side) as 1 | -1;   // Magneto's side of Ryu; his face
  let xm = mp.x;
  // the light's end: he stands (or crouches, after a low) until his option starts
  if (cut < optAt) M.put(cut, optAt - cut, 'stand', xm, { face: toward });
  /** an attack of his is out (start-up or active): Ryu guards, if he holds back */
  const outs: [number, number][] = [];
  /** the assist's attack out (Psylocke's blade): it counts for his guard as Magneto's own do
   *  (em_atck_out_ck looks at every work on Magneto's side), and Magneto's replay keeps it */
  const helpOuts: [number, number][] = [];
  /** no closer to Ryu than gap dots (the bodies push each other apart) */
  const near = (x: number, gap = 34) => side > 0 ? Math.max(x, rx0 + gap) : Math.min(x, rx0 - gap);
  const opt = labelsOf(m);
  if (atks.length) {
    atks.forEach((k, j) => {
      const mv = MV[k.k], last = j === atks.length - 1;
      let n = mv.total;
      if (k.a === 'crHK') n = Math.max(mv.startup + 6, (c.free?.magneto ?? k.at + 59) - 23 - k.at);
      else if (last && c.free?.magneto && c.free.magneto > k.at + mv.total && c.free.magneto < k.at + mv.total + 20) n = c.free.magneto - k.at;
      if (!last) n = atks[j + 1].at - k.at;
      if (k.a === 'crHK') {
        // the cr.HK slides in from its first active frame (s_pl2c.c kick_move: 5 dots a frame, 0.125
        // slower each frame until it stops, 40 frames: CR_HK_SLIDE dots), up to Ryu's body
        const x1 = near(xm + toward * CR_HK_SLIDE, 56);
        M.put(k.at, n, k.a, xm, { x1, face: toward }).put(k.at + n, 23, 'crHKEnd', x1, { face: toward });
        xm = x1; n += 23;
      } else M.put(k.at, n, k.a, xm, { face: toward });
      M.span(k.at, k.at + mv.startup - 1, 'su', `${k.name}: start-up`).span(k.at + mv.startup - 1, k.at + mv.startup - 1 + mv.active, 'ac', `${k.name}: active`);
      outs.push([k.at, k.at + mv.startup - 1 + mv.active]);
      if (last) M.put(k.at + n, 120, 'crouch', xm, { face: toward });
    });
    say(optAt, 14, `Frame ${optAt}: ${CALL_ANSWERS.has(m) ? `Magneto's ${atks[0].name}, at Captain Commando as he lands.`
      : ground ? `Magneto chains his ${atks[0].name} to the ${LIGHT[S.a]}.` : `Magneto, back on the ground, does his ${atks[0].name}.`}`);
    if (atks.length > 1) say(atks[1].at, 12, `Frame ${atks[1].at}: the ${atks[1].name}, chained to it.`);
  } else if (m === 'shock') {
    // ↓↘→ + LP+HP: it cancels the light; the flash on 36, then the columns
    const f0 = (S.a === 'tjx' ? Math.max(SHOCK_AT, mf) : SHOCK_AT) + MOTION;
    if (f0 > cut) M.put(cut, f0 - cut, 'stand', xm, { face: toward });
    M.cut(f0);
    const [s0, s1, s2] = [MV.magShock0, MV.magShock1, MV.magShock2];
    M.put(f0, s0.total, 'shock0', xm, { face: toward }).put(f0 + s0.total, s1.total, 'shock1', xm, { face: toward })
      .put(f0 + s0.total + s1.total, s2.total, 'shock2', xm, { face: toward }).put(f0 + s0.total + s1.total + s2.total, 60, 'stand', xm, { face: toward })
      .span(f0, SHOCK_FLASH, 'su', 'Magnetic Shockwave: start-up').span(SHOCK_FLASH, f0 + s0.total + s1.total + s2.total, 'ac', 'Magnetic Shockwave');
    outs.push([f0, f0 + s0.total + s1.total + s2.total]);
    atks.push({ at: f0, ...ATK.shockwave });
    say(f0, 14, `Frame ${f0}: Magneto's Magnetic Shockwave (↓↘→ + LP+HP), cancelling the ${LIGHT[S.a]}.`);
    say(SHOCK_FLASH, 14, `Frame ${SHOCK_FLASH}: the Shockwave's flash.`);
  } else if (m === 'snap') {
    // ↓↘→ + A1, cancelling the light (after a tri-jump, as he lands)
    const f0 = (ground ? S.contact : mf) + MOTION, mv = MV.magSnap;
    if (f0 > cut) M.put(cut, f0 - cut, 'stand', xm, { face: toward });
    M.cut(f0);
    M.move(f0, mv, 'snap', xm, 'snapback', { face: toward }).put(f0 + mv.total, 120, 'stand', xm, { face: toward });
    outs.push([f0, f0 + mv.startup - 1 + mv.active]);
    atks.push({ at: f0, ...ATK.snapback });
    say(f0, 14, `Frame ${f0}: Magneto's snapback (↓↘→ + A1), cancelling the ${LIGHT[S.a]}.`);
  } else if (m === 'throw') {
    // walks in (→ tracked toward Ryu) from his free frame at walk_spd_tbl's pace, →+HP on THROW_AT
    const tp = (ground ? mf : rf) + THROW_AT[S.a], x1 = near(xm + toward * walkPace(MAGNETO, 'f') * (tp - mf));
    M.put(mf, tp - mf, 'walkF', xm, { x1, face: toward }).span(mf, tp, 'wk', 'walks in');
    xm = x1;
    if (c.k === 'thrR') M.put(c.at!, 72, 'throw', xm, { face: toward });
    else {
      // no one to throw: →+HP is his s.HP
      const mv = MV.magSHP;
      M.move(tp, mv, 'sHP', xm, 'the throw finds no one: s.HP', { face: toward }).put(tp + mv.total, 120, 'crouch', xm, { face: toward });
      outs.push([tp, tp + mv.startup - 1 + mv.active]);
      atks.push({ at: tp, ...ATK.shpThrow });
    }
    say(mf, 14, `Frame ${mf}: ${opt}`);
  } else if (m === 'shimmy') {
    // walks with ← held (not tracked: after the cross-up that is toward Ryu) while Ryu can't act,
    // then holds ↙ from Ryu's free frame: a crouching guard (no attack: his answer is the next step's)
    const stop = Math.max(mf, rf + SHIMMY_PAST), dir = ((hit ? BEHIND.has(S.a) : S.a === 'tjx') ? toward : side) as 1 | -1;
    // (walk_spd_tbl: forward or back by which way he faces)
    const v = walkPace(MAGNETO, dir === toward ? 'f' : 'b');
    const x1 = dir === toward ? near(xm + dir * v * (stop - mf)) : xm + dir * v * (stop - mf);
    M.put(mf, stop - mf, dir === toward ? 'walkF' : 'walkB', xm, { x1, face: toward }).span(mf, stop, 'wk', dir === toward ? 'walks (← held, toward Ryu now)' : 'walks back');
    xm = x1;
    M.put(stop, 120, 'crouch', xm, { face: toward });
    say(mf, Math.max(12, stop - mf), `Frame ${mf}: ${opt}`);
  } else if (m === 'tj') {
    // super jump (↓ ↑), the air dash on TJ_DASH, j.LK on TJ_KICK (the first level's tri-jump with a
    // plain j.LK, from where he stands: TJ_SQUAT and on)
    // after a hit: from his first frame on the ground (test_wakeup_hit.py hmag)
    const j0 = hit ? (S.mland ?? mf) + (BEHIND.has(S.a) ? 12 : 0) : mf + TJ_START[S.a], mv = MV.magJLK, kAt = j0 + TJ_KICK;
    const land = j0 + TJ_LAND, rise = j0 + TJ_SQUAT + 3, top = 15.4 * TJ_RISE;
    // (the motion is the measured one: traced, measured.ts keeps it; Ryu's push box stops the dash)
    const xa = xm + toward * TJ_DASH_IN, xd = xa + toward * TJ_DASH_X * (TJ_KICK - TJ_DASH - 1), xl = xd, tr = { face: toward, traced: true };
    if (j0 > cut) M.put(cut, j0 - cut, 'stand', xm, { face: toward });
    M.put(j0, TJ_SQUAT, 'crouch', xm, { face: toward })
      .put(j0 + TJ_SQUAT, rise - j0 - TJ_SQUAT, 'sjumpUp', xm, { ...tr, y0: 0, y1: 0, e0: 1 }).span(j0 + TJ_SQUAT, j0 + TJ_DASH, 'ai', 'super jump')
      .put(rise, j0 + TJ_DASH - rise, 'sjumpUp', xm, { ...tr, y0: 0, y1: top, e0: 1 + rise - j0 - TJ_SQUAT })
      // (it moves on its frames: the j.LK's first is where its last left him)
      .put(j0 + TJ_DASH, TJ_KICK - TJ_DASH, 'airdashDF', xa, { ...tr, x1: xd + toward * TJ_DASH_X, y0: 47.7, y1: 47.7 - 6.7 * (TJ_KICK - TJ_DASH), e0: 2 }).span(j0 + TJ_DASH, kAt, 'ai', 'air dash')
      .put(kAt, 2, 'jLK', xd, { ...tr, x1: xl, y0: 21, y1: 21 - 2 * 6.3 }).put(kAt + 2, land - kAt - 2, 'jLK', xl, { ...tr, y0: 21 - 2 * 6.3, y1: 0, from: 1 })
      .put(land, TJ_LANDING, 'landJ', xl, { face: toward }).put(land + TJ_LANDING, TJ_CROUCH, 'crouchIn', xl, { face: toward, e0: 1 })
      .put(land + TJ_LANDING + TJ_CROUCH, 120, 'crouch', xl, { face: toward });
    outs.push([kAt, kAt + mv.startup - 1 + mv.active]);
    atks.push({ at: kAt, ...ATK.jlk });
    xm = xl;
    say(j0, 14, `Frame ${j0}: ${opt}`);
  }

  /* ---------- Psylocke, called with A1 (the psy row after a hit): she comes in, and her blade
     starts on the frame the run logged; then she falls, lands and leaves (engine.ts's timings) */
  let P: Track | null = null;
  if (c.psy?.attack != null) {
    // in the air to the logged frame, landed (0/0) on it, the blade from the frame after; then as
    // in the first level (engine.ts psylocke): rising to PSY_TOP, falling (1/9), landing (21/14)
    const b = F.psyBlade, at = c.psy.attack + 1, x = rx0 + side * 46;
    P = new Track(toward)
      .put(c.psy.in, at - 1 - c.psy.in, 'jumpIn', x + side * 200, { x1: x, y0: 64, y1: 0, arc: 20 }).span(c.psy.in, at - 1, 'ai', 'Psylocke comes in (A1)')
      .put(at - 1, 1, 'stand', x)
      .move(at, b, 'blade', x, 'Psy-Blade (mid)');
    // (the plan is timed: the blade's hit stops on Ryu, still in the first hit's stun or guard,
    // come into its rise, 4 frames later at its top, measured)
    const rise = PSY_RISE + 4;
    // (out while it rises: the game's guard lets go as she starts to fall)
    helpOuts.push([at, at + rise]);
    P.steps[P.steps.length - 1] = { ...P.steps[P.steps.length - 1], n: rise, y0: 0, y1: PSY_TOP };
    P.put(at + rise, PSY_DROP, 'fall', x, { y0: PSY_TOP, y1: 0 }).put(at + rise + PSY_DROP, 15, 'land', x)
      .put(at + rise + PSY_DROP + 15, 1, 'stand', x).put(at + rise + PSY_DROP + 16, 30, 'leave', x, { x1: x + side * 300, y1: 120 });
    say(c.psy.in, 12, `Frame ${c.psy.in}: Psylocke comes in (A1, ${hit ? `pressed with the ${atks[0]?.name ?? 'light'}` : `called in the ${atks[atks.length - 1]?.name ?? 'chain'}`}).`);
  }

  /* ---------- the push block: pressed in the light's block stun, it slides Magneto away from the
     second frame after the light's hit stop, by guard_back_tbl (act_guard_back: 27 frames, 212
     dots, slowing), stopped at the wall ---------- */
  const PB = guardBackFrom(S.contact, HIT_STOP);
  if (r === 'pb') slide(M, PB, side > 0 ? 190 - xm : -190 - xm);

  /* ---------- Ryu ---------- */
  const crouching = ['cg', 'mash', 'fb', 'pb'].includes(r);
  const faceR = (t: number): 1 | -1 => M.pos(t).x >= R.pos(t).x ? 1 : -1;
  const stun = crouching ? 'cguardHit' : 'guardHit';
  // the first step plays as the cell has it through the light's hit stop (10 frames, both frozen):
  // his guard is the first decision's. From then on the guard holds (act_guard_hold) follow ↓:
  // the second decision's direction keeps or changes the guard's height for the rest of the stun
  const hs = S.contact + 1 + HIT_STOP, crouch0 = dd.id === 'cg';
  if (!hit) {
    R.cut(hs);
    R.put(hs, rf - hs, stun, R.pos(hs).x, { face: faceR(hs), tint: 'guard' }).span(S.contact + 1, rf, 'gu', 'block stun');
  }
  if (!hit && crouch0 !== crouching)
    say(hs, 12, `Frame ${hs}: the hit stop over, Ryu ${crouching ? 'holds ↓: he crouches' : 'lets go of ↓: he stands'} in the guard stun.`);
  if (r === 'pb') {
    R.span(S.contact + 1, PB + GUARD_BACK.length, 'gu', 'push block');
    say(S.contact + 1, PB + 16, `Ryu presses LP+HP in the block stun: a push block, and Magneto slides away.`);
  }
  // the light is out as long as its frames carry the attack flag (cg_atck_flag & 0xE0 >= 0x80,
  // em_atck_out_ck), the block's hit stop holding it (a cr.HP: its first 35 frames), and no longer
  // than Magneto stays in it (his free frame, or his next move cancelling it). Ryu, worked first,
  // sees Magneto's last frame: his guard holds one frame more (traced: 5/3 to frame 37, 5/2 on 38)
  let lightOut: [number, number] | null = null;
  const light = M.steps.find(q => q.at <= S.contact && S.contact < q.at + q.n), lc = L?.chars[MAGNETO]?.C;
  if (light && lc && ANIM.mag[light.a]) {
    const n = flaggedFor(lc, ...ANIM.mag[light.a]);
    // (the measured runs: the first that is no longer a normal's, act 20, cancels it)
    const cancel = (c.mag ?? []).find(q => q.f > S.contact && q.act !== 20)?.f ?? Infinity;
    const next = Math.min(cancel, M.steps.find(q => q.at > light.at && q.a !== light.a)?.at ?? Infinity);
    if (n) { lightOut = [light.at, Math.min(light.at + n + (S.kind === 'hit' ? 0 : HIT_STOP), mf ?? Infinity, next) + 1]; outs.push(lightOut); }
  }
  // (a stop in an attack's start-up or active frames holds it: it is out that much longer, holdStops)
  const isOut = (t: number) => outs.some(([s, e]) => s <= t && t < e + heldIn(c, s, e)) || helpOuts.some(([s, e]) => s <= t && t < e);
  /** Magneto's attack whose active frames have begun by frame f */
  const atkAt = (f: number) => [...atks].reverse().find(k => k.at + MV[k.k].startup - 1 <= f) ?? atks[0];
  /** after a hit: Ryu's measured runs (wakeup_hit_results.py ryu_runs) from frame `from` on, each
   *  hit restarting his reaction; it stops at his first free run and returns its frame (his answer
   *  starts there), else null */
  function drawRuns(from: number): number | null {
    const runs = c.ryu ?? [], hits = c.hits ?? [];
    let x = R.pos(from).x, prev = '';
    R.cut(from);
    const hitAnim = (f: number) => {
      const h = [...hits].reverse().find(([t]) => t <= f);
      if (!h) return S.a === 'meaty' || S.a === 'late' ? 'hitLo' : 'hitHi';
      const k = h[1] === 3 ? null : atkAt(h[0]);
      return k && (k.a === 'crLK' || k.a === 'crMK') ? 'hitLo' : 'hitHi';
    };
    for (const q of runs) {
      const f1 = q.f + q.n, f0 = Math.max(q.f, from);
      if (f1 <= from) continue;
      if (q.k === 'free') return f0;
      const face = faceR(f0), dir = (-face) as 1 | -1, y = (t: number) => Math.round(q.y0 + (q.y1 - q.y0) * (t - q.f) / Math.max(1, q.n - 1));
      if (q.k === 'hit') {
        const cuts = [f0, ...hits.map(([t]) => t).filter(t => t > f0 && t < f1), f1];
        cuts.slice(0, -1).forEach((t, j) => {
          R.put(t, cuts[j + 1] - t, prev === 'air' && j === 0 ? 'floor' : hitAnim(t), x, { x1: x + dir * 4, face, tint: 'hit' });
          x += dir * 4;
        });
      } else if (q.k === 'air' && q.ys) {
        // the measured heights frame by frame: rising (knock) to the top, then falling (fallK); across,
        // the measured places where they were kept (a hold, then a flight: xs), else a short drift
        const pf = Math.max(f0, q.pf), xs = x, X = q.xs;
        const xAt = (t: number) => X ? xs + X[Math.min(t - q.f, X.length - 1)] - X[Math.max(0, f0 - q.f)] : xs + dir * 20 * (t - f0) / Math.max(1, f1 - f0);
        for (let t = f0; t < f1; t++) {
          const xt = xAt(t), yt = q.ys[t - q.f];
          R.put(t, 1, t < pf ? 'knock' : 'fallK', xt, { x1: xt, y0: yt, y1: yt, face, from: t < pf ? t - f0 : t - pf, ...(t < pf ? { tint: 'hit' as const } : {}), ...(X ? { traced: true } : {}) });
        }
        x = X ? xAt(f1 - 1) : x + dir * 20;
      } else if (q.k === 'air') {
        const pf = Math.max(f0, q.pf);
        if (pf > f0) R.put(f0, pf - f0, 'knock', x, { x1: x + dir * 10, y0: y(f0), y1: q.py, face, tint: 'hit' });
        x += dir * 10;
        R.put(pf, f1 - pf, 'fallK', x, { x1: x + dir * 10, y0: q.py, y1: q.y1, face });
        x += dir * 10;
      } else if (q.k === 'rec' && q.ys) {
        for (let t = f0; t < f1; t++) R.put(t, 1, 'airRec', x, { y0: q.ys[t - q.f], y1: q.ys[t - q.f], face, from: t - f0 });
      } else if (q.k === 'rec') R.put(f0, f1 - f0, 'airRec', x, { y0: y(f0), y1: q.y1, face });
      else R.put(f0, f1 - f0, q.k === 'down' ? 'lying' : 'getup', x, { face });
      prev = q.k;
    }
    return null;
  }
  /** after a hit: Ryu replayed from the run's trace (wakeup_hit_results.py ryu_runs) from the
   *  contact on, his state and his place on every frame; where he was free, the scene's own
   *  animation for his answer, at the traced place. Until the simulation starts a scene from a
   *  state by its rules, this is the measured replay */
  /** Magneto from the contact as his runs measured him (mag_runs): each normal, special or hyper on
   *  the frames it ran, at the traced places; a run that only changes his act in the hit stop (the
   *  move's attack number not yet changed) goes on with what he was doing. His attacks are the
   *  scene's atks too (Ryu's hit reactions, Captain Commando's hit, the names) */
  function replayMag() {
    // from the frame after the contact: up to it, the first step's own move
    const c0 = S.contact + 1, lerp1 = (q: { f: number; n: number; x0: number; x1: number; y0: number; y1: number }, t: number) => {
      const k = q.n > 1 ? (t - q.f) / (q.n - 1) : 0;
      return { x0: q.x0 + (q.x1 - q.x0) * k, y0: Math.round(q.y0 + (q.y1 - q.y0) * k) };
    };
    const runs: (NonNullable<SecondCell['mag']>[number] & { was?: number })[] = (c.mag ?? []).filter(q => q.f + q.n > c0)
      .map(q => q.f >= c0 ? q : { ...q, f: c0, n: q.f + q.n - c0, ...lerp1(q, c0), was: q.f });
    if (!runs.length) return;
    const dx = M.pos(c0).x - runs[0].x0;
    // the first step's move at the contact, which a cancel's first frames (the hit stop) carry on
    const held = M.steps.filter(s => s.at < c0).sort((u, v) => u.at - v.at).pop();
    M.cut(c0);
    atks.length = 0;
    outs.length = 0;
    let prev: { a: string; at: number } | null = held && Object.values(ATK).some(k => k.a === held.a) ? { a: held.a, at: held.at - (held.from ?? 0) } : null;
    const air = (q: { y0: number; y1: number }) => Math.max(q.y0, q.y1) > 4;
    /** a run's animation over its frames: where its heights were kept (ys), frame by frame at
     *  them, the animation going on (from: frames into it at the run's start) */
    const putRun = (q: (typeof runs)[number], a: string, o: Partial<Step>, from?: number) => {
      const ys = q.ys && q.was == null ? q.ys : undefined;
      if (!ys || ys.length !== q.n) return M.put(q.f, q.n, a, dx + q.x0, from == null ? o : { ...o, from });
      for (let i = 0; i < q.n; i++) {
        const x = dx + q.x0 + (q.x1 - q.x0) * (q.n > 1 ? i / (q.n - 1) : 0);
        M.put(q.f + i, 1, a, x, { ...o, x1: x, y0: ys[i], y1: ys[i], from: (from ?? 0) + i });
      }
      return M;
    };
    let flown = false;
    for (const q of runs) {
      const f1 = q.f + q.n, face = R.pos(q.f).x >= dx + q.x0 ? 1 : -1;
      // (the run's own motion: measured.ts keeps it)
      const o = { x1: dx + q.x1, y0: q.y0, y1: q.y1, face, traced: true, pushed: true } as const;
      const atk = q.act === 20 ? NORMAL[q.atk ?? -1] : q.act === 21 || q.act === 29 ? SPECIAL[q.atk ?? -1] : undefined;
      if (atk && q.was != null) {
        // the first step's move, going on past the contact
        const k = ATK[atk];
        M.put(q.f, q.n, k.a, dx + q.x0, { ...o, from: q.f - q.was });
        atks.push({ at: q.was, ...k });
        prev = { a: k.a, at: q.was };
        continue;
      }
      if (atk && (!prev || prev.at !== q.f)) {
        const k = ATK[atk], mv = MV[k.k];
        if (atk === 'shockwave') {
          // its three parts, by the disc's lengths, each a stop's frames later when the stop
          // (measured, holdStops) falls before its end
          const late = (t0: number, n: number) => { let e = t0 + n; for (const [f, k] of c.stop ?? []) if (f >= t0 && f < e) e += k; return e; };
          const e0 = late(q.f, MV.magShock0.total), e1 = late(e0, MV.magShock1.total), f1q = q.f + q.n;
          // each part moves its share of the run's way (the run is one stretch, x0 to x1)
          const xa = (t: number) => dx + q.x0 + (q.x1 - q.x0) * Math.min(1, Math.max(0, (t - q.f) / Math.max(1, q.n)));
          const part = (t1: number) => ({ ...o, x1: xa(t1) });
          M.put(q.f, Math.min(f1q, e0) - q.f, 'shock0', xa(q.f), part(Math.min(f1q, e0)))
            .put(e0, Math.min(f1q, e1) - e0, 'shock1', xa(e0), part(Math.min(f1q, e1)))
            .put(e1, f1q - e1, 'shock2', xa(e1), part(f1q));
        } else putRun(q, k.a, o);
        M.span(q.f, Math.min(f1, q.f + Math.max(1, mv.startup - 1)), 'su', `${k.name}: start-up`);
        if (mv.startup) M.span(q.f + mv.startup - 1, Math.min(f1, q.f + mv.startup - 1 + mv.active), 'ac', `${k.name}: active`);
        atks.push({ at: q.f, ...k, chained: q.act === 20 && atks.length > 0 });
        outs.push([q.f, q.f + mv.startup - 1 + mv.active]);
        prev = { a: k.a, at: q.f };
        continue;
      }
      if (q.act === 21 && m === 'flight' && !atk) {
        // Flight logs no attack number of its own: the normal goes on through the hit stop, then
        // the take-off (the cancel starts CANCEL_START frames after the contact, measured)
        const t0 = Math.min(f1, Math.max(q.f, S.contact + CANCEL_START));
        // (on the ground: the rise is the take-off's; held by the guard's hit stop up to the take-off,
        // measured: the normal's sprite does not change)
        if (t0 > q.f && prev) M.put(q.f, t0 - q.f, prev.a, dx + q.x0, { ...o, y1: q.y0, e0: q.f - 1 - prev.at, fz: [[q.f, t0 - q.f, false]] });
        // measured (the wake-up traces): the take-off, 26/0 (act 21), 24 frames from 11.0 dots up to
        // 114.5, slowing (an arc within 0.1 dots of it); flying (act 24), 26/2 for 6 frames from 117.5,
        // then 26/10 and its loop 26/1. While Ryu is in the air Magneto rises 4.8 dots a frame in
        // 26/2 and holds his height after it; while Ryu is on the ground he rises 4.8, 4.8, 4.31,
        // 3.78, 3.30 in 26/2, then settles towards 128 dots, each frame an eighth of the way
        const x = dx + q.x0, n = FLY_TAKEOFF;
        M.put(t0, n - 1, 'fly', x, { face: o.face, y0: 11.0, y1: 114.5, arc: 8.3 })
          .span(t0, t0 + n, 'ai', 'Flight: take-off');
        const up = (c.ryu ?? []).filter(r => r.k === 'jump' || r.k === 'air'), inAir = (t: number) => up.some(r => t >= r.f && t < r.f + r.n);
        const end = Math.min(f1 + 600, t0 + n + 600), ys: number[] = [117.5];
        for (let t = t0 + n; t < end; t++) {
          const i = t - (t0 + n), y = ys[i];
          ys.push(i < 5 ? y + (inAir(t + 1) ? 4.8 : FLY_RISE[i]) : inAir(t + 1) ? y : y + (FLY_REST - y) / 8);
        }
        // as steps: each stretch of one kind (rising, holding, settling; a rising one 2 frames at
        // most, a settling one 8) a step from its height to the next stretch's, its arc through the middle height
        for (let i = 0; i < ys.length - 1;) {
          const t = t0 + n + i, kind = (u: number) => u < 6 ? 'rise' : inAir(t0 + n + u + 1) ? 'hold' : 'settle';
          let j = i + 1;
          while (j < ys.length - 1 && kind(j) === kind(i) && (i >= 6 || j < 6) && (kind(i) === 'hold' || j - i < (i < 6 ? 2 : 8))) j++;
          const h = (i + j) / 2, m = (ys[Math.floor(h)] + ys[Math.ceil(h)]) / 2, y0 = ys[i], y1 = ys[j];
          // (26/10 from the rise on: the trace has it to the flight's end)
          M.put(t, j - i, i < 6 ? 'flyRise' : 'flyUp', x, { face: o.face, y0, y1, arc: m - (y0 + y1) / 2, from: i < 6 ? i : i - 6 });
          i = j;
        }
        say(t0, 14, `Frame ${t0}: Magneto takes off in Flight (↓↙← + LK+HK), cancelling the ${LIGHT[S.a]}.`);
        say(t0 + n, 14, `Frame ${t0 + n}: he flies, rising to ${Math.round(Math.max(...ys.slice(0, 7)))} dots.`);
        flown = true;
        prev = null;
        continue;
      }
      if (flown && q.act === 24) continue;
      if (prev && (q.act === 20 || q.act === 21 || q.act === 29)) {
        // the same move's frames on (its act changed in the hit stop, or a special's part not named)
        putRun(q, prev.a, o, q.f - prev.at);
        continue;
      }
      prev = null;
      // acts (pl_def.h): 32 hit, 18 guarding, 23 down, 24 flying, 13 and 14 a super jump's start
      // and rise (1/6), 26 an air dash (down and forward 26/7, measured; else 26/2), 4 landing (1/4),
      // 5 crouching down (3/0), 6 crouching, 10 a ground dash (2/0)
      const a = q.act === 32 ? 'hitHi' : q.act === 18 ? (air(q) ? 'fall' : 'guardHit') : q.act === 23 ? 'lying' : q.act === 24 ? 'flyUp'
        : q.act === 13 || q.act === 14 ? 'sjumpUp' : q.act === 26 ? (q.y1 < q.y0 ? 'airdashDF' : 'airdash') : q.act === 4 ? 'landJ'
        : air(q) ? 'fall' : q.act === 5 ? 'crouchIn' : q.act === 6 ? 'crouch' : q.act === 10 ? 'dash' : 'stand';
      putRun(q, a, { ...o, ...(a === 'hitHi' ? { tint: 'hit' as const } : a === 'guardHit' ? { tint: 'guard' as const } : {}) });
    }
    const z = runs[runs.length - 1];
    M.put(z.f + z.n, 120, 'stand', dx + z.x1, { face: toward });
  }
  /** from: the frame his replay starts (after a block, his free frame: the guard stun is the first step's) */
  function replayRyu(from?: number) {
    const hits = c.hits ?? [];
    const runs = from == null ? c.ryu ?? [] : (c.ryu ?? []).filter(q => q.f + q.n > from).map(q => {
      if (q.f >= from) return q;
      const k = q.n > 1 ? (from - q.f) / (q.n - 1) : 0;
      return { ...q, f: from, n: q.f + q.n - from, x0: q.x0 + (q.x1 - q.x0) * k, y0: Math.round(q.y0 + (q.y1 - q.y0) * k) };
    });
    if (!runs.length) return;
    // the scene's own steps as they play: each until the next one starts (a later step overrides)
    const sorted = R.steps.map((s, i) => ({ s, i })).sort((u, v) => u.s.at - v.s.at || u.i - v.i).map(u => u.s);
    const snap = sorted.map((s, i) => ({ ...s, n: Math.min(s.n, (sorted.slice(i + 1).find(z => z.at > s.at)?.at ?? Infinity) - s.at) }))
      .filter((s, i) => !sorted.slice(i + 1).some(z => z.at === s.at));
    const c0 = runs[0].f, dx = R.pos(c0).x - runs[0].x0;
    const HURT = new Set(['hitLo', 'hitHi', 'hitCr', 'floor', 'knock', 'fallK', 'airRec', 'lying', 'getup', 'swept', 'held', 'tech', 'launchS', 'launchA', 'launchL', 'snapFly', 'knockS', 'fallS']);
    const AIR = new Set(['jumpB', 'jumpU', 'jHK', 'airGuardHit', 'srk', 'knock', 'fallK', 'airRec']);
    const hitAnim = (f: number) => {
      const h = [...hits].reverse().find(([t]) => t <= f);
      if (!h) return S.a === 'meaty' || S.a === 'late' ? 'hitLo' : 'hitHi';
      const k = h[1] === 3 ? null : atkAt(h[0]);
      return k && (k.a === 'crLK' || k.a === 'crMK') ? 'hitLo' : 'hitHi';
    };
    R.cut(c0);
    let prev = '';
    /** where a run held back on the ground left him (the next steps go on from there) */
    let chain: number | null = null;
    const placed = new Map<object, { at: number; n: number; x1?: number }>();
    for (const q of runs) {
      // (the steps go on only from a held-back run straight before: any other run sets his place)
      if (prev !== 'free') chain = null;
      const f1 = q.f + q.n, face = faceR(q.f), at = (t: number) => (t - q.f) / Math.max(1, q.n - 1);
      // free in the air straight out of an air recovery there is no jump to be had (the recovery
      // sets sjump_flag): holding back or down-back he falls in the air guard where the recovery
      // left him (REC_FALL), and the run's way back is the guard's knock-back (measured.ts airGuard)
      const fall = q.k === 'jump' && prev === 'rec' && (r === 'ub' || r === 'sg' || r === 'cg');
      const yf = (t: number) => { const k = Math.max(0, t - q.f); return Math.max(0, q.y0 - k * REC_FALL.v - REC_FALL.g * k * (k - 1) / 2); };
      const xs = (t: number) => dx + q.x0 + (fall ? 0 : (q.x1 - q.x0) * at(Math.min(t, f1 - 1)));
      // a jump run goes up and down on the parabola through its first frame, its top and its last
      // (a jump's own gravity, pl_jump_move): its pieces drawn on it (traced: the run's own curve,
      // not the jump's measured path from a standing start)
      const top = Math.min(Math.max(q.f, q.pf), f1 - 1), u1 = top - q.f, u2 = f1 - 1 - q.f;
      const curved = q.k === 'jump' && !fall && u1 > 0 && u1 < u2 && q.py > Math.max(q.y0, q.y1);
      const qa = curved ? ((q.py - q.y0) / u1 - (q.y1 - q.y0) / u2) / (u1 - u2) : 0, qb = curved ? (q.py - q.y0) / u1 - qa * u1 : 0;
      const ys = (t: number) => fall ? yf(t) : curved ? (u => Math.max(0, q.y0 + qb * u + qa * u * u))(Math.min(t, f1 - 1) - q.f) : Math.round(q.y0 + (q.y1 - q.y0) * at(Math.min(t, f1 - 1)));
      const jarc = (u: number, v: number) => (q.k === 'jump' && !fall ? { traced: true as const, ...(curved ? { arc: -qa * (v - u) ** 2 / 4 } : {}) } : {});
      /** the guarding fall from u to v (traced: its own curve, not the jump's measured path) */
      const fallen = (u: number, v: number) => ({ y0: yf(u), y1: yf(v), arc: REC_FALL.g * (v - u) ** 2 / 8, traced: true as const });
      if (q.k === 'hit') {
        const cuts = [q.f, ...hits.map(([t]) => t).filter(t => t > q.f && t < f1), f1];
        // (the run's way, the game's pushes in it: a walk into him doesn't push him again, push.ts)
        cuts.slice(0, -1).forEach((t, j) => R.put(t, cuts[j + 1] - t, prev === 'air' && j === 0 ? 'floor' : hitAnim(t), xs(t),
          { x1: xs(cuts[j + 1]), face, tint: 'hit', pushed: true }));
      } else if (q.k === 'air' && (q.ys || q.xs) && (!q.ys || q.ys.length === q.n) && (!q.xs || q.xs.length === q.n)) {
        // where the run kept its heights or its places frame by frame (a hold in the air, then a
        // flight: a snapback's launch of Ryu already in the air), each frame at them: rising (knock)
        // to the top, then falling (fallK)
        const pf = Math.min(Math.max(q.f, q.pf), f1 - 1);
        for (let t = q.f; t < f1; t++) {
          const i = t - q.f, x = q.xs ? dx + q.x0 + q.xs[i] - q.xs[0] : xs(t), y = q.ys ? q.ys[i] : ys(t);
          R.put(t, 1, t < pf ? 'knock' : 'fallK', x, { x1: x, y0: y, y1: y, face, from: t < pf ? i : t - pf, traced: true, ...(t < pf ? { tint: 'hit' as const } : {}) });
        }
      } else if (q.k === 'air') {
        const pf = Math.min(Math.max(q.f, q.pf), f1 - 1);
        // up slowing to the top, down speeding (measured: a quarter of the height above the line at
        // the middle)
        if (pf > q.f) R.put(q.f, pf - q.f, 'knock', xs(q.f), { x1: xs(pf), y0: q.y0, y1: q.py, arc: (q.py - q.y0) / 4, face, tint: 'hit', traced: true });
        R.put(pf, f1 - pf, 'fallK', xs(pf), { x1: xs(f1), y0: q.py, y1: q.y1, arc: (q.py - q.y1) / 4, face, traced: true });
      } else if (q.k === 'rec') R.put(q.f, q.n, 'airRec', xs(q.f), { x1: xs(f1), y0: q.y0, y1: q.y1, face, traced: true });
      else if (q.k === 'down' || q.k === 'getup') R.put(q.f, q.n, q.k === 'down' ? 'lying' : 'getup', xs(q.f), { x1: xs(f1), face, traced: true });
      else {
        // free (on the ground, or off it: a jump): the scene's own answer, at the traced place
        const air = q.k === 'jump', own = snap.filter(s => s.at < f1 && s.at + s.n > q.f).sort((u, v) => u.at - v.at);
        // on the ground standing (or with nothing of his own): standing, or walking (a dot a frame or
        // more) as the run moves him, forward or back by his facing
        const still = (u: number, v: number) => {
          const d = (xs(v) - xs(u)) / Math.max(1, v - u);
          return Math.abs(d) < 1 ? 'stand' : d * face > 0 ? 'walkF' : 'walkB';
        };
        let t = q.f;
        if (!air && (r === 'sg' || r === 'cg' || r === 'mash' || r === 'pb') && own.length) {
          // holding back or down on the ground (walks, guards, crouches, jabs): each step from where
          // the last left him, at its own pace (a guard or a crouch holds his place, a block's push
          // is the contact's, hitsim.ts; the walk's pace is measured.ts's). The run's straight line
          // from its first frame to its last has those pushes in it, not where he is between them
          let x: number = chain ?? xs(q.f);
          for (const s of own) {
            const a0 = Math.max(s.at, t), b0 = Math.min(s.at + s.n, f1);
            if (b0 <= a0) continue;
            if (a0 > t) R.put(t, a0 - t, 'stand', x, { face });
            const a = HURT.has(s.a) || AIR.has(s.a) ? 'stand' : s.a, v = s.x1 != null && s.n ? (s.x1 - s.x0) / s.n : 0;
            R.put(a0, b0 - a0, a, x, { x1: x + v * (b0 - a0), face: s.face ?? face, ...(a === s.a && a0 > s.at ? { from: ((s as { from?: number }).from ?? 0) + a0 - s.at } : {}),
              ...(a === s.a && a0 === s.at && s.tint ? { tint: s.tint, tintN: s.tintN } : {}) });
            x += v * (b0 - a0);
            t = b0;
          }
          if (t < f1) R.put(t, f1 - t, 'stand', x, { face });
          chain = x;
          prev = q.k;
          continue;
        }
        chain = null;
        for (const s of own) {
          const a0 = Math.max(s.at, t), b0 = Math.min(s.at + s.n, f1);
          if (b0 <= a0) continue;
          if (a0 > t) R.put(t, a0 - t, fall ? 'airGuard' : air ? 'jumpB' : still(t, a0), xs(t), { x1: xs(a0), y0: air ? ys(t) : 0, y1: air ? ys(a0) : 0, face, ...(fall ? fallen(t, a0) : jarc(t, a0)) });
          // (a Shoryuken starts on the ground: its start-up is in a ground run, its rise in the jump after)
          // (a block the plan had in the air, on a ground run, is a block standing; one it had on the
          // ground, on a jump, is the air guard)
          const a0n = s.a === 'airGuardHit' && !air ? 'guardHit' : (s.a === 'guardHit' || s.a === 'cguardHit') && air ? 'airGuardHit' : HURT.has(s.a) || (!air && AIR.has(s.a) && s.a !== 'srk') ? (air ? 'jumpB' : 'stand') : air && !AIR.has(s.a) ? 'jumpB' : s.a;
          const a = fall && a0n !== 'airGuardHit' ? 'airGuard' : a0n;
          // a Shoryuken on through the runs after the one it starts in (its jump, its landing) is one
          // step (profile.ts landWaitOf carries it up, down and through the landing)
          const was = a === 'srk' ? placed.get(s) : undefined;
          if (was) { was.n = b0 - was.at; t = b0; continue; }
          // (a guard on the ground holds his place: the run's way back is his walk's, and a block's
          // push is the contact's, hitsim.ts)
          const holds = (a === 'guard' || a === 'guardHit' || a === 'cguardHit') && !air;
          R.put(a0, b0 - a0, a === 'stand' && !air ? still(a0, b0) : a, xs(a0), { x1: holds ? xs(a0) : xs(b0), y0: air ? ys(a0) : 0, y1: air ? ys(b0) : 0, face: s.face ?? face,
            ...(fall && a === 'airGuard' ? fallen(a0, b0) : air ? jarc(a0, b0) : {}),
            ...(a === s.a && a0 > s.at ? { from: ((s as { from?: number }).from ?? 0) + a0 - s.at } : {}),
            // (its block or hit flash where it starts: the contact finds him there)
            ...((a === s.a || a === 'guardHit' || a === 'airGuardHit') && a0 === s.at && s.tint ? { tint: s.tint, tintN: s.tintN } : {}) });
          if (a === 'srk') placed.set(s, R.steps[R.steps.length - 1]);
          t = b0;
        }
        if (t < f1) R.put(t, f1 - t, fall ? 'airGuard' : air ? 'jumpB' : still(t, f1), xs(t), { x1: xs(f1), y0: air ? ys(t) : 0, y1: air ? ys(f1) : 0, face, ...(fall ? fallen(t, f1) : jarc(t, f1)) });
      }
      prev = q.k;
    }
    // (the psy row's snapback, where her blade hit Captain too, sends Ryu off the same way)
    const snapped = SNAPPED.has(m) || (m === 'psy' && (c.mag ?? []).some(q => q.act === 29 && q.atk === 63));
    for (const q of runs.filter(q => q.k === 'air')) launches(R, q, c, HURT, snapped);
    const z = runs[runs.length - 1];
    if (snapped && z.k === 'air' && z.y1 > 0) snapOn(z, dx);
    else R.put(z.f + z.n, 120, z.k === 'down' ? 'lying' : 'stand', chain ?? dx + z.x1, { face: faceR(z.f + z.n) });
  }
  /** a snapback's flight past the trace's end (pl_dm.c dm_snap_move): on at the trace's last speed,
   *  falling SNAP_FALL a frame more, to the ground (dm_snap_fly, which sets spd.x to 10 units, 6
   *  dots, away); there 13/13 where he lands (dm_snap_down moves nothing), then 13/34 at 6 dots a
   *  frame (dm_snap_out), off the screen */
  function snapOn(z: NonNullable<SecondCell['ryu']>[number], dx: number) {
    const n = z.n, ys = (z as { ys?: number[] }).ys, xs = (z as { xs?: number[] }).xs, f1 = z.f + n;
    const vx = xs && n > 1 ? xs[n - 1] - xs[n - 2] : (z.x1 - z.x0) / Math.max(1, n - 1);
    let vy = ys && n > 2 ? (ys[n - 1] - ys[n - 3]) / 2 : (z.y1 - z.py) / Math.max(1, f1 - 1 - z.pf);
    // (its animation on from the flight's own frames: e0 counts from where 13/34 starts)
    const face = faceR(f1 - 1), fly = [...R.steps].reverse().find(s => s.a === 'snapFly' && s.at < f1);
    const e0 = (t: number) => fly ? (fly.e0 ?? 0) + t - fly.at : t - f1;
    let x = dx + z.x1, y = ys ? ys[n - 1] : z.y1, t = f1;
    for (; t < f1 + 240; t++) {
      x += vx; vy += SNAP_FALL; y += vy;
      if (y <= 0) break;
      R.put(t, 1, 'snapFly', x, { x1: x, y0: y, y1: y, face, traced: true, e0: e0(t) });
    }
    const C = L?.chars[RYU]?.C, p = C ? animAt(C, ANIM.ryu.snapDown[0], ANIM.ryu.snapDown[1]) : null;
    const down = C && p ? chain(C, p).frames.reduce((k, f) => k + dur(f), 0) : 20, v = Math.sign(vx || -1) * 10 * 3 / 5;
    R.put(t, down, 'snapDown', x, { face, traced: true });
    R.put(t + down, 120, 'snapFly', x, { x1: x + v * 120, face, traced: true });
  }
  if (hit) {
    // hit: his reaction to the light, as the run measured it, to his free frame
    drawRuns(S.contact);
    R.span(S.contact, rf, 'wk', 'hit stun');
  }
  /** Ryu's answer from his free frame f on (nothing hits him there): what ryu2() holds and presses */
  /** ← held from frame f: a walk back with nothing out (up to 60 frames, then he stands), a guard
   *  while an attack of the other side's is out */
  const holdBack = (f: number, x: number, face: 1 | -1) => {
    let t = f, xb = x;
    // straight out of a guard stun: with an attack still out the stun's guard holds (5/3) until it
    // is in (act_guard_hold), then the guard's end (5/2, six frames: traced) before the walk
    const last = R.steps[R.steps.length - 1];
    // (the light's out frames are its flag's; the others' are their start-up and active frames only,
    // and the measured runs place his guards against them)
    const lo = lightOut;
    if (last && last.a === 'guardHit' && last.at + last.n === f && lo) {
      let u = f; while (u >= lo[0] && u < lo[1]) u++;
      R.long(u - last.at).put(u, 6, 'guardEnd', xb, { face });
      t = u + 6;
    }
    while (t < f + 180) {
      if (isOut(t)) {
        let u = t; while (isOut(u) && u < f + 180) u++;
        R.put(t, u - t, 'guard', xb, { face });
        t = u;
        continue;
      }
      const next = [...outs, ...helpOuts].map(([s]) => s).filter(s => s > t).sort((p, q) => p - q)[0];
      const u = Math.min(next ?? Infinity, f + 60);
      if (u <= t) { R.put(t, 120, 'stand', xb, { face }); break; }
      const v = walkPace(RYU, 'b');
      R.put(t, u - t, 'walkB', xb, { x1: xb - face * v * (u - t), face });
      xb -= face * v * (u - t);
      t = u;
    }
  };
  const answer = (f: number, after: boolean) => {
    const x = R.pos(f).x, face = faceR(f);
    R.cut(f);
    switch (r) {
      case 'cg': case 'pb': R.put(f, 120, 'crouch', x, { face }); break;
      case 'sg': holdBack(f, x, face); break;
      case 'ub': {
        // ↖: a guard while an attack is out, else a jump back
        let j = f; while (isOut(j) && j < f + 60) j++;
        if (j > f) R.put(f, j - f, 'guard', x, { face });
        const n = MV.ryuJump.total, x1 = x - face * 80;
        R.put(j, n, 'jumpB', x, { x1, arc: 90, face }).span(j, j + n, 'ai', 'jumps back').put(j + n, 4, 'landB', x1, { face }).put(j + n + 4, 120, 'stand', x1, { face });
        break;
      }
      case 'mash': {
        R.put(f, 120, 'crouch', x, { face });
        // the jabs (and the cr.MP the magic series chains to one) the run logged, else every 16
        const logged = (c.moves?.ryu ?? []).filter(([t, a, n]) => t >= f && a === 20 && (n === 6 || n === 7));
        if (c.moves) logged.forEach(([t, , n], j) => {
          const mv = n === 7 ? MV.ryuCrMP : MV.ryuCrLP, nx = logged[j + 1]?.[0];
          R.move(t, mv, n === 7 ? 'crMP' : 'jab', x, n === 7 ? 'cr.MP' : 'cr.LP', { face });
          if (nx !== undefined && nx < t + mv.total) R.steps[R.steps.length - 1].n = nx - t;
          R.put(t + R.steps[R.steps.length - 1].n, 1, 'crouch', x, { face });
        });
        else for (let t = after ? f + 4 : START.jab; t < f + 90; t += MV.ryuCrLP.total + 1) R.move(t, MV.ryuCrLP, 'jab', x, 'cr.LP', { face }).put(t + MV.ryuCrLP.total, 1, 'crouch', x, { face });
        break;
      }
      case 'thr': {
        // ←+HP with Magneto out of reach is his s.HP (none logged: he was still guarding)
        const shp = ryuAt(c, (a, n) => a === 20 && n === 2).find(t => t >= f);
        // (after a hit, free with no s.HP logged: the ← of ←+HP held, as sg)
        if (c.moves && shp === undefined) { if (after) holdBack(f, x, face); else R.put(f, 120, 'guard', x, { face }); break; }
        const t = shp ?? (after ? f + 1 : rf);
        R.put(f, t - f, 'guard', x, { face }).move(t, MV.ryuSHP, 'sHP', x, 'the throw finds no one: s.HP', { face }).put(t + MV.ryuSHP.total, 120, 'stand', x, { face });
        break;
      }
      case 'srk': {
        // the Shoryuken the run logged; none: the motion never came out before the cell ended
        const t = c.moves ? ryuAt(c, isSrk).find(k => k >= f) : SRK_TRIES.map(k => rf + k).find(k => k >= f);
        R.put(f, 120, 'crouch', x, { face });
        if (t !== undefined) srk(t, x, face, c.k === 'hitR' && c.at! > t ? Math.min(SRK_LAND, c.at! - t - 2) : SRK_LAND);
        break;
      }
      case 'fb': {
        // the fireball the run logged; none: Ryu was still in a stun on its frames
        const t = ryuAt(c, isFire).find(k => k >= f);
        R.put(f, 120, 'crouch', x, { face });
        if (t !== undefined) fire(t, x, face, contact(t));
        break;
      }
    }
  };
  /** where the fireball made at t meets Magneto: his block, or its hit */
  const contact = (t: number) => (c.mblocks ?? []).find(b => b > t) ?? (c.k === 'hitM' && c.at! > t ? c.at! : undefined);
  /** the heavy Hadoken from t; the fireball gone at `stop` (the rest of his animation without it) */
  const fire = (t: number, x: number, face: 1 | -1, stop?: number) => {
    R.cut(t);
    // to his free frame, where the run has it before the animation's end
    const n = c.free?.ryu && c.free.ryu > t && c.free.ryu < t + MV.ryuFireH.total ? c.free.ryu - t : MV.ryuFireH.total;
    if (stop !== undefined && stop < t + n) {
      R.put(t, stop - t, 'fireH', x, { face }).span(t, stop, 're', 'heavy Hadoken: the fireball flies')
        .put(stop, t + n - stop, 'fireH', x, { face, from: frameAt(L?.chars[RYU]?.C, ANIM.ryu.fireH[0], ANIM.ryu.fireH[1], stop - t) }).span(stop, t + n, 're', 'heavy Hadoken: recovery');
    } else R.move(t, MV.ryuFireH, 'fireH', x, 'heavy Hadoken', { face });
    R.put(t + n, 120, 'stand', x, { face });
    say(t, 14, `Frame ${t}: Ryu throws a heavy Hadoken.`);
  };
  const srk = (t: number, x: number, face: 1 | -1, n = SRK_LAND) => {
    R.cut(t);
    // (its rise, wait for the ground and landing: profile.ts landWaitOf)
    R.move(t, MV.ryuSrk, 'srk', x, 'Shoryuken', { tint: 'inv', tintN: MV.ryuSrk.inv ?? 13, face }).long(n);
    R.put(t + n, 120, 'crouch', x + face * SRK_X, { face });
  };

  // Magneto's contacts on Ryu: the blocks, then the hit (the cell's frames)
  const blocks = [...(c.blocks ?? [])];
  const hitR = c.k === 'hitR' ? c.at! : null;
  // a tri-jump light that hits: the s.MK chained to it hits too, on the frame the same choice
  // is blocked (the cell's damage counts both)
  const chainHit = hitR !== null && atks.length > 1 && atkAt(hitR) === atks[0] ? sibling(S, m, 1) : null;
  const ryuStunAfter = stunAfter(S, m);
  // his answer from his free frame; each block of the second attack stuns him again, and he
  // answers again once it is over (unless something decides the cell before)
  const ryuAct = rAction(c, r);
  if (!ryuAct) answer(rf, false);
  let free = rf;
  const ryuStop = c.k === 'hitR' || c.k === 'thrR' ? c.at! : c.k === 'tech' ? c.at! : Infinity;
  for (const b of blocks) {
    if (b >= ryuStop) break;
    const k = atkAt(b), q = R.pos(b), face = faceR(b), air = q.y > 8;
    R.cut(b);
    const end = b + ryuStunAfter;
    // in the air he guards on the way down and lands as the stun ends
    R.put(b, end - b, air ? 'airGuardHit' : stun, q.x, { face, tint: 'guard', ...(air ? { x1: q.x - face * 25, y0: q.y, y1: 0 } : {}) }).span(b, end, 'gu', 'block stun');
    sparks.push({ at: b, n: 10, x: (q.x + M.pos(b).x) / 2, y: air ? q.y + 40 : Math.min(k?.y ?? 50, crouching ? 34 : 80), kind: 'guard' });
    say(b, 14, `Frame ${b}: Ryu blocks the ${k?.name ?? 'attack'}${air ? ' in the air' : ''}.`);
    free = end;
    if (!ryuAct) answer(end, true);
  }
  if (ryuAct && free < ryuAct.at) R.put(free, 1, crouching ? 'crouch' : 'stand', R.pos(free).x, { face: faceR(free) });

  /* ---------- what decides the cell ---------- */
  const dmg = (n: number, all = false) => n ? ` (${n} damage${all ? ' in all' : ''})` : '';
  let end = Math.max(rf, ...blocks) + 24;
  if (ryuAct) {
    // Ryu's answer is what lands (or is blocked): it starts where the cell's frame puts it
    const x = R.pos(ryuAct.at).x, face = faceR(ryuAct.at);
    R.cut(ryuAct.at);
    if (ryuAct.a === 'srk') srk(ryuAct.at, x, face, c.k === 'hitR' ? Math.min(SRK_LAND, c.at! - ryuAct.at - 2) : SRK_LAND);
    else if (ryuAct.a === 'fireH') fire(ryuAct.at, x, face, contact(ryuAct.at));
    else if (ryuAct.a === 'throw') R.put(ryuAct.at, 52, 'throw', x, { face }).span(ryuAct.at, ryuAct.at + 1, 'ac', 'throw').put(ryuAct.at + 52, 120, 'stand', x, { face });
    else {
      const mv = ryuAct.a === 'jab' ? MV.ryuCrLP : MV.ryuSHP, n = c.free?.ryu && c.free.ryu > ryuAct.at + mv.total ? c.free.ryu - ryuAct.at : mv.total;
      R.move(ryuAct.at, mv, ryuAct.a, x, ryuAct.a === 'jab' ? 'cr.LP' : 's.HP', { face });
      R.steps[R.steps.length - 1].n = n;
      R.put(ryuAct.at + n, 120, ryuAct.a === 'jab' ? 'crouch' : 'stand', x, { face });
    }
  }
  switch (c.k) {
    case 'hitR': {
      if (hit) {
        // after a hit: Ryu as measured from the follow-up's first hit, and each hit's spark and words
        const f = drawRuns(c.at!), last = (c.ryu ?? []).reduce((e, q) => q.k === 'free' && q.f >= c.at! ? e : Math.max(e, q.f + q.n), c.at!);
        // (free, he holds his answer: ← walks back and guards once an attack is out, the assist's too)
        if (f != null) answer(f, true);
        // a block once he is free (the blade, after the combo): its stun, then his answer again
        for (const t of f != null ? blocks.filter(t => t >= f) : []) {
          const blade = !!P && helpOuts.some(([s0, e0]) => s0 <= t && t < e0), k = atkAt(t), q = R.pos(t), face = faceR(t);
          const low = r === 'cg' || r === 'pb', end = t + ryuStunAfter;
          R.cut(t);
          R.put(t, end - t, low ? 'cguardHit' : 'guardHit', q.x, { face, tint: 'guard' }).span(t, end, 'gu', 'block stun');
          sparks.push({ at: t, n: 10, x: (q.x + (blade ? P!.pos(t).x : M.pos(t).x)) / 2, y: blade ? 60 : Math.min(k?.y ?? 50, low ? 34 : 80), kind: 'guard' });
          say(t, 14, `Frame ${t}: Ryu blocks the ${blade ? 'Psy-Blade' : k?.name ?? 'attack'}.`);
          answer(end, true);
        }
        R.span(c.at!, f ?? last, 'wk', c.combo ? 'combo' : 'hit');
        for (const [t, by, n] of c.hits ?? []) {
          const who = by === 3 ? 'Psylocke\'s Psy-Blade' : by === 2 ? 'Captain Commando\'s Corridor' : `Magneto's ${atkAt(t)?.name ?? 'attack'}`;
          sparks.push({ at: t, n: 12, x: (R.pos(t).x + (by === 3 && P ? P.pos(t).x : M.pos(t).x)) / 2, y: by === 3 ? 60 : atkAt(t)?.y ?? 50, kind: 'hit' });
          say(t, 14, `Frame ${t}: ${who} hits${c.combo && c.combo_all ? ', in the combo' : ''} (${n} damage).`);
        }
        end = Math.max(end, Math.min(last, 120));
        break;
      }
      const at = c.at!, k = atkAt(at), p = R.cut(at), face = faceR(at), dir = (-face) as 1 | -1;
      const fr = c.free?.ryu ?? null;
      if (k?.a === 'crHK') {
        R.put(at, 14, 'swept', p.x, { x1: p.x + dir * 20, face, tint: 'hit' }).put(at + 14, 10, 'floor', p.x + dir * 20, { face });
        const up = fr ? fr - 30 : at + 50;
        R.put(at + 24, Math.max(1, up - at - 24), 'lying', p.x + dir * 20, { face }).put(Math.max(at + 25, up), 30, 'getup', p.x + dir * 20, { face }).put(Math.max(at + 55, up + 30), 60, 'stand', p.x + dir * 20, { face });
        end = Math.max(end, fr ?? at + 60);
      } else {
        const low = k?.a === 'crMK' || k?.a === 'crLK';
        const anim = low ? 'hitLo' : crouching ? 'hitCr' : 'hitHi', n = chainHit ? chainHit - at : fr ? Math.max(11, fr - at) : 20;
        R.put(at, n, anim, p.x, { x1: p.x + dir * 10, face, tint: 'hit' });
        if (chainHit) {
          R.put(chainHit, fr ? Math.max(11, fr - chainHit) : 20, 'hitHi', p.x + dir * 10, { x1: p.x + dir * 22, face, tint: 'hit' });
          sparks.push({ at: chainHit, n: 12, x: (p.x + M.pos(chainHit).x) / 2, y: ATK.smk.y, kind: 'hit' });
        }
        const back = chainHit ? 22 : 10, rec = fr ?? at + n;
        R.put(Math.max(rec, (chainHit ?? at) + 11), 120, crouching ? 'crouch' : 'stand', p.x + dir * back, { face });
        end = Math.max(end, rec + 10);
      }
      R.span(at, fr ?? at + 24, 'wk', 'hit');
      sparks.push({ at, n: 12, x: (p.x + M.pos(at).x) / 2, y: k?.y ?? 50, kind: 'hit' });
      const name = k?.name ?? 'attack';
      say(at, 30, chainHit
        ? `Frame ${at}: the ${name} hits; the s.MK chained to it hits on frame ${chainHit}${dmg(c.dmg.ryu, true)}.`
        : `Frame ${at}: Magneto's ${name} hits${dmg(c.dmg.ryu)}.`);
      break;
    }
    case 'thrR': {
      const at = c.at!, p = R.cut(at), face = faceR(at), dir = (-face) as 1 | -1;
      R.put(at, 10, 'held', p.x, { face, tint: 'hit' }).span(at, at + 10, 'wk', 'grabbed: the thrower freezes 10 frames');
      if (c.dmg.ryu > 0 || c.free?.ryu == null) {
        R.put(at + 10, 14, 'held', p.x, { x1: p.x + dir * 10, y1: 20, face }).knock(at + 24, { x: p.x + dir * 10, y: 20 }, dir, face, { h: 40, d: 80 }).span(at + 10, at + 60, 'wk', 'thrown');
        say(at, 40, `Frame ${at}: Magneto throws Ryu${dmg(c.dmg.ryu)}.`);
        end = Math.max(end, at + 60);
      } else {
        // the throw does no damage, and both are free soon after: Ryu's HP mash (← held) broke it
        const t = at + 12, mx = M.pos(at).x;
        M.cut(t);
        R.put(at + 10, 2, 'held', p.x, { face }).put(t, c.free.ryu - t, 'tech', p.x, { x1: p.x + dir * 50, face }).put(c.free.ryu, 60, 'stand', p.x + dir * 50, { face });
        M.put(t, (c.free.magneto ?? t + 26) - t, 'tech', mx, { x1: mx - dir * 50, face: toward }).put(c.free.magneto ?? t + 26, 60, 'stand', mx - dir * 50, { face: toward });
        sparks.push({ at: t, n: 12, x: (p.x + mx) / 2, y: 60, kind: 'tech' });
        say(at, 24, `Frame ${at}: Magneto grabs Ryu, but it does no damage: Ryu's ← HP mash breaks it.`);
        end = Math.max(end, c.free.ryu + 10);
      }
      break;
    }
    case 'hitM': {
      if (corridorHits(c)) break;           // drawn with Captain Commando, below
      const at = c.at!, q = M.cut(at), dirM = side;
      const by = ryuAct?.a ?? 'jab';
      if (by === 'jab') {
        M.put(at, 11, q.y > 8 ? 'knock' : 'hitHi', q.x, { x1: q.x + dirM * 16, y0: q.y, y1: 0, face: toward, tint: 'hit' });
        // more than a jab's damage: the cr.MP chained to the jab hits too (LP pressed again)
        const chain = c.dmg.magneto > 4 && by === 'jab' ? ryuAct!.at + 14 : null;
        if (chain) {
          const x = R.pos(chain).x, face = faceR(chain), mv = MV.ryuCrMP, h = chain + mv.startup - 1;
          R.cut(chain); R.move(chain, mv, 'crMP', x, 'cr.MP, chained', { face }).put(chain + mv.total, 120, 'crouch', x, { face });
          M.put(h, 14, 'hitHi', q.x + dirM * 16, { x1: q.x + dirM * 30, face: toward, tint: 'hit' });
          sparks.push({ at: h, n: 12, x: (R.pos(h).x + q.x + dirM * 16) / 2, y: 40, kind: 'hit' });
        }
        M.put(Math.max(at + 11, (chain ?? 0) + 20), 120, 'stand', q.x + dirM * (chain ? 30 : 16), { face: toward });
        say(at, 30, `Frame ${at}: Ryu's jab hits Magneto${chain ? '; the cr.MP chained to it hits too' : ''}${dmg(c.dmg.magneto, !!chain)}.`);
      } else if (by === 'fireH') {
        if (q.y > 8) M.knock(at, q, dirM, toward, { h: 30, d: 50 });
        else M.put(at, 20, 'hitHi', q.x, { x1: q.x + dirM * 20, face: toward, tint: 'hit' }).put(at + 20, 120, 'stand', q.x + dirM * 20, { face: toward });
        say(at, 30, `Frame ${at}: Ryu's fireball hits Magneto${dmg(c.dmg.magneto)}.`);
      } else {
        M.knock(at, q, dirM, toward, { h: by === 'srk' ? 70 : 30, d: 60 });
        say(at, 30, `Frame ${at}: Ryu's ${by === 'srk' ? 'Shoryuken' : 's.HP (his ←+HP finds no one to throw)'} hits Magneto${dmg(c.dmg.magneto)}.`);
      }
      M.span(at, at + 30, 'wk', 'hit');
      sparks.push({ at, n: 12, x: by === 'fireH' ? q.x - side * 20 : (R.pos(at).x + q.x) / 2, y: by === 'srk' ? Math.max(60, q.y + 40) : by === 'sHP' || by === 'fireH' ? 70 : 34, kind: 'hit' });
      end = Math.max(end, at + 36);
      break;
    }
    case 'thrM': {
      const at = c.at!, q = M.cut(at);
      M.put(at, 10, 'held', q.x, { tint: 'hit', y0: q.y, y1: 0, face: toward }).put(at + 10, 14, 'held', q.x, { x1: q.x - side * 10, y1: 30, face: toward })
        .knock(at + 24, { x: q.x - side * 10, y: 30 }, (-side) as 1 | -1, toward, { h: 40, d: 80 }).span(at, at + 60, 'wk', 'thrown');
      say(at, 40, `Frame ${at}: Ryu throws Magneto${dmg(c.dmg.magneto)}.`);
      end = Math.max(end, at + 60);
      break;
    }
    case 'mblocked': {
      if (r === 'fb') {
        // Magneto blocks the fireball, standing (crouching where he was)
        const h = c.mblocks?.[0]; if (h === undefined) break;
        const q = M.cut(h), low = M.steps[M.steps.length - 1]?.a.startsWith('c') || M.steps[M.steps.length - 1]?.a === 'crouch';
        M.put(h, Math.max(8, (c.free?.magneto ?? h + 20) - h), low ? 'cguardHit' : 'guardHit', q.x, { face: toward, tint: 'guard', y0: q.y, y1: 0 })
          .put(Math.max(h + 8, c.free?.magneto ?? h + 20), 120, low ? 'crouch' : 'stand', q.x, { face: toward });
        sparks.push({ at: h, n: 10, x: q.x - side * 20, y: 70, kind: 'guard' });
        say(h, 24, `Frame ${h}: Magneto blocks the fireball.`);
        end = Math.max(end, h + 30);
        break;
      }
      if (S.call && c.cap?.fate === 'block' && r !== 'thr') break;   // the Corridor, drawn below
      // Ryu's ←+HP finds Magneto out of reach: the s.HP, which Magneto blocks crouching
      const h = rf + MV.ryuSHP.startup - 1, q = M.cut(h);
      M.put(h, (c.free?.magneto ?? h + 20) - h, 'cguardHit', q.x, { face: toward, tint: 'guard' }).put(c.free?.magneto ?? h + 20, 120, 'crouch', q.x, { face: toward });
      sparks.push({ at: h, n: 10, x: (R.pos(h).x + q.x) / 2, y: 50, kind: 'guard' });
      say(h, 24, `Frame ${h}: Magneto blocks Ryu's s.HP (his ←+HP finds no one to throw).`);
      end = Math.max(end, h + 30);
      break;
    }
    case 'tech': {
      const at = c.at!, p = R.cut(at), t = at + 12, mx = M.pos(at).x, face = faceR(at), dir = (-face) as 1 | -1;
      M.cut(t);
      R.put(at, 12, 'held', p.x, { face }).put(t, 24, 'tech', p.x, { x1: p.x + dir * 50, face }).put(t + 24, 60, 'stand', p.x + dir * 50, { face });
      M.put(t, 26, 'tech', mx, { x1: mx - dir * 50, face: toward }).put(t + 26, 60, 'stand', mx - dir * 50, { face: toward });
      sparks.push({ at: t, n: 12, x: (p.x + mx) / 2, y: 60, kind: 'tech' });
      say(at, 30, `Frame ${at}: the throw is broken: both are knocked apart.`);
      end = Math.max(end, t + 30);
      break;
    }
    case 'hitC': break;                     // drawn with Captain Commando, below
    default:
      if (!blocks.length && !S.call) say(Math.max(rf, optAt) + 2, 24, r === 'pb' && atks.length ? `Magneto's ${atks[atks.length - 1].name} doesn't reach: nothing lands.` : 'Nothing lands.');
  }
  if (tracedMag(S, m, c)) replayMag();
  // (Ryu replayed before Captain Commando: launched with him, Captain goes where Ryu is)
  if (hit) replayRyu();
  else if (S.kind === 'cancel') replayRyu(rf);
  const C = S.call ? captain(m, c, M, rx0, side, toward, F.capCorridor, sparks, say, atks.length ? (f: number) => atkAt(f)?.name : () => undefined, (t: number) => R.pos(t)) : null;
  if (C) end = Math.max(end, C.end);
  // Captain Commando hit first: the hits on Ryu after (Psylocke's, Magneto's), each a spark of its own
  if (c.k === 'hitC') for (const [t, by, n] of c.hits ?? []) {
    if (sparks.some(s => s.at === t && s.kind === 'hit')) continue;
    sparks.push({ at: t, n: 12, x: (R.pos(t).x + (by === 3 && P ? P.pos(t).x : M.pos(t).x)) / 2, y: by === 3 ? 60 : atkAt(t)?.y ?? 50, kind: 'hit' });
    say(t, 14, `Frame ${t}: ${by === 3 ? 'Psylocke\'s Psy-Blade' : by === 2 ? 'Captain Commando\'s Corridor' : `Magneto's ${atkAt(t)?.name ?? 'attack'}`} hits Ryu (${n} damage).`);
  }
  // who is free first afterwards
  const fr = c.free?.ryu, fm = c.free?.magneto;
  if (fr != null && fm != null) {
    const at = Math.max(fr, fm);
    say(Math.min(fr, fm), at - Math.min(fr, fm) + 24, fr === fm ? `Both are free on frame ${fr}.` : `${fm < fr ? 'Magneto' : 'Ryu'} is free first: frame ${Math.min(fr, fm)}, ${fm < fr ? 'Ryu' : 'Magneto'} on ${at}.`);
    end = Math.max(end, at + 16);
  }
  // the follow-up after Psylocke's launch that combos ends the scenario: its hit, the hit stop and
  // HIT_SHOWN frames of Ryu's reaction
  const fu = psyFollows(m, c) && c.combo ? Math.max(-1, ...(c.hits ?? []).filter(([, by]) => by === 1).map(([t]) => t)) : -1;
  if (fu > 0) return { plan: { ryu: R, mag: M, psy: P, cap: C?.T ?? null, sparks, labels }, last: fu + HIT_STOP + HIT_SHOWN };
  return { plan: { ryu: R, mag: M, psy: P, cap: C?.T ?? null, sparks, labels }, last: Math.min(C || P ? 130 : 110, Math.max(end, rf + 20)) };
}

/** what Magneto's choice does as it starts, for the ones that aren't an attack */
/* ---------- the jump-outs (test_wakeup2.py JUMPS) ----------
   Ryu jumped out of the meaty cr.LK (↑ or ↗ from frame 1: the low passes under the jump's box), so
   nothing touched; Magneto is free on 14 and Ryu lands on the state's free frame. Then Magneto's
   answer to the jump (a guard, an anti-air, a low or a throw on the landing) against Ryu's in the
   air (a j.HK, the chicken guard and a Shoryuken on landing, the Shoryuken alone, a crouch guard
   on landing), played out as the cell measured it. */
const JUMPS = new Set(['nj', 'fj']);
/** test_wakeup2.py AA_SHP, AA_CRHP: the anti-air pressed this many frames from Ryu's landing */
const AA_AT: Record<string, number> = { nj: -12, fj: -12 };
/** test_wakeup2.py LAND_WALK, THR_AT: the walk in to throw starts this many frames from the landing,
 *  and →+HP comes this many after it (one frame after it, nothing is thrown: measured) */
const LAND_WALK: Record<string, number> = { nj: -12, fj: -6 }, THR_AT = 4;
/** test_wakeup2.py JHK_AT: Ryu's j.HK */
const JHK_AT = 30;
/** test_wakeup2.py SRK_LP: the landing Shoryuken's LP, 4 frames after the landing (a motion entered in
 *  the air is gone on landing, measured: the motion is on the ground from the landing frame); the
 *  chicken guard's the same, from his landing after the air guard */
const SRK_LP = 4, CHICKEN_LP = 4;

function jumpPlan(S: SecondState, m: string, r: string, c: SecondCell, L: Loaded | null): Out | null {
  const a = ATTACKS.find(x => x.id === S.a)!, dd = DEFENCES.find(x => x.id === S.d)!;
  const F = L?.moves ?? fallbackMoves(), MV = movesOf(L);
  const first = resolve(a, dd, { tr: false, F }).plan;
  const R = first.ryu, M = first.mag, sparks: Spark[] = [], labels: Plan['labels'] = [];
  const say = (at: number, n: number, text: string) => labels.push({ at, n, text });
  // Ryu lands on the state's frame; guarded in the air, the guard stun runs on and he is free later
  const land = S.free.ryu, mf = S.free.magneto, at = c.at ?? null;
  const airAt = (t: number) => R.pos(t).y > 4;
  /** Magneto faces Ryu, turning as Ryu passes over him */
  const faceM = (t: number): 1 | -1 => R.pos(t).x >= M.pos(t).x ? 1 : -1;
  say(-16, 17, 'Step 1: Magneto\'s meaty cr.LK, timed for frame 1.');
  say(1, 12, `Frame 1: Ryu jumps (${S.d === 'nj' ? '↑' : '↗'}); the low passes under the jump.`);

  /* ---------- Magneto ---------- */
  let xm = M.cut(mf).x;
  const shown: { at: number; k: K; a: string; name: string }[] = [];
  const stand = (from: number, to: number, anim = 'stand') => { for (let t = from; t < to; t += 4) M.put(t, Math.min(4, to - t), anim, xm, { face: faceM(t) }); };
  if (m === 'guard') {
    stand(mf, 140, 'guard');
    M.span(mf, 140, 'gu', 'stand guard (← held)');
    say(mf, 16, `Frame ${mf}: Magneto is free and stands guarding (a jump-in is an overhead).`);
  } else if (m === 'aashp' || m === 'aacrhp') {
    const f0 = land + AA_AT[S.d], k: K = m === 'aashp' ? 'magSHP' : 'magCrHP', name = m === 'aashp' ? 's.HP' : 'cr.HP';
    stand(mf, f0);
    M.move(f0, MV[k], m === 'aashp' ? 'sHP' : 'crHP', xm, `${name} anti-air`, { face: faceM(f0) }).put(f0 + MV[k].total, 120, 'stand', xm, { face: faceM(f0) });
    shown.push({ at: f0, k, a: m === 'aashp' ? 'sHP' : 'crHP', name });
    say(f0, 14, `Frame ${f0}: Magneto's ${name}, at Ryu coming down.`);
  } else if (m === 'landlk') {
    const f0 = land - 1;
    stand(mf, f0);
    M.move(f0, MV.magCrLK, 'crLK', xm, 'cr.LK on the landing', { face: faceM(f0) }).put(f0 + MV.magCrLK.total, 120, 'crouch', xm, { face: faceM(f0) });
    shown.push({ at: f0, k: 'magCrLK', a: 'crLK', name: 'cr.LK' });
    say(f0, 14, `Frame ${f0}: Magneto's cr.LK, active as Ryu lands.`);
  } else if (m === 'landthr') {
    const w = LAND_WALK[S.d], tp = land + THR_AT;
    stand(mf, land + w);
    const x1 = xm + faceM(land + w) * 3.5 * (tp - land - w);
    M.put(land + w, tp - land - w, 'walkF', xm, { x1, face: faceM(land + w) }).span(land + w, tp, 'wk', 'walks in');
    xm = x1;
    if (c.k === 'thrR' && at != null) M.put(at, 72, 'throw', xm, { face: faceM(at) });
    else {
      M.move(tp, MV.magSHP, 'sHP', xm, 'the throw finds no one: s.HP', { face: faceM(tp) }).put(tp + MV.magSHP.total, 120, 'stand', xm, { face: faceM(tp) });
      shown.push({ at: tp, k: 'magSHP', a: 'sHP', name: 's.HP' });
    }
    say(tp, 14, `Frame ${tp}: Magneto's →+HP, ${THR_AT} frames after Ryu lands.`);
  }

  /* ---------- Ryu ---------- */
  const xl = R.pos(land - 1).x;
  if (r === 'jhk') {
    const p = R.cut(JHK_AT), mv = MV.ryuJHK;
    R.put(JHK_AT, land - JHK_AT, 'jHK', p.x, { x1: xl, y0: p.y, y1: 0 }).span(JHK_AT, JHK_AT + mv.startup - 1, 'su', 'j.HK: start-up')
      .span(JHK_AT + mv.startup - 1, Math.min(land, JHK_AT + mv.startup - 1 + mv.active), 'ac', 'j.HK: active').put(land, 60, 'stand', xl);
    say(JHK_AT, 14, `Frame ${JHK_AT}: Ryu's j.HK on the way down.`);
  } else if (r === 'chicken') {
    R.span(5, land, 'gu', '← held in the air: an air guard');
    say(5, 14, 'Frame 5: off the ground, Ryu holds ←: anything that reaches him now is air-guarded.');
  }
  // the Shoryuken the run logged (none: the buffered motion never came out before he was hit)
  const loggedSrk = ryuAt(c, isSrk)[0];
  const srk = (r === 'chicken' || r === 'landsrk') && (!c.moves || loggedSrk !== undefined);
  const srkAt = loggedSrk ?? (c.k === 'hitM' && at != null && srk ? at - MV.ryuSrk.startup + 1 : land + (r === 'chicken' ? CHICKEN_LP : SRK_LP));
  if (srk) {
    // a Shoryuken on landing, unless Ryu is hit or thrown first
    if (!(at != null && (c.k === 'hitR' || c.k === 'thrR') && at <= srkAt)) {
      R.cut(srkAt);
      R.move(srkAt, MV.ryuSrk, 'srk', xl, 'Shoryuken on landing', { face: (-faceM(srkAt)) as 1 | -1, tint: 'inv', tintN: MV.ryuSrk.inv ?? 13 }).long(SRK_LAND)
        .put(srkAt + SRK_LAND, 40, 'stand', xl - faceM(srkAt) * SRK_X, { face: (-faceM(srkAt)) as 1 | -1 });
      say(srkAt, 14, `Frame ${srkAt}: Ryu lands and goes for the Shoryuken.`);
    }
  } else if (r === 'landcg') {
    R.cut(land); R.put(land, 80, 'cguard', xl, { face: (-faceM(land)) as 1 | -1 }).span(land, land + 40, 'gu', 'crouch guard');
    say(land, 14, `Frame ${land}: Ryu lands and crouch-guards.`);
  } else if (r === 'jnone') {
    // the bad choice: nothing held in the air or on landing
    R.cut(land); R.put(land, 80, 'stand', xl, { face: (-faceM(land)) as 1 | -1 });
    say(land, 14, `Frame ${land}: Ryu lands holding nothing, no guard.`);
  }

  /* ---------- what the cell measured ---------- */
  const mid = (t: number) => (R.pos(t).x + M.pos(t).x) / 2;
  if ((c.k === 'hitR' || c.k === 'thrR') && at != null) {
    const p = R.cut(at), dir = (-faceM(at)) as 1 | -1, face = faceM(at) > 0 ? -1 : 1;
    if (c.k === 'thrR') {
      R.put(at, 10, 'held', p.x, { tint: 'hit' }).knock(at + 10, p, dir, face as 1 | -1, { h: 40, d: 80 }).span(at, at + 40, 'wk', 'thrown');
      say(at, 30, `Frame ${at}: Magneto throws Ryu as he lands.`);
    } else {
      const by = shown.find(s => s.at <= at) ?? shown[0];
      if (airAt(at) || by?.a === 'crHP') R.knock(at, p, dir, face as 1 | -1, { h: by?.a === 'crHP' ? 110 : 30, d: 50 });
      else R.react(at, 'hitLo', p, dir, face as 1 | -1, 11);
      sparks.push({ at, n: 10, x: mid(at), y: p.y + 50, kind: 'hit' });
      say(at, 30, `Frame ${at}: Magneto's ${by?.name ?? 'attack'} hits Ryu${airAt(at) ? ' in the air' : ''} (${c.dmg.ryu} damage).`);
    }
  } else if (c.k === 'hitM' && at != null) {
    const p = M.cut(at), dir = faceM(at) > 0 ? -1 : 1;
    M.knock(at, p, dir as 1 | -1, faceM(at), { h: srk ? 110 : 30, d: 60 });
    sparks.push({ at, n: 10, x: mid(at), y: srk ? 70 : 80, kind: 'hit' });
    say(at, 30, `Frame ${at}: Ryu's ${srk ? 'Shoryuken' : 'j.HK'} hits Magneto (${c.dmg.magneto} damage).`);
  }
  for (const b of c.blocks ?? []) {
    // Ryu guards: in the air, the air guard (the jump goes on to its landing)
    const p = R.pos(b);
    if (airAt(b)) {
      // the guard stun runs on in the air: he is down (and free) on the cell's free frame
      const lb = Math.max(land, c.free?.ryu ?? land), sa = srk ? Math.max(srkAt, lb + (r === 'chicken' ? CHICKEN_LP : SRK_LP)) : lb;
      R.cut(b);
      // (the guard stun of the attack blocked, its record's: guard_char_set, act_air_guard_hold)
      const bm = [...shown].reverse().find(s => s.at <= b) ?? shown[0];
      const k = Math.min(guardStunOf((MV as Record<string, MoveData | undefined>)[bm?.k ?? 'magCrLK']?.rec), lb - b - 1);
      R.put(b, k, 'airGuardHit', p.x, { x1: p.x + (xl - p.x) * 0.4, y0: p.y, y1: p.y * 0.7, tint: 'guard' })
        .put(b + k, lb - b - k, 'airGuard', p.x + (xl - p.x) * 0.4, { x1: xl, y0: p.y * 0.7, y1: 0 }).span(b, lb, 'gu', 'air guard');
      if (srk && c.k !== 'none') R.put(lb, sa - lb, 'crouch', xl).move(sa, MV.ryuSrk, 'srk', xl, 'Shoryuken on landing', { face: (-faceM(sa)) as 1 | -1, tint: 'inv', tintN: MV.ryuSrk.inv ?? 13 }).long(SRK_LAND)
        .put(sa + SRK_LAND, 40, 'stand', xl - faceM(sa) * SRK_X);
      else R.put(lb, 60, 'stand', xl);
      say(b, 20, `Frame ${b}: Ryu guards it in the air.`);
    }
    sparks.push({ at: b, n: 10, x: mid(b), y: p.y + 50, kind: 'guard' });
  }
  for (const b of c.mblocks ?? []) {
    const p = M.pos(b);
    sparks.push({ at: b, n: 10, x: mid(b), y: 60, kind: 'guard' });
    say(b, 20, `Frame ${b}: Magneto blocks it.`);
    void p;
  }
  if (c.k === 'none' && !(c.blocks?.length) && !(c.mblocks?.length)) say(land + 2, 24, 'Nothing lands.');
  let end = Math.max(land + 20, (at ?? 0) + 40);
  const fr = c.free?.ryu, fm = c.free?.magneto;
  if (c.k !== 'hitR' && c.k !== 'thrR' && c.k !== 'hitM' && fr != null && fm != null) {
    const t = Math.max(fr, fm);
    say(Math.min(fr, fm), t - Math.min(fr, fm) + 24, fr === fm ? `Both are free on frame ${fr}: even.` : `${fm < fr ? 'Magneto' : 'Ryu'} is free first: frame ${Math.min(fr, fm)}, ${fm < fr ? 'Ryu' : 'Magneto'} on ${t}.`);
    end = Math.max(end, t + 16);
  }
  return { plan: { ryu: R, mag: M, psy: null, cap: null, sparks, labels }, last: Math.min(120, end) };
}

function labelsOf(m: string) {
  switch (m) {
    case 'throw': return 'Magneto walks in to throw.';
    case 'shimmy': return 'The shimmy: Magneto walks back with ← held while Ryu can\'t act yet, then holds ↙ from Ryu\'s free frame, a crouching guard at that range. He never attacks in it: what he does about Ryu\'s answer is the next decision.';
    case 'tj': return 'Magneto super-jumps again: air dash, j.LK.';
  }
  return '';
}

/** Ryu's answer, where it is what decides the cell: what he does and the frame it starts */
function rAction(c: SecondCell, r: string): { a: string; at: number } | null {
  const at = c.at ?? 0;
  if (corridorHits(c)) return null;
  if (c.k === 'hitM') {
    // the move the run logged last before the hit, else back from the hit by its start-up
    const last = (fs: number[]) => fs.filter(f => f <= at).pop();
    const fb = r === 'fb' ? last(ryuAt(c, isFire)) : undefined;
    if (fb !== undefined) return { a: 'fireH', at: fb };
    const srk = r === 'srk' ? last(ryuAt(c, isSrk)) : undefined, shp = r === 'thr' ? last(ryuAt(c, (a, n) => a === 20 && n === 2)) : undefined;
    const jab = last(ryuAt(c, (a, n) => a === 20 && n === 6));
    if (srk !== undefined) return { a: 'srk', at: srk };
    if (shp !== undefined) return { a: 'sHP', at: shp };
    if (r !== 'srk' && r !== 'thr' && jab !== undefined) return { a: 'jab', at: jab };
    if (r === 'srk') return { a: 'srk', at: at - DEFS.ryuSrk.t.startup + 1 };
    if (r === 'thr') return { a: 'sHP', at: at - DEFS.ryuSHP.t.startup + 1 };
    return { a: 'jab', at: at - DEFS.ryuCrLP.t.startup + 1 };
  }
  if (c.k === 'thrM') return { a: 'throw', at };
  return null;
}

/** the frames of the same choice's blocked cell in this state: its n-th block */
function sibling(S: SecondState, m: string, n: number) {
  for (const r of ['cg', 'sg', 'ub', 'mash', 'thr', 'fb', 'pb']) {
    const b = S.cells[m]?.[r];
    if (b?.k === 'blocked' && b.blocks && b.blocks.length > n) return b.blocks[n];
  }
  return null;
}

/** Ryu's stun after blocking the choice's last attack, from the same choice's blocked cells:
 *  from the last block to his free frame */
function stunAfter(S: SecondState, m: string) {
  for (const r of ['cg', 'sg', 'ub']) {
    const b = S.cells[m]?.[r];
    if (b?.k === 'blocked' && b.blocks?.length && b.free?.ryu) return b.free.ryu - b.blocks[b.blocks.length - 1];
  }
  return 24;
}

/** the push block: everything of Magneto's from frame a on moves away by guard_back_tbl's slide,
 *  up to room (the dots to the wall, signed the way he slides) */
function slide(T: Track, a: number, room: number) {
  const off = (t: number) => Math.sign(room) * Math.min(Math.abs(room), guardBackAt(t - a + 1));
  T.steps = T.steps.map(s => s.at + s.n <= a ? s : { ...s, x0: s.x0 + off(s.at), x1: (s.x1 ?? s.x0) + off(s.at + s.n) });
}

/** Ryu's assist call: Captain Commando jumps in from behind Ryu on frame 1 and lands on 23; then
 *  what his Corridor did in this cell (its measured fate), on Magneto and on him. Where he lands
 *  is drawing: with a hit or a block, the shot's reach short of where Magneto is when it lands;
 *  with a whiff, close enough to Magneto that the shot lands past him; else between them */
/** the frames a stop holds Captain Commando's side between plan frames t0 and t1 (holdActor: the
 *  stop and STOP_HOLD after it) */
function heldIn(c: SecondCell, t0: number, t1: number) {
  return (c.stop ?? []).filter(([s]) => s >= t0 && s < t1).reduce((m, [, n]) => m + n + STOP_HOLD, 0);
}
/** the plan frame Ryu's side shows at frame t, the stops held (holdActor); hit: t is a hit on it,
 *  which ends a hold early */
function planAt(c: SecondCell, t: number, hit = false) {
  let tp = t;
  for (const [s, n] of c.stop ?? []) {
    if (s >= t) continue;
    const E = hit && t >= s + n ? Math.min(s + n + STOP_HOLD, t) : s + n + STOP_HOLD;
    tp -= Math.min(t, E) - s;
  }
  return tp;
}

function captain(m: string, c: SecondCell, M: Track, rx0: number, side: 1 | -1, toward: 1 | -1, corridor: MoveData,
  sparks: Spark[], say: (at: number, n: number, text: string) => void, nameAt: (f: number) => string | undefined, ryuAt: (t: number) => { x: number; y: number }) {
  const face = side;                                  // facing Magneto
  const f = c.cap;
  const on = f && (f.fate === 'hit' || f.fate === 'block') ? M.pos(f.at!).x : null;
  const mid = (rx0 + M.pos(CAP_LAND).x) / 2, mw = f?.fate === 'whiff' ? M.pos(f.at!).x : 0;
  // a whiff: between them, unless that puts the shot on Magneto on the ground; then far enough back
  // that it falls short (over Magneto in Flight it whiffs from between them, measured)
  const up = f?.fate === 'whiff' && M.pos(f.at!).y > 40;
  const land = on !== null ? on - side * CORRIDOR_REACH
    : f?.fate === 'whiff' && !up && Math.abs(mid + side * CORRIDOR_REACH - mw) < 60 ? mw - side * (CORRIDOR_REACH + 60) : mid;
  // (measured: in the air from frame 2, 64 dots up, 78.5 at the top on 8, 7.5 on 22, landing on 23: the plan's
  // height on 22 is where measured.ts sets the measured path)
  const T = new Track(face).put(2, CAP_LAND - 2, 'jumpIn', rx0 - side * 140, { x1: land, y0: 64, y1: 0, arc: 24.5 })
    .span(1, CAP_LAND, 'ai', 'Captain Commando jumps in (A1, pressed in the get-up)');
  say(2, 20, 'Ryu called Captain Commando in the get-up: he jumps in from frame 1.');
  const dmg = (n: number) => n ? ` (${n} damage)` : '';
  const leaveAt = (t: number, x: number) => T.put(t, 30, 'leave', x, { x1: x - side * 300, y1: 120 });
  let end = CAP_LAND + 30;
  if (!f) {
    T.put(CAP_LAND, 40, 'stand', land);
    say(CAP_LAND, 30, 'What Captain Commando\'s Corridor did here isn\'t measured.');
    return { T, end };
  }
  // Magneto's side hits him: a happy birthday's snapback, the cell's own hit on him, or another move's
  // (Psylocke's happy birthday is her own hit on him: the snapback's launches him with Ryu)
  const snapHb = c.hb && c.hb.by !== 'psy' ? c.hb : undefined;
  // (hit before the snapback, Ryu hit too: he is in hit stun beside Ryu, as far from him as the
  // snapback's hit finds him, launched and held with him, and the snapback launches them together,
  // measured: the Psylocke row's happy birthdays)
  const psySnap = !!snapHb && c.cap_at != null && c.cap_at < snapHb.at && (c.hits ?? []).some(([t]) => t === c.cap_at);
  const mine = psySnap ? c.cap_at! : snapHb ? snapHb.at : c.k === 'hitC' ? c.at! : c.cap_at ?? null;
  if (f.fate === 'leave') {
    // (measured: he lands on 23 and starts to leave on 24)
    T.put(CAP_LAND, 1, 'stand', land);
    leaveAt(CAP_LAND + 1, land).span(CAP_LAND, CAP_LAND + 1, 'wk', 'Ryu is hit: Captain Commando leaves without attacking');
    say(CAP_LAND, 20, 'Captain Commando lands to find Ryu hit, and leaves without attacking.');
    if (mine !== null && mine > CAP_LAND) {
      // he can still be hit as he goes: where the plan has him on the frame the stops leave him at
      // (holdStops holds him through them), standing for the leave's first LEAVE_END frames
      const tp = planAt(c, mine, true), q = T.steps.find(z => z.a === 'leave' && z.at <= tp);
      const p0 = q && tp - q.at < LEAVE_END ? { x: q.x0, y: q.y0 ?? 0 } : T.pos(tp);
      T.cut(mine);
      const p = p0, who = nameAt(mine);
      // a happy birthday: the snapback launches him as it launches Ryu (measured: the same heights,
      // frame for frame, and the same speed back), so he goes as Ryu's run after the hit goes
      // Another hit on both that launches Ryu (Psylocke's blade) launches him alike, and he lands, lies
      // and gets up with Ryu, then hops off on the next frame (measured: meaty_lo+call psy)
      if (psySnap) {
        // frame by frame where Ryu is, cap_dx toward Magneto: on the ground in hit stun, then up
        // (knock) and down (fallK) as Ryu's air run goes, its launches (launches) as his
        const sa = snapHb!.at, run = (c.ryu ?? []).find(q => q.k === 'air' && q.f <= sa && sa < q.f + q.n);
        const f1 = run ? run.f + run.n : sa + 20, pf = run ? Math.min(Math.max(run.f, run.pf), f1 - 1) : f1;
        const dir = M.pos(mine).x >= ryuAt(mine).x ? 1 : -1, gap = snapHb!.cap_dx ?? 0, at = (t: number) => ({ x: ryuAt(t).x + dir * gap, y: ryuAt(t).y });
        for (let t = mine; t < f1; t++) {
          const q = at(t), a = !run || t < run.f ? 'hitHi' : t < pf ? 'knock' : 'fallK';
          T.put(t, 1, a, q.x, { x1: q.x, y0: q.y, y1: q.y, face, traced: true, follow: dir * gap, from: a === 'hitHi' ? t - mine : a === 'knock' ? t - run!.f : t - pf, ...(t === mine ? { tint: 'hit' as const } : {}) });
        }
        T.span(mine, f1, 'wk', 'hit');
        if (run) launches(T, run, c, CAP_HURT, false);
        const p1 = at(mine), ps = at(sa), by3 = (c.hits ?? []).some(([t, by]) => t === mine && by === 3);
        sparks.push({ at: mine, n: 14, x: p1.x + side * 14, y: Math.max(44, p1.y + 44), kind: 'hit' }, { at: sa, n: 14, x: ps.x + side * 14, y: ps.y + 44, kind: 'hit' });
        say(mine, 30, `Frame ${mine}: ${by3 ? 'Psylocke\'s blade' : who ? `Magneto's ${who}` : 'Magneto'} hits Captain Commando as he leaves, with Ryu.`);
        const sn = c.hb?.cap_damage ?? 0, all = c.dmg.captain ?? 0;
        say(sa, 30, `Frame ${sa}: the snapback hits Captain Commando and Ryu${sn ? ` (${sn} damage to Captain${all > sn ? `, ${all} in all` : ''})` : ''}: a happy birthday, both flying back.`);
        return { T, end: Math.max(end, f1, sa + 40) };
      }
      const both = !snapHb && (c.hits ?? []).some(([t]) => t === mine);
      const run = snapHb || both ? (c.ryu ?? []).find(q => q.k === 'air' && q.f > mine && q.f - mine <= LAUNCH_NEAR) : undefined;
      if (run) {
        // (the screen's edge stops him: secondsim.ts sceneFrom, CAP_EDGE)
        const f1 = run.f + run.n, pf = Math.min(Math.max(run.f, run.pf), f1 - 1), xs = run.xs?.length === run.n ? run.xs : undefined;
        const back = (t: number) => xs ? p.x + xs[Math.min(run.n - 1, Math.max(0, t - run.f))] - xs[0] : p.x + (run.x1 - run.x0) * (t - run.f) / Math.max(1, run.n - 1);
        T.put(mine, run.f - mine, snapHb ? 'hitUp' : 'hitHi', p.x, { face, tint: 'hit', traced: true });
        if (xs || run.ys?.length === run.n) {
          // where Ryu's run kept its places or heights frame by frame (a hold, then the snapback's
          // flight), Captain's are his, frame for frame
          const y = (i: number) => run.ys?.length === run.n ? run.ys[i] : Math.round(run.y0 + (run.y1 - run.y0) * i / Math.max(1, run.n - 1));
          for (let t = run.f; t < f1; t++) T.put(t, 1, t < pf ? 'knock' : 'fallK', back(t), { x1: back(t), y0: y(t - run.f), y1: y(t - run.f), face, traced: true, from: t < pf ? t - run.f : t - pf });
        } else {
          if (pf > run.f) T.put(run.f, pf - run.f, 'knock', back(run.f), { x1: back(pf), y0: run.y0, y1: run.py, arc: (run.py - run.y0) / 4, face, traced: true });
          T.put(pf, f1 - pf, 'fallK', back(pf), { x1: back(f1), y0: run.py, y1: run.y1, arc: (run.py - run.y1) / 4, face, traced: true });
        }
        T.span(mine, f1, 'wk', 'hit');
        if (both) {
          launches(T, run, c, CAP_HURT, false);
          let t = f1;
          for (const q of (c.ryu ?? []).filter(q => q.f >= f1)) {
            if (q.k === 'getup') { T.put(q.f, 1, 'getup', back(f1), { face }).put(q.f + 1, 30, 'hops', back(f1), { x1: back(f1) - side * 300 }); t = q.f + 31; break; }
            T.put(q.f, q.n, q.k === 'down' ? 'lying' : 'floor', back(f1), { face });
            t = q.f + q.n;
          }
          end = Math.max(end, t);
        }
      } else {
        // another hit: on the ground, in its hit stun (measured: as long as Ryu's from the same hit),
        // then he stands a frame and hops off
        const st = (c.stun ?? []).find(([a]) => a === mine), n = st ? st[1] - st[0] + 1 : 22;
        T.put(mine, n, 'hitHi', p.x, { face, tint: 'hit' }).span(mine, mine + n, 'wk', 'hit');
        T.put(mine + n, 1, 'stand', p.x, { face }).put(mine + n + 1, 30, 'hops', p.x, { x1: p.x - side * 300 });
        end = Math.max(end, mine + n + 30);
      }
      sparks.push({ at: mine, n: 14, x: p.x + side * 14, y: Math.max(44, p.y + 44), kind: 'hit' });
      say(mine, 30, `Frame ${mine}: ${who ? `Magneto's ${who}` : 'Magneto'} hits Captain Commando as he leaves${dmg(c.hb?.cap_damage ?? c.dmg.captain ?? 0)}${snapHb ? ': a happy birthday, the snapback hitting Ryu too' : c.hb ? ': a happy birthday, Ryu hit too and Magneto free to go on' : ''}.`);
      end = Math.max(end, mine + 40);
    }
    return { T, end };
  }
  const start = f.start!, n = 73;
  // a stop in its start-up (holdStops holds him through it) puts its active frames that much later
  const act = start + CORRIDOR_ACTIVE + heldIn(c, start, start + CORRIDOR_ACTIVE);
  if (start > CAP_LAND) T.put(CAP_LAND, start - CAP_LAND, 'stand', land);
  T.put(start, n, 'corridor', land).span(start, act, 'su', 'Captain Corridor: start-up').span(act, act + 8, 'ac', 'Captain Corridor: active');
  if (start > CAP_LAND) say(CAP_LAND, start - CAP_LAND, `The ${m === 'snap' ? 'snapback\'s flash' : 'game'} stops everything: Captain Commando starts the Corridor on frame ${start}.`);
  else say(start, CORRIDOR_ACTIVE, `Frame ${start}: Captain Commando starts the Captain Corridor.`);
  const capHit = mine ?? (f.fate === 'stopped' ? f.at! : null);
  switch (f.fate) {
    case 'hit': {
      // knocked away from Captain, no further than the stage's edge
      const at = f.at!, q = M.cut(at), dir = side, room = dir > 0 ? EDGE - q.x : q.x + EDGE;
      M.knock(at, q, dir, toward, { h: 50, d: Math.max(10, Math.min(70, room)) }).span(at, at + 40, 'wk', 'hit by the Corridor');
      sparks.push({ at, n: 14, x: q.x - side * 14, y: Math.max(44, q.y + 44), kind: 'hit' });
      say(at, 30, `Frame ${at}: the Captain Corridor hits Magneto${corridorHits(c) ? dmg(c.dmg.magneto) : ''}.`);
      end = Math.max(end, at + 40);
      break;
    }
    case 'block': {
      const at = f.at!, crouch = ['crouch', 'cguard', 'cguardHit'].includes(M.steps.filter(s => s.at <= at - 2).pop()?.a ?? '');
      // (Magneto guards from its first active frame until its record's hit stop and guard stun are
      // over: blocked on 37, free on 68, as measured)
      guardOver(M, at - 2, at + guardHeldOf(corridor.rec), crouch, toward);
      sparks.push({ at, n: 10, x: M.pos(at).x - side * 12, y: crouch ? 30 : 50, kind: 'guard' });
      say(at, 24, `Frame ${at}: Magneto blocks the Captain Corridor.`);
      end = Math.max(end, at + 30);
      break;
    }
    case 'whiff':
      sparks.push({ at: act, n: 12, x: land + side * CORRIDOR_REACH, y: 40, kind: 'whiff' });
      say(act, 24, `Frame ${act}: the Captain Corridor is active and touches no one.`);
      end = Math.max(end, act + 30);
      break;
    case 'stopped': break;
  }
  if (capHit !== null) {
    // an assist can't guard: knocked away from Magneto. The Corridor's own step is kept whole (cut
    // short, its animation would show the shot it makes later): the knock simply follows it
    const p = T.pos(capHit), who = nameAt(capHit);
    T.spans = T.spans.filter(q => q.a < capHit).map(q => q.b > capHit ? { ...q, b: capHit } : q);
    T.knock(capHit, p, (-side) as 1 | -1, face, { h: 50, d: 60 }).span(capHit, capHit + 40, 'wk', 'hit');
    sparks.push({ at: capHit, n: 14, x: p.x + side * 14, y: Math.max(44, p.y + 44), kind: 'hit' });
    say(capHit, 30, `Frame ${capHit}: ${who ? `Magneto's ${who}` : 'Magneto'} hits Captain Commando${dmg(c.hb?.cap_damage ?? c.dmg.captain ?? 0)}${f.fate === 'stopped' ? ', before his Corridor is active' : ''}${snapHb ? ': a happy birthday, the snapback hitting Ryu too' : c.hb ? ': a happy birthday, Ryu hit too and Magneto free to go on' : ''}.`);
    end = Math.max(end, capHit + 40);
  } else leaveAt(start + n, land);
  return { T, end };
}

/** Magneto guards from frame a to b (the Corridor's guard stun); what he was doing goes on after b */
function guardOver(T: Track, a: number, b: number, crouch: boolean, face: 1 | -1) {
  const pb = T.pos(b), after = T.steps.filter(s => s.at + s.n > b).map(s => s.at >= b ? s : { ...s, at: b, n: s.at + s.n - b, x0: pb.x, y0: pb.y, arc: 0 });
  const p = T.cut(a);
  T.put(a, 2, crouch ? 'cguard' : 'guard', p.x, { face }).put(a + 2, b - a - 2, crouch ? 'cguardHit' : 'guardHit', p.x, { face, tint: 'guard' })
    .span(a, b, 'gu', 'guards the Corridor');
  T.steps.push(...after.map(s => ({ ...s, x0: p.x + (s.x0 - pb.x), x1: s.x1 == null ? undefined : p.x + (s.x1 - pb.x) })));
}
