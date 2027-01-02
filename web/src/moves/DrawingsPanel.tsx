/* The drawings view: every drawing in the character's file by its number, those no animation shows
   too, a way to play any run of them, and the whole list over the full window. */
import { memo, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { Info } from './Info';
import { palFor, palHex, type Aud, type CharData, type Col, type Edits, type Pick } from './model';
import { drawSprite, partPainter, type Painter } from './render';
import { drawingsOf, type Drawing, type Shown } from './drawings';

const SIZE = 64;
/** picture sizes in the full screen list, in pixels */
const SIZES = [['Small', 96], ['Medium', 160], ['Large', 256]] as const;
const TAG: Record<Shown, string> = { played: '', unplayed: 'Only animations nothing plays show it', left: 'Only leftover frames show it', none: 'No animation shows it' };
const FILTERS = [['all', 'Every drawing'], ['loose', 'No animation shows it'], ['left', 'Only in leftover frames'], ['unplayed', 'Only in animations nothing plays'], ['played', 'In animations the game plays']] as const;
type Filter = (typeof FILTERS)[number][0];
const passes = (d: Drawing, f: Filter) => f === 'all' || (f === 'loose' ? d.shown === 'none' || d.shown === 'left' : d.shown === f);

/** draws its picture when it comes near the screen, and lets it go when it leaves: a file can hold over a thousand */
const Thumb = memo(function Thumb({ C, paint, d, size, zoom, state, seen, onPick }: { C: CharData; paint: Painter; d: Drawing; size: number; zoom: number; state: '' | 'on' | 'in'; seen: IntersectionObserver | null; onPick: (no: number, shift: boolean) => void }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current; if (!cv || !seen) return;
    (cv as Thumbed).paintNow = near => {
      if (!near) { cv.width = cv.height = 0; return; }
      cv.width = cv.height = size;
      const s = C.sprites[d.no]!; let b = [1e9, 1e9, -1e9, -1e9];
      s.forEach(([x, y, p]) => { const [, w, h] = C.parts[p]; b = [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x + w), Math.max(b[3], y + h)]; });
      const w = b[2] - b[0], h = b[3] - b[1], k = Math.min(zoom, size / w, size / h), g = cv.getContext('2d')!;
      g.imageSmoothingEnabled = k < 1;
      // whole first, then sized: parts sized one by one leave seams between them
      const one = document.createElement('canvas'), o = one.getContext('2d')!; one.width = w; one.height = h;
      o.translate(w, 0); o.scale(-1, 1); o.translate(-b[0], -b[1]); drawSprite(o, C, paint, [1, d.no, '']);
      g.drawImage(one, Math.round((size - w * k) / 2), Math.round((size - h * k) / 2), w * k, h * k);
    };
    seen.observe(cv); return () => seen.unobserve(cv);
  }, [C, paint, d, size, zoom, seen]);
  return <button type="button" data-nav data-no={d.no} className={['thumb', d.shown, state].filter(Boolean).join(' ')} title={[`Drawing ${d.no}`, TAG[d.shown], d.copy != null ? `The same picture as ${d.copy}` : ''].filter(Boolean).join('. ')}
    onClick={e => onPick(d.no, e.shiftKey)}><canvas ref={ref} width={0} height={0} /><span>{d.no}</span></button>;
});
type Thumbed = HTMLCanvasElement & { paintNow?: (near: boolean) => void };

function Thumbs({ C, paint, list, size, cur, onPick }: { C: CharData; paint: Painter; list: Drawing[]; size: number; cur: { a: number; b: number } | null; onPick: (no: number, shift: boolean) => void }) {
  const [seen, setSeen] = useState<IntersectionObserver | null>(null);
  useEffect(() => {
    const o = new IntersectionObserver(es => es.forEach(e => (e.target as Thumbed).paintNow?.(e.isIntersecting)), { rootMargin: '300px' });
    setSeen(o); return () => o.disconnect();
  }, []);
  // whole dots, and one zoom for the character: the largest that eight drawings in ten fit at
  const zoom = useMemo(() => {
    const big = C.sprites.filter(s => s?.length).map(s => Math.max(...[0, 1].map(i => Math.max(...s!.map(q => q[i as 0 | 1] + C.parts[q[2]][i + 1])) - Math.min(...s!.map(q => q[i as 0 | 1]))))).sort((a, b) => a - b);
    return Math.max(1, Math.floor(size / (big[Math.floor(big.length * .8)] || size)));
  }, [C, size]);
  return list.length ? <div className="thumbs" style={{ '--t': size + 'px' } as CSSProperties}>{list.map(x => <Thumb key={x.no} C={C} paint={paint} d={x} size={size} zoom={zoom} seen={seen} onPick={onPick}
    state={cur && x.no >= cur.a && x.no <= cur.b ? cur.a === cur.b ? 'on' : 'in' : ''} />)}</div> : <p className="note">None.</p>;
}

