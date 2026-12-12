/* A state chart drawn from Mermaid's stateDiagram-v2 text (a subset: `A --> B : label`,
   `[*] --> A`, `A : what it is`, `%%` comments), laid out in ranks and drawn as SVG on the page,
   so the page needs no chart library. The source shows under it and pastes into any Mermaid
   viewer (mermaid.live) unchanged. */
import { useMemo, useState } from 'react';

interface Edge { a: string; b: string; label: string; back: boolean }
interface Graph { nodes: string[]; desc: Record<string, string>; edges: Edge[] }

const START = '[*]';

export function parseMermaid(src: string): Graph {
  const nodes: string[] = [], desc: Record<string, string> = {}, edges: Edge[] = [];
  const node = (n: string) => { if (!nodes.includes(n)) nodes.push(n); return n; };
  for (const raw of src.split('\n')) {
    const line = raw.replace(/%%.*$/, '').trim();
    if (!line || /^stateDiagram/.test(line) || /^direction\b/.test(line)) continue;
    const e = line.match(/^(\S+)\s*-->\s*(\S+)\s*(?::\s*(.*))?$/);
    if (e) { edges.push({ a: node(e[1]), b: node(e[2]), label: (e[3] || '').trim(), back: false }); continue; }
    const d = line.match(/^(\w+)\s*:\s*(.*)$/);
    if (d) { node(d[1]); desc[d[1]] = d[2].trim(); }
  }
  return { nodes, desc, edges };
}

/** ranks by longest path from the start, once the edges that close a loop are set aside */
function layout(g: Graph) {
  const out = new Map<string, Edge[]>();
  g.nodes.forEach(n => out.set(n, []));
  g.edges.forEach(e => out.get(e.a)!.push(e));
  // depth-first from the start (then from any node not reached): an edge to a node still on the
  // stack goes back
  const state = new Map<string, 1 | 2>();
  const visit = (n: string) => {
    state.set(n, 1);
    for (const e of out.get(n)!) {
      const s = state.get(e.b);
      if (s === 1) e.back = true; else if (!s) visit(e.b);
    }
    state.set(n, 2);
  };
  if (g.nodes.includes(START)) visit(START);
  g.nodes.forEach(n => { if (!state.has(n)) visit(n); });
  const rank = new Map<string, number>(g.nodes.map(n => [n, 0]));
  for (let k = 0; k < g.nodes.length; k++)
    g.edges.forEach(e => { if (!e.back && e.a !== e.b && rank.get(e.b)! < rank.get(e.a)! + 1) rank.set(e.b, rank.get(e.a)! + 1); });
  const rows: string[][] = [];
  g.nodes.forEach(n => { (rows[rank.get(n)!] ??= []).push(n); });
  // order each row by the mean place of its neighbours in the row above, then below, a few times
  const pos = new Map<string, number>();
  const place = () => rows.forEach(r => r.forEach((n, i) => pos.set(n, i - (r.length - 1) / 2)));
  place();
  for (let it = 0; it < 6; it++) {
    const sweep = (r: string[], up: boolean) => {
      const key = (n: string) => {
        const ns = g.edges.filter(e => !e.back && (up ? e.b === n : e.a === n)).map(e => pos.get(up ? e.a : e.b)!);
        return ns.length ? ns.reduce((s, x) => s + x, 0) / ns.length : pos.get(n)!;
      };
      r.sort((x, y) => key(x) - key(y));
    };
    rows.forEach(r => sweep(r, true)); place();
    [...rows].reverse().forEach(r => sweep(r, false)); place();
  }
  return { rows, rank };
}

const CH = 6.6, NH = 30, PADX = 14, GAPX = 26, GAPY = 74;

