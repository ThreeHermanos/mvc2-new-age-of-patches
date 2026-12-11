/* The RAM explorer: one bar over all 16 MB. Wheel to zoom, drag to move, pinch on a touch
   screen; click an item to pick it, double-click to zoom to it. Zoomed in to GRID bytes or
   less, a grid of the bytes in view (16 a row, as on the Struct tab) shows under the bar: each
   byte coloured by the most specific thing known there; click one to pick it. The bar redraws on every frame
   of a drag or zoom, so it draws itself (like a canvas) rather than through React. */
import { useEffect, useImperativeHandle, useRef, type Ref } from 'react';
import { IT, RAM_HI, RAM_LO, col, fmtSize, hx, type Item } from './items';

export interface RamHandle {
  /** zoom to an item */
  focus(x: Item): void;
  zoomTo(a: number, b: number, ms?: number): void;
  setView(a: number, b: number): void;
  view(): [number, number];
  /** stop a zoom in progress */
  stop(): void;
}

const ROW = 26;
/** the most bytes the byte grid shows */
export const GRID = 0x400;
const esc = (s: string) => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);

export function RamBar({ selected, onPick, onGo, ref }: {
  selected: Item | null; onPick: (x: Item) => void; onGo: (addr: number) => void; ref: Ref<RamHandle>;
}) {
  const barRef = useRef<HTMLDivElement>(null), axisRef = useRef<HTMLDivElement>(null);
  const rangeRef = useRef<HTMLSpanElement>(null), tipRef = useRef<HTMLDivElement>(null);
  const goRef = useRef<HTMLInputElement>(null), gridRef = useRef<HTMLDivElement>(null);
  const v = useRef({ lo: RAM_LO, hi: RAM_HI, raf: 0, anim: 0, sel: selected });
  const pickRef = useRef(onPick); pickRef.current = onPick;

  const ctl = useRef<RamHandle & { draw(): void; zoomAt(px: number, f: number): void } | null>(null);
  if (!ctl.current) {
    const render = () => {
      const s = v.current; s.raf = 0;
      const bar = barRef.current, axis = axisRef.current; if (!bar || !axis) return;
      const W = bar.clientWidth; if (!W) return;
      const { lo, hi } = s, sc = W / (hi - lo); let h = '';
      const deep = hi - lo < 0x400000;
      for (const x of IT) {
        const x0 = (x.a - lo) * sc, x1 = (x.b - lo) * sc; if (x1 < 0 || x0 > W) continue; const w = x1 - x0;
        if (x.mk) { if (!deep) continue; } else if (w < 2) continue;
        const top = Math.min(x.d, 5) * ROW, L = Math.max(x0, -2), R = Math.min(x1, W + 2);
        const lab = !x.mk && R - L > 38 ? `${esc(x.n)}${R - L > 150 ? `<small>${hx(x.a, 8)} · ${fmtSize(x.b - x.a)}</small>` : ''}` : '';
        h += `<div class="ri${x.mk ? ' mk' : ''}${x.dc ? ' dc' : ''}${x === s.sel ? ' sel' : ''}" data-i="${x.i}" style="left:${x.mk ? x0 : L}px;width:${x.mk ? 2 : R - L}px;top:${top}px;background:${col(x.c)}">${lab}</div>`;
      }
      // name the markers that have room beside them
      const mks = IT.filter(x => x.mk && deep).map(x => [(x.a - lo) * sc, x] as const).filter(([x]) => x >= 0 && x <= W).sort((p, q) => p[0] - q[0]);
      mks.forEach(([x, it], k) => {
        const nx = k + 1 < mks.length ? mks[k + 1][0] : W;
        if (nx - x > 64) h += `<div class="mkl" data-i="${it.i}" style="left:${x + 4}px;top:${Math.min(it.d, 5) * ROW + 4 + (k % 3) * 15}px;max-width:${nx - x - 8}px">${esc(it.n)}</div>`;
      });
      bar.innerHTML = h;
      // axis: steps of 1, 2, 4 or 8 × a power of 16
      const span = hi - lo, want = span / (W / 110); let step = 1; while (step * 16 <= want) step *= 16;
      for (const m of [8, 4, 2]) if (step * m <= want) { step *= m; break; }
      let a = Math.ceil(lo / step) * step, ax = '';
      for (; a <= hi; a += step) { const x = (a - lo) * sc; ax += `<i style="left:${x}px"></i>` + (x > 32 && x < W - 32 ? `<span style="left:${x}px">${hx(a, 8)}</span>` : ''); }
      axis.innerHTML = ax;
      grid(lo, hi);
      if (rangeRef.current) rangeRef.current.textContent = `${hx(Math.floor(lo), 8)}–${hx(Math.ceil(hi) - 1, 8)} · ${fmtSize(Math.round(hi - lo))}`;
    };
    // the byte grid: rows of 16 over the bytes in view, each byte the deepest item on it (a
    // routine's or table's marker over the range it sits in)
    let gridKey = '';
    const grid = (lo: number, hi: number) => {
      const g = gridRef.current; if (!g) return;
      if (hi - lo > GRID) { if (gridKey) { g.innerHTML = ''; g.classList.remove('on'); gridKey = ''; } return; }
      const a0 = Math.floor(lo / 16) * 16, a1 = Math.ceil(hi / 16) * 16, sel = v.current.sel;
      const key = a0 + ':' + a1 + ':' + (sel ? sel.i : -1); if (key === gridKey) return; gridKey = key;
      const own: (typeof IT[number] | null)[] = new Array(a1 - a0).fill(null);
      const better = (x: typeof IT[number], y: typeof IT[number] | null) => !y || (x.mk ? 1 : 0) > (y.mk ? 1 : 0)
        || ((x.mk ? 1 : 0) === (y.mk ? 1 : 0) && (x.d > y.d || (x.d === y.d && x.b - x.a < y.b - y.a)));
      for (const x of IT) {
        if (x.b <= a0 || x.a >= a1) continue;
        for (let o = Math.max(x.a, a0); o < Math.min(x.b, a1); o++) if (better(x, own[o - a0])) own[o - a0] = x;
      }
      let h = '<div></div>' + Array.from({ length: 16 }, (_, k) => `<div class="hd">${hx(k, 1)}</div>`).join('');
      for (let r = a0; r < a1; r += 16) {
        h += `<div class="rh">${hx(r, 8)}</div>`;
        for (let o = r; o < r + 16; o++) {
          const x = own[o - a0], out = o < lo || o >= hi, on = sel && o >= sel.a && o < sel.b;
          h += x ? `<div class="b k${x.dc ? ' dc' : ''}${on ? ' sel' : ''}${out ? ' out' : ''}" data-i="${x.i}" style="background:${col(x.c)}" title="${hx(o, 8)}: ${esc(x.n)}${x.b - x.a > 1 ? ` (${hx(x.a, 8)}–${hx(x.b - 1, 8)})` : ''}"></div>`
            : `<div class="b${out ? ' out' : ''}" title="${hx(o, 8)}: nothing known"></div>`;
        }
      }
      g.innerHTML = `<div class="sub">Each byte from ${hx(a0, 8)} to ${hx(a1 - 1, 8)}: click one for what it is.</div><div class="bytes">${h}</div>`;
      g.classList.add('on');
    };
    const draw = () => { const s = v.current; if (!s.raf) s.raf = requestAnimationFrame(render); };
    const setView = (a: number, b: number) => {
      const sp = Math.min(RAM_HI - RAM_LO, Math.max(16, b - a)); const c = (a + b) / 2; a = c - sp / 2; b = c + sp / 2;
      if (a < RAM_LO) { b += RAM_LO - a; a = RAM_LO; } if (b > RAM_HI) { a -= b - RAM_HI; b = RAM_HI; }
      v.current.lo = a; v.current.hi = b; draw();
    };
    const glide = (a: number, b: number, ms: number, then?: () => void) => {
      const s = v.current; cancelAnimationFrame(s.anim); const l0 = s.lo, h0 = s.hi, t0 = performance.now();
      const step = (t: number) => {
        let k = Math.min(1, (t - t0) / ms); k = 1 - Math.pow(1 - k, 3);
        const s0 = Math.log(h0 - l0), s1 = Math.log(b - a), sp = Math.exp(s0 + (s1 - s0) * k), c = (l0 + h0) / 2 + ((a + b) / 2 - (l0 + h0) / 2) * k;
        setView(c - sp / 2, c + sp / 2);
        if (k < 1) s.anim = requestAnimationFrame(step); else if (then) then();
      };
      s.anim = requestAnimationFrame(step);
    };
    const zoomTo = (a: number, b: number, ms = 350) => {
      const s = v.current; cancelAnimationFrame(s.anim);
      // far away: zoom out until both places show, then in
      const U0 = Math.min(s.lo, a), U1 = Math.max(s.hi, b);
      if (U1 - U0 > 3 * Math.max(s.hi - s.lo, b - a) && ms > 0) return glide(U0, U1, ms, () => glide(a, b, ms));
      glide(a, b, ms);
    };
    ctl.current = {
      draw, setView, zoomTo,
      focus: x => { const sz = x.b - x.a, sp = Math.max(64, sz * (x.mk ? 64 : 2.2)); zoomTo(x.a + sz / 2 - sp / 2, x.a + sz / 2 + sp / 2); },
      zoomAt: (px, f) => {
        const s = v.current, W = barRef.current!.clientWidth, ax = s.lo + (px / W) * (s.hi - s.lo), sp = Math.min(RAM_HI - RAM_LO, Math.max(16, (s.hi - s.lo) * f));
        setView(ax - (px / W) * sp, ax - (px / W) * sp + sp);
      },
      view: () => [v.current.lo, v.current.hi],
      stop: () => cancelAnimationFrame(v.current.anim),
    };
  }
  useImperativeHandle(ref, () => ctl.current!, []);
  useEffect(() => { v.current.sel = selected; ctl.current!.draw(); }, [selected]);

  useEffect(() => {
    const bar = barRef.current!, tip = tipRef.current!, c = ctl.current!, s = v.current;
    const ptr = new Map<number, number>(); let moved = 0;
    let pinch: { d: number; lo: number; hi: number; c: number } | null = null;
    const itemOf = (t: EventTarget | null) => { const e = (t as Element | null)?.closest?.('.ri') as HTMLElement | null; return e ? IT[+e.dataset.i!] : null; };
    const wheel = (e: WheelEvent) => {
      e.preventDefault(); c.stop(); const r = bar.getBoundingClientRect();
      c.zoomAt(e.clientX - r.left, Math.min(2, Math.max(0.5, Math.exp((e.deltaY || e.deltaX) * (e.deltaMode ? 0.05 : 0.0016)))));
    };
    const down = (e: PointerEvent) => {
      bar.setPointerCapture(e.pointerId); ptr.set(e.pointerId, e.clientX); moved = 0; c.stop(); bar.classList.add('drag');
      if (ptr.size === 2) { const [p, q] = [...ptr.values()]; pinch = { d: Math.abs(p - q), lo: s.lo, hi: s.hi, c: (p + q) / 2 - bar.getBoundingClientRect().left }; }
    };
    const move = (e: PointerEvent) => {
      if (!ptr.has(e.pointerId)) {
        const x = itemOf(e.target);
        if (x) {
          tip.innerHTML = `<b>${esc(x.n)}</b><br><span class="mono">${hx(x.a, 8)}${x.b - x.a > 1 && !x.mk ? '–' + hx(x.b - 1, 8) : ''}</span>`;
          tip.style.display = 'block'; tip.style.left = Math.min(e.clientX + 14, innerWidth - 330) + 'px'; tip.style.top = (e.clientY + 16) + 'px';
        } else tip.style.display = 'none';
        return;
      }
      const W = bar.clientWidth, dx = e.clientX - ptr.get(e.pointerId)!; ptr.set(e.pointerId, e.clientX); moved += Math.abs(dx); tip.style.display = 'none';
      if (ptr.size === 2 && pinch) {
        const [p, q] = [...ptr.values()], d = Math.max(10, Math.abs(p - q)), f = pinch.d / d, ax = pinch.lo + (pinch.c / W) * (pinch.hi - pinch.lo), sp = (pinch.hi - pinch.lo) * f;
        c.setView(ax - (pinch.c / W) * sp, ax - (pinch.c / W) * sp + sp); return;
      }
      const sh = dx / W * (s.hi - s.lo); c.setView(s.lo - sh, s.hi - sh);
    };
    const up = (e: PointerEvent) => {
      ptr.delete(e.pointerId); if (ptr.size < 2) pinch = null; if (!ptr.size) bar.classList.remove('drag');
      if (e.type === 'pointerup' && moved < 5 && !ptr.size) {
        const t = document.elementsFromPoint(e.clientX, e.clientY).find(n => n.classList.contains('ri')) as HTMLElement | undefined;
        if (t) pickRef.current(IT[+t.dataset.i!]);
      }
    };
    const leave = () => { tip.style.display = 'none'; };
    const dbl = (e: MouseEvent) => { const x = itemOf(e.target); if (x) c.focus(x); };
    const g = gridRef.current!;
    const gridClick = (e: MouseEvent) => { const i = (e.target as HTMLElement).dataset?.i; if (i != null) pickRef.current(IT[+i]); };
    g.addEventListener('click', gridClick);
    bar.addEventListener('wheel', wheel, { passive: false });
    bar.addEventListener('pointerdown', down); bar.addEventListener('pointermove', move);
    bar.addEventListener('pointerup', up); bar.addEventListener('pointercancel', up);
    bar.addEventListener('pointerleave', leave); bar.addEventListener('dblclick', dbl);
    addEventListener('resize', c.draw);
    c.draw();
    return () => {
      bar.removeEventListener('wheel', wheel); bar.removeEventListener('pointerdown', down); bar.removeEventListener('pointermove', move);
      bar.removeEventListener('pointerup', up); bar.removeEventListener('pointercancel', up);
      bar.removeEventListener('pointerleave', leave); bar.removeEventListener('dblclick', dbl);
      g.removeEventListener('click', gridClick);
      removeEventListener('resize', c.draw); cancelAnimationFrame(s.raf); cancelAnimationFrame(s.anim); s.raf = 0;
    };
  }, []);

  const c = () => ctl.current!;
  return <>
    <div className="ramtools">
      <button type="button" title="Show all 16 MB" onClick={() => c().zoomTo(RAM_LO, RAM_HI)}>Whole RAM</button>
      <button type="button" title="Zoom out" onClick={() => c().zoomAt(barRef.current!.clientWidth / 2, 2.5)}>−</button>
      <button type="button" title="Zoom in" onClick={() => c().zoomAt(barRef.current!.clientWidth / 2, 0.4)}>+</button>
      <span className="mono sub" ref={rangeRef} />
      <form onSubmit={e => {
        e.preventDefault(); const n = parseInt(goRef.current!.value.replace(/^0x/i, ''), 16);
        if (n >= RAM_LO && n < RAM_HI) onGo(n);
      }}><input ref={goRef} placeholder="Go to address (8C268521)" autoComplete="off" aria-label="Go to address" /></form>
    </div>
    <div className="rambar" ref={barRef} />
    <div className="ramaxis" ref={axisRef} />
    <div className="ramgrid" ref={gridRef} />
    <div className="tip" ref={tipRef} />
  </>;
}
