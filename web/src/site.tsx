/* The app's pages and the menu between them (the button at the top left of every page).
   patch_notes.html is the players' page (in the repo's top folder, published on the website), and
   mod_builder.html, beside it, is Mod Builder;
   the move viewer, the memory map and the sources are built into docs/ (the tools' data and
   the sprites from your disc load beside them, from docs/). */
import { useEffect, useRef, useState } from 'react';

export type SitePage = 'notes' | 'builder' | 'moves' | 'memory' | 'design' | 'sources';

const FILE: Record<SitePage, string> = { notes: 'patch_notes.html', builder: 'mod_builder.html', moves: 'moves.html', memory: 'memory_map.html', design: 'design.html', sources: 'sources.html' };
export const TITLE: Record<SitePage, string> = { notes: 'Patch Notes', builder: 'Mod Builder', moves: 'Move List', memory: 'Memory Map', design: 'Game Mechanics', sources: 'Sources' };
/** pages in the top folder; the others are in docs/ */
const atTop = (p: SitePage) => p === 'notes' || p === 'builder';
const ORDER: SitePage[] = ['notes', 'builder', 'moves', 'memory', 'design', 'sources'];
/** pages still being checked against the game: marked EXPERIMENTAL in their title and the menu */
const EXPERIMENTAL: Partial<Record<SitePage, true>> = { design: true };

/** the EXPERIMENTAL badge */
export const Experimental = () => <span className="exptag" title="Still being checked against the game: expect gaps and errors">Experimental</span>;

/** where `to` is, seen from `from`: all at the root of the dev server; built, the others sit in docs/ */
export const siteHref = (to: SitePage, from: SitePage): string => {
  if (import.meta.env.DEV) return '/' + FILE[to];
  if (atTop(from)) return atTop(to) ? FILE[to] : 'docs/' + FILE[to];
  return atTop(to) ? '../' + FILE[to] : FILE[to];
};

/** opened from this computer (a file, or a local server), where docs/ is beside the page, or
 *  built by tools/build_site.py for a website that carries the tools (VITE_SITE_TOOLS=1): the
 *  patch notes link to the docs/ pages only then, as the GitHub website doesn't have them */
export const isLocal = () => import.meta.env.DEV || import.meta.env.VITE_SITE_TOOLS === '1' || location.protocol === 'file:'
  || /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);

/** the menu button (three lines) and the list of pages it opens; closes on a click outside,
 *  Escape, or picking a page */
export function SiteMenu({ current }: { current: SitePage }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const down = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); btn.current?.focus(); } };
    document.addEventListener('pointerdown', down);
    document.addEventListener('keydown', key);
    return () => { document.removeEventListener('pointerdown', down); document.removeEventListener('keydown', key); };
  }, [open]);
  const pages = ORDER.filter(p => p === 'notes' || !atTop(current) || isLocal());
  return <div className="sitemenu" ref={box}>
    <button type="button" ref={btn} className="burger" aria-label="Menu" title="Menu" aria-haspopup="true"
      aria-expanded={open} aria-controls="sitemenu-list" onClick={() => setOpen(o => !o)}>
      <span aria-hidden="true" /><span aria-hidden="true" /><span aria-hidden="true" />
    </button>
    {open && <nav className="sitemenu-list" id="sitemenu-list" aria-label="Pages">
      {pages.map(p => <a key={p} href={siteHref(p, current)} aria-current={p === current ? 'page' : undefined}
        onClick={() => setOpen(false)}>{TITLE[p]}{EXPERIMENTAL[p] && <Experimental />}</a>)}
    </nav>}
  </div>;
}

/** a page's title with the menu before it, on one line (the docs/ pages' headers) */
export function SiteTitle({ current, children }: { current: SitePage; children: React.ReactNode }) {
  return <div className="sitetitle"><SiteMenu current={current} /><h1>{children}</h1></div>;
}
