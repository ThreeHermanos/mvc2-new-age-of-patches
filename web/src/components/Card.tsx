/* One feature's card: check it, read its summary, expand it across its row for the whole
   write-up and its settings. */
import { BYID, G, O, R, T, V, X, sRow, type Item } from '../data';
import { useApp } from '../ctx';
import { changed, toggle } from '../model';
import { Cell, plain } from '../text';
import { Roster, rosterCount } from './Roster';
import { GenEditor, OptionsBar, SettingBar, TeamBar, VariantBar, genCount } from './RowParts';

export type Where = 'hx' | 'fx';

const Chevron = () => <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.2"
  strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>;

/** the expand / collapse button; an expanded card has one in its header (hx) too */
function XBtn({ it, open, where, onToggle }: { it: Item; open: boolean; where: Where; onToggle: (w: Where) => void }) {
  return <button type="button" className={'xbtn' + (open ? ' up' : '')} data-xw={where} aria-expanded={open}
    title={open ? 'Collapse' : 'Expand'} aria-label={`${open ? 'Collapse' : 'Expand'} ${it.name}`}
    onClick={e => { e.preventDefault(); onToggle(where); }}><Chevron /></button>;
}

/** the whole write-up: problem / fix / consequences, or the brief (its details open in a dialog) */
function Full({ it }: { it: Item }) {
  const { showDetails } = useApp();
  if (it.page === 'nap') return <div className="full nap">
    <section><h4>Problem</h4><div className="tx p"><Cell text={it.problem} /></div></section>
    <section><h4>Fix</h4><div className="tx"><Cell text={it.fix} /></div></section>
    <section><h4>Consequences</h4><div className="tx"><Cell text={it.cons} /></div></section>
  </div>;
  return <div className="full">
    <div className="tx"><Cell text={it.brief} /></div>
    {it.details && <div><button type="button" className="btn dbtn" aria-haspopup="dialog" onClick={() => showDetails(it.id)}>Details</button></div>}
  </div>;
}

function Clash({ it }: { it: Item }) {
  const c = (X[it.id] ?? []).filter(x => BYID[x]);
  if (!c.length) return null;
  return <p className="clash">Can't be combined with {c.map((x, i) => <span key={x}>{i ? ', ' : ''}<b>{BYID[x].name}</b> ({BYID[x].page === 'nap' ? 'New Age of Patches' : 'Marvelous Mayhem'})</span>)}. Checking one unchecks the other.</p>;
}

export function Card({ it, open, onToggle }: { it: Item; open: boolean; onToggle: (id: string, w: Where) => void }) {
  const { s, act, only } = useApp();
  const on = s.sel.has(it.id), f = it.id;
  const tog = (w: Where) => onToggle(f, w);
  return <article className={'card' + (open ? ' wide open' : '') + (on ? ' on' : ' off')} data-f={f}>
    <label>
      <span className="hd">
        <span className={`tag ${it.kind}`}>{it.type}</span>
        <span className="hdr">
          {open && <XBtn it={it} open where="hx" onToggle={tog} />}
          <input type="checkbox" aria-label={it.name} checked={on} onChange={e => { const v = e.target.checked; act(d => toggle(d, f, v)); }} />
        </span>
      </span>
      <h3>{it.name}</h3>
      {!open && <p className="sum">{plain(it.summary)}</p>}
    </label>
    {open && <Full it={it} />}
    <Clash it={it} />
    {V[f] && <VariantBar f={f} />}
    {sRow(f).map(k => <SettingBar key={k} f={k} />)}
    {O[f] && open && <OptionsBar f={f} />}
    {T[f] && (on || open) && <TeamBar f={f} />}
    {R[f] && (open ? <Roster f={f} /> : <div className="rbar"><span className="rcount">{rosterCount(f, s.rc[f], only)}</span></div>)}
    {G[f] && (open ? <GenEditor f={f} /> : <div className="rbar"><span className="gcount">{genCount(f, changed(s, f).length)}</span></div>)}
    <div className="ft"><XBtn it={it} open={open} where="fx" onToggle={tog} /></div>
  </article>;
}
