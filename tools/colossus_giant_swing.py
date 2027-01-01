"""Colossus's full Giant Swing (Marvelous Mayhem): writes patches/colossus_giant_swing.patch.

  python tools/colossus_giant_swing.py [OUT]       (OUT defaults to the patch above)

His Giant Swing (down, down-forward, forward + P) from X-Men: Children of the Atom turns him
and the opponent all the way round, eight drawings each. MvC2 keeps one drawing of his turn,
shown plain then mirrored (15/0), and two ordinary held poses, tilted. The rest of his turn is
still in PL32_DAT.BIN (sprites 432 to 439 on the ground, 440 to 446 in the air), and three
fighters still have the opponent's side: Iceman 871 to 878, Spiral 688 to 695, Silver Samurai
597 to 604, flat and seen from eight sides. Against those three the swing plays in full.
The full swing is held twice as long as the game's own, 120 frames and not 60, to go round more
times (HOLD). Against anyone else nothing changes. The mashing, damage and throw are the game's own
for everyone: the damage and the throw's height go by how fast he is mashing when the hold ends,
and each step of the mashing clock (mash_ck) shows the next drawing.

How it works (names are the NAOMI decompilation's, s_pl32.c):

 - His code is S_PL32A.BIN to S_PL32F.BIN, one copy for each player slot, loaded 0x8000 apart
   from 0x8CE30000. Eight pointers in each, used by the swing's grab and hold only:
     0x26D0, 0x299C  rush_set's, and rush_air_set's and rush_hold's, pl_char_set
                     -> colossus_giant_swing.start
     0x29BC, 0x2AF8, 0x3084  rush_hold's, rush_rise's and rush_air_hold's pl_char_set2
                     -> colossus_giant_swing.step
     0x26E4, 0x29B4  rush_set's, and rush_air_set's and rush_hold's, pls32_00_set
                     -> colossus_giant_swing.ring
     0x3B30          pl32_hold's table, throw 0: rush_hold_pos -> colossus_giant_swing.hold
 - start: the ground turn's first frame (15/9) for 15/0, and for 15/1 the air turn (15/25) from
   the frame that carries the ground turn on (AFTER). step: the next frame, round again at the
   end (the air turn from its second frame). The frame shown is read from its grip (cg_rival),
   so nothing is stored. Against any other opponent both go on to the game's own.
 - ring: the wind rings (pls32_00, types 2 and 3) are left out of the full turn. They are only
   drawn; the swing's sound is the mashing clock's. Both grabs ask for them right after they set
   the hold's length (timer0 = 60), so this sets it to HOLD instead.
 - hold: catch_pos_set at his frame's grip, instead of rush_hold_pos's own table, which has
   room for two grips.
 - Data: section 3 of a character's file, the hold table, has 128 holds for each victim, and
   their frames ask for none past 33 (the Overhead Lift's). The new frames and tables go in
   holds 64 to 127 of the first row, Ryu's, which are empty (their offsets count from
   section 5, so they are negative).
     PL32_DAT.BIN  15/9 (empty) the ground turn, 15/25 (empty, the table's end) the air turn;
                   grips 64 to 78 for the three victims, one a frame; their grips 6 and 7, the
                   swing's last two frames before it lets go (15/2), get the turn's poses too.
     PL09, PL31, PL2F_DAT.BIN  the held poses' table (group 16) copied with eight more poses
                   after its 22 and the empty one: 23 to 30, one for each side.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sh4asm import assemble  # noqa: E402
import caves  # noqa: E402
import game_files  # noqa: E402

ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'colossus_giant_swing.patch'
NAME = 'colossus_giant_swing'

CODE_FILES = [f'S_PL32{s}.BIN' for s in 'ABCDEF']
SLOT0, SLOT = 0x0CE30000, 0x8000
CHAR_SET, CHAR_SET2, CATCH_POS_SET, RING_SET = 0x8C034E8C, 0x8C034F54, 0x8C04CC1C, 0x8C0E8514
HOLD_POS = 0x3014                              # rush_hold_pos in the file
HOOKS = [(0x26D0, CHAR_SET, 'start', "rush_set's pl_char_set"),
         (0x299C, CHAR_SET, 'start', "rush_air_set's and rush_hold's pl_char_set"),
         (0x29BC, CHAR_SET2, 'step', "rush_hold's pl_char_set2"),
         (0x2AF8, CHAR_SET2, 'step', "rush_rise's pl_char_set2"),
         (0x3084, CHAR_SET2, 'step', "rush_air_hold's pl_char_set2"),
         (0x26E4, RING_SET, 'ring', "rush_set's pls32_00_set"),
         (0x29B4, RING_SET, 'ring', "rush_air_set's and rush_hold's pls32_00_set")]
HOLD_HOOK = 0x3B30                             # pl32_hold's table, throw 0

CATCH, CAUGHT = 15, 16                         # animation groups: throwing, being held
GROUND, AIR = 9, 25                            # 15/9 and 15/25, both empty
GRIP0 = 64                                     # the ground turn's first grip; the air turn's follow
SPARE = 64                                     # each row of the hold table is empty from here: 512 bytes
HOLD = 120                                     # the full turn's hold, in frames (the game's own: 60; 127 at most)
POSES = 22                                     # held poses each character has (then an empty one)
POSE0 = POSES + 1                              # the first new one

# The sides, by where the opponent's head points: right (behind Colossus), left (ahead of him),
# A away from us, T toward us.
SIDES = ('R', 'RA', 'A', 'LA', 'L', 'LT', 'T', 'RT')
# Colossus's drawings: (sprite, the opponent's side, his hands x, y); y up is negative, as drawn.
# On the ground each of the eight sides has one; in the air he has none for LT and RT.
TURN = [(432, 'L', -52, -60), (433, 'LT', -38, -56), (434, 'T', 6, -55), (435, 'RT', 68, -78),
        (436, 'R', 50, -84), (437, 'RA', 48, -78), (438, 'A', 26, -80), (439, 'LA', -12, -76)]
AIR_TURN = [(440, 'RA', 32, -83), (441, 'A', -22, -95), (442, 'LA', -82, -92), (443, 'L', -86, -90),
            (444, 'T', -10, -98), (445, 'R', 62, -116), (446, 'RA', 52, -122)]
AIR_LOOP = 1                                   # the air turn goes round from its second frame
AFTER = (4, 4, 5, 5, 0, 1, 2, 3)               # the air turn's frame after each of the ground turn's
assert sorted(t[1] for t in TURN) == sorted(SIDES)
LAST = {6: 1, 7: 2}                            # 15/2's grips 6 and 7: sprites 447, 448, drawn as 441, 442
FRONT = 'T'                                    # the opponent is drawn over Colossus on this side only

# The opponents: the sprite for each side, and where its ankles are, x, y from its position
VICTIMS = {
    0x09: ('Iceman', dict(R=(871, -64, 15), RA=(872, -48, 28), A=(873, 0, 40), LA=(874, 48, 28),
                          L=(875, 64, 15), LT=(876, 46, -4), T=(877, 0, -12), RT=(878, -46, -4))),
    0x31: ('Spiral', dict(R=(688, -62, -2), RA=(689, -40, 10), A=(690, 0, 30), LA=(691, 40, 10),
                          L=(692, 62, -2), LT=(693, 40, -8), T=(694, 0, -10), RT=(695, -40, -8))),
    0x2F: ('Silver Samurai', dict(R=(597, -80, -2), RT=(598, -52, -24), T=(599, 0, -28), LT=(600, 46, -24),
                                  L=(601, 80, -2), LA=(602, 70, 12), A=(603, 0, 20), RA=(604, -70, 12))),
}


def grip(victim, side, hx, hy):
    """The hold table's entry that puts the opponent's ankles in his hands."""
    _, ax, ay = VICTIMS[victim][1][side]
    prio = -1 if side == FRONT else 1          # above 0: Colossus is drawn over him
    return struct.pack('<hhBBbB', hx - ax, ay - hy, POSE0 + SIDES.index(side), 0, prio, 0)


def anim_frame(sprite, ctr, grip_no=0, boxes=0, end=False):
    f = bytearray(20)
    f[2], f[3], f[8] = ctr, 0x80 if end else 0, 0x80
    struct.pack_into('<I', f, 4, sprite)
    f[0x10], f[0x12] = grip_no, boxes
    return bytes(f)


class Dat:
    """A character's file: its sections, and lines that change it."""

    def __init__(self, char):
        self.name = f'PL{char:02X}_DAT.BIN'
        self.d = game_files.read(self.name)
        self.sec = struct.unpack_from('<16I', self.d, 0)
        self.s3, self.s5 = self.sec[3], self.sec[5]
        self.free = self.s3 + SPARE * 8                 # Ryu's row
        self.end = self.s3 + 1024
        assert not any(self.d[self.free:self.end]), f'{self.name}: the spare holds are not empty'
        self.lines = [f'file /{self.name}    # {VICTIMS[char][0] if char in VICTIMS else "Colossus"}']

    def u32(self, o):
        return struct.unpack_from('<I', self.d, o)[0]

    def group(self, g):
        return self.s5 + self.u32(self.s5 + 0x100 + 4 * g)

    def edit(self, o, new, note):
        self.lines.append(caves.edit_line(f'{o:08X}', self.d[o:o + len(new)], new.hex(' '), note))

    def add(self, data, note, size=20):
        """data into the spare holds, size bytes a line; its offset from section 5."""
        at = self.free
        for k in range(0, len(data), size):
            self.edit(at + k, data[k:k + size], note if not k else f'{note}, +{k:#x}')
        self.free += len(data)
        assert self.free <= self.end
        return at - self.s5

    def offset(self, v):
        return struct.pack('<I', v & 0xFFFFFFFF)


