"""Ryu's Electricity mode (Marvelous Mayhem): writes patches/ryu_electric.patch.

  python tools/ryu_electric.py [OUT]       (OUT defaults to the patch above)

A new hyper combo for Ryu, down, down-back, back + both punches on the ground
for 1 level of meter: he strikes the Shinkuu Hadouken's opening pose, the hyper
flash goes off, and for SECONDS seconds he is charged with lightning. While it
lasts:
 - his Hadouken and Shinkuu Hadouken hit with the lightning element (the
   opponent's shared electric shock reaction) and do 150% damage;
 - the Shinkuu Hadouken's chip damage on a guard is 3 times its usual.
The blue electric sparks at his hands in the activation's pose are the game's
own: the Shinkuu Hadouken's frames (22/4 on the ground, 22/6 in the air) ask
for effect animations 23/3 to 23/8 through the high byte of cg_rival, and the
copy of him the shared code keeps all round (pls00_00, set by pl_char_init)
plays what they ask for. The ordinary Shinkuu Hadouken shows them the same way.
Doing it again while it is on starts the time again (and costs the meter again).

How it works (names are the NAOMI decompilation's; the new code is pieces the
build places in free space in 1ST_READ.BIN, tools/caves.py):

 - The time: `ryu_electric.state`, a u32 for each character (slot (char >> 9)
   & 15): the frame counter (0x8C268250) when it ends. On while 0 < end - now
   <= DURATION, so nothing needs to count it down and a stale value is off.
 - His code is S_PL00A.BIN to S_PL00F.BIN, one copy for each player slot,
   0x8000 apart from 0x8CE30000. Its routine table (file 0x350C) holds
   pl00_com_ck (+0x1C in the copy) at file 0x3510 and pl00_sp_atck (+0x14AE)
   at 0x352C; in all six they point at the pieces, which go on to the slot's
   own routine, found from the character's pl_tbl (+0x428).
 - `ryu_electric.com` (each frame he can act): com_nml_ck (0x8C054E58) on REC
   with the command work com_w11 (+0x3C4, which his code never uses); done and
   with a level of meter (*gauge_level +0x40C), the move is set up as his
   hyper combos are (routine_1 to 3 = 0, pl_sp_type +0x1E9 = OURS,
   act_st_set(N_SUPER)).
 - `ryu_electric.sp` (his special routine): pl_sp_type OURS runs the move by
   routine_2, any other goes on to pl00_sp_atck. 0: stop, face (pl_dir_set),
   the start effect (pl_sp_ef_set), the Shinkuu's opening (22/4). 1: the hyper
   background (hyper_bg_tm +0x328 = 5) until the animation's first flag
   (cg_type +0x141, the frame the Shinkuu flashes), then pl_hyper_start
   (0x8C050834: the flash, the stop, 1 level of meter) and the end time. 2:
   HOLD frames of the pose, then standing
   (pl_stand_ret).
 - `ryu_electric.shot` / `ryu_electric.beam`: the Hadouken (shl00_00) and the
   Shinkuu's parts (shl00_01) put themselves in the frame's hit list through
   hit_work_set (0x8C045748), each through a literal of its own (0x8C0602E4,
   0x8C060B38) that now points here. When the shot's player (master_w +0x18,
   through the beam's head) is on, the shot's attack attributes (atck_attr
   +0x1AC) get the lightning element (ATR_THUNDER 3), which the hit's element
   code (dm_elem_set) turns into the electric shock.
 - `ryu_electric.hit` / `ryu_electric.chip`: the damage calculation dm_calc
   (0x8C05671A) is called by a hit (0x8C0564D2, a bsr: its pl_work literal at
   0x8C05653C, used only there, becomes the piece, the add of it a nop and the
   bsr a jsr; the piece adds pl_work back) and by a guard's chip (0x8C057782,
   through the literal 0x8C0577D0). The pieces call it, and when the striking
   work (the victim's dm_hit_w +0x1B4) is a shot with the lightning element
   whose player is Ryu, make the damage 1.5 times; for the chip of a hyper combo
   (atck_kind & A_HYPER) twice that again.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches' / 'ryu_electric.patch'

SECONDS = 10
DURATION = SECONDS * 60
HOLD = 40                      # frames of the pose after the flash
OURS = 0x20                    # pl_sp_type of the activation (his own are 0-13)

CODE_FILES = [f'S_PL00{s}.BIN' for s in 'ABCDEF']
SLOT0, SLOT = 0x0CE30000, 0x8000
TBL_COM, TBL_SP = 0x3510, 0x352C
COM_CK, SP_ATCK = 0x1C, 0x14AE

LOAD = 0x8C010000
FRAME = 0x8C268250
PL_WORK = 0x8C268340
COM_NML_CK = 0x8C054E58
ACT_ST_SET = 0x8C0530D8
PL_DIR_SET = 0x8C05218A
PL_SP_EF_SET = 0x8C05115A
PL_CHAR_SET = 0x8C034E8C
PL_CHAR_MOVE = 0x8C034DEE
PL_STAND_RET = 0x8C051648
PL_HYPER_START = 0x8C050834
HIT_WORK_SET = 0x8C045748
DM_CALC = 0x8C05671A

HIT_LIT, HIT_ADD, HIT_BSR = 0x8C05653C, 0x8C0564D0, 0x8C0564D2   # the hit's call of dm_calc
CHIP_LIT = 0x8C0577D0                                            # the chip's
SHOT_LIT, BEAM_LIT = 0x8C0602E4, 0x8C060B38                      # hit_work_set for the shots

N_SUPER = 29
KEY_BACK, KEY_DOWN, KEY_PUNCH = 0x0400, 0x1000, 0x0300
COM_GROUND, COM_HYPER, COM_ALL_SW = 0x1000, 0x0100, 0x8000
REC = [3, COM_GROUND | COM_HYPER | COM_ALL_SW, OURS, 0, KEY_DOWN, KEY_DOWN | KEY_BACK, KEY_BACK, KEY_PUNCH]

def f32(x):
    return struct.unpack('<I', struct.pack('<f', x))[0]


def mova(a, l):
    def fn(pc, L):
        d = L[l] - ((pc & ~3) + 4)
        assert d % 4 == 0 and 0 <= d // 4 < 256, (l, d)
        return 0xC700 | d // 4
    a.f(fn)


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | ((L[l] - pc - 4) // 2) & 0xFFF)


def on_check(a, reg):
    """T = Ryu's Electricity is on, for the character in `reg` (uses r0-r3)."""
    a.w(0x6003 | reg << 4)     # mov rN,r0
    a.w(0x4019)                # shlr8 r0
    a.w(0x4001)                # shlr r0
    a.w(0xC90F)                # and #15,r0            slot
    a.w(0x4008)                # shll2 r0
    a.movl(2, 'STATE')         # mov.l STATE,r2
    a.w(0x022E)                # mov.l @(r0,r2),r2     the end
    a.movl(3, 'FRAME')         # mov.l FRAME,r3
    a.w(0x6332)                # mov.l @r3,r3          now
    a.w(0x3238)                # sub r3,r2
    a.w(0x72FF)                # add #-1,r2
    a.movw(3, 'KDUR')          # mov.w DURATION,r3
    a.w(0x3326)                # cmp/hi r2,r3          DURATION > end - now - 1
    return ('KDUR', DURATION)


