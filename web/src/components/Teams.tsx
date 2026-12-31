/* Teams in Mod Builder: the saved teams of three (kept in this browser, for every mod), dragging
   one onto a side of Quick Start or onto a patch that picks characters, the editor of a team's
   places, and the Quick launch bar at the bottom of an open mod. Everything a drag does has a
   button or a menu too. */
import { useEffect, useRef, useState, useSyncExternalStore, type DragEvent, type ReactNode } from 'react';
import { BYID, CHN, ORDER, R, T, TM } from '../data';
import { useApp } from '../ctx';
import { add, fromSel, pickedChars, rSync, store, teamFromPick, teamSwap, toggle } from '../model';
import assists from '../data/assists.json';
import { CharSelect, Face, type Badge } from './CharSelect';
import { Modal } from './Dialogs';
import { ASSIST, SLOT } from './RowParts';

/* ---- a team: characters, each with its assist type ('ryu', 'ryu:b', 'ryu:g') ---- */

const who = (v: string) => v.replace(/:[bg]$/, ''), type = (v: string) => v.slice(who(v).length);
const okChar = (v: unknown): v is string => typeof v === 'string' && Object.prototype.hasOwnProperty.call(CHN, who(v));
const names = (t: string[]) => t.map(v => CHN[who(v)]).join(', ');
const picked = (t: string[]) => t.filter(Boolean);

type Assists = Record<string, (string | null)[]>;
/** the move a character does on each assist type, counting the patches that are on */
function assistMove(sel: Set<string>, c: string, i: number) {
  for (const [f, cs] of Object.entries(assists.patched as Record<string, Assists>)) {
    const m = sel.has(f) && cs[c]?.[i];
    if (m) return `${m} (patched)`;
  }
  return (assists.base as Assists)[c][i];
}

/* ---- the saved teams ---- */

export interface Team { id: string; name: string; team: string[] }
const KEY = 'mvc2nap.teams';
const read = (): Team[] => {
  const l = store.get(KEY);
  return !Array.isArray(l) ? [] : l.filter((t): t is Team => !!t && typeof t.id === 'string' && typeof t.name === 'string'
    && Array.isArray(t.team) && t.team.length === 3 && t.team.every(okChar));
};
let saved: Team[] | null = null;
const subs = new Set<() => void>();
const changed = () => { saved = null; subs.forEach(f => f()); };
addEventListener('storage', e => { if (e.key === KEY || e.key === null) changed(); });
const useTeams = () => useSyncExternalStore(f => { subs.add(f); return () => { subs.delete(f); }; }, () => saved ??= read());
/** false: the browser refused */
const write = (l: Team[]) => { const ok = store.set(KEY, l); changed(); return ok; };
const nameOf = (t: Team) => t.name || names(t.team);
const NOT_SAVED = "The team wasn't saved. This browser's storage is blocked or full.";
/** keeps a team; what to tell the user */
function keep(team: string[], name = '', id?: string): string {
  const l = read(), same = l.find(t => t.id !== id && t.team.join() === team.join());
  if (same && !id) return `You already have that team: ${nameOf(same)}.`;
  const t = { id: id ?? crypto.randomUUID?.() ?? String(Date.now()), name, team };
  return write(id && l.some(x => x.id === id) ? l.map(x => x.id === id ? t : x) : [...l, t]) ? `Saved the team ${nameOf(t)}.` : NOT_SAVED;
}

/* ---- dragging ---- */

/** the type dragged characters carry (JSON: one, a team of three or both teams) */
const TEAM = 'application/x-mvc2-team';
/** ... and where they came from: the feature and side, or the feature and place */
const SIDE = 'application/x-mvc2-side', PLACE = 'application/x-mvc2-place';

