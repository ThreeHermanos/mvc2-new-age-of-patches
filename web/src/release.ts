/* The patch set's release this page belongs to (the newest v* tag). Saved mods carry it, so a
   mod from another release can say so when something in it can't be loaded. Change it with
   every release. */
export const RELEASE = '0.7.3-alpha';

/** a release's numbers, or null when the text isn't one */
const parts = (r: string): number[] | null => {
  const m = /^v?(\d+)\.(\d+)\.(\d+)/.exec(r);
  return m && m.slice(1).map(Number);
};
/** release a against release b: below 0 older, above 0 newer, 0 the same or unknown */
export const compareReleases = (a: string, b: string): number => {
  const x = parts(a), y = parts(b);
  if (!x || !y) return 0;
  const i = x.findIndex((n, k) => n !== y[k]);
  return i < 0 ? 0 : x[i] - y[i];
};
