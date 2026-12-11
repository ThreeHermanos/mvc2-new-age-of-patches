/* The app's three pages and the links between them.
   patch_notes.html is the players' page (in the repo's top folder, published on the website);
   the move viewer and the memory map are developer tools, built into docs/ and kept on this
   computer (their data and the sprites from your disc load beside them, from docs/). */

export type SitePage = 'notes' | 'moves' | 'memory';

const FILE: Record<SitePage, string> = { notes: 'patch_notes.html', moves: 'moves.html', memory: 'memory_map.html' };
export const TITLE: Record<SitePage, string> = { notes: 'Patch notes', moves: 'Move viewer', memory: 'Memory map' };

/** where `to` is, seen from `from`: all at the root of the dev server; built, the tools sit in docs/ */
export const siteHref = (to: SitePage, from: SitePage): string => {
  if (import.meta.env.DEV) return '/' + FILE[to];
  if (from === 'notes') return to === 'notes' ? FILE.notes : 'docs/' + FILE[to];
  return to === 'notes' ? '../' + FILE.notes : FILE[to];
};

/** opened from this computer (a file, or a local server), where docs/ is beside the page, or
 *  built by tools/build_site.py for a website that carries the tools (VITE_SITE_TOOLS=1): the
 *  patch notes link to the tools only then, as the GitHub website doesn't have them */
export const isLocal = () => import.meta.env.DEV || import.meta.env.VITE_SITE_TOOLS === '1' || location.protocol === 'file:'
  || /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);

/** the strip at the top of the tool pages */
export function SiteNav({ current }: { current: SitePage }) {
  return <div className="site" role="navigation" aria-label="Pages">
    {(Object.keys(FILE) as SitePage[]).map(p =>
      <a key={p} href={siteHref(p, current)} aria-current={p === current ? 'page' : undefined}>{TITLE[p]}</a>)}
  </div>;
}
