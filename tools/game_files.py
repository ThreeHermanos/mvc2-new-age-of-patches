"""Where the toolkit's folders are, and the game's own files for the generators.

The generators (tools/<name>.py that write patches) read the original game's
files. They come from game/ when it has them (python tools/mvc2.py extract puts
them there), else straight from the player's disc in rom/, so a player's build
needs nothing but the disc.

ROOT is the folder that holds rom/, patches/, build/ and mods/: the repository
when run with Python, the executable's folder in the release (mvc2-nap.exe).
The disc is rom/'s, named as Redump names it (TRACK_NAMES), unless use_disc()
points at a .cue somewhere else (the patcher window does). Standard library
only, like mvc2.py.
"""
import sys
from pathlib import Path

FROZEN = getattr(sys, 'frozen', False)
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
NAME = 'Marvel vs. Capcom 2 (USA)'
ROM = ROOT / 'rom'                        # the player's own disc dump (not in git)
TRACK_NAMES = [f'{NAME} (Track {i}).bin' for i in (1, 2, 3)]   # Redump's names
TRACKS = [ROM / n for n in TRACK_NAMES]
GAME = ROOT / 'game'                      # files extracted from the disc (not in git)
PATCHES = ROOT / 'patches'

_disc = None
_cache = {}


class DiscError(Exception):
    pass


def cue_tracks(cue):
    """The track files a .cue lists, in order. Raises DiscError if it isn't a
    .cue of three tracks (the Redump dump of the game)."""
    cue = Path(cue)
    if cue.suffix.lower() != '.cue':
        raise DiscError(f'{cue.name}: the disc is chosen by its .cue file (a Redump dump: '
                        'one .cue and three .bin tracks).'
                        + (' .gdi, .cdi and .chd images are not supported.'
                           if cue.suffix.lower() in ('.gdi', '.cdi', '.chd') else ''))
    try:
        text = cue.read_text(encoding='utf-8', errors='replace')
    except OSError as e:
        raise DiscError(f'{cue.name}: can\'t be read ({e.strerror})')
    names = [line.split('"')[1] for line in text.splitlines()
             if line.strip().upper().startswith('FILE') and line.count('"') >= 2]
    if len(names) != 3:
        raise DiscError(f'{cue.name} lists {len(names)} track file(s); the Redump dump of '
                        f'{NAME} has 3')
    return [cue.parent / n for n in names]


def use_disc(cue):
    """Read the disc from the tracks this .cue lists, wherever they are."""
    global ROM, TRACKS, _disc
    TRACKS = cue_tracks(cue)
    ROM = Path(cue).parent
    _disc = None
    _cache.clear()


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
