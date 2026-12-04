"""Frame-exact recording of the character structs plus the proximity-guard threat lists.

  python tools/objrec.py NAME SECONDS

Like framerec.py (one record per game frame, keyed on the frame counter at
0x8C268250), but each record also holds the two threat lists at 0x8C287AEC
(0x178 bytes per side, counts at 0x8C287DDE) and the first OBJ bytes of every
object they point to. Threat test (0x8C0529EC): obj+3 <= 4 and
(obj+0x14A & 0xE0) >= 0x80.

ram/NAME.obj, per record:
  <I frame> <I n_objs> chars (6 * 0x5A4) lists (0x8C287DE0 - 0x8C287AEC)
  n_objs * (<I addr> + OBJ bytes)
"""
import ctypes, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from flymem import Flycast, RAMDIR, CHAR_BASE, CHAR_SIZE, CHAR_COUNT

FRAME_CTR = 0x8C268250
SPAN = CHAR_BASE + CHAR_SIZE * CHAR_COUNT - FRAME_CTR
LISTS, LISTS_LEN = 0x8C287AEC, 0x8C287DE0 - 0x8C287AEC
OBJ = 0x200

name, secs = sys.argv[1], float(sys.argv[2])
ctypes.windll.winmm.timeBeginPeriod(1)
fc = Flycast()
RAMDIR.mkdir(exist_ok=True)
n = missed = 0
last = None
end = time.time() + secs
with open(RAMDIR / f'{name}.obj', 'wb') as out:
    while time.time() < end:
        raw = fc.read(FRAME_CTR, SPAN)
        f = struct.unpack_from('<I', raw, 0)[0]
        if f != last:
            lists = fc.read(LISTS, LISTS_LEN)
            objs = []
            for side in range(2):
                cnt = lists[0x8C287DDE - LISTS + side]
                for i in range(min(cnt, 0x5E)):
                    p = struct.unpack_from('<I', lists, side * 0x178 + i * 4)[0]
                    if 0x8C000000 <= p < 0x8D000000:
                        objs.append(struct.pack('<I', p) + fc.read(p, OBJ))
            if last is not None and f > last + 1:
                missed += f - last - 1
            out.write(struct.pack('<II', f, len(objs)) + raw[CHAR_BASE - FRAME_CTR:] + lists + b''.join(objs))
            out.flush()
            last = f
            n += 1
        time.sleep(0.001)
print(f'{n} frames saved, {missed} missed')
