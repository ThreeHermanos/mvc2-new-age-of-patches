"""Dreamcast VMU image tool (Flycast vmu_save_*.bin = raw 128 KB VMU flash).

  python tools/vmu.py list VMU.bin
  python tools/vmu.py import VMU.bin SAVE.dci     add/replace a .dci save (backup made first)
  python tools/vmu.py export VMU.bin NAME OUT.dci
"""
import shutil, struct, sys, time
from pathlib import Path

BLK = 512
ROOT_BLK, FREE, END = 255, 0xFFFC, 0xFFFA
TYPES = {0x33: 'data', 0xCC: 'game'}


def swap32(b):
    """DCI stores file data with every 4-byte word byte-reversed."""
    return b''.join(b[i:i + 4][::-1] for i in range(0, len(b), 4))


class VMU:
    def __init__(self, path):
        self.path = Path(path)
        self.d = bytearray(self.path.read_bytes())
        assert len(self.d) == 128 * 1024, 'not a 128 KB VMU image'
        r = self.blk(ROOT_BLK)
        self.fat_blk, self.fat_size, self.dir_blk, self.dir_size, self.user_blocks = \
            (struct.unpack_from('<H', r, o)[0] for o in (0x46, 0x48, 0x4A, 0x4C, 0x50))

    def blk(self, n):
        return self.d[n * BLK:(n + 1) * BLK]

    def fat(self, n):
        return struct.unpack_from('<H', self.d, self.fat_blk * BLK + n * 2)[0]

    def set_fat(self, n, v):
        struct.pack_into('<H', self.d, self.fat_blk * BLK + n * 2, v)

    def dir_slots(self):
        for i in range(self.dir_size):
            base = (self.dir_blk - i) * BLK
            for j in range(16):
                yield base + j * 32

    def entries(self):
        for off in self.dir_slots():
            e = self.d[off:off + 32]
            if e[0] in TYPES:
                yield off, e

    def chain(self, first):
        out, b = [], first
        while b != END:
            out.append(b)
            b = self.fat(b)
            if len(out) > 256:
                raise ValueError('FAT loop')
        return out

    def free_user_blocks(self):
        return [b for b in range(self.user_blocks - 1, -1, -1) if self.fat(b) == FREE]

    def delete(self, off, e):
        for b in self.chain(struct.unpack_from('<H', e, 2)[0]):
            self.set_fat(b, FREE)
        self.d[off:off + 32] = b'\0' * 32

    def add(self, entry, data):
        nblocks = struct.unpack_from('<H', entry, 0x18)[0]
        assert len(data) == nblocks * BLK, 'data size does not match block count'
        free = self.free_user_blocks()            # data files go top-down from block 199
        if len(free) < nblocks:
            sys.exit(f'not enough free blocks ({len(free)} < {nblocks})')
        slot = next((o for o in self.dir_slots() if self.d[o] == 0), None)
        if slot is None:
            sys.exit('directory full')
        blocks = free[:nblocks]
        for i, b in enumerate(blocks):
            self.d[b * BLK:(b + 1) * BLK] = data[i * BLK:(i + 1) * BLK]
            self.set_fat(b, blocks[i + 1] if i + 1 < len(blocks) else END)
        e = bytearray(entry)
        struct.pack_into('<H', e, 2, blocks[0])
        self.d[slot:slot + 32] = e

    def save(self):
        self.path.write_bytes(self.d)


def name_of(e):
    return e[4:16].decode('ascii', 'replace').rstrip('\0 ')


def cmd_list(v):
    for off, e in v.entries():
        first, size = struct.unpack_from('<H', e, 2)[0], struct.unpack_from('<H', e, 0x18)[0]
        ts = e[0x10:0x18].hex()
        print(f'{TYPES[e[0]]:5} {name_of(e):12} {size:3} blocks  first={first:3}  stamp={ts}')
    print(f'{len(v.free_user_blocks())} free blocks')


if __name__ == '__main__':
    cmd, vmu_path = sys.argv[1], sys.argv[2]
    v = VMU(vmu_path)
    if cmd == 'list':
        cmd_list(v)
    elif cmd == 'import':
        dci = Path(sys.argv[3]).read_bytes()
        entry, data = dci[:32], swap32(dci[32:])
        if entry[0] != 0x33:
            sys.exit('only data saves (type 0x33) are supported')
        for off, e in list(v.entries()):
            if name_of(e) == name_of(entry):
                print(f'replacing existing {name_of(e)}')
                v.delete(off, e)
        bak = Path(vmu_path).with_suffix(f'.bak-{time.strftime("%Y%m%d-%H%M%S")}.bin')
        shutil.copyfile(vmu_path, bak)
        v.add(entry, data)
        v.save()
        print(f'imported {name_of(entry)} (backup: {bak.name})')
        cmd_list(v)
    elif cmd == 'export':
        for off, e in v.entries():
            if name_of(e) == sys.argv[3]:
                data = b''.join(v.blk(b) for b in v.chain(struct.unpack_from('<H', e, 2)[0]))
                out = bytearray(e)
                struct.pack_into('<H', out, 2, 0)
                Path(sys.argv[4]).write_bytes(bytes(out) + swap32(data))
                print('exported')
                break
        else:
            sys.exit('not found')
