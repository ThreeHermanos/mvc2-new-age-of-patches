/* The second step after a blocked light wake-up attack of Magneto's (meaty cr.LK, s.LP, both
   tri-jumps): what each of his next choices does against each of Ryu's, measured in Flycast
   (tests/autotest/test_wakeup2.py, collected into wakeup2.json by wakeup2_results.py), and the
   sub-game that makes: what Magneto can count on with his best mix whatever Ryu does. A light
   that hits decides its cell (the chain combos), so only a blocked light has a second step.
   The explorer's cell shows the sub-game's verdict (subVerdict); picking it opens the
   sub-matrix over the main matrix (SecondOverlay). */
import { useEffect, useRef, useState } from 'react';
import type { Loaded } from './frames';
import { Info } from './parts';
import { CAP_LAND, CHAIN_H, CHAIN_LK, corridorHits, LIGHT, secondScene } from './second';
import type { Scene } from './Duel';

type Cell ={ k: string; side: 'M' | 'R' | 'N' | 'H'; at: number | null; combo?: boolean | null; adv: number | null;
  /** the jump-outs: Ryu's landing frame, and Magneto's blocks */
  land?: number | null; mblocks?: number[];
  free: { ryu: number | null; magneto: number | null } | null; blocks?: number[]; dmg: { ryu: number; magneto: number; captain?: number }; score: number;
  /** with the call: the frame Captain Commando's Corridor started (none: he left) */
  corridor?: number | null;
  /** with the call: what the Corridor did (wakeup2_results.py corridor_fate): hit or block Magneto, whiff,
   *  stopped (Captain hit before it was active), leave (it never started); at: that frame */
  cap?: { start: number | null; fate: 'hit' | 'block' | 'whiff' | 'stopped' | 'leave'; at: number | null };
  /** each side's moves started after the first contact, as the run logged them: [frame, act (20 a
   *  normal, 21 a special), attack number (ATCK_NO)] */
  moves?: { mag: [number, number, number][]; ryu: [number, number, number][] };
  /** after a hit (test_wakeup_hit.py): each time Ryu loses health, [frame, who hit him (1 Magneto,
   *  2 Captain Commando, 3 Psylocke), damage]; his runs of hit stun, [first, last]; Psylocke's call
   *  (her first frame on screen, her blade's first frame), none when she didn't come */
  hits?: [number, number | null, number][]; stun?: [number, number][]; psy?: { in: number; attack: number | null } | null;
  /** every hit from the first contact to the cell's last inside one hit stun */
  combo_all?: boolean;
  /** after a hit: Ryu's measured states from the first contact, as runs (wakeup_hit_results.py ryu_runs):
   *  k hit, air (launched), rec (recovering in the air), down, getup or free; heights in dots */
  ryu?: { f: number; n: number; k: 'hit' | 'air' | 'rec' | 'down' | 'getup' | 'jump' | 'free'; y0: number; y1: number; py: number; pf: number; x0: number; x1: number }[];
  /** a happy birthday (side H): Magneto's snapback, on its own or ending a chain, hits both Ryu and
   *  Captain Commando, Ryu still in hit stun (wakeup_hit_results.py extra); any other move hitting
   *  both is not one. at: the snapback's hit on Captain, ryu_hit: its hit on Ryu, cap_damage: Captain's
   *  damage from it */
  hb?: { at: number; ryu_hit: number; cap_damage: number };
  /** Captain Commando hit by Magneto's side in the cell: his damage in all, and the first hit's frame */
  cap_damage?: number; cap_at?: number;
  /** Magneto's measured states from the first contact, as runs (wakeup_hit_results.py mag_runs):
   *  act (20 normal, 21 special, 29 hyper or snapback), atk (ATCK_NO), places in dots */
  mag?: { f: number; n: number; act: number; atk: number | null; x0: number; x1: number; y0: number; y1: number }[];
  /** the hyper combo and snapback stops (game_stop set) and the hyper combo's background
   *  (hyper_bg_req), measured, as runs [first frame, frames] (wakeup_hit_results.py) */
  stop?: [number, number][]; bg?: [number, number][] };
