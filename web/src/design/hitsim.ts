/* The game's rules for what a contact does, played over an explorer scene (engine.ts sceneOf).
   The scene's contacts (its hits, guards and throws) stay on their frames, which are measured;
   around each one both fighters move as the game moves them. tools/simulate.py scores the result
   against Flycast traces of every cell (docs/media-simulation.md).

   - Hit stop: both fighters freeze for the hit record's hit_stop (byte 5). The attacker's
     animation and motion stop for hit_stop frames, except frames with a jump code (cg_prm bit 7),
     whose animation plays on (his place still holds: scene.ts poseAt m): each hit stop frame on
     one whose low bits are n then steps back n - 1 frames and starts it again (pl_frame_jump). The
     defender stops for one frame more (a thrown fighter doesn't). Their later segments start
     that much later; before a later contact of theirs, the segments between give the frames
     back, latest first, so that contact keeps its frame.
   - Reaction: a ground hit plays the group 13 animation dm_char_set picks from the record and
     lasts as long as that animation.
   - Shake: a hit moves the defender a dot each hit stop frame (dm_ko_shake): forwards, or back
     where bit (hit_stop & 31) of 0xCCCCCCCC is set; the last offset stays.
   - Slide: a ground hit or guard steps the defender along the attacker's facing by the record's
     step table (guard_back_set's back_step_tbl, dots a frame): a guard from the first frame after
     the hit stop, a hit from the second, until his next hit or guard sets its own. It takes the place of the scene's own slide, and the
     defender's later segments move by the difference.
   - Marks: a spark carries the record's hit mark (byte 0x0B); the fighter hit doesn't flash. */
import { animAt, chain, dur, type CharData } from '../moves/model';
import { poseAt, type Actor, type Scene, type Seg, type Spark } from './scene';
import { guardBackFrom } from './profile';
import GT from './game_tables.json';
import { blowLevel } from './blow';

/** guard_back_set's back_step_tbl: dots a frame */
export const BACK_STEPS = (GT.back_step_tbl as number[][]).map(l => l.slice(0, l.indexOf(-1) < 0 ? l.length : l.indexOf(-1)));
/** a contact with no record: a throw's grab, whose freeze each thrower's own catch set-up sets
 *  (TBL_CATCH_SET: s_pl2c.c pl2c_catch_set, s_pl00.c nml_p_set and the rest: hit_stop = 10, the
 *  value 160 sites in the character code set) */
export const HIT_STOP = 10;
/** a hit or guard mark shows from the frame after the contact (measured) */
export const MARK_DELAY = 1;
/** a ground reaction's length by its level (13/0 to 13/2, and the same three standing hit high and
 *  crouching), every character's */
const REACT_LEN = [11, 18, 24];
/** the thrown fighter's animation group (Char_Caught) */
const CAUGHT = 16;

export interface Contact {
  at: number; att: number; def: number; kind: 'hit' | 'guard' | 'throw';
  /** the hit record (its number in the attacker's file), its hit stop, mark and sound (byte 0x0D) */
  rec: number | null; H: number; mark: number; se: number;
  /** the record's vector (byte 8, signed, 32 steps): the knock-back's direction, and the angle
   *  hit marks 4 to 6 (hit_spark.c) are turned by */
  vector: number;
  /** the slide's steps (dots a frame), null when the scene's own slide stands */
  steps: number[] | null;
  /** the reaction animation the rules gave the defender, [group, animation] */
  react?: [number, number];
  /** found by the boxes in the played scene (flight.ts): the attacker's move brings it by its own timing */
  found?: boolean;
  /** struck by a shot the boxes found: it has the hit stop, its owner goes on (pl_dmg.c at_w->hit_stop) */
  shot?: true;
  /** a launch's push on the attacker while the view's edge holds the defender (flight.ts), dots a
   *  frame at first, and the frame the flight starts */
  recoil?: { v: number; from: number };
  /** taken by armour (pl_dmg.c armor_ck): no flinch, ARMOUR_WAIT frames more hit stop for him, and the
   *  knock-back (steps) carries him ARMOUR_BACK frames under whatever he is doing (armor_back_move) */
  armour?: boolean;
}
/** (traced on Sentinel: four dots to and fro) */
const ARMOUR_SHAKE = 4;
const ARMOUR_WAIT = 6, ARMOUR_BACK = 5;
/** back_spd_tbl's slowing, dots a frame (acc.x, 1.9791666 units) */
const BACK_FADE = 1.9791666 * 0.6;
/** the steps a hit's knock-back moves armour by: back_spd_tbl at the record's power, moved by the weights */
const armourSteps = (rec: string, def: number, att: number) => {
  const v = Math.abs((GT as unknown as { back_spd_tbl: number[] }).back_spd_tbl[blowLevel(rec, def, att)]) / 256;
  return Array.from({ length: ARMOUR_BACK }, (_, k) => Math.max(0, v - BACK_FADE * k));
};
declare global { interface Window { MVC2_ANIM_RECS?: Record<number, Record<string, [number, string][]>> } }

