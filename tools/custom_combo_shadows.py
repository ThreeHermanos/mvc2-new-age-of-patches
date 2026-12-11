"""Custom Combo shadows: the generator behind the Marvelous Mayhem feature
`custom_combo_shadows`.

  python tools/mvc2.py build custom_combo custom_combo_shadows.ryu=3 custom_combo_shadows.ryu_delay=6

How many shadows follow a character in Custom Combo (`<character>`, 0 to 3) and
how many frames apart they are (`<character>_delay`, 1 to 32: shadow k is
k * delay frames behind the character), and whether its hits cancel
automatically (`<character>_cancel`: 1, unless set; 0, the game's own chains and
cancels only, with the shadows and the glow), and whether a cancel can dash
(`<character>_dash`: 0, unless set; 1, LP+HP or a double tap dashes out of the
move). `shadows`, `delay`, `cancel` and `dash` set
them for every character, under any per-character setting. Without this feature each character
has 2 shadows 8 frames apart. Both the shadows' picture
(tools/custom_combo_draw.py) and their hits (tools/custom_combo_hits.py) read the
character's 2 bytes in the piece custom_combo.shadows while the game runs, so this
feature only rewrites them, and the cancel window code reads the character's byte
in custom_combo.auto; it needs custom_combo.core, whose patch puts the pieces there. 0 shadows leaves Custom Combo's cancelling and glow without shadows.

Frames are game frames; at turbo speed the game runs about 75 of them a real
second (tools/flight_time.py).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import custom_combo as cc  # noqa: E402
from caves import Sym  # noqa: E402
from magic_rom_gen import slug  # noqa: E402

FILE = '/1ST_READ.BIN'
FPS = 75
DELAY_KEY = '_delay'
CANCEL_KEY = '_cancel'
DASH_KEY = '_dash'
BY_SLUG = {slug(i): i for i in cc.IDS}
# what: (piece, bytes a character, offset in a character's entry, default, min, max)
KINDS = {'shadows': ('custom_combo.shadows', 2, 0, cc.SHADOWS, 0, cc.MAX_SHADOWS),
         'delay': ('custom_combo.shadows', 2, 1, cc.DELAY, 1, cc.MAX_DELAY),
         'cancel': ('custom_combo.auto', 1, 0, cc.AUTO, 0, 1),
         'dash': ('custom_combo.dash', 1, 0, cc.DASH, 0, 1)}
SUFFIX = {DELAY_KEY: 'delay', CANCEL_KEY: 'cancel', DASH_KEY: 'dash'}
SHADOW_PRESETS = [['None', 0], ['1', 1], ['2', 2], ['3', 3]]
DELAY_PRESETS = [['4 frames', 4], ['6 frames', 6], ['8 frames', 8], ['10 frames', 10],
                 ['12 frames', 12], ['16 frames', 16], ['20 frames', 20], ['24 frames', 24],
                 ['32 frames', 32]]
CANCEL_PRESETS = [['Auto cancel', 1], ['No auto cancel', 0]]
DASH_PRESETS = [['No dash out', 0], ['Dash out', 1]]


def usage():
    return (f'custom_combo_shadows.<character>=<0-{cc.MAX_SHADOWS}>, '
            f'custom_combo_shadows.<character>{DELAY_KEY}=<1-{cc.MAX_DELAY} frames>, '
            f'custom_combo_shadows.<character>{CANCEL_KEY}=<0 no automatic cancelling, 1 on>, '
            f'custom_combo_shadows.<character>{DASH_KEY}=<1 a cancel can dash, 0 never>, '
            'or .shadows / .delay / .cancel / .dash for every character')


def edits(params):
    """{key: value text} -> patch entries (file, address, old, new, where).
    Keys: shadows, delay, cancel (every character), <character>, <character>_delay,
    <character>_cancel."""
    want = {}                                      # (id, kind) -> value
    every, each = {}, {}
    for k, text in params.items():
        if k in KINDS:
            kind, ids, into = k, cc.IDS, every
        elif k in BY_SLUG:
            kind, ids, into = 'shadows', [BY_SLUG[k]], each
        elif any(k.endswith(x) and k[:-len(x)] in BY_SLUG for x in SUFFIX):
            x = next(x for x in SUFFIX if k.endswith(x) and k[:-len(x)] in BY_SLUG)
            kind, ids, into = SUFFIX[x], [BY_SLUG[k[:-len(x)]]], each
        else:
            sys.exit(f'custom_combo_shadows.{k}: unknown setting ({usage()})')
        *_, lo, hi = KINDS[kind]
        try:
            v = int(text, 0)
        except ValueError:
            sys.exit(f'custom_combo_shadows.{k}={text}: expected a number from {lo} to {hi}')
        if not lo <= v <= hi:
            sys.exit(f'custom_combo_shadows.{k}={v}: must be {lo} to {hi}')
        for i in ids:
            into[i, kind] = v
    want = {**every, **each}                       # a character's own setting wins
    out = []
    for (i, kind), v in sorted(want.items()):
        piece, size, off, default, _, _ = KINDS[kind]
        if v != default:
            out.append((FILE, Sym(piece, size * i + off), bytes([default]), bytes([v]),
                        f'custom_combo_shadows: {slug(i)} {kind} {v} (default {default})'))
    return out


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    p = {slug(i): str(cc.MAX_SHADOWS) for i in cc.IDS}
    p.update({slug(i) + DELAY_KEY: str(cc.MAX_DELAY) for i in cc.IDS})
    p.update({slug(i) + CANCEL_KEY: '0' for i in cc.IDS})
    p.update({slug(i) + DASH_KEY: '1' for i in cc.IDS})
    return p


def row_char_settings():
    """Custom Combo's per-character menus on patch_notes.html (tools/patch_notes.py)."""
    return [{'feature': 'custom_combo_shadows', 'suffix': '', 'name': 'Shadows',
             'default': cc.SHADOWS, 'options': SHADOW_PRESETS},
            {'feature': 'custom_combo_shadows', 'suffix': DELAY_KEY, 'name': 'Frames between shadows',
             'default': cc.DELAY, 'options': DELAY_PRESETS},
            {'feature': 'custom_combo_shadows', 'suffix': CANCEL_KEY, 'name': 'Automatic cancelling',
             'default': cc.AUTO, 'options': CANCEL_PRESETS},
            {'feature': 'custom_combo_shadows', 'suffix': DASH_KEY, 'name': 'Dash out of a cancel',
             'default': cc.DASH, 'options': DASH_PRESETS}]