function startTeam(e: DragEvent, team: string[]) {
  e.stopPropagation();
  e.dataTransfer.effectAllowed = 'copyMove';
  e.dataTransfer.setData(TEAM, JSON.stringify(team));
  /* the places it can go light up; after this event, or the browser can drop the drag */
  setTimeout(() => document.body.classList.add('dragteam'));
  const end = () => {
    setTimeout(() => document.body.classList.remove('dragteam'));
    removeEventListener('dragend', end, true); removeEventListener('drop', end, true);
  };
  addEventListener('dragend', end, true); addEventListener('drop', end, true);
}
const dropped = (e: DragEvent): string[] => {
  try { const t: unknown = JSON.parse(e.dataTransfer.getData(TEAM)); return Array.isArray(t) && t.length <= 6 ? t.filter(okChar) : []; } catch { return []; }
};

/** a place dragged characters can be dropped on. over: they are above it now, 'only' with Alt held */
function useDrop(ok: (types: readonly string[]) => boolean, drop: (team: string[], alt: boolean, e: DragEvent) => void) {
  const [over, setOver] = useState<'add' | 'only' | null>(null);
  const mine = (e: DragEvent) => e.dataTransfer.types.includes(TEAM) && ok(e.dataTransfer.types);
  return { over, props: {
    onDragOver: (e: DragEvent) => { if (!mine(e)) return; e.preventDefault(); e.stopPropagation(); e.dataTransfer.dropEffect = 'copy'; setOver(e.altKey ? 'only' : 'add'); },
    onDragLeave: (e: DragEvent) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(null); },
    onDrop: (e: DragEvent) => { if (!mine(e)) return; e.preventDefault(); e.stopPropagation(); setOver(null); const t = dropped(e); if (t.length) drop(t, e.altKey, e); },
  } };
}

/* ---- characters into a patch that picks characters ---- */

/** adds the characters a feature can take to its picked ones, or picks only them */
function useTake(f: string) {
  const { act, mod } = useApp();
  return (team: string[], only: boolean) => {
    const r = R[f], can = new Set(r.chars.map(c => c[0])), cs = [...new Set(team.map(who))];
    const yes = cs.filter(c => can.has(c)), no = cs.filter(c => !can.has(c));
    const why = no.map(c => { const l = [...(r.fixed ?? []), ...(r.off ?? [])].find(x => x[0] === c); return CHN[c] + (l ? ` (${l[2]})` : ''); }).join(', ');
    if (yes.length) act(d => { if (only) d.rc[f].clear(); yes.forEach(c => d.rc[f].add(c)); rSync(d, f); });
    mod?.say(!yes.length ? `${BYID[f].name} can't take ${why}.`
      : `${BYID[f].name}: ${only ? 'picked only' : 'added'} ${names(yes)}.` + (no.length ? ` Left out: ${why}.` : ''));
  };
}
/** a card in a mod whose feature picks characters takes dropped ones */
export function useRosterDrop(f: string) {
  const { mod } = useApp(), on = mod?.role === 'mod' && !!R[f];
  const take = useTake(on ? f : ORDER.find(x => R[x])!);
  const d = useDrop(() => on, take);
  return on ? { cls: ' teamdrop' + (d.over ? ' over' : ''), props: d.props, hint: d.over && <DropHint only={d.over === 'only'} /> } : { cls: '', props: {}, hint: null };
}
const DropHint = ({ only }: { only: boolean }) => <p className="drophere" aria-hidden="true">
  <b>{only ? 'Drop to pick only these' : 'Drop to add these'}</b><span>{only ? 'Let go of Alt to add them' : 'Hold Alt to pick only these'}</span></p>;

/** the two teams of the Quick Start in this mod, if it is there */
const useQuick = () => { const { s, mod } = useApp(); const f = ORDER.find(i => T[i] && mod?.has(i)); return { f, t: f ? s.team[f] : [] }; };

