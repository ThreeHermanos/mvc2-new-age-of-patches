/* The wake-up explorer with each attacker's own setups (ownsets.ts, theory): flight, teleports,
   command grabs, projectiles, dives, air dashes and jump-ins where he has them, each kept only if the knockdown he
   really has gives him the time. A hand-made attacker set (attackers.ts) is shown instead where
   there is one. The pickers above choose the pair, as for Pairs.tsx. */
import { useEffect, useMemo, useState } from 'react';
import type { Measured, MoveInfo, Profile } from './allchars';
import type { AttackerSet, XCell } from './attackers';
import { ownSetOf, setOrOwn } from './ownadapter';
import { NOT_COVERED, type Extras, type OwnMatrix } from './ownsets';
import { Info } from './parts';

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

export function OwnExplorer({ att, def, tr }: { att: number; def: number; tr: boolean }) {
  const [S, setS] = useState<{ set: AttackerSet; own: OwnMatrix | null } | null | 'none'>(null);
  const [pick, setPick] = useState<[number, number]>([0, 0]);
  useEffect(() => {
    let live = true; setS(null);
    Promise.all([fromBundle(), fromExtras()]).then(([b, X]) => {
      if (!live) return;
      const A = b.chars.find(c => c.id === att), D = b.chars.find(c => c.id === def);
      if (!A || !D) { setS('none'); return; }
      const set = setOrOwn(A, D, b.psy, X, b.measured);
      const own = 'own' in set ? (set as ReturnType<typeof ownSetOf>).own : null;
      setS({ set, own });
    }, () => live && setS('none'));
    return () => { live = false; };
  }, [att, def]);
  const grid = useMemo(() => {
    if (!S || S === 'none') return null;
    const { set } = S;
    return set.defences.map(d => set.attacks.map(a => ({ on: set.judge(a.id, d.id, true), off: set.judge(a.id, d.id, false) })));
  }, [S]);
  if (S === 'none') return <div className="nodata">The bundled profiles aren't available: this pair can't be worked out.</div>;
  if (!S || !grid) return <div className="nodata">Reading both characters…</div>;
  const { set, own } = S, A = set.attacks, D = set.defences, an = set.attacker.name, dn = set.defender.name;
  const di = Math.min(pick[0], D.length - 1), ai = Math.min(pick[1], A.length - 1), c = grid[di][ai], out = tr ? c.on : c.off;
  const counts = { R: 0, M: 0, N: 0 }, basis = { data: 0, rule: 0, inferred: 0, measured: 0 };
  grid.forEach(r => r.forEach(x => { const o = tr ? x.on : x.off; counts[o.side]++; basis[o.basis]++; }));
  const side = (s: XCell['side']) => s === 'R' ? dn : s === 'M' ? an : 'Even';
  const firstBad = A.findIndex(a => a.bad), nGood = firstBad < 0 ? A.length : firstBad;
  const groups: [boolean, number][] = [[false, nGood], ...(nGood < A.length ? [[true, A.length - nGood] as [boolean, number]] : [])];
  const gap = (k: number) => (k === firstBad ? ' gap' : '');
  const assumed = new Map((own?.attacks ?? []).filter(o => o.assumed?.length).map(o => [o.id, o]));
  const notCovered = own?.notCovered ?? NOT_COVERED[set.attacker.name.toLowerCase().replace(/[ -]/g, '_').replace(/[^a-z0-9_]/g, '')] ?? [];
  return <div className="own">
    <p className="lead"><b>{an}'s own setups</b>{own ? ' (theory, not tested in the game)' : ''}: one column per setup. <Info title={`${an}'s own setups`} label="details">
      <p>Each column is a setup {an} has after a knockdown: his flight, teleport, command grab, projectile, dive, air dash or jump-in where he has
        one, beside the meaties every character has. A setup is kept only if his own knockdown leaves him free in time to start it.</p></Info></p>
    <div className="lacks">{set.knockdowns.map(k => <span key={k.id}>{k.note} </span>)}</div>
    {set.lacks.length > 0 && <details className="lacks"><summary>{set.lacks.length} setup{set.lacks.length > 1 ? 's' : ''} {an} can't use here: {set.lacks.map(l => l.name.replace(/:.*/, '')).join(', ')}</summary>
      <ul>{set.lacks.map(l => <li key={l.id}><b>{l.name.replace(/: none.*/, '')}</b>: {l.why}</li>)}</ul></details>}
    {notCovered.length > 0 && <p className="lacks">Known gaps, not covered: {notCovered.join('; ')}.</p>}
    {assumed.size > 0 && <details className="lacks"><summary>≈ {assumed.size} setup{assumed.size > 1 ? 's rest' : ' rests'} on assumed values, not measured for {an}: {[...assumed.values()].map(o => o.short).join(', ')}</summary>
      <ul>{[...assumed.values()].map(o => <li key={o.id}><b>{o.short}</b> (timing {o.timing}): {o.assumed!.join('; ')}.</li>)}</ul></details>}
    <div className="legend"><span className="R">{dn} ahead: {counts.R}</span><span className="M">{an} ahead: {counts.M}</span><span className="N">Even, or it depends: {counts.N}</span>
      <span className="sub">from data {basis.data}, a rule {basis.rule}, theory {basis.inferred}{basis.measured ? `, measured ${basis.measured}` : ''}</span></div>
    <div className="ex-main">
      <div className="matrix">
        <table className="mx">
          <thead><tr className="grp"><th />{groups.map(([bad, n]) => <th key={String(bad)} colSpan={n} className={bad ? 'bad' : ''}>
            {bad ? 'Bad options: late or mistimed' : `${an}'s setups`}</th>)}</tr>
          <tr><th>{dn} ↓ / {an} →</th>{A.map((a, k) => <th key={a.id} className={(k === ai ? 'sel' : '') + (a.bad ? ' bad' : '') + gap(k)} title={a.desc}>
            <button type="button" onClick={() => setPick([di, k])}>{a.short}{assumed.has(a.id) && <span className="asm" title="Rests on assumed values, not measured"> ≈</span>}</button></th>)}</tr></thead>
          <tbody>{D.map((d, r) => <tr key={d.id}>
            <th className={r === di ? 'sel' : ''} title={d.desc}><button type="button" onClick={() => setPick([r, ai])}>{d.short}</button></th>
            {A.map((a, k) => {
              const x = grid[r][k], o = tr ? x.on : x.off, chg = x.on.side !== x.off.side;
              return <td key={a.id} className={o.side + (o.basis === 'inferred' ? ' guess' : '') + (r === di && k === ai ? ' sel' : '') + gap(k)} onClick={() => setPick([r, k])}
                title={`${d.name} vs ${a.name}: ${o.title} (${o.basis})`} aria-label={`${d.name} against ${a.name}: ${o.title}`} role="button" tabIndex={0}
                onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPick([r, k]); } }}>
                {o.short}{chg && <span className="chg">TR</span>}</td>;
            })}
          </tr>)}</tbody>
        </table>
        <div className="picked">
          <div className="o"><span className="who">{an}</span><b>{A[ai].name}</b>{A[ai].desc}{assumed.has(A[ai].id) && <> <b>Assumed, not measured:</b> {assumed.get(A[ai].id)!.assumed!.join('; ')}.</>}</div>
          <div className="o"><span className="who">{dn}</span><b>{D[di].name}</b>{D[di].desc}</div>
        </div>
      </div>
      <div className="panel">
        <h3>{D[di].name} <span className="sub">against</span> {A[ai].name}</h3>
        <div className={'verdict ' + out.side}>{out.side === 'N' ? out.title : `${side(out.side)}: ${out.title}`}</div>
        <div className={'basis ' + out.basis}><b>{out.basis === 'inferred' ? 'theory' : out.basis}</b> <Info title="How a verdict is settled">
          <ul>{(Object.keys(BASIS) as XCell['basis'][]).map(k => <li key={k}><b>{k === 'inferred' ? 'theory' : k}</b>: {BASIS[k]}</li>)}</ul></Info></div>
        <ul className="why">{out.why.map((w, k) => <li key={k}>{w}</li>)}</ul>
        {out.ev.why && <p className="sub">{out.ev.why}</p>}
      </div>
    </div>
  </div>;
}

/** the any-pair explorer with a switch between the shared columns (Pairs.tsx: every attacker has
 *  Magneto's setups) and the attacker's own (above). Explorer.tsx renders this in place of PairExplorer */
export function PairTabs({ att, def, tr, Shared }: { att: number; def: number; tr: boolean; Shared: (p: { att: number; def: number; tr: boolean }) => React.ReactNode }) {
  const [own, setOwn] = useState(() => localStorage.getItem('mvc2.design.own') !== '0');
  useEffect(() => { localStorage.setItem('mvc2.design.own', own ? '1' : '0'); }, [own]);
  return <>
    <div className="ex-top">
      <button type="button" className={'toggle' + (own ? ' on' : '')} aria-pressed={own} onClick={() => setOwn(x => !x)}>
        <span className="knob" aria-hidden="true" /> {own ? 'Own setups' : 'Shared setups'}
      </button>
      <span className="sub">{own
        ? 'Each attacker\'s own setups, in theory; ≈ marks assumed timing.'
        : 'Magneto\'s setups for every attacker; checked in the game against Ryu.'}</span>
    </div>
    {own ? <OwnExplorer att={att} def={def} tr={tr} /> : Shared({ att, def, tr })}
  </>;
}
