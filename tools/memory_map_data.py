"""Write web/src/memory/dcmap.ts: the memory map's bulk data about 1ST_READ.BIN and RAM.

  python tools/memory_map_data.py <mvc2-naomi-dc folder>

The folder is a copy of https://github.com/gibletto/mvc2-naomi-dc (only its
symbols_dc.txt, functions.tsv and pointers_dc.tsv are read). That project rebuilds
our disc's 1ST_READ.BIN byte for byte (same SHA-1, checked here), so its Dreamcast
symbol names belong to exactly the addresses we patch.

It writes four lists the memory map draws (see web/src/memory/items.ts):
  MODS     the program's code, cut into the source files / library modules it was
           linked from (address order; the end is where the next one starts)
  DSYM     every named variable or table outside the code: initialized data,
           library data and the zero-filled areas (BSS) after the file
  PATCHED  where our features change 1ST_READ.BIN, by feature, with the routine
  CAVEX    each free range of tools/caves.py: the library routines it overwrites,
           whether the decompilation knows a pointer into it, and which pieces
           were play-tested there (their @address)

Not part of the build: run it by hand after the caves or the patches change, then
rebuild the page (npm run build:tools in web/). Standard library only.
"""
import bisect
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
import game_files  # noqa: E402
import mvc2  # noqa: E402

SHA1 = 'b0c3604e3494b12f751793a74fc9b494ed67a30c'   # the USA disc's 1ST_READ.BIN
LOAD = 0x8C010000
OUT = game_files.ROOT / 'web' / 'src' / 'memory' / 'dcmap.ts'

# Section bounds, from the start-up's tables in 1ST_READ.BIN (strt1.src): _D_ROM's
# table in C and _DSGLH_BGN's in CSG. Checked against the file below.
P_END, C_BGN, D_BGN, INIT_BGN, PSG_BGN = 0x8C132790, 0x8C132790, 0x8C143C00, 0x8C174280, 0x8C1742C0
CSG_BGN, DSG_BGN, FILE_END = 0x8C1C3F24, 0x8C1C90E0, 0x8C1C9DA0
ISTACK, B_BGN, B_END, B32_BGN, BSG_BGN, BSG_END = 0x8C1C9E00, 0x8C1CBE00, 0x8C2DF154, 0x8C2DF160, 0x8C32C4A0, 0x8C3539C0


def section(a):
    for lo, hi, name in [(C_BGN, D_BGN, 'C'), (D_BGN, INIT_BGN, 'D'), (CSG_BGN, DSG_BGN, 'CSG'),
                         (DSG_BGN, FILE_END, 'DSG'), (B_BGN, B32_BGN, 'B'), (B32_BGN, BSG_BGN, 'B$32'),
                         (BSG_BGN, BSG_END, 'BSG')]:
        if lo <= a < hi:
            return name, hi
    return None, None


