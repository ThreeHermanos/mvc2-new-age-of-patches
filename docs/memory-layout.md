# MvC2 (Dreamcast, USA) memory layout: sources and findings

What we know about where things are in 1ST_READ.BIN and in RAM, where each fact comes
from, and what is still open. The memory map (`docs/memory_map.html`, built from
`web/src/memory/`) draws all of it. This page is the written summary that goes with it.

## The short version

- **Our 1ST_READ.BIN is byte for byte the file the NAOMI→Dreamcast decompilation
  rebuilds** (gibletto/mvc2-naomi-dc; SHA-1 `b0c3604e3494b12f751793a74fc9b494ed67a30c`,
  checked by `tools/memory_map_data.py`). Its `symbols_dc.txt` names exactly the
  addresses we patch. It is the best source we have, far ahead of the others.
- The file loads at `0x8C010000` (address = file offset + 0x8C010000) and is
  `0x1B9D99` bytes. Its sections come from the linker map `mvc2dc.sub` and from the
  start-up's own tables in the file (at `0x8C132790` and `0x8C1C3F24`):

| From | To | Section | What |
|---|---|---|---|
| 8C000000 | 8C008000 | — | BIOS / Katana system work |
| 8C008000 | 8C010000 | — | IP.BIN; the main stack is 8C00C000–8C00F400 |
| 8C010000 | 8C010080 | DSGLH, DSGLE | entry (`_START_SYS`), library handles |
| 8C010080 | 8C11A940 | P | Capcom's code (Dreamcast-only modules first, 8C011726–8C0272D8) |
| 8C11A940 | 8C132790 | P | NAOMI libraries, network API, compiler runtime: most caves |
| 8C132790 | 8C143C00 | C | constants |
| 8C143C00 | 8C174280 | D | initialized data, used in place (R is empty) |
| 8C174280 | 8C1742C0 | DSG_INIT_ … D_END_ | constructor tables (5 modem `__init_*` stubs run at boot) |
| 8C1742C0 | 8C1C3F24 | PSG | Shinobi 1.62, Kamui2, CRI ADX/Sofdec, modem.lib: the big caves |
| 8C1C3F24 | 8C1C90E0 | CSG | library constants (Parry's P1–P4 live in build texts here) |
| 8C1C90E0 | 8C1C9DA0 | DSG | library data; the file ends at 8C1C9D99 |
| 8C1C9E00 | 8C1CBE00 | ISTACK | interrupt stack, 0x2000 |
| 8C1CBE00 | 8C2DF154 | B | the game's zero-filled variables (all the game state) |
| 8C2DF160 | 8C32C4A0 | B$32 | aligned buffers (screen vertex buffer, light fragments, palettes) |
| 8C32C4A0 | 8C3539C0 | BSG | library variables |
| 8C3539C0 | 8C420000 | — | claimed by nothing; zero in both our RAM dumps |
| 8C420000 | 8CC00000 | — | six 0x150000 character data slots |
| 8CC00000 | 8D000000 | — | loaded files and buffers (decomp `include/load.h`): textures, fonts, VS4.BIN, the 18 KB malloc heap at 8CE2A020, character code slots 8CE30000, models, vertex buffers |

## What the map covers

1. **Exact section boundaries** (table above). 8C28A000–8C420000 is the rest of B,
   then B$32 and BSG, then about 800 KB that nothing claims.
2. **Every routine's module** (`MODS`, 724 modules) and **every named variable**
   (`DSYM`, 542 names) from the decomp, drawn when zoomed in.
3. **The high-RAM buffers** from `include/load.h`: 8CC00000–8CE30000 and the rest of
   high RAM are a dozen named buffers plus markers for read-ahead areas.
4. **Stacks and heap**: main stack 8C00C000–8C00F400 (filled with "SEGA" at boot; our
   dumps show at most 1,864 of 13,312 bytes used), interrupt stack 8C1C9E00–8C1CBE00
   (about 1,000 bytes used), malloc heap `syMallocInit(0x8CE2A020, 0x4800)`.
5. **Decomp names on our rows**: 22 globals, 4 tables and 38 routines give their decomp
   name (Globals / Code & tables tabs).
6. **Where our patches change the file** (`PATCHED`, 78 runs by feature and routine) and
   **what each cave overwrites** (`CAVEX`: the library routines, any pointers in, and
   which pieces were play-tested there).
7. **Globals** from cheat codes and other projects: shop experience/points
   (8C212C3C/3E), unlock flags (8C268270/278/291), select unlock bits (8C28C420…),
   frame skip (8C289620), round timer (8C289630), combo counters (8C289670),
   stage number (8C26A95C), object pool (8C26AA54, 256 × 0x1D0), move entry tables
   (8C289BD8 + 0x80 × slot), RNG (8C16BC2C). Unconfirmed ones are marked as guesses.

The sources also confirm the character structs (8C268340,
0x5A4 × 6, in the order P1 1st, P2 1st, P1 2nd, P2 2nd, P1 3rd, P2 3rd: the
CodeBreaker health codes at struct + 0x420 agree), pads, the game struct pointer,
the frame counter (SystemWork + 0x10), the camera (scr_work), the hit lists, the battle
state block (vs_sys_work), the data slots (side × 3 + position, as load.h's
PL0..PL5_DATA_ADRS) and code slots (S_PL_ADRS, 0x8000 apart), and the jump tables.

## The caves

- No pointer in the decomp's `pointers_dc.tsv` goes into any NAOMI-library cave from
  outside it.
- The pointers into modem caves come from modem or network code that never runs in
  the USA release (`mdmOpen`, `_MoveOutQ__10PacingOutQFv`, `_StartMainPacingEvent__Fv`,
  `_Init_Tx_BD…`), from literal words placed after the boot stubs `__init_target_cc_f`
  and `__init_RamDownl_cc_f` that the stubs do not read (each stub only stores 0 to a
  BSG variable such as 0x8C347A20), and from `shadow_ofs_tbl` (0x8C16A838), which is
  4-bit pixel data that happens to look like an address.
- The five boot constructors (0x8C18C2E8, 0x8C1A0226, 0x8C1A041C, 0x8C1A274C,
  0x8C1B3438) are all outside the FREE ranges: `caves.py` steps around exactly these.
  0x8C1A274C calls 0x8C1A2218 and 0x8C1A252C, both just past a cave's end.
- None of the RAM differences between our dumps and the file fall in a cave, and the
  modem caves equal the file in RAM.
- `caves.py` says the modem caves are not tripwire-tested block by block.
  A tripwire build with stubs on 10 modem-library functions saw none trip, but it
  does not cover every block in these ranges.
  The RAM tripwire tests (below) covered every block of all nine ranges
  through the attract, the menus, the shop, VMU, arcade fights, training and 2P
  versus: none ran.

## Disagreements between sources

| Address | We say | Other source says | Notes |
|---|---|---|---|
| 8C0EFDC0 | (Globals) "darkening object" struct | decomp: routine `hyper_ef_set` | It is code that **makes** the object; `universal_cancel` and `speed_up` describe the object's fields. It is listed under Routines. |
| 8C0526D6 | "air physics" | decomp: `pl_guard_req_ck` | The decomp is right. It is the proximity guard check: in the air (+0x1F9 == 2) it goes to the air version; else combo reset, heavy armour / no-guard timer refusals, then back held near an attack (0x8C0529EC) starts action 0x12, the guard. `wall_jump` ("the guard check") and `storm_captured_guard` ("proximity guard") read it that way, so no feature relies on the "air physics" reading. |
| 8C05ACF8 | "air dash routes" | decomp: `pl_fly_start` | Both are right. Action 0x1A's handler is the decomp's `act_air_dash`, which calls `pl_fly_start`: Capcom names air-dash starts `fly_start*`. It routes by character (Morrigan, Spider-Man, Venom, Tron, SonSon, Omega Red their own; Rogue; Doom/War Machine/Iron Man; Storm/Magneto/Dhalsim; Blackheart; the rest `fly_start`). |
| 8C289608, 8C289614 | "darkening owner/state" | decomp: `vs_sys_work.team_w[0]`, `team_w[1]` | They are each side's three characters, the point first; `universal_cancel` itself reads them as the point characters. |
| game block +0x80 | "combo counter" | decomp: `hit_cnt` | Attacks that hit this round, +1 for the attacker in every `pl_damage`; it does not reset per combo. The combo on screen is `combo_total` (+0x4E, 0x8C28963E). `custom_combo_hits` bumps +0x80 the way the game does, so it is unaffected. mvc2-oracle's "combo" 0x8C289670 is this field. |
| 8C0F047C | "glow" | decomp: `Timer_Gauge_Set` | Compatible: an aura object with a timer. |
| 8C053C8E | "in-air guard" | decomp: `sjump_ck` | Consistent (super jump check refuses in the air). |
| stage | 8C26A95C (decomp `stage_no`, marvelous2) | 8C289638 (mvc2-oracle) | 8C289638 is `vs_sys_work.game_mode`, copied from `stage_no` when a fight starts (8 marks the boss); the stage itself is `stage_no`. |
| camera | 8C26A518 (`scr_work`) | 8C1F9CD8 (mvc2-oracle) | Both are right. 8C1F9CD8 is scr.c's own `eye_now` (x, y, z), copied into `scr_work.eye[0]` (`scr_eye_x_set`). Around it: `scr_pl1w/scr_pl2w` 8C1F9CD0, `target_now` 8C1F9CE4, `target_ang`, `eye_ang`, `quake_size` 8C1F9D08. (The decomp has no symbols for file variables; they are placed by the code that uses them.) |
| frame counter | 8C268250 (SystemWork + 0x10) | 8C3496B0 (mvc2-oracle) | 8C268250 is `system_timer` (every vertical blank) and 8C26825C `game_timer0` (every game frame). 8C3496B0 is in the library variables, after `syIntChkDump`'s regs, and no code names it: a library's own count, unconfirmed. |
| other mvc2-oracle names | match_sub_state 8C289621, in_match 8C289624, round_counter 8C28962B, stage_anim_timer 8C1F9D80 | decomp | 8C289621 is `speed_cnt` (counts down to the next extra frame of the game speed); 8C289624 `be_cnt[0]` (side 1's players in the fight); 8C28962B `slow_step` (the slow-motion frame count; fights played is `round_cnt`, 8C289635); 8C1F9D80 is a variable of the sprite and font code (`col_send`, `font_tex_load` use it), not a stage timer as far as the code shows. |
| 8C1F9D88 | "draw flags" | decomp: no name (`str_now`/`font_str` + 0x5E4 is just the last name before it) | A variable of the sprite code (`sprite_put`, `sprite_set_put`, `sprite_disp`, `font_tex_load`), consistent with our reading. |
| caves.py "network glue" 8C18BB2C | modem glue | decomp | Its first ~0x228 bytes are Shinobi's unused `pdVib*` routines (dead: only called from each other). The range is fine; the label is loose. |
| devin-thomas/mvc2-dc | — | data at 8C140000 vs 8C150000, image end 8C1CA499 | Internally inconsistent; the decomp's tables give D at 8C143C00 and the end at 8C1C9D99. |

## Open questions

- 8C3539C0–8C420000 (about 800 KB): the play tests (below) never saw it written in
  any mode played, and nothing on the disc points into it. Treat it as free RAM; the
  first feature that uses it should still keep a check (a write of nonzero at boot,
  say) in case a mode we didn't play touches it. The only word in 1ST_READ.BIN
  naming it is the library section table's end of BSG (0x8C1C3F54/58 = 8C3539C0).
  The other 30-odd matching words are packed table bytes (`nlli_transl_line`'s data),
  pixel data (`shadow_ofs_tbl`) or parts of instructions, and the character code files
  (S_PLxx) have none.
- Modem caves: tripwire-tested through every mode played (below). `caves.py`'s comments
  say they aren't; update them if the user agrees the test is enough.
- The move entry tables at 8C289BD8 have no decomp name (between `bg_ang3` and the next).
- 8C3496B0: which library's counter?

## Play tests

`tools/ram_watch.py` attaches to Flycast (like `flymem.py`) and watches 4 times a second:
- every byte of 8C3539C0–8C420000 that is ever nonzero, with the game state at the time;
- the modem caves for any change;
- how deep the main and interrupt stacks go.

With `--tripwire` it also fills the modem caves' copy in RAM with a NOP slide into a
stub that writes the cave's address to 0x8C41FFF0 and then loops. Running code in a
cave would freeze the game and the log would name the cave. Nothing is written to the
disc or to a patch. Caves whose RAM doesn't match the disc are left alone.

```
python tools/ram_watch.py states 90 --tripwire
```

**Run 1:** 27 minutes, with the user playing.
- **What was covered:** boot, the attract with its demo fights (stages 0–3), the menus,
  the Secret Factor shop, VMU save and load, and arcade fights (stages 0, 10, 2, 3, plus
  game over, back to the attract and a second game).
- **Not played:** training mode and 2P versus.
- **Results:**
  - **Unclaimed RAM 8C3539C0–8C420000:** never written. Not one nonzero byte.
  - **Modem caves:** all nine held tripwires from the game's load (game_status 0) to
    the end. The marker was never set and no cave byte changed, so the game never ran
    or wrote any of them.
  - **Stacks:** the main stack reached 8C00ECB8 (1,864 of 13,312 bytes), the same
    depth as the RAM dumps. The interrupt stack reached 8C1CBC18 (488 of 8,192 bytes).

**Run 2:** 7 minutes. The game was already running, so the tripwires went in during
the attract.
- **What was covered:** training (stage 11, three sessions, with settings, pause,
  supers, partner calls and a tag) and two 2P versus fights (stages 8 and 6, played to
  the win screen).
- **Results:** the unclaimed RAM was never written, no tripwire was hit, no cave byte
  changed, and the stacks reached 1,864 and 488 bytes.

The game mode byte (gs + 0x4C, 0x8C26828C) is 2 in training, 1 in
2P versus, and 0 and 7 in the single-player fights. Before a mode starts it follows the
mode menu's cursor.

**Not covered:**
- Code that runs in the first moments after 1ST_READ.BIN loads, before the tripwires
  go in. Only the five boot constructors, which are outside the caves, are known to
  run then.
- A read of a cave's bytes as data would only show if the game misbehaved, and the
  user saw nothing odd.

## Autotest findings

`tools/autotest/` drives Flycast through Lua and reads RAM every frame. What it showed,
each checked against the decomp:
- **Game speed** (0x8C289620): 4 in training, which starts at turbo (`pl_sw.c`,
  `game_speed = 1`). Normal speed is 6, not 0, so it has the extra step too
  (`vs_sys.c` 564-577). The extra step reruns the fight on the same pad reading
  (`s_play.c` `play_move`).
- **Game frame counter** (0x8C26825C): one a picture, from the main loop
  (`sys_task.c`), so 600 in 600 vertical blanks at speed 4. A state load sets it back.
- **Pad layout:** X LP, Y HP, A LK, B HK, the triggers (Flycast Lua axes 5, 6) A1 and A2;
  C, Z and D unused. Measured at +0x340.
- **Actions:** every number 0-34 has the decomp's name in the memory map
  (`pl_main.c` `act_jmp`). The tests use 11 (back dash), 17 (get up after a knockdown),
  18/19 (guard, air guard) and 20 (normal).
- **Flight start** (action 24, 0x8C0536C4) clears +0x1D3/+0x1D4/+0x1D5 and leaves the
  air allotment +0x1D6 alone (`pl_act.c` `act_fly`): the original's unfly allowance
  comes only from an air recovery (action 15 sets 0xFF).
- **Anakaris' air dash** (P+P in the air): before about 20 screen frames into his jump the
  press gives an air normal (action 20); from about 22 on, the dash (action 26). The same
  in the original game, with his own forward-only dash.
- **Air LP length** (action 20): Zangief, Juggernaut and Doom 22 screen frames, Silver
  Samurai 25, Ryu 15. Their normal jump has room for one; a super jump for two or three.
- **Sentinel's walk** creeps in steps with still frames between, and his edge flag +0x1FD
  flips between 0 and 2 on the way. Standing at the left edge (x -356, as Ryu) it holds 2.
- **Ryu's standing LP** passes over a standing Servbot at point-blank; his crouching LP hits.
- **Neutral jump tops** (y): Ryu about 240, Morrigan 272, Spiral 283, Iron Man 288, Gambit
  329, Zangief 173. A same-time j.HK from Ryu misses the high jumpers on the way up.

### Base parity runs

Measured with `run.py --file base`, every fix against the original game:
- **Iceman's crouch-down** (action 5) lasts 1 screen frame on the original, 6 with
  wavedash_crouch. A dash input on its first frame dashes on both; 2 frames in, the
  original gives a crouching punch.
- **Sentinel's crouching HP** (`s_pl34.c` `crouch_punch_move`, nml 2): routine_3
  (+0x007) 1 fires, 2 holds the beam 20 frames, 3 plays the end animation. +0x14A
  there is 0x40 on the original; the fix gives 8-9 screen frames of 0x80. A defender
  in blockstun from the beam (+0x1DD = 20) keeps guard through it on both builds,
  and so does one standing in it at any spacing. The hit comes on a defender that
  jumps first (holding back) and comes down through the end: from 160-240 apart,
  jumping up and firing 8 screen frames after the jump input starts (3 frames up,
  then 5), or jumping back and firing 10 after. That window is about 2 frames wide;
  on the original the end hits (+0x005 = 3 through sub-state 3), with the fix the
  same inputs are blocked.
- **Strider's s.MK** (medium_stun): after LK, LK (chains to s.MK) the victim is free 4
  screen frames before Strider on the original; with the medium reaction Strider is
  free 2 frames first. A chained s.HK pressed 0-6 frames after the MK hits combos on
  the original and is blocked (down-back) at 9 and 12; with the fix it combos at
  every delay to 12. Holding down during the chain turns it into a crouching chain.
  Neither side can punish the other with a cr.LP/cr.LK there: Strider goes from his
  attack straight into guard (action 0x12).
- **SonSon's cr.MP** (medium_stun, against Ryu): cr.LP, cr.MP (LP again with down
  held). After the MP's hitstop Ryu leaves hitstun (action 0x20) 10 screen frames
  later on the original and is still in it 15 frames later with the medium reaction.
  An s.HK pressed as the MP hits, Ryu holding down-back from then on, combos with
  the fix and is blocked on the original; pressed 2+ frames later it is blocked on
  both builds. Her cr.HK is too slow to follow the MP on either build; HP and LK
  (standing or crouching) combo on both.
- **+0x1D6 is a bit set:** one bit per air attack still allowed. 0xFF is all of
  them; a j.LP clears bit 0 (0xFE), and the same button can't be used twice. After
  an unfly from the top of the screen Storm lands in about 23 screen frames, and an
  air chain continues only on contact.
- **Unfly:** a flight start never sets +0x1D6 on the original. +0x1D8 is 0 at a
  round's start, so a refill keyed on "landed" (+0x1D8 == 7) misses the round's
  first ground flight; Mayhem's Flight (`flight.<char>`) starts flights with its
  own code. unfly_refill makes the normal-jump start (0x8C053480) set +0x1D8 =
  0x11 (0 on the original), and the flight start refills unless +0x1D8 & 0x1D8
  (the 0x11 mark). Flight's piece `flight.unfly` saves a normal jump's +0x1D6 in
  +0x1D8 (0x80 | allotment) at the flight start and puts it back when the flight
  ends. Tests: the round's first ground flight gets 0xFF; Ryu's Flight from a
  normal jump ends with 0x11 (17), the jump's set, not 0xFF.
- **Cyclops's air throw** needs the throw reach over the target: from 80 apart with
  both jumping straight up (about 92 units apart) HP is his air normal; jumping
  forward it throws. Thrown at about 150 units up, Cyclops is free 28 screen frames
  after the victim on the original, 9 with cyclops_airthrow. In that time he is in
  action 30 (his post-throw hop) and can't block: a victim (Cyclops) that dashes in
  and does down-forward + HK as he comes down (under 160, 120 or 80 units up) hits
  him on the original; with the fix he has landed and blocks it, at every height.
- **Colossus's Super Dive:** free 9 screen frames after the victim (Ryu) on the
  original, 2 with the fix; against Magneto 10 and 3. The dive's end is the same
  path whether it hit or not (`s_pl32.c` `dive_dive` lands into `dive_end`, anim 2,
  the patched animation). A victim's knockdown is action 23 ("down"), then 0x11
  (get up). Magneto's cr.LK hits 3 screen frames after it is pressed, and it hits
  low (a standing guard, action 0x12, is hit through). With the fix, a cr.LK on
  Magneto's first free frame is blocked (down-back) or hits depending on the game's
  turbo phase when the dive starts: blocked in 1 of the 4 phases, a hit in the other
  3; from 2 frames later it is always blocked. On the original it hits up to 6 frames
  later in every phase and is blocked from 8. A result on a 1-frame boundary depends
  on that phase, so tests there align it (`s.sync_speed()`) and try all four.
  With the recovery's first frame at 28 ticks (32 on the original; 40 in all
  against 52,
  `PL32_DAT.BIN` 0x12FA3A), Colossus can act on the same screen frame as Magneto,
  and the first-frame cr.LK is blocked in all 4 phases and at every later delay.
  `sync_speed` alone doesn't make two fresh boots agree: they start the tests a few
  idle frames apart, and the delay-0 result can differ between boots. Started
  from the same saved state, runs are identical (the autotest boot cache).
- **The end of guard stun (`tests/autotest/test_punish.py`).** After a
  block the guard timer (+0x1DE, `guard_timer` in dsl.py) counts down one a frame with the turbo
  off and reads 0 on the first frame the character is free to guard, but he is still in
  the guard action (0x12) there, and a button press on that frame doesn't start a move:
  the first frame a normal can start is the next one. Magneto after blocking Ryu's
  →+HP: timer 0 on 71, s.LP held on 71-72 started nothing; pressed on 72 it starts on
  72 and hits on 74. Without a press he stays in the guard action until the attacker
  recovers (Ryu walks on 77, Magneto leaves 0x12 on 78).
- **Guard stance (+0x1F9).** In the guard action (0x12) it is 0 for a standing guard and
  1 for a crouching one (2 is the known in-air value); +0x1C0 and +0x1C1 also differ, but
  are box-set values. Measured with `test_punish.py`'s calibration test (Ryu blocking a
  jab holding ← and then ↙).
