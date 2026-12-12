/* What every part of the page reads: the selection, how to change it, and the view. */
import { createContext, useContext } from 'react';
import type { Sel } from './model';

export interface Ctx {
  s: Sel;
  /** change the selection: fn gets a copy to change in place */
  act: (fn: (d: Sel) => void) => void;
  /** "Selected only": hide every feature, character and option that isn't checked */
  only: boolean;
  /** open a Marvelous Mayhem feature's Details dialog */
  showDetails: (id: string) => void;
  /** open the Basics dialog (the facts many cards lean on) */
  showBasics: () => void;
}

export const AppCtx = createContext<Ctx | null>(null);
export const useApp = () => {
  const c = useContext(AppCtx);
  if (!c) throw new Error('useApp outside the app');
  return c;
};
