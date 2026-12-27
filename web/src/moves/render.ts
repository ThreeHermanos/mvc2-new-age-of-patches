/* How a character is drawn, one place for every picture of the game's sprites: the move viewer
   (Stage.tsx), the wake-up explorer's scenes (design/Duel.tsx) and tools/sprites.py (through
   tools/sprite_plan.ts). See docs/sprite-rendering.md.

   A game frame is a list of layers: what is behind the character, the character, what is in front.
   The character's layer is his body sprite; the others are his round-long overlays (Magneto's cape,
   Ryu's hyper fists) and what his move makes (projectiles, sparks), from docs/move_effects.js. */
import { animAt, applyZoom, chain, dur, frameZoom, fxFrame, moveFx, type CharData, type Frame, type FxKind, type FxLayer, type Move } from './model';

/** one sprite to draw: its frame (sprite and zoom record), place in dots from the character's feet
 *  facing right with y up, palette lines added to its cells', its piece's own size, what it is, and
 *  the effect layer it comes from (none for the body) */
export interface Layer { fr: Frame; x: number; y: number; pal: number; sx: number; sy: number; kind: FxKind; name: string; fx: FxLayer | null;
  /** a piece whose facing the code fixes (Effect.fixed): sx is its way round with the character
   *  facing right, and turns over with him facing left (drawLayers' face) */
  fixed?: boolean;
  /** how solid it is drawn, 0 to 1 (an effect's alpha, sprite.c spr.trnsl; 1 when absent): the
   *  game's sprites are in the translucent list, blended over what is behind by that much */
  alpha?: number }

/** the layers of game frame t: `body` the character's frame then, `fx` the effect layers of what he
 *  plays (a Move's fx, or a Clip's); kinds: the effect kinds to draw ('body' is his overlays) */
export function layersAt(C: CharData, body: Frame | null, fx: FxLayer[], t: number, kinds: Record<FxKind, boolean> = ALL): Layer[] {
  const on = fx.filter(L => L.placed && kinds[L.kind]).map(L => ({ L, q: fxFrame(L, t) })).filter(x => x.q);
  const lay = ({ L, q }: (typeof on)[number]): Layer =>
    ({ fr: q!.fr, x: q!.x, y: q!.y, pal: L.pal || 0, sx: (q!.sx ?? 1) * (L.turned ? -1 : 1), sy: q!.sy ?? 1, kind: L.kind, name: L.name, fx: L, ...(L.e.fixed ? { fixed: true } : {}), ...((q as { alpha?: number }).alpha != null ? { alpha: (q as { alpha?: number }).alpha } : {}) });
  return [...on.filter(x => !x.L.front).map(lay),
    ...(body ? [{ fr: body, x: 0, y: 0, pal: 0, sx: 1, sy: 1, kind: 'body' as FxKind, name: C.name, fx: null }] : []),
    ...on.filter(x => x.L.front).map(lay)];
}
export const ALL: Record<FxKind, boolean> = { body: true, projectile: true, particle: true };

/** the move's frame at game frame t (its index in m.frames) */
export function frameIndex(m: Pick<Move, 'frames' | 'starts'>, t: number) {
  let k = 0; while (k + 1 < m.frames.length && m.starts[k + 1] <= t) k++;
  return k;
}
/** a move of the viewer (buildMove) at game frame t */
export const moveLayers = (C: CharData, m: Move, t: number, kinds: Record<FxKind, boolean> = ALL) =>
  layersAt(C, m.frames[frameIndex(m, t)] ?? null, m.fx || [], t, kinds);

/** an animation played as a scene plays it: animation g/i from its first frame for n game frames,
 *  going round its loop (or, hold, stopping on its last frame), with its overlays and effects */
export interface Clip { frames: Frame[]; starts: number[]; total: number; fx: FxLayer[]; body: (Frame | null)[] }
const clips = new WeakMap<CharData, Map<string, Clip | null>>();
export function clipOf(C: CharData, g: number, i: number, n: number, hold = false): Clip | null {
  let cm = clips.get(C); if (!cm) clips.set(C, cm = new Map());
  const key = `${g}/${i}/${n}/${hold}`;
  if (cm.has(key)) return cm.get(key)!;
  const p = animAt(C, g, i), c = p ? chain(C, p) : null;
  let out: Clip | null = null;
  if (c && c.frames.length) {
    // each game frame's frame, the chain played on as the game plays it
    const body: Frame[] = [], frames: Frame[] = [], starts: number[] = [];
    let k = 0, left = dur(c.frames[0]), ended = false;
    for (let t = 0; t < n; t++) {
      if (!t) { frames.push(c.frames[0]); starts.push(0); } else left--;
      // (a frame of length 0 is passed over: model.ts dur)
      for (let j = 0; !ended && left <= 0 && j <= c.frames.length; j++) {
        if (k + 1 < c.frames.length) k++; else if (c.loops && !hold) k = c.loopAt; else ended = true;
        if (!ended) { left = dur(c.frames[k]); frames.push(c.frames[k]); starts.push(t); }
      }
      body.push(c.frames[k]);
    }
    const fx = moveFx(C, frames, starts, n, [{ g, i, at: 0, n: frames.length }]);
    out = { frames, starts, total: n, fx, body };
  }
  cm.set(key, out); return out;
}
/** a clip's layers at game frame t */
export const clipLayers = (C: CharData, c: Clip, t: number, kinds: Record<FxKind, boolean> = ALL) =>
  layersAt(C, c.body[Math.min(Math.max(0, t), c.body.length - 1)] ?? null, c.fx, t, kinds);

