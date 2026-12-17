/* The second step played by the simulation, from the state the first level leaves.

   A cell's first level (engine.ts sceneOf) ends on its second decision (decision.ts), or the frame
   before the second step's first input where that comes sooner (a medium chained to the light,
   pressed before either side is free). The second
   step's plan (second.ts secondPlan: the measured cell's inputs and timing) is played by the same
   rules as the first level: hitsim.ts (contacts, hit stops, reactions, slides; the plan's frames
   are the measured cell's, hit stops included, so they keep their timing), measured.ts
   (measured paths) and push.ts (push boxes). sceneFrom then joins the two: the first level's
   frames up to its last, then the second step's, each fighter carried on from where the first
   level leaves him (his place there is the second step's starting state). The clip is continuous:
   both levels as one.

   stateAt reads that state from any scene frame: each fighter's place, facing, animation and
   frame into it, and what is left of a hit stop. */
import type { Actor, Scene, Seg, Spark } from './Duel';
import { ATTACKS, DEFENCES, LEAD, planScene, resolve, sceneOf } from './engine';
import type { Loaded } from './frames';
import { playRules } from './hitsim';
import { playMeasured } from './measured';
import { playPush } from './push';
import { playWalls } from './camera';
import { poseAt } from './scene';
import { CAP_EDGE, holdStops, secondPlan, STOP_HOLD } from './second';
import type { SecondData } from './SecondStep';

type Free = Scene & { free: number };

/** one fighter's state on a frame */
export interface FighterState { id: number; x: number; y: number; face: 1 | -1; g: number; i: number; e: number; hitStop: number }
/** the scene's state on frame t (its index): every fighter on screen */
export function stateAt(S: Scene, t: number): FighterState[] {
  return S.actors.flatMap(a => {
    const p = poseAt(a, t); if (!p) return [];
    const hs = (p.s.fz ?? []).reduce((m, [f, L]) => (t >= f && t < f + L ? Math.max(m, f + L - t) : m), 0);
    return [{ id: a.C.id, x: p.x, y: p.y, face: p.s.face, g: p.s.g, i: p.s.i, e: p.e, hitStop: hs }];
  });
}

/** an actor's frames from..to-1 as one-frame segments (its pose each frame), moved dx across */
function bake(a: Actor, from: number, to: number, dx: number | ((t: number) => number) = 0): Seg[] {
  const out: Seg[] = [], at = typeof dx === 'number' ? () => dx : dx;
  for (let t = from; t < to; t++) {
    const p = poseAt(a, t); if (!p) continue;
    out.push({ at: t, n: 1, g: p.s.g, i: p.s.i, e0: p.e, hold: true, x0: p.x + at(t), y0: p.y, face: p.s.face, ...(p.s.tint ? { tint: p.s.tint } : {}), ...(p.s.follow != null ? { follow: p.s.follow } : {}) });
  }
  return out;
}

/** `next` from the end of `first`: first's frames to its last, then next's from there on, each
 *  fighter moved so he carries on from where first leaves him. Both scenes count frames alike
 *  (the same lead) */
/** B from frame t, where A (the first level) shows the same animation the frame before: on from
 *  A's animation frame, and the rest of A's freeze (a hit stop the first level's contact started
 *  runs on past the join) */
function goOn(A: Actor, B: Actor, t: number): Actor {
  const pa = poseAt({ ...A, dx: undefined, dy: undefined }, t - 1), j = B.segs.findIndex(s => s.at <= t && s.at + s.n > t), s = B.segs[j];
  if (!pa || !s || s.traced || s.still || s.g !== pa.s.g || s.i !== pa.s.i) return B;
  const e = poseAt({ ...A, dx: undefined, dy: undefined, segs: [{ ...pa.s, n: t + 1 - pa.s.at }] }, t)!.e;
  const left = (pa.s.fz ?? []).filter(z => z[0] + z[1] > t).map(z => [t, z[0] + z[1] - t, z[2]] as [number, number, boolean]);
  const segs = [...B.segs];
  segs[j] = { ...s, e0: e - (t - s.at), from: undefined, fz: [...(s.fz ?? []).filter(z => z[0] < t), ...left, ...(s.fz ?? []).filter(z => z[0] >= t)] };
  return { ...B, segs };
}

