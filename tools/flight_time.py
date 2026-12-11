"""Flight time: the generator behind the Marvelous Mayhem feature `flight_time`.

  python tools/mvc2.py build flight flight_time.ryu=900 flight_time.hulk=480
  python tools/mvc2.py build flight flight_time.frames=900      # everyone

How long Flight (tools/flight.py) lasts, in frames, per character:
flight_time.<character>=N, or flight_time.frames=N for every Flight character (a
character's own setting wins). Without it, Magneto's 600; the six who already fly
(flight.OWN_TIME) start on their own. The flight start sets the timer from the
character's u16 in flight's piece flight.time, which this feature rewrites; it
needs flight.core. The timer counts down with a 16-bit dt, so 1 to 32767 frames.

Frames are game frames, the unit the game's own flight timers count in, so a
length lasts as long as a flyer's with the same number at any game speed. At
turbo speed, the one most people play, the game runs about FPS = 75 of them a
real second (a play test: Magneto's 600 took 8 seconds, 1800 took 24), so times
shown to players are frames / 75, at turbo speed. Normal speed is slower (about
60 a second: Magneto's 600 is about 10 seconds there).

The game's own flyers, from their flight starts (S_PLxxA.BIN), are the presets:
  Doom, Iron Man, War Machine  480 frames (about 6.4 s)
  Magneto, Dhalsim, M. Bison   600 frames (about 8 s)
  Storm, Sentinel              900 frames (about 12 s)
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flight  # noqa: E402

KEY = 'frames'                                 # flight_time.frames=N: everyone
MIN, MAX = 1, 32767
FPS = 75                                       # game frames a real second at turbo speed (see above)
PRESETS = [['Doom, Iron Man, War Machine', 480], ['Magneto, Dhalsim, M. Bison', 600],
           ['Storm, Sentinel', 900]]


def value(k, text):
    try:
        v = int(text, 0)
    except ValueError:
        sys.exit(f'flight_time.{k}={text}: expected a number of frames from {MIN} to {MAX}')
    if not MIN <= v <= MAX:
        sys.exit(f'flight_time.{k}={v}: must be {MIN} to {MAX} frames (about 75 a second at turbo speed)')
    return v


def edits(params):
    """{'frames' or character: value text} -> patch entries (file, address, old, new, where)."""
    want = {}
    if KEY in params:
        v = value(KEY, params[KEY])
        want = {i: v for i in flight.IDS}
    for k, text in params.items():
        if k == KEY:
            continue
        i = flight.BY_SLUG.get(k)
        if i is None:
            sys.exit(f'flight_time.{k}: not a Flight character (flight_time.<character>=<frames>, '
                     f'flight_time.{KEY}=<frames> for everyone)')
        want[i] = value(k, text)
    out = []
    for i, v in sorted(want.items()):
        if v != flight.own_time(i):
            out.append((flight.FILE, flight.Sym('flight.time', 2 * i), struct.pack('<H', flight.own_time(i)),
                        struct.pack('<H', v), f'flight_time.{flight.slug(i)}={v} (about {v / FPS:.1f} s at '
                        f'turbo speed; normally {flight.own_time(i)})'))
    return out


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {flight.slug(i): str(MAX) for i in flight.IDS}


def row_char_setting():
    """Flight's per-character Flight time menu on patch_notes.html (tools/patch_notes.py)."""
    return {'feature': 'flight_time', 'suffix': '', 'name': 'Flight time', 'default': flight.DURATION,
            'own': {flight.slug(i): flight.own_time(i) for i in flight.OWN_TIME},
            'options': [[f'{v} (~{v / FPS:.1f} s)'.replace('.0 s', ' s'), v] for who, v in PRESETS],
            'custom': [MIN, MAX]}