def colossus():
    f = Dat(0x32)
    g = f.group(CATCH)
    n = GRIP0
    for anim, turn, what in ((GROUND, TURN, 'the ground turn'), (AIR, AIR_TURN, 'the air turn')):
        assert f.u32(g + 4 * anim) == 0, anim
        data = b''.join(anim_frame(s, 16, n + k, end=k == len(turn) - 1) for k, (s, *_) in enumerate(turn))
        at = f.free - f.s5
        data += f.offset(at)                   # after its last frame: from the first again
        assert f.add(data, f'{what}, {CATCH}/{anim}') == at
        f.edit(g + 4 * anim, f.offset(at), f'{CATCH}/{anim} (empty) -> {what}')
        n += len(turn)
    for v, (name, _) in VICTIMS.items():
        row = f.s3 + v * 1024
        for k, (s, side, hx, hy) in enumerate(TURN + AIR_TURN, GRIP0):
            assert not any(f.d[row + 8 * k:row + 8 * k + 8]), (v, k)
            f.edit(row + 8 * k, grip(v, side, hx, hy), f'{name}, grip {k}: sprite {s}')
        for k, i in LAST.items():
            s, side, hx, hy = AIR_TURN[i]
            f.edit(row + 8 * k, grip(v, side, hx, hy), f'{name}, grip {k}: as sprite {s}\'s')
    return f.lines


