"""Flight's start command per character: the settings feature `flight_command`.

  python tools/mvc2.py build flight.ryu flight_command.ryu=3 flight_command.all=8

`<character>` (or `all`, under any per-character setting) is a number in the shared
start command list (tools/start_commands.py): 1 half circle back + LP+HP, 2 back,
down, down-back + LP+HP, 3 half circle back + LK+HK, 4 back, down, down-back +
LK+HK, 5 quarter circle back + LK+HK, 6 quarter circle back + LP+HP, 7 half circle
forward + LP+HP, 8 half circle forward + LK+HK; 0, unless set, Flight's own
(quarter circle back + LK+HK). The same command starts and ends flight. It writes
the character's byte in the piece flight.command, which Flight's command check
reads while the game runs (tools/flight.py, flight.cmd), so it needs flight.core.
Speed-Up's default moves to back, down, down-back + LK+HK only for characters whose
flight command is quarter circle back + LK+HK or half circle back + LK+HK, which
holds its motion (tools/speed_up.py).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flight  # noqa: E402
import start_commands  # noqa: E402
from magic_rom_gen import slug  # noqa: E402

PIECE = 'flight.command'


def edits(params):
    return start_commands.edits(params, flight.IDS, slug, PIECE, 'flight_command')


def check_params():
    return start_commands.check_params(flight.IDS, slug)


def row_char_setting():
    """Flight's per-character menu on patch_notes.html (tools/patch_notes.py). The
    flyers' own flight is on Flight's command, which Flight replaces: not a clash."""
    m = start_commands.menu('flight_command', '', flight.IDS, slug, start_commands.FLIGHT,
                            lambda i: start_commands.FLIGHT)
    for i in flight.FLYERS:
        m['start']['moves'][slug(i)] = [n for n in m['start']['moves'][slug(i)] if n != start_commands.FLIGHT]
    return m
