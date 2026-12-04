"""Analyze a flymem.py recording to find jump-related fields in a character struct.

  python tools/analyze.py ram/NAME.rec [SLOT]     SLOT 0..5 (0 = P1 point, 1 = P2 point)

Finds the vertical-position field (a float that rises and falls back to the same
floor value), splits the recording into individual jumps, ranks jumps by apex
height (normal vs super), then lists bytes that are constant within each jump
but differ between the low and high jumps.
"""
import struct, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flymem import CHAR_BASE, CHAR_SIZE, CHAR_COUNT  # noqa: E402

FRAME = 8 + CHAR_SIZE * CHAR_COUNT


def load(path, slot):
    raw = Path(path).read_bytes()
    out = []
    for i in range(0, len(raw) - FRAME + 1, FRAME):
        t = struct.unpack_from('<d', raw, i)[0]
        s = raw[i + 8 + slot * CHAR_SIZE: i + 8 + (slot + 1) * CHAR_SIZE]
        out.append((t, s))
    # drop consecutive duplicate samples (sampling faster than the game's frame rate)
    dedup = [out[0]]
    for f in out[1:]:
        if f[1] != dedup[-1][1]:
            dedup.append(f)
    return dedup


def find_jumps(frames):
    """Try every float offset; a Y field has a dominant floor value and excursions away from it."""
    best = None
    for off in range(0, CHAR_SIZE - 3, 4):
        vals = [struct.unpack_from('<f', s, off)[0] for _, s in frames]
        if any(v != v or abs(v) > 1e5 for v in vals):
            continue
        floor, n = Counter(vals).most_common(1)[0]
        if n < len(vals) * 0.3 or n == len(vals):
            continue
        # contiguous excursions
        segs, start = [], None
        for i, v in enumerate(vals):
            if v != floor and start is None:
                start = i
            elif v == floor and start is not None:
                if i - start >= 15:
                    segs.append((start, i))
                start = None
        if len(segs) < 2:
            continue
        apex = [max(abs(vals[j] - floor) for j in range(a, b)) for a, b in segs]
        spread = max(apex) / max(min(apex), 1e-6)
        score = len(segs) * min(spread, 4)
        if best is None or score > best[0]:
            best = (score, off, floor, segs, apex)
    return best


def main():
    frames = load(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
    print(f'{len(frames)} distinct frames')
    r = find_jumps(frames)
    if not r:
        sys.exit('no jump-like float field found')
    _, off, floor, segs, apex = r
    print(f'Y field candidate: +{off:#05x}, floor {floor}')
    for (a, b), h in zip(segs, apex):
        print(f'  jump frames {a:5}-{b:5} ({b - a:3} frames)  apex {h:8.2f}')
    hi_thresh = (max(apex) + min(apex)) / 2
    high = [s for s, h in zip(segs, apex) if h >= hi_thresh]
    low = [s for s, h in zip(segs, apex) if h < hi_thresh]
    print(f'{len(low)} low (normal?) jumps, {len(high)} high (super?) jumps')
    if not low or not high:
        return

    def mid_values(seglist, o):
        # value of byte o in the middle half of each jump (skip takeoff/landing)
        vs = set()
        for a, b in seglist:
            q = (b - a) // 4
            vs |= {frames[i][1][o] for i in range(a + q, b - q)}
        return vs

    ground = [i for i in range(len(frames))
              if not any(a - 10 <= i < b + 10 for a, b in segs)]
    print('\nbytes constant in all low jumps vs constant in all high jumps (and their value on the ground):')
    for o in range(CHAR_SIZE):
        lv, hv = mid_values(low, o), mid_values(high, o)
        if len(lv) == 1 and len(hv) == 1 and lv != hv:
            gv = Counter(frames[i][1][o] for i in ground).most_common(3)
            print(f'  +{o:#05x}: normal={lv.pop():#04x} super={hv.pop():#04x}  ground={gv}')


if __name__ == '__main__':
    main()
