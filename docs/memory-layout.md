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

## What is new compared with what the code already knew

Before this pass the map had nine broad regions and our own notes. Now:

1. **Exact section boundaries** (table above) instead of "code / library + caves /
   data / work RAM / heap". The old "heap (not mapped)" at 8C28A000–8C420000 was wrong:
   it is the rest of B, then B$32 and BSG, then about 800 KB that nothing claims.
2. **Every routine's module** (`MODS`, 724 modules) and **every named variable**
   (`DSYM`, 542 names) from the decomp, drawn when zoomed in.
3. **The high-RAM buffers** from `include/load.h`: what was "not mapped" (8CC00000–8CE30000)
   and "high RAM" is now a dozen named buffers plus markers for read-ahead areas.
4. **Stacks and heap**: main stack 8C00C000–8C00F400 (filled with "SEGA" at boot; our
   dumps show at most 1,864 of 13,312 bytes used), interrupt stack 8C1C9E00–8C1CBE00
   (about 1,000 bytes used), malloc heap `syMallocInit(0x8CE2A020, 0x4800)`.
5. **Decomp names on our rows**: 22 globals, 4 tables and 38 routines now give their decomp
   name (Globals / Code & tables tabs).
6. **Where our patches change the file** (`PATCHED`, 78 runs by feature and routine) and
   **what each cave overwrites** (`CAVEX`: the library routines, any pointers in, and
   which pieces were play-tested there).
7. **New globals** from cheat codes and other projects: shop experience/points
   (8C212C3C/3E), unlock flags (8C268270/278/291), select unlock bits (8C28C420…),
   frame skip (8C289620), round timer (8C289630), combo counters (8C289670),
   stage number (8C26A95C), object pool (8C26AA54, 256 × 0x1D0), move entry tables
   (8C289BD8 + 0x80 × slot), RNG (8C16BC2C). Unconfirmed ones are marked as guesses.

What the code already had and the sources confirm: the character structs (8C268340,
0x5A4 × 6, in the order P1 1st, P2 1st, P1 2nd, P2 2nd, P1 3rd, P2 3rd: the
CodeBreaker health codes at struct + 0x420 agree), pads, the game struct pointer,
the frame counter (SystemWork + 0x10), the camera (scr_work), the hit lists, the battle
state block (vs_sys_work), the data slots (side × 3 + position, as load.h's
PL0..PL5_DATA_ADRS) and code slots (S_PL_ADRS, 0x8000 apart), and the jump tables.

## The caves, re-checked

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
- The modem caves are still not tripwire-tested block by block (as `caves.py` says).
  The 2026-12-05 tripwire build put stubs on 10 modem-library functions and none
  tripped, but that did not cover every block in these ranges.
  The 2026-12-11 RAM tripwire tests (below) covered every block of all nine ranges
  through the attract, the menus, the shop, VMU, arcade fights, training and 2P
  versus: none ran.

## Disagreements (and how they came out)

