"""Custom Combo shadows' hits (Marvelous Mayhem): writes patches/custom_combo_hits.patch.

  python tools/custom_combo_hits.py [DIR]       (DIR defaults to patches/)

Part of Custom Combo (tools/custom_combo.py), after Street Fighter Alpha 3's:
SHADOWS shadows follow the character, DELAY frames one behind the other, and
repeat what it does, so while Custom Combo is on, each hit (or blocked hit) the
character lands on an opponent lands again DELAY, 2 * DELAY, ... frames later:
with 2 shadows one hit hits three times over time. SHADOWS and DELAY are read
while the game runs from the attacker's entry in the piece custom_combo.shadows
(2 bytes a character id; 2 and 8 unless the feature custom_combo_shadows sets
others for that character). This patch is the hits; the shadows
are drawn elsewhere (tools/custom_combo_draw.py) with the same settings.

How the game resolves a hit (1ST_READ.BIN):

 - The frame routine (0x8C03E056, and 0x8C03E902 in the other game loop) calls
   the collision step 0x8C045234 through the literals 0x8C03E0C4 / 0x8C03E960
   (nothing else refers to it), after the objects have run and registered
   (0x8C045748: clears +0x19F, adds the object to its side's list, 0x8C287AEC +
   side * 0x178, count 0x8C287DDC + side). The step: clashes (0x8C045B7C); then,
   unless the game is frozen (super flash: byte +6 of the game block that
   0x8C2896B0 points to), detection 0x8C04525A for each side and resolution
   0x8C045AE8; at the end 0x8C045718 copies the list counts to 0x8C287DDE.
 - Detection pairs an attacker of one side's list (+0x19E == 0: its attack has
   not hit yet; +0x19C attack flags) with a victim of the other's (+0x19F == 0:
   not hit this frame; +0x19D its hurt flags; the 4 x 4 table 0x8C13A29C
   [(attack & 6) / 2][(hurt & 6) / 2] must be 0, e.g. an attack that can't hit a
   knocked-down victim), then the boxes (0x8C045350: the attacker's frame boxes
   *(+0x1C0) words 0..1, the victim's hurt boxes words 2..5, ids into the box
   table +0x170). A hit (0x8C04548C) sets attacker +0x1A8 = its box, +0x1B0 =
   victim, +0x19E (spent); victim +0x1B4 = attacker, +0x19F = the region hit,
   +0x1AA = its box.
 - Resolution 0x8C045AE8, for each character with +0x19F set: attacker =
   +0x1B4; victim +0x1A2 = attacker +0x1A1 (its hit record index), +0x1B8 = the
   owner character (0x8C268340 + attacker +0x1A4 * 0x5A4: the attacker itself
   for a character, the thrower of a projectile), +0x1A6 = owner +0x1D2, +0x1A5 =
   victim +0x1D2; then the contact routine 0x8C055EDC (r4 victim, r5 attacker),
   called through the literal 0x8C045C04 (its only use).
 - 0x8C055EDC is the whole hit: victim +0x1BC = *(attacker +0x174) + index * 28
   (the hit record); hitstop on both (+0x1A0 = record +5); armor, the victim's
   own callbacks (+0x428 table), guard (0x8C0569DA / 0x8C056A02, then the block
   path 0x8C056B06); otherwise 0x8C05A0B8 (meter), the hit apply 0x8C056454
   (damage 0x8C05904A with the combo scaling 0x8C05671A into +0x420, the
   anti-infinite weight record +4 into +0x1E1), the reaction 0x8C056F2E, the
   combo counter (game block +0x80 + side * 2), KO, the reaction state (+5 = 3),
   and the hit spark and sound (0x8C0578C0 / 0x8C0579CC: from attacker +0x1A8
   and victim +0x1AA in the box table).

This patch:

 1. Capture: 0x8C045C04 -> `capture`, which goes on to 0x8C055EDC. When the
    attacker is a character hitting with its own body (victim +0x1B8 == attacker:
    not a projectile or other object), the victim is one of the 6 characters and
    the attacker's Custom Combo is on (custom_combo.state, below), it queues a
    replay per shadow, due k * DELAY frames later: victim, attacker, the record index
    (+0x1A2), the attack flags (+0x19C), the region (+0x19F), the attacker's box
    (+0x1A8) and the victim's (+0x1AA), and which shadow it is (k = 1 the nearest).
    ENTRY bytes each, QUEUE entries shared by both players; when it is full the
    replay is lost. A hit by an object with a shadow's mark (a projectile a shadow
    threw: tools/shadow_projectiles.py sets its byte +0x117 to k) goes to
    0x8C055EDC with custom_combo_hits.shadow = k, cleared after, so step 4 scales it.
 2. Tick: 0x8C03E0C4 and 0x8C03E960 -> `tick`: the collision step, then, unless
    the game is frozen, each replay counts down; when due, `check` decides and
    `fire` replays it. Not in a fight (byte 0 of the game block != 4, e.g. the
    round is over): all are dropped.
 3. Fire: the victim's fields as detection and resolution set them (+0x19F,
    +0x1AA, +0x1B4, +0x1A2, +0x1B8, +0x1A6, +0x1A5) and the attacker's box
    (+0x1A8), then 0x8C055EDC (the game's own contact routine, not through the
    hooked literal, so a replay is not captured again). Afterwards the
    attacker's hitstop (+0x1A0) and box (+0x1A8) are put back: the shadow's hit
    doesn't freeze the character (nor open Custom Combo's cancel window, which
    watches that hitstop). The attacker's +0x19E / +0x1B0 are not touched, so
    the character's current attack can still hit. While 0x8C055EDC runs, the
    byte custom_combo_hits.shadow holds the replay's k (0 the rest of the time).
 4. Damage: a shadow's hit does less than the character's. The hit apply
    0x8C056454 (dm_data_set) gets the damage from 0x8C05671A (dm_calc: the
    combo's scaling and the other rates), then calls 0x8C05904A (dm_red_set:
    r4 victim, r5 = &damage, a s16 on its stack) through the literal 0x8C056540,
    and only then takes the damage off the life (+0x420) and checks for a KO.
    That literal -> `damage`: the damage is scaled first (`scale`), so the red
    life, the life, the KO and the damage shown all have it. A guarded hit's chip
    (0x8C057774, guard_ef_set: dm_calc through the literal 0x8C0577D0, then / 8,
    at least 1) -> `chip`: dm_calc, then `scale`. Both literals have no other use.
    `damage` also calls custom_combo.tally (tools/custom_combo.py step 8: a
    repeated string of normals costs dizzy), which counts the hit's stun.
    `scale` (custom_combo_hits.shadow = k; 0 leaves it as it is, so the character's
    own hits and everything else are unchanged): k = 1 half, k = 2 a quarter
    (rounded down, at least 1), k >= 3 one point; a hit of 0 stays 0.

Rules at the due frame (`check`), as the game's detection would decide, the
boxes aside (the shadow's hit already connected):
 - dropped: the attacker is out of play (byte 0, e.g. tagged out) or its Custom
   Combo has ended (ENDS_WITH_COMBO; a hyper ends it); the victim is out of play,
   KO'd (+0x420 <= 0: no revives), in a throw (+5 == 1 or 2), has no hurt flags
   (+0x19D == 0) or no hurt box this frame (invulnerable), the table says the
   attack can't hit it now (the stored attack flags), or it isn't on its side's
   list of what can be hit this frame;
 - waits a frame: the victim was already hit this frame (+0x19F != 0, by a real
   hit or another replay: one hit a frame, as the game), up to LATE frames.
 - otherwise the game decides the rest: hit or block (the victim's guard now),
   damage with the combo's scaling, the combo counter, hitstun or blockstun,
   pushback, the anti-infinite counter (shadow hits count, so the limit comes
   sooner), meter for both sides by the game's rules (0x8C05A0B8 and the hit
   apply, as for a real hit), the spark and the sound. The spark is placed from
   the character's position now, not the shadow's.

Depends on Custom Combo's state (tools/custom_combo.py): the piece
custom_combo.state, 8 bytes per character slot ((character >> 10) & 7), +0 the
u16 time left, not 0 while Custom Combo is on. Built only with it (features.txt:
the custom_combo feature).

Timing: due counts frames in which the collision step runs unfrozen, so a hit
landed on frame T comes back on T + delay; super flashes don't count.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from magic_rom_gen import Asm  # noqa: E402
import caves  # noqa: E402
from caves import Sym  # noqa: E402
from custom_combo import MAX_SHADOWS, MAX_DELAY  # noqa: E402
from shadow_projectiles import MARK  # noqa: E402

import game_files  # noqa: E402
ROOT = game_files.ROOT   # the repository, or the release's folder (tools/game_files.py)
LOAD = 0x8C010000
OUT = ROOT / 'patches'

# How many shadows and how far apart: read while the game runs from the attacker's
# entry in custom_combo.shadows (tools/custom_combo.py), as the drawing does.
ENDS_WITH_COMBO = True         # pending replays are dropped when Custom Combo ends (the shadows go)
LATE = 8                       # frames a due replay may wait for a victim already hit this frame
QUEUE = 48                     # pending replays, both players together
ENTRY = 20                     # bytes a replay (see code_capture)
SHIFTS = (1, 2)                # shadow k's damage is >> SHIFTS[k - 1] (half, a quarter);
ONE_FROM = len(SHIFTS) + 1     # from this shadow on, 1 point a hit

COLL = 0x8C045234              # collision step: clashes, detection, resolution
COLL_LITS = (0x8C03E0C4, 0x8C03E960)   # the two frame routines call it through these
CONTACT = 0x8C055EDC           # contact routine (r4 victim, r5 attacker)
CONTACT_LIT = 0x8C045C04       # the resolution loop calls it through this
DM_RED = 0x8C05904A            # dm_red_set (r4 victim, r5 &damage): the hit apply calls it ...
DM_RED_LIT = 0x8C056540        # ... through this, after the damage is worked out, before the life
DM_CALC = 0x8C05671A           # dm_calc: a hit's damage after the rates
DM_CALC_LIT = 0x8C0577D0       # the guard's chip calls it through this
GAMEP = 0x8C2896B0             # -> game block: +0 mode (4 = fighting), +6 frozen
CHARS, STRIDE = 0x8C268340, 0x5A4
COUNTS = 0x8C287DDE            # this frame's list counts, a byte per side (after the step)
LISTS, LIST_STRIDE = 0x8C287AEC, 0x178
TABLE = 0x8C13A29C             # can this attack hit this hurt state: [attack][hurt], 0 = yes


def bra(a, l):
    a.f(lambda pc, L: 0xA000 | (((L[l] - pc - 4) // 2) & 0xFFF))


def slot(a, n, m):
    """Rn = ((Rm >> 10) & 7) * 8: the Custom Combo state offset of character Rm. Uses r0."""
    a.w(0x6003 | n << 8 | m << 4)  # mov Rm,Rn
    a.w(0x4019 | n << 8)           # shlr8 Rn
    a.w(0x4009 | n << 8)           # shlr2 Rn
    a.w(0xE007)                    # mov #7,r0
    a.w(0x2009 | n << 8)           # and r0,Rn
    a.w(0x4008 | n << 8)           # shll2 Rn
    a.w(0x4000 | n << 8)           # shll Rn


def code_capture():
    """Entry from the resolution loop instead of 0x8C055EDC (r4 victim, r5 attacker):
    queue the shadows' replays, then on to 0x8C055EDC. Uses r0-r3, r6, r7, r8 (kept)
    (0x8C055EDC takes only r4 and r5)."""
    a = Asm(0x8C000000)
    a.w(0x2F86)                # mov.l r8,@-r15
    a.movw(0, 'K1B8')          # mov.w 0x1B8,r0
    a.w(0x014E)                # mov.l @(r0,r4),r1     owner
    a.w(0x3510)                # cmp/eq r1,r5
    a.bf('proj')               # a projectile or other object's hit
    a.movl(1, 'CHARS')         # mov.l CHARS,r1
    a.w(0x6243)                # mov r4,r2
    a.w(0x3218)                # sub r1,r2
    a.movw(1, 'KSPAN')         # mov.w 6 * 0x5A4,r1
    a.w(0x3212)                # cmp/hs r1,r2
    a.bt('go')                 # the victim isn't a character
    slot(a, 1, 5)              # r1 = the attacker's state offset
    a.movl(0, 'STATE')         # mov.l STATE,r0
    a.w(0x001D)                # mov.w @(r0,r1),r0     time left
    a.w(0x2008)                # tst r0,r0
    a.bt('go')                 # Custom Combo is off
    a.w(0x8451)                # mov.b @(1,r5),r0      the attacker's character id
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x300C)                # add r0,r0             2 bytes a character
    a.movl(1, 'SHAD')          # mov.l SHAD,r1
    a.w(0x310C)                # add r0,r1             its shadows, frames between
    a.w(0x8411)                # mov.b @(1,r1),r0      setting: frames between shadows
    a.w(0x670C)                # extu.b r0,r7
    a.w(0x8410)                # mov.b @(0,r1),r0      setting: shadows
    a.w(0x600C)                # extu.b r0,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('go')                 # none
    a.w(0x207E)                # mulu.w r7,r0
    a.w(0x011A)                # sts macl,r1           the last shadow's delay
    a.w(0x6673)                # mov r7,r6             the first's
    a.w(0xE801)                # mov #1,r8             shadow k = 1
    a.movl(2, 'QUEUE')         # mov.l QUEUE,r2
    a.movl(3, 'QEND')          # mov.l QEND,r3
    a.label('loop')
    a.w(0x6022)                # mov.l @r2,r0
    a.w(0x2008)                # tst r0,r0
    a.bf('next')               # in use
    a.w(0x2242)                # mov.l r4,@r2          victim
    a.w(0x1251)                # mov.l r5,@(4,r2)      attacker
    a.w(0x6063)                # mov r6,r0
    a.w(0x8028)                # mov.b r0,@(8,r2)      frames to go
    a.movw(0, 'K1A2')          # mov.w 0x1A2,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0
    a.w(0x8029)                # mov.b r0,@(9,r2)      hit record index
    a.movw(0, 'K19C')          # mov.w 0x19C,r0
    a.w(0x005C)                # mov.b @(r0,r5),r0
    a.w(0x802A)                # mov.b r0,@(10,r2)     attack flags
    a.movw(0, 'K19F')          # mov.w 0x19F,r0
    a.w(0x004C)                # mov.b @(r0,r4),r0
    a.w(0x802B)                # mov.b r0,@(11,r2)     region hit
    a.movw(0, 'K1A8')          # mov.w 0x1A8,r0
    a.w(0x005D)                # mov.w @(r0,r5),r0
    a.w(0x8126)                # mov.w r0,@(12,r2)     attacker's box
    a.movw(0, 'K1AA')          # mov.w 0x1AA,r0
    a.w(0x004D)                # mov.w @(r0,r4),r0
    a.w(0x8127)                # mov.w r0,@(14,r2)     victim's box
    a.w(0x6083)                # mov r8,r0
    a.w(0x8128)                # mov.w r0,@(16,r2)     which shadow (damage)
    a.w(0x3160)                # cmp/eq r6,r1
    a.bt('go')                 # every shadow queued
    a.w(0x367C)                # add r7,r6             the next shadow's
    a.w(0x7801)                # add #1,r8
    a.label('next')
    a.w(0x7200 | ENTRY)        # add #ENTRY,r2
    a.w(0x3232)                # cmp/hs r3,r2
    a.bf('loop')
    a.label('go')
    a.w(0x68F6)                # mov.l @r15+,r8
    a.movl(0, 'CONTACT')       # mov.l CONTACT,r0
    a.w(0x402B)                # jmp @r0               the hit, as it was
    a.w(0x0009)                #  nop
    a.label('proj')
    a.movw(0, 'KMARK')         # mov.w MARK,r0
    a.w(0x005C)                # mov.b @(r0,r5),r0     the shadow that threw it (0: none)
    a.w(0x2008)                # tst r0,r0
    a.bt('go')                 # the character's own, or any other object
    a.movl(1, 'SHADOW')        # mov.l SHADOW,r1
    a.w(0x2100)                # mov.b r0,@r1          its damage (`damage`, `chip`)
    a.w(0x68F6)                # mov.l @r15+,r8
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(0, 'CONTACT')       # mov.l CONTACT,r0
    a.w(0x400B)                # jsr @r0               the hit
    a.w(0x0009)                #  nop
    a.movl(1, 'SHADOW')        # mov.l SHADOW,r1
    a.w(0xE000)                # mov #0,r0
    a.w(0x2100)                # mov.b r0,@r1
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('K1B8', 0x1B8)
    a.word('KSPAN', 6 * STRIDE)
    a.word('K1A2', 0x1A2)
    a.word('K19C', 0x19C)
    a.word('K19F', 0x19F)
    a.word('K1A8', 0x1A8)
    a.word('K1AA', 0x1AA)
    a.word('KMARK', MARK)
    a.long('CHARS', CHARS)
    a.long('STATE', Sym('custom_combo.state'))
    a.long('QUEUE', Sym('custom_combo_hits.queue'))
    a.long('QEND', Sym('custom_combo_hits.queue', QUEUE * ENTRY))
    a.long('SHAD', Sym('custom_combo.shadows'))
    a.long('CONTACT', CONTACT)
    a.long('SHADOW', Sym('custom_combo_hits.shadow'))
    return a.build(), a.relocs


def code_tick():
    """Entry from the frame routine instead of 0x8C045234: the collision step, then
    the replays that are due."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(0, 'COLL')          # mov.l COLL,r0
    a.w(0x400B)                # jsr @r0               the collision step
    a.w(0x0009)                #  nop
    a.movl(1, 'GAMEP')         # mov.l GAMEP,r1
    a.w(0x6112)                # mov.l @r1,r1          game block
    a.w(0x8416)                # mov.b @(6,r1),r0      frozen (super flash)
    a.w(0x2008)                # tst r0,r0
    a.bf('out')                # no time passes
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FD6)                # mov.l r13,@-r15
    a.w(0x2FC6)                # mov.l r12,@-r15
    a.w(0x6010)                # mov.b @r1,r0          mode
    a.w(0x6C0C)                # extu.b r0,r12
    a.movl(14, 'QUEUE')        # mov.l QUEUE,r14
    a.movl(13, 'QEND')         # mov.l QEND,r13
    a.label('loop')
    a.w(0x60E2)                # mov.l @r14,r0         victim
    a.w(0x2008)                # tst r0,r0
    a.bt('next')               # free
    a.w(0x60C3)                # mov r12,r0
    a.w(0x8804)                # cmp/eq #4,r0
    a.bf('drop')               # not fighting: round over
    a.w(0x84E8)                # mov.b @(8,r14),r0     frames to go
    a.w(0x4015)                # cmp/pl r0
    a.bf('due')
    a.w(0x70FF)                # add #-1,r0
    bra(a, 'next')
    a.w(0x80E8)                #  mov.b r0,@(8,r14)
    a.label('due')
    a.w(0xE100 | (-LATE & 0xFF))   # mov #-LATE,r1
    a.w(0x3013)                # cmp/ge r1,r0
    a.bf('drop')               # waited too long
    a.w(0x70FF)                # add #-1,r0
    a.w(0x80E8)                # mov.b r0,@(8,r14)     (counts the wait)
    a.movl(0, 'CHECK')         # mov.l CHECK,r0
    a.w(0x400B)                # jsr @r0               0 drop, 1 wait, 2 fire
    a.w(0x64E3)                #  mov r14,r4
    a.w(0x8801)                # cmp/eq #1,r0
    a.bt('next')
    a.w(0x8802)                # cmp/eq #2,r0
    a.bf('drop')
    a.movl(0, 'FIRE')          # mov.l FIRE,r0
    a.w(0x400B)                # jsr @r0               the shadow's hit
    a.w(0x64E3)                #  mov r14,r4
    a.label('drop')
    a.w(0xE000)                # mov #0,r0
    a.w(0x2E02)                # mov.l r0,@r14         free
    a.label('next')
    a.w(0x7E00 | ENTRY)        # add #ENTRY,r14
    a.w(0x3ED2)                # cmp/hs r13,r14
    a.bf('loop')
    a.w(0x6CF6)                # mov.l @r15+,r12
    a.w(0x6DF6)                # mov.l @r15+,r13
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.label('out')
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.long('COLL', COLL)
    a.long('GAMEP', GAMEP)
    a.long('QUEUE', Sym('custom_combo_hits.queue'))
    a.long('QEND', Sym('custom_combo_hits.queue', QUEUE * ENTRY))
    a.long('CHECK', Sym('custom_combo_hits.check'))
    a.long('FIRE', Sym('custom_combo_hits.fire'))
    return a.build(), a.relocs


