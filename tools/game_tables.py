"""The characters' shared tables, read from the game's main program, for the fight simulator.

  python tools/game_tables.py               write web/src/design/game_tables.json
  python tools/game_tables.py --check       compare the tables with the copies pasted in
                                            web/src/design/profile.ts and hitsim.ts
  python tools/game_tables.py --decomp DIR  compare them with the C initialisers of the NAOMI
                                            decompilation (DIR: a clone of mvc2-naomi-dc)

Reads 1ST_READ.BIN (tools/game_files.py: game/ or the disc), which loads at 0x8C010000: the
Dreamcast address A is the file's byte A - 0x8C010000. Names, element types and layouts are the
decompilation's (src/chrdef.c and src/chrmove.c, linked one after the other, and the static
guard_back_tbl of pl_main.c act_guard_back). The addresses with a symbol are symbols_dc.txt's;
the others (weight_tbl, pl_size_tbl, armor_tbl, prio_ofs_tbl, walk_spd_up_tbl,
jump_limit_up_tbl, sjump_limit_up_tbl, guard_back_tbl) are where their C initialiser's bytes
stand in the file, the one place each, in the order the C files declare them.

The JSON keeps the game's raw numbers, arranged like the C arrays: a per-character table is a
list of rows by character number (pl_type, 0x00 Ryu ... 0x3A Servbot). Speeds are 256ths of a
sprite dot a frame (x 5/3 for game units across, x 15/7 up: pl_sub.c pl_jump_spd_set).
  jump_spd_tbl     118 rows of 3 directions (jump_dir + 1: up, forward, back) of
                   [spd.y, acc.y, spd.x, acc.x]; pl_jump_spd_set reads rows 0-58 by pl_type
                   (pl_type * 12 + (jump_dir + 1) * 4). Rows 59-117, the rest of the C array,
                   repeat rows 0-58 but for row 107 (Omega Red's place: 2944 up, 1472 across).
  sjump_spd_tbl    59 rows, the same for a super jump.
  *_limit_*_tbl    59 rows of [lo, hi]: the sideways speed a jump keeps inside.
  back_step_tbl    the five step lists guard_back_set picks (dots a frame), each with its -1 end.
"""
import json
import re
import struct
import sys
from pathlib import Path

import game_files

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'web' / 'src' / 'design' / 'game_tables.json'
LOAD = 0x8C010000
N = 59                                    # characters

# name: (address, struct code, shape, C file); shape () a flat list of the C length
TABLES = {
    'guard_back_tbl':     (0x8C14E6F0, 'h', (28,), 'pl_main.c'),
    'dm_pow_tbl':         (0x8C14F13C, 'h', (16,), 'chrdef.c'),
    'back_spd_tbl':       (0x8C14F15C, 'h', (16,), 'chrdef.c'),
    'back_step_tbl':      (0x8C14F1D4, 'I', (5,), 'chrdef.c'),      # pointers to back_step_0..4
    'weight_tbl':         (0x8C14F1E8, 'B', (N,), 'chrdef.c'),
    'weight_diff_tbl':    (0x8C14F223, 'b', (16,), 'chrdef.c'),
    'pl_size_tbl':        (0x8C14F2DE, 'B', (N, 4), 'chrdef.c'),
    'armor_tbl':          (0x8C14F52C, 'b', (N, 2), 'chrdef.c'),
    'prio_ofs_tbl':       (0x8C14F618, 'b', (N,), 'chrdef.c'),
    'change_in_ofs_tbl':  (0x8C14F654, 'h', (N, 3), 'chrdef.c'),
    'walk_spd_tbl':       (0x8C14F7B8, 'h', (N, 2), 'chrmove.c'),
    'walk_spd_up_tbl':    (0x8C14F8A4, 'h', (N, 2), 'chrmove.c'),
    'walk_spd_armor_tbl': (0x8C14F990, 'h', (N, 2), 'chrmove.c'),
    'jump_spd_tbl':       (0x8C14FA7C, 'h', (2 * N, 3, 4), 'chrmove.c'),
    'jump_limit_tbl':     (0x8C15058C, 'h', (N, 2), 'chrmove.c'),
    'jump_limit_up_tbl':  (0x8C150678, 'h', (N, 2), 'chrmove.c'),
    'sjump_spd_tbl':      (0x8C150764, 'h', (N, 3, 4), 'chrmove.c'),
    'sjump_limit_tbl':    (0x8C150CEC, 'h', (N, 2), 'chrmove.c'),
    'sjump_limit_up_tbl': (0x8C150DD8, 'h', (N, 2), 'chrmove.c'),
    'sjump_fall_tbl':     (0x8C150EC4, 'h', (N,), 'chrmove.c'),
    'hit_se_tbl':         (0x8C138D40, 'B', (29,), 'sound.c'),    # read at 8C0423E4 (dm_se_req)
}
ABOUT = ("The game's own tables, read by tools/game_tables.py from 1ST_READ.BIN. Names and "
         "layouts are the NAOMI decompilation's (chrdef.c, chrmove.c; guard_back_tbl from pl_main.c "
         "act_guard_back). Raw game units; per-character rows by character number (pl_type). "
         "hit_se_tbl (sound.c): a hit record's hit_se (byte 0x0D) to the common sound. "
         "jump_spd_tbl: rows of [up, forward, back] x [spd.y, acc.y, spd.x, acc.x], rows 0-58 the "
         "ones pl_jump_spd_set reads (59-117 repeat them but for 107); back_step_tbl: each list with "
         "its -1 end.")


