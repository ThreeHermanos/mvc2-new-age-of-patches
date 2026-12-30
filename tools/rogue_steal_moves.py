"""Rogue's borrowed moves (Marvelous Mayhem): writes patches/rogue_steal_moves.patch.

  python tools/rogue_steal_moves.py [OUT]       (OUT defaults to the patch above)

When Rogue steals from a point character with Power Drain or Goodnight Sugah, she
also gets that character's move for as long as the power lasts:

  Ken               Shoryuken              down, down-forward, forward + kick
  Cammy             Cannon Drill           down, down-forward, forward + kick
  Wolverine         Berserker Barrage      down, down-forward, forward + kick
  Bone Wolverine    Berserker Barrage      down, down-forward, forward + kick
  Zangief           Spinning Pile Driver   360 + punch
  Akuma             Shun Goku Satsu        LP, LP, forward, LK, HP (3 bars)
  Juggernaut        Earthquake Punch       forward + HP
  Ken, Wolverine    her team hyper becomes Shoryu-Reppa or Berserker Barrage X

The checks for all of these are in her code and the art is on the disc. Every edit
is in place: no new code. Names are the NAOMI decompilation's (s_pl0a.c).

 - Her code is S_PL0AA.BIN to S_PL0AF.BIN, one copy for each player slot, loaded
   0x8000 apart from 0x8CE30000; the offsets below are the same in all six.
 - power_type (+0x2A8) is the id of the character she stole from. drain_move and
   sugah_rise set it and call power_set, which gives the power and then sets
   power_type back to her own id (file 0x46D8). Every borrowed-move check (leap_ck,
   screw_ck, shungoku_ck, nml_atck's forward + HP, pl0a_sp_unison) reads power_type,
   so in the original game none of them ever matches. WRITE_BACK takes that store out:
   power_type keeps the id until the power ends. The power, its stat change, its length
   and its special cases (Captain America's shield and the rest) come out as before, and
   a power taken from anyone else gives no move. Her Power Drain as an assist never calls
   power_set, so it takes nothing.
 - The power ends in pl0a_main (+0x4AC): when the timer of an Attack, Defense, Heavy
   Armor or Hyper Armor power runs out, lose sets power_type to her own id and calls
   power_set, which clears the power. The Speed and Super Armor timers have no such
   end: they count down and stop. Without one, the move of a Speed power (Cammy,
   Wolverine, Bone Wolverine) or a Super Armor power (Juggernaut) would stay after the
   power. The two TIMERS edits give those timers the end the others have, in the same 5
   instructions: dt (count down and test for 0) in place of the load and add, the
   store, then bt/s to lose with the per-frame write (speed_up_timer or armor_timer = 3)
   in its delay slot, so it still happens on every frame. lose also sets the power
   marker (+0xCC) to 0, which only power_effect reads, as a steal lets go (after the
   next power_set has set it again), and takes her out of the Heavy Armor stance and
   walk, which these two powers never use: nothing else changes when they end.
 - A tag clears the power and the move with it (pl0a_tlocal_init), as in the original game.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches' / 'rogue_steal_moves.patch'

CODE_FILES = [f'S_PL0A{s}.BIN' for s in 'ABCDEF']   # her code, one copy per slot
SLOT0 = 0x8CE30000
LOSE = 0x5A0                    # pl0a_main's lose: power_type = pl_type; power_set

# (file offset, original, new, note) in every copy
WRITE_BACK = (0x46D8, '02 21', '09 00',
              'power_set: mov.l r0,@r1 (power_type = her own id) -> nop: power_type keeps '
              'the id of the character she took the power from')


def timer_end(at, lit, what):
    """A timer block's 5 instructions after its cmp/pl guard (r0 = the timer's offset,
    r3 = its value, r13 = 3): count down, store, and go to lose at 0 with the
    per-frame write in the delay slot."""
    lit_disp = (lit - (at + 4 + 4)) // 2       # mov.w @(disp,PC) at at+4
    bt_disp = (LOSE - (at + 6 + 4)) // 2       # bt/s at at+6
    assert 0 <= lit_disp < 256 and 0 <= bt_disp < 128
    new = struct.pack('<5H',
                      0x4310,                  # dt r3                  r3 - 1, T = (r3 == 0)
                      0x0E36,                  # mov.l r3,@(r0,r14)     the timer
                      0x9000 | lit_disp,       # mov.w lit,r0
                      0x8D00 | bt_disp,        # bt/s lose
                      0x0ED5)                  #  mov.w r13,@(r0,r14)   = 3, as before
    return new, (f'{what}: mov.l @(r0,r14),r1 / add #-1,r1 / mov.l r1,@(r0,r14) / mov.w lit,r0 / '
                 f'mov.w r13,@(r0,r14) -> dt r3 / mov.l r3,@(r0,r14) / mov.w lit,r0 / '
                 f'bt/s lose / mov.w r13,@(r0,r14): at 0 the power ends as the others do')


# (file offset, original bytes, the literal it loads, its offset in PLAYER_WORK, what)
TIMERS = ((0x528, 'ee 01 ff 71 16 0e 60 90 d5 0e', 0x5F2, 0x3EA,
           'TM_POWER_3 (Speed, +0x2D8; speed_up_timer +0x3EA)'),
          (0x560, 'ee 01 ff 71 16 0e 48 90 d5 0e', 0x5FA, 0x3E4,
           'TM_POWER_4 (Super Armor, +0x2E0; armor_timer +0x3E4)'))

HEADER = '''# Rogue's borrowed moves (Marvelous Mayhem). Generated by tools/rogue_steal_moves.py; edit that, not this file.
#
# A steal (Power Drain or Goodnight Sugah) from Ken, Cammy, Wolverine, Bone Wolverine,
# Zangief, Akuma or Juggernaut also gives Rogue that character's move (Shoryuken, Cannon
# Drill, Berserker Barrage, Spinning Pile Driver, Shun Goku Satsu, Earthquake Punch)
# until the power ends. The moves and their checks are in her code; these edits let the
# checks see whom she stole from.
# See tools/rogue_steal_moves.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        L.append(f'file /{name}    # Rogue, code copy {"ABCDEF"[k]}')
        at, old, new, note = WRITE_BACK
        assert d[at:at + 2] == bytes.fromhex(old), (name, hex(at))
        L.append(f'{at:08X}  {old} -> {new}   # {note}')
        for at, old, lit, off, what in TIMERS:
            assert d[at:at + 10] == bytes.fromhex(old), (name, hex(at))
            assert struct.unpack_from('<H', d, lit)[0] == off, (name, hex(lit))
            assert struct.unpack_from('<H', d, LOSE)[0] == 0x912F, (name, 'lose')
            b, note = timer_end(at, lit, what)
            L.append(f'{at:08X}  {old} -> {b.hex(" ")}   # {note}')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} (no new code)')


if __name__ == '__main__':
    main()
