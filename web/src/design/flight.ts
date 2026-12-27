/* What a contact leads to in an any-pair scene, computed from the game's data: a move's later hits and
   the flight of whoever a hit launches (pairplay.ts runs both; the Magneto against Ryu scenes have
   theirs measured, measured.ts airHit).

   - Later hits: the plan has the contact its cell is about; the same animation's boxes may meet the same
     fighter again once its code re-arms it (boxstep.ts: a frame whose cg_type code changes). Each re-arm
     sets the move's next hit record (s_pl2c.c: s.HK, pl2c_at_stand_hk then _2; s_pl08.c spin_move:
     pl08_spin_atck_tbl[level + cg_type]). laterHit finds the first the plan lacks, hitAgain puts it in;
     the scene is then played again, since the hit stops and the slide it brings decide what comes next.
   - Throws: the thrower's frame names a grip, and his grip table where that holds this victim and in
     which animation (pl_dm.c caught_pos_set), until the frame that lets go; then the fling (measured
     where a throw's is). Broken (Scene.broke), the victim flies off from where he is held (pl_act.c
     act_escape, then a super jump's fall) and the thrower drops to the floor (pl_jump_ret).
   - Flights: a hit whose record launches (blow.ts blowPath) sends him along the code's path, from
     where he is, to his landing, or to lying (13/26 for 12 frames, 13/31 for 9, then the get-up:
     measured alike on every defender). He lands in the pose of the way he holds (pl_land_set: 1/4
     forwards, 1/5 back, else 1/3) for a frame, then does what he holds (Scene.resume). */
import { blowLevel, blowPath } from './blow';
import GT from './game_tables.json';
import { boxContacts } from './boxstep';
import { STAGE } from './camera';
import { animAt, chain, dur } from '../moves/model';
import { normalRecord, recordOf, type Contact } from './hitsim';
import { PM, thrownRows } from './measured';
import { poseAt, type Actor, type Scene, type Seg } from './scene';
import { startOf, type Hold } from './holdback';
import { guardTime, jumpBackLimit } from './profile';
import { stanceOf, CROUCH } from './push';
import type { CharData } from '../moves/model';

const SPD = (GT as unknown as { back_spd_tbl: number[] }).back_spd_tbl;
/** the escape's speeds (pl_act.c act_escape), dots a frame, and how far up a held fighter must be to
 *  break free from there, not from the floor */
const ESC_X = 7, ESC_UP = 5.5, ESC_FALL = 0.25, ESC_LOW = 32, JUMP_FALL = 0.375, FALL_LIMIT = 10;
/** a throw with no measured fling: across and up, dots a frame */
const FLING = { x: 10, y: 6, g: 0.6875, up: 10 };
/** frames flat after a knockdown (13/26), and lying (13/31), before the get-up */
const FLAT = 12, LYING = 9;
const byte = (rec: string, n: number) => parseInt(rec.substr(2 * n, 2), 16);

/** the hit records an animation goes through, in the order its code sets them */
function recordsOf(C: CharData, g: number, i: number): number[] {
  const first = recordOf(C, g, i) ?? normalRecord(C, g, i); if (!first) return [];
  const uses = (window.MVC2_ANIM_RECS?.[C.id]?.[`${g}/${i}`] ?? []).filter(([r, w]) => C.records[r] && byte(C.records[r], 5) && !w.includes('miss')).map(([r]) => r);
  return uses.length ? uses : [first[0]];
}

export interface LaterHit { at: number; att: number; def: number; from: Contact; rec: number; shot?: true }

/** the frame fighter a's animation on frame t began (a flight is a segment a frame) */
function runFrom(a: Actor, t: number): number {
  let j = -1; a.segs.forEach((s, k) => { if (s.at <= t) j = k; });
  while (j > 0 && a.segs[j - 1].g === a.segs[j].g && a.segs[j - 1].i === a.segs[j].i && a.segs[j].e0) j--;
  return a.segs[j]?.at ?? t;
}