const byte = (rec: string, n: number) => parseInt(rec.substr(2 * n, 2), 16);

/** the hit record animation g/i hits with: the first of its records (move_sequences.js
 *  MVC2_ANIM_RECS) with a hit stop that isn't a miss's or a level's */
export function recordOf(C: CharData, g: number, i: number): [number, string] | null {
  const uses = [...(window.MVC2_ANIM_RECS?.[C.id]?.[g + '/' + i] ?? [])];
  const rank = (c: string) => (c.includes('miss') ? 2 : 0) + (c.includes('level') ? 1 : 0);
  uses.sort((p, q) => rank(p[1]) - rank(q[1]));
  for (const [r] of uses) {
    const rec = C.records[r];
    if (rec && byte(rec, 5)) return [r, rec];
  }
  return null;
}

/** the record a normal's own table names (MVC2_NORMALS), for an animation no code line gives one (Magneto's
 *  j.↓+LK, 12/3) */
export function normalRecord(C: CharData, g: number, i: number): [number, string] | null {
  for (const l of Object.values(window.MVC2_NORMALS?.[C.id] ?? {})) for (const n of l) if (n[1] === g && n[2] === i && C.records[n[3]]) return [n[3], C.records[n[3]]];
  return null;
}

/** the record of a move's animation, its hit stop and how long a ground reaction to it lasts */
export function hitOf(C: CharData, g: number, i: number, crouching = false) {
  const r = recordOf(C, g, i) ?? normalRecord(C, g, i); if (!r) return null;
  return { rec: r[1], H: byte(r[1], 5), react: REACT_LEN[reactionAnim(r[1], crouching) % 3] };
}

/** dm_char_set: the group 13 reaction a ground hit plays (crouching: 6 on) */
export function reactionAnim(rec: string, crouching: boolean) {
  const kind = byte(rec, 3), power = byte(rec, 9), lv = kind & 0x70;
  let no = crouching ? 6 : lv && !(kind & 0x80) ? 0 : 3;
  if (lv) no += lv === 0x30 ? 2 : lv === 0x20 ? 1 : 0;
  else no += Number(power >= 5) + Number(power >= 12);
  return no;
}

/** guard_back_set: the step table a ground hit or guard slides by */
export function slideTable(rec: string) {
  const kind = byte(rec, 3), power = byte(rec, 9);
  if (kind & 0x78) return kind & 0x08 ? 4 : ((kind & 0x70) >> 4) - 1;
  return Number(power >= 5) + Number(power >= 12);
}

/** dots dm_ko_shake has moved a fighter facing right after j of H hit stop frames */
export function shakeOffset(H: number, j: number) {
  let x = 0;
  for (let m = 1; m <= Math.min(j, H); m++) x += (0xCCCCCCCC >>> ((H - m) & 31)) & 1 ? -1 : 1;
  return x;
}

