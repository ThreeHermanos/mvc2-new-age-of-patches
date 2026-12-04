"""Classify how each character's code (game/S_PLxxA.BIN, loaded at 0x8CE30000)
uses the normal-jump air allotment +0x1D6.

  python tools/aircount.py            summary table for all characters
  python tools/aircount.py 0C         details for one character id (hex)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sh4

ROOT = Path(__file__).resolve().parent.parent
BASE = 0x8CE30000
NAMES = ['Ryu', 'Zangief', 'Guile', 'Morrigan', 'Anakaris', 'Strider', 'Cyclops', 'Wolverine',
         'Psylocke', 'Iceman', 'Rogue', 'Captain America', 'Spider-Man', 'Hulk', 'Venom', 'Dr. Doom',
         'Tron', 'Jill', 'Hayato', 'Ruby Heart', 'SonSon', 'Amingo', 'Marrow', 'Cable',
         'Abyss 1', 'Abyss 2', 'Abyss 3', 'Chun-Li', 'Mega Man', 'Roll', 'Akuma', 'B.B. Hood',
         'Felicia', 'Charlie', 'Sakura', 'Dan', 'Cammy', 'Dhalsim', 'M. Bison', 'Ken',
         'Gambit', 'Juggernaut', 'Storm', 'Sabretooth', 'Magneto', 'Shuma-Gorath', 'War Machine',
         'Silver Samurai', 'Omega Red', 'Spiral', 'Colossus', 'Iron Man', 'Sentinel', 'Blackheart',
         'Thanos', 'Jin', 'Captain Commando', 'Wolverine (bone)', 'Servbot']


def accesses(code):
    """Return list of (addr, kind, context) for every literal-0x1D6 access."""
    u16 = lambda a: int.from_bytes(code[a - BASE:a - BASE + 2], 'little')
    out = []
    for a in range(BASE, BASE + len(code) - 2, 2):
        o = u16(a)
        if o >> 12 != 9:
            continue
        la = a + 4 + (o & 0xFF) * 2
        if not (BASE <= la < BASE + len(code) - 1) or u16(la) != 0x1D6:
            continue
        nxt = [u16(a + 2 + 2 * i) for i in range(5)]
        if 0xC80F in nxt[:3]:
            kind = 'check-lo'
        elif 0xC8F0 in nxt[:3]:
            kind = 'check-hi'
        elif any((w & 0xF0FF) == 0x70FF for w in nxt):
            kind = 'dec-lo'
        elif any((w & 0xF0FF) == 0x70F0 for w in nxt):
            kind = 'dec-hi'
        elif any((w & 0xF00F) == 0x0004 for w in nxt[:2]):
            kind = 'store'
        else:
            kind = 'other'
        out.append((a, kind))
    return out


def load(cid):
    return (ROOT / 'game' / f'S_PL{cid:02X}A.BIN').read_bytes()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        cid = int(sys.argv[1], 16)
        code = load(cid)
        sh4.data, sh4.BASE = code, BASE
        for a, k in accesses(code):
            print(f'--- {k} at {a:08X}')
            sh4.dis(a - 16, 16)
        sys.exit()
    for cid, name in enumerate(NAMES):
        try:
            code = load(cid)
        except FileNotFoundError:
            continue
        acc = accesses(code)
        c = {k: sum(1 for _, x in acc if x == k) for k in ('check-lo', 'check-hi', 'dec-lo', 'dec-hi', 'store', 'other')}
        tag = '' if (c['dec-lo'], c['dec-hi']) == (1, 1) else '   <-- differs'
        print(f'{cid:02X} {name:17} size {len(code):#6x}  ' +
              '  '.join(f'{k} {v}' for k, v in c.items() if v) + tag)


# ---------------------------------------------------------------- per-move paths
def _sx8(x): return ((x & 0xFF) ^ 0x80) - 0x80
def _sx12(x): return ((x & 0xFFF) ^ 0x800) - 0x800


def handlers(code):
    """Find air-normal handlers: code that loads +0x1E8 (button strength) and
    switches on it with cmp/eq #k,r0 ; bt target. Returns {start: {k: target}}."""
    u16 = lambda a: int.from_bytes(code[a - BASE:a - BASE + 2], 'little')
    end = BASE + len(code) - 2
    res = {}
    for a in range(BASE, end, 2):
        o = u16(a)
        if o >> 8 != 0x90:
            continue
        la = a + 4 + (o & 0xFF) * 2
        if not (BASE <= la < end) or u16(la) != 0x1E8:
            continue
        cases, pc = {}, a + 2
        for _ in range(24):
            q = u16(pc)
            if q >> 8 == 0x88:                     # cmp/eq #imm,r0
                k = q & 0xFF
                b = u16(pc + 2)
                if b >> 8 in (0x89, 0x8D):          # bt / bt/s
                    cases[k] = pc + 2 + 4 + _sx8(b) * 2
            if q == 0x000B or (q >> 12) == 0xA and cases:
                if (q >> 12) == 0xA:               # default branch
                    cases['default'] = pc + 4 + _sx12(q) * 2
                break
            pc += 2
        if len(cases) >= 2:
            res[a] = cases
    return res


