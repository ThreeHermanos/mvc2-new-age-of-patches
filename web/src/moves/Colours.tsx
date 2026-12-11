/* The colours panel: the chosen colour's eight palette lines (line 0 the body, 1-7 the
   character's projectiles and props), which of them the animation on screen uses, and the
   status and effect lines. Click a line to draw everything in it; click again to go back.
   Click a line's colours to edit them. */
import { useState } from 'react';
import { Info } from './Info';
import { COLOURS, STATUS, STATUS_FX, linesUsed, palHex, palInfo, palName, type CharData, type Col, type Edits, type Frame } from './model';

const Swatch = ({ hex }: { hex: string }) => <span className="sw">{Array.from({ length: 16 }, (_, k) => {
  const h = hex.substr(k * 3, 3); return <i key={k} style={{ background: k ? `#${h}` : 'transparent' }} />;
})}</span>;

/** the status box: as the game plays them (flickering), or one set held */
export const StatusSelect = ({ col, onCol }: { col: Col; onCol: (c: Col) => void }) =>
  <select value={col.status} onChange={e => onCol({ ...col, status: +e.target.value })}>
    <option value={-1}>none</option>
    <optgroup label="As in the game">{STATUS_FX.map((s, k) => <option key={k} value={100 + k}>{s.name}</option>)}</optgroup>
    <optgroup label="One set held">{STATUS.map((s, k) => <option key={k} value={k}>{s}</option>)}</optgroup>
  </select>;

// RGB (0-1 each) and HSL (h in degrees, s and l 0-1)
function toHsl(r: number, g: number, b: number): [number, number, number] {
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  if (!d) return [0, 0, l];
  const s = d / (1 - Math.abs(2 * l - 1));
  const h = mx === r ? ((g - b) / d + 6) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h * 60, s, l];
}
function toRgb(h: number, s: number, l: number): [number, number, number] {
  const c = (1 - Math.abs(2 * l - 1)) * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = l - c / 2;
  const [r, g, b] = h < 60 ? [c, x, 0] : h < 120 ? [x, c, 0] : h < 180 ? [0, c, x] : h < 240 ? [0, x, c] : h < 300 ? [x, 0, c] : [c, 0, x];
  return [r + m, g + m, b + m];
}
/** one colour (3 hex digits) turned round the hue wheel by dh degrees, its saturation and
 *  lightness scaled by ds and dl (-1 to 1: none to full), back to the game's 16 levels */
function shift(c: string, dh: number, ds: number, dl: number) {
  const [h, s0, l0] = toHsl(...([0, 1, 2].map(j => parseInt(c[j], 16) / 15) as [number, number, number]));
  const s = ds >= 0 ? s0 + (1 - s0) * ds : s0 * (1 + ds), l = dl >= 0 ? l0 + (1 - l0) * dl : l0 * (1 + dl);
  return toRgb(((h + dh) % 360 + 360) % 360, Math.min(1, Math.max(0, s)), Math.min(1, Math.max(0, l))).map(v => Math.round(v * 15).toString(16)).join('');
}
type Adj = { h: number; s: number; l: number };
const NO_ADJ: Adj = { h: 0, s: 0, l: 0 };

