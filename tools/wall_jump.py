"""Wall Jump (Marvelous Mayhem), picked by character: the game's own wall jump.

  python tools/wall_jump.py

Writes patches/wall_jump.patch (the core: feature wall_jump.core),
patches/wall_jump/<character>.patch (wall_jump.<character>) and the wall_jump
block of patches/features.txt (tools/char_table.py). Reads game/1ST_READ.BIN and
game/PLxx_DAT.BIN (the animations each character gets).

How the game's wall jump works (1ST_READ.BIN; names from the NAOMI decompilation,
pl_wall_jump_ck and act_wall_jump):

 - Who has it: the jump tick (action 3, 0x8C0482C0) and the super jump tick (0x0E,
   0x8C048AA2) test the ability masks, a bit per character id (+0x414, 1 << id;
   ids 32 and up in +0x418):
       (+0x414 & 0x184010A0) | (+0x418 & 0x02000801)
   (literals 0x8C04837C/0x8C048380 and 0x8C048B7C/0x8C048B80), then `bt` past the
   call (0x8C0482F0, 0x8C048ACC) for the others, else call the wall jump check
   0x8C051D56 through a literal (0x8C048384, 0x8C048B84). Nonzero: the tick stops.
   That is Strider, Wolverine, Spider-Man, Marrow, Chun-Li, Mega Man, Felicia,
   Sabretooth and Bone Wolverine (NATIVE, read from the masks). In the tick it comes
   after the attack check (0x8C0518A0, where Extra Jump hooks) and the guard check
   (0x8C0526D6) and before the game's own air jump (0x8C051BEC).
 - The check 0x8C051D56, in the air (action 3 or 0x0E):
     * against a screen edge: +0x1FD wall_flag, 1 the right edge, 2 the left;
     * the stick held away from that edge: (+0x1FD | (+0x340 & 0x0C00) >> 10) == 3,
       +0x340 being the raw stick held (0x0800 left, 0x0400 right). Felicia (0x20)
       instead wants the edge's own direction newly pressed (+0x348), toward the
       wall: her action 0x19 is her own wall cling (her table +0x428, entry +0x58);
     * no air dash or wall jump yet in this jump: +0x1D5 == 0;
     * high enough and not too high: floor (+0x41C) + 240.0 <= y (+0x38) <
       floor + 1028.57 (112 to 480 dots; DOT_Y = 15/7).
   Then the speeds: up held too (+0x340 & 0x2000) x 5.0, y 21.43, gravity -1.0714
   (a high wall jump); else x 8.333, y 12.857, gravity -0.9375 (+0x5C, +0x60,
   +0x6C; +0x68 = 0). +0x1D2 (facing) = (+0x1FD >> 1) & 1, away from the wall;
   +0x130 (drawn facing) = the other way, toward the wall; the x speed points away
   from the wall. Action 0x19 through set_act_raw 0x8C0530D8 (no start: the
   start table entry 0x19 is never run), +6 = +7 = 0, and it returns 1.
 - Action 0x19's tick (0x8C04975C, tick table 0x8C14E5FC entry 0x19), the kick:
     * its first frame (+6 == 0): +6 = 1, +0x1D5 += 1 (no air dash after it, and no
       second wall jump until a jump from the ground clears it), +0x1D4 = 0 (the air
       specials back), +0x1D6 = 0x11 (the air normals back), +0x1F9 = 2, and the
       animation group 1 (the jump group) variant 12, the wall kick: a jmp to
       0x8C034E8C (r5 = 1, r6 = 12) through the literal 0x8C0497D4, loaded only
       there (0x8C0497AE);
     * then each frame only the animation runs (0x8C034DEE): no speeds, no gravity,
       so the character holds against the wall for the kick's length (6 to 12
       frames). A frame's cg_type (+0x141, signed) moves it 5/3 px a unit toward the
       wall (Wolverine's last kick frame: 28) and is cleared;
     * when the kick's last frame ends (0x8C034DEE < 0): set_act_raw(2) (no start
       again), +6 = 1, +0x1F9 = 2, +0x130 = +0x1D2 (it turns away from the wall), and
       the flight animation: Wolverine and Bone Wolverine the forward jump (group 1
       variant 1) from its 2nd frame (0x8C034F54), the others group 1 variant 9
       (the jump's top/falling pose).
 - Next frame action 2's tick (0x8C04823E, the take-off tick) sees no take-off
   frame (cg_type & 15 == 0), so at once: +0x1D9 = 0 (0x8C048270: the game's own
   air jumps back, so Strider, Marrow and Chun-Li can air jump again), +0x1F9 = 2,
   +6 += 1, set_act_raw(3) and the jump tick: it flies off with the speeds above.
   The wall jump never goes through the action start table (0x8C14EA7C), so
   nothing hooked on start entries 2 or 0x0D (Extra Jump's `ground`) sees it.
 - The kick animation exists only for the wall jumpers: group 1 has 12 animations
   (0-2 the jumps, 3-5 the landings, 6-8 the super jumps, 9-11 the falling poses)
   and a 13th, the kick, only for them (Zangief's and Anakaris' 13th are something
   else). The game reads the list without a bound, so variant 12 for anyone else
   would play whatever follows it.

What this patch does (the new code is pieces the build places in free space,
tools/caves.py):

 - `check`: in both ticks the `bt` past the wall jump (0x8C0482F0, 0x8C048ACC:
   05 89, bt +5) becomes a nop (09 00), so the call is always made, and the call's
   literal (0x8C048384, 0x8C048B84) points at this piece instead of 0x8C051D56. The
   game's own mask test still sets T (tst r2,r2) just before; nothing between it
   and the piece (the nop, mov.l, jsr and its delay slot mov r14,r4) touches T. So:
   T clear (a wall jumper by the game's masks) -> the game's check; else a
   character whose byte in wall_jump.chars (by character id, +0x01) is set -> the
   game's check; else return 0, as when the game skipped the call. Everything from
   there on (the conditions, speeds, action 0x19, the resets) is the game's own.
 - `kick`: the kick animation's literal (0x8C0497D4) points at this piece instead
   of 0x8C034E8C: it reads the character's group and variant from wall_jump.kicks
   (2 bytes per character id) and goes on to 0x8C034E8C. The game's wall jumpers
   have 1, 12 there, their own kick, so for them nothing changes.

The kick for the others (wall_jump.kicks, chosen by kicks() below from each
character's own animations in game/PLxx_DAT.BIN; the flight after it stays the
game's, variant 9):
 - their landing (group 1 variant 3), a crouch, the nearest thing they have to the
   wall jumpers' crouch against the wall, when it is short (12 frames or less: the
   native kicks are 6 to 12) and has no cg_type (which action 0x19's tick would
   take as a shove);
 - else their falling pose (variant 9), the pose the natives leave the wall in;
 - Iceman: every animation in his jump group has cg_type 0x80 (his ice), a shove of
   213 px; he gets group 6 (his air guard group) variant 3, a plain mid-air pose.
Their normal jump (variant 0-2) can't be the kick: action 0x19 holds the
character against the wall until the kick animation ends, and the forward jump
lasts mostly 30 to 50 frames (up to 94; Iceman's 294), take-off crouch included.

Air jumps after a wall jump: the game clears +0x1D9 itself (action 2's tick, above),
so the game's own double/triple jumps come back without help. Extra Jump's own
count (extra_jump.state) is not reset by a wall jump: the wall jump reaches the air
through action 2's tick, not its start; that reset belongs in Extra Jump, on action
2's tick (tick table 0x8C14E5FC entry 2, 0x8C14E604), where the game clears +0x1D9.
In the jump ticks Extra Jump's air jump (on the attack check) comes before the wall
jump, so up pressed with an extra jump left jumps up rather than off the wall.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm, NAMES  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402
import char_table  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
BASE = 0x8C000000              # any 4-aligned base: the pieces are placed later
OUT = ROOT / 'patches' / 'wall_jump.patch'

CHECK = 0x8C051D56             # the game's wall jump check (pl_wall_jump_ck)
ANIM = 0x8C034E8C              # set an animation (r4 char, r5 group, r6 variant)
# Per tick: the bt past the wall jump, the call's literal, the mask literals.
TICKS = {
    'jump (action 3)': (0x8C0482F0, 0x8C048384, 0x8C04837C, 0x8C048380),
    'super jump (action 0x0E)': (0x8C048ACC, 0x8C048B84, 0x8C048B7C, 0x8C048B80),
}
KICK_LIT, KICK_JMP = 0x8C0497D4, 0x8C0497B0   # action 0x19's kick animation: literal, jmp
JUMP_GROUP, KICK_VARIANT = 1, 12
LANDING, FALL = 3, 9                          # group 1 variants
SHORT = 12                                    # frames: a landing this short is the kick
OVERRIDES = {0x09: (6, 3)}                    # Iceman: see the docstring
PLACEHOLDER = '# WALL_JUMP_PLACEHOLDER'


def u16(d, a):
    return struct.unpack_from('<H', d, a - LOAD)[0]


def u32(d, a):
    return struct.unpack_from('<I', d, a - LOAD)[0]


def loaders(d, lit):
    """The PC-relative mov.l / mov.w instructions that load the literal at lit."""
    out = []
    for a in range(max(LOAD, lit - 1024), lit, 2):
        op = u16(d, a)
        if op >> 12 == 0xD and (a & ~3) + 4 + (op & 0xFF) * 4 == lit:
            out.append(a)
        if op >> 12 == 0x9 and a + 4 + (op & 0xFF) * 2 in (lit, lit + 2):
            out.append(a)
    return out


def native(d):
    """Character ids in the game's wall jump masks, the same in both ticks."""
    masks = {(u32(d, lo), u32(d, hi)) for _, _, lo, hi in TICKS.values()}
    assert masks == {(0x184010A0, 0x02000801)}, masks
    lo, hi = masks.pop()
    return [i for i in range(0x3B) if (lo >> i & 1 if i < 32 else hi >> (i - 32) & 1)]


