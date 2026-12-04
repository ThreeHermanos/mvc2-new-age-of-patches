"""Read/write Dreamcast RAM inside a running Flycast process (Windows).

  python tools/flymem.py find                    locate emulated RAM
  python tools/flymem.py read ADDR [LEN]         hex dump (ADDR like 8C268340)
  python tools/flymem.py write ADDR HEXBYTES     poke bytes
  python tools/flymem.py snap NAME               save the 6 character structs to ram/NAME.bin
  python tools/flymem.py record NAME SECONDS     sample character structs every ~16ms to ram/NAME.rec
"""
import ctypes, ctypes.wintypes as wt, struct, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAMDIR = ROOT / 'ram'
RAM_SIZE = 0x1000000
CHAR_BASE, CHAR_SIZE, CHAR_COUNT = 0x8C268340, 0x5A4, 6

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
PROCESS_ALL = 0x0438  # VM_READ | VM_WRITE | VM_OPERATION | QUERY_INFORMATION


class MBI(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p),
                ('AllocationProtect', wt.DWORD), ('PartitionId', wt.WORD),
                ('RegionSize', ctypes.c_size_t), ('State', wt.DWORD),
                ('Protect', wt.DWORD), ('Type', wt.DWORD)]


k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]
k32.WriteProcessMemory.argtypes = k32.ReadProcessMemory.argtypes
k32.OpenProcess.restype = wt.HANDLE


def flycast_pid():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq flycast.exe', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if parts and parts[0].lower() == 'flycast.exe':
            return int(parts[1])
    sys.exit('flycast.exe is not running')


class Flycast:
    def __init__(self):
        self.h = k32.OpenProcess(PROCESS_ALL, False, flycast_pid())
        if not self.h:
            sys.exit(f'OpenProcess failed ({ctypes.get_last_error()})')
        self.ram = self._find_ram()

    def _rpm(self, addr, n):
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
            return None
        return buf.raw[:got.value]

    def _find_ram(self):
        # 1ST_READ.BIN's startup code sits at RAM offset 0x10000.
        sig = (ROOT / 'game' / '1ST_READ.BIN').read_bytes()[0x0C:0x40]
        mbi, addr = MBI(), 0
        while k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            base, size = mbi.BaseAddress or 0, mbi.RegionSize
            if mbi.State == 0x1000 and size >= RAM_SIZE and mbi.Protect & 0x66:  # committed, readable
                for off in range(0, size - RAM_SIZE + 1, RAM_SIZE):
                    if self._rpm(base + off + 0x1000C, len(sig)) == sig:
                        return base + off
            addr = base + size
        sys.exit('Dreamcast RAM not found: is MvC2 booted in Flycast?')

    def host(self, dc_addr):
        return self.ram + (dc_addr & 0x00FFFFFF)

    def read(self, dc_addr, n):
        d = self._rpm(self.host(dc_addr), n)
        if d is None:
            sys.exit('read failed')
        return d

    def write(self, dc_addr, data):
        got = ctypes.c_size_t()
        if not k32.WriteProcessMemory(self.h, ctypes.c_void_p(self.host(dc_addr)), data, len(data),
                                      ctypes.byref(got)):
            sys.exit('write failed')

    def chars(self):
        return self.read(CHAR_BASE, CHAR_SIZE * CHAR_COUNT)


def hexdump(addr, d):
    for i in range(0, len(d), 16):
        row = d[i:i + 16]
        print(f'{addr + i:08X}: {row.hex(" ")}')


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    fc = Flycast()
    if cmd == 'find':
        print(f'Dreamcast RAM at host {fc.ram:#x}')
    elif cmd == 'read':
        a = int(args[0], 16)
        hexdump(a, fc.read(a, int(args[1], 16) if len(args) > 1 else 0x100))
    elif cmd == 'write':
        fc.write(int(args[0], 16), bytes.fromhex(args[1]))
    elif cmd == 'snap':
        RAMDIR.mkdir(exist_ok=True)
        (RAMDIR / f'{args[0]}.bin').write_bytes(fc.chars())
        print('saved')
    elif cmd == 'record':
        # record NAME SECONDS [ADDR HEX ...]  -- optional ADDR/HEX pairs are re-written
        # every sample (e.g. pin a health value). Data is flushed as it goes, so
        # stopping early keeps what was captured.
        RAMDIR.mkdir(exist_ok=True)
        holds = [(int(a, 16), bytes.fromhex(h)) for a, h in zip(args[2::2], args[3::2])]
        end, n = time.time() + float(args[1]), 0
        with open(RAMDIR / f'{args[0]}.rec', 'wb') as out:
            while time.time() < end:
                for a, h in holds:
                    fc.write(a, h)
                out.write(struct.pack('<d', time.time()) + fc.chars())
                n += 1
                if n % 200 == 0:
                    out.flush()
                time.sleep(0.004)
        print(f'{n} samples saved')
    elif cmd == 'recglobal':
        # recglobal NAME SECONDS ADDR LEN -- like record, but each sample also
        # appends LEN bytes of RAM from ADDR (e.g. the game-state block).
        RAMDIR.mkdir(exist_ok=True)
        gaddr, glen = int(args[2], 16), int(args[3], 16)
        end, n = time.time() + float(args[1]), 0
        with open(RAMDIR / f'{args[0]}.recg', 'wb') as out:
            out.write(struct.pack('<II', gaddr, glen))
            while time.time() < end:
                out.write(struct.pack('<d', time.time()) + fc.chars() + fc.read(gaddr, glen))
                n += 1
                if n % 200 == 0:
                    out.flush()
                time.sleep(0.004)
        print(f'{n} samples saved')
