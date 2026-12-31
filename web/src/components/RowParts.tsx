/* The other settings a card can have: a generated feature's editor (custom stamina), a
   row's version (radio buttons), a row's number setting, a row's on/off options and two teams
   of three (Quick Start). */
import { useState } from 'react';
import { BYID, G, O, S, T, TM, V } from '../data';
import { useApp } from '../ctx';
import { add, changed, fromSel, oInv, oOn, pickedChars, teamFromPick, teamFull, teamSwap } from '../model';

/** a whole-number box: what is typed is kept while it is in range; leaving the box shows
 *  the kept value again */
function NumBox({ value, min, max, onValue, label, title }: {
  value: number; min: number; max: number; onValue: (n: number) => void; label: string; title?: string;
}) {
  const [text, setText] = useState<string | null>(null);
  return <input type="number" inputMode="numeric" min={min} max={max} step={1} aria-label={label} title={title}
    value={text ?? String(value)}
    onChange={e => {
      const t = e.target.value.trim();
      setText(e.target.value);
      if (/^\d+$/.test(t) && +t >= min && +t <= max) onValue(+t);
    }}
    onBlur={() => setText(null)} />;
}

const pct = (v: number) => (v * 100 / 32).toFixed(1) + '%';

export const genCount = (f: string, n: number) => n ? `${n} of ${G[f].chars.length} changed from the original` : 'Original values';

/** custom stamina: the damage each character takes, in 1/32 steps */
export function GenEditor({ f }: { f: string }) {
  const { s, act, only } = useApp();
  const g = G[f], vals = s.gv[f];
  const set = (fn: (c: [string, string, number], i: number) => number) =>
    act(d => { g.chars.forEach((c, i) => { d.gv[f][c[0]] = fn(c, i); }); add(d, f); fromSel(d); });
  const scale = (x: number) => set(c => Math.min(g.max, Math.max(g.min, Math.round(c[2] * x))));
  return <div className="roster">
    <div className="rhd">
      <span className="gcount">{genCount(f, changed(s, f).length)}</span>
      <span className="rset">
        <button type="button" className="link" onClick={() => set(c => c[2])}>Original</button>
        {Object.keys(g.presets).map(p => <button key={p} type="button" className="link"
          onClick={() => set((_, i) => g.presets[p][i])}>{BYID[p] ? BYID[p].name : p}</button>)}
        <button type="button" className="link" onClick={() => set(() => 32)}>All 100%</button>
        <button type="button" className="link" onClick={() => scale(0.5)}>½× damage</button>
        <button type="button" className="link" onClick={() => scale(2)}>2× damage</button>
        <button type="button" className="link" onClick={() => scale(3)}>3× damage</button>
      </span>
    </div>
    <p className="ghelp">Damage each character takes, in 1/32 steps: 32 = 100%. Allowed: {g.min} to {g.max} ({pct(g.min)} to {pct(g.max)}). Low values are close to invincible: every hit still does at least 1 point of 144.</p>
    <div className="sgrid">
      {g.chars.map(([k, n, o]) => {
        const v = vals[k];
        if (only && v === o) return null;
        return <label key={k} className={v !== o ? 'chg' : undefined}>
          <span className="nm">{n}</span>
          <NumBox value={v} min={g.min} max={g.max} label={`${n} stamina`} title={`Original: ${o} (${pct(o)})`}
            onValue={t => act(d => { d.gv[f][k] = t; add(d, f); fromSel(d); })} />
          <span className="pc">{pct(v)}</span>
        </label>;
      })}
    </div>
  </div>;
}

export const SLOT = ['Point', 'Assist 1', 'Assist 2'];
export const ASSIST: [string, string][] = [['', 'α'], [':b', 'β'], [':g', 'γ']];

/** two teams of three (Quick Start): a character and its assist type for each of the six slots;
 *  the feature goes into the build only with all six picked */
