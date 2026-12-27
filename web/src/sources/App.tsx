/* Sources: every outside project and page the patches and the tools draw on (credits.tsx), and
   how the project checks its own work (own.ts), in one place for the whole site. */
import { CREDITS, Marked, type Credit, type Topic } from '../credits';
import { SiteTitle, TITLE } from '../site';
import { OWN } from './own';

const USED: Record<Credit['pages'][number], string> = { moves: TITLE.moves, memory: TITLE.memory, design: TITLE.design, tools: 'The patch tools' };

/** the topics as rows that open to their lists */
const Topics = ({ list }: { list: Topic[] }) => <div className="topics">
  {list.map(t => <details key={t.title}>
    <summary>{t.title}</summary>
    <ul>{t.items.map((x, k) => <li key={k}><Marked text={x} /></li>)}</ul>
  </details>)}
</div>;

export function App() {
  return <>
    <header>
      <SiteTitle current="sources">Sources</SiteTitle>
      <p className="sub">Most of this project is its own work: disassembling the game, recording its memory and testing
        patches in Flycast. These outside projects and pages filled in a lot, and are credited here. The descriptions are our own.</p>
    </header>
    <main>
      <h2>Outside projects and pages</h2>
      <div className="cards">
        {CREDITS.map((c, k) => <div className={c.uses ? 'card wide' : 'card'} key={k}>
          <b><a href={c.url}>{c.name}</a></b>{c.by ? <span className="by"> by {c.by}</span> : null}
          <p>{c.what}{c.license ? ' ' + c.license + '.' : ''}</p>
          {c.uses ? <Topics list={c.uses} /> : null}
          <div className="tags">{c.pages.map(p => <span key={p}>{USED[p]}</span>)}</div>
        </div>)}
      </div>
      <h2>How the project checks its own work</h2>
      <p className="note">The tools, the tests and the game code behind each part. The file names are in the project's repository,
        and the C files are the NAOMI decompilation's.</p>
      <Topics list={OWN} />
      <h2>About the memory map</h2>
      <p className="note">Rows marked "NAOMI decomp" (drawn paler in the byte grid) come from mvc2-naomi-dc's <code>include/pl_work.h</code>,
        {' '}<code>pl_data.h</code> and <code>pl_def.h</code> and haven't been checked on the Dreamcast one by one; the ones this project
        uses all match. Its Dreamcast build rebuilds our 1ST_READ.BIN byte for byte, so its Dreamcast symbol list
        (<code>symbols_dc.txt</code>) names the code modules, variables and tables drawn on the RAM bar
        (<code>tools/memory_map_data.py</code>), and the Globals and Routines rows give its names where they are known.
        {' '}<code>docs/memory-layout.md</code> lists every source and where they disagree.</p>
    </main>
  </>;
}