/** game frames of an animation's frames as a clip plays them (render.ts clipOf), from frame k */
function framesOf(C: CharData, g: number, i: number) {
  const p = animAt(C, g, i), c = p ? chain(C, p) : null;
  return c && c.frames.length ? c : null;
}
/** the frame shown e game frames in, and the game frame it started on */
function locate(c: NonNullable<ReturnType<typeof framesOf>>, e: number): [number, number] {
  let t = 0, k = 0;
  for (;;) {
    const d = dur(c.frames[k]);
    if (e < t + d) return [k, t];
    t += d;
    if (k + 1 < c.frames.length) k++;
    else if (c.loops) k = c.loopAt;
    else return [k, t - d];
  }
}

/** the game frame into animation g/i an attacker shows after j of its hit stop frames, from e0
 *  (pl_frame_jump: on a frame with cg_prm bit 7 the animation steps once, then with low bits n goes back
 *  n - 1 frames and starts that one again. Its "the same frame: stay" test compares an unsigned
 *  copy of cg_prm with the signed field, so for these codes it never passes: the step back comes
 *  every hit stop frame, whether or not the frame ended) */
export function jumpCodes(C: CharData, g: number, i: number, e0: number, j: number) {
  const c = framesOf(C, g, i); if (!c) return e0;
  let e = e0;
  for (let m = 0; m < j; m++) {
    const [k, start] = locate(c, e), prm = parseInt(c.frames[k][2].substr(0, 2), 16);
    if (!(prm & 0x80)) continue;
    e++;
    if (!(prm & 0x40) && (prm & 15)) {
      const back = k - ((prm & 15) - 1);
      e = start - c.frames.slice(back, k).reduce((n, f) => n + dur(f), 0);
    }
  }
  return e;
}

/** an animation with a jump code (cg_prm bit 7) on some frame: a move timed by its program */
const loops = (C: CharData, g: number, i: number) => !!framesOf(C, g, i)?.frames.some(f => parseInt(f[2].substr(0, 2), 16) & 0x80);

/** the segment index of actor segs holding frame t */
const segIndex = (segs: Seg[], t: number) => { let j = -1; segs.forEach((s, n) => { if (s.at <= t) j = n; }); return j; };

/** the fall once an air normal's animation has ended in the air (1/9 to 1/11): the first frame at his jump's
 *  own gravity g, 0.375 dots a frame from then on (pl_act.c acc.y; traced, Magneto's j.LK), from height y after a
 *  step of `step` dots. As a Seg's straight line and arc; n: the frame he lands on */
export function normalFall(y: number, step: number, g: number): { n: number; y0: number; y1: number; arc: number } {
  const h = (m: number) => y + m * (step - g) - NORMAL_FALL * m * (m - 1) / 2;
  let n = 1; while (n < 200 && h(n) > 0) n++;
  return { n, y0: y, y1: h(n), arc: NORMAL_FALL * n * n / 8 };
}
const NORMAL_FALL = 0.375;

/** segment s with its last `late` frames gone, and the fall 1/i it goes on in */
function cutLate(s: Seg, late: number, i: number): [Seg, Seg] {
  const n = s.n - late, k = n / s.n, dx = (s.x1 ?? s.x0) - s.x0, y0 = s.y0 ?? 0, y1 = s.y1 ?? y0, arc = s.arc ?? 0;
  const h = (m: number) => y0 + (y1 - y0) * m / s.n + 4 * arc * (m / s.n) * (1 - m / s.n), held = (s.fz ?? []).reduce((m, z) => m + z[1], 0);
  const fall = normalFall(h(n), h(n) - h(n - 1), 8 * arc / (s.n * s.n)), x = s.x0 + dx * k;
  return [{ ...s, n, x1: x, y1: h(n), arc: arc * k * k },
    { at: s.at + n + held, g: 1, i, hold: false, face: s.face, x0: x, x1: x + dx / s.n * fall.n, traced: true, ...fall }];
}

/** start segment j's successors L frames later; before a later contact at `anchor`, the segment
 *  holding it keeps its frame and the ones between give the frames back, latest first */