/** the same without dragging: a menu of the teams on a patch that picks characters */
export function TeamMenu({ f }: { f: string }) {
  const teams = useTeams(), take = useTake(f), six = picked(useQuick().t);
  if (!teams.length && !six.length) return null;
  const all: [string, string, string[]][] = [...(six.length ? [['quick', 'Both Quick Start teams', six] as [string, string, string[]]] : []), ...teams.map(t => [t.id, nameOf(t), t.team] as [string, string, string[]])];
  return <span className="rset"><select value="" aria-label="Add or pick a team" title="You can also drag a team here" onChange={e => {
    const [how, id] = [e.target.value.slice(0, 1), e.target.value.slice(1)], t = all.find(x => x[0] === id);
    if (t) take(t[2], how === '=');
  }}><option value="">Teams…</option>
    <optgroup label="Add to the picked characters">{all.map(([id, n]) => <option key={id} value={'+' + id}>{n}</option>)}</optgroup>
    <optgroup label="Pick only">{all.map(([id, n]) => <option key={id} value={'=' + id}>{n}</option>)}</optgroup>
  </select></span>;
}

/* ---- showing a team ---- */

function Strip({ t }: { t: string[] }) {
  return <span className="strip">{t.map((v, i) => v
    ? <span key={i} className="mini" title={`${CHN[who(v)]}, ${ASSIST.find(a => a[0] === type(v))![1]} assist`}><Face c={who(v)} text /><i className={type(v).slice(1) || 'a'}>{ASSIST.find(a => a[0] === type(v))![1]}</i></span>
    : <span key={i} className="mini none"><span className="face" /></span>)}</span>;
}

/** something that acts as a button and can be dragged (a <button> can't, in every browser) */
function Grab({ className, label, title, onClick, onDragStart, children }: {
  className: string; label: string; title: string; onClick: (alt: boolean) => void; onDragStart?: (e: DragEvent) => void; children: ReactNode;
}) {
  return <div role="button" tabIndex={0} className={className} aria-label={label} title={title} draggable={!!onDragStart} onDragStart={onDragStart}
    onClick={e => onClick(e.altKey)} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClick(e.altKey); } }}>{children}</div>;
}

/** the saved teams in a row, each to drag. onUse: what a click does (in Pick characters it adds the
 *  team, with Alt it picks only them); without it a click opens the team to change it */
function Tray({ onUse, onEdit }: { onUse?: (team: string[], only: boolean) => void; onEdit?: (t: Team) => void }) {
  const teams = useTeams();
  return <>{teams.map(t => <Grab key={t.id} className="tchip" label={onUse ? `Add ${nameOf(t)}` : `Change the team ${nameOf(t)}`}
    title={names(t.team) + (onUse ? '. Click or drag to add them. With Alt, pick only them.' : '. Drag it onto a side or onto a patch that picks characters. Click to change it.')}
    onClick={alt => onUse ? onUse(t.team, alt) : onEdit!(t)} onDragStart={e => startTeam(e, t.team)}><Strip t={t.team} />{t.name && <span>{t.name}</span>}</Grab>)}</>;
}

/** Pick characters' teams: the saved ones and Quick Start's two, over the globe they are dropped on */
export function PickTeams({ onUse, children }: { onUse: (chars: string[], only: boolean) => void; children: ReactNode }) {
  const use = (t: string[], only: boolean) => onUse([...new Set(t.map(who))], only);
  const d = useDrop(() => true, use), teams = useTeams(), six = picked(useQuick().t);
  return <>
    {(teams.length > 0 || six.length > 0) && <div className="ptray" role="group" aria-label="Teams"><span>Teams:</span>
      {six.length > 0 && <Grab className="tchip" label="Add both Quick Start teams" title={`${names(six)}. Click or drag to add them. With Alt, pick only them.`}
        onClick={alt => use(six, alt)} onDragStart={e => startTeam(e, six)}><Strip t={six} /><span>Quick Start</span></Grab>}
      <Tray onUse={use} /></div>}
    <div className={'teamdrop' + (d.over ? ' over' : '')} {...d.props}>{children}{d.over && <DropHint only={d.over === 'only'} />}</div>
  </>;
}

