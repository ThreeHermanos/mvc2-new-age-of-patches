"""Free space in 1ST_READ.BIN for Marvelous Mayhem code, and the linker that places
code there when a build runs.

  python tools/caves.py           how much space there is, and what each feature takes

Code a feature adds (Flight, Parry, Universal Cancel, the Magic ROM and air dash
code) is written in its patch as pieces: blocks of bytes with no fixed address.
The build places only the chosen features' pieces into the FREE ranges below, then
fills in every address that points at a piece. So a selection only needs its own
pieces to fit, not every feature's at once.

A patch writes a piece like this (tools/<generator>.py writes these; see
patches/README.md):

  piece flight.gate @8C11FBA0      # optional @address: where it goes if that space is free
  label flight.gate:part2 +0034    # a name for an offset inside it
  +0000  22 90 ec 01 {flight.data} 1d 8b ...
  8C053D0C  2e 01 05 8c -> {flight.gate}       # a fixed edit pointing at a piece
  flight.data+05  00 -> 5a                     # an edit inside a piece

{name} and {name+N} / {name-N} are a piece's (or label's) address as 4 bytes;
{bra name} is a 2-byte bra to it (the two pieces must end up within 4 KB), and
{bt name}, {bf name}, {bt/s name}, {bf/s name} a conditional branch (within 256
bytes). A piece
can move by multiples of 4 bytes (its code's PC-relative loads stay right), so it
is placed at an address with the same remainder mod 4 as its @address (0 if none).

Pieces with an @address go there when the space is free, so the layouts that were
play-tested stay as they were. The rest are packed into what is left, biggest
first, each into the free run it fills best. The same selection always gets the
same layout.

FREE: unused parts of 1ST_READ.BIN. "tripwire-tested": library code nothing on
the disc refers to, which ran in no part of a long play test with a freeze-and-report
stub in each block (see tools/README.md). "in use": the stretches the features
were first placed in, found unused the same way. Each range carries the CRC-32 of
the original disc's bytes there, which the build checks before writing into it.
Adding space is adding ranges here. The modem library ranges (the US game dropped
network play; its entry, the network init 0x8C1289B4, is called by nothing, and the
modem's RAM stays zero) are cleared by a reference closure over the whole file and
live RAM reads, and by a tripwire play test in RAM: tools/ram_watch.py --tripwire
filled each range's copy in RAM with a NOP slide into a freeze-and-report stub, and
on 2026-12-11 none ran through the attract, menus, shop, VMU, arcade, training and 2P
versus ("tripwire-tested (RAM)"; docs/memory-layout.md). Code run in the moments
after the program loads, before the stubs go in, is not covered.
"""
import struct
import sys
import zlib

FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000

