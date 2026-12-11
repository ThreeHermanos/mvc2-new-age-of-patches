"""Flight takeoff: the generator behind the Marvelous Mayhem feature `flight_takeoff`.

  python tools/mvc2.py build flight flight_takeoff.ryu=hold flight_takeoff.ryu_frames=24

A Flight character's (tools/flight.py) takeoff, per character:
  flight_takeoff.<character>=cancel    Sentinel's (the default): a button pressed
                                       from about halfway ends it and acts
  flight_takeoff.<character>=hold      the whole takeoff plays; no press ends it
  flight_takeoff.<character>=instant   no takeoff: flying at once
  flight_takeoff.<character>_frames=N  how long it lasts, 4 to 48 frames (Sentinel's
                                       16); it rises as high either way
The length presets are the game's own flyers' takeoffs, counted the same way
(frames after the first): Iron Man 10, War Machine 13, Doom 14, Sentinel 16,
Dhalsim and M. Bison 19, Magneto 24, Storm 36. Each of those but Sentinel's ends
with its takeoff animation (animation 26 in PLxx_DAT.BIN; Magneto's 25 frames
matched a recording) or, Storm's, a 36-frame count (S_PL2AA.BIN 0x192C); Sentinel's
ends on its rise speed. The rise here stays Sentinel's height whatever the length.
The six who already fly start on their own length (flight.OWN_TAKEOFF; Sentinel's
cancellable, the others' animations take no press, so No cancel), as does a
setting left out. Each character's takeoff is a 16-byte record in flight's piece
flight.takeoff (flight.takeoff_record), which this feature rewrites; it needs
flight.core.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flight  # noqa: E402

MIN, MAX = 4, 48
FRAMES = '_frames'
PRESETS = [['10 (Iron Man)', 10], ['13 (War Machine)', 13], ['14 (Doom)', 14],
           ['16 (Sentinel)', flight.TAKEOFF_FRAMES], ['19 (Dhalsim, Bison)', 19],
           ['24 (Magneto)', 24], ['36 (Storm)', 36]]


def edits(params):
    """{character: kind, character_frames: frames} -> patch entries."""
    kind, frames = {}, {}
    for k, text in params.items():
        name, want = (k[:-len(FRAMES)], frames) if k.endswith(FRAMES) else (k, kind)
        if name not in flight.BY_SLUG:
            sys.exit(f'flight_takeoff.{k}: not a Flight character (flight_takeoff.<character>='
                     f'{"|".join(flight.KINDS)}, flight_takeoff.<character>{FRAMES}=<{MIN}-{MAX}>)')
        if want is kind:
            if text not in flight.KINDS:
                sys.exit(f'flight_takeoff.{k}={text}: expected one of {", ".join(flight.KINDS)}')
            kind[name] = text
        else:
            try:
                v = int(text, 0)
            except ValueError:
                sys.exit(f'flight_takeoff.{k}={text}: expected a number of frames, {MIN} to {MAX}')
            if not MIN <= v <= MAX:
                sys.exit(f'flight_takeoff.{k}={v}: must be {MIN} to {MAX} frames (Sentinel\'s is 16)')
            frames[name] = v
    out = []
    for name in sorted(set(kind) | set(frames)):
        i = flight.BY_SLUG[name]
        own_kind, own_frames = flight.own_takeoff(i)
        default = flight.takeoff_record(own_kind, own_frames)
        k, n = kind.get(name, own_kind), frames.get(name, own_frames)
        new = flight.takeoff_record(k, n)
        if new != default:
            out.append((flight.FILE, flight.Sym('flight.takeoff', 16 * i), default, new,
                        f'flight_takeoff.{name}={k}, {n} frames'))
    return out


def check_params():
    """Settings that write every byte this generator can, for `mvc2.py check`."""
    p = {flight.slug(i): 'hold' for i in flight.IDS}
    p.update({flight.slug(i) + FRAMES: str(MAX) for i in flight.IDS})
    return p


def row_char_settings():
    """Flight's per-character Takeoff menus on patch_notes.html (tools/patch_notes.py)."""
    own = {flight.slug(i): flight.own_takeoff(i) for i in flight.OWN_TAKEOFF}
    return [{'feature': 'flight_takeoff', 'suffix': '', 'name': 'Takeoff', 'default': 'cancel',
             'own': {c: k for c, (k, _) in own.items()},
             'options': [['Cancellable', 'cancel'], ['No cancel', 'hold'], ['Instant', 'instant']]},
            {'feature': 'flight_takeoff', 'suffix': FRAMES, 'name': 'Takeoff length',
             'default': flight.TAKEOFF_FRAMES, 'own': {c: n for c, (_, n) in own.items()},
             'options': PRESETS}]
