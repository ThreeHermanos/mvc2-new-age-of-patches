/* The wake-up explorer's scene player: the Duel canvas, a caption strip of a fixed height for the
   scene's messages (so nothing below it moves while it plays), and the frame timeline as its
   track. The timeline's rows (engine.ts: each fighter's start-up, active, recovery, guarding,
   airborne and invincible frames) and the playhead share one frame scale, the scene's: click or
   drag on it to seek, or focus it and use the arrow keys. Frames are counted from the defender's
   first free frame (frame 1). */
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react';
import { Duel, type Scene } from './Duel';
import type { Row } from './engine';

const LEGEND: [string, string][] = [['su', 'start-up'], ['ac', 'active'], ['re', 'recovery'], ['iv', 'invincible'], ['gu', 'guarding'], ['ai', 'airborne']];
/** frames the last frame is held before the loop starts again (a scene stopped on its first decision holds longer: decided.ts) */
const HOLD = 30;

/** the scene played on a loop at the game's 60 frames a second, whole: a later step's scene
 *  (second.ts secondScene, secondsim.ts sceneFrom) plays its first level too, from frame 0, whenever the scene changes and
 *  on every loop */
function usePlayback(scene: Scene & { start?: number; hold?: number }) {
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => { setT(0); setPlaying(true); }, [scene]);
  useEffect(() => {
    if (!playing) return;
    let raf = 0, last = performance.now(), acc = 0;
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      acc += now - last; last = now;
      const n = Math.floor(acc / (1000 / 60)); if (!n) return; acc -= n * 1000 / 60;
      setT(x => x + n < scene.total + (scene.hold ?? HOLD) ? x + n : 0);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [scene, playing]);
  return { t, setT, playing, setPlaying };
}

/** stage: shown in place of the canvas (when the sprites aren't beside the page: the caption and
 *  the timeline still play); note: a line after the timeline's colour key */
export function Player({ scene, rows, who = 'the defender', stage, note }: {
  scene: Scene & { free: number }; rows?: Row[]; who?: string; stage?: ReactNode; note?: ReactNode;
}) {
  const { t, setT, playing, setPlaying } = usePlayback(scene);
  const N = scene.total, lo = 1 - scene.free, hi = N - scene.free;      // the scene's frames, counted from frame 1
  const now = Math.min(t, N - 1), f = now + lo;
  const x = (fr: number) => `${(fr - lo) / N * 100}%`;
  // the newest of the scene's messages showing at this frame (an older one is a scrub back)
  const msg = (scene.labels ?? []).filter(l => now >= l.at && now < l.at + l.n).reduce<{ at: number; text: string } | null>((m, l) => !m || l.at >= m.at ? l : m, null);
  const track = useRef<HTMLDivElement>(null), drag = useRef(false);
  const seek = (cx: number) => {
    const r = track.current?.getBoundingClientRect(); if (!r) return;
    setPlaying(false);
    setT(Math.max(0, Math.min(N - 1, Math.floor((cx - r.left) / r.width * N))));
  };
  const down = (e: PointerEvent<HTMLDivElement>) => {
    const r = track.current?.getBoundingClientRect();
    if (e.button || !r || e.clientX < r.left - 6) return;          // the row names don't seek
    drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); seek(e.clientX);
  };
  const move = (e: PointerEvent<HTMLDivElement>) => { if (drag.current) seek(e.clientX); };
  const up = () => { drag.current = false; };
  const step = (d: number) => { setPlaying(false); setT(x => Math.max(0, Math.min(N - 1, Math.min(x, N - 1) + d))); };
  const key = (e: KeyboardEvent<HTMLDivElement>) => {
    const d = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: -1, ArrowUp: 1, PageDown: -10, PageUp: 10 }[e.key];
    if (d) { e.preventDefault(); step(d); }
    else if (e.key === 'Home') { e.preventDefault(); step(-N); }
    else if (e.key === 'End') { e.preventDefault(); step(N); }
    else if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); setPlaying(p => !p); }
  };
  const ticks: number[] = [];
  for (let k = Math.ceil(lo / 10) * 10; k <= hi; k += 10) ticks.push(k);
  const clip = (a: number, b: number) => [Math.max(lo, a), Math.min(hi + 1, b)];
  const fmt = (n: number) => (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n);

  return <div className="player">
    {stage ?? <Duel scene={scene} t={now} />}
    <div className="cap" aria-live="off">{msg?.text}</div>
    <div className="play">
      <button type="button" onClick={() => setPlaying(p => !p)} aria-label={playing ? 'Pause' : 'Play'} title={playing ? 'Pause' : 'Play'}>{playing ? '❚❚' : '▶'}</button>
      <button type="button" onClick={() => step(-1)} aria-label="Back one frame" title="Back one frame">‹</button>
      <button type="button" onClick={() => step(1)} aria-label="Forward one frame" title="Forward one frame">›</button>
      <span className="fno">frame <b>{fmt(f)}</b></span>
      <span className="sub hint">Drag on the timeline to seek</span>
    </div>
    <div className="tl" role="slider" tabIndex={0} aria-label="Frame" aria-valuemin={lo} aria-valuemax={hi} aria-valuenow={f}
      aria-valuetext={`frame ${f}`} onKeyDown={key} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
      {(rows ?? []).map((r, k) => <div className="row" key={k}><span title={r.label}>{r.label}</span>
        <div className="bar">{r.spans.map((s, j) => { const [a, b] = clip(s.a, s.b); return b > a
          ? <i key={j} className={s.k} style={{ left: x(a), width: `max(1px, ${(b - a) / N * 100}%)` }} title={s.t} /> : null; })}</div></div>)}
      <div className="row axis"><span>frame</span>
        <div className="bar">
          {ticks.map(k => <span key={k} className={'tick' + (k % 20 ? ' minor' : '')} style={{ left: x(k) }}>{k % 20 ? '' : k ? fmt(k) : ''}</span>)}
          <span className="tick one" style={{ left: x(1) }}>1</span>
          {scene.sparks.map((s, k) => <i key={k} className={'spark ' + s.kind} style={{ left: x(s.at + lo) }} title={s.kind} />)}
        </div></div>
      <div className="tl-hit" ref={track} aria-hidden="true">
        <b className="one" style={{ left: x(1) }} title={`frame 1: ${who}'s first free frame`} />
        <b className="head" style={{ left: `calc(${x(f)} + ${50 / N}%)` }} />
      </div>
    </div>
    <div className="legend tl-key">{rows && rows.length > 0 && LEGEND.map(([k, n]) => <span key={k} className={'k-' + k}>{n}</span>)}
      <em>frame 1: {who}'s first free frame{note ? <>; {note}</> : null}</em></div>
  </div>;
}
