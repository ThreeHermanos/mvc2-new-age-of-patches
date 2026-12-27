/* The game's fight camera (scr.c, scr_normal_move and scr_mode_move), played over a scene.

   Every frame the camera sets a goal from the two points and moves a part of the way to it:
   - Across (scr_x_normal): the goal moves only when a point is more than 200 units from it, by the
     larger overshoot, toward that point; with the points more than 400 apart it is their midpoint.
     The eye moves an eighth of the way to the goal a frame (scr_eye_x_set, 8).
   - Up and down (scr_y_normal): the goal is 95 units, raised by how far the higher point's top
     (his height plus his size_top: pl_size_tbl, topOf) is above 350. scr_normal_move sets
     the rise to 0 at the start of every frame, so it comes back down with him. The eye moves a quarter of the way a frame
     (scr_eye_yz_set, 4), and stays between 95 and 900.
   - A hit whose record has FLY_SCREEN (damage_type 0x20) sets the flown point's fly_screen_flag:
     while it is set and the two hit stops differ, or both are over, the camera follows that point
     alone, across at a half a frame and up and down at a quarter (scr_x_pl1 2, scr_y_pl1 4). No
     traced cell has such a hit: this part is the code's, not checked against the game.
   The traced eye (8C1F9CD8, x and y) fits the rest to under a unit a frame in the cr.HP cells
   (tests/autotest/test_sim_trace.py), with Ryu launched and with Magneto launched by the Corridor
   or a Shoryuken. The eye starts on the knocked-down point (from): the
   knockdown before a scene's first frame flew him, and the eye with him.
   The screen is 640 units across from the eye (scr_edge_set). Each point is held within 285 units
   of the eye (pl_wall_ck: playWalls), and the stage's ends (scr_x_limit) keep both inside STAGE.

   Units: the scene's dots are 3/5 of the game's units across and 7/15 up (docs/sprite-rendering.md). */
import GT from './game_tables.json';
import type { Scene } from './Duel';
import type { Contact } from './hitsim';
import { poseAt } from './scene';

const UX = 5 / 3, UY = 15 / 7;

/** where a fighter can be on the stage, in the scene's dots: the stage's ends (scr.c, ±1280 units),
 *  less the eye's half screen (scr_x_limit, 320), plus how far past the eye a fighter can go
 *  (pl_sub.c pl_wall_ck, 285): ±1245 units, at 3/5 of a unit a dot, about the scene's origin (the
 *  traces put Ryu's knockdown place, −310.1 units, on −40 dots: 146.1 dots). The eye's own walls
 *  (285 units either side of it) keep the two points at most 342 dots apart (playWalls). */
export const STAGE = { lo: Math.round(-1245 * 0.6 + 146.1), hi: Math.round(1245 * 0.6 + 146.1) };
/** a fighter's size_top, which scr_y_normal adds to his height: pl_size_tbl's first number (chrdef.c,
 *  read by tools/game_tables.py), DOT_Y'd (15/7 units a dot) */
const SIZES = (GT as unknown as { pl_size_tbl: number[][] }).pl_size_tbl;
const topOf = (S: Scene, k: number) => (SIZES[S.actors[k]?.C.id ?? 0]?.[0] ?? SIZES[0][0]) * 15 / 7;

/** the frame a fighter starts a snapback's flight (13/34), Infinity if he doesn't */
export function snappedFrom(S: Scene, k: number): number {
  const a = S.actors[k];
  if (!a) return Infinity;
  const s = a.segs.find(q => q.g === 13 && q.i === 34);
  return s ? s.at : Infinity;
}

/** the eye a frame, in dots: x across, rise how far it is above its lowest */
export interface Cam { x: number; rise: number; follow?: number }

