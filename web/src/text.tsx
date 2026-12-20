/* The notes' text: lines containing "|" form a small table (first line = header); other
   lines stay as text (shown with white-space: pre-line). "(see Basics)" opens the Basics dialog, and a https:// address becomes a link. */
import type { ReactNode } from 'react';
import { useApp } from './ctx';

const SEE = '(see Basics)';
const LINK = /(https:\/\/[^\s)]+)/;

export function Cell({ text }: { text?: string }) {
  const { showBasics } = useApp();
  const out: ReactNode[] = [];
  let lines: string[] = [], rows: string[][] = [];
  const flushText = () => {
    const t = lines.join('\n').replace(/^\n+|\n+$/g, '');
    t.split(SEE).forEach((part, i) => {
      if (i) out.push(<span key={out.length}>(see <button type="button" className="link see" onClick={showBasics}>Basics</button>)</span>);
      part.split(LINK).forEach((bit, k) => {
        if (k % 2) out.push(<a key={out.length} href={bit} target="_blank" rel="noopener noreferrer">{bit}</a>);
        else if (bit) out.push(bit);
      });
    });
    lines = [];
  };
  const flushRows = () => {
    if (!rows.length) return;
    out.push(
      <table className="mini" key={out.length}><tbody>
        {rows.map((r, i) => <tr key={i}>{r.map((x, k) => i ? <td key={k}>{x}</td> : <th key={k}>{x}</th>)}</tr>)}
      </tbody></table>);
    rows = [];
  };
  for (const line of String(text ?? '').split('\n')) {
    if (line.includes('|')) { flushText(); rows.push(line.split('|').map(x => x.trim())); }
    else { flushRows(); lines.push(line); }
  }
  flushRows(); flushText();
  return <>{out}</>;
}

/** a card's summary: plain text; small-table rows become "a: b" lines, their header is dropped */
export const plain = (s?: string) => {
  const out: string[] = [];
  let head = true;
  for (const line of String(s ?? '').split('\n')) {
    if (line.includes('|')) {
      const c = line.split('|').map(x => x.trim());
      if (head) { head = false; continue; }
      out.push(c.join(': '));
    } else { head = true; out.push(line); }
  }
  return out.join('\n').replace(/\n{3,}/g, '\n\n').trim();
};

/** names compared loosely: lower case, letters and digits only ("mbis" finds M. Bison) */
export const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, '');
