/* The wake-up explorer's scene for any two characters: what a cell of allchars.ts's matrix looks
   like on the Duel canvas. engine.ts plans Magneto against Ryu by hand (his tri-jump, Ryu's
   Shoryuken); this plans any pair from the cell's event and both characters' own data: their
   moves' animations and frame counts, their hit and hurt boxes for where a spark lands, their
   jump speeds (jump_spd_tbl) for the arcs, and the spacing the matrix worked the cell out at.

   Every character shares the engine's animation numbers for the common acts (stand 0/0, walk
   0/2, guard 5/0, hit 13/x, get up 17/0 ...); the throw and the air dash differ by character and
   are looked up by name in the animation groups (docs/anim_groups.js). Positions are in sprite
   dots, y up, as Duel.tsx draws them; frame 1 is the defender's first free frame. */
import { guardStunOf } from './frames';
import { animAt, chain as chainOf, dur, normalGrid, type CharData } from '../moves/model';
import type { Actor, Scene, Seg, Spark } from './Duel';
import { crossMove, PB_PRESS, PSY_AT, PSY_LATE, THR, isCharge, framesOf, fxMove, shotPress, slots, type Box, type Cell, type MoveInfo, type Pair, type Profile } from './allchars';
import { landWait } from './engine';
import { boxContacts } from './boxstep';
import { course, type Act } from './course';
import { magnetoSetup, SWEEP_LATE } from './setups';
import { startOf, type Hold } from './holdback';
import { hitOf, normalFall } from './hitsim';
import { PM } from './measured';
import { poseAt } from './scene';
import type { Follow } from './follow';
import { slamLands } from './ownsets';
import { GUARD_BACK, calledIn, guardBackAt, guardBackFrom, guardTime, jumpAir, jumpBackLimit, jumpGravity, jumpHeight, jumpX, landWaitFlight, landWaitOf, walkPace, type JumpDir } from './profile';

type Anim = string | [number, number];
/** his own setups that attack out of a jump or flight (ownsets.ts kinds) */
const airOwn = (k: string) => k === 'flyhi' || k === 'ji' || k === 'dive';
/** the take-off cut by a button on this frame, and the attack this many frames after it (ownsets.ts, measured with Sentinel) */
const FLY_CUT = 9, FLY_GAP = 3;
/** the frame a thrower starts walking in (test_wakeup_all.py LANDED, and the frames a press takes) */
const WALK_IN = -21;
/** an assist's jump in across, dots a frame (pl_assist_in_set: 640 units over 21 frames) */
const CALL_IN = 640 * 0.6 / 21;
/** how far a meaty beam or shot is fired from at most, in dots: the tri-jump's distance (setups.ts) */
const SHOT_FAR = 150;
/** the engine's animations every character has, by group and index */
const GEN: Record<string, [number, number]> = {
  rise: [3, 2], slamFall: [1, 10], floor: [13, 26], lying: [13, 31], getup: [17, 0], stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crouch: [3, 1], crouchIn: [3, 0],
  guard: [5, 0], guardHit: [5, 3], cguard: [5, 4], cguardHit: [5, 7], jumpN: [1, 0], jumpF: [1, 1], jumpB: [1, 2],
  hitHi: [13, 0], hitLo: [13, 3], hitCr: [13, 6], swept: [13, 9], knock: [13, 17], fallK: [13, 22], airRec: [13, 30],
  rollF: [17, 2], held: [16, 0], tech: [13, 33], dash: [2, 0], backdash: [2, 1], sjump: [1, 7], fall: [1, 9], idle: [0, 4], landJ: [1, 4], landF: [1, 3],
  // Psylocke's assist: coming in, landing and leaving (as engine.ts)
  jumpIn: [1, 1], land: [21, 14], leave: [24, 4],
};
/** the ones that repeat while they last; the rest play once and hold their last frame */
/** a character's ground throw: the item named "Punch throw" (or just "Throw"), else the first of
 *  its Throws group in group 15 (Anakaris, Cable) */
function throwOf(id: number): [number, number] {
  const gs = window.MVC2_ANIM_GROUPS?.[id]?.groups ?? [];
  for (const g of gs) for (const it of g.items) if (/^(Punch throw|Throw)$/.test(it.name) && it.anims.length) return it.anims[0];
  for (const it of gs.find(g => g.name === 'Throws')?.items ?? []) { const a = it.anims.find(x => x[0] === 15); if (a) return a; }
  return [15, 0];
}
const LOOP = new Set(['stand', 'walkF', 'walkB', 'crouch', 'guard', 'cguard', 'guardHit', 'cguardHit', 'held', 'knock', 'fall', 'slamFall', 'lying', 'sjump', 'airdash', 'jumpIn', 'leave', 'idle']);

/** a character's own animation for a named item of its groups (the first that matches) */
function named(id: number, re: RegExp): [number, number] | null {
  for (const g of window.MVC2_ANIM_GROUPS?.[id]?.groups ?? []) for (const it of g.items) if (re.test(it.name) && it.anims.length) return it.anims[0];
  return null;
}

interface Step { at: number; n: number; an: Anim; x0: number; x1?: number; y0?: number; y1?: number; arc?: number; face: 1 | -1; tint?: Seg['tint']; tintN?: number; from?: number; low?: boolean; hold?: boolean; e0?: number; traced?: boolean }
type Pos = { x: number; y: number };

/** Psylocke's landing out of the Psy-Blade, frames; then a frame standing before she leaves (traced) */
const PSY_LANDS = 15;
/** the animation groups an act sets and moves on one frame: standing and walking, jumps, dashes, crouching, guards */
const SHOWN_ON = new Set([0, 1, 2, 3, 5, 26]);
/** the eye against the two points' middle after Magneto's slam, dots (traced: 52 to 64 back) */
const EYE_SLAM = -56;