/* ---- the editor of a team's places ---- */

/** Characters picked on the arcade's character select, in the order they are clicked, and listed
 *  beside it in that order: one team of three, or two. A row can be dragged or moved to change the
 *  order, or clicked to say which place the next character takes */
function Editor({ id, t, set, swap, head, sideOf, onSide, tools }: {
  /** what its rows are dragged as part of */
  id: string; t: string[]; set: (i: number, v: string) => void; swap: (i: number, j: number) => void;
  /** over the globe */
  head?: ReactNode;
  /** beside a side's name */
  tools?: (side: number) => ReactNode;
  /** characters dropped on a side */
  onSide?: (side: number, team: string[], e: DragEvent) => void;
  sideOf: (side: number) => string;
}) {
  const { s } = useApp();
  /** the place chosen on the list; otherwise the first empty one is filled */
  const [aim, setAim] = useState<number | null>(null);
  const [drag, setDrag] = useState<number | null>(null);
  const [over, setOver] = useState<number | null>(null);
  const empty = t.findIndex(v => !v), cur = aim ?? (empty < 0 ? null : empty), two = t.length > 3;
  const move = (i: number, j: number) => { setAim(null); swap(i, j); };
  const pick = (c: string) => {
    const has = t.findIndex(v => who(v) === c);
    if (aim === null && has >= 0) return set(has, '');
    if (cur === null) return;
    set(cur, c + type(t[cur])); setAim(null);
  };
  const marks = new Map<string, Badge[]>();
  t.forEach((v, i) => { if (v) marks.set(who(v), [...(marks.get(who(v)) ?? []), { n: i % 3 + 1, side: i < 3 ? 1 : 2 }]); });
  const place = (i: number) => (two ? `Player ${i < 3 ? 1 : 2} ` : '') + SLOT[i % 3];
  const row = (i: number) => {
    const v = t[i], c = who(v), side = i < 3 ? 0 : 1;
    return <li key={i} className={(cur === i ? 'cur' : '') + (v ? '' : ' none') + (drag === i ? ' drag' : '') + (over === i && drag !== i ? ' over' : '')}
      draggable={!!v} onDragStart={e => { startTeam(e, [v]); e.dataTransfer.setData(PLACE, `${id} ${i}`); setDrag(i); }}
      onDragEnd={() => { setDrag(null); setOver(null); }}
      onDragOver={e => { if (e.dataTransfer.types.includes(PLACE)) { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; setOver(i); } }}
      onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(null); }}
      onDrop={e => { const [g, from] = e.dataTransfer.getData(PLACE).split(' '); if (g !== id) return; e.preventDefault(); setDrag(null); setOver(null); if (+from !== i) move(+from, i); }}>
      {/* not a <button>: a row can't be dragged by one */}
      <div role="button" tabIndex={0} className="tpick" aria-pressed={cur === i} title={v ? 'Replace this character' : 'Pick this one next'}
        aria-label={`${place(i)}: ${v ? CHN[c] : 'empty'}`} onClick={() => setAim(aim === i ? null : i)}
        onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setAim(aim === i ? null : i); } }}>
        <b className={'pn p' + (side + 1)}>{i % 3 + 1}</b>{v ? <Face c={c} /> : <span className="face" />}
        <span><small>{SLOT[i % 3]}</small>{v ? CHN[c] : 'Empty'}</span></div>
      {v && <span className="tacts">
        <span className="tassist" role="group" aria-label={`${place(i)}: assist type`}>{ASSIST.map(([k, n], a) =>
          <button key={k} type="button" className={k.slice(1) || 'a'} aria-pressed={type(v) === k} title={`${n} assist: ${assistMove(s.sel, c, a)}`} onClick={() => set(i, c + k)}>{n}</button>)}</span>
        <button type="button" className="tmove" disabled={i === 0} aria-label={`Move ${CHN[c]} up`} title="Move up" onClick={() => move(i, i - 1)}>▲</button>
        <button type="button" className="tmove" disabled={i === t.length - 1} aria-label={`Move ${CHN[c]} down`} title="Move down" onClick={() => move(i, i + 1)}>▼</button>
        <button type="button" className="tmove" aria-label={`Remove ${CHN[c]}`} title="Remove" onClick={() => { setAim(null); set(i, ''); }}>×</button>
      </span>}
    </li>;
  };
  return <>
    {head}
    <div className="cselrow two">
      <CharSelect label={two ? 'Pick two teams of three' : 'Pick a team of three'} picked={marks} onPick={pick}
        foot={cur === null ? `All ${two ? 'six' : 'three'} are picked. To replace one, click it in the list.` : `Next: ${place(cur)}`} />
      <div className="cside"><div className="cteam">{(two ? [0, 1] : [0]).map(side =>
        <SideBox key={side} side={side} name={sideOf(side)} tools={tools?.(side)} onTeam={onSide && ((x, e) => { setAim(null); onSide(side, x, e); })}>
          <ol>{[0, 1, 2].map(j => row(side * 3 + j))}</ol></SideBox>)}</div></div>
    </div>
  </>;
}
function SideBox({ side, name, tools, onTeam, children }: { side: number; name: string; tools?: ReactNode; onTeam?: (t: string[], e: DragEvent) => void; children: ReactNode }) {
  const d = useDrop(ts => !!onTeam && !ts.includes(PLACE), (t, _, e) => onTeam!(t, e));
  return <section className={`p${side + 1}${onTeam ? ' teamdrop' : ''}${d.over ? ' over' : ''}`} aria-label={name} {...d.props}>
    <div className="sidehd"><h4>{name}</h4>{tools}</div>{children}</section>;
}

