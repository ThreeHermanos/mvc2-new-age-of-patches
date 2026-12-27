/* A scene of the wake-up explorer, as layers to draw: two (or three) characters, each playing a
   script of animations, drawn as the move viewer draws them (moves/render.ts): body, round-long
   overlays (Magneto's cape) and what their moves make (projectiles, sparks). No drawing here:
   design/Duel.tsx draws it on a canvas, tools/sprite_plan.ts hands it to tools/sprites.py. */
import { animAt, chain, dur, type CharData, type Frame } from '../moves/model';
import { clipLayers, clipOf, type Layer } from '../moves/render';
import { jumpCodes, type Contact } from './hitsim';

/** one actor's part of a scene: from game frame `at`, animation g/i (from its frame `from`) played
 *  for n frames (looping if the animation loops, else its last frame held), moving from x0,y0 to
 *  x1,y1 (dots, y up; arc: the height of a jump's arc over the straight line), facing right or
 *  left; flash: drawn white (hit) or tinted (invincible, for its first tintN frames if given); hold: play it once and hold its last frame
 *  (the data loops most animations on their last block until the game changes them) */
export interface Seg { at: number; n: number; g: number; i: number; from?: number; hold?: boolean; x0: number; x1?: number; y0?: number; y1?: number; arc?: number; face: 1 | -1; tint?: 'inv' | 'hit' | 'guard'; tintN?: number;
  /** hit stops (hitsim.ts): from frame at, L frames without motion or animation; an attacker's
   *  frames with a jump code play on through its own */
  fz?: [number, number, boolean][];
  /** measured motion (measured.ts): the animation's game frame the segment starts on */
  e0?: number;
  /** the plan's frame a held direction's frame stands for (holdback.ts) */
  pt?: number;
  /** cut short by what he chains into: it starts on the first frame after his hit stop (hitsim.ts) */
  chained?: boolean;
  /** a launching hit's first segment: he was crouching (pairscene.ts knows his option's stick) */
  low?: boolean;
  /** its motion is fixed, a run traced in Flycast (second.ts, from wakeup2.json) or an act's own speeds
   *  (profile.ts landWaitOf): measured.ts keeps it */
  traced?: boolean;
  /** held by this fighter's throw (his place in the scene's list): push.ts */
  heldBy?: number;
  /** its place is a measured run's, the game's pushes in it (second.ts, Magneto's replayed runs):
   *  push.ts doesn't push it again */
  pushed?: boolean;
  /** an assist launched with Ryu (second.ts captain, a happy birthday's snapback): where Ryu is
   *  as the scene plays, this many dots across from him (secondsim.ts follows) */
  follow?: number;
  /** shows its frame e0 the whole segment while it moves (an act waiting on a frame for the ground, profile.ts landWaitOf) */
  still?: boolean;
  /** a step the move's own code takes: from its frame `from` (counted as its motion is, without the
   *  hit stops) for n frames, px dots a frame along the facing (engine.ts stepPunch) */
  walk?: [number, number, number] }
/** dx, dy: dots added to the actor's place each frame (hitsim.ts: a hit's shake and the slide,
 *  measured.ts: a move's measured path) */
export interface Actor { C: CharData; pix: Uint8Array; segs: Seg[]; colour: number; front?: boolean; dx?: number[]; dy?: number[];
  /** the side it fights for (0: the defender's, 1: the attacker's), a side's point, an assist (push.ts) */
  team?: 0 | 1; point?: boolean; assist?: boolean }
/** a spark where a hit or a block lands, from frame `at` for n frames; mark: the hit record's mark;
 *  by: whose hit it is, a point's or an assist's, where the nearest fighter isn't the attacker;
 *  rec: the attacker's hit record, where its animation names none */
export interface Spark { at: number; n: number; x: number; y: number; kind: 'hit' | 'guard' | 'tech' | 'whiff'; mark?: number; by?: 'point' | 'assist'; rec?: number;
  /** found by the boxes in the played scene (flight.ts) */
  found?: boolean;
  /** by a shot, found by the boxes: the hit stop is the shot's, its owner goes on (hitsim.ts) */
  shot?: true;
  /** taken by the defender's armour: no reaction (hitsim.ts) */
  armour?: boolean;
  /** the turn of marks 4 to 6 (hit_spark.c), 0 to 31: the hit record's vector (byte 8), mirrored
   *  when the attacker faces right (pl_dmg.c dm_hitmark_set) */
  vector?: number }
