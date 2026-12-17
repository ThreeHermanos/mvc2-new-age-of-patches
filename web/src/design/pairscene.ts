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
import { animAt, chain, dur, type CharData } from '../moves/model';
import type { Actor, Scene, Seg, Spark } from './Duel';
import { PB_PRESS, PSY_AT, PSY_LATE, THR, isCharge, framesOf, jumpHeight, slots, type Box, type Cell, type MoveInfo, type Pair, type Profile } from './allchars';
import { landWait } from './engine';
import { boxContacts } from './boxstep';
import { GUARD_BACK, guardBackAt, guardBackFrom, landWaitFlight, landWaitOf, walkPace } from './profile';

type Anim = string | [number, number];
/** the engine's animations every character has, by group and index */
const GEN: Record<string, [number, number]> = {
  floor: [13, 26], lying: [13, 31], getup: [17, 0], stand: [0, 0], walkF: [0, 2], walkB: [0, 3], crouch: [3, 1],
  guard: [5, 0], guardHit: [5, 3], cguard: [5, 4], cguardHit: [5, 7], jumpN: [1, 0], jumpF: [1, 1], jumpB: [1, 2],
  hitHi: [13, 0], hitLo: [13, 3], hitCr: [13, 6], swept: [13, 9], knock: [13, 17], fallK: [13, 22], airRec: [13, 30],
  held: [16, 0], tech: [13, 33], dash: [2, 0], backdash: [2, 1], sjump: [1, 7], fall: [1, 9],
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
const LOOP = new Set(['stand', 'walkF', 'walkB', 'crouch', 'guard', 'cguard', 'guardHit', 'cguardHit', 'held', 'knock', 'fall', 'lying', 'sjump', 'airdash', 'jumpIn', 'leave']);

/** a character's own animation for a named item of its groups (the first that matches) */
function named(id: number, re: RegExp): [number, number] | null {
  for (const g of window.MVC2_ANIM_GROUPS?.[id]?.groups ?? []) for (const it of g.items) if (re.test(it.name) && it.anims.length) return it.anims[0];
  return null;
}

interface Step { at: number; n: number; an: Anim; x0: number; x1?: number; y0?: number; y1?: number; arc?: number; face: 1 | -1; tint?: Seg['tint']; tintN?: number; from?: number; hold?: boolean }
type Pos = { x: number; y: number };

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
      const fr = chain(C, ptr).frames;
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
  react(at: number, an: string, p: Pos, dir: 1 | -1, face: 1 | -1, n: number) {
    return this.put(at, n, an, p.x, { x1: p.x + dir * 16, y0: p.y, y1: 0, face, tint: 'hit' }).put(at + n, 60, an === 'hitCr' ? 'crouch' : 'stand', p.x + dir * 16, { face });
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
/** the jump animation's pre-jump frames (frame byte 1, bit 0): where the air frames start */
function preJumpIdx(C: CharData, g: number, i: number) {
  const p = animAt(C, g, i); if (!p) return 0;
  let k = 0; for (const f of chain(C, p).frames) { if (parseInt(f[2].substr(2, 2), 16) & 1) k++; else break; }
  return k;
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
export interface PairScene extends Scene { free: number; note?: string }

const RX = -40;

/** a cell of A (setting up) against D (waking up) as a scene; Psylocke is A's partner */
export function pairScene(cell: Cell, A: Profile, D: Profile, P: Pair, psy: MoveInfo | null, cast: { A: Cast; D: Cast; psy: Cast | null }): PairScene {
  const S = build(cell, A, D, P, psy, cast, 0), ev = cell.ev;
  if (ev.k !== 'punish') return S;
  // a punish is drawn hitting where the boxes meet (boxstep.ts): a move whose hit is a shot (Magneto's
  // s.HP blast) reaches the defender frames after its start-up says, so it starts sooner, by the
  // fewest frames that have its boxes meet him on the frame (where none do, as it was)
  const meetsAt = (X: PairScene) => {
    const at = ev.at + X.free - 1, a = X.actors.findIndex(x => x.team === 1 && x.point);
    return boxContacts(X).find(c => c.att === a && c.at >= at - 8)?.at === at;
  };
  if (meetsAt(S)) return S;
  for (let early = 1; early <= 8; early++) { const T = build(cell, A, D, P, psy, cast, early); if (meetsAt(T)) return T; }
  return S;
}

/** pairScene's scene, the punish started `early` frames sooner */
function build(cell: Cell, A: Profile, D: Profile, P: Pair, psy: MoveInfo | null, cast: { A: Cast; D: Cast; psy: Cast | null }, early: number): PairScene {
  // (a measured hit whose cell's damage went both ways is labelled a trade (test_wakeup_all.py): it
  // keeps the hit's own fields, and is drawn as that hit)
  const e0 = cell.ev as Cell['ev'] & { by?: string; how?: string };
  const a = cell.a, d = cell.d, ev = (e0.k === 'trade' && e0.how ? { ...e0, k: 'hitR' } : e0) as Cell['ev'], tr = cell.tr;
  /** a reversal ending in up comes out on frame 2 from the jump start without True Reversals */
  const chg = d === 'srk' && !tr && !!D.rev && isCharge(D.rev.input);
  const M = new Track(-1), R = new Track(1), sparks: Spark[] = [], labels: { at: number; n: number; text: string }[] = [];
  let Ps = null as Track | null;
  const an = A.name, dn = D.name;
  const L = A.low, shp = A.sHP;
  /** the move a strike option attacks with, and the spacing it is done from */
  const strike: Record<string, [MoveInfo | null, number | null]> = {
    meaty: [L, P.gLow], late: [L, P.gLow], shk: [A.sHK, P.gShk], slp: [A.sLP, P.gSlp], ovh: [A.ovh, P.gOvh], ioh: [A.ioh?.m ?? null, P.gIoh],
    tjf: [A.jLK, null], tjx: [A.jHK ?? A.jLK, null], tje: [L, null], thr1: [shp, P.thrA], thr4: [shp, P.thrA], psy: [psy, null], dashpsy: [psy, null], bait: [null, null],
  };
  const [mv, gap0] = strike[a] ?? [null, null];
  const gap = gap0 ?? 60, ax = Math.min(205, RX + Math.max(gap, 24));
  /** the frame the attacker's attack is first out (what a guard waits for) */
  let out: number | null = null;
  const LAND = 4, tjeAt = L ? LAND + L.startup - 1 : 4;

  // ---- the attacker, up to the event ----
  const psylocke = (x: number) => {
    if (!psy) return;
    // active on PSY_AT, later after Magneto's slam for some defenders (PSY_LATE, measured)
    const at = PSY_AT + (A.id === 0x2C ? PSY_LATE[D.slug] ?? 0 : 0) + 1 - psy.startup;
    Ps = new Track(-1)
      .put(at - 20, 20, 'jumpIn', x + 200, { x1: x, y0: 64, y1: 0, arc: 20 })
      .move(at, psy, x, { arc: 50 })
      .put(at + psy.total, 10, 'land', x).put(at + psy.total + 10, 30, 'leave', x, { x1: x + 300, y1: 120 });
  };
  /** the tri-jump (an 8-way air dash down-forward from a super jump), as engine.ts draws Magneto's */
  const tri = (land: number, attack: boolean, cross: boolean) => {
    const top = cross ? RX + 80 : RX + 140, dash = named(A.id, /^Air dash/) ?? 'fall', jm = cross ? A.jHK ?? A.jLK : A.jLK;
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
  switch (a) {
    case 'meaty': case 'shk': case 'slp': case 'ovh': {
      if (!mv) break;
      const at = 2 - mv.startup;
      M.put(Math.min(-40, at - 2), at - Math.min(-40, at - 2), 'stand', ax).move(at, mv, ax).put(at + mv.total, 80, 'stand', ax); out = 1; break;
    }
    // (held back, the guard starts with the low's first frame, flagged as an attack from it: trace
    // late_sg, Ryu in 5/0 from the cr.LK's start on 5)
    case 'late': if (L) { M.put(-40, 44, 'stand', ax).move(5, L, ax).put(5 + L.total, 60, 'stand', ax); out = 5; } break;
    case 'ioh': {
      const io = A.ioh; if (!io) break;
      // pressed on the jump's first frame in the air, so that it is active on frame 1
      const press = 2 - io.at, up = press - A.preJump, air = airTime(A.id), land = press + air - 1;
      const pj = preJumpIdx(cast.A.C, 1, 0);
      M.put(-40, up + 40, 'stand', ax).put(up, A.preJump, 'jumpN', ax)
        .move(press, io.m, ax, { n: Math.min(io.m.total, air), ...arcPart(A.id, 1, Math.min(io.m.total, air)) } as Partial<Step>);
      if (io.m.total < air) M.put(press + io.m.total, air - io.m.total, 'jumpN', ax, { from: pj + 1, ...arcPart(A.id, io.m.total, air) });
      M.put(land + 1, 60, 'stand', ax); out = 1; break;
    }
    case 'tjf': tri(RX + 60, true, false); out = 1; break;
    // a cross-up hits with the back of the kick's boxes (it still faces the way it jumped), which
    // reach only a little behind: on frame 1 the attacker is just past the defender's origin
    case 'tjx': tri(RX - 26, true, true); out = 1; break;
    case 'tje': tri(RX + 58, false, false); out = tjeAt; break;
    case 'thr4': {
      const tx = Math.max(RX + 24, RX + (P.thrA ?? 48) - 4), thr = throwOf(A.id);
      M.put(-40, 30, 'stand', tx + 52).put(-10, 14, 'walkF', tx + 52, { x1: tx });
      if (ev.k === 'thrR' || ev.k === 'tech') M.put(THR, 72, thr, tx);
      else if (shp) { M.move(THR, shp, tx).put(THR + shp.total, 30, 'stand', tx); out = THR + shp.startup - 1; }
      break;
    }
    case 'thr1': {
      const tx = Math.max(RX + 24, RX + (P.thrA ?? 48) - 4);
      M.put(-40, 41, 'stand', tx); if (shp) { M.move(1, shp, tx).put(1 + shp.total, 30, 'stand', tx); out = shp.startup; } break;
    }
    case 'bait': {
      // waiting where what the defender does reaches his guard (it is blocked), or 70 dots away
      const dm = d === 'tech' ? D.stepHP : d === 'srk' && (tr || chg) ? D.rev?.m : d === 'mash' ? D.crLP : null;
      const reach = dm?.hit.length ? maxF(dm.hit) + maxF(A.sGuard) - 10 : 70;
      M.put(-40, 110, 'stand', RX + Math.max(30, Math.min(110, reach))); break;
    }
    case 'psy': M.put(-40, 110, 'stand', RX + 150); psylocke(RX + 62); out = 1; break;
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
  let x = RX;
  R.put(up0 - 12, 12, 'floor', RX).put(up0, D.getUp, 'getup', RX, { tint: 'inv' });
  labels.push({ at: up0, n: D.getUp, text: `${dn} gets up (${D.getUp} frames): can't be hit or thrown until it ends.` });
  labels.push({ at: 1, n: 12, text: cross ? `Frame 1: ${an} is behind ${dn} now, so "back" is toward ${a === 'dashpsy' ? 'the blade' : an}.` : a === 'thr1' ? `Frame 1: ${dn} can't be thrown yet, so ${an}'s →+HP comes out as ${shp?.name ?? 's.HP'}.` : `Frame 1: ${dn}'s first free frame.` });
  const toM = (t: number): 1 | -1 => M.pos(t).x >= R.pos(t).x ? 1 : -1;
  const away = (t: number, by: Track): 1 | -1 => by.pos(t).x >= R.pos(t).x ? -1 : 1;
  const guardFrom = (from: number, crouch: boolean, upto = 70, face: 1 | -1 = R.face) => { R.put(from, upto - from, crouch ? 'cguard' : 'guard', R.pos(from).x || x, { face }); };
  const air = airTime(D.id), pj = preJumpIdx(cast.D.C, 1, 0);
  const jump = (dir: 0 | 1 | -1) => {
    const anj = dir === 0 ? 'jumpN' : dir > 0 ? 'jumpF' : 'jumpB', end = x + dir * 120;
    R.put(1, D.preJump, anj, x).put(1 + D.preJump, air, anj, x, { from: pj, x1: end, ...arcPart(D.id, 0, air) })
      .put(1 + D.preJump + air, 40, 'stand', end, { face: M.pos(1 + D.preJump + air).x >= end ? 1 : -1 });
  };
  const step = D.stepHP, rev = D.rev?.m ?? null, jab = D.crLP, dStep = stepOf(cast.D.C, step);
  /** the defender's walking pace forwards and back, dots a frame (profile.ts: walk_spd_tbl, or measured) */
  const wf = walkPace(D.id, 'f'), wb = walkPace(D.id, 'b');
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
  switch (d) {
    case 'sg': if (out) { if (out > 1) R.put(1, out - 1, 'walkB', x, { x1: x - (out - 1) * wb }); guardFrom(out, false); } else R.put(1, 70, 'walkB', x, { x1: x - 70 * wb }); break;
    case 'cg': if (out) { if (out > 1) R.put(1, out - 1, 'crouch', x); guardFrom(out, true); } else R.put(1, 70, 'crouch', x); break;
    case 'xg': if (cross) guardFrom(1, false); else R.put(1, 70, 'walkF', x, { x1: x + 70 * wf }); break;
    case 'ub': if (out && out <= D.preJump) { if (out > 1) R.put(1, out - 1, 'jumpB', x); guardFrom(out, false); } else jump(-1); break;
    case 'nj': jump(0); break;
    case 'fj': jump(1); break;
    case 'tech': R.put(1, 4, 'walkF', x, { x1: x + 4 * wf }); if (step) R.move(5, step, x + 4 * wf).put(5 + step.total, 40, 'stand', x + 4 * wf + dStep); break;
    case 'pb': {
      // a blocked hit is push-blocked; with nothing blocked LP+HP in a crouch is the cr.HP (allchars.ts)
      const ch = D.crHP;
      if (ev.k === 'blk' || (out === 1 && ev.k === 'hitR')) guardFrom(1, true);
      else if (ch) R.put(1, PB_PRESS - 1, 'crouch', x).move(PB_PRESS, ch, x).put(PB_PRESS + ch.total, 50, 'crouch', x);
      else R.put(1, 70, 'crouch', x);
      break;
    }
    case 'srk': if ((tr || chg) && rev) {
        // an act that waits on a frame for the ground (profile.ts landWaitOf: the Shoryukens) rises,
        // waits and lands as its act's speeds carry it; the rest play their animation where they are
        const lw = landWaitOf(D.id, rev.anim[0][0], rev.anim[0][1]);
        const n = lw ? landWaitLength(cast.D.C, rev.anim[0][0], rev.anim[0][1], lw) : rev.total, fx = lw ? Math.round(landWaitFlight(lw).x) : 0;
        R.move(1, rev, x, { tint: 'inv', tintN: rev.inv, n }).put(1 + n, 40, 'stand', x + fx);
        if (lw) flight = landWait(cast.D.C, rev.anim[0][0], rev.anim[0][1], lw, 1, n, { at: 1, n, g: rev.anim[0][0], i: rev.anim[0][1], hold: true, x0: x, face: R.face });
      } else R.put(1, 70, 'crouch', x); break;
    case 'mash': {
      // the mash presses LP on the even frames: he crouches on 1 and the first jab starts on 2
      // (allchars.ts, measured in every all-pairs mash cell that jabbed)
      if (!jab) { R.put(1, 70, 'crouch', x); break; }
      R.put(1, 1, 'crouch', x);
      let t = 2;
      for (; t + jab.total < 70; t += jab.total) R.move(t, jab, x);
      R.put(t, 40, 'crouch', x); break;
    }
  }

  // ---- where a spark lands: the front of the hit box, at the height where it meets the hurt box ----
  const sparkAt = (m: MoveInfo | null, by: Track, t: number, hurt: Box[], dflt: number) =>
    meet(m?.hit ?? [], by.pos(t), faceAt(by, t), hurt, { x: body(t), y: R.pos(t).y }, faceAt(R, t), dflt);
  const hurtOf = (crouch: boolean, guarding: boolean) => guarding ? (crouch ? D.cGuard : D.sGuard) : crouch ? D.crouch : D.stand;
  const crouchingAt = (t: number) => { const s = R.at(t); return !!s && (s.an === 'crouch' || s.an === 'cguard' || (Array.isArray(s.an) && jab != null && s.an === jab.anim[0])); };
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

  switch (ev.k) {
    case 'hitR': {
      const by = ev.by === 'psy' && Ps ? Ps : M, m = ev.by === 'psy' ? psy : mv;
      const crouch = ev.how === 'cr' || ev.how === 'lo' && crouchingAt(ev.at - 1);
      const sp = sparkAt(m, by, ev.at, hurtOf(crouchingAt(ev.at - 1), false), ev.how === 'lo' || ev.how === 'cr' ? 22 : 64);
      const dir = away(ev.at, by), face = toM(ev.at), p = cutR(ev.at);
      if (ev.how === 'air') R.knock(ev.at, p, dir, face, { h: 30 });
      else if (m && m.react === 4) R.swept(ev.at, p, face);
      else if (m && (m.react === 1 || m.react === 2)) R.knock(ev.at, p, dir, face, { h: 45, recover: m.react === 1 });
      else R.react(ev.at, ev.how === 'lo' ? 'hitLo' : crouch ? 'hitCr' : 'hitHi', p, dir, face, Math.max(11, stunOf(m)));
      sparks.push({ at: ev.at, n: 12, x: sp.x, y: sp.y, kind: 'hit' });
      labels.push({ at: ev.at, n: 30, text: cell.title });
      break;
    }
    case 'blk': {
      const by = ev.by === 'psy' && Ps ? Ps : M, m = ev.by === 'psy' ? psy : mv;
      const p = cutR(ev.from), face = toM(ev.at);
      guardFrom(ev.from, ev.crouch, 70, face);
      R.cut(ev.at); R.put(ev.at, 16, ev.crouch ? 'cguardHit' : 'guardHit', p.x, { tint: 'guard', face }).put(ev.at + 16, 50, ev.crouch ? 'cguard' : 'guard', p.x, { face });
      const sp = sparkAt(m, by, ev.at, hurtOf(ev.crouch, true), ev.crouch ? 30 : 60);
      sparks.push({ at: ev.at, n: 10, x: sp.x, y: sp.y, kind: 'guard' });
      if (ev.pb) {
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
      const p = cutR(ev.at), q = M.cut(ev.at), thr = throwOf(D.id);
      R.put(ev.at, 52, thr, p.x).put(ev.at + 52, 40, 'stand', p.x);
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
      if (by === 'jab' && q.y < 8) M.react(ev.at, 'hitHi', q, q.x >= R.pos(ev.at).x ? 1 : -1, q.x >= R.pos(ev.at).x ? -1 : 1, 11);
      else M.knock(ev.at, q, q.x >= R.pos(ev.at).x ? 1 : -1, q.x >= R.pos(ev.at).x ? -1 : 1, { h: by === 'rev' ? 70 : 25, d: 60 });
      sparks.push({ at: ev.at, n: 12, x: sp.x, y: sp.y, kind: 'hit' });
      if (ev.k === 'trade') {
        const p = cutR(then), hitter = Ps ?? M;
        R.knock(then, p, away(then, hitter), toM(then), { h: 20, d: 50 });
        sparks.push({ at: then, n: 12, x: (p.x + hitter.pos(then).x) / 2, y: Math.max(40, p.y + 30), kind: 'hit' });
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
        const b = ev.blocked, q = M.cut(b - 2);
        M.put(b - 2, 2, 'guard', q.x).put(b, 18, 'guardHit', q.x, { tint: 'guard' }).put(b + 18, 30, 'stand', q.x);
        const dm = d === 'tech' ? step : rev, sp = meet(dm?.hit ?? [], R.pos(b), faceAt(R, b), A.sGuard, q, faceAt(M, b), 60);
        sparks.push({ at: b, n: 10, x: sp.x, y: sp.y, kind: 'guard' });
        labels.push({ at: b, n: 20, text: `${an} blocks.` });
      } else labels.push({ at: 6, n: Math.max(10, ev.at - 14), text: cell.title });
      punish(ev.at);
      break;
    }
    case 'arm': {
      // the armour takes it (pl_dmg.c armor_ck): the spark, no flinch, 6 frames more freeze for the
      // defender (armor_hit_wait), then what he was doing goes on
      const by = ev.by === 'psy' && Ps ? Ps : M, m = ev.by === 'psy' ? psy : mv;
      const sp = sparkAt(m, by, ev.at, hurtOf(crouchingAt(ev.at - 1), false), ev.how === 'hi' ? 64 : 22);
      sparks.push({ at: ev.at, n: 12, x: sp.x, y: sp.y, kind: 'hit' });
      R.freeze(ev.at, 6, cast.D.C);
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

  // ---- the scene: names to animations, frame 1 at `free` ----
  const tracks: [Track | null, Cast | null, boolean][] = [[Ps, cast.psy, false], [M, cast.A, false], [R, cast.D, true]];
  const first = Math.min(...tracks.flatMap(([t]) => t ? t.steps.map(s => s.at) : [0]), up0 - 12);
  const lead = 1 - first;
  const actors: Actor[] = [];
  for (const [t, c, front] of tracks) {
    if (!t || !c) continue;
    const segs: Seg[] = t.steps.map(s => {
      let gi: [number, number] = typeof s.an === 'string' ? GEN[s.an] ?? [0, 0] : s.an;
      if (!animAt(c.C, gi[0], gi[1])) gi = GEN[s.an === 'cguard' || s.an === 'cguardHit' ? 'crouch' : 'stand'];   // an animation this character lacks
      return { at: s.at + lead - 1, n: s.n, g: gi[0], i: gi[1], from: s.from, hold: s.hold ?? (typeof s.an === 'string' ? !LOOP.has(s.an) : true),
        x0: s.x0, x1: s.x1, y0: s.y0, y1: s.y1, arc: s.arc, face: s.face, tint: s.tint, tintN: s.tintN };
    }).flatMap(z => {
      // a land-wait act: its rise, its wait on the marked frame and its landing (engine.ts landWait)
      const w = landWaitOf(c.C.id, z.g, z.i);
      return w ? landWait(c.C, z.g, z.i, w, z.at, z.n, { ...z, hold: true, traced: true }) : [z];
    }).sort((p, q) => p.at - q.at);
    // (the sides: the defender's team 0, the attacker's and Psylocke's 1, as engine.ts's scenes)
    const psyOf = c === cast.psy && t === Ps;
    actors.push({ C: c.C, pix: c.pix, segs, colour: 0, front, team: front ? 0 : 1, point: !psyOf, assist: psyOf });
  }
  return {
    actors, total: lead + 70, free: lead,
    sparks: sparks.map(s => ({ ...s, at: s.at + lead - 1 })),
    labels: labels.map(l => ({ ...l, at: l.at + lead - 1 })),
  };
}