type Game = { value: number; mag: Record<string, number>; ryu: Record<string, number>; mag_dominant: string[]; ryu_dominant: string[]; ryu_safe: string[] };
type State = { a: string; d: string; call?: boolean; mags?: string[]; ryus?: string[]; contact: number; free: { ryu: number; magneto: number };
  /** after a hit: Magneto's first free frame on the ground */
  mland?: number;
  /** 'hit': the first step hit Ryu (test_wakeup_hit.py); covers: the explorer's cells it stands
   *  for, Ryu's first-step defences with 'T' added where True Reversals is on (a '+call' state's
   *  are the cells with the call); tr: its representative cell had True Reversals on */
  kind?: 'hit' | 'cancel'; covers?: string[]; tr?: boolean;
  /** a cancel state's options with no runs: why each can't be done (test_wakeup_cancel.py UNAVAILABLE) */
  unavailable?: Record<string, { name: string; why: string }>;
  /** Magneto's options as this state plays them, where the name differs from mag's (after a
   *  tri-jump the medium is a light, then the medium chained to it) */
  names?: Record<string, string>;
  cells: Record<string, Record<string, Cell>>; complete: boolean; game: Game | null };
export type SecondData = { mag: Record<string, { name: string; height: string; strength: string }>; ryu: Record<string, string>; states: Record<string, State> };
export type SecondCell = Cell;
/** Magneto's option m as state st plays it */
export const mag2Name = (D: SecondData, st: string, m: string) => D.states[st]?.names?.[m] ?? D.mag[m].name;
export type SecondState = State;

let bundled: Promise<SecondData> | undefined;
const load = () => bundled ??= import('./wakeup2.json').then(m => (m.default ?? m) as unknown as SecondData);

/** the measured second steps, once loaded */
export function useSecondData() {
  const [D, setD] = useState<SecondData | null>(null);
  useEffect(() => { load().then(setD, () => setD(null)); }, []);
  return D;
}

/** the explorer's cells where Ryu blocks one of the measured lights, the same way (standing or
 *  crouching) */
const STATE_OF: Record<string, Record<string, string>> = {
  // the chicken guard jumps out the same way: its own guard is one of the jump-out's second choices
  meaty: { cg: 'meaty_blk', nj: 'meaty_nj', fj: 'meaty_fj', cnj: 'meaty_nj', cfj: 'meaty_fj' },
  slp: { sg: 'slp_blk', ub: 'slp_blk' },
  tjf: { sg: 'tjf_blk', ub: 'tjf_blk' },
  tjx: { xg: 'tjx_blk', fj: 'tjx_blk' },
};
/** the jump-outs: Ryu jumped out of the meaty, nothing touched, and both choose again while he is in the air */
const JUMPED = (st: string) => st === 'meaty_nj' || st === 'meaty_fj';
/** with Ryu's assist call, the same block with Captain Commando on his way in: state '<id>+call'
 *  (the jump-outs are measured without the call) */
export const secondState = (a: string, d: string, call = false) => { const st = STATE_OF[a]?.[d]; return st ? (call ? (JUMPED(st) ? null : st + '+call') : st) : null; };
/** the second step after a hit: the measured hit state whose first step is this cell's (the same
 *  attack hitting Ryu in the same posture on the same frame), with the call '<id>+call' */
/** a measured state's second-decision frame: the first side free, or the first of Magneto's
 *  second choices pressed before that (a chain or a cancel from the first step's move, as the
 *  runs logged it). The first level ends there (decision.ts) and the second step takes over */
export const stepStart = (S: SecondState) => {
  let t = Math.min(S.free.ryu, S.free.magneto);
  for (const row of Object.values(S.cells)) for (const c of Object.values(row))
    for (const [f] of c.moves?.mag ?? []) if (f > S.contact && f < t) t = f;
  return t;
};