export function DrawingsPanel({ C, pix, aud, col, edits, pick, onPick, picker }: { C: CharData; pix: Uint8Array; aud: Aud | null; col: Col; edits: Edits; pick: Pick | null; onPick: (p: Pick) => void; picker: ReactNode }) {
  const D = useMemo(() => drawingsOf(C, pix, aud), [C, pix, aud]);
  const [filter, setFilterState] = useState<Filter>(() => FILTERS.find(f => f[0] === localStorage.getItem('mvc2moves.drawings'))?.[0] ?? 'loose');
  const setFilter = (f: Filter) => { setFilterState(f); try { localStorage.setItem('mvc2moves.drawings', f); } catch { /* private mode */ } };
  const [copies, setCopies] = useState(false);
  const cur = pick?.t === 'spr' ? pick : null, d = cur?.d ?? 4;
  const paint = useMemo(() => partPainter(C, pix, line => palFor(C, col, line), i => palHex(C, edits, i)), [C, pix, col, edits]);
  // the full screen list: a dialog, so Escape closes it and the page behind keeps still
  const [full, setFull] = useState(false), box = useRef<HTMLDialogElement>(null), panel = useRef<HTMLDivElement>(null);
  const [size, setSizeState] = useState<number>(() => SIZES.find(s => '' + s[1] === localStorage.getItem('mvc2moves.drawsize'))?.[1] ?? 160);
  const setSize = (n: number) => { setSizeState(n); try { localStorage.setItem('mvc2moves.drawsize', '' + n); } catch { /* private mode */ } };
  const toCur = (el: HTMLElement | null, block: ScrollLogicalPosition) => el?.querySelector('.thumb.on, .thumb.in')?.scrollIntoView({ block });
  useLayoutEffect(() => { const s = box.current?.querySelector('.scroll'); if (s) s.scrollTop = 0; }, [C]);
  useLayoutEffect(() => {
    const d = box.current; if (!full || !d) return;
    // the list takes the focus, not the character box, which would open its menu
    d.querySelector('.scroll')!.setAttribute('autofocus', ''); d.showModal(); toCur(d, 'center');
  }, [full]);
  const closed = () => { setFull(false); toCur(panel.current, 'nearest'); };
  const ok = D.all.filter(x => passes(x, filter)), list = copies ? ok : ok.filter(x => x.copy == null), nCopy = ok.length - ok.filter(x => x.copy == null).length;
  const latest = useRef({ cur, d, onPick }); latest.current = { cur, d, onPick };
  const click = useMemo(() => (no: number, shift: boolean) => {
    const { cur, d, onPick } = latest.current;
    onPick(shift && cur ? { t: 'spr', a: Math.min(cur.a, no), b: Math.max(cur.a, no), d } : { t: 'spr', a: no, b: no, d });
  }, []);
  const last = C.sprites.length - 1, clamp = (n: number) => Math.max(0, Math.min(last, Math.round(n) || 0));
  const [from, setFrom] = useState(''), [to, setTo] = useState('');
  useEffect(() => { setFrom(''); setTo(''); }, [C]);
  useEffect(() => { if (cur) { setFrom('' + cur.a); setTo('' + cur.b); } }, [C, cur?.a, cur?.b]);
  const play = () => { if (from === '') return; const a = clamp(+from), b = to === '' ? a : clamp(+to); onPick({ t: 'spr', a: Math.min(a, b), b: Math.max(a, b), d }); };
  const label = (a: number, b: number) => a === b ? '' + a : a + '–' + b;
  const bar = (more: ReactNode) => <div className="drawbar"><select value={filter} aria-label="Which drawings" onChange={e => setFilter(e.target.value as Filter)}>{FILTERS.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
    {nCopy ? <label><input type="checkbox" checked={copies} onChange={e => setCopies(e.target.checked)} /> Show copies ({nCopy})</label> : null}
    <span className="note">{list.length} drawings</span>{more}</div>;
  return <>
    <h2>Drawings <span className="note keys">← → keys: previous / next</span><Info>Every drawing in the character's file by its number, read straight from the disc. An animation is a list of these with a time for each. Many drawings are in no animation: earlier versions of moves, and moves that were cut. Click one to see it. Hold Shift and click another to play everything between them. Full screen shows the whole list over the window, with bigger pictures.</Info></h2>
    <form className="playrun" onSubmit={e => { e.preventDefault(); play(); }}>
      <label>Play <input type="number" min={0} max={last} value={from} placeholder="from" aria-label="First drawing" onChange={e => setFrom(e.target.value)} /></label>
      <label>to <input type="number" min={0} max={last} value={to} placeholder="to" aria-label="Last drawing" onChange={e => setTo(e.target.value)} /></label>
      <button type="submit">Play</button>
      <label>Game frames each <input type="number" min={1} max={60} value={d} onChange={e => { const n = Math.max(1, Math.min(60, Math.round(+e.target.value) || 1)); if (cur) onPick({ ...cur, d: n }); }} disabled={!cur} /></label>
    </form>
    {!C.leftover ? <p className="note">This sprite data has no leftover frames in it. Run python tools/sprite_dump.py again to add them.</p>
      : D.left.length ? <><h3>Leftover timed frames ({D.left.length})<Info>Frames with a length and a drawing that no animation runs into. They play here with their own timing. The numbers are the lowest and highest drawing in each.</Info></h3>
        {D.left.map(l => <button type="button" data-nav key={l.off} className={pick?.t === 'left' && pick.off === l.off ? 'on' : undefined}
          title={`${l.n} frames, ${l.time}${l.held ? '+' : ''} game frames, at 0x${l.off.toString(16)} in section 5`} onClick={() => onPick({ t: 'left', off: l.off })}>{label(l.a, l.b)}</button>)}</> : null}
    {D.runs.length ? <><h3>Runs no animation shows ({D.runs.length})<Info>Drawings in a row that no animation shows. The file has no timing for them, so each is held for the frames set above. Neighbors are often one move, but a run can hold more than one.</Info></h3>
      {D.runs.map(r => <button type="button" data-nav key={r.a} className={cur && cur.a === r.a && cur.b === r.b ? 'on' : undefined}
        title={`${r.b - r.a + 1} drawings${r.fresh < r.b - r.a + 1 ? `, ${r.b - r.a + 1 - r.fresh} of them copies` : ''}`} onClick={() => onPick({ t: 'spr', a: r.a, b: r.b, d })}>{label(r.a, r.b)}</button>)}</> : null}
    <h3>Every drawing</h3>
    {bar(<button type="button" onClick={() => setFull(true)}>⛶ Full screen</button>)}
    <div ref={panel}><Thumbs key={C.id} C={C} paint={paint} list={list} size={SIZE} cur={cur} onPick={click} /></div>
    {full ? <dialog ref={box} className="drawfull" aria-label="Drawings, full screen" onClose={closed}>
      <header><h2>Drawings</h2>{picker}
        {bar(<><label>Size <select value={size} onChange={e => setSize(+e.target.value)}>{SIZES.map(([n, s]) => <option key={s} value={s}>{n}</option>)}</select></label>
          {cur ? <button type="button" className="on" onClick={() => box.current?.close()}>▶ Play {label(cur.a, cur.b)} in the viewer</button> : null}</>)}
        <button type="button" className="close" onClick={() => box.current?.close()}>✕ Close</button></header>
      <div className="scroll" tabIndex={-1}><Thumbs key={C.id} C={C} paint={paint} list={list} size={size} cur={cur} onPick={click} /></div>
    </dialog> : null}
  </>;
}
