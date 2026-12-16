/* The wake-up explorer: Ryu gets up, Magneto has set up his option to land on Ryu's first free
   frame. Every pair of options is worked out by engine.ts from the game's rules and the frame
   data (frames.ts), and played by Player.tsx: the Duel canvas with the disc's sprites when they
   are there, the scene's captions and the frame timeline as its track.
   The pickers at the top choose any other two characters (Pairs.tsx works those out); hidden
   while PICK_PAIRS is false, which keeps the explorer to Magneto against Ryu. */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ATTACKS, DEFENCES, LAST, LEAD, resolve, sceneOf, type Outcome, type Plan } from './engine';
import { fallbackMoves, loadAll, type Loaded } from './frames';
import { CharPick, MAGNETO_ID, PairExplorer, RYU_ID } from './Pairs';
import { PairTabs } from './OwnExplorer';
import { Info } from './parts';
import { Player } from './Player';

/** the character pickers: off, the explorer shows Magneto against Ryu only (the other pairs'
 *  code stays, for when they come back) */
const PICK_PAIRS = false;
import { SettingsGear, shownOption, type Setting } from './Settings';
import { hitState, mag2Name, SecondOverlay, secondSceneOf, secondState, subVerdict, useSecondData } from './SecondStep';
import { mainNext, magName, NEUTRAL_RULE, ryuName, startOf, StepOverlay, stepScene, stepVerdict, twoNext, useThirdData } from './ThirdStep';
import { decisionAt } from './decision';

/** a switch of the settings gear, kept in the browser */
function useStored(key: string, init: boolean) {
  const [v, setV] = useState(() => { const x = localStorage.getItem(key); return x == null ? init : x === '1'; });
  useEffect(() => { localStorage.setItem(key, v ? '1' : '0'); }, [key, v]);
  return [v, setV] as const;
}

const SIDE = { R: 'Ryu', M: 'Magneto', N: 'Neutral' } as const;

/** a cell's plan as a scene with no one drawn (the sprites aren't beside the page): its captions,
 *  sparks and timeline still play, on sceneOf's frames */
const bareScene = (p: Plan) => ({
  actors: [], total: LEAD + LAST, free: LEAD,
  sparks: p.sparks.map(s => ({ ...s, at: s.at + LEAD - 1 })),
  labels: p.labels.map(l => ({ ...l, at: l.at + LEAD - 1 })),
});

