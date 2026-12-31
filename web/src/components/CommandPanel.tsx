/* The build command of a selection: the Generate command button, the panel it opens in the
   sticky bar, and the Custom Combo tip before copying. The patches page and Mod Builder share
   it, so both build the game the same way. */
import { useMemo, useState } from 'react';
import type { Ctx } from '../ctx';
import { RUNNERS, SKEY, clone, command, groundAll, groundTip, store, type Runner, type Sel } from '../model';
import { ComboTipDialog } from './Dialogs';

export function useCommand(s: Sel, act: Ctx['act']) {
  const [open, setOpen] = useState(false);
  const [runner, setRunner] = useState<Runner>(() => { const r = store.get(SKEY.runner); return r === 'py' ? 'py' : 'exe'; });
  const [copyNote, setCopyNote] = useState('Copy');
  const [tipOpen, setTipOpen] = useState(false);
  const cmd = useMemo(() => command(s, runner), [s, runner]);

  /* the copy button: with Custom Combo checked, first suggest ground combos for everyone */
  const copy = () => groundTip(s) ? setTipOpen(true) : copyText(cmd);
  const tipChoice = (addGround: boolean) => {
    setTipOpen(false);
    if (!addGround) { copyText(cmd); return; }
    act(groundAll);
    const d = clone(s);
    groundAll(d);
    copyText(command(d, runner));
  };
  const copyText = async (text: string) => {
    try { await navigator.clipboard.writeText(text); setCopyNote('Copied'); }
    catch {
      const el = document.getElementById('cmd');
      if (el) { const r = document.createRange(); r.selectNodeContents(el); const g = getSelection()!; g.removeAllRanges(); g.addRange(r); }
      setCopyNote('Selected, press Ctrl+C');
    }
    setTimeout(() => setCopyNote('Copy'), 1800);
  };

  return {
    button: <button type="button" className="btn" id="genbtn" aria-controls="cmdpanel" aria-expanded={open} onClick={() => setOpen(true)}>Generate command</button>,
    panel: <div className="cmdpanel" id="cmdpanel" hidden={!open}>
      <div className="runner" role="radiogroup" aria-label="Run with"><span>Run with:</span>
        {(Object.keys(RUNNERS) as Runner[]).map(r => <label key={r}>
          <input type="radio" name="runner" value={r} checked={runner === r} onChange={() => { setRunner(r); store.set(SKEY.runner, r); }} />
          <span>{r === 'exe' ? <>Patcher program (<code>mvc2-nap</code>)</> : <>Python (<code>tools/mvc2.py</code>)</>}</span>
        </label>)}
        <button type="button" className="iconbtn" aria-controls="cmdpanel" title="Hide the command" aria-label="Hide the command"
          onClick={() => { setOpen(false); document.getElementById('genbtn')?.focus(); }}>&times;</button>
      </div>
      <div className="cmdrow"><code id="cmd">{cmd}</code><button type="button" className="btn" id="copybtn" onClick={copy}>{copyNote}</button></div>
      <p className="cmdhint">{runner === 'exe'
        ? <>Double-click <code>mvc2-nap.exe</code>, locate your disc, paste this into its window and press PATCH!. It also runs in a terminal in the patcher's folder.</>
        : <>Run this in a terminal in the repository folder.</>}</p>
    </div>,
    tip: <ComboTipDialog open={tipOpen} onChoose={tipChoice} onClose={() => setTipOpen(false)} />,
  };
}
