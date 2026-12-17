/* The wake-up explorer for any two characters: who sets up and who wakes up. Magneto against Ryu
   is the explorer itself (Explorer.tsx, with its scenes); every other pair is worked out by
   allchars.ts from both characters' frame and box data: read from the disc data beside the page
   when it is there, else from profiles.json (made by tests/autotest/wakeup_all.ts). */
import { useEffect, useMemo, useState } from 'react';
import { inflate, loadChar, loadShared } from '../moves/model';
import { Info } from './parts';
import { Player } from './Player';
import { shownOption } from './Settings';
import { pairScene, type Cast } from './pairscene';
import { PLAYABLE, PSYLOCKE, matrixOf, moveOf, nameOf, profileOf, slugOf, withMeasured, type Cell, type Measured, type MoveInfo, type Profile } from './allchars';

export const MAGNETO_ID = 0x2C, RYU_ID = 0x00;
/** the attackers whose scenes are drawn: Magneto and Sentinel, every scene of theirs checked
 *  against every defender (box contacts, places, frames). pairScene takes any attacker; the
 *  others are added here once their scenes have been checked */
const SCENE_ATTACKERS = new Set([MAGNETO_ID, 0x34]);
/** the attackers the picker offers: those whose scenes are drawn */
export const PICK_ATTACKERS = [...SCENE_ATTACKERS];
const BY_NAME = [...PLAYABLE].sort((a, b) => nameOf(a).localeCompare(nameOf(b)));

/** the two pickers: the attacker from PICK_ATTACKERS, the defender anyone, each marked tested (some
 *  of the pair's cells played in Flycast: profiles.json measured; Magneto against Ryu, the traced
 *  explorer) or theory (worked out from the two characters' data only) */
export function CharPick({ att, def, set }: { att: number; def: number; set: (a: number, d: number) => void }) {
  const [measured, setMeasured] = useState<Measured | null>(null);
  useEffect(() => { fromBundle().then(b => setMeasured(b.measured ?? null)).catch(() => null); }, []);
  const tested = (a: number, d: number) => a === MAGNETO_ID && d === RYU_ID || !!measured?.[`${slugOf(a)}|${slugOf(d)}`];
  const sel = (v: number, ids: number[], on: (x: number) => void, label: string, mark?: (i: number) => string) =>
    <label className="pick">{label}
      <select value={v} onChange={e => on(+e.target.value)}>
        {ids.map(i => <option key={i} value={i}>{nameOf(i)}{mark ? ` · ${mark(i)}` : ''}</option>)}
      </select></label>;
  const reset = att !== MAGNETO_ID || def !== RYU_ID, swaps = PICK_ATTACKERS.includes(def);
  return <div className="ex-pairs">
    {sel(att, PICK_ATTACKERS.slice().sort((a, b) => nameOf(a).localeCompare(nameOf(b))), a => set(a, def), 'Sets up')}
    <button type="button" className="swap" disabled={!swaps} onClick={() => set(def, att)}
      title={swaps ? 'Swap the two characters' : 'Only Magneto and Sentinel can set up so far'} aria-label="Swap the two characters">⇄</button>
    {sel(def, BY_NAME, d => set(att, d), 'Wakes up', d => measured ? tested(att, d) ? 'tested' : 'theory' : '…')}
    {reset && <button type="button" className="swap" onClick={() => set(MAGNETO_ID, RYU_ID)}>Magneto against Ryu</button>}
    <span className="exptag" title="Other pairs are early. Magneto and Sentinel can set up so far. Tested: some of the pair's cells were played in the game; theory: worked out from the two characters' data only">Alpha</span>
  </div>;
}

interface Bundle { psy: MoveInfo | null; chars: Profile[]; measured?: Measured }
let bundled: Promise<Bundle> | null = null;
const fromBundle = () => bundled ??= import('./profiles.json').then(m => (m.default ?? m) as unknown as Bundle);

/** a character's profile: from the disc data when it is beside the page, else the bundled one */
async function profile(id: number): Promise<{ p: Profile | null; disc: boolean }> {
  await loadShared();
  const C = await loadChar(id).catch(() => null);
  const b = await fromBundle().catch(() => null);
  // the measured knockdown timing (who is free when after his sweep) comes from the bundle either way
  const kd = b?.chars.find(c => c.id === id)?.kd ?? null;
  if (C) return { p: { ...profileOf(C, window.MVC2_NORMALS?.[id], window.MVC2_MOVE_LIST?.[id]), kd }, disc: true };
  return { p: b?.chars.find(c => c.id === id) ?? null, disc: false };
}
async function psyBlade(): Promise<MoveInfo | null> {
  const C = await loadChar(PSYLOCKE).catch(() => null);
  if (C) return moveOf(C, 'Psy-Blade', [[21, 12]], 60);
  return (await fromBundle().catch(() => null))?.psy ?? null;
}

