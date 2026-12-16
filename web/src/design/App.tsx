/* Game Mechanics: the design document (Doc.tsx) and the wake-up explorer (Explorer.tsx), two
   tabs of one page; the address keeps the tab and the place (design.html#explorer, #hits). */
import { useEffect, useState } from 'react';
import { Experimental, SiteTitle } from '../site';
import { Doc } from './Doc';
import { Explorer } from './Explorer';

const tabOf = () => location.hash.startsWith('#explorer') ? 'explorer' : 'doc';

export function App() {
  const [tab, setTab] = useState<'doc' | 'explorer'>(tabOf);
  useEffect(() => {
    const on = () => setTab(tabOf());
    addEventListener('hashchange', on); return () => removeEventListener('hashchange', on);
  }, []);
  useEffect(() => { document.title = 'MvC2 (Dreamcast) game mechanics' + (tab === 'explorer' ? ': wake-up explorer' : '') + ' (experimental)'; }, [tab]);
  return <>
    <header className="top">
      <SiteTitle current="design">Game Mechanics <Experimental /></SiteTitle>
      <nav className="tabs" aria-label="Views">
        <a href="#top" aria-current={tab === 'doc' ? 'page' : undefined} onClick={() => setTab('doc')}>Design document</a>
        <a href="#explorer" aria-current={tab === 'explorer' ? 'page' : undefined}>Wake-up explorer</a>
      </nav>
      <p className="sub">Marvel vs. Capcom 2 (Dreamcast) as a fighting game design system, read from the game's code. Experimental: the design document and the wake-up explorer are still being checked against the game, so expect gaps and errors.</p>
      {/* the explorer puts its settings gear and what is on here (Explorer.tsx) */}
      <div id="header-tools" className="header-tools" />
    </header>
    {tab === 'doc' ? <Doc /> : <Explorer />}
  </>;
}