def player_of(a):
    """r1 = the player behind the work in r1 (through a shot's master, twice at most)."""
    lab = f'player_{len(a.items)}'
    for _ in range(2):
        a.w(0x8413)            # mov.b @(3,r1),r0      chain_no
        a.w(0x2008)            # tst r0,r0
        a.bt(lab)
        a.w(0x5116)            # mov.l @(24,r1),r1     master_w
    a.label(lab)


def slot_routine(a, off_label):
    """r1 = this character's routine: its code copy, S_PL_ADRS (0x0CE30000) + work_no
    (+0x1A4) * 0x8000 (pl_work_init's tbl_set_jmp), + the word at off_label (r14 = char).
    (+0x428 pl_tbl points at pl_tbl_buff, the copy of the routine table, not into the code.)"""
    a.movw(0, 'K1A4')          # mov.w 0x1A4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    work_no
    a.w(0x611C)                # extu.b r1,r1
    a.w(0x4128)                # shll16 r1
    a.w(0x4101)                # shlr r1               work_no * 0x8000
    a.movl(2, 'S_PL_ADRS')     # mov.l 0x0CE30000,r2
    a.w(0x312C)                # add r2,r1             its code copy
    a.movw(2, off_label)       # mov.w OFF,r2
    a.w(0x312C)                # add r2,r1


