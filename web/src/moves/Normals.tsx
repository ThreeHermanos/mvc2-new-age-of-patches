/* The normals grid: each button plays what the character's code sets for it (MVC2_NORMALS),
   with a small button for each stick direction that plays something else. Both views show it. */
import { Fragment } from 'react';
import { BTN, ROWS, auditClass, auditTitle, normalGrid, normalName, type Aud, type CharData, type Pick } from './model';

export function NormalsGrid({ C, aud, pick, onPick }: { C: CharData; aud: Aud | null; pick: Pick | null; onPick: (p: Pick) => void }) {
  const grid = normalGrid(C);
  const on = (gr: number, ix: number) => pick?.t === 'anim' && pick.gr === gr && pick.ix === ix;
  const cell = (r: number, pk: number, no: number) => {
    const key = `${r}/${pk}/${no}`, l = grid[key]; if (!l) return <span key={key} />;
    return <span className="ncell" key={key}>{l.map((n, j) => {
      const [st, gr, ix] = n, nm = normalName(key, n, j === 0);
      const alt = j ? (st.startsWith('super jump') ? 'SJ' + st.slice(10).trim() : st) : BTN[pk * 3 + no];
      return <button type="button" data-nav key={j} className={[j ? 'alt' : '', auditClass(C, aud, gr, ix), on(gr, ix) ? 'on' : ''].filter(Boolean).join(' ') || undefined}
        title={`${nm}: animation ${gr}/${ix}` + (j === 0 && l.length > 1 ? `; ${l.slice(1).map(m => normalName(key, m, false) + ' plays ' + m[1] + '/' + m[2]).join('; ')}` : '') + '. ' + auditTitle(C, aud, gr, ix)}
        onClick={() => onPick({ t: 'anim', gr, ix })}>{alt}</button>;
    })}</span>;
  };
  return <>
    <div className="ngrid">
      <span />{BTN.map(x => <span key={x} style={{ textAlign: 'center' }}>{x}</span>)}
      {ROWS.map((n, r) => <Fragment key={n}>
        <span>{n}</span>
        {[0, 1].map(pk => [0, 1, 2].map(no => cell(r, pk, no)))}
      </Fragment>)}
    </div>
  </>;
}
