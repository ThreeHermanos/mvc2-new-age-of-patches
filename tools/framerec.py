"""Frame-exact recording of the 6 character structs from a running Flycast.

  python tools/framerec.py NAME SECONDS

Polls every ~1 ms and keeps one sample per game frame, keyed on the frame
counter at 0x8C268250. Missed frames are counted and reported.

ram/NAME.frm: repeated records of <I frame> + 6 * 0x5A4 bytes of character structs.
"""
import ctypes, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from flymem import Flycast, RAMDIR, CHAR_BASE, CHAR_SIZE, CHAR_COUNT

FRAME_CTR = 0x8C268250
SPAN = CHAR_BASE + CHAR_SIZE * CHAR_COUNT - FRAME_CTR  # counter and structs in one read

name, secs = sys.argv[1], float(sys.argv[2])
ctypes.windll.winmm.timeBeginPeriod(1)
fc = Flycast()
RAMDIR.mkdir(exist_ok=True)
n = missed = 0
last = None
end = time.time() + secs
with open(RAMDIR / f'{name}.frm', 'wb') as out:
    while time.time() < end:
        raw = fc.read(FRAME_CTR, SPAN)
        f = struct.unpack_from('<I', raw, 0)[0]
        if f != last:
            if last is not None and f > last + 1:
                missed += f - last - 1
            out.write(struct.pack('<I', f) + raw[CHAR_BASE - FRAME_CTR:])
            out.flush()
            last = f
            n += 1
        time.sleep(0.001)
print(f'{n} frames saved, {missed} missed')