export function sceneFrom(first: Free, next: Free): Free & { joined: number } {
  const end = first.total - 1, total = next.total;
  const ids = [...new Set([...first.actors, ...next.actors].map(a => a.C.id))];
  const shift = new Map<number, number>();
  const last = (first.contacts ?? []).filter(c => c.at <= end).sort((u, v) => u.at - v.at).pop();
  // (a guard in the air is next's to play from the same contact, measured.ts airGuard: first's
  // slide for it doesn't go on)
  const aloft = !!last && last.kind === 'guard' && (poseAt(first.actors[last.def], last.at)?.y ?? 0) > 2;
  const slider = last && end - last.at < 30 && !aloft ? first.actors[last.def] : undefined;
  const actors: Actor[] = ids.map(id => {
    const A = first.actors.find(a => a.C.id === id);
    let B = next.actors.find(a => a.C.id === id);
    // a plan's reaction to first's last contact that slides him the other way (it doesn't know a
    // cross-up turned him) loses its slide: first's goes on instead (slid, below)
    if (A && B && A === slider && last && (A.dx?.length ?? 0) > end + 1) {
      const d = A.dx!, i = B.segs.findIndex(s => s.at <= last.at && s.at + s.n > end + 1 && s.x1 != null);
      const s = B.segs[i], mine = s ? d[Math.min(s.at + s.n, d.length - 1)] - d[Math.min(last.at, d.length - 1)] : 0;
      if (s && Math.abs(mine) >= 1 && (s.x1! - s.x0) * mine < 0) {
        const gone = s.x1! - s.x0;
        B = { ...B, segs: B.segs.map((q, k) => k === i ? { ...q, x1: q.x0 } : k > i ? { ...q, x0: q.x0 - gone, x1: q.x1 != null ? q.x1 - gone : undefined } : q) };
      }
    }
    const pa = A && poseAt(A, end), pb = B && poseAt(B, end), dx = pa && pb ? pa.x - pb.x : 0;
    shift.set(id, dx);
    const base = (A ?? B)!;
    // a slide that first's last contact started on its defender and that runs past first's end (a
    // guard's push back) goes on
    // (held through next's stops as next holds him: holdStops)
    const held = (t: number) => t - (next.dim ?? []).reduce((m, d) => m + Math.max(0, Math.min(t, d.at + d.n + (A?.team === 0 ? STOP_HOLD : 0)) - d.at), 0);
    // (unless next plays that contact's reaction itself: a segment from the contact on that
    // carries him at least half as far as first's slide over the same frames, the run's own slide,
    // as a combo's first hit does; a plan's reaction with a step of its own leaves first's slide
    // to go on)
    // (and the same way: a plan's reaction that slides him the other way, not knowing a cross-up
    // turned him, replays nothing)
    const own = (s: Seg) => {
      const d = A && A === slider ? A.dx : undefined;
      return d && d.length > end + 1 ? d[Math.min(s.at + s.n, d.length - 1)] - d[Math.min(last!.at, d.length - 1)] : 0;
    };
    const replays = !!B && !!last && B.segs.some(s => s.at <= last.at && s.at + s.n > end + 1 && s.x1 != null && Math.abs(s.x1 - s.x0) > Math.max(1, Math.abs(own(s)) / 2)
      && (Math.abs(own(s)) < 1 || (s.x1 - s.x0) * own(s) > 0));
    const slid = (t: number) => A && A === slider && !replays && (A.dx?.length ?? 0) > end + 1 ? A!.dx![Math.min(held(t), A!.dx!.length - 1)] - A!.dx![end] : 0;
    // a replayed contact: next's reaction slides him from the contact on (the run's slide, at an
    // even pace), first's only after its hit stop. He takes the run's whole slide, lined up on the
    // contact, and next's reaction makes up the difference from first's place at the join by its
    // end, so he neither jumps at the join nor slides twice
    const rs = replays && A && B ? B.segs.find(s => s.at <= end + 1 && s.at + s.n > end + 1) : undefined;
    const qa = rs && poseAt(A!, last!.at), qb = rs && poseAt(B!, last!.at);
    const onContact = qa && qb ? qa.x - qb.x : dx, gap = dx - onContact, stop = rs ? rs.at + rs.n : 0;
    const off = (t: number) => rs && t < stop ? onContact + gap * (stop - t) / Math.max(1, stop - end - 1) : rs ? onContact : dx + slid(t);
    const segs = [...(A ? bake(A, 0, end + 1) : []), ...(B ? bake(A ? goOn(A, B, end + 1) : B, end + 1, total, off) : [])];
    // a hit assist stays on the screen (its hops off go past it)
    if (base.assist) for (const s of segs) if (s.g === 13) { s.x0 = Math.max(-CAP_EDGE, Math.min(CAP_EDGE, s.x0)); if (s.x1 != null) s.x1 = Math.max(-CAP_EDGE, Math.min(CAP_EDGE, s.x1)); }
    return { ...base, dx: undefined, dy: undefined, segs };
  });
  const by = (x: number) => { let best = 0, d = Infinity; for (const a of next.actors) { const p = poseAt(a, end); if (p && Math.abs(p.x - x) < d) { d = Math.abs(p.x - x); best = shift.get(a.C.id) ?? 0; } } return best; };
  const sparks: Spark[] = [...first.sparks.filter(s => s.at <= end), ...next.sparks.filter(s => s.at > end).map(s => ({ ...s, x: s.x + by(s.x) }))];
  // a contact names its fighters by their place in its own scene's list
  const at = (S: Free) => (k: number) => ids.indexOf(S.actors[k].C.id);
  const re = (S: Free) => (c: NonNullable<Scene['contacts']>[number]) => ({ ...c, att: at(S)(c.att), def: at(S)(c.def) });
  const contacts = [...(first.contacts ?? []).filter(c => c.at <= end).map(re(first)), ...(next.contacts ?? []).filter(c => c.at > end).map(re(next))];
  const labels = [...(first.labels ?? []).filter(l => l.at - 1 + first.free <= end), ...(next.labels ?? []).filter(l => l.at - 1 + first.free > end)];
  return { ...next, actors, sparks, contacts, labels, total, free: first.free, joined: end };
}