export function StateChart({ src, title }: { src: string; title: string }) {
  const [showSrc, setShowSrc] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const draw = useMemo(() => {
    const g = parseMermaid(src), { rows } = layout(g);
    const w = (n: string) => n === START ? 18 : Math.max(60, n.replace(/_/g, ' ').length * CH + 2 * PADX);
    const rowW = rows.map(r => r.reduce((s, n) => s + w(n), 0) + GAPX * (r.length - 1));
    const W = Math.max(...rowW) + 80;
    const at = new Map<string, { x: number; y: number; w: number }>();
    rows.forEach((r, ri) => {
      let x = (W - rowW[ri]) / 2;
      r.forEach(n => { at.set(n, { x: x + w(n) / 2, y: 30 + ri * (NH + GAPY) + NH / 2, w: w(n) }); x += w(n) + GAPX; });
    });
    const H = 30 + rows.length * (NH + GAPY) - GAPY + 30;
    // edges between the same two nodes, both ways, bend apart
    const paths = g.edges.map((e, k) => {
      const A = at.get(e.a)!, B = at.get(e.b)!;
      if (e.a === e.b) {
        const x = A.x + A.w / 2, y = A.y;
        return { e, k, d: `M${x} ${y - 6} C${x + 40} ${y - 30} ${x + 40} ${y + 30} ${x} ${y + 6}`, lx: x + 34, ly: y };
      }
      const twin = g.edges.some(f => f.a === e.b && f.b === e.a);
      if (!e.back && B.y > A.y) {
        const off = twin ? 8 : 0, x1 = A.x + off, y1 = A.y + NH / 2, x2 = B.x + off, y2 = B.y - NH / 2, my = (y1 + y2) / 2;
        return { e, k, d: `M${x1} ${y1} C${x1} ${my} ${x2} ${my} ${x2} ${y2}`, lx: (x1 + x2) / 2, ly: my };
      }
      if (Math.abs(B.y - A.y) < 1) {      // same row: an arc over the top
        const dir = B.x > A.x ? 1 : -1, x1 = A.x + dir * A.w / 2, x2 = B.x - dir * B.w / 2, y = A.y - (twin && e.back ? -NH / 2 : NH / 2);
        const lift = (twin && e.back ? 1 : -1) * Math.min(60, 22 + Math.abs(x2 - x1) / 6);
        return { e, k, d: `M${x1} ${y} C${x1} ${y + lift} ${x2} ${y + lift} ${x2} ${y}`, lx: (x1 + x2) / 2, ly: y + lift * 0.75 };
      }
      // back up the chart: round the side of the two nodes
      const side = (A.x + B.x) / 2 > W / 2 ? 1 : -1, off = twin ? 8 : 0;
      const x1 = A.x + side * A.w / 2, x2 = B.x + side * B.w / 2, cx = (side > 0 ? Math.max(x1, x2) : Math.min(x1, x2)) + side * (40 + off);
      return { e, k, d: `M${x1} ${A.y} C${cx} ${A.y} ${cx} ${B.y} ${x2} ${B.y}`, lx: cx - side * 6, ly: (A.y + B.y) / 2 };
    });
    return { g, at, W, H, paths };
  }, [src]);
  const { g, at, W, H, paths } = draw;
  const on = (e: Edge) => hover && (e.a === hover || e.b === hover);
  return <figure className="chart">
    <figcaption>{title} <button type="button" className="link" onClick={() => setShowSrc(s => !s)}>{showSrc ? 'Hide' : 'Show'} the Mermaid source</button>
      {paths.length > 30 && <span>Hover or tap a state to read its arrows.</span>}</figcaption>
    <div className="chart-scroll">
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label={title}>
        <defs>
          <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--dim)" /></marker>
          <marker id="arrOn" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--gold)" /></marker>
        </defs>
        {paths.map(({ e, k, d }) => <path key={k} d={d} fill="none" stroke={on(e) ? 'var(--gold)' : 'var(--edge)'} strokeWidth={on(e) ? 1.8 : 1.2}
          strokeDasharray={e.back ? '5 4' : undefined} markerEnd={on(e) ? 'url(#arrOn)' : 'url(#arr)'} />)}
        {paths.filter(p => p.e.label && (hover ? on(p.e) : paths.length <= 30)).map(({ e, k, lx, ly }) => {
          const tw = e.label.length * 5.6 + 8;
          return <g key={'l' + k}><rect x={lx - tw / 2} y={ly - 8} width={tw} height={15} rx={4} fill="var(--bg)" opacity={0.9} />
            <text x={lx} y={ly + 3} textAnchor="middle" className={'elabel' + (on(e) ? ' on' : '')}>{e.label}</text></g>;
        })}
        {g.nodes.map(n => {
          const p = at.get(n)!;
          if (n === START) return <circle key={n} cx={p.x} cy={p.y} r={8} fill="var(--ink)" />;
          return <g key={n} className={'node' + (hover === n ? ' on' : '')} onMouseEnter={() => setHover(n)} onMouseLeave={() => setHover(null)}
            onClick={() => setHover(h => h === n ? null : n)}>
            <title>{g.desc[n] || n.replace(/_/g, ' ')}</title>
            <rect x={p.x - p.w / 2} y={p.y - NH / 2} width={p.w} height={NH} rx={9} />
            <text x={p.x} y={p.y + 4} textAnchor="middle">{n.replace(/_/g, ' ')}</text>
          </g>;
        })}
      </svg>
    </div>
    {Object.keys(g.desc).length > 0 && <dl className="chart-keys">{g.nodes.filter(n => g.desc[n]).map(n =>
      <div key={n} className={hover === n ? 'on' : ''}><dt>{n.replace(/_/g, ' ')}</dt><dd>{g.desc[n]}</dd></div>)}</dl>}
    {showSrc && <pre className="src">{src.trim()}</pre>}
  </figure>;
}
