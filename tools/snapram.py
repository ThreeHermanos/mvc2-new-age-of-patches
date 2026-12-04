"""Periodic RAM-region snapshots from Flycast.

  python tools/snapram.py NAME SECONDS START LEN [HZ]

Writes ram/NAME.snap: header <III start,len,count-placeholder>, then per sample
<d time> + LEN bytes. Flushes as it goes.
"""
import struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from flymem import Flycast, RAMDIR

name, secs, start, length = sys.argv[1], float(sys.argv[2]), int(sys.argv[3], 16), int(sys.argv[4], 16)
hz = float(sys.argv[5]) if len(sys.argv) > 5 else 15
fc = Flycast()
RAMDIR.mkdir(exist_ok=True)
n, end = 0, time.time() + secs
with open(RAMDIR / f'{name}.snap', 'wb') as out:
    out.write(struct.pack('<II', start, length))
    while time.time() < end:
        t = time.time()
        out.write(struct.pack('<d', t) + fc.read(start, length))
        n += 1
        out.flush()
        time.sleep(max(0, 1 / hz - (time.time() - t)))
print(f'{n} snapshots saved')
