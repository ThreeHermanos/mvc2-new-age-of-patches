/* The animation, drawn on a canvas from the character's sprite parts, with its boxes. */
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { applyZoom, fbox, flickers, frameZoom, fxFrame, palFor, palHex, type CharData, type Col, type Edits, type Frame, type FxKind, type FxLayer, type Move } from './model';

type View = { x0: number; y0: number; w: number; h: number; sc: number };

/** the sprite's bounds, or null for none: sized and turned by the frame's zoom record */
function sprBounds(C: CharData, f: Frame) {
  const s = C.sprites[f[1] & 0x7fff]; if (!s) return null;
  let b = [1e9, 1e9, -1e9, -1e9];
  s.forEach(([x, y, p]) => { const [, w, h] = C.parts[p]; b = [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x + w), Math.max(b[3], y + h)]; });
  const z = frameZoom(C, f); if (!z) return b;
  let m = new DOMMatrix();
  applyZoom({ scale: (x, y) => { m = m.scale(x, y); }, translate: (x, y) => { m = m.translate(x, y); }, rotate: a => { m = m.rotate(a * 180 / Math.PI); } }, z);
  const pts = [[b[0], b[1]], [b[2], b[1]], [b[0], b[3]], [b[2], b[3]]].map(([x, y]) => m.transformPoint({ x, y }));
  return [Math.min(...pts.map(p => p.x)), Math.min(...pts.map(p => p.y)), Math.max(...pts.map(p => p.x)), Math.max(...pts.map(p => p.y))];
}

