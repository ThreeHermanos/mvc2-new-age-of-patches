/* The game's own hit and guard marks (the sparks where a blow lands or is blocked) for the
   explorer's scenes. They aren't sprites but small 3D models; tools/hit_marks.py draws every frame
   of them from your disc into docs/sprites/marks.js (python tools/hit_marks.py --web), and this
   draws those frames where a scene's hits and blocks land.

   Which mark: a hit draws the hit record's hit_mark (byte 0x0B: 0 a light normal's, 1 medium,
   2 heavy; 3 and 8 are mark 2 without its chips) of the attack that lands, read from the attacker's
   animation at that frame; the guard mark is turned by the side the defender faces. A mark sits at
   the defender's depth, so the far side of the turned guard ring goes behind his sprite: its back
   light is drawn before the fighters, the rest after. */
import { animAt, loadScript, normalsPlaying, type CharData } from '../moves/model';
import { poseAt, type Scene, type Spark } from './scene';

/** a piece of a mark's frame: its corner from the hit's point (picture pixels), the picture */
type Piece = [number, number, string] | null;
interface MarkFrame { b: Piece; l: Piece; o: Piece }
interface Marks { scale: number; hit: Record<string, MarkFrame[]>; guard: { r: MarkFrame[]; l: MarkFrame[] } }
declare global { interface Window { MVC2_MARKS?: Marks } }

type Img = [number, number, HTMLImageElement] | null;
interface Frame { b: Img; l: Img; o: Img }
let pics: { scale: number; hit: Record<string, Frame[]>; guard: { r: Frame[]; l: Frame[] } } | null = null;
let loading: Promise<boolean> | null = null;

/** load the marks once; true when they are there (a page without docs/sprites/marks.js draws
 *  the explorer's own rays instead) */
export const loadMarks = () => loading ??= (async () => {
  if (!window.MVC2_MARKS) await loadScript('sprites/marks.js');
  const M = window.MVC2_MARKS; if (!M) return false;
  const img = (p: Piece): Promise<Img> => !p ? Promise.resolve(null) : new Promise(res => {
    const im = new Image(); im.onload = () => res([p[0], p[1], im]); im.onerror = () => res(null); im.src = p[2];
  });
  const frames = (fs: MarkFrame[]) => Promise.all(fs.map(async f => ({ b: await img(f.b), l: await img(f.l), o: await img(f.o) })));
  const hit: Record<string, Frame[]> = {};
  for (const [no, fs] of Object.entries(M.hit)) hit[no] = await frames(fs);
  pics = { scale: M.scale, hit, guard: { r: await frames(M.guard.r), l: await frames(M.guard.l) } };
  return true;
})();
export const marksReady = () => pics !== null;

/** the hit mark of the attack actor a is playing at frame t (its animation's hit record), or null */
function markOf(C: CharData, g: number, i: number): number | null {
  const recs = normalsPlaying(C, g, i).map(x => x[1]);
  const p = animAt(C, g, i);
  // the animation's records as the move code sets them, also under the entries that share it
  C.groups.forEach((l, g2) => l?.forEach((q, i2) => {
    if (q === p) for (const [r] of window.MVC2_ANIM_RECS?.[C.id]?.[g2 + '/' + i2] || []) recs.push(r);
  }));
  for (const r of recs) {
    const rec = r >= 0 ? C.records[r] : null;
    if (rec) return parseInt(rec.substr(22, 2), 16);
  }
  return null;
}

/** what draws a spark at frame t: the mark's frame, null once the mark is over, or undefined
 *  when the game draws no mark (a tech, a whiff) or none are loaded: the explorer's rays */
function pick(scene: Scene, s: Spark, t: number): Frame | null | undefined {
  if (!pics || (s.kind !== 'hit' && s.kind !== 'guard')) return undefined;
  const e = t - s.at;
  // the defender: the actor nearest the spark among those in hit or guard stun, else the nearest
  const near = scene.actors.map(a => ({ a, p: poseAt(a, s.at) })).filter(x => x.p)
    .sort((u, v) => Math.abs(u.p!.x - s.x) - Math.abs(v.p!.x - s.x));
  const stun = (x: typeof near[number]) => { const q = x.p!.s; return q.tint === 'hit' || q.tint === 'guard' || q.g === 5 || q.g === 13; };
  const def = near.find(stun) ?? near[0];
  if (s.kind === 'guard') return pics.guard[def && def.p!.s.face < 0 ? 'l' : 'r'][e] ?? null;
  // the attacker: the nearest other actor whose animation sets a hit record
  let no = 0;
  for (const x of near) {
    if (x === def) continue;
    const m = markOf(x.a.C, x.p!.s.g, x.p!.s.i);
    if (m != null) { no = m; break; }
  }
  const fs = pics.hit[no === 3 || no === 8 ? 2 : no] ?? pics.hit[0];
  const f = fs[e] ?? null;
  return f && (no === 3 || no === 8) ? { ...f, o: null } : f;
}

/** draw the marks of frame t on ctx (in dots, y down): part 'back' before the fighters, 'front'
 *  after. Returns the sparks it didn't draw, for the explorer's rays. */
export function drawMarks(ctx: CanvasRenderingContext2D, scene: Scene, t: number, part: 'back' | 'front'): Spark[] {
  const rest: Spark[] = [];
  for (const s of scene.sparks) {
    if (t < s.at || t >= s.at + Math.max(12, s.n)) continue;
    const f = pick(scene, s, t);
    if (f === undefined) { if (part === 'front' && t - s.at < s.n) rest.push(s); continue; }
    if (!f) continue;
    const k = 1 / pics!.scale;
    const put = (p: Img, op: GlobalCompositeOperation) => {
      if (!p) return;
      ctx.save(); ctx.globalCompositeOperation = op; ctx.imageSmoothingEnabled = true;
      ctx.drawImage(p[2], s.x + p[0] * k, -s.y + p[1] * k, p[2].width * k, p[2].height * k);
      ctx.restore();
    };
    if (part === 'back') put(f.b, 'lighter');
    else { put(f.l, 'lighter'); put(f.o, 'source-over'); }
  }
  return rest;
}