/** the colour editor for one palette: pick a colour, change it; kept in this browser */
function Editor({ C, i, edits, onEdit, onClose }: { C: CharData; i: number; edits: Edits; onEdit: (i: number, hex: string | null) => void; onClose: () => void }) {
  const hex = palHex(C, edits, i);
  // k: the colour the RGB sliders and picker change; sel: the colours hue, saturation and
  // lightness change (click one to pick it alone, Ctrl or Shift-click to add more)
  const [k, setK] = useState(1), [sel, setSel] = useState<number[]>([1]);
  // the hue, saturation and lightness sliders work from the palette as it was when they were
  // first moved (base), so moving them back undoes them; editing one colour starts afresh
  const [adj, setAdj] = useState<Adj>(NO_ADJ), [base, setBase] = useState<string | null>(null);
  const [was, setWas] = useState(i);
  if (was !== i) { setWas(i); setAdj(NO_ADJ); setBase(null); setK(1); setSel([1]); }
  // an undo outside the sliders puts them back to the middle
  if (base && !edits[i] && base !== C.palettes[i]) { setAdj(NO_ADJ); setBase(null); }
  const applyAdj = (a: Adj) => {
    const b = base ?? hex; if (!base) setBase(b); setAdj(a);
    const n = Array.from({ length: 16 }, (_, j) => { const c = b.substr(j * 3, 3); return j && sel.includes(j) ? shift(c, a.h, a.s / 100, a.l / 100) : c; }).join('');
    onEdit(i, n === C.palettes[i] ? null : n);
  };
  const fresh = () => { setAdj(NO_ADJ); setBase(null); };
  const hsl = (j: number) => toHsl(...([0, 1, 2].map(q => parseInt(hex.substr(j * 3 + q, 1), 16) / 15) as [number, number, number]));
  const pick = (j: number, e: { ctrlKey: boolean; metaKey: boolean; shiftKey: boolean }) => {
    fresh(); setK(j);
    if (e.shiftKey) { const a = Math.min(k, j), b = Math.max(k, j); setSel(l => [...new Set([...l, ...Array.from({ length: b - a + 1 }, (_, q) => a + q)])].sort((x, y) => x - y)); }
    else if (e.ctrlKey || e.metaKey) setSel(l => l.includes(j) ? l.filter(x => x !== j) : [...l, j].sort((x, y) => x - y));
    else setSel([j]);
  };
  // the colours of the same shade family as colour k: near its hue (greys with greys)
  const similar = () => {
    const [h0, s0] = hsl(k), grey = s0 < 0.12;
    fresh(); setSel(Array.from({ length: 15 }, (_, q) => q + 1).filter(j => { const [h, s2] = hsl(j); return grey ? s2 < 0.12 : s2 >= 0.12 && Math.min(Math.abs(h - h0), 360 - Math.abs(h - h0)) <= 28; }));
  };
  const c = hex.substr(k * 3, 3), ch = [0, 1, 2].map(j => parseInt(c[j], 16));
  const set = (h: string) => { fresh(); const n = hex.slice(0, k * 3) + h + hex.slice(k * 3 + 3); onEdit(i, n === C.palettes[i] ? null : n); };
  const setCh = (j: number, v: number) => { const a = ch.slice(); a[j] = v; set(a.map(x => x.toString(16)).join('')); };
  // 8-bit #rrggbb from the picker, to the game's 4 bits a channel
  const fromPicker = (v: string) => set([1, 3, 5].map(j => Math.round(parseInt(v.substr(j, 2), 16) / 17).toString(16)).join(''));
  // the game's words: ARGB 4444, colour 0 see-through
  const words = Array.from({ length: 16 }, (_, j) => ((j ? 0xf000 : 0) | parseInt(hex.substr(j * 3, 3), 16)).toString(16).padStart(4, '0').toUpperCase()).join(' ');
  return <div className="paled">
    <div className="pehead"><b>Palette {i}</b> <span className="note">{palName(C, i)}</span>
      <Info>Click a colour to pick it; Ctrl-click adds or removes one, Shift-click a run of them, and "Similar" picks every colour of the same shade family (all the skin, all the cape). The R, G, B sliders and the picker change the last colour clicked; hue, saturation and lightness change every picked colour together. The game has 16 levels a channel. The stage redraws at once. Edits are kept in this browser for this character only, and never change your disc. The line under the colours is the palette in the game's own format (16-bit ARGB 4444 words, colour 0 see-through), for a patch.</Info>
      <button type="button" className="link" onClick={onClose}>Done</button></div>
    <div className="pecells">{Array.from({ length: 16 }, (_, j) => <button type="button" key={j} className={[j === k ? 'on' : '', sel.includes(j) ? 'sel' : ''].filter(Boolean).join(' ') || undefined}
      title={j ? `Colour ${j}: #${hex.substr(j * 3, 3)}${sel.includes(j) ? ' (picked)' : ''}. Ctrl-click to add or remove, Shift-click for a run` : 'Colour 0 is see-through in the game'} disabled={!j}
      style={{ background: j ? '#' + hex.substr(j * 3, 3) : undefined }} onClick={e => pick(j, e)} />)}</div>
    <div className="pesel"><span className="note">{sel.length === 15 ? 'All colours picked' : sel.length ? `${sel.length} colour${sel.length > 1 ? 's' : ''} picked: ${sel.join(', ')}` : 'No colour picked'}</span>
      <button type="button" className="link" onClick={similar} title="Pick every colour near this one's hue (the same shade family)">Similar</button>
      <button type="button" className="link" onClick={() => { fresh(); setSel(Array.from({ length: 15 }, (_, q) => q + 1)); }}>All</button>
      <button type="button" className="link" onClick={() => { fresh(); setSel([k]); }}>Just this one</button></div>
    <div className="pesl">
      {['R', 'G', 'B'].map((n, j) => <label key={n}>{n}<input type="range" min={0} max={15} value={ch[j]} onChange={e => setCh(j, +e.target.value)} /><span className="mono">{ch[j]}</span></label>)}
      <input type="color" value={'#' + c.split('').map(x => x + x).join('')} onChange={e => fromPicker(e.target.value)} title="Pick a colour (rounded to the game's 16 levels)" />
    </div>
    <div className="pehsl">
      <label title="Turn the picked colours round the colour wheel">Hue<input type="range" min={-180} max={180} value={adj.h} onChange={e => applyAdj({ ...adj, h: +e.target.value })} /><span className="mono">{adj.h > 0 ? '+' : ''}{adj.h}°</span></label>
      <label title="Greyer to more vivid">Saturation<input type="range" min={-100} max={100} value={adj.s} onChange={e => applyAdj({ ...adj, s: +e.target.value })} /><span className="mono">{adj.s > 0 ? '+' : ''}{adj.s}</span></label>
      <label title="Darker to lighter">Lightness<input type="range" min={-100} max={100} value={adj.l} onChange={e => applyAdj({ ...adj, l: +e.target.value })} /><span className="mono">{adj.l > 0 ? '+' : ''}{adj.l}</span></label>
      <div className="pehue">{[0, 60, 120, 180, 240, 300].map(h => <button type="button" key={h} title={`Turn the hue ${h > 180 ? h - 360 : h}°`}
        style={{ background: `hsl(${h + toHsl(...([0, 1, 2].map(j => parseInt((base ?? hex).substr(k * 3 + j, 1), 16) / 15) as [number, number, number]))[0]},70%,55%)` }}
        onClick={() => applyAdj({ ...adj, h: h > 180 ? h - 360 : h })} />)}</div>
      <button type="button" className="link" disabled={!base} onClick={() => { if (base) onEdit(i, base === C.palettes[i] ? null : base); fresh(); }}>Reset sliders</button>
    </div>
    <div className="mono pewords" title="ARGB 4444, colour 0 to 15">{words}</div>
    <div className="pebtns">
      <button type="button" onClick={() => navigator.clipboard?.writeText(words)}>Copy words</button>
      <button type="button" disabled={!edits[i]} onClick={() => { fresh(); onEdit(i, null); }}>Undo all changes to this palette</button>
    </div>
  </div>;
}

