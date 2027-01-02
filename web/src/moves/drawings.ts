/* Every drawing in a character's file (section 1's sprites), whether or not an animation shows it:
   what shows each one, which are copies of another, and the runs of them that nothing shows. */
import { chain, type Aud, type CharData, type Frame } from './model';

/** what shows a drawing: an animation the game plays, only animations nothing plays, only leftover
 *  timed frames no animation reaches (CharData.leftover), or no frame at all */
export type Shown = 'played' | 'unplayed' | 'left' | 'none';
export interface Drawing { no: number; shown: Shown; /** the lowest-numbered other drawing with the same picture, one a played animation shows first */ copy?: number }
export interface Drawings {
  all: Drawing[];
  /** consecutive drawings no animation shows, each with at least one that isn't a copy */
  runs: { a: number; b: number; fresh: number }[];
  /** the leftover timed frames, by offset (those only another one goes on to left out) */
  left: { off: number; n: number; time: number; a: number; b: number; held: boolean }[];
}

/** a picture's key: its dots with the palette line each is drawn in, whatever parts it is cut into and wherever it stands */
function pictureKey(C: CharData, pix: Uint8Array, no: number) {
  const s = C.sprites[no]; if (!s?.length) return '';
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const [x, y, p] of s) { const [, w, h] = C.parts[p]; x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + w); y1 = Math.max(y1, y + h); }
  const W = x1 - x0, H = y1 - y0; if (W <= 0 || H <= 0) return '';
  const im = new Uint16Array(W * H);
  for (let k = s.length - 1; k >= 0; k--) {
    const [x, y, p, fl, line] = s[k], [off, w, h] = C.parts[p];
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
      const q = off + j * w + i, v = q & 1 ? pix[q >> 1] >> 4 : pix[q >> 1] & 15; if (!v) continue;
      im[(y - y0 + (fl & 1 ? h - 1 - j : j)) * W + x - x0 + (fl & 2 ? w - 1 - i : i)] = v | ((line ?? 0) + 1) << 4;
    }
  }
  let l = W, r = -1, t = H, b = -1;
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) if (im[j * W + i]) { if (i < l) l = i; if (i > r) r = i; if (j < t) t = j; if (j > b) b = j; }
  if (r < 0) return '';
  // two 32-bit hashes: enough apart for a few thousand pictures
  let h1 = 0x811c9dc5, h2 = 5381;
  for (let j = t; j <= b; j++) for (let i = l; i <= r; i++) { const v = im[j * W + i]; h1 = Math.imul(h1 ^ v, 0x01000193); h2 = Math.imul(h2, 33) + v | 0; }
  return `${r - l}x${b - t}:${h1}:${h2}`;
}

const cache = new WeakMap<CharData, Drawings>();
export function drawingsOf(C: CharData, pix: Uint8Array, aud: Aud | null): Drawings {
  const had = cache.get(C); if (had) return had;
  const by = new Map<number, Shown>(), rank: Record<Shown, number> = { played: 3, unplayed: 2, left: 1, none: 0 };
  const mark = (frames: Frame[], s: Shown) => frames.forEach(f => { const n = f[1] & 0x7fff; if (rank[s] > rank[by.get(n) ?? 'none']) by.set(n, s); });
  for (const [p, [fr]] of Object.entries(C.anims)) mark(fr, !aud || aud.by.has(+p) || aud.st.get(+p) === 'undetermined' ? 'played' : 'unplayed');
  for (const [fr] of Object.values(C.leftover ?? {})) mark(fr, 'left');
  const all: Drawing[] = [], keys = new Map<string, Drawing>();
  C.sprites.forEach((s, no) => { if (s?.length) all.push({ no, shown: by.get(no) ?? 'none' }); });
  const key = new Map(all.map(d => [d, pictureKey(C, pix, d.no)]));
  // a picture's first home is the drawing shown the most
  [...all].sort((p, q) => rank[q.shown] - rank[p.shown] || p.no - q.no).forEach(d => {
    const k = key.get(d)!, o = k ? keys.get(k) : undefined; if (o) d.copy = o.no; else if (k) keys.set(k, d);
  });
  const runs: Drawings['runs'] = []; let cur: Drawing[] = [];
  const end = () => {
    while (cur.length && cur[0].copy != null) cur.shift();
    while (cur.length && cur[cur.length - 1].copy != null) cur.pop();
    if (cur.length) runs.push({ a: cur[0].no, b: cur[cur.length - 1].no, fresh: cur.filter(d => d.copy == null).length });
    cur = [];
  };
  all.forEach(d => { const loose = d.shown === 'none' || d.shown === 'left'; if (!loose || (cur.length && cur[cur.length - 1].no !== d.no - 1)) end(); if (loose) cur.push(d); });
  end();
  const left = Object.entries(C.leftover ?? {}).filter(([, v]) => !v[2]).map(([p, [fr]]) => {
    const ns = fr.map(f => f[1] & 0x7fff);
    return { off: +p, n: chain(C, +p).frames.length, time: fr.reduce((t, f) => t + (f[0] === 255 ? 0 : f[0]), 0), a: Math.min(...ns), b: Math.max(...ns), held: fr.some(f => f[0] === 255) };
  }).sort((p, q) => p.off - q.off);
  const out = { all, runs, left }; cache.set(C, out); return out;
}
