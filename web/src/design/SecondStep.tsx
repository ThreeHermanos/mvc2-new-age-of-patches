/* The second step after a blocked light wake-up attack of Magneto's (meaty cr.LK, s.LP, both
   tri-jumps): what each of his next choices does against each of Ryu's, measured in Flycast
   (tests/autotest/test_wakeup2.py, collected into wakeup2.json by wakeup2_results.py), and the
   sub-game that makes: what Magneto can count on with his best mix whatever Ryu does. A light
   that hits decides its cell (the chain combos), so only a blocked light has a second step.
   The explorer's cell shows the sub-game's verdict (subVerdict); picking it opens the
   sub-matrix over the main matrix (SecondOverlay). */
import { useEffect, useRef, useState } from 'react';
import { KIND, lines, WHY_DOUBLE, type Kind } from './best';
import { ANSWER, averageLabel, kindLabel, LABEL, stepLabel } from './labels';
import { CONFIRMS } from './engine';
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
  ryu?: { f: number; n: number; k: 'hit' | 'air' | 'rec' | 'down' | 'getup' | 'jump' | 'free'; y0: number; y1: number; py: number; pf: number; x0: number; x1: number; ys?: number[]; xs?: number[] }[];
  /** a happy birthday (side H): Magneto's snapback, on its own or ending a chain, hits both Ryu and
   *  Captain Commando, Ryu still in hit stun (wakeup_hit_results.py extra); or (by 'psy') Psylocke's
   *  call and Magneto's chain hit both, and Magneto is free while Ryu is still in its hit stun, close
   *  enough to go on into a combo on both (wakeup2_results.py psy_birthday). at: the hit on Captain,
   *  ryu_hit: the hit on Ryu, cap_damage: Captain's damage, free: Magneto's free frame */
  hb?: { at: number; ryu_hit: number; cap_damage: number; by?: 'psy' | 'snap'; free?: number; cap_dx?: number; /** how he launches the assist over and over after a double snapback (false: nothing does; none: not tested) */ fu?: string | false };
  /** a recorded combo's: whether he can go on from it, and the snapback's route (OwnSecond.tsx Cell2) */
  conf?: boolean; snap?: string;
  /** Captain Commando hit by Magneto's side in the cell: his damage in all, and the first hit's frame */
  cap_damage?: number; cap_at?: number;
  /** Magneto's measured states from the first contact, as runs (wakeup_hit_results.py mag_runs):
   *  act (20 normal, 21 special, 29 hyper or snapback), atk (ATCK_NO), places in dots */
  mag?: { f: number; n: number; act: number; atk: number | null; x0: number; x1: number; y0: number; y1: number; ys?: number[] }[];
  /* (ys: a run's heights frame by frame, in dots, where a straight line from y0 to y1 is off them: wakeup_hit_results.py keep_ys) */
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
  /** a hit confirm's: its first step is the combo itself, and this the follow-ups it has (ryusecond.ts) */
  confirm?: boolean;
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
/** a follow-up's name as short as a matrix cell takes it: BnB (bread and butter) for a light → medium
 *  chain with Psylocke's assist (A1) and what follows it, BnB slam for one that goes on into the air combo and the slam, BnB snap for a light → medium chain into the
 *  snapback, with or without her (the buttons are the second step's); TJ for the tri-jump, → for what
 *  it goes on into */