/** a contact is a spark on the frame a fighter's guard or hit segment starts, tinted (hitsim.ts):
 *  where the plan draws the guard or reaction without the tint, or as part of a longer one (a
 *  second block in a guard it holds), the segment is split there and tinted */
function marked<S extends Scene>(S: S): S {
  const actors = S.actors.map(a => ({ ...a, segs: a.segs.map(x => ({ ...x })) }));
  for (const sp of S.sparks) {
    if (sp.kind !== 'hit' && sp.kind !== 'guard') continue;
    const g = sp.kind === 'guard' ? 5 : 13;
    if (actors.some(a => a.segs.some(x => x.at === sp.at && x.tint === sp.kind))) continue;
    // the fighter in that kind of animation on the spark's frame, nearest the spark
    const cand = actors.map(a => ({ a, j: a.segs.findIndex(x => x.at <= sp.at && sp.at < x.at + x.n && x.g === g) }))
      .filter(o => o.j >= 0).sort((u, v) => Math.abs((poseAt(u.a, sp.at)?.x ?? 0) - sp.x) - Math.abs((poseAt(v.a, sp.at)?.x ?? 0) - sp.x))[0];
    if (!cand) continue;
    const x = cand.a.segs[cand.j];
    if (x.at === sp.at) { x.tint = sp.kind; continue; }
    // split: the part from the spark on is a new segment, its motion carried on from there
    const k = (sp.at - x.at) / x.n, xm = x.x1 != null ? x.x0 + (x.x1 - x.x0) * k : x.x0, ym = x.y1 != null ? (x.y0 ?? 0) + (x.y1 - (x.y0 ?? 0)) * k : x.y0;
    const rest: Seg = { ...x, at: sp.at, n: x.at + x.n - sp.at, x0: xm, y0: ym, tint: sp.kind, from: undefined, fz: undefined, e0: undefined };
    x.n = sp.at - x.at; if (x.x1 != null) x.x1 = xm; if (x.y1 != null) x.y1 = ym;
    cand.a.segs.splice(cand.j + 1, 0, rest);
  }
  return { ...S, actors };
}