| Address | We say | Other source says | Notes |
|---|---|---|---|
| 8C0EFDC0 | (Globals) "darkening object" struct | decomp: routine `hyper_ef_set` | It is code that **makes** the object; `universal_cancel` and `speed_up` describe the object's fields. Moved to Routines. |
| 8C0526D6 | "air physics" | decomp: `pl_guard_req_ck` | **Settled: the decomp is right**; the map's old name was wrong. It is the proximity guard check: in the air (+0x1F9 == 2) it goes to the air version; else combo reset, heavy armour / no-guard timer refusals, then back held near an attack (0x8C0529EC) starts action 0x12, the guard. `wall_jump` ("the guard check") and `storm_captured_guard` ("proximity guard") already read it that way, so no feature relied on the wrong name. |
| 8C05ACF8 | "air dash routes" | decomp: `pl_fly_start` | **Settled: both right.** Action 0x1A's handler is the decomp's `act_air_dash`, which calls `pl_fly_start`: Capcom names air-dash starts `fly_start*`. It routes by character (Morrigan, Spider-Man, Venom, Tron, SonSon, Omega Red their own; Rogue; Doom/War Machine/Iron Man; Storm/Magneto/Dhalsim; Blackheart; the rest `fly_start`). |
| 8C289608, 8C289614 | "darkening owner/state" | decomp: `vs_sys_work.team_w[0]`, `team_w[1]` | **Settled: the map was wrong.** They are each side's three characters, the point first; `universal_cancel` itself reads them as the point characters. |
| game block +0x80 | "combo counter" | decomp: `hit_cnt` | **Settled:** attacks that hit this round, +1 for the attacker in every `pl_damage`; it does not reset per combo. The combo on screen is `combo_total` (+0x4E, 0x8C28963E). `custom_combo_hits` bumps +0x80 the way the game does, so it is unaffected. mvc2-oracle's "combo" 0x8C289670 is this field. |
| 8C0F047C | "glow" | decomp: `Timer_Gauge_Set` | Compatible: an aura object with a timer. |
| 8C053C8E | "in-air guard" | decomp: `sjump_ck` | Consistent (super jump check refuses in the air). |
| stage | 8C26A95C (decomp `stage_no`, marvelous2) | 8C289638 (mvc2-oracle) | **Settled:** 8C289638 is `vs_sys_work.game_mode`, copied from `stage_no` when a fight starts (8 marks the boss); the stage itself is `stage_no`. |
| camera | 8C26A518 (`scr_work`) | 8C1F9CD8 (mvc2-oracle) | **Settled: both right.** 8C1F9CD8 is scr.c's own `eye_now` (x, y, z), copied into `scr_work.eye[0]` (`scr_eye_x_set`). Around it: `scr_pl1w/scr_pl2w` 8C1F9CD0, `target_now` 8C1F9CE4, `target_ang`, `eye_ang`, `quake_size` 8C1F9D08. (The decomp has no symbols for file variables; they are placed by the code that uses them.) |
| frame counter | 8C268250 (SystemWork + 0x10) | 8C3496B0 (mvc2-oracle) | **Mostly settled:** 8C268250 is `system_timer` (every vertical blank) and 8C26825C `game_timer0` (every game frame). 8C3496B0 is in the library variables, after `syIntChkDump`'s regs, and no code names it: a library's own count, still unconfirmed. |
| other mvc2-oracle names | match_sub_state 8C289621, in_match 8C289624, round_counter 8C28962B, stage_anim_timer 8C1F9D80 | decomp | 8C289621 is `speed_cnt` (counts down to the next extra frame of the game speed); 8C289624 `be_cnt[0]` (side 1's players in the fight); 8C28962B `slow_step` (the slow-motion frame count; fights played is `round_cnt`, 8C289635); 8C1F9D80 is a variable of the sprite and font code (`col_send`, `font_tex_load` use it), not a stage timer as far as the code shows. |
| 8C1F9D88 | "draw flags" | decomp: no name (`str_now`/`font_str` + 0x5E4 is just the last name before it) | **Settled enough:** a variable of the sprite code (`sprite_put`, `sprite_set_put`, `sprite_disp`, `font_tex_load`), consistent with our reading. |
| caves.py "network glue" 8C18BB2C | modem glue | decomp | Its first ~0x228 bytes are Shinobi's unused `pdVib*` routines (dead: only called from each other). The range is fine; the label is loose. |
| devin-thomas/mvc2-dc | — | data at 8C140000 vs 8C150000, image end 8C1CA499 | Internally inconsistent; the decomp's tables give D at 8C143C00 and the end at 8C1C9D99. |

## Open questions

- 8C3539C0–8C420000 (about 800 KB): the 2026-12-11 play tests never saw it written in
  any mode played, and nothing on the disc points into it. Treat it as free RAM; the
  first feature that uses it should still keep a check (a write of nonzero at boot,
  say) in case a mode we didn't play touches it. The only word in 1ST_READ.BIN
  naming it is the library section table's end of BSG (0x8C1C3F54/58 = 8C3539C0).
  The other 30-odd matching words are packed table bytes (`nlli_transl_line`'s data),
  pixel data (`shadow_ofs_tbl`) or parts of instructions, and the character code files
  (S_PLxx) have none.
- Modem caves: tripwire-tested through every mode played (below). `caves.py`'s comments
  still say they aren't; update them if the user agrees the test is enough.
- The move entry tables at 8C289BD8 have no decomp name (between `bg_ang3` and the next).
- 8C3496B0: which library's counter?

## Play tests (2026-12-11)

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
- **Results:** the same as run 1. The unclaimed RAM was never written, no tripwire was
  hit, no cave byte changed, and the stacks went no deeper (1,864 and 488 bytes).

In both runs the game mode byte (gs + 0x4C, 0x8C26828C) was 2 in training, 1 in
2P versus, and 0 and 7 in the single-player fights. Before a mode starts it follows the
mode menu's cursor.

**Not covered:**
- Code that runs in the first moments after 1ST_READ.BIN loads, before the tripwires
  go in. Only the five boot constructors, which are outside the caves, are known to
  run then.
- A read of a cave's bytes as data would only show if the game misbehaved, and the
  user saw nothing odd.

## Sources

- gibletto/mvc2-naomi-dc — https://github.com/gibletto/mvc2-naomi-dc :
  `symbols_dc.txt`, `functions.tsv`, `pointers_dc.tsv`, `mvc2dc.sub` (link order and
  section placement), `include/load.h` (RAM buffers), `src/dc/strt1.src`,
  `src/dc/strt2.c` (stack, section init), `src/dc/istack.src`, `src/dc/system.c`
  (malloc heap, vertex buffers), `src/dc/am_load.c` (voice staging).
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
page returned a page of instructions aimed at automated readers instead of the
article; it was ignored and nothing from it is used. The Internet Archive's copy of
the real article (https://web.archive.org/web/20261122022229/https://tcrf.net/Marvel_vs._Capcom_2:_New_Age_of_Heroes_(Dreamcast))
was read instead. It has no memory addresses: roster and ending differences, the
Secret Factor shop, the CD-ROM text files, and the 480i HUD offset. Its one relevant
line is that the US release cut the Japanese online mode, which fits the modem
library never running.

Also read for the settled disagreements (all in gibletto/mvc2-naomi-dc):
`include/vs_sys.h` (every field of `vs_sys_work`), `include/system.h` (`SystemWork`),
`src/pl_act.c`, `src/pl_main.c`, `src/pl_fly.c`, `src/pl_dmg.c`, `src/vs_sys.c`, `src/scr.c`.

## Regenerating

`web/src/memory/dcmap.ts` is generated. After the caves or patches change:

```
python tools/memory_map_data.py <folder with the decomp's symbols_dc.txt, functions.tsv, pointers_dc.tsv>
cd web && npm run build:tools
```

The hand-written layout (regions, buffers, globals, disagreements) is in
`web/src/memory/data.ts` (`REG`, `PTS`, `G`, `T`, `FN`).
