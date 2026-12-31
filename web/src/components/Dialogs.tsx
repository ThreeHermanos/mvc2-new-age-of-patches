/* The dialogs: a Marvelous Mayhem feature's Details, and the character picker. */
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { BASICS, BYID, CH, CHN, ORDER, R, T, X } from '../data';
import { useApp } from '../ctx';
import { CharSelect } from './CharSelect';
import { PickTeams } from './Teams';
import { GROUND_ALL, SKEY, rSync, store, teamFromPick } from '../model';
import { Cell, norm } from '../text';

const CloseIcon = () => <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
  <path d="M6 6l12 12M18 6L6 18" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>;

/** a modal <dialog> that follows `open`; Escape, the close button or a click outside it closes it */
export function Modal({ id, open, onClose, title, children, describedBy, className, focus }: {
  id: string; open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; describedBy?: string; className?: string;
  /** what takes focus when it opens (a selector); the first button otherwise */
  focus?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    if (open && !d.open) { d.showModal(); if (focus) d.querySelector<HTMLElement>(focus)?.focus(); }
    else if (!open && d.open) d.close();
  }, [open]);
  /* the close event comes late: by then the dialog may be open again */
  return <dialog ref={ref} id={id} className={className} aria-labelledby={id + '-hd'} aria-describedby={describedBy} onClose={() => { if (!ref.current?.open) onClose(); }}
    onClick={e => { if (e.target === ref.current) onClose(); }}>
    <div className="dhd"><h2 id={id + '-hd'}>{title}</h2>
      <button type="button" className="iconbtn" aria-label="Close" onClick={onClose}><CloseIcon /></button></div>
    {children}
  </dialog>;
}

export function DetailsDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const it = id ? BYID[id] : null;
  const body = useRef<HTMLDivElement>(null);
  useEffect(() => { if (body.current) body.current.scrollTop = 0; }, [id]);
  return <Modal id="detdlg" open={!!it} onClose={onClose} title={it?.name ?? ''}>
    <div className="dbody" ref={body}>{it && <Cell text={it.details} />}</div>
  </Modal>;
}

/** The Basics: the facts many cards lean on (commands, meter, frames, jumps, dizzy, picking characters),
 *  said once here (sheet 'Basics' of patch_notes.xlsx). */
export function BasicsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return <Modal id="basicsdlg" open={open} onClose={onClose} title="Basics">
    <div className="dbody">{BASICS.map(([topic, body]) => <section key={topic}><h3>{topic}</h3><Cell text={body} /></section>)}</div>
  </Modal>;
}

/** Before copying the command with Custom Combo checked: suggest extended ground combos for
 *  every character. Each button copies; closing it (Escape, ×, a click outside) copies nothing. */