export const abbr = (name: string) => /air combo into the slam$/.test(name) ? (/^Psylocke/.test(name) ? 'BnB slam' : 'cr.HP slam') : /^(Psylocke \(A1\), )?(cr\.LK → cr\.MK|cr\.MK chained|cr\.LP → cr\.MP|cr\.MP chained).*snapback/.test(name) ? 'BnB snap'
  : /^Psylocke \(A1\), |^cr\.LK → cr\.MK → assist/.test(name) ? 'BnB' : name
  .replace(/^snapback( from|,).*$/, 'snapback').replace(/^super jump, air combo into the slam$/, 'air slam')
  .replace(/, super jump j\.(\w+)/, ' → sj.$1').replace(/, (cancelled into the )?snapback/, ' → snap')
  .replace(/^(wait, )?dash cr\.LK as Ryu lands$/, 'dash cr.LK')
  .replace(/^(cr\.LK|cr\.LP|s\.LP|s\.LK), (LK|LP) again: chains to (\S+?),?( .*)?$/, '$1 → $3')
  .replace(/^(front |cross-up )?tri-jump.*?( again)?$/, (_m, k: string | undefined) => k === 'cross-up ' ? 'TJ cross' : 'TJ')
  .replace(/^cancel into (the )?/, '→ ').replace(/Magnetic Shockwave/, 'Shockwave').replace(/ launcher/, '')
  .replace(/ as soon as free$/, '').replace(/^walk-in throw$/, 'throw').replace(/, long reach \(walks in\)$/, '')
  .replace(/^dash in, cr\.LK, LK again$/, 'dash cr.LK → cr.MK').replace(/^dash in, /, 'dash ')
  .replace(/^from the air: .*j\.HP.*$/, 'j.HP').replace(/ from where he lands.*$/, '')
  .replace(/ chained/, '').replace(/,$/, '').replace(/ \(A1\)| \(↓↘→ \+ A1\)/g, '')
  .replace(/^cr\.LK → cr\.MK on Captain$/, 'cr.MK on assist').replace(/ on Captain$/, ' on assist').replace(/^→ Flight$/, 'Flight')
  .replace(/^(throw|tick throw|shimmy|snapback|no cancel)$/, s => s[0].toUpperCase() + s.slice(1));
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
  // the throw attempt's → guards the cross-up as well: the same block, its HP mash then one of Ryu's second choices
  tjx: { xg: 'tjx_blk', fj: 'tjx_blk', cfj: 'tjx_blk', tech: 'tjx_blk' },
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
  // after a hit (not a hit confirm's: it ends the scenario, engine.ts CONFIRMS); or a block that the Corridor punishes, where the step is Magneto's cancel (test_wakeup_cancel.py)
  return Object.keys(D.states).find(st => st.endsWith('+call') === call && ((D.states[st].kind === 'hit' && (!CONFIRMS.has(a) || !!D.states[st].confirm)) || D.states[st].kind === 'cancel') && D.states[st].a === a
    && Array.isArray(D.states[st].covers) && D.states[st].covers!.includes(key)) ?? null;
};

