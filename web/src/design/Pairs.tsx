/* The wake-up explorer for any two characters: who sets up and who wakes up. Magneto against Ryu
   is the explorer itself (Explorer.tsx, with its scenes); every other pair is worked out by
   allchars.ts from both characters' frame and box data: read from the disc data beside the page
   when it is there, else from profiles.json (made by tests/autotest/wakeup_all.ts). */
import { useEffect, useMemo, useRef, useState } from 'react';
import { inflate, loadChar, loadShared } from '../moves/model';
import { Duel } from './Duel';
import { pairScene, type Cast } from './pairscene';
import { PLAYABLE, PSYLOCKE, matrixOf, moveOf, nameOf, profileOf, withMeasured, type Cell, type Measured, type MoveInfo, type Profile } from './allchars';

export const MAGNETO_ID = 0x2C, RYU_ID = 0x00;
/** the attackers whose scenes are drawn. pairScene takes any attacker; the others are added here
 *  once their scenes have been checked */
const SCENE_ATTACKERS = new Set([MAGNETO_ID]);
const BY_NAME = [...PLAYABLE].sort((a, b) => nameOf(a).localeCompare(nameOf(b)));

/** the two pickers */
export function CharPick({ att, def, set }: { att: number; def: number; set: (a: number, d: number) => void }) {
  const sel = (v: number, on: (x: number) => void, label: string) =>
    <label className="pick">{label}
      <select value={v} onChange={e => on(+e.target.value)}>
        {BY_NAME.map(i => <option key={i} value={i}>{nameOf(i)}</option>)}
      </select></label>;
  const reset = att !== MAGNETO_ID || def !== RYU_ID;
  return <div className="ex-pairs">
    {sel(att, a => set(a, def), 'Sets up')}
    <button type="button" className="swap" onClick={() => set(def, att)} title="Swap the two characters" aria-label="Swap the two characters">⇄</button>
    {sel(def, d => set(att, d), 'Wakes up')}
    {reset && <button type="button" className="swap" onClick={() => set(MAGNETO_ID, RYU_ID)}>Magneto against Ryu</button>}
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
  data: 'Settled by these two characters\' own frame or box data.',
  rule: 'Settled by a rule of the game\'s code that is the same for every character.',
  inferred: 'A guess: data that is missing, a spacing the setup only assumes, or a rule carried over from Magneto and Ryu.',
  measured: 'Measured in the game by the all-pairs tests: the side free first acted out its punish, and it landed.',
};

