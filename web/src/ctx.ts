/* What every part of the page reads: the selection, how to change it, and the view. */
import { createContext, useContext } from 'react';
import type { Sel } from './model';

/** Mod Builder: what a card does there. Without it (the patches page) a card has a checkbox */
export interface ModCtx {
  /** panel: the card is offered, with a + Add button and no settings; mod: it is in the mod,
   *  with its checkbox (in the build or not), its settings and a Remove button */
  role: 'panel' | 'mod';
  has: (id: string) => boolean;
  add: (ids: string[]) => void;
  remove: (id: string) => void;
  /** a short message at the bottom of the page */
  say: (text: string) => void;
  /** open the Quick launch bar's picker (Quick Start's two teams) */
  launch: () => void;
  /** the panel's cards being dragged to the mod: their feature ids, null when it ends */
  drag: (ids: string[] | null) => void;
}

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
  mod?: ModCtx;
}

export const AppCtx = createContext<Ctx | null>(null);
export const useApp = () => {
  const c = useContext(AppCtx);
  if (!c) throw new Error('useApp outside the app');
  return c;
};