- **Jab mash vs bait has a faster punish than the dash.** Ryu crouches as he mashes
  his cr.LP, so Magneto's cr.LP (reach 133 dots into a crouching Ryu, disc data) hits
  him from 195 units with no dash: on 30 when pressed on his first attack frame (27),
  against 35 for the dash and cr.LK. Ryu's jab
  reaches 70 dots (117 units), so it's no trade. Magneto's s.LP misses a crouching Ryu
  outright (its boxes are above his crouch). Found by `s.punish`.
- **Ryu's →+HP recovery.** His hurt boxes from the move's frame 27 to its end (50)
  reach 97 dots in front of him (the arm), against 30 standing (disc data,
  allchars.ts slots): Magneto's s.LP (reach 102) hits that recovery from 264 units.

### Parity measurements (`tests/autotest/test_base.py`, probes in `test_probe_combo.py`)

- **Stage coordinates.** Training's fight starts with the points at x -213 and 213,
  the camera on 0. `place()` outside the camera's view is pushed back to its edge
  (285 with side 1 at 110). Walking forward pushes side 2 into the right corner at
  x 1245 in about 450 frames.
- **Juggernaut's glow is a palette cycle.** S_PL29x 0x8CE3041A steps +0x2AB (0-7, one
  step a frame) and sets the palette from it (0x8C03544C). After a tag out during the
  flash and a tag back in, +0x205 stays 0x30 on both builds; +0x2AB stays frozen on
  the original and steps every frame with juggernaut_powerup_flash.