def code_com():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.movl(1, 'COM_NML_CK')
    a.w(0x64E3)                # mov r14,r4
    mova(a, 'REC')
    a.w(0x6503)                # mov r0,r5
    a.movw(6, 'K3C4')
    a.w(0x410B)                # jsr @r1               com_nml_ck(char, REC, &com_w11)
    a.w(0x36EC)                #  add r14,r6
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')
    a.movw(0, 'K40C')
    a.w(0x01EE)                # mov.l @(r0,r14),r1    gauge_level
    a.w(0x6010)                # mov.b @r1,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')               # no meter
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    a.movw(0, 'K1E9')
    a.w(0xE100 | OURS)         # mov #OURS,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_sp_type
    a.movl(1, 'ACT_ST_SET')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x410B)                # jsr @r1
    a.w(0xE500 | N_SUPER)      #  mov #29,r5
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('orig')
    slot_routine(a, 'KCOM')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x412B)                # jmp @r1
    a.w(0x6EF6)                #  mov.l @r15+,r14
    for k in ('K3C4', 'K40C', 'K1E9', 'K1A4'):
        a.word(k, int(k[1:], 16))
    a.word('KCOM', COM_CK)
    a.long('S_PL_ADRS', SLOT0)
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('ACT_ST_SET', ACT_ST_SET)
    a.label('REC')
    for v in REC:
        a.w(v)
    return a.build(), a.relocs


def call(a, fn, r5=None, r6=None):
    a.movl(1, fn)
    a.w(0x64E3)                # mov r14,r4
    if r6 is not None:
        a.w(0xE500 | r5)
        a.w(0x410B)
        a.w(0xE600 | r6)
    else:
        a.w(0x410B)
        a.w(0xE500 | r5 if r5 is not None else 0x0009)


def zero_speed(a):
    a.w(0xE100)                # mov #0,r1
    for off in (0x5C, 0x60, 0x68, 0x6C):
        a.w(0xE000 | off)
        a.w(0x0E16)            # mov.l r1,@(r0,r14)


def code_sp():
    a = Asm(0x8C000000)
    a.movw(0, 'K1E9')
    a.w(0x004C)                # mov.b @(r0,r4),r0     pl_sp_type
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | OURS)         # cmp/eq #OURS,r0
    a.bt('ours')
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x6E43)                # mov r4,r14
    slot_routine(a, 'KSP')
    a.w(0x412B)                # jmp @r1
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('ours')
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.w(0x84E6)                # mov.b @(6,r14),r0     routine_2
    a.w(0x600C)
    a.w(0x2008)
    a.bt('s0')
    a.w(0x8801)                # cmp/eq #1,r0
    a.bt('s1')
    bra(a, 's2')
    a.w(0x0009)

    a.label('s0')              # start: stop, face, effect, the Shinkuu's opening
    a.w(0xE001)
    a.w(0x80E6)                # routine_2 = 1
    zero_speed(a)
    call(a, 'PL_DIR_SET')
    call(a, 'PL_SP_EF_SET')
    a.movw(0, 'K41C')
    a.w(0x01EE)                # mov.l @(r0,r14),r1    ground_y
    a.w(0xE038)                # mov #0x38,r0
    a.w(0x0E16)                # mov.l r1,@(r0,r14)    pos.y = ground_y
    a.movw(0, 'K1F9')
    a.w(0xE100)
    a.w(0x0E14)                # pl_stance = STANCE_STAND
    call(a, 'PL_CHAR_SET', 22, 4)
    a.w(0xE040)                # mov #64,r0
    a.w(0x81EE)                # timer0: at most this long to the flash
    bra(a, 'ret')
    a.w(0x0009)

    a.label('s1')              # to the flash
    a.movw(0, 'K328')
    a.w(0xE105)                # mov #5,r1
    a.w(0x0E14)                # hyper_bg_tm = 5
    call(a, 'PL_CHAR_MOVE')
    a.movw(0, 'K141')
    a.w(0x01EC)                # mov.b @(r0,r14),r1    cg_type
    a.w(0x2118)                # tst r1,r1
    a.bf('flash')
    a.w(0x85EE)                # mov.w @(0x1C,r14),r0
    a.w(0x70FF)
    a.w(0x81EE)
    a.w(0x4011)                # cmp/pz r0
    a.bt('ret')
    a.label('flash')
    a.movw(0, 'K141')
    a.w(0xE100)
    a.w(0x0E14)                # cg_type = 0
    a.w(0xE002)
    a.w(0x80E6)                # routine_2 = 2
    a.w(0xE000 | HOLD)
    a.w(0x81EE)                # timer0 = HOLD
    a.movl(1, 'PL_HYPER_START')
    a.w(0x64E3)                # mov r14,r4
    mova(a, 'OFS')
    a.w(0x6503)                # mov r0,r5
    a.w(0x410B)                # jsr @r1               the flash, the stop, 1 level
    a.w(0xE601)                #  mov #1,r6
    a.w(0x60E3)                # mov r14,r0
    a.w(0x4019)                # shlr8 r0
    a.w(0x4001)                # shlr r0
    a.w(0xC90F)                # and #15,r0
    a.w(0x4008)                # shll2 r0
    a.movl(2, 'STATE')
    a.movl(3, 'FRAME')
    a.w(0x6332)                # mov.l @r3,r3          now
    a.movw(1, 'KDUR')
    a.w(0x313C)                # add r3,r1             now + DURATION
    a.w(0x0216)                # mov.l r1,@(r0,r2)     the end
    bra(a, 'ret')
    a.w(0x0009)

    a.label('s2')              # the pose, then standing
    call(a, 'PL_CHAR_MOVE')
    a.movw(0, 'K141')
    a.w(0xE100)
    a.w(0x0E14)                # cg_type = 0: no shot comes of it
    a.w(0x85EE)
    a.w(0x70FF)
    a.w(0x81EE)
    a.w(0x4011)
    a.bt('ret')
    zero_speed(a)
    call(a, 'PL_STAND_RET')
    a.label('ret')
    a.w(0x4F26)
    a.w(0x000B)
    a.w(0x6EF6)
    a.word('KDUR', DURATION)
    for k in ('K1E9', 'K41C', 'K1F9', 'K328', 'K141', 'K1A4'):
        a.word(k, int(k[1:], 16))
    a.word('KSP', SP_ATCK)
    a.long('S_PL_ADRS', SLOT0)
    for k, v in (('PL_DIR_SET', PL_DIR_SET), ('PL_SP_EF_SET', PL_SP_EF_SET), ('PL_CHAR_SET', PL_CHAR_SET),
                 ('PL_CHAR_MOVE', PL_CHAR_MOVE), ('PL_STAND_RET', PL_STAND_RET),
                 ('PL_HYPER_START', PL_HYPER_START), ('FRAME', FRAME)):
        a.long(k, v)
    a.long('STATE', Sym('ryu_electric.state'))
    a.long('OFS', f32(40.0))   # the flash's place (the Shinkuu's)
    a.items.append(('long', f32(64 * 2.142857)))
    a.items.append(('long', 0))
    return a.build(), a.relocs