def shape(flat, dims):
    for k in reversed(dims[1:]):
        flat = [flat[i:i + k] for i in range(0, len(flat), k)]
    return flat


def size(dims):
    n = 1
    for k in dims:
        n *= k
    return n


def read_tables(d):
    out = {}
    for name, (a, code, dims, _) in TABLES.items():
        flat = list(struct.unpack_from(f'<{size(dims)}{code}', d, a - LOAD))
        if name == 'back_step_tbl':
            # each list runs to the next one; the last to the pointer table itself
            ends = flat[1:] + [a]
            flat = [list(struct.unpack_from(f'<{e - s}b', d, s - LOAD)) for s, e in zip(flat, ends)]
        out[name] = shape(flat, dims)
    return out


def dump(tables):
    """one line a table: compact, and a diff shows which table changed"""
    lines = [f'  "_about": {json.dumps(ABOUT)}']
    lines += [f'  {json.dumps(k)}: {json.dumps(v, separators=(",", ":"))}' for k, v in tables.items()]
    return '{\n' + ',\n'.join(lines) + '\n}\n'


def flat(v):
    return [x for e in v for x in flat(e)] if isinstance(v, list) else [v]


def compare(label, got, want):
    """the differences between two lists (flattened): ['label[i]: got X, want Y', ...]"""
    g, w = flat(got), flat(want)
    out = [f'{label}[{i}]: {a} against {b}' for i, (a, b) in enumerate(zip(g, w)) if a != b]
    if len(g) != len(w):
        out.append(f'{label}: {len(g)} numbers against {len(w)}')
    return out


# --check: the copies pasted in the simulator's TypeScript

def ts_array(text, name):
    m = re.search(r'\bconst\s+' + name + r'\b[^=]*=\s*\[', text)
    if not m:
        raise SystemExit(f'{name}: not found')
    i, depth = m.end(), 1
    while depth:
        depth += {'[': 1, ']': -1}.get(text[i], 0)
        i += 1
    return json.loads(re.sub(r',\s*]', ']', text[m.end() - 1:i]))


