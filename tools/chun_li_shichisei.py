"""Chun-Li's Shichisei Senkuu Kyaku (Marvelous Mayhem): writes patches/chun_li_shichisei.patch.

  python tools/chun_li_shichisei.py [OUT]       (OUT defaults to the patch above)

Her air hyper combo from Marvel vs. Capcom (1998), 七星閃空脚 "Seven Star Flashing Air
Leg". In the air, down, down-forward, forward + LK+HK, with 1 bar: she tucks, the
hyper flash plays on her wind-up, and she dashes forward in a flying side kick. On a
hit the screen goes dark and both freeze, the opponent behind her back, while
the seven stars of the Big Dipper come out one by one (one time in eight an eighth,
Alcor, beside the handle's second star). Then the opponent is knocked away and she
falls and lands. Blocked, she bounces off and falls.

MvC2 still holds the move's code (the NAOMI decompilation names it "Shichisei Ranka",
which is her Marvel vs. Capcom 3 hyper; the code is the MvC1 move): s_pl1b.c
sp_shichisei (pl_sp_type 11, in her special table), its command com_shichisei (air,
down, down-forward, forward, both kicks), its effect shl1b_00 kind 8 with the stars
(kind 10) and five pictures (kind 9, the move's five kanji, two columns read right
to left), the knock-away record 0x22, and grip 9 of her hold table (the victim
behind her back, set for all 59 victims). What it lacks, and this adds (names are
the decompilation's):

 - The command. Nothing checks com_shichisei. Her routine table's pl_tbl[1]
   (pl1b_com_ck, file 0x39B4 in each of her six code copies S_PL1BA-F, loaded
   0x8000 apart from 0x8CE30000) points at the piece `chun_li_shichisei.com`:
   com_nml_ck (0x8C054E58) on her own record (file 0x3994 of the copy) with the
   command work com_w11 (+0x3C4, which her code never uses); when it is done and
   she has a bar (*gauge_level, +0x40C), and in a normal jump she hasn't done
   an air special yet (jump_com_cnt +0x1D4, as Hyakuretsukyaku; any number in a
   super jump, sjump_flag +0x1FC), com_sw_set (0x8C055C3A) takes the buttons and the move is set up as her other hypers are: routine_1 to 3 = 0,
   pl_sp_type (+0x1E9) = 11, act_st_set(N_SUPER). Otherwise on to pl1b_com_ck.
   sp_shichisei's pl_hyper_start(..., 1) takes the bar.
 - Her animations. 22/11 to 22/15 all point at one 5-frame placeholder (that
   group 15/2 and 24/0 also play). New frames go over spans of her file that no
   animation table, continuation or pl_char_set2 reaches (SPANS below: her
   leftover frames). Animation offsets are char_adrs + the table's word, and
   char_adrs differs by slot, so they must be in her own file.
     22/11 the start: Kaku Yoku Da's tuck (12/5 frame 0), then the wind-up of
           her jumping LK, a side kick (12/0 frame 0; it carries cg_type 1, which
           shichisei_start waits for to start the dash and the flash), then the
           kick (frame 1, attack box out), held through the dash. The dash is
           level, and the kick's attack box is 42 to 66 dots above her origin, so
           against a standing opponent it hits from a low (tiger-knee) start: a
           standing Ryu is 94 dots tall. Kaku Yoku Da's own kick has its box 68
           to 90 dots up and passes over him from any height.
     22/13 bounced off (blocked, or a victim it can't catch): falling (1/9).
     22/14 the freeze: the side kick (12/0 frame 2, no attack box) with grip 9.
           The data's own hold, as in MvC1: she passes through the victim,
           catch_pos_set puts it behind her back (grip 9's x), drawn behind
           her (grip 9's prio 1: the thrower goes in front), shichisei_throw
           turns it round (xor #1 at file 0x2F4A of each copy), and the
           knock-away record 0x22 (vector 4; catch_blow_spd_fix negates its x
           by the thrower's pl_dir) flings it on backward. The code never steps
           the pose (shichisei_throw holds it).
     22/15 landing: her jump landing (1/3).
 - The pictures. The move's own art is in her file, in no frame: sprites 433 to
   437 are the five characters of its name (TITLE), and 438 to 458 are three star
   flashes, small, medium and large (STARS), each ending in a small point of light.
   The code asks for them as 23/9 to 23/13 (kind 9: each character shows still, at
   frames 36, 46, 74, 84 and 98 of the freeze, until the freeze effect ends) and
   23/14 to 23/16 (kind 10: the eighth star Alcor, the two steady ones, the other
   five), but all eight point at her entrance. New frames show the art, and the
   tables point at them. A star flashes once, then its point twinkles. The
   sprites are centred on their origin, so the game's own places (shl1b_00_9_pos
   0x8C154874, shl1b_00_10_pos 0x8C1548BC) are right as they are.
 - The stars' colours. Their cells ask for palette line 14, and she has 8 (0 to 7), so
   they were drawn in whatever another line held, dark blue and black. Of her 458
   sprites only these 21 do. Their pixels are a ramp, 1 the core to 8 the rim, and her
   line 2, which the title characters use, is one of the same length, white to blue, the
   same in all six of her colours: the cells ask for line 2.
 - The effects. The freeze effect (kind 8) runs one of three routines a frame
   from a table (0x8C154848: wait, count, hold). All three point at the piece
   `chun_li_shichisei.fx`, which adds, then goes on to the game's routine:
     the catch (the wait's first frame): the white screen flash flash_white_set
       (unless Sys->no_flash_flag), the largest screen quake (scr_work
       quake_level 3, quake_flag 1) and Vib_req(pl_no, 5);
     the hold (its last 64 frames): the hyper background's colour, the low four
       bits of vs_sys_w->hyper_bg_req, steps through BG_COLOURS every 8 frames
       (ef06's colours: 1 blue, 2 green, 3 red, 4 white);
     the hold's last BURST frames, every 2nd frame: a hit mark (hitmark_set
       kind SPARK_KIND) at a random point on the victim, each with a hit sound
       (hit_se_req(victim, SPARK_SE), the sound her hyper hits make through
       hit_se_tbl), a burst just before the knock-away.
 - The contact hit. Record 0x5D (pl1b_at_shichisei) is empty: it becomes her
   Senretsu Kyaku kick (record 0x45) at CONTACT_DAMAGE, one hit. The knock-away
   is the game's own record 0x22 (32 damage).
 - The freeze. shichisei_catch holds for 300 frames (literal at file 0x2E34 of
   each copy) and the stars are gone after about 220: HOLD frames instead.

The computer never does it; it is no assist, team hyper or variable counter, and
pl1b_delay_ck doesn't store it during another move.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT
OUT = ROOT / 'patches' / 'chun_li_shichisei.patch'

CODE_FILES = [f'S_PL1B{s}.BIN' for s in 'ABCDEF']   # her code, one copy per slot
DAT = 'PL1B_DAT.BIN'
SLOT0, SLOT = 0x0CE30000, 0x8000
TBL_COM = 0x39B4               # file offset of pl_tbl[1]
COM_CK = 0x1C                  # pl1b_com_ck, from the slot's start
REC_OFF = 0x3994               # com_shichisei, from the slot's start
HOLD_LIT = 0x2E34              # shichisei_catch's timer0 = 300 (a mov.w literal)
HOLD = 224                     # frames frozen (the stars last about 220)
SP_SHICHISEI = 11
N_SUPER = 29
COM_NML_CK = 0x8C054E58
COM_SW_SET = 0x8C055C3A
ACT_ST_SET = 0x8C0530D8
REC = [3, 0xA100, SP_SHICHISEI, 0, 0x1000, 0x1800, 0x0800, 0x0060]   # what com_shichisei holds

FX_TABLE = 0x8C154848          # shl1b_00_shichisei_move's table: wait, count, hold
FX_ORIG = [0x8C08B366, 0x8C08B3B0, 0x8C08B3F4]
SYS, FLASH_WHITE_SET, SCR_QUAKE = 0x8C26823C, 0x8C030F9E, 0x8C26A518 + 5
VIB_REQ, VS_SYS_W, NLRAND, HITMARK_SET = 0x8C031B48, 0x8C2896B0, 0x8C11E730, 0x8C0FD966
HIT_SE_REQ = 0x8C0424A6
BURST = 24                     # the hold's last frames with sparks
SPARK_SE = 3                   # hit_se_req's sound: the common bank's heaviest hit (her hyper hits' own)
SPARK_KIND = 4                 # hitmark_set's mark
BG_COLOURS = [3, 2, 3, 4]      # the hold's background colours, 8 frames each (red, green, red, white)
TITLE = [433, 434, 435, 436, 437]      # the move's name, one sprite a character (23/9 to 23/13)
STARS = [(14, range(438, 444), 'small star (Alcor)'),
         (15, range(444, 451), 'medium star'),
         (16, range(451, 459), 'large star')]   # 23/n, the flash's sprites; the last two are its point of light
STAR_LINE, STAR_LINE_OLD = 2, 14       # the palette line the stars' cells ask for, and asked for
FLASH, TWINKLE = 3, 5          # frames each sprite of the flash shows, and each of the last two

CONTACT_DAMAGE = 4
SENRETSU_REC, CONTACT_REC, THROW_REC = 0x45, 0x5D, 0x22

TURN = 0x2F4A                  # shichisei_throw: em->pl_dir = em->disp_dir = em->pl_dir ^ 1 (the xor, kept)
# spans of section 5 no animation reaches: (offset, length), her leftover frames
SPANS = {'kikouken': (0x3DE4, 244), 'kick_a': (0x31AC, 164), 'kick_b': (0x3380, 164),
         'low': (0x1714, 44), 'jump': (0x1910, 24)}


def u32(d, o):
    return struct.unpack_from('<I', d, o)[0]


def hx(b):
    return ' '.join(f'{x:02x}' for x in b)


def line(addr, old, new, note):
    return f'{addr:08X}  {hx(old)} -> {hx(new)}   # {note}'


def frame(src, ctr, end=False, cg_type=None, grip=None, atck=None, box=None):
    """A 20-byte animation frame from another one: +1 cg_type, +2 frames shown,
    +3 0x80 last frame, +0xA attack phase, +0x10 grip, +0x12 frame boxes."""
    f = bytearray(src)
    f[2] = ctr
    f[3] = 0x80 if end else 0
    if cg_type is not None:
        f[1] = cg_type
    if grip is not None:
        f[0x10], f[0x11] = grip, 0
    if atck is not None:
        f[0xA] = atck
    if box is not None:
        struct.pack_into('<H', f, 0x12, box)
    return bytes(f)


def picture(sprite, ctr, end=False):
    """An effect frame showing one of her sprites, no boxes, no sound (as 23/0's)."""
    return bytes([0, 0, ctr, 0x80 if end else 0]) + struct.pack('<H', sprite) + bytes([0, 0, 0x80]) + bytes(11)


def dat_lines():
    d = game_files.read(DAT)
    S = struct.unpack_from('<16I', d, 0)
    s5, s8 = S[5], S[8]
    gt = s5 + 0x100
    group = lambda g: s5 + u32(d, gt + 4 * g)
    anim = lambda g, i: u32(d, group(g) + 4 * i)

    def frames_of(g, i):
        a = s5 + anim(g, i)
        out = []
        while True:
            out.append(d[a:a + 20])
            if d[a + 3] & 0x80:
                return out
            a += 20

    tuck = frames_of(12, 5)                 # Kaku Yoku Da: tuck, wind-up, kick, kick (after), land
    assert struct.unpack_from('<H', tuck[0], 4)[0] == 199
    kick = frames_of(12, 0)                 # jumping LK, a side kick: wind-up, kick (box), kick, recover
    assert [struct.unpack_from('<H', f, 4)[0] for f in kick[:3]] == [196, 198, 198]
    assert kick[1][0x12] == 0x13 and kick[2][0x12] == 0x4A       # with and without the attack box
    placeholder = anim(22, 11)
    assert all(anim(22, i) == placeholder for i in range(11, 16)) and placeholder == 0x4DA8
    entrance = anim(18, 0)
    assert all(anim(23, i) == entrance for i in range(9, 17)) and entrance == 0x598C
    for g, i, off in ((1, 9, 0x0C54), (1, 3, 0x0B74)):
        assert anim(g, i) == off

    # the new animations, placed in the spans: each one its frames, then the offset
    # of the frame it goes on at (none for a title character, which never moves on)
    L = [f'file /{DAT}    # Chun-Li: section 5 (animations) at 0x{s5:X}, section 8 (hit records) at 0x{s8:X}',
         '# new frames, over leftover frames no animation reaches']
    at = {k: o for k, (o, _) in SPANS.items()}

    def put(span, frames, loop, note):
        """Frames into a span, one patch line each; loop is the frame to go on at."""
        off = o = at[span]
        parts = [(f, note if k == 0 else f'frame {k}') for k, f in enumerate(frames)]
        if loop is not None:
            parts.append((struct.pack('<I', off + 20 * loop), f'goes on at frame {loop}'))
        for b, n in parts:
            L.append(line(s5 + o, d[s5 + o:s5 + o + len(b)], b, n))
            o += len(b)
        assert o <= sum(SPANS[span]), span
        at[span] = o
        return off

    start = put('kikouken', [frame(tuck[0], 4), frame(kick[0], 3, cg_type=1), frame(kick[1], 60, end=True)], 2,
                'start 22/11: tuck (12/5 f0), wind-up (12/0 f0, cg_type 1: dash and flash), side kick (12/0 f1)')
    hold = put('kikouken', [frame(kick[2], 60, end=True, grip=9)], 0,
               'freeze 22/14: the kick (12/0 f2), grip 9, no attack box')
    star = {}
    for (n, sprites, note), span in zip(STARS, ('kikouken', 'kick_b', 'kick_a')):
        k = len(sprites) - 1
        star[n] = put(span, [picture(s, TWINKLE if j >= k - 1 else FLASH, end=j == k) for j, s in enumerate(sprites)],
                      k - 1, f'{note} 23/{n}: sprites {sprites[0]} to {sprites[-1]}')
    title = [put(span, [picture(s, 60, end=True)], None, f'title character {k + 1} of 5, 23/{9 + k}: sprite {s}')
             for k, (s, span) in enumerate(zip(TITLE, ('kikouken', 'kick_b', 'low', 'low', 'jump')))]
    L.append('# animation tables')
    tables = [(22, 11, start, 'start and dash'), (22, 13, 0x0C54, 'bounced off: falling (1/9)'),
              (22, 14, hold, 'the freeze'), (22, 15, 0x0B74, 'landing (1/3)')]
    tables += [(23, 9 + k, o, f'title character {k + 1}') for k, o in enumerate(title)]
    tables += [(23, n, star[n], note) for n, _, note in STARS]
    for g, i, new, note in tables:
        a = group(g) + 4 * i
        L.append(line(a, d[a:a + 4], struct.pack('<I', new), f'{g}/{i}: {note}'))
    L.append(f'# the stars\' cells (dx, dy, attr, part): palette line {STAR_LINE_OLD}, which she has not -> {STAR_LINE}, white to blue')
    for _, sprites, _ in STARS:
        for s in sprites:
            a = S[1] + u32(d, S[1] + 4 * s)
            for j in range(struct.unpack_from('<H', d, a)[0]):
                o = a + 2 + 8 * j + 4
                attr = struct.unpack_from('<H', d, o)[0]
                assert attr >> 4 & 0x3F == STAR_LINE_OLD, (s, j)
                new = attr & ~0x3F0 | STAR_LINE << 4
                L.append(line(o, d[o:o + 2], struct.pack('<H', new), f'sprite {s}, cell {j}'))
    rec = lambda r: s8 + 28 * r
    assert not any(d[rec(CONTACT_REC):rec(CONTACT_REC) + 28]) and d[rec(THROW_REC)] == 0x20
    r = bytearray(d[rec(SENRETSU_REC):rec(SENRETSU_REC) + 28])
    r[0] = CONTACT_DAMAGE
    r[0x18] = 0                             # one hit
    L.append(line(rec(CONTACT_REC), bytes(28), bytes(r),
                  f'record 0x5D, the contact hit: Senretsu Kyaku\'s kick (0x45), {CONTACT_DAMAGE} damage, 1 hit'))
    assert d[rec(THROW_REC) + 8] == 4       # the knock-away, backward past her back (kept)
    return L


def table_lines():
    """The freeze effect's three routines -> the effects piece."""
    d = game_files.read('1ST_READ.BIN')
    L = ['file /1ST_READ.BIN']
    t = FX_TABLE - 0x8C010000
    assert list(struct.unpack_from('<3I', d, t)) == FX_ORIG
    for k, name in enumerate(('wait', 'count', 'hold')):
        L.append(caves.edit_line(FX_TABLE + 4 * k, d[t + 4 * k:t + 4 * k + 4], '{chun_li_shichisei.fx}',
                                 f'the freeze effect\'s {name} -> the effects, then the game\'s'))
    return L


def mova(a, lbl):
    a.f(lambda pc, Lb: 0xC700 | (Lb[lbl] - ((pc & ~3) + 4)) // 4)


def slot_word(a, off_label):
    """r1 = the slot's code copy (0x0CE30000 + work_no (+0x1A4) * 0x8000) + the word
    at off_label (r14 = character)."""
    a.movw(0, 'K1A4')          # mov.w 0x1A4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    work_no
    a.w(0x611C)                # extu.b r1,r1
    a.w(0x4128)                # shll16 r1
    a.w(0x4101)                # shlr r1               work_no * 0x8000
    a.movl(2, 'S_PL_ADRS')     # mov.l 0x0CE30000,r2
    a.w(0x312C)                # add r2,r1
    a.movw(2, off_label)       # mov.w OFF,r2
    a.w(0x312C)                # add r2,r1


def code_com():
    a = Asm(0x8C000000)
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    slot_word(a, 'KREC')       # r1 = her com_shichisei
    a.w(0x6513)                # mov r1,r5
    a.movl(1, 'COM_NML_CK')    # mov.l com_nml_ck,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(6, 'K3C4')          # mov.w 0x3C4,r6
    a.w(0x410B)                # jsr @r1               com_nml_ck(char, com_shichisei, &com_w11)
    a.w(0x36EC)                #  add r14,r6
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('orig')               # not done (or not in the air: COM_AIR)
    a.movw(0, 'K40C')          # mov.w 0x40C,r0
    a.w(0x01EE)                # mov.l @(r0,r14),r1    gauge_level
    a.w(0x6110)                # mov.b @r1,r1
    a.w(0x2118)                # tst r1,r1
    a.bt('orig')               # no bar
    a.movw(0, 'K1FC')          # mov.w 0x1FC,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    sjump_flag
    a.w(0x2008)                # tst r0,r0
    a.bf('go')                 # a super jump: any number
    a.movw(0, 'K1D4')          # mov.w 0x1D4,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    jump_com_cnt
    a.w(0x2118)                # tst r1,r1
    a.bf('orig')               # a normal jump: once, and not after another air special
    a.w(0x7101)                # add #1,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)
    a.label('go')
    a.movl(1, 'COM_SW_SET')    # mov.l com_sw_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.movw(5, 'K3C4')          # mov.w 0x3C4,r5
    a.w(0x410B)                # jsr @r1
    a.w(0x35EC)                #  add r14,r5
    a.w(0xE000)                # mov #0,r0
    a.w(0x80E5)                # mov.b r0,@(5,r14)     routine_1 = PL_NORM
    a.w(0x80E6)                # mov.b r0,@(6,r14)     routine_2
    a.w(0x80E7)                # mov.b r0,@(7,r14)     routine_3
    a.movw(0, 'K1E9')          # mov.w 0x1E9,r0
    a.w(0xE100 | SP_SHICHISEI)  # mov #11,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    pl_sp_type
    a.movl(1, 'ACT_ST_SET')    # mov.l act_st_set,r1
    a.w(0x64E3)                # mov r14,r4
    a.w(0x410B)                # jsr @r1               act_st_set(char, N_SUPER)
    a.w(0xE500 | N_SUPER)      #  mov #29,r5
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('orig')            # on to her own command checks
    slot_word(a, 'KCOM')
    a.w(0x64E3)                # mov r14,r4
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x412B)                # jmp @r1
    a.w(0x0009)                #  nop
    for k in ('K3C4', 'K40C', 'K1FC', 'K1D4', 'K1E9', 'K1A4'):
        a.word(k, int(k[1:], 16))
    a.word('KCOM', COM_CK)
    a.word('KREC', REC_OFF)
    a.long('S_PL_ADRS', SLOT0)
    a.long('COM_NML_CK', COM_NML_CK)
    a.long('COM_SW_SET', COM_SW_SET)
    a.long('ACT_ST_SET', ACT_ST_SET)
    return a.build(), a.relocs


def code_fx():
    """The freeze effect's routine (r4 = the kind-8 work: routine_1 its phase,
    timer1 its count, master_w her): the effects, then the game's own routine."""
    a = Asm(0x8C000000)
    a.w(0x2FE6); a.w(0x2FD6); a.w(0x4F22)        # push r14, r13, pr
    a.w(0x7FF4)                                  # add #-12,r15        a VEC3
    a.w(0x6E43)                                  # mov r4,r14
    a.w(0x84E5); a.w(0x600C); a.w(0x2008)        # routine_1: 0 wait, 1 count, 2 hold
    a.bf('later')
    a.w(0x85EF); a.w(0x8810)                     # timer1 == 16: the catch
    a.bf('done')
    a.movl(1, 'SYS'); a.w(0x6112)                # r1 = Sys
    a.w(0xE028); a.w(0x001C); a.w(0x2008)        # no_flash_flag (+0x28)
    a.bf('noflash')
    a.movl(1, 'FLASH_WHITE_SET'); a.w(0x410B); a.w(0x0009)
    a.label('noflash')
    a.movl(1, 'SCR_QUAKE')                       # &scr_work.quake_level
    a.w(0xE003); a.w(0x2100)                     # quake_level = 3
    a.w(0xE001); a.w(0x8011)                     # quake_flag = 1
    a.w(0x51E6); a.w(0x8412)                     # r0 = master_w->pl_no
    a.movl(1, 'VIB_REQ'); a.w(0x640C); a.w(0x410B); a.w(0xE505)   # Vib_req(pl_no, 5)
    a.f(lambda pc, L: 0xA000 | (((L['done'] - pc - 4) // 2) & 0xFFF)); a.w(0x0009)   # bra done
    a.label('later')
    a.w(0x8802)                                  # the hold?
    a.bf('done')
    a.w(0x85EF); a.w(0x4021); a.w(0x4021); a.w(0x4021); a.w(0xC903)   # (timer1 >> 3) & 3
    a.w(0x6103)                                  # mov r0,r1
    mova(a, 'COLOURS')
    a.w(0x021C)                                  # r2 = BG_COLOURS[i]
    a.movl(1, 'VS_SYS_W'); a.w(0x6112); a.w(0x7176)   # r1 = &vs_sys_w->hyper_bg_req (+0x76)
    a.w(0x6010); a.w(0xC9F0); a.w(0x202B); a.w(0x2100)   # keep the side, set the colour
    a.w(0x85EF)                                  # timer1
    a.w(0xE100 | BURST)                          # mov #BURST,r1
    a.w(0x3017)                                  # cmp/gt r1,r0
    a.bt('done')                                 # not yet in the burst
    a.w(0xC801)                                  # tst #1,r0
    a.bf('done')                                 # every 2nd frame
    a.w(0x51E6); a.movw(0, 'K1C8'); a.w(0x0D1E)  # r13 = master_w->catch_w
    a.w(0x2DD8)
    a.bt('done')
    a.movl(1, 'NLRAND'); a.w(0x410B); a.w(0x0009)   # r0 = nlRand()
    a.w(0x6203)                                  # mov r0,r2
    a.w(0xC97F); a.w(0x70C0)                     # x: (r & 127) - 64
    a.w(0x405A); a.w(0xF02D)                     # fr0 = x
    a.w(0x6023); a.w(0x4019); a.w(0xC97F); a.w(0x7028)   # y: (r >> 8 & 127) + 40
    a.w(0x405A); a.w(0xF42D)                     # fr4 = y
    a.w(0x61D3); a.w(0x7134)                     # r1 = &victim->pos (+0x34)
    a.w(0xF119); a.w(0xF219); a.w(0xF318)        # fr1, fr2, fr3 = pos
    a.w(0xF100); a.w(0xF240)                     # x += fr0, y += fr4
    a.w(0x61F3); a.w(0x710C)
    a.w(0xF13B); a.w(0xF12B); a.w(0xF11B)        # the VEC3 on the stack
    a.movl(1, 'HITMARK_SET')
    a.w(0x64F3); a.w(0xE500); a.w(0xE600 | SPARK_KIND); a.w(0x410B); a.w(0xE700)   # hitmark_set(&pos, 0, kind, 0)
    a.movl(1, 'HIT_SE_REQ')
    a.w(0x64D3); a.w(0x410B); a.w(0xE500 | SPARK_SE)   # hit_se_req(victim, SPARK_SE)
    a.label('done')
    a.w(0x84E5); a.w(0x600C); a.w(0x4008); a.w(0x6203)   # r2 = routine_1 * 4
    mova(a, 'ORIG')
    a.w(0x012E)                                  # r1 = the game's routine
    a.w(0x64E3); a.w(0x7F0C); a.w(0x4F26); a.w(0x6DF6)
    a.w(0x412B); a.w(0x6EF6)                     # jmp @r1, pop r14
    a.word('K1C8', 0x1C8)
    a.long('COLOURS', struct.unpack('<I', bytes(BG_COLOURS))[0])
    for k, v in enumerate(FX_ORIG):
        a.long('ORIG' if k == 0 else f'ORIG{k}', v)
    for k in ('SYS', 'FLASH_WHITE_SET', 'SCR_QUAKE', 'VIB_REQ', 'VS_SYS_W', 'NLRAND', 'HITMARK_SET', 'HIT_SE_REQ'):
        a.long(k, globals()[k])
    return a.build(), a.relocs


HEADER = '''# Chun-Li's Shichisei Senkuu Kyaku (Marvelous Mayhem). Generated by tools/chun_li_shichisei.py; edit that, not this file.
#
# Her Marvel vs. Capcom air hyper combo, whose code MvC2 still holds: in the air,
# down, down-forward, forward + LK+HK (1 bar). A flying kick dash; on a hit the
# screen goes dark, both freeze, the Big Dipper comes out star by star, and the
# opponent is knocked away. In the freeze: a white flash and a quake, the move's
# name written across the screen, the background flashing red, green and white, and
# a burst of sparks on the victim before the knock-away. See tools/chun_li_shichisei.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        base = SLOT0 + k * SLOT
        assert u32(d, TBL_COM) == base + COM_CK, name
        assert list(struct.unpack_from('<8H', d, REC_OFF)) == REC, name
        assert struct.unpack_from('<H', d, HOLD_LIT)[0] == 300, name
        assert d[TURN:TURN + 2] == b'\x01\xca', name             # xor #1,r0
        L += [f'file /{name}    # Chun-Li, code copy {"ABCDEF"[k]}',
              caves.edit_line(f'{TBL_COM:08X}', d[TBL_COM:TBL_COM + 4], '{chun_li_shichisei.com}',
                              'pl_tbl[1] com_ck -> the hyper\'s command, then her own'),
              line(HOLD_LIT, d[HOLD_LIT:HOLD_LIT + 2], struct.pack('<H', HOLD), f'the freeze: 300 -> {HOLD} frames')]
    L += [''] + dat_lines() + [''] + table_lines()
    c, rc = code_com()
    L += ['', '# The code: a piece the build places in free space in 1ST_READ.BIN (tools/caves.py).']
    L += caves.piece_lines('chun_li_shichisei.com', c, rc, note='the hyper\'s command, then pl1b_com_ck')
    f, rf = code_fx()
    L += caves.piece_lines('chun_li_shichisei.fx', f, rf, note='the freeze\'s effects, then the game\'s routine')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({len(c) + len(f)} bytes of code)')


if __name__ == '__main__':
    main()