/** the camera over a scene; fly(att, rec): whether that attacker's hit record has FLY_SCREEN */
export function cameraOf(S: Scene, fly: (att: number, rec: number) => boolean, from?: number, start = 0,
  hold?: (k: number, t: number, x: number, eye: number) => number): Cam[] {
  const pts = [0, 1].map(team => S.actors.findIndex(a => a.point && a.team === team));
  const cs = (S as { contacts?: { at: number; att: number; def: number; kind: string; rec: number | null; H: number }[] }).contacts ?? [];
  const at = (k: number, t: number) => { const p = k >= 0 ? poseAt(S.actors[k], t) : null; return p ? { x: p.x * UX, y: p.y * UY } : null; };
  // fly_screen_flag: from the hit until the flown point is on the floor again after leaving it
  const flyFrom = new Map<number, { from: number; stop: number; to: number }>();
  for (const c of cs) {
    if (c.kind !== 'hit' || c.rec == null || !pts.includes(c.def) || !fly(c.att, c.rec)) continue;
    let up = false, to = S.total;
    for (let t = c.at + 1; t < S.total; t++) { const p = at(c.def, t); if (!p) break; if (p.y > 2) up = true; else if (up) { to = t; break; } }
    flyFrom.set(c.def, { from: c.at, stop: c.at + c.H, to });
  }
  // a point a snapback sends off (dm_snap, 13/34, on to his leaving) is out of its reckoning: the
  // eye holds on the other (traced: the eye stays put while he flies off)
  const gone = pts.map(k => snappedFrom(S, k));
  const e0 = S.eye, p0 = pts.map(k => at(k, e0?.at ?? 0)), out: Cam[] = [];
  // where the knocked-down point first shows (a scene may open before anyone is on screen)
  let f0: { x: number; y: number } | null = null;
  for (let t = start; from != null && from >= 0 && t < S.total && !f0; t++) f0 = at(from, t);
  let ex = f0 ? f0.x : p0[0] && p0[1] ? (p0[0].x + p0[1].x) / 2 : (p0[0] ?? p0[1])?.x ?? 0, ey = 95;
  if (e0) { ex += e0.off * UX; start = e0.at; }
  let gx = ex;
  for (let t = 0; t < S.total; t++) {
    // (before start the eye holds where it starts)
    if (t < start) { out.push({ x: ex / UX, rise: 0 }); continue; }
    const p = pts.map(k => at(k, t));
    // (hold: where a point stands this frame against the eye of the frame before, dots: playWalls)
    if (hold) pts.forEach((k, j) => { const q = p[j]; if (q) p[j] = { x: hold(k, t, q.x / UX, ex / UX) * UX, y: q.y }; });
    for (const j of [0, 1]) if (t >= gone[j] && p[1 - j]) p[j] = p[1 - j];
    const flown = pts.findIndex(k => { const f = flyFrom.get(k); return !!f && t >= f.from && t < f.to; });
    const ps = p.map(q => q ?? { x: ex, y: 0 });
    let gy = 95, sx = 8;
    const sy = 4;
    if (flown >= 0 && t > flyFrom.get(pts[flown])!.stop) {
      // the hit stops differ (only the flown point's is over) or both are over: follow him
      gx = ps[flown].x; sx = 2;
      const h = ps[flown].y + topOf(S, pts[flown]); gy = 95 + (h > 350 ? h - 350 : 0);
    } else {
      const d = ps.map(q => Math.max(0, Math.abs(q.x - gx) - 200));
      if (Math.abs(ps[0].x - ps[1].x) > 400) gx = (ps[0].x + ps[1].x) / 2;
      else { const k = d[0] >= d[1] ? 0 : 1; if (d[k] > 0) gx += ps[k].x > gx ? d[k] : -d[k]; }
      const h = Math.max(ps[0].y + topOf(S, pts[0]), ps[1].y + topOf(S, pts[1])); gy = 95 + (h > 350 ? h - 350 : 0);
    }
    gy = Math.min(900, Math.max(95, gy));
    ex += (gx - ex) / sx; ey += (gy - ey) / sy;
    out.push({ x: ex / UX, rise: (ey - 95) / UY, ...(flown >= 0 ? { follow: pts[flown] } : {}) });
  }
  return out;
}

/** a scene's camera as the explorer and the clips draw it: from Ryu's knockdown place on frame 1,
 *  held there before it (the frames before frame 1 draw Magneto's approach as stand-ins: his fall
 *  from the knockdown; the traced eye holds on Ryu through them), the records' FLY_SCREEN
 *  (damage_type 0x20) read from the attackers' files; a scene played from its trace has its own (S.cam) */
