"""Extra Jump's jump count: the generator behind the Marvelous Mayhem feature
`extra_jump_count`.

  python tools/mvc2.py build extra_jump.ryu extra_jump_count.ryu=3

How many jumps an Extra Jump character (tools/extra_jump.py) has before landing,
per character: extra_jump_count.<character>=N, N jumps in all counting the one
from the ground (2, a double jump, unless set; 3, a triple jump). The air code reads
a byte per character id, the extra jumps (N - 1), from Extra Jump's piece
extra_jump.count, which this feature rewrites; it needs extra_jump.core. A
character whose own air jumps make the same count (Psylocke and Chun-Li: 3; Strider,
Cyclops, Captain America, Marrow, Roll, B.B. Hood, Cammy: 2) keeps the game's;
any other count turns the game's off and Extra Jump's gives that many.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extra_jump  # noqa: E402
import char_table  # noqa: E402
from caves import Sym  # noqa: E402
from magic_rom_gen import slug  # noqa: E402

MIN, MAX = 2, 5
DEFAULT = extra_jump.EXTRA + 1
BY_SLUG = {slug(i): i for i in char_table.IDS}
PRESETS = [['Double', 2], ['Triple', 3]]


def edits(params):
    """{character: jumps text} -> patch entries (file, address, old, new, where)."""
    out = []
    for k, text in params.items():
        i = BY_SLUG.get(k)
        if i is None:
            sys.exit(f'extra_jump_count.{k}: not a character (extra_jump_count.<character>=<{MIN}-{MAX}>)')
        try:
            v = int(text, 0)
        except ValueError:
            sys.exit(f'extra_jump_count.{k}={text}: expected a number from {MIN} to {MAX}')
        if not MIN <= v <= MAX:
            sys.exit(f'extra_jump_count.{k}={v}: must be {MIN} to {MAX} jumps (2 is a double jump)')
        if v != DEFAULT:
            out.append((extra_jump.FILE, Sym('extra_jump.count', i), bytes([DEFAULT - 1]), bytes([v - 1]),
                        f'extra_jump_count.{k}={v} (normal {DEFAULT})'))
    return out


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {slug(i): str(MAX) for i in char_table.IDS}


def row_char_setting():
    """Extra Jump's per-character Jumps menu on patch_notes.html (tools/patch_notes.py)."""
    return {'feature': 'extra_jump_count', 'suffix': '', 'name': 'Jumps', 'default': DEFAULT,
            'options': PRESETS}
