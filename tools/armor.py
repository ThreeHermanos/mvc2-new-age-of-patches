"""Armor (Marvelous Mayhem): writes patches/armor.patch.

  python tools/armor.py [OUT]       (OUT defaults to the patch above)

With no OUT it also writes patches/armor/<character>.patch and the armor block of
patches/features.txt (tools/char_table.py): armor.core is the code (the armor
patch), armor.<character> gives one character armour (armor = all of them), and
armor_type.<character>=super|hyper|heavy (tools/armor_type.py) picks its type,
Super Armor when left out.

The game has three armours, and each type here is one of them:

 - Super Armor, Juggernaut's, Hulk's and Sentinel's: on the ground, while the
   character acts freely, a hit doesn't stagger them (they shake, take the
   damage and a little push back) until the hits taken add up to the armour's
   limit; the hit that reaches it gets through as usual, and so does the rest of
   that combo. 50 frames without a hit clear the count. In the air, in hitstun,
   knocked down, dizzy or thrown there is no armour. They can block.
 - Hyper Armor, Colossus's during his Super Armor hyper combo: no hit staggers
   the character, anywhere (on the ground, in the air, in the middle of a move).
   They take the damage and can still block.
 - Heavy Armor, Mecha Zangief's: the same as Hyper Armor, but the character can't
   block at all.

Every type works for the point character only, not a partner called in as an
assist; they can all still be knocked out and thrown (a throw is not a hit).

How it works (1ST_READ.BIN; names are the NAOMI decompilation's, the code is
pieces the build places in free space, tools/caves.py):

 - The game's three armours (pl_dmg.c pl_damage). The timed one, Super Armor:
   while armor_timer_flag (char +0x3F2) is set, a hit on a grounded character
   outside hitstun (routine_1, +0x05, 0) adds its weight (the hit record's jug)
   to armor_cnt (+0x280) and is absorbed (armor_back_set, then the hit mark)
   until the count reaches armor_max (+0x27F; armor_tbl gives each character 60,
   within armor_time, 50 frames of the last hit); then the count is cleared and
   the hit lands. Hulk, Juggernaut and Sentinel set armor_timer (+0x3E4) to 2
   every frame, so theirs never runs out. And armor_flag (+0x202): any nonzero
   value absorbs any hit, wherever the character is. Colossus's hyper sets
   ARMOR_ON (0x01) for 600 frames; Mecha Zangief is ARMOR_HEAVY (0x80), which also
   stops every guard (pl_act.c pl_guard_req_ck, pl_air_guard_req_ck,
   pl_guard_req_now_ck, pl_guard_ok, and pl_damage's own guard check) and gives
   him his stance, walk, sounds and landing quake. The frame routine
   (pl_move_fight, 0x8C047758) shakes an armoured character that was hit
   (armor_move) while armor_timer_flag or armor_flag is set.
 - The Dreamcast build's network rule armor_all (the game struct
   *(0x8C26823C) +0xB3) gives everyone the timed armour: each frame,
   pl_move_fight sets armor_timer_flag when it is on and armor_flag is clear
   (0x8C047B54: mov.l 0x8C26823C,r2; mov.w 0xB3,r0; mov.l @r2,r3;
   mov.b @(r0,r3),r1; tst r1,r1; ...). The literal 0x8C047C2C (only that
   instruction loads it) points at `armor.rule` instead, and the next three
   instructions become jsr @r2; mov r14,r4; nop: `armor.rule` returns in r1 the
   rule, or for the point character (team_no, +0x411, 0) its byte in armor.on
   (by character id, +0x01). So a character with armour gets the timed armour
   every frame, as the rule gives it, shake and all. For Heavy Armor (its byte in
   armor.kind is 2) it also sets guard_ng_timer (+0x1F0) to 2: the frame routine
   counts it down and every guard check refuses while it is set, and nothing in
   the game sets it, so no guard can start.
 - Hyper and Heavy: pl_damage (0x8C055EDC, r4 the one hit, r5 the attacker;
   Custom Combo's hit capture calls it too, through the hit loop's literal)
   starts with six instructions (pushes r14, r13, r12, r11; r14 = r4; r12 = 0)
   that become mov.l @(4,pc),r0; jmp @r0; nop; nop and the address of
   `armor.damage`, which does them for pl_damage (`armor.body`, then on at
   0x8C055EE8). For a point character with armour whose byte in armor.kind is 1
   or 2, `armor.damage` sets bit 0x40 of armor_flag (a bit the game never uses)
   for the length of the call, so the hit takes pl_damage's armor_flag path and
   is absorbed. Only during the call: Zangief's palette and Mecha form, SonSon's
   and Servbot's, which read armor_flag, never see it, and nobody takes Mecha
   Zangief's stance or walk.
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
OURS = 0x40                    # the armor_flag bit Hyper and Heavy Armor set during a hit
GUARD_NG = 0x1F0               # char +0x1F0: guard_ng_timer, no guard while set
# armor.kind: a byte per character id (tools/armor_type.py writes it)
SUPER, HYPER, HEAVY = 0, 1, 2
KINDS = {'super': SUPER, 'hyper': HYPER, 'heavy': HEAVY}


def code_rule():
    """r4 = character -> r1 != 0: give it the timed armour this frame. Heavy Armor
    also gets guard_ng_timer = 2: no guard can start."""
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
    a.movl(2, 'ON')            # mov.l ON,r2
    a.w(0x012C)                # mov.b @(r0,r2),r1     armour?
    a.w(0x2118)                # tst r1,r1
    a.bt('ret')                # none
    a.movl(2, 'KIND')          # mov.l KIND,r2
    a.w(0x002C)                # mov.b @(r0,r2),r0     its type
    a.w(0x8800 | HEAVY)        # cmp/eq #2,r0
    a.bf('ret')                # Super or Hyper
    a.movw(0, 'K1F0')          # mov.w 0x1F0,r0
    a.w(0xE202)                # mov #2,r2
    a.w(0x0424)                # mov.b r2,@(r0,r4)     guard_ng_timer = 2
    a.label('ret')
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('KB3', ARMOR_ALL)
    a.word('K411', TEAM_NO)
    a.word('K1F0', GUARD_NG)
    a.long('GS', GS)
    a.long('ON', Sym('armor.on'))
    a.long('KIND', Sym('armor.kind'))
    return a.build(), a.relocs


def code_damage():
    """pl_damage(r4 the one hit, r5 the attacker), with bit 0x40 of armor_flag set
    for the call when r4 is a point character with Hyper or Heavy Armor."""
    a = Asm(0x8C000000)
    a.movw(0, 'K411')          # mov.w 0x411,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0     team_no
    a.w(0x2008)                # tst r0,r0
    a.bf('plain')              # a partner
    a.w(0x8441)                # mov.b @(1,r4),r0      character id
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'ON')            # mov.l ON,r1
    a.w(0x011C)                # mov.b @(r0,r1),r1
    a.w(0x2118)                # tst r1,r1
    a.bt('plain')              # no armour
    a.movl(1, 'KIND')          # mov.l KIND,r1
    a.w(0x001C)                # mov.b @(r0,r1),r0     its type
    a.w(0x2008)                # tst r0,r0
    a.bt('plain')              # Super Armor: the game's timed armour does it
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
    a.movl(0, 'ON_')           # mov.l ON_,r0
    a.w(0x402B)                # jmp @r0
    a.w(0x0009)                #  nop
    a.word('K411', TEAM_NO)
    a.word('K202', ARMOR_FLAG)
    a.long('ON_', DAMAGE_ON)
    a.long('ON', Sym('armor.on'))
    a.long('KIND', Sym('armor.kind'))
    return a.build(), a.relocs


HEADER = '''# Armor (Marvelous Mayhem). Generated by tools/armor.py; edit that, not this file.
#
# The shared code; armor.<character> gives a character armour (its byte in
# armor.on) and armor_type.<character> picks the type (its byte in armor.kind).
# Super Armor: on the ground, hits don't stagger the point character until they
# add up to the armour's limit (the game's own timed armour, which its network
# rule "armor_all" gives everyone). Hyper Armor: no hit staggers the point
# character, anywhere (the game's armor_flag, set only while the hit is taken).
# Heavy Armor: Hyper Armor, and no guard can start. See tools/armor.py for how it
# works.'''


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
                        'pl_damage: jump to armor.damage (Hyper and Heavy Armor), which does these and goes on'),
        '', '# The code and the tables: pieces the build places in free space (tools/caves.py).']
    L += caves.piece_lines('armor.rule', r, rr, note='the timed armour this frame (the rule, or armour), Heavy Armor\'s guard lock')
    L += caves.piece_lines('armor.damage', g, rg, note='pl_damage, with armor_flag bit 0x40 during it for Hyper and Heavy Armor')
    L += caves.piece_lines('armor.on', bytes(char_table.SIZE), note='a byte per character id: 1 = armour')
    L += caves.piece_lines('armor.kind', bytes(char_table.SIZE), note='a byte per character id: 0 Super, 1 Hyper, 2 Heavy Armor')
    out.write_text('\n'.join(L) + '\n')
    if len(sys.argv) > 1:
        return
    char_table.char_patches('armor', 'armor.on', 'Armor', 'armor')
    char_table.write_features('armor', 'armor', 'armor', extra=[
        'armor_type: @armor_type +armor.core   # armor_type.<character>=super|hyper|heavy (tools/armor_type.py)'])
    print(f'wrote {out.name} ({len(r) + len(g)} bytes of code) and {len(char_table.IDS)} character patches')


if __name__ == '__main__':
    main()
