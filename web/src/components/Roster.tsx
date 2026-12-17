/* A feature picked by character: its character list, each with a checkbox and any style or
   settings menus, and buttons that set everyone at once. Characters who already have it
   (fixed) or can't take it (off) are listed locked, with the reason as a tooltip. */
import type { CSSProperties } from 'react';
import { R, type CharSetting } from '../data';
import { useApp } from '../ctx';
import { csOk, csv, rSync, add, fromSel, styOf, kindOf, startClashes, flightOn, cmdName, type Sel } from '../model';

/** "Custom…" asks for a whole number in the setting's range; null: cancelled or not allowed */
const askCustom = (cs: CharSetting, was: string): string | null => {
  const t = prompt(`${cs.name}: a number from ${cs.custom![0]} to ${cs.custom![1]}`, was);
  if (t === null) return null;
  const v = String(parseInt(t, 10));
  if (csOk(cs, v)) return v;
  alert(`${cs.name} must be a number from ${cs.custom![0]} to ${cs.custom![1]}.`);
  return null;
};

/** a setting's options; c: the character (their own value is marked "(own)"), extra: a typed
 *  number that isn't an option, shown before "Custom…". A start command menu (cs.start) offers
 *  "Default", the feature's own default, only to a character whose default it is (the others
 *  start on their own, marked), names the command Default gives while Flight changes it, and
 *  marks with ⚠ each choice that would collide (warn). */
function Options({ cs, c, extra, s, warn }: { cs: CharSetting; c?: string; extra?: string; s?: Sel;
                                            warn?: (v: number) => boolean }) {
  const st = cs.start, owned = !!(c && cs.own && c in cs.own);
  return <>
    {cs.options.filter(([, v]) => !(st && owned && String(v) === '0')).map(([t, v]) => <option key={String(v)} value={String(v)}>
      {st && c && s && String(v) === '0' && st.dfly && c in st.dfly && flightOn(s, c) ? `${cmdName(cs, st.dfly[c])} (Flight)` : t}
      {c && cs.own && c in cs.own && String(cs.own[c]) === String(v) ? ' (own)' : ''}
      {warn?.(+v) ? ' \u26A0' : ''}</option>)}
    {extra && !cs.options.some(o => String(o[1]) === extra) && <option value={extra}>{extra}</option>}
    {cs.custom && <option value="?">Custom…</option>}
  </>;
}

/** a setting's menu width: its widest choice (arrows are wider than a letter), plus the
 *  menu's arrow and padding, so a one-digit menu stays narrow */
const ARROWS = /[\u2190-\u2199]/g;
export const csWidth = (cs: CharSetting): string => {
  const w = Math.max(cs.custom ? 7 : 0, ...cs.options.map(([t]) =>
    t.length + (t.match(ARROWS)?.length ?? 0) * 0.5 + (cs.own ? 6 : 0) + (cs.start ? 2 : 0)),
    ...(cs.start?.dfly ? [Object.values(cs.start.dfly).reduce((a, n) => Math.max(a, cmdName(cs, n).length + 11), 0)] : []));
  return `calc(${w}ch + 26px)`;
};

export function rosterCount(f: string, picked: Set<string>, names: boolean) {
  const r = R[f], n = `${picked.size} of ${r.chars.length} characters`;
  if (!names || !picked.size) return n;
  return n + ': ' + r.chars.filter(c => picked.has(c[0])).map(c => c[1]).sort((a, b) => a.localeCompare(b)).join(', ');
}