def code_shot():
    """hit_work_set(ew) for a shot of Ryu's: lightning while he is on."""
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.w(0x51E6)                # mov.l @(24,r14),r1    master_w
    player_of(a)
    kd = on_check(a, 1)
    a.bf('go')
    a.movw(0, 'K1AC')
    a.w(0x01ED)                # mov.w @(r0,r14),r1    atck_attr
    a.w(0xE2F0)                # mov #-16,r2
    a.w(0x2129)                # and r2,r1
    a.w(0x7103)                # add #3,r1             ATR_THUNDER
    a.w(0x0E15)                # mov.w r1,@(r0,r14)
    a.label('go')
    a.movl(1, 'HIT_WORK_SET')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x412B)                # jmp @r1
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word(*kd)
    a.word('K1AC', 0x1AC)
    a.long('STATE', Sym('ryu_electric.state'))
    a.long('FRAME', FRAME)
    a.long('HIT_WORK_SET', HIT_WORK_SET)
    return a.build(), a.relocs


def code_dm(hit):
    """dm_calc(dm_w, at_w, hd, dmg), 1.5 times for a hit of Ryu's charged shots."""
    a = Asm(0x8C000000)
    if hit:
        a.movl(1, 'PL_WORK')
        a.w(0x351C)            # add r1,r5             what the caller's add did
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14            dm_w
    a.w(0x6D63)                # mov r6,r13            hd
    a.movl(1, 'DM_CALC')
    a.w(0x410B)                # jsr @r1
    a.w(0x0009)
    a.w(0x600F)                # exts.w r0,r0
    a.movw(1, 'K1B4')
    a.w(0x6303)                # mov r0,r3             the damage
    a.w(0x6013)                # mov r1,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    dm_hit_w
    a.w(0x6033)                # mov r3,r0
    a.w(0x2118)                # tst r1,r1
    a.bt('out')
    a.w(0x8413)                # mov.b @(3,r1),r0      chain_no
    a.w(0x2008)
    a.bt('out_r3')             # a body hit
    a.movw(0, 'K1AC')
    a.w(0x001D)                # mov.w @(r0,r1),r0     atck_attr
    a.w(0xC90F)                # and #15,r0
    a.w(0x8803)                # cmp/eq #3,r0
    a.bf('out_r3')
    player_of(a)
    a.w(0x8411)                # mov.b @(1,r1),r0      pl_type
    a.w(0x2008)
    a.bf('out_r3')             # not Ryu
    a.w(0x6033)                # mov r3,r0
    a.w(0x6103)                # mov r0,r1
    a.w(0x4121)                # shar r1
    a.w(0x301C)                # add r1,r0             x 1.5
    if not hit:
        a.w(0x6103)            # mov r0,r1
        a.w(0x84D2)            # mov.b @(2,r13),r0     atck_kind
        a.w(0xC820)            # tst #0x20,r0          A_HYPER
        a.w(0x6013)            # mov r1,r0
        a.bt('out')
        a.w(0x4000)            # shll r0               x 2 for a hyper's chip
    bra(a, 'out')
    a.w(0x0009)
    a.label('out_r3')
    a.w(0x6033)                # mov r3,r0
    a.label('out')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('K1B4', 0x1B4)
    a.word('K1AC', 0x1AC)
    a.long('DM_CALC', DM_CALC)
    if hit:
        a.long('PL_WORK', PL_WORK)
    return a.build(), a.relocs


