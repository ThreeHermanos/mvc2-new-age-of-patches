/* Create a mod: its name, and what it starts from (nothing, a ready-made set, the patches page's
   selection, or one of the saved mods). */
import { useEffect, useMemo, useState } from 'react';
import { DEFAULT, T, TM } from '../data';
import { SKEY, blank, restore, store, suggested, toggle } from '../model';
import { Modal } from '../components/Dialogs';
import { NAME_MAX, freeName, listMods, nameError, taken, tidy } from './library';
import { cloneWork, emptyWork, workOf, type Issue, type Work } from './mod';

/** the open mod as it is now, saved or not */
export interface Current { id: string; name: string; work: Work }
interface Template { key: string; name: string; note: string; make: () => { work: Work; issues: Issue[] } }
const count = (n: number) => `${n} ${n === 1 ? 'patch' : 'patches'}`;
/** the feature that boots into a fight (Quick Start) */
const QUICK = Object.keys(T)[0];
const plainly = (work: Work) => ({ work, issues: [] });

function templates(current: Current | null): [string, Template[]][] {
  const last = restore(store.get(SKEY.last)), pref = restore(store.get(SKEY.pref)), sug = suggested();
  const page: Template[] = [
    ...(last ? [{ key: 'last', name: 'Your Patch Notes selection', note: `${count(last.sel.size)}, as you last left that page.`, make: () => plainly(workOf(last)) }] : []),
    ...(pref ? [{ key: 'pref', name: 'Your preferred selection', note: `${count(pref.sel.size)}, saved on the Patch Notes page.`, make: () => plainly(workOf(pref)) }] : []),
  ];
  const mods: Template[] = listMods().flatMap(({ id, read }) => {
    if (current?.id === id) return [{ key: 'mod:' + id, name: current.name, note: `${count(current.work.members.size)}, as it is now.`, make: () => plainly(cloneWork(current.work)) }];
    return read.ok ? [{ key: 'mod:' + id, name: read.name, note: count(read.work.members.size) + (read.issues.length ? ". Some of it can't be loaded." : '.'),
      make: () => ({ work: read.work, issues: read.issues }) }] : [];
  });
  return ([
    ['Start fresh', [{ key: 'empty', name: 'From scratch', note: 'An empty mod.', make: () => plainly(emptyWork()) }]],
    ['Start from a set', [
      { key: 'nap', name: 'New Age of Patches', note: `${count(DEFAULT.length)}: every bug fix and balance change.`, make: () => plainly(workOf(blank())) },
      { key: 'suggested', name: 'Suggested Marvelous Mayhem', note: `${count(sug.sel.size)}: New Age of Patches, Magic ROM and Universal Cancel.`, make: () => plainly(workOf(sug)) },
      ...page]],
    ['Start from one of your mods', mods],
  ] as [string, Template[]][]).filter(([, l]) => l.length);
}

function Form({ current, copy, onCreate, onCancel }: {
  current: Current | null; copy: string | null; onCreate: (name: string, work: Work, issues: Issue[]) => string | null; onCancel: () => void;
}) {
  const [groups] = useState(() => templates(current));
  const all = groups.flatMap(g => g[1]);
  const from = copy ? all.find(t => t.key === 'mod:' + copy) : undefined;
  const [key, setKey] = useState(from?.key ?? 'empty');
  const [name, setName] = useState(() => from ? freeName(from.name) : '');
  const [error, setError] = useState<string | null>(null);
  const [quick, setQuick] = useState(false);
  /** what it starts from has it already */
  const has = useMemo(() => all.find(t => t.key === key)!.make().work.members.has(QUICK), [key]);   // eslint-disable-line
  /* a name that is taken shows at once, an empty one only when Create is pressed */
  const shown = error ?? (tidy(name) && taken(name) ? nameError(name) : null);
  return <form noValidate onSubmit={e => {
    e.preventDefault();
    const bad = nameError(name);
    if (bad) { setError(bad); document.getElementById('modname')?.focus(); return; }
    const { work, issues } = all.find(t => t.key === key)!.make();
    if (quick && !has) { toggle(work.s, QUICK, true); work.s.tm[QUICK] = TM[QUICK][0][0]; work.members.add(QUICK); }
    setError(onCreate(tidy(name), work, issues));
  }}>
    <div className="dbody">
      <label className="field"><span>Name</span>
        <input id="modname" type="text" value={name} maxLength={NAME_MAX} autoComplete="off" placeholder="My mod"
          aria-invalid={!!shown} aria-describedby={shown ? 'modname-err' : undefined}
          onChange={e => { setName(e.target.value); setError(null); }} /></label>
      {shown && <p className="ferr" id="modname-err" role="alert">{shown}</p>}
      {groups.map(([title, list]) => <fieldset key={title} className="tpls"><legend>{title}</legend>
        {list.map(t => <label key={t.key} className="tpl"><input type="radio" name="tpl" checked={key === t.key} onChange={() => setKey(t.key)} />
          <span><b>{t.name}</b><small>{t.note}</small></span></label>)}
      </fieldset>)}
      <fieldset className="tpls"><legend>Testing</legend>
        <label className="tpl"><input type="checkbox" checked={quick || has} disabled={has} onChange={e => setQuick(e.target.checked)} />
          <span><b>Quick launch into Training</b><small>{has ? 'What it starts from already has Quick Start.' : 'Adds Quick Start: the game boots straight into Training with two teams you pick.'}</small></span></label>
      </fieldset>
    </div>
    <div className="pft">
      <button type="button" className="btn" onClick={onCancel}>Cancel</button>
      <button type="submit" className="btn go">Create mod</button>
    </div>
  </form>;
}

/** copy: the id of the saved mod it starts from (Duplicate), or null */
export function CreateDialog({ open, copy, current, onCreate, onClose }: {
  open: boolean; copy: string | null; current: Current | null;
  /** makes and opens the mod; an error message when it couldn't be saved */
  onCreate: (name: string, work: Work, issues: Issue[]) => string | null; onClose: () => void;
}) {
  return <Modal id="createdlg" className="dlg" focus="#modname" open={open} onClose={onClose} title={copy ? 'Duplicate a mod' : 'Create a mod'}>
    {open && <Form current={current} copy={copy} onCreate={onCreate} onCancel={onClose} />}
  </Modal>;
}

export function RenameDialog({ mod, onRename, onClose }: { mod: { id: string; name: string } | null; onRename: (name: string) => string | null; onClose: () => void }) {
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (mod) { setName(mod.name); setError(null); } }, [mod]);
  return <Modal id="renamedlg" className="dlg small" focus="input" open={!!mod} onClose={onClose} title="Rename the mod">
    {mod && <form noValidate onSubmit={e => { e.preventDefault(); setError(nameError(name, mod.id) ?? onRename(tidy(name))); }}>
      <div className="dbody">
        <label className="field"><span>Name</span><input type="text" value={name} maxLength={NAME_MAX} autoComplete="off"
          aria-invalid={!!error} onChange={e => { setName(e.target.value); setError(null); }} /></label>
        {error && <p className="ferr" role="alert">{error}</p>}
      </div>
      <div className="pft"><button type="button" className="btn" onClick={onClose}>Cancel</button><button type="submit" className="btn go">Rename</button></div>
    </form>}
  </Modal>;
}
