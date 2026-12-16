"""True Reversals (Marvelous Mayhem): writes patches/true_reversal.patch.

  python tools/true_reversal.py [OUT]       (OUT defaults to the patch above)

A special move or hyper combo input while getting up comes out on the first
frame the character is free: do the motion and press the button in the last
frames of the get-up (or the roll of a quick recovery), and the move starts as
the get-up ends, as a reversal does in Street Fighter. Without it the game
refuses a special or hyper while the character gets up (pl_com.c sp_ok_ck:
sp_ng_act_tbl marks N_GET_UP), and the button press is gone by the time the
character can act, so the button had to be pressed on exactly the first free
frame.

How it works (1ST_READ.BIN; names are the NAOMI decompilation's, the code is a
piece the build places in free space, tools/caves.py):

 - The game reads a command each frame in pl_wait_com_ck (0x8C053CF4), before
   the character's act runs. A command that has its motion done waits for its
   button (com_nml_sw and the like): sw = (pl_sw_new ^ pl_sw_old) & its buttons,
   a button pressed or let go this frame (+0x34A held now, +0x34C held the frame
   before, both turned for the facing). When the button comes during the get-up
   com_ok refuses it but the command keeps waiting for its button until its own
   timer (about 15 frames) runs out.
 - The get-up act (act_get_up, 0x8C048D9E) runs its step through the table at
   0x8C14E6D4: init, rise (0x8C048E3C), roll (0x8C048E74). Rise and roll end
   the get-up with pl_stand_ret when the animation is over. The table's rise
   and roll entries point at `true_reversal.rise` and `true_reversal.roll`
   instead, which run them inside a wrapper:
     - before: this frame's attack-button changes ((+0x34A ^ +0x34C) & 0x0360:
       LP 0x0200, HP 0x0100, LK 0x0040, HK 0x0020) are added to the character's
       buffer (a u16 per slot, (char >> 9) & 15, in true_reversal.state), and its
       timer set to WINDOW frames; with no change the timer counts down, and at 0
       the buffer is emptied (old presses don't count);
     - after: if the act is no longer N_GET_UP (17, +0x1D0) the get-up has ended
       this frame. If the buffer holds buttons, +0x34C (held before) is turned
       so that each of them reads as changed this frame, and pl_wait_com_ck runs
       again, now that the character stands: a command waiting for one of those
       buttons comes out this frame, the get-up's last, so the move's first
       frame is the first free frame. Then the buffer is emptied.
     - an assist call still counting (pl_com.c partner_ck, +0x24A) goes through in
       that same check, and every character's command check tries the call
       (pl_assist_ck) before its specials and stops there. So if the check set
       delay_change_flag (+0x29C), pl_wait_com_ck runs once more and reads the
       specials: the partner comes in and the special starts, both on frame 1.
   Only the attack buttons are buffered (not the assists or Start), and only the
   command reader reads +0x34C, so normal attacks (+0x348) are not repeated.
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

FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000
OUT = ROOT / 'patches' / 'true_reversal.patch'

STEPS = 0x8C14E6D4             # act_get_up's step table: init, rise, roll
RISE = 0x8C048E3C
ROLL = 0x8C048E74
GATE = 0x8C053CF4              # pl_wait_com_ck (r4 char): the command reader
ACT = 0x1D0                    # char +0x1D0: act_st
DCF = 0x29C                    # char +0x29C: delay_change_flag (an assist call this frame)
GET_UP = 17                    # N_GET_UP
SW_NEW = 0x34A                 # held this frame (turned for facing)
SW_OLD = 0x34C                 # held the frame before
BUTTONS = 0x0360               # LP, HP, LK, HK
WINDOW = 10                    # frames a buffered button lasts


def code():
    a = Asm(0x8C000000)
    a.label('rise')
    a.movl(3, 'RISE')          # mov.l RISE,r3
    a.f(lambda pc, L: 0xA000 | ((L['wrap'] - pc - 4) // 2) & 0xFFF)   # bra wrap
    a.w(0x0009)                #  nop
    a.label('roll')
    a.movl(3, 'ROLL')          # mov.l ROLL,r3
    a.label('wrap')            # r4 = character, r3 = the step to run
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.w(0x6043)                # mov r4,r0
    a.w(0x4019)                # shlr8 r0
    a.w(0x4001)                # shlr r0
    a.w(0xC90F)                # and #15,r0            slot
    a.w(0x4008)                # shll2 r0
    a.movl(13, 'STATE')        # mov.l STATE,r13
    a.w(0x3D0C)                # add r0,r13            r13 = the slot's u16 buffer, u8 timer at +2
    a.movw(0, 'KNEW')          # mov.w 0x34A,r0
    a.w(0x01ED)                # mov.w @(r0,r14),r1    held now
    a.w(0x7002)                # add #2,r0
    a.w(0x02ED)                # mov.w @(r0,r14),r2    held before
    a.w(0x212A)                # xor r2,r1
    a.movw(2, 'KBUT')          # mov.w 0x0360,r2
    a.w(0x2129)                # and r2,r1             attack buttons changed this frame
    a.w(0x2118)                # tst r1,r1
    a.bt('quiet')
    a.w(0x62D1)                # mov.w @r13,r2
    a.w(0x221B)                # or r1,r2
    a.w(0x2D21)                # mov.w r2,@r13
    a.w(0xE000 | WINDOW)       # mov #WINDOW,r0
    a.w(0x80D2)                # mov.b r0,@(2,r13)     timer
    a.f(lambda pc, L: 0xA000 | ((L['run'] - pc - 4) // 2) & 0xFFF)    # bra run
    a.w(0x0009)                #  nop
    a.label('quiet')
    a.w(0x84D2)                # mov.b @(2,r13),r0
    a.w(0x2008)                # tst r0,r0
    a.bt('run')
    a.w(0x70FF)                # add #-1,r0
    a.w(0x80D2)                # mov.b r0,@(2,r13)
    a.w(0x2008)                # tst r0,r0
    a.bf('run')
    a.w(0xE100)                # mov #0,r1
    a.w(0x2D11)                # mov.w r1,@r13         too old: forgotten
    a.label('run')
    a.w(0x430B)                # jsr @r3               the get-up step
    a.w(0x64E3)                #  mov r14,r4
    a.movw(0, 'KACT')          # mov.w 0x1D0,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    act_st
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x8800 | GET_UP)       # cmp/eq #17,r0
    a.bt('done')               # still getting up
    a.w(0x61D1)                # mov.w @r13,r1         the get-up ended this frame
    a.w(0x611D)                # extu.w r1,r1
    a.w(0xE000)                # mov #0,r0
    a.w(0x2D01)                # mov.w r0,@r13         buffer emptied
    a.w(0x80D2)                # mov.b r0,@(2,r13)     and its timer
    a.w(0x2118)                # tst r1,r1
    a.bt('done')               # nothing buffered
    a.movw(0, 'KNEW')          # mov.w 0x34A,r0
    a.w(0x02ED)                # mov.w @(r0,r14),r2    held now
    a.w(0x6227)                # not r2,r2
    a.w(0x2219)                # and r1,r2             buffered and not held: held before
    a.w(0x7002)                # add #2,r0
    a.w(0x03ED)                # mov.w @(r0,r14),r3    held before
    a.w(0x6117)                # not r1,r1
    a.w(0x2319)                # and r1,r3             buffered buttons out of it
    a.w(0x232B)                # or r2,r3              now each reads as changed
    a.w(0x0E35)                # mov.w r3,@(r0,r14)
    a.movl(3, 'GATE')          # mov.l GATE,r3
    a.w(0x430B)                # jsr @r3               the command reader, standing
    a.w(0x64E3)                #  mov r14,r4
    a.movw(0, 'KDCF')          # mov.w 0x29C,r0
    a.w(0x00EC)                # mov.b @(r0,r14),r0    delay_change_flag: the reader called an assist
    a.w(0x2008)                # tst r0,r0             (pl_assist_ck returns before the specials)
    a.bt('done')
    a.movl(3, 'GATE')          # mov.l GATE,r3
    a.w(0x430B)                # jsr @r3               the command reader once more: the specials
    a.w(0x64E3)                #  mov r14,r4
    a.label('done')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.word('KNEW', SW_NEW)
    a.word('KBUT', BUTTONS)
    a.word('KACT', ACT)
    a.word('KDCF', DCF)
    a.long('RISE', RISE)
    a.long('ROLL', ROLL)
    a.long('GATE', GATE)
    a.long('STATE', Sym('true_reversal.state'))
    b = a.build()
    return b, a.relocs, a.labels['roll'] - a.labels['rise']


HEADER = '''# True Reversals (Marvelous Mayhem). Generated by tools/true_reversal.py; edit that, not this file.
#
# A special move or hyper combo input in the last frames of getting up (or of a
# quick recovery's roll) comes out on the first free frame: the button press is
# kept, and the command reader runs again as the get-up ends. See
# tools/true_reversal.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    word = lambda a: d[a - LOAD:a - LOAD + 4]
    u32 = lambda a: struct.unpack('<I', word(a))[0]
    assert (u32(STEPS + 4), u32(STEPS + 8)) == (RISE, ROLL)
    c, r, roll = code()
    L = HEADER.splitlines() + [
        '', 'file ' + FILE,
        caves.edit_line(STEPS + 4, word(STEPS + 4), '{true_reversal.code}',
                        'get-up steps: rise -> through the wrapper'),
        caves.edit_line(STEPS + 8, word(STEPS + 8), f'{{true_reversal.code+{roll:#x}}}',
                        'get-up steps: roll -> through the wrapper'),
        '', '# The code and the buffer: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('true_reversal.code', c, r,
                           note='the get-up step, keeping attack-button presses; at its end, the command reader again')
    L += caves.piece_lines('true_reversal.state', bytes(64),
                           note='by slot (char >> 9 & 15): a u16 of buttons, a timer, a spare byte')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} ({len(c)} bytes of code)')


if __name__ == '__main__':
    main()
