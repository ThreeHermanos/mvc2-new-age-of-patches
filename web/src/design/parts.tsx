/* The design document's building blocks: a mechanic's spec card, links into the decompilation
   and this repo's tools, and numbered citations of outside sources (refs.ts). */
import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { REFS, refNo } from './refs';

/** an ⓘ button that opens `children` in a modal dialog: the details behind a short text. The
 *  dialog is put on the page's body, so the button can sit anywhere inline (in a sentence, a table
 *  cell, a heading); Escape, the close button or a click outside closes it. label: words after the
 *  ⓘ (default none) */
export function Info({ title, children, label }: { title: ReactNode; children: ReactNode; label?: ReactNode }) {
  const [open, setOpen] = useState(false);
  const dlg = useRef<HTMLDialogElement>(null), btn = useRef<HTMLButtonElement>(null), id = useId();
  useEffect(() => { const d = dlg.current; if (open && d && !d.open) d.showModal(); }, [open]);
  const close = () => { dlg.current?.open && dlg.current.close(); setOpen(false); btn.current?.focus(); };
  return <>
    <button type="button" ref={btn} className={'info' + (label ? ' info-l' : '')} aria-haspopup="dialog" aria-expanded={open}
      title="More" aria-label={label ? undefined : 'More about this'} onClick={() => setOpen(true)}>
      <span aria-hidden="true">ⓘ</span>{label && <span> {label}</span>}</button>
    {open && createPortal(<dialog ref={dlg} className="info-dlg" aria-labelledby={id} onClose={close}
      onClick={e => { if (e.target === dlg.current) close(); }}>
      <div className="info-hd"><h4 id={id}>{title}</h4>
        <button type="button" className="info-x" aria-label="Close" onClick={close}>✕</button></div>
      <div className="info-bd">{children}</div>
    </dialog>, document.body)}
  </>;
}

const DECOMP = 'https://github.com/gibletto/mvc2-naomi-dc/blob/6315d0ef96d45d50d8f07c0b88af37c714e30d38/';
const REPO = 'https://github.com/ThreeHermanos/mvc2-new-age-of-patches/blob/main/';

/** a place in the decompilation: `src/pl_dmg.c:176-177` linked to those lines */
export function Code({ f, l, fn }: { f: string; l?: string; fn?: string }) {
  const href = DECOMP + f + (l ? '#L' + l.replace('-', '-L') : '');
  return <a className="code" href={href}><code>{fn ? fn + ' ' : ''}{f.replace(/^(src|include|data)\//, '')}{l ? ':' + l : ''}</code></a>;
}
/** a file of this repository (a tool, a doc) */
export function Tool({ f, children }: { f: string; children?: ReactNode }) {
  return <a href={REPO + f}><code>{children ?? f}</code></a>;
}
/** a numbered citation of an outside source */
export function Cite({ id }: { id: keyof typeof REFS | (keyof typeof REFS)[] }) {
  const ids = Array.isArray(id) ? id : [id];
  return <span className="cite">[{ids.map((k, j) => <span key={k}>{j ? ', ' : ''}<a href={'#ref-' + k} title={REFS[k].name}>{refNo(k)}</a></span>)}]</span>;
}

/** a mechanic's functional spec: what starts it, its numbers, the code, what it means in play;
 *  more: the details, behind an ⓘ button in the heading */
export function Spec({ name, tags, trigger, numbers, code, play, note, more, id }: {
  name: string; tags?: string[]; id?: string;
  trigger: ReactNode; numbers?: ReactNode; code: ReactNode; play: ReactNode; note?: ReactNode; more?: ReactNode;
}) {
  return <section className="spec" id={id}>
    <h4>{name}{tags?.map(t => <span key={t} className="tag">{t}</span>)}{more != null && <Info title={name} label="details">{more}</Info>}</h4>
    <dl>
      <dt>Trigger</dt><dd>{trigger}</dd>
      {numbers != null && <><dt>Numbers</dt><dd>{numbers}</dd></>}
      <dt>Code</dt><dd className="src">{code}</dd>
      <dt>In play</dt><dd>{play}</dd>
      {note != null && <><dt>Note</dt><dd>{note}</dd></>}
    </dl>
  </section>;
}

export const Warn = ({ children }: { children: ReactNode }) => <div className="warn">{children}</div>;
export const Agree = ({ children }: { children: ReactNode }) => <div className="agree">{children}</div>;
