"""Dan's air Hisshou Buraiken (Marvelous Mayhem): writes patches/dan_air_buraiken.patch.

  python tools/dan_air_buraiken.py [OUT]       (OUT defaults to the patch above)

The air version of Dan's Hisshou Buraiken, a hyper combo that is complete in the game
but that no input starts: in the air, down, down-back, back + both kicks (the ground
version's command), 1 bar, once a jump (any number of times in a super jump), as
Akuma's Tenma Gou Zankuu. Dan hangs in the air and kicks nine times, then ends with his
j.HP, which spikes the opponent to the ground, and falls as from a jump.

How it works (names are the NAOMI decompilation's, s_pl23.c; the new code is pieces
the build places in free space in 1ST_READ.BIN, tools/caves.py):

 - His code is S_PL23A.BIN to S_PL23F.BIN, one copy for each player slot, loaded
   0x8000 apart from 0x8CE30000. The command record com_jburaiken is in it (file
   0x4102: 3 steps, COM_AIR | COM_HYPER | COM_ALL_SW, pl23_sp_jburaiken 12, down,
   down-back, back, kick), and so is the routine sp_jburaiken (+0x318C), but
   pl23_com_ck (+0x24) has no check for it, so pl_sp_type 12 is never set.
 - `dan_air_buraiken.com` (pl23_tbl[1], file 0x4138, the command check): the check
   buraiken_ck would be for it, with tenma_ck's once a jump. com_nml_ck (0x8C054E58)
   on his own com_jburaiken with the command work com_w11 (+0x3C4, which his code
   never uses); then meter (*gauge_level, +0x40C), and in a normal jump
   (sjump_flag +0x1FC = 0) no air special yet (jump_com_cnt +0x1D4, which it counts).
   Then routine_1 to 3 = 0, pl_sp_type (+0x1E9) = 12, act_st_set(N_SUPER 29).
   Otherwise on to pl23_com_ck, so with no meter the same press is his air
   Dankuukyaku, as the ground Buraiken's press falls through to his specials.
 - `dan_air_buraiken.sp` (pl_sp_tbl[12], file 0x427C, in pl23_sp_atck's table from
   0x424C): what his other hypers do each frame and sp_jburaiken leaves out. In every
   step after its first (routine_2 1 to 3, the last kick's 22/5 included):
   delay_timer (+0x3F8) = 2 and hyper_bg_tm (+0x328) = 5, the delayed-hyper window
   and the dark screen. Then sp_jburaiken. Once pl_jump_ret ends the move nothing
   renews them, and the engine closes the window 2 frames later and the dark screen 5
   (pl_main.c). Without it pl_hyper_start's 16 frames of each run out long before the
   hits do.
 - The hit count (PL23_DAT.BIN, animation 22/4 at section 5 + 0x3560): jburaiken_hit
   counts its ten hits by cg_prm (+0x140, a frame's byte +0), but 22/4 names its kicks
   in cg_flag1 (+0x14B, byte +0xB: 0x4D on frames 4 and 8) and has cg_prm 0 on every
   frame. As it is, Dan would kick once and hang in the air for good. cg_prm 0x4D on
   those two frames lets it count: nine kicks of record 0x4D, then animation 22/5,
   whose kick is record 0x4E (it sets that itself).
 - The damage (PL23_DAT.BIN section 8, 28-byte hit records): the game's records give
   8 a kick and 8 for the last, 80 in all; the ground Buraiken's are nine of 4 and a
   last of 14, 50. These give the air one the ground one's: KICK and LAST. Record
   0x4D's reaction (damage_type, byte 1) is 0, so a standing opponent recovers in the
   13 frames between kicks and can guard; mid-screen its knock-back also takes him out
   of reach. REACTION gives it the ground kicks' reaction 5 (NO_ZU kept): the ten
   kicks are one combo, scaled by its length as the ground one's (40 against Ryu).
 - The last hit is his j.HP that spikes: 22/5, the last kick's animation (group 22's
   entry 5 in section 5), points at 11/2's frames, his j.HP's, which are not changed,
   so his own j.HP stays as it is. The routine still sets record 0x4E for it, which
   only this hit uses: LAST_TYPE gives it the slam (reaction 18: on the ground he is
   knocked flat, in the air he is driven down with no air recovery) and LAST_VECTOR
   the angle, 22.5 degrees forward of straight down.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches' / 'dan_air_buraiken.patch'

CODE_FILES = [f'S_PL23{s}.BIN' for s in 'ABCDEF']   # his code, one copy per slot
SLOT0 = 0x0CE30000
SLOT = 0x8000
TBL_COM = 0x4138               # file offsets: pl23_tbl[1] (pl23_com_ck)
TBL_SP12 = 0x427C              # and pl_sp_tbl[12] (sp_jburaiken)
COM_CK = 0x24                  # pl23_com_ck, from the slot's start
SP_JBURAIKEN = 0x318C          # sp_jburaiken
REC = 0x4102                   # com_jburaiken
REC_WORDS = (3, 0xA100, 12, 0, 0x1000, 0x1400, 0x0400, 0x0060)

COM_NML_CK = 0x8C054E58
ACT_ST_SET = 0x8C0530D8
N_SUPER = 29
SP_JBUR = 12                   # pl23_sp_jburaiken

DAT = 'PL23_DAT.BIN'
ANIM_22_4 = 0x3560             # in section 5 (the character's animations)
HIT_FRAMES = (4, 8)            # 22/4's kicks: cg_flag1 0x4D, cg_prm 0
AT_JBURAIKEN, AT_LAST = 0x4D, 0x4E
KICK, LAST = 4, 14             # damage: the ground Buraiken's (records 0x42-0x4A, 0x4B)
REACTION = 0x85              # record 0x4D damage_type: NO_ZU | reaction 5, as the ground kicks
GROUP_TBL, SUPER = 0x100, 22    # section 5: the group table; Char_Super
END_ANIM, END_OLD = 5, 0x362C   # 22/5, the last kick (4 frames)
JHP_ANIM = 0x11A4               # 11/2, his j.HP (Char_Jump_P, jump_punch nml_no 2): 5 frames
LAST_TYPE = 0x92                # record 0x4E damage_type: NO_ZU | reaction 18, the slam, no air recovery
LAST_VECTOR = 18                # record 0x4E vector: 22.5 degrees forward of straight down


def slot_base(a, reg):
    """reg = this character's code copy: 0x0CE30000 + work_no (+0x1A4) * 0x8000 (r14 = char)."""
    a.movw(0, 'K1A4')                  # mov.w 0x1A4,r0
    a.w(0x00EC | reg << 8)             # mov.b @(r0,r14),reg   work_no
    a.w(0x600C | reg << 8 | reg << 4)  # extu.b reg,reg
    a.w(0x4028 | reg << 8)             # shll16 reg
    a.w(0x4001 | reg << 8)             # shlr reg              work_no * 0x8000
    a.movl(2, 'S_PL_ADRS')             # mov.l 0x0CE30000,r2
    a.w(0x302C | reg << 8)             # add r2,reg