HEADER = '''# Ryu's Electricity mode (Marvelous Mayhem). Generated by tools/ryu_electric.py; edit that, not this file.
#
# Down, down-back, back + both punches (1 level): for 10 seconds his Hadouken and
# Shinkuu Hadouken hit with lightning for 150% damage (the Shinkuu's chip 3 times).
# See tools/ryu_electric.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d1 = game_files.read('1ST_READ.BIN')
    at = lambda a, n=4: d1[a - LOAD:a - LOAD + n]
    u32 = lambda a: struct.unpack('<I', at(a))[0]
    assert u32(HIT_LIT) == PL_WORK and at(HIT_ADD, 6).hex() == '2c3522b1e364'
    assert u32(CHIP_LIT) == DM_CALC and u32(SHOT_LIT) == HIT_WORK_SET and u32(BEAM_LIT) == HIT_WORK_SET
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        w = lambda o: struct.unpack_from('<I', d, o)[0]
        assert (w(TBL_COM), w(TBL_SP)) == (base + COM_CK, base + SP_ATCK), name
        L += [f'file /{name}    # Ryu, code copy {"ABCDEF"[k]}',
              caves.edit_line(f'{TBL_COM:08X}', d[TBL_COM:TBL_COM + 4], '{ryu_electric.com}',
                              'pl_tbl[1] com_ck -> the activation, then his own'),
              caves.edit_line(f'{TBL_SP:08X}', d[TBL_SP:TBL_SP + 4], '{ryu_electric.sp}',
                              'pl_tbl[8] sp_atck -> the activation, or his own specials')]
    L += ['', 'file /1ST_READ.BIN',
          caves.edit_line(HIT_LIT, at(HIT_LIT), '{ryu_electric.hit}', "a hit's dm_calc literal (pl_work) -> the piece"),
          caves.edit_line(HIT_ADD, at(HIT_ADD, 6), '09 00 0b 42 e3 64',
                          'nop (the piece adds pl_work); jsr @r2; mov r14,r4'),
          caves.edit_line(CHIP_LIT, at(CHIP_LIT), '{ryu_electric.chip}', "a guard's chip: dm_calc -> the piece"),
          caves.edit_line(SHOT_LIT, at(SHOT_LIT), '{ryu_electric.shot}', 'the Hadouken: hit_work_set -> the piece'),
          caves.edit_line(BEAM_LIT, at(BEAM_LIT), '{ryu_electric.beam}', "the Shinkuu's parts: hit_work_set -> the piece"),
          '', '# The code and the time: pieces the build places in free space (tools/caves.py).']
    total = 0
    for name, (c, r), note in (
            ('com', code_com(), 'the aura and the activation command, then pl00_com_ck'),
            ('sp', code_sp(), 'the activation (pl_sp_type 0x20), else pl00_sp_atck'),
            ('shot', code_shot(), 'the Hadouken: lightning'),
            ('beam', code_shot(), 'the Shinkuu: lightning'),
            ('hit', code_dm(True), "dm_calc for a hit: 1.5 times Ryu's charged shots"),
            ('chip', code_dm(False), "dm_calc for a chip: 1.5 times, 3 for a hyper")):
        L += caves.piece_lines('ryu_electric.' + name, c, r, note=note)
        total += len(c)
    L += caves.piece_lines('ryu_electric.state', bytes(64),
                           note='by slot (char >> 9 & 15): the frame the Electricity ends')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({total} bytes of code)')


if __name__ == '__main__':
    main()