def path_result(code, start, limit=400):
    """Explore all paths from start; report which end in a 1D6 decrement."""
    u16 = lambda a: int.from_bytes(code[a - BASE:a - BASE + 2], 'little')
    dec = {a for a, k in accesses(code) if k.startswith('dec')}
    dec_kind = {a: k for a, k in accesses(code)}
    seen, outcomes, stack = set(), set(), [start]
    while stack and len(seen) < limit:
        pc = stack.pop()
        while True:
            if pc in seen or not (BASE <= pc < BASE + len(code) - 2):
                break
            seen.add(pc)
            if pc in dec:
                outcomes.add(dec_kind[pc]); break
            q = u16(pc)
            if q == 0x000B or (q & 0xF0FF) == 0x402B:      # rts / jmp (tail call)
                outcomes.add('end-no-dec'); break
            if q >> 12 == 0xA:                             # bra
                pc = pc + 4 + _sx12(q) * 2; continue
            if q >> 8 in (0x89, 0x8B, 0x8D, 0x8F):         # conditional: both ways
                stack.append(pc + 4 + _sx8(q) * 2)
            pc += 2
    return outcomes


def air_handlers(code):
    """Follow the air check into its +0x1FE dispatcher; return
    {'punch': head, 'kick': head} (heads are switch starts from handlers())."""
    u16 = lambda a: int.from_bytes(code[a - BASE:a - BASE + 2], 'little')
    heads = handlers(code)
    checks = [a for a, k in accesses(code) if k == 'check-lo']
    for c in checks:
        pc = c
        for _ in range(60):
            q = u16(pc)
            if q >> 8 == 0x90:
                la = pc + 4 + (q & 0xFF) * 2
                if u16(la) == 0x1FE:
                    # look for the branch that splits punch / kick
                    for j in range(1, 6):
                        b = u16(pc + 2 * j)
                        if b >> 8 in (0x89, 0x8B, 0x8D, 0x8F):
                            t = pc + 2 * j + 4 + _sx8(b) * 2
                            # other side: fall-through, possibly via bra
                            f = pc + 2 * j + 2
                            if u16(f) >> 12 == 0xA:
                                f = f + 4 + _sx12(u16(f)) * 2
                            def head(x):
                                for d in range(0, 8, 2):
                                    if x + d in heads: return x + d
                                    if x - d in heads: return x - d
                                return None
                            ht, hf = head(t), head(f)
                            if ht and hf:
                                # cmp/eq #1 / tst decides which side is the kick (1FE=1) side
                                cond = u16(pc + 2 * j - 2)
                                taken_when_1 = (b >> 8 in (0x89, 0x8D)) == (cond >> 8 == 0x88 and cond & 0xFF == 1) \
                                    if cond >> 8 == 0x88 else (b >> 8 in (0x8B, 0x8F))
                                return ({'kick': ht, 'punch': hf} if taken_when_1 else {'kick': hf, 'punch': ht}), heads
            if q == 0x000B and pc > c + 40:
                break
            pc += 2
    return None, heads