def victim(v):
    f = Dat(v)
    name, sides = VICTIMS[v]
    poses = []
    for side in SIDES:
        at = f.free - f.s5
        f.add(anim_frame(sides[side][0], 4, boxes=1, end=True) + f.offset(at), f'sprite {sides[side][0]}', 24)
        poses.append(at)
    g = f.group(CAUGHT)
    old = f.d[g:g + 4 * POSES]
    assert f.u32(g + 4 * POSES) == 0 and all(f.u32(g + 4 * i) for i in range(POSES)), name
    at = f.add(old + bytes(4) + b''.join(f.offset(p) for p in poses), 'the held poses, and the eight sides', 16)
    f.edit(f.s5 + 0x100 + 4 * CAUGHT, f.offset(at), 'group 16 -> the held poses above')
    return f.lines


def is_ours(yes):
    """r0 = the opponent's character: to `yes` if it has the turn's poses, else on."""
    return '\n'.join(f'    cmp/eq  #{v:#x},r0\n    bt      {yes}' for v in VICTIMS)


OPPONENT = '''
    mov.w   =0x1C8,r0
    mov.l   @(r0,r4),r1         ! catch_w, the opponent he holds
    mov.b   @(1,r1),r0          ! its pl_type'''


def code_start():
    """pl_char_set( pl_w, group, no ) at the grab, or the rise after the hold."""
    after = sum(v << (4 * i) for i, v in enumerate(AFTER))
    return assemble(f'''{OPPONENT}
{is_ours('ours')}
    mov.l   ={CHAR_SET:#x},r0
    jmp     @r0
    nop
ours:
    tst     r6,r6
    bt/s    ground
    mov     #0,r7
    mov.w   =0x150,r0           ! into the air: go on from the ground turn's frame
    mov.b   @(r0,r4),r0
    extu.b  r0,r0
    add     #-{GRIP0},r0
    mov     #{len(TURN)},r1
    cmp/hs  r1,r0
    bt      air                 ! grabbed in the air: its first frame
    mov.l   ={after:#x},r7
after:
    tst     r0,r0
    bt      got
    shlr2   r7
    shlr2   r7
    bra     after
    add     #-1,r0
got:
    mov     #15,r0
    and     r0,r7
air:
    bra     go
    mov     #{AIR},r6
ground:
    mov     #{GROUND},r6
go:
    mov.l   ={CHAR_SET2:#x},r0
    jmp     @r0
    nop
''')


