/* Every attacker's own set (ownsets.ts) in the attacker-set shape (attackers.ts), for the explorer. */
import { TR_ROWS, defencesOf, isUp, upRowsOf, type Cell, type Ev, type Measured, type MoveInfo, type Profile } from './allchars';
import { upInput } from './engine';
import type { AttackerSet, XBasis, XCell, XEv, XKnockdown, XLack, XOption } from './attackers';
import { withCall } from './called';
import { NO_ROLL, ownMatrixOf, type Extras, type OwnMatrix } from './ownsets';

const DEF_DESC: Record<string, string> = {
  sg: 'Hold back: a standing guard once an attack is out, a walk back until then.',
  cg: 'Hold down-back: a crouching guard once an attack is out, a crouch until then.',
  xg: 'Hold toward where the attacker started: the guard for a cross-up, a walk toward him otherwise.',
  ub: 'An option select: with an attack out the guard check comes first (a standing guard); with none, a back jump.',
  nj: 'Hold up: the jump starts on frame 1, with the jump\'s hurt box (lows pass under) on its pre-jump frames.',
  fj: 'Hold up-forward: the same low-proof jump start, toward the attacker.',
  tech: 'A throw attempt: hold forward and mash HP from frame 5. It throws a fighter in reach, breaks a throw, and with no one in reach is the stepping punch.',
  pb: 'Hold down-back and press LP+HP from frame 3: a push block in blockstun, else a crouching normal.',
  srk: 'His invincible reversal, pressed during the get-up (True Reversals: on frame 1; else frame 2 at the earliest).',
  up: 'The motion is entered during the get-up, up is held on frame 1 and the button comes on frame 2: a low passes under the jump start, and the move comes out of it.',
  mash: 'Mash his crouching jab from frame 1.',
  tag: 'LP+LK on one frame: he leaves and his first partner, here Captain Commando (Ryu for Captain Commando himself), jumps in attacking. Only on the ground, free, and with no partner on screen, so never once an assist has been called. Without True Reversals the earliest press that counts is frame 2; with it, one on exactly frame 1.',
  roll: 'The roll input during the knockdown: it works only after a sweep or a throw.',
};

/** allchars' event in the attacker-set shape */
function evOf(e: Ev): XEv {
  const why = (e as { why?: string }).why;
  const w = why ? { why } : {};
  switch (e.k) {
    case 'hitR': return { ...w, k: 'hitD', at: e.at, how: e.how, by: e.by };
    case 'blk': return { ...w, k: 'blk', at: e.at, crouch: e.crouch, by: e.by, ...(e.pb ? { pb: true } : {}), ...(e.then != null ? { then: e.then } : {}) };
    case 'thrR': return { ...w, k: 'thrD', at: e.at };
    case 'tech': return { ...w, k: 'tech', at: e.at };
    case 'thrM': return { ...w, k: 'thrA', at: e.at };
    case 'hitM': return { ...w, k: 'hitA', at: e.at, by: e.by === 'rev' ? 'reversal' : e.by === 'jab' ? 'jab' : e.by === 'tag' ? 'raw tag' : e.by === 'cap' ? 'assist' : e.by === 'step' ? 'stepping punch' : 'crouching normal' };
    case 'arm': return { ...w, k: 'arm', at: e.at, by: e.by, then: e.back?.at ?? e.at + 6 };
    case 'punish': return { ...w, k: 'hitD', at: e.at, how: 'hi', by: 'att' };
    case 'hitPsy': return { why: why ?? 'The reversal hits the assist; the point answers from afar.', k: 'hitA', at: e.at, by: 'reversal (on the assist)' };
    case 'esc': return { ...w, k: 'esc' };
    case 'trade': return { why: why ?? `A trade on frame ${e.at}.`, k: 'none' };
    case 'race': return { why: why ?? `A race on frame ${e.at}.`, k: 'none' };
    default: return { ...w, k: 'none' };
  }
}
const cellOf = (c: Cell): XCell => ({ a: c.a, d: c.d, tr: c.tr, side: c.side, short: c.short, title: c.title, why: c.why, ev: evOf(c.ev), basis: c.basis as XBasis });

/** one attacker's own set against one defender; call: the defender's assist called as he gets up */
export function ownSetOf(A: Profile, D: Profile, psy: MoveInfo | null, X: Extras | null, measured?: Measured | null, call = false): AttackerSet & { own: OwnMatrix } {
  const m0 = ownMatrixOf(A, D, psy, X, measured), m = call ? withCall(m0, D) : m0;
  const attacks: XOption[] = m.attacks.map(o => ({ id: o.id, name: o.name, short: o.short, bad: o.bad,
    desc: `${o.desc} ${o.timingWhy}${o.after ? ` After his ${o.after.name}, free on frame ${o.after.free}.` : ''}` }));
  const defences: XOption[] = defencesOf(D).map(o => ({ id: o.id, name: o.name, short: o.short, desc: isUp(o.id) ? `${DEF_DESC.up} ${upInput(upRowsOf(D).find(r => r.id === o.id)!.input)}` : DEF_DESC[o.id] ?? '', ...(TR_ROWS.has(o.id) ? { tr: true } : {}) }));
  const lacks: XLack[] = m.lacks.map(l => ({ id: l.id, name: l.name, why: l.why }));
  const knockdowns: XKnockdown[] = m.kds.map(k => ({ id: k.name, name: k.name, free: k.free, lies: k.name === 'air-combo slam' ? false : A.kd?.lies ?? null,
    roll: NO_ROLL[k.name] ? false : k.name === 'air-combo slam' ? false : (A.kd?.lies ?? true), basis: 'measured',
    note: `${A.name} is free on frame ${k.free}${k.air != null ? ` (in the air from ${k.air})` : ''} after his ${k.name} against ${D.name} (wakeup_free.json).` }));
  const byKey = new Map(m.cells.map(c => [`${c.a}|${c.d}|${c.tr ? 1 : 0}`, c]));
  return {
    slug: `${A.slug}_${D.slug}_own`, attacker: { id: A.id, name: A.name }, defender: { id: D.id, name: D.name },
    knockdowns, kd: knockdowns[0]?.id ?? '', attacks, defences, lacks, dLacks: [],
    judge(a: string, d: string, tr: boolean): XCell {
      const c = byKey.get(`${a}|${d}|${tr && TR_ROWS.has(d) ? 1 : 0}`);
      return c ? cellOf(c) : { a, d, tr, side: 'N', short: '?', title: 'Not worked out', why: [], ev: { k: 'none' }, basis: 'inferred' };
    },
    own: m,
  };
}