- **Magneto's Hyper Grav catching Storm** (action 0x1F, held pose): on the original
  Magneto, holding back, goes into guard (0x12) and Storm is free after 24 frames;
  with storm_captured_guard he walks back (376 units) and Storm is held 75 frames.
- **Felicia's Cat Spike ball** (her gamma assist) is an object in the pool 0x8C26AA54
  (256 x 0x1D0): handler +0x10 = 0x8C092624, side +2, owner +0x18, x +0x34. It
  appears 23 frames after the assist call and travels about 9 units a frame. +0 is
  not a live flag (always 0). On the original its side byte is 1 for a P1 Felicia:
  P1's own Ryu's fireball and the ball cancel each other, and P2's fireball passes
  through it and hits Felicia (the ball hits nobody). With felicia_cat_spike the
  ball beats P2's fireball and hits P2, and P1's fireball goes through.
- **Unfly from a super jump** (Sentinel): +0x1D6 is 0 after the unfly on the original,
  so no air normal comes out before landing; with unfly_refill it is 0xFF and a j.LK
  comes out 5 frames after the flight ends.
- **Berserker Charge** (Wolverine, down, down-forward, forward + LK+HK, action 0x1D)
  sets +0x200 = 1 and +0x3EA counts down from about 453. In the corner, sped up:
  s.HP leaves him +5 (free 23 frames after the hit, the victim 28), cr.LK +6. An
  LP+HP dash can be cancelled into an attack about 4 frames in, and s.HP hits 3
  frames after the press, so a dash-and-HP loop arrives 2 or more frames late there.
  Chained lights (cr.LP, cr.LK) push the victim to about 125 units.
- **Incoming characters** (after a snapback) fall into view at y about 410 and land
  about 19 frames later (about 20 units a frame).
- **A teched throw's knock-away** (action 27) leaves the two 265 apart; the knocked
  character is airborne 34 frames (761-795 in the test).
- **Mayhem on other characters** (`tests/autotest/test_mayhem_chars.py`):
  - Juggernaut standing doesn't flinch from a s.LP, s.HP or s.HK on the original
    (action and reaction +0x005 stay 0; he takes 3/11/11). In the air he reacts.
  - Juggernaut's normal jump peaks at y 148, under the wall jump's floor + 240,
    so he wall-jumps only out of a super jump (action 0x19 at y 351, still rising).
  - With Speed-Up (speed_up.juggernaut, +0x200 = 1, timer 420) his jump is
    quicker (31 -> 26 screen frames airborne) but his walk is not (3.16 -> 2.91 a
    frame); Ryu's walk is faster.
  - Sentinel's second jump (extra_jump.sentinel) needs about 28 frames after the
    first: at 18 the press is lost. In one normal jump he fits 2 j.LPs with
    infinite_air (1 without).
  - Sentinel's own flight lasts over 700 frames; flight.sentinel with
    flight_time.sentinel=120 ends it as the others' does.
  - The 8-way air dash measures 20.7 a screen frame for everyone (18 frames of
    action 0x1A, up-forward: 14.4 across, 14.8 up); Iron Man's own slow one 17.1,
    Chun-Li's own one never rises.
  - A whiffed s.HP builds meter (Sentinel: 23).
  - Flight's takeoff: action 0x18 starts the moment the command is read on every
    takeoff setting; the default takeoff rises for 8 screen frames (y 36 -> 60),
    instant for 0, `_frames=36` (with `hold`) for 20.
  - Shadow projectiles (custom_combo.<char>): against a blocking opponent the
    shadows add guard stops (without and with Custom Combo): Ryu 1 and 3, Cable 2
    and 7. tools/shadow_projectiles.py find_creators() picks the routines to hook:
    - **Short creators.** A creation routine counts when the hit-list literal
      (0x8C045748) lies between it and the next routine, or when it installs the
      handler (the literal it stores at obj+0x10) of one of the character's
      routines that count. Sentinel's Rocket Punch, 0x8C0A9AB4 (S_PL34x +0x18B4),
      is 0x44 bytes with its literal past the next routine: only the second rule
      finds it, and without it the shadows don't record the throw. The second rule
      adds Sentinel 0x8C0A9AB4, Strider 0x8C066050, Hayato 0x8C079520 and
      0x8C07954E, B.B. Hood 0x8C091EE0, Sakura 0x8C095254, M. Bison 0x8C097B30.
      In gameplay, guard stops without and with Custom Combo: Sentinel 236+LP,
      Strider 236+LK and Sakura 214+LP 1 and 3.
      Hayato's 623+LP is recorded and replayed (12 shadow-marked objects), but they
      add no hits (8 either way), and neither do those of his first-rule routine
      (0x8C079598, same handler 0x8C0796D4): an open issue of its own, apart from which
      routines are hooked. M. Bison's 41236+LP is recorded and replayed (2 marked objects); the
      move didn't connect at 130 or 60 apart with or without Custom Combo, so nothing
      shows. No motion tried (22, specials and charges) calls B.B. Hood's 0x8C091EE0.
      The second rule also adds Jin's 0x8C0B2314 (his 214+LP+HP hyper, same object as
      his 0x8C0B2362); a hyper ends Custom Combo, so its shadows never replay it. Guile, Ruby Heart, Marrow, Silver Samurai and Omega Red
      have routines that look the same, but in a RAM check none of them adds hits.
    - **Tethered objects.** Iron Man's Unibeam (0x8C0A7CC8, handler 0x8C0A7D72)
      runs state 0x8C0A7E6E every frame with r5 = its owner. It ends the beam unless
      the owner's +0x159 == 21 and +5 == 0 (still in the move), then copies the
      owner's +0x34/+0x38/+0x3C into it. The owner is the character, so a shadow's
      beam sits on his own and adds nothing (default delay), or is made after the
      move and ends at once (delay 32: no hit). find_creators() leaves such
      routines out (tethered(): a state through the handler's tables that loads the
      owner's +0x159 via r5): Iron Man 0x8C0A7CC8, 0x8C0A8598, 0x8C0A8B8C; War
      Machine 0x8C09F670, 0x8C09FF28, 0x8C0A0544; Shuma-Gorath 0x8C09EEC8,
      0x8C09F35C; Hulk 0x8C06FCC4; Jin 0x8C0B3970. Iron Man's 63214+LP (0x8C0A8348)
      is not tethered: 1 and 3 guard stops, 65 apart.
- **Sentinel's teched air throw** (throw_tech_super_jump, with unfly_refill on both
  builds, Ryu in the corner): after s.HK, holding up from the launcher's hit always
  gives the super jump; a 3-frame up tap 6 frames after the hit jumps only in some
  spacings, on either build.
  After sj.LP, sj.MP, fly and a forward tap, Ryu techs the air throw and is knocked
  up and away (action 27) to about y 550. While he is in the knock-away or near an
  attack he holds air guard (0x13) without being touched. Flying up-forward (9),
  Sentinel's j.LK touches him as he falls within 160 of Sentinel's height: blocked,
  1 damage, and the guard lasts about 25 frames. After the unfly, a j.LK pressed once
  Ryu's guard ends (0-4 frames later) hits him in the air on the original (action
  32, 5 damage); with the fix it is blocked. A j.LK pressed while Ryu is still in
  that first guard is blocked on both builds, and Ryu lands about 10 frames after
  the guard ends.
  Ryu pressing LP+HP in the j.LK's blockstop push-blocks it: +0x1DD goes from 20
  (the guard timer a guarded hit sets) to -1, Sentinel is pushed back about 90 units,
  and Ryu hangs near y 500 in his air guard for about 30 frames. If Sentinel unflies
  at once he falls under Ryu and the next j.LK misses. Flying forward (6 or 9) until
  Ryu's guard ends, then unflying and pressing j.LK 2-7 frames later, hits Ryu in
  the air on the original (3-5 damage) and is blocked with the fix.
