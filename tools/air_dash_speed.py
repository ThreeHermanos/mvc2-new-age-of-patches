"""Air dash speed: the generator behind the Marvelous Mayhem feature `air_dash_speed`.

  python tools/mvc2.py build air_dash_forward.ryu air_dash_speed.ryu=950

The speed of a forward-only air dash (air_dash_forward.<character>, and the
forward + back cancel style, air_dash_back_cancel.<character>), per character:
air_dash_speed.<character>=N, on the 8-way air dash's scale (tools/magic_rom_gen.py:
speed N gives N / 60 a frame forward). 0, unless set: the style's own, 1250 for
forward only (Storm's, Magneto's and Dhalsim's, 24 frames) and 800 for forward +
back cancel (Omega Red's, 16 frames after a 10-frame start). The game's own
dashes, for comparison:
  1250  Storm, Magneto, Dhalsim (8-way)                 20.8 a frame, 24 frames
  1000  Iron Man, War Machine, Doom (slow route)        16.7 a frame, 24 frames
   950  Chun-Li, Anakaris, Rogue (forward)              15.8 a frame, 16 frames
   800  Omega Red, Tron (own code: a start in place)    13.3 a frame, 16 / 20 frames
The styles read the character's u16 in the piece air_dash.speed, which this
feature rewrites; it needs air_dash.core.
`all` sets every character, under any per-character setting.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import magic_rom_gen as mg  # noqa: E402
from caves import Sym  # noqa: E402

FILE = '/1ST_READ.BIN'
MIN, MAX = 300, 3000
DEFAULT = 0                    # the style's own
BY_SLUG = {mg.slug(i): i for i in mg.AIR_IDS}
PRESETS = [["Style's own", 0], ['800 (Omega Red, Tron)', 800], ['950 (Chun-Li, Anakaris, Rogue)', 950],
           ['1000 (Iron Man, War Machine, Doom)', 1000], ['1250 (Storm, Magneto, Dhalsim)', 1250], ['1500', 1500]]


def edits(params):
    """{character or all: speed text} -> patch entries (file, address, old, new, where)."""
    want = {}
    for k, text in sorted(params.items(), key=lambda kv: kv[0] != 'all'):   # a character's own wins
        ids = list(BY_SLUG.values()) if k == 'all' else [BY_SLUG.get(k)]
        if ids == [None]:
            sys.exit(f'air_dash_speed.{k}: not an air dash character (air_dash_speed.<character>=<{MIN}-{MAX}>)')
        try:
            v = int(text, 0)
        except ValueError:
            sys.exit(f'air_dash_speed.{k}={text}: expected a number from {MIN} to {MAX}')
        if v and not MIN <= v <= MAX:
            sys.exit(f'air_dash_speed.{k}={v}: must be {MIN} to {MAX}, or 0 for the style\'s own')
        for i in ids:
            want[i] = v
    return [(FILE, Sym('air_dash.speed', 2 * i), struct.pack('<H', DEFAULT), struct.pack('<H', v),
             f'air_dash_speed.{mg.slug(i)}={v} (0: the style\'s own)')
            for i, v in sorted(want.items()) if v != DEFAULT]


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {mg.slug(i): str(MAX) for i in mg.AIR_IDS}


def row_char_setting():
    """Air Dash's per-character Forward speed menu on patch_notes.html (tools/patch_notes.py)."""
    return {'feature': 'air_dash_speed', 'suffix': '', 'name': 'Forward dash speed', 'default': DEFAULT,
            'options': PRESETS, 'custom': [MIN, MAX]}