def code_com():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    slot_base(a, 13)           # r13 = his code copy
    a.movw(5, 'KREC')          # mov.w REC,r5
    a.w(0x35DC)                # add r13,r5            com_jburaiken, his own record
    a.movw(6, 'K3C4')          # mov.w 0x3C4,r6
    a.w(0x36EC)                # add r14,r6            com_w11
    a.movl(1, 'COM_NML_CK')    # mov.l com_nml_ck,r1
    a.w(0x410B)                # jsr @r1               com_nml_ck(char, com_jburaiken, &com_w11)
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')               # not done
    a.movw(0, 'K40C')          # mov.w 0x40C,r0
    a.w(0x02EE)                # mov.l @(r0,r14),r2    gauge_level
    a.w(0x6320)                # mov.b @r2,r3
    a.w(0x2338)                # tst r3,r3
    a.bt('orig')               # no meter
    a.movw(0, 'K1FC')          # mov.w 0x1FC,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    sjump_flag
    a.w(0x2008)                # tst r0,r0
    a.bf('go')                 # a super jump: any number
    a.movw(0, 'K1D4')          # mov.w 0x1D4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    jump_com_cnt
    a.w(0x2118)                # tst r1,r1
    a.bf('orig')               # one air special a jump
    a.w(0x7101)                # add #1,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)
    a.label('go')
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1 = PL_NORM
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    a.movw(0, 'K1E9')          # mov.w 0x1E9,r0
    a.w(0xE100 | SP_JBUR)      # mov #12,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_sp_type
    a.movl(1, 'ACT_ST_SET')    # mov.l act_st_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.w(0x410B)                # jsr @r1
    a.w(0xE500 | N_SUPER)      #  mov #29,r5           act_st_set(N_SUPER)
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('orig')            # on to his own command checks
    a.movw(1, 'KCOM')          # mov.w COM_CK,r1
    a.w(0x31DC)                # add r13,r1            pl23_com_ck in his copy
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x412B)                # jmp @r1
    a.w(0x6EF6)                #  mov.l @r15+,r14
    for k in ('K3C4', 'K40C', 'K1FC', 'K1D4', 'K1E9', 'K1A4'):
        a.word(k, int(k[1:], 16))
    a.word('KREC', REC)
    a.word('KCOM', COM_CK)
    a.long('S_PL_ADRS', SLOT0)
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('ACT_ST_SET', ACT_ST_SET)
    return a.build(), a.relocs


