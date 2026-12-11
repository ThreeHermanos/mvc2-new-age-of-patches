/* The memory map: what this project knows about the game's RAM, in tabs. The address is the
   page's state: #overview, #char+1A1 (a struct byte), #addr-8C268521 (a place on the RAM bar),
   #row-8C14EA7C (a row of a table). Following a link keeps your place (scroll and RAM view), so
   Back returns to it. */
import { isValidElement, useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { flushSync } from 'react-dom';
import { SiteNav, siteHref } from '../site';
import { Linked } from './Linked';
import { RamBar, type RamHandle } from './RamBar';
import { ACT, ACTN, BITS, CAT, DAT, DN, F, FILES, FRAME, GB, GRPS, GS, HIT, INS, NAMES, REG, T } from './data';
import { C0, CS, FUNS, GLOB, SLOTS, TABS, col, findAddr, fmtSize, hx, isTab, itemAt, owner, type Item, type Tab } from './items';

const Tag = ({ c }: { c: string }) => <span className="tag" style={{ background: col(c) }}>{CAT[c][0]}</span>;
const Guess = ({ on }: { on?: number }) => on ? <span className="conf">guess</span> : null;
/** the NAOMI decompilation's name for a field, when it differs from ours */
const DecompName = ({ o, name }: { o: number; name: string }) =>
  DN[o] && DN[o] !== name ? <> <span className="sub mono">({DN[o]})</span></> : null;
const Legend = ({ hide }: { hide: boolean }) => <div className={'legend' + (hide ? ' hide' : '')}>
  {Object.keys(CAT).map(k => <span key={k}><i style={{ background: col(k) }} />{CAT[k][0]}</span>)}
</div>;

/** search: a row shows when its text has the query in it */
const has = (q: string, ...parts: (string | number | undefined)[]) => !q || parts.join(' ').toLowerCase().includes(q.replace(/^0x/, ''));

const textOf = (n: ReactNode): string => typeof n === 'string' || typeof n === 'number' ? String(n)
  : Array.isArray(n) ? n.map(textOf).join('') : isValidElement<{ children?: ReactNode }>(n) ? textOf(n.props.children) : '';
/** a card that hides when the search isn't in its text */
function Card({ q, children }: { q: string; children: ReactNode }) {
  return <div className={'card' + (has(q, textOf(children)) ? '' : ' hide')}><Linked>{children}</Linked></div>;
}

function flash(el: Element | null) {
  if (!el) return;
  el.classList.remove('flash'); void (el as HTMLElement).offsetWidth; el.classList.add('flash');
}

/** the struct byte grid and what the picked byte holds */
function StructGrid({ sel, onSel, hide }: { sel: number | null; onSel: (o: number) => void; hide: boolean }) {
  const i = sel == null ? null : owner[sel];
  const f = i == null ? null : F[i];
  const on = (o: number) => sel != null && (f ? o >= f[0] && o < f[0] + f[1] : o === sel);
  const cells: ReactNode[] = [<div key="c" />, ...Array.from({ length: 16 }, (_, k) => <div key={'h' + k} className="hd">{hx(k, 1)}</div>)];
  for (let r = 0; r < CS; r += 16) {
    cells.push(<div key={'r' + r} className="rh">+{hx(r, 3)}</div>);
    for (let c = 0; c < 16; c++) {
      const o = r + c;
      if (o >= CS) { cells.push(<div key={o} />); continue; }
      const k = owner[o];
      cells.push(<div key={o} data-o={o}
        className={'b' + (k != null ? ' k' : '') + (k != null && F[k][8] ? ' dc' : '') + (on(o) ? ' sel' : '')}
        style={k != null ? { background: col(F[k][4]) } : undefined}
        title={k != null ? `+0x${hx(F[k][0], 3)} ${F[k][3]}` : `+0x${hx(o, 3)}`} />);
    }
  }
  return <div className={'grid-wrap' + (hide ? ' hide' : '')}>
    <div className="bytes" onClick={e => { const o = (e.target as HTMLElement).dataset.o; if (o != null) onSel(+o); }}>{cells}</div>
    <div className="detail">
      {sel == null ? <><div className="off">Click a byte</div><div className="sub">Coloured bytes are known fields. Pick one to see what it holds and which tools use it.</div></>
        : !f ? <><div className="off">+0x{hx(sel, 3)}</div><div className="sub">Not mapped yet.</div></>
          : <Linked>
            <div className="off" data-nolink>+0x{hx(f[0], 3)}{f[1] > 1 ? '–+0x' + hx(f[0] + f[1] - 1, 3) : ''}</div>
            {sel !== f[0] && DN[sel] ? <p className="sub">This byte, {'+0x' + hx(sel, 3)}: <code>{DN[sel]}</code> (NAOMI decomp name)</p> : null}
            <p><b>{f[3]}</b> <code>{f[2]}</code> {f[7] ? <span className="conf">guess</span> : null}{DN[f[0]] && DN[f[0]] !== f[3] ? <> <span className="sub mono">({DN[f[0]]})</span></> : null}</p>
            <p><span className="tag" style={{ background: col(f[4]) }}>{CAT[f[4]][0]}</span></p>
            <p>{f[5]}</p>
            <p className="sub">Seen in: {f[6]}</p>
            <p className="sub">In the six structs: {SLOTS.map(k => hx(C0 + k * CS + f[0], 8)).join(', ')}</p>
          </Linked>}
    </div>
  </div>;
}

/** what the picked RAM item is, the ranges around it, and its links */
function RamDetail({ x, onPick, onZoom }: { x: Item | null; onPick: (x: Item) => void; onZoom: (x: Item) => void }) {
  if (!x) return <><div className="crumbs" /><div className="ramdetail"><span className="sub">Click something in the bar.</span></div></>;
  const chain: Item[] = []; for (let y = x.p; y; y = y.p) chain.unshift(y);
  const sz = x.b - x.a;
  return <>
    <div className="crumbs">{[...chain, x].map((y, k) => <span key={y.i}>{k ? ' › ' : ''}<a onClick={() => onPick(y)}>{y.n}</a></span>)}</div>
    <div className="ramdetail"><Linked>
      <p><b>{x.n}</b>{x.dn && x.dn !== x.n ? <> <span className="sub mono">({x.dn})</span></> : null} {x.guess ? <span className="conf">guess</span> : null} <span className="tag" style={{ background: col(x.c) }}>{CAT[x.c][0]}</span></p>
      <p className="mono">{hx(x.a, 8)}{!x.mk && sz > 1 ? '–' + hx(x.b - 1, 8) + ' · ' + fmtSize(sz) : ''}{x.off != null ? ` · struct +0x${hx(x.off, 3)}` : ''}</p>
      {x.t ? <p>{x.t}</p> : null}
      {x.src ? <p className="sub">Seen in: {x.src}</p> : null}
      <p>{x.link ? <><a href={x.link[0]}>{x.link[1]}</a> · </> : null}<a href="#" onClick={e => { e.preventDefault(); onZoom(x); }}>Zoom to it</a></p>
    </Linked></div>
  </>;
}

export function App() {
  const [tab, setTab] = useState<Tab>('overview');
  const [q, setQ] = useState('');
  const [sel, setSel] = useState<number | null>(null);
  const [pick, setPick] = useState<Item | null>(null);
  const ram = useRef<RamHandle>(null);
  const navRef = useRef<HTMLElement>(null), ramxRef = useRef<HTMLDivElement>(null);
  const byClick = useRef(false);
  const query = q.trim().toLowerCase();

  /** before a link moves you: remember where you were, for Back */
  const keepPlace = useCallback(() => {
    history.replaceState({ y: scrollY, v: ram.current?.view() }, ''); byClick.current = true;
  }, []);

  const showBar = () => {
    const r = ramxRef.current!.getBoundingClientRect();
    scrollTo(0, scrollY + r.top - navRef.current!.offsetHeight - 8);
  };

  /** go where the address says; jump: scroll to it and flash it (not when Back restores a place) */
  const route = useCallback((jump: boolean) => {
    const h = decodeURIComponent(location.hash.slice(1));
    let t: string = h, off: number | null = null, row: string | null = null, m: RegExpMatchArray | null;
    if ((m = h.match(/^char\+([0-9A-F]+)$/i))) { t = 'char'; off = parseInt(m[1], 16); }
    else if ((m = h.match(/^addr-(?:0x)?([0-9A-F]{8})$/i))) {
      const x = itemAt(parseInt(m[1], 16));
      flushSync(() => { setQ(''); setTab('overview'); if (x) setPick(x); });
      if (x && jump) { ram.current!.focus(x); showBar(); }
      return;
    } else if ((m = h.match(/^row-(?:0x)?([0-9A-F]{8})$/i))) {
      const r = findAddr(parseInt(m[1], 16)); t = r.tab; off = r.off ?? null; row = r.row ?? null;
    }
    const nt: Tab = isTab(t) ? t : 'overview';
    const o = off != null && off < CS ? off : null;
    flushSync(() => { setQ(''); setTab(nt); if (o != null) setSel(o); });
    if (o != null && jump) { const i = owner[o]; if (i != null) flash(document.getElementById('fld-' + i)); }
    const el = o != null ? document.querySelector(`.b[data-o="${o}"]`) : row ? document.getElementById(row) : null;
    if (el && jump) { el.scrollIntoView({ block: 'center' }); flash(el); }
  }, []);

  useEffect(() => {
    history.scrollRestoration = 'manual';
    const restore = () => {
      const st = history.state as { y?: number; v?: [number, number] } | null;
      if (st?.v) { ram.current!.stop(); ram.current!.setView(st.v[0], st.v[1]); }
      if (st?.y != null) scrollTo(0, st.y);
    };
    const onClick = (e: MouseEvent) => { if ((e.target as Element).closest?.('a[href^="#"]')) keepPlace(); };
    const onHash = () => { const c = byClick.current; route(c); if (!c) restore(); byClick.current = false; };
    document.addEventListener('click', onClick, true);
    addEventListener('hashchange', onHash);
    let t = 0;
    if (location.hash) t = window.setTimeout(() => {
      const st = history.state as { y?: number } | null; route(!(st && st.y != null)); restore();
    });
    return () => { document.removeEventListener('click', onClick, true); removeEventListener('hashchange', onHash); clearTimeout(t); };
  }, [route, keepPlace]);

  const goTab = (s: Tab) => { keepPlace(); location.hash = s; };
  const on = (s: Tab) => 'section' + (query || tab === s ? ' on' : '');
  const hideStatic = !!query;
  const rowCls = (show: boolean) => show ? undefined : 'hide';

  return <>
    <SiteNav current="memory" />
    <header>
      <h1>MvC2 (Dreamcast, USA) memory map</h1>
      <div className="sub">What this project has worked out about the game's RAM: where things live, the 0x5A4-byte character struct, globals, code and tables in 1ST_READ.BIN, actions and inputs. Built from the notes in <code>tools/*.py</code> and <code>patches/*.patch</code> and the disassembly done for them. Fields marked <span className="conf">guess</span> are inferred and not yet confirmed; everything else is read from the code the patches touch. Addresses are the cached (P1) mirror the game uses, <code>0x8Cxxxxxx</code>.</div>
    </header>
    <nav id="nav" ref={navRef}>
      {TABS.map(([label, list], g) => <div className="grp" key={g}>
        {label ? <span>{label}</span> : null}
        {list.map(([k, n]) => <button type="button" key={k} className={tab === k ? 'on' : undefined} aria-pressed={tab === k} onClick={() => goTab(k)}>{n}</button>)}
      </div>)}
      <input type="search" placeholder="Search offsets, addresses, names…" aria-label="Search" value={q} onChange={e => setQ(e.target.value)} />
    </nav>
    <main><Linked>

      <section id="overview" className={on('overview')}>
        <h2>Main RAM, 16 MB (0x8C000000–0x8CFFFFFF)</h2>
        <div className={'note' + (hideStatic ? ' hide' : '')}>Scroll the mouse wheel over the bar to zoom in and out, and drag it to move along. The closer you get, the more shows: regions, then blocks, then every known variable, table, routine and character struct field. Click anything for what it holds and its links. On a touch screen, pinch and drag.</div>
        <div className={'ramx' + (hideStatic ? ' hide' : '')} ref={ramxRef}>
          <RamBar ref={ram} selected={pick} onPick={setPick}
            onGo={a => { keepPlace(); location.hash = 'addr-' + hx(a, 8); }} />
          <RamDetail x={pick} onPick={x => { setPick(x); ram.current!.focus(x); }} onZoom={x => ram.current!.focus(x)} />
        </div>
        <Legend hide={hideStatic} />
        <div className={hideStatic ? 'hide' : undefined}>
          <table><thead><tr><th>From</th><th>To</th><th>Region</th><th>What</th></tr></thead><tbody>
            {REG.map(([a, b, c, n, d], i) => <tr key={i} id={'reg-' + i}><td className="a">{hx(a, 8)}</td><td className="a">{hx(b, 8)}</td><td><Tag c={c} /> {n}</td><td>{d}</td></tr>)}
          </tbody></table>
        </div>
        <div className={'note' + (hideStatic ? ' hide' : '')}>Free space for new code: 84 ranges of unused library code inside 1ST_READ.BIN, 148,572 bytes between 0x8C11B42E and 0x8C1C48AC (<code>tools/caves.py</code> lists them; <code>python tools/caves.py</code> shows what each feature takes). The build places pieces there; never pick addresses by hand.</div>
      </section>

      <section id="globals" className={on('globals')}>
        <h2>Globals and work RAM</h2>
        <table><thead><tr><th>Address</th><th>Type</th><th>Name</th><th>What it holds</th><th>Seen in</th></tr></thead><tbody>
          {GLOB.map((x, i) => <tr key={i} id={'glob-' + i} className={rowCls(has(query, ...x.slice(0, 5)))}><td className="a">{x[0]}</td><td className="mono">{x[1]}</td><td>{x[2]} <Guess on={x[5]} /></td><td>{x[3]}</td><td className="src">{x[4]}</td></tr>)}
        </tbody></table>
        <h3>Game struct: *(0x8C26823C), "gs"</h3>
        <table><thead><tr><th>Offset</th><th>Type</th><th>What it holds</th><th>Seen in</th></tr></thead><tbody>
          {GS.map((x, i) => <tr key={i} className={rowCls(has(query, ...x.slice(0, 4)))}><td className="a" data-nolink>{x[0]}</td><td className="mono">{x[1]}</td><td>{x[2]} <Guess on={x[4]} /></td><td className="src">{x[3]}</td></tr>)}
        </tbody></table>
        <h3>Game block: *(0x8C2896B0)</h3>
        <table><thead><tr><th>Offset</th><th>Type</th><th>What it holds</th><th>Seen in</th></tr></thead><tbody>
          {GB.map((x, i) => <tr key={i} className={rowCls(has(query, ...x))}><td className="a" data-nolink>{x[0]}</td><td className="mono">{x[1]}</td><td>{x[2]}</td><td className="src">{x[3]}</td></tr>)}
        </tbody></table>
      </section>

      <section id="code" className={on('code')}>
        <h2>Code and tables in 1ST_READ.BIN</h2>
        <div className={'note' + (hideStatic ? ' hide' : '')}>1ST_READ.BIN loads at 0x8C010000 (0x1B9D99 bytes, to 0x8C1C9D99); file offset = address − 0x8C010000. Arguments: r4 = character struct unless noted; results in r0.</div>
        <h3>Tables</h3>
        <table><thead><tr><th>Address</th><th>Name</th><th>What it holds</th><th>Seen in</th></tr></thead><tbody>
          {T.map((x, i) => <tr key={i} id={'tab-' + i} className={rowCls(has(query, ...x))}><td className="a">{x[0]}</td><td>{x[1]}</td><td>{x[2]}</td><td className="src">{x[3]}</td></tr>)}
        </tbody></table>
        <h3>Routines</h3>
        <table><thead><tr><th>Address</th><th>Name</th><th>What it does</th><th>Seen in</th></tr></thead><tbody>
          {FUNS.map((x, i) => <tr key={i} id={'fun-' + i} className={rowCls(has(query, ...x))}><td className="a">{x[0]}</td><td>{x[1]}</td><td>{x[2]}</td><td className="src">{x[3]}</td></tr>)}
        </tbody></table>
        <h3>Character files</h3>
        <div className="cards">
          {FILES.map(([n, d]) => <div key={n} className={'card' + (has(query, n, d) ? '' : ' hide')}><b>{n}</b><div>{d}</div></div>)}
        </div>
      </section>

      <section id="char" className={on('char')}>
        <h2>Character struct (0x5A4 bytes)</h2>
        <div className={'note' + (hideStatic ? ' hide' : '')}>Six structs at <code>0x8C268340 + k × 0x5A4</code> (k = 0–5): 0x8C268340, 0x8C2688E4, 0x8C268E88, 0x8C26942C, 0x8C2699D0, 0x8C269F74; the camera follows at 0x8C26A518. Commonly read as P1 1st, P2 1st, P1 2nd, P2 2nd, P1 3rd, P2 3rd <span className="conf">guess</span>; the side is the byte at +0x02. <code>(struct &gt;&gt; 10) &amp; 7</code> gives 0, 2, 3, 5, 6, 7, the per-character slot index the patches use for their own state tables. Effect objects (projectiles) share much of the layout up to about +0x1C0.</div>
        <Legend hide={hideStatic} />
        <StructGrid sel={sel} onSel={setSel} hide={hideStatic} />
        <h3>All known fields</h3>
        <table><thead><tr><th>Offset</th><th>Type</th><th>Field</th><th>What it holds</th><th>Seen in</th></tr></thead><tbody>
          {F.map((f, i) => <tr key={i} id={'fld-' + i} className={rowCls(has(query, '+0x' + hx(f[0], 3), f[2], f[3], DN[f[0]], CAT[f[4]][0], f[5], f[6]))}>
            <td className="a">{'+0x' + hx(f[0], 3)}</td><td className="mono">{f[2]}</td>
            <td>{f[3]} <Guess on={f[7]} /><DecompName o={f[0]} name={f[3]} /><br /><Tag c={f[4]} /></td>
            <td>{f[5]}</td><td className="src">{f[6]}</td></tr>)}
        </tbody></table>
      </section>

      <section id="datfile" className={on('datfile')}>
        <h2>Character data file: PLxx_DAT.BIN</h2>
        <div className={'note' + (hideStatic ? ' hide' : '')}>Starts with 16 u32 offsets, one per section (0 = none). The game loads the file at the start of the character's slot (+0x528) and points the struct at its sections. Offsets inside the animation data (section 5) are counted from that section's start. <code>tools/sprite_dump.py</code> reads sections 0–2 and 5–8 and <a href={siteHref('moves', 'memory')}>the move viewer</a> draws them.</div>
        <table><thead><tr><th>Section</th><th>Struct pointer</th><th>What it holds</th></tr></thead><tbody>
          {DAT.map((x, i) => <tr key={i} className={rowCls(has(query, ...x))}><td className="a">{x[0]}</td><td className="mono">{x[1]}</td><td>{x[2]}</td></tr>)}
        </tbody></table>
        <h3>Animation frame, 20 bytes (copied to the struct's +0x140 each frame)</h3>
        <table><thead><tr><th>Byte</th><th>Struct</th><th>What it holds</th></tr></thead><tbody>
          {FRAME.map((x, i) => <tr key={i} className={rowCls(has(query, ...x))}><td className="a" data-nolink>{x[0]}</td><td className="mono">{x[1]}</td><td>{x[2]}</td></tr>)}
        </tbody></table>
        <h3>Hit record, 28 bytes (section 8, picked by +0x1A1)</h3>
        <table><thead><tr><th>Byte</th><th>Name</th><th>What it holds</th></tr></thead><tbody>
          {HIT.map((x, i) => <tr key={i} className={rowCls(has(query, ...x))}><td className="a" data-nolink>{x[0]}</td><td className="mono">{x[1]}</td><td>{x[2]}</td></tr>)}
        </tbody></table>
        <h3>Animation groups (the second byte of +0x158)</h3>
        <div className="cards">
          {GRPS.map((n, i) => <div key={i} className={'card' + (has(query, i, n) ? '' : ' hide')}><b className="mono">{i}</b> {n}</div>)}
        </div>
      </section>

      <section id="actions" className={on('actions')}>
        <h2>Actions (+0x1D0)</h2>
        <div className={'note' + (hideStatic ? ' hide' : '')}>Changing action: <code>0x8C0532A8(char, action)</code> runs the start handler (table 0x8C14EA7C) and resets +6/+7; <code>0x8C0530D8(char, action)</code> (set_act_raw) only stores it (+0x1D1 = old action). Each frame the action's tick runs (table 0x8C14E5FC). +6 is the action's state, +7 its sub-state.</div>
        <table><thead><tr><th>Action</th><th>Name</th><th>Start</th><th>Tick</th><th>Notes</th></tr></thead><tbody>
          {ACT.map(([i, s, t]) => {
            const n = ACTN[i] || ['', ''];
            return <tr key={i} className={rowCls(has(query, `0x${hx(i, 2)} (${i})`, n[0] || '?', s, t, n[1]))}>
              <td className="a">0x{hx(i, 2)} ({i})</td><td>{n[0] || <span className="sub">?</span>}</td><td className="a">{s}</td><td className="a">{t}</td><td className="src">{n[1]}</td></tr>;
          })}
        </tbody></table>
      </section>

      <section id="inputs" className={on('inputs')}>
        <h2>Inputs</h2>
        <div className="cards">
          <div className={'card' + (has(query, 'Button bits (u16, +0x340/+0x348/+0x34A/+0x34E)', ...BITS.flat()) ? '' : ' hide')}><b>Button bits</b> (u16, +0x340/+0x348/+0x34A/+0x34E)<table><tbody>
            {BITS.map(([n, b]) => <tr key={n}><td>{n}</td><td className="a">{b}</td></tr>)}
          </tbody></table></div>
          <div className={'card' + (has(query, 'Facing +0x34A and +0x34E are turned for facing: 0x0400 is always back, 0x0800 always forward. +0x340 stays raw.') ? '' : ' hide')}><b>Facing</b><div>+0x34A and +0x34E are turned for facing: 0x0400 is always back, 0x0800 always forward. +0x340 stays raw.</div></div>
        </div>
        <h3>Where they live</h3>
        <table><thead><tr><th>Where</th><th>What it holds</th></tr></thead><tbody>
          {INS.map((x, i) => <tr key={i} className={rowCls(has(query, ...x))}><td className="a">{x[0]}</td><td>{x[1]}</td></tr>)}
        </tbody></table>
      </section>

      <section id="ids" className={on('ids')}>
        <h2>Character ids (+0x01)</h2>
        <div className={'note' + (hideStatic ? ' hide' : '')}>Files per id <code>xx</code> (hex): <code>PLxx_DAT.BIN</code> (data: animations, hit records, palettes), <code>S_PLxxA.BIN</code>–<code>S_PLxxF.BIN</code> (code, one copy per load slot). Ids 0x18–0x1A are Abyss (not selectable).</div>
        <div className="cards">
          {NAMES.map((n, i) => <div key={i} className={'card' + (has(query, `0x${hx(i, 2)}`, n, `PL${hx(i, 2)}_DAT · S_PL${hx(i, 2)}A–F`) ? '' : ' hide')}>
            <b className="mono">0x{hx(i, 2)}</b> {n}<div className="sub mono">PL{hx(i, 2)}_DAT · S_PL{hx(i, 2)}A–F</div></div>)}
        </div>
      </section>

      <section id="sources" className={on('sources')}>
        <h2>Sources</h2>
        <p>Most of this page comes from this project's own work: disassembling 1ST_READ.BIN and the character code, recording RAM from Flycast (<code>tools/framerec.py</code>) and testing patches. These outside projects filled in a lot, and are credited here:</p>
        <div className="cards">
          <Card q={query}><b><a href="https://github.com/gibletto/mvc2-naomi-dc">gibletto/mvc2-naomi-dc</a></b><div>A byte-matching decompilation of the NAOMI (arcade) version. Field names and offsets of the character struct (<code>include/pl_work.h</code>), the hit record, frame box and box layouts (<code>include/pl_data.h</code>), the animation groups and act numbers (<code>include/pl_def.h</code>), and the special move names in the move viewer (<code>include/plXX_def.h</code>). Rows marked "NAOMI decomp" (drawn paler in the byte grid) come from it and haven't been checked on the Dreamcast one by one; the ones this project uses all match. The descriptions here are our own. Its globals live at other addresses on the Dreamcast, so they aren't listed. AGPL-3.0.</div></Card>
          <Card q={query}><b><a href="https://github.com/t3chnicallyinclined/mvc2-skin-studio">mvc2-skin-studio</a></b><div>Worked out the LZSS compression of the sprite pixels and the sprite record layout first. MIT.</div></Card>
          <Card q={query}><b><a href="https://github.com/devin-thomas/mvc2-dc">devin-thomas/mvc2-dc</a></b><div>A Dreamcast decompilation project, at an early stage. Its memory map confirms the overall layout (1ST_READ.BIN at 0x8C010000, its data from about 0x8C140000). MIT.</div></Card>
        </div>
      </section>
    </Linked></main>
  </>;
}