- **The incoming character against Iron Man** (incoming_super_jump): after a corner
  snapback, Ken comes in falling from y 411 and lands 18 screen frames later on both
  builds (action 3 on the original, 0x0E with the fix). Iron Man jumping 38-44 frames
  after the snapback with j.u+HP 14-16 frames into the jump meets him in the air:
  on the original Ken air-blocks once and the next attack hits him in the air; with
  the fix he blocks twice and isn't hit. Iron Man gets one air normal per jump, and
  his j.LK can't reach Ken on the way in; an air chain after the j.u+HP keeps Ken
  guarding on both builds. A second jump (9 frames after landing) with j.LK as he
  rises meets Ken still in the air: hit (action 0x20, damage) on the original,
  blocked (0x13) with the fix. A Ken in proximity guard (0x13 with no hitstop)
  hasn't been touched: only a hitstop marks a block.
- **Zangief's body splash and proximity guard** (proximity_guard_backdash, Ryu on
  the left, 260 apart): Zangief super jumps forward and presses j.d+HP 20 frames
  after leaving the ground; Ryu walks under him and then holds screen-left. As the
  splash comes down Ryu enters proximity guard (action 0x12) still facing right
  (+0x1D2 = 1), and Zangief drifts across to Ryu's back: the guard doesn't turn
  him. A neutral frame ends the guard and Ryu turns at once, so a double tap back
  never comes out as a back dash there. Back with LP+HP pressed in that guard (the
  standing guard, animation group 5, +0x159/+0x158): the original turns it into his
  standing HP (0x14, animation 7/2), which ends the guard and turns Ryu toward
  Zangief, who lands 190 to Ryu's left; with proximity_guard_backdash it is a back
  dash (0x0B, animations 2/1 and 2/3) that carries Ryu back under Zangief, who lands
  147 to his right, and a Shoryuken pressed as he lands hits him. From the far side
  a Shoryuken also hits him on the original. The standing HP cancels into a
  Shoryuken 13 frames after the input, the frame the back dash allows one too: with
  the Shoryuken pressed while Zangief is still falling, both builds hit him in the
  air. With the splash coming down on Ryu from the front, proximity guard starts with
  Zangief 200-330 away; pressed with him 390-440 up and close, the splash beats the
  original's standing HP (Ryu hit 13-16 frames after the input) and the back dash
  clears it, but Zangief lands 14-17 frames after the input, before a Shoryuken out
  of the dash reaches him. A forward dash under Zangief (instead of a walk) flips Ryu's facing in
  the air and ends about 230 past him, with no proximity guard.
- **cr.HP (down + HP) after that input** (input 24 frames after Zangief leaves the
  ground; Zangief lands about 54-55 frames after leaving it):
  - **With the fix:** pressed 46-58 frames after Zangief leaves the ground, it hits
    him 9-11 frames later. Up to 53 the hit lands in the air; from 54 on, on the
    ground. Pressed at 34-44, while Ryu is still dashing, it doesn't hit.
  - **On the original:** Ryu is still in his standing HP until about 49, and a cr.HP
    pressed then doesn't hit. Pressed at 50, 51 or 55-58, it does hit, with Ryu
    facing Zangief 137-170 away. Pressed at 52-54, it whiffs.
- **Cyclops wave-dashing under Zangief's normal jump** (proximity_guard_backdash,
  Cyclops at x 20, Zangief at 213; frames counted from Zangief leaving the ground):
  Zangief's forward normal jump lands at 28 and his landing recovery (actions 4, 8)
  ends at about 37. Cyclops' dash (forward + LP+HP, action 0x0A) alone lasts about 35
  frames and carries him about 345 past Zangief. Dash at 8 and down at 13 (crouch-down,
  0x05, at 15) take him under Zangief, still facing right. Holding screen-left from 14,
  with Zangief's j.HK out (j.HK at 8), puts him in proximity guard (0x12) at frames
  16-22, nothing blocked (+0x1DD = 0), Zangief within 15 of him and 150-170 up. At 23
  the guard ends and he turns to face Zangief. An action starts 4 frames after its
  input. Back + LP+HP at 17:
  - **With the fix:** a back dash (0x0B) at 21 under Zangief to the left; down at 22
    cancels it (crouch-down at 24). Down-forward + HK at 28 (action 0x22) hits Zangief
    at 31 as he lands, about 130 away, and launches him to y 401.
  - **On the original:** a standing HP (0x14) at 21, facing right, away from Zangief,
    which whiffs. Cyclops is still in it at 36, while Zangief lands and recovers.
  Pressed at 19, both builds' actions start at 23, after the turn. The original's
  standing HP then faces Zangief and hits his landing at 31 (11 damage, no launch).
  The fix's back dash still comes out at 23, in the new facing.