/** the first hit the boxes give a move that has already met this fighter, where the scene has none */
export function laterHit(S: Scene): LaterHit | null {
  const known = S.contacts ?? [];
  if (!known.length) return null;
  for (const c of boxContacts(S, known[0].at)) {
    if (known.some(k => k.at === c.at && k.def === c.def)) continue;
    const pa = poseAt(S.actors[c.att], c.at), pd = poseAt(S.actors[c.def], c.at);
    if (!pa || !pd) continue;
    // (the same run of the same animation; he is still in what the hit before did to him)
    const before = known.filter(k => k.att === c.att && k.def === c.def && k.at < c.at && k.at >= pa.s.at), last = before[before.length - 1];
    if (!last || last.kind === 'throw' || known.some(k => k.at > last.at && k.at <= c.at && (k.def === c.att || k.def === c.def))) continue;
    // (nothing new lands in his own hit stop: traced, Guile's flash kick hits on 7 and 18 only)
    if (c.at <= last.at + (last.H ?? 0)) continue;
    if (pd.s.g !== 13 && pd.s.g !== 5 && pd.s.g !== 6) continue;
    if (pd.s.g === 13 && pd.s.i >= 26) continue;
    const recs = recordsOf(S.actors[c.att].C, pa.s.g, pa.s.i);
    return { ...c, from: last, rec: recs[Math.min(before.length, recs.length - 1)] };
  }
  return null;
}

/** the first contact the boxes make that the scene has none for: another move of either fighter meeting
 *  the other. A fighter holding back or ↙ (the plan's holds) blocks what his guard stops; anyone else is hit.
 *  With nothing planned to connect only a guard is taken (the verdict of who gets hit is the matrix's) */
export function newContact(S: Scene & { free: number; holds: Hold[] }): NewContact | null {
  const known = S.contacts ?? [], last = known[known.length - 1];
  for (const c of boxContacts(S, last ? last.at + 1 : S.free)) {
    const att = S.actors[c.att], d = S.actors[c.def], pa = poseAt(att, c.at), pd = poseAt(d, c.at), pb = poseAt(d, c.at - 1);
    if (!pa || !pd || !pb || d.assist) continue;
    if (known.some(k => k.att === c.att && k.def === c.def && k.at < c.at && k.at >= runFrom(att, c.at))) continue;
    const rec = recordOf(att.C, pa.s.g, pa.s.i) ?? normalRecord(att.C, pa.s.g, pa.s.i); if (!rec || pd.y > 1 || pb.y > 1) continue;
    const { g, i } = pb.s;
    if (g === 13 && i > 8 || g === 16 || g === 15 || g === 17) continue;
    const f = c.at - S.free + 1, h = S.holds.find(o => o.k === c.def && f >= o.from && f <= o.to);
    // (or free from this very frame: he guards on it)
    const at0 = (v: number) => v === 0 || v === 3 || v === 5;
    const still = at0(g) || g >= 7 && g <= 12 && at0(pd.s.g), stops = h && still && !(h.screen != null && pb.s.face === h.screen) && guardStops(rec[1], !!h.low);
    if (!last && !stops) continue;
    return { ...c, rec: rec[0], kind: stops ? 'guard' : 'hit', low: g === 13 ? i >= 6 : h ? !!h.low : g === 3 || g === 9 || g === 10 || g === 5 && i >= 4 };
  }
  return null;
}
export interface NewContact { at: number; att: number; def: number; shot?: true; rec: number; kind: 'hit' | 'guard'; low: boolean }
/** a hit record's class (byte 2, pl_guard_ck): is it stopped by a guard, standing or crouching */
const guardStops = (rec: string, low: boolean) => { const c = byte(rec, 2) & 0x0e; return !(c & 8) && !(c & (low ? 2 : 4)); };