export const hitState = (D: SecondData, a: string, d: string, call = false, tr = false) => {
  const key = d + (tr ? 'T' : '');
  // after a hit; or a block that the Corridor punishes, where the step is Magneto's cancel (test_wakeup_cancel.py)
  return Object.keys(D.states).find(st => st.endsWith('+call') === call && (D.states[st].kind === 'hit' || D.states[st].kind === 'cancel') && D.states[st].a === a
    && Array.isArray(D.states[st].covers) && D.states[st].covers!.includes(key)) ?? null;
};

/** Ryu's answers, short enough for a cell */
const RYU_SHORT: Record<string, string> = { cg: 'crouch guard', sg: 'stand guard', ub: 'jump back', mash: 'jab', thr: 'throw', srk: 'SRK', pb: 'push block',
  jhk: 'j.HK', chicken: 'chicken guard', landsrk: 'SRK on landing', landcg: 'guard on landing' };

const fmt = (n: number) => (n > 0 ? '+' : '') + n;
const pct = (p: number) => `${Math.round(p * 100)}%`;
const list = (xs: string[]) => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`;

export type SubVerdict = { side: 'M' | 'R' | 'N'; head: string; tail: string; text: string };

/** the sub-game's result, for the parent cell (head, tail) and in words (text) */
export function subVerdict(D: SecondData, st: string): SubVerdict | null {
  const G = D.states[st]?.game;
  if (!G) return null;
  if (G.mag_dominant.length) return { side: 'M', head: 'Magneto', tail: G.mag_dominant.length === 1 ? '1 follow-up beats all' : `${G.mag_dominant.length} follow-ups beat all`,
    text: `Magneto wins outright: ${list(G.mag_dominant.map(m => mag2Name(D, st, m)))} each beat every answer.` };
  if (G.ryu_dominant.length) return { side: 'R', head: 'Ryu', tail: `${G.ryu_dominant.map(r => RYU_SHORT[r] ?? r).join(', ')} beats all`,
    text: `Ryu wins outright: ${list(G.ryu_dominant.map(r => D.ryu[r]))} beats every follow-up.` };
  // a cancel step whose best is to get away: the cancel lands nothing, and nothing lands on him
  const away = D.states[st].kind === 'cancel' && Math.abs(G.value) < 0.05 ? Object.keys(G.mag).filter(m => G.mag[m] > 0.5)[0] : undefined;
  if (away) return { side: 'N', head: 'neutral', tail: `${mag2Name(D, st, away).replace(/^cancel into /, '')} escapes`,
    text: `Neutral: ${mag2Name(D, st, away)} gets Magneto away from the Corridor whatever Ryu does, and nothing lands on either side; without it the Corridor hits him.` };
  if (G.ryu_safe.length) return { side: 'N', head: 'neutral', tail: `${G.ryu_safe.map(r => RYU_SHORT[r] ?? r).join(', ')} safe`,
    text: `Neutral: against ${list(G.ryu_safe.map(r => D.ryu[r]))} nothing of Magneto's lands.` };
  const side = G.value > 0.05 ? 'M' : G.value < -0.05 ? 'R' : 'N';
  return { side, head: 'a guess', tail: `Magneto ${fmt(Math.round(G.value * 100))} in 100`,
    text: `A guess: Magneto's best mix wins ${fmt(Math.round(G.value * 100))} in 100 on balance.` };
}

/** Magneto hit by Captain Commando's Corridor, not by Ryu */
const byCorridor = corridorHits;

/** a blocked cell's note: who is free first, by how many frames */
const lead = (c: Cell) => !c.adv ? 'even' : `${c.adv > 0 ? 'Magneto' : 'Ryu'} +${Math.abs(c.adv)}`;

