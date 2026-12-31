/* The patch panel: a large menu that opens on the left with every patch, in four tabs (New Age
   of Patches, Marvelous Mayhem, Utility, Search). Its cards are the patches page's, with a + Add button
   in place of the checkbox, and can be dragged to the mod. */
import { useEffect, useMemo, useRef, useState } from 'react';
import { PAGES, items, type Item, type Page } from '../data';
import { AppCtx, useApp, type Ctx, type ModCtx } from '../ctx';
import { Cards, useExpand } from '../components/Cards';

type Tab = Page | 'search';
const TABS: [Tab, string][] = [...PAGES, ['search', 'Search']];

export const search = (list: Item[], q: string) => {
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return list.filter(it => words.every(w => it.text.includes(w)));
};

export function PatchPanel({ mod, onClose }: { mod: Omit<ModCtx, 'role'>; onClose: () => void }) {
  const outer = useApp();
  const box = useRef<HTMLElement>(null), body = useRef<HTMLDivElement>(null), input = useRef<HTMLInputElement>(null);
  const [tab, setTab] = useState<Tab>('nap');
  const [q, setQ] = useState('');
  const x = useExpand(box);
  const ctx: Ctx = useMemo(() => ({ ...outer, only: false, mod: { ...mod, role: 'panel' } }), [outer, mod]);

  useEffect(() => { box.current?.querySelector<HTMLElement>('[role=tab][aria-selected=true]')?.focus({ preventScroll: true }); }, []);
  useEffect(() => { body.current?.scrollTo(0, 0); if (tab === 'search') input.current?.focus(); }, [tab]);

  const arrows = (e: React.KeyboardEvent) => {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const i = (TABS.findIndex(t => t[0] === tab) + d + TABS.length) % TABS.length;
    setTab(TABS[i][0]);
    document.getElementById('pt-' + TABS[i][0])?.focus();
  };
  const cards = (list: Item[]) => <Cards list={list} open={x.open} onToggle={x.toggle} />;
  const found = q.trim() ? search(items, q) : [];

  return <AppCtx.Provider value={ctx}>
    <aside className="panel" id="panel" aria-label="Patches" ref={box}
      onKeyDown={e => { if (e.key === 'Escape' && !e.defaultPrevented) onClose(); }}>
      <div className="phd">
        <h2>Add patches</h2>
        <button type="button" className="iconbtn" aria-label="Close the patches" title="Close" onClick={onClose}>&times;</button>
      </div>
      <div className="ptabs" role="tablist" aria-label="Patches" onKeyDown={arrows}>
        {TABS.map(([t, name]) => <button key={t} type="button" role="tab" id={'pt-' + t} className={t} aria-selected={tab === t}
          aria-controls="ptbody" tabIndex={tab === t ? 0 : -1} onClick={() => setTab(t)}>{name}</button>)}
      </div>
      <div className="ptbody" id="ptbody" role="tabpanel" aria-labelledby={'pt-' + tab} ref={body}>
        {tab === 'search' ? <>
          <div className="search">
            <input type="search" ref={input} placeholder="Search patches, characters, moves…" aria-label="Search every patch" autoComplete="off"
              value={q} onChange={e => setQ(e.target.value)} />
            {q && <button type="button" aria-label="Clear search" onClick={() => { setQ(''); input.current?.focus(); }}>&times;</button>}
          </div>
          <p className="phelp" role="status">{!q.trim() ? `Type a patch, a character or a move to search all ${items.length} patches.`
            : found.length ? `${found.length} of ${items.length} patches match.` : 'No patches match.'}</p>
          {PAGES.map(([p, name]) => {
            const l = found.filter(i => i.page === p);
            return l.length > 0 && <section key={p} className={'pset ' + p}><h3>{name} <small>{l.length}</small></h3>{cards(l)}</section>;
          })}
        </> : <>
          <p className="phelp">Press + Add, or drag a card into your mod.</p>
          {cards(items.filter(i => i.page === tab))}
        </>}
      </div>
    </aside>
  </AppCtx.Provider>;
}