- **The round intro with forward held** (no_preround_movement, both sides holding
  forward from the intro's first frame): on the original both walk during the intro
  and meet before the round is live; with the fix neither moves until then, and both
  step within 10 frames of the round going live.
- **Damage taken over a combo** (damage_taken_cap, Ryu against Akuma): s.HP into
  Shinku Hadouken (2, 3, 6 + LP+HP as the HP hits) is a 23-hit combo: 67 damage on
  the original (Akuma's 44/32), 54 with the cap (36/32).
- **Cammy's air route into the air Killer Bee Assault** (cammy_kba, against Ryu):
  cr.HP, super jump with up held, then j.LP, j.LK, j.MP, j.MK (LP, LK, LP, LK), each
  pressed 6-8 frames after the previous one touches (in its hitstop; pressed after
  the hitstop ends, the MK doesn't connect). The user's "fierce cannon drill" is the
  air Cannon Drill (236+HK): pressed as the last chain hit touches it hits; 2 frames
  later it misses. The air Cannon Strike (214+HK) spends 24 frames before it touches
  and can't follow the MK. Then 214+LP+HP 4-8 frames after the Drill touches gives
  the air Killer Bee Assault: 5 dives and the finishing grab on the original (11
  hits), 3 dives and the grab with the fix (9 hits). With Ryu below about y 700 when
  the hyper starts, both builds end the same way: the drops there are the Drill
  missing or the first dive missing, and depend on input timing, not the build.
- **Cammy's hyper drops with Ryu high** (the cammy_kba case): the combo counter
  (combo_cnt) shows where a string drops. With the air normals 10-12 frames apart
  the j.HP comes after Ryu has left hitstun: the counter resets after the j.MK and
  the Drill starts a new combo. With j.LP, j.LK, j.MP, j.MK, j.HP each 9 frames
  after the previous one touches, the Drill as the HP touches and the hyper 13
  frames after the Drill touches, cr.HP through the Drill is one 6-hit combo and the
  hyper starts with Ryu in hitstun about 225 above Cammy. The first dive reaches him
  78 frames into the hyper: the fix's taller box hits him there and the combo holds
  through 3 dives and the grab (9 hits); the original's passes him, one dive still
  lands at frame 91 while he is in hitstun, and the counter resets at frame 113,
  inside the hyper. The band is narrow: 12 frames after the Drill (Ryu about 225 or
  less above her) both builds hit; 15+ (Ryu 290+ above her) the first dive misses
  on both.
- **The Killer Bee Assault's dives** (s_pl24.c `sp_killerbee`): 5 dives, then the
  grab. A dive flies until it hits or reaches a screen edge: the ceiling
  (center_y + 102.9), the floor, or a side wall. Cammy clings there, and when the
  clinging animation ends she aims the next dive (`killerbee_dir_ck`). If the combo
  counter is 0 by then she falls away and the hyper is over. A dive that touches
  when a hyper catch isn't allowed (`pl_sp_catch_ck`: blocked, armored, the opponent
  down or not in damage) also ends it.
- **How each dive is aimed:** normally she aims at the opponent, 48 lower when he is
  falling. A direction equal to the last dive's turns round (+16 of 32). After a dive
  hits, if the opponent is more than 80 above the ground, within 208 across and 128
  up or down from her, and still rising (spd.y >= 0), the next dive is not aimed.
  It takes a fixed ricochet from a table by her direction and edge, plus
  `Rnd() & 3` − 1 (−1 to +2 of 32 directions). Whether those dives reach him depends
  on `Rnd()`, whose state is Krnd0 and Krnd1 at 8C1F9D7C and 8C1F9D7D (`Rnd` at
  8C03319E). The ceiling's 102.857 is DOT_Y(48), so DOT_Y is ×15/7. The ricochet
  limits are then 171 above the ground and 274 up or down.
- **The Killer Bee Assault's drop, against Doom** (tests/autotest/test_cammy_replay.py,
  the user's recorded take):
  - **The start:** a ground and air chain up the screen, then the air Cannon Drill,
    then the hyper. Cammy (y 983) and Doom (y 982) are both near the top of the
    screen, 53 apart, with the combo at 12.
  - **The original:** the first dive hits 79 frames in (Doom 24 above Cammy). The
    second hits at 97 with Cammy on the ceiling (y 1135.5), Doom 150 above her, 43
    across and rising. That knocks him up to y 1459, above the ceiling she can't
    pass. Every later dive misses, and the combo resets at 158, when Doom is on the
    ground.
  - **The fix:** the second dive hits at 93 (Doom 221 above her). The third hits at
    117, and the grab follows at 183.
  - **Against Ryu**, in 37 of the user's attempts, 54 scripted ones and with the
    hyper started from up to y 915, every hyper whose first dive hit went on to the
    grab. On the scripted route (hyper at y 717, Ryu at y 812), 24 Rnd states set
    just before the hyper change the ricochet dives' paths (Ryu's top 1026-1243 on
    the original), and every one lands all 5 dives and the grab.
- **Magneto's ROM route** (against Ryu in the corner): a super jump input on the
  landing frame cancels his landing recovery (action 4): he leaves the ground 4-6
  screen frames after touchdown instead of being free after 16. After the opener
  (c.HP, super jump, sj.HK, air dash df as the hitstop ends, d+LK 3-5 frames later,
  MK) one rep combos: rising LK within 120-200 of side 2's height, MK, air dash
  60-80 above them, d+LK, MK. Each rep leaves side 2 higher (230, 276, 362), the
  dash hits land higher and Magneto falls longer, and on the third rep side 2 leaves
  hitstun 1-2 frames before the rising LK: 12 hits at most so far. The dizzy
  counter +0x1E1 doesn't reset when the combo counter does: over 6 reps with drops
  it falls from 80 to 34.
- **Magneto's ROM mid screen** (against Ryu, from a recording of the user playing
  it): cr.HP (df+HP), super jump, sj.HK at y ~150, air dash down-forward 3 frames
  after it hits, df+LK 7 later, MK (LK again) 15 frames after that hits. Each rep:
  on landing down, down-forward, up-forward (off the ground 8-9 frames later); LK at
  once and MK 6 frames after it hits; air dash down (2 + LP+HP) 16 frames after the
  MK hits and d+LK at once; MK 14 frames after the d+LK hits. A rep is 4 hits in 72
  screen frames and Ryu never leaves hitstun: the late MK (14 frames after the d+LK,
  Magneto at y ~90) keeps him in hitstun until the rising LK 24 frames later. With
  the MK 12 frames after the d+LK, Ryu is free 2 frames before the rising LK. The
  dizzy counter +0x1E1 falls 1-2 a hit; when it reaches 0 it refills and Ryu spins
  out (action 15): at 57 hits on the original (refill 80), 30 with infinite_rework
  (refill 40). Magneto's cr.HP sets Ryu's +0x233 to 1 and it stays set through the
  combo, so +0x233 doesn't mark this spin-out. A super jump entered before the
  landing takes off on the same frame as one entered on landing.
- **Wolverine's ground loop** (s.LK, s.MK, dash, repeated against Ryu): Wolverine's
  frame advantage on hit, in screen frames from the last hit: s.LK +2, s.LK s.MK +1,
  s.LP 0, s.LP s.MP 0, s.LK s.LP -1, cr.LK -7. His dash (66 or LP+HP) doesn't cancel
  a hitting s.MK, in the hitstop or after it, so the loop isn't a combo: side 2 is
  free (action 0) 14-16 frames during each dash. The dizzy counter +0x1E1 keeps
  falling through those free frames: it refills to 80 about 28 frames after the
  last hit (9 frames after side 2 is back in action 0), and after a dizzy. So the loop
  dizzies Ryu after 24 hits on the original and 39 with ground_normal_weights.
  Under Berserker Charge (41236 + LK+HK at 3 frames a direction: a bar, +0x200 = 1
  for the 480-frame timer; 236 + LK+HK at 2 frames a step gives an attacking hyper)
  his advantage is +6 after s.LK and +8 after s.LK, s.MK. A dash whose first tap
  comes 11 frames after the MK's hit (66 at 1, 1, 2 frames), then s.LK at once, is
  a true combo (13 frames: a 1-frame gap) until the Charge runs out: the original
  spins Ryu out after 24 hits; with ground_normal_weights it reaches 28 hits, the
  counter at 35, with no spin-out.
  A second Charge input while the first is running does nothing (no bar spent, the
  timer keeps counting down); once it has run out, the same input starts a new one.
  The Charge's activation (action 0x1D) is itself an attack: close
  in, it hits and launches the opponent with the spin-out flag +0x233 = 1 whatever
  the dizzy counter (80 -> 79 on a fresh opponent, both builds). So cancelling the
  loop's s.MK into a second Charge after the first runs out keeps the combo going
  (with ground_normal_weights, 33 hits, counter = hits, Ryu never free), but that
  33rd hit, the Charge's own, spins Ryu out with the dizzy counter at 26: the
  combo ends there, not at a counter dizzy.
  s.LP, s.LK, s.MK (LP, LK, LK), a dash whose first tap comes 11 frames after the
  MK's hit, s.LP at once, repeated, is a true combo: 39 hits in the 480 frames. The original spins Ryu out by the counter at hit 23;
  with ground_normal_weights the counter is at 23 when the Charge runs out (about
  1.46 a hit). s.LK, s.MK reaches 31 (counter 29), s.LP, s.MP 30, and s.LP, s.LK,
  s.LP, s.LK doesn't keep chaining mid screen.
  With Ryu in the corner the full magic series does: a dash, then s.LP, s.LK, s.MP,
  s.MK (LP, LK, LP, LK, each pressed as the previous hit's hitstop ends), a dash
  whose first tap comes 11 frames after the MK's hit, repeated, is one combo from
  the first hit to the dizzy. The original spins Ryu out at hit 23; with
  ground_normal_weights at hit 53, still inside one Charge. The Charge's activation
  hits an adjacent opponent, so Wolverine backs off before it, and a dash started
  before he is back to standing (action 0) comes out as a walk.
  With infinite_rework, Ryu's dizzy counter is 40 when the loop starts. The same loop
  then spins him out at hit 11 without ground_normal_weights, and at hit 26 with it;
  at hit 11 that counter is still at 21.
- **Magneto's air combo** (super-jump cancel 6 frames after c.HP's hit, sj.HK, an air
  dash down-forward with LP+HP right after its hitstop, ad.LK, ad.LK chained up to 4
  frames after the first one's hitstop): 4 hits; the opponent recovers 15-17 frames
  after the last hitstop. Weights with infinite_rework (meter from 40): c.HP 1, sj.HK
  3, LK 1-2.

### Every attacker's own wake-up setups (theory)

`web/src/design/ownsets.ts`, with its data made by `tests/autotest/wakeup_own.ts`, gives each attacker the setups he really has
after his own knockdown. Each setup is bound by his measured free frame (`tests/autotest/wakeup_free.json`). Nothing in it was
played in the game. What it relies on:
- **`nml_catch_ng_timer` (+0x1EB)** covers normal throws (`catch_ck`) only. A special catch (`pl_sp_catch_ck`) is blocked
  only by invincibility (`catch_ng_timer` +0x1ED, `dm_flag`), so a command grab can take a waking fighter on frame 1
  (inferred from the decomp notes, not tested).
- **`ukemi_flag` (+0x236)** is set by a throw's catch and by a sweep's hit reaction only. So there is no roll after the
  air-combo slam (measured) or after a launcher or Omega Strike (inferred).
- **Timing against Ryu:**
  - a forward jump-in fits for 8 of the 56;
  - flight high fits for every flier but M. Bison (by a frame), with the take-off cut short (below);
  - a teleport fits for Strider only.
  The measured knockdowns leave the attacker free 18 to 68 frames before frame 1 (most of them 20 to 40). A jump to head
  height needs 23 to 58 (`jump_spd_tbl`), and Flight 26/0 takes 11 to 37.
- **Flight's take-off can be cut** (measured with Sentinel against Magneto). `com_fly`
  needs both kicks (`COM_ALL_SW`). A button on the take-off's 9th frame ends it and starts nothing; the next press is
  the air normal: kicks on -20, HK on -12, HK on -9 hit on frame 1. Unflying (the flight command again: act 3, fly flag
  0) drops him about 10 frames from 34 units, so the cr.LK lands about frame 19, a late low. The 9th frame and the fall
  are assumed the same for the other fliers.
- **Body collision and pass-through** (decomp). `pl_push_ck`/`pl_push` (`src/pl_sub.c`) push
  overlapping push boxes apart each frame, using one push box per stance (`hit_box_tbl + pl_stance + PUSH_BOX`), and
  skip the pair while either fighter's `push_ng_timer` is set (or during a catch, or when both are in hit stop).
  Moves that travel through the opponent set it every frame: Sabretooth's Berserker Claw (`berserk_move`, `s_pl2b.c`:
  a 20-frame dash, 32 for the heavy one, ended early only when guarded), Wolverine's Berserker Slash (`slash_dash`),
  Venom Fang (`fang_move`), Shuma-Gorath's Mystic Smash, Captain America's Cartwheel, Ken's Zenpou Tenshin and SonSon's
  Hofuku Zenshin. A knockdown from a throw sets 64 (`caught_drop_fall`); `act_down` clears it before the get-up, so a
  rising fighter has body collision again.
