"""A piece that starts one of a character's own moves on a command nothing checks.

Every character's com_ck calls pl_vcounter_ck (0x8C054D04) before the character's own
commands, through a literal in their code copy. Pointing that literal at this piece adds
a command in front of theirs: the piece calls pl_vcounter_ck, and if that started nothing,
reads one command record with the game's reader com_nml_ck, and starts a hyper combo as
their own checks do (com_sw_set, routine_1 to 3 = 0, pl_sp_type, act_st_set(N_SUPER)).
It returns what com_ck expects: nonzero when something started.

Used by tools/samurai_bushin.py, tools/samurai_bushin_shadows.py and tools/guile_sonic_slide.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402

SLOT0 = 0x0CE30000             # the characters' code copies, 0x8000 apart by slot
VCOUNTER_CK = 0x8C054D04
COM_NML_CK = 0x8C054E58
COM_SW_SET = 0x8C055C3A
ACT_ST_SET = 0x8C0530D8
N_SUPER = 29


def command_piece(work, sp_type, rec_off=None, rec=None, bar=False, routine_3=0):
    """The piece's (code, relocs). work: the command work's offset in the character.
    The record is the character's own at rec_off in their code copy, or rec (its
    halfwords) kept in the piece. bar: only with a bar of meter. routine_3: a value for
    the move's routine_3 (+7), 0 as the game sets it."""
    assert (rec_off is None) != (rec is None)
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(1, 'VCOUNTER_CK')   # mov.l pl_vcounter_ck,r1
    a.w(0x410B)                # jsr @r1
    a.w(0x6E43)                #  mov r4,r14
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bf('out')                # a variable counter: r0 nonzero
    if rec is None:            # r5 = the record in the slot's copy
        a.movw(0, 'K1A4')      # mov.w 0x1A4,r0
        a.w(0x05EC)            # mov.b @(r0,r14),r5    work_no
        a.w(0x655C)            # extu.b r5,r5
        a.w(0x4528)            # shll16 r5
        a.w(0x4501)            # shlr r5               work_no * 0x8000
        a.movl(0, 'REC_ADRS')  # mov.l 0x0CE30000 + rec_off,r0
        a.w(0x350C)            # add r0,r5
    else:
        a.f(lambda pc, L: 0xC700 | (L['REC'] - ((pc & ~3) + 4)) // 4)   # mova REC,r0
        a.w(0x6503)            # mov r0,r5
    a.movl(1, 'COM_NML_CK')    # mov.l com_nml_ck,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(6, 'WORK')          # mov.w WORK,r6
    a.w(0x410B)                # jsr @r1               com_nml_ck(char, record, &work)
    a.w(0x36EC)                #  add r14,r6
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('no')                 # not done
    if bar:
        a.movw(0, 'K40C')      # mov.w 0x40C,r0
        a.w(0x01EE)            # mov.l @(r0,r14),r1    gauge_level
        a.w(0x6110)            # mov.b @r1,r1
        a.w(0x2118)            # tst r1,r1
        a.bt('no')             # no bar
    a.movl(1, 'COM_SW_SET')    # mov.l com_sw_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(5, 'WORK')          # mov.w WORK,r5
    a.w(0x410B)                # jsr @r1               com_sw_set(char, &work)
    a.w(0x35EC)                #  add r14,r5
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1 = PL_NORM
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0xE000 | routine_3)    # mov #routine_3,r0
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    a.movw(0, 'K1E9')          # mov.w 0x1E9,r0
    a.w(0xE100 | sp_type)      # mov #sp_type,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_sp_type
    a.movl(1, 'ACT_ST_SET')    # mov.l act_st_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.w(0x410B)                # jsr @r1               act_st_set(char, N_SUPER)
    a.w(0xE500 | N_SUPER)      #  mov #29,r5
    a.w(0xE001)                # mov #1,r0             started
    a.label('out')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('no')
    a.w(0xE000)                # mov #0,r0
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    if rec is None:
        a.word('K1A4', 0x1A4)
    if bar:
        a.word('K40C', 0x40C)
    a.word('K1E9', 0x1E9)
    a.word('WORK', work)
    if rec is None:
        a.long('REC_ADRS', SLOT0 + rec_off)
    a.long('VCOUNTER_CK', VCOUNTER_CK)
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('COM_SW_SET', COM_SW_SET)
    a.long('ACT_ST_SET', ACT_ST_SET)
    if rec is not None:
        a.items.append(('align',))
        a.label('REC')
        for v in rec:
            a.w(v)
    return a.build(), a.relocs