/** rules: played by the game's contact rules (hitsim.ts), whose contacts are listed */
export interface Scene { actors: Actor[]; sparks: Spark[]; total: number; labels?: { at: number; n: number; text: string }[]; rules?: boolean; contacts?: Contact[];
  /** a hyper combo's or snapback's stop (vs_sys_work.game_stop): game frames [at, at + n) the stage
   *  is at half brightness (all_move.c bright_set(0.5)) and the actors of `team` are drawn in
   *  colour 2, at half brightness (pl_sub.c pl_hyper_flash: pl_color_set(..., 2)) */
  dim?: { at: number; n: number; team: 0 | 1 }[];
  /** a hyper combo's background (hyper_bg_req, measured: the Magnetic Shockwave's, from its stop's
   *  first frame): game frames [at, at + n) */
  bg?: { at: number; n: number }[];
  /** what actor k does from game frame t on, back on his feet at x facing f: what he holds
   *  (flight.ts: after a flight the plan doesn't time) */
  /** what a fighter whose attack just met someone goes on to (his mash's next button), from the frame after it */
  chain?: (k: number, at: number, played?: number) => Seg[] | null;
  /** the camera's eye a frame as the game had it (a scene played from its trace, engine.ts tagScene) */
  cam?: { x: number; rise: number }[];
  /** where the camera's eye starts (camera.ts): midway between the points on this frame, off to the side by so
   *  many dots, and running from it */
  eye?: { at: number; off: number };
  /** the way each actor holds his stick once he is hit, 1 the screen's right, -1 its left (flight.ts, blow.ts drift) */
  drift?: Record<number, 1 | -1>;
  /** the frame a throw is broken on (flight.ts) */
  broke?: number;
  /** the air normal fighter k presses on frame t if he can act in the air, and the most he moves back in a jump (blow.ts) */
  airPress?: (k: number, t: number) => [g: number, i: number, limit: number] | null;
  resume?: (k: number, t: number, x: number, f: 1 | -1, hit?: boolean) => Seg[] }
/** the scene's stop at game frame t, if any: the team drawn dim */
export const stopAt = (scene: Scene, t: number) => scene.dim?.find(d => d.at <= t && t < d.at + d.n) ?? null;

export function segAt(a: Actor, t: number) {
  let s: Seg | null = null;
  for (const q of a.segs) if (q.at <= t) s = q;
  return s;
}

/** game frames from an animation's start to its frame `from` */
function framesBefore(C: CharData, g: number, i: number, from: number) {
  const p = animAt(C, g, i); if (!p || !from) return 0;
  return chain(C, p).frames.slice(0, from).reduce((n, f) => n + dur(f), 0);
}
/** where an actor is at frame t, what it shows, and its layers (body, overlays, effects).
    A point whose first segment starts on frame 1 shows that segment's first frame on frame 0 too
    (engine.ts planScene: the plans start on frame -40, the scene one frame before) */
/** the animations every act shares (standing, jumping, dashing, guarding, hit, held, getting up): an effect a move makes
 *  over one of them (Captain America's win pose's shield, Hulk's Gamma Charge) is that move's, never a scene's stand */
const common = (g: number) => g < 7 || g === 13 || g === 14 || g >= 16 && g < 20;