/** the second step's scene, state st, Magneto's choice m against Ryu's r, from the end of the first
 *  level of the explorer cell (attack st.a, defence d0, by default the state's own) */
export function secondSim(D2: SecondData, st: string, m: string, r: string, L: Loaded, d0?: string, tr?: boolean, part?: 'first' | 'next' | 'plan' | 'rules'): (Free & { joined: number; decide: number }) | null {
  const S = D2.states[st], c = S?.cells[m]?.[r];
  if (!S || !c) return null;
  const hit = S.kind === 'hit', T = tr ?? (hit ? !!(S as { tr?: boolean }).tr : false), call = !!S.call;
  const a = ATTACKS.find(x => x.id === S.a), d = DEFENCES.find(x => x.id === (d0 ?? S.d));
  if (!a || !d) return null;
  // the second decision, or earlier where the second step's first input comes before it (a medium
  // chained to the light): the first level ends the frame before
  const own = [...(c.moves?.mag ?? []).map(q => q[0]), ...(c.moves?.ryu ?? []).map(q => q[0]), ...(c.blocks ?? []), ...(c.hits ?? []).map(h => h[0])]
    .filter(f => f > 1);
  // (and before a stop, the snapback's in the light's hit stop: the step's scene holds it, holdStops)
  // the first level runs to the frame before the step's first input or stop: until then the game
  // plays the first level's cell, whatever the step's cell is
  const decide = Math.max(1, Math.min(S.free.ryu, S.free.magneto, ...own.map(f => f - 1), ...(c.stop ?? []).map(([f]) => f - 1)));
  const first = sceneOf(a, d, resolve(a, d, { tr: T, F: L.moves, call }), L, false, decide, true);
  const o = secondPlan(S, m, r, c, L, d0, T);
  if (!o) return null;
  // the first level's contacts are played already (first): the rules play the second step's own
  const planned0 = planScene(o.plan, L, LEAD, o.last), cut = planned0.free - 1 + decide;
  const planned = marked({ ...planned0, sparks: planned0.sparks.filter(s => s.at > cut) });
  // the measured stops held last: the rules and the measured motion play the plan's frames, which
  // count the stops' frames as the runs do
  // (a guard in the air that first's last frames start goes on: measured.ts airGuard, from the
  // same contact, its fighters by their place in next's list)
  const idx = (k: number) => planned.actors.findIndex(x => x.C.id === first.actors[k]?.C.id);
  const airs = (first.contacts ?? []).filter(x => x.kind === 'guard' && x.at <= cut).map(x => ({ ...x, att: idx(x.att), def: idx(x.def) })).filter(x => x.att >= 0 && x.def >= 0);
  const next = holdStops(playPush(playMeasured(playRules(planned, { pushBlock: d.id === 'pb', timed: true }), d.id, airs)), c, planned0.free - 1);
  // part: one of the pieces alone (for checking them)
  if (part) return { ...(part === 'first' ? first : part === 'next' ? next : part === 'rules' ? playRules(planned, { pushBlock: d.id === 'pb', timed: true }) : planned), joined: first.total - 1, decide };
  return { ...follows(playWalls(sceneFrom(first, next))), decide };
}

/** an assist's segments that follow Ryu (Seg.follow): where Ryu is as the scene plays, that far
 *  across, no further than the screen's edge (CAP_EDGE) */
function follows<S extends Scene>(S: S): S {
  const ryu = S.actors.find(a => a.point && a.team === 0);
  if (!ryu || !S.actors.some(a => a.segs.some(s => s.follow != null))) return S;
  const at = (t: number, k: number) => Math.max(-CAP_EDGE, Math.min(CAP_EDGE, (poseAt(ryu, t)?.x ?? 0) + k));
  return { ...S, actors: S.actors.map(a => !a.segs.some(s => s.follow != null) ? a : { ...a, segs: a.segs.map(s => {
    if (s.follow == null) return s;
    const x0 = at(s.at, s.follow), y = poseAt(ryu, s.at)?.y;
    return { ...s, x0, x1: s.x1 != null ? x0 : undefined, ...(y != null ? { y0: y, y1: s.y1 != null ? y : undefined, arc: undefined } : {}) };
  }) }) };
}