- **Wake-up setups in theory:** air command normals and diving specials as setups (bounded by the plain jump's
  fall, since their speed is in the move code), instant overheads from command normals, forward air-dash jump-ins
  (assumed: the dash ten frames into the jump), and the pass-through moves above. Every attacker against every
  defender is worked out (`tests/autotest/wakeup_own/`); a column whose timing rests on a value not measured for
  that attacker is marked assumed.
### Wake-up matrix findings (all pairs, measured)

`tests/autotest/test_wakeup_all.py` plays every cell of the all-character wake-up matrix (`web/src/design/allchars.ts`).
Trace fields: action +0x1D0 (numbers as in the map's Actions), reaction +0x005, hit stop +0x1A0, guard flag +0x1DD,
object pool 0x8C26AA54 + i×0x1D0 (ef_no +0x26, master_w +0x18). What it showed, checked against the decomp:
- **Mash commands** (`com_renda_ck`, `src/pl_com.c`): a button pressed com[0] times, each within com[1] frames of the
  last (the reader's timer, COM_WORK +1, restarts on each press). Silver Samurai's Hyakuretsutou (`s_pl2f.c`
  `com_rapid_rapid`, reader `com_w1` +0x374) and SonSon's Fuusetsu Zan (`s_pl14.c` `fuusetsu_ck`, `com_w0` +0x36C) take
  four punch presses each within 10 frames; Chun-Li's Hyakuretsukyaku (`com_w7` +0x3A4) takes kicks. Presses during the
  get-up count, so a jab mash on wake-up starts the special on frame 2 (act 21): Hyakuretsutou's first hit box on 11,
  Fuusetsu Zan's on 6.
- **Specials that run a frame ahead of their animation:** an init that sets the animation and then runs the move's
  first step, whose `pl_char_move` counts the first frame at once. Cable's Psimitar (`psimitar_init`), Omega Red's
  Omega Strike (`s_pl30.c` `strike_init` → `strike_throw`: as a True Reversal vulnerable again on 4, first hit box on 14)
  and Mega Man's Mega Uppercut (`s_pl1c.c` `upper_init` → `upper_rise`: first hit box on 12; `upper_rise` adds 8 dots
  and `upper_step` 40 units forward, 53 units by frame 7).
- **Chun-Li's →+HP** (`s_pl1b.c` `stand_punch`, `pl1b_at_fwd_hp`): animation 21 and an effect, `shl1b_00_set(pl_w, 5, 0)`,
  that carries the hit box (ef_no 0x1B00 in the pool); it hits Ryu on 12 in the frame-1 throw setup. Her ↙+cr.HK hops:
  Ryu's up-back air-guards it on 8 and his Shoryuken (L) meets her on 8.
- **Catch boxes during attacks:** Thanos's cr.LP and cr.HP have no catch box on any frame, so `catch_ck` can't take
  him once either has started (Magneto's frame-4 throw comes out as his s.HP).
- **Blackheart's holding fiends** (`shl35_04.c`): his s.HP's five fiends hold the opponent (`shl35_04_hp_hold`,
  `hold_timer` 120) and each, on odd frames, calls `hold_damage(-1)` (`shl35_04_dm_ck`), which sets `vital_fill_cnt`
  (+0x32A) to 50 and moves the combo damage. The drain goes on through a guard and the defender's own hit stop.
- **Blackheart's air dash** (`pl_fly.c` `fly_start5`) keeps only forward or back (dir & 3) and rises 3 dots a frame:
  no tri-jump down-forward. His throw lifts the opponent about 205 units; the 16 damage comes on 129, the landing on 148.
- **Empty tri-jump timing:** the air dash comes out 10 frames into the super jump at the earliest. Dhalsim's, Doom's,
  Iron Man's and War Machine's (on −14 from a super jump on their first free frame, −24) last to frame 3: Dhalsim
  lands on 8, and the three fliers are still about 34 units up, so a low pressed on 4 comes out in the air.
- **The walking-back bait guards on frame 2**, as soon as the reversal starts (act 18), and stops walking.
- **M. Bison has no invincible reversal:** the reversal input is the Bison Warp (act 29), no hurt box from 6, back down
  on 40.
- **↙ + LP+HP from a walk** is a back dash (act 11): Shuma-Gorath is 285 units away by frame 3.
- **Iceman's assist setup:** his sweep's recovery (act 20) ends on −27 and he stands from −26, the assist input's
  frame; the input on his first free frame works, and the blade hits on 2.
- **Normals that attack with an effect** (`docs/move_effects.js`, from `tools/move_effects.py`): Cyclops's s.HP and
  cr.HP, Iceman's s.HP, cr.HP and s.HK, Mega Man's s.HP and cr.HP, B.B. Hood's s.HK, Iron Man's and War Machine's s.HP
  and cr.HP, and Sentinel's s.HP and cr.HP carry no attack box on the body's frames. The effect the move's code makes
  (spawned on the frame its animation's cg_type mark is set, or on a timer) carries it; `allchars.ts` `fxMove` places
  the effect's animation boxes frame by frame from the effect run's spawn point and speed. A shot travels: `reachK`
  gives the first frame its boxes reach the defender at a setup's spacing. B.B. Hood's s.HK shot, out on frame 1 at
  her feet, reaches Ryu at the meaty spacing on 18; a hit on her before then doesn't stop it (the jab and cr.HP
  trade with it), and a shot still far off doesn't turn ↖ into a guard (Ryu jumps). Sentinel's rocket arm
  (`shl34_03.c`) misses a standing Ryu at the frame-1 throw spacing. Read from RAM (frame_box +0x1C0 into hit_box_tbl
  +0x170, through the 0x0C mirror; `ALLCHARS_OBJ=3`), its boxes are where the model has them: the head 88 dots out
  and 104 up (box 72 to 104 out, 89 to 119 up), over Ryu's head box (74 to 94). But the head calls `hit_work_set` only
  in `shl34_03_init`, before it has a box, and the parts (32 dots apart beyond it) only on even frames while the
  head's `b` is set (`shl34_03_wait`: the animation's cg_prm, 127 clears it). Up close only the head overlaps.
- **Jump starts:** Ryu's pre-jump hurt box is 30 to 90 dots up (`frame_box` 0 from frame 1). Hayato's s.HK opens with a
  box 9 to 29 up (under it); Silver Samurai's, active on frame 1 only, meets Ryu's last get-up hurt box (`frame_box` 1).

## Unused animations and dead move routines

Each character's animations sit in section 5 of `PLxx_DAT.BIN`, which the game keeps at the
character's +0x168 (`tools/sprite_dump.py`). `docs/anim_audit.js` and `docs/anim_groups.js` list
the 1,296 entries that no code plays, 173 of them a single frame long. The audit counts any code
that sets an animation, even code that never runs. So these move routines, whole in the code with
their animations and hit records, are found only by their move type (`pl_sp_type`), which nothing
assigns, or by their command table, which nothing checks:

| Character | Move | Routine | Animations (group/entry) | Why it never runs |
|---|---|---|---|---|
| Silver Samurai (2f) | Bushin (hyper): a stance and a chain of five after-images (`shl2f_03`) | `s_pl2f.c sp_bushin` | 21/15, 21/16; the after-images play 20/3, 20/4 | `com_bushin` (↓↙← + K) never checked; its input is Toki-Hyo/Toki-En's |
| Silver Samurai (2f) | vanish into a ribbon and back, ground or air | `s_pl2f.c sp_09` | 21/19 | type 9 never assigned; no command |
| Dan (23) | Air Hisshou Buraiken (hyper), 10 hits, records 0x4D/0x4E | `s_pl23.c sp_jburaiken` | 22/4, 22/5 | `com_jburaiken` (air ↓↙← + LK+HK) never checked; its hit count never ends |
| Bone Wolverine (39) | Fatal Claw (hyper), record 0x44, effect `shl07_02` | `s_pl39.c sp_fatal` | 22/11 or 22/12, 22/13, jump 1/1 from frame 8 | `com_fatal` never checked; type 6 never assigned |
| Bone Wolverine (39) | Berserker Charge (hyper): `speed_up_timer` 480, record 0x60 | `s_pl39.c sp_charge` | 22/14 | `com_charge` never checked; type 7 never assigned |
| Bone Wolverine (39) | Berserker Slash, records 90–92 | `s_pl39.c sp_slash` | 21/36, 21/39, 21/40, 21/41–43 | `com_slash` never checked; type 3 never assigned |
| Chun-Li (1b) | Shichisei Ranka (air hyper throw), records 0x5D, 0x22 | `s_pl1b.c sp_shichisei` | 22/11–22/15, all one 5-frame placeholder that runs into 15/2 | `com_shichisei` never checked; the art is not in the data |

Bone Wolverine's Berserker Charge (`S_PL39A.BIN` `sp_atck_jmp[7]` = 0x8CE33BF4: init 0x8CE33C06,
wait 0x8CE33C86, end 0x8CE33D4E) is the adamantium Wolverine's (`S_PL07A.BIN` 0x8CE33D00) byte for
byte, with one exception. On the animation's first mark his calls the hyper start 0x8C050834
(`pl_hyper_start`), and Wolverine's calls only its flash, 0x8C050962 (`pl_hyper_flash`).
`pl_hyper_start` also opens the delayed hyper combo window (`delay_flag` +0x3F9 = 0xFF,
`delay_timer` +0x3F8 = 16, kept at 2 by the move to its end) and darkens the background by the
chain's hyper count. While the window is open, `pl_delay_hyper_ck` (0x8C053D20) runs the
partner's hyper command checks on the point's input. So out of Bone Wolverine's charge a partner
can come in with a hyper combo (Wolverine's Berserker Barrage X, ↓↘→ + LP+HP: the point goes to
action 28, N_CHANGE). Out of Wolverine's charge nothing can (measured in Flycast,
`tests/autotest/test_bonerine_charge.py`). Both play 22/14 with attack record 0x60. On the second
mark (cel 170, one frame) they set +0x200 = 1, +0x3EA = 480 and the glow (0x8C0F047C, colour 2).
`charge_end` would then start `pls07_00` type 7 (the owner's own group 27 entries 5 then 6). It
first calls `pl_char_move`, though, which has left the marked cel, so the effect never starts. No
`pls07_00` object exists during either move, while Weapon X's type 5 shows in the same test.
Bone Wolverine also uses `pls07_00` types 1 to 6. The Mayhem feature `speed_up.bone_wolverine`
starts it when he is on the ground (`tools/speed_up.py`, step 5): routine_1 to 3 = 0, `pl_sp_type`
+0x1E9 = 7, `act_st_set` (0x8C0530D8) with N_SUPER (29).

Sakura's 22/11 (0x5D08, file 0xCCAA8 in `PL22_DAT.BIN`; 30 frames, 75 game frames, looping) is
Street Fighter Alpha 3's level 1 Haru Ichiban: four sweeps and a standing roundhouse. MvC2's own
Haru Ichiban (`sp_haru`, type 14, ↓↙← + 2K) is a different move, a rising kick on 22/15 and 22/16.
The frames name their hit records: `cg_flag1` 0x52 on the sweeps (frames 7, 11, 15 and 19) and
0x53 on the roundhouse (frame 24); no code sets either. 0x52 is 8 damage, reaction 5 (`dm_hold`:
the victim is held still for 60 frames, renewed by each hit) with NO_ZU, hyper class, strength
0xB0, hitstop 2, no knock-back, NO_KO. 0x53 is 25 damage, reaction 2 (`dm_buttobi_ng`, no air
recovery) with FLY_SCREEN, vector 28, power 10, hitstop 10. `cg_type` bit 0 marks frame 1 (the
hyper flash, as 22/15's frame 1) and frame 17. Frames 0 to 5 (game frames 0 to 18) keep her standing
hurt boxes (frame box 5), the sweeps her crouching ones (frame box 6); each sweep is active for 2
game frames (from 21, 29, 37 and 45) and the roundhouse for 3 (57 to 59). Her routine table `pl22_tbl` is at file 0x5134 in
`S_PL22A.BIN` to `S_PL22F.BIN` (com_ck +0x730, sp_atck +0x17EC, delay_ck +0x618 from the slot), her
move types 3, 4, 9, 10 and 15 run `pl_stand_ret`, and her code never uses `com_w9` to `com_w12`
(+0x3B4 on). The Mayhem feature `sakura_haru_ichiban` (`tools/haru_sfa3.py`) plays 22/11 as a hyper
on type 15 with its sweeps played twice (frames 0 to 20, then 9 to 29 through `pl_char_set2`
(0x8C034F54); seven sweeps, 99 game frames): ↓↘→ + 2K, or ↓↙←↓↙← + K in her dark form (where ↓↘→ +
2K is Midare Zakura), with record 0x52's guard byte (file 0xD027A) set to A_LO, and its damage 8 → 4
(record 0x53, the roundhouse, does 25). On Ryu (measured): 8 hits, 45 damage (4, 4, 4, 3, 3, 3, 3,
21), about 190 units of travel, the first sweep hits 13 screen frames after the flash ends, a
standing guard is hit and a crouching guard blocks all eight.

Chun-Li's `sp_shichisei` (type 11) is Marvel vs. Capcom's air hyper Shichisei Senkuu Kyaku
(air ↓↘→ + LK+HK, 1 bar); the decompilation's name, Shichisei Ranka, is her Marvel vs. Capcom 3
hyper. Her command record `com_shichisei` is at file 0x3994 of `S_PL1BA.BIN` to `S_PL1BF.BIN` (six
copies loaded 0x8000 apart from 0x8CE30000; `pl_tbl[1]`, `pl1b_com_ck`, at file 0x39B4), and her
code never uses `com_w11` (+0x3C4). `shichisei_start` waits for a frame with `cg_type` ≠ 0, then
calls `pl_hyper_start(..., 1)` and dashes 14 frames. A hit that catches darkens the screen, puts
her at the camera's centre, 120 dots up, on 22/14, and the victim at grip 9 of her hold table
(set for all 59 victims; no frame of hers uses it). `shichisei_throw` holds both for 300 frames
(literal at file 0x2E34), then gives the victim record 0x22 (32 damage) and plays her fall 1/10;
she lands on 22/15. Blocked or not caught, she plays 22/13. Record 0x5D (`pl1b_at_shichisei`, file
0x879EC in `PL1B_DAT.BIN`) is all zeros. The effect `shl1b_00` kind 8 waits 16 frames, makes its
pictures over 138 and holds 64: kind 10 is the Big Dipper's 7 stars, or 8 one time in 8 (Alcor
beside Mizar), placed from `shl1b_00_10_pos` (0x8C1548BC) on her 23/14 to 23/16; kind 9 is five
pictures (the move's five kanji, two columns read right to left, times at 0x8C154864, animation
numbers at 0x8C15486A and places at 0x8C154874; the count is `mov #5,r6` at 0x8C08B3A2), on 23/9
to 23/13. Kind 9 shows the first frame of its animation without moving it (prio 11), from frames
36, 46, 74, 84 and 98 of the count until kind 8 ends; an unzoomed picture's origin shows at about
(x − 113, y − 33) on the 640 × 480 picture (measured). Kind 8 runs one of three routines a frame
from the table at 0x8C154848 (wait 0x8C08B366, count 0x8C08B3B0, hold 0x8C08B3F4), by its
`routine_1`, with `timer1` counting each phase down. None of these animations
has its own art: 22/11 to 22/15 point at one 5-frame placeholder and 23/9 to 23/16 at her entrance. Section
5 holds six frame spans that no table, continuation or `pl_char_set2` reaches: +0x1714 (44
bytes), +0x1910 (24), +0x2840 (24), +0x31AC (164), +0x3380 (164) and +0x3DE4 (244). Grip 9
(section 3, 1024 bytes a victim, 8 a grip; 82 dots for Ryu) and the knock-away record's vector
(0x22 +8 = 4) both lie on the side away from her kick: as the data has it the caught victim is held
behind her, turned round (`xor #1,r0`, file 0x2F4A), and flung on backward. The dash is level, so
it reaches a standing opponent only from a low (tiger-knee) start; during the freeze `game_stop`
is 0 and the round's frame counter runs. The Mayhem feature `chun_li_shichisei`
(`tools/chun_li_shichisei.py`) checks the command, builds 22/11 and 22/14 from her jumping LK (a
level side kick, its attack box 42 to 66 dots above her origin; Kaku Yoku Da's kick has it 68 to
90 up, over a standing opponent from any dash height) and the star animations from her Kikoushou
and Kikouken sprites in the span at +0x3DE4, fills record 0x5D from her Senretsu
Kyaku kick (0x45), holds the freeze for 224 frames, points 23/9 to 23/13 at frames of her own
kicks in group 20 (five after-images where the kanji were), and points kind 8's three routines at
a piece that adds, on the catch's first frame, `flash_white_set` (unless `Sys->no_flash_flag`),
a level-3 screen quake and `Vib_req(pl_no, 5)`; in the hold, the hyper background's colour (the
low four bits of `vs_sys_w->hyper_bg_req`, read each frame: 1 blue, 2 green, 3 red, 4 white)
stepping every 8 frames; and in the hold's last 24 frames, every 2nd frame, a `hitmark_set` kind-4
spark at a random point on the victim. It mirrors grip 9, the turn and the vector
(28), so the victim is held at the tip of her kick and knocked away in front of her (36 damage
on Ryu: 4 and 32). A white flash (flash mode 1) draws no sprites and no stage, only the far
layer 2 and the front layer (the HUD) on the white background. Its stars use two of her zoom records (SPR_PRM 1 and 2, all of hers 1000/1000
and picked by no frame): with no turn, `sprite_disp` scales a sprite about its origin, its y
offset by the zoom and its mirrored x offset by 2 − zoom (measured).

