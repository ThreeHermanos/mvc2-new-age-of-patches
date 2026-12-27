/* What a cell of the wake-up explorer's grids says: the result alone, one wording for it everywhere, whoever's cell it is (the colour says
   who lands it). The option's full name, its route, the frames and the reasons are the detail pane's. */
import { PENDING } from './allchars';
import { KIND, type Kind, type Side } from './best';

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
/** what a hit comes to, by its kind (best.ts) */
export const kindLabel = (k: Kind | undefined) => cap(KIND[k ?? 'hit']);
/** a step's average, in 100 */
export const averageLabel = (n: number) => `Average ${n > 0 ? '+' : n < 0 ? '−' : ''}${Math.abs(n)}`;
export const LABEL = { hit: 'Hit', thrown: 'Thrown', blocked: 'Blocked', low: 'Blocked, low', punished: 'Punished', armour: 'Armour', tech: 'Tech', trade: 'Trade', escapes: 'Escapes', neutral: 'Neutral',
  back: 'Hits back', throwsBack: 'Throws back', assist: 'Assist hits', onAssist: 'Hits assist', psylocke: 'Hits Psylocke', all: 'Beats all', no: 'Not possible' } as const;

/** a first step's cell. The verdicts' own short words (engine.ts, allchars.ts, call_measured.json) say more than a cell takes */
export function cellLabel(o: { side: Side; short: string; ev: { k: string } }): string {
  const s = o.short, k = o.ev.k;
  if (s === PENDING || s === 'n/a') return s;
  if (s === 'not possible') return LABEL.no;
  if (s === 'hits Psylocke') return LABEL.psylocke;
  if (s === 'punished') return LABEL.punished;
  if (s === 'trade') return LABEL.trade;
  if (o.side === 'M') return k === 'blk' ? LABEL.low : /^thr/.test(k) ? LABEL.thrown : s === 'armour' ? LABEL.armour : LABEL.hit;
  if (o.side === 'R') return /^thr/.test(k) ? LABEL.throwsBack : s === 'Corridor' || s === 'assist' ? LABEL.assist : k === 'esc' ? LABEL.escapes : LABEL.back;
  if (s === 'tech') return LABEL.tech;
  if (s === 'armour') return LABEL.armour;
  if (/^(block|push|air guard|no follow-up)/.test(s) || k === 'blk') return LABEL.blocked;
  return s === 'escapes' || s === 'tag gets out' ? LABEL.escapes : LABEL.neutral;
}
/** who is ahead after a block, for the detail pane where its sentence doesn't say */
export function aheadSays(o: { short: string; title: string }): string {
  const m = /^(?:block|push|air guard), (.+?) (?:ahead|\+(\d+))$/.exec(o.short);
  return m && !/[+−-]\d/.test(o.title) ? ` ${m[1]} is ahead${m[2] ? ` by ${m[2]}` : ''}.` : '';
}
/** a later step's cell; kind: what a combo of the attacker's comes to; assist: it is the called assist who hits him, joined: and the
 *  defender joins it in one combo */
export function stepLabel(c: { k: string; combo?: boolean | null }, kind?: Kind, assist = false, joined = false): string {
  switch (c.k) {
    case 'hitR': return c.combo || kind && kind !== 'hit' ? kindLabel(kind) : LABEL.hit;
    case 'thrR': return LABEL.thrown;
    case 'hitM': return joined ? kindLabel('confirm') : assist ? LABEL.assist : LABEL.back;
    case 'thrM': return LABEL.throwsBack;
    case 'hitC': return LABEL.onAssist;
    case 'tech': return LABEL.tech;
    case 'blocked': case 'mblocked': return assist && c.k !== 'mblocked' ? LABEL.assist : LABEL.blocked;
    default: return assist ? LABEL.assist : LABEL.neutral;
  }
}
/** the defender's answers and the attacker's choices of a later step, as short as the matrix's own rows and columns say them */
export const ANSWER: Record<string, string> = { cg: '↙ guard', sg: '← guard', ub: '↖ jump', mash: 'Mash', thr: 'Throw', throw: 'Throw', pb: '↙ PP', srk: 'Reversal', pun: 'Own hit', jhk: 'j.HK', chicken: 'Air guard, DP', landsrk: 'DP on landing',
  landcg: '↙ on landing', jnone: 'No guard', fb: '↓↘→+HP', jab: 'cr.LP', crlk: 'cr.LK → cr.MK', wait: '↙ guard' };
export const CHOICE: Record<string, string> = { cg: '↙ guard', sg: '← guard', mash: 'cr.LK', jump: '↖ jump', shock: 'Shockwave', crlk: 'cr.LK → cr.MK', slp: 's.LP → s.MP', throw: 'Throw', tj: 'TJ', shp: 's.HP', adash: 'j.HP' };
export const CHOICE_WHIFF: Record<string, string> = { ...CHOICE, launch: 'Dash cr.HP', crlk: 'Dash cr.LK', throw: 'Dash throw' };
/** a move's name for a row's heading: its initials where it is long */
export const shortMove = (n: string) => n.length > 15 ? n.split(' ').filter(w => /^[A-Za-z(]/.test(w)).map(w => /^\(/.test(w) ? ` ${w}` : w[0].toUpperCase()).join('') : n;