const fmt = (n: number) => (n > 0 ? '+' : '') + n;
const pct = (p: number) => `${Math.round(p * 100)}%`;
const list = (xs: string[]) => xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`;

/** label: what the cell says (labels.ts); text: the detail pane's */
export type SubVerdict = { side: 'M' | 'R' | 'N' | 'H'; label: string; text: string };

/** a rise of this many dots is a launch */
const LAUNCH = 36;
/** the kind of a cell Magneto lands (best.ts): a snapback by whom it catches; a confirm where a hit launches Ryu, or Magneto is free with Ryu still
 *  hit and off the floor */
export function kindOf(name: string, c: Cell): Kind | undefined {
  if (c.side !== 'M' && c.side !== 'H') return undefined;
  if (c.hb?.by === 'snap') return c.hb.fu ? 'double' : 'doubleNo';
  if (c.k === 'hitR' && c.combo && (c.snap || /snapback/.test(name))) return 'snap';
  if (c.hb?.by === 'psy') return 'confirm';
  if (!c.combo) return 'hit';
  if (c.conf != null) return c.conf ? 'confirm' : 'hit';
  const f = c.free?.magneto;
  return c.ryu?.some(q => q.k === 'air' && (q.py - q.y0 > LAUNCH && q.pf > (c.at ?? 0) || f != null && f >= q.f && f < q.f + q.n) || q.k === 'hit' && f != null && f >= q.f && f < q.f + q.n) ? 'confirm' : 'hit';
}
/** after a hit: Magneto's follow-ups, each at its worst over Ryu's answers, the best first (best.ts) */
export const hitLines = (D: SecondData, st: string) => { const { mags, ryus } = stepAxes(D, st); return lines(D.states[st].cells, mags, ryus, (m, _r, c) => ({ side: c.side, kind: kindOf(mag2Name(D, st, m), c) })); };

/** a state's follow-ups and answers, in the matrix's order */
export function stepAxes(D: SecondData, st: string) {
  const S = D.states[st];
  const mags = S.mags ?? Object.keys(D.mag).filter(m => S.cells[m]);
  return { mags, ryus: S.ryus ?? Object.keys(D.ryu).filter(r => mags.some(m => S.cells[m]?.[r])) };
}

/** the sub-game's result, for the parent cell (head, tail) and in words (text) */
export function subVerdict(D: SecondData, st: string): SubVerdict | null {
  const G = D.states[st]?.game;
  if (!G) return null;
  if (D.states[st].kind === 'hit') {
    // after a hit Ryu's answer matters only where Magneto drops the combo: the step is its best
    // follow-up at its worst
    const L = hitLines(D, st)[0];
    if (!L) return null;
    const name = mag2Name(D, st, L.m), kind = KIND[L.out.kind ?? 'hit'];
    return { side: L.c.side, label: L.combos ? kindLabel(L.out.kind) : cellText(D, st, L.m, L.c),
      text: L.combos ? `Best: ${name}, a ${kind}.` : `Best: ${name}, ${cellText(D, st, L.m, L.c).toLowerCase()}: no combo.` };
  }
  if (G.mag_dominant.length) return { side: 'M', label: LABEL.all,
    text: `Magneto wins outright: ${list(G.mag_dominant.map(m => mag2Name(D, st, m)))} each beat every answer.` };
  if (G.ryu_dominant.length) return { side: 'R', label: LABEL.all,
    text: `Ryu wins outright: ${list(G.ryu_dominant.map(r => D.ryu[r]))} beats every follow-up.` };
  // a cancel step whose best is to get away: the cancel lands nothing, and nothing lands on him
  const away = D.states[st].kind === 'cancel' && Math.abs(G.value) < 0.05 ? Object.keys(G.mag).filter(m => G.mag[m] > 0.5)[0] : undefined;
  if (away) return { side: 'N', label: LABEL.escapes,
    text: `Neutral: ${mag2Name(D, st, away)} gets Magneto away from the Corridor whatever Ryu does, and nothing lands on either side; without it the Corridor hits him.` };
  if (G.ryu_safe.length) return { side: 'N', label: LABEL.neutral,
    text: `Neutral: against ${list(G.ryu_safe.map(r => D.ryu[r]))} nothing of Magneto's lands.` };
  const side = G.value > 0.05 ? 'M' : G.value < -0.05 ? 'R' : 'N';
  return { side, label: averageLabel(Math.round(G.value * 100)),
    text: `A guess: Magneto's best mix wins ${fmt(Math.round(G.value * 100))} in 100 on balance.` };
}

/** Magneto hit by Captain Commando's Corridor, not by Ryu */
const byCorridor = corridorHits;

/** a cell's own words in the matrix */
const cellText = (D: SecondData, st: string, m: string, c: Cell) => stepLabel(c, kindOf(mag2Name(D, st, m), c), byCorridor(c));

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
  const capToo = !c.hb && c.k !== 'hitC' && c.cap_damage ? ` Captain Commando is hit too.` : '';
  return cellSentence(c, mag, ryu, call) + capToo + capNote(c, call);
}

