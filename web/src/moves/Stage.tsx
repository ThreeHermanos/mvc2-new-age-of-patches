/* The animation, drawn on a canvas from the character's sprite parts, with its boxes. */
import { useEffect, useLayoutEffect, useMemo, useRef } from 'react';
import { applyZoom, fbox, flickers, frameZoom, linesOf, palFor, palHex, type CharData, type Col, type Edits, type Frame, type FxKind, type FxLayer, type Move } from './model';
import { drawLayers, layersAt, partPainter } from './render';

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
   *  chosen colour's line it names (palFor), or for an animation nothing plays, the lines the
   *  game's code gives its pictures (linesOf) */
  const lines = move.gr != null && move.ix != null && !move.seq ? linesOf(C, move.gr, move.ix)?.lines ?? null : null;
  const parts = useMemo(() => {
    const pals = new Map<number, string>();
    return partPainter(C, pix, (line, odd) => palFor(C, col, line, odd, lines), i => { let h = pals.get(i); if (h == null) pals.set(i, h = palHex(C, edits, i)); return h; });
  }, [C, pix, col.colour, col.status, col.force, edits, lines]);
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
    // the move's layers at this game frame: behind the character, the character, in front
    parts.odd = odd.current;
    const t = move.starts[cur] ?? 0;
    drawLayers(ctx, C, parts, layersAt(C, f, move.fx || [], t, { ...showFx, body: true }));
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