/** build or change a saved team */
function TeamDialog({ team, onClose }: { team: Team | 'new' | null; onClose: () => void }) {
  return <Modal id="teamdlg" className="dlg wide" open={!!team} onClose={onClose} title={team === 'new' ? 'Build a team' : 'Change a team'}>
    {team && <TeamForm key={team === 'new' ? 'new' : team.id} was={team === 'new' ? null : team} onClose={onClose} />}
  </Modal>;
}
function TeamForm({ was, onClose }: { was: Team | null; onClose: () => void }) {
  const say = useApp().mod!.say;
  const [t, setT] = useState(() => was ? [...was.team] : ['', '', '']);
  const [name, setName] = useState(was?.name ?? '');
  const full = t.every(Boolean);
  return <form onSubmit={e => { e.preventDefault(); if (!full) return; say(keep(t, name.trim(), was?.id)); onClose(); }}>
    <div className="dbody">
      <label className="field"><span>Name (optional)</span><input type="text" value={name} maxLength={40} autoComplete="off"
        placeholder={full ? names(t) : 'The characters, if you leave it empty'} onChange={e => setName(e.target.value)} /></label>
      <Editor id="team" t={t} set={(i, v) => setT(p => p.map((x, k) => k === i ? v : x))} sideOf={() => 'Team'}
        swap={(i, j) => setT(p => p.map((x, k) => k === i ? p[j] : k === j ? p[i] : x))} />
    </div>
    <div className="pft">
      {was && <button type="button" className="link danger" onClick={() => { say(write(read().filter(x => x.id !== was.id)) ? `Deleted the team ${nameOf(was)}.` : NOT_SAVED); onClose(); }}>Delete the team</button>}
      <button type="button" className="btn" onClick={onClose}>Cancel</button>
      <button type="submit" className="btn go" disabled={!full}>Save team</button>
    </div>
  </form>;
}

/* ---- the Quick launch bar ---- */

/** the bar at the bottom of an open mod: Quick Start's mode and two teams while the mod has it, and
 *  the saved teams. It opens upward into the picker of the six characters, which closes with either
 *  Close button, a click on the page behind it or Escape */