export function TeamBar({ f }: { f: string }) {
  const { s, act } = useApp();
  const t = s.team[f];
  const [drag, setDrag] = useState<number | null>(null);
  const [over, setOver] = useState<number | null>(null);
  const set = (i: number, v: string) => act(d => { d.team[f][i] = v; add(d, f); fromSel(d); });
  const fromPick = teamFromPick(f, pickedChars());
  const same = !!fromPick && fromPick.every((c, i) => t[i].replace(/:[bg]$/, '') === c);
  return <div className="rbar tbar">
    <p className="thelp">Drag a character by its handle to another slot to swap them.
      {fromPick && !same && <> <button type="button" className="link" onClick={() => act(d => { d.team[f] = [...fromPick]; add(d, f); fromSel(d); })}>Use the six from Pick characters</button></>}</p>
    {[0, 1].map(side => <div className="tside" key={side}><span>Player {side + 1}:</span><span className="tslots">
      {SLOT.map((name, j) => {
        const i = side * 3 + j, v = t[i], ch = v.replace(/:[bg]$/, ''), at = v.slice(ch.length);
        return <span key={j} className={'tslot' + (drag === i ? ' drag' : '') + (over === i && drag !== i ? ' over' : '')}
          onDragOver={e => { if (drag !== null) { e.preventDefault(); setOver(i); } }}
          onDragLeave={() => setOver(o => o === i ? null : o)}
          onDrop={e => { e.preventDefault(); const from = drag; setDrag(null); setOver(null);
            if (from !== null && from !== i) act(d => { teamSwap(d, f, from, i); fromSel(d); }); }}
>
          <span className="thandle" aria-hidden="true" title="Drag to swap" draggable
            onDragStart={e => { setDrag(i); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(i)); }}
            onDragEnd={() => { setDrag(null); setOver(null); }}>⠿</span>
          <select aria-label={`Player ${side + 1} ${name}`} value={ch} onChange={e => set(i, e.target.value ? e.target.value + at : '')}>
            <option value="">{name}…</option>
            {T[f].map(([id, n]) => <option key={id} value={id}>{n}</option>)}
          </select>
          <select aria-label={`Player ${side + 1} ${name}: assist type`} title="Assist type: alpha, beta or gamma"
            value={at} disabled={!ch} onChange={e => set(i, ch + e.target.value)}>
            {ASSIST.map(([k, n]) => <option key={k} value={k}>{n}</option>)}
          </select>
        </span>;
      })}
    </span></div>)}
    {!teamFull(s, f) && <p className="tneed">Pick all six characters: until then the command leaves this out.</p>}
  </div>;
}

/** where a team feature starts the game: Training or Versus (Quick Start) */
export function ModeBar({ f }: { f: string }) {
  const { s, act } = useApp();
  return <div className="rbar vbar" role="radiogroup" aria-label="Starts in"><span>Starts in:</span>
    {TM[f].map(([m, t]) => <label key={m}>
      <input type="radio" name={`m-${f}`} value={m} checked={s.tm[f] === m}
        onChange={() => act(d => { d.tm[f] = m; add(d, f); fromSel(d); })} /><span>{t}</span>
    </label>)}
  </div>;
}

/** versions of one feature, picked on its row */
export function VariantBar({ f }: { f: string }) {
  const { s, act } = useApp();
  return <div className="rbar vbar"><span>{V[f].name}:</span>
    {V[f].opts.map(([id, t]) => <label key={id}>
      <input type="radio" name={`v-${f}`} value={id} checked={s.vv[f] === id}
        onChange={() => act(d => { d.vv[f] = id; add(d, f); fromSel(d); })} /><span>{t}</span>
    </label>)}
  </div>;
}

/** estimated real time at turbo speed, which most people play: about S[f].fps game frames a second */
const secs = (f: string, v: number) => S[f].fps ? '~' + (v / S[f].fps!).toFixed(1).replace(/\.0$/, '') + ' s' : '';

/** a number setting of a row: presets, or Custom with a number box */
export function SettingBar({ f }: { f: string }) {
  const { s, act } = useApp();
  const st = S[f], v = s.sv[f];
  const [custom, setCustom] = useState(false);
  const cu = custom || !st.presets.some(p => p[1] === v);
  const set = (n: number) => act(d => { d.sv[f] = n; add(d, st.row); fromSel(d); });
  return <div className="rbar sbar">
    <label><span>{st.name}:</span>
      <select aria-label={st.name} value={cu ? 'custom' : String(v)} onChange={e => {
        if (e.target.value === 'custom') { setCustom(true); act(d => { add(d, st.row); fromSel(d); }); return; }
        setCustom(false); set(+e.target.value);
      }}>
        {st.presets.map(([t, pv]) => {
          const notes = [secs(f, pv), pv === st.default ? 'default' : ''].filter(Boolean);
          return <option key={pv} value={pv}>{t}{notes.length ? ` (${notes.join(', ')})` : ''}</option>;
        })}
        <option value="custom">Custom</option>
      </select>
    </label>
    {cu && <label className="scust"><NumBox value={v} min={st.min} max={st.max} label={st.name} onValue={set} />{st.unit ?? 'frames'}</label>}
    {cu && st.fps ? <span className="ssec">{secs(f, v)} at turbo speed{v === st.default ? ' (default)' : ''}</span> : null}
  </div>;
}

/** a row's on/off options, each its own feature (shown when the card is expanded) */
export function OptionsBar({ f }: { f: string }) {
  const { s, act, only } = useApp();
  return <div className="rbar obar"><span>Options:</span>
    {O[f].map(([id, t, h]) => {
      const on = oOn(s, f, id);
      if (only && !on) return null;
      return <label key={id}>
        <input type="checkbox" checked={on} onChange={e => {
          const c = e.target.checked;
          act(d => { c !== oInv(f, id) ? (d.ov[f].add(id), add(d, f)) : d.ov[f].delete(id); fromSel(d); });
        }} />
        <span>{t}</span><small>{h}</small>
      </label>;
    })}
  </div>;
}
