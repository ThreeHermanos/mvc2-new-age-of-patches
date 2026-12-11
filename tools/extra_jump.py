"""Extra Jump (Marvelous Mayhem), picked by character: a double (or triple) jump.

  python tools/extra_jump.py

Writes patches/extra_jump.patch (the core: feature extra_jump.core),
patches/extra_jump/<character>.patch (extra_jump.<character>) and the extra_jump
block of patches/features.txt (tools/char_table.py). How many jumps each picked
character has (2 = a double jump, the default; 3 = a triple jump) is the generated
feature extra_jump_count (tools/extra_jump_count.py): extra_jump_count.<character>=3.

How the game jumps (1ST_READ.BIN):

 - From the ground: action 2 (the 4-frame pre-jump; its start 0x8C053460, action
   start table 0x8C14EA7C entry 2) or action 0x0D (a super jump's pre-jump, start
   0x8C0537B6, entry 0x0D; it sets +0x1FC). The start clears the jump's fields
   (+0x1D4 air specials, +0x1D5, +0x1D6 = 0x11 the air normals, +0x1D8, +0x1D9,
   +0x1FC), takes the direction from the stick (+0x34A held, 0x0C00: none ->
   +0x1D3 = -1, 0x0800 -> 0, else 1; the computer's is set already), plays
   animation 1 (0x8C034E8C, r5 = 1, r6 = 0/1/2 by +0x1D3) and sets the speeds
   (0x8C04FC9E: by character and +0x1D3 from 0x8C14FA7C, a super jump's from
   0x8C150764). It refuses in the air (0x8C053C8E), so it can't start a jump there.
 - The pre-jump's tick ends it: +0x1F9 = 2 (in the air), +6 += 1, action 3 through
   set_act_raw 0x8C0530D8 (no start), then the air tick. Action 3 is the jump (tick
   0x8C0482C0), 0x0E a super jump (tick 0x8C048AA2); an air normal goes back to
   either when it ends. Both ticks first call the attack check 0x8C0518A0 (a move
   started: nonzero, and the tick stops), each through its own literal.
 - Some characters have an air jump of their own: later in both ticks, for the
   characters in the ability masks (+0x414 & 0xA8400960, +0x418 & 0x10: a bit per
   character id), the game's air jump 0x8C051BEC. That is a double jump for
   Strider, Cyclops, Captain America, Marrow, Roll, B.B. Hood and Cammy and a
   triple jump for Psylocke and Chun-Li (piece extra_jump.native, from those
   masks). The jump starts clear +0x1D9; Chun-Li's own code sets it to 2 after one
   of her moves.
 - The game's air jump (r4 char; r0 1 if it jumped): it allows 1 air jump, 2 for
   +0x414 & 0x08000100, counted in +0x1D9 (low 7 bits). Up must have been let go
   since (+0x340 without 0x2000 on a frame it runs sets +0x1D9 |= 0x80) and then be
   held (+0x34A & 0x2000): held, not pressed this frame, so up pushed during an air
   normal jumps on the first frame of the jump tick after it. It doesn't change the
   action: it sets the direction (+0x1D3 from +0x34A), +0x1D9 = count + 1 (the
   up-let-go bit cleared), +0x1D6 = 0x11 (fresh air normals), zeroes the x and y
   speeds and accelerations, sets animation 1 at its first airborne frame
   (0x8C034F54, frames stepped until +0x141 & 15) and the jump speeds (0x8C04FC9E).
   In a super jump (+0x1FC set) it takes a normal jump's speeds (+0x1FC cleared for
   the call, then set again) with its own fall (+0x6C = -0.8036): the character
   stays in the super jump (action 0x0E). The tick doesn't stop after it, so the
   animation steps and the character moves on the frame of the jump.

What this patch does (the new code is pieces the build places in free space,
tools/caves.py):

 - `air`: the game's air jump call in the jump and super jump ticks (literals
   0x8C04838C and 0x8C048B8C; the bt before each, which skips the call for the
   characters without the ability bit, is a nop, so every character comes here).
   It runs where the game's own air jump does: after the attack check and the
   wall jump (a wall jump comes first, as for the characters that have both).
   Not picked: the game's air jump for the characters that have it, else nothing.
   Picked (piece extra_jump.chars, a byte per character id), with as many jumps as
   its own (extra_jump.count == extra_jump.native): the game's air jump, as ever.
   Else, with a jump left (used, this character slot's byte in extra_jump.state,
   below extra_jump.count, 1 by default), +0x1D9's count is set to none used (the
   up-let-go bit kept) and the game's air jump runs (a jump: one more used). So
   the picked jumps are the game's own: up held after letting go (pushed during
   an air normal, it jumps on the first frame after it), the jump moving on its
   first frame, and a super jump staying one.
 - `ground`: action 2's tick (tick table 0x8C14E5FC; 0x8C04823E, the take-off,
   which runs for a jump from the ground and for a wall jump's leaving, and where
   the game clears +0x1D9) and action 0x0D's start (0x8C0537B6, a super jump) reset
   the character slot's used count, then run the game's own. So a wall jump gives
   the jumps back, as it gives the game's own air jumps back.

Slots: (char >> 10) & 7, as tools/custom_combo.py. Short Jump (tools/short_jump.py)
hooks action 3's tick table entry, which runs before the tick (and so before this).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402
import char_table  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
BASE = 0x8C000000              # any 4-aligned base: the pieces are placed later
OUT = ROOT / 'patches' / 'extra_jump.patch'

STARTS = 0x8C14EA7C            # action start table
SUPER_START = 0x8C0537B6        # action 0x0D's start: a super jump's pre-jump
TICKS = 0x8C14E5FC             # action tick table
TAKEOFF_TICK = 0x8C04823E      # action 2's tick: the take-off (from the ground, or off a wall)
# The game's air jump call in the jump and super jump ticks: the bt that skips it
# for characters without the ability bit, and the literal it calls through.
AIR_CALLS = {'jump (action 3)': (0x8C048310, 0x8C04838C),
             'super jump (action 0x0E)': (0x8C048AEC, 0x8C048B8C)}
EXTRA = 1                      # extra jumps unless extra_jump_count says (1: a double jump)
# The game's own air jump (0x8C051BEC), called by the jump and super jump ticks for
# the characters in its ability masks (+0x414/+0x418: a bit per character id,
# 1 << id, ids 32 and up in +0x418): its mask literal in the jump tick, the +0x418
# test (and #0x10) and the mask of the ones with two air jumps.
OWN_JUMP = 0x8C051BEC
OWN_MASK_LIT, OWN_MASK2_AT, OWN_TWO_LIT = 0x8C048388, 0x8C048308, 0x8C051CA4


def slot(a, n, m):
    """Rn = state + ((Rm >> 10) & 7) * 8. Uses r0."""
    a.w(0x6003 | n << 8 | m << 4)  # mov Rm,Rn
    a.w(0x4019 | n << 8)           # shlr8 Rn
    a.w(0x4009 | n << 8)           # shlr2 Rn
    a.w(0xE007)                    # mov #7,r0
    a.w(0x2009 | n << 8)           # and r0,Rn
    a.w(0x4008 | n << 8)           # shll2 Rn
    a.w(0x4000 | n << 8)           # shll Rn             8 bytes a slot
    a.movl(0, 'STATE')             # mov.l STATE,r0
    a.w(0x300C | n << 8)           # add r0,Rn


def code_air():
    """In place of the game's air jump call in the jump and super jump ticks (r4 =
    character; the tick ignores the answer)."""
    a = Asm(BASE)
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'NATIVE')        # mov.l NATIVE,r1
    a.w(0x021C)                # mov.b @(r0,r1),r2     its own air jumps (the game's)
    a.movl(1, 'CHARS')         # mov.l CHARS,r1
    a.w(0x031C)                # mov.b @(r0,r1),r3
    a.w(0x2338)                # tst r3,r3
    a.bt('unpicked')
    a.movl(1, 'COUNT')         # mov.l COUNT,r1
    a.w(0x031C)                # mov.b @(r0,r1),r3     the picked extra jumps
    a.w(0x3320)                # cmp/eq r2,r3
    a.bt('own')                # the same: the game's own air jump, as ever
    slot(a, 5, 4)              # r5 = the character slot's state
    a.w(0x6150)                # mov.b @r5,r1          used
    a.w(0x3132)                # cmp/hs r3,r1
    a.bt('none')               # none left
    a.movw(0, 'K1D9')          # mov.w 0x1D9,r0        the game's count: none used,
    a.w(0x014C)                # mov.b @(r0,r4),r1     the up-let-go bit (0x80) kept
    a.w(0xE280)                # mov #0x80,r2
    a.w(0x2129)                # and r2,r1
    a.w(0x0414)                # mov.b r1,@(r0,r4)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2F56)                # mov.l r5,@-r15
    a.movl(0, 'OWN')           # mov.l OWN_JUMP,r0
    a.w(0x400B)                # jsr @r0               the game's air jump
    a.w(0x0009)                #  nop
    a.w(0x65F6)                # mov.l @r15+,r5
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x2008)                # tst r0,r0
    a.bt('done')               # no jump this frame
    a.w(0x6150)                # mov.b @r5,r1
    a.w(0x7101)                # add #1,r1
    a.w(0x2510)                # mov.b r1,@r5          one more used
    a.label('done')
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.label('unpicked')
    a.w(0x2228)                # tst r2,r2
    a.bt('none')               # no air jump of its own
    a.label('own')
    a.movl(0, 'OWN')           # mov.l OWN_JUMP,r0
    a.w(0x402B)                # jmp @r0               the game's air jump
    a.w(0x0009)                #  nop
    a.label('none')
    a.w(0x000B)                # rts
    a.w(0xE000)                #  mov #0,r0
    a.word('K1D9', 0x1D9)
    a.long('CHARS', Sym('extra_jump.chars'))
    a.long('COUNT', Sym('extra_jump.count'))
    a.long('NATIVE', Sym('extra_jump.native'))
    a.long('STATE', Sym('extra_jump.state'))
    a.long('OWN', OWN_JUMP)
    return a.build(), a.relocs


def code_ground():
    """Action 2's tick (a take-off from the ground, or off a wall) and action 0x0D's
    start (a super jump) (r4 = character): the jumps back."""
    a = Asm(BASE)
    a.movl(2, 'TAKEOFF')       # mov.l TAKEOFF_TICK,r2
    a.f(lambda pc, L: 0xA000 | (((L['common'] - pc - 4) // 2) & 0xFFF))   # bra common
    a.w(0x0009)                #  nop
    a.label('super')
    a.movl(2, 'SUPER')         # mov.l SUPER_START,r2
    a.label('common')
    slot(a, 1, 4)              # r1 = the character slot's state
    a.w(0xE000)                # mov #0,r0
    a.w(0x2100)                # mov.b r0,@r1          no extra jumps used
    a.w(0x422B)                # jmp @r2               the game's own
    a.w(0x0009)                #  nop
    a.long('TAKEOFF', TAKEOFF_TICK)
    a.long('SUPER', SUPER_START)
    a.long('STATE', Sym('extra_jump.state'))
    out = a.build()
    return out, a.labels, a.relocs


HEADER = """# Extra Jump core (Marvelous Mayhem). Generated by tools/extra_jump.py; edit that, not this file.
#
# Shared code only: on its own it changes nothing. Each character is a separate
# patch in patches/extra_jump/ (feature extra_jump.<character>) that sets the
# character's byte in the table (piece extra_jump.chars). Those characters can
# press up in the air to jump again: a double jump, or as many as
# extra_jump_count.<character> says. Landing gives the jumps back. A character
# with an air jump of its own (Psylocke, Chun-Li: triple; Strider, Cyclops,
# Captain America, Marrow, Roll, B.B. Hood, Cammy: double) keeps it when the picked
# jumps match it; else this one takes its place. See tools/extra_jump.py for how it works."""