def code_step():
    """pl_char_set2( pl_w, group, no, frame ) at each step of the mashing clock."""
    return assemble(f'''{OPPONENT}
{is_ours('ours')}
    bra     go
    nop
ours:
    mov.w   =0x150,r0
    mov.b   @(r0,r4),r7
    extu.b  r7,r7
    add     #-{GRIP0 - 1},r7    ! the next frame
    tst     r6,r6
    bf      air
    mov     #{len(TURN) - 1},r0
    and     r0,r7
    bra     go
    mov     #{GROUND},r6
air:
    add     #-{len(TURN)},r7
    mov     #{len(AIR_TURN)},r0
    cmp/hs  r0,r7
    bf/s    go
    mov     #{AIR},r6
    mov     #{AIR_LOOP},r7
go:
    mov.l   ={CHAR_SET2:#x},r0
    jmp     @r0
    nop
''')


def code_ring():
    """pls32_00_set( pl_w, type, kind ): with the full turn no wind rings, and a longer hold."""
    return assemble(f'''{OPPONENT}
{is_ours('ours')}
    mov.l   ={RING_SET:#x},r0
    jmp     @r0
    nop
ours:
    mov     #{HOLD},r0
    rts
    mov.w   r0,@(0x1C,r4)       ! timer0
''')


def code_hold():
    """pl32_hold's throw 0 ( the opponent )."""
    return assemble(f'''
    mov.b   @(1,r4),r0
{is_ours('ours')}
    mov.w   =0x1C8,r0
    mov.l   @(r0,r4),r3         ! the thrower, whose copy of the code this is
    mov.w   =0x1A4,r0
    mov.b   @(r0,r3),r1
    extu.b  r1,r1
    shll16  r1
    shlr    r1
    mov.l   ={SLOT0 + HOLD_POS:#x},r2
    add     r2,r1
    jmp     @r1                 ! rush_hold_pos
    nop
ours:
    mov.w   =0x1C8,r0
    mov     r4,r5
    mov.l   ={CATCH_POS_SET:#x},r2
    jmp     @r2                 ! catch_pos_set( Colossus, the opponent )
    mov.l   @(r0,r4),r4
''')


HEADER = '''# Colossus's full Giant Swing (Marvelous Mayhem). Generated by tools/colossus_giant_swing.py;
# edit that, not this file.
# Against Iceman, Spiral and Silver Samurai, his Giant Swing (down, down-forward, forward + P)
# turns all the way round, as in X-Men: Children of the Atom, with drawings the game has and
# never shows, and without MvC2's wind rings, and is
# held twice as long. Its mashing, damage and throw are the game's own.
# See tools/colossus_giant_swing.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        L.append(f'file /{name}    # Colossus, code copy {"ABCDEF"[k]}')
        for o, old, entry, what in HOOKS:
            assert struct.unpack_from('<I', d, o)[0] == old, (name, hex(o))
            L.append(caves.edit_line(f'{o:08X}', d[o:o + 4], f'{{{NAME}.{entry}}}', what))
        assert struct.unpack_from('<I', d, HOLD_HOOK)[0] == SLOT0 + k * SLOT + HOLD_POS, name
        L.append(caves.edit_line(f'{HOLD_HOOK:08X}', d[HOLD_HOOK:HOLD_HOOK + 4], f'{{{NAME}.hold}}',
                                 "pl32_hold's table, throw 0"))
    L += colossus()
    for v in VICTIMS:
        L += victim(v)
    L += ['', '# The code: pieces the build places in free space in 1ST_READ.BIN (tools/caves.py).',
          'file /1ST_READ.BIN']
    size = 0
    for name, (c, relocs), note in (('start', code_start(), "the turn's first frame"),
                                    ('step', code_step(), "the turn's next frame"),
                                    ('ring', code_ring(), 'no wind rings with the full turn, and a longer hold'),
                                    ('hold', code_hold(), 'where the opponent is held')):
        L += caves.piece_lines(f'{NAME}.{name}', c, relocs, note=note)
        size += len(c)
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({size} bytes of code)')


if __name__ == '__main__':
    main()