def code_check():
    """r4 = a due replay -> r0: 0 drop it, 1 wait (victim hit this frame), 2 fire.
    A leaf: uses r0-r6."""
    a = Asm(0x8C000000)
    a.w(0x5541)                # mov.l @(4,r4),r5      attacker
    a.w(0x6642)                # mov.l @r4,r6          victim
    a.w(0x6050)                # mov.b @r5,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('no')                 # attacker out of play (tagged out)
    if ENDS_WITH_COMBO:
        slot(a, 1, 5)          # r1 = its Custom Combo state
        a.movl(0, 'STATE')     # mov.l STATE,r0
        a.w(0x001D)            # mov.w @(r0,r1),r0     time left
        a.w(0x2008)            # tst r0,r0
        a.bt('no')             # Custom Combo over: the shadows are gone
    a.w(0x6060)                # mov.b @r6,r0
    a.w(0x2008)                # tst r0,r0
    a.bt('no')                 # victim out of play
    a.movw(0, 'K420')          # mov.w 0x420,r0
    a.w(0x006D)                # mov.w @(r0,r6),r0     vitality
    a.w(0x4015)                # cmp/pl r0
    a.bf('no')                 # KO'd
    a.w(0x8465)                # mov.b @(5,r6),r0      state
    a.w(0x8801)                # cmp/eq #1,r0
    a.bt('no')                 # throwing
    a.w(0x8802)                # cmp/eq #2,r0
    a.bt('no')                 # being thrown
    a.movw(0, 'K19D')          # mov.w 0x19D,r0
    a.w(0x016C)                # mov.b @(r0,r6),r1     hurt flags
    a.w(0x2118)                # tst r1,r1
    a.bt('no')
    a.w(0x844A)                # mov.b @(10,r4),r0     attack flags
    a.w(0xC906)                # and #6,r0
    a.w(0x4000)                # shll r0               (attack & 6) / 2 * 4
    a.w(0x6203)                # mov r0,r2
    a.w(0x6013)                # mov r1,r0
    a.w(0xC906)                # and #6,r0
    a.w(0x4001)                # shlr r0
    a.w(0x320C)                # add r0,r2
    a.movl(0, 'TABLE')         # mov.l TABLE,r0
    a.w(0x002C)                # mov.b @(r0,r2),r0
    a.w(0x2008)                # tst r0,r0
    a.bf('no')                 # this attack can't hit that state (e.g. knocked down)
    a.movw(0, 'K1C0')          # mov.w 0x1C0,r0
    a.w(0x016E)                # mov.l @(r0,r6),r1     this frame's boxes
    a.w(0x8512)                # mov.w @(4,r1),r0      hurt boxes 1-4
    a.w(0x6203)                # mov r0,r2
    a.w(0x8513)                # mov.w @(6,r1),r0
    a.w(0x220B)                # or r0,r2
    a.w(0x8514)                # mov.w @(8,r1),r0
    a.w(0x220B)                # or r0,r2
    a.w(0x8515)                # mov.w @(10,r1),r0
    a.w(0x220B)                # or r0,r2
    a.movw(0, 'K1FFF')         # mov.w 0x1FFF,r0
    a.w(0x2208)                # tst r0,r2
    a.bt('no')                 # no hurt box: invulnerable
    a.w(0x8462)                # mov.b @(2,r6),r0      side
    a.w(0x600C)                # extu.b r0,r0
    a.movl(1, 'COUNTS')        # mov.l COUNTS,r1
    a.w(0x021C)                # mov.b @(r0,r1),r2     what can be hit on that side
    a.w(0x622C)                # extu.b r2,r2
    a.movw(1, 'KLIST')         # mov.w 0x178,r1
    a.w(0x201E)                # mulu.w r1,r0
    a.w(0x011A)                # sts macl,r1
    a.movl(0, 'LISTS')         # mov.l LISTS,r0
    a.w(0x310C)                # add r0,r1
    a.label('find')
    a.w(0x2228)                # tst r2,r2
    a.bt('no')                 # not on the list this frame
    a.w(0x72FF)                # add #-1,r2
    a.w(0x6016)                # mov.l @r1+,r0
    a.w(0x3060)                # cmp/eq r6,r0
    a.bf('find')
    a.movw(0, 'K19F')          # mov.w 0x19F,r0
    a.w(0x006C)                # mov.b @(r0,r6),r0     hit this frame already
    a.w(0x2008)                # tst r0,r0
    a.bf('wait')
    a.w(0x000B)                # rts
    a.w(0xE002)                #  mov #2,r0            fire
    a.label('wait')
    a.w(0x000B)                # rts
    a.w(0xE001)                #  mov #1,r0
    a.label('no')
    a.w(0x000B)                # rts
    a.w(0xE000)                #  mov #0,r0
    a.word('K420', 0x420)
    a.word('K19D', 0x19D)
    a.word('K1C0', 0x1C0)
    a.word('K1FFF', 0x1FFF)
    a.word('KLIST', LIST_STRIDE)
    a.word('K19F', 0x19F)
    if ENDS_WITH_COMBO:
        a.long('STATE', Sym('custom_combo.state'))
    a.long('TABLE', TABLE)
    a.long('COUNTS', COUNTS)
    a.long('LISTS', LISTS)
    return a.build(), a.relocs


