"""Flight time: the generator behind the Marvelous Mayhem feature `flight_time`.

  python tools/mvc2.py build flight flight_time.frames=900

How long Flight (tools/flight.py) lasts, in frames. Without this feature it is
Magneto's 600. The flight start sets the timer from one 16-bit literal (KDUR in
flight.py's code_stamp), which this feature rewrites; it needs flight.core, whose
patch puts that literal there. The timer counts down with a 16-bit dt, so 1 to
32767 frames (about 9 minutes at 60 frames a second).

The game's own flyers, from their flight starts (S_PLxxA.BIN):
  Doom, Iron Man, War Machine  480 frames (8 s)
  Magneto                      600 frames (10 s)
  Storm, Sentinel              900 frames (15 s)
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flight  # noqa: E402

KEY = 'frames'
MIN, MAX = 1, 32767
PRESETS = [['Doom, Iron Man, War Machine', 480], ['Magneto', 600], ['Storm, Sentinel', 900]]
ADDR = flight.code_stamp()[1]['KDUR']          # the literal flight start loads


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
        sys.exit(f'flight_time.{KEY}={v}: must be {MIN} to {MAX} frames (60 = 1 second)')
    if v == flight.DURATION:
        return []
    return [(flight.FILE, ADDR - flight.LOAD, struct.pack('<H', flight.DURATION), struct.pack('<H', v),
             f'flight_time.{KEY}={v} ({v / 60:.1f} s; Magneto {flight.DURATION})')]


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    return {KEY: str(MAX)}


def row_setting():
    """The Flight row's 'Flight time' setting on patch_notes.html."""
    return {'feature': 'flight_time', 'key': KEY, 'name': 'Flight time', 'default': flight.DURATION,
            'min': MIN, 'max': MAX, 'presets': PRESETS}