FREE = [
    (0x8C11B42E, 0x8C11B478, 0x03C0A5EB),   #   74  tripwire-tested
    (0x8C11B4A4, 0x8C11B570, 0x8C46D102),   #  204  tripwire-tested
    (0x8C11B5AC, 0x8C11B5FA, 0xC0B3922B),   #   78  tripwire-tested
    (0x8C11C034, 0x8C11C056, 0xBE88600E),   #   34  tripwire-tested
    (0x8C11C73A, 0x8C11C77A, 0x37678CD9),   #   64  tripwire-tested
    (0x8C11C822, 0x8C11C83E, 0x27B7C111),   #   28  tripwire-tested
    (0x8C11CB4A, 0x8C11CB68, 0xA0463558),   #   30  tripwire-tested
    (0x8C11D320, 0x8C11D378, 0x7A288987),   #   88  in use: flight CODE3
    (0x8C11D470, 0x8C11D4AA, 0xBE7BC2B5),   #   58  in use: flight CODE4; tripwire-tested
    (0x8C11D5CA, 0x8C11D606, 0x59F03423),   #   60  tripwire-tested
    (0x8C11DB52, 0x8C11DBA0, 0x74CA9FD2),   #   78  tripwire-tested
    (0x8C11DF14, 0x8C11DF2C, 0x21F901D1),   #   24  tripwire-tested
    (0x8C11DF3A, 0x8C11DF86, 0x3A01F4FA),   #   76  tripwire-tested
    (0x8C11E054, 0x8C11E0A0, 0x806300A5),   #   76  tripwire-tested
    (0x8C11E148, 0x8C11E160, 0x03E085FF),   #   24  tripwire-tested
    (0x8C11E2B4, 0x8C11E2D2, 0xC02CC440),   #   30  in use: uc TABLE; tripwire-tested
    (0x8C11E4A6, 0x8C11E4D6, 0xBFEA4128),   #   48  tripwire-tested
    (0x8C11E4E6, 0x8C11E510, 0x4A240D87),   #   42  tripwire-tested
    (0x8C11E656, 0x8C11E680, 0xE17EE090),   #   42  in use: parry TABLE
    (0x8C11EA1C, 0x8C11EA72, 0xAF11991A),   #   86  in use: flight DATA; tripwire-tested
    (0x8C11EC56, 0x8C11EC82, 0xEE1220EB),   #   44  tripwire-tested
    (0x8C11F370, 0x8C11F414, 0xBADF3A8D),   #  164  tripwire-tested
    (0x8C11F4F4, 0x8C11F530, 0xFF40D727),   #   60  tripwire-tested
    (0x8C11F590, 0x8C11F658, 0xF2F91837),   #  200  in use: flight CODE2; tripwire-tested
    (0x8C11F70C, 0x8C11F786, 0x7C083A4B),   #  122  tripwire-tested
    (0x8C11F7B0, 0x8C11F7CA, 0x6D25C6DC),   #   26  in use: flight CODE7
    (0x8C11F888, 0x8C11F8A8, 0x81CA8440),   #   32  tripwire-tested
    (0x8C11F928, 0x8C11F966, 0x099E3D79),   #   62  tripwire-tested
    (0x8C11FAF0, 0x8C11FB64, 0xC0383F41),   #  116  in use: flight CODE6
    (0x8C11FBA0, 0x8C11FC0E, 0xF76A026C),   #  110  in use: flight CODE1
    (0x8C11FC34, 0x8C11FC90, 0x924878FF),   #   92  in use: uc CODE3; tripwire-tested
    (0x8C11FEF0, 0x8C11FF34, 0xAE1547DD),   #   68  tripwire-tested
    (0x8C120680, 0x8C1207F0, 0x37567B4B),   #  368  in use: magic CAVE
    (0x8C1209D4, 0x8C120A4C, 0xBA88E8FE),   #  120  tripwire-tested
    (0x8C120A68, 0x8C120AC8, 0x7DB6BC3D),   #   96  tripwire-tested
    (0x8C120C64, 0x8C120C9C, 0x5C42D260),   #   56  tripwire-tested
    (0x8C120D24, 0x8C120D58, 0x4359C238),   #   52  tripwire-tested
    (0x8C120DE4, 0x8C120E18, 0x7D01C499),   #   52  tripwire-tested
    (0x8C12101C, 0x8C121080, 0x3B9C0CD4),   #  100  tripwire-tested
    (0x8C121170, 0x8C1211BC, 0xDCC30C9E),   #   76  tripwire-tested
    (0x8C1211D8, 0x8C121200, 0x1A97CB8E),   #   40  tripwire-tested
    (0x8C1212C0, 0x8C1212DC, 0xBEC3BA36),   #   28  tripwire-tested
    (0x8C121350, 0x8C1213F0, 0x13CB93C5),   #  160  in use: uc CODE1; tripwire-tested
    (0x8C1214D4, 0x8C12152C, 0xB6C17F07),   #   88  tripwire-tested
    (0x8C122632, 0x8C12264C, 0xDF0CF739),   #   26  tripwire-tested
    (0x8C122668, 0x8C1226D8, 0x765739ED),   #  112  tripwire-tested
    (0x8C122BA4, 0x8C122BD4, 0x5C1A4712),   #   48  tripwire-tested
    (0x8C123006, 0x8C123058, 0x49F5585C),   #   82  tripwire-tested
    (0x8C1232C6, 0x8C1232E4, 0xCECF4518),   #   30  tripwire-tested
    (0x8C1232E6, 0x8C12332A, 0xAC452E58),   #   68  tripwire-tested
    (0x8C123392, 0x8C1233AA, 0xFFEAFD25),   #   24  tripwire-tested
    (0x8C1237AE, 0x8C1237DA, 0xEDA72F8D),   #   44  in use: parry S; tripwire-tested
    (0x8C123864, 0x8C1238F2, 0x22B261F3),   #  142  in use: uc CODE2
    (0x8C1241B4, 0x8C124202, 0x52F45AAD),   #   78  tripwire-tested
    (0x8C125A5A, 0x8C125B68, 0x7A09AB19),   #  270  in use: flight CODE5; tripwire-tested
    (0x8C125BC0, 0x8C125BF0, 0xDF79F7BC),   #   48  tripwire-tested
    (0x8C125C08, 0x8C125D66, 0x5A7320D2),   #  350  in use: parry N; tripwire-tested
    (0x8C12641A, 0x8C126434, 0x06F83BBB),   #   26  tripwire-tested
    (0x8C126994, 0x8C1269B6, 0x8B2952C2),   #   34  tripwire-tested
    (0x8C126B96, 0x8C126C12, 0x64D798A6),   #  124  in use: uc CODE4; tripwire-tested
    (0x8C127B88, 0x8C127BE8, 0x6FD75D98),   #   96  tripwire-tested
    (0x8C12846E, 0x8C1284B8, 0xF28BDE99),   #   74  tripwire-tested
    (0x8C1284F6, 0x8C128510, 0x6C8F82A7),   #   26  tripwire-tested
    (0x8C128512, 0x8C12859A, 0x2B5605A7),   #  136  tripwire-tested
    (0x8C1285FA, 0x8C1286BE, 0xF8102A5E),   #  196  tripwire-tested
    (0x8C12882C, 0x8C12887C, 0xAA99F58B),   #   80  tripwire-tested
    (0x8C1288DC, 0x8C12898E, 0xAE8576EB),   #  178  in use: parry TICK; tripwire-tested
    (0x8C129B40, 0x8C129B76, 0x2D40F7E3),   #   54  tripwire-tested
    (0x8C129BB6, 0x8C129C00, 0x62DF9D9F),   #   74  tripwire-tested
    (0x8C129C10, 0x8C129C44, 0x44C48738),   #   52  tripwire-tested
    (0x8C129C48, 0x8C129C6A, 0xFAF63360),   #   34  tripwire-tested
    (0x8C18BB2C, 0x8C18C2E8, 0xE056252F),   #  1980  modem library, network glue (modem callbacks): unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C198A10, 0x8C1A0226, 0xF236CB95),   # 30742  modem library, modem core: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1A0244, 0x8C1A041C, 0xFBA3383A),   #   472  modem library, modem driver: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1A0434, 0x8C1A13E2, 0x15E47621),   #  4014  modem library, modem driver: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1A13F0, 0x8C1A2218, 0xCB8085C7),   #  3624  modem library, network driver methods: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1A2292, 0x8C1A252C, 0xAA9ADEC1),   #   666  modem library, network driver methods: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1AAEDC, 0x8C1B3438, 0xB3F7A7B3),   # 34140  modem library, AT result parser: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1B3450, 0x8C1B78E0, 0xB8E9B922),   # 17552  modem library, AT+ commands: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1B7F74, 0x8C1C3F24, 0xA06E84A8),   # 49072  modem library, built-in modem, dialing, softmodem: unreferenced (static), unwritten (RAM); tripwire-tested (RAM)
    (0x8C1C437C, 0x8C1C43A8, 0x8EEB1F5E),   #   44  in use: parry P2
    (0x8C1C44A4, 0x8C1C44D0, 0x744FDB9E),   #   44  in use: parry P1
    (0x8C1C47E0, 0x8C1C480C, 0xC5A0329F),   #   44  in use: parry P3
    (0x8C1C484C, 0x8C1C48AC, 0xA9FA2B04),   #   96  in use: parry P4
]


