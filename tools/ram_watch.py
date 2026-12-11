"""Watch the RAM the map calls unused, while you play MvC2 in Flycast.

  python tools/ram_watch.py NAME [MINUTES] [--tripwire]

Writes ram/NAME.watch.txt (rewritten every few seconds, so stopping it any time
keeps what was seen) and prints each event as it happens. It waits for Flycast and
the game, and picks the game up again after a reset or a restart of Flycast.

What it watches, 4 times a second:
 - the unclaimed RAM 0x8C3539C0-0x8C420000 (after the last section, before the first
   character slot): every byte that is ever nonzero, and when it was first seen;
 - the modem caves (the modem library ranges of tools/caves.py): any change to
   their bytes in RAM;
 - how deep the main stack (0x8C00C000-0x8C00F400, filled with "SEGA" at boot) and
   the interrupt stack (0x8C1C9E00-0x8C1CBE00, zero-filled) ever went;
 - the game's state, to say when each thing happened: SystemWork's game_status
   (0x8C268254), the game mode (0x8C26828C), the fight's progress (vs_sys_work,
   0x8C2895F0) and the stage (0x8C26A95C).

--tripwire also fills each modem cave's copy in RAM (never the disc or a patch)
with a slide of NOPs into a stub that writes the cave's address to 0x8C41FFF0 and
then loops forever. If the game ever runs code in a cave it freezes there, and the
log names the cave. A read of a cave's bytes as data would see the NOPs instead and
may misbehave: that would show too. Only caves whose RAM still matches the disc
(the CRC in caves.py) are filled: a build that put feature code in one is left
alone there and the log says so. A reset reloads 1ST_READ.BIN, so the caves are
filled again each time the disc's bytes come back. Code run before the caves were
filled (the first moments after the program is loaded) is not covered.
Standard library only.
"""
import struct
import sys
import time
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from caves import FREE  # noqa: E402
import flymem  # noqa: E402

UNUSED = (0x8C3539C0, 0x8C420000)
STACK = (0x8C00C000, 0x8C00F400)
ISTACK = (0x8C1C9E00, 0x8C1CBE00)
MARKER = 0x8C41FFF0
SIG = 0x8C01000C          # 1ST_READ.BIN's start-up code: present once the game is loaded
MODEM = [(a, b, crc) for a, b, crc in FREE if 0x8C1742C0 <= a < 0x8C1C3F24]
HZ = 4
BLK = 0x1000


