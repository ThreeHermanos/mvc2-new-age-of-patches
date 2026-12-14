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
        from Flycast (<code>tools/framerec.py</code>), testing patches, and frame-exact game tests
        in Flycast (<code>tools/autotest</code>; <code>tests/autotest/test_wakeup.py</code> plays the wake-up explorer's cells, <code>test_framedata.py</code> measures the moves it uses; every cell where a side gains plays out its follow-up, and the measured results go to <code>tests/autotest/wakeup_results/</code>; <code>test_wakeup2.py</code> plays the second step after Magneto's light setups, every pair of second choices, collected by <code>wakeup2_results.py</code> into <code>web/src/design/wakeup2.json</code>, which each later run is checked against; <code>test_wakeup_assist.py</code> times the wake-up assist call, Captain Commando, whose explorer rows <code>test_wakeup.py</code> plays; <code>test_hp_stun.py</code> hits and blocks every character's s.HP, c.HP and s.HK on Ryu and jumps in on him, measures his hitstun, blockstun and the advantage against the hit records' figures from <code>tools/hit_data.py</code>, and plays the follow-ups after them; <code>test_heavy_stun_loops.py</code> checks that a sped-up c.HP or s.HP doesn't loop into itself). The explorer's other pairs of characters are
        worked out from the disc data by <code>web/src/design/allchars.ts</code> and drawn by <code>web/src/design/pairscene.ts</code>
        from each pair's own moves, boxes and jump arcs (Magneto's for now), with the armour of Hulk, Juggernaut and Sentinel from
        <code>pl_dmg.c</code> (<code>armor_ck</code>), and the drain of Blackheart's holding fiends from <code>shl35_04.c</code> and <code>hold_damage</code>, the mash specials from
        <code>pl_com.c</code> (<code>com_renda_ck</code>) and <code>s_pl2f.c</code>/<code>s_pl14.c</code>, the moves that run a frame ahead from
        <code>s_pl17.c</code>, <code>s_pl30.c</code> (<code>strike_init</code>) and <code>s_pl1c.c</code> (<code>upper_init</code>), and Chun-Li's →+HP
        effect from <code>s_pl1b.c</code>; the attack boxes of normals that attack with an effect (Cyclops's beam, Iceman's ice,
        Mega Man's buster and others) come from the effect run in <code>docs/move_effects.js</code> (<code>tools/move_effects.py</code>); the cells the boxes get wrong take their measured verdict, listed with their reasons as
        known model gaps (<code>MODEL_GAPS</code>); <code>tests/autotest/wakeup_all.ts</code> writes every
        pair's matrix and the profiles the page carries; <code>tests/autotest/test_wakeup_all.py</code> plays every pair's cells, bounded by when each attacker is really free after his knockdown (<code>test_wakeup_probe.py</code>, <code>wakeup_free.py</code>), and acts out any lead a side ends with (<code>wakeup_ahead.py</code>); the mechanics doc's best wake-up options are counted from those results (<code>tests/autotest/wakeup_best.py</code>, <code>web/src/design/best_wakeup.json</code>); <code>tests/autotest/test_sentinel.py</code> plays Sentinel's own setups against Magneto's wake-up, from the measured distance of Sentinel's sweep (<code>web/src/design/sentinel.ts</code>), and plays every lead out with each approach the leading side has, walk, dash, flight and air dash, timed by its own probes (<code>sentinel_approach.py</code>). These outside projects and pages filled in a lot,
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