def check_tables(st):
    """The start-up tables hold the bounds above; stop if this file differs."""
    def words(a, n):
        o = a - LOAD
        return [int.from_bytes(st[o + 4 * i:o + 4 * i + 4], 'little') for i in range(n)]
    d = words(C_BGN, 11)   # D_ROM D32_ROM D_BGN D4_END D32_BGN D_END ISTACK_END B_BGN B4_END B32_BGN B_END
    s = words(CSG_BGN, 15)  # DSGLH.. DSG_ROM .. BSG_BGN BSG4_END BSG32_BGN BSG_END G0_BGN
    want = (d[0] == D_BGN and d[6] == B_BGN and d[7] == B_BGN and d[8] == B_END and d[10] == BSG_BGN
            and s[4] == DSG_BGN and s[10] == BSG_BGN and s[13] == BSG_END and s[14] == FILE_END)
    if not want:
        sys.exit('1ST_READ.BIN: the start-up tables do not hold the expected section bounds')


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dec = Path(sys.argv[1])
    st = game_files.read('1ST_READ.BIN')
    if hashlib.sha1(st).hexdigest() != SHA1:
        sys.exit('1ST_READ.BIN is not the USA disc\'s (SHA-1 differs); the symbols would not fit')
    check_tables(st)

    fn_file, seen = {}, {}
    for line in (dec / 'functions.tsv').read_text(encoding='utf-8').splitlines():
        if line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) >= 4:
            seen.setdefault(f[2], set()).add(f[3])
    # a name more than one file uses (win_init, ...) says nothing about where it is
    fn_file = {n: next(iter(fs)) for n, fs in seen.items() if len(fs) == 1}
    syms = []
    for line in (dec / 'symbols_dc.txt').read_text(encoding='utf-8', errors='replace').splitlines():
        f = line.split()
        if len(f) >= 2 and re.fullmatch(r'8C[0-9A-Fa-f]{6}', f[0]):
            syms.append((int(f[0], 16), f[1], f[2] if len(f) > 2 else ''))
    syms.sort()
    addrs = [a for a, _, _ in syms]

    def at(a):
        i = bisect.bisect_right(addrs, a) - 1
        return (syms[i][1], a - syms[i][0]) if i >= 0 else ('?', 0)

    # MODS: code, by source file or library module
    def library(name):
        """The Dreamcast-only libraries' code (PSG), by the names' prefixes."""
        n = name.lstrip('_')
        if re.search(r'__F|__\d|__[A-Z]', name) or re.match(r'(vxd|dce|dte|TCI|cmd_|send_|target)', n):
            return 'modem.lib (Rockwell softmodem)'
        if re.match(r'(ADX|adx|SJ|sj|mw|MW)', n):
            return 'CRI ADX / Sofdec (cri_adxn.lib)'
        if re.match(r'km', n):
            return 'Kamui2 (libkamui2.lib)'
        if re.match(r'(sy|pd|bu|gd|kd|vmsfs|mp|fm|dp|Sh|sh)', n):
            return 'Shinobi (shinobi.lib)'
        return None

    def module(a, name, tag):
        if re.match(r'_*(mdm|ntInf|nt_)', name):
            return 'network API (mdmapi.lib, nt_utl.lib)'
        if PSG_BGN <= a < CSG_BGN:
            lib = library(name)
            if lib:
                return lib
        f = fn_file.get(name)
        if f:
            if 'shinobi' in f:
                return 'Shinobi (shinobi.lib)'
            if 'kamui' in f:
                return 'Kamui2 (libkamui2.lib)'
            if f.endswith('.lib') or f.endswith('.obj'):
                return f'{f} (NAOMI library)' if f.startswith(('libn', 'libs', 'libl', 'libi')) else f
            if '/lib/' in f:
                return f'{Path(f).parent.name}.lib: {Path(f).stem} (NAOMI library)'
            return ('dc/' if '/dc/' in f else '') + Path(f).stem
        if tag:
            return tag
        if a < 0x8C010060:
            return 'strt1'  # _START_SYS, the entry (strt1.src)
        return 'Dreamcast-only code' if a < P_END else None

    mods = []
    for a, n, tag in syms:
        if not (LOAD <= a < P_END or PSG_BGN <= a < CSG_BGN):
            continue
        m = module(a, n, tag)
        if m is None or (mods and mods[-1][2] == m):
            continue
        mods.append([a, None, m, n])
    for i, m in enumerate(mods):
        nxt = mods[i + 1][0] if i + 1 < len(mods) else CSG_BGN
        m[1] = P_END if m[0] < P_END <= nxt else nxt
    mods = [m for m in mods if m[1] > m[0]]

    # DSYM: named data outside the code
    dsym = []
    for i, (a, n, tag) in enumerate(syms):
        sec, end = section(a)
        if not sec:
            continue
        nxt = next((b for b, _, _ in syms[i + 1:] if b > a), end)
        dsym.append([a, min(nxt, end) - a, n, sec])

    # PATCHED: our features' fixed edits in 1ST_READ.BIN
    feats, *_ = mvc2.load_features(files=False)
    owner = {s: f for f, ss in feats.items() for s in ss}
    runs = {}
    pieces = []
    for p in mvc2.patch_files():
        feat = owner.get(mvc2.patch_stem(p), mvc2.patch_stem(p)).split('.')[0]
        edits, pcs = mvc2.read_patch(p)
        for fl, off, orig, new, where in edits:
            if fl == caves.FILE and isinstance(off, int) and orig is not None:
                runs.setdefault(feat, []).append((LOAD + off, LOAD + off + len(orig)))
        pieces += [(x.name, x.at) for x in pcs if x.at]
    patched = []
    for feat, rs in runs.items():
        rs.sort()
        merged = []
        for a, b in rs:
            if merged and a - merged[-1][1] <= 0x10:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for a, b in merged:
            n, o = at(a)
            patched.append([a, b, feat, n + (f'+0x{o:X}' if o else '')])
    patched.sort()

    # CAVEX: the free ranges, with what the decompilation says about them
    ptr = []
    for line in (dec / 'pointers_dc.tsv').read_text().splitlines():
        f = line.split()
        if len(f) >= 2 and not line.startswith('#'):
            ptr.append((int(f[0], 16), int(f[1], 16)))
    free = [(a, b) for a, b, _ in caves.FREE]
    note = {int(m[1], 16): m[2].strip() for m in re.finditer(
        r'\((0x8C[0-9A-F]+), 0x8C[0-9A-F]+, 0x[0-9A-F]+\),\s*#\s*\d+\s+(.*)',
        (Path(caves.__file__)).read_text(encoding='utf-8'))}
    inside = lambda x: any(a <= x < b for a, b in free)
    cavex = []
    for a, b in free:
        i = bisect.bisect_right(addrs, a) - 1
        names = [syms[i][1]] + [n for x, n, _ in syms[i + 1:] if x < b]
        names = list(dict.fromkeys(names))
        outside = sorted({at(p)[0] for p, t in ptr if a <= t < b and not inside(p)})
        home = [n for n, x in pieces if a <= x < b]
        cavex.append([a, b, note.get(a, ''), ', '.join(names[:6]) + (f' and {len(names) - 6} more' if len(names) > 6 else ''),
                      ', '.join(outside), ', '.join(home)])

    j = lambda v: json.dumps(v, separators=(',', ':'))
    OUT.write_text(
        '/* Generated by tools/memory_map_data.py from mvc2-naomi-dc\'s symbols_dc.txt, functions.tsv and\n'
        ' * pointers_dc.tsv (gibletto/mvc2-naomi-dc, which rebuilds this 1ST_READ.BIN byte for byte) and from\n'
        ' * our own patches/ and tools/caves.py. Do not edit: run the tool again. */\n\n'
        '/** [start, end, module, first routine]: code by source file (game) or library module */\n'
        f'export const MODS: [number, number, string, string][] = {j(mods)};\n\n'
        '/** [address, bytes up to the next name, name, section]: named data outside the code */\n'
        f'export const DSYM: [number, number, string, string][] = {j(dsym)};\n\n'
        '/** [start, end, feature, routine]: where a feature changes 1ST_READ.BIN\'s own bytes */\n'
        f'export const PATCHED: [number, number, string, string][] = {j(patched)};\n\n'
        '/** [start, end, caves.py note, what it overwrites, outside routines the decompilation lists a pointer from, pieces play-tested there] */\n'
        f'export const CAVEX: [number, number, string, string, string, string][] = {j(cavex)};\n',
        encoding='utf-8', newline='\n')
    print(f'{OUT.relative_to(game_files.ROOT)}: {len(mods)} modules, {len(dsym)} data names, '
          f'{len(patched)} patched runs, {len(cavex)} caves')


if __name__ == '__main__':
    main()
