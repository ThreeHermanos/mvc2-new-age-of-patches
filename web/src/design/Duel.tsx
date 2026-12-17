/* The wake-up explorer's scene on a canvas: what design/scene.ts says to draw at each game frame,
   drawn with the move viewer's drawing (moves/render.ts), and where hits and blocks land: the
   game's own hit and guard marks (design/marks.ts), or, for a tech or a whiff, which the game
   doesn't mark, eight rays. */
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { palFor, palHex } from '../moves/model';
import { drawLayers, partPainter } from '../moves/render';
import { drawMarks, loadMarks, marksReady } from './marks';
import { sceneLayers, stopAt, VIEW, type Scene } from './scene';
import { sceneCamera, viewShift } from './camera';
export type { Actor, Scene, Seg, Spark } from './scene';
export { poseAt, segAt } from './scene';

/** the backdrop: faint lines fixed to the stage every BACK_GRID dots, across and up, so the view's
 *  moves (the camera following a jump or a knock-away) show against it */
const BACK_GRID = 40;
function backdrop(ctx: CanvasRenderingContext2D, v: { x: number; y: number }, stop: boolean) {
  const x0 = VIEW.x0 + v.x, x1 = VIEW.x1 + v.x, top = VIEW.y0 - v.y;
  ctx.fillStyle = stop ? '#100c14' : '#17121d';
  for (let x = Math.ceil(x0 / BACK_GRID) * BACK_GRID; x < x1; x += BACK_GRID) ctx.fillRect(x, Math.min(0, top), 1, -Math.min(0, top));
  for (let y = -BACK_GRID; y > top; y -= BACK_GRID) ctx.fillRect(x0, y, x1 - x0, 1);
}

export function Duel({ scene, t }: { scene: Scene; t: number }) {
  const cv = useRef<HTMLCanvasElement>(null), box = useRef<HTMLDivElement>(null);
  /** each actor's sprite parts as canvases, made on first use */
  const parts = useMemo(() => scene.actors.map(a =>
    partPainter(a.C, a.pix, line => palFor(a.C, { colour: a.colour, status: -1, force: -1 }, line), i => palHex(a.C, {}, i))), [scene.actors]);
  // the marks load once, beside the page; until then (or without them) every spark is rays
  const [, setMarks] = useState(marksReady());
  // the game's camera (camera.ts): the view follows the eye's motion from frame 1
  const cam = useMemo(() => sceneCamera(scene), [scene]);
  useEffect(() => { if (!marksReady()) loadMarks().then(setMarks); }, []);

  const draw = () => {
    const c = cv.current; if (!c) return;
    const ctx = c.getContext('2d')!, sc = c.width / (VIEW.x1 - VIEW.x0);
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = false;
    // a hyper combo's stop draws the stage at half brightness (all_move.c bright_set(0.5))
    const stop = !!stopAt(scene, t);
    ctx.fillStyle = stop ? '#060406' : '#0b080d'; ctx.fillRect(0, 0, c.width, c.height);
    const v = viewShift(cam, t, ((scene as { free?: number }).free ?? 1) - 1);
    ctx.setTransform(sc, 0, 0, sc, -(VIEW.x0 + v.x) * sc, (v.y - VIEW.y0) * sc);
    ctx.fillStyle = stop ? '#151119' : '#2a2133'; ctx.fillRect(VIEW.x0 + v.x, 0, VIEW.x1 - VIEW.x0, 2);
    ctx.fillStyle = stop ? '#0d0a10' : '#1a1420'; ctx.fillRect(VIEW.x0 + v.x, 2, VIEW.x1 - VIEW.x0, VIEW.y1 + Math.max(0, -v.y));
    backdrop(ctx, v, stop);
    drawMarks(ctx, scene, t, 'back');
    for (const D of sceneLayers(scene, t)) {
      ctx.save(); ctx.translate(D.x, -D.y);
      if (D.glow) { ctx.shadowColor = '#7dcfff'; ctx.shadowBlur = 10; }
      if (D.face > 0) ctx.scale(-1, 1);          // the data faces left
      drawLayers(ctx, scene.actors[D.k].C, parts[D.k], [D.L], () => D.white, D.face, D.dim);
      ctx.restore();
    }
    for (const s of drawMarks(ctx, scene, t, 'front')) {
      const e = t - s.at;
      const r = 6 + e * 2.2, col = s.kind === 'hit' ? '#ffd166' : s.kind === 'guard' ? '#7dcfff' : s.kind === 'tech' ? '#c3e88d' : '#a796b3';
      ctx.save(); ctx.translate(s.x, -s.y); ctx.globalAlpha = 1 - e / s.n; ctx.strokeStyle = col; ctx.lineWidth = 2.2;
      ctx.beginPath();
      for (let q = 0; q < 8; q++) { const an = q * Math.PI / 4 + (s.kind === 'guard' ? Math.PI / 8 : 0); ctx.moveTo(Math.cos(an) * r * 0.4, Math.sin(an) * r * 0.4); ctx.lineTo(Math.cos(an) * r, Math.sin(an) * r); }
      ctx.stroke();
      if (s.kind === 'guard') { ctx.beginPath(); ctx.arc(0, 0, r * 0.7, 0, Math.PI * 2); ctx.stroke(); }
      ctx.restore();
    }
  };
  const fit = () => {
    const c = cv.current, b = box.current; if (!c || !b) return;
    const w = Math.max(320, b.clientWidth), k = Math.max(1, Math.ceil(w / (VIEW.x1 - VIEW.x0)));
    c.width = (VIEW.x1 - VIEW.x0) * k; c.height = (VIEW.y1 - VIEW.y0) * k;
    c.style.width = '100%'; c.style.aspectRatio = `${VIEW.x1 - VIEW.x0} / ${VIEW.y1 - VIEW.y0}`;
  };
  useLayoutEffect(() => { fit(); draw(); }, []);
  useLayoutEffect(() => { draw(); });
  useEffect(() => {
    const r = () => { fit(); draw(); };
    addEventListener('resize', r); return () => removeEventListener('resize', r);
  }, []);
  return <div className="duel" ref={box}><canvas ref={cv} /></div>;
}
