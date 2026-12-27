/* The wake-up explorer's pickers, who sets up and who wakes up, and the characters' sprites for its
   scenes. Magneto against Ryu is the explorer itself (Explorer.tsx); OwnExplorer.tsx draws the others. */
import { inflate, loadChar, loadShared } from '../moves/model';
import type { Cast } from './pairscene';
import { PLAYABLE, nameOf } from './allchars';

export const MAGNETO_ID = 0x2C, RYU_ID = 0x00;
/** the attackers whose scenes are drawn: Magneto, Sentinel, Cable, Iron Man and Storm, every scene of theirs checked
 *  against every defender (box contacts, places, frames). pairScene takes any attacker; the
 *  others are added here once their scenes have been checked */
export const SCENE_ATTACKERS = new Set([MAGNETO_ID, 0x34, 0x17, 0x33, 0x2A]);
/** the attackers the picker offers: those whose scenes are drawn */
export const PICK_ATTACKERS = [...SCENE_ATTACKERS];
const LEADS = new Intl.ListFormat('en', { type: 'conjunction' }).format(PICK_ATTACKERS.map(nameOf));
const BY_NAME = [...PLAYABLE].sort((a, b) => nameOf(a).localeCompare(nameOf(b)));

/** the two pickers: the attacker from PICK_ATTACKERS, the defender anyone. A cell's details say
 *  whether it was tested or is theory; the lists carry no mark */
export function CharPick({ att, def, set }: { att: number; def: number; set: (a: number, d: number) => void }) {
  const sel = (v: number, ids: number[], on: (x: number) => void, label: string) =>
    <label className="pick">{label}
      <select value={v} onChange={e => on(+e.target.value)}>
        {ids.map(i => <option key={i} value={i}>{nameOf(i)}</option>)}
      </select></label>;
  const reset = att !== MAGNETO_ID || def !== RYU_ID, swaps = PICK_ATTACKERS.includes(def);
  return <div className="ex-pairs">
    {sel(att, PICK_ATTACKERS.slice().sort((a, b) => nameOf(a).localeCompare(nameOf(b))), a => set(a, def), 'Sets up')}
    <button type="button" className="swap" disabled={!swaps} onClick={() => set(def, att)}
      title={swaps ? 'Swap the two characters' : `Only ${LEADS} can set up so far`} aria-label="Swap the two characters">⇄</button>
    {sel(def, BY_NAME, d => set(att, d), 'Wakes up')}
    {reset && <button type="button" className="swap" onClick={() => set(MAGNETO_ID, RYU_ID)}>Magneto against Ryu</button>}
    <span className="exptag" title={`Other pairs are early. ${LEADS} can set up so far`}>Alpha</span>
  </div>;
}

/** a character's sprites for the Duel canvas (docs/sprites/PLxx.js, made from the user's own disc) */
const casts = new Map<number, Promise<Cast | null>>();
export function castOf(id: number): Promise<Cast | null> {
  if (!casts.has(id)) casts.set(id, (async () => {
    await loadShared();
    const C = await loadChar(id).catch(() => null);
    return C ? { C, pix: await inflate(C.pixels) } : null;
  })().catch(() => null));
  return casts.get(id)!;
}