def tripwire(a, b):
    """A cave's bytes: NOPs down to a stub that stores the cave's address to MARKER and loops."""
    buf = bytearray(b'\x09\x00' * ((b - a) // 2))
    pool = (b - 8) & ~3
    code = pool - 10

    def movl(pc, target, rn):          # mov.l @(disp,PC),Rn
        disp = target - ((pc & ~3) + 4)
        assert disp % 4 == 0 and 0 <= disp // 4 < 256
        return 0xD000 | rn << 8 | disp // 4
    words = [movl(code, pool, 0), movl(code + 2, pool + 4, 1),
             0x2012,                   # mov.l r1,@r0
             0xAFFE, 0x0009]           # bra itself; nop
    struct.pack_into('<5H', buf, code - a, *words)
    struct.pack_into('<II', buf, pool - a, MARKER, a)
    if pool + 8 < b:                   # a last odd halfword: loop there too
        struct.pack_into('<H', buf, pool + 8 - a, 0xAFFE)
    return bytes(buf)


class Watch:
    def __init__(self, name, arm):
        self.out = flymem.RAMDIR / f'{name}.watch.txt'
        self.arm = arm
        self.t0 = time.time()
        self.events = []
        n = UNUSED[1] - UNUSED[0]
        self.mask = bytearray(n)       # bytes ever nonzero
        self.first = {}                # block -> (time, state) first seen nonzero
        self.cave = {a: 'waiting' for a, _, _ in MODEM}   # waiting / disc / armed / in use / written
        self.expect = {}
        self.stack_low = STACK[1]
        self.istack_low = ISTACK[1]
        self.state = None
        self.fc = None
        self.loaded = False
        self.tripped = None
        self.disc_sig = (flymem.ROOT / 'game' / '1ST_READ.BIN').read_bytes()[0x0C:0x40]

    def log(self, msg):
        line = f'{time.time() - self.t0:8.1f}s  {msg}'
        self.events.append(line)
        print(line, flush=True)

    def stamp(self):
        return f'{time.time() - self.t0:.1f}s ({self.state_text()})'

    def state_text(self):
        if not self.state:
            return 'not loaded'
        st, mode, vs, stage = self.state
        return f'game_status {st}, mode {mode}, fight step {vs}, stage {stage}'

    def attach(self):
        try:
            self.fc = flymem.Flycast()
            self.log(f'attached to Flycast (RAM at host {self.fc.ram:#x})')
        except SystemExit as e:
            self.fc = None
            return str(e)

    def sample(self):
        fc = self.fc
        if fc.read(SIG, len(self.disc_sig)) != self.disc_sig:
            if self.loaded:
                self.log('game not in RAM (reset or BIOS): waiting')
                self.cave = {a: 'waiting' for a in self.cave}
            self.loaded = False
            self.state = None
            return
        if not self.loaded:
            self.log('game in RAM')
        self.loaded = True

        st = struct.unpack('<i', fc.read(0x8C268254, 4))[0]
        mode = fc.read(0x8C26828C, 1)[0]
        vs = fc.read(0x8C2895F0, 1)[0]
        stage = fc.read(0x8C26A95C, 1)[0]
        if (st, mode, vs, stage) != self.state:
            self.state = (st, mode, vs, stage)
            self.log(f'state: {self.state_text()}')

        # the unclaimed RAM
        data = fc.read(UNUSED[0], UNUSED[1] - UNUSED[0])
        zero = bytes(BLK)
        for off in range(0, len(data), BLK):
            blk = data[off:off + BLK]
            if UNUSED[0] + off <= MARKER < UNUSED[0] + off + BLK:   # the tripwire's own marker
                m = MARKER - UNUSED[0] - off
                blk = blk[:m] + bytes(4) + blk[m + 4:]
            if blk == zero:
                continue
            old = self.mask[off:off + len(blk)]
            new = (int.from_bytes(old, 'little') | int.from_bytes(blk, 'little')).to_bytes(len(blk), 'little')
            if new != old:
                self.mask[off:off + len(blk)] = new
                if off not in self.first:
                    self.first[off] = self.stamp()
                    nz = [i for i, x in enumerate(blk) if x]
                    self.log(f'UNUSED RAM written: {UNUSED[0] + off + nz[0]:08X}..{UNUSED[0] + off + nz[-1]:08X} '
                             f'({len(nz)} nonzero bytes in this 4 KB block)')

        # the stacks
        s = fc.read(STACK[0], STACK[1] - STACK[0])
        for i in range(0, len(s) if s[:4] == b'SEGA' else 0, 4):   # b'SEGA' is 0x41474553
            if s[i:i + 4] != b'SEGA':
                if STACK[0] + i < self.stack_low:
                    self.stack_low = STACK[0] + i
                    self.log(f'main stack reached {self.stack_low:08X} ({STACK[1] - self.stack_low} of {STACK[1] - STACK[0]} bytes)')
                break
        s = fc.read(ISTACK[0], ISTACK[1] - ISTACK[0])
        nz = len(s) - len(s.lstrip(b'\0'))
        if ISTACK[0] + nz < self.istack_low:
            self.istack_low = ISTACK[0] + nz
            self.log(f'interrupt stack reached {self.istack_low:08X} ({ISTACK[1] - self.istack_low} of {ISTACK[1] - ISTACK[0]} bytes)')

        # the modem caves
        for a, b, crc in MODEM:
            got = fc.read(a, b - a)
            st_ = self.cave[a]
            disc = zlib.crc32(got) == crc
            if st_ in ('waiting', 'in use'):
                if disc:
                    if self.arm:
                        trap = tripwire(a, b)
                        fc.write(a, trap)
                        self.expect[a] = trap
                        self.cave[a] = 'armed'
                        self.log(f'cave {a:08X}-{b:08X}: tripwire armed')
                    else:
                        self.expect[a] = got
                        self.cave[a] = 'disc'
                elif st_ == 'waiting':
                    self.cave[a] = 'in use'
                    self.log(f'cave {a:08X}-{b:08X}: not the disc\'s bytes yet (still loading, or this build uses it)')
                continue
            if st_ == 'written':
                continue
            if got != self.expect[a]:
                if disc:
                    self.log(f'cave {a:08X}: back to the disc\'s bytes (a reset or a savestate): watching again')
                    self.cave[a] = 'waiting'
                    continue
                diff = [i for i in range(b - a) if got[i] != self.expect[a][i]]
                self.cave[a] = 'written'
                self.log(f'CAVE WRITTEN {a:08X}-{b:08X}: {len(diff)} bytes changed, first at {a + diff[0]:08X} '
                         f'({got[diff[0]:diff[0] + 8].hex(" ")})')

        if self.arm:
            hit = struct.unpack('<I', fc.read(MARKER, 4))[0]
            if hit and hit != self.tripped:
                self.tripped = hit
                self.log(f'TRIPWIRE: the game ran code in the cave at {hit:08X}')

    def report(self):
        lines = [f'ram_watch: {time.strftime("%Y-%m-%d %H:%M")}, {time.time() - self.t0:.0f} s, '
                 f'tripwires {"on" if self.arm else "off"}', '']
        runs, i, n = [], 0, len(self.mask)
        while i < n:
            if self.mask[i]:
                j = i
                while j < n and (self.mask[j] or any(self.mask[j:j + 16])):
                    j += 1
                runs.append((UNUSED[0] + i, UNUSED[0] + j))
                i = j
            else:
                i += 1
        lines.append(f'Unclaimed RAM {UNUSED[0]:08X}-{UNUSED[1]:08X}: '
                     + (f'{sum(1 for x in self.mask if x)} bytes ever nonzero, in {len(runs)} runs:' if runs else 'never written.'))
        for a, b in runs:
            off = (a - UNUSED[0]) // BLK * BLK
            lines.append(f'  {a:08X}-{b:08X}  first seen {self.first.get(off, "?")}')
        lines.append(f'Main stack lowest: {self.stack_low:08X} ({STACK[1] - self.stack_low} of {STACK[1] - STACK[0]} bytes)')
        lines.append(f'Interrupt stack lowest: {self.istack_low:08X} ({ISTACK[1] - self.istack_low} of {ISTACK[1] - ISTACK[0]} bytes)')
        lines.append('Modem caves:')
        for a, b, _ in MODEM:
            lines.append(f'  {a:08X}-{b:08X}  {self.cave[a]}')
        if self.arm:
            lines.append(f'Tripwire marker: {"cave " + format(self.tripped, "08X") if self.tripped else "never set"}')
        lines += ['', 'Events:'] + self.events
        self.out.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    name, minutes = args[0], float(args[1]) if len(args) > 1 else 60
    w = Watch(name, '--tripwire' in sys.argv)
    flymem.RAMDIR.mkdir(exist_ok=True)
    end, last_report, waited = time.time() + minutes * 60, 0, None
    w.log(f'watching for {minutes:g} min; tripwires {"on" if w.arm else "off"}; {len(MODEM)} modem caves')
    try:
        while time.time() < end:
            t = time.time()
            if w.fc is None:
                why = w.attach()
                if w.fc is None:
                    if why != waited:
                        w.log(f'waiting: {why}')
                        waited = why
                    time.sleep(1)
                    continue
            try:
                w.sample()
            except SystemExit as e:
                w.log(f'lost Flycast ({e}): waiting for it again')
                w.fc, w.loaded, w.state = None, False, None
                w.cave = {a: 'waiting' for a in w.cave}
            if t - last_report > 5:
                w.report()
                last_report = t
            time.sleep(max(0, 1 / HZ - (time.time() - t)))
    except KeyboardInterrupt:
        pass
    w.report()
    print(f'saved {w.out}')


if __name__ == '__main__':
    main()
