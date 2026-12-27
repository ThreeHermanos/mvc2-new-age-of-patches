/* Game Mechanics: the design document (Doc.tsx), the wake-up explorer (Explorer.tsx) and About
   (About.tsx), three tabs of one page; the address keeps the tab and the place (design.html#explorer,
   #hits, #about). */
import { useEffect, useState } from 'react';
import { Experimental, SiteTitle } from '../site';
import { About } from './About';
import { Doc } from './Doc';
import { Explorer } from './Explorer';

type Tab = 'doc' | 'explorer' | 'about';
const tabOf = (): Tab => location.hash.startsWith('#explorer') ? 'explorer' : location.hash.startsWith('#about') ? 'about' : 'doc';

export function App() {
  const [tab, setTab] = useState<Tab>(tabOf);
  useEffect(() => {
    const on = () => setTab(tabOf());
    addEventListener('hashchange', on); return () => removeEventListener('hashchange', on);
  }, []);
  useEffect(() => { if (tab !== 'explorer' && location.hash.length > 1) document.getElementById(location.hash.slice(1))?.scrollIntoView(); }, [tab]);
  useEffect(() => { document.title = 'MvC2 (Dreamcast) game mechanics' + (tab === 'explorer' ? ': wake-up explorer' : tab === 'about' ? ': about' : '') + ' (experimental)'; }, [tab]);
  return <>
    <header className="top">
      <SiteTitle current="design">Game Mechanics <Experimental /></SiteTitle>
      <nav className="tabs" aria-label="Views">
        <a href="#top" aria-current={tab === 'doc' ? 'page' : undefined} onClick={() => setTab('doc')}>Design document</a>
        <a href="#explorer" aria-current={tab === 'explorer' ? 'page' : undefined}>Wake-up explorer</a>
        <a href="#about" aria-current={tab === 'about' ? 'page' : undefined}>About</a>
      </nav>
      {/* the explorer puts its settings gear and what is on here (Explorer.tsx) */}
      <div id="header-tools" className="header-tools" />
    </header>
    {tab === 'doc' ? <Doc /> : tab === 'about' ? <About /> : <Explorer />}
  </>;
}
