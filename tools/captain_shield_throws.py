"""Captain America's other Shield Slashes (Marvelous Mayhem): writes patches/captain_shield_throws.patch.

  python tools/captain_shield_throws.py [OUT]       (OUT defaults to the patch above)

In Marvel Super Heroes and Marvel Super Heroes vs. Street Fighter his Shield Slash has three
angles on the ground (low, straight, up) and three in the air (down, straight, up), one for each
punch. With two punches, this game keeps two of each: straight and up on the ground, down and
straight in the air. The other two are still in his files, and this starts them with
down, down-back, back + punch:

 - on the ground, the low one: the shield flies level, just over the floor
 - in the air, the upward one

They are Shield Slashes in every other way: not while the shield is away, one a normal jump,
and the shield comes back or falls the same way.

What the game holds (names are the NAOMI decompilation's):

 - The shield's flights (shl0b_00.c). shl0b_00_hit_tbl has all six: where each starts, how fast
   it goes and its attack. Its state 5 (jslash_up) is whole. State 3 (slash_low) has its own
   routines, shl0b_00_throw_low_init, _fall and _fly, and three things keep them from running:
   shl0b_00_slash_low_move is empty, shl0b_00_slash_low_init starts at the common throw's first
   step, not theirs (routine_2 2), and shl0b_00_throw_scr_end ends the flight after one frame,
   on the screen or not.
 - His pictures: 450 to 460 low, 390 to 400 and 419 up, in no animation. Each set matches one
   that is in use, picture for picture: 21/0 (378 to 388) and 21/3 (401 to 411, 420).
 - The shield's place in his hand for each: records 0x171 to 0x176 and 0x178 to 0x17E of
   section 4 of PL0B_DAT.BIN.
 - The attack boxes of the arm, for an opponent next to him: frame boxes 49 and 50.

What this adds:

 - The command. pl0b_com_ck calls pl_vcounter_ck through a literal at file 0xD0 of each of his six
   code copies (S_PL0BA-F). It points at the piece `captain_shield_throws.com`, which calls it, then
   reads its own record with the command work com_w9 (+0x3B4, which his code never uses). His
   Cartwheel is a half circle back + punch, which ends in the same motion: with its reader four
   steps in (com_w4.cnt) on the ground, this leaves the button to it. The rest is slash_ck's.
   It starts pl_sp_type 7, whose entry of pl_sp_tbl is a spare sp_slash. The record's
   number is 0x7E, which no computer player picks (tools/start_commands.py).
 - The move. That spare entry points at the piece `captain_shield_throws.move`: it runs the slot's own
   sp_slash, as the light one on the ground or the heavy one in the air, so the time, the voice and
   the meter are theirs. Then it changes the flight it asked for (1 to 3, 4 to 5), and the
   frame's picture, shield place and boxes to the unused ones.

 - The low path. The game's own numbers take the shield down to the floor over most of the
   screen. Here it drops for three frames and is level from there, at the height a dropped
   shield lies at.
 - The way back of both. shl0b_00_rebound_init gives an arc for the height the game's own throws
   end at. From the floor it falls short at once, and from over the top of the screen it goes
   past him. The piece `captain_shield_throws.back` starts them on their way, and
   `captain_shield_throws.home` steers them up or down to his chest each frame.
 - The upward one goes on past the top of the screen, until it hits or gets to the side. All the
   others end at the top as in the game (`captain_shield_throws.top`, the end of
   shl0b_00_scr_ck).

The computer never does them, and they are no assist.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import caves  # noqa: E402
import game_files  # noqa: E402
from magic_rom_gen import Asm  # noqa: E402

OUT = game_files.ROOT / 'patches' / 'captain_shield_throws.patch'
CODE_FILES = [f'S_PL0B{s}.BIN' for s in 'ABCDEF']   # his code, one copy per slot
SLOT0, SLOT = 0x0CE30000, 0x8000
VCOUNTER_LIT = 0xD0            # pl0b_com_ck's literal of pl_vcounter_ck
SP_TBL, SP_SLASH = 0x4C44, 0x1E54       # pl_sp_tbl and sp_slash, from the copy's start
SP_BACK = 7                    # the spare entry
REC = [3, 0, 0x7E, 0, 0x1000, 0x1400, 0x0400, 0x0300]   # quarter circle back + a punch, ground or air
N_SPECIAL = 21
VCOUNTER_CK, COM_NML_CK, COM_SW_SET, ACT_ST_SET = 0x8C054D04, 0x8C054E58, 0x8C055C3A, 0x8C0530D8

LEVEL = 16 * 480 / 224         # the low throw's height
BACK_X, BACK_G = 0x500 * 5 / 3 / 256, 0.1875 * 480 / 224    # the way back: shl0b_00_rebound_init's speed, half its gravity
BACK_AIM = 100.0               # how far over his feet it aims
BACK, PL_CHAR_SET, REBOUND_MOVE = 0x8C06E9B4, 0x8C034E8C, 0x8C06DE1E

# the ground throw: 21/0's pictures and the low ones, and the shield's place for each
GROUND_SRC, GROUND_NEW = 378, 450
GROUND_HAND = [0x171, 0x171, 0x172, 0x172, 0x173, 0x174, 0x175, 0x176, 0x176, 0x176, 0x176]
GROUND_HIT, GROUND_BOX = 5, 49 - 44     # the picture with the arm's attack box: frame box 44 -> 49
# the air throw: 21/3's, which the upward ones follow in order
AIR_SRC, AIR_NEW, AIR_HAND = 401, 390, 0x178 - 0x180
AIR_HIT, AIR_BOX = 4, 50 - 51
AIR_END, AIR_END_NEW = 420, 419

# The shield, in 1ST_READ.BIN. A new value in braces is a piece's address.
EDITS = [
    # the low flight's steps, reached and going on
    (0x8C06DD56, '0b 00', 'ac ae', 'shl0b_00_slash_low_move: rts -> bra shl0b_00_throw'),
    (0x8C06DD62, '00', '02', 'shl0b_00_slash_low_init: routine_2 0 -> 2, the low throw'),
    (0x8C06DB58, '34 d3 0b 43', '34 af 09 00',
     "shl0b_00_throw_scr_end, still on the screen: bra to the end of shl0b_00_throw_fly's own check, which returns"),
    # its path: a short drop out of his hand, then level
    (0x8C153094, 'ff ff', 'fc ff', "shl0b_00_hit_tbl[2].spd_y -1 -> -4: it is level after three frames"),
    (0x8C06DDA4, 'db b6 4d 3e', struct.pack('<f', LEVEL).hex(' '),
     'shl0b_00_throw_low_fall: level at 0.2 -> 34.3 over the floor (16 dots, where a dropped shield lies)'),
    # its way back
    (0x8C06DAD8, '21 e0 d3 65', '83 af 09 00', "shl0b_00_throw_end, the low throw's alone: bra to the same lines in shl0b_00_throw_fly"),
    (0x8C06DA20, 'b4 e9 06 8c', '{captain_shield_throws.back}', "shl0b_00_throw_fly's end: shl0b_00_back -> it, and the new throws' way back"),
    (0x8C153150, '1e de 06 8c', '{captain_shield_throws.home}', "shl0b_00_rebound's table: shl0b_00_rebound_move -> it, then there"),
    # the top of the screen
    (0x8C06E95E, '50 90 76 f4 38 e0', '01 d1 2b 41 09 00', "shl0b_00_scr_ck, the screen's top -> mov.l; jmp @r1; nop"),
    (0x8C06E964, '46 f3 35 f4', '{captain_shield_throws.top}', 'its address'),
]

HEADER = '''# Captain America's other Shield Slashes (Marvelous Mayhem). Generated by tools/captain_shield_throws.py; edit that, not this file.
#
# Down, down-back, back + punch: on the ground the shield flies level just over the floor, in
# the air it goes up and forward. Both are his from Marvel Super Heroes, and most of each is
# still in the game. See tools/captain_shield_throws.py for how it works.'''


def mova(a, lbl):
    a.f(lambda pc, L: 0xC700 | (L[lbl] - ((pc & ~3) + 4)) // 4)


def bra(a, lbl):
    a.f(lambda pc, L: 0xA000 | ((L[lbl] - (pc + 4)) // 2 & 0xFFF))


def bts(a, lbl, op=0x8D00):    # bt/s, or bf/s with op 0x8F00
    a.f(lambda pc, L: op | a._d8(L[lbl] - (pc + 4)))


def code_com():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(1, 'VCOUNTER_CK')   # mov.l pl_vcounter_ck,r1
    a.w(0x410B)                # jsr @r1
    a.w(0x6E43)                #  mov r4,r14
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bf('out')                # a variable counter: r0 nonzero
    mova(a, 'REC')             # mova REC,r0
    a.w(0x6503)                # mov r0,r5
    a.movl(1, 'COM_NML_CK')    # mov.l com_nml_ck,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(6, 'WORK')          # mov.w WORK,r6
    a.w(0x410B)                # jsr @r1               com_nml_ck(char, record, &com_w9)
    a.w(0x36EC)                #  add r14,r6
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('no')                 # not done
    a.movw(0, 'SHIELD_ST')     # mov.w 0x2B2,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    shield_st
    a.w(0x2118)                # tst r1,r1
    a.bf('no')                 # the shield is away
    a.movw(0, 'STANCE')        # mov.w 0x1F9,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    pl_stance
    a.w(0x8802)                # cmp/eq #2,r0
    a.bt('air')
    a.movw(0, 'CNT4')          # mov.w 0x38E,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    com_w4.cnt: the Cartwheel's steps read
    a.w(0xE104)                # mov #4,r1
    a.w(0x3013)                # cmp/ge r1,r0
    a.bt('no')                 # a half circle: his Cartwheel, read later this frame
    bra(a, 'start')            # bra start
    a.w(0xE100)                #  mov #0,r1            atck_level 0: the light one's animation
    a.label('no')
    a.w(0xE000)                # mov #0,r0
    a.label('out')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('air')
    a.movw(0, 'SJUMP')         # mov.w 0x1FC,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    sjump_flag
    a.w(0x2118)                # tst r1,r1
    a.bf('heavy')              # a super jump: any number
    a.movw(0, 'JCNT')          # mov.w 0x1D4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    jump_com_cnt
    a.w(0x2118)                # tst r1,r1
    a.bf('no')                 # a normal jump: one air special
    a.w(0x7101)                # add #1,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)
    a.label('heavy')
    a.w(0xE101)                # mov #1,r1             atck_level 1: the heavy one's animation
    a.label('start')
    a.w(0x2F16)                # mov.l r1,@-r15
    a.movl(1, 'COM_SW_SET')    # mov.l com_sw_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(5, 'WORK')          # mov.w WORK,r5
    a.w(0x410B)                # jsr @r1               com_sw_set(char, &com_w9)
    a.w(0x35EC)                #  add r14,r5
    a.w(0x61F6)                # mov.l @r15+,r1
    a.movw(0, 'LEVEL')         # mov.w 0x1A3,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    atck_level
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1 = PL_NORM
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    a.movw(0, 'SP_TYPE')       # mov.w 0x1E9,r0
    a.w(0xE100 | SP_BACK)      # mov #7,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_sp_type
    a.movl(1, 'ACT_ST_SET')    # mov.l act_st_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.w(0x410B)                # jsr @r1               act_st_set(char, N_SPECIAL)
    a.w(0xE500 | N_SPECIAL)    #  mov #21,r5
    a.w(0xE001)                # mov #1,r0             started
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('SHIELD_ST', 0x2A4 + 0x0E)
    a.word('STANCE', 0x1F9)
    a.word('CNT4', 0x38C + 2)
    a.word('SJUMP', 0x1FC)
    a.word('JCNT', 0x1D4)
    a.word('LEVEL', 0x1A3)
    a.word('SP_TYPE', 0x1E9)
    a.word('WORK', 0x3B4)
    a.long('VCOUNTER_CK', VCOUNTER_CK)
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('COM_SW_SET', COM_SW_SET)
    a.long('ACT_ST_SET', ACT_ST_SET)
    a.items.append(('align',))
    a.label('REC')
    for v in REC:
        a.w(v)
    return a


def code_move():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14            him
    a.w(0x6D53)                # mov r5,r13            his local work
    a.movw(0, 'WORK_NO')       # mov.w 0x1A4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1
    a.w(0x611C)                # extu.b r1,r1
    a.w(0x4128)                # shll16 r1
    a.w(0x4101)                # shlr r1               work_no * 0x8000
    a.movl(2, 'SP_SLASH')      # mov.l sp_slash (slot 0),r2
    a.w(0x312C)                # add r2,r1
    a.w(0x410B)                # jsr @r1               sp_slash(him, lw)
    a.w(0x0009)                #  nop
    # the flight it asked for: 1 straight -> 3 low, 4 air straight -> 5 air up
    # only once it has left (shield_st 1): in his hand shield_sub is another list's number
    a.w(0x84DE)                # mov.b @(14,r13),r0    shield_st
    a.w(0x8801)                # cmp/eq #1,r0
    a.bf('pict')
    a.w(0x84DF)                # mov.b @(15,r13),r0    shield_sub
    a.w(0x8801)                # cmp/eq #1,r0
    bts(a, 'sub')              # bt/s sub
    a.w(0xE103)                #  mov #3,r1
    a.w(0x8804)                # cmp/eq #4,r0
    a.bf('pict')
    a.w(0xE105)                # mov #5,r1
    a.label('sub')
    a.w(0x6013)                # mov r1,r0
    a.w(0x80DF)                # mov.b r0,@(15,r13)
    # the frame's picture (cg_spr +0x144), the shield's place (cg_rival +0x150), the boxes (+0x1C0)
    a.label('pict')
    a.movw(7, 'CG_SPR')        # mov.w 0x144,r7
    a.w(0x37EC)                # add r14,r7
    a.w(0x6271)                # mov.w @r7,r2          the picture
    a.w(0xE60A)                # mov #10,r6            each set has 11
    a.movw(1, 'GROUND')        # mov.w GROUND_SRC,r1
    a.w(0x6323)                # mov r2,r3
    a.w(0x3318)                # sub r1,r3             which of the set
    a.w(0x3366)                # cmp/hi r6,r3
    a.bt('air')
    mova(a, 'HAND')            # mova HAND,r0
    a.w(0x013C)                # mov.b @(r0,r3),r1
    a.w(0x611C)                # extu.b r1,r1
    a.movw(0, 'K100')          # mov.w 0x100,r0
    a.w(0x310C)                # add r0,r1             its place
    a.w(0x7200 | (GROUND_NEW - GROUND_SRC))   # add #72,r2
    a.w(0xE400 | GROUND_HIT)   # mov #5,r4
    bra(a, 'set')              # bra set
    a.w(0xE500 | GROUND_BOX * 16)             #  mov #80,r5
    a.label('air')
    a.movw(0, 'RIVAL')         # mov.w 0x150,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1
    a.w(0x7100 | (AIR_HAND & 0xFF))           # add #-8,r1            its place
    a.w(0xE400 | AIR_HIT)      # mov #4,r4
    a.movw(0, 'AIR')           # mov.w AIR_SRC,r0
    a.w(0x6323)                # mov r2,r3
    a.w(0x3308)                # sub r0,r3
    a.w(0xE500 | (AIR_BOX * 16 & 0xFF))       # mov #-16,r5
    a.w(0x3366)                # cmp/hi r6,r3
    bts(a, 'set', 0x8F00)      # bf/s set
    a.w(0x7200 | (AIR_NEW - AIR_SRC & 0xFF))  #  add #-11,r2
    a.w(0x6033)                # mov r3,r0
    a.w(0x8800 | (AIR_END - AIR_SRC))         # cmp/eq #19,r0         the recovery's one
    a.bf('out')
    a.w(0x7200 | (AIR_END_NEW - AIR_END - (AIR_NEW - AIR_SRC)))       # add #10,r2: 419
    a.label('set')
    a.w(0x2721)                # mov.w r2,@r7
    a.movw(0, 'RIVAL')         # mov.w 0x150,r0
    a.w(0x0E15)                # mov.w r1,@(r0,r14)
    a.w(0x3340)                # cmp/eq r4,r3
    a.bf('out')
    a.movw(0, 'BOXES')         # mov.w 0x1C0,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    frame_box
    a.w(0x315C)                # add r5,r1
    a.w(0x0E16)                # mov.l r1,@(r0,r14)
    a.label('out')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('WORK_NO', 0x1A4)
    a.word('CG_SPR', 0x144)
    a.word('GROUND', GROUND_SRC)
    a.word('AIR', AIR_SRC)
    a.word('RIVAL', 0x150)
    a.word('BOXES', 0x1C0)
    a.word('K100', 0x100)
    a.long('SP_SLASH', SLOT0 + SP_SLASH)
    a.items.append(('align',))
    a.label('HAND')
    hand = [x - 0x100 for x in GROUND_HAND] + [0]
    for k in range(0, len(hand), 2):
        a.w(hand[k] | hand[k + 1] << 8)
    return a


def flt(v):
    return struct.unpack('<I', struct.pack('<f', v))[0]


def code_back():
    """shl0b_00_back(shield) as a throw ends, and for the two new throws the start of the
    rebound too, in place of shl0b_00_rebound_init's: that arc counts on the height the game's own
    throws end at. From the floor it falls short at once, and from over the top of the screen it
    goes past him."""
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14            the shield
    a.w(0x51E6)                # mov.l @(24,r14),r1    him
    a.movw(0, 'SHIELD_SUB')    # mov.w 0x2B3,r0
    a.w(0x0D1C)                # mov.b @(r0,r1),r13    the throw that ends: back() writes over it
    a.movl(1, 'BACK')
    a.w(0x410B)                # jsr @r1               shl0b_00_back(ew)
    a.w(0x0009)                #  nop
    a.w(0x60D3)                # mov r13,r0
    a.w(0x8803)                # cmp/eq #3,r0          low
    a.bt('go')
    a.w(0x8805)                # cmp/eq #5,r0          up, in the air
    a.bf('out')
    a.label('go')
    a.w(0x51E6)                # mov.l @(24,r14),r1    him
    a.w(0xE034)                # mov #52,r0
    a.w(0xF216)                # fmov.s @(r0,r1),fr2
    a.w(0xF3E6)                # fmov.s @(r0,r14),fr3
    a.w(0xF231)                # fsub fr3,fr2          how far he is, + to the right
    a.w(0xF52C)                # fmov fr2,fr5
    a.w(0xF55D)                # fabs fr5
    mova(a, 'K_X')
    a.w(0xF408)                # fmov.s @r0,fr4
    a.w(0xF543)                # fdiv fr4,fr5          the frames to him
    mova(a, 'K_T')
    a.w(0xF408)                # fmov.s @r0,fr4
    a.w(0xF455)                # fcmp/gt fr5,fr4
    a.bf('far')
    a.w(0xF54C)                # fmov fr4,fr5          at least 16
    a.label('far')
    a.w(0xF253)                # fdiv fr5,fr2
    a.w(0xE05C)                # mov #92,r0
    a.w(0xFE27)                # fmov.s fr2,@(r0,r14)  spd.x
    a.w(0xF68D)                # fldi0 fr6
    a.w(0xE068)                # mov #104,r0
    a.w(0xFE67)                # fmov.s fr6,@(r0,r14)  acc.x = 0
    mova(a, 'K_G')
    a.w(0xF408)                # fmov.s @r0,fr4
    a.w(0xE06C)                # mov #108,r0
    a.w(0xFE47)                # fmov.s fr4,@(r0,r14)  acc.y, which `home` knows it by
    a.movl(1, 'PL_CHAR_SET')
    a.w(0x64E3)                # mov r14,r4
    a.w(0xE517)                # mov #23,r5
    a.w(0x410B)                # jsr @r1               pl_char_set(ew, 23, 3)
    a.w(0xE603)                #  mov #3,r6
    a.w(0xE001)                # mov #1,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1: past shl0b_00_rebound_init
    a.label('out')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('SHIELD_SUB', 0x2A4 + 0x0F)
    a.long('BACK', BACK)
    a.long('PL_CHAR_SET', PL_CHAR_SET)
    for k, v in (('K_X', BACK_X), ('K_T', 16.0), ('K_G', -BACK_G)):
        a.long(k, flt(v))
    return a


def code_home():
    """Before shl0b_00_rebound_move(shield, its local work), each frame: a new throw's shield
    takes the speed up or down that brings it to his chest as it gets to him, wherever he has
    jumped or fallen to. Its speed along the screen stays, so he can still walk out of its way."""
    a = Asm(0x8C000000)
    a.w(0xE06C)                # mov #108,r0
    a.w(0xF346)                # fmov.s @(r0,r4),fr3   acc.y
    mova(a, 'K_G')
    a.w(0xF408)                # fmov.s @r0,fr4
    a.w(0xF344)                # fcmp/eq fr4,fr3
    a.bf('go')                 # one of the game's own throws
    a.w(0x5146)                # mov.l @(24,r4),r1     him
    a.w(0xE034)                # mov #52,r0
    a.w(0xF216)                # fmov.s @(r0,r1),fr2
    a.w(0xF346)                # fmov.s @(r0,r4),fr3
    a.w(0xF231)                # fsub fr3,fr2
    a.w(0xE05C)                # mov #92,r0
    a.w(0xF346)                # fmov.s @(r0,r4),fr3   spd.x
    a.w(0xF233)                # fdiv fr3,fr2          t, the frames to him
    a.w(0xF49D)                # fldi1 fr4
    a.w(0xF245)                # fcmp/gt fr4,fr2
    a.bf('go')                 # there, or past him
    a.w(0xE038)                # mov #56,r0
    a.w(0xF516)                # fmov.s @(r0,r1),fr5
    a.w(0xF346)                # fmov.s @(r0,r4),fr3
    a.w(0xF531)                # fsub fr3,fr5
    mova(a, 'K_AIM')
    a.w(0xF408)                # fmov.s @r0,fr4
    a.w(0xF540)                # fadd fr4,fr5          his chest
    a.w(0xF523)                # fdiv fr2,fr5
    mova(a, 'K_G2')
    a.w(0xF408)                # fmov.s @r0,fr4
    a.w(0xF422)                # fmul fr2,fr4
    a.w(0xF540)                # fadd fr4,fr5
    a.w(0xE060)                # mov #96,r0
    a.w(0xF457)                # fmov.s fr5,@(r0,r4)   spd.y
    a.label('go')
    a.movl(1, 'REBOUND_MOVE')
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)                #  nop
    a.long('REBOUND_MOVE', REBOUND_MOVE)
    for k, v in (('K_G', -BACK_G), ('K_AIM', BACK_AIM), ('K_G2', BACK_G / 2)):
        a.long(k, flt(v))
    return a


def code_top():
    """The end of shl0b_00_scr_ck: r4 the shield, r5 its answer, r7 scr_work. The top of the
    screen ends every throw but the upward one in the air."""
    a = Asm(0x8C000000)
    a.w(0xE021)                # mov #33,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0     sub_type
    a.w(0x8805)                # cmp/eq #5,r0
    a.bt('out')
    a.movw(0, 'SCR_TOP')       # mov.w 0x90,r0
    a.w(0xF476)                # fmov.s @(r0,r7),fr4
    a.w(0xE038)                # mov #56,r0
    a.w(0xF346)                # fmov.s @(r0,r4),fr3
    a.w(0xF435)                # fcmp/gt fr3,fr4
    a.bt('out')
    a.w(0xF447)                # fmov.s fr4,@(r0,r4)
    a.w(0x7502)                # add #2,r5
    a.label('out')
    a.w(0x000B)                # rts
    a.w(0x6053)                #  mov r5,r0
    a.word('SCR_TOP', 0x90)
    return a


def check_data():
    """The unused pictures' shield places and boxes are the ones this was written for."""
    d = game_files.read('PL0B_DAT.BIN')
    S = struct.unpack_from('<16I', d, 0)
    hand = lambda n: struct.unpack_from('<2h', d, S[4] + 16 * n)
    assert (hand(0x171), hand(0x174), hand(0x17B)) == ((-42, -70), (-93, -33), (-88, -120))
    box = lambda n: struct.unpack_from('<H', d, S[6] + 16 * n)[0]
    assert [box(n) for n in (44, 49, 51, 50)] == [46, 50, 52, 51]


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    check_data()
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        assert struct.unpack_from('<I', d, VCOUNTER_LIT)[0] == VCOUNTER_CK, name
        t = SP_TBL + 4 * SP_BACK
        assert struct.unpack_from('<I', d, t)[0] == SLOT0 + SLOT * k + SP_SLASH, name
        L += [f'file /{name}    # Captain America, code copy {"ABCDEF"[k]}',
              caves.edit_line(f'{VCOUNTER_LIT:08X}', d[VCOUNTER_LIT:VCOUNTER_LIT + 4], '{captain_shield_throws.com}',
                              'pl0b_com_ck: pl_vcounter_ck -> it, then the command'),
              caves.edit_line(f'{t:08X}', d[t:t + 4], '{captain_shield_throws.move}',
                              'pl_sp_tbl[7]: a spare sp_slash -> the low and upward throws')]
    L += ['', 'file /1ST_READ.BIN']
    boot = game_files.read('1ST_READ.BIN')
    for addr, old, new, note in EDITS:
        b = bytes.fromhex(old)
        assert boot[addr - caves.LOAD:][:len(b)] == b, hex(addr)
        L.append(caves.edit_line(addr, b, new, note))
    L += ['', '# The code: pieces the build places in free space (tools/caves.py).']
    n = 0
    for name, a, note in (('com', code_com(), 'pl_vcounter_ck, then the command'),
                          ('move', code_move(), 'sp_slash, with the unused flight, pictures and boxes'),
                          ('back', code_back(), "the new throws' way back"),
                          ('home', code_home(), 'their way back, each frame'),
                          ('top', code_top(), "the screen's top: not for the upward throw")):
        b = a.build()
        n += len(b)
        L += caves.piece_lines(f'captain_shield_throws.{name}', b, a.relocs, note=note)
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({n} bytes of code)')


if __name__ == '__main__':
    main()
