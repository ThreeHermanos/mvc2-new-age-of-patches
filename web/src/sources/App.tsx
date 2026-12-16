/* Sources: every outside project and page the patches and the tools draw on (credits.tsx),
   in one place for the whole site. */
import { CREDITS, type Credit } from '../credits';
import { SiteTitle, TITLE } from '../site';

const USED: Record<Credit['pages'][number], string> = { moves: TITLE.moves, memory: TITLE.memory, design: TITLE.design, tools: 'The patch tools' };

export function App() {
  return <>
    <header>
      <SiteTitle current="sources">Sources</SiteTitle>
      <p className="sub">Most of this project is its own work: disassembling 1ST_READ.BIN and the character code, recording RAM
        from Flycast (<code>tools/framerec.py</code>), and testing patches in Flycast (<code>tests/autotest/test_hp_stun.py</code>
        hits and blocks every character's s.HP, c.HP and s.HK on Ryu and jumps in on him, measures his hitstun, blockstun and
        the advantage against the hit records' figures from <code>tools/hit_data.py</code>, and plays the follow-ups after them;
        <code>test_heavy_stun_loops.py</code> checks that a sped-up c.HP or s.HP doesn't loop into itself).
        Which air normals set a vertical speed or gravity is traced from each character's attack tables in <code>s_plXX.c</code> and checked in Flycast for Anakaris, Morrigan and Hulk (<code>tests/autotest/test_flight_anakaris.py</code>); the close and far normals' range from <code>pl_sub.c</code> (<code>pl_far_ck</code>) and <code>s_pl25.c</code> (<code>near_range</code>). Which air normals clear the super jump, and what they leave of the air allotment, is traced from each character's <code>jump_kick</code> in <code>s_plXX.c</code> and <code>pl_act.c</code> (<code>atck_type_set</code>, <code>jump_atck_ck</code>, <code>pl_guard_ok</code>), and measured on Dhalsim's dives in Flycast (<code>tests/autotest/test_base.py</code>). These outside projects and pages filled in a lot,
        and are credited here. The descriptions are our own.</p>
    </header>
    <main>
      <div className="cards">
        {CREDITS.map((c, k) => <div className="card" key={k}>
          <b><a href={c.url}>{c.name}</a></b>{c.by ? <span className="by"> by {c.by}</span> : null}
          <p>{c.what}{c.license ? ' ' + c.license + '.' : ''}</p>
          <div className="tags">{c.pages.map(p => <span key={p}>{USED[p]}</span>)}</div>
        </div>)}
      </div>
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
