/* The wake-up explorer: Ryu gets up, Magneto has set up his option to land on Ryu's first free
   frame. Every pair of options is worked out by engine.ts from the game's rules and the frame
   data (frames.ts), and played on the Duel canvas with the disc's sprites when they are there.
   The pickers at the top choose any other two characters: Pairs.tsx works those out. */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Duel } from './Duel';
import { ATTACKS, DEFENCES, resolve, sceneOf, type Outcome } from './engine';

/** the matrix's column groups: Magneto's options, then his mistakes */
const FIRST_BAD = ATTACKS.findIndex(a => a.bad);
const GROUPS: [boolean, number][] = [[false, FIRST_BAD], [true, ATTACKS.length - FIRST_BAD]];
import { fallbackMoves, loadAll, type Loaded } from './frames';
import { CharPick, MAGNETO_ID, PairExplorer, RYU_ID } from './Pairs';
import { PairTabs } from './OwnExplorer';
import { SecondOverlay, secondSceneOf, secondState, subVerdict, useSecondData } from './SecondStep';

const SIDE = { R: 'Ryu', M: 'Magneto', N: 'Even' } as const;

export function Explorer() {
  const [L, setL] = useState<Loaded | null>(null);
  const [failed, setFailed] = useState(false);
  const [tr, setTr] = useState(() => localStorage.getItem('mvc2.design.tr') === '1');
  // Ryu calls Captain Commando as he gets up, whatever else he does
  const [call, setCall] = useState(() => localStorage.getItem('mvc2.design.call') === '1');
  const [pick, setPick] = useState<[number, number]>([0, 0]);
  // a blocked light's second step, open over the matrix
  const D2 = useSecondData();
  const [open, setOpen] = useState(false);
  // the sub-cell picked in it, played in the panel's scene
  const [pick2, setPick2] = useState<[string, string] | null>(null);
  const mxRef = useRef<HTMLDivElement>(null);
  const [pair, setPair] = useState<[number, number]>(() => {
    const m = /^(\d+),(\d+)$/.exec(localStorage.getItem('mvc2.design.pair') ?? '');
    return m ? [+m[1], +m[2]] : [MAGNETO_ID, RYU_ID];
  });
  useEffect(() => { localStorage.setItem('mvc2.design.pair', pair.join(',')); }, [pair]);
  const classic = pair[0] === MAGNETO_ID && pair[1] === RYU_ID;
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => { loadAll().then(setL, () => setFailed(true)); }, []);
  useEffect(() => { localStorage.setItem('mvc2.design.tr', tr ? '1' : '0'); }, [tr]);
  useEffect(() => { localStorage.setItem('mvc2.design.call', call ? '1' : '0'); }, [call]);
  const F = L?.moves ?? fallbackMoves();
  const grid = useMemo(() => DEFENCES.map(d => ATTACKS.map(a => ({ on: resolve(a, d, { tr: true, F, call }), off: resolve(a, d, { tr: false, F, call }) }))), [F, call]);
  /** the cell's second step, where one was measured */
  const stOf = (k: number, r: number) => { const st = secondState(ATTACKS[k].id, DEFENCES[r].id, call); return st && D2?.states[st] ? st : null; };
  const [di, ai] = pick, cell = grid[di][ai], out: Outcome = tr ? cell.on : cell.off;
  const sub = (r: number, k: number) => { const st = stOf(k, r); return st && D2 ? subVerdict(D2, st) : null; };
  const st2 = stOf(ai, di), sv = sub(di, ai);
  const choose = (r: number, k: number) => { setPick([r, k]); setOpen(!!stOf(k, r)); };
  const close = useCallback(() => { setOpen(false); setPick2(null); }, []);
  useEffect(() => { setPick2(null); }, [ai, di, pair, call]);
  useEffect(() => { setOpen(false); }, [call]);
  // closing puts the focus back on the cell that opened it
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !open) mxRef.current?.querySelector<HTMLElement>('td.sel')?.focus();
    wasOpen.current = open;
  }, [open]);
  useEffect(() => { setOpen(false); }, [pair]);
  const sides = L && Object.keys(L.chars).length >= 2;
  const scene1 = useMemo(() => sides ? sceneOf(ATTACKS[ai], DEFENCES[di], out, L!) : null, [sides, ai, di, out, L]);
  const scene2 = useMemo(() => pick2 && D2 && st2 ? secondSceneOf(D2, st2, pick2[0], pick2[1], L) : null, [pick2, D2, st2, L]);
  const scene = scene2 ?? scene1;
  // play the scene on a loop, at the game's 60 frames a second
  const raf = useRef(0);
  useEffect(() => { setT(0); setPlaying(true); }, [ai, di, tr, call, pick2]);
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
  grid.forEach((row, r) => row.forEach((c, k) => counts[(sub(r, k) ?? (tr ? c.on : c.off)).side]++));

  return <div className="explorer">
    <div className="ex-top">
      <button type="button" className={'toggle' + (tr ? ' on' : '')} aria-pressed={tr} onClick={() => setTr(x => !x)}>
        <span className="knob" aria-hidden="true" /> True Reversals {tr ? 'on' : 'off'}
      </button>
      <span className="sub">{tr
        ? 'A special or hyper pressed in the last 10 frames of the get-up comes out on the first free frame (tools/true_reversal.py).'
        : 'The original game: a special pressed while the character gets up is refused, so it has to be pressed on exactly the first free frame.'}</span>
    </div>
    {classic && <div className="ex-top">
      <button type="button" className={'toggle' + (call ? ' on' : '')} aria-pressed={call} onClick={() => setCall(x => !x)}>
        <span className="knob" aria-hidden="true" /> Ryu calls Captain Commando {call ? 'on' : 'off'}
      </button>
      <span className="sub">{call
        ? 'Every row also presses the assist button in the get-up: Captain Commando (Captain Corridor, β) jumps in on frame 1 and lands on 23. If Ryu is hit or thrown by then he leaves; otherwise the Corridor reaches Magneto on frame 37. Every cell is measured in the game.'
        : 'Ryu calls no assist.'}</span>
    </div>}
    <CharPick att={pair[0]} def={pair[1]} set={(a, d) => setPair([a, d])} />
    {classic ? <>
    <p className="lead">Ryu has been knocked down. Magneto times each option so that it lands on <b>Ryu's first free frame</b> (a
      meaty), or waits to see what Ryu does. Pick a cell: the row is Ryu's choice, the column Magneto's. Green means Ryu comes
      out ahead, red Magneto, amber neither. A cell marked <i>TR</i> changes with the True Reversals switch. The columns are
      Magneto's own options: most characters have no air dash, so no tri-jump and no cross-up, and some have options he lacks (an
      instant overhead, a standing overhead). Pick two other characters above to see theirs. The last columns, apart on the
      right, are <b>bad options</b>: Magneto's mistakes (a meaty that comes late, or a throw pressed before Ryu can be
      thrown), to show what Ryu gets when the setup is off. A cell with a <span className="two-mark">2</span> in its corner is a
      light Ryu blocks: both choose again, and the cell shows how that <b>second step</b> comes out (a light that hits is decided
      there, its chain combos). Pick it to open the second step over the matrix.</p>
    <p className="lacks">No column for the <b>empty tri-jump</b> (a super jump, an air dash down-forward and a low as he lands):
      it can't land in time. The air dash comes out 10 frames into the super jump at the earliest and lasts 23 frames, ending 16
      dots (34 units) up, and he then falls for 10 frames: from a super jump on his first free frame after the slam, Magneto lands on
      Ryu's frame 19 at the earliest (measured). A low from there is a late low, not a wake-up setup.</p>
    <div className="legend"><span className="R">Ryu ahead: {counts.R}</span><span className="M">Magneto ahead: {counts.M}</span><span className="N">Even, or it depends: {counts.N}</span></div>
    <div className="ex-main">
      <div className="mx-area">
      <div className="matrix" ref={mxRef} inert={open && !!D2 && !!st2}>
        <table className="mx">
          <thead><tr className="grp"><th />{GROUPS.map(([bad, n]) => <th key={String(bad)} colSpan={n} className={bad ? 'bad' : ''}>
            {bad ? 'Bad options: late or mistimed' : 'Magneto\'s options'}</th>)}</tr>
          <tr><th>Ryu ↓ / Magneto →</th>{ATTACKS.map((a, k) => <th key={a.id} className={(k === ai ? 'sel' : '') + (a.bad ? ' bad' : '') + (k === FIRST_BAD ? ' gap' : '')} title={a.desc}>
            <button type="button" onClick={() => setPick([di, k])}>{a.short}</button></th>)}</tr></thead>
          <tbody>{DEFENCES.map((d, r) => <tr key={d.id}>
            <th className={r === di ? 'sel' : ''} title={d.desc}><button type="button" onClick={() => setPick([r, ai])}>{d.short}</button></th>
            {ATTACKS.map((a, k) => {
              const c = grid[r][k], o = tr ? c.on : c.off, chg = c.on.side !== c.off.side, s2 = sub(r, k);
              const say = s2 ? `${o.title} Second step, after the block: ${s2.text} Pick to open it.` : o.title;
              return <td key={a.id} className={(s2 ? s2.side + ' two' : o.side) + (r === di && k === ai ? ' sel' : '') + (k === FIRST_BAD ? ' gap' : '')} onClick={() => choose(r, k)}
                title={`${d.name} vs ${a.name}: ${say}`} aria-label={`${d.name} against ${a.name}: ${say}`} role="button" tabIndex={0}
                aria-haspopup={s2 ? 'dialog' : undefined}
                onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(r, k); } }}>
                {s2 ? <><span className="st2">{s2.head}</span><span className="tail2">{s2.tail}</span></> : o.short}{chg && <span className="chg">TR</span>}</td>;
            })}
          </tr>)}</tbody>
        </table>
        <div className="picked">
          <div className="o"><span className="who">Magneto</span><b>{ATTACKS[ai].name}</b>{ATTACKS[ai].desc}</div>
          <div className="o"><span className="who">Ryu</span><b>{DEFENCES[di].name}</b>{DEFENCES[di].desc}</div>
        </div>
        <p className="sub">Hover a column or row heading for that option's description; pick one to read it here.</p>
      </div>
      {open && D2 && st2 && <SecondOverlay D={D2} st={st2} title={`${DEFENCES[di].name} against ${ATTACKS[ai].name}`} onClose={close} pick={pick2} setPick={setPick2} />}
      </div>
      <div className="panel">
        <h3>{DEFENCES[di].name} <span className="sub">against</span> {ATTACKS[ai].name}</h3>
        {st2 && <div className="step-of">Step 1, the light</div>}
        <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${SIDE[out.side]}: ${out.title}`}</div>
        {st2 && sv && <>
          <div className="step-of">Step 2, after the block (the cell's colour)</div>
          <div className={'verdict ' + sv.side}>{sv.text}</div>
          <button type="button" className="open2" onClick={() => setOpen(true)} aria-haspopup="dialog">Open the second step over the matrix</button>
        </>}
        {scene2 && D2 && pick2 && <div className="step-of">Playing step 2: {D2.ryu[pick2[1]]} against {D2.mag[pick2[0]].name}
          {' '}<button type="button" className="open2" onClick={() => setPick2(null)}>Back to step 1</button></div>}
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
    </> : <PairTabs att={pair[0]} def={pair[1]} tr={tr} Shared={p => <PairExplorer {...p} />} />}
  </div>;
}