class Sym:
    """An address to fill in when the build places the pieces: a piece's or label's
    name plus an addend. Assemblers take one where they take an address."""

    def __init__(self, name, addend=0):
        self.name, self.addend = name, addend

    def __add__(self, n):
        return Sym(self.name, self.addend + n)

    def __sub__(self, n):
        return Sym(self.name, self.addend - n)

    def text(self):
        return self.name + (f'+{self.addend:#x}' if self.addend > 0 else
                            f'-{-self.addend:#x}' if self.addend < 0 else '')

    def __repr__(self):
        return f'Sym({self.text()})'


def parse_sym(text):
    """'flight.data+0x5' or 'flight.data+05' -> Sym. Addends are hex."""
    for sign in '+-':
        if sign in text:
            name, _, n = text.partition(sign)
            v = int(n, 16)
            return Sym(name.strip(), v if sign == '+' else -v)
    return Sym(text.strip())


BRANCH = {'bra': (0xA000, 12), 'bt': (0x8900, 8), 'bf': (0x8B00, 8),
          'bt/s': (0x8D00, 8), 'bf/s': (0x8F00, 8)}     # opcode, displacement bits


def reach(kind):
    """How far (bytes) a branch of this kind reaches."""
    return 2 << BRANCH[kind][1] - 1 if kind in BRANCH else None