export function ComboTipDialog({ open, onChoose, onClose }: {
  open: boolean; onChoose: (addGround: boolean) => void; onClose: () => void;
}) {
  const { s } = useApp();
  const yes = useRef<HTMLButtonElement>(null);
  /* the Modal's showModal runs first (a child's effect), then the recommended choice takes focus */
  useEffect(() => { if (open) yes.current?.focus(); }, [open]);
  const ground = BYID[GROUND_ALL]?.name ?? 'Extended ground combos';
  const drops = (X[GROUND_ALL] ?? []).filter(f => s.sel.has(f) && BYID[f]).map(f => BYID[f].name);
  return <Modal id="ccdlg" open={open} onClose={onClose} title="Custom Combo tip" describedBy="ccdlg-body">
    <div className="dbody" id="ccdlg-body">
      <p>Custom Combo plays best with extended ground combos for every character, so the shadows have longer ground combos to copy.</p>
      <p>Check <b>{ground}</b>, with every character picked, before copying the command?</p>
      {drops.length > 0 && <p className="ghelp">This unchecks {drops.join(', ')}, which can't be built with it.</p>}
    </div>
    <div className="pft">
      <button type="button" className="btn" onClick={() => onChoose(false)}>Copy as it is</button>
      <button type="button" className="btn" id="ccyes" ref={yes} onClick={() => onChoose(true)}>Turn on for everyone and copy</button>
    </div>
  </Modal>;
}

/** why a character can't take a feature */
const whyNot = (f: string, c: string) => (R[f].off ?? []).find(y => y[0] === c)?.[2] ?? 'Not in its list';

/** Pick characters (gear menu): every checked feature that picks characters gets just the
 *  characters picked here that it can take (the rest of its list unchecked; a feature that can
 *  take none of them is unchecked). A feature unticked in the dialog's list is left alone. */
function Picker({ initial, startOnly, onApply, onCancel }: {
  initial: string[]; startOnly: boolean; onApply: (picked: string[]) => void; onCancel: () => void;
}) {
  const { s, act, mod } = useApp();
  const [pw, setPw] = useState(() => new Set(initial));
  const [skip, setSkip] = useState(() => new Set<string>());
  const [q, setQ] = useState('');
  const [pickedOnly, setPickedOnly] = useState(startOnly && initial.length > 0);
  const qn = norm(q);
  const feats = ORDER.filter(f => R[f] && s.sel.has(f));
  /* checked features that take two teams of three (Quick Start): exactly six picked fill them */
  const teamFeats = ORDER.filter(f => T[f] && s.sel.has(f));
  const flip = (c: string) => setPw(p => { const n = new Set(p); n.has(c) ? n.delete(c) : n.add(c); return n; });
  const apply = () => {
    const picked = [...pw];
    act(d => {
      feats.filter(f => !skip.has(f)).forEach(f => {
        d.rc[f].clear();
        R[f].chars.forEach(([c]) => { if (pw.has(c)) d.rc[f].add(c); });
        rSync(d, f);
      });
      teamFeats.filter(f => !skip.has(f)).forEach(f => { const t = teamFromPick(f, picked); if (t) d.team[f] = t; });
    });
    onApply(picked);
  };
  return <>
    <div className="pbody">
      <p className="ghelp">Every checked feature that picks characters gets just these characters, where it can take them; its other characters are unchecked. Features that aren't checked are left alone. Type a name and press Enter to check or uncheck it.</p>
      <div className="ptools">
        <input type="search" placeholder="Type a name…" aria-label="Filter characters" autoComplete="off" spellCheck={false}
          autoFocus value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => {
            /* Enter checks or unchecks the best match (a name starting with what was typed first) */
            if (e.key !== 'Enter') return;
            e.preventDefault();
            if (!qn) return;
            const m = CH.filter(([, n]) => norm(n).includes(qn));
            const c = (m.find(([, n]) => norm(n).startsWith(qn)) ?? m[0])?.[0];
            if (c) { flip(c); setQ(''); }
          }} />
        <span>{pw.size} picked</span>
        <label><input type="checkbox" checked={pickedOnly} onChange={e => setPickedOnly(e.target.checked)} /><span>Picked only</span></label>
        <button type="button" className="link" onClick={() => setPw(new Set())}>Uncheck all</button>
      </div>
      {mod ? <PickTeams onUse={(cs, only) => setPw(p => new Set([...(only ? [] : p), ...cs]))}><CharSelect label="Characters" picked={new Map([...pw].map(c => [c, []]))} onPick={flip} foot={`${pw.size} picked`}
        faded={c => (!!qn && !norm(CHN[c]).includes(qn)) || (pickedOnly && !pw.has(c))} /></PickTeams> : <div className="pgrid">
        {CH.map(([c, n]) => (qn && !norm(n).includes(qn)) || (pickedOnly && !pw.has(c)) ? null :
          <label key={c}><input type="checkbox" checked={pw.has(c)} onChange={() => flip(c)} /><span>{n}</span></label>)}
      </div>}
      <h4>What Apply does to the checked features (untick one to leave it as it is)</h4>
      <ul className="pprev">
        {feats.length ? feats.map(f => {
          const can = new Set(R[f].chars.map(c => c[0])), has = new Set((R[f].fixed ?? []).map(c => c[0])), on = !skip.has(f);
          const mine = CH.filter(([c]) => pw.has(c));
          const yes = mine.filter(([c]) => can.has(c)), got = mine.filter(([c]) => has.has(c)), no = mine.filter(([c]) => !can.has(c) && !has.has(c));
          return <li key={f} className={on ? undefined : 'no'}>
            <label><input type="checkbox" checked={on} onChange={() => setSkip(p => { const n = new Set(p); n.has(f) ? n.delete(f) : n.add(f); return n; })} />
              <b>{BYID[f].name}:</b></label>{' '}
            {!on ? 'left as it is' : yes.length ? yes.map(c => c[1]).join(', ') : <span className="no">none of them, so it gets unchecked</span>}
            {on && got.length > 0 && <small>Already have it: {got.map(c => c[1]).join(', ')}</small>}
            {on && no.length > 0 && <small>Can't take it: {no.map(([c, n]) => `${n} (${whyNot(f, c)})`).join('; ')}</small>}
          </li>;
        }) : teamFeats.length ? null : <li className="no">No checked feature picks characters. Check one first (Magic ROM, Air Dash, Flight, Speed-Up…).</li>}
        {teamFeats.map(f => {
          const on = !skip.has(f), t = teamFromPick(f, [...pw]);
          const names = (cs: string[]) => cs.map(c => CHN[c] ?? c).join(', ');
          return <li key={f} className={on && t ? undefined : 'no'}>
            <label><input type="checkbox" checked={on} onChange={() => setSkip(p => { const n = new Set(p); n.has(f) ? n.delete(f) : n.add(f); return n; })} />
              <b>{BYID[f].name}:</b></label>{' '}
            {!on ? 'left as it is' : t ? <>Player 1 {names(t.slice(0, 3))}; Player 2 {names(t.slice(3))}<small>In the order picked: drag them around on its card.</small></>
              : <span className="no">takes exactly six characters ({pw.size} picked), so its teams are left as they are</span>}
          </li>;
        })}
      </ul>
    </div>
    <div className="pft">
      <button type="button" className="btn" onClick={onCancel}>Cancel</button>
      <button type="button" className="btn" id="pickapply" disabled={![...feats, ...teamFeats].some(f => !skip.has(f))} onClick={apply}>Apply</button>
    </div>
  </>;
}

export function PickerDialog({ open, startOnly, onClose }: { open: boolean; startOnly: boolean; onClose: (picked?: string[]) => void }) {
  /* a fresh picker each time it opens, starting from the last pick */
  const [n, setN] = useState(0);
  useEffect(() => { if (open) setN(k => k + 1); }, [open]);
  const saved = store.get(SKEY.pick);
  const initial = Array.isArray(saved) ? saved.filter((c): c is string => typeof c === 'string' && !!CHN[c]) : [];
  return <Modal id="pickdlg" open={open} onClose={() => onClose()} title="Pick characters">
    {open && <Picker key={n} initial={initial} startOnly={startOnly} onApply={p => onClose(p)} onCancel={() => onClose()} />}
  </Modal>;
}
