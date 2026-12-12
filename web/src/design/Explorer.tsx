/* The wake-up explorer: Ryu gets up, Magneto has set up his option to land on Ryu's first free
   frame. Every pair of options is worked out by engine.ts from the game's rules and the frame
   data (frames.ts), and played on the Duel canvas with the disc's sprites when they are there. */
import { useEffect, useMemo, useRef, useState } from 'react';
import { Duel } from './Duel';
import { ATTACKS, DEFENCES, resolve, sceneOf, type Outcome } from './engine';
import { fallbackMoves, loadAll, type Loaded } from './frames';

const SIDE = { R: 'Ryu', M: 'Magneto', N: 'Even' } as const;

export function Explorer() {
  const [L, setL] = useState<Loaded | null>(null);
  const [failed, setFailed] = useState(false);
  const [tr, setTr] = useState(() => localStorage.getItem('mvc2.design.tr') === '1');
  const [pick, setPick] = useState<[number, number]>([0, 0]);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => { loadAll().then(setL, () => setFailed(true)); }, []);
  useEffect(() => { localStorage.setItem('mvc2.design.tr', tr ? '1' : '0'); }, [tr]);
  const F = L?.moves ?? fallbackMoves();
  const grid = useMemo(() => DEFENCES.map(d => ATTACKS.map(a => ({ on: resolve(a, d, { tr: true, F }), off: resolve(a, d, { tr: false, F }) }))), [F]);
  const [di, ai] = pick, cell = grid[di][ai], out: Outcome = tr ? cell.on : cell.off;
  const sides = L && Object.keys(L.chars).length >= 2;
  const scene = useMemo(() => sides ? sceneOf(ATTACKS[ai], DEFENCES[di], out, L!) : null, [sides, ai, di, out, L]);
  // play the scene on a loop, at the game's 60 frames a second
  const raf = useRef(0);
  useEffect(() => { setT(0); }, [ai, di, tr]);
  useEffect(() => {
    if (!scene || !playing) return;
    let last = performance.now(), acc = 0;
    const loop = (now: number) => {
      raf.current = requestAnimationFrame(loop);
      acc += now - last; last = now;
      const n = Math.floor(acc / (1000 / 60)); if (!n) return; acc -= n * 1000 / 60;
      setT(x => (x + n) % (scene.total + 30));
    };
    raf.current = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf.current);
  }, [scene, playing]);
  const counts = { R: 0, M: 0, N: 0 };
  grid.forEach(r => r.forEach(c => counts[(tr ? c.on : c.off).side]++));

  return <div className="explorer">
    <div className="ex-top">
      <button type="button" className={'toggle' + (tr ? ' on' : '')} aria-pressed={tr} onClick={() => setTr(x => !x)}>
        <span className="knob" aria-hidden="true" /> True Reversals {tr ? 'on' : 'off'}
      </button>
      <span className="sub">{tr
        ? 'A special or hyper pressed in the last 10 frames of the get-up comes out on the first free frame (tools/true_reversal.py).'
        : 'The original game: a special pressed while Ryu gets up is refused, so it has to be pressed on exactly his first free frame.'}</span>
    </div>
    <p className="lead">Ryu has been knocked down. Magneto times each option so that it lands on <b>Ryu's first free frame</b> (a
      meaty), or waits to see what Ryu does. Pick a cell: the row is Ryu's choice, the column Magneto's. Green means Ryu comes
      out ahead, red Magneto, amber neither. A cell marked <i>TR</i> changes with the True Reversals switch.</p>
    <div className="legend"><span className="R">Ryu ahead: {counts.R}</span><span className="M">Magneto ahead: {counts.M}</span><span className="N">Even, or it depends: {counts.N}</span></div>
    <div className="ex-main">
      <div className="matrix">
        <table className="mx">
          <thead><tr><th>Ryu ↓ / Magneto →</th>{ATTACKS.map((a, k) => <th key={a.id} className={k === ai ? 'sel' : ''} title={a.desc}>
            <button type="button" onClick={() => setPick([di, k])}>{a.short}</button></th>)}</tr></thead>
          <tbody>{DEFENCES.map((d, r) => <tr key={d.id}>
            <th className={r === di ? 'sel' : ''} title={d.desc}><button type="button" onClick={() => setPick([r, ai])}>{d.short}</button></th>
            {ATTACKS.map((a, k) => {
              const c = grid[r][k], o = tr ? c.on : c.off, chg = c.on.side !== c.off.side;
              return <td key={a.id} className={o.side + (r === di && k === ai ? ' sel' : '')} onClick={() => setPick([r, k])}
                title={`${d.name} vs ${a.name}: ${o.title}`} aria-label={`${d.name} against ${a.name}: ${o.title}`} role="button" tabIndex={0}
                onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPick([r, k]); } }}>
                {o.short}{chg && <span className="chg">TR</span>}</td>;
            })}
          </tr>)}</tbody>
        </table>
        <h3>Magneto's options</h3>
        <div className="opts">{ATTACKS.map((a, k) => <div className="o" key={a.id} style={k === ai ? { borderColor: 'var(--gold)' } : undefined}><b>{a.name}</b>{a.desc}</div>)}</div>
        <h3>Ryu's options</h3>
        <div className="opts">{DEFENCES.map((d, k) => <div className="o" key={d.id} style={k === di ? { borderColor: 'var(--gold)' } : undefined}><b>{d.name}</b>{d.desc}</div>)}</div>
      </div>
      <div className="panel">
        <h3>{DEFENCES[di].name} <span className="sub">against</span> {ATTACKS[ai].name}</h3>
        <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${SIDE[out.side]}: ${out.title}`}</div>
        {scene ? <>
          <Duel scene={scene} t={Math.min(t, scene.total - 1)} />
          <div className="play">
            <button type="button" onClick={() => setPlaying(p => !p)} aria-label={playing ? 'Pause' : 'Play'}>{playing ? '❚❚' : '▶'}</button>
            <input type="range" min={0} max={scene.total - 1} value={Math.min(t, scene.total - 1)} aria-label="Frame"
              onChange={e => { setPlaying(false); setT(+e.target.value); }} />
            <span>frame {Math.min(t, scene.total - 1) - scene.free + 1 > 0 ? '+' : ''}{Math.min(t, scene.total - 1) - scene.free + 1}</span>
          </div>
          {scene.labels?.filter(l => t >= l.at && t < l.at + l.n).map((l, k) => <div key={k} className="sub">{l.text}</div>)}
        </> : <div className="nodata">{failed || (L && !sides)
          ? <>The sprites are not beside this page, so the scene isn't drawn. They are the game's art, made on your computer from your own disc:
            run <code>python tools/sprite_dump.py</code> and open <code>docs/design.html</code> from the repo. The outcomes and frame data below work without them.</>
          : 'Loading the sprites…'}</div>}
        <ul className="why">{out.why.map((w, k) => <li key={k}>{w}</li>)}</ul>
        {out.rows.length > 0 && <div className="frames">Frames from Ryu's first free frame (frame 1){L?.fromDisc ? ', read from the disc' : ', as the disc gives them'}:
          <div className="tl">{out.rows.map((r, k) => <div className="row" key={k}><span>{r.label}</span>
            <div className="bar">{r.spans.map((s, j) => <i key={j} className={s.k} style={{ left: `${(s.a + 10) / 70 * 100}%`, width: `${Math.max(0.6, (s.b - s.a) / 70 * 100)}%` }} title={s.t} />)}
              <b style={{ left: `${10 / 70 * 100}%` }} title="Ryu's first free frame" /></div></div>)}</div>
          <div className="legend"><span style={{ color: '#6b7a99' }}>■ start-up</span><span style={{ color: '#f7768e' }}>■ active</span><span style={{ color: '#7aa2f7' }}>■ recovery</span><span style={{ color: '#7dcfff' }}>■ invincible</span><span style={{ color: '#9ece6a' }}>■ guarding</span><span style={{ color: '#e0af68' }}>■ airborne</span></div>
        </div>}
      </div>
    </div>
  </div>;
}
