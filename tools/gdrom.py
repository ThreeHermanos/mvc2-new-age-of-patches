"""GD-ROM (Redump bin/cue) helpers: read the ISO9660 filesystem in the
high-density track and write files back into raw 2352-byte Mode1 sectors
with correct EDC/ECC.

The high-density area starts at LBA 45000; ISO9660 extents on the disc are
absolute LBAs, so sector N of track 3 is LBA 45000 + N.
"""
import struct

SECTOR = 2352
DATA = 2048
HDR = 16          # 12 sync + 4 header bytes before user data
HD_BASE_LBA = 45000

# ---------------------------------------------------------------- EDC / ECC
_ecc_f = [0] * 256
_ecc_b = [0] * 256
_edc = [0] * 256
for _i in range(256):
    _j = (_i << 1) ^ (0x11D if _i & 0x80 else 0)
    _ecc_f[_i] = _j
    _ecc_b[_i ^ _j] = _i
    _e = _i
    for _ in range(8):
        _e = (_e >> 1) ^ (0xD8018001 if _e & 1 else 0)
    _edc[_i] = _e


def _edc_compute(data):
    edc = 0
    for b in data:
        edc = (edc >> 8) ^ _edc[(edc ^ b) & 0xFF]
    return edc


def _ecc_block(sec, major_count, minor_count, major_mult, minor_inc, dest):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = sec[0xC + index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = _ecc_f[a]
        a = _ecc_b[_ecc_f[a] ^ b]
        sec[dest + major] = a
        sec[dest + major + major_count] = a ^ b


def fix_mode1_sector(sec):
    """Recompute EDC + ECC of a raw Mode1 sector (bytearray of 2352) in place."""
    struct.pack_into('<I', sec, 0x810, _edc_compute(sec[0:0x810]))
    sec[0x814:0x81C] = b'\0' * 8
    _ecc_block(sec, 86, 24, 2, 86, 0x81C)   # P parity
    _ecc_block(sec, 52, 43, 86, 88, 0x8C8)  # Q parity


# ---------------------------------------------------------------- filesystem
class HDTrack:
    def __init__(self, path, mode='rb'):
        self.path = path
        self.f = open(path, mode)

    def close(self):
        self.f.close()

    def read_sector(self, n):
        self.f.seek(n * SECTOR + HDR)
        return self.f.read(DATA)

    def read_raw(self, n):
        self.f.seek(n * SECTOR)
        return bytearray(self.f.read(SECTOR))

    def ip_bin(self):
        return b''.join(self.read_sector(i) for i in range(16))

    def files(self):
        """Return {path: (lba, size)} for every file (paths like '/DIR/NAME.EXT')."""
        pvd = self.read_sector(16)
        if pvd[1:6] != b'CD001':
            raise ValueError('no ISO9660 volume descriptor in track')
        root = pvd[156:190]
        out = {}
        self.records = {}     # path -> (track sector, byte offset) of its directory record
        self._walk(struct.unpack_from('<I', root, 2)[0],
                   struct.unpack_from('<I', root, 10)[0], '/', out)
        return out

    def _walk(self, lba, size, prefix, out):
        data = b''.join(self.read_sector(lba - HD_BASE_LBA + i)
                        for i in range((size + DATA - 1) // DATA))
        i = 0
        while i < len(data):
            ln = data[i]
            if ln == 0:
                i = (i // DATA + 1) * DATA
                continue
            ext, = struct.unpack_from('<I', data, i + 2)
            sz, = struct.unpack_from('<I', data, i + 10)
            flags = data[i + 25]
            name = data[i + 33:i + 33 + data[i + 32]]
            rec = (lba - HD_BASE_LBA + i // DATA, i % DATA)
            i += ln
            if name in (b'\0', b'\1'):
                continue
            name = name.decode('ascii').split(';')[0]
            if flags & 2:
                self._walk(ext, sz, prefix + name + '/', out)
            else:
                out[prefix + name] = (ext, sz)
                self.records[prefix + name] = rec

    def read_file(self, lba, size):
        first = lba - HD_BASE_LBA
        n = (size + DATA - 1) // DATA
        return b''.join(self.read_sector(first + i) for i in range(n))[:size]

    def write_file(self, lba, alloc_size, data):
        """Overwrite a file's sectors in place. New data may be longer than the
        file but must fit its existing sector allocation; the directory record
        is not changed here (see set_size)."""
        if len(data) < alloc_size:
            raise ValueError(f'file shrank ({alloc_size} -> {len(data)}); not supported')
        room = (alloc_size + DATA - 1) // DATA * DATA
        if len(data) > room:
            raise ValueError(f'file grew past its last sector ({len(data)} > {room} bytes)')
        first = lba - HD_BASE_LBA
        changed = 0
        for i in range(0, len(data), DATA):
            chunk = data[i:i + DATA]
            raw = self.read_raw(first + i // DATA)
            new = chunk + raw[HDR + len(chunk):HDR + DATA]  # keep tail padding
            if raw[HDR:HDR + DATA] == new:
                continue
            raw[HDR:HDR + DATA] = new
            fix_mode1_sector(raw)
            self.f.seek((first + i // DATA) * SECTOR)
            self.f.write(raw)
            changed += 1
        return changed

    def set_size(self, path, size):
        """Set a file's size in its ISO9660 directory record (both-endian field)."""
        if not hasattr(self, 'records'):
            self.files()
        sec, off = self.records[path]
        raw = self.read_raw(sec)
        struct.pack_into('<I', raw, HDR + off + 10, size)
        struct.pack_into('>I', raw, HDR + off + 14, size)
        fix_mode1_sector(raw)
        self.f.seek(sec * SECTOR)
        self.f.write(raw)