/** one fighter's script: engine.ts's Track, with animations given by name or by group/index */
class Track {
  steps: Step[] = [];
  constructor(public face: 1 | -1) {}
  put(at: number, n: number, an: Anim, x0: number, o: Partial<Step> = {}) { if (n > 0) this.steps.push({ at, n, an, x0, face: this.face, ...o }); return this; }
  /** a move: its own animation for its whole length */
  move(at: number, m: MoveInfo, x0: number, o: Partial<Step> & { n?: number } = {}) { const { n, ...r } = o; return this.put(at, n ?? m.total, m.anim[0], x0, r); }
  pos(t: number): Pos {
    let s: Step | null = null;
    for (const q of this.steps) if (q.at <= t) s = q;
    if (!s) return { x: 0, y: 0 };
    const k = Math.min(1, Math.max(0, (t - s.at) / Math.max(1, s.n)));
    return { x: s.x0 + ((s.x1 ?? s.x0) - s.x0) * k, y: (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + (s.arc ? 4 * s.arc * k * (1 - k) : 0) };
  }
  /** what it is doing at frame t */
  at(t: number) { let s: Step | null = null; for (const q of this.steps) if (q.at <= t) s = q; return s; }
  /** held still n frames from frame t (armour's extra hit stop): what was playing stops on its
   *  frame and goes on from it after, and everything later is n frames later */
  freeze(t: number, n: number, C: CharData) {
    const i = this.steps.findIndex(s => s.at < t && t < s.at + s.n), p = this.pos(t);
    const j = i < 0 ? this.steps.findIndex(s => s.at === t) : -1;
    this.steps.forEach(s => { if (s.at >= t) s.at += n; });
    // what starts on frame t itself is held on its first frame
    if (j >= 0) { const s = this.steps[j]; this.steps.splice(j, 0, { ...s, at: t, n, hold: true, x1: undefined, y1: undefined, y0: s.y0, arc: 0, tint: undefined }); return this; }
    if (i < 0) return this;
    const s = this.steps[i], gi = typeof s.an === 'string' ? GEN[s.an] : s.an, ptr = gi && animAt(C, gi[0], gi[1]);
    let k = s.from ?? 0;
    if (ptr) {
      const fr = chainOf(C, ptr).frames;
      for (let left = t - s.at; fr.length && left >= dur(fr[k]); ) { left -= dur(fr[k]); if (k + 1 < fr.length) k++; else break; }
    }
    const moving = s.x1 != null || s.y1 != null;
    this.steps.splice(i, 1,
      { ...s, n: t - s.at, ...(moving ? { x1: p.x, y1: p.y } : {}), arc: 0 },
      { ...s, at: t, n, from: k, hold: true, x0: p.x, x1: undefined, y0: p.y, y1: undefined, arc: 0, tint: undefined },
      { ...s, at: t + n, n: s.at + s.n - t, from: k, x0: p.x, y0: p.y, arc: 0, tint: undefined });
    return this;
  }
  /** everything from frame t on is dropped (what was moving stops where it is) */
  cut(t: number) {
    const p = this.pos(t);
    this.steps = this.steps.filter(s => s.at < t).map(s => s.at + s.n > t ? { ...s, n: t - s.at, x1: p.x, y1: p.y, arc: 0, ...(s.arc ? { x0: this.pos(s.at).x, y0: this.pos(s.at).y } : {}) } : s);
    return p;
  }
  /** knocked away: up and away (dir), facing the attacker, then on the floor and lying there */
  knock(at: number, p: Pos, dir: 1 | -1, face: 1 | -1, o: { h?: number; d?: number; recover?: boolean } = {}) {
    const h = o.h ?? 40, d = o.d ?? 70, up = 10, xm = p.x + dir * d * 0.45, xe = p.x + dir * d, peak = p.y + h;
    this.put(at, up, 'knock', p.x, { x1: xm, y0: p.y, y1: peak, face, tint: 'hit' });
    if (o.recover) return this.put(at + up, 14, 'airRec', xm, { x1: xe, y0: peak, y1: 0, face }).put(at + up + 14, 60, 'stand', xe, { face });
    const fall = Math.round(8 + peak / 12);
    return this.put(at + up, fall, 'fallK', xm, { x1: xe, y0: peak, y1: 0, face })
      .put(at + up + fall, 12, 'floor', xe, { face }).put(at + up + fall + 12, 80, 'lying', xe, { face });
  }
  /** swept (reaction 4): off the feet onto the floor where he stands */
  swept(at: number, p: Pos, face: 1 | -1) {
    return this.put(at, 14, 'swept', p.x, { face, tint: 'hit', y0: p.y, y1: 0 }).put(at + 14, 12, 'floor', p.x, { face }).put(at + 26, 80, 'lying', p.x, { face });
  }
  /** a hit reaction for n frames, pushed back, then standing (or crouching) */
  react(at: number, an: string, p: Pos, dir: 1 | -1, face: 1 | -1, n: number, then?: (t: number, x: number, face: 1 | -1) => void) {
    this.put(at, n, an, p.x, { x1: p.x + dir * 16, y0: p.y, y1: 0, face, tint: 'hit' });
    if (then) then(at + n, p.x + dir * 16, face); else this.put(at + n, 60, an === 'hitCr' ? 'crouch' : 'stand', p.x + dir * 16, { face });
    return this;
  }
}

/* ---- a jump's height, from jump_spd_tbl ---- */
/** frames a straight-up jump spends in the air */
function airTime(id: number) { let n = 1; while (n < 200 && (jumpHeight(id, n) ?? 0) > 0) n++; return n; }
/** the part of a jump from air frame t0 to t1 as a Seg's straight line and arc (the height is a
 *  parabola in the frame count, so this is exact) */
function arcPart(id: number, t0: number, t1: number) {
  const h = (n: number) => Math.max(0, jumpHeight(id, n) ?? 0), y0 = h(t0), y1 = h(t1);
  return { y0, y1, arc: (jumpHeight(id, (t0 + t1) / 2) ?? 0) - (y0 + y1) / 2 };
}
/** what LP+HP, pressed over and over as a push block, gives in place of the crouching HP (traced): Zangief's Double
 *  Lariat needs only the two punches, SonSon's and Silver Samurai's specials are punches mashed, which take the
 *  crouching HP over on the seventh frame of pressing */
const TWO_PUNCH: Record<number, { an: [number, number]; after?: true }> = { 1: { an: [21, 0] }, 20: { an: [21, 2], after: true }, 47: { an: [21, 43], after: true } };
/** arcPart for a jump any way (profile.ts jumpHeight), from its air frame t0 to t1 */
function jumpPart(id: number, t0: number, t1: number, dir: JumpDir) {
  const h = (n: number) => jumpHeight(id, n, dir) ?? 0, y0 = h(t0), y1 = h(t1);
  return { y0, y1, arc: h((t0 + t1) / 2) - (y0 + y1) / 2 };
}

/** how far a move carries the body forward in its sprites, not its position (Ryu's stepping punch:
 *  its head box moves 45 dots): the head's hurt box on its last frame against its first. The position
 *  catches up when the move ends, so what follows starts that much further on */
export function stepOf(C: CharData, m: MoveInfo | null) {
  const fr = m && framesOf(C, m.anim); if (!fr || fr.length < 2) return 0;
  const h0 = slots(C, fr[0]).hurt, h1 = slots(C, fr[fr.length - 1]).hurt;
  // the head's box (the top one) goes where the body goes; a stretched arm adds a box of its own
  // and moves the front edge, not the head (Anakaris's s.HP: 0; Ryu's →+HP: 45)
  const head = (l: Box[]) => { const h = l.reduce((x, y) => y.hi > x.hi ? y : x); return (h.f + h.b) / 2; };
  return h0.length && h1.length ? Math.max(0, Math.round(head(h1) - head(h0))) : 0;
}
/** where a hit lands: the middle of where the hitter's attack boxes (at hp, facing hf) overlap
 *  the victim's hurt boxes (at vp, facing vf); with no overlap, the attack boxes' edge nearest the
 *  victim, no further than him. A cross-up hits with the back of the boxes: the facings, not who
 *  is where, place them */
function meet(hit: Box[], hp: Pos, hf: 1 | -1, hurt: Box[], vp: Pos, vf: 1 | -1, dflt: number) {
  const dir = vp.x >= hp.x ? 1 : -1;
  if (!hit.length) return { x: (hp.x + vp.x) / 2, y: dflt };
  const H = hurt.length ? hurt : [{ f: 20, b: -20, lo: 0, hi: 90 }];
  const span = (x: number, f: 1 | -1, b: Box) => [x + f * b.b, x + f * b.f].sort((p, q) => p - q);
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const h of hit) for (const k of H) {
    const ha = span(hp.x, hf, h), ka = span(vp.x, vf, k);
    const l = Math.max(ha[0], ka[0]), r = Math.min(ha[1], ka[1]), lo = Math.max(h.lo + hp.y, k.lo + vp.y), hi = Math.min(h.hi + hp.y, k.hi + vp.y);
    if (l <= r && lo <= hi) { x0 = Math.min(x0, l); x1 = Math.max(x1, r); y0 = Math.min(y0, lo); y1 = Math.max(y1, hi); }
  }
  if (x0 <= x1) return { x: (x0 + x1) / 2, y: Math.max(8, (y0 + y1) / 2) };
  const edges = hit.flatMap(h => span(hp.x, hf, h)), front = dir > 0 ? Math.max(...edges) : Math.min(...edges), x = dir > 0 ? Math.min(front, vp.x) : Math.max(front, vp.x);
  const ys = hit.map(h => (h.lo + h.hi) / 2 + hp.y);
  return { x, y: Math.max(8, ys.length ? ys.reduce((p, q) => p + q) / ys.length : dflt) };
}
/** which way a track faces at frame t */
const faceAt = (T: Track, t: number): 1 | -1 => T.at(t)?.face ?? T.face;
/** a land-wait act's frames from its start to the end of its landing (engine.ts landWait) */
function landWaitLength(C: CharData, g: number, i: number, w: ReturnType<typeof landWaitOf> & object): number {
  const segs = landWait(C, g, i, w, 0, 1000, { at: 0, n: 1000, g, i, hold: true, x0: 0, face: 1 });
  return Math.max(...segs.map(z => z.at + z.n));
}
const maxF = (l: Box[]) => l.length ? Math.max(...l.map(b => b.f)) : 0;

export interface Cast { C: CharData; pix: Uint8Array }
/** holds: who holds ← or ↙, from which plan frame (holdback.ts plays them: pairplay.ts) */
export interface PairScene extends Scene { free: number; note?: string; holds: Hold[] }

const RX = -40;
/** the Psy-Blade's second hit, frames after its first (engine.ts) */
const PSY_AGAIN = 7;

/** one of the attacker's own setups (ownsets.ts): its kind and the move it attacks with. jumpAt: the
 *  jump's air frame the attack is active on (ownsets.ts jumpInAt) */
export interface OwnDraw { kind: string; m: MoveInfo | null; jumpAt?: number }

/** a cell of A (setting up) against D (waking up) as a scene; Psylocke is A's partner. own: the cell is
 *  one of A's own setups; fu: the attacker's follow-up (follow.ts), null for a scene that stops before it */
export function pairScene(cell: Cell, A: Profile, D: Profile, P: Pair, psy: MoveInfo | null, cast: { A: Cast; D: Cast; psy: Cast | null }, own?: OwnDraw, fu?: Follow | null): PairScene {
  const S = build(cell, A, D, P, psy, cast, 0, own, fu), ev = cell.ev;
  if (ev.k !== 'punish' || fu !== undefined) return S;
  // a punish is drawn hitting where the boxes meet (boxstep.ts): a move whose hit is a shot (Magneto's
  // s.HP blast) reaches the defender frames after its start-up says, so it starts sooner, by the
  // fewest frames that have its boxes meet him on the frame (where none do, as it was)
  const meetsAt = (X: PairScene) => {
    const at = ev.at + X.free - 1, a = X.actors.findIndex(x => x.team === 1 && x.point);
    return boxContacts(X).find(c => c.att === a && c.at >= at - 8)?.at === at;
  };
  if (meetsAt(S)) return S;
  for (let early = 1; early <= 8; early++) { const T = build(cell, A, D, P, psy, cast, early, own); if (meetsAt(T)) return T; }
  return S;
}

