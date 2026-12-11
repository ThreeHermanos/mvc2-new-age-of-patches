"""Quicker Training Mode (a testing convenience): writes patches/quick_training.patch.

  python tools/quick_training.py [DIR]    (DIR defaults to patches/)

Training starts with the hyper combo gauge on infinite (the training menu's
setting; it can still be turned off there). And the other player can join at
Training's character select: whichever controller started Training, pressing Start
on the other one while the starting player is still picking their own three
characters makes the other side a person, the way the game's own "2P" re-pick in
the training pause menu does. The joining player picks their own team with their
own controller, and the match starts once both players are done; both sides are
played by people (the training menu's 2P control on HUMAN). Otherwise the other
side is the dummy as usual: once the starting player has their three, the dummy's
team is theirs to pick.

How it works (1ST_READ.BIN; the new code is pieces the build places in free space,
tools/caves.py):

 - The game struct is *(0x8C26823C) (gs): +76 the game mode (2 = Training), +24
   the sides played by people (bit 0 side 1, bit 1 side 2), +0x85 the sides that
   pick their own team at character select, +0x84 the sides picked by the other
   player, +0x8C the side whose controller drives both cursors (one player).
 - The character structs are at 0x8C268340, 0x5A4 bytes apart (side 1's point,
   then side 2's): +0x4BC 1 = played by a person, +0x4C8 the side's bit, +4/+5
   the side's character select state.
 - Buttons by side: 0x8C2681DC + 20 * side, +0 held, +4 new this frame (Start
   0x8000).
 - The training settings are a static struct at 0x8C212CCC (ccc). Its +4 is the
   TRAINING MENU's 2P control (0 dummy, 1 CPU, 2 HUMAN), its +15 the side mask of
   one player picking for both: while it's set, character select gives both
   cursors the input of side gs+0x8C (0x8C03A1A4). The HUMAN choice (0x8C0385FE)
   sets ccc+4 = 2, ccc+15 = 0, gs+24 = 3, gs+0x84 = 0, gs+0x85 = gs+0x8C = 3 and
   sends both players to character select.
 - The match reads ccc+4 when it sets up: 0x8C03A4E6 (2 = no dummy side) and
   0x8C03DBA4 (who is human / CPU).
 - Starting a game in Training (0x8C03673E) resets the training settings
   (0x8C038028, called at 0x8C036816 through the literal at 0x8C036920): ccc+4 =
   0, ccc+15 = gs+24.
 - Character select runs by step (gs+3, table 0x8C14D9B4): 0 the set-up
   (0x8C03A420; there 0x8C28C46C, the side picking for the other, is -1 with two
   people, else 0), 3 the picking (0x8C03AD94 -> 0x8C03ACE8: each side's state
   by +4 through 0x8C14D9E8, and done when the done mask 0x8C28C470 equals
   gs+0x84 | gs+0x85). 0x8C28C410 + side is how many characters that side has
   picked (3: the team is done).
 - The game's own "press Start to join" (0x8C042D8C, every frame of a game) is
   skipped in Training. A side that joins: 0x8C043B42 (its counters) and
   0x8C043BBA (gs+24, +0x85 and +0x8C |= the side, gs+0x8D = 1 (cleared when
   character select ends), char +0x4BC = 1), then the join sound (0x8C011780,
   r4 = 100).

 - `join`: the picking step's entry in the step table (0x8C14D9C0) points at it.
   In Training, the joining side is side 2 if it isn't a person yet, else side 1
   if it isn't (Training started from the second controller). When the other
   side (the starting player) has picked fewer than three characters and the
   joining side's Start is new this frame, it joins that side as the game does,
   starts its character select (+4 = +5 = 0), makes the HUMAN
   choice's training settings (ccc+4 = 2, ccc+15 = 0: each cursor its own
   controller) and nobody picks for the other (0x8C28C46C = -1, as the set-up
   does with two people). Then the picking step as usual.
 - `human`: the literal at 0x8C036920 points at it instead of the reset. It runs
   the reset, sets the infinite gauge (below) and, when both sides are played by
   people (gs+24 = 3: after a join or the HUMAN choice), sets ccc+4 = 2 and ccc+15
   = 0 as HUMAN does, so the next game keeps two players.
 - Infinite gauge: the settings' +13 is the menu's hyper combo gauge (1 =
   infinite). The reset sets it to 0 and copies the settings into the game
   struct (0x8C037FC0: +13 -> gs+0xAA); each frame, gs+0xAA != 0 fills both
   gauges (0x8C044C96). So `human` sets both ccc+13 and gs+0xAA to 1 after the
   reset.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches'
FILE = '/1ST_READ.BIN'
LOAD = 0x8C010000

GS = 0x8C26823C                # pointer to the game struct
MODE = 76                      # gs+76: the mode (2 = Training)
PLAYERS = 24                   # gs+24: sides played by people
SETTINGS = 0x8C212CCC          # training settings: +4 2P control (2 = HUMAN), +15 one player's side mask
RESET = 0x8C038028             # resets the training settings at a Training game start
RESET_LIT = 0x8C036920         # the literal 0x8C036816 calls it through
GAUGE = 13                     # settings +13: hyper combo gauge (1 = infinite)
GS_GAUGE = 0xAA                # where the reset copies it in the game struct
CHAR1 = 0x8C268340             # side 1's point character struct
CHAR2 = 0x8C2688E4             # side 2's point character struct (0x8C268340 + 0x5A4)
HUMAN_FLAG = 0x4BC             # char +0x4BC: 1 = played by a person
PAD2_NEW = 0x8C2681DC + 20 + 4 # side 2's buttons new this frame
START_BUTTON = 0x8000
SELECT_STEPS = 0x8C14D9B4      # character select's step table (by gs+3)
PICK_STEP = SELECT_STEPS + 4 * 3
PICK = 0x8C03AD94              # what it holds: the picking step
PICKED = 0x8C28C410            # + side: characters that side has picked
PROXY = 0x8C28C46C             # the side picking for the other (-1: none)
COUNTERS = 0x8C043B42          # a joining side's counters
JOIN = 0x8C043BBA              # the game's join (r4 = the side's character struct)
SOUND, JOIN_SOUND = 0x8C011780, 100


def code_join():
    """The picking step of character select: in Training, Start on the other
    controller (the side not played by a person) before the starting player has
    three characters joins that side. Then the step as usual."""
    a = Asm(0x8C000000)        # any 4-aligned base: the piece is placed later
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(1, 'GS')            # mov.l GS,r1
    a.w(0x6112)                # mov.l @r1,r1          game struct
    a.w(0xE000 | MODE)         # mov #76,r0
    a.w(0x001C)                # mov.b @(r0,r1),r0
    a.w(0x8802)                # cmp/eq #2,r0
    a.bf('done')               # not Training
    a.movl(4, 'CHAR2')         # mov.l CHAR2,r4        joining: side 2
    a.movw(0, 'K4BC')          # mov.w 0x4BC,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0
    a.w(0x2008)                # tst r0,r0
    a.movl(2, 'PICKED')        # mov.l PICKED,r2       the starting player's count: side 1's
    a.movl(5, 'PAD2')          # mov.l PAD2_NEW,r5     the joining side's new presses
    a.bt('check')              # side 2 isn't a person: it can join
    a.movl(4, 'CHAR1')         # mov.l CHAR1,r4        else joining: side 1
    a.movw(0, 'K4BC')          # mov.w 0x4BC,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0
    a.w(0x2008)                # tst r0,r0
    a.bf('done')               # both sides are people already
    a.w(0x7201)                # add #1,r2             the starting player: side 2
    a.w(0x75EC)                # add #-20,r5           side 1's buttons
    a.label('check')
    a.w(0x6020)                # mov.b @r2,r0          the starting player's characters picked
    a.w(0x600C)                # extu.b r0,r0
    a.w(0xE303)                # mov #3,r3
    a.w(0x3032)                # cmp/hs r3,r0
    a.bt('done')               # three: the dummy's team is theirs to pick
    a.w(0x6051)                # mov.w @r5,r0          the joining side's new presses
    a.movw(3, 'KSTART')        # mov.w 0x8000,r3
    a.w(0x2038)                # tst r3,r0
    a.bt('done')               # no Start
    a.w(0x2F46)                # mov.l r4,@-r15        the joining side's struct
    a.movl(0, 'COUNTERS')      # mov.l COUNTERS,r0
    a.w(0x400B)                # jsr @r0               the side's counters
    a.w(0x0009)                #  nop
    a.w(0x64F2)                # mov.l @r15,r4
    a.movl(0, 'JOIN')          # mov.l JOIN,r0
    a.w(0x400B)                # jsr @r0               the side joins
    a.w(0x0009)                #  nop
    a.w(0x64F6)                # mov.l @r15+,r4
    a.w(0xE000)                # mov #0,r0
    a.w(0x8044)                # mov.b r0,@(4,r4)      its character select from the start
    a.w(0x8045)                # mov.b r0,@(5,r4)
    a.movl(2, 'SET')           # mov.l SETTINGS,r2
    a.w(0x802F)                # mov.b r0,@(15,r2)     each cursor its own controller
    a.w(0xE002)                # mov #2,r0
    a.w(0x8024)                # mov.b r0,@(4,r2)      2P control = HUMAN
    a.movl(2, 'PROXY')         # mov.l PROXY,r2
    a.w(0xE0FF)                # mov #-1,r0
    a.w(0x2200)                # mov.b r0,@r2          nobody picks for the other
    a.movl(0, 'SOUND')         # mov.l SOUND,r0
    a.w(0x400B)                # jsr @r0               the join sound
    a.w(0xE400 | JOIN_SOUND)   #  mov #100,r4
    a.label('done')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.movl(0, 'PICK')          # mov.l PICK,r0
    a.w(0x402B)                # jmp @r0               the picking step
    a.w(0x0009)                #  nop
    a.word('K4BC', HUMAN_FLAG)
    a.word('KSTART', START_BUTTON)
    a.long('GS', GS)
    a.long('CHAR1', CHAR1)
    a.long('CHAR2', CHAR2)
    a.long('PICKED', PICKED)
    a.long('PAD2', PAD2_NEW)
    a.long('COUNTERS', COUNTERS)
    a.long('JOIN', JOIN)
    a.long('SET', SETTINGS)
    a.long('PROXY', PROXY)
    a.long('SOUND', SOUND)
    a.long('PICK', PICK)
    return a.build(), a.relocs


def human():
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(0, 'RESET')         # mov.l RESET,r0
    a.w(0x400B)                # jsr @r0               the game's reset of the settings
    a.w(0x0009)                #  nop
    a.w(0x4F26)                # lds.l @r15+,pr
    a.movl(2, 'SET')           # mov.l SETTINGS,r2
    a.w(0xE301)                # mov #1,r3
    a.w(0x6033)                # mov r3,r0
    a.w(0x8020 | GAUGE)        # mov.b r0,@(13,r2)     hyper combo gauge: infinite
    a.movl(1, 'GS')            # mov.l GS,r1
    a.w(0x6112)                # mov.l @r1,r1          game struct
    a.movw(0, 'KAA')           # mov.w 0xAA,r0
    a.w(0x0134)                # mov.b r3,@(r0,r1)     and where the match reads it
    a.w(0xE000 | PLAYERS)      # mov #24,r0
    a.w(0x001C)                # mov.b @(r0,r1),r0
    a.w(0x8803)                # cmp/eq #3,r0          both sides people?
    a.bf('done')
    a.w(0xE002)                # mov #2,r0
    a.w(0x8024)                # mov.b r0,@(4,r2)      2P control = HUMAN
    a.w(0xE000)                # mov #0,r0
    a.w(0x802F)                # mov.b r0,@(15,r2)     side mask 0, as HUMAN sets it
    a.label('done')
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('KAA', GS_GAUGE)
    a.long('RESET', RESET)
    a.long('GS', GS)
    a.long('SET', SETTINGS)
    return a.build(), a.relocs


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    word = lambda a: d[a - LOAD:a - LOAD + 4]
    u32 = lambda a: struct.unpack('<I', word(a))[0]
    u16 = lambda a: struct.unpack('<H', d[a - LOAD:a - LOAD + 2])[0]
    assert u32(RESET_LIT) == RESET
    assert u32(PICK_STEP) == PICK and u16(PICK) == 0xAFA8        # bra 0x8C03ACE8
    assert u32(0x8C042F84) == PAD2_NEW - 24 and u16(0x8C042EB2) == 0xB646   # the game's join: bsr COUNTERS
    j, rj = code_join()
    h, rh = human()
    L = ['# Quicker Training Mode. Generated by tools/quick_training.py; edit that, not this file.',
         '#',
         '# Training starts with the hyper combo gauge on infinite. At Training\'s',
         '# character select, Start on the other controller while the player who started',
         '# Training is still picking their own three characters joins the other side',
         '# (side 2, or side 1 when Training was started from the second controller):',
         '# they pick their own team and play it (the training menu\'s 2P control on',
         '# HUMAN). Otherwise the other side is the dummy as usual.',
         '# See tools/quick_training.py for how it works.',
         '', 'file ' + FILE,
         caves.edit_line(PICK_STEP, word(PICK_STEP), '{quick_training.join}',
                         'character select, the picking step -> the other player joins in Training, then the step'),
         caves.edit_line(RESET_LIT, word(RESET_LIT), '{quick_training.human}',
                         'Training game start: settings reset, infinite gauge, HUMAN when both sides are people'),
         '', '# The code: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('quick_training.join', j, rj,
                           note="character select: the other controller's Start joins its side in Training")
    L += caves.piece_lines('quick_training.human', h, rh,
                           note='reset the training settings; gauge infinite; both sides people: 2P control HUMAN')
    out = outdir / 'quick_training.patch'
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out}: {len(j) + len(h)} bytes of code')


if __name__ == '__main__':
    main()
