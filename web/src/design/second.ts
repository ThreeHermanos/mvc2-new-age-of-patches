/* The second step's scenes: a blocked light of Magneto's (the first step, the explorer's own cell,
   engine.ts), then his second choice against Ryu's, played out the way the sub-matrix cell
   measured it (wakeup2.json, from tests/autotest/test_wakeup2.py). Times are the explorer's
   frames: 1 is Ryu's first free frame after the knockdown, and the light is blocked on it.

   What decides the cell (who is hit, blocks or is thrown, and on which frame; the damage; who is
   free when) is the cell's. How each side's choice was played (when Magneto's chain, walk, jump
   or throw starts, when Ryu's answer comes out) is test_wakeup2.py's inputs, with the start
   frames its runs logged where the input alone doesn't fix them (START). The rest is drawing:
   positions and distances are a sketch, not measured. */
import { ATTACKS, DEFENCES, SRK_LAND, Track, planScene, resolve, type Plan } from './engine';
import { MAGNETO, RYU, fallbackMoves, timing, type Loaded, type MoveData, type Timing } from './frames';
import type { Scene, Spark } from './Duel';
import type { SecondCell, SecondData, SecondState } from './SecondStep';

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
  magJLK: d(MAGNETO, 12, 0, 3, 10, 23),
  ryuCrLP: d(RYU, 9, 0, 4, 3, 15), ryuCrMP: d(RYU, 9, 1, 7, 4, 20), ryuSHP: d(RYU, 7, 2, 9, 3, 27),
  ryuSrk: d(RYU, 21, 2, 4, 14, 40, 13), ryuJump: d(RYU, 1, 0, 0, 0, 46),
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
const LIGHT: Record<string, string> = { meaty: 'cr.LK', slp: 's.LP', tjf: 'j.LK', tjx: 'j.HK' };
/** mag2(): →+HP this many frames after Magneto's free frame (after a ground light) or Ryu's
 *  (after a tri-jump) */
const THROW_AT: Record<string, number> = { meaty: 10, slp: 10, tjf: 7, tjx: 7 };
/** mag2(): the second tri-jump's super jump, after his free frame; then the air dash and the j.LK */
const TJ_START: Record<string, number> = { meaty: 0, slp: 0, tjf: 0, tjx: 12 };
const TJ_DASH = 10, TJ_KICK = 15;
/** the air dash's direction: down-forward, or straight down from on top of Ryu (after the cross-up) */
const TJ_DOWN = new Set(['tjx']);
/** mag2(): the shimmy walks until this many frames after Ryu is free, then crouches and waits */
const SHIMMY_PAST = 4;
/** ryu2(): the Shoryuken's motion again every 8 frames from his free frame, LP on it and 2 later */
const SRK_TRIES = [0, 2, 8, 10, 16, 18, 24, 26];
/** the frames the runs logged (the attack number changing in each run's log), where the inputs
 *  alone don't fix them: after a ground light the chain comes out on frame 12; after a tri-jump
 *  a heavy starts 2 frames after his free frame and a light 3 (the press on the free frame is
 *  lost), and the medium chained to that light 12 frames after it, standing (s.MK, also for
 *  the cr.MK input); Ryu's first jab of the mash starts on frame 26 */
const START = { chain: 12, heavy: 2, light: 3, medium: 12, jab: 26 };

/** Magneto's attacks of each choice: animation, move, name, how high it hits (spark height) */
const ATK: Record<string, { k: K; a: string; name: string; y: number }> = {
  crmk: { k: 'magCrMK', a: 'crMK', name: 'cr.MK', y: 22 }, crhk: { k: 'magCrHK', a: 'crHK', name: 'cr.HK', y: 18 },
  smk: { k: 'magSMK', a: 'sMK', name: 's.MK', y: 55 }, shk: { k: 'magSHK', a: 'sHK', name: 's.HK', y: 60 },
  shp: { k: 'magSHP', a: 'sHP', name: 's.HP', y: 74 }, crhp: { k: 'magCrHP', a: 'crHP', name: 'cr.HP', y: 70 },
  crlk: { k: 'magCrLK', a: 'crLK', name: 'cr.LK', y: 20 }, slk: { k: 'magSLK', a: 'sLK', name: 's.LK', y: 50 },
  jlk: { k: 'magJLK', a: 'jLK', name: 'j.LK', y: 70 }, shpThrow: { k: 'magSHP', a: 'sHP', name: 's.HP', y: 74 },
};

