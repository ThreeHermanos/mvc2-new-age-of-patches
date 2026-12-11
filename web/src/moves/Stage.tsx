/* The animation, drawn on a canvas from the character's sprite parts, with its boxes. */
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { fbox, type CharData, type Frame, type Move } from './model';

type View = { x0: number; y0: number; w: number; h: number; sc: number };

/** the sprite's bounds, or null for none (or a common effect sprite) */
function sprBounds(C: CharData, f: Frame) {
  const s = C.sprites[f[1]]; if (f[1] & 0x8000 || !s) return null;
  let b = [1e9, 1e9, -1e9, -1e9];
  s.forEach(([x, y, p]) => { const [, w, h] = C.parts[p]; b = [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x + w), Math.max(b[3], y + h)]; });
  return b;
}

export function Stage({ C, pix, move, cur, pal, boxes }: { C: CharData; pix: Uint8Array; move: Move; cur: number; pal: number; boxes: boolean }) {
  const cvRef = useRef<HTMLCanvasElement>(null), stRef = useRef<HTMLDivElement>(null);
  const view = useRef<View>({ x0: -150, y0: -200, w: 300, h: 220, sc: 1 });

  /** each sprite part as a canvas in the chosen colours, made when first drawn */
  const parts = useMemo(() => {
    const cache = new Map<number, HTMLCanvasElement>();
    const p = C.palettes[pal] || C.palettes[0]; const colours: number[][] = [];
    for (let k = 0; k < 16; k++) { const h = p.substr(k * 3, 3); colours.push([parseInt(h[0], 16) * 17, parseInt(h[1], 16) * 17, parseInt(h[2], 16) * 17, k ? 255 : 0]); }
    return (n: number) => {
      let pc = cache.get(n); if (pc) return pc;
      const [off, w, h] = C.parts[n]; pc = document.createElement('canvas'); pc.width = w; pc.height = h;
      const g = pc.getContext('2d')!, im = g.createImageData(w, h);
      for (let k = 0; k < w * h; k++) { const q = off + k, b = pix[q >> 1], v = (q & 1) ? b >> 4 : b & 15; im.data.set(colours[v], k * 4); }
      g.putImageData(im, 0, 0); cache.set(n, pc); return pc;
    };
  }, [C, pix, pal]);
  // the resize handler draws too: it reads the latest of these
  const props = useRef({ C, move, cur, boxes, parts }); props.current = { C, move, cur, boxes, parts };

  const draw = () => {
    const { C, move, cur, boxes, parts } = props.current, cv = cvRef.current; if (!cv) return;
    const f = move.frames[cur]; if (!f) return;
    const ctx = cv.getContext('2d')!, v = view.current;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = false; ctx.fillStyle = '#0b080d'; ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.setTransform(v.sc, 0, 0, v.sc, -v.x0 * v.sc, -v.y0 * v.sc);
    ctx.fillStyle = '#2a2133'; ctx.fillRect(v.x0, 0, v.w, 1 / v.sc * 2);
    ctx.save(); ctx.scale(-1, 1); // the data faces left: turn it to face right
    const s = C.sprites[f[1]];
    if (s && !(f[1] & 0x8000)) s.forEach(([x, y, p, fl]) => {
      const [, w, h] = C.parts[p]; const pc = parts(p);
      ctx.save(); ctx.translate(x + (fl & 2 ? w : 0), y + (fl & 1 ? h : 0)); ctx.scale(fl & 2 ? -1 : 1, fl & 1 ? -1 : 1); ctx.drawImage(pc, 0, 0); ctx.restore();
    });
    if (boxes) {
      const b = fbox(C, f); ctx.lineWidth = 1 / v.sc * 1.5;
      const box = (n: number, c: string) => {
        const q = C.boxes[n & 0x1fff]; if (!q || !(n & 0x1fff)) return;
        ctx.strokeStyle = c; ctx.fillStyle = c + '22';
        ctx.fillRect(q[0] - q[1], q[2] - q[3], 2 * q[1], 2 * q[3]); ctx.strokeRect(q[0] - q[1], q[2] - q[3], 2 * q[1], 2 * q[3]);
      };
      b.slice(2, 6).forEach(n => box(n, '#73daca'));
      box(b[6], '#e0af68'); box(b[1], '#f7768e'); box(b[0], '#f7768e');
    }
    ctx.restore();
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.strokeStyle = '#f2c14e88'; ctx.beginPath();
    const ox = -v.x0 * v.sc, oy = -v.y0 * v.sc;
    ctx.moveTo(ox - 6, oy); ctx.lineTo(ox + 6, oy); ctx.moveTo(ox, oy - 6); ctx.lineTo(ox, oy + 6); ctx.stroke();
  };

  /* drawn at a whole-pixel scale at least as big as shown, then sized to fill the stage exactly:
     never taller or wider than the stage, however big the animation */
  const fit = () => {
    const { C, move } = props.current, cv = cvRef.current!, st = stRef.current!;
    let b = [-60, -120, 60, 10];
    move.frames.forEach(f => { const s = sprBounds(C, f); if (s) b = [Math.min(b[0], -s[2]), Math.min(b[1], s[1]), Math.max(b[2], -s[0]), Math.max(b[3], s[3])]; });
    const pad = 16; const v: View = { x0: b[0] - pad, y0: b[1] - pad, w: b[2] - b[0] + 2 * pad, h: b[3] - b[1] + 2 * pad, sc: 1 };
    const bw = st.clientWidth - 2 || 640, bh = st.clientHeight - 2 || 400, k = Math.min(bw / v.w, bh / v.h);
    v.sc = Math.max(1, Math.ceil(k)); cv.width = Math.ceil(v.w * v.sc); cv.height = Math.ceil(v.h * v.sc);
    cv.style.width = Math.floor(v.w * k) + 'px'; cv.style.height = Math.floor(v.h * k) + 'px';
    view.current = v;
  };

  useLayoutEffect(() => { fit(); draw(); }, [move, C]);
  useLayoutEffect(() => { draw(); }, [cur, boxes, parts]);
  useEffect(() => {
    const onResize = () => { fit(); draw(); };
    addEventListener('resize', onResize); return () => removeEventListener('resize', onResize);
  }, []);

  return <div className="stage" ref={stRef}><canvas ref={cvRef} width={640} height={400} /></div>;
}
