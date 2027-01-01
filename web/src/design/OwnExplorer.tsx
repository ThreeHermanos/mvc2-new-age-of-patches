/* The wake-up explorer for every pair but Magneto against Ryu: who sets up and who wakes up, the
   columns every attacker has (allchars.ts) and beside them the picked attacker's own (ownsets.ts):
   flight, command grabs, projectiles, dives, air dashes and jump-ins where he has them, each kept
   only if the knockdown he really has gives him the time. Magneto against Ryu (Explorer.tsx) adds
   the same own columns to its table with useOwnPair and OwnPanel. */
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { loadTraced } from './traced';
import { PENDING, PSYLOCKE, TR_ROWS, slugOf, tagPartnerOf, type Measured, type MoveInfo, type Profile } from './allchars';
import type { AttackerSet, XCell } from './attackers';
import { ownSetOf } from './ownadapter';
import { loadAttCells, type Extras, type OwnMatrix } from './ownsets';
import { Info } from './parts';
import { castOf, MAGNETO_ID, RYU_ID, SCENE_ATTACKERS } from './Pairs';
import { shownScene, type Casts } from './pairplay';
import { Player } from './Player';
import { shownOption } from './Settings';
import { afterOf, OwnStep, SECOND, stateOf, useSecond, useSecondScene, verdictOf } from './OwnSecond';
import type { PairScene } from './pairscene';
import { firstDecision } from './decided';
import { aheadSays, cellLabel, LABEL } from './labels';
import { ClockLine, ClockTag, useClock } from './clock';

interface Bundle { psy: MoveInfo | null; chars: Profile[]; measured?: Measured }
let bundled: Promise<Bundle> | null = null;
const fromBundle = () => bundled ??= import('./profiles.json').then(m => (m.default ?? m) as unknown as Bundle);
let extras: Promise<Extras | null> | null = null;
const fromExtras = () => extras ??= import('./ownsets.json').then(m => ((m.default ?? m) as unknown as { moves: Extras }).moves, () => null);

const BASIS: Record<XCell['basis'], string> = {
  data: 'Settled by this pair\'s own frame or box data.',
  rule: 'Settled by a rule of the game\'s code that holds for every character.',
  inferred: 'Theory, not tested in the game: a guess from the data, an assumed approach, or a rule carried over from Magneto and Ryu.',
  measured: 'Measured in the game.',
};

type Pair = { set: AttackerSet & { own: OwnMatrix }; own: OwnMatrix; A: Profile; D: Profile; psy: MoveInfo | null; X: Extras | null };
/** a pair worked out from the bundled profiles, with the sprites its scenes are drawn from: null while
 *  they load, 'none' where they aren't there. on: false loads nothing (hooks can't be skipped) */
export function useOwnPair(att: number, def: number, on = true, call = false) {
  const [S, setS] = useState<Pair | null | 'none'>(null);
  useEffect(() => {
    let live = true; setS(null);
    if (!on) return;
    Promise.all([fromBundle(), fromExtras(), loadAttCells(slugOf(att))]).then(([b, X]) => {
      if (!live) return;
      const A = b.chars.find(c => c.id === att), D = b.chars.find(c => c.id === def);
      if (!A || !D) { setS('none'); return; }
      const set = ownSetOf(A, D, b.psy, X, b.measured, call);
      setS({ set, own: set.own, A, D, psy: b.psy, X });
    }, () => live && setS('none'));
    return () => { live = false; };
  }, [att, def, on, call]);
  const [cast, setCast] = useState<Casts | null | 'none'>(null);
  useEffect(() => {
    let live = true; setCast(null);
    if (!on || !SCENE_ATTACKERS.has(att)) return;
    Promise.all([castOf(att), castOf(def), castOf(PSYLOCKE), loadTraced(slugOf(att), att === MAGNETO_ID && def === RYU_ID && !call ? 'ryu_real' : slugOf(def), call)]).then(([a, d, p, traced]) => {
      if (!live) return;
      if (!a || !d) { setCast('none'); return; }
      setCast({ A: a, D: d, psy: p, traced });
      // (the raw tag's partner last: only that row needs him)
      castOf(tagPartnerOf(def)).then(cap => { if (live && cap) setCast({ A: a, D: d, psy: p, traced, cap }); });
    });
    return () => { live = false; };
  }, [att, def, on, call]);
  return { S, cast };
}

