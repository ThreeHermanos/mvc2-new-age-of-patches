"""A small SH-4 assembler for the generators: assembly text in, bytes and relocations out.

    from sh4asm import assemble
    code, relocs = assemble('''
        mov.l   r14,@-r15
        mov     r4,r14
        mov.w   =K1F7,r0        ! a .word from the pool below
        mov.b   @(r0,r14),r0
        cmp/eq  #5,r0
        bf      orig
        ...
    orig:
        mov.l   =ORIG,r1        ! a .long
        jmp     @r1
        nop
        .word   K1F7, 0x1F7
        .long   ORIG, 0x8C0522E0
        .long   OTHER, {colossus_lift.rec}   ! another piece: a hole the build fills in
    ''')

It builds on magic_rom_gen.Asm (labels, PC-relative literals, relocations), so a piece
from it goes to caves.piece_lines like any other. One instruction a line; `!` or `;`
starts a comment; `name:` is a label. Registers r0-r15, fr0-fr15. Branch targets and
`=pool` names are labels. Only the instructions the generators use are here; an
unknown one stops with its line.

A `=` operand that no `.word` / `.long` names is a literal made for it: `mov.w =0x1F7,r0`,
`mov.l =PL_CATCH_SET,r1` (a name from consts), `mov.l ={colossus_lift.rec},r5` (a piece).
Those go into the next `.pool` line (put one where nothing runs into it: after a bra,
jmp or rts and its delay slot), or at the end. A pool is in reach of 510 bytes of code
before it for mov.w and 1020 for mov.l.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
from caves import Sym  # noqa: E402

R = r'r(\d+)'
FR = r'fr(\d+)'


def _imm(s, consts):
    s = s.strip()
    if s.startswith('#'):
        s = s[1:]
    if s in consts:
        return consts[s]
    return int(s, 0)


def _s8(v):
    assert -128 <= v <= 255, v
    return v & 0xFF


# op -> (regex over the operands, encoder(match groups) -> word)
def _table():
    T = []

    def add(op, pat, fn):
        T.append((op, re.compile('^' + pat.replace(' ', r'\s*') + '$'), fn))

    two = lambda base: lambda g, c: base | int(g[1]) << 8 | int(g[0]) << 4   # rm,rn
    one = lambda base: lambda g, c: base | int(g[0]) << 8                     # rn
    # moves
    add('mov', f'{R},{R}', two(0x6003))
    add('mov', f'#(.+),{R}', lambda g, c: 0xE000 | int(g[1]) << 8 | _s8(_imm(g[0], c)))
    for sz, k in (('b', 0), ('w', 1), ('l', 2)):
        add(f'mov.{sz}', f'@{R},{R}', two(0x6000 | k))
        add(f'mov.{sz}', f'{R},@{R}', two(0x2000 | k))
        add(f'mov.{sz}', f'{R},@-{R}', two(0x2004 | k))
        add(f'mov.{sz}', f'@{R}\\+,{R}', two(0x6004 | k))
        add(f'mov.{sz}', f'@\\(r0,{R}\\),{R}', two(0x000C | k))
        add(f'mov.{sz}', f'{R},@\\(r0,{R}\\)', two(0x0004 | k))
    size = {'b': 1, 'w': 2, 'l': 4}

    def disp(d, sz, limit):
        assert d % size[sz] == 0 and 0 <= d // size[sz] < limit, (d, sz)
        return d // size[sz]
    add('mov.l', f'@\\((.+),{R}\\),{R}',
        lambda g, c: 0x5000 | int(g[2]) << 8 | int(g[1]) << 4 | disp(_imm(g[0], c), 'l', 16))
    add('mov.l', f'{R},@\\((.+),{R}\\)',
        lambda g, c: 0x1000 | int(g[2]) << 8 | int(g[0]) << 4 | disp(_imm(g[1], c), 'l', 16))
    for sz, k in (('b', 0), ('w', 1)):
        add(f'mov.{sz}', f'@\\((.+),{R}\\),r0',
            lambda g, c, k=k, sz=sz: 0x8400 | k << 8 | int(g[1]) << 4 | disp(_imm(g[0], c), sz, 16))
        add(f'mov.{sz}', f'r0,@\\((.+),{R}\\)',
            lambda g, c, k=k, sz=sz: 0x8000 | k << 8 | int(g[1]) << 4 | disp(_imm(g[0], c), sz, 16))
    # arithmetic and logic
    for op, base in (('add', 0x300C), ('sub', 0x3008), ('and', 0x2009), ('or', 0x200B),
                     ('xor', 0x200A), ('tst', 0x2008), ('cmp/eq', 0x3000), ('cmp/hs', 0x3002),
                     ('cmp/ge', 0x3003), ('cmp/hi', 0x3006), ('cmp/gt', 0x3007), ('neg', 0x600B),
                     ('not', 0x6007), ('extu.b', 0x600C), ('extu.w', 0x600D), ('exts.b', 0x600E),
                     ('exts.w', 0x600F), ('shad', 0x400C), ('shld', 0x400D)):
        add(op, f'{R},{R}', two(base))
    add('add', f'#(.+),{R}', lambda g, c: 0x7000 | int(g[1]) << 8 | _s8(_imm(g[0], c)))
    for op, base in (('and', 0xC900), ('or', 0xCB00), ('xor', 0xCA00), ('tst', 0xC800),
                     ('cmp/eq', 0x8800)):
        add(op, '#(.+),r0', lambda g, c, base=base: base | _s8(_imm(g[0], c)))
    for op, base in (('shll', 0x4000), ('shlr', 0x4001), ('shll2', 0x4008), ('shlr2', 0x4009),
                     ('shll8', 0x4018), ('shlr8', 0x4019), ('shll16', 0x4028), ('shlr16', 0x4029),
                     ('shar', 0x4021), ('dt', 0x4010), ('cmp/pz', 0x4011), ('cmp/pl', 0x4015),
                     ('movt', 0x0029)):
        add(op, R, one(base))
    add('jsr', f'@{R}', one(0x400B))
    add('jmp', f'@{R}', one(0x402B))
    add('sts.l', f'pr,@-{R}', one(0x4022))
    add('lds.l', f'@{R}\\+,pr', one(0x4026))
    add('sts', f'pr,{R}', one(0x002A))
    add('lds', f'{R},fpul', one(0x405A))
    add('sts', f'fpul,{R}', one(0x005A))
    add('rts', '', lambda g, c: 0x000B)
    add('nop', '', lambda g, c: 0x0009)
    # floating point (single precision)
    ftwo = lambda base: lambda g, c: base | int(g[1]) << 8 | int(g[0]) << 4
    add('fmov.s', f'@{R},{FR}', ftwo(0xF008))
    add('fmov.s', f'{FR},@{R}', ftwo(0xF00A))
    add('fmov.s', f'@\\(r0,{R}\\),{FR}', ftwo(0xF006))
    add('fmov.s', f'{FR},@\\(r0,{R}\\)', ftwo(0xF007))
    add('fmov.s', f'@{R}\\+,{FR}', ftwo(0xF009))
    add('fmov.s', f'{FR},@-{R}', ftwo(0xF00B))
    for op, base in (('fmov', 0xF00C), ('fadd', 0xF000), ('fsub', 0xF001), ('fmul', 0xF002),
                     ('fdiv', 0xF003), ('fcmp/eq', 0xF004), ('fcmp/gt', 0xF005)):
        add(op, f'{FR},{FR}', ftwo(base))
    for op, base in (('fneg', 0xF04D), ('fabs', 0xF05D), ('fsqrt', 0xF06D), ('fldi0', 0xF08D),
                     ('fldi1', 0xF09D)):
        add(op, FR, one(base))
    add('flds', f'{FR},fpul', one(0xF01D))
    add('fsts', f'fpul,{FR}', one(0xF00D))
    add('float', f'fpul,{FR}', one(0xF02D))
    add('ftrc', f'{FR},fpul', one(0xF03D))
    return T


TABLE = _table()
BRANCH = {'bt': 'bt', 'bf': 'bf', 'bra': 0xA000, 'bsr': 0xB000, 'bt/s': 0x8D00, 'bf/s': 0x8F00}


def assemble(src, base=0x8C000000, consts=None):
    """src -> (bytes, relocs) as Asm.build() gives them. consts: names usable as #immediates."""
    consts = dict(consts or {})
    a = Asm(base)
    named = set(re.findall(r'^\s*\.(?:long|word)\s+(\w+)', src, re.M))
    pending, made = {}, [0]

    def lit(op, val):
        """The label of a literal for `=val` (mov.l or mov.w), made in the next pool."""
        key = (op, val)
        if key not in pending:
            made[0] += 1
            pending[key] = f'_lit{made[0]}'
        return pending[key]

    def flush():
        for (op, val), name in sorted(pending.items(), key=lambda kv: kv[0][0] != 'mov.w'):
            if val.startswith('{') and val.endswith('}'):
                v = Sym(val[1:-1])
            else:
                v = _imm(val, consts)
            if op == 'mov.w':
                assert -0x8000 <= v < 0x10000, (val, v)
                a.word(name, v & 0xFFFF)
            else:
                a.long(name, v if isinstance(v, Sym) else v & 0xFFFFFFFF)
        pending.clear()

    for n, raw in enumerate(src.splitlines(), 1):
        line = re.split(r'[!;]', raw, 1)[0].strip()
        if not line:
            continue
        while ':' in line.split()[0] and line.split()[0].endswith(':'):
            lab = line.split()[0][:-1]
            a.label(lab)
            line = line[len(lab) + 1:].strip()
            if not line:
                break
        if not line:
            continue
        op, _, args = line.partition(' ')
        op, args = op.lower(), args.replace(' ', '').replace('\t', '')
        try:
            if op in ('.long', '.word'):
                name, val = args.split(',', 1)
                if val.startswith('{') and val.endswith('}'):
                    v = Sym(val[1:-1])
                else:
                    v = _imm(val, consts)
                (a.long if op == '.long' else a.word)(name, v)
                continue
            if op == '.pool':
                flush()
                continue
            if op == '.align':
                a.items.append(('align',))
                continue
            if op in ('mov.l', 'mov.w') and args.startswith('='):
                name, reg = args[1:].rsplit(',', 1)
                if name not in named:
                    name = lit(op, name)
                (a.movl if op == 'mov.l' else a.movw)(int(reg[1:]), name)
                continue
            if op == 'mova' and args.startswith('='):
                name = args[1:].split(',')[0]

                def fn(pc, L, name=name):
                    d = L[name] - ((pc & ~3) + 4)
                    assert d % 4 == 0 and 0 <= d // 4 < 256, (name, d)
                    return 0xC700 | d // 4
                a.f(fn)
                continue
            if op in BRANCH:
                b = BRANCH[op]
                if b == 'bt':
                    a.bt(args)
                elif b == 'bf':
                    a.bf(args)
                elif op in ('bt/s', 'bf/s'):
                    a.f(lambda pc, L, l=args, b=b: b | Asm._d8(L[l] - pc - 4))
                else:
                    def fn(pc, L, l=args, b=b):
                        d = L[l] - pc - 4
                        assert d % 2 == 0 and -4096 <= d < 4096, (l, d)
                        return b | (d // 2) & 0xFFF
                    a.f(fn)
                continue
            for top, pat, enc in TABLE:
                if top == op:
                    mm = pat.match(args)
                    if mm:
                        a.w(enc(mm.groups(), consts))
                        break
            else:
                raise ValueError('unknown instruction')
        except Exception as e:  # noqa: BLE001
            raise SystemExit(f'sh4asm line {n}: {raw.strip()!r}: {e}')
    flush()
    return a.build(), a.relocs
