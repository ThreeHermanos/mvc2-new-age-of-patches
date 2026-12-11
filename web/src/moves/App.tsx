/* The move viewer: every character's animations, boxes and frame data, drawn from your own
   disc. The address keeps what is shown: #character/group/entry, or
   #character/seq/key-sequence-variant[-counts] for a sequence. */
import { Fragment, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { SiteNav, siteHref } from '../site';
import { CharPicker } from './CharPicker';
import { Stage } from './Stage';
import {
  BTN, GROUPS, ROWS, animAt, attackFlag, auditClass, auditLists, auditOf, auditTitle, buildAudit, buildMove, dur, entries, fbox,
  hasHit, hitRows, inflate, loadChar, loadShared, moveTitle, names, nearest, normalGrid, normalName, recName, recOf, repeats, seqCounts,
  seqList, seqOk, seqPart, type Aud, type Blk, type CharData, type Move, type Pick,
} from './model';

const MM = siteHref('memory', 'moves');
const Addr = ({ off }: { off: string }) => <a className="addr" href={`${MM}#char+${off}`}>+0x{off}</a>;
type Loaded = { C: CharData; pix: Uint8Array; aud: Aud | null };

/** the stats grid: a label and a value a row, notes across */
const Stats = ({ rows, children, style }: { rows: [string, ReactNode][]; children?: ReactNode; style?: CSSProperties }) =>
  <div className="stats" style={style}>
    {rows.map(([k, v], j) => <Fragment key={j}><span className="k">{k}</span><span className="v">{v}</span></Fragment>)}
    {children}
  </div>;

function MovesPanel({ L, pick, onPick }: { L: Loaded; pick: Pick | null; onPick: (p: Pick) => void }) {
  const { C, aud } = L, g = C.groups;
  const onAnim = (gr: number, ix: number[]) => pick?.t === 'anim' && pick.gr === gr && ix.includes(pick.ix);
  const groupButtons = (gr: number, from = 0) => entries(C, gr, from).map(({ ix, lab }) =>
    <button type="button" data-nav key={ix[0]} className={(auditClass(C, aud, gr, ix[0]) + (onAnim(gr, ix) ? ' on' : '')).trim() || undefined}
      title={(ix.length > 1 ? `Entries ${lab} all play this animation. ` : '') + auditTitle(C, aud, gr, ix[0])}
      onClick={() => onPick({ t: 'anim', gr, ix: ix[0] })}>{lab}</button>);
  const seqRows = (key: string | number) => {
    const rows = seqList(C, key).map((s, n) => {
      const bs = s.variants.map((v, k) => seqOk(C, v)
        ? <button type="button" data-nav key={k} title={repeats(v) ? 'Has a part that repeats' : undefined}
          className={pick?.t === 'seq' && pick.key === String(key) && pick.n === n && pick.k === k ? 'on' : undefined}
          onClick={() => onPick({ t: 'seq', key: String(key), n, k })}>{v.label}{repeats(v) ? ' ↻' : ''}</button> : null).filter(Boolean);
      return bs.length ? <div className="mrow" key={n} title={s.note}><span>{s.name}</span>{bs}</div> : null;
    }).filter(Boolean);
    return rows.length ? <div className="seqs"><b>Sequences</b>{rows}</div> : null;
  };
  const sec = (gr: number, title: string) => {
    const bs = groupButtons(gr);
    return bs.length ? <div key={gr}><h3>{title}</h3>{bs}{seqRows(gr)}</div> : null;
  };
  // the grid plays what the code sets for each button; the other animations of groups 7-12 are listed below it
  const grid = normalGrid(C), inGrid = new Set(Object.values(grid).flatMap(l => l.map(n => animAt(C, n[1], n[2]))));
  const cell = (r: number, pk: number, no: number) => {
    const key = `${r}/${pk}/${no}`, l = grid[key]; if (!l) return <span key={key} />;
    return <span className="ncell" key={key}>{l.map((n, j) => {
      const [st, gr, ix] = n, nm = normalName(key, n, j === 0);
      const alt = j ? (st.startsWith('super jump') ? 'SJ' + st.slice(10).trim() : st) : BTN[pk * 3 + no];
      return <button type="button" data-nav key={j} className={[j ? 'alt' : '', auditClass(C, aud, gr, ix), onAnim(gr, [ix]) ? 'on' : ''].filter(Boolean).join(' ') || undefined}
        title={`${nm}: animation ${gr}/${ix}` + (j === 0 && l.length > 1 ? `; ${l.slice(1).map(m => normalName(key, m, false) + ' plays ' + m[1] + '/' + m[2]).join('; ')}` : '') + '. ' + auditTitle(C, aud, gr, ix)}
        onClick={() => onPick({ t: 'anim', gr, ix })}>{alt}</button>;
    })}</span>;
  };
  const extra = [7, 8, 9, 10, 11, 12].map(gr => {
    const bs = entries(C, gr).filter(e => !inGrid.has(animAt(C, gr, e.ix[0]))).map(({ ix, lab }) =>
      <button type="button" data-nav key={ix[0]} className={(auditClass(C, aud, gr, ix[0]) + (onAnim(gr, ix) ? ' on' : '')).trim() || undefined}
        title={(ix.length > 1 ? `Entries ${lab} all play this animation. ` : '') + auditTitle(C, aud, gr, ix[0])}
        onClick={() => onPick({ t: 'anim', gr, ix: ix[0] })}>{lab}</button>);
    return bs.length ? <div className="mrow" key={gr}><span>{GROUPS[gr]}</span>{bs}</div> : null;
  }).filter(Boolean);
  const auditBtn = ([gr, i]: [number, number]) => <button type="button" key={gr + '/' + i} className={(auditClass(C, aud, gr, i) + (onAnim(gr, [i]) ? ' on' : '')).trim()}
    title={auditTitle(C, aud, gr, i)} onClick={() => onPick({ t: 'anim', gr, ix: i })}>{gr}/{i}</button>;
  const lists = aud ? auditLists(C, aud) : null;

  return <section className="panel moves" id="moves">
    <h2>Moves <span className="note keys">← → keys: previous / next</span></h2>
    <h3>Normals</h3>
    <div className="ngrid">
      <span />{BTN.map(x => <span key={x} style={{ textAlign: 'center' }}>{x}</span>)}
      {ROWS.map((n, r) => <Fragment key={n}>
        <span>{n}</span>
        {[0, 1].map(pk => [0, 1, 2].map(no => cell(r, pk, no)))}
      </Fragment>)}
    </div>
    <p className="note">Each button plays the animation the character's code sets for it. A small arrow button next to one is the same button with the stick held that way (SJ: in a super jump only).</p>
    {extra.length ? <><h3>Other animations in the normals' groups</h3>{extra}</> : null}
    {seqRows('normals')}
    {sec(20, 'Launcher and command normals')}{sec(21, 'Special moves')}{sec(22, 'Hyper combos')}{sec(15, 'Throws')}
    <details open><summary>Every other animation</summary>
      {g.map((list, gr) => [7, 8, 9, 10, 11, 12, 15, 20, 21, 22].includes(gr) || !list?.some(x => x) ? null
        : <div key={gr}><h3>{GROUPS[gr] || 'Group ' + gr}</h3>{groupButtons(gr)}{seqRows(gr)}</div>)}
    </details>
    {!lists ? <><h3>Animation audit</h3><p className="note">anim_audit.js is missing: run python tools/anim_audit.py.</p></>
      : <details className="audit" open={lists.un.length > 0}>
        <summary>Animation audit: {lists.un.length} not played, {lists.mb.length} unclear, of {lists.total}</summary>
        <p className="note">Every place the game's code sets an animation was read from the decompilation: this character's code, its effect objects, the engine code every character shares, and throws that set the victim's animation (with the hold tables in the throwers' data). Animations an animation in use continues into count too, and entries that point at the same animation share its result.</p>
        <div className="key"><span><button type="button" className="unused" tabIndex={-1}>n</button>nothing found that plays it: most likely left over</span><span><button type="button" className="maybe" tabIndex={-1}>n</button>not found, but its group is also set by a number the code works out in a match</span></div>
        {lists.un.length ? <><h3>Not played</h3>{lists.un.map(auditBtn)}</> : <p className="note">Every animation is played by something.</p>}
        {lists.mb.length ? <><h3>Unclear</h3>{lists.mb.map(auditBtn)}</> : null}
        <p className="note">Hover a button to see what plays it, or what the audit could not work out.</p>
      </details>}
  </section>;
}

/** a repeat count: a count the game allows takes at once; anything else snaps to one when you leave the box */
function RepInput({ b, value, onValue }: { b: Blk; value: number; onValue: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const [was, setWas] = useState(value);
  if (was !== value) { setWas(value); setText(String(value)); }
  const commit = () => { const n = nearest(b.counts, Math.round(+text || 0)); setText(String(n)); if (n !== value) onValue(n); };
  return <input type="number" step={1} min={b.counts[0]} max={b.counts[b.counts.length - 1]} value={text}
    onChange={e => { setText(e.target.value); const n = +e.target.value; if (e.target.value !== '' && b.counts.includes(n) && n !== value) onValue(n); }}
    onBlur={commit} onKeyDown={e => { if (e.key === 'Enter') commit(); }} />;
}

/** the controls for a sequence's repeatable parts */
function RepBar({ m, onCounts }: { m: Move; onCounts: (cs: number[]) => void }) {
  const { B, cs } = m.seq!; if (!B.length) return null;
  const name = (b: Blk) => {
    const x = b.x;
    if ('hold' in x) return `${x.hold[0]}/${x.hold[1]} again and again`;
    if ('rep' in x) return x.rep.map(s => (s as number[])[0] + '/' + (s as number[])[1]).join(' → ');
    return x.opts[x.opts.length - 1].map(s => (s as number[])[0] + '/' + (s as number[])[1]).join(' → ') || 'nothing';
  };
  const rng = (c: number[]) => {
    const r: [number, number][] = []; c.forEach(x => { const l = r[r.length - 1]; if (l && l[1] + 1 === x) l[1] = x; else r.push([x, x]); });
    return r.map(([a, b]) => a === b ? '' + a : a + '–' + b).join(', ');
  };
  const why = (b: Blk) => {
    const x = b.x;
    if ('hold' in x) return x.frames ? `while a timer of ${x.frames[0] === x.frames[1] ? x.frames[0] : x.frames[0] + '–' + x.frames[1]} frames runs (the animation is ${b.L} frames; the last play is cut short in the game)${x.frames[0] !== x.frames[1] ? ', pressing buttons adds frames' : ''}`
      : 'for as long as something outside the move code decides (not limited here)';
    return `the game allows ${rng(b.counts)}; ${b.def} without pressing buttons`;
  };
  return <div className="reps"><b>Repeatable parts</b>
    {B.map((b, j) => <label key={j} title={why(b)}>
      <span>{b.kind === 'opts' ? 'Up to ' : ''}{name(b)}</span>
      <RepInput b={b} value={cs[j]} onValue={n => { const c = cs.slice(); c[j] = n; onCounts(c); }} /> {b.kind === 'opts' ? 'animations' : 'times'}
      <span className="note">{why(b)}</span>
    </label>)}
  </div>;
}

export function App() {
  const [index, setIndex] = useState<[number, string][] | null | undefined>(undefined);
  const [charId, setCharId] = useState<number | null>(null);
  const [L, setL] = useState<Loaded | null>(null);
  const [pick, setPick] = useState<Pick | null>(null);
  const [cur, setCur] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState(1);
  const [pal, setPal] = useState(0);
  const [boxes, setBoxes] = useState(true);
  const [rec, setRec] = useState(-1);
  const tick = useRef(0), curRef = useRef(0), first = useRef<string[] | null>(null);
  curRef.current = cur;

  const move = useMemo(() => L && pick ? buildMove(L.C, pick) : null, [L, pick]);
  const choose = (p: Pick, C = L?.C) => { setPick(p); setCur(0); tick.current = 0; setRec(C ? recOf(C, p) : -1); };

  // the data beside the page, then the character in the address (or the first)
  useEffect(() => {
    loadShared().then(() => {
      const idx = window.MVC2_SPRITE_INDEX ?? null; setIndex(idx); if (!idx) return;
      const [hc, ...rest] = location.hash.slice(1).split('/'); first.current = rest;
      setCharId(hc !== undefined && hc !== '' ? +hc : idx[0][0]);
    });
  }, []);
  useEffect(() => {
    if (charId == null) return; let gone = false;
    history.replaceState(history.state, '', '#' + charId);
    (async () => {
      const C = await loadChar(charId); if (!C || gone) return;
      const pix = await inflate(C.pixels); if (gone) return;
      const next: Loaded = { C, pix, aud: buildAudit(C) };
      setL(next); setPal(0);
      const [hg, hi] = first.current ?? []; first.current = null;
      if (hg === 'seq' && hi) {
        const [key, n, k, cs] = hi.split('-'); const p: Pick = { t: 'seq', key, n: +n, k: +k, cs };
        if (seqList(C, key).length && buildMove(C, p)) return choose(p, C);
      }
      const g = +hg, i = +hi;
      const n0 = normalGrid(C)['0/0/0']?.[0];
      choose(hg !== undefined && g >= 0 && i >= 0 && C.groups[g]?.[i] ? { t: 'anim', gr: g, ix: i } : n0 ? { t: 'anim', gr: n0[1], ix: n0[2] } : { t: 'anim', gr: 7, ix: 0 }, C);
    })();
    return () => { gone = true; };
  }, [charId]);
  // the address follows what is shown
  useEffect(() => {
    if (!L || !move || !pick) return;
    history.replaceState(history.state, '', pick.t === 'anim' ? `#${L.C.id}/${pick.gr}/${pick.ix}`
      : `#${L.C.id}/seq/${pick.key}-${pick.n}-${pick.k}${seqCounts(move) ? '-' + seqCounts(move) : ''}`);
  }, [L, move, pick]);

  // playback: a game frame is 1/60 s at 1×
  useEffect(() => {
    if (!move || !playing) return;
    let raf = 0, last = 0;
    const loop = (ts: number) => {
      raf = requestAnimationFrame(loop);
      const step = 1000 / 60 / speed; if (ts - last < step) return; last = ts;
      tick.current++;
      if (tick.current >= dur(move.frames[curRef.current])) { tick.current = 0; const n = (curRef.current + 1) % move.frames.length; curRef.current = n; setCur(n); }
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [move, playing, speed]);
  // ← and → pick the previous or next move in the list (in the order the buttons are shown), unless
  // a box or menu has the keys. The button last moved to is the place, since an animation can
  // have more than one button (Ryu's 20/2 is both Jump MP and a group 20 button).
  const navAt = useRef<HTMLButtonElement | null>(null);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      if ((e.target as HTMLElement).closest?.('input, select, textarea, [contenteditable]')) return;
      const bs = [...document.querySelectorAll<HTMLButtonElement>('#moves button[data-nav]')].filter(b => b.offsetParent);
      if (!bs.length) return;
      let at = navAt.current && navAt.current.classList.contains('on') ? bs.indexOf(navAt.current) : -1;
      if (at < 0) at = bs.findIndex(b => b.classList.contains('on'));
      const n = at < 0 ? 0 : (at + (e.key === 'ArrowRight' ? 1 : -1) + bs.length) % bs.length;
      e.preventDefault(); navAt.current = bs[n]; bs[n].click(); bs[n].scrollIntoView({ block: 'nearest' });
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  const step = (d: number) => { if (!move) return; setPlaying(false); tick.current = 0; setCur((cur + d + move.frames.length) % move.frames.length); };

  if (index === null) return <>
    <SiteNav current="moves" />
    <header><h1>MvC2 move viewer</h1></header>
    <div id="missing" className="panel" style={{ display: 'block' }}>
      <h2>No sprite data yet</h2>
      <p>This page draws the sprites from your own disc. Run these once, from the project folder:</p>
      <pre className="mono">{'python tools/mvc2.py extract\npython tools/sprite_dump.py'}</pre>
      <p className="note">They write <code>docs/sprites/</code>, which stays on your computer (it is in .gitignore). Then reload this page.</p>
    </div>
  </>;

  const C = L?.C, F = move?.frames ?? [];
  const f = move?.frames[cur];
  const part = (k: number) => move?.seq ? seqPart(move, k) : null;
  const curPart = part(cur);
  const a = C && move && !move.seq ? auditOf(C, L!.aud, move.gr!, move.ix!) : null;
  const statRows: [string, ReactNode][] = [];
  if (move) {
    if (move.first >= 0) statRows.push(['Start-up (first active frame)', move.first + 1], ['Active frames', move.lastA - move.first], ['Recovery frames', move.total - move.lastA]);
    else statRows.push(['No attack box in this animation', '—']);
    statRows.push(['Total frames' + (move.held ? ' (has held frames)' : ''), move.total + (move.held ? '+' : '')]);
    statRows.push(['Frames marked no-cancel', move.ranges.length ? move.ranges.map(r => r[0] + '–' + r[1]).join(', ') : 'none']);
    statRows.push(['Animation frames', F.length]);
    if (move.seq) statRows.push(['Animations in the sequence', move.seq.parts.length]);
  }

  return <>
    <SiteNav current="moves" />
    <header>
      <h1>MvC2 move viewer</h1>
      <CharPicker chars={index ?? []} current={charId} onPick={i => { setCharId(i); }} />
      <label>Colours <select value={pal} onChange={e => setPal(+e.target.value)}>
        {(C?.palettes ?? []).map((_, k) => <option key={k} value={k}>{k}</option>)}
      </select></label>
      <label><input type="checkbox" checked={boxes} onChange={e => setBoxes(e.target.checked)} /> Boxes</label>
      <label>Speed <select value={speed} onChange={e => setSpeed(+e.target.value)}>
        <option value="1">1×</option><option value="0.5">½×</option><option value="0.25">¼×</option><option value="0.1">0.1×</option>
      </select></label>
    </header>
    <main id="app">
      {L ? <MovesPanel L={L} pick={pick} onPick={p => choose(p)} /> : <section className="panel moves" id="moves" />}
      <section id="mid">
        <div id="viewer">
          {L && move ? <Stage C={L.C} pix={L.pix} move={move} cur={cur} pal={pal} boxes={boxes} />
            : <div className="stage"><canvas width={640} height={400} /></div>}
          <div className="controls">
            <button type="button" onClick={() => setPlaying(!playing)}>{playing ? 'Pause' : 'Play'}</button>
            <button type="button" onClick={() => step(-1)}>◀ Frame</button>
            <button type="button" onClick={() => step(1)}>Frame ▶</button>
            <button type="button" onClick={() => { tick.current = 0; setCur(0); }}>Restart</button>
            <span className="note">{move && f ? `frame ${cur + 1}/${F.length} · game frame ${move.starts[cur] + 1}–${move.starts[cur] + dur(f)} of ${move.total}`
              + (curPart ? ` · animation ${curPart.g}/${curPart.i}` : '') : ''}</span>
          </div>
          <div className="timeline">
            {C && move ? F.map((fr, k) => {
              const at = attackFlag(fr), hit = hasHit(C, fr);
              const bg = !(at & 0xe0) && !hit ? '#3d3347' : hit ? 'var(--active)' : (move.first < 0 || move.starts[k] < move.first) ? 'var(--start)' : 'var(--rec)';
              const join = move.seq && k && move.seq.parts.some(p => p.at === k), rp = move.seq && part(k)!.blk != null;
              const cls = [(at & 0x20) ? 'ng' : '', join ? 'join' : '', rp ? 'rp' : '', k === cur ? 'cur' : ''].filter(Boolean).join(' ');
              return <div key={k} className={cls || undefined} style={{ flex: dur(fr), background: bg }}
                title={`frame ${k}: ${fr[0]} game frames${move.seq ? ' (' + part(k)!.g + '/' + part(k)!.i + ')' : ''}`}
                onClick={() => { tick.current = 0; setPlaying(false); setCur(k); }} />;
            }) : null}
          </div>
          {move?.seq ? <RepBar m={move} onCounts={cs => { const s = move.seq!; choose({ t: 'seq', key: s.id[0], n: s.id[1], k: s.id[2], cs: cs.join('.') }); }} /> : null}
          <div className="legend"><span><i style={{ background: 'var(--start)' }} />start-up</span><span><i style={{ background: 'var(--active)' }} />hit box out</span><span><i style={{ background: 'var(--rec)' }} />recovery</span><span><i style={{ background: 'var(--ng)' }} />marked no-cancel (underline)</span><span><i style={{ background: '#3d3347' }} />not an attack</span><span><i style={{ background: 'var(--gold)', height: 4, verticalAlign: 3 }} />repeatable part (sequences)</span><span><i style={{ border: '2px solid #f7768e' }} />attack box</span><span><i style={{ border: '2px solid #73daca' }} />body box</span><span><i style={{ border: '2px solid #e0af68' }} />throw box</span></div>
        </div>
      </section>
      <section className="panel" id="side">
        <div id="info">
          <h2>{C && move ? moveTitle(C, move) : 'Move'}</h2>
          <Stats rows={statRows}>
            {a ? <div className="note"><b style={{ color: a.state === 'used' ? 'var(--ink)' : a.state === 'maybe' ? 'var(--gold)' : '#f7768e' }}>
              {a.state === 'used' ? 'Played by' : a.state === 'maybe' ? 'Unclear' : 'Not played'}</b>: {a.state === 'used'
                ? a.hits.map(([h, w], j) => <span key={j}>{j ? '; ' : ''}{h}{w ? <> <span className="mono">{w}</span></> : null}</span>)
                : auditTitle(C!, L!.aud, move!.gr!, move!.ix!)}</div> : null}
            {move?.seq ? <div className="note">{move.seq.s.note}{move.seq.v.note ? <><br />{move.seq.v.note}</> : null}
              <div className="steps">{move.seq.parts.map((p, j) => <span key={j}>{j ? '→ ' : ''}
                <button type="button" className={[p.blk != null ? 'rp' : '', curPart?.at === p.at ? 'cur' : ''].filter(Boolean).join(' ') || undefined}
                  title={`Play only this animation${p.blk != null ? ' (repeatable part, play ' + (p.r! + 1) + ')' : ''}`}
                  onClick={() => choose({ t: 'anim', gr: p.g, ix: p.i })}>{p.g}/{p.i}{p.from ? ' from ' + p.from : ''}</button>{' '}</span>)}</div>
            </div> : null}
          </Stats>
          <h3>Hit data</h3>
          <div className="note">The hit record table is section 8 of the character's data file (<a href={MM + '#datfile'}>layout</a>), which the character struct points to at <Addr off="174" />; the attack in use is <Addr off="1A1" />. Each frame of the animation is copied to <Addr off="140" />.</div>
          <label style={{ display: 'flex', maxWidth: '100%' }}>Hit record <select style={{ minWidth: 0, flex: 1 }} value={rec} onChange={e => setRec(+e.target.value)}>
            <option value={-1}>none</option>
            {C?.records.map((r, k) => /[^0]/.test(r) ? <option key={k} value={k}>0x{k.toString(16).padStart(2, '0')} {recName(C, k)}</option> : null)}
          </select></label>
          {C && rec >= 0 && C.records[rec]
            ? <Stats rows={hitRows(C.records[rec])} style={{ marginTop: 8 }}>
              <div className="note mono" style={{ gridColumn: '1/-1', overflowWrap: 'anywhere' }}>record 0x{rec.toString(16)}: {C.records[rec]}</div>
            </Stats>
            : <div className="stats" style={{ marginTop: 8 }}><div className="note">Pick the move's hit record to see its hit data.</div></div>}
        </div>
        <h2 style={{ marginTop: 16 }}>Frames</h2>
        <div className="scroll"><table><thead><tr><th>#</th><th>Game frames <Addr off="142" /></th><th>Sprite <Addr off="144" /></th><th>Phase <Addr off="14A" /></th><th>Boxes <Addr off="1C0" /></th></tr></thead>
          <tbody>{C ? F.map((fr, k) => {
            const at = attackFlag(fr), b = fbox(C, fr), p = part(k);
            return <tr key={k}>
              <td>{k}{p ? <><br /><span className="note">{p.g}/{p.i}</span></> : null}</td>
              <td>{fr[0] === 255 ? 'held' : fr[0]}</td>
              <td className="mono">{fr[1] & 0x8000 ? 'set ' + (fr[1] & 0x7fff) : fr[1]}</td>
              <td>{hasHit(C, fr) ? 'hit ' : at & 0x80 ? 'attack ' : ''}{at & 0x40 ? 'recovery ' : ''}{at & 0x20 ? 'no cancel' : ''}</td>
              <td className="mono">{(b[0] & 0x1fff) ? 'atk ' + (b[0] & 0x1fff) + ' ' : ''}{b.slice(2, 6).filter(x => x & 0x1fff).map(x => x & 0x1fff).join(' ')}</td>
            </tr>;
          }) : null}</tbody></table></div>
        <h3>Names from the decompilation</h3>
        <div className="note">Special move numbers (pl_sp_type) and this character's own hit records. Group 21 and 22 animations are numbered by the data; a move's number and its animation's are often, not always, the same.</div>
        <div className="scroll"><table><tbody><tr><th>#</th><th>Special move</th></tr>
          {C ? Object.entries(names(C).sp).map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>) : null}
        </tbody></table></div>
        <h3>How the numbers are read</h3>
        <div className="note">Frame data is read from the animation itself: start-up is the first frame with an attack box out, active the frames with one, recovery the rest to the animation's end. Moves the program steers (loops, holds, landings, projectiles, which are their own objects) can run differently in a match. Chain and special cancels are decided by the game's code, not by the animation, so only frames the data marks no-cancel are shown. Hit data is the 28-byte record (section 8); normals use records 0–17, and the game's code picks the record for other moves, so choose it from the list. Field names from <a href="https://github.com/gibletto/mvc2-naomi-dc">mvc2-naomi-dc</a>; sprite format first worked out by <a href="https://github.com/t3chnicallyinclined/mvc2-skin-studio">mvc2-skin-studio</a>.</div>
      </section>
    </main>
  </>;
}

