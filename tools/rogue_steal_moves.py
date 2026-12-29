"""Rogue's borrowed moves (Marvelous Mayhem): writes patches/rogue_steal_moves.patch.

  python tools/rogue_steal_moves.py [OUT]       (OUT defaults to the patch above)

When Rogue steals from a point character with Power Drain or Goodnight Sugah, she
also gets that character's move, and keeps it until she steals from somebody else:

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
   sugah_rise set it to em's id and call power_set( pl, em ), which gives the power
   and then sets power_type to her own id. Every borrowed-move check (leap_ck,
   screw_ck, shungoku_ck, nml_atck's forward + HP, pl0a_sp_unison) reads power_type,
   so in the original game none of them ever matches. KEEP takes that store out.
 - A timed power ends in pl0a_main: lose sets power_type to her own id and calls
   power_set( pl, pl ), which looks her id up in power_no and gets 0, no power. LOSE
   takes that store out too, so the end of a power leaves power_type alone.
 - power_set reads power_type twice, to look up the power and to pick a character's
   special case. With the id kept, the call from lose would give the power again.
   LOOKUP and SPECIAL read em's own id (+0x01) in its place. In a steal the two are
   the same id; from lose, em is Rogue herself, which gives no power, as in the
   original game.
 - pl0a_tlocal_init clears her own work (tlocal, +0x2A4 to +0x323) when she tags in,
   at her win pose and when Anakaris curses her. TAG starts it 8 bytes further on, so
   power_type stays, and with it the 4 bytes before it, which her code never reads.
   A match starts with tlocal_clear in the main program, which clears all of it.

The power itself is as in the original game: its stat change, its length, its special
cases, and its end when she tags out. A steal from anyone else gives their power and
no move, and takes the last move away, a steal from another Rogue too. Her Power Drain
as an assist never calls power_set, so it changes nothing.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
OUT = ROOT / 'patches' / 'rogue_steal_moves.patch'

CODE_FILES = [f'S_PL0A{s}.BIN' for s in 'ABCDEF']   # her code, one copy per slot

# (file offset, original, new, note) in every copy
EDITS = (
    (0x05AC, '02 21', '09 00',
     'LOSE: pl0a_main, a power runs out: mov.l r0,@r1 (power_type = her own id) -> nop'),
    (0x45D8, '43 90 ee 02', '51 84 0c 62',
     'LOOKUP: power_set, no = power_no[power_type]: mov.w #0x2A8,r0 / mov.l @(r0,r14),r2 -> '
     'mov.b @(1,r5),r0 / extu.b r0,r2 (em\'s id)'),
    (0x4602, '2e 90 ee 00', '51 84 0c 60',
     'SPECIAL: power_set, switch( power_type ): mov.w #0x2A8,r0 / mov.l @(r0,r14),r0 -> '
     'mov.b @(1,r5),r0 / extu.b r0,r0 (em\'s id)'),
    (0x46D8, '02 21', '09 00',
     'KEEP: power_set, after the power is picked: mov.l r0,@r1 (power_type = her own id) -> nop'),
    (0x4928, '4d 96', '78 e6',
     'TAG: pl0a_tlocal_init, memset( tlocal, 0, 0x80 ): mov.w #0x80,r6 -> mov #0x78,r6'),
    (0x49CA, 'a4 02', 'ac 02',
     'TAG: its start: tlocal (+0x2A4) -> tlocal + 8 (+0x2AC), after power_type'),
)
# the code around the edits, which they rely on
CONTEXT = (
    (0x05A0, '2f 91 e3 65 e1 84 1a d3 ec 31 0c 60'),    # lose: r1 = &power_type, r0 = her id, r5 = pl
    (0x05AE, '0b 43 e3 64'),                            # jsr power_set, r4 = pl
    (0x45C2, '50 3e'),                                  # cmp/eq r5,r14: its result is still used at 0x45DE
    (0x45DC, '23 d0 05 8d 2c 0d'),                      # power_no, bt/s, r13 = power_no[r2]
    (0x4606, '0b 88'),                                  # the first case of the switch on r0
    (0x46CE, '32 91 e1 84 ec 31 31 9c 0c 60'),          # r1 = &power_type, r0 = her id
    (0x4914, '56 90 00 e4 43 65 32 d3'),                # tlocal_init: r5 = 0 (the fill), r3 = memset
    (0x4926, '50 94'),                                  # r4 = the word at 0x49CA
    (0x492A, 'ec 34 2b 43 f6 6e'),                      # r4 += pl, jump to memset
)
TLOCAL = 0x49CA                                         # pl0a_tlocal_init's own literal


def readers(d, at):
    """The mov.w @(disp,PC) instructions that load the word at `at`."""
    return [p for p in range(0, len(d) - 1, 2) if d[p + 1] >> 4 == 9 and p + 4 + d[p] * 2 == at]


HEADER = '''# Rogue's borrowed moves (Marvelous Mayhem). Generated by tools/rogue_steal_moves.py; edit that, not this file.
#
# A steal (Power Drain or Goodnight Sugah) from Ken, Cammy, Wolverine, Bone Wolverine,
# Zangief, Akuma or Juggernaut also gives Rogue that character's move (Shoryuken, Cannon
# Drill, Berserker Barrage, Spinning Pile Driver, Shun Goku Satsu, Earthquake Punch)
# until she steals from somebody else. The moves and their checks are in her code; these
# edits let the checks see whom she stole from.
# See tools/rogue_steal_moves.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    L = HEADER.splitlines() + ['']
    for k, name in enumerate(CODE_FILES):
        d = game_files.read(name)
        for at, b in CONTEXT:
            assert d[at:at + len(bytes.fromhex(b))] == bytes.fromhex(b), (name, hex(at))
        assert readers(d, TLOCAL) == [0x4926] and struct.unpack_from('<H', d, TLOCAL)[0] == 0x2A4, name
        L.append(f'file /{name}    # Rogue, code copy {"ABCDEF"[k]}')
        for at, old, new, note in EDITS:
            assert d[at:at + len(bytes.fromhex(old))] == bytes.fromhex(old), (name, hex(at))
            L.append(f'{at:08X}  {old} -> {new}   # {note}')
    out.write_text('\n'.join(L) + '\n')
    print(f'wrote {out.name} (no new code)')


if __name__ == '__main__':
    main()
