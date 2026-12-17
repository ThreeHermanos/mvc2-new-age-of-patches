"""Start commands a feature can let each character choose (Marvelous Mayhem).

Features that start with a command of their own (Custom Combo, Speed-Up, ...) take
it from one catalog, COMMANDS, so a player can move a feature to another command
when its default clashes with a character's own move, or with another feature.
The catalog is numbered from 1 in its order, and settings save that number, so a
new command goes at the end and none is ever taken out or moved.

The records are one shared piece, start_commands.records (REC_SIZE bytes each, in
the game's command record format), in patches/start_commands.patch, which this
tool writes (feature start_commands.core, which the features need). Each feature
that uses it:
  - keeps a byte per character id in a piece of its own (e.g. custom_combo.command,
    speed_up.command): 0 the feature's own default, k command k;
  - at run time, with a byte k > 0, reads record k (`record_of`) with the game's
    command reader 0x8C054E58 instead of its default's (Custom Combo, Speed-Up,
    Flight);
  - offers the menu `presets()` per character on patch_notes.html, through a
    settings generator (`edits()`, `check_params()`), e.g. custom_combo_shadows
    (<character>_command) or speed_up_command (<character>).

`clashes(i)` lists the commands character i has a move of their own on;
`page_setting()` gives a menu what the patch page needs to warn of a clash: with
one of the character's own moves, with Flight's command, or with another feature's
start command on the same character (two commands with the same buttons, one's
motion inside the other's: `overlaps()`).

A record: n steps, 0x8000 (the buttons all pressed together), the special number
ID, 0, the n steps (directions of +0x34A: forward 0x0800, back 0x0400, down
0x1000), the buttons (LP 0x0200, HP 0x0100, LK 0x0040, HK 0x0020). The reader
(com_nml_ck) passes a record at once when a computer player has picked its special
number (cpu_sp_flag, cpu_sp_no), so ID is 0x7E, which no character's records use
(tools/speed_up.py): a computer player never starts one of these by number.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_files  # noqa: E402

F, DF, D, DB, B = 0x0800, 0x1800, 0x1000, 0x1400, 0x0400
PP, KK = 0x0300, 0x0060
HCB, BDDB, QCB = (F, DF, D, DB, B), (B, D, DB), (D, DB, B)
HCF = (B, DB, D, DF, F)
# (steps, buttons, name), numbered from 1. Append only.
COMMANDS = [(HCB, PP, 'Half circle back + LP+HP'),
            (BDDB, PP, 'Back, down, down-back + LP+HP'),
            (HCB, KK, 'Half circle back + LK+HK'),
            (BDDB, KK, 'Back, down, down-back + LK+HK'),
            (QCB, KK, 'Quarter circle back + LK+HK'),
            (QCB, PP, 'Quarter circle back + LP+HP'),
            (HCF, PP, 'Half circle forward + LP+HP'),
            (HCF, KK, 'Half circle forward + LK+HK')]
REC_SIZE = 24                  # 8 + 2 a step (up to 7) + 2, padded
ID = 0x7E                      # the records' special number (see above)


def record(steps, buttons):
    """One command record, REC_SIZE bytes."""
    r = struct.pack(f'<4H{len(steps)}HH', len(steps), 0x8000, ID, 0, *steps, buttons)
    assert len(r) <= REC_SIZE
    return r + bytes(REC_SIZE - len(r))


def records():
    """The catalog's records, command k at (k - 1) * REC_SIZE."""
    return b''.join(record(s, b) for s, b, _ in COMMANDS)


def number(steps, buttons):
    """The catalog number of a command (1 on)."""
    return next(k + 1 for k, (s, b, _) in enumerate(COMMANDS) if (s, b) == (tuple(steps), buttons))


ARROW = {F: '\u2192', DF: '\u2198', D: '\u2193', DB: '\u2199', B: '\u2190'}   # facing right
BUTTONS = {PP: 'PP', KK: 'KK'}             # both punches, both kicks