/** the plan with that contact in it */
export function addContact<S extends Scene>(P: S, c: NewContact): S {
  const pa = poseAt(P.actors[c.att], c.at), rec = P.actors[c.att].C.records[c.rec];
  const actors = P.actors.map((a, k) => {
    if (k !== c.def) return a;
    const p = poseAt(a, c.at); if (!p) return a;
    const face: 1 | -1 = (pa?.x ?? 0) >= p.x ? 1 : -1, n = c.kind === 'guard' ? guardTime(rec) : 11, end = c.at + n;
    const before = a.segs.filter(s => s.at < c.at).map(s => ({ ...s, n: Math.min(s.n, c.at - s.at) }));
    const mid: Seg = { at: c.at, n, g: c.kind === 'guard' ? 5 : 13, i: c.kind === 'guard' ? (c.low ? 7 : 3) : c.low ? 6 : 3, hold: true, x0: p.x, face, tint: c.kind };
    // a guard ends where the plan goes on; a reaction in what he holds
    const live = a.segs.filter(s => s.at + s.n > end).map(s => (s.at < end ? { ...s, n: s.at + s.n - end, at: end, x0: poseAt(a, end)?.x ?? s.x0, from: undefined } : s));
    const rest = c.kind === 'guard' ? live : P.resume?.(k, end, p.x, face, true) ?? live;
    return { ...a, segs: [...before, mid, ...(rest.length ? rest : [{ at: end, n: 60, g: c.low ? 3 : 0, i: c.low ? 1 : 0, x0: p.x, face }])] };
  });
  const x = ((pa?.x ?? 0) + (poseAt(P.actors[c.def], c.at)?.x ?? 0)) / 2;
  return { ...P, actors, sparks: [...P.sparks, { at: c.at, n: 12, x, y: c.low ? 40 : 60, kind: c.kind, by: P.actors[c.att].assist ? 'assist' as const : 'point' as const, rec: c.rec, found: true, ...(c.shot ? { shot: true as const } : {}) }] };
}

/** the plan with that hit in it: the reaction before it cut there, the same kind again from it, and what
 *  the plan has after the reaction as much later */
export function hitAgain<S extends Scene>(P: S, h: LaterHit): S {
  const kind = h.from.kind as 'hit' | 'guard';
  const actors = P.actors.map((a, k) => {
    if (k !== h.def) return a;
    const j = a.segs.findIndex(s => s.at === h.from.at && s.tint === kind); if (j < 0) return a;
    const r = a.segs[j], end = r.at + r.n, by = h.at - r.at;
    const rec = P.actors[h.att].C.records[h.rec];
    // (a guard's stun is the new record's own: s.HK's 18)
    const again: Seg = { ...r, at: h.at, ...(kind === 'guard' && rec ? { n: guardTime(rec) } : {}) };
    return { ...a, segs: [...a.segs.slice(0, j), { ...r, n: Math.min(r.n, by) }, again, ...a.segs.slice(j + 1).map(s => ({ ...s, at: Math.max(s.at, end) + by + again.n - r.n }))] };
  });
  const sp = P.sparks.find(s => s.at === h.from.at && s.kind === kind);
  return { ...P, actors, sparks: [...P.sparks, { at: h.at, n: sp?.n ?? 12, x: sp?.x ?? 0, y: sp?.y ?? 50, kind, by: P.actors[h.att].assist ? 'assist' as const : 'point' as const, rec: h.rec, found: true, ...(h.shot ? { shot: true as const } : {}) }] };
}