def anim_groups(i):
    """PLxx_DAT.BIN's animation groups: section 5 (the character's +0x168), whose
    group table (the u16 +0x132, most often 0x100) is found as tools/sprite_dump.py
    does. -> (data, section 5 offset, [[animation offset or 0, ...] per group])."""
    d = game_files.read(f'PL{i:02X}_DAT.BIN')
    S = struct.unpack_from('<16I', d, 0)
    s5, limit = S[5], S[6] - S[5]
    r = lambda a: struct.unpack_from('<I', d, a)[0]
    for go in range(0, min(limit, 0x4000), 4):
        first = r(s5 + go)
        ng = (first - go) // 4
        if (first - go) % 4 or not 20 <= ng <= 40:
            continue
        if all(v == 0 or first <= v < limit for v in (r(s5 + go + 4 * k) for k in range(ng))):
            break
    else:
        raise ValueError(f'PL{i:02X}: no animation group table')
    goffs = [r(s5 + go + 4 * k) for k in range(ng)]
    lists = sorted(set(v for v in goffs if v))
    first_anim = min(r(s5 + v) for v in lists if r(s5 + v))
    groups = []
    for o in goffs:
        end = min([v for v in lists if v > o] + [first_anim]) if o else o
        groups.append([r(s5 + o + 4 * k) for k in range((end - o) // 4)])
    return d, s5, groups


def frames(d, s5, off):
    """An animation's 20-byte frames: [(cg_type, frames shown)] to the last (+3 & 0x80)."""
    out, a = [], s5 + off
    while True:
        out.append((d[a + 1], d[a + 2]))
        if d[a + 3] & 0x80 or len(out) > 64:
            return out
        a += 20


def kicks(nat):
    """2 bytes per character id: the kick's animation group and variant."""
    out = bytearray(2 * char_table.SIZE)
    for i in range(0x3B):
        if i in nat:
            out[2 * i:2 * i + 2] = bytes((JUMP_GROUP, KICK_VARIANT))
            continue
        if i not in char_table.IDS:
            continue
        d, s5, g = anim_groups(i)
        get = lambda gv: frames(d, s5, g[gv[0]][gv[1]])
        clean = lambda gv: g[gv[0]][gv[1]] and not any(cg for cg, _ in get(gv))
        land, fall = (JUMP_GROUP, LANDING), (JUMP_GROUP, FALL)
        if i in OVERRIDES:
            k = OVERRIDES[i]
        elif clean(land) and sum(n for _, n in get(land)) <= SHORT:
            k = land
        elif clean(fall):
            k = fall
        else:
            sys.exit(f'{NAMES[i]}: no kick animation (add one to OVERRIDES)')
        assert clean(k) and sum(n for _, n in get(k)) <= 32, (NAMES[i], k)
        out[2 * i:2 * i + 2] = bytes(k)
    for i in nat:                  # the natives' own kick, Felicia aside (her own routine)
        if i != 0x20:
            d, s5, g = anim_groups(i)
            assert len(g[JUMP_GROUP]) > KICK_VARIANT and g[JUMP_GROUP][KICK_VARIANT], NAMES[i]
    return bytes(out)


def code_check():
    """Called (jsr) where the game calls its wall jump check; r4 = character, T set
    by the game's mask test (T clear: a wall jumper)."""
    a = Asm(BASE)
    a.bf('game')               # bf game               the game's own wall jumpers
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'CHARS')         # mov.l CHARS,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0
    a.w(0x2008)                # tst r0,r0
    a.bt('no')                 # not picked
    a.label('game')
    a.movl(0, 'CHECK')         # mov.l CHECK,r0
    a.w(0x402B)                # jmp @r0               the game's check (r4 kept)
    a.w(0x0009)                #  nop
    a.label('no')
    a.w(0x000B)                # rts                   0: no wall jump, as before
    a.w(0xE000)                #  mov #0,r0
    a.long('CHARS', Sym('wall_jump.chars'))
    a.long('CHECK', CHECK)
    return a.build(), a.relocs


def code_kick():
    """Reached (jmp) where action 0x19's tick sets the kick animation; r4 =
    character, r5 = 1, r6 = 12, the tick's frame already popped."""
    a = Asm(BASE)
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x4000)                # shll r0               2 bytes a character
    a.movl(1, 'KICKS')         # mov.l KICKS,r1
    a.w(0x051C)                # mov.b @(r0,r1),r5     group
    a.w(0x7001)                # add #1,r0
    a.w(0x061C)                # mov.b @(r0,r1),r6     variant
    a.movl(0, 'ANIM')          # mov.l ANIM,r0
    a.w(0x402B)                # jmp @r0               the game's animation set
    a.w(0x0009)                #  nop
    a.long('KICKS', Sym('wall_jump.kicks'))
    a.long('ANIM', ANIM)
    return a.build(), a.relocs


HEADER = """# Wall Jump core (Marvelous Mayhem). Generated by tools/wall_jump.py; edit that, not this file.
#
# Shared code only: on its own it changes nothing. Each character is a separate
# patch in patches/wall_jump/ (feature wall_jump.<character>) that sets the
# character's byte in the table (piece wall_jump.chars). Those characters get the
# game's own wall jump: in the air against the side of the screen, hold away from
# it (add up for a higher one) to kick off it. It gives the air normals, air
# specials and the game's own air jumps back; one a jump, and no air dash after it.
# Strider, Wolverine, Spider-Man, Marrow, Chun-Li, Mega Man, Felicia, Sabretooth and
# Bone Wolverine have it already. The others kick in a pose of their own (their
# landing crouch or falling pose). See tools/wall_jump.py for how it works."""


def main():
    d = game_files.read('1ST_READ.BIN')
    word = lambda a, n=4: d[a - LOAD:a - LOAD + n]
    nat = native(d)
    assert [NAMES[i] for i in nat] == ['Strider', 'Wolverine', 'Spider-Man', 'Marrow', 'Chun-Li',
                                       'Mega Man', 'Felicia', 'Sabretooth', 'Bone Wolverine'], nat
    for bt, lit, _, _ in TICKS.values():
        assert u16(d, bt) == 0x8905 and u32(d, lit) == CHECK, hex(bt)
        assert u16(d, bt - 2) == 0x2228 and loaders(d, lit) == [bt + 2], hex(lit)   # tst r2,r2; mov.l
        assert u16(d, bt + 4) == 0x420B and u16(d, bt + 6) == 0x64E3                 # jsr @r2; mov r14,r4
    assert u32(d, KICK_LIT) == ANIM and loaders(d, KICK_LIT) == [KICK_JMP - 2], 'kick literal'
    assert u16(d, KICK_JMP) == 0x432B and u16(d, 0x8C049788) == 0xE501 and u16(d, 0x8C049790) == 0xE60C
    kick_table = kicks(nat)
    check, cr = code_check()
    kick, kr = code_kick()
    L = HEADER.splitlines() + ['', 'file ' + FILE]
    for what, (bt, lit, _, _) in TICKS.items():
        L.append(caves.edit_line(bt, word(bt, 2), '09 00', f'{what} tick: bt past the wall jump -> nop'))
        L.append(caves.edit_line(lit, word(lit), '{wall_jump.check}', f'{what} tick: wall jump check -> picked?'))
    L.append(caves.edit_line(KICK_LIT, word(KICK_LIT), '{wall_jump.kick}',
                             'action 0x19 (wall jump) tick: kick animation -> by character'))
    L += ['', '# The code and the tables: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('wall_jump.check', check, cr,
                           note="a wall jumper by the game's masks or picked -> the game's wall jump check")
    L += caves.piece_lines('wall_jump.kick', kick, kr, note='the kick animation from wall_jump.kicks')
    L += caves.piece_lines('wall_jump.chars', bytes(char_table.SIZE), note='a byte per character id: 1 = picked')
    L += caves.piece_lines('wall_jump.kicks', kick_table,
                           note='2 bytes per character id: the kick animation (group, variant)')
    OUT.write_text('\n'.join(L) + '\n')
    ids = [i for i in char_table.IDS if i not in nat]      # the wall jumpers have it already
    char_table.char_patches('wall_jump', 'wall_jump.chars', 'Wall Jump', 'wall_jump', ids=ids)
    begin = '# >>> wall_jump: written by tools/wall_jump.py'
    s = char_table.FEATURES.read_text()
    if begin not in s and PLACEHOLDER not in s.split('\n'):
        # The first time: a line at the end of [mayhem] for write_features to take.
        char_table.FEATURES.write_text(s.rstrip('\n') + '\n' + PLACEHOLDER + '\n')
    char_table.write_features(
        'wall_jump', 'wall_jump', 'wall_jump', ids=ids, old=[PLACEHOLDER],
        extra=['# Strider, Wolverine, Spider-Man, Marrow, Chun-Li, Mega Man, Felicia, Sabretooth and '
               'Bone Wolverine have it already (no feature of their own).'])
    print(f'wrote {OUT.name} (check {len(check)}, kick {len(kick)} bytes of code, kicks {len(kick_table)} bytes) '
          f'and {len(ids)} character patches in patches/wall_jump/')
    for i in ids:
        g, v = kick_table[2 * i:2 * i + 2]
        print(f'  {NAMES[i]:17} kick group {g} variant {v}')


if __name__ == '__main__':
    main()
