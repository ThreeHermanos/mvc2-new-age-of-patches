/* The move list view: the character's arcade move list (move_list.js), each move playing the
   animations the game plays for it. Everything else is in the animation list view. */
import { Info } from './Info';
import { NormalsGrid } from './Normals';
import { showcasesOf } from './showcase';
import { animAt, dupsOfAll, effectsOf, listMove, moveList, type Aud, type CharData, type ListMove, type Pick } from './model';

const SECTIONS = ['Normals', 'Command normals', 'Special moves', 'Hyper combos', 'Throws', 'Team and assist', 'Movement', 'Other'];

export function MoveListPanel({ C, aud, pick, onPick }: { C: CharData; aud: Aud | null; pick: Pick | null; onPick: (p: Pick) => void }) {
  const all = moveList(C).map((m, n) => ({ m, n }));
  // a move spawns effects when one of its animations is one an effect is made in
  const fxAnims = new Set(effectsOf(C).filter(e => !e.engine && e.anims.length).flatMap(e => (e.at?.anim ? [e.at.anim] : e.player).map(([g, i]) => animAt(C, g, i))));
  const hasFx = (m: ListMove) => [...m.anims, ...(m.variants || []).flatMap(v => v.anims)].some(([g, i]) => fxAnims.has(animAt(C, g, i)));
  // the unplayed animations with the same pictures as one this move plays
  const dups = (m: ListMove) => {
    const d = dupsOfAll(C, [...m.anims, ...(m.variants || []).flatMap(v => v.anims)]);
    return d.length ? <span className="mlvars mlused" title="Animations no code plays that show the same pictures as one this move plays">
      <span className="note">Duplicates:</span>{d.map(([g, i]) => <button type="button" key={g + '/' + i} className="dup" onClick={() => onPick({ t: 'anim', gr: g, ix: i })}>{g}/{i}</button>)}</span> : null;
  };
  const on = (n: number, v: number) => pick?.t === 'list' && pick.n === n && pick.v === v;
  const row = ({ m, n }: { m: ListMove; n: number }) => {
    const vs = m.variants?.length ? m.variants.map((v, k) => ({ label: v.label, k })) : [{ label: '', k: 0 }];
    const ok = vs.filter(v => listMove(C, m, v.k));
    const tip = [m.input, m.note, m.anims.length ? 'Animations ' + m.anims.map(a => a.join('/')).join(' → ') : ''].filter(Boolean).join('. ');
    return <div className="mlrow" key={n} title={tip}>
      {ok.length ? <button type="button" data-nav className={'mlname' + (on(n, ok[0].k) ? ' on' : '')} onClick={() => onPick({ t: 'list', n, v: ok[0].k })}>
        {m.name}{hasFx(m) ? <sup title="Spawns effects, drawn with it">✦</sup> : null}{m.level ? <span className="lvl" title="Hyper combo gauge it uses">{m.level} bar{m.level > 1 ? 's' : ''}</span> : null}
      </button> : <span className="mlname none" title="No animation found for this move">{m.name}</span>}
      {m.input ? <span className="inp">{m.input}</span> : null}
      {ok.length > 1 ? <span className="mlvars">{ok.slice(1).map(v =>
        <button type="button" data-nav key={v.k} className={on(n, v.k) ? 'on' : undefined} onClick={() => onPick({ t: 'list', n, v: v.k })}>{v.label}</button>)}</span> : null}
      {dups(m)}
    </div>;
  };
  return <>
    <h2>Move list <span className="note keys">← → keys: previous / next</span></h2>
    {!all.length ? <p className="note">move_list.js is missing or has nothing for this character: run python tools/move_list.py. The normals are below; everything else is in the animation list.</p> : null}
    <h3>Normals<Info>Each button plays the animation the character's code sets for it. A small arrow button next to one is the same button with the stick held that way (SJ: in a super jump only).</Info></h3>
    <NormalsGrid C={C} aud={aud} pick={pick} onPick={onPick} />
    {SECTIONS.slice(1).concat([...new Set(all.map(x => x.m.section))].filter(s => !SECTIONS.includes(s))).map(sec => {
      const ms = all.filter(x => x.m.section === sec); if (!ms.length) return null;
      return <div key={sec}><h3>{sec}</h3>{ms.map(row)}</div>;
    })}
    {showcasesOf(C).length ? <div className="showcase"><h3>Showcase<Info>Custom moves that are not in the game: a real move with extra effects from the character's own data laid over it, to show what the unused effects look like. Hover one for what is made up.</Info></h3>
      {showcasesOf(C).map((sc, n) => <div className="mlrow" key={n} title={sc.note}>
        <button type="button" data-nav className={'mlname' + (pick?.t === 'show' && pick.n === n ? ' on' : '')} onClick={() => onPick({ t: 'show', n })}>{sc.name}<sup>✦</sup></button>
        <span className="inp">custom</span></div>)}
    </div> : null}
  </>;
}