/** the picked cell of a pair: its verdict, why, and its scene (the shared columns as pairplay.ts draws
 *  them, the attacker's own from their kind). scene2: its second step's, played instead; children: said under the verdict; whole: the scene
 *  plays on past the cell's first decision (the Guaranteed outcome setting) */
export function OwnPanel({ P, cast, a, d, tr, note, title, scene2, children, whole = false }: { P: Pair; cast: Casts | null | 'none'; a: string; d: string; tr: boolean; note?: string; title?: string; scene2?: PairScene | null; children?: ReactNode; whole?: boolean }) {
  const { set, own } = P, A = set.attacks.find(x => x.id === a)!, D = set.defences.find(x => x.id === d)!, an = set.attacker.name, dn = set.defender.name;
  const out = set.judge(a, d, tr), head = title ?? D.name;
  const o = own.attacks.find(z => z.id === a), c = own.cells.find(z => z.a === a && z.d === d && z.tr === (tr && TR_ROWS.has(d)));
  const scene1 = useMemo(() => {
    if (!cast || cast === 'none' || !o || !c) return null;
    try { return shownScene(o, c, P.A, P.D, P.psy, P.X, cast); } catch (e) { console.error(e); return null; }
  }, [P, cast, o, c]);
  // (by the pair's own cell, as traced_check.ts reads it: judge's copy drops the frames of a trade, an armour break and a block)
  const cut = useMemo(() => scene1 && c && !whole ? firstDecision(scene1, c) : scene1, [scene1, whole, c]);
  const scene = scene2 ?? cut, side = out.side === 'R' ? dn : an;
  return <div className="panel">
    <h3>{head} <span className="sub">against</span> {A.name}{' '}
      {out.basis === 'measured' ? <span className="tt tested" title="Played in the game">tested</span>
        : <span className="tt theory" title="Worked out from the two characters' data">theory</span>}{' '}
      <Info title={`${head} against ${A.name}`}>
        <div className={'basis ' + out.basis}><b>{out.basis === 'inferred' ? 'theory' : out.basis}</b> {BASIS[out.basis]}</div>
        <ul className="why">{out.why.map((w, k) => <li key={k}>{w}</li>)}{note && <li>{note}</li>}</ul>
        {out.ev.why && <p>{out.ev.why}</p>}
        {!!c?.uses.length && <div className="frames">Settled from:
          <ul className="why">{c.uses.map((u, k) => <li key={k}>{u}</li>)}</ul></div>}
      </Info></h3>
    <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${side}: ${out.title}`}{aheadSays(out) && `.${aheadSays(out)}`}</div>
    {children}
    {scene ? <Player scene={scene} who={dn} /> : <div className="nodata">{cast === 'none'
      ? <>No sprites beside this page, so no scene: they are the game's art, made from your own disc. Run <code>python
        tools/sprite_dump.py</code> and open <code>docs/design.html</code> from the repo.</>
      : cast ? 'This cell has no scene.' : 'Loading the sprites…'}</div>}
  </div>;
}

/** bad: show the attacker's bad options (mistimed setups); call: the defender calls his assist in every row; best: each cell shows where
 *  its second step ends (the Guaranteed outcome setting) */
export function OwnExplorer({ att, def, tr, bad, call, best = false }: { att: number; def: number; tr: boolean; bad: boolean; call: boolean; best?: boolean }) {
  const { S, cast } = useOwnPair(att, def, true, call);
  const [pick, choose] = useState<[number, number]>([0, 0]);
  // the second step (OwnSecond.tsx): its overlay, and the pick in it
  const T2 = useSecond(slugOf(att), slugOf(def), SECOND.has(slugOf(att)) && !(att === MAGNETO_ID && def === RYU_ID), call);
  const skip = useClock(slugOf(att), slugOf(def));
  const [open, setOpen] = useState(false), [pick2, setPick2] = useState<[string, string] | null>(null);
  const setPick = (p: [number, number]) => { choose(p); setPick2(null); setOpen(false); };
  const close = useCallback(() => setOpen(false), []);
  useEffect(() => { setPick2(null); setOpen(false); }, [att, def, tr, call]);
  const shownA = S && S !== 'none' ? S.set.attacks.filter(a => shownOption(a, bad)) : [], shownD = S && S !== 'none' ? S.set.defences : [];
  const st = shownA.length ? stateOf(T2, shownA[Math.min(pick[1], shownA.length - 1)].id, shownD[Math.min(pick[0], shownD.length - 1)].id, tr) : null;
  const S2 = st && T2 ? T2.states[st] : null, name2 = S && S !== 'none' ? S.D.name : '', name1 = S && S !== 'none' ? S.A.name : '', V2 = S2 ? verdictOf(S2, name2, name1) : null;
  const p2 = pick2 ?? (best ? V2?.pick ?? null : null), scene2 = useSecondScene(T2, st, p2, cast, name2, name1);
  const grid = useMemo(() => {
    if (!S || S === 'none') return null;
    const { set } = S;
    return set.defences.map(d => set.attacks.filter(a => shownOption(a, bad)).map(a => ({ on: set.judge(a.id, d.id, true), off: set.judge(a.id, d.id, false) })));
  }, [S, bad]);
  if (S === 'none') return <div className="nodata">The bundled profiles aren't available: this pair can't be worked out.</div>;
  if (!S || !grid) return <div className="nodata">Reading both characters…</div>;
  const { set, own } = S, A = set.attacks.filter(a => shownOption(a, bad)), D = set.defences, an = set.attacker.name, dn = set.defender.name;
  // (no raw tag with an assist on screen: its row isn't a choice with the call on)
  const barred = (r: number) => call && D[r].id === 'tag';
  const di = barred(Math.min(pick[0], D.length - 1)) ? 0 : Math.min(pick[0], D.length - 1), ai = Math.min(pick[1], A.length - 1);
  let pending = 0;
  const counts = { R: 0, M: 0, N: 0, H: 0 }, basis = { data: 0, rule: 0, inferred: 0, measured: 0 };
  /** what a cell's second step comes to (its state is there), shown in the cell with the Guaranteed outcome setting on */
  const later = (r: number, k: number) => { const s = stateOf(T2, A[k].id, D[r].id, tr); return s && T2 ? verdictOf(T2.states[s], dn, an) : null; };
  grid.forEach((r, k) => !barred(k) && r.forEach((x, j) => { const o = tr ? x.on : x.off; if (o.short === PENDING) { pending++; return; } const v = best ? later(k, j) : null; counts[v ? v.side : o.side]++; basis[o.basis]++; }));
  const firstBad = A.findIndex(a => a.bad), nGood = firstBad < 0 ? A.length : firstBad;
  const groups: [boolean, number][] = [[false, nGood], ...(nGood < A.length ? [[true, A.length - nGood] as [boolean, number]] : [])];
  const gap = (k: number) => (k === firstBad ? ' gap' : '');
  const assumed = new Map(own.attacks.filter(o => o.assumed?.length).map(o => [o.id, o]));
  const notCovered = own.notCovered;
  return <div className="own">
    <div className="legend"><span className="R">{dn} hits: {counts.R}</span><span className="M">{an} hits: {counts.M}</span><span className="N">Neutral: {counts.N}</span>{counts.H > 0 && <span className="H">Double snapback: {counts.H}</span>}{pending > 0 && <span className="sub">to test: {pending}</span>}
      <span className="sub">from data {basis.data}, a rule {basis.rule}, theory {basis.inferred}{basis.measured ? `, measured ${basis.measured}` : ''}</span>
      <Info title={`${an}'s own setups`}>
        <p>Each column is a setup {an} has after a knockdown: his flight, teleport, command grab, projectile, dive, air dash or jump-in where he has
          one, beside the meaties every character has. A setup is kept only if his own knockdown leaves him free in time to start it. Hatched: theory, not tested in the game.</p>
        {set.knockdowns.map(k => <p key={k.id}>{k.note}</p>)}
        {set.lacks.length > 0 && <><p>Setups {an} can't use here:</p>
          <ul>{set.lacks.map(l => <li key={l.id}><b>{l.name.replace(/: none.*/, '')}</b>: {l.why}</li>)}</ul></>}
        {notCovered.length > 0 && <p>Known gaps, not covered: {notCovered.join('; ')}.</p>}
        {assumed.size > 0 && <><p>≈ These rest on assumed values, not measured for {an}:</p>
          <ul>{[...assumed.values()].map(o => <li key={o.id}><b>{o.short}</b> (timing {o.timing}): {o.assumed!.join('; ')}.</li>)}</ul></>}
      </Info></div>
    <div className="ex-main">
      <div className="mx-area">
      <div className="matrix" inert={open && !!S2}>
        <table className="mx">
          <thead><tr className="grp"><th />{groups.map(([bad, n]) => <th key={String(bad)} colSpan={n} className={bad ? 'bad' : ''}>
            {bad ? 'Bad options' : 'Setups'}</th>)}</tr>
          <tr><th>{dn} ↓ / {an} →</th>{A.map((a, k) => <th key={a.id} className={(k === ai ? 'sel' : '') + (a.bad ? ' bad' : '') + gap(k)} title={a.desc}>
            <button type="button" onClick={() => setPick([di, k])}>{a.short}{assumed.has(a.id) && <span className="asm" title="Rests on assumed values, not measured"> ≈</span>}</button></th>)}</tr></thead>
          <tbody>{D.map((d, r) => <tr key={d.id}>
            <th className={r === di ? 'sel' : ''} title={d.desc}><button type="button" disabled={barred(r)} onClick={() => setPick([r, ai])}>{d.short}</button>{!call && <ClockTag of={skip} d={d.id} tr={tr} />}</th>
            {barred(r) ? <td className="na" colSpan={A.length} title="The raw tag needs every partner off the screen (pl_change_ck).">{LABEL.no}</td> : A.map((a, k) => {
              const x = grid[r][k], o = tr ? x.on : x.off, chg = x.on.side !== x.off.side, n = later(r, k), v = best ? n : null;
              return <td key={a.id} className={(v ? v.side : o.side) + (o.basis === 'inferred' ? ' guess' : '') + (n ? ' two' : '') + (r === di && k === ai ? ' sel' : '') + gap(k)} onClick={() => setPick([r, k])}
                title={`${d.name} vs ${a.name}: ${o.title} (${o.basis})${v ? ` ${v.text}${(v.more ?? []).map(x => ` ${x.text}`).join('')}` : ''}`} aria-label={`${d.name} against ${a.name}: ${o.title}${v ? ` ${v.text}${(v.more ?? []).map(x => ` ${x.text}`).join('')}` : ''}`} role="button" tabIndex={0}
                onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPick([r, k]); } }}>
                {v ? v.label : cellLabel(o)}{chg && <span className="chg">TR</span>}
                {n && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the second step: ${d.name} against ${a.name}`} title="Open the second step"
                  onKeyDown={e => e.stopPropagation()} onClick={e => { e.stopPropagation(); setPick([r, k]); setOpen(true); }}>2</button>}</td>;
            })}
          </tr>)}</tbody>
        </table>
        <div className="picked">
          <div className="o"><span className="who">{an}</span><b>{A[ai].name}</b> <Info title={A[ai].name}><p>{A[ai].desc}</p>{assumed.has(A[ai].id) && <p><b>Assumed, not measured:</b> {assumed.get(A[ai].id)!.assumed!.join('; ')}.</p>}</Info></div>
          <div className="o"><span className="who">{dn}</span><b>{D[di].name}</b> <Info title={D[di].name}><p>{D[di].desc}</p></Info></div>
        </div>
      </div>
      {open && S2 && <OwnStep S={S2} dn={dn} an={an} title={`${D[di].name} against ${A[ai].name}`} pick={p2} setPick={setPick2} onClose={close} />}
      </div>
      <OwnPanel P={S} cast={cast} a={A[ai].id} d={D[di].id} tr={tr} scene2={scene2} whole={best}>
        {!call && <ClockLine of={skip} a={A[ai].id} d={D[di].id} tr={tr} dn={dn} title={`${D[di].name} against ${A[ai].name}`} />}
        {best && V2 && <><div className="step-of">Step 2, {afterOf(S2!)}</div><div className={'verdict ' + V2.side}>{V2.text}</div>
          {V2.more?.map(x => <div key={x.pick[0]} className={'verdict ' + x.side}>{x.text}{' '}<button type="button" className="open2" onClick={() => setPick2(x.pick)}>Play it</button></div>)}</>}
        {scene2 && <div className="step-of">Playing both steps{pick2 && <>{' '}<button type="button" className="open2" onClick={() => setPick2(null)}>Back to {best ? 'the guaranteed line' : 'step 1'}</button></>}</div>}
      </OwnPanel>
    </div>
  </div>;
}
