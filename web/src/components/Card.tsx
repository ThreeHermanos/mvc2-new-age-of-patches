/* One feature's card: check it, read its summary, expand it across its row for the whole
   write-up and its settings. The group card holds several features (each character's own
   ability), each checked on its own, with the same settings a card of its own would show. */
import { useEffect, useRef, type DragEvent, type ReactNode } from 'react';
import { BYID, G, GROUP, INPUT, O, PAGE_NAME, R, T, TM, V, X, sRow, type Item } from '../data';
import { useApp } from '../ctx';
import { changed, toggle } from '../model';
import { Cell, plain } from '../text';
import { Roster, rosterCount } from './Roster';
import { GenEditor, ModeBar, OptionsBar, SettingBar, TeamBar, VariantBar, genCount } from './RowParts';
import { useRosterDrop } from './Teams';

export type Where = 'hx' | 'fx';

const Chevron = () => <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.2"
  strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6" /></svg>;

/** the expand / collapse button; an expanded card has one in its header (hx) too */
function XBtn({ name, open, where, onToggle }: { name: string; open: boolean; where: Where; onToggle: (w: Where) => void }) {
  return <button type="button" className={'xbtn' + (open ? ' up' : '')} data-xw={where} aria-expanded={open}
    title={open ? 'Collapse' : 'Expand'} aria-label={`${open ? 'Collapse' : 'Expand'} ${name}`}
    onClick={e => { e.preventDefault(); onToggle(where); }}><Chevron /></button>;
}

/** the type a card dragged to a mod carries (its feature ids, separated by spaces) */
export const DRAG = 'application/x-mvc2-patch';
/** what makes a panel's card draggable; nothing anywhere else */
function useDrag(ids: string[]) {
  const { mod } = useApp();
  if (mod?.role !== 'panel' || ids.every(mod.has)) return {};
  return {
    draggable: true,
    onDragStart: (e: DragEvent) => { e.stopPropagation(); e.dataTransfer.effectAllowed = 'copy'; e.dataTransfer.setData(DRAG, ids.join(' ')); mod.drag(ids); },
    onDragEnd: () => mod.drag(null),
  };
}

/** a card's title part: a label of its checkbox, or in the panel, where it has none, a plain box */
function Top({ className, children }: { className: string; children: ReactNode }) {
  return useApp().mod?.role === 'panel' ? <div className={className}>{children}</div> : <label className={className}>{children}</label>;
}

/** the panel's + button; it stays, and says Added, while the features are in the mod */
function AddBtn({ ids, name, all }: { ids: string[]; name: string; all?: boolean }) {
  const m = useApp().mod!, done = ids.every(m.has);
  return <button type="button" className={'btn addbtn' + (done ? ' done' : '')} aria-disabled={done} title={done ? 'Already in your mod' : 'Add to your mod'}
    aria-label={done ? `${name}: in your mod` : `Add ${name} to your mod`} onClick={() => { if (!done) m.add(ids.filter(f => !m.has(f))); }}>
    {done ? '✓ Added' : all ? '+ Add all' : '+ Add'}</button>;
}

/** in a mod: take the patch out of it */
function RemoveBtn({ it }: { it: Item }) {
  const m = useApp().mod;
  return m?.role !== 'mod' ? null : <button type="button" className="link rmbtn" aria-label={`Remove ${it.name} from the mod`}
    onClick={e => { e.preventDefault(); m.remove(it.id); }}>Remove</button>;
}

/** the Details button of a Marvelous Mayhem or Utility feature (its whole explanation, in a dialog) */
function DBtn({ it }: { it: Item }) {
  const { showDetails } = useApp();
  return <div><button type="button" className="btn dbtn" aria-haspopup="dialog" aria-label={`Details: ${it.name}`}
    onClick={() => showDetails(it.id)}>Details</button></div>;
}

