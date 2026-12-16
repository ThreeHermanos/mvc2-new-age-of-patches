/* Where a cell's first decision gives way to its second: the frame its second step starts.

   The step the explorer opens from a cell (Explorer.tsx stOf and nOf): a measured second step
   (wakeup2.json, SecondStep.tsx secondState, or hitState after a hit), else a new one from the
   third-step data (wakeup3.json, ThirdStep.tsx mainNext). Its start is the first side free
   (ThirdStep.tsx startOf; for a measured step, the first of Magneto's choices pressed before that: SecondStep.tsx stepStart): the frame both choose again. A first-level scene ends there (engine.ts
   sceneOf), so it never plays what the second step decides, with one exception: a cell whose
   verdict is the Corridor hitting Magneto (punished unless he cancels) plays on to that hit
   (engine.ts showsVerdict). Its second step still starts here. */
import { hitState, secondState, stepStart, type SecondData } from './SecondStep';
import { mainNext, startOf, type ThirdData } from './ThirdStep';

/** the cell's second-decision frame (explorer frames: 1 is Ryu's first free frame), or null where
 *  it has no second step (or the data isn't loaded) */
export function decisionAt(D2: SecondData | null | undefined, T3: ThirdData | null | undefined, a: string, d: string, tr: boolean, call: boolean): number | null {
  if (D2) {
    const s0 = secondState(a, d, call), st = s0 && D2.states[s0] ? s0 : hitState(D2, a, d, call, tr);
    const S = st ? D2.states[st] : undefined;
    if (S?.free) return stepStart(S);
  }
  const b = T3 ? mainNext(T3, a, d, tr, call) : null;
  return b && T3 ? startOf(T3.bases[b]) : null;
}
