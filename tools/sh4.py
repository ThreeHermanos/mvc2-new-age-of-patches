"""SH-4 analysis helpers for 1ST_READ.BIN (loaded at 0x8C010000).

  python tools/sh4.py dis ADDR [COUNT]      disassemble COUNT instructions
  python tools/sh4.py lit VALUE             find code that loads a 32-bit constant
  python tools/sh4.py calls ADDR            find jsr/bsr calls to a function address
  python tools/sh4.py func ADDR             disassemble the whole function containing ADDR
"""
import struct, sys
from pathlib import Path
import capstone

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / 'game' / '1ST_READ.BIN'
BASE = 0x8C010000

data = BIN.read_bytes()
md = capstone.Cs(capstone.CS_ARCH_SH, capstone.CS_MODE_LITTLE_ENDIAN | capstone.CS_MODE_SH4 | capstone.CS_MODE_SHFPU)


def u16(a):
    return struct.unpack_from('<H', data, a - BASE)[0]


def u32(a):
    return struct.unpack_from('<I', data, a - BASE)[0]


def in_bin(a):
    return BASE <= a < BASE + len(data)


def pc_literal(addr, op):
    """Return (literal address, size) for PC-relative mov.w/mov.l/mova, else None."""
    if op >> 12 == 0xD:                       # mov.l @(disp,PC),Rn
        return ((addr & ~3) + 4 + (op & 0xFF) * 4, 4)
    if op >> 12 == 0x9:                       # mov.w @(disp,PC),Rn
        return (addr + 4 + (op & 0xFF) * 2, 2)
    if op >> 8 == 0xC7:                       # mova @(disp,PC),R0
        return ((addr & ~3) + 4 + (op & 0xFF) * 4, 0)
    return None


def dis_one(a):
    op = u16(a)
    ins = next(md.disasm(data[a - BASE:a - BASE + 2], a), None)
    text = f'{ins.mnemonic} {ins.op_str}' if ins else f'.word 0x{op:04x}'
    lit = pc_literal(a, op)
    if lit and in_bin(lit[0]):
        if lit[1] == 4:
            text += f'    ; ={u32(lit[0]):#010x}'
        elif lit[1] == 2:
            v = u16(lit[0])
            text += f'    ; ={v:#06x} ({v if v < 0x8000 else v - 0x10000})'
    if op >> 12 in (0xA, 0xB):                # bra / bsr
        d = op & 0xFFF
        d = d - 0x1000 if d & 0x800 else d
        text += f'    ; -> {a + 4 + d * 2:#010x}'
    if op >> 8 in (0x89, 0x8B, 0x8D, 0x8F):   # bt/bf(/s)
        d = op & 0xFF
        d = d - 0x100 if d & 0x80 else d
        text += f'    ; -> {a + 4 + d * 2:#010x}'
    return op, text


def dis(a, n=40):
    for i in range(n):
        op, text = dis_one(a + i * 2)
        print(f'{a + i * 2:08X}: {op:04X}  {text}')


def lit_refs(value):
    """Yield code addresses that load `value` via a PC-relative literal."""
    out = []
    for la in range(BASE, BASE + len(data) - 3, 4):
        if u32(la) != value:
            continue
        # mov.l @(disp,PC) can reach up to 1020 bytes back
        for a in range(max(BASE, la - 1022) & ~1, la, 2):
            op = u16(a)
            if op >> 12 == 0xD and (a & ~3) + 4 + (op & 0xFF) * 4 == la:
                out.append(a)
    return out


def calls_to(target):
    out = []
    for a in lit_refs(target):   # mov.l #func,Rn ; jsr @Rn
        out.append(a)
    for a in range(BASE, BASE + len(data) - 1, 2):
        op = u16(a)
        if op >> 12 == 0xB:
            d = op & 0xFFF
            d = d - 0x1000 if d & 0x800 else d
            if a + 4 + d * 2 == target:
                out.append(a)
    return sorted(out)


def func_bounds(a):
    """Heuristic: walk back to the instruction after a previous rts+delay slot
    (or literal pool), forward to rts+delay slot."""
    start = a & ~1
    while start > BASE:
        if u16(start - 4) == 0x000B:          # rts ; delay ; <start>
            break
        start -= 2
    # skip literal pool / padding after previous function
    while start < a and (u16(start) in (0x0009, 0x0000) or start % 4):
        if u16(start) == 0x0009 and start % 4 == 0:
            pass
        start += 2
    end = a & ~1
    while end < BASE + len(data) - 2 and u16(end) != 0x000B:
        end += 2
    return start, end + 4


if __name__ == '__main__':
    cmd, args = sys.argv[1], [int(x, 16) for x in sys.argv[2:]]
    if cmd == 'dis':
        dis(args[0], args[1] if len(args) > 1 else 40)
    elif cmd == 'lit':
        for a in lit_refs(args[0]):
            print(f'{a:08X}')
    elif cmd == 'calls':
        for a in calls_to(args[0]):
            print(f'{a:08X}')
    elif cmd == 'func':
        s, e = func_bounds(args[0])
        dis(s, (e - s) // 2)