/** the whole write-up: problem / fix / consequences, or the brief (its details open in a dialog) */
function Full({ it }: { it: Item }) {
  if (it.page === 'nap') return <div className="full nap">
    <section><h4>Problem</h4><div className="tx p"><Cell text={it.problem} /></div></section>
    <section><h4>Fix</h4><div className="tx"><Cell text={it.fix} /></div></section>
    <section><h4>Consequences</h4><div className="tx"><Cell text={it.cons} /></div></section>
  </div>;
  return <div className="full">
    <div className="tx"><Cell text={it.brief} /></div>
    {it.details && <DBtn it={it} />}
  </div>;
}

function Clash({ it }: { it: Item }) {
  const { mod } = useApp();
  const c = (X[it.id] ?? []).filter(x => BYID[x]);
  if (!c.length) return null;
  return <p className="clash">Can't be combined with {c.map((x, i) => <span key={x}>{i ? ', ' : ''}<b>{BYID[x].name}</b> ({PAGE_NAME[BYID[x].page]})</span>)}. {mod ? 'Switching one on switches the other off.' : 'Checking one unchecks the other.'}</p>;
}

/** a feature's settings: versions, numbers, options, teams, characters, generated values */
function Bars({ it, open }: { it: Item; open: boolean }) {
  const { s, only, mod } = useApp();
  const f = it.id, on = s.sel.has(f);
  if (mod?.role === 'panel') return <Clash it={it} />;
  return <>
    <Clash it={it} />
    {V[f] && <VariantBar f={f} />}
    {sRow(f).map(k => <SettingBar key={k} f={k} />)}
    {O[f] && open && <OptionsBar f={f} />}
    {TM[f] && !mod && (on || open) && <ModeBar f={f} />}
    {T[f] && (mod ? <div className="rbar"><button type="button" className="link" onClick={mod.launch}>Set it up in Quick launch, at the bottom of the page</button></div>
      : (on || open) && <TeamBar f={f} />)}
    {R[f] && (open ? <Roster f={f} /> : <div className="rbar"><span className="rcount">{rosterCount(f, s.rc[f], only)}</span></div>)}
    {G[f] && (open ? <GenEditor f={f} /> : <div className="rbar"><span className="gcount">{genCount(f, changed(s, f).length)}</span></div>)}
  </>;
}

export function Card({ it, open, onToggle }: { it: Item; open: boolean; onToggle: (id: string, w: Where) => void }) {
  const { s, act, mod } = useApp();
  const f = it.id, panel = mod?.role === 'panel';
  const on = panel ? mod.has(f) : s.sel.has(f);
  const tog = (w: Where) => onToggle(f, w), drop = useRosterDrop(f);
  return <article className={'card' + (it.page === 'nap' ? '' : ' ' + it.page) + (open ? ' wide open' : '') + (on ? ' on' : panel ? '' : ' off') + drop.cls} data-f={f} {...useDrag([f])} {...drop.props}>
    {drop.hint}
    <Top className="ctop">
      <span className="hd">
        <span className={`tag ${it.kind}`}>{it.type}</span>
        <span className="hdr">
          {open && <XBtn name={it.name} open where="hx" onToggle={tog} />}
          {panel ? <AddBtn ids={[f]} name={it.name} />
            : <input type="checkbox" aria-label={it.name} checked={on} onChange={e => { const v = e.target.checked; act(d => toggle(d, f, v)); }} />}
        </span>
      </span>
      <h3>{it.name}</h3>
      {!open && <p className="sum">{plain(it.summary)}</p>}
    </Top>
    {open && <Full it={it} />}
    <Bars it={it} open={open} />
    <div className="ft"><RemoveBtn it={it} /><XBtn name={it.name} open={open} where="fx" onToggle={tog} /></div>
  </article>;
}

/** a direction of a command: one arrow drawn the same for all eight (a font's diagonal
 *  arrows often don't match its straight ones), the diagonals longer so they look as long */