export function Explorer() {
  const [L, setL] = useState<Loaded | null>(null);
  const [failed, setFailed] = useState(false);
  // the settings gear: True Reversals; Ryu calls Captain Commando as he gets up, whatever else he
  // does; the attacker's own setups or Magneto's (any other pair); the attacker's bad options shown
  const [tr, setTr] = useStored('mvc2.design.tr', false);
  const [call, setCall] = useStored('mvc2.design.call', false);
  const [own, setOwn] = useStored('mvc2.design.own', true);
  const [bad, setBad] = useStored('mvc2.design.bad', false);
  const [pick, setPick] = useState<[number, number]>([0, 0]);
  // a blocked light's second step, open over the matrix
  const D2 = useSecondData();
  const [open, setOpen] = useState(false);
  // the sub-cell picked in it, played in the panel's scene
  const [pick2, setPick2] = useState<[string, string] | null>(null);
  // the later steps (ThirdStep.tsx): a new second step of the picked cell, and a third step,
  // reached from a second-step cell (old or new); each with its picked cell
  const T3 = useThirdData();
  const [n2, setN2] = useState(false);
  const [pickN, setPickN] = useState<[string, string] | null>(null);
  const [third, setThird] = useState<{ b: string; via: 'two' | 'new2' } | null>(null);
  const [pick3, setPick3] = useState<[string, string] | null>(null);
  const mxRef = useRef<HTMLDivElement>(null);
  // the page header's slot (App.tsx) the settings gear goes in, with its line of what is on
  const [headerSlot, setHeaderSlot] = useState<HTMLElement | null>(null);
  useEffect(() => { setHeaderSlot(document.getElementById('header-tools')); }, []);
  const [pair, setPair] = useState<[number, number]>(() => {
    const m = PICK_PAIRS ? /^(\d+),(\d+)$/.exec(localStorage.getItem('mvc2.design.pair') ?? '') : null;
    return m ? [+m[1], +m[2]] : [MAGNETO_ID, RYU_ID];
  });
  useEffect(() => { if (PICK_PAIRS) localStorage.setItem('mvc2.design.pair', pair.join(',')); }, [pair]);
  const classic = pair[0] === MAGNETO_ID && pair[1] === RYU_ID;
  useEffect(() => { loadAll().then(setL, () => setFailed(true)); }, []);
  const F = L?.moves ?? fallbackMoves();
  const grid = useMemo(() => DEFENCES.map(d => ATTACKS.map(a => ({ on: resolve(a, d, { tr: true, F, call }), off: resolve(a, d, { tr: false, F, call }) }))), [F, call]);
  /** the cell's second step, where one was measured */
  const stOf = (k: number, r: number) => {
    const st = secondState(ATTACKS[k].id, DEFENCES[r].id, call);
    return st && D2?.states[st] ? st : D2 ? hitState(D2, ATTACKS[k].id, DEFENCES[r].id, call, tr) : null;
  };
  // the columns shown: the bad options (mistimed setups) only when the gear shows them, last,
  // behind a dashed line
  const cols = ATTACKS.map((_, k) => k).filter(k => shownOption(ATTACKS[k], bad));
  const firstBad = cols.find(k => ATTACKS[k].bad) ?? -1, nGood = cols.filter(k => !ATTACKS[k].bad).length;
  const groups: [boolean, number][] = [[false, nGood], ...(nGood < cols.length ? [[true, cols.length - nGood] as [boolean, number]] : [])];
  const di = pick[0], ai = cols.includes(pick[1]) ? pick[1] : cols[0], cell = grid[di][ai], out: Outcome = tr ? cell.on : cell.off;
  const sub = (r: number, k: number) => { const st = stOf(k, r); return st && D2 ? subVerdict(D2, st) : null; };
  const st2 = stOf(ai, di), sv = sub(di, ai);
  /** a cell's new second step, where it has no measured one and isn't neutral */
  const nOf = (k: number, r: number) => T3 && !stOf(k, r) ? mainNext(T3, ATTACKS[k].id, DEFENCES[r].id, tr, call) : null;
  const nb = nOf(ai, di), nv = nb && T3 ? stepVerdict(T3, nb) : null;
  const sub3 = (r: number, k: number) => { const b = nOf(k, r); return b && T3 ? stepVerdict(T3, b) : null; };
  // a cell plays its first step; its ② button opens the second step over the matrix
  const choose = (r: number, k: number) => { setPick([r, k]); };
  const openSecond = (r: number, k: number) => { setPick([r, k]); setOpen(true); };
  const close = useCallback(() => { setOpen(false); setPick2(null); setThird(null); setPick3(null); }, []);
  const closeN = useCallback(() => { setN2(false); setPickN(null); setThird(null); setPick3(null); }, []);
  const close3 = useCallback(() => { setThird(null); setPick3(null); }, []);
  useEffect(() => { setPick2(null); setPickN(null); setThird(null); setPick3(null); }, [ai, di, pair, call, tr]);
  useEffect(() => { setOpen(false); setN2(false); }, [call]);
  // closing puts the focus back on the cell that opened it
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !open && !n2) (mxRef.current?.querySelector<HTMLElement>('td.sel .two-btn') ?? mxRef.current?.querySelector<HTMLElement>('td.sel .cell-btn'))?.focus();
    wasOpen.current = open || n2;
  }, [open, n2]);
  useEffect(() => { setOpen(false); setN2(false); }, [pair]);
  const sides = L && Object.keys(L.chars).length >= 2;
  // the first level ends on the second decision's frame (decision.ts)
  const decide1 = decisionAt(D2, T3, ATTACKS[ai].id, DEFENCES[di].id, tr, call);
  const scene1 = useMemo(() => sides ? sceneOf(ATTACKS[ai], DEFENCES[di], out, L!, false, decide1) : bareScene(out.plan), [sides, ai, di, out, L, decide1]);
  // the second step takes over from the first level on its decision frame (second.ts secondScene, secondsim.ts sceneFrom):
  // that first level ends on the decision itself, never on the verdict's later hit (engine.ts atDecision)
  const join1 = useMemo(() => sides && decide1 != null ? sceneOf(ATTACKS[ai], DEFENCES[di], out, L!, false, decide1, true) : null, [sides, ai, di, out, L, decide1]);
  const scene2 = useMemo(() => pick2 && D2 && st2 ? secondSceneOf(D2, st2, pick2[0], pick2[1], L, DEFENCES[di].id, tr, join1) : null,
    [pick2, D2, st2, L, di, tr, join1]);
  // the new second step: the cell's own first step, then the step as measured, from its start
  const sceneN = useMemo(() => pickN && T3 && nb && sides ? stepScene(T3, L, nb, pickN[0], pickN[1], scene1, out.rows, startOf(T3.bases[nb])) : null,
    [pickN, T3, nb, sides, L, scene1, out]);
  // the third step: the second step's scene (its cell picked), cut where that cell's sides are
  // first free again
  const scene3 = useMemo(() => {
    if (!third || !pick3 || !T3 || !sides) return null;
    if (third.via === 'two') {
      const c = pick2 && D2 && st2 ? D2.states[st2]?.cells[pick2[0]]?.[pick2[1]] : null;
      if (!scene2 || !c?.free || c.free.ryu == null || c.free.magneto == null) return null;
      return stepScene(T3, L, third.b, pick3[0], pick3[1], scene2, scene2.rows, Math.min(c.free.ryu, c.free.magneto));
    }
    const c = pickN && nb ? T3.bases[nb]?.cells[pickN[0]]?.[pickN[1]] : null;
    if (!sceneN || !c?.free || c.free.ryu == null || c.free.magneto == null) return null;
    return stepScene(T3, L, third.b, pick3[0], pick3[1], sceneN, sceneN.rows, Math.min(c.free.ryu, c.free.magneto));
  }, [third, pick3, T3, sides, pick2, D2, st2, scene2, pickN, nb, sceneN, L]);
  const scene = scene3 ?? sceneN ?? scene2 ?? scene1;
  const rowsNow = scene3 ? scene3.rows : sceneN ? sceneN.rows : scene2 ? scene2.rows : out.rows;
  const counts = { R: 0, M: 0, N: 0 };
  grid.forEach((row, r) => cols.forEach(k => { const c = row[k]; counts[(sub(r, k) ?? sub3(r, k) ?? (tr ? c.on : c.off)).side]++; }));
  const settings: Setting[] = [
    { id: 'tr', label: 'True Reversals', on: tr, set: setTr, hint: 'True Reversals',
      desc: tr ? 'A special or hyper pressed in the get-up\'s last 10 frames comes out on the first free frame (tools/true_reversal.py).'
        : 'Off: the original game. A special pressed during the get-up is refused, so a reversal needs the exact first free frame.' },
    ...(classic ? [{ id: 'call', label: 'Ryu calls Captain Commando', on: call, set: setCall, hint: 'Ryu calls Captain Commando',
      desc: <>Every row also calls Captain Commando (Captain Corridor, β) in the get-up: he jumps in on frame 1 and lands on 23,
        and looks at Ryu only then: if Ryu is in hit stun, knocked down or being thrown on that frame, Captain leaves without
        attacking; otherwise the Corridor starts and plays out whatever happens to Ryu after, reaching Magneto on frame 37.
        A single light hit on frame 1 leaves Ryu free again on 23, so the Corridor still comes. Every cell is measured
        in the game.</> }] : [{ id: 'own', label: 'The attacker\'s own setups', on: own, set: setOwn, hint: 'own setups',
      desc: own ? 'Each attacker\'s own setups, in theory; ≈ marks assumed timing.' : 'Off: Magneto\'s setups for every attacker, checked in the game against Ryu.' }]),
    { id: 'bad', label: 'Show bad options (mistimed setups)', on: bad, set: setBad, hint: 'bad options shown',
      desc: 'The attacker\'s mistimed setups (a meaty that comes late, a throw before the defender can be thrown), as extra columns.' },
  ];

  return <div className="explorer">
    {(() => { const gear = <SettingsGear items={settings} idle={classic ? 'Original game · no assist call' : 'Original game · Magneto\'s setups'} />;
      return headerSlot ? createPortal(gear, headerSlot) : gear; })()}
    {PICK_PAIRS && <CharPick att={pair[0]} def={pair[1]} set={(a, d) => setPair([a, d])} />}
    {classic ? <>
    <div className="legend"><span className="R">Ryu hits: {counts.R}</span><span className="M">Magneto hits: {counts.M}</span><span className="N">Neutral: {counts.N}</span></div>
    <div className="ex-main">
      <div className="mx-area">
      <div className="matrix" ref={mxRef} inert={(open && !!D2 && !!st2) || (n2 && !!nb)}>
        <table className="mx">
          <thead><tr className="grp"><th />{groups.map(([b, n]) => <th key={String(b)} colSpan={n} className={b ? 'bad' : ''}>
            {b ? 'Bad options: late or mistimed' : 'Magneto\'s options'}</th>)}</tr>
          <tr><th className="corner">Ryu ↓ / Magneto → <Info title="Reading the matrix">
        <p>Ryu is knocked down, and Magneto times each option to land on <b>Ryu's first free frame</b> (a meaty), or waits.
          Rows are Ryu's choices, columns Magneto's. Green means Ryu hits or throws, red means Magneto does, and amber is neutral,
          with nobody hit (a blocked cell names who is ahead on block). <i>TR</i> marks a cell that changes with True Reversals.
          A <span className="two-mark">2</span> opens the second step, where both choose again because the first step isn't
          neutral (a blocked light, a jump out of the meaty, a long lead close enough to act on). A{' '}
          <span className="two-mark">3</span> opens the third, the last.</p>
        <p>{NEUTRAL_RULE}</p>
        <p>The columns are Magneto's own options. Most characters have no air dash, so no tri-jump and no cross-up, and some
          have options he lacks (an instant overhead, a standing overhead){PICK_PAIRS ? ': pick two other characters above to see theirs' : ''}.</p>
        <p><b>Bad options</b> are Magneto's mistakes (a meaty that comes late, or a throw pressed before Ryu can be thrown). The
          settings gear shows them as the last columns, apart on the right, to show what Ryu gets when the setup is off.</p>
        <p>A cell with a <span className="two-mark">2</span> is a light Ryu blocks, or a jump out of the meaty: both choose
          again, and the cell shows how that <b>second step</b> comes out. A light that hits is decided in its cell (its chain combos).</p>
        <p>No column for the <b>empty tri-jump</b> (a super jump, an air dash down-forward and a low as he lands): it can't land
          in time. The air dash comes out 10 frames into the super jump at the earliest and lasts 23 frames, ending 16 dots (34
          units) up, and he then falls for 10 frames: from a super jump on his first free frame after the slam, Magneto lands on
          Ryu's frame 19 at the earliest (measured). A low from there is a late low, not a wake-up setup.</p>
      </Info></th>{cols.map(k => { const a = ATTACKS[k]; return <th key={a.id} className={(k === ai ? 'sel' : '') + (a.bad ? ' bad' : '') + (k === firstBad ? ' gap' : '')} title={a.desc}>
            <button type="button" onClick={() => setPick([di, k])}>{a.short}</button></th>; })}</tr></thead>
          <tbody>{DEFENCES.map((d, r) => <tr key={d.id}>
            <th className={r === di ? 'sel' : ''} title={d.desc}><button type="button" onClick={() => setPick([r, ai])}>{d.short}</button></th>
            {cols.map(k => {
              const a = ATTACKS[k], c = grid[r][k], o = tr ? c.on : c.off, chg = c.on.side !== c.off.side, s2 = sub(r, k) ?? sub3(r, k), isN = !sub(r, k) && !!s2;
              const st = stOf(k, r), after = st && D2?.states[st]?.kind === 'hit' ? ', after the hit' : ', after the block';
              const say = s2 ? `${o.title} Second step${isN ? '' : after}: ${s2.text}` : o.title;
              return <td key={a.id} className={(s2 ? s2.side + ' two' : o.side) + (r === di && k === ai ? ' sel' : '') + (k === firstBad ? ' gap' : '')}
                title={`${d.name} vs ${a.name}: ${say}`} onClick={e => { if (e.target === e.currentTarget) choose(r, k); }}>
                <button type="button" className="cell-btn" aria-label={`${d.name} against ${a.name}: ${say}`} aria-pressed={r === di && k === ai} onClick={() => choose(r, k)}>
                  {s2 ? <><span className="st2">{s2.head}</span><span className="tail2">{s2.tail}</span></> : o.short}{chg && <span className="chg">TR</span>}</button>
                {s2 && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the second step: ${d.name} against ${a.name}`}
                  title="Open the second step" onClick={e => { e.stopPropagation(); if (isN) { setPick([r, k]); setN2(true); } else openSecond(r, k); }}>2</button>}</td>;
            })}
          </tr>)}</tbody>
        </table>
        <div className="picked">
          <div className="o"><span className="who">Magneto</span><b>{ATTACKS[ai].name}</b>{ATTACKS[ai].desc}</div>
          <div className="o"><span className="who">Ryu</span><b>{DEFENCES[di].name}</b>{DEFENCES[di].desc}</div>
        </div>
        <p className="sub">Pick a row or column heading to read its option here.</p>
      </div>
      {open && D2 && st2 && !third && <SecondOverlay D={D2} st={st2} title={`${DEFENCES[di].name} against ${ATTACKS[ai].name}`} onClose={close} pick={pick2} setPick={setPick2}
        third={T3 ? (m, r) => twoNext(T3, st2, m, r) : undefined} onThird={(m, r) => { const b = T3 && twoNext(T3, st2, m, r); if (b) { setThird({ b, via: 'two' }); setPick3(null); } }} />}
      {n2 && T3 && nb && !third && <StepOverlay T={T3} b={nb} title={`${DEFENCES[di].name} against ${ATTACKS[ai].name}`} onClose={closeN} pick={pickN} setPick={setPickN}
        onNext={(m, r) => { const b = T3.bases[nb]?.cells[m]?.[r]?.next; if (b) { setThird({ b, via: 'new2' }); setPick3(null); } }} />}
      {third && T3 && <StepOverlay T={T3} b={third.b} title={`${DEFENCES[di].name} against ${ATTACKS[ai].name}, then ${third.via === 'two'
        ? (pick2 && D2 && st2 ? `${D2.ryu[pick2[1]]} against ${mag2Name(D2, st2, pick2[0])}` : '')
        : (pickN && nb ? `${ryuName(T3, pickN[1])} against ${magName(T3, nb, pickN[0])}` : '')}`}
        onClose={third.via === 'two' ? close : closeN} onBack={close3} pick={pick3} setPick={setPick3} />}
      </div>
      <div className="panel">
        <h3>{DEFENCES[di].name} <span className="sub">against</span> {ATTACKS[ai].name}{' '}
          {/* why the cell comes out as it does: the rules and measurements behind it */}
          <Info title={`${DEFENCES[di].name} against ${ATTACKS[ai].name}`}>
            <ul className="why">{out.why.map((w, k) => <li key={k}>{w}</li>)}</ul>
          </Info></h3>
        {st2 && <div className="step-of">Step 1, the light</div>}
        <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${SIDE[out.side]}: ${out.title}`}</div>
        {st2 && sv && <>
          <div className="step-of">Step 2, after the {D2?.states[st2]?.kind === 'hit' ? 'hit' : 'block'} (the cell's colour)</div>
          <div className={'verdict ' + sv.side}>{sv.text}</div>
        </>}
        {nb && nv && T3 && <>
          <div className="step-of">Step 2, {T3.bases[nb].title} (the cell's colour)</div>
          <div className={'verdict ' + nv.side}>{nv.text}</div>
        </>}
        {scene2 && D2 && st2 && pick2 && !scene3 && <div className="step-of">Playing step 2: {D2.ryu[pick2[1]]} against {mag2Name(D2, st2, pick2[0])}
          {' '}<button type="button" className="open2" onClick={() => setPick2(null)}>Back to step 1</button></div>}
        {sceneN && T3 && nb && pickN && !scene3 && <div className="step-of">Playing step 2: {ryuName(T3, pickN[1])} against {magName(T3, nb, pickN[0])}
          {' '}<button type="button" className="open2" onClick={() => setPickN(null)}>Back to step 1</button></div>}
        {scene3 && T3 && third && pick3 && <div className="step-of">Playing step 3: {ryuName(T3, pick3[1])} against {magName(T3, third.b, pick3[0])}
          {' '}<button type="button" className="open2" onClick={() => setPick3(null)}>Back to step 2</button></div>}
        <Player scene={scene} rows={rowsNow} who="Ryu"
          note={L?.fromDisc ? 'frame data read from the disc' : undefined}
          stage={sides ? undefined : <div className="nostage">{failed || L
            ? <>No sprites beside this page, so no one is drawn: they are the game's art, made from your own disc. Run <code>python
              tools/sprite_dump.py</code> and open <code>docs/design.html</code> from the repo.</>
            : 'Loading the sprites…'}</div>} />
      </div>
    </div>
    </> : <PairTabs att={pair[0]} def={pair[1]} tr={tr} own={own} bad={bad} Shared={p => <PairExplorer {...p} />} />}
  </div>;
}