// ---- drawing ----

/** each sprite part as a canvas in a palette, made on first use: pal(line, odd) is the palette a
 *  cell of that palette line takes on an even or odd game frame (palFor; set the painter's `odd`
 *  for the frame drawn), hex(i) palette i's 16 colours as 48 hex digits (palHex); white: the part
 *  filled white (a hit's flash); dim: at half brightness, as a hyper combo's or snapback's stop
 *  draws the other side (pl_color_set colour 2: col_send halves each colour's red, green and blue,
 *  four bits each) */
export function partPainter(C: CharData, pix: Uint8Array, pal: (line: number, odd: boolean) => number, hex: (i: number) => string) {
  const cache = new Map<number, HTMLCanvasElement>();
  const paint = Object.assign((n: number, line: number, white = false, dim = false) => {
    const pi = pal(line, paint.odd), key = ((n * 4096 + pi) * 2 + (white ? 1 : 0)) * 2 + (dim ? 1 : 0);
    let pc = cache.get(key); if (pc) return pc;
    const h = hex(pi), cs: number[][] = [];
    for (let k = 0; k < 16; k++) {
      const q = h.substr(k * 3, 3);
      const c = (d: string) => (dim ? parseInt(d, 16) >> 1 : parseInt(d, 16)) * 17;
      cs.push(white ? [255, 255, 255, k ? 255 : 0] : [c(q[0]), c(q[1]), c(q[2]), k ? 255 : 0]);
    }
    const [off, w, ht] = C.parts[n]; pc = document.createElement('canvas'); pc.width = w; pc.height = ht;
    const g = pc.getContext('2d')!, im = g.createImageData(w, ht);
    for (let k = 0; k < w * ht; k++) { const q = off + k, b = pix[q >> 1], v = (q & 1) ? b >> 4 : b & 15; im.data.set(cs[v], k * 4); }
    g.putImageData(im, 0, 0); cache.set(key, pc); return pc;
  }, { odd: false });
  return paint;
}
export type Painter = ReturnType<typeof partPainter>;

/** one sprite at its place: ctx is at the character's feet in the data's way round (facing left,
 *  y down; turned with scale(-1, 1) to face right). The piece's own size, then the frame's zoom
 *  record, which sizes, turns or mirrors the whole sprite about its place */
export function drawSprite(ctx: CanvasRenderingContext2D, C: CharData, paint: Painter, fr: Frame, x = 0, y = 0, add = 0, sx = 1, sy = 1, white = false, dim = false, alpha = 1) {
  const s = C.sprites[fr[1] & 0x7fff]; if (!s || alpha <= 0) return;
  ctx.save(); if (alpha < 1) ctx.globalAlpha *= alpha; ctx.translate(-x, -y); if (sx !== 1 || sy !== 1) ctx.scale(sx, sy); applyZoom(ctx, frameZoom(C, fr));
  // the game puts each part a little further back than the one before (sprite.c: spr.z += 0.001,
  // the nearer drawn over), so the first part is in front: draw them last to first
  for (let k = s.length - 1; k >= 0; k--) {
    const [px, py, p, fl, line] = s[k], [, w, h] = C.parts[p];
    ctx.save(); ctx.translate(px + (fl & 2 ? w : 0), py + (fl & 1 ? h : 0)); ctx.scale(fl & 2 ? -1 : 1, fl & 1 ? -1 : 1);
    ctx.drawImage(paint(p, (line ?? 0) + add, white, dim), 0, 0); ctx.restore();
  }
  ctx.restore();
}
/** a frame's layers in order; white(L): whether that layer flashes white; face: the way the
 *  character faces (1 right, -1 left), which turns over a piece whose facing the code fixes; dim:
 *  his colours at half brightness (a hyper combo's stop) */
export function drawLayers(ctx: CanvasRenderingContext2D, C: CharData, paint: Painter, layers: Layer[], white: (L: Layer) => boolean = () => false, face: 1 | -1 = 1, dim = false) {
  for (const L of layers) drawSprite(ctx, C, paint, L.fr, L.x, L.y, L.pal, L.fixed && face < 0 ? -L.sx : L.sx, L.sy, white(L), dim, L.alpha ?? 1);
}
