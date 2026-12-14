/* A scene of the wake-up explorer, as layers to draw: two (or three) characters, each playing a
   script of animations, drawn as the move viewer draws them (moves/render.ts): body, round-long
   overlays (Magneto's cape) and what their moves make (projectiles, sparks). No drawing here:
   design/Duel.tsx draws it on a canvas, tools/sprite_plan.ts hands it to tools/sprites.py. */
import { animAt, chain, dur, type CharData, type Frame } from '../moves/model';
import { clipLayers, clipOf, type Layer } from '../moves/render';

/** one actor's part of a scene: from game frame `at`, animation g/i (from its frame `from`) played
 *  for n frames (looping if the animation loops, else its last frame held), moving from x0,y0 to
 *  x1,y1 (dots, y up; arc: the height of a jump's arc over the straight line), facing right or
 *  left; flash: drawn white (hit) or tinted (invincible, for its first tintN frames if given); hold: play it once and hold its last frame
 *  (the data loops most animations on their last block until the game changes them) */
export interface Seg { at: number; n: number; g: number; i: number; from?: number; hold?: boolean; x0: number; x1?: number; y0?: number; y1?: number; arc?: number; face: 1 | -1; tint?: 'inv' | 'hit' | 'guard'; tintN?: number }
export interface Actor { C: CharData; pix: Uint8Array; segs: Seg[]; colour: number; front?: boolean }
/** a spark where a hit or a block lands, from frame `at` for n frames */
export interface Spark { at: number; n: number; x: number; y: number; kind: 'hit' | 'guard' | 'tech' | 'whiff' }
export interface Scene { actors: Actor[]; sparks: Spark[]; total: number; labels?: { at: number; n: number; text: string }[] }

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
/** where an actor is at frame t, what it shows, and its layers (body, overlays, effects) */
export function poseAt(a: Actor, t: number) {
  const s = segAt(a, t); if (!s) return null;
  const k = Math.min(1, Math.max(0, (t - s.at) / Math.max(1, s.n)));
  const x = s.x0 + ((s.x1 ?? s.x0) - s.x0) * k;
  const y = (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + (s.arc ? 4 * s.arc * k * (1 - k) : 0);
  // the segment's animation from its start, so overlays and effects keep their timing; shown from
  // its frame `from`
  const off = framesBefore(a.C, s.g, s.i, s.from ?? 0), e = off + Math.min(t - s.at, Math.max(0, s.n - 1));
  const clip = clipOf(a.C, s.g, s.i, off + Math.max(1, s.n), s.hold);
  const layers = clip ? clipLayers(a.C, clip, e).filter(L => !L.fx || L.kind === 'body' || L.fx.at >= off) : [];
  return { s, x, y, fr: (clip?.body[e] ?? null) as Frame | null, layers, off };
}

/** the part of the stage a scene shows, in dots from the middle of the floor, y down */
export const VIEW = { x0: -230, x1: 230, y0: -190, y1: 24 };

/** one sprite of a scene's frame: actor k's layer L, its feet at x, y (dots, y up), facing right
 *  (1) or left (-1); white: a hit's flash, glow: the invincibility tint */
export interface Drawn { k: number; L: Layer; x: number; y: number; face: 1 | -1; white: boolean; glow: boolean }
/** what a scene draws at game frame t, in order: the actors behind first, each actor's layers
 *  behind him, him, in front */
export function sceneLayers(scene: Scene, t: number): Drawn[] {
  const out: Drawn[] = [];
  const order = scene.actors.map((a, k) => ({ a, k })).sort((p, q) => Number(!!p.a.front) - Number(!!q.a.front));
  for (const { a, k } of order) {
    const p = poseAt(a, t); if (!p || !p.fr) continue;
    const white = p.s.tint === 'hit' && (t - p.s.at) < 6 && (t & 2) === 0;
    const glow = p.s.tint === 'inv' && (p.s.tintN == null || t - p.s.at < p.s.tintN);
    for (const L of p.layers) {
      // a projectile or spark that doesn't follow its maker stays where it was made
      let x = p.x, y = p.y;
      if (L.fx && L.kind !== 'body' && !L.fx.e.follows) {
        const q = poseAt(a, p.s.at + L.fx.at - p.off);
        if (q && q.s === p.s) { x = q.x; y = q.y; }
      }
      out.push({ k, L, x, y, face: p.s.face, white: white && L.kind === 'body', glow });
    }
  }
  return out;
}