function cellSentence(c: Cell, mag: string, ryu: string, call: boolean) {
  const at = c.at != null ? ` on frame ${c.at}` : '';
  const after = c.adv == null ? '' : c.adv === 0 ? ' Afterwards both are free on the same frame.'
    : ` Afterwards ${c.adv > 0 ? 'Magneto' : 'Ryu'} is free first, by ${Math.abs(c.adv)}.`;
  if (c.hb?.by === 'psy') return `Psylocke's blade and the chain hit both Ryu (frame ${c.hb.ryu_hit}) and Captain Commando (frame ${c.hb.at}), and Magneto is free on ${c.hb.free} with Ryu still in hit stun: close to both, free to go on into a combo on both.${after}`;
  if (c.hb) return `Double snapback: ${/snapback/.test(mag) && !/^snapback/.test(mag) ? `Magneto's ${mag}: the snapback` : 'Magneto\'s snapback'} hits both Ryu (frame ${c.hb.ryu_hit}) and Captain Commando (frame ${c.hb.at}), Ryu still in hit stun.${c.hb.fu ? ` After it he launches Captain Commando over and over: ${c.hb.fu}.` : c.hb.fu === false ? ' He can\'t relaunch Captain Commando after it, who leaves the stage.' : ' Relaunching the assist after it isn\'t tested.'}${after}`;
  if (byCorridor(c)) return `Captain Commando's Corridor hits Magneto${at}.${after}`;
  if (call && c.k === 'mblocked' && c.cap?.fate === 'block') return `Nothing lands on either side: Magneto blocks Captain Commando's Corridor on frame ${c.cap.at}.${after}`;
  switch (c.k) {
    case 'hitR': return `Magneto's ${mag} hits${at}${c.combo ? ', before Ryu was free again: a combo' : ''}.${after}`;
    case 'thrR': return `Magneto throws Ryu${at}.`;
    case 'hitM': return `Ryu's ${ryu} hits Magneto${at}.${after}`;
    case 'thrM': return `Ryu throws Magneto${at}.`;
    case 'tech': return `A throw is broken${at}: both are knocked apart.`;
    case 'blocked': return `Ryu blocks${c.blocks?.length ? ` (frame ${c.blocks.join(', ')})` : ''} and nothing else lands.${after}`;
    case 'mblocked': return `Magneto blocks Ryu's ${ryu} and nothing lands.${after}`;
    case 'hitC': return `Magneto's ${mag} hits Captain Commando${at}, who can't guard as an assist${c.dmg.ryu ? ', and Ryu too' : ''}.${after}`;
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
        recovery: without a cancel he is hit. So at the block he chooses: cancel the {LIGHT[S.a]} into{mags.includes('em') ? ' the EM Disruptor (a special),' : ''}{mags.includes('shock') ? ' the Magnetic Shockwave (a hyper, one bar),' : ''} Flight (a special), or no cancel. The game lets a
        special or a hyper cancel any frame of his normals, blocked, hit or whiffed (none of them sets the no-cancel
        flag, 0x20). Ryu answers from his free frame. Every cell is measured in Flycast.</>
      : hit
      ? <>Magneto's follow-ups, best first.</>
      : jumped
      ? <>The low passed under the jump, so nothing touched: Magneto is free on frame {S.free.magneto} and Ryu lands on {S.free.ryu}.
        Both choose again while Ryu is in the air. Every cell is measured in Flycast.</>
      : <>Both choose again once the light is blocked. Without a second attack Ryu is free on frame {S.free.ryu} and
        Magneto on {S.free.magneto}. Every cell is measured in Flycast.</>}
      {S.call && !hit && <> Captain Commando lands on frame 23 and looks at Ryu only then: if Ryu is hit or thrown on that frame he
        leaves without attacking; otherwise his Corridor starts, reaches Magneto on 37, and plays out whatever happens to Ryu after.</>}
      <Info title="How the second step is played">
        {cancel ? <p>The cancel's motion is entered during the {LIGHT[S.a]} and its button pressed in the block's hit stop,
          when the game reads it; the special or hyper starts as the hit stop ends.{mags.includes('em') ? ' The EM Disruptor is ←↙↓↘→ + LP.' : ''}{mags.includes('shock') ? ' The Magnetic Shockwave is ↓↘→ + LP+HP (one bar).' : ''} Flight is ↓↙← + LK+HK, then up, away from the Corridor's line. A Variable
          Counter (←↙↓ + assist) needs Magneto in guard stun, which his own move's recovery is not, so it has no column
          here. Ryu answers from his free frame: a guard, a jump back, the jab mash, the throw mash or a heavy fireball.</p>
        : hit ? <><p>The {S.a === 'tjx' ? 'cross-up j.HK' : LIGHT[S.a]} hit Ryu on frame {S.contact}: he is hit until frame {S.free.ryu - 1} and
          Magneto is free on {S.free.magneto}{S.mland && S.mland > S.free.magneto ? `, on the ground on ${S.mland}` : ''}. A follow-up that hits
          inside the hit stun is a combo, whatever Ryu chose. {S.a === 'psy' || S.a === 'dashpsy' ? 'Psylocke is still out from the setup, so A1 calls nothing until she has gone.' : 'Psylocke is always there to call (A1).'} Every cell is measured in Flycast.</p>
          {S.call && <p>Captain Commando lands on frame 23 and looks at Ryu only then: if Ryu is hit or thrown on that frame he
          leaves without attacking; otherwise his Corridor starts, reaches Magneto on 37, and plays out whatever happens to Ryu after.</p>}
          <p>Magneto's follow-ups: the same tri-jump again, the shimmy, Psylocke's call (A1) with the light → medium
          chain, the cr.HP launcher and the cr.HK. After her blade or the launcher, a super jump follows Ryu up into an air combo that ends in the slam. MvC2 has no medium button: a medium is the light pressed again in a chain.
          {CHAIN_LK.has(S.a) ? ' After his own cr.LK, LK again is the cr.MK, and the heavies chain into the cr.LK too.'
            : CHAIN_H.has(S.a) ? ' The heavies chain into his s.LP; LK starts no chain from it, so the call comes with a cr.LK from his free frame, then LK again for the cr.MK.'
            : ` He starts on his first frame on the ground (${S.mland ?? S.free.magneto}): the cr.LK, then LK again for the cr.MK; the heavies from that frame too.`}
          {' '}The shimmy walks back while Ryu can't act, then crouch-guards from his free frame: it never attacks. Ryu answers
          from his free frame: a guard, a jump back, the jab mash, the throw mash or a heavy fireball; push block needs a block to
          start from, so it isn't one of his answers here. Each follow-up is listed at its worst over Ryu's answers: a
          combo lands whatever he does. {WHY_DOUBLE}{na.length ? ` Not possible here: ${list(na.map(([, u]) => `${u.name} (${u.why})`))}.` : ''}</p></>
        : jumped ? <p>Magneto answers the jump from his free frame: a standing guard (a jump-in attack is an overhead), an
          s.HP or a cr.HP at Ryu coming down, a cr.LK active as he lands, or →+HP as he lands. Ryu's j.HK comes on the way
          down; the chicken guard holds ← from his first frame off the ground, guarding whatever reaches him in the air,
          then goes for a Shoryuken as he lands.</p>
        : <p>Magneto's attacks {['meaty', 'slp'].includes(S.a)
          ? 'are chained into the light (a light chains into a medium, the same button again, or a heavy, on hit or block; a medium or heavy chains into nothing)'
          : `start on his first frame on the ground, ${S.a === 'tjx' ? 16 : 14} (after the front tri-jump he is free in the air on 12, where a button is an air normal); a medium only comes from a chain, so those are a light and the medium chained to it`}.</p>}
        {S.call && <p>Ryu called Captain Commando as he got up: he lands between them on frame 23. An assist can't guard, so
          Magneto's last options go after him instead.</p>}
        <p><a href="#about-steps">How a step is read: the cell colours and the neutral rule</a> (About).</p>
      </Info></p>
    {V && <div className={'verdict ' + V.side}>{V.text}</div>}
    {S.call && (hit || cancel) && <div className="legend"><span className="M">Magneto hits</span>{mags.some(m => ryus.some(r => S.cells[m]?.[r]?.hb)) && <span className="H">double snapback: it catches Ryu and Captain Commando both</span>}
      <span className="R">Ryu hits</span><span className="N">neutral</span></div>}
    <div className="ov-body">
      <div className="ov-table">
        {hit ? <table className="mx sub2 hitlist">
          <thead><tr><th>Magneto's follow-up</th><th>Result</th></tr></thead>
          <tbody>{hitLines(D, st).map(L => {
            const on = pick && pick[0] === L.m && pick[1] === L.r, nx = third?.(L.m, L.r), name = mag2Name(D, st, L.m);
            const say = sentence(L.c, name, D.ryu[L.r], !!S.call) + (nx ? ' Not neutral yet: a third step follows (3).' : '');
            return <tr key={L.m}><th title={name}>{abbr(name)}</th>
              <td className={L.c.side + (on ? ' sel' : '') + (nx ? ' two' : '')} role="button" tabIndex={0} onClick={() => setPick([L.m, L.r])}
                onKeyDown={e => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); setPick([L.m, L.r]); } }}
                title={say}>{L.combos ? kindLabel(L.out.kind) : cellText(D, st, L.m, L.c)}
                {nx && onThird && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the third step: ${D.ryu[L.r]} against ${name}`}
                  title="Open the third step" onClick={e => { e.stopPropagation(); setPick([L.m, L.r]); onThird(L.m, L.r); }}>3</button>}</td></tr>;
          })}</tbody>
        </table> : <table className="mx sub2">
          <thead><tr><th>Ryu ↓ / Magneto →</th>{mags.map(m => <th key={m} title={`${mag2Name(D, st, m)}: ${D.mag[m].height}${D.mag[m].strength ? ', ' + D.mag[m].strength : ''}`}>{abbr(mag2Name(D, st, m))}</th>)}
            {na.map(([k, u]) => <th key={k} className="bad" title={`Not possible here: ${u.why}.`}>{u.name}</th>)}</tr></thead>
          <tbody>{ryus.map(r => <tr key={r}><th title={D.ryu[r]}>{ANSWER[r] ?? D.ryu[r]}</th>{mags.map(m => {
            const c = S.cells[m]?.[r];
            if (!c) return <td key={m} className="na">·</td>;
            const on = pick && pick[0] === m && pick[1] === r, nx = third?.(m, r);
            return <td key={m} className={c.side + (on ? ' sel' : '') + (nx ? ' two' : '')} role="button" tabIndex={0} onClick={() => setPick([m, r])}
              onKeyDown={e => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); setPick([m, r]); } }}
              title={sentence(c, mag2Name(D, st, m), D.ryu[r], !!S.call) + (nx ? ' Not neutral yet: a third step follows (3).' : '')}>{cellText(D, st, m, c)}
              {nx && onThird && <button type="button" className="two-btn" aria-haspopup="dialog" aria-label={`Open the third step: ${D.ryu[r]} against ${mag2Name(D, st, m)}`}
                title="Open the third step" onClick={e => { e.stopPropagation(); setPick([m, r]); onThird(m, r); }}>3</button>}</td>;
          })}{na.map(([k, u]) => <td key={k} className="na" title={`${u.name}: not possible here. ${u.why}.`}>n/a</td>)}</tr>)}</tbody>
        </table>}
        <p className="pick2">{sel && pick
          ? <><b>{D.ryu[pick[1]]}</b> against <b>{mag2Name(D, st, pick[0])}</b>: {sentence(sel, mag2Name(D, st, pick[0]), D.ryu[pick[1]], !!S.call)}</>
          : <span className="sub">Pick a cell to read it and play it beside.</span>}</p>
      </div>
      <div className="ov-text">
        {G && !hit && !G.mag_dominant.length && <ul className="why">{ryus.map(r => {
          const beats = mags.filter(m => S.cells[m]?.[r]?.score > 0), loses = mags.filter(m => S.cells[m]?.[r]?.score < 0);
          return <li key={r}><b>{D.ryu[r]}</b>: {beats.length ? <>loses to {list(beats.map(m => mag2Name(D, st, m)))}</> : 'loses to nothing'}{loses.length ? <>; beats {list(loses.map(m => mag2Name(D, st, m)))}</> : ''}.</li>;
        })}</ul>}
        {G && !hit && !G.mag_dominant.length && !G.ryu_dominant.length && !G.ryu_safe.length && <p className="sub">Best mixes (each side's mix that the other can't exploit): Magneto {names(G.mag, k => mag2Name(D, st, k))}; Ryu {names(G.ryu, k => D.ryu[k])}.</p>}
      </div>
    </div>
    </>}
  </div>;
}

/** a picked sub-cell's scene for the explorer's player, or null without the sprites */
export function secondSceneOf(D: SecondData, st: string, m: string, r: string, L: Loaded | null, d0?: string, tr = false, S1?: (Scene & { free: number }) | null) {
  return L && Object.keys(L.chars).length >= 2 && D.states[st]?.cells[m]?.[r] ? secondScene(D, st, m, r, L, d0, tr, S1) : null;
}
