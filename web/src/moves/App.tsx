/* The move viewer: every character's animations, boxes and frame data, drawn from your own
   disc. The address keeps what is shown: #character/group/entry, or
   #character/seq/key-sequence-variant[-counts] for a sequence. */
import { Fragment, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { SiteTitle, siteHref } from '../site';
import { CharPicker } from './CharPicker';
import { Stage } from './Stage';
import { NormalsGrid } from './Normals';
import { MoveListPanel } from './MoveList';
import { DrawingsPanel } from './DrawingsPanel';
import { drawingsOf } from './drawings';
import { Colours, StatusSelect } from './Colours';
import { Info, Tabs, useTab } from './Info';
import { CreditList } from '../credits';
import {
  GROUPS, animAt, attackFlag, auditClass, auditLists, auditOf, auditTitle, buildAudit, buildMove, dur, entries, fbox,
  animGroups, hasHit, hitRows, inflate, loadChar, loadShared, moveList, moveTitle, names, nearest, normalGrid, recName, movesRecs, repeats, seqCounts,
  seqList, seqOk, seqPart, usedOf, usedOfItem, USED_KINDS, dupOf, dupsOfAll, linesOf, COLOURS, palInfo, effectNames, effectsOf, type Aud, type Blk, type CharData, type Col, type Edits, type FxKind, type Move, type Pick, type RecUse,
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

/** the hit data of the records a move uses: one record as a list, several side by side */
function HitData({ C, recs: all }: { C: CharData; recs: RecUse[] }) {
  const hex = (r: number) => '0x' + r.toString(16).padStart(2, '0');
  const recs = all.filter(([r]) => /[^0]/.test(C.records[r])), empty = all.filter(x => !recs.includes(x));
  if (!recs.length) return <div className="stats"><div className="note">{empty.length
    ? <>The code sets {empty.map(([r]) => hex(r)).join(', ')}, which {empty.length > 1 ? 'are' : 'is'} all zeros in the data file.</>
    : 'No hit record was found in the code for this animation.'}</div></div>;
  const rows = recs.map(([r]) => hitRows(C.records[r]));
  if (recs.length === 1) {
    const [r, cs] = recs[0], nm = recName(C, r);
    return <Stats rows={rows[0]}>
      <div className="note" style={{ gridColumn: '1/-1' }}><b>Record {hex(r)}</b> {nm}{cs && cs !== nm ? <> · {cs}</> : null}
        <div className="mono" style={{ overflowWrap: 'anywhere' }}>{C.records[r]}</div></div>
    </Stats>;
  }
  return <div className="scroll"><table className="hits">
    <thead><tr><th />{recs.map(([r, cs]) => <th key={r} title={`${recName(C, r)}: ${C.records[r]}`}>{hex(r)}{cs ? <div className="cs">{cs}</div> : null}</th>)}</tr></thead>
    <tbody>{rows[0].map(([k], j) => <tr key={j}><td>{String(k).replace(/ \(.*\)$/, '')}</td>{rows.map((rw, c) => <td key={c}>{rw[j][1]}</td>)}</tr>)}</tbody>
  </table></div>;
}

function AnimPanel({ L, pick, onPick, raw }: { L: Loaded; pick: Pick | null; onPick: (p: Pick) => void; raw: boolean }) {
  const { C, aud } = L, g = C.groups, fxn = effectNames(C);
  const [kind, setKind] = useState('');
  // the duplicates (an unplayed animation with the same pictures as another) are hidden unless asked for
  const [showDup, setShowDupState] = useState(() => localStorage.getItem('mvc2moves.dups') === '1');
  const setShowDup = (on: boolean) => { setShowDupState(on); try { localStorage.setItem('mvc2moves.dups', on ? '1' : '0'); } catch { /* private mode */ } };
  const isDup = (gr: number, i: number) => !!dupOf(C, gr, i);
  const dupTitle = (gr: number, i: number) => { const d = dupOf(C, gr, i); return d ? `Duplicate of ${d[0]}/${d[1]}: the same pictures. ` : ''; };
  const dupBtns = (anims: [number, number][]) => { const d = dupsOfAll(C, anims); return d.length ? <span className="mlvars mlused" title="Animations no code plays that show the same pictures">
    <span className="note">Duplicates:</span>{d.map(([a, b]) => <button type="button" data-nav key={a + '/' + b} className={'dup' + (onAnim(a, [b]) ? ' on' : '')}
      title={`${a}/${b}: never played, the same pictures`} onClick={() => onPick({ t: 'anim', gr: a, ix: b })}>{a}/{b}</button>)}</span> : null; };
  const fxTitle = (gr: number, i: number) => { const n = fxn.get(animAt(C, gr, i)); return n ? `Effect of ${n.join(', ')}. ` : ''; };
  const onAnim = (gr: number, ix: number[]) => pick?.t === 'anim' && pick.gr === gr && ix.includes(pick.ix);
  const groupButtons = (gr: number, from = 0) => entries(C, gr, from).map(({ ix, lab }) =>
    <button type="button" data-nav key={ix[0]} className={(auditClass(C, aud, gr, ix[0]) + (onAnim(gr, ix) ? ' on' : '')).trim() || undefined}
      title={(ix.length > 1 ? `Entries ${lab} all play this animation. ` : '') + fxTitle(gr, ix[0]) + auditTitle(C, aud, gr, ix[0])}
      onClick={() => onPick({ t: 'anim', gr, ix: ix[0] })}>{lab}{fxn.has(animAt(C, gr, ix[0])) ? <sup>✦</sup> : null}</button>);
  // each animation of the character's that spawns effects, by move: played with them
  const withFx = (() => {
    const rows = new Map<string, { name: string; b: [number, number, string][] }>(), seen = new Set<number>();
    effectsOf(C).filter(e => !e.engine && e.anims.length).forEach(e => (e.at?.anim ? [e.at.anim] : e.player).forEach(([gr, i]) => {
      const p = animAt(C, gr, i); if (!p || seen.has(p)) return; seen.add(p);
      const r = rows.get(e.move) || { name: e.name, b: [] }; r.b.push([gr, i, e.when || gr + '/' + i]); rows.set(e.move, r);
    }));
    return [...rows.values()];
  })();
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
  const grid = normalGrid(C), inGrid = new Set(Object.values(grid).flatMap(l => l.map(n => animAt(C, n[1], n[2]))));
  const extra = [7, 8, 9, 10, 11, 12].map(gr => {
    const bs = entries(C, gr).filter(e => !inGrid.has(animAt(C, gr, e.ix[0]))).map(({ ix, lab }) =>
      <button type="button" data-nav key={ix[0]} className={(auditClass(C, aud, gr, ix[0]) + (onAnim(gr, ix) ? ' on' : '')).trim() || undefined}
        title={(ix.length > 1 ? `Entries ${lab} all play this animation. ` : '') + auditTitle(C, aud, gr, ix[0])}
        onClick={() => onPick({ t: 'anim', gr, ix: ix[0] })}>{lab}</button>);
    return bs.length ? <div className="mrow" key={gr}><span>{GROUPS[gr]}</span>{bs}</div> : null;
  }).filter(Boolean);
  const auditBtn = ([gr, i]: [number, number]) => <button type="button" key={gr + '/' + i} className={(auditClass(C, aud, gr, i) + (onAnim(gr, [i]) ? ' on' : '')).trim()}
    title={auditTitle(C, aud, gr, i)} onClick={() => onPick({ t: 'anim', gr, ix: i })}>{gr}/{i}</button>;
  const lists0 = aud ? auditLists(C, aud) : null;
  const lists = lists0 && (showDup ? lists0 : { ...lists0, un: lists0.un.filter(([a, b]) => !isDup(a, b)), mb: lists0.mb.filter(([a, b]) => !isDup(a, b)) });

  const G = animGroups(C);
  const onItem = (g: number, n: number) => pick?.t === 'grp' && pick.g === g && pick.n === n;
  const unsortedBtn = ({ anim: [gr, i], why, state, ref }: { anim: [number, number]; why: string; state?: string; ref?: string }) => <button type="button" data-nav key={gr + '/' + i}
    className={(auditClass(C, aud, gr, i) + (isDup(gr, i) ? ' dup' : '') + (onAnim(gr, [i]) ? ' on' : '')).trim() || undefined} title={dupTitle(gr, i) + (state === 'undetermined' ? '' : ref === 'code' ? 'Programmed, never runs: ' : 'No reference: ') + why} onClick={() => onPick({ t: 'anim', gr, ix: i })}>{gr}/{i}</button>;
  const usedBtns = (anims: [number, number][], title: string) => anims.map(([a, b]) => <button type="button" data-nav key={a + '/' + b}
    className={onAnim(a, [b]) ? 'on' : undefined} title={title} onClick={() => onPick({ t: 'anim', gr: a, ix: b })}>{a}/{b}</button>);
  const shown = G?.unsorted.filter(u => showDup || !u.dup) ?? [], nDup = G?.unsorted.filter(u => u.dup).length ?? 0;
  const never = shown.filter(u => u.state !== 'undetermined'), undet = shown.filter(u => u.state === 'undetermined');
  const used = G?.used ?? [], kinds = Object.keys(USED_KINDS).filter(k => used.some(u => u.kind === k));
  if (!raw) return <>
    <h2>Animation list <span className="note keys">← → keys: previous / next</span></h2>
    {G ? G.groups.map((grp, g) => <div key={g}><h3>{grp.name}</h3>
      {grp.items.map((it, n) => <div className="mlrow" key={n} title={[it.note, 'Played by ' + it.source].filter(Boolean).join('. ')}>
        <button type="button" data-nav className={'mlname' + (onItem(g, n) ? ' on' : '')} onClick={() => onPick({ t: 'grp', g, n })}>
          {it.name}{it.anims.some(([a, b]) => fxn.has(animAt(C, a, b))) ? <sup title="An effect a move spawns">✦</sup> : null}</button>
        {it.anims.length > 1 ? <span className="mlvars">{it.anims.map(([a, b]) => <button type="button" key={a + '/' + b}
          className={(auditClass(C, aud, a, b) + (onAnim(a, [b]) ? ' on' : '')).trim() || undefined}
          title={`Only animation ${a}/${b}. ` + auditTitle(C, aud, a, b)} onClick={() => onPick({ t: 'anim', gr: a, ix: b })}>{a}/{b}</button>)}</span>
          : <span className="inp">{it.anims[0]?.join('/')}</span>}
        {dupBtns(it.anims)}
        {usedOfItem(C, g, n).map((u, k) => <span className="mlvars mlused" key={'u' + k} title={u.text}>
          <span className="note">picked in the match:</span>{usedBtns(u.anims, u.text)}</span>)}
      </div>)}
    </div>) : <p className="note">anim_groups.js is missing: run python tools/anim_groups.py. Every animation is in the Raw tab, by the game's numbering.</p>}
  </>;
  return <>
    <h2>Raw <span className="note keys">← → keys: previous / next</span><Info>Every animation by the data's own group and entry numbers, with the sequences the move code chains, the animations the Animation list could not place, and the audit of what plays each one.</Info></h2>
      {nDup ? <label className="dupsw"><input type="checkbox" checked={showDup} onChange={e => setShowDup(e.target.checked)} /> Show duplicates ({nDup})<Info>An animation no code plays whose pictures (each frame's sprite cells, zoom and, for a character with an always-on overlay, the marks it reads) are all the same as another animation's, whatever their timing, order or repeats. It duplicates a played animation, or an earlier one of these. Hidden here unless ticked; the animation it copies lists it under Duplicates.</Info></label> : null}
      {never.length ? <div><h3>Never played ({never.length})<Info>Animations nothing in the game plays. No reference: nothing in the code names them and no played animation runs on into them. Programmed, never runs: some code would set them, in a case that never comes up in the game. Hover one for which, and why.</Info></h3>{never.map(unsortedBtn)}</div> : null}
      {undet.length ? <div><h3>Undetermined ({undet.length})<Info>Animations set only by a number the code works out in a match, from data the decompilation doesn't hold, so they may still be played. Hover one for why.</Info></h3>{undet.map(unsortedBtn)}</div> : null}
      {used.length ? <details className="used"><summary>Played, read by hand from the code ({used.reduce((s, u) => s + u.anims.length, 0)})<Info>Animations the game plays that the animation list's sorting can't place: an effect's piece or a pose the code picks by a number it works out in the match, or an entry with the same frames as a played one. Each says where and how the game plays it; the arrow opens the move that plays it.</Info></summary>
        <div className="kinds"><select value={kind} onChange={e => setKind(e.target.value)}><option value="">Every kind</option>{kinds.map(k => <option key={k} value={k}>{USED_KINDS[k]}</option>)}</select></div>
        {used.filter(u => !kind || u.kind === kind).map((u, k) => <div className="usedrow" key={k}>
          <div>{usedBtns(u.anims, u.text)}{u.item ? <button type="button" className="go" title="Open the move that plays it" onClick={() => onPick({ t: 'grp', g: u.item![0], n: u.item![1] })}>→ {G!.groups[u.item[0]]?.items[u.item[1]]?.name}</button>
            : u.with ? <button type="button" className="go" title="Open the animation it is shown with" onClick={() => onPick({ t: 'anim', gr: u.with![0], ix: u.with![1] })}>→ {u.with.join('/')}</button> : null}</div>
          <div className="note"><span className="kind">{USED_KINDS[u.kind] || u.kind}</span> {u.text} <span className="mono">{u.code}</span></div>
        </div>)}
      </details> : null}
    <h3>Normals<Info>Each button plays the animation the character's code sets for it. A small arrow button next to one is the same button with the stick held that way (SJ: in a super jump only).</Info></h3>
      <NormalsGrid C={C} aud={aud} pick={pick} onPick={onPick} />
      {extra.length ? <><h3>Other animations in the normals' groups</h3>{extra}</> : null}
      {seqRows('normals')}
      {sec(20, 'Launcher and command normals')}{sec(21, 'Special moves')}{sec(22, 'Hyper combos')}{sec(15, 'Throws')}
      {withFx.length ? <div><h3>Moves with their effects<Info>The character's animations that spawn effects (projectiles, sparks, beams), played with them when Effects is ticked. ✦ on a button: an effect animation a move spawns.</Info></h3>
        {withFx.map((r, k) => <div className="mrow" key={k}><span>{r.name}</span>{r.b.map(([gr, i, lab]) =>
          <button type="button" data-nav key={gr + '/' + i} title={`Animation ${gr}/${i} with its effects`} className={pick?.t === 'anim' && pick.gr === gr && pick.ix === i ? 'on' : undefined}
            onClick={() => onPick({ t: 'anim', gr, ix: i })}>{lab}</button>)}</div>)}
      </div> : null}
      <details open><summary>Every other animation</summary>
        {g.map((list, gr) => [7, 8, 9, 10, 11, 12, 15, 20, 21, 22].includes(gr) || !list?.some(x => x) ? null
          : <div key={gr}><h3>{GROUPS[gr] || 'Group ' + gr}</h3>{groupButtons(gr)}{seqRows(gr)}</div>)}
      </details>
      {!lists ? <><h3>Animation audit</h3><p className="note">anim_audit.js is missing: run python tools/anim_audit.py.</p></>
        : <details className="audit" open={lists.un.length > 0}>
          <summary>Animation audit: {lists.un.length} not played, {lists.mb.length} unclear, of {lists.total}<Info>Every place the game's code sets an animation was read from the decompilation: this character's code, its effect objects, the engine code every character shares, and throws that set the victim's animation (with the hold tables in the throwers' data). Animations an animation in use continues into count too, and entries that point at the same animation share its result. Hover a button to see what plays it, or what the audit could not work out.</Info></summary>
          <div className="key"><span><button type="button" className="unused" tabIndex={-1}>n</button>nothing found that plays it: most likely left over</span><span><button type="button" className="maybe" tabIndex={-1}>n</button>not found, but its group is also set by a number the code works out in a match</span></div>
          {!showDup && lists0!.un.length + lists0!.mb.length > lists.un.length + lists.mb.length ? <p className="note">{lists0!.un.length + lists0!.mb.length - lists.un.length - lists.mb.length} duplicates hidden (Show duplicates, above).</p> : null}
          {lists.un.length ? <><h3>Not played</h3>{lists.un.map(auditBtn)}</> : <p className="note">Every animation is played by something.</p>}
          {lists.mb.length ? <><h3>Unclear</h3>{lists.mb.map(auditBtn)}</> : null}
        </details>}
  </>;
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
    if ('hold' in x) return x.once ? `${x.hold[0]}/${x.hold[1]} played on for` : `${x.hold[0]}/${x.hold[1]} again and again`;
    if ('rep' in x) return x.rep.map(s => (s as number[])[0] + '/' + (s as number[])[1]).join(' → ');
    return x.opts[x.opts.length - 1].map(s => (s as number[])[0] + '/' + (s as number[])[1]).join(' → ') || 'nothing';
  };
  const rng = (c: number[]) => {
    const r: [number, number][] = []; c.forEach(x => { const l = r[r.length - 1]; if (l && l[1] + 1 === x) l[1] = x; else r.push([x, x]); });
    return r.map(([a, b]) => a === b ? '' + a : a + '–' + b).join(', ');
  };
  const why = (b: Blk) => {
    const x = b.x;
    if ('hold' in x && x.once && x.frames) return `set once and played on (round its loop, or its last frame held) while the code waits: ${x.frames[0] === x.frames[1] ? x.frames[0] : x.frames[0] + '–' + x.frames[1]} frames (the animation is ${b.L} frames)${x.frames[0] !== x.frames[1] ? ', pressing buttons adds frames' : ''}`;
    if ('hold' in x) return x.frames ? `while a timer of ${x.frames[0] === x.frames[1] ? x.frames[0] : x.frames[0] + '–' + x.frames[1]} frames runs (the animation is ${b.L} frames; the last play is cut short in the game)${x.frames[0] !== x.frames[1] ? ', pressing buttons adds frames' : ''}`
      : 'for as long as something outside the move code decides (not limited here)';
    return `the game allows ${rng(b.counts)}; ${b.def} without pressing buttons`;
  };
  return <div className="reps"><b>Repeatable parts</b>
    {B.map((b, j) => <label key={j} title={why(b)}>
      <span>{b.kind === 'opts' ? 'Up to ' : ''}{name(b)}</span>
      <RepInput b={b} value={cs[j]} onValue={n => { const c = cs.slice(); c[j] = n; onCounts(c); }} /> {b.kind === 'opts' ? 'animations' : 'hold' in b.x && b.x.once ? 'frames' : 'times'}
      <Info>{why(b)}</Info>
    </label>)}
  </div>;
}

type View = 'list' | 'anims' | 'raw' | 'draw';

export function App() {
  const [index, setIndex] = useState<[number, string][] | null | undefined>(undefined);
  const [charId, setCharId] = useState<number | null>(null);
  const [L, setL] = useState<Loaded | null>(null);
  const [pick, setPick] = useState<Pick | null>(null);
  const [cur, setCur] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [speed, setSpeed] = useState(1);
  const [col, setCol] = useState<Col>({ colour: 0, status: -1, force: -1 });
  const [boxes, setBoxes] = useState(true);
  // the effect layers drawn with the move, kept for next time
  const [showFx, setShowFxState] = useState<Record<FxKind, boolean>>(() => { try { return { projectile: true, particle: true, ...JSON.parse(localStorage.getItem('mvc2moves.layers') || '{}'), body: true }; } catch { return { projectile: true, particle: true, body: true }; } });
  const setShowFx = (k: FxKind, on: boolean) => setShowFxState(s => { const n = { ...s, [k]: on }; try { localStorage.setItem('mvc2moves.layers', JSON.stringify(n)); } catch { /* private mode */ } return n; });
  // the colour editor's changes, kept for each character in this browser
  const [edits, setEdits] = useState<Edits>({});
  const editKey = (id: number) => 'mvc2moves.edits.' + id;
  const onEdit = (i: number, hex: string | null) => setEdits(e => {
    const n = { ...e }; if (hex) n[i] = hex; else delete n[i];
    if (L) try { if (Object.keys(n).length) localStorage.setItem(editKey(L.C.id), JSON.stringify(n)); else localStorage.removeItem(editKey(L.C.id)); } catch { /* private mode */ }
    return n;
  });
  const SIDE = ['Move', 'Effects', 'Colours', 'Frames', 'About'] as const;
  const [side, setSide] = useTab('mvc2moves.side', SIDE, 'Move');
  // the left panel: the arcade move list, or every animation (kept for next time)
  const [view, setViewState] = useState<View>(() => { const v = localStorage.getItem('mvc2moves.view'); return v === 'anims' || v === 'raw' || v === 'draw' ? v : 'list'; });
  const setView = (v: View) => { setViewState(v); try { localStorage.setItem('mvc2moves.view', v); } catch { /* private mode */ } };
  const tick = useRef(0), curRef = useRef(0), first = useRef<string[] | null>(null);
  curRef.current = cur;

  const move = useMemo(() => L && pick ? buildMove(L.C, pick) : null, [L, pick]);
  const choose = (p: Pick) => { setPick(p); setCur(0); tick.current = 0; };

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
      try { setEdits(JSON.parse(localStorage.getItem(editKey(C.id)) || '{}')); } catch { setEdits({}); }
      setL(next); setCol(c => ({ colour: C.palettes[c.colour * 8] ? c.colour : 0, status: -1, force: -1 }));
      const [hg, hi] = first.current ?? []; first.current = null;
      if (hg === 'left' && hi && buildMove(C, { t: 'left', off: +hi })) { setViewState('draw'); return choose({ t: 'left', off: +hi }); }
      if (hg === 'spr' && hi) {
        const [a, b, d] = hi.split('-').map(Number); const p: Pick = { t: 'spr', a, b: b >= a ? b : a, d: d > 0 ? Math.min(60, d) : 4 };
        if (a >= 0 && p.b < C.sprites.length && buildMove(C, p)) { setViewState('draw'); return choose(p); }
      }
      if (hg === 'grp' && hi) { const [g, n] = hi.split('-').map(Number); if (buildMove(C, { t: 'grp', g, n })) return choose({ t: 'grp', g, n }); }
      if (hg === 'show' && hi && buildMove(C, { t: 'show', n: +hi })) return choose({ t: 'show', n: +hi });
      if (hg === 'list' && hi) {
        const [n, v, cs] = hi.split('-'); const p: Pick = { t: 'list', n: +n, v: +v || 0, cs };
        if (buildMove(C, p)) return choose(p);
      }
      if (hg === 'seq' && hi) {
        const [key, n, k, cs] = hi.split('-'); const p: Pick = { t: 'seq', key, n: +n, k: +k, cs };
        if (seqList(C, key).length && buildMove(C, p)) return choose(p);
      }
      const g = +hg, i = +hi;
      const n0 = normalGrid(C)['0/0/0']?.[0];
      const l0 = moveList(C).findIndex(m => m.section === 'Normals');
      if (hg === undefined && view === 'list' && l0 >= 0 && buildMove(C, { t: 'list', n: l0, v: 0 })) return choose({ t: 'list', n: l0, v: 0 });
      choose(hg !== undefined && g >= 0 && i >= 0 && C.groups[g]?.[i] ? { t: 'anim', gr: g, ix: i } : n0 ? { t: 'anim', gr: n0[1], ix: n0[2] } : { t: 'anim', gr: 7, ix: 0 });
    })();
    return () => { gone = true; };
  }, [charId]);
  // the address follows what is shown
  useEffect(() => {
    if (!L || !move || !pick) return;
    const cs = move.seq && seqCounts(move) ? '-' + seqCounts(move) : '';
    history.replaceState(history.state, '', pick.t === 'show' ? `#${L.C.id}/show/${pick.n}` : pick.t === 'left' ? `#${L.C.id}/left/${pick.off}` : pick.t === 'spr' ? `#${L.C.id}/spr/${pick.a}-${pick.b}-${pick.d}` : pick.t === 'grp' ? `#${L.C.id}/grp/${pick.g}-${pick.n}` : pick.t === 'anim' ? `#${L.C.id}/${pick.gr}/${pick.ix}`
      : pick.t === 'list' ? `#${L.C.id}/list/${pick.n}-${pick.v}${cs}`
      : `#${L.C.id}/seq/${pick.key}-${pick.n}-${pick.k}${cs}`);
  }, [L, move, pick]);

  // playback: a game frame is 1/60 s at 1×
  useEffect(() => {
    if (!move || !playing) return;
    let raf = 0, last = 0;
    const loop = (ts: number) => {
      raf = requestAnimationFrame(loop);
      const step = 1000 / 60 / speed; if (ts - last < step) return; last = ts;
      tick.current++;
      if (tick.current >= dur(move.frames[curRef.current])) {
        tick.current = 0; let n = curRef.current;
        // (a frame of length 0 is passed over: model.ts dur)
        for (let j = 0; j < move.frames.length; j++) { n = (n + 1) % move.frames.length; if (dur(move.frames[n])) break; }
        curRef.current = n; setCur(n);
      }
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
      const bs = [...(document.querySelector('#moves dialog[open]') ?? document.getElementById('moves')!).querySelectorAll<HTMLButtonElement>('button[data-nav]')].filter(b => b.offsetParent);
      if (!bs.length) return;
      let at = navAt.current && navAt.current.classList.contains('on') ? bs.indexOf(navAt.current) : -1;
      if (at < 0) at = bs.findIndex(b => b.classList.contains('on'));
      if (at < 0) at = bs.findIndex(b => b.classList.contains('in'));
      const n = at < 0 ? 0 : (at + (e.key === 'ArrowRight' ? 1 : -1) + bs.length) % bs.length;
      e.preventDefault(); navAt.current = bs[n]; bs[n].click(); bs[n].scrollIntoView({ block: 'nearest' });
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  const step = (d: number) => { if (!move) return; setPlaying(false); tick.current = 0; setCur((cur + d + move.frames.length) % move.frames.length); };

  if (index === null) return <>
    <header><SiteTitle current="moves">MvC2 move viewer</SiteTitle></header>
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
  const a = C && move && !move.seq && !move.run ? auditOf(C, L!.aud, move.gr!, move.ix!) : null;
  const hand = C && move && !move.seq && !move.run ? usedOf(C, move.gr!, move.ix!) : null;
  const also = C && pick?.t === 'grp' ? usedOfItem(C, pick.g, pick.n) : [];
  const dupT = C && move && !move.seq && !move.run ? dupOf(C, move.gr!, move.ix!) : null;
  const linesT = C && move && !move.seq && move.gr != null ? linesOf(C, move.gr, move.ix!) : null;
  const dupL = C && move && !move.run ? dupsOfAll(C, move.seq ? move.seq.parts.map(p => [p.g, p.i] as [number, number]) : [[move.gr!, move.ix!]]) : [];
  const statRows: [string, ReactNode][] = [];
  if (move && !(move.run && !('off' in move.run))) {
    if (move.first >= 0) statRows.push(['Start-up (first active frame)', move.first + 1], ['Active frames', move.lastA - move.first], ['Recovery frames', move.total - move.lastA]);
    else statRows.push(['No attack box in this animation', '—']);
    statRows.push(['Total frames' + (move.held ? ' (has held frames)' : ''), move.total + (move.held ? '+' : '')]);
    statRows.push(['Frames marked no-cancel', move.ranges.length ? move.ranges.map(r => r[0] + '–' + r[1]).join(', ') : 'none']);
    statRows.push(['Animation frames', F.length]);
    if (move.seq) statRows.push(['Animations in the sequence', move.seq.parts.filter(p => !p.after).length]);
  }

  return <>
    <header>
      <SiteTitle current="moves">MvC2 move viewer</SiteTitle>
      <CharPicker chars={index ?? []} current={charId} onPick={i => { setCharId(i); }} />
      <label>Colour <select value={col.colour} onChange={e => setCol({ ...col, colour: +e.target.value, force: -1 })}>
        {COLOURS.map((c, k) => C?.palettes[k * 8] ? <option key={k} value={k}>{c}</option> : null)}
      </select></label>
      <label className="status">Status <StatusSelect col={col} onCol={setCol} /></label>
      <label><input type="checkbox" checked={boxes} onChange={e => setBoxes(e.target.checked)} /> Boxes</label>
      <span className="layers">Layers
        <label title="Fireballs, beams, shots and helpers the move sends out: they fly or hit"><input type="checkbox" checked={showFx.projectile} onChange={e => setShowFx('projectile', e.target.checked)} /> Projectiles</label>
        <label title="Sparks, dust, flashes, auras, trails and after-images: only to be seen"><input type="checkbox" checked={showFx.particle} onChange={e => setShowFx('particle', e.target.checked)} /> Particles</label>
      </span>
      <label>Speed <select value={speed} onChange={e => setSpeed(+e.target.value)}>
        <option value="1">1×</option><option value="0.5">½×</option><option value="0.25">¼×</option><option value="0.1">0.1×</option>
      </select></label>
    </header>
    <main id="app">
      {L ? <section className="panel moves" id="moves">
        <div className="viewtabs" role="tablist">
          <button type="button" role="tab" aria-selected={view === 'list'} className={view === 'list' ? 'on' : undefined} onClick={() => setView('list')}>Move list</button>
          <button type="button" role="tab" aria-selected={view === 'anims'} className={view === 'anims' ? 'on' : undefined} onClick={() => setView('anims')}>Animation list</button>
          <button type="button" role="tab" aria-selected={view === 'raw'} className={view === 'raw' ? 'on' : undefined} onClick={() => setView('raw')} title="Every animation by the game's own numbering">Raw</button>
          <button type="button" role="tab" aria-selected={view === 'draw'} className={view === 'draw' ? 'on' : undefined} onClick={() => setView('draw')} title="Every drawing in the file, those no animation shows too">Drawings</button>
        </div>
        {view === 'list' ? <MoveListPanel C={L.C} aud={L.aud} pick={pick} onPick={p => choose(p)} />
          : view === 'draw' ? <DrawingsPanel C={L.C} pix={L.pix} aud={L.aud} col={col} edits={edits} pick={pick} onPick={p => choose(p)}
            picker={<CharPicker id="full" steps chars={index ?? []} current={charId} onPick={setCharId} />} />
          : <AnimPanel key={view} raw={view === 'raw'} L={L} pick={pick} onPick={p => choose(p)} />}
      </section> : <section className="panel moves" id="moves" />}
      <section id="mid">
        <div id="viewer">
          {L && move ? <Stage C={L.C} pix={L.pix} move={move} cur={cur} col={col} boxes={boxes} showFx={showFx} edits={edits} speed={speed} playing={playing} />
            : <div className="stage"><canvas width={640} height={400} /></div>}
          <div className="controls">
            <button type="button" onClick={() => setPlaying(!playing)}>{playing ? 'Pause' : 'Play'}</button>
            <button type="button" onClick={() => step(-1)}>◀ Frame</button>
            <button type="button" onClick={() => step(1)}>Frame ▶</button>
            <button type="button" onClick={() => { tick.current = 0; setCur(0); }}>Restart</button>
            <span className="note">{move && f ? (move.after != null && cur >= move.after
              ? `after the move: ${move.starts[cur] - move.total + 1} game frames on, standing while its projectiles fly`
              : `frame ${cur + 1}/${move.after ?? F.length} · game frame ${move.starts[cur] + 1}–${move.starts[cur] + dur(f)} of ${move.total}`
                + (curPart ? ` · animation ${curPart.g}/${curPart.i}` : '') + ` · drawing ${f[1] & 0x7fff}`) : ''}</span>
          </div>
          <div className="timeline">
            {C && move ? F.map((fr, k) => {
              const at = attackFlag(fr), hit = hasHit(C, fr);
              const bg = !(at & 0xe0) && !hit ? '#3d3347' : hit ? 'var(--active)' : (move.first < 0 || move.starts[k] < move.first) ? 'var(--start)' : 'var(--rec)';
              const join = move.seq && k && move.seq.parts.some(p => p.at === k), rp = move.seq && part(k)!.blk != null;
              const aft = move.after != null && k >= move.after;
              const cls = [(at & 0x20) ? 'ng' : '', join ? 'join' : '', rp ? 'rp' : '', aft ? 'after' : '', k === cur ? 'cur' : ''].filter(Boolean).join(' ');
              return <div key={k} className={cls || undefined} style={{ flex: dur(fr), background: aft ? undefined : bg }}
                title={aft ? 'after the move: standing while its projectiles fly on' : `frame ${k}: ${fr[0]} game frames${move.seq ? ' (' + part(k)!.g + '/' + part(k)!.i + ')' : ''}`}
                onClick={() => { tick.current = 0; setPlaying(false); setCur(k); }} />;
            }) : null}
          </div>
          {move?.seq ? <RepBar m={move} onCounts={cs => { const s = move.seq!; choose(pick?.t === 'list' || pick?.t === 'grp' ? { ...pick, cs: cs.join('.') } : { t: 'seq', key: s.id[0], n: s.id[1], k: s.id[2], cs: cs.join('.') }); }} /> : null}
          <div className="legend"><span><i style={{ background: 'var(--start)' }} />start-up</span><span><i style={{ background: 'var(--active)' }} />hit box out</span><span><i style={{ background: 'var(--rec)' }} />recovery</span><span><i style={{ background: 'var(--ng)' }} />marked no-cancel (underline)</span><span><i style={{ background: '#3d3347' }} />not an attack</span><span><i style={{ background: 'var(--gold)', height: 4, verticalAlign: 3 }} />repeatable part (sequences)</span><span><i style={{ border: '2px solid #f7768e' }} />attack box</span><span><i style={{ border: '2px solid #73daca' }} />body box</span><span><i style={{ border: '2px solid #e0af68' }} />throw box</span>{move?.after != null ? <span><i style={{ background: 'repeating-linear-gradient(135deg,#2a2230 0 3px,#1a1420 3px 6px)' }} />after the move</span> : null}</div>
        </div>
      </section>
      <section className="panel" id="side">
        <h2>{C && move ? moveTitle(C, move) : 'Move'}</h2>
        <Tabs tabs={SIDE} value={side} onChange={setSide} labels={{ Effects: <>Effects{move?.fx?.length ? <span className="ct">{move.fx.length}</span> : null}</> }} />
        {side === 'Move' ? <div id="info">
          {move?.run && L ? <p className="showbox"><b>Not one of the game's animations.</b> {'off' in move.run ? <>Timed frames at 0x{move.run.off.toString(16)} in section 5 that no animation runs into. The timing is their own.</>
            : <>The file gives drawings no timing of their own, so each is held for {move.run.d} game frames. {(() => { const r = move.run as { a: number; b: number }, l = drawingsOf(L.C, L.pix, L.aud).all.filter(d => d.no >= r.a && d.no <= r.b), n = l.filter(d => d.shown === 'none' || d.shown === 'left').length;
              return n === l.length ? l.length === 1 ? 'No animation shows it.' : 'No animation shows any of them.' : n ? `No animation shows ${n} of these ${l.length}.` : ''; })()}</>}</p> : null}
          {move?.show ? <p className="showbox"><b>A custom move, not in the game.</b> {move.show.note}</p> : null}
          <Stats rows={statRows}>
            {a && !(hand && a.state === 'used' && a.hits.every(h => h[0] === 'the code, read by hand')) ? <div className="note"><b style={{ color: a.state === 'used' ? 'var(--ink)' : a.state === 'maybe' ? 'var(--gold)' : '#f7768e' }}>
              {a.state === 'used' ? 'Played by' : a.state === 'maybe' ? 'Unclear' : 'Not played'}</b>: {a.state === 'used'
                ? a.hits.map(([h, w], j) => <span key={j}>{j ? '; ' : ''}{h}{w ? <> <span className="mono">{w}</span></> : null}</span>)
                : auditTitle(C!, L!.aud, move!.gr!, move!.ix!)}</div> : null}
            {hand ? <div className="note"><b>How the game plays it</b> <span className="kind">{USED_KINDS[hand.kind] || hand.kind}</span> {hand.text} <span className="mono">{hand.code}</span>
              {hand.item ? <> <button type="button" className="go" onClick={() => choose({ t: 'grp', g: hand.item![0], n: hand.item![1] })}>→ {animGroups(C!)?.groups[hand.item[0]]?.items[hand.item[1]]?.name}</button></>
                : hand.with ? <> <button type="button" className="go" onClick={() => choose({ t: 'anim', gr: hand.with![0], ix: hand.with![1] })}>→ {hand.with.join('/')}</button></> : null}</div> : null}
            {linesT ? <div className="note"><b>Colours</b>: drawn in the palette lines the game's code gives its pictures. {linesT.from[0].toUpperCase() + linesT.from.slice(1)}.</div> : null}
            {dupT ? <div className="note"><b>Duplicate</b> of {dupT[0]}/{dupT[1]}: no code plays it, and it shows the same pictures as {dupT[0]}/{dupT[1]}. <button type="button" className="go" onClick={() => choose({ t: 'anim', gr: dupT[0], ix: dupT[1] })}>→ {dupT[0]}/{dupT[1]}</button></div> : null}
            {dupL.length ? <div className="note"><b>Duplicates</b><Info>Animations no code plays that show the same pictures as {move?.seq ? 'one this move plays' : 'this one'}, whatever their timing or order.</Info> {dupL.map(([g2, i2]) => <button type="button" key={g2 + '/' + i2} className="go" onClick={() => choose({ t: 'anim', gr: g2, ix: i2 })}>{g2}/{i2}</button>)}</div> : null}
            {also.length ? <div className="note"><b>Also plays, picked in the match</b><Info>Animations this move's code picks by a number it works out while it runs (an aim, a piece, a random pose), read by hand from the code. Click one to play it alone.</Info>
              {also.map((u, k) => <div key={k} className="steps">{u.anims.map(([g2, i2]) => <button type="button" key={g2 + '/' + i2} title={u.text} onClick={() => choose({ t: 'anim', gr: g2, ix: i2 })}>{g2}/{i2}</button>)} <span className="note">{u.text}</span></div>)}</div> : null}
            {move?.seq ? <div className="note">
              <b>Animations played</b>{move.seq.s.note || move.seq.v.note ? <Info>{move.seq.s.note}{move.seq.v.note ? <><br />{move.seq.v.note}</> : null}</Info> : null}
              <div className="steps">{move.seq.parts.filter(p => !p.after).map((p, j) => <span key={j}>{j ? '→ ' : ''}
                <button type="button" className={[p.blk != null ? 'rp' : '', curPart?.at === p.at ? 'cur' : ''].filter(Boolean).join(' ') || undefined}
                  title={`Play only this animation${p.blk != null ? ' (repeatable part, play ' + (p.r! + 1) + ')' : ''}`}
                  onClick={() => choose({ t: 'anim', gr: p.g, ix: p.i })}>{p.g}/{p.i}{p.from ? ' from ' + p.from : ''}</button>{' '}</span>)}</div>
            </div> : null}
          </Stats>
          {move?.run ? null : <h3>Hit data<Info>Each attack's hit data is a 28-byte record in the hit record table, section 8 of the character's data file (<a href={MM + '#datfile'}>layout</a>), which the character struct points to at <Addr off="174" />. The move's code picks the record in use (<Addr off="1A1" />), so these are the records it sets, read from the code, with the strength or case that sets each when not all do. Normals use records 0–17. Projectiles carry records of their own.</Info></h3>}
          {C && move && !move.run ? <HitData C={C} recs={movesRecs(C, move)} /> : null}
        </div> : null}
        {side === 'Effects' ? <div>
          {move?.fx?.length ? <>
            <h3>Effects in this move<Info>What the move's code spawns while it plays (from tools/move_effects.py), drawn with it in two layers you can turn on and off at the top: projectiles (they fly off or hit) and particles (sparks, dust, auras, after-images). Positions are where each appears; moving ones fly at their speed. Click one to play it alone.</Info></h3>
            {(['body', 'projectile', 'particle'] as const).map(k => { const ls = move.fx!.filter(L => L.kind === k); return ls.length ? <div key={k}>
            <h4 className="fxh">{k === 'body' ? 'Character layer' : k === 'projectile' ? 'Projectile layer' : 'Particle layer'} <span className="note">{ls.length}{k === 'body' ? ', always shown' : showFx[k] ? '' : ', hidden'}</span>{k === 'body' ? <Info>Pieces of the character drawn as objects of their own, which the game keeps with him all round and which show what his animation's frames ask for: Magneto's cape, Ken's and Ryu's flames, Storm's and Rogue's extra pictures. They are part of how he looks, so they are always drawn.</Info> : null}</h4>
            <div className="fxlist">{ls.map((L, j) => <button type="button" key={j}
              title={[L.e.note, L.e.pos ? '' : 'Its position was not worked out from the code, so it is not drawn with the move.', L.e.pal_expr ? 'Palette: ' + L.e.pal_expr : ''].filter(Boolean).join(' ')}
              onClick={() => L.e.anims[0] && choose({ t: 'anim', gr: L.e.anims[0][0], ix: L.e.anims[0][1] })}>
              <span>{L.e.label ? <>{L.e.label} <span className="note">{L.e.anims.map(a => a.join('/')).join(' → ')}</span></> : L.e.anims.map(a => a.join('/')).join(' → ')}</span>
              <span className="note">{L.placed ? <>from game frame {L.at + 1}{L.e.when ? ' · ' + L.e.when : ''}{L.pal ? ' · line +' + L.pal : ''} · {L.front ? 'in front' : 'behind'}{L.e.spd ? ' · moves' : ''}</> : 'not drawn: position not worked out'}{L.e.assumed ? ' · assumes ' + L.e.assumed : ''}</span>
            </button>)}</div></div> : null; })}
          </> : <p className="note">This move spawns no effects that were found.</p>}
        </div> : null}
        {side === 'Colours' ? <div>
          <h3>Colours<Info>A character has six colours of eight palette lines (LP 0–7, LK 8–15, HP 16–23, HK 24–31, A1 32–39, A2 40–47): line 0 is the body, and each sprite piece names the line it is drawn in, so projectiles and props get theirs{C && palInfo(C).col_cnt > 1 ? '; this character has two body lines' : ''}. Then come the status sets and the character's effect lines. Click a line's colours to edit them, or its name to draw everything in it.</Info></h3>
          {C && move ? <Colours C={C} col={col} frames={move.frames} onCol={setCol} edits={edits} onEdit={onEdit} /> : null}
        </div> : null}
        {side === 'Frames' ? <div className="scroll"><table><thead><tr><th>#</th><th>Game frames <Addr off="142" /></th><th>Sprite <Addr off="144" /></th><th>Phase <Addr off="14A" /></th><th>Boxes <Addr off="1C0" /></th></tr></thead>
          <tbody>{C ? F.map((fr, k) => {
            const at = attackFlag(fr), b = fbox(C, fr), p = part(k);
            return <tr key={k} className={k === cur ? 'cur' : undefined}>
              <td>{k}{p ? <><br /><span className="note">{p.g}/{p.i}</span></> : null}</td>
              <td>{fr[0] === 255 ? 'held' : fr[0]}</td>
              <td className="mono">{fr[1] & 0x8000 ? (fr[1] & 0x7fff) + ' (set)' : fr[1]}</td>
              <td>{hasHit(C, fr) ? 'hit ' : at & 0x80 ? 'attack ' : ''}{at & 0x40 ? 'recovery ' : ''}{at & 0x20 ? 'no cancel' : ''}</td>
              <td className="mono">{(b[0] & 0x1fff) ? 'atk ' + (b[0] & 0x1fff) + ' ' : ''}{b.slice(2, 6).filter(x => x & 0x1fff).map(x => x & 0x1fff).join(' ')}</td>
            </tr>;
          }) : null}</tbody></table></div> : null}
        {side === 'About' ? <div>
          <h3 style={{ marginTop: 0 }}>How the numbers are read<Info>Frame data is read from the animation itself: start-up is the first frame with an attack box out, active the frames with one, recovery the rest to the animation's end. Moves the program steers (loops, holds, landings, projectiles, which are their own objects) can run differently in a match. Chain and special cancels are decided by the game's code, not by the animation, so only frames the data marks no-cancel are shown.</Info></h3>
          <h3>Names from the decompilation<Info>Special move numbers (pl_sp_type). Group 21 and 22 animations are numbered by the data; a move's number and its animation's are often, not always, the same.</Info></h3>
          <div className="scroll"><table><tbody><tr><th>#</th><th>Special move</th></tr>
            {C ? Object.entries(names(C).sp).map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>) : null}
          </tbody></table></div>
          <h3>Credits</h3>
          <p className="note">This viewer draws everything from your own disc. These projects and pages made it possible:</p>
          <div className="credits"><CreditList page="moves" /></div>
        </div> : null}
      </section>
    </main>
  </>;
}

