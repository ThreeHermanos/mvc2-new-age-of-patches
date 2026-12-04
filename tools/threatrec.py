"""Record proximity-guard threat lists + character structs from Flycast.

  python tools/threatrec.py NAME SECONDS [HZ]

ram/NAME.thr: per sample <d time> + chars (6*0x5A4) + lists 0x8C287AEC..0x8C287DE0
+ for every list entry 16 bytes at ptr+0 and 4 bytes at ptr+0x148.
Threat test (0x8C0529EC): entry+3 <= 4 and (entry+0x14A & 0xE0) >= 0x80.
"""
import struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from flymem import Flycast, RAMDIR

LISTS, LISTS_LEN = 0x8C287AEC, 0x8C287DE0 - 0x8C287AEC
CHARS, CHARS_LEN = 0x8C268340, 6 * 0x5A4

name, secs = sys.argv[1], float(sys.argv[2])
hz = float(sys.argv[3]) if len(sys.argv) > 3 else 60
fc = Flycast()
RAMDIR.mkdir(exist_ok=True)
n, end = 0, time.time() + secs
with open(RAMDIR / f'{name}.thr', 'wb') as out:
    while time.time() < end:
        t = time.time()
        chars = fc.read(CHARS, CHARS_LEN)
        lists = fc.read(LISTS, LISTS_LEN)
        extra = b''
        for side in range(2):
            cnt = lists[0x8C287DDE - LISTS + side]
            for i in range(min(cnt, 0x5E)):
                p = struct.unpack_from('<I', lists, side * 0x178 + i * 4)[0]
                if 0x8C000000 <= p < 0x8D000000:
                    extra += struct.pack('<I', p) + fc.read(p, 16) + fc.read(p + 0x148, 4)
        out.write(struct.pack('<dII', t, len(chars) + len(lists), len(extra)) + chars + lists + extra)
        n += 1
        out.flush()
        time.sleep(max(0, 1 / hz - (time.time() - t)))
print(f'{n} samples saved')