def check(t):
    web = ROOT / 'web' / 'src' / 'design'
    profile = (web / 'profile.ts').read_text(encoding='utf-8')
    hitsim = (web / 'hitsim.ts').read_text(encoding='utf-8')
    jump = t['jump_spd_tbl']
    pairs = [
        ('profile.ts WALK_SPD', profile, 'WALK_SPD', t['walk_spd_tbl'], 'walk_spd_tbl'),
        ('profile.ts CHANGE_IN_OFS', profile, 'CHANGE_IN_OFS', t['change_in_ofs_tbl'], 'change_in_ofs_tbl'),
        ('profile.ts WEIGHT', profile, 'WEIGHT', t['weight_tbl'], 'weight_tbl'),
        ('profile.ts WEIGHT_DIFF', profile, 'WEIGHT_DIFF', t['weight_diff_tbl'], 'weight_diff_tbl'),
        ('profile.ts BACK_SPD', profile, 'BACK_SPD', t['back_spd_tbl'], 'back_spd_tbl'),
        ('profile.ts JUMP_FALL', profile, 'JUMP_FALL', [r[0][1] for r in jump[:N]],
         'jump_spd_tbl[id][up][acc.y]'),
        ('profile.ts JUMP_BACK_LIMIT', profile, 'JUMP_BACK_LIMIT', [-lo for lo, _ in t['jump_limit_tbl']],
         '-jump_limit_tbl[id][lo]'),
        ('profile.ts SJUMP_BACK_LIMIT', profile, 'SJUMP_BACK_LIMIT', [-lo for lo, _ in t['sjump_limit_tbl']],
         '-sjump_limit_tbl[id][lo]'),
        ('profile.ts JUMP_SPD', profile, 'JUMP_SPD', [r[0][:2] for r in jump[:N]],
         'jump_spd_tbl[id][up][spd.y, acc.y]'),
        ('profile.ts JUMP_DIR', profile, 'JUMP_DIR',
         [[r[1][0], r[1][1], -r[1][2], r[2][0], r[2][1], -r[2][2]] for r in jump[:N]],
         'jump_spd_tbl[id][forward, back][spd.y, acc.y, -spd.x]'),
        ('hitsim.ts BACK_STEPS', hitsim, 'BACK_STEPS',
         [s[:next(i for i in range(len(s)) if all(v == -1 for v in s[i:]))] for s in t['back_step_tbl']],
         'back_step_tbl (without the -1 ends)'),
    ]
    bad = 0
    for label, text, name, game, what in pairs:
        ts = ts_array(text, name)
        if name == 'BACK_STEPS':
            diffs = [x for k, (a, b) in enumerate(zip(ts, game)) for x in compare(f'{label}[{k}]', a, b)]
            if len(ts) != len(game):
                diffs.append(f'{label}: {len(ts)} lists against {len(game)}')
        else:
            diffs = compare(label, ts, game)
        print(f'{label} against {what}: ' + ('the same' if not diffs else f'{len(diffs)} difference(s)'))
        for x in diffs:
            print('   ', x)
        bad += len(diffs)
    return bad


# --decomp: the C initialisers

def c_numbers(text, name):
    m = re.search(r'\b' + name + r'\s*\[[^=;]*=\s*\{', text)
    if not m:
        return None
    i, depth = m.end(), 1
    while depth:
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        i += 1
    body = re.sub(r'/\*.*?\*/', '', text[m.end():i - 1], flags=re.S)
    return [int(x, 0) for x in re.findall(r'-?(?:0x[0-9a-fA-F]+|\d+)', body)]


def decomp(t, src):
    bad = 0
    for name, (_, _, _, cfile) in TABLES.items():
        text = (Path(src) / 'src' / cfile).read_text(encoding='utf-8', errors='replace')
        if name == 'back_step_tbl':
            want = [c_numbers(text, f'back_step_{k}') for k in range(5)]
        else:
            want = c_numbers(text, name)
        if want is None or (name == 'back_step_tbl' and None in want):
            print(f'{name}: no initialiser in {cfile}')
            bad += 1
            continue
        diffs = compare(name, t[name], want)
        print(f'{name} ({cfile}): ' + ('the same' if not diffs else f'{len(diffs)} difference(s)'))
        for x in diffs:
            print('   ', x)
        bad += len(diffs)
    return bad


def main(args):
    t = read_tables(game_files.read('1ST_READ.BIN'))
    if not args:
        OUT.write_text(dump(t), encoding='utf-8')
        print(f'{OUT.relative_to(ROOT).as_posix()}: {len(t)} tables')
        return
    if args[0] == '--check':
        sys.exit(1 if check(t) else 0)
    if args[0] == '--decomp' and len(args) == 2:
        sys.exit(1 if decomp(t, args[1]) else 0)
    sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