/** every fighter a hit launches flies as the code sends him */
export function playFlights<S extends Scene>(S: S): S {
  const total = S.total;
  const actors: Actor[] = S.actors.map(a => ({ ...a, segs: a.segs.map(s => ({ ...s })), dx: a.dx && [...a.dx], dy: a.dy && [...a.dy] }));
  for (const ct of S.contacts ?? []) {
    if (ct.kind === 'throw') { thrown(S, actors, ct); continue; }
    if (ct.kind !== 'hit' || ct.rec == null || ct.armour) continue;
    const d = actors[ct.def], att = actors[ct.att], rec = att.C.records[ct.rec];
    const p0 = poseAt(d, ct.at), pa = poseAt(att, ct.at), pb = poseAt(att, ct.at - 1), pw = poseAt(d, ct.at - 1);
    if (!rec || !p0 || !pa) continue;
    // (where he was: a plan's reaction may start from the floor or from the move's own place)
    const flying = !p0.s.traced && p0.y <= 2 && !!pw && pw.y > 2, x0 = flying ? pw!.x : p0.x, y0 = flying ? pw!.y : p0.y, air = y0 > 2;
    const low = !air && (d.segs.find(s => s.at === ct.at)?.low ?? [1, 2, 3].some(k => { const q = poseAt(d, ct.at - k); return !!q && (stanceOf(q.s.g, q.s.i, 0) === CROUCH || (q.s.g === 13 && q.s.i >= 6 && q.s.i <= 8)); }));
    const away: 1 | -1 = pa.s.face > 0 ? 1 : -1, face = (-away) as 1 | -1;
    const p30 = animAt(d.C, 13, 30), c30 = p30 ? chain(d.C, p30) : null;
    const sjump = pa.s.g === 1 && pa.s.i >= 6 && pa.s.i <= 8;
    // (his speed as the game holds it at the contact: the one he moves on with, a frame's fall on from his last step)
    const pc = poseAt(att, ct.at - 2), rise = pa && pb ? pa.y - pb.y : 0, turnY = pb && pc && pb.s === pa.s && pc.s === pa.s && pa.y > 0.5 ? rise - (pb.y - pc.y) : 0;
    const b = blowPath({ rec, drift: away * (S.drift?.[ct.def] ?? 0), att: att.C.id, def: d.C.id, air, crouch: low, y0,
      attVx: pb ? away * (pa.x - pb.x) : 0, attVy: rise + turnY, attSjump: sjump,
      press: S.airPress && (k => S.airPress!(ct.def, ct.at + k)),
      recoverLen: c30 ? c30.frames.reduce((n, f) => n + dur(f), 0) : undefined }, Math.max(1, total - ct.at + 1));
    if (!b) continue;
    // (but for NO_ZU, or straight up: dm_blow_move)
    if (!(byte(rec, 1) & 0x80) && (((byte(rec, 8) & 31) + 1) & 31) > 2) ct.recoil = { v: Math.abs(SPD[blowLevel(rec, d.C.id, att.C.id)]) / 256, from: ct.at + ct.H + 1 };
    const at = (x: number) => Math.max(STAGE.lo, Math.min(STAGE.hi, x0 + away * x));
    const segs: Seg[] = b.rows.map(([g, i, e, x, y], j) => ({ at: ct.at + j, n: 1, g, i, e0: e, hold: true, x0: at(x), y0: Math.max(0, y0 + y), face, traced: true, ...(j ? {} : { tint: 'hit' as const }) }));
    const end = segs[segs.length - 1], t1 = end.at + 1;
    if (b.kind === 'down') {
      end.n = FLAT;
      const up = animAt(d.C, 17, 0), n = up ? chain(d.C, up).frames.reduce((m, f) => m + dur(f), 0) : 30, x = end.x0;
      segs.push({ at: end.at + FLAT, n: LYING, g: 13, i: 31, hold: true, x0: x, face, traced: true }, { at: end.at + FLAT + LYING, n, g: 17, i: 0, hold: true, x0: x, face, traced: true });
      segs.push(...(S.resume?.(ct.def, end.at + FLAT + LYING + n, x, face) ?? [{ at: end.at + FLAT + LYING + n, n: 60, g: 0, i: 0, x0: x, face }]));
    } else if (b.kind === 'recover') {
      // he lands turned to the other side's point
      const foe = actors.find(o => o.point && o.team !== d.team), pf = foe && poseAt(foe, end.at), f: 1 | -1 = pf ? (pf.x >= end.x0 ? 1 : -1) : face;
      const tail = S.resume?.(ct.def, t1, end.x0, f) ?? [{ at: t1, n: 60, g: 0, i: 0, x0: end.x0, face: f }];
      const next = tail[0], way = next && next.x1 != null ? Math.sign(next.x1 - next.x0) * f : next?.g === 1 ? (next.i === 1 ? 1 : next.i === 2 ? -1 : 0) : 0;
      end.i = way > 0 ? 4 : way < 0 ? 5 : 3; end.face = f;
      segs.push(...tail);
    }
    const kept = d.segs.filter(s => s.at < ct.at);
    if (kept.length) { const z = kept[kept.length - 1]; z.n = Math.min(z.n, ct.at - z.at); }
    // (the hit stop's own freeze is in the path's rows)
    d.segs = [...kept, ...segs];
    for (const v of [d.dx, d.dy]) if (v) for (let t = ct.at; t < v.length; t++) v[t] = 0;
  }
  return { ...S, actors };
}

