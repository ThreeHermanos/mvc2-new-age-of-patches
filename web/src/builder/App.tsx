/* Mod Builder: a dashboard of the mods saved in this browser. With none open it shows them and
   the call to create one. An open mod is a container of patch cards (the patches page's own),
   filled from the panel on the left, saved by name, and built with the same command. */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { ORDER, PAGES, T, items, type Page } from '../data';
import { Dock } from '../components/Teams';
import { AppCtx, type Ctx, type ModCtx } from '../ctx';
import { SKEY, clone, store, toggle, type Sel, teamFull } from '../model';
import { Cards, cardIds, useExpand } from '../components/Cards';
import { DRAG } from '../components/Card';
import { useCommand } from '../components/CommandPanel';
import { BasicsDialog, DetailsDialog, Modal, PickerDialog } from '../components/Dialogs';
import { SiteMenu } from '../site';
import { RELEASE } from '../release';
import { CreateDialog, RenameDialog } from './CreateDialog';
import { PatchPanel, search } from './PatchPanel';
import { deleteMod, freeName, isModKey, listMods, loadMod, newId, renameMod, saveMod, type Saved } from './library';
import { emptyWork, readMod, releaseNote, writeMod, writePatches, type Issue, type ModFile, type Work } from './mod';

interface Open {
  id: string; name: string; work: Work;
  /** its patches as saved, to know whether anything changed */
  saved: string;
  /** what couldn't be loaded */
  issues: Issue[];
  /** the release it was saved with */
  release: string;
  /** the saved copy still holds what couldn't be loaded, until the next save */
  kept: boolean;
}
const written = (w: Work) => JSON.stringify(writePatches(w));
const plural = (n: number) => `${n} ${n === 1 ? 'patch' : 'patches'}`;
const idOf = () => decodeURIComponent(location.hash.slice(1));
const NOT_SAVED = "Not saved. This browser's storage is blocked or full.";
const when = (iso: string) => { const d = new Date(iso); return isNaN(+d) ? '' : d.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }); };
/** the sets of the open mod that are folded away, kept for every mod */
const FOLD = 'mvc2nap.builder.folded';

/** what couldn't be loaded, a patch a line */
function Issues({ list }: { list: Issue[] }) {
  const by = new Map<string, Issue[]>();
  for (const i of list) by.set(i.patch, [...(by.get(i.patch) ?? []), i]);
  return <ul className="issues">{[...by].map(([p, l]) => <li key={p}><b>{p}</b>
    {l.length === 1 && !l[0].what ? <>: {l[0].why}</> : <ul>{l.map((i, k) => <li key={k}>{i.what && <><i>{i.what}</i>: </>}{i.why}</li>)}</ul>}</li>)}</ul>;
}

/** a menu button; the menu closes on a choice, a click outside or Escape */
function Menu({ label, children }: { label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const click = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); btn.current?.focus(); } };
    document.addEventListener('click', click); document.addEventListener('keydown', key);
    return () => { document.removeEventListener('click', click); document.removeEventListener('keydown', key); };
  }, [open]);
  return <div className="menu" ref={box}>
    <button type="button" className="iconbtn" ref={btn} aria-haspopup="true" aria-expanded={open} title={label} aria-label={label}
      onClick={() => setOpen(o => !o)}><span aria-hidden="true">⋯</span></button>
    <div className="menupop" hidden={!open} onClick={() => setOpen(false)}>{children}</div>
  </div>;
}