def arrows(k):
    """Command k in arrow notation, for a character facing right: '↓↙← + KK'."""
    steps, buttons, _ = COMMANDS[k - 1]
    return ''.join(ARROW[s] for s in steps) + ' + ' + BUTTONS[buttons]


def presets():
    """A per-character menu: [[label, value]], 0 the feature's own default; the
    commands in arrow notation."""
    return [['Default', 0]] + [[arrows(k + 1), k + 1] for k in range(len(COMMANDS))]


def record_of(a, lit='RECORD'):
    """Asm: r2 = a command number (1 on) -> r5 = its record, from the literal `lit`
    (Sym(PIECE), the shared records). Uses r1, r2."""
    assert REC_SIZE == 24
    a.w(0x72FF)                # add #-1,r2
    a.w(0x4208)                # shll2 r2
    a.w(0x4200)                # shll r2               * 8
    a.w(0x6523)                # mov r2,r5
    a.w(0x352C)                # add r2,r5
    a.w(0x352C)                # add r2,r5             * 24
    a.movl(1, lit)             # mov.l RECORD,r1
    a.w(0x351C)                # add r1,r5             its record


def own_records(i):
    """Character i's own command records in their S_PLxxA.BIN, as (steps, buttons,
    all pressed): every record of 1 to 7 steps the game's format allows there."""
    d = game_files.read(f'S_PL{i:02X}A.BIN')
    out = set()
    dirs = {0, F, DF, D, DB, B, 0x2000, 0x2800, 0x2400}   # 0 a step of no direction; up, up-forward, up-back
    for at in range(0, len(d) - 10, 2):
        n, flags = struct.unpack_from('<2H', d, at)
        if not 1 <= n <= 7 or at + 8 + 2 * n + 2 > len(d):
            continue
        steps = struct.unpack_from(f'<{n}H', d, at + 8)
        if not all(s in dirs for s in steps):
            continue
        buttons = struct.unpack_from('<H', d, at + 8 + 2 * n)[0]
        if buttons and not buttons & ~0x0360:
            out.add((steps, buttons, bool(flags & 0x8000)))
    return out


# Moves the finder can't see as a record of these steps, by character id: Zangief's
# 360 + LP+HP hyper passes through half circle back + LP+HP (tools/custom_combo.py).
OWN_EXTRA = {0x01: [1]}
FLIGHT = 5                     # Flight's command (tools/flight.py): quarter circle back + LK+HK


def contains(a, b):
    """Whether steps b appear in a row inside steps a."""
    n = len(b)
    return any(a[j:j + n] == b for j in range(len(a) - n + 1))


def overlaps():
    """[a, b] for every two different catalog numbers that clash: the same buttons,
    and one's steps contain the other's, so doing the longer one does both."""
    return [[a + 1, b + 1] for a, (sa, ba, _) in enumerate(COMMANDS) for b, (sb, bb, _) in enumerate(COMMANDS)
            if a < b and ba == bb and (contains(sa, sb) or contains(sb, sa))]


def menu(feature, suffix, ids, slug, base, default, flight_default=None):
    """A feature's start command menu on patch_notes.html (tools/patch_notes.py).
    "Default" (0) is the feature's own default, catalog number `base`; a character
    whose default is another command (`default(i)`) is shown on that command, marked
    "(own)" ('own': the menu's value 0 builds it for them). 'start' carries what the
    clash warnings need: each character's default, their default while Flight gives
    them flight (`flight_default(i)`, where it differs), the commands they have a
    move of their own on, the catalog's overlapping pairs and Flight's command."""
    start = {'dflt': {slug(i): default(i) for i in ids},
             'moves': {slug(i): sorted(set(clashes(i)) | set(OWN_EXTRA.get(i, []))) for i in ids},
             'overlap': overlaps(), 'flight': FLIGHT, 'base': base}
    if flight_default:
        start['dfly'] = {slug(i): flight_default(i) for i in ids if flight_default(i) != default(i)}
    return {'feature': feature, 'suffix': suffix, 'name': 'Start command', 'default': 0,
            'options': presets(), 'own': {slug(i): default(i) for i in ids if default(i) != base},
            'start': start}