export function Roster({ f }: { f: string }) {
  const { s, act, only } = useApp();
  const r = R[f], picked = s.rc[f];
  const many = (r.csets?.length ?? 0) > 3;
  const setAll = (w: 'rec' | 'all' | 'none') => act(d => {
    d.rc[f].clear();
    (w === 'all' ? r.chars.map(c => c[0]) : w === 'rec' ? r.rec ?? [] : []).forEach(c => d.rc[f].add(c));
    rSync(d, f);
  });
  const rows: [string, string, string | undefined, boolean][] = [
    ...r.chars.map(([c, n]) => [c, n, undefined, false] as [string, string, undefined, boolean]),
    ...(r.fixed ?? []).map(([c, n, why]) => [c, n, why, true] as [string, string, string, boolean]),
    ...(r.off ?? []).map(([c, n, why]) => [c, n, why, false] as [string, string, string, boolean]),
  ].sort((a, b) => a[1].localeCompare(b[1]));
  /* the locked characters, by reason, written under the list (the tooltips are hover-only) */
  const why = new Map<string, string[]>();
  for (const [, nm, w] of rows) if (w !== undefined) why.set(w, [...(why.get(w) ?? []), nm]);
  /* start command clashes of the picked characters (tools/start_commands.py), shown in their row */
  const clash = new Map<string, string[]>();
  for (const [c, , w] of rows) if (w === undefined && picked.has(c)) r.csets?.forEach((cs, j) => {
    if (!cs.start) return;
    const l = startClashes(s, f, j, c);
    if (l.length) clash.set(c, [...(clash.get(c) ?? []), ...l]);
  });

  return <div className={'roster' + (r.styles ? ' sty' : '') + (r.csets ? ' cs' : '') + (many ? ' cs1' : '')}>
    {r.kinds && <div className="rkind" role="radiogroup" aria-label="Style">
      <span>Style:</span>
      {r.kinds.map(([, t], k) => <label key={k} className={kindOf(s, f) === k ? 'on' : undefined}>
        <input type="radio" name={`${f}-kind`} checked={kindOf(s, f) === k} onChange={() => act(d => { d.rkind[f] = k; })} />
        <span>{t}</span></label>)}
    </div>}
    <div className="rhd">
      <span className="rcount">{rosterCount(f, picked, false)}</span>
      <span className="rset">
        {r.rec && <button type="button" className="link" onClick={() => setAll('rec')}>Recommended {r.rec.length}</button>}
        <button type="button" className="link" onClick={() => setAll('all')}>All {r.chars.length}</button>
        <button type="button" className="link" onClick={() => setAll('none')}>None</button>
      </span>
      {r.styles && <span className="rset"><span>Style for everyone:</span>
        {r.styles.map(([, t], k) => <button key={k} type="button" className="link" onClick={() => act(d => {
          r.chars.forEach(([c]) => { d.rsty[f][c] = k; d.rc[f].add(c); });
          rSync(d, f);
        })}>{t}</button>)}
      </span>}
      {r.csets && <span className="rset"><span>For everyone:</span>
        {r.csets.map((cs, j) => <select key={j} value="" aria-label={`${cs.name} for everyone`} onChange={e => {
          let v: string | null = e.target.value;
          if (v === '?') v = askCustom(cs, String(cs.default));
          if (v === '' || v === null) return;
          const val = v;
          /* a start command's Default puts everyone back on their own default */
          act(d => { r.chars.forEach(([c]) => { if (cs.start && val === '0') delete d.cv[f][j][c]; else d.cv[f][j][c] = val; });
            add(d, f); fromSel(d); });
        }}><option value="">{cs.name}…</option><Options cs={cs} /></select>)}
      </span>}
    </div>
    <div className="rgrid">
      {rows.map(([c, nm, why, on]) => {
        if (why !== undefined) {
          if (only && !on) return null;
          return <label key={c} className={'fix' + (on ? '' : ' off')} title={why}>
            <input type="checkbox" checked={on} disabled readOnly aria-label={`${nm}: ${why}`} /><span>{nm}</span>
          </label>;
        }
        if (only && !picked.has(c)) return null;
        const box = <label key={c}><input type="checkbox" checked={picked.has(c)} onChange={e => {
          const v = e.target.checked;
          act(d => { v ? d.rc[f].add(c) : d.rc[f].delete(c); rSync(d, f); });
        }} /><span>{nm}</span></label>;
        if (!r.styles && !r.csets) return box;
        return <div className="rch" key={c} style={{ '--n': (r.styles ? 1 : 0) + (r.csets?.length ?? 0) } as CSSProperties}>
          {box}
          {r.styles && <select aria-label={`${nm}: style`} title="Style" value={String(styOf(s, f, c))} onChange={e => {
            const k = +e.target.value;
            act(d => { d.rsty[f][c] = k; d.rc[f].add(c); rSync(d, f); });
          }}>{r.styles.map(([, t], k) => <option key={k} value={k}>{t}{r.own && r.own[c] === k ? ' (own)' : ''}</option>)}</select>}
          {r.csets?.map((cs, j) => {
            const raw = csv(s, f, j, c);
            /* a character who starts on their own command: 0 (a saved Default) is that command */
            const cur = cs.start && raw === '0' && cs.own && c in cs.own ? String(cs.own[c]) : raw;
            const bad = cs.start && clash.has(c);
            return <select key={j} aria-label={`${nm}: ${cs.name}`} className={bad ? 'clash' : undefined}
              title={bad ? `${cs.name}: ${clash.get(c)!.join('; ')}` : cs.name} value={cur}
              style={{ width: csWidth(cs), maxWidth: '100%' }} onChange={e => {
              let v: string | null = e.target.value;
              if (v === '?') v = askCustom(cs, cur);
              if (v === null) return;
              const val = v;
              act(d => { d.cv[f][j][c] = val; d.rc[f].add(c); rSync(d, f); });
            }}><Options cs={cs} c={c} extra={cur} s={s}
                warn={cs.start ? v => startClashes(s, f, j, c, v).length > 0 : undefined} /></select>;
          })}
          {clash.has(c) && <p className="rcl" role="note">{'\u26A0'} {clash.get(c)!.join('; ')}</p>}
        </div>;
      })}
    </div>
    {why.size > 0 && !only && <div className="rwhy">{[...why].map(([w, names]) =>
      <p key={w}><b>{names.join(', ')}</b>: {w}.</p>)}</div>}
  </div>;
}
