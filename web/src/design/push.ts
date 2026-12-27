/* The game's push boxes over a played scene (pl_push_ck, pl_sub.c): every frame each fighter on one
   side is checked against each fighter on the other side (the points, and the assists while they
   are in), and two bodies that overlap are pushed apart:

   - the box is the fighter's push box for his stance (hit_box_tbl[PUSH_BOX + pl_stance], pl_data.h:
     standing, crouching, in the air or down), its centre placed along his facing;
   - no push while either fighter throws or is thrown (PL_CATCH, pl_caught's push_ng_timer), while
     both are in a hit stop, or while an assist hops off the screen (act_change_out's push_ng_timer;
     its end pose before, act_change_assist_end, still pushes);
   - an assist jumping in is standing (pl_assist_in_set keeps his stance);
   - a measured run (a segment marked pushed) has the game's pushes in it: it isn't pushed again, and the
     other fighter takes his own share;
   - two in the air, or two on the ground, move apart by half the overlap each (push_both, at most
     32 dots in all); one in the air and one on the ground, the one in the air alone moves out
     (push_one, at most 16 dots a frame).

   A push moves the fighter for good: what the scene plans afterwards starts from where it left
   him. The stage walls (push_one against a fighter at the wall) aren't modelled: the scenes stay
   in the middle of the stage. */
import { poseAt, type Scene } from './scene';
import type { CharData } from '../moves/model';

/** hit_box_tbl's first push box (PUSH_BOX, pl_data.h): standing, crouching, air, down follow it */
export const PUSH_BOX = 0x7e0 / 8;
export const STAND = 0, CROUCH = 1, AIR = 2, DOWN = 3;
/** push_both's and push_one's largest step, dots */
const BOTH_MAX = 32, ONE_MAX = 16;
/** the throw and caught groups (Char_Catch, Char_Caught), and a team change's (Char_Change) hop
 *  off the screen (act_change_out_bound: 24/2) */
const THROW = 15, CAUGHT = 16, CHANGE = 24, HOP = 2;

/** the stance (pl_stance) a pose stands for: in the air off the floor or in an air animation,
 *  crouching in a crouch, a crouching guard or reaction or a crouching normal, down on the floor */
export function stanceOf(g: number, i: number, y: number) {
  if (y > 0.5 || g === 6 || g === 12) return AIR;
  if (g === 13 && i >= 26 && i <= 31) return DOWN;
  if (g === 3 || g === 9 || g === 10 || g === 5 && i >= 4 || g === 13 && i >= 6 && i <= 8) return CROUCH;
  return STAND;
}

/** a fighter's push box at x, y facing `face`: its centre and half sizes, dots, y up */
export function pushBox(C: CharData, stance: number, x: number, y: number, face: number) {
  const b = C.boxes[PUSH_BOX + stance]; if (!b) return null;
  const [cx, w, cy, h] = b;
  return { x: x + (face > 0 ? -cx : cx), w, y: y + cy, h };
}

/** the scene with the push boxes applied: each fighter's pushes added to his offsets (dx). from: the first
 *  frame they push on (an any-pair setup starts from places that have the earlier pushes in them) */
export function playPush<S extends Scene>(S: S, from = 0): S {
  const actors = S.actors.map(a => ({ ...a, dx: [...(a.dx ?? new Array(S.total).fill(0))] }));
  // the game's order (pl_push_ck): each of side 0 against side 1's point, then its next fighter
  const side = (k: number) => actors[k].team ?? (k === actors.length - 1 ? 0 : 1);
  const A = actors.map((_, k) => k).filter(k => side(k) === 0), B = actors.map((_, k) => k).filter(k => side(k) === 1);
  const point = (l: number[]) => [...l].sort((p, q) => Number(!!actors[q].point) - Number(!!actors[p].point));
  const pairs = point(B).flatMap(b => point(A).map(a => [a, b] as [number, number]));
  const off = actors.map(() => 0);
  const ox = new Array(actors.length).fill(0).map(() => new Array(S.total).fill(0));
  const held = actors.map(() => false);
  for (let t = 0; t < S.total; t++) {
    // (one held is where his thrower's grip has him, the thrower's own pushes in it)
    actors.forEach((a, k) => { const by = poseAt(a, t)?.s.heldBy; if (by != null && !held[k]) off[k] = off[by]; held[k] = by != null; });
    const st = actors.map(a => {
      const p = poseAt(a, t); if (!p || !p.fr) return null;
      const halt = (p.s.fz ?? []).some(([f, L]) => t >= f && t < f + L);
      // (an assist jumping in keeps the stance he had: pl_act.c pl_assist_in_set never sets the air
      // one, so he and a fighter on the ground move apart half each)
      const stance = a.assist && p.s.g === 1 && p.s.i === 1 ? STAND : stanceOf(p.s.g, p.s.i, p.y);
      return { p, halt, stance, out: p.s.g === THROW || p.s.g === CAUGHT || p.s.g === CHANGE && p.s.i === HOP && a.assist, pushed: !!p.s.pushed };
    });
    if (t >= from) for (const [a, b] of pairs) {
      const u = st[a], v = st[b]; if (!u || !v || u.out || v.out || u.halt && v.halt) continue;
      const xu = u.p.x + off[a], xv = v.p.x + off[b];
      const pu = pushBox(actors[a].C, u.stance, xu, u.p.y, u.p.s.face), pv = pushBox(actors[b].C, v.stance, xv, v.p.y, v.p.s.face);
      if (!pu || !pv) continue;
      const ov = pu.w + pv.w - Math.abs(pu.x - pv.x);
      if (ov < 0 || Math.abs(pu.y - pv.y) > pu.h + pv.h) continue;
      const au = u.stance === AIR, av = v.stance === AIR;
      // (a measured run, pushed, has its pushes in it already: it doesn't move again)
      if (au === av) {
        const d = Math.min(ov, BOTH_MAX) / 2 * (pu.x < pv.x ? -1 : 1);
        if (!u.pushed) off[a] += d;
        if (!v.pushed) off[b] -= d;
      } else {
        // the one in the air is pushed out, away from the one on the ground
        const [k, from, to] = au ? [a, pv.x, pu.x] : [b, pu.x, pv.x];
        if (!(au ? u : v).pushed) off[k] += Math.min(ov, ONE_MAX) * (to < from ? -1 : 1);
      }
    }
    actors.forEach((_, k) => { ox[k][t] = off[k]; });
  }
  actors.forEach((a, k) => { for (let t = 0; t < S.total; t++) a.dx[t] += ox[k][t]; });
  // the sparks move with the fighters they come from
  const sparks = S.sparks.map(sp => {
    const ct = (S.contacts ?? []).find(c => sp.at >= c.at && sp.at <= c.at + 1 && (c.kind === sp.kind || sp.kind === 'tech'));
    if (!ct) return sp;
    const t = Math.min(S.total - 1, sp.at);
    return { ...sp, x: sp.x + (ox[ct.att][t] + ox[ct.def][t]) / 2 };
  });
  return { ...S, actors, sparks };
}