def clashes(i):
    """The catalog numbers character i has a move of their own on: a record with
    the same buttons, all pressed, whose steps contain the command's in a row."""
    own = own_records(i)
    hit = []
    for k, (steps, buttons, _) in enumerate(COMMANDS):
        n = len(steps)
        if any(all_ and b == buttons and any(s[j:j + n] == steps for j in range(len(s) - n + 1))
               for s, b, all_ in own):
            hit.append(k + 1)
    return hit


def edits(params, ids, slug, piece, feature, file='/1ST_READ.BIN'):
    """A settings generator's edits: {<character> or 'all': number} -> a byte per
    character id in `piece` (0 = the feature's default). A character's own wins."""
    from caves import Sym
    by_slug = {slug(i): i for i in ids}
    every, each = {}, {}
    for k, text in params.items():
        if k == 'all':
            into, who = every, ids
        elif k in by_slug:
            into, who = each, [by_slug[k]]
        else:
            sys.exit(f'{feature}.{k}: unknown setting ({feature}.<character>=<0-{len(COMMANDS)}>, '
                     f'or {feature}.all)')
        try:
            v = int(text, 0)
        except ValueError:
            sys.exit(f'{feature}.{k}={text}: expected a number from 0 to {len(COMMANDS)}')
        if not 0 <= v <= len(COMMANDS):
            sys.exit(f'{feature}.{k}={v}: must be 0 (the default) to {len(COMMANDS)}')
        for i in who:
            into[i] = v
    want = {**every, **each}
    return [(file, Sym(piece, i), b'\x00', bytes([v]),
             f'{feature}: {slug(i)} start command {v} ({COMMANDS[v - 1][2]})')
            for i, v in sorted(want.items()) if v]


def check_params(ids, slug):
    """Settings that write every byte, for `mvc2.py check`."""
    return {slug(i): str(len(COMMANDS)) for i in ids}


PIECE = 'start_commands.records'
CORE = 'start_commands.core'   # the feature that holds it
PATCH = game_files.PATCHES / 'start_commands.patch'
FEATURES = game_files.PATCHES / 'features.txt'
MARK_BEGIN, MARK_END = '# >>> start_commands: written by tools/start_commands.py', '# <<< start_commands'


def write_features():
    """The start_commands block of features.txt: the shared records' feature."""
    L = [MARK_BEGIN,
         '# The start command records Custom Combo, Speed-Up and Flight share',
         '# (tools/start_commands.py); their cores need it.',
         f'{CORE}: start_commands', MARK_END]
    s = FEATURES.read_text()
    if MARK_BEGIN in s:
        head, rest = s.split(MARK_BEGIN, 1)
        s = head + '\n'.join(L) + rest.split(MARK_END, 1)[1]
    else:
        anchor = '# >>> speed_up: written by tools/speed_up.py'
        assert s.count(anchor) == 1
        s = s.replace(anchor, '\n'.join(L) + '\n' + anchor)
    FEATURES.write_text(s)


def main():
    import caves
    PATCH.write_text('\n'.join([
        '# The start commands features let a character choose (Custom Combo, Speed-Up,',
        '# Flight). Generated by tools/start_commands.py; edit that, not this file.',
        '# One shared piece: the command records, numbered from 1 in the list\'s order.',
        '', 'file /1ST_READ.BIN',
        *caves.piece_lines(PIECE, records(), note=f'start command records, {REC_SIZE} bytes each: ' + '; '.join(
            f'{k + 1} {n}' for k, (_, _, n) in enumerate(COMMANDS))), '']))
    write_features()


def print_clashes():
    from magic_rom_gen import slug
    import char_table
    for i in char_table.IDS:
        c = clashes(i)
        if c:
            print(f'{slug(i)}: ' + '; '.join(COMMANDS[k - 1][2] for k in c))


if __name__ == '__main__':
    main()
    print_clashes()