export function Dock({ open, setOpen }: { open: boolean; setOpen: (open: boolean) => void }) {
  const { s, act, mod, showDetails } = useApp();
  const teams = useTeams(), { f, t } = useQuick();
  const [edit, setEdit] = useState<Team | 'new' | null>(null);
  const box = useRef<HTMLElement>(null), say = mod!.say;
  /* what is above the bar's height must stay clear of it (the toast) */
  useEffect(() => {
    const o = new ResizeObserver(([e]) => document.documentElement.style.setProperty('--dock', `${Math.round(e.contentRect.height)}px`));
    o.observe(box.current!.querySelector('.dockbar')!);
    return () => { o.disconnect(); document.documentElement.style.removeProperty('--dock'); };
  }, []);
  const side = (n: number) => t.slice(n * 3, n * 3 + 3), left = t.filter(v => !v).length;
  const put = (fn: (x: string[]) => string[]) => act(d => { d.team[f!] = fn(d.team[f!]); add(d, f!); fromSel(d); });
  const load = (n: number, x: string[]) => {
    if (x.length === 6) put(() => x);
    else if (x.length === 3) put(o => n ? [...o.slice(0, 3), ...x] : [...x, ...o.slice(3)]);
    else return;
    say(x.length === 6 ? 'Loaded both teams.' : `Player ${n + 1}: ${names(x)}.`);
  };
  /** a team dropped on a side: the other side's trades places with it */
  const drop = (n: number, x: string[], e: DragEvent) => {
    if (e.dataTransfer.getData(SIDE) !== `${f} ${1 - n}`) return load(n, x);
    put(o => [...o.slice(3), ...o.slice(0, 3)]); say('Swapped the two teams.');
  };
  const dragSide = (n: number) => side(n).every(Boolean) ? (e: DragEvent) => { startTeam(e, side(n)); e.dataTransfer.setData(SIDE, `${f} ${n}`); } : undefined;
  const tray = useDrop(ts => ts.includes(SIDE), x => { if (x.length === 3) say(keep(x)); });
  const fromPick = f ? teamFromPick(f, pickedChars()) : null;
  const shown = open && !!f;
  const close = () => { setOpen(false); document.getElementById('launchbtn')?.focus(); };
  useEffect(() => {
    if (!shown) return;
    /* a dialog, a menu and the patch panel close themselves first */
    const key = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented || document.querySelector('dialog[open], .menupop:not([hidden])') || (e.target as Element).closest?.('.panel')) return;
      setOpen(false); document.getElementById('launchbtn')?.focus();
    };
    document.addEventListener('keydown', key, true);
    return () => document.removeEventListener('keydown', key, true);
  }, [shown, setOpen]);
  return <>{shown && <div className="dockback" aria-hidden="true" onClick={close} />}
  <aside className={'dock' + (shown ? ' open' : '')} aria-label="Quick launch and teams" ref={box}>
    {shown && <div className="dockhd"><h2>Quick launch characters</h2>
      <button type="button" className="btn dockx" onClick={close}>Close <span aria-hidden="true">&times;</span></button></div>}
    {shown && <div className="dockbody" id="dockbody">
      <Editor id={f} t={t} set={(i, v) => put(o => o.map((x, k) => k === i ? v : x))} sideOf={n => `Player ${n + 1}`}
        swap={(i, j) => act(d => { teamSwap(d, f, i, j); fromSel(d); })} onSide={drop}
        tools={n => <span className="rset">
          {teams.length > 0 && <select value="" aria-label={`Load a team for player ${n + 1}`} onChange={e => { const x = teams.find(y => y.id === e.target.value); if (x) load(n, x.team); }}>
            <option value="">Load a team…</option>{teams.map(x => <option key={x.id} value={x.id}>{nameOf(x)}</option>)}</select>}
          {side(n).every(Boolean) && <button type="button" className="link" onClick={() => say(keep(side(n)))}>Save as a team</button>}</span>}
        head={<div className="rhd"><span className="rcount">{BYID[f].name}: {6 - left} of 6 picked</span><span className="rset">
          <button type="button" className="link" onClick={() => put(o => [...o.slice(3), ...o.slice(0, 3)])}>Swap sides</button>
          <button type="button" className="link" onClick={() => act(d => { d.team[f] = d.team[f].map(() => ''); })}>Clear all</button>
          {fromPick && fromPick.some((c, i) => who(t[i]) !== c) && <button type="button" className="link" onClick={() => put(() => [...fromPick])}>Use the six from Pick characters</button>}
          <button type="button" className="link" onClick={() => showDetails(f)}>Details</button>
          <button type="button" className="link" onClick={() => { setOpen(false); mod!.remove(f); }}>Remove Quick Start</button></span></div>} />
    </div>}
    <div className="dockbar">
      {f ? <div className="launch" role="group" aria-label="Quick launch">
        <label className="lon" title="Off: it stays in the mod but isn't in the build"><input type="checkbox" checked={s.sel.has(f)} onChange={e => { const v = e.target.checked; act(d => toggle(d, f, v)); }} /><b>Quick launch</b></label>
        {TM[f] && <span className="seg" role="group" aria-label="Starts in">{TM[f].map(([m, n]) => <button key={m} type="button" aria-pressed={s.tm[f] === m}
          onClick={() => act(d => { d.tm[f] = m; add(d, f); fromSel(d); })}>{n}</button>)}</span>}
        <span className="versus">
          {[0, 1].map(n => <DockSide key={n} n={n} t={side(n)} onClick={() => setOpen(!open)} onDragStart={dragSide(n)} onTeam={(x, e) => drop(n, x, e)} />)}
          {left === 0 && <Grab className="all6" label="Both teams" title="Drag both teams onto a patch that picks characters" onClick={() => setOpen(!open)} onDragStart={e => startTeam(e, t)}>⠿ all 6</Grab>}
        </span>
        <button type="button" className={'btn' + (left || shown ? ' go' : '')} id="launchbtn" aria-expanded={shown} aria-controls="dockbody" onClick={() => setOpen(!open)}>{shown ? 'Close' : left ? `Pick ${left} character${left === 1 ? '' : 's'}` : 'Change'} <span className={'chev' + (shown ? ' down' : '')} aria-hidden="true" /></button>
      </div> : <button type="button" className="link" onClick={() => { mod!.add([Object.keys(T)[0]]); setOpen(true); }}>+ Quick launch into a fight</button>}
      <div className={'tray' + (tray.over ? ' over' : '')} role="group" aria-label="Saved teams" {...tray.props}>
        <span className="trayname">Teams</span>
        <button type="button" className="btn newteam" onClick={() => setEdit('new')}>+ New team</button><Tray onEdit={setEdit} />
      </div>
    </div>
    <TeamDialog team={edit} onClose={() => setEdit(null)} />
  </aside></>;
}
function DockSide({ n, t, onClick, onDragStart, onTeam }: { n: number; t: string[]; onClick: () => void; onDragStart?: (e: DragEvent) => void; onTeam: (t: string[], e: DragEvent) => void }) {
  const d = useDrop(ts => !ts.includes(PLACE), (x, _, e) => onTeam(x, e));
  return <div className={`dside p${n + 1} teamdrop${d.over ? ' over' : ''}`} {...d.props}>
    <Grab className="dteam" label={`Player ${n + 1}: ${names(picked(t)) || 'nobody picked'}`} title={`Player ${n + 1}. Drop a team here to load it.`} onClick={onClick} onDragStart={onDragStart}>
      <b className={'pn p' + (n + 1)}>P{n + 1}</b><Strip t={t} /></Grab></div>;
}