def code_fire():
    """r4 = a due replay that passed the check: the game's contact routine again."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.w(0x2FE6)                # mov.l r14,@-r15
    a.w(0x2FB6)                # mov.l r11,@-r15
    a.w(0x2F96)                # mov.l r9,@-r15
    a.w(0x2F86)                # mov.l r8,@-r15
    a.w(0x6E43)                # mov r4,r14            the replay
    a.w(0x5BE1)                # mov.l @(4,r14),r11    attacker
    a.w(0x64E2)                # mov.l @r14,r4         victim
    a.w(0x84EB)                # mov.b @(11,r14),r0
    a.w(0x6203)                # mov r0,r2
    a.movw(0, 'K19F')          # mov.w 0x19F,r0
    a.w(0x0424)                # mov.b r2,@(r0,r4)     region hit
    a.w(0x85E7)                # mov.w @(14,r14),r0
    a.w(0x6203)                # mov r0,r2
    a.movw(0, 'K1AA')          # mov.w 0x1AA,r0
    a.w(0x0425)                # mov.w r2,@(r0,r4)     victim's box
    a.w(0x84E9)                # mov.b @(9,r14),r0
    a.w(0x6203)                # mov r0,r2
    a.movw(0, 'K1A2')          # mov.w 0x1A2,r0
    a.w(0x0424)                # mov.b r2,@(r0,r4)     hit record index
    a.movw(0, 'K1D2')          # mov.w 0x1D2,r0
    a.w(0x024C)                # mov.b @(r0,r4),r2
    a.w(0x03BC)                # mov.b @(r0,r11),r3
    a.movw(0, 'K1A5')          # mov.w 0x1A5,r0
    a.w(0x0424)                # mov.b r2,@(r0,r4)     +0x1A5 = victim +0x1D2
    a.w(0x7001)                # add #1,r0
    a.w(0x0434)                # mov.b r3,@(r0,r4)     +0x1A6 = attacker +0x1D2
    a.movw(0, 'K1B4')          # mov.w 0x1B4,r0
    a.w(0x04B6)                # mov.l r11,@(r0,r4)    hit by
    a.w(0x7004)                # add #4,r0
    a.w(0x04B6)                # mov.l r11,@(r0,r4)    owner
    a.movw(0, 'K1A0')          # mov.w 0x1A0,r0
    a.w(0x08BC)                # mov.b @(r0,r11),r8    the character's hitstop
    a.w(0x7008)                # add #8,r0
    a.w(0x09BD)                # mov.w @(r0,r11),r9    and box, kept
    a.w(0x85E6)                # mov.w @(12,r14),r0
    a.w(0x6203)                # mov r0,r2
    a.movw(0, 'K1A8')          # mov.w 0x1A8,r0
    a.w(0x0B25)                # mov.w r2,@(r0,r11)    the box that hit (for the spark)
    a.w(0x85E8)                # mov.w @(16,r14),r0    which shadow
    a.movl(1, 'SHADOW')        # mov.l SHADOW,r1
    a.w(0x2100)                # mov.b r0,@r1          its damage (`damage`, `chip`)
    a.movl(0, 'CONTACT')       # mov.l CONTACT,r0
    a.w(0x400B)                # jsr @r0               the hit (or block), as the game does it
    a.w(0x65B3)                #  mov r11,r5
    a.movl(1, 'SHADOW')        # mov.l SHADOW,r1
    a.w(0xE000)                # mov #0,r0
    a.w(0x2100)                # mov.b r0,@r1          the character's own hits: as they are
    a.movw(0, 'K1A0')          # mov.w 0x1A0,r0
    a.w(0x0B84)                # mov.b r8,@(r0,r11)    the character doesn't freeze
    a.w(0x7008)                # add #8,r0
    a.w(0x0B95)                # mov.w r9,@(r0,r11)
    a.w(0x68F6)                # mov.l @r15+,r8
    a.w(0x69F6)                # mov.l @r15+,r9
    a.w(0x6BF6)                # mov.l @r15+,r11
    a.w(0x6EF6)                # mov.l @r15+,r14
    a.w(0x4F26)                # lds.l @r15+,pr
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.word('K19F', 0x19F)
    a.word('K1AA', 0x1AA)
    a.word('K1A2', 0x1A2)
    a.word('K1D2', 0x1D2)
    a.word('K1A5', 0x1A5)
    a.word('K1B4', 0x1B4)
    a.word('K1A0', 0x1A0)
    a.word('K1A8', 0x1A8)
    a.long('CONTACT', CONTACT)
    a.long('SHADOW', Sym('custom_combo_hits.shadow'))
    return a.build(), a.relocs


def code_scale():
    """r0 = damage -> r0 = what shadow k (custom_combo_hits.shadow) does of it; k = 0
    leaves it. A leaf: uses r1, r2."""
    a = Asm(0x8C000000)
    a.movl(1, 'SHADOW')        # mov.l SHADOW,r1
    a.w(0x6110)                # mov.b @r1,r1
    a.w(0x611C)                # extu.b r1,r1          k
    a.w(0x2118)                # tst r1,r1
    a.bt('done')               # not a shadow's hit
    a.w(0x4015)                # cmp/pl r0
    a.bf('done')               # no damage: none
    a.w(0xE200 | ONE_FROM)     # mov #ONE_FROM,r2
    a.w(0x3122)                # cmp/hs r2,r1
    a.bt('one')                # the third shadow on: 1
    a.w(0x611B)                # neg r1,r1
    a.w(0x401C)                # shad r1,r0            >> k: half, a quarter
    a.w(0x4015)                # cmp/pl r0
    a.bt('done')
    a.label('one')
    a.w(0xE001)                # mov #1,r0             at least 1
    a.label('done')
    a.w(0x000B)                # rts
    a.w(0x0009)                #  nop
    a.long('SHADOW', Sym('custom_combo_hits.shadow'))
    return a.build(), a.relocs


def code_damage():
    """Entry instead of dm_red_set (r4 victim, r5 = &damage): scale the damage, then
    dm_red_set, after which the hit apply takes it off the life."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(1, 'SCALE')         # mov.l SCALE,r1
    a.w(0x410B)                # jsr @r1
    a.w(0x6051)                #  mov.w @r5,r0         the damage
    a.w(0x2501)                # mov.w r0,@r5          scaled (a shadow's hit)
    a.movl(1, 'TALLY')         # mov.l TALLY,r1
    a.w(0x410B)                # jsr @r1               its stun joins Custom Combo's string (keeps r4, r5)
    a.w(0x0009)                #  nop
    a.w(0x4F26)                # lds.l @r15+,pr
    a.movl(0, 'DMRED')         # mov.l DM_RED,r0
    a.w(0x402B)                # jmp @r0               dm_red_set, as it was
    a.w(0x0009)                #  nop
    a.long('SCALE', Sym('custom_combo_hits.scale'))
    a.long('TALLY', Sym('custom_combo.tally'))
    a.long('DMRED', DM_RED)
    return a.build(), a.relocs