type Atk = { at: number; k: K; a: string; name: string; y: number; chained?: boolean };
type Out = { plan: Plan; last: number };

const LEAD = 17;   // the scene starts 16 frames before frame 1: the light on its way in

/** the second step of state `st`: Magneto's choice m against Ryu's r */
export function secondScene(D: SecondData, st: string, m: string, r: string, L: Loaded): (Scene & { free: number }) | null {
  const S = D.states[st], c = S?.cells[m]?.[r];
  if (!S || !c) return null;
  const o = secondPlan(S, m, r, c, L);
  return o && planScene(o.plan, L, LEAD, o.last);
}

export function secondPlan(S: SecondState, m: string, r: string, c: SecondCell, L: Loaded | null): Out | null {
  const a = ATTACKS.find(x => x.id === S.a), dd = DEFENCES.find(x => x.id === S.d);
  if (!a || !dd) return null;
  const F = L?.moves ?? fallbackMoves(), MV = movesOf(L);
  // the first step: the explorer's own cell (no special in it, so True Reversals changes nothing)
  const first = resolve(a, dd, { tr: false, F }).plan;
  const R = first.ryu, M = first.mag;
  const sparks: Spark[] = first.sparks.filter(s => s.at <= S.contact);
  const labels: Plan['labels'] = [];
  const rf = S.free.ryu, mf = S.free.magneto, ground = GROUND.has(S.a);
  const rx0 = R.pos(S.contact).x;
  const say = (at: number, n: number, text: string) => labels.push({ at, n, text });
  say(-16, 17, `Step 1: Magneto's ${LIGHT[S.a]}, timed for frame 1.`);
  say(1, 10, `Frame 1: Ryu blocks the ${LIGHT[S.a]}.`);

  /* ---------- Magneto ---------- */
  const atks: Atk[] = [];
  const A = (at: number, x: keyof typeof ATK, chained?: boolean): Atk => ({ at, ...ATK[x], chained });
  if (m in ATK && !['crlk', 'slk', 'jlk', 'shpThrow'].includes(m)) {
    if (ground) atks.push(A(START.chain, m as keyof typeof ATK, true));
    else if (m === 'crmk' || m === 'smk') {
      const l = mf + START.light;
      atks.push(A(l, m === 'crmk' ? 'crlk' : 'slk'), { ...A(l + START.medium, 'smk', true) });
    } else atks.push(A(mf + START.heavy, m as keyof typeof ATK));
  }
  const optAt = atks[0]?.at ?? mf;
  const cut = Math.max(S.contact + 1, Math.min(optAt, mf));
  const mp = M.cut(cut);
  const side: 1 | -1 = mp.x >= rx0 ? 1 : -1, toward = (-side) as 1 | -1;   // Magneto's side of Ryu; his face
  let xm = mp.x;
  // the light's end: he stands (or crouches, after a low) until his option starts
  if (cut < optAt) M.put(cut, optAt - cut, 'stand', xm, { face: toward });
  /** an attack of his is out (start-up or active): Ryu guards, if he holds back */
  const outs: [number, number][] = [];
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
        // the cr.HK slides in from its first active frame (kick_move: 5 dots a frame, slowing)
        const x1 = near(xm + toward * 94, 56);
        M.put(k.at, n, k.a, xm, { x1, face: toward }).put(k.at + n, 23, 'crHKEnd', x1, { face: toward });
        xm = x1; n += 23;
      } else M.put(k.at, n, k.a, xm, { face: toward });
      M.span(k.at, k.at + mv.startup - 1, 'su', `${k.name}: start-up`).span(k.at + mv.startup - 1, k.at + mv.startup - 1 + mv.active, 'ac', `${k.name}: active`);
      outs.push([k.at, k.at + mv.startup - 1 + mv.active]);
      if (last) M.put(k.at + n, 120, 'crouch', xm, { face: toward });
    });
    say(optAt, 14, `Frame ${optAt}: ${ground ? `Magneto chains his ${atks[0].name} to the ${LIGHT[S.a]}.` : `Magneto, back on the ground, does his ${atks[0].name}.`}`);
    if (atks.length > 1) say(atks[1].at, 12, `Frame ${atks[1].at}: the s.MK, chained to it.`);
  } else if (m === 'throw') {
    // walks in (→ tracked toward Ryu) from his free frame, →+HP on THROW_AT
    const tp = (ground ? mf : rf) + THROW_AT[S.a], x1 = near(xm + toward * 3.7 * (tp - mf));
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
    // walks with ← held (not tracked: after the cross-up that is toward Ryu), then crouches
    const stop = rf + SHIMMY_PAST, dir = (S.a === 'tjx' ? toward : side) as 1 | -1;
    const x1 = dir === toward ? near(xm + dir * 3 * (stop - mf)) : xm + dir * 3 * (stop - mf);
    M.put(mf, stop - mf, dir === toward ? 'walkF' : 'walkB', xm, { x1, face: toward }).span(mf, stop, 'wk', dir === toward ? 'walks (← held, toward Ryu now)' : 'walks back');
    xm = x1;
    M.put(stop, 120, 'crouch', xm, { face: toward });
    if (c.k === 'hitR') {
      const mv = MV.magCrHK, at0 = c.at! - mv.startup + 1;
      atks.push({ at: at0, ...ATK.crhk });
      const xe = near(xm + toward * 40, 56);
      M.put(at0, mv.startup + 20, 'crHK', xm, { x1: xe, face: toward }).put(at0 + mv.startup + 20, 23, 'crHKEnd', xe, { face: toward })
        .put(at0 + mv.startup + 43, 60, 'crouch', xe, { face: toward });
      outs.push([at0, at0 + mv.startup - 1 + mv.active]);
    }
    say(mf, Math.max(12, stop - mf), `Frame ${mf}: ${opt}`);
  } else if (m === 'tj') {
    // super jump (↓ ↑), the air dash on TJ_DASH, j.LK on TJ_KICK
    const j0 = mf + TJ_START[S.a], mv = MV.magJLK, kAt = j0 + TJ_KICK;
    const contact = c.k === 'hitR' ? c.at! : c.blocks?.[0] ?? kAt + mv.startup - 1;
    const land = Math.max(contact + 3, kAt + mv.startup + 1);
    const xl = TJ_DOWN.has(S.a) ? xm : rx0 + side * 40;
    const xd = xm + (xl - xm) * 0.3;
    if (j0 > cut) M.put(cut, j0 - cut, 'stand', xm, { face: toward });
    M.put(j0, TJ_DASH, 'sjumpUp', xm, { y0: 0, y1: 85, face: toward }).span(j0, j0 + TJ_DASH, 'ai', 'super jump')
      .put(j0 + TJ_DASH, TJ_KICK - TJ_DASH, 'airdash', xm, { x1: xd, y0: 85, y1: 50, face: toward }).span(j0 + TJ_DASH, kAt, 'ai', 'air dash')
      .put(kAt, land - kAt, 'jLK', xd, { x1: xl, y0: 50, y1: 0, face: toward })
      .put(land, 4, 'land', xl, { face: toward }).put(land + 4, 120, 'crouch', xl, { face: toward });
    outs.push([kAt, kAt + mv.startup - 1 + mv.active]);
    atks.push({ at: kAt, ...ATK.jlk });
    xm = xl;
    say(j0, 14, `Frame ${j0}: ${opt}`);
  }

  /* ---------- the push block: pressed in the light's block stun, it slides Magneto away once
     the light's hitstop (10 frames) is over, for 27 frames (act_guard_back) ---------- */
  const PB = S.contact + 10;
  if (r === 'pb') slide(M, PB, PB + 27, side > 0 ? Math.min(120, 190 - xm) : Math.max(-120, -190 - xm));

  /* ---------- Ryu ---------- */
  const crouching = ['cg', 'mash', 'srk', 'pb'].includes(r);
  const faceR = (t: number): 1 | -1 => M.pos(t).x >= R.pos(t).x ? 1 : -1;
  const stun = crouching ? 'cguardHit' : 'guardHit';
  R.cut(S.contact + 1);
  // the light's block stun: he can't act until his free frame, rf
  R.put(S.contact + 1, rf - S.contact - 1, stun, rx0, { face: faceR(2), tint: 'guard' }).span(S.contact + 1, rf, 'gu', 'block stun');
  if (r === 'pb') {
    R.span(S.contact + 1, PB + 27, 'gu', 'push block');
    say(S.contact + 1, PB + 16, `Ryu presses LP+HP in the block stun: a push block, and Magneto slides away.`);
  }
  const isOut = (t: number) => outs.some(([s, e]) => s <= t && t < e);
  /** Ryu's answer from his free frame f on (nothing hits him there): what ryu2() holds and presses */
  const answer = (f: number, after: boolean) => {
    const x = R.pos(f).x, face = faceR(f);
    R.cut(f);
    switch (r) {
      case 'cg': case 'pb': R.put(f, 120, 'crouch', x, { face }); break;
      case 'sg': {
        // ← with nothing out is a walk back; it is a guard once an attack is out
        const next = outs.map(([s]) => s).filter(s => s > f).sort((p, q) => p - q)[0];
        if (isOut(f)) R.put(f, 120, 'guard', x, { face });
        else {
          const end = Math.min(next ?? f + 60, f + 60), x1 = x - face * 1.5 * (end - f);
          R.put(f, end - f, 'walkB', x, { x1, face }).put(end, 120, next ? 'guard' : 'stand', x1, { face });
        }
        break;
      }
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
        for (let t = after ? f + 4 : START.jab; t < f + 90; t += MV.ryuCrLP.total + 1) R.move(t, MV.ryuCrLP, 'jab', x, 'cr.LP', { face }).put(t + MV.ryuCrLP.total, 1, 'crouch', x, { face });
        break;
      }
      case 'thr': {
        // ←+HP with Magneto out of reach is his s.HP
        const t = after ? f + 1 : rf;
        R.put(f, t - f, 'guard', x, { face }).move(t, MV.ryuSHP, 'sHP', x, 'the throw finds no one: s.HP', { face }).put(t + MV.ryuSHP.total, 120, 'stand', x, { face });
        break;
      }
      case 'srk': {
        const t = SRK_TRIES.map(k => rf + k).find(k => k >= f);
        R.put(f, 120, 'crouch', x, { face });
        if (t !== undefined) srk(t, x, face, c.k === 'hitR' && c.at! > t ? Math.min(SRK_LAND, c.at! - t - 2) : SRK_LAND);
        break;
      }
    }
  };
  const srk = (t: number, x: number, face: 1 | -1, n = SRK_LAND) => {
    R.cut(t);
    R.move(t, MV.ryuSrk, 'srk', x, 'Shoryuken', { x1: x + face * 24, arc: 80, tint: 'inv', tintN: MV.ryuSrk.inv ?? 13, face });
    R.steps[R.steps.length - 1].n = n;
    R.put(t + n, 120, 'crouch', x + face * 24, { face });
  };

  // Magneto's contacts on Ryu: the blocks, then the hit (the cell's frames)
  const atkAt = (f: number) => [...atks].reverse().find(k => k.at + MV[k.k].startup - 1 <= f) ?? atks[0];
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
      const name = m === 'shimmy' ? 'cr.HK' : k?.name ?? 'attack';
      say(at, 30, chainHit
        ? `Frame ${at}: the ${name} hits; the s.MK chained to it hits on frame ${chainHit}${dmg(c.dmg.ryu, true)}.`
        : m === 'shimmy' ? `Frame ${at}: Magneto's cr.HK punishes Ryu's attack${dmg(c.dmg.ryu)}.` : `Frame ${at}: Magneto's ${name} hits${dmg(c.dmg.ryu)}.`);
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
      } else {
        M.knock(at, q, dirM, toward, { h: by === 'srk' ? 70 : 30, d: 60 });
        say(at, 30, `Frame ${at}: Ryu's ${by === 'srk' ? 'Shoryuken' : 's.HP (his ←+HP finds no one to throw)'} hits Magneto${dmg(c.dmg.magneto)}.`);
      }
      M.span(at, at + 30, 'wk', 'hit');
      sparks.push({ at, n: 12, x: (R.pos(at).x + q.x) / 2, y: by === 'srk' ? Math.max(60, q.y + 40) : by === 'sHP' ? 70 : 34, kind: 'hit' });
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
    default:
      if (!blocks.length) say(Math.max(rf, optAt) + 2, 24, r === 'pb' && atks.length ? `Magneto's ${atks[atks.length - 1].name} doesn't reach: nothing lands.` : 'Nothing lands.');
  }
  // who is free first afterwards
  const fr = c.free?.ryu, fm = c.free?.magneto;
  if (fr != null && fm != null) {
    const at = Math.max(fr, fm);
    say(Math.min(fr, fm), at - Math.min(fr, fm) + 24, fr === fm ? `Both are free on frame ${fr}.` : `${fm < fr ? 'Magneto' : 'Ryu'} is free first: frame ${Math.min(fr, fm)}, ${fm < fr ? 'Ryu' : 'Magneto'} on ${at}.`);
    end = Math.max(end, at + 16);
  }
  return { plan: { ryu: R, mag: M, psy: null, cap: null, sparks, labels }, last: Math.min(110, Math.max(end, rf + 20)) };
}

