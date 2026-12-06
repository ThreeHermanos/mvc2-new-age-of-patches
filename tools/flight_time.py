"""Flight time: the generator behind the Marvelous Mayhem feature `flight_time`.

  python tools/mvc2.py build flight flight_time.frames=900

How long Flight (tools/flight.py) lasts, in frames. Without this feature it is
Magneto's 600. The flight start sets the timer from one 16-bit literal (label
flight.stamp:duration in flight's piece flight.stamp), which this feature
rewrites; it needs flight.core, whose patch puts that literal there. The timer
counts down with a 16-bit dt, so 1 to 32767 frames.

Frames are game frames, the unit the game's own flight timers count in, so a
length lasts as long as a flyer's with the same number at any game speed. At
turbo speed, the one most people play, the game runs about FPS = 75 of them a
real second (a play test: Magneto's 600 took 8 seconds, 1800 took 24), so times
shown to players are frames / 75, at turbo speed. Normal speed is slower (about
60 a second: Magneto's 600 is about 10 seconds there).

The game's own flyers, from their flight starts (S_PLxxA.BIN):
  Doom, Iron Man, War Machine  480 frames (about 6.4 s)
  Magneto                      600 frames (about 8 s)
  Storm, Sentinel              900 frames (about 12 s)
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flight  # noqa: E402

KEY = 'frames'
MIN, MAX = 1, 32767
FPS = 75                                       # game frames a real second at turbo speed (see above)
PRESETS = [['Doom, Iron Man, War Machine', 480], ['Magneto', 600], ['Storm, Sentinel', 900]]
ADDR = flight.Sym('flight.stamp:duration')   # the literal flight start loads (in flight's piece)


def edits(params):
    """{'frames': value text} -> patch entries (file, offset, old, new, where).
    No setting, or Magneto's 600, keeps flight.patch as it is."""
    for k in params:
        if k != KEY:
            sys.exit(f'flight_time.{k}: unknown setting (flight_time.{KEY}=<frames>)')
    if KEY not in params:
        return []
    text = params[KEY]
    try:
        v = int(text, 0)
    except ValueError:
        sys.exit(f'flight_time.{KEY}={text}: expected a number of frames from {MIN} to {MAX}')
    if not MIN <= v <= MAX:
        sys.exit(f'flight_time.{KEY}={v}: must be {MIN} to {MAX} frames (about 75 a second at turbo speed)')
    if v == flight.DURATION:
        return []
    return [(flight.FILE, ADDR, struct.pack('<H', flight.DURATION), struct.pack('<H', v),
             f'flight_time.{KEY}={v} (about {v / FPS:.1f} s at turbo speed; Magneto {flight.DURATION})')]


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {KEY: str(MAX)}


def row_setting():
    """The Flight row's 'Flight time' setting on patch_notes.html."""
    return {'feature': 'flight_time', 'key': KEY, 'name': 'Flight time', 'default': flight.DURATION,
            'min': MIN, 'max': MAX, 'fps': FPS, 'presets': PRESETS}