export function poseAt(a: Actor, t: number) {
  if (t === 0 && a.point && a.segs[0]?.at === 1) t = 1;
  const s = segAt(a, t); if (!s) return null;
  // frames into the segment, less its hit stops so far
  let el = t - s.at;
  for (const [f, L] of s.fz ?? []) el -= Math.min(Math.max(0, t - f), L);
  const k = Math.min(1, Math.max(0, el / Math.max(1, s.n)));
  const x = s.x0 + ((s.x1 ?? s.x0) - s.x0) * k + (a.dx?.[Math.min(t, a.dx.length - 1)] ?? 0)
    + (s.walk ? s.face * s.walk[2] * Math.min(s.walk[1], Math.max(0, el - s.walk[0] + 1)) : 0);
  const y = (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + (s.arc ? 4 * s.arc * k * (1 - k) : 0) + (a.dy?.[Math.min(t, a.dy.length - 1)] ?? 0);
  // the segment's animation from its start, so overlays and effects keep their timing; shown from
  // its frame `from`
  const off = s.e0 != null ? 0 : framesBefore(a.C, s.g, s.i, s.from ?? 0);
  // still: the one frame the whole segment (an act waiting on a frame for the ground, profile.ts landWaitOf)
  let e = (s.e0 ?? off) + (s.still ? 0 : Math.min(el, Math.max(0, s.n - 1)));
  // m: the animation frame the motion is at. A hit stop holds the fighter's place while the frames
  // with a jump code play on (pl_frame_jump): e moves on, m doesn't
  const m = e;
  // (a later hit stop starts where the earlier ones' jump codes have left the animation)
  let jumped = 0;
  for (const [f, L, att] of [...(s.fz ?? [])].sort((u, v) => u[0] - v[0])) {
    if (!att || t <= f) continue;
    const el0 = f - s.at - (s.fz ?? []).filter(z => z[0] < f).reduce((m, z) => m + Math.min(Math.max(0, f - z[0]), z[1]), 0);
    const e0 = (s.e0 ?? off) + Math.min(el0, Math.max(0, s.n - 1)) + jumped;
    jumped += jumpCodes(a.C, s.g, s.i, e0, Math.min(t - f, L)) - e0;
  }
  e += jumped;
  const clip = clipOf(a.C, s.g, s.i, Math.max(off + Math.max(1, s.n), e + 1), s.hold);
  const layers = clip ? clipLayers(a.C, clip, e).filter(L => !L.fx || L.kind === 'body' || L.fx.at >= off && !common(s.g)) : [];
  return { s, x, y, fr: (clip?.body[e] ?? null) as Frame | null, layers, off, e, m };
}

/** the part of the stage a scene shows, in dots from the middle of the floor, y down */
export const VIEW = { x0: -230, x1: 230, y0: -190, y1: 24 };

/** one sprite of a scene's frame: actor k's layer L, its feet at x, y (dots, y up), facing right
 *  (1) or left (-1); white: a hit's flash, glow: the invincibility tint; dim: at half brightness
 *  (a hyper combo's stop: Scene.dim) */
export interface Drawn { k: number; L: Layer; x: number; y: number; face: 1 | -1; white: boolean; glow: boolean; dim: boolean }
/** each character's prio_ofs (chrdef.c prio_ofs_tbl, by pl_type), doubled where it is used */
const PRIO_OFS = [3, 5, 3, 2, 5, 3, 3, 2, 3, 3, 3, 3, 3, 6, 4, 6, 4, 3, 3, 3, 3, 4, 3, 3, 7, 7, 7, 2, 1, 1,
  3, 2, 3, 3, 2, 3, 2, 2, 4, 3, 3, 7, 3, 4, 3, 3, 3, 7, 3, 3, 5, 3, 6, 6, 6, 3, 4, 2, 0];
const s8 = (v: number) => ((v & 0xff) ^ 0x80) - 0x80;

/** pl_prio_set's value for an actor's pose (pl_sub.c): its animation frame's cg_prio (byte 8),
 *  plus 16 in a normal, 32 in a special or hyper combo, 8 in the air, less 32 hit, guarding or
 *  down; less its side (pl_no: 0 the defender's, player 1) and its prio_ofs, plus 5 for each place
 *  down its team (team_no: 0 on point, an assist 1), as a signed byte. The act is read from the animation's group: 7 to 12 and 20 normals, 21 and 22
 *  specials and hyper combos, 5 and 6 guarding, 13 hit or down */
export function prioValue(a: Actor, p: NonNullable<ReturnType<typeof poseAt>>) {
  const g = p.s.g, cg = s8(parseInt(p.fr![2].substr(16, 2), 16));
  const d = (g >= 7 && g <= 12) || g === 20 ? 16 : g === 21 || g === 22 ? 32
    : g === 5 || g === 6 || g === 13 ? -32 : p.y > 0 ? 8 : 0;
  return s8(d + cg - (a.team ?? 0) + (a.assist ? 1 : 0) * 5 - 2 * (PRIO_OFS[a.C.id] ?? 3));
}

/** the actors' drawing order at game frame t, back to front (pl_prio_set): their values sorted as
 *  unsigned bytes, the smallest furthest back (priority 6); on a tie the later work is further
 *  back. An actor with no frame keeps its place by `front` */
export function actorOrder(scene: Scene, t: number) {
  return scene.actors.map((a, k) => {
    const p = poseAt(a, t);
    const v = p && p.fr && a.C.id != null ? prioValue(a, p) & 0xff : a.front ? 0x100 : -1;
    return { a, k, v, w: (a.assist ? 2 : 0) + (a.team ?? 0) };
  }).sort((p, q) => p.v - q.v || q.w - p.w);
}

/** what a scene draws at game frame t, in order: the actors behind first (pl_prio_set's order:
 *  actorOrder), each actor's layers behind him, him, in front */
export function sceneLayers(scene: Scene, t: number): Drawn[] {
  const out: Drawn[] = [], stop = stopAt(scene, t);
  for (const { a, k } of actorOrder(scene, t)) {
    const p = poseAt(a, t); if (!p || !p.fr) continue;
    const white = !scene.rules && p.s.tint === 'hit' && (t - p.s.at) < 6 && (t & 2) === 0;
    const glow = p.s.tint === 'inv' && (p.s.tintN == null || t - p.s.at < p.s.tintN);
    for (const L of p.layers) {
      // a projectile or spark that doesn't follow its maker stays where it was made
      let x = p.x, y = p.y;
      if (L.fx && L.kind !== 'body' && !L.fx.e.follows) {
        const q = poseAt(a, p.s.at + L.fx.at - p.off);
        if (q && q.s === p.s) { x = q.x; y = q.y; }
      }
      out.push({ k, L, x, y, face: p.s.face, white: white && L.kind === 'body', glow, dim: !!stop && a.team === stop.team });
    }
  }
  // an effect at a draw priority of its own is nearer or further than every fighter (disp.c
  // prio_z: Fatal Claw's front slash, priority 11), not only its maker: drawn before or after
  // all of them
  const all = (D: Drawn) => !!D.L.fx?.e.layer_all;
  return [...out.filter(D => all(D) && !D.L.fx!.front), ...out.filter(D => !all(D)), ...out.filter(D => all(D) && D.L.fx!.front)];
}