export function Stage({ C, pix, move, cur, col, boxes, showFx, edits, speed, playing }: { C: CharData; pix: Uint8Array; move: Move; cur: number; col: Col; boxes: boolean; showFx: Record<FxKind, boolean>; edits: Edits; speed: number; playing: boolean }) {
  const cvRef = useRef<HTMLCanvasElement>(null), stRef = useRef<HTMLDivElement>(null);
  const view = useRef<View>({ x0: -150, y0: -200, w: 300, h: 220, sc: 1 });

  /** each sprite part as a canvas in a palette, made when first drawn; a cell's palette is the
   *  chosen colour's line it names (palFor) */
  const parts = useMemo(() => {
    const cache = new Map<number, HTMLCanvasElement>(), pals = new Map<number, number[][]>();
    const colours = (i: number) => {
      let c = pals.get(i); if (c) return c;
      const p = palHex(C, edits, i); c = [];
      for (let k = 0; k < 16; k++) { const h = p.substr(k * 3, 3); c.push([parseInt(h[0], 16) * 17, parseInt(h[1], 16) * 17, parseInt(h[2], 16) * 17, k ? 255 : 0]); }
      pals.set(i, c); return c;
    };
    return (n: number, line = 0, odd = false) => {
      const pi = palFor(C, col, line, odd), key = n * 2048 + pi;
      let pc = cache.get(key); if (pc) return pc;
      const cs = colours(pi);
      const [off, w, h] = C.parts[n]; pc = document.createElement('canvas'); pc.width = w; pc.height = h;
      const g = pc.getContext('2d')!, im = g.createImageData(w, h);
      for (let k = 0; k < w * h; k++) { const q = off + k, b = pix[q >> 1], v = (q & 1) ? b >> 4 : b & 15; im.data.set(cs[v], k * 4); }
      g.putImageData(im, 0, 0); cache.set(key, pc); return pc;
    };
  }, [C, pix, col.colour, col.status, col.force, edits]);
  // the resize handler draws too: it reads the latest of these
  const odd = useRef(false);
  const props = useRef({ C, move, cur, boxes, parts, showFx }); props.current = { C, move, cur, boxes, parts, showFx };

  const draw = () => {
    const { C, move, cur, boxes, parts, showFx } = props.current, cv = cvRef.current; if (!cv) return;
    const f = move.frames[cur]; if (!f) return;
    const ctx = cv.getContext('2d')!, v = view.current;
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = false; ctx.fillStyle = '#0b080d'; ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.setTransform(v.sc, 0, 0, v.sc, -v.x0 * v.sc, -v.y0 * v.sc);
    ctx.fillStyle = '#2a2133'; ctx.fillRect(v.x0, 0, v.w, 1 / v.sc * 2);
    ctx.save(); ctx.scale(-1, 1); // the data faces left: turn it to face right
    const sprite = (fr: Frame, ox = 0, oy = 0, add = 0, sx = 1, sy = 1) => {
      const s = C.sprites[fr[1] & 0x7fff]; if (!s) return;
      // the piece's size (its work's scale), then the frame's zoom record, which sizes, turns or
      // mirrors the whole sprite about its position
      ctx.save(); ctx.translate(ox, oy); if (sx !== 1 || sy !== 1) ctx.scale(sx, sy); applyZoom(ctx, frameZoom(C, fr));
      // the game puts each part a little further back than the one before (sprite.c: spr.z +=
      // 0.001, the nearer drawn over), so the first part is in front: draw them last to first
      for (let k = s.length - 1; k >= 0; k--) { const [x, y, p, fl, line] = s[k];
        const [, w, h] = C.parts[p]; const pc = parts(p, (line ?? 0) + add, odd.current);
        ctx.save(); ctx.translate(x + (fl & 2 ? w : 0), y + (fl & 1 ? h : 0)); ctx.scale(fl & 2 ? -1 : 1, fl & 1 ? -1 : 1); ctx.drawImage(pc, 0, 0); ctx.restore();
      }
      ctx.restore();
    };
    // the move's effects at this game frame: behind the character, then the character, then in front
    const t = move.starts[cur] ?? 0, fx = (move.fx || []).filter(L => L.placed && (L.kind === 'body' || showFx[L.kind])).map(L => ({ L, q: fxFrame(L, t) })).filter(x => x.q);
    const put = ({ L, q }: (typeof fx)[number]) => sprite(q!.fr, -q!.x, -q!.y, L.pal, 'sx' in q! ? q.sx : 1, 'sy' in q! ? q.sy : 1);
    fx.filter(x => !x.L.front).forEach(put);
    sprite(f);
    fx.filter(x => x.L.front).forEach(put);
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
    const { C, move, showFx } = props.current, cv = cvRef.current!, st = stRef.current!;
    let b = [-60, -120, 60, 10];
    move.frames.forEach(f => { const s = sprBounds(C, f); if (s) b = [Math.min(b[0], -s[2]), Math.min(b[1], s[1]), Math.max(b[2], -s[0]), Math.max(b[3], s[3])]; });
    const body = b.slice();
    // effects where they appear (not where they fly to)
    // effects where they appear, and as far as they fly in the move (up to 160 dots on)
    (move.fx || []).filter((L: FxLayer) => L.placed && (L.kind === 'body' || showFx[L.kind])).forEach(L => {
      if (L.seq) { L.seq.forEach(q => { if (!q) return; const s = sprBounds(C, q.fr); if (s) b = [Math.min(b[0], q.x - s[2]), Math.min(b[1], -q.y + s[1]), Math.max(b[2], q.x - s[0]), Math.max(b[3], -q.y + s[3])]; }); return; }
      const life = Math.max(0, move.total - L.at), k = Math.min(1, 160 / (Math.hypot(L.spd[0], L.spd[1]) * life || 1));
      const ends: [number, number][] = [[L.pos[0], L.pos[1]], [L.pos[0] + L.spd[0] * life * k, L.pos[1] + L.spd[1] * life * k]];
      L.frames.forEach(f => { const s = sprBounds(C, f); if (s) ends.forEach(([x, y]) => { b = [Math.min(b[0], x - s[2]), Math.min(b[1], -y + s[1]), Math.max(b[2], x - s[0]), Math.max(b[3], -y + s[3])]; }); });
    });
    // effects only as far as the game's screen would show them around him (it is 384 by 224
    // dots): a beam across the screen or a pillar to the sky would shrink him to a speck
    b = [Math.min(body[0], Math.max(b[0], -320)), Math.min(body[1], Math.max(b[1], -250)), Math.max(body[2], Math.min(b[2], 320)), Math.max(body[3], Math.min(b[3], 40))];
    const pad = 16; const v: View = { x0: b[0] - pad, y0: b[1] - pad, w: b[2] - b[0] + 2 * pad, h: b[3] - b[1] + 2 * pad, sc: 1 };
    const bw = st.clientWidth - 2 || 640, bh = st.clientHeight - 2 || 400, k = Math.min(bw / v.w, bh / v.h);
    v.sc = Math.max(1, Math.ceil(k)); cv.width = Math.ceil(v.w * v.sc); cv.height = Math.ceil(v.h * v.sc);
    cv.style.width = Math.floor(v.w * k) + 'px'; cv.style.height = Math.floor(v.h * k) + 'px';
    view.current = v;
  };

  useLayoutEffect(() => { fit(); draw(); }, [move, C, showFx.projectile, showFx.particle]);
  useLayoutEffect(() => { draw(); }, [cur, boxes, parts]);
  // status colours flicker: the dark and the light set on alternate game frames
  useEffect(() => {
    if (!flickers(col) || !playing) return;
    let raf = 0, last = 0;
    const loop = (ts: number) => { raf = requestAnimationFrame(loop); if (ts - last < 1000 / 60 / speed) return; last = ts; odd.current = !odd.current; draw(); };
    raf = requestAnimationFrame(loop); return () => cancelAnimationFrame(raf);
  }, [col, playing, speed, parts]);
  useEffect(() => {
    const onResize = () => { fit(); draw(); };
    addEventListener('resize', onResize); return () => removeEventListener('resize', onResize);
  }, []);

  return <div className="stage" ref={stRef}><canvas ref={cvRef} width={640} height={400} /></div>;
}