/** what Magneto's choice does as it starts, for the ones that aren't an attack */
function labelsOf(m: string) {
  switch (m) {
    case 'throw': return 'Magneto walks in to throw.';
    case 'shimmy': return 'Magneto walks with ← held (the shimmy), then crouches and waits.';
    case 'tj': return 'Magneto super-jumps again: air dash, j.LK.';
  }
  return '';
}

/** Ryu's answer, where it is what decides the cell: what he does and the frame it starts */
function rAction(c: SecondCell, r: string): { a: string; at: number } | null {
  const at = c.at ?? 0;
  if (c.k === 'hitM') {
    if (r === 'srk') return { a: 'srk', at: at - DEFS.ryuSrk.t.startup + 1 };
    if (r === 'thr') return { a: 'sHP', at: at - DEFS.ryuSHP.t.startup + 1 };
    return { a: 'jab', at: at - DEFS.ryuCrLP.t.startup + 1 };
  }
  if (c.k === 'thrM') return { a: 'throw', at };
  return null;
}

/** the frames of the same choice's blocked cell in this state: its n-th block */
function sibling(S: SecondState, m: string, n: number) {
  for (const r of ['cg', 'sg', 'ub', 'mash', 'thr', 'srk', 'pb']) {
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

/** the push block: everything of Magneto's from frame a moves dx further, reached by frame b */
function slide(T: Track, a: number, b: number, dx: number) {
  const off = (t: number) => dx * Math.min(1, Math.max(0, (t - a) / (b - a)));
  T.steps = T.steps.map(s => s.at + s.n <= a ? s : { ...s, x0: s.x0 + off(s.at), x1: (s.x1 ?? s.x0) + off(s.at + s.n) });
}