class Tmpl:
    """Bytes with holes: parts are bytes, ('abs', Sym) (4 bytes) or (branch, Sym)
    (2 bytes; branch one of BRANCH)."""

    def __init__(self, parts=()):
        self.parts = []
        for p in parts:
            self.add(p)

    def add(self, p):
        if isinstance(p, (bytes, bytearray)):
            if self.parts and isinstance(self.parts[-1], bytes):
                self.parts[-1] += bytes(p)
            elif p:
                self.parts.append(bytes(p))
        else:
            self.parts.append(p)

    def __len__(self):
        return sum(len(p) if isinstance(p, bytes) else 4 if p[0] == 'abs' else 2 for p in self.parts)

    def plain(self):
        """The bytes, if there are no holes; else None."""
        if all(isinstance(p, bytes) for p in self.parts):
            return b''.join(self.parts)
        return None

    def syms(self):
        return [p[1] for p in self.parts if not isinstance(p, bytes)]

    def resolve(self, addr_of, at):
        """addr_of(Sym) -> address; at = where these bytes go (for bra)."""
        out = bytearray()
        for p in self.parts:
            if isinstance(p, bytes):
                out += p
                continue
            target = addr_of(p[1])
            if p[0] == 'abs':
                out += struct.pack('<I', target & 0xFFFFFFFF)
            else:
                pc = at + len(out)
                d = target - pc - 4
                op, bits = BRANCH[p[0]]
                if d % 2 or not -(1 << bits) <= d < (1 << bits):
                    raise LinkError(f'{p[0]} at {pc:08X} cannot reach {p[1].text()} at {target:08X}')
                out += struct.pack('<H', op | (d // 2) & ((1 << bits) - 1))
        return bytes(out)


class Piece:
    def __init__(self, name, data, at=None, phase=None, labels=None, where='', note=''):
        self.name, self.data, self.at = name, data, at
        self.phase = (at % 4) if phase is None and at is not None else (phase or 0)
        self.labels = labels or {}            # full name ('flight.init:anim') -> offset
        self.where, self.note = where, note

    def __len__(self):
        return len(self.data)


class LinkError(Exception):
    pass


def free_ranges():
    return [(a, b) for a, b, _ in FREE]


def check_disc(binary):
    """The original 1ST_READ.BIN's bytes in every FREE range must be the ones listed."""
    bad = [f'{a:08X}-{b:08X}' for a, b, crc in FREE if zlib.crc32(binary[a - LOAD:b - LOAD]) != crc]
    return bad


def branch_links(pieces):
    """{piece name: {other piece: how near it must be}} for pieces that branch to
    each other (both ways)."""
    owner = {}
    for p in pieces:
        owner[p.name] = p.name
        for l in p.labels:
            owner[l] = p.name
    out = {p.name: {} for p in pieces}
    for p in pieces:
        for kind, sym in [x for x in p.data.parts if not isinstance(x, bytes) and x[0] in BRANCH]:
            q = owner.get(sym.name)
            if q and q != p.name:
                lim = min(reach(kind), out[p.name].get(q, 1 << 30))
                out[p.name][q] = out[q][p.name] = lim
    return out


def link(pieces, ranges=None):
    """Place the pieces: {piece name: address}. Raises LinkError if they don't fit."""
    names = [p.name for p in pieces]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise LinkError('two pieces have the same name: ' + ', '.join(dup))
    free = sorted([list(r) for r in (ranges or free_ranges())])
    placed = {}
    by = {p.name: p for p in pieces}
    links = branch_links(pieces)

    def take(a, n):
        for r in free:
            if r[0] <= a and a + n <= r[1]:
                free.remove(r)
                if r[0] < a:
                    free.append([r[0], a])
                if a + n < r[1]:
                    free.append([a + n, r[1]])
                free.sort()
                return True
        return False

    def reach_ok(p, a):
        for q, lim in links[p.name].items():
            if q in placed and max(a + len(p), placed[q] + len(by[q])) - min(a, placed[q]) > lim - 4:
                return False
        return True

    for p in sorted(pieces, key=lambda p: p.name):
        if p.at is not None and reach_ok(p, p.at) and take(p.at, len(p)):
            placed[p.name] = p.at

    def group_of(p):
        """p and the unplaced pieces it branches to, directly or not: they go
        down together, one after another, tightest links next to each other."""
        out, todo = [], [p.name]
        while todo:
            n = todo.pop()
            if n in out or n in placed:
                continue
            out.append(n)
            todo += sorted(links[n], key=lambda q: -links[n][q])   # popped tightest first
        return [by[n] for n in out]

    def layout(group, base):
        """Addresses of the group's pieces laid end to end from base."""
        at, a = {}, base
        for q in group:
            a += (q.phase - a) % 4
            at[q.name] = a
            a += len(q)
        return at, a - base

    done = set()
    units = []
    for p in sorted(pieces, key=lambda p: (-len(p), p.name)):
        if p.name not in placed and p.name not in done:
            g = group_of(p)
            done.update(q.name for q in g)
            units.append(g)
    units.sort(key=lambda g: (-sum(len(q) for q in g), g[0].name))
    for g in units:
        best = None
        for s, e in free:
            lo = s + (g[0].phase - s) % 4
            for base in sorted({lo, e - layout(g, lo)[1] - (e - layout(g, lo)[1] - g[0].phase) % 4}):
                if base < lo:
                    continue
                at, size = layout(g, base)
                if base + size > e:
                    continue
                trial = dict(placed, **at)
                if all(max(trial[x] + len(by[x]), trial[y] + len(by[y])) - min(trial[x], trial[y])
                       <= lim - 4 for x in at for y, lim in links[x].items() if y in trial):
                    key = (e - s - size, base)
                    if best is None or key < best[0]:
                        best = (key, at, size)
        if best is None:
            raise LinkError(no_room(max(g, key=len), free, pieces, placed))
        _, at, size = best
        base = min(at.values())
        take(base, size)
        placed.update(at)
    return placed


def no_room(p, free, pieces, placed):
    left = sum(e - s for s, e in free)
    big = max((e - s for s, e in free), default=0)
    need = sum(len(q) for q in pieces)
    total = sum(b - a for a, b in free_ranges())
    return (f'not enough free space for piece {p.name} ({len(p)} bytes): the chosen features '
            f'need {need} of the {total} free bytes, and the largest free stretch left is '
            f'{big} bytes ({left} bytes left in all). Leave out a feature, or make room '
            '(tools/caves.py)')


def symbols(pieces, placed):
    out = {}
    for p in pieces:
        out[p.name] = placed[p.name]
        for l, off in p.labels.items():
            out[l] = placed[p.name] + off
    return out


def resolver(syms):
    def addr_of(s):
        if s.name not in syms:
            raise LinkError(f'{{{s.text()}}}: no piece or label {s.name} in this build '
                            '(a feature it belongs to is missing)')
        return syms[s.name] + s.addend
    return addr_of


def in_free(addr):
    return any(a <= addr < b for a, b, _ in FREE)


def stray_addresses(data):
    """Offsets of 4-byte words in plain bytes that point into FREE: an address of
    free space written as a number, which would go stale when pieces move."""
    out = []
    for k in range(0, len(data) - 3, 2):
        v = struct.unpack_from('<I', data, k)[0]
        if 0x8C000000 <= v < 0x8D000000 and in_free(v):
            out.append((k, v))
    return out


# --------------------------------------------------------- for the generators

def tokens(data, relocs):
    """bytes with placeholder holes + [(offset, kind, Sym)] -> [(offset, text, size)]."""
    holes = {off: (kind, s) for off, kind, s in relocs}
    out, k = [], 0
    while k < len(data):
        if k in holes:
            kind, s = holes[k]
            n = 4 if kind == 'abs' else 2
            out.append((k, '{' + ('' if kind == 'abs' else kind + ' ') + s.text() + '}', n))
            k += n
        else:
            out.append((k, f'{data[k]:02x}', 1))
            k += 1
    return out


def piece_lines(name, data, relocs=(), at=None, labels=None, note=''):
    """The patch-file text of a piece (16 bytes a line)."""
    head = f'piece {name}' + (f' @{at:08X}' if at is not None else '')
    L = [head + (f'   # {note}' if note else '')]
    for l, off in sorted((labels or {}).items(), key=lambda x: x[1]):
        L.append(f'label {l} +{off:04X}')
    line, start, n = [], 0, 0
    for off, text, size in tokens(data, relocs):
        if not line:
            start = off
        line.append(text)
        n += size
        if n >= 16:
            L.append(f'+{start:04X}  ' + ' '.join(line))
            line, n = [], 0
    if line:
        L.append(f'+{start:04X}  ' + ' '.join(line))
    return L


def edit_line(addr, old, new_text, note=''):
    """A fixed edit whose new bytes are tokens, e.g. a hook pointing at a piece."""
    a = addr if isinstance(addr, str) else f'{addr:08X}'
    return f'{a}  {" ".join(f"{x:02x}" for x in old)} -> {new_text}' + (f'   # {note}' if note else '')


def report():
    import mvc2                                   # here: mvc2 imports this module
    tot = sum(b - a for a, b, _ in FREE)
    print(f'free space in {FILE}: {tot} bytes in {len(FREE)} ranges (largest {max(b - a for a, b, _ in FREE)})')
    feats, _, order, needs, conflicts, _ = mvc2.load_features()
    size = {}
    for f in order:
        n = sum(len(pc) for st in feats[f] for pc in mvc2.read_patch(mvc2.PATCHES / f'{st}.patch')[1])
        if n:
            size[f] = n
    print('new code by feature (bytes):')
    for f, n in sorted(size.items(), key=lambda x: -x[1]):
        print(f'  {n:5d}  {f}')
    every = []
    for f in order:
        if not conflicts[f] & set(every):
            every.append(f)
    used = sum(size.get(f, 0) for f in mvc2.with_needs(every, needs))
    print(f'every feature together ("all"): {used} bytes, {tot - used} left')


if __name__ == '__main__':
    report()