export function App() {
  const [mod, setMod] = useState<Open | null>(null);
  const [mods, setMods] = useState<Saved[]>(listMods);
  const [panel, setPanel] = useState(false);
  const [q, setQ] = useState('');
  const [create, setCreate] = useState<{ copy: string | null } | null>(null);
  const [rename, setRename] = useState<{ id: string; name: string } | null>(null);
  const [del, setDel] = useState<{ id: string; name: string } | null>(null);
  const [leave, setLeave] = useState<{ go: () => void } | null>(null);
  const [error, setError] = useState<{ title: string; text: string } | null>(null);
  const [toast, setToast] = useState<{ text: string } | null>(null);
  const [detId, setDetId] = useState<string | null>(null);
  const [basics, setBasics] = useState(false);
  const [pick, setPick] = useState(false);
  /** the Quick launch bar is open into its picker */
  const [launch, setLaunch] = useState(false);
  const [folded, setFolded] = useState<Page[]>(() => { const v = store.get(FOLD); return Array.isArray(v) ? PAGES.map(x => x[0]).filter(p => v.includes(p)) : []; });
  const fold = (p: Page) => { const n = folded.includes(p) ? folded.filter(x => x !== p) : [...folded, p]; setFolded(n); store.set(FOLD, n); };
  const [drag, setDrag] = useState(false);
  const [over, setOver] = useState(false);
  const area = useRef<HTMLElement>(null);
  const x = useExpand(area);
  const file = useRef<HTMLInputElement>(null);

  const now = useMemo(() => mod ? written(mod.work) : '', [mod]);
  const dirty = !!mod && now !== mod.saved;
  const say = (text: string) => setToast({ text });
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 6000);
    return () => clearTimeout(t);
  }, [toast]);
  const refresh = () => setMods(listMods());

  /* ---- which mod is open: the address says (#id), so a reload and Back work ---- */
  const load = useCallback((id: string) => {
    setQ(''); setLaunch(false);
    const r = id ? loadMod(id) : null;
    setMods(listMods());
    if (r?.ok) setMod({ id, name: r.name, work: r.work, release: r.release, saved: written(r.work), issues: r.issues, kept: r.issues.length > 0 });
    else {
      setMod(null); setPanel(false);
      if (id) {
        history.replaceState(null, '', location.pathname + location.search);
        setError(r ? { title: `${r.name || 'This mod'} can't be opened`, text: r.why } : { title: "This mod isn't here", text: "It isn't saved in this browser. It may have been deleted, or saved in another browser." });
      }
    }
    scrollTo(0, 0);
  }, []);
  const go = useCallback((id: string) => {
    history.pushState(null, '', id ? '#' + id : location.pathname + location.search);
    load(id);
  }, [load]);
  /** leave the open mod for something else: asks first when it has unsaved changes */
  const guard = (fn: () => void) => dirty ? setLeave({ go: fn }) : fn();

  const latest = useRef({ mod, dirty });
  latest.current = { mod, dirty };
  useEffect(() => {
    load(idOf());
    const pop = () => {
      const { mod: m, dirty: d } = latest.current, to = idOf();
      if (m && to === m.id) return;
      if (m && d) { history.pushState(null, '', '#' + m.id); setLeave({ go: () => go(to) }); } else load(to);
    };
    const other = (e: StorageEvent) => { if (isModKey(e.key)) setMods(listMods()); };
    addEventListener('popstate', pop); addEventListener('storage', other);
    return () => { removeEventListener('popstate', pop); removeEventListener('storage', other); };
  }, [load, go]);
  useEffect(() => {
    if (!dirty) return;
    const stay = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener('beforeunload', stay);
    return () => removeEventListener('beforeunload', stay);
  }, [dirty]);
  useEffect(() => { document.title = mod ? `${mod.name} · MvC2 Mod Builder` : 'MvC2 Mod Builder'; }, [mod?.name]);   // eslint-disable-line

  /* ---- changing it ---- */
  /** the cards' own changes; a feature a rule switches on (Custom Combo's tip) joins the mod */
  const act = useCallback((fn: (d: Sel) => void) => setMod(m => {
    if (!m) return m;
    const s = clone(m.work.s);
    fn(s);
    return { ...m, work: { s, members: new Set([...m.work.members, ...s.sel]) } };
  }), []);
  const nameOf = (id: string) => items.find(i => i.id === id)?.name ?? id;
  const add = (ids: string[]) => {
    if (!mod) return;
    const fresh = ids.filter(id => !mod.work.members.has(id) && items.some(i => i.id === id));
    if (!fresh.length) { say(ids.length === 1 ? `${nameOf(ids[0])} is already in your mod.` : 'Those patches are already in your mod.'); return; }
    const s = clone(mod.work.s);
    fresh.forEach(id => toggle(s, id, true));
    const off = [...mod.work.s.sel].filter(id => !s.sel.has(id)).map(nameOf);
    setMod({ ...mod, work: { s, members: new Set([...mod.work.members, ...fresh]) } });
    say(`Added ${fresh.length === 1 ? nameOf(fresh[0]) : plural(fresh.length)}.`
      + (off.length ? ` It can't be combined with ${off.join(', ')}, which is now switched off.` : ''));
  };
  const remove = (id: string) => {
    if (!mod) return;
    const s = clone(mod.work.s), members = new Set(mod.work.members);
    toggle(s, id, false); members.delete(id);
    setMod({ ...mod, work: { s, members } });
    say(`Removed ${nameOf(id)}.`);
    area.current?.focus({ preventScroll: true });
  };

  /* ---- saving, files ---- */
  const save = (): boolean => {
    if (!mod) return false;
    if (!saveMod(mod.id, writeMod(mod.name, mod.work))) { setError({ title: `${mod.name} wasn't saved`, text: NOT_SAVED }); return false; }
    setMod(m => m && { ...m, saved: now, release: RELEASE, issues: [], kept: false });   // a change made meanwhile stays, unsaved
    refresh(); say(`Saved ${mod.name}.`);
    return true;
  };
  const created = (name: string, work: Work, issues: Issue[]): string | null => {
    const id = newId();
    if (!saveMod(id, writeMod(name, work))) return NOT_SAVED;
    setCreate(null);
    history.pushState(null, '', '#' + id);
    load(id);
    /* Quick launch still needs its characters */
    if (ORDER.some(f => T[f] && work.s.sel.has(f) && !teamFull(work.s, f))) setLaunch(true);
    /* what the mod it was copied from couldn't load */
    if (issues.length) setMod(m => m && { ...m, issues, kept: false });
    return null;
  };
  const doRename = (name: string): string | null => {
    const m = rename!;
    if (!renameMod(m.id, name)) return NOT_SAVED;
    setMod(o => o && o.id === m.id ? { ...o, name } : o);
    setRename(null); refresh(); say(`Renamed to ${name}.`);
    return null;
  };
  const exportFile = (f: ModFile) => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(f, null, 2) + '\n'], { type: 'application/json' }));
    a.download = (f.name.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '') || 'mod') + '.mvc2mod.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const importFile = async (f: File) => {
    const fail = (text: string) => setError({ title: `${f.name} can't be loaded`, text });
    if (f.size > 1_000_000) return fail('It is too big to be a mod file.');
    let raw: unknown;
    try { raw = JSON.parse(await f.text()); } catch { return fail("It isn't a Mod Builder mod file."); }
    const r = readMod(raw);
    if (!r.ok) return fail(r.why);
    /* stored as it came, so opening it names what this page can't load */
    const { format, version, release, patches } = raw as ModFile, id = newId(), name = freeName(r.name);
    guard(() => {
      if (!saveMod(id, { format, version, release, name, saved: new Date().toISOString(), patches })) return fail(NOT_SAVED);
      go(id);
      say(name === r.name ? `Loaded ${name}.` : `Loaded as ${name}, because you already have a mod called ${r.name}.`);
    });
  };

  /* ---- the page ---- */
  const s = mod?.work.s, members = mod?.work.members;
  const blankSel = useMemo(() => emptyWork().s, []);
  const modCtx: Omit<ModCtx, 'role'> = {
    has: id => !!members?.has(id), add, remove, say, launch: () => setLaunch(true), drag: ids => { setDrag(!!ids); if (!ids) setOver(false); },
  };
  const ctx: Ctx = { s: s ?? blankSel, act, only: false, showDetails: setDetId, showBasics: () => setBasics(true), mod: { ...modCtx, role: 'mod' } };
  const cmd = useCommand(s ?? blankSel, act);
  const inMod = items.filter(i => members?.has(i.id));
  const list = search(inMod, q), ids = cardIds(list);
  const on = s?.sel.size ?? 0;
  const closePanel = () => { setPanel(false); document.getElementById('addbtn')?.focus(); };
  const current = mod && { id: mod.id, name: mod.name, work: mod.work };
  const loadBtn = <button type="button" className="btn" onClick={() => file.current?.click()}>Load a mod file…</button>;

  return <AppCtx.Provider value={ctx}>
    {mod && panel && <PatchPanel mod={modCtx} onClose={closePanel} />}
    <div className={'page' + (mod && panel ? ' withpanel' : '')}>
      <nav className="tabs" aria-label="Mod Builder">
        <SiteMenu current="builder" />
        <a href={location.pathname + location.search} data-page="builder" aria-current={mod ? undefined : 'page'}
          onClick={e => { e.preventDefault(); if (mod) guard(() => go('')); }}>{mod ? '← All mods' : 'Mod Builder'}</a>
        {mod && <div className="gen">
          <button type="button" className="btn addp" id="addbtn" aria-expanded={panel} aria-controls="panel" onClick={() => setPanel(p => !p)}>+ Add patches</button>
          <button type="button" className="btn" id="savebtn" disabled={!dirty && !mod.kept} onClick={save}>{dirty || mod.kept ? 'Save' : 'Saved'}</button>
          {cmd.button}
          <Menu label="Mod menu">
            <button type="button" className="mi" onClick={() => setRename({ id: mod.id, name: mod.name })}><b>Rename…</b></button>
            <button type="button" className="mi" onClick={() => setCreate({ copy: mod.id })}><b>Duplicate…</b><span>A new mod that starts from this one.</span></button>
            <button type="button" className="mi" onClick={() => exportFile(writeMod(mod.name, mod.work))}><b>Save to a file</b><span>To keep it, share it or load it in another browser.</span></button>
            <hr />
            <button type="button" className="mi" onClick={() => setPick(true)}><b>Pick characters…</b><span>Set every patch that picks characters to just the characters you choose.</span></button>
            <button type="button" className="mi" onClick={() => setBasics(true)}><b>Basics…</b><span>Commands, meter, frames, jumps, dizzy and picking characters.</span></button>
            <hr />
            <button type="button" className="mi danger" onClick={() => setDel({ id: mod.id, name: mod.name })}><b>Delete…</b></button>
          </Menu>
        </div>}
        {mod && cmd.panel}
      </nav>

      {!mod ? <>
        <header className="band top"><div className="wrap">
          <h1>MvC2 Mod Builder</h1>
          <p className="lede">Pick your patches, set them up your way, and keep each set as a mod you can open again.</p>
        </div></header>
        <main className="band"><div className="wrap">
          <section className={'cta' + (mods.length ? ' slim' : '')}>
            <div><h2>Create {mods.length ? 'a new' : 'your first'} MvC2 mod</h2>
              <p>Start from scratch, or from a set of patches that is ready to play.</p></div>
            <div className="ctab"><button type="button" className="btn go" id="createbtn" onClick={() => setCreate({ copy: null })}>Create a mod</button>{loadBtn}</div>
          </section>
          {mods.length > 0 && <section className="lib"><h2>Your mods</h2>
            <div className="mods">{mods.map(({ id, read: r }) => <article key={id} className={'modc' + (r.ok ? '' : ' bad')}>
              <h3>{r.name || 'Unnamed mod'}</h3>
              <p className="meta">{r.ok ? plural(r.work.members.size) : "Can't be opened"}{when(r.saved) && ` · saved ${when(r.saved)}`}</p>
              {!r.ok ? <p className="warn">{r.why}</p> : r.issues.length > 0 && <p className="warn">Some of it can't be loaded. Open it to see what.</p>}
              <div className="mft">
                {r.ok && <button type="button" className="btn go" aria-label={`Open ${r.name}`} onClick={() => go(id)}>Open</button>}
                {r.ok && <button type="button" className="link" aria-label={`Duplicate ${r.name}`} onClick={() => setCreate({ copy: id })}>Duplicate</button>}
                <button type="button" className="link danger" aria-label={`Delete ${r.name}`} onClick={() => setDel({ id, name: r.name || 'Unnamed mod' })}>Delete</button>
              </div>
            </article>)}</div>
          </section>}
          <p className="where">Mods are kept in this browser. Save one to a file to move it or to be safe.</p>
        </div></main>
      </> : <main className="band"><div className="wrap">
        <header className="modhd">
          <h1>{mod.name}</h1>
          <p className="lede">{inMod.length === 0 ? 'No patches yet' : <>{plural(inMod.length)}{on < inMod.length && `, ${on} switched on`}</>}{dirty && <span className="unsaved"> · unsaved changes</span>}</p>
        </header>
        {mod.issues.length > 0 && <section className="notice" role="alert">
          <div className="nhd"><h2>Some of this mod couldn't be loaded</h2>
            <button type="button" className="iconbtn" aria-label="Dismiss" title="Dismiss" onClick={() => setMod({ ...mod, issues: [] })}>&times;</button></div>
          {releaseNote(mod.release) && <p>{releaseNote(mod.release)}</p>}
          <Issues list={mod.issues} />
          <p>Everything else loaded. {mod.kept ? 'The saved mod still has these parts. Saving it now removes them.' : "These parts aren't in this mod."}</p>
        </section>}
        <section id="modarea" ref={area} tabIndex={-1} aria-label={`Patches in ${mod.name}`}
          className={'modarea' + (drag ? ' drop' : '') + (over ? ' over' : '')}
          onDragOver={e => { if (e.dataTransfer.types.includes(DRAG)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; setOver(true); } }}
          onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(false); }}
          onDrop={e => { const d = e.dataTransfer.getData(DRAG); if (!d) return; e.preventDefault(); setOver(false); setDrag(false); add(d.split(' ')); }}>
          {drag && <p className="drophint" aria-hidden="true">Drop it here to add it to {mod.name}</p>}
          {inMod.length === 0 ? <div className="emptymod">
            <h2>This mod is empty</h2>
            <p>{panel ? 'Press + Add on a patch, or drag it here.' : 'Add the patches you want in it.'}</p>
            {!panel && <button type="button" className="btn go" onClick={() => setPanel(true)}>+ Add patches</button>}
          </div> : <>
            <div className="toolbar">
              <div className="search">
                <input type="search" id="q" placeholder="Search this mod…" aria-label="Search this mod" autoComplete="off" value={q} onChange={e => setQ(e.target.value)} />
                {q && <button type="button" aria-label="Clear search" onClick={() => { setQ(''); document.getElementById('q')?.focus(); }}>&times;</button>}
              </div>
              <div className="shown">
                {list.length !== inMod.length && <span>Showing {list.length} of {inMod.length}</span>}
                <button type="button" className="link" onClick={() => x.expand(ids)}>Expand all</button>
                <button type="button" className="link" onClick={() => x.collapse(ids)}>Collapse all</button>
              </div>
            </div>
            {list.length === 0 && <p className="empty">No patches in this mod match. <button type="button" className="link" onClick={() => setQ('')}>Clear the search</button></p>}
            {PAGES.map(([p, title]) => {
              const l = list.filter(i => i.page === p);
              /* a search shows what it finds */
              const shut = !q && folded.includes(p), off = l.filter(i => !s!.sel.has(i.id)).length;
              return l.length > 0 && <section key={p} className={'pset ' + p}><h2><button type="button" className="fold" aria-expanded={!shut} disabled={!!q}
                onClick={() => fold(p)}>{title} <small>{l.length}{shut && off > 0 && `, ${off} switched off`}</small></button></h2>{!shut && <Cards list={l} open={x.open} onToggle={x.toggle} />}</section>;
            })}
          </>}
        </section>
      </div></main>}

      <footer className="band foot"><div className="wrap"><p>Patches from release {RELEASE}. By Three Hermanos Games. Unofficial fan project, not affiliated with Capcom, Marvel or Sega.</p></div></footer>
      {mod && <Dock open={launch} setOpen={setLaunch} />}
    </div>

    <input type="file" ref={file} hidden accept=".json,application/json" onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void importFile(f); }} />
    <div className="toast" role="status">{toast && <span>{toast.text}</span>}</div>

    <CreateDialog open={!!create && !leave} copy={create?.copy ?? null} current={current} onClose={() => setCreate(null)}
      onCreate={(name, work, issues) => { if (!dirty) return created(name, work, issues); setLeave({ go: () => { const bad = created(name, work, issues); if (bad) setError({ title: `${name} wasn't created`, text: bad }); } }); return null; }} />
    <RenameDialog mod={rename} onRename={doRename} onClose={() => setRename(null)} />
    <Modal id="deldlg" className="dlg small" open={!!del} onClose={() => setDel(null)} focus=".btn" title={`Delete ${del?.name ?? ''}?`}>
      <div className="dbody"><p>It is removed from this browser and can't be brought back, unless you saved it to a file.</p></div>
      <div className="pft"><button type="button" className="btn" onClick={() => setDel(null)}>Cancel</button>
        <button type="button" className="btn danger" onClick={() => { const d = del!; deleteMod(d.id); setDel(null); say(`Deleted ${d.name}.`); if (mod?.id === d.id) go(''); else refresh(); }}>Delete</button></div>
    </Modal>
    <Modal id="leavedlg" className="dlg small" open={!!leave} onClose={() => setLeave(null)} focus=".btn.go" title={`Save changes to ${mod?.name ?? ''}?`}>
      <div className="dbody"><p>They are lost if you don't save them.</p></div>
      <div className="pft"><button type="button" className="btn" onClick={() => setLeave(null)}>Cancel</button>
        <button type="button" className="btn" onClick={() => { const l = leave!; setLeave(null); l.go(); }}>Don't save</button>
        <button type="button" className="btn go" onClick={() => { const l = leave!; setLeave(null); if (save()) l.go(); }}>Save</button></div>
    </Modal>
    <Modal id="errdlg" className="dlg small" open={!!error} onClose={() => setError(null)} focus=".btn.go" title={error?.title ?? ''}>
      <div className="dbody"><p>{error?.text}</p></div>
      <div className="pft"><button type="button" className="btn go" onClick={() => setError(null)}>OK</button></div>
    </Modal>
    <PickerDialog open={pick} startOnly={false} onClose={p => { if (p) store.set(SKEY.pick, p); setPick(false); }} />
    <DetailsDialog id={detId} onClose={() => setDetId(null)} />
    <BasicsDialog open={basics} onClose={() => setBasics(false)} />
    {cmd.tip}
  </AppCtx.Provider>;
}