def native_jumps(d):
    """A byte per character id: the game's own air jumps (0, 1 a double jump, 2 a
    triple), from the masks in its code."""
    u32 = lambda a: struct.unpack_from('<I', d, a - LOAD)[0]
    u16 = lambda a: struct.unpack_from('<H', d, a - LOAD)[0]
    assert u32(0x8C04838C) == OWN_JUMP and u16(OWN_MASK2_AT) == 0xC910   # and #0x10,r0 (+0x418)
    lo, hi, two = u32(OWN_MASK_LIT), 0x10, u32(OWN_TWO_LIT)
    out = bytearray(char_table.SIZE)
    for i in range(0x3B):
        bit = (lo >> i & 1) if i < 32 else (hi >> (i - 32) & 1)
        if bit:
            out[i] = 2 if i < 32 and two >> i & 1 else 1
    assert all(out[i] == n for i, n in {0x06: 1, 0x16: 1, 0x08: 2, 0x1B: 2}.items())   # Cyclops,
    return bytes(out)                                     # Marrow; Psylocke, Chun-Li


def main():
    d = game_files.read('1ST_READ.BIN')
    word = lambda a: d[a - LOAD:a - LOAD + 4]
    u32 = lambda a: struct.unpack('<I', word(a))[0]
    native = native_jumps(d)
    u16 = lambda a: struct.unpack('<H', d[a - LOAD:a - LOAD + 2])[0]
    for bt, lit in AIR_CALLS.values():
        assert u16(bt) == 0x8902 and u32(lit) == OWN_JUMP, hex(lit)
    assert u32(TICKS + 4 * 2) == TAKEOFF_TICK and u32(STARTS + 4 * 0x0D) == SUPER_START
    air, ar = code_air()
    ground, gl, gr = code_ground()
    L = HEADER.splitlines() + ['', 'file ' + FILE]
    for what, (bt, lit) in AIR_CALLS.items():
        L.append(caves.edit_line(bt, d[bt - LOAD:bt - LOAD + 2], '09 00',
                                 f'{what} tick: the air jump call for every character (bt -> nop)'))
        L.append(caves.edit_line(lit, word(lit), '{extra_jump.air}', f'{what} tick: air jump -> the picked jumps'))
    L.append(caves.edit_line(TICKS + 4 * 2, word(TICKS + 4 * 2), '{extra_jump.ground}',
                             'action 2 tick (take-off from the ground or a wall) -> jumps back'))
    L.append(caves.edit_line(STARTS + 4 * 0x0D, word(STARTS + 4 * 0x0D), '{extra_jump.ground:super}',
                             'action 0x0D start (super jump) -> jumps back'))
    L += ['', '# The code and the tables: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('extra_jump.air', air, ar, note="the air jump call: the game's air jump, for the picked jumps")
    L += caves.piece_lines('extra_jump.ground', ground, gr, labels={'extra_jump.ground:super': gl['super'] - BASE},
                           note='a take-off or a super jump: the jumps back, then the game\'s own')
    L += caves.piece_lines('extra_jump.chars', bytes(char_table.SIZE), note='a byte per character id: 1 = picked')
    L += caves.piece_lines('extra_jump.count', bytes([EXTRA]) * char_table.SIZE,
                           note='a byte per character id: extra jumps (extra_jump_count)')
    L += caves.piece_lines('extra_jump.native', native,
                           note="a byte per character id: the game's own air jumps (0x8C051BEC)")
    L += caves.piece_lines('extra_jump.state', bytes(64), note='8 bytes a character slot: +0 extra jumps used')
    OUT.write_text('\n'.join(L) + '\n')
    char_table.char_patches('extra_jump', 'extra_jump.chars', 'Extra Jump', 'extra_jump')
    char_table.write_features(
        'extra_jump', 'extra_jump', 'extra_jump',
        extra=['# extra_jump_count.<character>=N: N jumps in all (2, a double jump; 3, a triple) '
               '(tools/extra_jump_count.py).',
               'extra_jump_count: @extra_jump_count +extra_jump.core'],
        old=['# EXTRA_JUMP_PLACEHOLDER'])
    print(f'wrote {OUT.name} (air {len(air)}, ground {len(ground)} bytes of code) and '
          f'{len(char_table.IDS)} character patches in patches/extra_jump/')


if __name__ == '__main__':
    main()