def code_sp():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.w(0x84E6)                # mov.b @(6,r14),r0     routine_2
    a.w(0x2008)                # tst r0,r0
    a.bt('go')                 # 0: its start, nothing yet
    a.w(0xE102)                # mov #2,r1
    a.movw(0, 'K3F8')          # mov.w 0x3F8,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    delay_timer = 2
    a.w(0xE105)                # mov #5,r1
    a.movw(0, 'K328')          # mov.w 0x328,r0
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    hyper_bg_tm = 5
    a.label('go')
    slot_base(a, 1)            # r1 = his code copy
    a.movw(2, 'KSP')           # mov.w SP_JBURAIKEN,r2
    a.w(0x312C)                # add r2,r1             sp_jburaiken in his copy
    a.w(0x64E3)                # mov r14,r4
    a.w(0x412B)                # jmp @r1
    a.w(0x6EF6)                #  mov.l @r15+,r14
    for k in ('K3F8', 'K328', 'K1A4'):
        a.word(k, int(k[1:], 16))
    a.word('KSP', SP_JBURAIKEN)
    a.long('S_PL_ADRS', SLOT0)
    return a.build(), a.relocs


def dat_lines():
    d = game_files.read(DAT)
    sec = struct.unpack_from('<16I', d, 0)
    L = [f'file /{DAT}    # Dan']
    for n in HIT_FRAMES:
        o = sec[5] + ANIM_22_4 + 20 * n
        assert d[o] == 0 and d[o + 0xB] == AT_JBURAIKEN, (DAT, hex(o))
        L.append(f'{o:08X}  00 -> {AT_JBURAIKEN:02x}   # 22/4 frame {n}: cg_prm {AT_JBURAIKEN:#x}, '
                 'as its cg_flag1 (the hit jburaiken_hit counts)')
    for rec, new, what in ((AT_JBURAIKEN, KICK, 'each kick'), (AT_LAST, LAST, 'the last hit, the j.HP')):
        o = sec[8] + 28 * rec
        assert d[o] == 8, (DAT, hex(o), d[o])
        L.append(f'{o:08X}  {d[o]:02x} -> {new:02x}   # record {rec:#x} damage {d[o]} -> {new} ({what})')
    o = sec[8] + 28 * AT_JBURAIKEN + 1
    assert d[o] == 0x80, (DAT, hex(o), d[o])
    L.append(f'{o:08X}  {d[o]:02x} -> {REACTION:02x}   # record {AT_JBURAIKEN:#x} damage_type: reaction 0 -> 5 '
             '(the ground kicks\'), so the kicks hold a standing opponent')
    g = sec[5] + struct.unpack_from('<I', d, sec[5] + GROUP_TBL + 4 * SUPER)[0] + 4 * END_ANIM
    assert struct.unpack_from('<I', d, g)[0] == END_OLD, (DAT, hex(g))
    L.append(caves.edit_line(f'{g:08X}', d[g:g + 4], struct.pack('<I', JHP_ANIM).hex(' '),
                             '22/5 (the last kick) -> 11/2\'s frames: his j.HP'))
    o = sec[8] + 28 * AT_LAST
    assert (d[o + 1], d[o + 8]) == (0x02, 26), (DAT, hex(o))
    L.append(f'{o + 1:08X}  02 -> {LAST_TYPE:02x}   # record {AT_LAST:#x} damage_type: reaction 2 -> 18 '
             '(slammed down, no air recovery)')
    L.append(f'{o + 8:08X}  1a -> {LAST_VECTOR:02x}   # record {AT_LAST:#x} vector 26 -> {LAST_VECTOR}: '
             'mostly down, a little forward')
    return L


HEADER = '''# Dan's air Hisshou Buraiken (Marvelous Mayhem). Generated by tools/dan_air_buraiken.py; edit that, not this file.
#
# In the air, down, down-back, back + both kicks, 1 bar, once a jump: the air version
# of his Hisshou Buraiken, complete in the game but never started by any input. He
# hangs in the air for nine kicks and a j.HP that spikes down, one combo, then falls. See
# tools/dan_air_buraiken.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        u32 = lambda o: struct.unpack_from('<I', d, o)[0]
        assert (u32(TBL_COM), u32(TBL_SP12)) == (base + COM_CK, base + SP_JBURAIKEN), name
        assert struct.unpack_from('<8H', d, REC) == REC_WORDS, name
        L += [f'file /{name}    # Dan, code copy {"ABCDEF"[k]}',
              caves.edit_line(f'{TBL_COM:08X}', d[TBL_COM:TBL_COM + 4], '{dan_air_buraiken.com}',
                              'pl_tbl[1] com_ck -> the air Buraiken\'s check, then his own'),
              caves.edit_line(f'{TBL_SP12:08X}', d[TBL_SP12:TBL_SP12 + 4], '{dan_air_buraiken.sp}',
                              'pl_sp_tbl[12] -> the dark screen and DHC window, then sp_jburaiken')]
    L += dat_lines()
    c, rc = code_com()
    s, rs = code_sp()
    L += ['', '# The code: pieces the build places in free space in 1ST_READ.BIN (tools/caves.py).',
          'file /1ST_READ.BIN']
    L += caves.piece_lines('dan_air_buraiken.com', c, rc, note='the air Buraiken\'s command, then pl23_com_ck')
    L += caves.piece_lines('dan_air_buraiken.sp', s, rs, note='its dark screen and DHC window, then sp_jburaiken')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({len(c) + len(s)} bytes of code)')


if __name__ == '__main__':
    main()