/** pairScene's scene, the punish started `early` frames sooner */
function build(cell: Cell, A: Profile, D: Profile, P: Pair, psy: MoveInfo | null, cast: { A: Cast; D: Cast; psy: Cast | null }, early: number, own?: OwnDraw, fu?: Follow | null): PairScene {
  // (a measured hit whose cell's damage went both ways is labelled a trade (test_wakeup_all.py): it
  // keeps the hit's own fields, and is drawn as that hit)
  // (a trade his armour takes part in is the armour's: no flinch, and his own move goes on)
  const e0 = (cell.ev.k === 'trade' && (cell.ev as { back?: unknown }).back ? { ...cell.ev, k: 'arm' } : cell.ev) as Cell['ev'] & { by?: string; how?: string };
  const a = cell.a, d = cell.d, ev = (e0.k === 'trade' && e0.how ? { ...e0, k: 'hitR' } : e0) as Cell['ev'], tr = cell.tr;
  /** a reversal ending in up comes out on frame 2 from the jump start without True Reversals */
  const chg = d === 'srk' && !tr && !!D.rev && isCharge(D.rev.input);
  const M = new Track(-1), R = new Track(1), sparks: Spark[] = [], labels: { at: number; n: number; text: string }[] = [];
  let Ps = null as Track | null;
  const an = A.name, dn = D.name;
  const L = A.low, shp = A.sHP;
  /** the move a strike option attacks with, and the spacing it is done from */
  const strike: Record<string, [MoveInfo | null, number | null]> = {
    meaty: [L, P.gLow], late: [L, P.gLow], shk: [A.sHK, P.gShk], crhp: [A.crHP, P.gCrhp], slp: [A.sLP, P.gSlp], ovh: [A.ovh, P.gOvh], ioh: [A.ioh?.m ?? null, P.gIoh],
    tjf: [A.jLK, null], tjx: [crossMove(A), null], tje: [L, null], thr1: [shp, P.thrA], thr4: [shp, P.thrA], psy: [psy, null], dashpsy: [psy, null], bait: [null, null],
  };
  // a shot's boxes are its effect's (allchars.ts fxMove): when it is out and how far it reaches
  const ownMove = own ? (own.kind === 'proj' && own.m ? fxMove(cast.A.C, own.m) : null) ?? own.m : null;
  const [mv, gap0] = own ? [ownMove, null] : strike[a] ?? [null, null];
  const gap = gap0 ?? 60, ax = Math.min(205, RX + Math.max(gap, 24));
  const DOT = 0.6;
  /** the frame the attacker's attack is first out (what a guard waits for) */
  let out: number | null = null;
  /** the attacker's first frame holding ↙ after his option, and ← */
  let lowFrom: number | null = null, backFrom: number | null = null, lowTo = 70;
  const LAND = 4, tjeAt = L ? LAND + L.startup - 1 : 4;

  // ---- the attacker, up to the event ----
  /** the frame Magneto lands on after his slam, where the setup starts from it (measured per defender) */
  const slam = A.id === 0x2C && !own && ['psy', 'dashpsy', 'tjx'].includes(a) ? slamLands(A, D) : null;
  /** the attacker's wait before a setup, to frame t at x: down from the slam's fall (4 dots across and 10
   *  down a frame, traced), or up from his sweep (3/2 for 11 frames, free on -22) */
  const wait = (t: number, x: number) => {
    const from = Math.min(-41, t - 4);
    if (A.id !== 0x2C) { M.put(from, t - from, 'stand', x); return; }
    if (slam != null) {
      const L = Math.min(slam, t), n = L - from;
      M.put(from, n, 'slamFall', x + 4 * n, { x1: x, y0: 10 * n, y1: 0, traced: true });
      if (t > L) M.put(L, Math.min(3, t - L), 'landF', x);
      if (t > L + 3) M.put(L + 3, t - L - 3, 'stand', x);
      return;
    }
    // (up from his sweep and standing from -22 against some defenders, 20 frames sooner against the rest)
    const up = Math.min(SWEEP_LATE.has(D.slug) ? -22 : -42, t), u0 = Math.max(from, up - 11);
    M.put(from, up - 11 - from, 'crouch', x).put(u0, up - u0, 'rise', x);
    const s0 = Math.max(from, up);
    if (t > s0) M.put(s0, t - s0, 'stand', x, { e0: s0 - up + 1 });
  };
  let psyOut: number | null = null;
  const psylocke = (x: number) => {
    if (!psy) return;
    // active on PSY_AT, later after Magneto's slam for some defenders (PSY_LATE, measured)
    const at = PSY_AT + (A.id === 0x2C ? PSY_LATE[D.slug] ?? 0 : 0) + 1 - psy.startup;
    psyOut = at;
    if (slam != null) {
      // called on the slam's landing (x: Magneto's place then): 21 frames in, one on the floor, then the
      // blade by its own speeds (s_pl08.c pl08_spin_spd[1], spin_move, spin_fall)
      const px = x - (calledIn(0x08) ?? 66), n = 19, top = 85.5;
      let m = 1; while (top - 0.5 * m - 0.1875 * m * (m - 1) > 0) m++;
      Ps = new Track(-1)
        .put(at - 22, 21, 'jumpIn', px + 21 * CALL_IN, { x1: px, y0: 160, y1: 0, traced: true }).put(at - 1, 1, 'stand', px)
        .put(at, n, psy.anim[0], px, { x1: px + 0.5 * n, y0: 0, y1: top, arc: 22.5625, traced: true })
        .put(at + n, m, 'fall', px + 0.5 * n, { y0: top, y1: 0, arc: 0.046875 * m * m, traced: true })
        .put(at + n + m, PSY_LANDS, 'land', px + 0.5 * n).put(at + n + m + PSY_LANDS, 1, 'stand', px + 0.5 * n).put(at + n + m + PSY_LANDS + 1, 30, 'leave', px + 0.5 * n, { x1: px + 300, y1: 120 });
      return;
    }
    Ps = new Track(-1)
      .put(at - 20, 20, 'jumpIn', x + 200, { x1: x, y0: 64, y1: 0, arc: 20 })
      .move(at, psy, x, { arc: 50 })
      .put(at + psy.total, PSY_LANDS, 'land', x).put(at + psy.total + PSY_LANDS, 1, 'stand', x).put(at + psy.total + PSY_LANDS + 1, 30, 'leave', x, { x1: x + 300, y1: 120 });
  };
  /** the tri-jump (an 8-way air dash down-forward from a super jump), as engine.ts draws Magneto's */
  const tri = (land: number, attack: boolean, cross: boolean) => {
    const top = cross ? RX + 80 : RX + 140, dash = named(A.id, /^Air dash/) ?? 'fall', jm = cross ? crossMove(A) : A.jLK;
    // on frame 1 (2 frames into the 7 drawn) the kick's lowest box is 10 dots under the top of the
    // defender's hurt boxes (crouching, if that is what he does): low enough to hit, as the verdict says
    const low = d === 'cg' || d === 'pb' || d === 'mash' || (d === 'srk' && !tr && !chg), hb = low ? D.cGuard : D.stand;
    const lo = jm?.hit.length ? Math.min(...jm.hit.map(b => b.lo)) : 40, dTop = hb.length ? Math.max(...hb.map(b => b.hi)) : 90;
    const yHit = Math.max(0, Math.min(44, dTop - lo - 10)), y0 = Math.round(yHit * 7 / 5);
    // (the kick pressed so that it is active on frame 1: a slower one (Magneto's j.HK, active from its
    // 7th frame) cuts the air dash sooner; it is drawn falling to the landing on 6)
    const k0 = attack && jm ? Math.min(-1, 2 - jm.startup) : -1;
    M.put(-40, 6, 'stand', 150).put(-34, 20, 'sjump', 150, { x1: top, y1: 150 })
      .put(-14, attack ? k0 + 14 : 16, dash, top, { x1: land + (cross ? 35 : -8), y0: 150, y1: attack ? y0 : 30 });
    if (attack && jm) M.move(k0, jm, land + (cross ? 35 : -8), { x1: land, y0, y1: 0, n: 6 - k0 } as Partial<Step>).put(6, 60, 'stand', land, cross ? { face: 1 } : {});
    else {
      M.put(2, 2, 'fall', land + (cross ? 35 : -8), { x1: land, y0: 30, y1: 0 });
      if (L) M.move(LAND, L, land).put(LAND + L.total, 50, 'stand', land); else M.put(LAND, 60, 'stand', land);
    }
  };
  /** a throw's walk in: from 4 dots outside where the two bodies touch he walks from WALK_IN on, and once
   *  they touch each gives way by half his step (push_both), the defender getting up pushed back with him.
   *  Where he is on frame 1 */
  let pushed = 0;
  const walkIn = () => {
    const v = walkPace(A.id, 'f'), touch = P.touch ?? P.thrA ?? 48, x0 = Math.max(RX + 24, RX + (P.thrA ?? touch) + 4), n = 1 - WALK_IN;
    wait(WALK_IN, x0);
    let x = x0, r = RX;
    const k = Math.max(0, Math.ceil((x0 - RX - touch) / v));
    for (let t = 0; t < n; t++) { x -= v; const ov = touch - (x - r); if (ov > 0) { x += ov / 2; r -= ov / 2; } }
    M.put(WALK_IN, k, 'walkF', x0 - v, { x1: x0 - v * (k + 1) }).put(WALK_IN + k, n - k, 'walkF', x + (n - k) * v / 2, { x1: x, e0: k });
    pushed = RX - r;
    return x;
  };
  /** Magneto's air setups by the test's own inputs (test_wakeup_all.py attacker_events), played by the
   *  game's speeds (course.ts): from the floor at x, two frames crouched before a super jump, to the
   *  landing, then ↙ held. face: the way he faces after a cross-up */
  const flown44 = (x: number, acts: Act[], landing: 'landJ' | 'landF' = 'landJ') => {
    const t0 = acts[0].at, sj = acts[0].do === 'sjump', c = course(A.id, A.preJump, x, -1, acts, 0, ['hitR', 'blk'].includes(ev.k) && (ev as { by?: string }).by !== 'psy' ? (ev as { at: number }).at : null);
    wait(t0 - (sj ? 2 : 0), x);
    if (sj) M.put(t0 - 2, 2, 'crouchIn', x);
    for (const r of c.runs) M.steps.push(r);
    // (past the defender, he turns as he lands)
    const f: 1 | -1 = c.x < RX ? 1 : -1;
    const land = c.land;
    M.put(land, 1, landing, c.x, { face: f }).put(land + 1, 11, 'crouchIn', c.x, { face: f }).put(land + 12, 80, 'crouch', c.x, { face: f });
    lowFrom = land + 1;
  };
  /** a ground normal from where he stands: a crouching one through 3/0 for the 2 frames ↓ is held
   *  before its button, and after it he holds ↙ (test_wakeup_all.py then_guard; playHold plays it) */
  const ground = (at: number, m: MoveInfo, x: number) => {
    const c = /^cr\./.test(m.name) ? 2 : 0;
    wait(at - c, x); if (c) M.put(at - c, c, 'crouchIn', x);
    M.move(at, m, x).put(at + m.total, 80, 'crouch', x); lowFrom = at + m.total;
  };
  // Magneto's, placed and timed as the test plays them for this defender (setups.ts)
  const T44 = A.id === 0x2C && !own ? magnetoSetup(a, D.slug) : null;
  if (own && mv && airOwn(own.kind)) {
    // his own air setups, timed so that the attack is active on frame 1 and placed so that its boxes
    // then reach the defender: a jump in (the attack pressed on the way down), or flight (the take-off
    // cut on its FLY_CUT-th frame, the attack FLY_GAP frames later, hanging there: ownsets.ts)
    const press = 2 - mv.startup, up = own.jumpAt ? 3 - A.preJump - own.jumpAt : 0;
    const acts: Act[] = own.kind === 'flyhi'
      ? [{ at: press - FLY_GAP - FLY_CUT + 1, do: 'fly' }, { at: press - FLY_GAP, do: 'hover' }, { at: press, do: 'hit', an: mv.anim[0], n: mv.total }]
      : [{ at: up, do: 'jump', dir: 'fwd' }, { at: press, do: 'hit', an: mv.anim[0], n: mv.total }];
    const c = course(A.id, A.preJump, 0, -1, acts), on1 = c.runs.filter(q => q.at <= 1).pop();
    // where he is on frame 1 when his box's middle is on the defender
    const reach = mv.hit.length ? (Math.max(...mv.hit.map(b => b.f)) + Math.max(0, Math.min(...mv.hit.map(b => b.b)))) / 2 : 50;
    flown44(RX + reach - (on1 ? on1.x0 + (on1.x1 - on1.x0) * (1 - on1.at) / on1.n : 0), acts); out = 1;
  } else if (own?.kind === 'proj' && mv) {
    // the beam or shot pressed so that it is on him on frame 1 (allchars.ts shotPress), from as far as it
    // reaches, at most SHOT_FAR dots. The motion before it, ←↙↓↘→ two frames each: a step back on ←, then
    // crouching as he slides to a stop (measured: 4.2 units a frame, then 9 more); its first frame shown is
    // the animation's second
    const far = Math.max(60, Math.min(SHOT_FAR, maxF(mv.hit) - 10)), at = shotPress(mv, D, far) ?? 2 - mv.startup, x = RX + far;
    wait(at - 8, x - 10.4);
    M.put(at - 8, 2, 'walkB', x - 10.4, { x1: x - 5.4, traced: true }).put(at - 6, 6, 'crouchIn', x - 5.4, { x1: x, traced: true })
      .move(at, mv, x, { e0: 1, n: mv.total - 1 }).put(at + mv.total - 1, 80, 'crouch', x);
    lowFrom = at + mv.total - 1; out = 1;
  } else if (T44?.acts) { flown44(RX + T44.gap - (slam != null ? 4 * (slam + 29) : 0), T44.acts, a === 'dashpsy' ? 'landF' : 'landJ'); if (a === 'dashpsy') psylocke(slam != null ? RX + T44.gap - 4 * (slam + 29) : RX + 66); out = 1; }
  else switch (a) {
    case 'meaty': case 'shk': case 'crhp': case 'slp': case 'ovh': {
      if (!mv) break;
      const at = 2 - mv.startup;
      ground(at, mv, ax); out = 1; break;
    }
    // (held back, the guard starts with the low's first frame, flagged as an attack from it: trace
    // late_sg, Ryu in 5/0 from the cr.LK's start on 5)
    case 'late': if (L) { ground(5, L, ax); out = 5; } break;
    case 'ioh': {
      const io = A.ioh; if (!io) break;
      // pressed on the jump's first frame in the air, so that it is active on frame 1
      // (the kick to its first CG_END, then the jump's fall)
      const press = 2 - io.at, up = press - A.preJump, air = airTime(A.id), on = Math.min(io.m.total, startOf(cast.A, io.m.anim[0][0], io.m.anim[0][1]) + 1);
          M.put(-40, up + 40, 'stand', ax).put(up, A.preJump, 'jumpN', ax)
        .move(press, io.m, ax, { n: Math.min(on, air - 1), ...arcPart(A.id, 1, Math.min(on + 1, air)) } as Partial<Step>);
      let land = press + air - 1;
      if (on < air - 1) { const y = jumpHeight(A.id, on + 1) ?? 0, { n, ...path } = normalFall(y, y - (jumpHeight(A.id, on) ?? 0), jumpGravity(A.id)); M.put(press + on, n, 'fall', ax, path); land = press + on + n; }
      M.put(land, 1, 'landF', ax).put(land + 1, 11, 'crouchIn', ax).put(land + 12, 60, 'crouch', ax); out = 1; break;
    }
    case 'tjf': tri(RX + 60, true, false); out = 1; break;
    // a cross-up hits with the back of the kick's boxes (it still faces the way it jumped), which
    // reach only a little behind: on frame 1 the attacker is just past the defender's origin
    case 'tjx': tri(RX - 26, true, true); out = 1; break;
    case 'tje': tri(RX + 58, false, false); out = tjeAt; break;
    case 'thr4': {
      const thr = throwOf(A.id), v = walkPace(A.id, 'f'), x1 = walkIn(), tx = x1 - (THR - 1) * v;
      M.put(1, THR - 1, 'walkF', x1 - v, { x1: x1 - THR * v });
      if (ev.k === 'thrR' || ev.k === 'tech') M.put(THR, 72, thr, tx);
      else if (shp) { M.move(THR, shp, tx).put(THR + shp.total, 60, 'crouch', tx); out = THR + shp.startup - 1; }
      break;
    }
    case 'thr1': {
      const tx = walkIn(); if (shp) { M.move(1, shp, tx).put(1 + shp.total, 60, 'crouch', tx); out = shp.startup; } break;
    }
    case 'bait': {
      // waiting 70 dots away, then ← held from frame -5 (test_wakeup_all.py)
      wait(-5, RX + 70); M.put(-5, 75, 'stand', RX + 70); backFrom = -5; break;
    }
    case 'psy': {
      const x = RX + 150 - (slam != null ? 4 * (slam + 29) : 0);
      wait(-22, x); M.put(-22, 92, 'stand', x); psylocke(slam != null ? x : RX + 62); out = 1; break;
    }
    case 'dashpsy': {
      const j = airTime(A.id) + A.preJump, js = Math.min(-14, Math.round(1 - 0.65 * j)), ds = js - 10;
      M.put(Math.min(-40, ds - 2), Math.max(2, ds + 40), 'stand', RX + 200).put(ds, 10, 'dash', RX + 200, { x1: RX + 90 })
        .put(js, j, 'jumpF', RX + 90, { x1: RX - 70, arc: Math.max(40, Math.min(100, jumpHeight(A.id, airTime(A.id) / 2) ?? 60)) })   // kept in view (engine.ts: 90)
        .put(js + j, 60, 'stand', RX - 70, { face: 1 });
      psylocke(RX + 66); out = 1; break;
    }
  }
  const cross = a === 'tjx' || a === 'dashpsy';

  // ---- the defender: on the floor, getting up, then what he does from frame 1 ----
  const up0 = 1 - D.getUp;
  // (a thrower walking in pushes him back as he gets up)
  let x = RX - pushed;
  R.put(up0 - 12, 12, 'floor', RX);
  if (pushed) R.put(up0, WALK_IN + 1 - up0, 'getup', RX, { tint: 'inv' }).put(WALK_IN + 1, -WALK_IN, 'getup', RX, { x1: x, e0: WALK_IN + 1 - up0, hold: true, tint: 'inv' });
  else R.put(up0, D.getUp, 'getup', RX, { tint: 'inv' });
  labels.push({ at: up0, n: D.getUp, text: `${dn} gets up (${D.getUp} frames): can't be hit or thrown until it ends.` });
  labels.push({ at: 1, n: 12, text: cross ? `Frame 1: ${an} is behind ${dn} now, so "back" is toward ${a === 'dashpsy' ? 'the blade' : an}.` : a === 'thr1' ? `Frame 1: ${dn} can't be thrown yet, so ${an}'s →+HP comes out as ${shp?.name ?? 's.HP'}.` : `Frame 1: ${dn}'s first free frame.` });
  const toM = (t: number): 1 | -1 => M.pos(t).x >= R.pos(t).x ? 1 : -1;
  const away = (t: number, by: Track): 1 | -1 => by.pos(t).x >= R.pos(t).x ? -1 : 1;
  const guardFrom = (from: number, crouch: boolean, upto = 70, face: 1 | -1 = R.face) => {
    const n = Math.min(startOf(cast.D, 5, crouch ? 4 : 0), upto - from), gx = R.pos(from).x || x;
    R.put(from, n, crouch ? 'cguard' : 'guard', gx, { face }).put(from + n, upto - from - n, [5, crouch ? 5 : 1], gx, { face });
  };
  /** a jump from frame t (jump_spd_tbl: profile.ts jumpHeight, jumpX): its pre-jump on the ground, in
   *  the air from the frame after, landing the frame after the last one it is off the floor; dir: the
   *  way he goes against the way he faces */
  const jump = (dir: 0 | 1 | -1, t = 1, x0 = x, f: 1 | -1 = 1) => {
    const jd: JumpDir = dir === 0 ? 'nj' : dir > 0 ? 'fj' : 'ub', anj = dir === 0 ? 'jumpN' : dir > 0 ? 'jumpF' : 'jumpB';
    // (off the floor on its last pre-jump frame, traced: Akuma's 4 frames, 9.5 dots up on frame 4)
    const n = jumpAir(D.id, jd), up = t + D.preJump - 1, vx = f * jumpX(D.id, jd), end = x0 + vx * n;
    R.put(t, D.preJump - 1, anj, x0, { face: f }).put(up, n, anj, x0 + vx, { e0: D.preJump, x1: end + vx, ...jumpPart(D.id, 1, n + 1, jd), face: f })
      .put(up + n, 40, 'stand', end, { face: M.pos(up + n).x >= end ? 1 : -1 });
  };
  const mp = normalGrid(cast.D.C)['1/0/1']?.[0], crMP = mp && animAt(cast.D.C, mp[1], mp[2]) ? { an: [mp[1], mp[2]] as [number, number], n: startOf(cast.D, mp[1], mp[2]) + 1 } : null;
  /** up-back (or ↗ with the attacker behind him) while an attack is out: his jump's own path in the air guard:
   *  its start (6/0), then held (6/1) to frame `held` (a frame at least), then the jump's fall (1/9), and
   *  the landing (1/5) before he jumps again (traced on every defender: off the floor on the frame his
   *  guard stun ends). From air frame k0 of the jump */
  const airBack = (t: number, x0: number, f: 1 | -1, held = 0, k0 = 1) => {
    const n = jumpAir(D.id, 'ub'), v = -f * jumpX(D.id, 'ub') * -1, s0 = startOf(cast.D, 6, 0), part = (a: number, b: number, an: Anim, more: Partial<Step> = {}) => { if (b > a) R.put(t + a - k0, b - a, an, x0 + v * a, { x1: x0 + v * b, ...jumpPart(D.id, a, b, 'ub'), face: f, ...more }); };
    const a1 = Math.min(n + 1, k0 + s0), a2 = Math.min(n + 1, Math.max(a1 + 1, held - t + k0 + 1));
    part(k0, a1, [6, 0]); part(a1, a2, [6, 1]); part(a2, n + 1, [1, 9], { hold: true });
    const e = t + n + 1 - k0, xe = x0 + v * (n + 1);
    R.put(e, 1, [1, 5], xe, { face: f }); return { t: e + 1, x: xe };
  };
  const step = D.stepHP, rev = D.rev?.m ?? (tr ? D.dpTR : null) ?? null, jab = D.crLP, dStep = stepOf(cast.D.C, step);
  /** the defender's walking pace forwards, dots a frame (profile.ts: walk_spd_tbl, or measured) */
  const wf = walkPace(D.id, 'f');
  /** a reversal that flies as its act carries it (profile.ts landWaitOf): its segments, where the
   *  track has it in place */
  let flight: Seg[] | null = null;
  const flown = (t: number) => {
    const z = flight?.find(q => t >= q.at && t < q.at + q.n);
    if (!z) return null;
    const k = z.n > 1 ? (t - z.at) / z.n : 0, y0 = z.y0 ?? 0;
    return { x: z.x0 + ((z.x1 ?? z.x0) - z.x0) * k, y: y0 + ((z.y1 ?? y0) - y0) * k + (z.arc ? 4 * z.arc * k * (1 - k) : 0) };
  };
  /** the defender's body at frame t, with a stepping punch's step in its sprites */
  const body = (t: number) => { const f = flown(t); if (f) return f.x; const s = R.at(t), x = R.pos(t).x; return step && s && s.an === step.anim[0] && t < s.at + s.n ? x + R.face * dStep * Math.min(1, (t - s.at) / Math.max(1, step.startup)) : x; };
  /** the defender stops where his body is */
  const cutR = (t: number) => { const bx = body(t), p = R.cut(t); return { ...p, x: bx }; };
  /** a held walk forwards: the first frame has its step in it (traced: xg, 4 dots on frame 1) */
  const walkOn = (t: number, n: number, x0: number, f: 1 | -1) => R.put(t, n, 'walkF', x0 + f * wf, { x1: x0 + f * (n + 1) * wf, face: f });
  /** the stepping punch HP gives with no one in reach, from frame t; then ← is held */
  const stepped = (t: number, x0: number, f: 1 | -1) => { if (step) R.move(t, step, x0, { face: f }).put(t + step.total, 60, 'stand', x0 + f * dStep, { face: f }); };
  /** LP+HP mashed by a character it gives a special (TWO_PUNCH): out of the crouching HP, or at once */
  const rapid = (u: number, x0: number, f: 1 | -1, late: number) => {
    const z = TWO_PUNCH[D.id]; if (!z || u + late > 30) return false;
    const by = z.after ? u + late > 28 ? u : Math.max(u + 2, 7 - late) : u;
    if (by > u && D.crHP) R.move(u, D.crHP, x0, { face: f, n: by - u } as Partial<Step>);
    R.put(by, 80, z.an, x0, { face: f, hold: false });
    return true;
  };
  /** the mash (LP on the even frames to 30): a jab from t, the next after a frame crouched, then ↙ */
  const jabs = (t: number, x0: number, f: 1 | -1, late = 0) => {
    if (jab) for (; t + late <= 30; t += jab.total + 1) R.move(t, jab, x0, { face: f }).put(t + jab.total, 1, 'crouch', x0, { face: f });
    R.put(t, 60, 'crouch', x0, { face: f });
  };
  /** what the defender does once he is free again on frame t (after a hit reaction, a guard stun):
   *  he holds what his option holds, and mashes on while it does (test_wakeup_all.py
   *  defender_events: the tech's HP on the odd frames to 29, then ←; the push block's LP+HP the
   *  same; the jab's LP on the even ones to 30). sg and cg: a stand and a crouch the hold plays
   *  (pairplay.ts) */
  const after = (t: number, x0: number, f: 1 | -1, late = 0, low = false) => {
    // late: the frames a hit stop puts between the plan's t and the game's
    const T = t + late;
    switch (d) {
      case 'xg': walkOn(t, 70, x0, f); break;
      case 'nj': jump(0, t, x0, f); break;
      // (↗ and ↖ are the screen's: turned, ↗ is back)
      case 'fj': jump(f, t, x0, f); break;
      case 'ub': jump(-f as 1 | -1, t, x0, f); break;
      case 'tech': if (T < 28) { const w = T % 2 ? 2 : 3; walkOn(t, w, x0, f); stepped(t + w, x0 + f * w * wf, f); } else R.put(t, 60, 'walkB', x0, { x1: x0 - f * 60 * walkPace(D.id, 'b'), face: f }); break;
      case 'pb': {
        const u = t + (T % 2 ? 2 : 1), ch = D.crHP;
        if (rapid(u, x0, f, late)) break;
        if (ch && u + late <= 30) R.put(t, u - t, 'crouch', x0, { face: f }).move(u, ch, x0, { face: f }).put(u + ch.total, 60, 'crouch', x0, { face: f }); else R.put(t, 60, 'crouch', x0, { face: f });
        break;
      }
      // (LP shows on the even frames, the second after he is free at the soonest)
      case 'mash': { const w = T % 2 ? 1 : 2; R.put(t, w, 'crouch', x0, { face: f }); if (T + w <= 30) jabs(t + w, x0, f, late);
        // (the presses over, he goes down to ↙: through 3/0 if the hit left him standing)
        else if (low) R.put(t + 1, 60, 'crouch', x0, { face: f });
        else { const n = startOf(cast.D, 3, 0); R.put(t, n, 'crouchIn', x0, { face: f }).put(t + n, 60, 'crouch', x0, { face: f }); } break; }
      case 'cg': case 'srk': if (low) R.put(t, 60, 'crouch', x0, { face: f }); else { const n = startOf(cast.D, 3, 0); R.put(t, n, 'crouchIn', x0, { face: f }).put(t + n, 60, 'crouch', x0, { face: f }); } break;
      default: R.put(t, 60, 'stand', x0, { face: f });
    }
  };
  /** behind him before frame 1 (the dash): his stick is turned round from the start: ← and its diagonals show
   *  a frame of the walk forward, then ↙ goes down and ↖ jumps forward (traced on every defender) */
  const turnedF1 = a === 'dashpsy' && toM(1) === -1;
  const turnDown = () => { const n = startOf(cast.D, 3, 0); R.put(1, 1, 'walkF', x, { face: -1 }).put(2, n, 'crouchIn', x, { face: -1 }).put(2 + n, 70, 'crouch', x, { face: -1 }); };
  switch (d) {
    // (← and ↙ held: the hold, holdback.ts, plays the walk, the crouch and the guard)
    case 'sg': R.put(1, 70, 'stand', x, turnedF1 ? { face: -1 } : {}); break;
    case 'cg': if (turnedF1) turnDown(); else R.put(1, 70, 'crouch', x); break;
    case 'xg': if (cross) guardFrom(1, false); else walkOn(1, 70, x, 1); break;
    case 'ub': if (turnedF1) { R.put(1, 1, 'walkF', x, { face: -1 }); jump(1, 2, x, -1); } else if (out && out <= D.preJump) { if (out > 1) R.put(1, out - 1, 'jumpB', x); guardFrom(out, false); } else jump(-1); break;
    case 'nj': jump(0); break;
    case 'fj': jump(1); break;
    case 'tech': walkOn(1, 4, x, 1); stepped(5, x + 4 * wf, 1); break;
    case 'pb': {
      // a blocked hit is push-blocked; with nothing blocked LP+HP in a crouch is the cr.HP (allchars.ts)
      // (turned: LP+HP before he is down is his dash back)
      if (turnedF1) { turnDown(); R.put(3, 60, [2, 1], x + 6, { x1: x + 306, face: -1 }); break; }
      const ch = D.crHP;
      if (ev.k === 'blk' || (out === 1 && ev.k === 'hitR')) guardFrom(1, true);
      else if (TWO_PUNCH[D.id]) { R.put(1, PB_PRESS - 1, a === 'thr1' || out != null && out <= 1 ? 'cguard' : 'crouch', x); rapid(PB_PRESS, x, 1, 0); }
      else if (ch) R.put(1, PB_PRESS - 1, a === 'thr1' || out != null && out <= 1 ? 'cguard' : 'crouch', x).move(PB_PRESS, ch, x).put(PB_PRESS + ch.total, 50, 'crouch', x);
      else R.put(1, 70, 'crouch', x);
      break;
    }
    case 'srk': if ((tr || chg) && rev) {
        // an act that waits on a frame for the ground (profile.ts landWaitOf: the Shoryukens) rises,
        // waits and lands as its act's speeds carry it; the rest play their animation where they are
        const lw = landWaitOf(D.id, rev.anim[0][0], rev.anim[0][1]);
        const n = lw ? landWaitLength(cast.D.C, rev.anim[0][0], rev.anim[0][1], lw) : rev.total, fx = lw ? Math.round(landWaitFlight(lw).x) : 0;
        // (crossed up, he turns first; a move that goes on to other animations (pair_motion.json next) plays them)
        const rf = cross ? toM(1) : R.face, k0 = `${rev.anim[0][0]}/${rev.anim[0][1]}`, PN = PM.next[D.id], n1 = !lw && PN?.[k0] ? PM.len?.[D.id]?.[k0] ?? n : n;
        R.move(1, rev, x, { tint: 'inv', tintN: rev.inv, n: n1, face: rf });
        let te = 1 + n1, xe = x + rf * fx, ye = 0;
        if (!lw) {
          const moved = (k: string, m: number) => { const q = PM.paths[D.id]?.[k]; const z = q?.[Math.min(q.length, m) - 1]; if (z) { xe += rf * z[0]; ye += z[1]; } };
          moved(k0, n1);
          for (let k = PN?.[k0], seen = 0; k && seen < 6; k = PN?.[k], seen++) {
            const [g, i] = k.split('/').map(Number), z = animAt(cast.D.C, g, i); if (!z) break;
            const m = (PN?.[k] ? PM.len?.[D.id]?.[k] : undefined) ?? chainOf(cast.D.C, z).frames.reduce((q, w) => q + dur(w), 0);
            R.put(te, m, [g, i], xe, { y0: ye, y1: ye, face: rf }); moved(k, m); te += m;
          }
        }
        R.put(te, 40, 'stand', xe, { face: rf });
        if (lw) flight = landWait(cast.D.C, rev.anim[0][0], rev.anim[0][1], lw, 1, n, { at: 1, n, g: rev.anim[0][0], i: rev.anim[0][1], hold: true, x0: x, face: rf });
      } else { const n = startOf(cast.D, 3, 0); R.put(1, n, 'crouchIn', x).put(1 + n, 70, 'crouch', x); } break;
    case 'mash':
      // the mash presses LP on the even frames: he crouches (3/0) on 1 and the first jab starts on 2
      // (allchars.ts, measured in every all-pairs mash cell that jabbed)
      R.put(1, 1, turnedF1 ? [4, 0] : 'crouchIn', x, turnedF1 ? { face: -1 } : {}); jabs(2, x, turnedF1 ? -1 : 1); break;
    // no setup is ready: he rolls as he lands (allchars.ts W.rollNone); the roll's end is frame 1
    case 'roll': if (cell.rises) { R.put(1, 70, 'stand', RX); break; } if (D.rollF) { R.steps = []; const n = D.rollF.total; R.put(1 - n - 12, 12, 'floor', RX).put(1 - n, n, 'rollF', RX, { x1: RX + 300 * DOT, tint: 'inv' }); } R.put(1, 70, 'stand', RX + (D.rollF ? 300 * DOT : 0)); break;
  }

  // ---- where a spark lands: the front of the hit box, at the height where it meets the hurt box ----
  const sparkAt = (m: MoveInfo | null, by: Track, t: number, hurt: Box[], dflt: number) =>
    meet(m?.hit ?? [], by.pos(t), faceAt(by, t), hurt, { x: body(t), y: R.pos(t).y }, faceAt(R, t), dflt);
  const hurtOf = (crouch: boolean, guarding: boolean) => guarding ? (crouch ? D.cGuard : D.sGuard) : crouch ? D.crouch : D.stand;
  const crouchingAt = (t: number) => { const s = R.at(t); return !!s && (s.an === 'crouch' || s.an === 'cguard' || (Array.isArray(s.an) && jab != null && s.an === jab.anim[0])); };
  const lowM = (t: number) => { const s = M.at(t); return !!s && (s.an === 'crouch' || s.an === 'crouchIn' || Array.isArray(s.an) && (s.an[0] === 9 || s.an[0] === 10)); };
  const stunOf = (m: MoveInfo | null) => guardStunOf(m?.rec);
  /** the defender's punisher, as engine.ts's: the attacker dashes in and hits him as his move recovers */
  const punish = (t: number) => {
    const m = A.sHP ?? A.low; if (!m) return;
    const start = t - m.startup + 1 - early, q = M.pos(start - 10), rx = body(t);
    const tx = rx + (cross ? -1 : 1) * Math.max(30, Math.min(90, maxF(m.hit) - 8)), mf: 1 | -1 = tx > rx ? -1 : 1;
    M.cut(start - 10);
    M.put(start - 10, 10, 'dash', q.x, { x1: tx, face: mf }).move(start, m, tx, { face: mf }).put(start + m.total, 40, 'stand', tx, { face: mf });
    // (where he is: in the air if his reversal flies)
    const p = { ...R.cut(t), x: rx, ...(flown(t) ?? {}) };
    R.knock(t, p, mf === -1 ? -1 : 1, mf === -1 ? 1 : -1, { h: 60, d: 50 });
    const sp = sparkAt(m, M, t, D.stand, 60); sparks.push({ at: t, n: 12, x: sp.x, y: sp.y, kind: 'hit' });
    labels.push({ at: t, n: 30, text: `${an} punishes with ${m.name}.` });
  };

  /** is he crouching on frame 1, his option's first (traced on every defender): ↓ or ↙ held, or the ↘ a Shoryuken
   *  motion ends on. Not in a reversal's own first frame, one ending on → (a hit in it is standing), or
   *  crossed up, where ↙ has him turning on his feet still */
  const downF1 = d === 'srk' ? !((tr || chg) && rev) && !/→ \+/.test(D.rev?.input ?? '') : !cross && ['cg', 'pb', 'mash'].includes(d);
  /** move m of `by` hits the defender on frame at */
  /** where the reversal's measured path has him on frame t (pair_motion.json), if he is in it */
  const risen = (t: number): number[] | null => {
    const s = R.steps.find(q => q.at < t && q.at + q.n >= t); if (!rev || !s || typeof s.an === 'string' || s.an[0] !== rev.anim[0][0] || s.an[1] !== rev.anim[0][1]) return null;
    const q = PM.paths[D.id]?.[`${s.an[0]}/${s.an[1]}`]; return q?.[Math.min(q.length, t - s.at) - 1] ?? null;
  };
  const struck = (at: number, m: MoveInfo | null, by: Track, how: 'hi' | 'lo' | 'cr' | 'air', text: string) => {
    // (on his first frame: what the option's stick has him in: downF1)
    const crouch = at === 1 && by === M ? downF1 : how === 'cr' && !(d === 'srk' && (tr || chg) && rev) || how === 'lo' && crouchingAt(at - 1);
    const sp = sparkAt(m, by, at, hurtOf(crouchingAt(at - 1), false), how === 'lo' || how === 'cr' ? 22 : 64);
    const dir = away(at, by), face = toM(at), p = cutR(at), z = risen(at), was = R.steps[R.steps.length - 1];
    // (hit out of a reversal: from where its own measured path has him by then)
    if (z) { p.x = (was.x0 ?? p.x) + (was.face ?? 1) * z[0]; p.y = z[1]; was.x1 = p.x; was.y1 = p.y; if (p.y > 0.5) how = 'air'; }
    const hit = m ? hitOf((by === Ps ? cast.psy! : cast.A).C, m.anim[0][0], m.anim[0][1], crouch) : null;
    if (how === 'air') R.knock(at, p, dir, face, { h: 30 });
    else if (m && m.react === 4) R.swept(at, p, face);
    // Magneto's cr.HP launches, and a launch isn't recovered from in the air (engine.ts draws the same on Ryu)
    else if (a === 'crhp' && by === M) R.knock(at, p, dir, face, { h: 110, d: 30 });
    else if (m && (m.react === 1 || m.react === 2)) R.knock(at, p, dir, face, { h: 45, recover: m.react === 1 });
    else R.react(at, crouch ? 'hitCr' : how === 'lo' ? 'hitLo' : 'hitHi', p, dir, face, hit?.react ?? Math.max(11, stunOf(m)), (t, x1, f) => after(t, x1, f, (hit?.H ?? m?.rec?.hitstop ?? 10) + 1, crouch));
    for (const s of R.steps) if (s.at === at && s.tint === 'hit') s.low = crouch;
    sparks.push({ at, n: 12, x: sp.x, y: sp.y, kind: 'hit' });
    labels.push({ at, n: 30, text });
  };
  /** the attacker's follow-up: he lets go of his guard, walks in if he must, and hits */
  const followUp = (f: Follow) => {
    const lag = f.lag ?? 0, from = f.from - lag, walk = f.walk - lag;
    const q = M.pos(from), face = q.x >= body(f.from) ? -1 : 1;
    if (lowFrom != null) lowTo = from;
    // (crouching, he stays down till he walks)
    if (lowM(from)) M.cut(walk); else { M.cut(from); M.put(from, walk - from, A.id === 0x2C && backFrom == null ? 'idle' : 'stand', q.x, { face }); }
    if (!f.m) {
      const n = 80;
      M.put(walk, n, 'walkF', q.x + face * walkPace(A.id, 'f'), { x1: q.x + face * (n + 1) * walkPace(A.id, 'f'), face });
      return;
    }
    const x = q.x + face * (f.press - f.walk) * walkPace(A.id, 'f');
    if (f.press > f.walk) M.put(walk, f.press - f.walk, 'walkF', q.x, { x1: x, face });
    M.move(f.press, f.m, x, { face }).put(f.press + f.m.total, 60, /^cr\./.test(f.m.name) ? 'crouch' : 'stand', x, { face });
    struck(f.hit, f.m, M, f.how, `${an} follows up with ${f.m.name}${f.press > f.walk ? ', walking in' : ''}.`);
  };

  switch (ev.k) {
    case 'hitR': {
      const psyHit = ev.by === 'psy';
      // (crossed up on his first frame he is still turning round, on his feet: traced, 13/1 for every
      // crouching answer)
      // (turned round by the dash, his LP+HP has him on his feet from frame 3)
      struck(ev.at, psyHit ? psy : mv, psyHit && Ps ? Ps : M, ev.how === 'cr' && ev.at === 1 && !psyHit && !downF1 || turnedF1 && d === 'pb' && ev.at >= 3 ? 'hi' : ev.how, cell.title);
      break;
    }
    case 'blk': {
      const by = ev.by === 'psy' && Ps ? Ps : M, m = ev.by === 'psy' ? psy : mv;
      // (Psylocke's blade is out before frame 1, and a guard is up the frame after)
      // (a point's attack is guarded from its own first frame: out on frame 1, it keeps him on the floor)
      const face = toM(ev.at), upBack = d === 'ub' || d === 'fj' && face < 0, psyBy = ev.by === 'psy' && !!Ps;
      const mOut = psyBy || !m ? null : Math.min(...by.steps.filter(s => Array.isArray(s.an) && m.anim.some(q => q[0] === (s.an as number[])[0] && q[1] === (s.an as number[])[1])).map(s => s.at));
      const jumps = upBack && !psyBy && ev.from > 1 && (mOut == null || !isFinite(mOut) || mOut > 1);
      const from = psyBy && psyOut != null ? Math.max(1, Math.min(ev.from, psyOut + (psyOut & 1))) : upBack && !jumps ? 1 : ev.from;
      const p = cutR(from);
      guardFrom(from, ev.crouch, 70, face);
      // (↖ held through a guard's start with nothing met yet: he leaves the floor as it ends, guarding in the air)
      const g1 = upBack && !jumps && !psyBy ? from + startOf(cast.D, 5, 0) + 1 : Infinity;
      // the blade hits a standing guard a second time PSY_AGAIN frames on (engine.ts: it passes over a crouch)
      const hits = [ev.at, ...(ev.by === 'psy' && !ev.crouch ? [ev.at + PSY_AGAIN] : [])], n = stunOf(m);
      for (const h of hits) {
        // the guard stun of the attack blocked (its record, guard_char_set), after its hit stop
        if (g1 < h) {
          const v = jumpX(D.id, 'ub') * face, s0 = startOf(cast.D, 6, 0), k = (t: number) => t - g1 + 1;
          const air = (a: number, b: number, an: Anim) => { if (b > a) R.put(a, b - a, an, p.x + v * k(a), { x1: p.x + v * k(b), face, ...jumpPart(D.id, k(a), k(b), 'ub') }); };
          R.cut(g1); air(g1, Math.min(h, g1 + s0), [6, 0]); air(Math.min(h, g1 + s0), h, [6, 1]);
          const hy = jumpHeight(D.id, k(h), 'ub') ?? 0;
          R.put(h, n, [6, 2], p.x + v * k(h), { y0: hy, y1: hy, hold: true, tint: 'guard', face });
          R.put(h + n, 1, [1, 5], p.x + v * k(h), { face }); jump(-1, h + n + 1, p.x + v * k(h), face);
        } else if (jumps) {
          // (off the floor before the attack is out: he jumps on, guarding in the air: measured.ts airGuard)
          R.steps = R.steps.filter(s => s.at < 1);
          const pj0 = D.preJump, v = jumpX(D.id, 'ub') * R.face, s0 = startOf(cast.D, 6, 0), k = (t: number) => t - pj0 + 1;
          R.put(1, pj0 - 1, 'jumpB', x).put(pj0, 1, 'jumpB', x + v, { e0: pj0, x1: x + 2 * v, ...jumpPart(D.id, 1, 2, 'ub') });
          const g0 = Math.max(pj0 + 1, (mOut != null && isFinite(mOut) ? mOut : ev.from) + 1), put = (a: number, b: number, an: Anim, more: Partial<Step> = {}) => { if (b > a) R.put(a, b - a, an, x + v * k(a), { x1: x + v * k(b), ...jumpPart(D.id, k(a), k(b), 'ub'), ...more }); };
          put(pj0 + 1, Math.min(h, g0), 'jumpB', { e0: pj0 + 1 }); put(Math.min(h, g0), Math.min(h, g0 + s0), [6, 0]); put(Math.min(h, g0 + s0), h, [6, 1]);
          const kh = k(h), hy = jumpHeight(D.id, kh, 'ub') ?? 0;
          R.put(h, n, [6, 2], x + v * kh, { y0: hy, y1: hy, hold: true, tint: 'guard' });
          R.put(h + n, 1, [1, 5], x + v * kh); jump(-1, h + n + 1, x + v * kh, R.face);
        } else {
        R.cut(h); R.put(h, n, ev.crouch ? 'cguardHit' : 'guardHit', p.x, { tint: 'guard', face });
        if (upBack) { const e = airBack(h + n, p.x, face); jump(-1, e.t, e.x, face); }
        else if (h === hits[hits.length - 1] && (d === 'xg' || d === 'tech' || d === 'srk')) {
          // (the guard's end, then what he holds: on his way back, turned round, → walks him off)
          const end = startOf(cast.D, 5, ev.crouch ? 6 : 2) + 1, t = h + n + end;
          R.put(h + n, end, [5, ev.crouch ? 6 : 2], p.x, { face });
          if (d === 'srk') R.put(t, 60, 'crouch', p.x, { face });
          else if (face < 0) { const v = walkPace(D.id, 'b'); R.put(t, 60, 'walkB', p.x + v, { x1: p.x + 61 * v, face }); }
          else walkOn(t, 60, p.x, 1);
        }
        else R.put(h + n, 50, ev.crouch ? 'cguard' : 'guard', p.x, { face });
        }
        const sp = sparkAt(m, by, h, hurtOf(ev.crouch, true), ev.crouch ? 30 : 60);
        sparks.push({ at: h, n: 10, x: sp.x, y: sp.y, kind: 'guard' });
      }
      if (ev.pb && by === M) {
        // the attacker's move goes on as he slides (measured.ts: guard_back_tbl's 27 frames, 212 dots, from the
        // second frame after the guard's hit stop); the guard is held all the way (traced: 39 frames), no end
        const n = GUARD_BACK.length + 1;
        R.cut(ev.at); R.put(ev.at, n, ev.crouch ? 'cguardHit' : 'guardHit', p.x, { tint: 'guard', face }).put(ev.at + n, 50, ev.crouch ? 'crouch' : 'stand', p.x, { face });
        labels.push({ at: guardBackFrom(ev.at, 10), n, text: 'Push block: the attacker slides away (act_guard_back).' });
      } else if (ev.pb) {
        // (from the second frame after the guard's hit stop, guard_back_tbl's 27 frames, 212 dots)
        const t = guardBackFrom(ev.at, 10), who = by, q = who.pos(t), n = GUARD_BACK.length;
        who.cut(t);
        if (who === Ps) who.put(t, 30, 'leave', q.x, { x1: q.x + 300, y1: 120 });
        else { const xe = Math.min(205, q.x + (q.x >= p.x ? 1 : -1) * guardBackAt(n)); who.put(t, n, 'guardHit', q.x, { x1: xe }).put(t + n, 50, 'stand', xe); }
        labels.push({ at: t, n, text: 'Push block: the attacker slides away (act_guard_back).' });
      } else labels.push({ at: ev.at, n: 30, text: cell.title });
      break;
    }
    case 'thrR': case 'tech': {
      // a tech's at is the break; it grabs on ev.grab
      const g = ev.k === 'tech' ? ev.grab : ev.at;
      const p0 = cutR(g), mx = M.pos(g).x;
      // held: pulled in to arm's length while the thrower freezes (where the game puts him is in the
      // throw's own data, not read here)
      const p = { ...p0, x: mx + (p0.x >= mx ? 1 : -1) * Math.min(Math.abs(p0.x - mx), 44) };
      R.put(g, 10, 'held', p0.x, { x1: p.x, tint: 'hit' });
      if (ev.k === 'thrR') {
        R.put(ev.at + 10, 14, 'held', p.x, { x1: p.x - 10, y1: 20 }).knock(ev.at + 24, { x: p.x - 10, y: 20 }, mx >= p.x ? -1 : 1, mx >= p.x ? 1 : -1, { h: 40, d: 80 });
        labels.push({ at: ev.at, n: 40, text: cell.title });
      } else {
        const t = ev.at; M.cut(t);
        R.put(g + 10, t - g - 10, 'held', p.x).put(t, 24, 'tech', p.x, { x1: p.x - 50 }).put(t + 24, 40, 'stand', p.x - 50);
        M.put(t, 26, 'tech', mx, { x1: mx + 50 }).put(t + 26, 40, 'stand', mx + 50);
        sparks.push({ at: t, n: 12, x: (p.x + mx) / 2, y: 60, kind: 'tech' });
        labels.push({ at: t, n: 30, text: 'Teched: both knocked apart (pl_catch_escape).' });
      }
      break;
    }
    case 'thrM': {
      const p = cutR(ev.at), q = M.cut(ev.at), thr = PM.grab[D.id]?.split('/').map(Number) as [number, number] | undefined ?? throwOf(D.id), key = `${thr[0]}/${thr[1]}`, then = PM.next[D.id]?.[key]?.split('/').map(Number) as [number, number] | undefined;
      // (some turn round as they grab, and some throws go on into another animation: pair_motion.json)
      const tf: 1 | -1 = PM.turn[D.id]?.includes(key) ? -1 : 1, nOf = (g: [number, number]) => { const z = animAt(cast.D.C, g[0], g[1]); return z ? chainOf(cast.D.C, z).frames.reduce((n, f) => n + dur(f), 0) : 52; };
      const n1 = nOf(thr), n2 = then ? nOf(then) : 0;
      R.put(ev.at, n1, thr, p.x, { face: tf }); if (then) R.put(ev.at + n1, n2, then, p.x, { face: tf });
      R.put(ev.at + n1 + n2, 40, 'stand', p.x);
      M.put(ev.at, 10, 'held', q.x, { tint: 'hit', y0: q.y, y1: 0 }).put(ev.at + 10, 14, 'held', q.x, { x1: q.x + 10, y1: 30 })
        .knock(ev.at + 24, { x: q.x + 10, y: 30 }, 1, -1, { h: 40, d: 80 });
      if (Ps) (Ps as Track).cut(ev.at);
      labels.push({ at: ev.at, n: 40, text: cell.title });
      break;
    }
    case 'hitM': case 'trade': {
      // (a trade with no second frame: both on its frame)
      const then = ev.k === 'trade' ? ev.then ?? ev.at : ev.at;
      const q = M.cut(ev.at), by = ev.k === 'hitM' ? ev.by : d === 'mash' ? 'jab' : 'rev', m = by === 'jab' ? jab : by === 'chp' ? D.crHP : rev;
      if (by === 'jab' && jab) { const e = ev.at - jab.startup + 1 + jab.total; R.cut(e); R.put(e, 60, 'crouch', R.pos(e).x); }
      const sp = meet(m?.hit ?? [], { x: body(ev.at), y: R.pos(ev.at).y }, faceAt(R, ev.at), q.y > 8 ? A.jump : A.stand, q, faceAt(M, ev.at), 50);
      // (the crouching HP by its own record: a flinch where it doesn't launch)
      const flinch = by === 'jab' || by === 'chp' && !!m && ![1, 2, 4].includes(m.react);
      if (flinch && q.y < 8) M.react(ev.at, lowM(ev.at - 1) ? 'hitCr' : 'hitHi', q, q.x >= R.pos(ev.at).x ? 1 : -1, q.x >= R.pos(ev.at).x ? -1 : 1, 11,
        // (↙ held after it, unless he waits on ←)
        (t, x1, f) => { M.put(t, 60, backFrom != null ? 'stand' : 'crouch', x1, { face: f }); });
      else M.knock(ev.at, q, q.x >= R.pos(ev.at).x ? 1 : -1, q.x >= R.pos(ev.at).x ? -1 : 1, { h: by === 'rev' ? 70 : 25, d: 60 });
      sparks.push({ at: ev.at, n: 12, x: sp.x, y: sp.y, kind: 'hit' });
      if (ev.k === 'trade') {
        const hitter = Ps ?? M, y = R.pos(then).y;
        struck(then, Ps ? psy : mv, hitter, y > 8 ? 'air' : crouchingAt(then - 1) ? 'cr' : 'hi', cell.title);
      }
      labels.push({ at: ev.at, n: 30, text: cell.title });
      break;
    }
    case 'hitPsy': {
      if (Ps) {
        const T = Ps as Track, q = T.cut(ev.at);
        T.knock(ev.at, q, 1, -1, { h: 50, d: 50 });
        sparks.push({ at: ev.at, n: 12, x: (q.x + R.pos(ev.at).x) / 2, y: 60, kind: 'hit' });
      }
      labels.push({ at: ev.at, n: 26, text: `${D.rev?.name ?? 'The reversal'} hits Psylocke…` });
      punish(ev.then);
      break;
    }
    case 'punish': {
      if (ev.blocked != null) {
        // (the mash's jab by its own start-up; the stun by the record he blocks)
        const dm = d === 'tech' ? step : d === 'mash' ? jab : rev, b = d === 'mash' && jab ? 1 + jab.startup : ev.blocked, q = M.cut(b - 2);
        const br = dm && hitOf(cast.D.C, dm.anim[0][0], dm.anim[0][1], false), n = br ? guardTime(br.rec) : 18;
        M.put(b - 2, 2, 'guard', q.x).put(b, n, 'guardHit', q.x, { tint: 'guard' }).put(b + n, 30, 'stand', q.x);
        const sp = meet(dm?.hit ?? [], R.pos(b), faceAt(R, b), A.sGuard, q, faceAt(M, b), 60);
        sparks.push({ at: b, n: 10, x: sp.x, y: sp.y, kind: 'guard' });
        labels.push({ at: b, n: 20, text: `${an} blocks.` });
      } else labels.push({ at: 6, n: Math.max(10, ev.at - 14), text: cell.title });
      if (fu === undefined) punish(ev.at);
      break;
    }
    case 'arm': {
      // the armour takes it (pl_dmg.c armor_ck): the spark, no flinch, 6 frames more freeze for the
      // defender (armor_hit_wait), then what he was doing goes on
      const by = ev.by === 'psy' && Ps ? Ps : M, m = ev.by === 'psy' ? psy : mv;
      const sp = sparkAt(m, by, ev.at, hurtOf(crouchingAt(ev.at - 1), false), ev.how === 'hi' ? 64 : 22);
      sparks.push({ at: ev.at, n: 12, x: sp.x, y: sp.y, kind: 'hit', armour: true, by: by === Ps ? 'assist' : 'point' });
      labels.push({ at: ev.at, n: 24, text: `Armour: ${dn} takes the hit with no flinch, frozen 6 frames longer, then goes on.` });
      if (ev.back) {
        const b = ev.back, dm = b.by === 'jab' ? jab : b.by === 'step' ? step : rev, q = M.cut(b.at), rp = { x: body(b.at), y: R.pos(b.at).y };
        if (b.by === 'jab' && jab) { const e = b.at - jab.startup + 1 + jab.total; R.cut(e); R.put(e, 60, 'crouch', R.pos(e).x); }
        const dir: 1 | -1 = q.x >= rp.x ? 1 : -1;
        M.react(b.at, 'hitHi', q, dir, (-dir) as 1 | -1, 14);
        const s2 = meet(dm?.hit ?? [], rp, faceAt(R, b.at), A.stand, q, faceAt(M, b.at), 60);
        sparks.push({ at: b.at, n: 12, x: s2.x, y: s2.y, kind: 'hit' });
        labels.push({ at: b.at, n: 30, text: cell.title });
      } else if (ev.brk != null) {
        // the move's second hit breaks the armour: a hit, with hitstun, from there
        const b = ev.brk, sp2 = sparkAt(mv, M, b, hurtOf(crouchingAt(b - 1), false), ev.how === 'hi' ? 64 : 22);
        R.react(b, ev.how === 'lo' ? 'hitLo' : ev.how === 'cr' ? 'hitCr' : 'hitHi', cutR(b), away(b, M), toM(b), Math.max(11, stunOf(mv)));
        sparks.push({ at: b, n: 12, x: sp2.x, y: sp2.y, kind: 'hit' });
        labels.push({ at: b, n: 30, text: cell.title });
      } else labels.push({ at: ev.at + 24, n: 30, text: cell.title });
      break;
    }
    case 'race': labels.push({ at: 4, n: 30, text: cell.title }); break;
    case 'esc': case 'none': labels.push({ at: 6, n: 30, text: cell.title }); break;
  }

  if (fu) followUp(fu);

  // ---- the scene: names to animations, frame 1 at `free` ----
  const tracks: [Track | null, Cast | null, boolean][] = [[Ps, cast.psy, false], [M, cast.A, false], [R, cast.D, true]];
  const first = Math.min(...tracks.flatMap(([t]) => t ? t.steps.map(s => s.at) : [0]), up0 - 12);
  // (a point stands where he starts from the scene's first frame on)
  for (const T of [M, R]) { const s0 = T.steps.reduce((p, q) => (q.at < p.at ? q : p), T.steps[0]); if (s0 && s0.at > first && s0.x1 == null && !s0.y0) { s0.n += s0.at - first; s0.at = first; } }
  const lead = 1 - first;
  /** names to animations, frame 1 at `free` */
  const segsOf = (steps: Step[], c: Cast): Seg[] => steps.map(s => {
    let gi: [number, number] = typeof s.an === 'string' ? GEN[s.an] ?? [0, 0] : s.an;
    if (!animAt(c.C, gi[0], gi[1])) gi = GEN[s.an === 'cguard' || s.an === 'cguardHit' ? 'crouch' : 'stand'];   // an animation this character lacks
    return { at: s.at + lead - 1, n: s.n, g: gi[0], i: gi[1], from: s.from, hold: s.hold ?? (typeof s.an === 'string' ? !LOOP.has(s.an) : true),
      x0: s.x0, x1: s.x1, y0: s.y0, y1: s.y1, arc: s.arc, face: s.face, tint: s.tint, tintN: s.tintN, ...(s.low != null ? { low: s.low } : {}),
      // (an act's animation has already moved a frame when it first shows: pl_char_move runs on the frame it is
      // set. An attack's hasn't)
      ...(s.e0 != null ? { e0: s.e0 } : s.from == null && c !== cast.psy && SHOWN_ON.has(gi[0]) ? { e0: 1 } : {}), ...(s.traced ? { traced: true } : {}) };
  }).flatMap(z => {
    // a land-wait act: its rise, its wait on the marked frame and its landing (engine.ts landWait)
    const w = landWaitOf(c.C.id, z.g, z.i);
    return w ? landWait(c.C, z.g, z.i, w, z.at, z.n, { ...z, hold: true, traced: true }) : [z];
  }).sort((p, q) => p.at - q.at);
  const actors: Actor[] = [];
  for (const [t, c, front] of tracks) {
    if (!t || !c) continue;
    const segs = segsOf(t.steps, c);
    // (the sides: the defender's team 0, the attacker's and Psylocke's 1, as engine.ts's scenes)
    const psyOf = c === cast.psy && t === Ps;
    actors.push({ C: c.C, pix: c.pix, segs, colour: 0, front, team: front ? 0 : 1, point: !psyOf, assist: psyOf });
  }
  const pt = (team: 0 | 1) => actors.findIndex(x => x.point && x.team === team), holds: Hold[] = [];
  // (a follow-up: he lets go of ← as the reversal he blocked is over for him, or as he starts for the defender,
  // and walks once his guard has ended)
  if (backFrom != null && fu) {
    const lag = fu.lag ?? 0, stun = d === 'srk' && ev.k === 'punish' && ev.blocked != null ? M.steps.filter(s => s.an === 'guardHit' && s.at < fu.walk).pop() : undefined;
    holds.push({ k: pt(1), from: backFrom, to: fu.walk - lag - 1, neutral: Math.min(fu.from - lag, stun ? stun.at + stun.n : Infinity) });
  } else if (backFrom != null) holds.push({ k: pt(1), from: backFrom, to: cell.span ?? 70 });
  if (lowFrom != null && lowFrom < lowTo) holds.push({ k: pt(1), from: lowFrom, to: lowTo, low: true });
  if (d === 'sg' || d === 'cg') holds.push({ k: pt(0), from: 1, to: 70, low: d === 'cg', screen: -1 });
  if (d === 'cg' && turnedF1) holds.pop();
  /** back on his feet after a flight, what each point holds: the defender his option's (← walks him
   *  back), the attacker ↙ after his move, or ← */
  const resume = (k: number, t: number, sx: number, f: 1 | -1, hit = false): Seg[] => {
    const at = t - lead + 1, def = k === pt(0), T = def ? R : M, c = def ? cast.D : cast.A, was = T.steps;
    T.steps = [];
    if (def && d === 'sg' && f === -1) T.put(at, 80, 'walkF', sx, { x1: sx - 80 * walkPace(D.id, 'f'), face: f });
    else if (def ? d === 'sg' : backFrom != null) { const v = walkPace(def ? D.id : A.id, 'b'); T.put(at, 80, 'walkB', sx, { x1: sx - f * 80 * v, face: f }); }
    // (nothing held: his landing plays out)
    else if (def && d === 'roll') { const n = startOf(cast.D, 1, 3); T.put(at, n, 'landF', sx, { face: f }).put(at + n, 80, 'stand', sx, { face: f }); }
    // (out of a flinch he is down already)
    else if (hit && (!def || d === 'pb')) T.put(at, 80, 'crouch', sx, { face: f });
    else if (def && !hit && (d === 'pb' || d === 'mash')) { const n = startOf(cast.D, 3, 0); T.put(at, n, 'crouchIn', sx, { face: f }).put(at + n, 80, 'crouch', sx, { face: f }); }
    else if (def) after(at, sx, f);
    else T.put(at, 11, 'crouchIn', sx, { face: f }).put(at + 11, 80, 'crouch', sx, { face: f });
    const out = segsOf(T.steps, c); T.steps = was;
    return out;
  };
  /** the mash's LP and the tech mash's → + HP, pressed on every other frame, are an air normal once he can act in the air */
  const airPress = (k: number, t: number): [number, number, number] | null => {
    const f = t - lead + 1, an = d === 'mash' ? D.jLP : d === 'tech' ? D.jHP : null;
    return k === pt(0) && an && f <= 30 && (f & 1) === (d === 'tech' ? 1 : 0) ? [an[0], an[1], jumpBackLimit(D.id, true)] : null;
  };
  /** the mash's jab that has met someone (hit_flag) goes on to the crouching medium: the next LP is the
   *  chain's (pl_act.c: chain_tbl), on the first frame after its hit stop */
  const chain = (k: number, t: number, played = t): Seg[] | null => {
    if (k !== pt(0) || d !== 'mash' || !jab || !crMP || played - lead + 1 > 30) return null;
    const p = poseAt(actors[k], t); if (!p || p.s.g !== jab.anim[0][0] || p.s.i !== jab.anim[0][1]) return null;
    const at = t - lead + 2, was = R.steps;
    R.steps = []; R.put(at, crMP.n, crMP.an, p.x, { face: p.s.face }).put(at + crMP.n, 60, 'crouch', p.x, { face: p.s.face });
    const out = segsOf(R.steps, cast.D); R.steps = was;
    return out;
  };
  return {
    actors, total: lead + (cell.span ?? 70), free: lead, holds, resume, chain, airPress,
    // (the defender's stick is the screen's: ←, ↙ and ↖ its left, → and ↗ its right)
    ...(['sg', 'cg', 'ub', 'xg', 'fj'].includes(d) ? { drift: { [pt(0)]: d === 'xg' || d === 'fj' ? 1 : -1 } as Record<number, 1 | -1> } : {}),
    // (traced on every defender: midway on frame -22; EYE_SLAM further back where Magneto's slam brought them there)
    eye: { at: Math.max(0, lead - 23), off: slam != null ? EYE_SLAM : 0 }, ...(ev.k === 'tech' ? { broke: ev.at + lead - 1 } : {}),
    sparks: sparks.map(s => ({ ...s, at: s.at + lead - 1 })),
    labels: labels.map(l => ({ ...l, at: l.at + lead - 1 })),
  };
}
