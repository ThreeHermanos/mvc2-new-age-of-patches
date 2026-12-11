"""Where the toolkit's folders are, and the game's own files for the generators.

The generators (tools/<name>.py that write patches) read the original game's
files. They come from game/ when it has them (python tools/mvc2.py extract puts
them there), else straight from the player's disc in rom/, so a player's build
needs nothing but the disc.

ROOT is the folder that holds rom/, patches/, build/ and mods/: the repository
when run with Python, the executable's folder in the release (mvc2.exe).
Standard library only, like mvc2.py.
"""
import sys
from pathlib import Path

FROZEN = getattr(sys, 'frozen', False)
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
NAME = 'Marvel vs. Capcom 2 (USA)'
ROM = ROOT / 'rom'                        # the player's own disc dump (not in git)
TRACKS = [ROM / f'{NAME} (Track {i}).bin' for i in (1, 2, 3)]
GAME = ROOT / 'game'                      # files extracted from the disc (not in git)
PATCHES = ROOT / 'patches'

_disc = None
_cache = {}


def read(name):
    """The original bytes of the disc file `name` (e.g. '1ST_READ.BIN')."""
    global _disc
    name = name.lstrip('/').upper()
    if name not in _cache:
        f = GAME / name
        if f.exists():
            _cache[name] = f.read_bytes()
        else:
            if _disc is None:
                if not TRACKS[2].exists():
                    raise FileNotFoundError(
                        f'{name}: not in game/, and the disc is not in rom/ '
                        f'({TRACKS[2].name} missing; see rom/README.md)')
                from gdrom import HDTrack
                t = HDTrack(TRACKS[2])
                _disc = (t, t.files())
            t, files = _disc
            if '/' + name not in files:
                raise FileNotFoundError(f'{name}: not on the disc')
            _cache[name] = t.read_file(*files['/' + name])
    return _cache[name]