function delay(segs: Seg[], j: number, L: number, anchor: number | null) {
  if (anchor == null) { for (const s of segs.slice(j + 1)) s.at += L; return; }
  const z = segIndex(segs, anchor);
  if (z <= j) return;
  for (const s of segs.slice(j + 1, z)) s.at += L;
  // what the hit stop pushes to the next contact or past it never comes: a held direction's frames
  // (holdback.ts playHold: the guard's end, the walk; the stun, its hit stop first, lasts until
  // then, trace slp_sg: 5/3 from the contact to the low's hit on 21), or the stand after a move
  // (trace bait_tech: the stepping punch runs on, its hit stops added, until the launcher hits)
  const cut = segs.slice(j + 1, z).filter(s => s.at >= segs[z].at);
  if (cut.length) { for (const s of cut) segs.splice(segs.indexOf(s), 1); return delay2(segs, j, segIndex(segs, anchor)); }
  delay2(segs, j, z);
}
function delay2(segs: Seg[], j: number, z: number) {
  for (let n = z - 1; n > j; n--) segs[n].at = Math.max(segs[j].at + 1, Math.min(segs[n].at, segs[n + 1].at - 1));
}

/** the scene played by the game's rules: new segments (with their freezes), each actor's
 *  offsets a frame (the shake and the slide), the sparks with their marks, and the contacts */
/** opts.pushBlock: the defender's first guard is a push block (measured.ts slides the attacker): its
 *  own slide stops where the push block starts (act_guard_back_init points step_adrs at an empty
 *  table, guard_back_end), so only the steps before that frame are taken. opts.timed: the plan's frames are the game's already (a second step's,
 *  from the measured cell): the hit stops freeze the fighters inside them and the reactions keep
 *  their planned lengths, nothing after a contact moves later. opts.jumps: the frames an attacker's
 *  jump codes play on during his hit stop (jumpCodes) shorten the rest of his move */
