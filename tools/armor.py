"""Super Armor and Hyper Armor (Marvelous Mayhem): writes patches/armor.patch.

  python tools/armor.py [OUT]       (OUT defaults to the patch above)

With no OUT it also writes patches/super_armor/<character>.patch and
patches/hyper_armor/<character>.patch, and the super_armor and hyper_armor blocks
of patches/features.txt (tools/char_table.py): super_armor.core is the code (the
armor patch), super_armor.<character> and hyper_armor.<character> turn each kind
on for one character (super_armor / hyper_armor = all of them). A build has one
kind or the other, never both: each Super Armor id needs super_armor.only (no
patches), which every Hyper Armor id conflicts with.

Super Armor is the armour Juggernaut, Hulk and Sentinel get from some of their
moves, all the time: on the ground, a hit doesn't stagger the character (they
shake, take the damage and a little push back) until the hits taken add up to
the armour's limit; the hit that reaches it gets through as usual, and so does
the rest of that combo. The count starts again once the character is free, or
after a pause in the hits. In the air, in hitstun or dizzy there is no armour.

Hyper Armor is Mecha Zangief's: no hit staggers the character, anywhere (on the
ground, in the air, in the middle of a move). They take the damage, so they can
still be knocked out, and can still block and be thrown.

Both are only for the point character, not a partner called in as an assist.

How it works (1ST_READ.BIN; names are the NAOMI decompilation's, the code is
pieces the build places in free space, tools/caves.py):

 - The game has two armours (pl_dmg.c pl_damage). The timed one: while
   armor_timer_flag (char +0x3F2) is set, a hit on a grounded character outside
   hitstun (routine_1, +0x05, 0) adds its weight (the hit record's jug) to
   armor_cnt (+0x280) and is absorbed (armor_back_set, then the hit mark) until
   the count reaches armor_max (+0x27F; armor_tbl gives each character 60, within
   armor_time, 50 frames of the last hit); then the count is cleared and the hit
   lands. The frame routine (pl_move_fight, 0x8C047758) shakes an armoured
   character that was hit (armor_move) while armor_timer_flag or armor_flag is
   set. And armor_flag (+0x202): any hit is absorbed, wherever the character is.
 - The Dreamcast build's network rule armor_all (the game struct
   *(0x8C26823C) +0xB3) gives everyone the timed armour: each frame,
   pl_move_fight sets armor_timer_flag when it is on and armor_flag is clear
   (0x8C047B54: mov.l 0x8C26823C,r2; mov.w 0xB3,r0; mov.l @r2,r3;
   mov.b @(r0,r3),r1; tst r1,r1; ...). The literal 0x8C047C2C (only that
   instruction loads it) points at `armor.rule` instead, and the next three
   instructions become jsr @r2; mov r14,r4; nop: `armor.rule` returns in r1 the
   rule, or for the point character (team_no, +0x411, 0) its bytes in
   armor.super and armor.hyper (by character id, +0x01). So a picked character
   gets the timed armour every frame, as the rule gives it, shake and all.
 - Hyper: pl_damage (0x8C055EDC, r4 the one hit, r5 the attacker; Custom
   Combo's hit capture calls it too, through the hit loop's literal) starts with
   six instructions (pushes r14, r13, r12, r11; r14 = r4; r12 = 0) that become
   mov.l @(4,pc),r0; jmp @r0; nop; nop and the address of `armor.damage`, which
   does them for pl_damage (`armor.body`, then on at 0x8C055EE8). For a point
   character whose byte in armor.hyper is set, `armor.damage` sets bit 0x40 of
   armor_flag (a bit the game never uses: ARMOR_ON is 0x01, ARMOR_HEAVY 0x80)
   for the length of the call, so the hit takes pl_damage's armour path (any
   nonzero armor_flag) and is absorbed. Only during the call: Zangief's palette
   and Mecha form, SonSon's and Servbot's, which read armor_flag, never see it.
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
OUT = ROOT / 'patches' / 'armor.patch'

GS = 0x8C26823C                # pointer to the game struct (Sys)
ARMOR_ALL = 0xB3               # Sys +0xB3: the network rule "everyone has the armour"
RULE_LIT = 0x8C047C2C          # frame routine: the literal of the rule's load (holds GS)
RULE_AT = 0x8C047B56           # mov.w 0xB3,r0; mov.l @r2,r3; mov.b @(r0,r3),r1
RULE_OLD = bytes.fromhex('5e90 2263 3c01')
RULE_NEW = '0b 42 e3 64 09 00'  # jsr @r2; mov r14,r4; nop
DAMAGE = 0x8C055EDC            # pl_damage (r4 the one hit, r5 the attacker)
DAMAGE_OLD = bytes.fromhex('e62f 436e d62f c62f 00ec b62f')   # its first six instructions
DAMAGE_ON = DAMAGE + len(DAMAGE_OLD)                         # where it goes on: mov #1,r11
TEAM_NO = 0x411                # char +0x411: 0 on point
ARMOR_FLAG = 0x202             # char +0x202
OURS = 0x40                    # the armor_flag bit Hyper Armor sets during a hit


def code_rule():
    """r4 = character -> r1 != 0: give it the timed armour this frame."""
    a = Asm(0x8C000000)
    a.movl(2, 'GS')            # mov.l GS,r2
    a.w(0x6222)                # mov.l @r2,r2          the game struct
    a.movw(0, 'KB3')           # mov.w 0xB3,r0
    a.w(0x012C)                # mov.b @(r0,r2),r1     the rule
    a.w(0x2118)                # tst r1,r1
    a.bf('ret')                # on: everyone
    a.movw(0, 'K411')          # mov.w 0x411,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0     team_no
    a.w(0x2008)                # tst r0,r0
    a.bf('ret')                # a partner: none (r1 = 0)
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.movl(2, 'SUPER')         # mov.l SUPER,r2
    a.w(0x012C)                # mov.b @(r0,r2),r1
    a.movl(2, 'HYPER')         # mov.l HYPER,r2
    a.w(0x022C)                # mov.b @(r0,r2),r2
    a.w(0x212B)                # or r2,r1
    a.label('ret')
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('KB3', ARMOR_ALL)
    a.word('K411', TEAM_NO)
    a.long('GS', GS)
    a.long('SUPER', Sym('armor.super'))
    a.long('HYPER', Sym('armor.hyper'))
    return a.build(), a.relocs


def code_damage():
    """pl_damage(r4 the one hit, r5 the attacker), with bit 0x40 of armor_flag set
    for the call when r4 is a point character with Hyper Armor."""
    a = Asm(0x8C000000)
    a.movw(0, 'K411')          # mov.w 0x411,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0     team_no
    a.w(0x2008)                # tst r0,r0
    a.bf('plain')              # a partner
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'HYPER')         # mov.l HYPER,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0
    a.w(0x2008)                # tst r0,r0
    a.bt('plain')              # no Hyper Armor
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.movw(0, 'K202')          # mov.w 0x202,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1    armor_flag
    a.w(0xE200 | OURS)         # mov #0x40,r2
    a.w(0x212B)                # or r2,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)
    a.bsr('body')              # bsr body              pl_damage (r4, r5 as given)
    a.w(0x0009)                #  nop
    a.movw(0, 'K202')          # mov.w 0x202,r0
    a.w(0x01EC)                # mov.b @(r0,r14),r1
    a.w(0xE200 | (~OURS & 0xFF))   # mov #~0x40,r2
    a.w(0x2129)                # and r2,r1
    a.w(0x0E14)                # mov.b r1,@(r0,r14)    our bit off again
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x6EF6)                #  mov.l @r15+,r14
    a.label('plain')
    a.label('body')            # pl_damage: its first six instructions, then the rest
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x6E43)                # mov r4,r14
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x2FC6)                # mov.l r12,@-r15
    a.w(0xEC00)                # mov #0,r12
    a.w(0x2FB6)                # mov.l r11,@-r15
    a.movl(0, 'ON')            # mov.l ON,r0
    a.w(0x402B)                # jmp @r0
    a.w(0x0009)                #  nop
    a.word('K411', TEAM_NO)
    a.word('K202', ARMOR_FLAG)
    a.long('ON', DAMAGE_ON)
    a.long('HYPER', Sym('armor.hyper'))
    return a.build(), a.relocs


HEADER = '''# Super Armor and Hyper Armor (Marvelous Mayhem). Generated by tools/armor.py; edit that, not this file.
#
# The shared code; super_armor.<character> and hyper_armor.<character> turn each
# kind on for a character (their bytes in armor.super and armor.hyper). Super
# Armor: on the ground, hits don't stagger the point character until they add up
# to the armour's limit (the game's own timed armour, which its network rule
# "armor_all" gives everyone). Hyper Armor: no hit staggers the point character,
# anywhere (the game's armor_flag, set only while the hit is taken). See
# tools/armor.py for how it works.'''


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')
    word = lambda a: d[a - LOAD:a - LOAD + 4]
    u32 = lambda a: struct.unpack('<I', word(a))[0]
    assert u32(RULE_LIT) == GS and struct.unpack_from('<H', d, RULE_AT - 2 - LOAD)[0] == 0xD235
    assert d[RULE_AT - LOAD:RULE_AT - LOAD + 6] == RULE_OLD
    assert struct.unpack_from('<H', d, RULE_AT + 6 - LOAD)[0] == 0x2118     # tst r1,r1 follows
    assert d[DAMAGE - LOAD:DAMAGE_ON - LOAD] == DAMAGE_OLD and DAMAGE % 4 == 0
    r, rr = code_rule()
    g, rg = code_damage()
    L = HEADER.splitlines() + [
        '', 'file ' + FILE,
        caves.edit_line(RULE_LIT, word(RULE_LIT), '{armor.rule}',
                        'frame routine: the armour rule\'s load -> armor.rule (the rule, or the character\'s armour)'),
        caves.edit_line(RULE_AT, RULE_OLD, RULE_NEW, 'jsr @r2; mov r14,r4; nop: r1 = armor.rule(character)'),
        caves.edit_line(DAMAGE, DAMAGE_OLD, '01 d0 2b 40 09 00 09 00 {armor.damage}',
                        'pl_damage: jump to armor.damage (Hyper Armor), which does these and goes on'),
        '', '# The code and the tables: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('armor.rule', r, rr, note='the timed armour this frame: the rule, or Super or Hyper Armor')
    L += caves.piece_lines('armor.damage', g, rg, note='pl_damage, with armor_flag bit 0x40 during it for Hyper Armor')
    L += caves.piece_lines('armor.super', bytes(char_table.SIZE), note='a byte per character id: 1 = Super Armor')
    L += caves.piece_lines('armor.hyper', bytes(char_table.SIZE), note='a byte per character id: 1 = Hyper Armor')
    out.write_text('\n'.join(L) + '\n')
    if len(sys.argv) > 1:
        return
    char_table.char_patches('super_armor', 'armor.super', 'Super Armor', 'armor')
    char_table.char_patches('hyper_armor', 'armor.hyper', 'Hyper Armor', 'armor')
    # One or the other: every Super Armor pick needs super_armor.only, which no Hyper
    # Armor id can be built with (the rows uncheck each other on the page).
    char_table.write_features('super_armor', 'armor', 'armor', more='+super_armor.only',
                              extra=['super_armor.only: +super_armor.core   # no patches: marks a Super Armor build'])
    char_table.write_features('hyper_armor', '+super_armor.core', 'armor', more='!super_armor.only',
                              top='!super_armor !super_armor.only')
    print(f'wrote {out.name} ({len(r) + len(g)} bytes of code) and {2 * len(char_table.IDS)} character patches')


if __name__ == '__main__':
    main()