function short(c: Cell) {
  if (c.hb) return 'happy birthday';
  if (byCorridor(c)) return 'Corridor hits';
  if (c.k === 'mblocked' && c.cap?.fate === 'block') return `blocks Corridor, ${lead(c)}`;
  switch (c.k) {
    case 'hitR': return c.combo ? 'combo' : 'hits';
    case 'thrR': return 'throws';
    case 'hitM': return 'Ryu hits';
    case 'thrM': return 'Ryu throws';
    case 'tech': return 'tech';
    case 'blocked': return `blocked, ${lead(c)}`;
    case 'mblocked': return `Magneto blocks, ${lead(c)}`;
    case 'hitC': return 'hits Captain';
    default: return 'neutral';
  }
}

/** with the call, what Captain Commando's Corridor did, where the cell's own sentence doesn't say */
function capNote(c: Cell, call: boolean) {
  if (!call || byCorridor(c)) return '';
  const f = c.cap;
  if (!f) return ' What Captain Commando\'s Corridor did isn\'t measured for this cell.';
  return capFate(c, f) + (f.start != null && (c.k === 'hitR' || c.k === 'thrR') && c.at != null && c.at >= CAP_LAND && f.at != null && c.at <= f.at
    ? ` Ryu is ${c.k === 'thrR' ? 'thrown' : 'hit'} after Captain Commando landed (23), so the Corridor still comes: an assist looks at its point only as it lands.` : '');
}

function capFate(c: Cell, f: NonNullable<Cell['cap']>) {
  switch (f.fate) {
    case 'hit': return ` Captain Commando's Corridor then hits Magneto on frame ${f.at}.`;
    case 'block': return c.k === 'mblocked' ? '' : ` Magneto blocks Captain Commando's Corridor on frame ${f.at}.`;
    case 'whiff': return ` Captain Commando's Corridor touches no one.`;
    case 'stopped': return ` Captain Commando is hit before his Corridor is active.`;
    case 'leave': return ` Captain Commando leaves without attacking: Ryu is still hit or thrown on frame 23, when he lands.`;
  }
}

function sentence(c: Cell, mag: string, ryu: string, call = false) {
  // Captain hit too by a move that isn't the snapback: the cell keeps its own verdict
  const capToo = !c.hb && c.k !== 'hitC' && c.cap_damage ? ` Captain Commando is hit too (${c.cap_damage} damage), not by the snapback: no happy birthday.` : '';
  return cellSentence(c, mag, ryu, call) + capToo + capNote(c, call);
}

function cellSentence(c: Cell, mag: string, ryu: string, call: boolean) {
  const at = c.at != null ? ` on frame ${c.at}` : '';
  const after = c.adv == null ? '' : c.adv === 0 ? ' Afterwards both are free on the same frame.'
    : ` Afterwards ${c.adv > 0 ? 'Magneto' : 'Ryu'} is free first, by ${Math.abs(c.adv)}.`;
  if (c.hb) return `Happy birthday: ${/snapback/.test(mag) && !/^snapback/.test(mag) ? `Magneto's ${mag}: the snapback` : 'Magneto\'s snapback'} hits both Ryu (frame ${c.hb.ryu_hit}) and Captain Commando (frame ${c.hb.at}), Ryu still in hit stun (${c.dmg.ryu} damage to Ryu in all, ${c.hb.cap_damage} to Captain).${after}`;
  if (byCorridor(c)) return `Captain Commando's Corridor hits Magneto${at} (${c.dmg.magneto} damage).${after}`;
  if (call && c.k === 'mblocked' && c.cap?.fate === 'block') return `Nothing lands on either side: Magneto blocks Captain Commando's Corridor on frame ${c.cap.at}.${after}`;
  switch (c.k) {
    case 'hitR': return `Magneto's ${mag} hits${at}${c.combo ? ', before Ryu was free again: a combo' : ''} (${c.dmg.ryu} damage to Ryu in all).${after}`;
    case 'thrR': return `Magneto throws Ryu${at} (${c.dmg.ryu} damage).`;
    case 'hitM': return `Ryu's ${ryu} hits Magneto${at} (${c.dmg.magneto} damage).${after}`;
    case 'thrM': return `Ryu throws Magneto${at} (${c.dmg.magneto} damage).`;
    case 'tech': return `A throw is broken${at}: both are knocked apart.`;
    case 'blocked': return `Ryu blocks${c.blocks?.length ? ` (frame ${c.blocks.join(', ')})` : ''} and nothing else lands.${after}`;
    case 'mblocked': return `Magneto blocks Ryu's ${ryu} and nothing lands.${after}`;
    case 'hitC': return `Magneto's ${mag} hits Captain Commando${at}, who can't guard as an assist (${c.dmg.captain ?? 0} damage to him${c.dmg.ryu ? `, ${c.dmg.ryu} to Ryu` : ''}).${after}`;
    default: return `Nothing lands.${after}`;
  }
}