const ARROW: Record<string, [number, string]> = {
  '→': [0, 'forward'], '↘': [45, 'down-forward'], '↓': [90, 'down'], '↙': [135, 'down-back'],
  '←': [180, 'back'], '↖': [225, 'up-back'], '↑': [270, 'up'], '↗': [315, 'up-forward'],
};
const Arrow = ({ c }: { c: string }) => <svg className="arw" viewBox="0 0 24 24" role="img" aria-label={ARROW[c][1]}>
  <path d={ARROW[c][0] % 90 ? 'M2.5 12h19M15.5 6l6 6-6 6' : 'M4 12h15M13 6l6 6-6 6'} transform={`rotate(${ARROW[c][0]} 12 12)`} fill="none" stroke="currentColor"
    strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" /></svg>;

/** one feature on the group card: its own checkbox and name (the character, then the ability:
 *  "Dan: Air Hisshou Buraiken"); expanded, its text, Details button and settings too */
function Member({ it, open }: { it: Item; open: boolean }) {
  const { s, act, mod } = useApp();
  const f = it.id, panel = mod?.role === 'panel';
  const on = panel ? mod.has(f) : s.sel.has(f);
  const cut = it.name.indexOf(': '), drop = useRosterDrop(f);
  const who = cut > 0 ? it.name.slice(0, cut) : '', what = cut > 0 ? it.name.slice(cut + 2) : it.name;
  return <section className={'gm' + (on ? ' on' : panel ? '' : ' off') + drop.cls} data-f={f} {...useDrag([f])} {...drop.props}>
    {drop.hint}
    <Top className="gmt">
      <span className="gmh">
        {!panel && <input type="checkbox" aria-label={it.name} checked={on} onChange={e => { const v = e.target.checked; act(d => toggle(d, f, v)); }} />}
        <span className="gnm">
          <h4>{who && <span className="gwho">{who}</span>}<span className="gwhat">{what}</span></h4>
          {open && (INPUT[f] ?? []).map(([cmd, when], i) => <span key={i} className="ginp">
            <kbd>{[...cmd].map((c, k) => c in ARROW ? <Arrow key={k} c={c} /> : c)}</kbd>
            {when && <span className="gwhen">{when}</span>}
          </span>)}
        </span>
        {panel ? <AddBtn ids={[f]} name={it.name} /> : <RemoveBtn it={it} />}
      </span>
    </Top>
    {open && <div className="tx"><Cell text={it.brief} /></div>}
    {open && it.details && <DBtn it={it} />}
    {open && <Bars it={it} open />}
  </section>;
}

/** the group card (every character's own ability): collapsed, a list of the abilities to
 *  check (the summary); expanded across its row, each one's text and settings (the details).
 *  Its own checkbox checks or unchecks every feature shown on it. */
export function GroupCard({ members, open, onToggle }: { members: Item[]; open: boolean; onToggle: (id: string, w: Where) => void }) {
  const { s, act, mod } = useApp();
  const panel = mod?.role === 'panel', ids = members.map(it => it.id);
  const n = ids.filter(f => panel ? mod.has(f) : s.sel.has(f)).length;
  const all = n === members.length, some = n > 0 && !all;
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => { if (box.current) box.current.indeterminate = some; }, [some]);
  const tog = (w: Where) => onToggle(GROUP.id, w);
  return <article className={'card grp mm' + (open ? ' wide open' : '') + (n ? ' on' : panel ? '' : ' off')} data-f={GROUP.id}>
    <Top className="ctop">
      <span className="hd">
        <span className={`tag ${GROUP.kind}`}>{GROUP.type}</span>
        <span className="hdr">
          <span className="gn">{n} of {members.length}</span>
          {open && <XBtn name={GROUP.name} open where="hx" onToggle={tog} />}
          {panel ? <AddBtn ids={ids} name={GROUP.name} all />
            : <input type="checkbox" ref={box} aria-label={`${GROUP.name}: check all`} checked={all}
              onChange={() => act(d => { members.forEach(it => toggle(d, it.id, !all)); })} />}
        </span>
      </span>
      <h3>{GROUP.name}</h3>
    </Top>
    <div className="gms">{members.map(it => <Member key={it.id} it={it} open={open} />)}</div>
    <div className="ft"><XBtn name={GROUP.name} open={open} where="fx" onToggle={tog} /></div>
  </article>;
}