export function sceneCamera(S: Scene): Cam[] { return S.cam ?? sceneCameraOf(S); }
function sceneCameraOf(S: Scene, hold?: (k: number, t: number, x: number, eye: number) => number): Cam[] {
  const fly = (att: number, rec: number) => { const h = S.actors[att]?.C.records?.[rec]; return !!h && (parseInt(h.slice(2, 4), 16) & 0x20) !== 0; };
  const free = (S as { free?: number }).free ?? 1;
  return cameraOf(S, fly, S.actors.findIndex(x => x.point && x.C.id === 0), Math.max(0, free - 1), hold);
}

/** how far past the eye a fighter can go across, in dots (pl_sub.c pl_wall_ck: 285 units; 293.3
 *  with wall_wide_timer, which no scene sets) */
export const WALL = 285 * 0.6;
/** dm_blow_spd_set's blow_acc, dots a frame */
const RECOIL_FADE = 1.9791666 * 0.6;

/** the walls: from frame 1 on, each point is held within WALL of the eye of the frame before
 *  (pl_wall_ck, which moves pos.x itself), and what he does after goes on from where it held him.
 *  The eye is the scene's own (sceneCamera), played frame by frame over the held places (so a
 *  scene played again, or a longer one from the same start, agrees on the frames it shares; a scene
 *  no wall stops comes back as it was).
 *  recoil: while the wall holds a fighter who was hit, what he would have slid goes to his attacker, the
 *  other way (pl_dmg.c dm_back_move's steps; dm_blow_move's blow_spd, back_spd_tbl less 1.1875 dots a
 *  frame, for a flight) */
export function playWalls<S extends Scene>(S0: S, recoil = false): S {
  const start = Math.max(0, ((S0 as { free?: number }).free ?? 1) - 1);
  const offs = new Map<number, Float64Array>(), off = new Map<number, number>();
  const cs = (S0 as { contacts?: Contact[] }).contacts ?? [], walled = new Map<number, number>();
  let any = false;
  sceneCameraOf(S0, (k, t, x, e) => {
    if (!offs.has(k)) { offs.set(k, new Float64Array(S0.total)); off.set(k, 0); }
    let o = off.get(k)!;
    if (recoil) for (const c of cs) {
      if (c.att !== k || c.kind === 'throw' || walled.get(c.def) !== t - 1 || cs.some(z => z.def === c.def && z.at > c.at && z.at <= t)) continue;
      const pa = poseAt(S0.actors[k], c.at); if (!pa) continue;
      const v = c.recoil ? Math.max(0, c.recoil.v - RECOIL_FADE * (t - c.recoil.from + 1)) : c.steps?.[t - c.at - c.H - (c.kind === 'hit' ? 2 : 1)] ?? 0;
      if (v) { o -= (pa.s.face > 0 ? 1 : -1) * v; any = true; }
    }
    // (a snapback turns his walls off, dm_snap_move's wall_ng_timer, on to his leaving)
    if (t > start && t < snappedFrom(S0, k)) {
      const y = Math.max(e - WALL, Math.min(e + WALL, x + o));
      if (Math.abs(y - (x + o)) > 1e-9) { o = y - x; any = true; walled.set(k, t); }
    }
    off.set(k, o); offs.get(k)![t] = o;
    return x + o;
  });
  if (!any) return S0;
  const actors = S0.actors.map((a, k) => {
    const o = offs.get(k); if (!o) return a;
    const n = Math.max(S0.total, a.dx?.length ?? 0), last = o[S0.total - 1] ?? 0;
    const dx = Array.from({ length: n }, (_, t) => (a.dx?.[Math.min(t, (a.dx?.length ?? 1) - 1)] ?? 0) + (t < S0.total ? o[t] : last));
    return { ...a, dx };
  });
  return { ...S0, actors };
}

/** how far the drawn view moves on frame t, in dots (x across, y up): the eye's motion from where it
 *  is on frame 1 (ref, the scene's free − 1), so a scene whose eye holds still is drawn as the fixed
 *  view (VIEW) draws it; to the nearest dot, so a settling eye doesn't shake the picture */
export function viewShift(cam: { x: number; rise: number }[] | [number, number, unknown][], t: number, ref: number) {
  if (!cam.length) return { x: 0, y: 0 };
  const at = (k: number) => { const c = cam[Math.max(0, Math.min(cam.length - 1, k))] as any; return Array.isArray(c) ? { x: c[0], rise: c[1] } : c; };
  const a = at(t), r = at(ref);
  return { x: Math.round(a.x - r.x), y: Math.round(a.rise - r.rise) };
}
