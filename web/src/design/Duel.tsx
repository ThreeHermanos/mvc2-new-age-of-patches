/* Two (or three) characters on one canvas, each playing a script of animations from the disc's
   data: the wake-up explorer's scene. The sprites are drawn the move viewer's way (Stage.tsx):
   each sprite piece in its palette line, sized or turned by its frame's zoom record. */
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { animAt, applyZoom, chain, dur, frameZoom, palFor, palHex, type CharData, type Frame } from '../moves/model';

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

/** the frame of a chain at game frame t (from frame `from`): on round its loop, or its last held */
function frameAt(C: CharData, g: number, i: number, from: number, t: number, hold = false): Frame | null {
  const p = animAt(C, g, i); if (!p) return null;
  const c = chain(C, p); if (!c.frames.length) return null;
  let k = Math.min(from, c.frames.length - 1), left = t;
  for (let guard = 0; guard < 2000; guard++) {
    const d = dur(c.frames[k]);
    if (left < d) return c.frames[k];
    left -= d;
    if (k + 1 < c.frames.length) k++;
    else if (c.loops && !hold) k = c.loopAt;
    else return c.frames[k];
  }
  return c.frames[k];
}

export function segAt(a: Actor, t: number) {
  let s: Seg | null = null;
  for (const q of a.segs) if (q.at <= t) s = q;
  return s;
}

/** where an actor is at frame t, and what it shows */
export function poseAt(a: Actor, t: number) {
  const s = segAt(a, t); if (!s) return null;
  const k = Math.min(1, Math.max(0, (t - s.at) / Math.max(1, s.n)));
  const x = s.x0 + ((s.x1 ?? s.x0) - s.x0) * k;
  const y = (s.y0 ?? 0) + ((s.y1 ?? s.y0 ?? 0) - (s.y0 ?? 0)) * k + (s.arc ? 4 * s.arc * k * (1 - k) : 0);
  const fr = frameAt(a.C, s.g, s.i, s.from ?? 0, Math.min(t - s.at, s.n - 1 + (s.n ? 0 : 1)), s.hold);
  return { s, x, y, fr };
}

const VIEW = { x0: -230, x1: 230, y0: -190, y1: 24 };

export function Duel({ scene, t }: { scene: Scene; t: number }) {
  const cv = useRef<HTMLCanvasElement>(null), box = useRef<HTMLDivElement>(null);
  /** each actor's sprite parts as canvases, made on first use */
  const parts = useMemo(() => scene.actors.map(a => {
    const cache = new Map<number, HTMLCanvasElement>();
    return (n: number, line: number, white: boolean) => {
      const pi = palFor(a.C, { colour: a.colour, status: -1, force: -1 }, line), key = (n * 2048 + pi) * 2 + (white ? 1 : 0);
      let pc = cache.get(key); if (pc) return pc;
      const hex = palHex(a.C, {}, pi), cs: number[][] = [];
      for (let k = 0; k < 16; k++) {
        const h = hex.substr(k * 3, 3);
        cs.push(white ? [255, 255, 255, k ? 255 : 0] : [parseInt(h[0], 16) * 17, parseInt(h[1], 16) * 17, parseInt(h[2], 16) * 17, k ? 255 : 0]);
      }
      const [off, w, h] = a.C.parts[n]; pc = document.createElement('canvas'); pc.width = w; pc.height = h;
      const g = pc.getContext('2d')!, im = g.createImageData(w, h);
      for (let k = 0; k < w * h; k++) { const q = off + k, b = a.pix[q >> 1], v = (q & 1) ? b >> 4 : b & 15; im.data.set(cs[v], k * 4); }
      g.putImageData(im, 0, 0); cache.set(key, pc); return pc;
    };
  }), [scene.actors]);

  const draw = () => {
    const c = cv.current; if (!c) return;
    const ctx = c.getContext('2d')!, sc = c.width / (VIEW.x1 - VIEW.x0);
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = '#0b080d'; ctx.fillRect(0, 0, c.width, c.height);
    ctx.setTransform(sc, 0, 0, sc, -VIEW.x0 * sc, -VIEW.y0 * sc);
    ctx.fillStyle = '#2a2133'; ctx.fillRect(VIEW.x0, 0, VIEW.x1 - VIEW.x0, 2);
    ctx.fillStyle = '#1a1420'; ctx.fillRect(VIEW.x0, 2, VIEW.x1 - VIEW.x0, VIEW.y1);
    const order = scene.actors.map((a, k) => ({ a, k })).sort((p, q) => Number(!!p.a.front) - Number(!!q.a.front));
    for (const { a, k } of order) {
      const p = poseAt(a, t); if (!p || !p.fr) continue;
      const spr = a.C.sprites[p.fr[1] & 0x7fff]; if (!spr) continue;
      const white = p.s.tint === 'hit' && (t - p.s.at) < 6 && (t & 2) === 0;
      ctx.save(); ctx.translate(p.x, -p.y);
      if (p.s.tint === 'inv' && (p.s.tintN == null || t - p.s.at < p.s.tintN)) { ctx.shadowColor = '#7dcfff'; ctx.shadowBlur = 10; }
      if (p.s.face > 0) ctx.scale(-1, 1);          // the data faces left
      applyZoom(ctx, frameZoom(a.C, p.fr));
      for (let j = spr.length - 1; j >= 0; j--) {
        const [x, y, part, fl, line] = spr[j], [, w, h] = a.C.parts[part];
        ctx.save(); ctx.translate(x + (fl & 2 ? w : 0), y + (fl & 1 ? h : 0)); ctx.scale(fl & 2 ? -1 : 1, fl & 1 ? -1 : 1);
        ctx.drawImage(parts[k](part, line ?? 0, white), 0, 0); ctx.restore();
      }
      ctx.restore();
    }
    for (const s of scene.sparks) {
      const e = t - s.at; if (e < 0 || e >= s.n) continue;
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