def code_chip():
    """Entry instead of dm_calc for a guarded hit's chip (r4-r7 its arguments):
    dm_calc, then the shadow's scaling of what it returns."""
    a = Asm(0x8C000000)
    a.w(0x4F22)                # sts.l pr,@-r15
    a.movl(0, 'CALC')          # mov.l DM_CALC,r0
    a.w(0x400B)                # jsr @r0               the damage, as it was
    a.w(0x0009)                #  nop
    a.w(0x4F26)                # lds.l @r15+,pr
    a.movl(1, 'SCALE')         # mov.l SCALE,r1
    a.w(0x412B)                # jmp @r1               scaled (a shadow's hit), back to the guard
    a.w(0x0009)                #  nop
    a.long('CALC', DM_CALC)
    a.long('SCALE', Sym('custom_combo_hits.scale'))
    return a.build(), a.relocs


HEADER = f"""# Custom Combo shadows' hits (Marvelous Mayhem). Generated by
# tools/custom_combo_hits.py; edit that, not this file.
#
# While Custom Combo is on, each hit or blocked hit the character lands with its
# own body comes back once per shadow, DELAY frames apart (custom_combo.shadows), through the
# game's own contact routine, if the victim can still be hit then. The first
# shadow's hits do half the damage, the second's a quarter, the rest 1 a hit; the
# same for the projectiles a shadow throws (marked by shadow_projectiles). Needs
# custom_combo.patch (its custom_combo.state). See tools/custom_combo_hits.py."""


