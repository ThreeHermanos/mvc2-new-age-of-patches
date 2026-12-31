/* The arcade's character select: every character's portrait where it stands on the arcade's globe
   (data/select.json, made by tools/select_screen.py). A click picks a character, or lets go of a
   picked one, which wears the yellow frame. The portraits and the globe are the game's art, read
   from docs/sprites/select.js beside the page: without it each cell shows the character's name.
   Mod Builder's character pickers use it. */
import { useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type ReactNode } from 'react';
import board from '../data/select.json';
import { CHN } from '../data';

interface Cell { id: string; row: number; col: number; /** its picture's column and row in the art */ face: number[]; /** its corners: top left, top right, bottom right, bottom left */ quad: number[] }
const CELLS: Cell[] = board.cells;
const [X0, Y0, X1] = board.box;
const W = X1 - X0;
/** a cell's own size: a portrait's, in the art */
const SIDE = 64;

/* ---- the art ---- */

interface Art { faces: string; stage: string; back: string }
declare global { interface Window { MVC2_SELECT?: Art } }
let art: Promise<Art | null> | null = null;
/** a data URL as a short one, so a style doesn't carry the whole picture */
const short = (u: string) => {
  const bytes = Uint8Array.from(atob(u.slice(u.indexOf(',') + 1)), c => c.charCodeAt(0));
  return `url("${URL.createObjectURL(new Blob([bytes], { type: u.slice(5, u.indexOf(';')) }))}")`;
};
const load = () => art ??= new Promise(done => {
  const s = document.createElement('script');
  s.src = 'docs/sprites/select.js';
  s.onload = () => { const a = window.MVC2_SELECT; done(a ? { faces: short(a.faces), stage: short(a.stage), back: short(a.back) } : null); };
  s.onerror = () => done(null);
  document.head.append(s);
});
function useArt() {
  const [a, set] = useState<Art | null>(null);
  useEffect(() => { let on = true; void load().then(x => { if (on) set(x); }); return () => { on = false; }; }, []);
  return a;
}
const facePos = ([c, r]: number[]) => `${c / 7 * 100}% ${r / 7 * 100}%`;

/** a character's portrait on its own, for a list. Without the art: nothing, or with `text` the start of the name */
export function Face({ c, text }: { c: string; text?: boolean }) {
  const a = useArt(), cell = CELLS.find(x => x.id === c);
  return a && cell ? <span className="face" aria-hidden="true" style={{ backgroundImage: a.faces, backgroundPosition: facePos(cell.face) }} /> : text ? <span className="face" aria-hidden="true">{CHN[c].slice(0, 3)}</span> : null;
}

/* ---- the globe ---- */

/** the transform that lays a SIDE x SIDE square on four corners, k pixels a dot */
const onto = (q: number[], k: number): string => {
  const [x0, y0, x1, y1, x2, y2, x3, y3] = q.map((v, i) => (v - (i % 2 ? Y0 : X0)) * k);
  const ax = x1 - x2, ay = y1 - y2, bx = x3 - x2, by = y3 - y2, sx = x0 - x1 + x2 - x3, sy = y0 - y1 + y2 - y3;
  const den = ax * by - bx * ay, g = (sx * by - bx * sy) / den, h = (ax * sy - sx * ay) / den;
  const m = [(x1 - x0 + g * x1) / SIDE, (y1 - y0 + g * y1) / SIDE, 0, g / SIDE, (x3 - x0 + h * x3) / SIDE, (y3 - y0 + h * y3) / SIDE, 0, h / SIDE, 0, 0, 1, 0, x0, y0, 0, 1];
  return `matrix3d(${m.map(v => +v.toFixed(7)).join()})`;
};

const at = (row: number, col: number) => CELLS.find(c => c.row === row && c.col === col);
const STEP: Record<string, [number, number]> = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };
/** the next cell that way; round the edges, as the game's cursor goes */
const next = (c: Cell, [dr, dc]: [number, number]): Cell => {
  for (let r = c.row, k = c.col; ;) {
    r = (r + dr + 8) % 8; k = (k + dc + 8) % 8;
    const n = at(r, k);
    if (n) return n;
  }
};

/** a picked character's number and side, on its portrait (two teams of three) */
export interface Badge { n: number; side: 1 | 2 }

export function CharSelect({ label, picked, locked, faded, onPick, foot }: {
  label: string;
  /** the picked characters, each with its badges */
  picked: Map<string, Badge[]>;
  /** characters that can't be changed: why, and whether they have it */
  locked?: Map<string, { why: string; on: boolean }>;
  /** characters a search leaves out */
  faded?: (c: string) => boolean;
  onPick: (c: string) => void;
  /** the plate's text while no character is pointed at */
  foot: ReactNode;
}) {
  const a = useArt(), box = useRef<HTMLDivElement>(null);
  const [k, setK] = useState(1), [on, setOn] = useState<string | null>(null), [tab, setTab] = useState(CELLS[0].id);
  useEffect(() => {
    /* 0 while hidden (a dialog about to open): kept as it was */
    const o = new ResizeObserver(([e]) => { if (e.contentRect.width) setK(e.contentRect.width / W); });
    o.observe(box.current!);
    return () => o.disconnect();
  }, []);
  const places = useMemo(() => CELLS.map(c => onto(c.quad, k)), [k]);
  const key = (e: KeyboardEvent, c: Cell) => {
    const d = STEP[e.key];
    if (!d) return;
    e.preventDefault();
    box.current!.querySelector<HTMLElement>(`[data-c="${next(c, d).id}"]`)?.focus();
  };
  const lock = on ? locked?.get(on) : undefined;
  return <div className={'charsel' + (a ? '' : ' noart')} style={a ? { '--faces': a.faces, '--stage': a.stage, '--back': a.back } as CSSProperties : undefined}>
    <div className="globe" ref={box} role="group" aria-label={label} onPointerLeave={() => setOn(null)}>
      {CELLS.map((c, i) => {
        const l = locked?.get(c.id), marks = picked.get(c.id), sel = !!marks || !!l?.on;
        return <button key={c.id} type="button" data-c={c.id} tabIndex={tab === c.id ? 0 : -1} aria-pressed={sel} aria-disabled={!!l || undefined}
          aria-label={CHN[c.id] + (marks?.length ? `, ${marks.map(m => `player ${m.side} number ${m.n}`).join(' and ')}` : '') + (l ? `: ${l.why}` : '')}
          className={'cell' + (sel ? ' sel' : '') + (l ? ' lock' : '') + (faded?.(c.id) ? ' faded' : '')} style={{ transform: places[i] }}
          onPointerEnter={() => setOn(c.id)} onFocus={() => { setOn(c.id); setTab(c.id); }} onBlur={() => setOn(null)}
          onKeyDown={e => key(e, c)} onClick={() => { if (!l) onPick(c.id); }}>
          <span className="pic" style={a ? { backgroundPosition: facePos(c.face) } : undefined}>{!a && CHN[c.id]}
            {marks?.map(m => <b key={m.side + '.' + m.n} className={'pn p' + m.side}>{m.n}</b>)}</span>
        </button>;
      })}
    </div>
    <p className="plate" aria-hidden="true">{on ? <><b>{CHN[on]}</b>{lock && <small>{lock.why}</small>}</> : <span>{foot}</span>}</p>
  </div>;
}
