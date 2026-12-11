"""Flight speed: the generator behind the Marvelous Mayhem feature `flight_speed`.

  python tools/mvc2.py build flight flight_speed.ryu=800 flight_speed.hulk=450

How fast a Flight character (tools/flight.py) moves while flying, per character:
flight_speed.<character>=N. The game's flight tick moves every flyer 600 a frame
(Storm, Magneto, Doom, Iron Man, War Machine, Dhalsim, M. Bison) except Sentinel,
800 (0x8C05AC22); those are the two named presets, the rest steps around them. Flight's
characters fly at 600 unless set here (Sentinel, picked for Flight, at his 800). The tick reads a u16 per character id from
flight's piece flight.speed, which this feature rewrites; it needs flight.core.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flight  # noqa: E402

MIN, MAX = 100, 2000
PRESETS = [['400', 400], ['500', 500], ['600 (most flyers)', flight.SPEED], ['700', 700],
           ['800 (Sentinel)', flight.SENTINEL_SPEED], ['1000', 1000]]


def edits(params):
    """{character: speed text} -> patch entries (file, address, old, new, where)."""
    out = []
    for k, text in params.items():
        i = flight.BY_SLUG.get(k)
        if i is None:
            sys.exit(f'flight_speed.{k}: not a Flight character (flight_speed.<character>=<{MIN}-{MAX}>)')
        try:
            v = int(text, 0)
        except ValueError:
            sys.exit(f'flight_speed.{k}={text}: expected a number from {MIN} to {MAX}')
        if not MIN <= v <= MAX:
            sys.exit(f'flight_speed.{k}={v}: must be {MIN} to {MAX} (600 is normal, 800 Sentinel\'s)')
        if v != flight.own_speed(i):
            out.append((flight.FILE, flight.Sym('flight.speed', 2 * i), struct.pack('<H', flight.own_speed(i)),
                        struct.pack('<H', v), f'flight_speed.{k}={v} (normal {flight.own_speed(i)})'))
    return out


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {flight.slug(i): str(MAX) for i in flight.IDS}


def row_char_setting():
    """Flight's per-character Speed menu on patch_notes.html (tools/patch_notes.py)."""
    return {'feature': 'flight_speed', 'suffix': '', 'name': 'Speed', 'default': flight.SPEED,
            'own': {flight.slug(i): flight.own_speed(i) for i in flight.FLYERS}, 'options': PRESETS}