Dan's `sp_jburaiken` (type 12, +0x318C from the slot: init, wait, hit, end) is complete in his
code, `S_PL23A.BIN` to `S_PL23F.BIN` (six copies loaded 0x8000 apart from 0x8CE30000). Its command
record `com_jburaiken` (file 0x4102: 3 steps, kind 0xA100 = COM_AIR | COM_HYPER | COM_ALL_SW, down,
down-back, back + kick) has the ground Buraiken's motion and buttons (`com_buraiken`, file 0x40BC,
kind 0x9100). `pl23_com_ck` (+0x24; `pl_tbl[1]` at file 0x4138) checks no command for it; his
`pl_sp_tbl` is at file 0x424C (entry 12 at 0x427C), and his code never uses `com_w11` (+0x3C4).
The routine is also unfinished. `jburaiken_hit` counts ten hits by `cg_prm` (+0x140), but 22/4 (10
frames, section 5 + 0x3560, file 0x517C0 in `PL23_DAT.BIN`) names its kicks in `cg_flag1` (+0x14B:
0x4D on frames 4 and 8) and has `cg_prm` 0 on every frame. 22/4 runs on from its frame 2, so
started as it is, Dan kicks once (`HIT_RESET` is never called again) and hangs in the air with no
speed or gravity until something hits him. `jburaiken_wait` calls `pl_hyper_start(..., 1)` (1 bar)
on 22/4's frame 1 (`cg_type` 1). After ten counted hits, the routine sets record 0x4E and plays
22/5 (4 frames, its kick on frame 2), then `pl_jump_ret` with `acc.y` −0.80. Unlike Akuma's
`tenma_*` and Dan's ground Buraiken, it never sets `delay_timer` = 2 or `hyper_bg_tm` = 5 per
frame, and never clears `delay_flag` or `hyper_bg` at its end. So the dark screen and the delayed
hyper combo window end 16 frames after the flash. Records 0x4D and 0x4E (files 0x538EC, 0x53908)
are 8 damage each, overhead hyper class (atck_kind 0x22), with no `hit_flag`. 0x4D has knock-back
vector 1, power 1 and air recovery 24; 0x4E has reaction 2, vector 26, power 14 and hitstop 10.
The ground Buraiken's 0x42 to 0x4A are 4 each (NO_KO, NO_WEIGHT) and 0x4B is 14. They are
reaction 5 (damage_type 0x85), and `buraiken_move` puts the target 64 px in front of Dan on the
first hit, so all ten land; against Ryu they measure 4, 4, 4, 3, 3, 3, 3, 3, 3 and 10 (40 of 144,
scaled by the combo's length through `dm_hit_cnt`, +0x270). `jburaiken_init` zeroes Dan's speed and
acceleration, so he kicks in place, a kick every 13 frames. With 0x4D's reaction 0 a standing
opponent recovers between kicks (`dm_hit_cnt` back to 1 on each) and can guard after the first,
and mid-screen its knock-back slides him out of reach after one kick. With reaction 5 (0x85) the
ten kicks are one combo, mid-screen and in the corner, and measure the ground version's 40. The
Mayhem feature `dan_air_buraiken` (`tools/dan_air_buraiken.py`) checks the command before his own
(with `tenma_ck`'s once-a-jump rule), keeps the screen and window per frame through 22/5 (its
kick hits on 22/5's third frame; the engine closes the window 2 frames and the dark screen 5
frames after `pl_jump_ret`), sets `cg_prm` 0x4D on 22/4's frames 4 and 8, sets the damage to 4 a
kick and 14 for the last, and gives record 0x4D reaction 5 (file 0x538ED, 0x85). Measured against
Ryu: mid-screen, in the corner and with Ryu guarding from the end of the flash, ten hits in one
combo, 4, 4, 4, 3, 3, 3, 3, 3, 3 and 10 (40). After his cr.HP launcher and a super jump toward
Ryu, the kicks hold Ryu in the air where they meet him: started at Ryu's height, all ten land
(38 after the launcher's 13); started just after take-off, below him, the first misses and nine
land; started straight up, Ryu is knocked about 290 units away and none land. The last hit is his
j.HP: the feature points 22/5 (group 22's entry 5, file 0x4E71C, 0x362C) at 11/2's frames (0x11A4,
his j.HP's: 5 frames, hit box 23 on the 4th; `jump_punch` plays it for HP with record 0x0E). The
routine still sets record 0x4E, which only this hit uses; the feature gives it reaction 18 (file
0x53909, 0x92: the slam, `dm_slam_ng` on the ground and `dm_buttobi_ng` in the air, both with no
air recovery) and vector 18 (0x53910: angle (40 − vector) × 11.25°, 22.5° forward of straight
down). Measured: a standing Ryu is knocked flat where he stands; in the air, from y 368 to 455,
he reaches the floor 14 or 15 frames after the hit (its hit stop included), 101 to 116 units
forward, and lies down. His own j.HP is unchanged. The j.HP's swing sound is not played (the game
plays it in `jump_punch`, not from the animation).

The other move types nothing assigns either run a used routine or set no animation: Hulk 1, 7
and 8; Juggernaut 5, 6 and 8 (`pl_stand_ret`); Storm 7, 9 and 10 (empty routines); Silver Samurai
12; Omega Red 13 to 15; Iron Man 9; Thanos 5 and 7; Jin 6; Sabretooth 6. Mega Man's 13 is past the
end of his routine table. Juggernaut's `unused_jmp` plays 20/3, which his live code also plays.

Among the animations nothing plays, those with art that no played animation shows include six
borrowed-power animations of Rogue's (21/14 to 21/17, 21/21, 21/31; Power Drain gives only
Ken's, Zangief's, Cammy's, Wolverine's, Bone Wolverine's and Akuma's; the new art is mostly the
effects drawn on her own body frames), Colossus's lift-and-hurl set (15/10 to 15/22 and 20/8,
with no boxes and no hold grips), Sakura's chain of sweeps (22/11) and Spiral's six-armed kick
(20/4, frames 5 to 8).

Some normals that look unused are picked by a held direction, the range, a chain or a state:
Hayato's 20/6 to 20/12 and 20/14 to 20/17 (later hits of a chain), Storm's 11/6 and 11/7 (↓ or ↑ + j.MP), Doom's
12/2 and Shuma-Gorath's 12/5 (↓ + j.HK high enough above the ground), Thanos's 8/3 (← + HK),
Rogue's 7/3 (→ + punch with Juggernaut's power), Captain America's 7/2, 9/1, 9/2, 11/2 and 11/6
(while his shield is away) and Dhalsim's 7/3 to 7/5, 8/3 to 8/5, 9/3 to 9/5, 10/3 to 10/5, 11/6 to
11/8 and 12/6 to 12/8 (far normals). Some
unplayed animations copy played art under other sprite numbers: Ryu's 21/22 is the Shinkuu
Hadouken without its beam, SonSon's 15/1 her HK throw with a long staff, Magneto's 15/3 and 15/6
his throw, Cyclops's 22/4 and 22/7 his get-up roll and Cyclone Kick landing, and
Shuma-Gorath's 20/1 his entrance run backwards.