/** the sub-matrix of one blocked light, laid over the explorer's matrix; a picked cell plays
 *  in the explorer's own scene player, beside it (secondSceneOf) */
export function SecondOverlay({ D, st, title, onClose, pick, setPick, third, onThird }: { D: SecondData; st: string; title: string; onClose: () => void;
  pick: [string, string] | null; setPick: (p: [string, string]) => void;
  /** the cell's third step (ThirdStep.tsx), where it isn't neutral yet, and opening it */
  third?: (m: string, r: string) => string | null; onThird?: (m: string, r: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { box.current?.focus(); }, [st]);
  useEffect(() => {
    // Escape closes it, unless an ⓘ dialog over it takes the Escape
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) { e.preventDefault(); onClose(); } };
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [onClose]);
  const S = D.states[st];
  const V = subVerdict(D, st);
  const mags = S?.mags ?? Object.keys(D.mag).filter(m => S?.cells[m]), ryus = S?.ryus ?? Object.keys(D.ryu).filter(r => mags.some(m => S?.cells[m]?.[r]));
  const jumped = JUMPED(st), hit = S?.kind === 'hit', cancel = S?.kind === 'cancel';
  const na = Object.entries(S?.unavailable ?? {});
  const G = S?.game;
  const names = (o: Record<string, number>, of: (k: string) => string) => Object.entries(o).sort((x, y) => y[1] - x[1]).map(([k, p]) => `${of(k)} ${pct(p)}`).join(', ');
  const sel = S && pick && S.cells[pick[0]]?.[pick[1]];
  return <div className="second-ov" role="dialog" aria-label={`The second step: ${title}`} tabIndex={-1} ref={box}>
    <div className="ov-head">
      <h4>The second step <span className="sub">{title}, {jumped ? 'in the air' : hit ? 'after the hit' : 'after the block'}</span></h4>
      <button type="button" className="ov-close" onClick={onClose} aria-label="Close the second step (Esc)" title="Close (Esc)">✕</button>
    </div>
    {!S || !Object.keys(S.cells).length ? <p className="sub">Not measured.</p> : <>
    <p className="sub">{cancel
      ? <>Ryu blocked the {LIGHT[S.a]} on frame {S.contact}, and Captain Commando's Corridor reaches Magneto in its
        recovery: without a cancel he is hit. So at the block he chooses: cancel the {LIGHT[S.a]} into the EM Disruptor
        (a special){mags.includes('shock') ? ', the Magnetic Shockwave (a hyper, one bar)' : ''} or Flight (a special), or no cancel. The game lets a
        special or a hyper cancel any frame of his normals, blocked, hit or whiffed (none of them sets the no-cancel
        flag, 0x20). Ryu answers from his free frame. Every cell is measured in Flycast.</>
      : hit
      ? <>The {S.a === 'tjx' ? 'cross-up j.HK' : LIGHT[S.a]} hit Ryu on frame {S.contact}: he is hit until frame {S.free.ryu - 1} and
        Magneto is free on {S.free.magneto}{S.mland && S.mland > S.free.magneto ? `, on the ground on ${S.mland}` : ''}. Magneto's follow-up, against what Ryu does once he is free; a follow-up that hits
        inside the hit stun is a combo, whatever Ryu chose. {S.a === 'psy' || S.a === 'dashpsy' ? 'Psylocke is still out from the setup, so A1 calls nothing until she has gone.' : 'Psylocke is always there to call (A1).'} Every cell is measured in Flycast.</>
      : jumped
      ? <>The low passed under the jump, so nothing touched: Magneto is free on frame {S.free.magneto} and Ryu lands on {S.free.ryu}.
        Both choose again while Ryu is in the air. Every cell is measured in Flycast.</>
      : <>Both choose again once the light is blocked. Without a second attack Ryu is free on frame {S.free.ryu} and
        Magneto on {S.free.magneto}. Every cell is measured in Flycast.</>}
      {S.call && <> Captain Commando lands on frame 23 and looks at Ryu only then: if Ryu is hit or thrown on that frame he
        leaves without attacking; otherwise his Corridor starts, reaches Magneto on 37, and plays out whatever happens to Ryu after.</>}
      <Info title="How the second step is played">
        {cancel ? <p>The cancel's motion is entered during the {LIGHT[S.a]} and its button pressed in the block's hit stop,
          when the game reads it; the special or hyper starts as the hit stop ends. The EM Disruptor is ←↙↓↘→ + LP,{mags.includes('shock') ? ' the Magnetic Shockwave ↓↘→ + LP+HP (one bar),' : ''} Flight ↓↙← + LK+HK, then up, away from the Corridor's line. A Variable
          Counter (←↙↓ + assist) needs Magneto in guard stun, which his own move's recovery is not, so it has no column
          here. Ryu answers from his free frame: a guard, a jump back, the jab mash, the throw mash or a Shoryuken.</p>
        : hit ? <p>Magneto's follow-ups: the same tri-jump again, the shimmy, Psylocke's call (A1) with the light → medium
          chain, the cr.HP launcher and the cr.HK. MvC2 has no medium button: a medium is the light pressed again in a chain.
          {CHAIN_LK.has(S.a) ? ' After his own cr.LK, LK again is the cr.MK, and the heavies chain into the cr.LK too.'
            : CHAIN_H.has(S.a) ? ' The heavies chain into his s.LP; LK starts no chain from it, so the call comes with a cr.LK from his free frame, then LK again for the cr.MK.'
            : ` He starts on his first frame on the ground (${S.mland ?? S.free.magneto}): the cr.LK, then LK again for the cr.MK; the heavies from that frame too.`}
          {' '}Ryu answers from his free frame: a guard, a jump back, the jab mash, the throw mash or a Shoryuken. Push block
          needs a block to start from, so it isn't one of his answers here.</p>
        : jumped ? <p>Magneto answers the jump from his free frame: a standing guard (a jump-in attack is an overhead), an
          s.HP or a cr.HP at Ryu coming down, a cr.LK active as he lands, or →+HP as he lands. Ryu's j.HK comes on the way
          down; the chicken guard holds ← from his first frame off the ground, guarding whatever reaches him in the air,
          then goes for a Shoryuken as he lands.</p>
        : <p>Magneto's attacks {['meaty', 'slp'].includes(S.a)
          ? 'are chained into the light (a light chains into a medium, the same button again, or a heavy, on hit or block; a medium or heavy chains into nothing)'
          : `start on his first frame on the ground, ${S.a === 'tjx' ? 16 : 14} (after the front tri-jump he is free in the air on 12, where a button is an air normal); a medium only comes from a chain, so those are a light and the medium chained to it`}.</p>}
        {S.call && <p>Ryu called Captain Commando as he got up: he lands between them on frame 23. An assist can't guard, so
          Magneto's last options go after him instead.</p>}
        <p>A cell is Magneto's (red) or Ryu's (green) when he hits or throws first. With nothing landing it is neutral
          (amber): after blocks it names who is free first, by how many frames (even: the same frame); with no contact at
          all it is plain neutral.{S.call && (hit || cancel) && <> A happy birthday (black) is Magneto's too: his snapback, on its own or
          at the end of a chain, hits both Ryu and Captain Commando, who can't guard as an assist and takes the damage for
          free. Another move that hits both (a cr.HP, the Shockwave) keeps the cell's own colour, and its text says
          Captain was hit too.</>}</p>
      </Info></p>
    {V && <div className={'verdict ' + V.side}>{V.text}</div>}
    {S.call && (hit || cancel) && <div className="legend"><span className="M">Magneto hits</span>{mags.some(m => ryus.some(r => S.cells[m]?.[r]?.hb)) && <span className="H">happy birthday: the snapback hits Ryu and Captain Commando</span>}
      <span className="R">Ryu hits</span><span className="N">neutral</span></div>}
    <div className="ov-body">
      <div className="ov-table">
        <table className="mx sub2">
          <thead><tr><th>Ryu ↓ / Magneto →</th>{mags.map(m => <th key={m} title={`${D.mag[m].height}${D.mag[m].strength ? ', ' + D.mag[m].strength : ''}`}>{mag2Name(D, st, m)}</th>)}
            {na.map(([k, u]) => <th key={k} className="bad" title={`Not possible here: ${u.why}.`}>{u.name}</th>)}</tr></thead>
          <tbody>{ryus.map(r => <tr key={r}><th>{D.ryu[r]}</th>{mags.map(m => {
            const c = S.cells[m]?.[r];
            if (!c) return <td key={m} className="na">·</td>;
            const on = pick && pick[0] === m && pick[1] === r, nx = third?.(m, r);
            return <td key={m} className={c.side + (on ? ' sel' : '') + (nx ? ' two' : '')} role="button" tabIndex={0} onClick={() => setPick([m, r])}
              onKeyDown={e => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); setPick([m, r]); } }}
              title={sentence(c, mag2Name(D, st, m), D.ryu[r], !!S.call) + (nx ? ' Not neutral yet: a third step follows (3).' : '')}>{short(c)}
              {nx && onThird && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the third step: ${D.ryu[r]} against ${mag2Name(D, st, m)}`}
                title="Open the third step" onClick={e => { e.stopPropagation(); setPick([m, r]); onThird(m, r); }}>3</button>}</td>;
          })}{na.map(([k, u]) => <td key={k} className="na" title={`${u.name}: not possible here. ${u.why}.`}>n/a</td>)}</tr>)}</tbody>
        </table>
        <p className="pick2">{sel && pick
          ? <><b>{D.ryu[pick[1]]}</b> against <b>{mag2Name(D, st, pick[0])}</b>: {sentence(sel, mag2Name(D, st, pick[0]), D.ryu[pick[1]], !!S.call)}</>
          : <span className="sub">Pick a cell to read it and play it beside.</span>}</p>
      </div>
      <div className="ov-text">
        {G && !G.mag_dominant.length && <ul className="why">{ryus.map(r => {
          const beats = mags.filter(m => S.cells[m]?.[r]?.score > 0), loses = mags.filter(m => S.cells[m]?.[r]?.score < 0);
          return <li key={r}><b>{D.ryu[r]}</b>: {beats.length ? <>loses to {list(beats.map(m => mag2Name(D, st, m)))}</> : 'loses to nothing'}{loses.length ? <>; beats {list(loses.map(m => mag2Name(D, st, m)))}</> : ''}.</li>;
        })}</ul>}
        {G && !G.mag_dominant.length && !G.ryu_dominant.length && !G.ryu_safe.length && <p className="sub">Best mixes (each side's mix that the other can't exploit): Magneto {names(G.mag, k => mag2Name(D, st, k))}; Ryu {names(G.ryu, k => D.ryu[k])}.</p>}
      </div>
    </div>
    </>}
  </div>;
}

/** a picked sub-cell's scene for the explorer's player, or null without the sprites */
export function secondSceneOf(D: SecondData, st: string, m: string, r: string, L: Loaded | null, d0?: string, tr = false, S1?: (Scene & { free: number }) | null) {
  return L && Object.keys(L.chars).length >= 2 && D.states[st]?.cells[m]?.[r] ? secondScene(D, st, m, r, L, d0, tr, S1) : null;
}
