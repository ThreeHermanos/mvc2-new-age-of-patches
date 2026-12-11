/* Showcases: custom moves that are not in the game. Each plays a real move with extra effects
   laid over it, built from the character's own effect animations; the stage draws them like the
   move's own (projectile and particle layers). Picked as { t: 'show', n }. */
import type { CharData, Effect, Pick } from './model';

export interface Showcase {
  name: string;
  /** what it is, and what is made up */
  note: string;
  /** the real move it starts from */
  base: Pick;
  /** effects added to it: game units from the player (x forward, y up), spawned on the base
   *  animation's cg_type mark like the real ones, plus delay frames */
  extra: Extra[];
}

/** (fx makes one, for the next showcase) an added effect, spawned when the animation's frame marks a shot (cg_type); `centre` is where
 *  the middle of its first frame goes (game units, x forward, y up), turned into a position once
 *  the sprites are known (showcasesOf) */
type Extra = Effect & { centre: [number, number] };
export const fx = (anim: [number, number], anims: [number, number][], label: string, centre: [number, number], o: Partial<Effect> = {}): Extra => ({
  move: 'showcase', name: label, label, player: [anim], at: { anim, frame: null, event: 'pl_w->cg_type' }, effect: 'showcase',
  anims, pos: [0, 0], centre, pal: 0, layer: 'front', note: 'Made up for this showcase: the game never draws it here.', kind: 'particle', ...o,
});

/* none for now. Ryu's electric sparks (effect animations 23/3 to 23/8), once shown here as unused, are
   the game's own: the Shinkuu Hadouken's frames (22/4, 22/6) ask for them through cg_rival, and the
   copy of him that pl_char_init keeps all round (pls00_00) plays them, which the viewer shows as an
   overlay of his real Shinkuu Hadouken. */
export const SHOWCASES: Record<number, Showcase[]> = {};

/** the middle of an animation's first frame, in game units from its origin (the data faces left;
 *  dots to game units as DOT_X, DOT_Y) */
function middle(C: CharData, [g, i]: [number, number]): [number, number] {
  const p = C.groups[g]?.[i], a = p ? C.anims[p] : null, f = a?.[0]?.[0], s = f ? C.sprites[f[1] & 0x7fff] : null;
  if (!s?.length) return [0, 0];
  let b = [1e9, 1e9, -1e9, -1e9];
  s.forEach(([x, y, pt]) => { const [, w, h] = C.parts[pt]; b = [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x + w), Math.max(b[3], y + h)]; });
  return [-(b[0] + b[2]) / 2 * 5 / 3, -(b[1] + b[3]) / 2 * 15 / 7];
}
export const showcasesOf = (C: CharData): Showcase[] => (SHOWCASES[C.id] || []).map(sc => ({
  ...sc, extra: sc.extra.map(e => { const m = middle(C, e.anims[0]); return { ...e, pos: [e.centre[0] - m[0], e.centre[1] - m[1]] as [number, number] }; }),
}));
