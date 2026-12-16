/* Game Mechanics: the design document (Doc.tsx) and the wake-up explorer (Explorer.tsx), two
   tabs of one page; the address keeps the tab and the place (design.html#explorer, #hits). */
import { useEffect, useState } from 'react';
import { SiteTitle } from '../site';
import { Doc } from './Doc';
import { Explorer } from './Explorer';

const tabOf = () => location.hash.startsWith('#explorer') ? 'explorer' : 'doc';

export function App() {
  const [tab, setTab] = useState<'doc' | 'explorer'>(tabOf);
  useEffect(() => {
    const on = () => setTab(tabOf());
    addEventListener('hashchange', on); return () => removeEventListener('hashchange', on);
  }, []);
  useEffect(() => { document.title = 'MvC2 (Dreamcast) game mechanics' + (tab === 'explorer' ? ': wake-up explorer' : ''); }, [tab]);
  return <>
    <header className="top">
      <SiteTitle current="design">Game Mechanics</SiteTitle>
      <nav className="tabs" aria-label="Views">
        <a href="#top" aria-current={tab === 'doc' ? 'page' : undefined} onClick={() => setTab('doc')}>Design document</a>
        <a href="#explorer" aria-current={tab === 'explorer' ? 'page' : undefined}>Wake-up explorer</a>
      </nav>
      {/* the explorer puts its settings gear and what is on here (Explorer.tsx) */}
      <div id="header-tools" className="header-tools" />
    </header>
    {tab === 'doc' ? <Doc /> : <Explorer />}
  </>;
}
