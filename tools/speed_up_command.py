"""Speed-Up's start command per character: the settings feature `speed_up_command`.

  python tools/mvc2.py build speed_up speed_up_command.ryu=4 speed_up_command.all=3

`<character>` (or `all`, under any per-character setting) is a number in the shared
start command list (tools/start_commands.py): 1 half circle back + LP+HP, 2 back,
down, down-back + LP+HP, 3 half circle back + LK+HK, 4 back, down, down-back +
LK+HK, 5 quarter circle back + LK+HK, 6 quarter circle back + LP+HP, 7 half circle
forward + LP+HP, 8 half circle forward + LK+HK; 0, unless set,
Speed-Up's own default (quarter circle back + LK+HK, or back, down, down-back +
LK+HK for flyers, characters with a move there and Flight's characters:
tools/speed_up.py). It writes the character's byte in the piece speed_up.command,
which Speed-Up's gate reads while the game runs, so it needs speed_up.core.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import speed_up  # noqa: E402
import start_commands  # noqa: E402
from magic_rom_gen import slug  # noqa: E402

PIECE = 'speed_up.command'


def edits(params):
    return start_commands.edits(params, speed_up.IDS, slug, PIECE, 'speed_up_command')


def check_params():
    return start_commands.check_params(speed_up.IDS, slug)


def row_char_setting():
    """Speed-Up's per-character menu on patch_notes.html (tools/patch_notes.py)."""
    rdp = start_commands.number(start_commands.BDDB, start_commands.KK)
    qcb = start_commands.number(start_commands.QCB, start_commands.KK)
    return {'feature': 'speed_up_command', 'suffix': '', 'name': 'Start command',
            'default': 0, 'options': start_commands.presets(),
            'start': start_commands.page_setting(
                speed_up.IDS, slug, lambda i: rdp if speed_up.command(i) == speed_up.RDP else qcb,
                lambda i: rdp)}   # Flight's characters: back, down, down-back (tools/speed_up.py)
