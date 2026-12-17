/* The patch notes page: two pages of feature cards (New Age of Patches, Marvelous Mayhem),
   a search box with "Selected only" beside it, and the bar that turns the checked features
   into a build command. */
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { DEFAULT, GROUP, inGroup, items, type Item, type Page } from './data';
import { AppCtx, type Ctx } from './ctx';
import { RUNNERS, SKEY, blank, clone, command, fromSel, groundAll, groundTip, restore, snap, store, suggested, toggle, type Runner, type Sel } from './model';
import { Card, GroupCard, type Where } from './components/Card';
import { BasicsDialog, ComboTipDialog, DetailsDialog, PickerDialog } from './components/Dialogs';
import { SiteMenu, isLocal, siteHref } from './site';

const GITHUB = 'https://github.com/ThreeHermanos/mvc2-new-age-of-patches';
const pageOf = (): Page => location.hash === '#mayhem' ? 'mm' : 'nap';

const GearIcon = () => <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" /></svg>;

export function App() {
  /* the selection comes back from the last visit (kept in this browser on every change) */
  const [s, setS] = useState<Sel>(() => restore(store.get(SKEY.last)) ?? blank());
  const act = useCallback((fn: (d: Sel) => void) => setS(p => { const d = clone(p); fn(d); return d; }), []);
  useEffect(() => { store.set(SKEY.last, snap(s)); }, [s]);

  const [page, setPage] = useState<Page>(pageOf);
  const [q, setQ] = useState('');
  const [only, setOnly] = useState(() => store.get(SKEY.only) === true);
  useEffect(() => { store.set(SKEY.only, only); }, [only]);
  const [xOpen, setXOpen] = useState<Set<string>>(() => new Set());
  const [cmdOpen, setCmdOpen] = useState(false);
  const [runner, setRunner] = useState<Runner>(() => { const r = store.get(SKEY.runner); return r === 'py' ? 'py' : 'exe'; });
  const [menuOpen, setMenuOpen] = useState(false);
  const [pickOpen, setPickOpen] = useState(false);
  const [detId, setDetId] = useState<string | null>(null);
  const [basicsOpen, setBasicsOpen] = useState(false);
  const [hasPref, setHasPref] = useState(() => !!store.get(SKEY.pref));
  const [saveNote, setSaveNote] = useState<string | null>(null);
  const [copyNote, setCopyNote] = useState('Copy');

  /* page: #mayhem is Marvelous Mayhem, anything else New Age of Patches */
  useEffect(() => {
    const on = () => setPage(pageOf());
    addEventListener('hashchange', on); addEventListener('popstate', on);
    return () => { removeEventListener('hashchange', on); removeEventListener('popstate', on); };
  }, []);
  useEffect(() => {
    document.body.classList.toggle('mm-page', page === 'mm');
    document.title = page === 'mm' ? 'MvC2 Marvelous Mayhem' : 'MvC2 New Age of Patches';
  }, [page]);

  /* settings menu: closes on a choice, a click outside or Escape */
  const menuRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!menuOpen) return;
    const click = (e: MouseEvent) => { if (!menuRef.current?.contains(e.target as Node)) setMenuOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') { setMenuOpen(false); document.getElementById('setbtn')?.focus(); } };
    document.addEventListener('click', click); document.addEventListener('keydown', key);
    return () => { document.removeEventListener('click', click); document.removeEventListener('keydown', key); };
  }, [menuOpen]);

  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const all = items.filter(i => i.page === page);
  const list = all.filter(it => (!only || s.sel.has(it.id)) && words.every(w => it.text.includes(w)));
  /* the cards shown: every character's own ability goes on the one group card, where the first of them would be */
  const members = list.filter(inGroup);
  const cards: (Item | null)[] = list.filter(it => !inGroup(it));
  if (members.length) cards.splice(list.findIndex(inGroup), 0, null);
  const ids = members.length ? [...list.map(i => i.id), GROUP.id] : list.map(i => i.id);

  /* expand / collapse one card; keep it and its button where the reader is */
  const focusAfter = useRef<[string, Where] | null>(null);
  const toggleCard = useCallback((id: string, w: Where) => {
    focusAfter.current = [id, w];
    setXOpen(p => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n; });
  }, []);
  useLayoutEffect(() => {
    const f = focusAfter.current;
    if (!f) return;
    focusAfter.current = null;
    const c = document.querySelector(`.card[data-f="${CSS.escape(f[0])}"]`);
    const b = c && (c.querySelector<HTMLElement>(`[data-xw="${f[1]}"]`) ?? c.querySelector<HTMLElement>('[data-xw="fx"]'));
    if (b) { b.focus({ preventScroll: true }); b.closest('.card')!.scrollIntoView({ block: 'nearest' }); }
  }, [xOpen]);

  const ctx: Ctx = useMemo(() => ({ s, act, only, showDetails: setDetId, showBasics: () => setBasicsOpen(true) }), [s, act, only]);
  const cmd = useMemo(() => command(s, runner), [s, runner]);

  const goNap = (e: React.MouseEvent) => {
    e.preventDefault();
    history.pushState(null, '', location.pathname + location.search);
    setPage('nap'); scrollTo(0, 0);
  };
  /* the copy button: with Custom Combo checked, first suggest ground combos for everyone */
  const [tipOpen, setTipOpen] = useState(false);
  const copy = () => groundTip(s) ? setTipOpen(true) : copyText(cmd);
  const tipChoice = (addGround: boolean) => {
    setTipOpen(false);
    if (!addGround) { copyText(cmd); return; }
    const d = clone(s);
    groundAll(d);
    setS(d);
    copyText(command(d, runner));
  };
  const copyText = async (text: string) => {
    try { await navigator.clipboard.writeText(text); setCopyNote('Copied'); }
    catch {
      const el = document.getElementById('cmd');
      if (el) { const r = document.createRange(); r.selectNodeContents(el); const g = getSelection()!; g.removeAllRanges(); g.addRange(r); }
      setCopyNote('Selected, press Ctrl+C');
    }
    setTimeout(() => setCopyNote('Copy'), 1800);
  };
  const savePref = () => {
    const ok = store.set(SKEY.pref, snap(s));
    setSaveNote(ok ? 'Saved' : 'Not saved (storage blocked)');
    setHasPref(!!store.get(SKEY.pref));
    setTimeout(() => setSaveNote(null), 1500);
    if (ok) setTimeout(() => setMenuOpen(false), 700);
  };
  const choose = (fn: () => void) => { fn(); setMenuOpen(false); };

  return <AppCtx.Provider value={ctx}>
    <nav className="tabs" aria-label="Pages">
      <SiteMenu current="notes" />
      <a href="#" data-page="nap" aria-current={page === 'nap' ? 'page' : undefined} onClick={goNap}>New Age of Patches</a>
      <a href="#mayhem" data-page="mm" className="mm" aria-current={page === 'mm' ? 'page' : undefined}
        onClick={() => setTimeout(() => scrollTo(0, 0))}>Marvelous Mayhem</a>
      <div className="gen">
        <span id="count">{s.sel.size} of {items.length} patches checked</span>
        <button type="button" className="btn" id="genbtn" aria-controls="cmdpanel" aria-expanded={cmdOpen} onClick={() => setCmdOpen(true)}>Generate command</button>
        <div className="menu" ref={menuRef}>
          <button type="button" className="iconbtn" id="setbtn" aria-haspopup="true" aria-expanded={menuOpen} aria-controls="setmenu"
            title="Settings" aria-label="Settings" onClick={() => setMenuOpen(o => !o)}><GearIcon /></button>
          <div className="menupop" id="setmenu" hidden={!menuOpen}>
            <button type="button" className="mi" onClick={() => choose(() => act(d => { d.sel = new Set(DEFAULT); fromSel(d); }))}>
              <b>Default</b><span>New Age of Patches only, with every Marvelous Mayhem patch unchecked.</span></button>
            <button type="button" className="mi" id="suggestbtn" onClick={() => choose(() => setS(suggested()))}>
              <b>Suggested Marvelous Mayhem</b><span>New Age of Patches, Magic ROM for the recommended 32 characters, and Universal Cancel.</span></button>
            <hr />
            <button type="button" className="mi" aria-haspopup="dialog" onClick={() => choose(() => setPickOpen(true))}>
              <b>Pick characters…</b><span>Set every checked feature that picks characters to just the characters you choose.</span></button>
            <hr />
            <button type="button" className="mi" onClick={savePref}>
              <b>{saveNote ?? 'Save as preferred'}</b><span>Keep the current selection in this browser.</span></button>
            <button type="button" className="mi" disabled={!hasPref} onClick={() => {
              const r = restore(store.get(SKEY.pref));
              if (r) choose(() => setS(r));
            }}><b>Load preferred</b><span>Go back to your saved selection.</span></button>
            <hr />
            <button type="button" className="mi" aria-haspopup="dialog" onClick={() => choose(() => setBasicsOpen(true))}>
              <b>Basics…</b><span>Commands, meter, frames, jumps, dizzy and picking characters, said once for every card.</span></button>
          </div>
        </div>
      </div>
      <div className="cmdpanel" id="cmdpanel" hidden={!cmdOpen}>
        <div className="runner" role="radiogroup" aria-label="Run with"><span>Run with:</span>
          {(Object.keys(RUNNERS) as Runner[]).map(r => <label key={r}>
            <input type="radio" name="runner" value={r} checked={runner === r} onChange={() => { setRunner(r); store.set(SKEY.runner, r); }} />
            <span>{r === 'exe' ? <>Patcher program (<code>mvc2-nap</code>)</> : <>Python (<code>tools/mvc2.py</code>)</>}</span>
          </label>)}
          <button type="button" className="iconbtn" aria-controls="cmdpanel" title="Hide the command" aria-label="Hide the command"
            onClick={() => { setCmdOpen(false); document.getElementById('genbtn')?.focus(); }}>&times;</button>
        </div>
        <div className="cmdrow"><code id="cmd">{cmd}</code><button type="button" className="btn" id="copybtn" onClick={copy}>{copyNote}</button></div>
        <p className="cmdhint">{runner === 'exe'
          ? <>Double-click <code>mvc2-nap.exe</code>, locate your disc, paste this into its window and press PATCH!. It also runs in a terminal in the patcher's folder.</>
          : <>Run this in a terminal in the repository folder.</>}</p>
      </div>
    </nav>

    {page === 'nap'
      ? <header className="band top"><div className="wrap">
          <h1>MvC2 New Age of Patches</h1>
          <p className="lede">Bug fixes and balance changes for Marvel vs. Capcom 2 on Dreamcast. <a href={GITHUB}>Get the patcher on GitHub</a>.</p>
        </div></header>
      : <header className="band top mmtop"><div className="wrap">
          <h1>MvC2 Marvelous Mayhem</h1>
          <p className="lede">Bigger, louder changes that push the game somewhere new, kept apart from the fixes. <a href={GITHUB}>Get the patcher on GitHub</a>.</p>
        </div></header>}

    <section className="band">
      <div className="wrap toolbar">
        <div className="search">
          <input type="search" id="q" placeholder="Search patches, characters, moves…" aria-label="Search" autoComplete="off"
            value={q} onChange={e => setQ(e.target.value)} />
          {q && <button type="button" aria-label="Clear search" onClick={() => { setQ(''); document.getElementById('q')?.focus(); }}>&times;</button>}
        </div>
        <button type="button" className="btn tog" aria-pressed={only} onClick={() => setOnly(o => !o)}
          title="Hide every feature, character and option that isn't checked, on both pages"><span className="dot" aria-hidden="true" />Selected only</button>
        <div className="shown">
          <span>{list.length === all.length ? `${all.length} patches` : `Showing ${list.length} of ${all.length}`}</span>
          <button type="button" className="link" onClick={() => act(d => { list.forEach(i => toggle(d, i.id, true)); })}>Check all shown</button>
          <button type="button" className="link" onClick={() => act(d => { list.forEach(i => d.sel.delete(i.id)); fromSel(d); })}>Uncheck all shown</button>
          <button type="button" className="link" onClick={() => setXOpen(p => new Set([...p, ...ids]))}>Expand all</button>
          <button type="button" className="link" onClick={() => setXOpen(p => { const n = new Set(p); ids.forEach(i => n.delete(i)); return n; })}>Collapse all</button>
        </div>
      </div>
    </section>

    <main className="band main" id="main">
      <div className="wrap">
        {list.length > 0
          ? <div className="cards">{cards.map(it => it
              ? <Card key={it.id} it={it} open={xOpen.has(it.id)} onToggle={toggleCard} />
              : <GroupCard key={GROUP.id} members={members} open={xOpen.has(GROUP.id)} onToggle={toggleCard} />)}</div>
          : <p className="empty">
              {only ? (q ? 'No checked patches match.' : 'Nothing on this page is checked.') : 'No patches match.'}{' '}
              <button type="button" className="link" onClick={() => { setQ(''); setOnly(false); }}>{only ? 'Show everything' : 'Clear the search'}</button>
            </p>}
      </div>
    </main>

    <PickerDialog open={pickOpen} startOnly={only} onClose={picked => {
      if (picked) store.set(SKEY.pick, picked);
      setPickOpen(false);
      document.getElementById('setbtn')?.focus();
    }} />
    <DetailsDialog id={detId} onClose={() => setDetId(null)} />
    <BasicsDialog open={basicsOpen} onClose={() => setBasicsOpen(false)} />
    <ComboTipDialog open={tipOpen} onChoose={tipChoice} onClose={() => setTipOpen(false)} />

    <footer className="band foot">
      <div className="wrap">
        <p>By Three Hermanos Games. Programmed with heavy use of AI (Anthropic's Claude). Unofficial fan project, not affiliated with Capcom, Marvel or Sega. <a href={GITHUB}>Source on GitHub</a>{isLocal() ? <>; the outside work it draws on is credited in <a href={siteHref('sources', 'notes')}>Sources</a></> : null}.</p>
        {/* the docs/ pages are built only where they are carried (this computer, or a site built by tools/build_site.py) */}
        {isLocal() ? <p className="tools">Developer tools: <a href={siteHref('moves', 'notes')}>Move viewer</a> · <a href={siteHref('memory', 'notes')}>Memory map</a></p> : null}
      </div>
    </footer>
  </AppCtx.Provider>;
}
