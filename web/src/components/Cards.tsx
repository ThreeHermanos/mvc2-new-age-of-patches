/* A list of features as cards: a card each, with every character's own ability on the one group
   card, always the last, across its own row. The patches page, a mod and the patch panel show it. */
import { useCallback, useLayoutEffect, useRef, useState, type RefObject } from 'react';
import { GROUP, inGroup, type Item } from '../data';
import { Card, GroupCard, type Where } from './Card';

/** the ids a list's cards expand by (the group card has its own) */
export const cardIds = (list: Item[]) => [...list.map(i => i.id), ...(list.some(inGroup) ? [GROUP.id] : [])];

/** which cards are expanded. toggle keeps the card and its button where the reader is; box: the
 *  element the cards are in, where the page has the same card twice */
export function useExpand(box?: RefObject<HTMLElement | null>) {
  const [open, setOpen] = useState<Set<string>>(() => new Set());
  const focusAfter = useRef<[string, Where] | null>(null);
  const toggle = useCallback((id: string, w: Where) => {
    focusAfter.current = [id, w];
    setOpen(p => { const n = new Set(p); n.has(id) ? n.delete(id) : n.add(id); return n; });
  }, []);
  useLayoutEffect(() => {
    const f = focusAfter.current;
    if (!f) return;
    focusAfter.current = null;
    const c = (box?.current ?? document).querySelector(`.card[data-f="${CSS.escape(f[0])}"]`);
    const b = c && (c.querySelector<HTMLElement>(`[data-xw="${f[1]}"]`) ?? c.querySelector<HTMLElement>('[data-xw="fx"]'));
    if (b) { b.focus({ preventScroll: true }); b.closest('.card')!.scrollIntoView({ block: 'nearest' }); }
  }, [open, box]);
  const expand = (ids: string[]) => setOpen(p => new Set([...p, ...ids]));
  const collapse = (ids: string[]) => setOpen(p => { const n = new Set(p); ids.forEach(i => n.delete(i)); return n; });
  return { open, toggle, expand, collapse };
}

export function Cards({ list, open, onToggle }: { list: Item[]; open: Set<string>; onToggle: (id: string, w: Where) => void }) {
  const members = list.filter(inGroup);
  return <div className="cards">
    {list.filter(it => !inGroup(it)).map(it => <Card key={it.id} it={it} open={open.has(it.id)} onToggle={onToggle} />)}
    {members.length > 0 && <GroupCard members={members} open={open.has(GROUP.id)} onToggle={onToggle} />}
  </div>;
}