/** a character's sprites for the Duel canvas (docs/sprites/PLxx.js, made from the user's own disc) */
const casts = new Map<number, Promise<Cast | null>>();
function castOf(id: number): Promise<Cast | null> {
  if (!casts.has(id)) casts.set(id, (async () => {
    await loadShared();
    const C = await loadChar(id).catch(() => null);
    return C ? { C, pix: await inflate(C.pixels) } : null;
  })().catch(() => null));
  return casts.get(id)!;
}

const BASIS = {
  data: 'Settled by these two characters\' frame or box data.',
  rule: 'Settled by a rule of the game\'s code, the same for every character.',
  inferred: 'A guess: missing data, an assumed spacing, or a rule carried over from Magneto and Ryu.',
  measured: 'Measured in the game: the side free first acted out its punish, and it landed.',
};

/** bad: show the attacker's bad options (mistimed setups) */
export function PairExplorer({ att, def, tr, bad }: { att: number; def: number; tr: boolean; bad: boolean }) {
  const [P, setP] = useState<{ A: Profile; D: Profile; psy: MoveInfo | null; disc: boolean } | null | 'none'>(null);
  const [pick, setPick] = useState<[number, number]>([0, 0]);
  useEffect(() => {
    let live = true; setP(null);
    Promise.all([profile(att), profile(def), psyBlade()]).then(([a, d, psy]) => {
      if (!live) return;
      setP(a.p && d.p ? { A: a.p, D: d.p, psy, disc: a.disc && d.disc } : 'none');
    });
    return () => { live = false; };
  }, [att, def]);
  const [measured, setMeasured] = useState<Measured | null>(null);
  useEffect(() => { fromBundle().then(b => setMeasured(b.measured ?? null)).catch(() => null); }, []);
  const M = useMemo(() => P && P !== 'none' ? withMeasured(matrixOf(P.A, P.D, P.psy), measured) : null, [P, measured]);
  // the sprites of both characters and Psylocke: null while loading, 'none' when they are not beside the page
  const [cast, setCast] = useState<{ A: Cast; D: Cast; psy: Cast | null } | null | 'none'>(null);
  useEffect(() => {
    let live = true; setCast(null);
    if (!SCENE_ATTACKERS.has(att)) { setCast(null); return; }
    Promise.all([castOf(att), castOf(def), castOf(PSYLOCKE)]).then(([a, d, p]) => { if (live) setCast(a && d ? { A: a, D: d, psy: p } : 'none'); });
    return () => { live = false; };
  }, [att, def]);
  const sel = useMemo(() => {
    if (!P || P === 'none' || !M) return null;
    const As = M.attacks.filter(o => shownOption(o, bad));
    const di = Math.min(pick[0], M.defences.length - 1), ai = Math.min(pick[1], As.length - 1), d = M.defences[di].id, a = As[ai].id;
    return M.cells.find(c => c.d === d && c.a === a && c.tr === (tr && d === 'srk')) ?? null;
  }, [P, M, pick, tr, bad]);
  const drawn = SCENE_ATTACKERS.has(att);
  const scene = useMemo(() => {
    if (!drawn || !sel || !cast || cast === 'none' || !P || P === 'none' || !M) return null;
    try { return pairScene(sel, P.A, P.D, M.pair, P.psy, cast); } catch (e) { console.error(e); return null; }
  }, [drawn, sel, cast, P, M]);
  if (P === 'none') return <div className="nodata">Neither the disc data nor the bundled profiles are beside this page: this pair can't be worked out.</div>;
  if (!P || !M) return <div className="nodata">Reading both characters…</div>;
  const an = P.A.name, dn = P.D.name;
  const cellOf = (d: string, a: string, on: boolean): Cell => M.cells.find(c => c.d === d && c.a === a && c.tr === (on && d === 'srk'))!;
  // the bad options (mistimed setups) only when the settings gear shows them
  const A = M.attacks.filter(o => shownOption(o, bad)), D = M.defences;
  const grid = D.map(({ id: d }) => A.map(a => ({ on: cellOf(d, a.id, true), off: cellOf(d, a.id, false) })));
  const di = Math.min(pick[0], grid.length - 1), ai = Math.min(pick[1], A.length - 1), c = grid[di][ai], out = tr ? c.on : c.off;
  const counts = { R: 0, M: 0, N: 0 }, basis = { data: 0, rule: 0, inferred: 0, measured: 0 };
  grid.forEach(r => r.forEach(x => { const o = tr ? x.on : x.off; counts[o.side]++; basis[o.basis]++; }));
  const side = (s: Cell['side']) => s === 'R' ? dn : s === 'M' ? an : 'Neutral';
  // the bad options (late or mistimed) sit last, behind a dashed line, as in Explorer.tsx
  const firstBad = A.findIndex(a => a.bad), nGood = firstBad < 0 ? A.length : firstBad;
  const groups: [boolean, number][] = [[false, nGood], ...(nGood < A.length ? [[true, A.length - nGood] as [boolean, number]] : [])];
  const gap = (k: number) => (k === firstBad ? ' gap' : '');
  return <>
    <div className="legend"><span className="R">{dn} hits: {counts.R}</span><span className="M">{an} hits: {counts.M}</span><span className="N">Neutral: {counts.N}</span>
      <Info title="Reading the matrix">
        <p>{dn} is knocked down; {an} times each option to land on <b>{dn}'s first free frame</b>, or waits. Green: {dn}
          hits or throws; red: {an} does; amber: neutral, nobody hit (a blocked cell names who is ahead on block). Hatched: a guess.
          Each cell's details say whether it was <b>tested</b> in the game or is <b>theory</b>.</p>
        <p>{an}'s partner is Psylocke (her α assist) for every pair. The columns are {an}'s own options: not every character has
          Magneto's, and some have ones he lacks.</p>
        <p>Each cell says how it is settled: <b>data</b> ({BASIS.data.toLowerCase()}), a <b>rule</b> ({BASIS.rule.toLowerCase()}),
          <b> measured</b> ({BASIS.measured.toLowerCase()}), or a hatched <b>guess</b> ({BASIS.inferred.slice(9)}).</p>
        <p>{P.disc ? 'Read from the disc data beside this page.' : 'From the profiles bundled with the page (tests/autotest/wakeup_all.ts).'} Each
          cell lists the moves and numbers it was settled from: {basis.data} from data, {basis.rule} by a rule, {basis.inferred} guessed{basis.measured ? `, ${basis.measured} measured` : ''}.</p>
        {drawn && <p>The scene is staged from the verdict and both characters' moves, boxes and jump arcs (pairscene.ts): where
          they meet is placed from their boxes; walks and knock-backs are approximate.</p>}
        {M.lacks.length > 0 && <><p>Options {an} doesn't have here:</p>
          <ul>{M.lacks.map(l => <li key={l.id}><b>{l.name.replace(/: none.*/, '')}</b>: {l.why}.</li>)}</ul></>}
        {M.dLacks.map(l => <p key={l.id}>No row for {dn}'s <b>{l.name.toLowerCase()}</b>: {l.why}.</p>)}
      </Info></div>
    <div className="ex-main">
      <div className="matrix">
        <table className="mx">
          <thead><tr className="grp"><th />{groups.map(([bad, n]) => <th key={String(bad)} colSpan={n} className={bad ? 'bad' : ''}>
            {bad ? 'Bad options: late or mistimed' : `${an}'s options`}</th>)}</tr>
          <tr><th>{dn} ↓ / {an} →</th>{A.map((a, k) => <th key={a.id} className={(k === ai ? 'sel' : '') + (a.bad ? ' bad' : '') + gap(k)} title={a.name}>
            <button type="button" onClick={() => setPick([di, k])}>{a.short}</button></th>)}</tr></thead>
          <tbody>{D.map((d, r) => <tr key={d.id}>
            <th className={r === di ? 'sel' : ''} title={d.name}><button type="button" onClick={() => setPick([r, ai])}>{d.short}</button></th>
            {A.map((a, k) => {
              const x = grid[r][k], o = tr ? x.on : x.off, chg = x.on.side !== x.off.side;
              return <td key={a.id} className={o.side + (o.basis === 'inferred' ? ' guess' : o.basis === 'measured' ? ' meas' : '') + (r === di && k === ai ? ' sel' : '') + gap(k)} onClick={() => setPick([r, k])}
                title={`${d.name} vs ${a.name}: ${o.title} (${o.basis})`} aria-label={`${d.name} against ${a.name}: ${o.title}`} role="button" tabIndex={0}
                onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPick([r, k]); } }}>
                {o.short}{chg && <span className="chg">TR</span>}</td>;
            })}
          </tr>)}</tbody>
        </table>
        <div className="picked">
          <div className="o"><span className="who">{an}</span><b>{A[ai].name}</b></div>
          <div className="o"><span className="who">{dn}</span><b>{D[di].name}</b></div>
        </div>
      </div>
      <div className="panel">
        <h3>{D[di].name} <span className="sub">against</span> {A[ai].name}{' '}
          {out.basis === 'measured' ? <span className="tt tested" title="Played in the game">tested</span>
            : <span className="tt theory" title="Worked out from the two characters' data">theory</span>}{' '}
          <Info title={`${D[di].name} against ${A[ai].name}`}>
            <div className={'basis ' + out.basis}><b>{out.basis}</b> {BASIS[out.basis]}</div>
            <ul className="why">{out.why.map((w, k) => <li key={k}>{w}</li>)}</ul>
            {out.uses.length > 0 && <div className="frames">Settled from:
              <ul className="why">{out.uses.map((u, k) => <li key={k}>{u}</li>)}</ul></div>}
          </Info></h3>
        <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${side(out.side)}: ${out.title}`}</div>
        {scene ? <Player scene={scene} who={dn} /> : <div className="nodata">{!drawn
          ? <>Scenes are drawn with Magneto or Sentinel as the attacker. The verdict comes from both characters' numbers.</>
          : cast === 'none'
          ? <>No sprites beside this page, so no scene: they are the game's art, made from your own disc. Run <code>python
            tools/sprite_dump.py</code> and open <code>docs/design.html</code> from the repo.</>
          : cast ? 'This cell has no scene.' : 'Loading the sprites…'}</div>}
      </div>
    </div>
  </>;
}