export function Colours({ C, col, frames, onCol, edits, onEdit }: { C: CharData; col: Col; frames: Frame[]; onCol: (c: Col) => void; edits: Edits; onEdit: (i: number, hex: string | null) => void }) {
  const [editing, setEditing] = useState<number | null>(null);
  const P = palInfo(C), used = linesUsed(C, frames), base = col.colour * 8;
  const row = (i: number, label: string, use?: number) => C.palettes[i] ? <div key={i}
    className={'palrow' + (col.force === i ? ' on' : '') + (use ? ' used' : '') + (editing === i ? ' editing' : '')}>
    <span className="pn">{i}</span>
    <button type="button" className="swb" title="Edit these colours" onClick={() => setEditing(editing === i ? null : i)}><Swatch hex={palHex(C, edits, i)} />{edits[i] ? <span className="ed">edited</span> : null}</button>
    <button type="button" className="pl" title={`Palette ${i}: ${palName(C, i)}${use ? ` (${use} sprite cells of this animation use it)` : ''}. Click to draw everything in it; click again to go back.`}
      onClick={() => onCol({ ...col, force: col.force === i ? -1 : i })}>{label}</button>
    {use ? <span className="pu">in use</span> : null}
  </div> : null;
  const lineName = (l: number) => { const n = P.subs[l]?.[0]; return l === 0 ? (n && n !== 'Main colour (body)' ? n : 'Body') : n || '(no name)'; };
  const status = Array.from({ length: 8 * P.col_cnt }, (_, k) => 48 + k).filter(i => i < P.ef_first);
  const ef = Array.from({ length: Math.max(0, C.palettes.length - P.ef_first) }, (_, k) => P.ef_first + k);
  const editor = (list: number[]) => editing != null && list.includes(editing) ? <Editor C={C} i={editing} edits={edits} onEdit={onEdit} onClose={() => setEditing(null)} /> : null;
  const lines = Array.from({ length: 8 }, (_, l) => base + l);
  return <div className="colours">
    <div className="colsel">
      {COLOURS.map((c, k) => C.palettes[k * 8] ? <button type="button" key={c} className={col.colour === k ? 'on' : undefined}
        title={`The ${c} colour: palettes ${k * 8}-${k * 8 + 7}`} onClick={() => onCol({ ...col, colour: k, force: col.force >= 0 && col.force < 48 ? k * 8 + col.force % 8 : col.force })}>
        <span className="chip" style={{ background: '#' + palHex(C, edits, k * 8).substr(3 * 9, 3) }} />{c}</button> : null)}
      <label>Status <StatusSelect col={col} onCol={onCol} /></label>
    </div>
    {col.force >= 0 ? <p className="note">Everything is drawn in palette {col.force}. <button type="button" className="link" onClick={() => onCol({ ...col, force: -1 })}>Back to each piece's own line</button></p> : null}
    {lines.map(i => row(i, `${i - base}: ${lineName(i - base)}`, used.get(i - base)))}
    {editor(lines)}
    {[...used.keys()].some(l => l > 7) ? <p className="note">Also uses line{[...used.keys()].filter(l => l > 7).length > 1 ? 's' : ''} {[...used.keys()].filter(l => l > 7).join(', ')}, past the colour's eight (drawn in the body's).</p> : null}
    {Object.keys(edits).length ? <p className="note">{Object.keys(edits).length} palette{Object.keys(edits).length > 1 ? 's' : ''} edited. <button type="button" className="link" onClick={() => { setEditing(null); Object.keys(edits).forEach(i => onEdit(+i, null)); }}>Undo every edit</button></p> : null}
    <details><summary>Status colours ({status.length})<Info>The engine copies these over the body when the character burns, is shocked and so on: the dark and the light set on alternate game frames, so they flicker (pl_char.c, pl_color_set). Pick one in Status, under "As in the game", to see it flicker, or click a row here to hold one set.</Info></summary>
      {status.map(i => row(i, palName(C, i).replace(/^Status: /, '')))}
      {editor(status)}
    </details>
    {ef.length ? <details><summary>Effect lines ({ef.length})<Info>The character's code copies these into the colour's lines for special bodies (Mecha Zangief, Evil Sakura, Jin's armour, SonSon's Monkey King), flashes, entrances and win poses.</Info></summary>
      {ef.map(i => row(i, palName(C, i).replace(/^Effect line /, 'EF ')))}
      {editor(ef)}
    </details> : null}
  </div>;
}