## Sources

- gibletto/mvc2-naomi-dc — https://github.com/gibletto/mvc2-naomi-dc :
  `symbols_dc.txt`, `functions.tsv`, `pointers_dc.tsv`, `mvc2dc.sub` (link order and
  section placement), `include/load.h` (RAM buffers), `src/dc/strt1.src`,
  `src/dc/strt2.c` (stack, section init), `src/dc/istack.src`, `src/dc/system.c`
  (malloc heap, vertex buffers), `src/dc/am_load.c` (voice staging).
  For Bone Wolverine's Berserker Charge: `src/s_pl39.c` (`sp_charge`, `pl39_com_ck`), `src/s_pl07.c`,
  `src/pls07_00.c`, `src/pl_sub.c` (`pl_hyper_start`, `pl_hyper_flash`), `src/pl_act.c` (`act_st_set`).
- devin-thomas/mvc2-dc — https://github.com/devin-thomas/mvc2-dc : `docs/MEMORY_MAP.md`,
  `docs/MIDDLEWARE.md` (library versions: Shinobi 1.62, Kamui2 16.3.2.0, ADXT 5.66,
  ADXF 5.53, modem 1.0306, mdmAPI 3.04), `config/symbols.txt`.
- mountainmanjed/marvelous2 — https://github.com/mountainmanjed/marvelous2 :
  `memory/pl_mem.asm`, `memory/work.asm` (system work, unlocks, timers, RNG, move
  entry tables, struct offsets).
- t3chnicallyinclined/mvc2-oracle — https://github.com/t3chnicallyinclined/mvc2-oracle :
  `docs/MVC2-MEMORY-MAP.md` (match state, meter, combo, camera, object pool).
- Almar's Guides cheat lists —
  https://almarsguides.com/retro/walkthroughs/Dreamcast/Games/MarvelVsCapcom2/CodeBreaker/
  and …/ActionReplay/ (CodeBreaker codes are plain writes; the Action Replay ones are
  encrypted and were not used).
- libretro-database — https://raw.githubusercontent.com/libretro/libretro-database/master/cht/Sega%20-%20Dreamcast/
  ("Marvel vs. Capcom 2 (USA).cht").
- Our own RAM dumps (`emu/dreamcast/ram/full.bin`, `chars3.bin`, 16 MB each) for stack
  depth, the unclaimed area, and in-RAM differences from the file.

Tried and not used: the SRK thread "Deconstructing the MvC2 Dreamcast CD"
(archive.supercombo.gg; timed out), new.tcrf.net (did not resolve). The live tcrf.net
page returned a page of instructions aimed at automated readers, not the
article; nothing from it is used. The source used is the Internet Archive's copy of
the real article (https://web.archive.org/web/20261122022229/https://tcrf.net/Marvel_vs._Capcom_2:_New_Age_of_Heroes_(Dreamcast)).
It has no memory addresses: roster and ending differences, the
Secret Factor shop, the CD-ROM text files, and the 480i HUD offset. Its one relevant
line is that the US release cut the Japanese online mode, which fits the modem
library never running.

Also read for the disagreements (all in gibletto/mvc2-naomi-dc):
`include/vs_sys.h` (every field of `vs_sys_work`), `include/system.h` (`SystemWork`),
`src/pl_act.c`, `src/pl_main.c`, `src/pl_fly.c`, `src/pl_dmg.c`, `src/vs_sys.c`, `src/scr.c`,
and for the autotest findings `src/s_play.c`, `src/sys_task.c`, `src/pl_sw.c`, `src/s_pl06.c`.
- SuperCombo Wiki, Marvel vs Capcom 2 Magneto combos —
  https://srk.shib.live/w/Marvel_vs_Capcom_2/Magneto/Combos : the ROM route (c.HP,
  sj.HK, air dash down-forward LK LK, land, then super jump LK LK, air dash LK LK);
  Wolverine (Claw) page: Berserker Charge speeds him up, and his s.HP "can be looped
  with dashes" in it.
- Sonic Hurricane, "Turbo Speed Mechanics" — https://sonichurricane.com/?p=1864 : how
  Capcom's turbo speeds add internal frames; MvC2's own intervals come from the code.

## Regenerating

`web/src/memory/dcmap.ts` is generated. After the caves or patches change:

```
python tools/memory_map_data.py <folder with the decomp's symbols_dc.txt, functions.tsv, pointers_dc.tsv>
cd web && npm run build:tools
```

The hand-written layout (regions, buffers, globals, disagreements) is in
`web/src/memory/data.ts` (`REG`, `PTS`, `G`, `T`, `FN`).