def main():
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    d = game_files.read('1ST_READ.BIN')

    def lit(addr):
        return d[addr - LOAD:addr - LOAD + 4]

    for addr in COLL_LITS:
        assert struct.unpack('<I', lit(addr))[0] == COLL, hex(addr)
    assert struct.unpack('<I', lit(CONTACT_LIT))[0] == CONTACT
    assert struct.unpack('<I', lit(DM_RED_LIT))[0] == DM_RED
    assert struct.unpack('<I', lit(DM_CALC_LIT))[0] == DM_CALC
    assert MAX_SHADOWS * MAX_DELAY + LATE < 128     # frames to go, a signed byte
    assert d[TABLE - LOAD:TABLE - LOAD + 16] == bytes.fromhex('00010000000000010000000100010101')
    pieces = [('custom_combo_hits.capture', code_capture(), 'a hit by a character in Custom Combo: queue its replays'),
              ('custom_combo_hits.tick', code_tick(), 'collision step, then the replays that are due'),
              ('custom_combo_hits.check', code_check(), 'can the victim still be hit: drop, wait or fire'),
              ('custom_combo_hits.fire', code_fire(), "a replay through the game's contact routine"),
              ('custom_combo_hits.scale', code_scale(), "a shadow's damage: half, a quarter, then 1"),
              ('custom_combo_hits.damage', code_damage(), 'a hit: the damage scaled, then dm_red_set'),
              ('custom_combo_hits.chip', code_chip(), 'a guarded hit: dm_calc, then scaled')]
    L = HEADER.splitlines() + ['', 'file /1ST_READ.BIN']
    for addr in COLL_LITS:
        L.append(caves.edit_line(addr, lit(addr), '{custom_combo_hits.tick}',
                                 'collision step -> tick: it, then the due replays'))
    L.append(caves.edit_line(CONTACT_LIT, lit(CONTACT_LIT), '{custom_combo_hits.capture}',
                             'contact routine -> capture: queue replays, then it'))
    L.append(caves.edit_line(DM_RED_LIT, lit(DM_RED_LIT), '{custom_combo_hits.damage}',
                             "dm_red_set -> damage: a shadow's hit scaled, then it"))
    L.append(caves.edit_line(DM_CALC_LIT, lit(DM_CALC_LIT), '{custom_combo_hits.chip}',
                             "guard chip's dm_calc -> chip: it, then a shadow's scaled"))
    L += ['', '# The code and data: pieces the build places in free space (tools/caves.py).']
    for name, (code, relocs), note in pieces:
        L += caves.piece_lines(name, code, relocs, note=note)
    L += caves.piece_lines('custom_combo_hits.queue', bytes(QUEUE * ENTRY),
                           note=f'pending replays, {ENTRY} bytes each: victim, attacker, frames to go, record, '
                                'attack flags, region, boxes, which shadow')
    L += caves.piece_lines('custom_combo_hits.shadow', bytes(4),
                           note="the shadow whose hit is being made (0 = none): its damage scaling")
    out = outdir / 'custom_combo_hits.patch'
    out.write_text('\n'.join(L) + '\n')
    sizes = ', '.join(f'{n.split(".")[1]} {len(c)}' for n, (c, _), _ in pieces)
    print(f'wrote {out}: {sizes} bytes of code, queue {QUEUE * ENTRY}')


if __name__ == '__main__':
    main()