export function PairExplorer({ att, def, tr }: { att: number; def: number; tr: boolean }) {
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
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(true);
  const raf = useRef(0);
  const sel = useMemo(() => {
    if (!P || P === 'none' || !M) return null;
    const di = Math.min(pick[0], M.defences.length - 1), ai = Math.min(pick[1], M.attacks.length - 1), d = M.defences[di].id, a = M.attacks[ai].id;
    return M.cells.find(c => c.d === d && c.a === a && c.tr === (tr && d === 'srk')) ?? null;
  }, [P, M, pick, tr]);
  const drawn = SCENE_ATTACKERS.has(att);
  const scene = useMemo(() => {
    if (!drawn || !sel || !cast || cast === 'none' || !P || P === 'none' || !M) return null;
    try { return pairScene(sel, P.A, P.D, M.pair, P.psy, cast); } catch (e) { console.error(e); return null; }
  }, [drawn, sel, cast, P, M]);
  useEffect(() => { setT(0); }, [sel]);
  // play the scene on a loop, at the game's 60 frames a second (as Explorer.tsx)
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
  if (P === 'none') return <div className="nodata">Neither the disc data nor the bundled profiles are beside this page, so this pair can't be worked out.</div>;
  if (!P || !M) return <div className="nodata">Reading both characters…</div>;
  const an = P.A.name, dn = P.D.name;
  const cellOf = (d: string, a: string, on: boolean): Cell => M.cells.find(c => c.d === d && c.a === a && c.tr === (on && d === 'srk'))!;
  const grid = M.defences.map(({ id: d }) => M.attacks.map(a => ({ on: cellOf(d, a.id, true), off: cellOf(d, a.id, false) })));
  const di = Math.min(pick[0], grid.length - 1), ai = Math.min(pick[1], M.attacks.length - 1), c = grid[di][ai], out = tr ? c.on : c.off;
  const counts = { R: 0, M: 0, N: 0 }, basis = { data: 0, rule: 0, inferred: 0, measured: 0 };
  grid.forEach(r => r.forEach(x => { const o = tr ? x.on : x.off; counts[o.side]++; basis[o.basis]++; }));
  const side = (s: Cell['side']) => s === 'R' ? dn : s === 'M' ? an : 'Even';
  const A = M.attacks, D = M.defences;
  // the bad options (late or mistimed) sit last, behind a dashed line, as in Explorer.tsx
  const firstBad = A.findIndex(a => a.bad), nGood = firstBad < 0 ? A.length : firstBad;
  const groups: [boolean, number][] = [[false, nGood], ...(nGood < A.length ? [[true, A.length - nGood] as [boolean, number]] : [])];
  const gap = (k: number) => (k === firstBad ? ' gap' : '');
  return <>
    <p className="lead">{dn} has been knocked down. {an} times each option to land on <b>{dn}'s first free frame</b>, or waits to see what {dn} does
      ({an}'s partner is Psylocke, her α assist, for every pair). The columns are {an}'s own options: not every character has Magneto's,
      and some have ones he lacks. Green means {dn} comes out ahead, red {an}, amber neither. A hatched cell is a guess, not settled by
      data or a rule.</p>
    {M.lacks.length > 0 && <details className="lacks"><summary>{M.lacks.length} option{M.lacks.length > 1 ? 's' : ''} {an} doesn't have here: {M.lacks.map(l => l.name.replace(/:.*/, '')).join(', ')}</summary>
      <ul>{M.lacks.map(l => <li key={l.id}><b>{l.name.replace(/: none.*/, '')}</b>: {l.why}.</li>)}</ul></details>}
    {M.dLacks.map(l => <p key={l.id} className="lacks">No row for {dn}'s <b>{l.name.toLowerCase()}</b>: {l.why}.</p>)}
    <div className="legend"><span className="R">{dn} ahead: {counts.R}</span><span className="M">{an} ahead: {counts.M}</span><span className="N">Even, or it depends: {counts.N}</span>
      <span className="sub">from data {basis.data}, a rule {basis.rule}, guessed {basis.inferred}{basis.measured ? `, measured ${basis.measured}` : ''}</span></div>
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
        <p className="sub">{P.disc ? 'Read from the disc data beside this page.' : 'From the profiles bundled with the page (tests/autotest/wakeup_all.ts).'} The
          moves and their numbers for each character are in the frames list of each cell.</p>
      </div>
      <div className="panel">
        <h3>{D[di].name} <span className="sub">against</span> {A[ai].name}</h3>
        <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${side(out.side)}: ${out.title}`}</div>
        {scene ? <>
          <Duel scene={scene} t={Math.min(t, scene.total - 1)} />
          <div className="play">
            <button type="button" onClick={() => setPlaying(p => !p)} aria-label={playing ? 'Pause' : 'Play'}>{playing ? '❚❚' : '▶'}</button>
            <input type="range" min={0} max={scene.total - 1} value={Math.min(t, scene.total - 1)} aria-label="Frame"
              onChange={e => { setPlaying(false); setT(+e.target.value); }} />
            <span>frame {Math.min(t, scene.total - 1) - scene.free + 1 > 0 ? '+' : ''}{Math.min(t, scene.total - 1) - scene.free + 1}</span>
          </div>
          {scene.labels?.filter(l => t >= l.at && t < l.at + l.n).map((l, k) => <div key={k} className="sub">{l.text}</div>)}
        </> : <div className="nodata">{!drawn
          ? <>Scenes are drawn for Magneto as the attacker for now; {an}'s are planned. The verdict below comes from both characters' numbers.</>
          : cast === 'none'
          ? <>The sprites are not beside this page, so the scene isn't drawn. They are the game's art, made on your computer from your own disc:
            run <code>python tools/sprite_dump.py</code> and open <code>docs/design.html</code> from the repo.</>
          : cast ? 'This cell has no scene.' : 'Loading the sprites…'}</div>}
        <div className={'basis ' + out.basis}><b>{out.basis}</b> {BASIS[out.basis]}</div>
        <ul className="why">{out.why.map((w, k) => <li key={k}>{w}</li>)}</ul>
        {out.uses.length > 0 && <div className="frames">What it was settled from:
          <ul className="why">{out.uses.map((u, k) => <li key={k}>{u}</li>)}</ul></div>}
        {drawn && <p className="sub">The scene is drawn from the verdict and both characters' own moves, boxes and jump arcs (pairscene.ts); where
          the two meet is placed from their boxes, the rest of the staging (walks, knock-backs) is approximate.</p>}
      </div>
    </div>
  </>;
}
