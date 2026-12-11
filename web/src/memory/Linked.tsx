/* Every address (8Cxxxxxx) and struct offset (+0x1A1) in the page's text links to its place in
   the map. <Linked> does it to the text inside it, the way the old page went over its DOM:
   links, and elements marked data-nolink, are left alone. Only plain elements are walked, so
   wrap the text of a component in its own <Linked>. */
import { Children, cloneElement, isValidElement, type ReactElement, type ReactNode } from 'react';

const ADDR_RE = /(\+0x[0-9A-Fa-f]{2,3}\b)|(\b(?:0x)?8C[0-9A-Fa-f]{6}\b)/g;

export function linkText(t: string): ReactNode {
  ADDR_RE.lastIndex = 0;
  if (!ADDR_RE.test(t)) return t;
  ADDR_RE.lastIndex = 0;
  const out: ReactNode[] = []; let i = 0, m: RegExpExecArray | null;
  while ((m = ADDR_RE.exec(t))) {
    out.push(t.slice(i, m.index));
    const href = m[1] ? '#char+' + m[1].slice(3).toUpperCase().padStart(3, '0') : '#addr-' + m[0].replace(/^0x/i, '').toUpperCase();
    out.push(<a key={m.index} className="addr" href={href} title="Show in the map">{m[0]}</a>);
    i = m.index + m[0].length;
  }
  out.push(t.slice(i));
  return out;
}

type Props = { children?: ReactNode; 'data-nolink'?: unknown };
function walk(n: ReactNode): ReactNode {
  return Children.map(n, c => {
    if (typeof c === 'string') return linkText(c);
    if (!isValidElement<Props>(c) || typeof c.type !== 'string' || c.type === 'a' || c.props['data-nolink'] != null
      || c.props.children == null) return c;
    return cloneElement(c as ReactElement<Props>, undefined, walk(c.props.children));
  });
}

export function Linked({ children }: { children: ReactNode }) {
  return <>{walk(children)}</>;
}