export function playRules<S extends Scene>(S0: S, opts: { pushBlock?: boolean; timed?: boolean; jumps?: boolean } = {}): S {
  const actors: Actor[] = S0.actors.map(a => ({ ...a, segs: a.segs.map(s => ({ ...s })) }));
  const orig = S0.actors;
  const contacts: Contact[] = [];
  const sparked = new Set(S0.sparks.map(s => s.at));
  // the attacker of a contact at t on defender d: the other side's actor nearest x whose animation
  // has a hit record (a point or an assist, where the spark says whose hit it is)
  const attacker = (d: number, t: number, x: number, by?: 'point' | 'assist') => {
    const others = orig.map((a, k) => ({ k, p: poseAt(a, t) })).filter(o => o.k !== d && o.p && (orig[o.k].team == null || orig[o.k].team !== orig[d].team)
      && (!by || (by === 'point' ? !!orig[o.k].point : !!orig[o.k].assist)))
      .sort((u, v) => Math.abs(u.p!.x - x) - Math.abs(v.p!.x - x));
    return (others.find(o => recordOf(orig[o.k].C, o.p!.s.g, o.p!.s.i)) ?? others[0])?.k ?? null;
  };
  const add = (t: number, d: number, segIdx: number, kind: Contact['kind'], x: number, by?: 'point' | 'assist', rec?: number, found?: boolean, shot?: true) => {
    const att = attacker(d, t, x, by); if (att == null) return;
    // (each spark of a frame finds every fighter hit on it: one contact for each)
    if (contacts.some(o => o.at === t && o.def === d && o.att === att)) return;
    // (a trade: he is in his own reaction already; the move that hit is the frame before's)
    const p1 = poseAt(orig[att], t)!, p = opts.jumps && p1.s.at === t && p1.s.tint === 'hit' ? poseAt(orig[att], t - 1) ?? p1 : p1;
    const r: [number, string] | null = kind === 'throw' ? null : rec != null && orig[att].C.records[rec] ? [rec, orig[att].C.records[rec]] : recordOf(orig[att].C, p.s.g, p.s.i) ?? (opts.jumps ? normalRecord(orig[att].C, p.s.g, p.s.i) : null);
    const rs = actors[d].segs[segIdx];
    const ground = !rs.y0 && !rs.y1 && !rs.arc;
    contacts.push({
      at: t, att, def: d, kind, rec: r ? r[0] : null, H: r ? byte(r[1], 5) : HIT_STOP,
      mark: r ? byte(r[1], 0x0B) : 0, se: r ? byte(r[1], 0x0D) : 0xff,
      vector: r ? (byte(r[1], 8) ^ 0x80) - 0x80 : 0,
      steps: r && ground ? BACK_STEPS[slideTable(r[1])] ?? null : null,
      react: undefined, ...(found ? { found } : {}), ...(shot ? { shot } : {}),
    });
    (contacts[contacts.length - 1] as any)._seg = rs;
    (contacts[contacts.length - 1] as any)._rec = r ? r[1] : null;
    (contacts[contacts.length - 1] as any)._face = p.s.face;
  };
  for (const sp of S0.sparks) {
    if (sp.kind !== 'hit' && sp.kind !== 'guard') continue;
    actors.forEach((a, d) => a.segs.forEach((s, j) => { if (s.at === sp.at && s.tint === sp.kind) add(sp.at, d, j, sp.kind as 'hit' | 'guard', sp.x, sp.by, sp.rec, sp.found, sp.shot); }));
  }
  actors.forEach((a, d) => a.segs.forEach((s, j) => {
    if (s.tint === 'hit' && s.g === CAUGHT && !sparked.has(s.at) && j > 0 && a.segs[j - 1].g !== CAUGHT) add(s.at, d, j, 'throw', poseAt(orig[d], s.at)?.x ?? 0);
  }));
  for (const sp of S0.sparks) if (sp.armour) {
    const d = actors.findIndex(a => a.point && a.team === 0), n = contacts.length;
    add(sp.at, d, segIndex(actors[d].segs, sp.at), 'hit', sp.x, sp.by);
    const c = contacts[n], rec = c && (c as any)._rec as string | null;
    if (c) { c.armour = true; c.steps = rec ? armourSteps(rec, actors[d].C.id, actors[c.att].C.id) : null; }
  }
  contacts.sort((p, q) => p.at - q.at);
  // (Ryu's own guard: a guard of Magneto's, of Ryu's LP+HP as a cr.HP, slides as any guard does)
  if (opts.pushBlock) {
    const pb = contacts.find(c => c.kind === 'guard' && actors[c.def]?.team === 0);
    // (a guard's slide starts the frame after its hit stop, the push block the frame after that)
    if (pb?.steps) pb.steps = pb.steps.slice(0, Math.max(0, guardBackFrom(pb.at, pb.H) - (pb.at + pb.H + 1)));
  }
  // (a later contact inside the same segment, a move's own second hit, is no anchor where the move
  // is timed by its animation: each hit stop moves what follows it, up to the next contact after
  // the move; trace bait_tech: the stepping punch blocked twice ends 22 frames later. One timed by
  // its program, its animation looping on jump codes, keeps it: trace dashpsy_sg, the Psy-Blade
  // hitting twice, 4 frames each, falls 4 frames after a whiffed one would)
  const next = (k: number, q: number, segs?: Seg[], j?: number) => {
    // (with the jump codes' frames counted (opts.jumps) it is timed by them too)
    const own = segs != null && (!!opts.jumps || !loops(actors[k].C, segs[j!].g, segs[j!].i));
    return contacts.slice(q + 1).find(o => (o.att === k && !o.found || o.def === k) && (!own || segIndex(segs!, o.at) > j!))?.at ?? null;
  };

  contacts.forEach((ct, q) => {
    const segs = actors[ct.def].segs, rs: Seg = (ct as any)._seg, rec: string | null = (ct as any)._rec;
    const j = segs.indexOf(rs);
    // a ground hit's reaction and its length
    if (ct.kind === 'hit' && !ct.armour && rec && ct.steps && rs.g === 13 && rs.i <= 8) {
      const i = reactionAnim(rec, rs.i >= 6), c = framesOf(actors[ct.def].C, 13, i);
      if (c && opts.timed) { rs.i = i; ct.react = [13, i]; }
      else if (c) {
        // (its level's length: Cable's have a frame more at the end, never played)
        const n = Math.min(REACT_LEN[i % 3], c.frames.reduce((m, f) => m + dur(f), 0));
        rs.i = i; rs.hold = true; ct.react = [13, i];
        delay(segs, j, n - rs.n, next(ct.def, q));
        rs.n = n;
      }
    }
    // the scene's slide goes: the game's is added as offsets (a reaction traced in Flycast carries
    // its own: second.ts)
    if (ct.steps && !rs.traced && !ct.armour) {
      const ex = (rs.x1 ?? rs.x0) - rs.x0;
      rs.x1 = rs.x0;
      // (up to a traced run: it and what follows it are where the game had him)
      for (const s of segs.slice(j + 1)) { if (s.traced) break; s.x0 -= ex; if (s.x1 != null) s.x1 -= ex; }
    }
    // the hit stop
    if (ct.H) {
      for (const [k, L, att] of [[ct.att, ct.H, true], [ct.def, ct.H + (ct.kind === 'throw' ? 0 : ct.armour ? ARMOUR_WAIT : 1), false]] as [number, number, boolean][]) {
        if (att && ct.shot) continue;
        const sk = actors[k].segs, jj = segIndex(sk, ct.at); if (jj < 0) continue;
        // two contacts on one frame (the snapback on both Ryu and Captain Commando) stop him once
        const same = (sk[jj].fz ?? []).find(z => z[0] === ct.at);
        if (same) {
          // (a trade: he is held by the longer of the two, and his reaction starts the frame after it)
          const want = opts.jumps && same[2] !== att ? Math.max(same[1] - (same[2] ? 0 : 1), L - (att ? 0 : 1)) + 1 : Math.max(same[1], L), more = want - same[1];
          same[1] = Math.max(same[1], want); same[2] ||= att;
          if (opts.jumps && more > 0) delay(sk, jj, more, next(k, q, sk, jj));
          continue;
        }
        // (the frames his jump codes play on in it are frames the rest of his move is shorter by: s.LP
        // blocked on 1 is over on 21, not 23)
        // (not in the air: there the landing ends it, not the animation)
        const e0 = opts.jumps && att && !sk[jj].chained && !(Math.abs(poseAt(actors[k], ct.at)?.y ?? 0) > 0.5) ? poseAt(actors[k], ct.at)?.e : null;
        const on = e0 != null ? Math.max(0, jumpCodes(actors[k].C, sk[jj].g, sk[jj].i, e0, L) - e0) : 0;
        sk[jj].fz = [...(sk[jj].fz ?? []), [ct.at, L, att]];
        if (!opts.timed) delay(sk, jj, L - on, next(k, q, sk, jj));
        // (an air attack whose animation ends in the air: the jump codes bring its end, and the jump's fall after
        // it, as much sooner)
        const nx = sk[jj + 1];
        if (opts.jumps && att && !opts.timed && !sk[jj].chained && nx && nx.g === 1 && nx.i >= 9 && nx.i <= 11 && (nx.y0 ?? 0) > 0 && sk[jj].g === 12) {
          const s = sk[jj], early = Math.min(jumpCodes(actors[k].C, s.g, s.i, poseAt(actors[k], ct.at)?.e ?? 0, L) - (poseAt(actors[k], ct.at)?.e ?? 0), s.n - (ct.at - s.at) - 1);
          if (early > 0) {
            const [kick, fall] = cutLate(s, early, nx.i), by = fall.at + fall.n - (nx.at + nx.n);
            sk.splice(jj, 2, kick, fall);
            for (const q of sk.slice(jj + 2)) q.at += by;
          }
        }
      }
    }
  });

  // the shake and the slide, as offsets a frame
  const total = S0.total;
  for (const a of actors) a.dx = new Array(total).fill(0);
  for (const ct of contacts) {
    // (from past his back: hit.c dm_at_dir, turned where the attacker is more than 14 dots beyond him)
    const pa = opts.jumps ? poseAt(actors[ct.att], ct.at) : null, pd = opts.jumps ? poseAt(actors[ct.def], ct.at) : null, f0 = (ct as any)._face > 0 ? 1 : -1;
    const rs: Seg = (ct as any)._seg, push = pa && pd && (pd.x - pa.x) * f0 < -14 ? -f0 : f0, dx = actors[ct.def].dx!;
    // the defender's next hit or guard sets a slide of its own (guard_back_set): this one stops there
    const stop = contacts.find(o => o.def === ct.def && o.at > ct.at && o.kind !== 'throw')?.at ?? total;
    for (let t = ct.at; t < total; t++) {
      const j = Math.min(t, stop - 1) - ct.at;
      let x = 0;
      if (ct.armour) x += j % 2 && j < ct.H + ARMOUR_WAIT ? ARMOUR_SHAKE * (rs.face > 0 ? 1 : -1) : 0;
      else if (ct.kind === 'hit' && ct.H) x += shakeOffset(ct.H, j) * (rs.face > 0 ? 1 : -1);
      if (ct.steps && !rs.traced) {
        const first = ct.H + (ct.armour ? ARMOUR_WAIT : ct.kind === 'hit' ? 2 : 1);
        x += push * ct.steps.slice(0, Math.max(0, Math.min(ct.steps.length, j - first + 1))).reduce((m, v) => m + v, 0);
      }
      // (a traced run, second.ts, is where the game had him)
      if (!actors[ct.def].segs[segIndex(actors[ct.def].segs, t)]?.traced) dx[t] += x;
    }
  }
  // a traced run (second.ts) goes on from where the rules leave him the frame before it: moved as
  // far as the rules moved him from the plan there; and the planned segments after it go on from
  // where its last frame leaves him, as far from the plan as that frame is (in order: each run
  // starts from what the one before it left)
  actors.forEach((a, k) => a.segs.forEach((s, j) => {
    const prev = a.segs[j - 1];
    if (s.at < 1 || !prev || !!prev.traced === !!s.traced) return;
    let d: number;
    if (s.traced) {
      const now = poseAt(a, s.at - 1), was = poseAt(orig[k], s.at - 1);
      if (!now || !was) return;
      d = now.x - was.x;
    } else d = a.dx![s.at - 1] ?? 0;
    for (let e = j; e < a.segs.length && !!a.segs[e].traced === !!s.traced; e++)
      for (let t = a.segs[e].at; t < Math.min(total, a.segs[e].at + a.segs[e].n); t++) a.dx![t] = d;
  }));
  // the sparks: the record's mark, moved with the fighters
  const sparks: Spark[] = S0.sparks.map(sp => {
    const ct = contacts.find(c => c.at === sp.at && c.kind === sp.kind);
    if (!ct) return sp;
    const shift = [ct.att, ct.def].map(k => (poseAt(actors[k], sp.at)?.x ?? 0) - (poseAt(orig[k], sp.at)?.x ?? 0)).reduce((m, v) => m + v, 0) / 2;
    // the mark's turn: the record's vector, mirrored when the attacker faces right (pl_dmg.c
    // dm_hitmark_set: 32 - vector & 31 where dm_at_dir, the attacker's pl_dir, is 1)
    const right = (poseAt(actors[ct.att], sp.at)?.s.face ?? 1) > 0;
    return { ...sp, at: sp.at + MARK_DELAY, x: sp.x + shift, mark: ct.mark, vector: right ? 32 - ct.vector & 31 : ct.vector & 31 };
  });
  for (const ct of contacts) { delete (ct as any)._seg; delete (ct as any)._rec; delete (ct as any)._face; }
  return { ...S0, actors, sparks, contacts, rules: true };
}