/** everything a fighter does from frame t on is these instead */
function onwards(d: Actor, t: number, segs: Seg[]) {
  const kept = d.segs.filter(s => s.at < t);
  if (kept.length) { const z = kept[kept.length - 1]; z.n = Math.min(z.n, t - z.at); }
  d.segs = [...kept, ...segs];
  for (const v of [d.dx, d.dy]) if (v) for (let u = t; u < v.length; u++) v[u] = 0;
}

/** a throw, from the catch on: the victim held by the thrower's grips, then let go, or broken */
function thrown(S: Scene, actors: Actor[], ct: Contact) {
  const d = actors[ct.def], att = actors[ct.att], pa = poseAt(att, ct.at); if (!pa) return;
  const row = att.C.grips?.[String(d.C.id)] ?? {}, key = `${pa.s.g}/${pa.s.i}`, brk = S.broke != null && S.broke > ct.at ? S.broke : null;
  const code = (fr: [number, number, string]) => ({ grip: parseInt(fr[2].substr(32, 2), 16), type: parseInt(fr[2].substr(2, 2), 16) });
  const segs: Seg[] = [], clamp = (x: number) => Math.max(STAGE.lo, Math.min(STAGE.hi, x));
  let last = { x: pa.x, y: 0, face: 1 as 1 | -1 }, t = ct.at, old = -1, last_key = key;
  for (; t < S.total && (brk == null || t < brk); t++) {
    const p = poseAt(att, t); if (!p?.fr || (p.s.g !== 15 && `${p.s.g}/${p.s.i}` !== key)) break;
    last_key = `${p.s.g}/${p.s.i}`;
    const { grip, type } = code(p.fr as [number, number, string]), pos = row[grip];
    // (let go: the frame whose code throws him, the last the table holds him on)
    const next = poseAt(att, t + dur(p.fr as [number, number, string])), on = next?.fr && (next.s.g === 15 || `${next.s.g}/${next.s.i}` === key) ? code(next.fr as [number, number, string]).grip : 0;
    if (!grip || !pos || (segs.length && type && !on)) break;
    const f = p.s.face;
    last = { x: p.x - f * pos[0], y: Math.max(0, p.y + pos[1]), face: (pos[3] & 1 ? -f : f) as 1 | -1 };
    const z = segs[segs.length - 1];
    if (z && grip === old && z.x0 === last.x) z.n++;
    else segs.push({ at: t, n: 1, g: 16, i: pos[2], e0: 0, hold: true, x0: last.x, y0: last.y, face: last.face, traced: true, heldBy: ct.att, ...(segs.length ? {} : { tint: 'hit' as const }) });
    old = grip;
  }
  if (!segs.length) return;
  const away: 1 | -1 = last.x >= pa.x ? 1 : -1;
  if (brk != null && t === brk) {
    // thrown clear (his place at the break: the last grip's), away from the thrower
    const n = startOf(d, 13, 32), f = (-away) as 1 | -1, lim = Math.min(ESC_X, jumpBackLimit(d.C.id, true));
    let x = last.x, y = last.y < ESC_LOW ? 0 : last.y, vy = ESC_UP, vx = ESC_X, e = 0;
    for (; t < S.total + 1; t++, e++) {
      const fall = e >= n;
      if (e === n) vx = lim; else { x += away * vx; y += vy; vy = Math.max(-FALL_LIMIT, vy - (fall ? JUMP_FALL : ESC_FALL)); }
      if (y <= 0 && vy < 0) { segs.push({ at: t, n: 1, g: 1, i: 3, hold: true, x0: clamp(x), face: f, traced: true }, ...(S.resume?.(ct.def, t + 1, clamp(x), f) ?? [])); break; }
      segs.push({ at: t, n: 1, g: fall ? 1 : 13, i: fall ? 11 : 32, e0: fall ? e - n : e, hold: true, x0: clamp(x), y0: Math.max(0, y), face: f, traced: true });
    }
    const q = poseAt(att, brk)!;
    onwards(att, brk, [{ at: brk, n: 1, g: 1, i: 10, hold: true, x0: q.x, face: q.s.face, traced: true }, { at: brk + 1, n: 1, g: 1, i: 3, hold: true, x0: q.x, face: q.s.face, traced: true },
      ...(S.resume?.(ct.att, brk + 2, q.x, q.s.face) ?? [])]);
  } else if (t < S.total) {
    const flung = PM.fling[att.C.id]?.[last_key];
    const rows = thrownRows(`${att.C.id}/${key}`), from = rows ? rows.findIndex(r => r[0] !== 16) : -1, f = pa.s.face, q = poseAt(att, t) ?? pa;
    if (rows && from > 0) {
      const r0 = rows[from - 1];
      rows.slice(from).forEach(([g, i, e, x, y, turn], j) => segs.push({ at: t + j, n: 1, g, i, e0: e, hold: true, x0: clamp(last.x + f * (x - r0[3])), y0: Math.max(0, j ? y : last.y + y - r0[4]), face: (turn > 0 ? f : -f) as 1 | -1, traced: true }));
    } else if (flung) {
      let e = 0;
      flung.forEach(([g, i, x, y], j) => { e = j && flung[j - 1][0] === g && flung[j - 1][1] === i ? e + 1 : 0; segs.push({ at: t + j, n: 1, g, i, e0: e, hold: true, x0: clamp(last.x + q.s.face * x), y0: Math.max(0, y), face: (-q.s.face) as 1 | -1, traced: true }); });
      const z = segs[segs.length - 1];
      segs.push({ at: z.at + 1, n: FLAT, g: 13, i: 26, e0: 1, hold: true, x0: z.x0, face: z.face, traced: true }, { at: z.at + 1 + FLAT, n: 60, g: 13, i: 31, hold: true, x0: z.x0, face: z.face, traced: true });
    } else {
      let x = last.x, y = last.y, vy = FLING.y, e = 0;
      const dir = q.s.face;
      for (; t < S.total; t++, e++) {
        x += dir * FLING.x; y += vy; vy -= FLING.g;
        if (y <= 0 && vy < 0) { segs.push({ at: t, n: FLAT, g: 13, i: 26, e0: 1, hold: true, x0: clamp(x), face: (-dir) as 1 | -1, traced: true }, { at: t + FLAT, n: 60, g: 13, i: 31, hold: true, x0: clamp(x), face: (-dir) as 1 | -1, traced: true }); break; }
        segs.push({ at: t, n: 1, g: 13, i: e < FLING.up ? 18 : 23, e0: e < FLING.up ? e : e - FLING.up, hold: true, x0: clamp(x), y0: y, face: (-dir) as 1 | -1, traced: true });
      }
    }
  }
  onwards(d, ct.at, segs);
}
