"""Custom stamina: the generator behind the Marvelous Mayhem feature `stamina`.

  python tools/mvc2.py build stamina.ryu=40 stamina.akuma=36 ...
  python tools/mvc2.py build stamina          # the original game's values

1ST_READ.BIN has one byte per character id at 0x8C14F4B6: the damage that
character takes, in 1/32 steps (32 = 100%, 44 = 137.5%). The damage calculation
at 0x8C0567E0 reads it unsigned, so a byte allows 0-255. Every hit still does at
least 1 point (out of 144), so 0 would make a character take 1 point per hit:
effectively invincible. Allowed: 1-255 (3.1% to 796.9%). No value can make a
character lose health without being hit (or blocking).

The patch `damage_taken_cap` writes the same bytes, so the two features conflict
(patches/features.txt). The Abyss forms (0x18-0x1A) are not settable.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import NAMES, slug  # noqa: E402

FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
TABLE = 0x8C14F4B6
MIN, MAX = 1, 255
ABYSS = (0x18, 0x19, 0x1A)
IDS = [i for i in range(len(NAMES)) if i not in ABYSS]      # 0x00-0x3A, Abyss left out
# The original disc's values (the build checks them like any patch's old bytes).
ORIG = bytes([32, 28, 32, 38, 40, 40, 32, 40, 36, 36, 30, 30, 40, 28, 32, 30, 30, 34,
              34, 32, 38, 32, 38, 32, 24, 32, 24, 34, 34, 44, 44, 34, 36, 32, 32, 36,
              36, 36, 32, 34, 32, 28, 34, 34, 34, 36, 32, 30, 30, 34, 26, 32, 24, 28,
              30, 32, 32, 44, 44])
BY_SLUG = {slug(i): i for i in IDS}


def percent(v):
    """32 -> '100.0%'; halves round up, like the page (34 -> '106.3%')."""
    return f'{(v * 1000 // 32 + (v * 1000 % 32 * 2 >= 32)) / 10:.1f}%'


def edits(params):
    """{character slug: value text} -> patch entries (file, offset, old, new, where).
    Characters not named keep their original value."""
    out = []
    for name, text in params.items():
        if name not in BY_SLUG:
            sys.exit(f'stamina.{name}: unknown character (one of: {", ".join(sorted(BY_SLUG))})')
        try:
            v = int(text, 0)
        except ValueError:
            sys.exit(f'stamina.{name}={text}: expected a number from {MIN} to {MAX}')
        if not MIN <= v <= MAX:
            sys.exit(f'stamina.{name}={v}: must be {MIN} to {MAX} (32 = 100%, 1/32 steps)')
        i = BY_SLUG[name]
        if v != ORIG[i]:
            out.append((FILE, TABLE + i - LOAD, bytes([ORIG[i]]), bytes([v]),
                        f'stamina.{name}={v} ({NAMES[i]} {percent(ORIG[i])} -> {percent(v)})'))
    return out


def check_params():
    """Every byte the generator can write, for `mvc2.py check`."""
    return {slug(i): str(ORIG[i] % MAX + 1) for i in IDS}


def page_data(presets=None):
    """What patch_notes.html needs: chars = [slug, name, original value] sorted by
    name, the allowed range, and presets = {feature: [its value per char]} for
    patches that write these bytes (e.g. damage_taken_cap's capped values)."""
    order = sorted(IDS, key=lambda i: NAMES[i])
    out = {'chars': [[slug(i), NAMES[i], ORIG[i]] for i in order], 'min': MIN, 'max': MAX,
           'presets': {}}
    for fid, entries in (presets or {}).items():
        v = bytearray(ORIG)
        for p, off, o, n, w in entries:
            k = off - (TABLE - LOAD)
            if p == FILE and 0 <= k < len(ORIG):
                v[k] = n[0]
        out['presets'][fid] = [v[i] for i in order]
    return out
