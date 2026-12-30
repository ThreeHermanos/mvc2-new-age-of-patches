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
| game block +0x80 | "combo counter" | decomp: `hit_cnt` | Attacks that hit this round, +1 for the attacker in every `pl_damage`; it does not reset per combo. The combo on screen is `combo_total` (+0x4E, 0x8C28963E, for side 1; +0x50 for side 2; measured). `custom_combo_hits` bumps +0x80 the way the game does, so it is unaffected. mvc2-oracle's "combo" 0x8C289670 is this field. |
| 8C0F047C | "glow" | decomp: `Timer_Gauge_Set` | Compatible: an aura object with a timer. |
| 8C053C8E | "in-air guard" | decomp: `sjump_ck` | Consistent (super jump check refuses in the air). |
| stage | 8C26A95C (decomp `stage_no`, marvelous2) | 8C289638 (mvc2-oracle) | 8C289638 is `vs_sys_work.game_mode`, copied from `stage_no` when a fight starts (8 marks the boss); the stage itself is `stage_no`. |
| camera | 8C26A518 (`scr_work`) | 8C1F9CD8 (mvc2-oracle) | Both are right. 8C1F9CD8 is scr.c's own `eye_now` (x, y, z), copied into `scr_work.eye[0]` (`scr_eye_x_set`). Around it: `scr_pl1w/scr_pl2w` 8C1F9CD0, `target_now` 8C1F9CE4, `target_ang`, `eye_ang`, `quake_size` 8C1F9D08. (The decomp has no symbols for file variables; they are placed by the code that uses them.) The fight camera (`scr_mode_move`): across, the goal follows a point more than 200 units from it, or the midpoint with the points more than 400 apart, and the eye moves 1/8 of the way a frame; up, the goal is 95 plus how far the higher point's top (y + size_top × 2.142857) is above 350, 1/4 of the way a frame, kept within 95–900 (traced: the top is y + 205 for a launched Ryu, y + 310 for a launched Magneto; the rule matches eye_now to under a unit a frame); a FLY_SCREEN hit (damage_type 0x20) makes it follow the flown point alone (1/2 across). The stage's ends are ±1280 units (`stage_left`, `stage_right`, scr.c) and `scr_x_limit` keeps the eye 320 inside them; `pl_wall_ck` (pl_sub.c) holds each fighter within 285 units of `eye[0].x` (293.3 with `wall_wide_timer`), setting `wall_flag`, so the two points are at most 570 units (342 dots) apart. `wall_ng_timer` turns the check off: 2 each frame of a snapback's flight on to the change (`dm_snap_move`) and of a knock-away (`dm_away_move`), 18 for the partner coming in (pl_team.c). The traced eye holds still while a snapped point flies off. The traces put Ryu's knockdown place, −310.1 units, where the explorer's scenes have −40 dots; the eye there is on him (cam_x −310.1, cam_y 95) from frame 1 on. |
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
- **The input refresh runs for the point only.** 0x8C04FC20 is called by the frame
  routine (through 0x8C0477F4) for the point fighter and by the tag-in routine
  (0x8C04F2DA) for the one coming in. A fighter leaving on a tag, or on screen as an
  assist, doesn't run it. team_no (+0x411) changes as the tag starts (`pl_team.c`
  `change_tag`). Measured with Custom Combo's timer, which counts in a hook on this
  routine: it stops on the frame Ryu leaves point.
- **Every way off point changes team_no** (+0x411: 0 the point, 1 or 2 a partner): a tag,
  a TAC (Marvelous Mayhem's air tag, the game's own tag), a snapback, a variable counter, a
  knock-out (the knocked-out point gets 2, the incoming partner 0) and the end of Variable Cross (not when a win ends it: the point stays). Custom Combo ends on each (`tests/autotest/test_custom_combo.py`,
  "off point").
- **Training's no-knock-out flag** is `Sys->no_ko_flag`, byte +0xA6 of the struct that
  0x8C26823C points to (`dm_data_set` leaves 1 life when it is set). Written 0 once, Training
  knocks out like a match (measured: Ryu at 1 life was knocked out and Ken came in).
- **A partner that plays from the point's controller is on point for its own frame** (`tools/partner_play.py`, used
  by Variable Cross, by Always Escape Win Poses after the win, and by Tandem Attack, which writes the input itself):
  team_no 0, the same as the point's, so in that frame two characters of the side have
  team_no 0. Outside it the partner has its own team_no again.
- **Variable Cross keeps the point's hyper_bg (+0x327) at 4** for its whole length: its start
  is a team hyper combo's (`pl_hyper_start`, team_type 4, which sets hyper_bg 4), and
  each frame Variable Cross sets hyper_bg_tm (+0x328) to 5, so the frame routine's countdown
  (0x8C0479BE) never clears it. A hyper combo started during it sets its own value.
- **The hyper combo flash ends the freeze it started**: the flash effect calls `pl_hyper_stop_clr`
  (0x8C050FE0) when it is over, about 45 game frames in, and that clears game_stop (`vs_st` +6). A freeze
  longer than the flash has to keep that call from doing anything (`tools/tandem.py`, whose freeze is
  135 frames, or 270; measured).
- **A jump's sideways speed is limited per character** (`pl_jump_move`, `jump_limit_tbl`): a larger spd.x is
  cut to the limit, so a character can only be carried further in the air by moving pos.x (measured).
- **A player is held inside the screen** by `pl_wall_ck`, at 285 dots either side of the camera's centre.
  The timer at +0x1F4 (`wall_ng_timer`) turns that off while it runs, so a character can start off screen.
- **A charge is counted by one routine**, `com_tame_ck` (0x8C055066), for every charge move. Answering "full"
  there on the charge's first frame gives a move with no charge (measured: Guile's Sonic Boom and flash kick).
- **A held first direction goes stale for one frame at a time** (`com_nml_lever` 0x8C054EE2, reached through
  `com_nml_jmp` 0x8C14EB3C): a motion starts when its first direction is seen and is dropped when its timer runs out,
  then starts again on the next frame if the direction is still held. With down held from a crouching attack, a
  motion whose last down frame is the one it is dropped on doesn't come out (measured: Ken's c.HP into tatsu;
  Tandem Attack keeps the first direction fresh for its partner).
- **A landing can be cancelled at once** (`act_land`, action 4): into an attack, a special, a dash, a jump or a
  crouch, with no wait for its animation. An attack in a normal jump that touches just above the ground still takes a
  chain in the air, and the landing cuts that short (`tandem.landing` keeps such a press for the ground).
- **A recorded pad plays back like live hands if hit stop is left running** (`tandem_timed`): given Ken's stick and buttons
  frame by frame, s.LP to s.HP, c.HP to Tatsumaki and c.HP to a super jump connect at the same press gaps as for a point
  character (measured: 11 gaps each, 2 to 28 screen frames). With the playback held still during his hit stop, most of the
  gaps that connect live miss. The game reads presses in a hit stop too (`pl_stop_now`).
- **A launcher's jump cancel** (`pl_sjump_set`, `pl_com.c` 228) needs the move to have hit and not been blocked,
  the opponent already in the air, and up in `pl_sw_new` on a frame the move can be cancelled. The hit stop
  comes first, so up has to be held through it (measured: Ken's c.HP).
- **Stun per hit** (Ryu on Ryu, the meter of 40 that infinite_rework gives): s.LK 4 to 5,
  c.LK 2 to 5, Hadouken 0. Twelve c.LK hits empty the meter. One s.LK keeps Ryu in hit
  reaction for 17 frames.
- **Ruby Heart's kick specials, one at a time** (`s_pl13.c` 214-241): Fantome (↓↙← + K)
  is refused while a Fantome or Mille Fantomes is out (`fantome_shot_flag`,
  `mille_shot_flag`), and Sublimation (↓↘→ + K) while a Sublimation is out
  (`sublimation_shot_flag`). Both are made by `shl13_00_set` (0x8C07A428), a creator with
  17 call sites. Fantome's hit puts Ruby herself in hit stop; Sublimation's 3 hits don't
  (measured).
- **Ruby Heart's flight turns** (Schwarzaile and her hyper flight, `s_pl13.c` `schwarz_fly`,
  `schwarz_next`, `flammeile_next`): a turn takes a new punch press (`pl_now_lvbt` +0x348 or
  `pl_stop_now` +0x352), and none comes in the flight's first frames: from its timer (+0x1C)
  at about 22 on, the timer starting near 30. The turn's index (+0x23) is the held stick and
  buttons, `pl_new_lvbt` (+0x340) shifted right by 10 (S_PL13 0x1D28 and 0x2B16), unmasked,
  so a held Start (0x8000) adds 32. Up-forward then gives 41, not 9: the speeds come from past
  the 16-entry tables (schwarz_spd, file 0x4424, flammeile_spd, 0x45E4) and the flight stops
  climbing (measured). `ruby_heart_flight_start` masks the index to the stick (`and #15`).
  On the disc, Schwarzaile's rows 32 to 38 are the hyper's computer turn table
  (`flammeile_auto_tbl`) and rows 39 to 47 are addresses, read as floats near 0: Start with
  up-forward (41) gives a speed of 0, and Start with down-forward (37) gives animation -33,
  which, as the Uint8 `routine_3`, asks for 21/226, an animation she does not have.
- **Dan's taunts** (`s_pl23.c` `chouhatsu_init`): a table by stance picks the animation and the
  meter: standing 21/14 and 24, crouching 21/15 and 24, air 21/16 and 8. The crouching row is never
  read, because `pl_chouhatsu_ck` (0x8C054DA0) sets everyone but Servbot to standing (at 0x8C054E4E)
  as it accepts a taunt on the ground. Nothing else plays 21/15, though its pictures (137, 138) also
  end his rolls. The air taunt needs `spd.y` at 0 or above, so it works on the way up only. The
  Mayhem patch `patches/dan_crouching_taunt.patch` leaves Dan's stance alone too: down and the taunt
  plays 21/15 with stance 1, and he ends it crouching if down is still held (measured). Standing HP
  of Sentinel and Magneto hits his standing taunt and passes over the crouching one (measured).
- **Taunt cancels** (`pl_chouhatsu_ck`, `sp_ok_hyper_ck`, `act_st_set`): a taunt starts like a
  special, out of a normal through `sp_ok_ck`, and as a special act sets `cancel_timer` (+0x27A)
  to -1. A hyper combo may then cancel it on the frames whose attack phase (+0x14A & 0xE0) is
  0x80. Six taunts have such frames: Psylocke 20/5, Chun-Li 20/7 (its first 21 frames), Sakura
  20/0, Jin's charged 20/7, Rogue 20/22 and Silver Samurai 21/37. Measured: all six cancel into
  a hyper combo, and Akuma's taunt, with no such frames, does not. The same attack phase asks
  for proximity guard: an opponent holding back near a taunting Rogue blocks though her taunt
  has no attack box (measured), as with Storm's captured poses (`storm_captured_guard`).
- **Taunt knockouts** (`pl_dmg.c`, HIT_DATA +0x12 `hit_flag` 0x20 `NO_KO`): Chun-Li's (record
  0x56) and Sakura's (0x3C) taunt hits leave 1 vital. Psylocke's (0x31), Jin's charged swing
  (0x4C) and Servbot's plane burst (0x7B) can knock out, a hit doing at least 1 damage. Measured
  in Versus (vital +0x420 poked to 1 and 2): Psylocke's taunt knocks out Jin, Servbot's plane
  burst knocks out Akuma, and Chun-Li's taunt leaves Sakura at 1. Training's `no_ko_flag` stops every knockout.
- **Taunt chip** (`pl_dmg.c` `guard_ef_set`): every taunt hit record is a special (+2 `atck_kind`
  0x10), so a guarded taunt hit takes the damage over 8 (at least 1) and can knock out. Chun-Li's
  (0x56) and Sakura's (0x3C) also carry `NO_CHIP` (+0x12 0x02) and do nothing through a guard.
  Measured in Versus: Jin's fully charged taunt knocks out a Jin at 1 vital, guarding or not.
- **START and the win pose** (`vs_sys.c` `pl_win_end_ck`, 0x8C046C8A): every win pose asks it each
  frame. START ends the pose and gives control back until the fade when the win was a KO, the winner
  is alone on the screen (`be_cnt` 1) and `win_wait` (+0x326) is 0. It never does after a win on time
  (`time_over` +3), with a partner on the screen, against Abyss, with the ending due (`ending_flag`)
  or under the one-character rule. The first two are measured, the rest read from the code. A pose
  that ignores START writes 0xFF to `win_wait` each frame. Measured over all 56 characters with START
  held: Morrigan's with Lilith, Felicia's cat, two of Sakura's, Cammy's with M. Bison, two of
  Sabretooth's with Birdie, Captain America's eagle, two of Mega Man's, three of Roll's, M. Bison's
  vanishing, Marrow's cracked screen, Jill's smoke and B.B. Hood's money never let go. Rogue's leap
  lets go as she lands, Tron's walk as she stops. The pose is picked by the buttons held or at random
  (`Krnd0` 0x8C1F9D7C, `Krnd1` 0x8C1F9D7D).
- **The time after a win**: `vs_timer` (+0x12, 0x8C289602) starts at 130 as the win pose begins
  (`vs_st` 6) and counts down to the fade. The Mayhem feature `escape_win_poses`
  (`tools/escape_win_poses.py`) adds 450 when START frees a side, 6 seconds at the default speed.
  It sets the point's `win_flag` (+0x1F8) bit 0x80, the mark the game's own START leaves, and
  `pl_win_end_ck` reads that bit ahead of its other rules. After a win on time the loser takes a hit
  reaction and no damage counts, and in a draw on time each side needs its own START (measured).
- **Small stun** (`pl_dmg.c` 359, `dm_data_set`): a hit's stun is its hit data +4
  (`piyo`) plus a random 0 to 2, and none at all when +4 is 0, as for almost every
  special. With a stun under 20, a meter (+0x1E1) at the stun or less, but not at 1, goes
  to 1 (the next hit dizzies). Otherwise, unless dizzy-proof (+0x1DF, +0x1E0), the meter
  loses the stun, to 0 at least. At 0 the stun pop starts and the meter refills (40 with infinite_rework) the
  same frame (measured: +0x233 = 3), so a watch every frame never sees the 0.
- **A command record's special number** (+4 of a record for the command reader
  0x8C054E58, `com_nml_ck`): the reader passes the record at once when a computer player
  has picked that number (`cpu_sp_flag`, `cpu_sp_no`, `pl_com.c` 574). 0x7E is in no
  character's records.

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
- **Which guard check a hit gets (0x8C0528DA, r4 = character).** The hit routine asks it at
  0x8C05608E. 1 is the ordinary check (0x8C056920): on the ground, in the air guard (action
  0x13), in a super jump (+0x1FC) and in some other air states. 0 is 0x8C056A02: a normal jump,
  and anyone with +0x202 & 0x80, +0x1F0 or +0x411 set. It doesn't say whether a character is in
  the air. +0x1F9 == 2 does.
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
- **Air normals that end the super jump.** In the air, `atck_type_set` (`pl_act.c` 207)
  makes an attack type 1 in a normal jump and 2 in a super jump (`sjump_flag`, +0x1FC,
  2 through a super jump). Type 1 goes through `jump_atck_ck`, which needs a punch (low
  nibble) or kick (high nibble) left in `jump_atk_cnt` (+0x1D6; a normal jump starts at
  0x11) and no air special or air guard used. Type 2 skips it. `pl_guard_ok` (`pl_act.c`
  780) uses the same test, so it also gates air guard. `act_sjump` doesn't set
  +0x1D6. These air normals clear `sjump_flag` and take the kick nibble (or mask it to
  0), so a character still in the air afterwards is in a normal jump with no air normals
  (decomp, each `s_plXX.c` `jump_kick` unless named):
  - left in the air: Morrigan ↓ + HK and Wolverine / Bone Wolverine ↓ + HK (from high
    enough) after a hit or block (they bounce); Doom's j.HK in any direction and ↓ + HK
    after a hit, a block or the screen edge (it also clears `fly_flag`); Jin's plain
    j.HK in any direction, every time, at the end of the move; Dhalsim's ↓ + HP
    (`lever_atck0_start`, 0x8CE31426) and ↓ + LK/MK/HK (`lever_atck1_start`,
    0x8CE3158A, S_PL25A-F at 0x8CE30000) when their timer (40; 88/96/128) runs out
    before the ground. Measured on Dhalsim: from a super jump his ↓ + HP ends in the
    air after a hit or a block (action 3, y about 98) with +0x1D6 at 0, and a j.HP
    pressed then gives nothing until he lands; from a normal jump +0x1D6 goes 17 → 16.
    With Permanent Unfly (`dhalsim_dive_unfly.patch`) both dive starts set +0x1D6 =
    0xFF when +0x1FC is still set (a super jump): after the ↓ + HP, hit or blocked, a
    j.HP comes out before he lands (measured); from a normal jump they leave +0x1D6 as
    it was (↓ + HP 17 → 16, ↓ + LK 17 → 1).
  - always to the ground: Zangief ↓ + LP (`jump_punch`), Anakaris ↓ + K and → + K, Rogue
    ↓ + HK (`jump_atck`), Hayato ↓ + HK, Shuma-Gorath ↓ + HK, War Machine and Iron Man
    ↓ + HK (both clear `fly_flag`), Thanos ↓ + HK (`jump_atck`), Jin ↓ + HK.
  - Chun-Li's ↓ + HK stomp clears it only on contact (`s_pl1b.c` 842) and then sets
    +0x1D6 = 0x11 and `jump_com_cnt` = 0 (861): a fresh normal jump.

  Other code that clears it or sets +0x1D6 is a special, a hyper, a ground move or
  shared code: Wolverine's Drill Claw (`drill_fall`; on a whiff or block +0x1D6 = 0),
  Spiral's teleport landing (`tele_land`, 0x11), an air throw escape (`act_escape`,
  `pl_act.c` 1607, 0x11), `dm_curse_jump_set` (`pl_dm.c` 1304), Zangief's
  `russian_jump`, Felicia's `tjump_init`. Both of Dhalsim's dive starts zero +0x5C and
  +0x60 and then set both again on every path.
- **Berserker Charge** (Wolverine, down, down-forward, forward + LK+HK, action 0x1D)
  sets +0x200 = 1 and +0x3EA counts down from about 453. In the corner, sped up:
  s.HP leaves him +5 (free 23 frames after the hit, the victim 28), cr.LK +6. An
  LP+HP dash can be cancelled into an attack about 4 frames in, and s.HP hits 3
  frames after the press, so a dash-and-HP loop arrives 2 or more frames late there.
  Chained lights (cr.LP, cr.LK) push the victim to about 125 units.
- **A double snapback** (`dm_snap_move` on the point and the assist both): the change (`change_snap`) comes 30 frames
  after the assist's `be_flag` clears, whichever assist button was pressed. The assist can't leave while he is in hit stun, so
  hitting him holds the change back (measured: the point off the screen 109 frames after the snapback's hit with no follow-up, 155
  with a cr.HP on the assist, 175 with a cr.LK and a cr.HP; `tests/autotest/second_call.py` double).
- **The assist after a double snapback** (`tests/autotest/second_call.py` launch, measured, Magneto on Captain Commando or Ryu): he can't guard.
  A cr.HP launcher leaves him in hit stun for 42 frames, then in his air recovery (action 15) at y about 440, and another cr.HP hits him as he
  falls through y 320. Launchers 54 to 60 frames apart keep him on the stage to the KO, on the 11th, in all 689 plays (the 10th in 12 of Ryu's). In 102 of them,
  midscreen, Magneto starts 195 units away and the second launcher hits him on the frame he lands. He leaves (action 28) once he has been on the
  floor: about 37 frames after an air combo's slam, or on landing where the launcher comes too late (y 200 or lower). The stun meter
  (+0x1E1, from 80) falls 1 or 2 a launcher. The snapped point and the partner wait off the screen (action 32) until his `be_flag` clears.
- **No KO in Training:** gs + 0xA6 (0x8C2682E2, `Sys->no_ko_flag`, `system.h`) is set there, and `dm_vital` (`pl_dmg.c`) then leaves the last
  point of life. A test that plays to a KO clears it (`test_pair_second.py` relaunch).
- **Magneto's ways into the snapback** (`tests/autotest/second_call.py`, played on every defender):
  - The cr.HP isn't cancelled by it: action 29 never starts, and the button calls the assist instead. Psylocke called on its contact holds
    the defender in hit stun through his fall. The snapback then hits if he is 170 to 180 units up as its freeze ends.
  - The s.HP is cancelled by it (action 29 starts 7 frames after the contact), but the defender is 330 units away as it comes out.
  - Its button calls the partner too where the cancel comes in the light's first frames, and her blade lifts the assist 10 and 17 frames
    after the snapback's hit.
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
  - Magneto's Flight cancel of a normal (unpatched game, no direction held): the
    take-off, animation 26/0 (act 21), lasts 24 screen frames from 11.0 dots up to
    114.5, slowing. Flying (act 24) plays 26/2 for 6 frames from 117.5, then 26/10
    to the flight's end. While the opponent is in the air he rises 4.8 dots a frame
    in 26/2 and keeps his height after it; while the opponent is on the ground he
    rises 4.8, 4.8, 4.31, 3.78, 3.30 in 26/2 and then settles towards 128 dots,
    an eighth of the way each frame (138.5 down to 128.0 in about 40 frames).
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

- **Anakaris's air normals and gravity.** His `jump_punch_move` and `jump_kick_nml`
  (`s_pl04.c` 770, 777) set gravity (+0x6C) to −0.804 (−DOT_Y(0.375)) when it is 0; no
  other character's code does this. In his jumps it never is (measured: 0.126 in a
  normal jump, 0.67 rising and 0.84 falling in a super jump, the same height with or
  without a normal). With gravity 0 (Mayhem Flight) each of his normals would fall, with a
  vertical speed up to 37; Flight's `flight.anakaris` hooks the two stores (tools/flight.py
  step 8), so in it they stay level. His ↓ + K and → + K zero speed and gravity at their start and
  drop faster (up to 42). Morrigan's ↓ + HK sets a vertical speed of 25.7 and no gravity.
- **Anakaris's normals, normal jump against super jump** (`s_pl04.c` `jump_punch`,
  `jump_kick`; measured): LP, MP, HP are the same moves in both (picture group 11, 0 to
  2). In a super jump LK, MK, HK are other moves: group 20, pictures 8 to 10, attacks
  `pl04_at_sjump_lk/mk/hk`, against group 12, 0 to 2 in a normal jump. Chain tables
  (+0x3F4, a byte per button LP, HP, LK, HK: the next strength, −1 none): normal jump
  LP 1 2 1 2, MP −1 2 −1 2, HP none; super jump LP 1 2 0 2, MP −1 2 1 2, HP −1 −1 −1 2;
  the kicks' are the same in both. Lengths: LP and MP 24 frames, HP 31, kicks 39.
  Flight (Mayhem) clears `sjump_flag`, so there he has the normal jump's set.
  Reach of his HK against a standing Ryu, from flight height (measured): the normal
  jump's (12/2) hits 220 units apart and misses at 270; the super jump's (20/10, its
  attack box 198 dots forward) hits 320 apart and misses at 370.
- **Close and far normals** (`pl_sub.c` 1558 `pl_far_ck`, 0x8C05145E): 1 when the
  opponent (`target_w`) is more than the range (fr4) away sideways; x only.
  `pl_far_xy_ck` (0x8C051480) also checks the height. Dhalsim's table (`s_pl25.c`
  `near_range`, at 0x3EB0 in `S_PL25A.BIN`): 186.67 (DOT_X(112), 112 dots) for every
  close normal, standing, crouching and jumping; his jump LP and HP also need the
  opponent within 171.43 (DOT_Y(80)) and 205.71 (DOT_Y(96)) below (`pl_far_xy_ck`).
- **Air normals that set a vertical speed (+0x60) or gravity (+0x6C).** Traced from each
  character's attack tables in `s_plXX.c`; the rest only move by the shared
  `pl_jump_move`, `pl_sjump_top_ck` and `pl_jump_hit_ck` (the shared `nml_atck_set` and
  `act_nml_atck` set neither). Every air normal: Tron (`jump_atck_ck`, `jump_atck`,
  `s_pl10.c` 420, 428: gravity −0.804, always) and Storm (`pl2a_float` every frame of her
  jump moves, `s_pl2a.c` 1630–1641). One plain normal: Hulk's j.HP (`s_pl0d.c` 724: on
  its animation mark, speed +6.4, gravity −0.804; measured in flight: top vertical speed
  16, the flight kept), Cable's j.HP (`s_pl17.c` 797: +8.33, −1.5625), Doom's j.HK
  (`s_pl0f.c` 793). Dives: Zangief's ↓ + LP (`s_pl01.c` 926); ↓ + HK of Morrigan
  (`s_pl03.c` 792: −25.7, no gravity), Wolverine and Bone Wolverine (above 240 units),
  Rogue, Hayato, Chun-Li (a new jump on a hit, `pl_jump_spd_set`), Shuma-Gorath, War
  Machine, Iron Man, Thanos and Jin (each above a height); Anakaris's (above). Doom,
  War Machine and Iron Man also scale or reset both for any air normal during their
  flight's take-off.
### The defender's side after a real knockdown (measured)

Played from the attackers' own knockdowns (`tests/autotest/real_kd.py`, distances and free frames in `real_nat.json`).
- **Turning:** `pl_act.c pl_turn_ck` turns a fighter only when the other is more than 14 dots (23.3 units) past him. A
  cross-up that lands nearer is guarded by holding back as before.
- **`act_turn` (`pl_main.c`)** asks for a command, a normal, a guard and a walk before a jump. After a knockdown that ends
  behind him, ↑ starts the jump on frame 1, and ↗ or ↖ walks for a frame and starts it on 2.
- **Motions** before frame 1 are read by the facing he still has. A guard counts from where the attacker stands.
- **After guard stun** (`act` 18 with its timer at 0) an attack starts at once, and a walk about 13 frames later.
- **Charged Mega Buster:** `s_pl1c.c com_buster` counts the frames HP is held (`com_w`, +0x364 step, +0x365 timer) and needs
  88. A hit doesn't reset the count.
- **Overhead reversals:** Chun-Li's Sen'en Shuu and Juggernaut's Juggernaut Body Press hit a fighter in crouching guard
  (`act` 18, stance 1), and a standing guard blocks them (`OVERHEAD` in `tests/autotest/test_pair_att.py`).

### Every attacker's own wake-up setups (theory)

`web/src/design/ownsets.ts`, with its data made by `tests/autotest/wakeup_own.ts`, gives each attacker the setups he really has
after his own knockdown. Each setup is bound by his measured free frame (`tests/autotest/wakeup_free.json`). Nothing in it was
played in the game. What it relies on:
- **`nml_catch_ng_timer` (+0x1EB)** covers normal throws (`catch_ck`) only. A special catch (`pl_sp_catch_ck`) is blocked
  only by invincibility (`catch_ng_timer` +0x1ED, `dm_flag`), so a command grab can take a waking fighter on frame 1
  (inferred from the decomp notes, not tested).
- **`ukemi_flag` (+0x236)** is set to 120 by a throw's catch (`pl_catch_set` and the other catch setters) and by every
  knock-flying or slam reaction (`pl_dmg.c dm_blow_set`, `dm_down_set`; the slam in the air is `dm_buttobi_ng`, which goes
  through `dm_blow_set`); `dm_buttobi_ukemi_ng` sets it to 0. `pl_com.c sjump_ukemi_ck` turns it to -1 when ← ↙ ↓ + a
  button is entered, and the roll is taken only as the fighter lands from the knockdown (`pl_dm.c dm_buttobi_down`,
  `dm_slam_down`, `dm_sweep_move`; not with `fly_screen_flag`). Entered while lying down after the air-combo slam, the
  input does nothing (measured).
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
  overlapping push boxes apart each frame, using one push box per stance (`hit_box_tbl + pl_stance + PUSH_BOX`, +0x170 and 0x7E0 bytes on), and
  skip the pair while either fighter's `push_ng_timer` is set (or during a catch, or when both are in hit stop). A box
  reaches half width - centre x dots forward, since a negative centre is in front: Ryu 24, Cyclops 31, Sentinel 38, Juggernaut
  50 (36 wide, 14 ahead). Two fighters face to face touch when their sum apart (measured).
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
- **Magneto's meaty cr.HP** (column `crhp`, his in place of the s.HK; hit box 34-94 dots up, 64 in front, out on frames 1-8):
  it falls short of Sentinel's jump start on frame 1, and Sentinel's forward jump drifts into it on 6; his neutral jump
  clears it. Sentinel's s.HP (89-119 dots up) passes over Magneto crouching in the move (79 at most).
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
- **Silver Samurai's crouching catch box** is box 7 of `PL2F_DAT.BIN` (section 7, 0x124158: x 16, half-width 30, y -29,
  half-height 30), centered 16 dots behind him: 14 dots in front, 46 behind. His standing one is x -4, half-width 35.
  Box sets 33, 34, 35, 110, 138 and 140 use it, only as the catch box (field 6). The other 55 crouches center theirs
  between 5 dots behind and 31 in front. `samurai_crouch_throw` sets x -4 and half-width 35.
- **Blackheart's holding fiends** (`shl35_04.c`): his s.HP's five fiends hold the opponent (`shl35_04_hp_hold`,
  `hold_timer` 120) and each, on odd frames, calls `hold_damage(-1)` (`shl35_04_dm_ck`), which sets `vital_fill_cnt`
  (+0x32A) to 50 and moves the combo damage. The drain goes on through a guard and the defender's own hit stop.
- **Blackheart's air dash** (`pl_fly.c` `fly_start5`) keeps only forward or back (dir & 3) and rises 3 dots a frame:
  no tri-jump down-forward. His throw lifts the opponent about 205 units; the 16 damage comes on 129, the landing on 148.
- **Empty tri-jump timing:** the air dash comes out 10 frames into the super jump at the earliest. Dhalsim's, Doom's,
  Iron Man's and War Machine's (on −14 from a super jump on their first free frame, −24) last to frame 3: Dhalsim
  lands on 8, and the three fliers are still about 34 units up, so a low pressed on 4 comes out in the air.
- **Magneto after a tri-jump:** the front tri-jump's ↓+LK dive (below) hits on 1 and he is free in the air on 12, where a
  button is an air normal (LK again: j.MK, the chain); he lands on 14, where a ground normal starts. After the dive is
  blocked, a super jump (↓ then ↑) for a second tri-jump comes out only from 15: ↓ on 12 to 14 gives a plain jump (1/0,
  measured). After the cross-up j.HK he is free on the ground on 16.
- **Proximity guard and a special's motion:** Magneto guarding with the guard timer at 0 (act 0x12 near an attack, none
  blocked) loses an EM Disruptor motion entered then; entered once he is free, it comes out (measured after the
  push-blocked front tri-jump, where Captain Commando's Corridor passes him by).
- **Magneto's ↓+LK dive:** LK in the air with ↓ or ↘ held is the dive (animation 12/3, hit record 0x12), not the
  j.LK: an air dash ↘ still held as LK is pressed gives the dive. LP+HP ↘ in the air below about y 150 is no air dash
  but his j.HP (11/2): the jump out of the dash with Psylocke is too low for one.
- **Ryu's jumping kicks:** the diagonal jump's j.HK, hit record 0x19, is animation 20/5 (start-up 8, active 6, 21
  frames); 12/2 is the up jump's HK (hit record 0x11).
- **Captain Commando's assist** lands on 23 and can first be hit on 33.
- **When an assist attacks:** `act_change_assist_move` (pl_main.c, DC 0x8C04A1B0) runs while the partner flies in
  (act 0x1C) and, on the frame it lands, reads its point's `routine_1` (+0x005, `vs_sys_w->team_w[pl_no][0]`): 2
  (PL_CAUGHT, thrown) or 3 (PL_DAMAGE: hit stun, launch, knockdown) sets N_STAND and it leaves; 0 or 1 (free, guarding,
  throwing) calls `pl_tbl[TBL_SP_ASSIST]`, its attack. The point is checked on no other frame. The point's work runs
  first (slot 0 before the partner), so a point freed on the landing frame counts as free. Measured
  (`tests/autotest/test_assist_rule.py`, Captain Commando β called in Ryu's get-up): a cr.LK hit on 1 holds Ryu at
  routine_1 3 through 22, 0 on 23, and the Corridor starts on 23; a chain, a sweep, a launch or a throw on 4 still
  holds him on 23, and Captain leaves on 24; Ryu hit on 35 doesn't stop the Corridor (it hits Magneto on 37);
  Captain hit on 33 or 36 stops it (he leaves on 56 or 59). True Reversals changes nothing.
- **The call for every defender** (`test_pair_call.py`, all 56 against Magneto's and Sentinel's setups, A1 in the get-up): the
  partner is in act 0x1C from frame 1 to his landing on 23, starts his attack (act 0x15) on 23 to 24, and the Corridor meets the attacker on 37.
  - The per-character command check tries the call before any special and stops when it goes through, so a charge reversal that
    is whole on frame 1 (Guile's, Charlie's) starts on 2 instead: act 2 on 1, 0x15 on 2. The same with A1 pressed for -12 or -8, ↓ held or let
    go. With True Reversals the special and the partner both come on 1.
  - Zangief's Double Lariat (two buttons, no motion) starts on 1 from its press there, and the partner comes on 2.
  - A hyper's flash (`game_stop`) holds the partner in the air: he lands on 69 and the Corridor is active from 83.
  - Armour (Hulk, Juggernaut, Sentinel) gives a hit stop 5 longer, set a frame after the contact; guard_st can read as a guard on that frame
    although life is lost.
  - Two hits in one stop: the second sets `hit_stop` again without it rising. A stop that doesn't count down by one is a new contact.
- **A motion and the turn:** a free fighter is turned to face the opponent's point, and a motion is read by the
  facing. Magneto's EM Disruptor (←↙↓↘→ + LP) begun while he faces the other way (Ryu's Shoryuken has passed over
  him while he blocked it) turns under him and comes out as his s.LP, or not at all. After the Corridor and a blocked
  Shoryuken he is free on 67 but still faces Captain Commando, away from Ryu, through frame 110.
- **The walking-back bait guards on frame 2**, as soon as the reversal starts (act 18), and stops walking.
- **M. Bison has no invincible reversal:** the reversal input is the Bison Warp (act 29), no hurt box from 6, back down
  on 40.
- **↙ + LP+HP from a walk** is a back dash (act 11): Shuma-Gorath is 285 units away by frame 3.
- **↙ + LP+HP on the first free frame, the assist called** (Magneto's sweep and meaty cr.LK, `tests/autotest/test_pair_call.py`): a fighter
  who gets up facing Magneto back dashes (act 11) or is hit (act 32) on frame 1. One who gets up facing away, `+0x1D2` 0 where the others have 1, guards (act 18, guard
  timer 11): the 19 the sweep slides through. Pressed first on 2 or 3 it guards on 1 and push-blocks, as without the call; the matrix's
  `pb` presses on 3, 5 … 29.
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
  in `shl34_03_init`, before it has a box, so it never strikes, and the parts (32 dots apart beyond it) only on odd
  game frames (`game_timer0 & 1`) while the head's `b` is set (`shl34_03_wait`: the animation's cg_prm, 127 clears
  it). Up close only the head overlaps.
- **Super jump command** (`sjump_w`, COM_WORK at +0x35C; `pl_sjump_ck`, `pl_sjump_set`, `src/pl_com.c` 203-286): ↓ seen
  with no window open opens a 15-frame window (step +0x35C, timer), and ↑ inside it sets ok_flag 2 (+0x361), which the
  ground handlers (`pl_main.c`, through `pl_sjump_set`) turn into action 13 (N_SJUMP, take-off) then 14 (the rise). A ↓ held on
  opens the next window only once that one runs out. Measured in the post-hit Psylocke follow-ups
  (`test_wakeup_hit.py` PSY_FU, the `pfu probe` tests): with ↓ held from the A1 + cr.MK chain, ↓ ↗ on Magneto's free
  frame gave a plain jump (actions 2, 3); letting go of the lever 6 frames before, the same ↓ ↗ gave actions 13 then
  14 (2 and 3 frames later). His j.LK in the super jump logs attack number 15, his j.HK 17; his ground dash is action
  10, his air dash 26. After the cr.HP launcher (↑ held through its hit stop), j.HK on 17 hits on 23 and an air dash ↘
  (LP+HP) on 25 waits out its hit stop (moving from 32); the dash pressed 4 or 6 frames after the j.HK is pressed cancels it
  before it hits (`test_wakeup_hit.py` 'hk probe'). The j.HK knocks Ryu away (r1 3): he reaches the floor on 49 and
  rights himself (action 15, `N_AIR_RECOVER`).
  Against Magneto's shimmy after the cr.HP launch Ryu recovers in the air (action 14, free on 52, landing, action 4, on
  60): his j.HK (action 20) pressed on 54 hits Magneto on 61; on 50 it is blocked, on 52 or from 56 it misses. An LP
  or HP pressed there comes out as his j.LP or j.HP and hits the same way (`test_wakeup_hit.py` 'air probe').
- **Jump starts:** Ryu's pre-jump hurt box is 30 to 90 dots up (`frame_box` 0 from frame 1). Hayato's s.HK opens with a
  box 9 to 29 up (under it); Silver Samurai's, active on frame 1 only, meets Ryu's last get-up hurt box (`frame_box` 1).

- **Magneto's shimmy, what it punishes** (`test_pair_trace.py` with each normal, `bait_punish.py`; 109 cells): the defender guards from
  the end of his option, Magneto presses on his first free frame. A hit counts only inside the defender's move.
  - Jab mash: 22 of 53 defenders. The rest are free before anything of his is active, after a second jab has pushed him to about 270 units.
  - Throw attempt (its s.HP blocked or missed): 19 of 35. Reversals: 12 of 21, on their landing or in their recovery.
  - The normal that lands first: cr.LK 18, s.LP 17, cr.LP 10, s.HP 6, a dash and s.LP 2 (Hulk's jabs, Gambit's s.HP).
  - A defender who still holds → or ↓ from his option gets hit well after he is free. That is no punish: a guard stops it.
- **Up on frame 1, a move on frame 2** (`test_pair_trace.py`, `test_pair_own.py`, `test_sim_trace.py`; rows in `web/src/design/truelow.json`: 82 moves of
  36 characters). Act 2 on frame 1, act 21, 28, 29 or 30 on 2. 829 cells with Magneto attacking, 838 with everyone else attacking Ryu.
  - Meaty cr.LK (active 1 to 4): 25 hit him, 2 throw him, 4 take it on armour (one of them misses), 51 are hit on 2.
  - Active on 1 at jump height (cr.HP, s.LP, tri-jumps, EM Disruptor): hit in the pre-jump, but for Juggernaut's armour and Captain Kick against the cross-up.
  - The shimmy: 9 throw him, 73 are blocked or miss. 60 of those are punished (`up_punish.py`: s.LP 21, cr.LK 16, s.HP 15, a dash and s.LP 6, cr.LP 2, each hit inside the defender's move).
  - Magneto's hit after a guard comes up to 5 frames before his act leaves the guard's end: a normal cancels it.
  - A hyper's flash leaves the other side 10 frames of hit stop as it ends, with no contact.
  - Ryu's Shoryuken from the jump start hits on 5, his Hadouken on 9: against a meaty low the first beats 51 of 55 attackers, the second none.
- **Out of the jump start, more** (Magneto's cr.LK in Flycast, all 56 defenders, both update orders):
  - Act 2 goes to a guard (`act_jump`) but never to a normal. The guard's act runs a second time on its first frame, so a button new on that frame no
    longer counts as new. Up on 1, guard on 2, button on 3 is the earliest.
  - The low active on 2: a crouching guard blocks for 53, a standing one is hit for 51. The low over after 1: a throw on 3 for 51, a light
    hitting on 4 at the soonest, only when the defender is updated first on the guard frame. In the other order the jump goes on.
  - Crossed up: up alone turns him and starts the jump on 1 (the low misses 53). Up-forward and up-back are hit on 1.
  - From the front up-forward equals up, but for Zangief's 360s (SPD, Final Atomic Buster, Ultra Final Atomic Buster).
  - Wolverine and Bone Wolverine cr.HP, Chun-Li ↙+HK, Jin s.HK: hurt boxes off the floor on their first frame, over a low that starts on 2 to 5.
- **Magneto against every defender, frame by frame** (`test_pair_trace.py`, `test_pair_own.py`: 6,381 cells, scored by
  `pair_trace_check.ts`):
  - **EM Disruptor** passes over a crouching Roll and Servbot, and a standing Servbot. Doom, Magneto and Thanos
    crouching are under his jump-in j.HK. Against a reversal the beam trades or loses to Guile and Charlie (on 7), Cable and
    Psylocke (4), Spider-Man (5), both Wolverines (11), Zangief (9), Cyclops (6), Cammy (11) and Ken (12). Morrigan is hit out
    of hers on 6, Omega Red on 4, and Sentinel's jump on 5.
  - **Roll:** after the air-combo slam no roll comes and he gets up as usual. After the sweep he rolls as he lands, so he
    never lies there.
  - **Two punches while waking up** (LP+HP over and over): Zangief's lariat (21/0) on 3; SonSon's (21/2) and Silver
    Samurai's (21/43) mash specials on 7, out of the cr.HP that starts on 3.
  - **A shot's later hit** leaves its owner's +0x1A0 at 0 (Guile 21/2 on 18, Charlie 21/2, Cable 21/11 and 21/13, B.B. Hood 21/3).
  - **Falls:** pos.y after an air normal ends in the air changes by 0.8036 units a frame each frame (0.375 dots), from
    1.0045 (Magneto's jump) while it plays.

- **Sentinel against every defender, from his own sweep** (`test_pair_att.py`: 9,079 cells, read by `att_measured.py`; the
  dash-ins timed by `test_att_tune.py`):
  - **Sweep:** he is free on -20, 258 to 305 units away.
  - **Dash:** forward, forward from -21 (LP+HP on his first free frame is the s.HP). 13.3 units a frame; he walks 5. A button or 2
    ends it. A throw doesn't come out of it: 2 on -8, let go on -5, walk in from -2, 6+HP on 4 throws all 56 standing on 4 (crouching, 55: it misses Silver Samurai).
  - **On frame 1 on all 56:** s.HK pressed on -11, cr.LK on -7, the instant overhead (jump on -13, j.HK on -9). s.LP pressed on
    -7 on 55, over Servbot. 6+HP on 1 is the s.HP: 14 block it, and it passes over the other 42.

- **Magneto's second step on every defender** (`test_pair_second.py`, planned by `second_plan.py`, read by `second_read.py`; A1 is Psylocke):
  - **After a hit:** A1 + LK, then LK (cr.MK) and the blade launches 205 units away. Super jump on Magneto's first free frame, air dash
    at 80 to 220 up, j.LK 1 to 7 frames into the dash, HP mashed into the slam. On the widest defenders a ground dash of 5 frames
    comes before the super jump. Whole combo on Ryu: 37 after cr.LK, 39 after the front tri-jump, 48 after the cross-up.
  - **Armour:** Magneto's hit stop ends on 12, Hulk's, Juggernaut's and Sentinel's 5 frames later, so a cr.MK chained from a
    cr.LK or s.LP on the armour hits on 14 through any answer.
  - **After a block:** the value of the game is 0 on nearly all; the front tri-jump leaves Magneto free in the air on 12, on the ground on 14.

- **Storm against every defender, from her own sweep** (`test_pair_att.py`: 9,709 cells, read by `att_measured.py`):
  - **Sweep:** she is free on -28, 155 to 167 units away.
  - **Lightning Attack** (3 + HP + LK in the air): the dive starts 10 frames after the press and falls about 17 units a frame.
    Pressed on -16 out of a forward jump on -27 it lands on 1 (Roll and Servbot: pressed on -17). Blocked, the defender is free
    on 35; Storm bounces off, is out of the move in the air on 50 and lands on 59 to 61.
  - **Cross-up:** j.HK (9 frames) has to be pressed before she is past the defender and runs away from him. j.LK (4) can wait
    until she is past, and it turns her to him.

### The raw tag on wake-up (`tests/autotest/test_wakeup_tag.py`)

`pl_change_ck` reads LP+LK (partner 1) or HP+HK (partner 2), both down with one of them new. It refuses in the air, in
`N_GET_UP`, with the partner out or dead, while `team_ng_timer` runs, and while `be_cnt` is above 1: any partner on the
screen, so never after an assist call (measured with and without True Reversals).

- **Start:** act 28 (`N_CHANGE`). Original game: the earliest press that counts is frame 2, and the tag starts on it; one on 1
  gives a normal, one on -6 to 0 nothing, holding nothing. With True Reversals a press new on frame 1 starts it on 1 (his
  sprite on that frame is the s.LK's first, 8/0); one held or pressed before does nothing.
- **Ryu:** 24/0 for 28 frames, then he hops back off the screen (24/2: 16.7 units a frame back). Nothing hits or throws him from
  the tag's first frame. `be_flag` clears on 57 to 64.
- **Captain Commando:** `be_flag` set on 19, 137 units up at the edge of the screen; his tag attack 20/0 from 20 (30 units a
  frame), landing on 49 (20/1), free on 89. It hits for 10 and launches, or is blocked on 30 to 33 (Magneto free 28 frames after).
- **The camera** goes over from Ryu to Captain Commando with the tag: the traces carry its eye, and the explorer's scenes play it.
- **Every other defender against Magneto** (`test_pair_tag.py`, all his setups, partner Captain Commando, or Ryu for Captain
  Commando): the same frames. Pressed on 2 (original game) it starts on 2 unless something touches the defender on 1; on 1 (True
  Reversals) it always starts on 1. The partner is in on 18 to 19 and his kick meets Magneto on 26 to 27 after a throw attempt, 25 to
  34 after the rest, Psylocke on 22 to 24.
  - It hits after the cr.HP, both throw timings, the EM Disruptor and the instant overheads. It is blocked after the cr.LK, s.LP, both
    tri-jumps, the shimmy, the late cr.LK and the jump-in, and Magneto's normal hits the partner 30 frames after the block.
  - Hulk, Juggernaut and Sentinel take a hit on 1 with their armour and the tag still starts on 2. The hit stop holds it: the
    partner is in on 35 and his kick arrives on 46 to 49, blocked by then after the cr.HP too. Until the hit stop ends
    he still stands in 0/0 in act 28, with his hurt boxes, so a later hit of the same move can break the armour
    and stop the tag, and no partner comes in: Iron Man's Unibeam (taken on 1, 4, 8 and 12, hit on 16) and Storm's Typhoon
    (taken on 1, hit on 9, on 8 against Sentinel).
  - Servbot stands under the EM Disruptor, so his tag gets out without True Reversals.
- **Cable, Iron Man, Storm and Sentinel** (`test_pair_att.py`): the kick can miss an attacker in the air. The partner still
  recovers until 89, so after an instant overhead the attacker lands on 52 and hits him on 57 with True Reversals (Iron Man against
  every defender the setup is played on; Storm against Hulk, Juggernaut, Sentinel, Thanos and Tron; Cable against Juggernaut, Sentinel and Thanos), and
  lands on 60 and hits him on 65 where armour held the tag (Iron Man). Sentinel in flight is over his kick and has no hit on him.

### Contacts, frame by frame (`tests/autotest/test_sim_trace.py`)

Every cell of the wake-up explorer's first decision (Magneto against Ryu, 308 cells, with and without
Ryu's assist call) traced each frame (group +0x159, animation +0x158,
sprite +0x144, disp_dir +0x130, place, hit stop +0x1A0, cg_se +0x14C); `tools/simulate.py` plays the
explorer's scenes by these rules and scores them against the traces (docs/media-simulation.md).

- **Hit stop:** a contact gives both fighters the record's `hit_stop` (+0x05; 10 for these normals,
  for the Shoryuken's record 51 and for Magneto's throw). The attacker's animation and place hold for
  `hit_stop` frames after the contact frame, except frames whose `cg_prm` has bit 7, which play on
  (`pl_frame_jump`, called in the hit stop outside `PL_DAMAGE`): each hit stop frame on such a frame
  steps the animation once and then, with low bits n, goes back n − 1 frames from the frame it was
  on and starts that one again. Magneto's j.HK (12/2) cycles sprites 661, 662, 663 through the hit stop
  and goes on to 664 after it. Only the animation plays on: the place holds (Psylocke's blade, 21/12,
  whose 539 frame has `cg_prm` 0x81, shows 539 at the same height through both of its hit stops). The fighter hit or guarding holds one frame more: its reaction's first
  frame shows on the contact frame, through the hit stop and on the two frames after.
- **A new action runs the frame twice:** `pl_act_set` (0x8C0532A8) sets `move_again_flag` (0x8C2895F5), and
  `pl_work_move` then calls `player_move` for that character once more in the same game frame. The flag is
  cleared before the first call, so code hooked into the frame routine (0x8C047758) runs twice on those frames
  and can tell the second run by the flag. Parry's tap timers skip it (`tests/autotest/test_parry.py`).
- **`catch_ng_timer` (+0x1ED) stands still in hit stop:** while it is not 0, `dm_flag` is 0 and nothing hits or
  throws the character. Set to 1 as a hit lands, it covers that hit's freeze and runs out on the first free
  frame. Parry uses it (measured with Magneto).
- **Proton Cannon's beam lands hits with different records, sometimes on consecutive frames.** One record has
  hit stop 1, the others 10. From 400 apart only big characters met it (Sentinel, Juggernaut, Blackheart and Hulk).
  The beam doesn't stand still in hit stop (shl33_04.c: a head and parts that move 50 a frame while Iron Man
  is in his super) and lands again on the first frame its target is free, so a longer freeze means fewer hits:
  12 with the hits' own hit stop, 8 with Parry's 15.
- **Setting an animation without its sound:** `pl_char_set2` (0x8C034F54: r4 fighter, r5 group, r6 index, r7 the frame to
  start on) does what `pl_char_set` (0x8C034E8C) does but never asks for the frame's `cg_se`. The step
  (`pl_char_move`, 0x8C034DEE) always asks for it.
- **The variable counter call's pose** is animation 24/1. Every playable character has it but Marrow. Parry shows it
  for a forward tap.
- **Standing back up** from a crouch is action 7 (animation 3/2). A down tap that was let go is in it when the hit lands.
- **The stick, turned by the facing:** `pl_sw_new` (+0x34A) is what is held this frame and `pl_sw_old` (+0x34C) the
  frame before: back 0x0400, forward 0x0800, down 0x1000, up 0x2000. Parry reads both to take a tap only from
  neutral (`tests/autotest/test_parry.py`).
- **Blockstun, told from guarding:** the guard action (0x12, in the air 0x13) also covers holding back near an
  attack and the frames after the stun. `guard_timer` (+0x1DE) is above 0 only in the stun, its hit stop included.
  A blocking character goes on blocking through it with the stick let go or forward. Parry's window in a block
  (4 frames against a normal, 3 against a hit whose `atck_kind` has 0x10 or 0x20) reads both
  (`tests/autotest/test_parry.py`).
- **Marks at a contact:** 0x8C0579CC (`hit_pos_get`: r4 defender, r5 attacker, r6 a place for x, y, z) gives
  the point where the two boxes meet, and 0x8C0FD966 (`hitmark_set`: r4 the point, r5 facing, r6 the mark, r7
  the vector) puts a hit mark there. 0x8C057944 (`guard_mark_set`) is the guard's mark, sound and rumble.
- **The hyper's flash** (0x8C0FFADC, r4 a point) flies 13 sparks in for 15 frames and only then makes its ring
  (0x8C0FF8C8) and glow (0x8C0FF9C4). Both take a point in r4 and can be called on their own. Parry does.
- **Standing with another animation on it:** `act_stand` plays whatever animation the character has and
  leaves it only for a new action, so after `pl_act_set(0)` any animation can be set over it and every input
  still works. Its boxes count: Ryu's low 21/17 ducks Proton Cannon and the third hit of Shoryu Reppa. Each
  new animation frame sets `frame_box` (+0x1C0), so writing the stance's pointer back and holding the frame
  (`cg_ctr`, +0x142) keeps the stance's boxes under another picture. To go back, set the stance's animation
  (group 0). A second `pl_act_set(0)` drops a character that floats (Magneto) into a landing.
- **Shake:** `dm_ko_shake` moves a fighter in `PL_DAMAGE` (hit, not guarding) 5/3 of a unit (a dot) a
  hit stop frame: back where bit (`hit_stop` & 31) of 0xCCCCCCCC is set, else forwards, by its
  `disp_dir`. A hit stop of 10 gives +1, +2, +1, 0, +1, +2, +1, 0, +1, +2 dots, and the last 2 dots
  stay. A fighter hit from behind turns at the contact (the cross-up flips Ryu's `disp_dir`), and
  shakes towards his new facing.
- **Slide:** the defender steps `back_step_tbl[n]` dots a frame (`hit_data.BACK_STEPS`, the table
  from `guard_back_set`) along the attacker's facing (`dm_at_dir`), so a cross-up pushes Ryu towards
  the side Magneto lands on. A hit's steps start on the second frame after the hit stop (frame
  `hit_stop` + 2 from the contact), a guard's on the first (`hit_stop` + 1). Measured: cr.LK hit table
  0, j.HK hit table 1, cr.HP guarded table 2 (78 dots), the Shoryuken guarded table 2.
- **Push block** (`pl_main.c act_guard_back`, `act_guard_back_init`): the attacker slides by
  `guard_back_tbl` (static in data at 8C14E6F0: 28 entries, 0x1000 down to 0x0100 and a 0 that ends
  it; 256ths of a dot a frame, 212 dots over 27 frames) from the second frame after the guard's hit
  stop, unless he is at a wall. `act_guard_back_init` sets the defender's `step_adrs` to an empty
  table (`guard_back_end`), so his own guard slide stops after the one step it took the frame
  before: 6 dots after Magneto's cr.LK. Measured: the attacker's path matches the table to within
  3 dots a frame (the eye's wall stops him in the corner of the frame), the defender's to 0.
- **Air guard** (`pl_main.c act_air_guard_hold`): the guard stun counts down after the hit stop
  in the air too; then, with ← still held, he falls on in the air guard, and without it goes back
  to the jump (`Char_Jump` 9). Ryu's air guard animations 6/1 and 6/2 are the same frames.
- **Launch and air hit** (`pl_dmg.c dm_blow_set`, `blow_spd_nml`; `pl_dm.c dm_buttobi_fly`): the
  speed is `dm_spd_get`'s for the record's vector (byte 8: the 16-bit angle ((40 − vector) & 31)
  << 11) at `dm_pow_tbl[n]` (chrdef.c, 400 to 4000), n the record's power moved by the weights
  (`dm_back_no_get`): across pow·cos/150 dots, up pow·sin/125. The attacker's own speed is added:
  across unless it goes the other way faster than a dot, then no faster than 19 dots; up all of it
  (half in a super jump). From the frame after the hit stop the place moves by the speed, then the
  speed falls 0.6875 dots a frame (1.4732143 units), no faster than 32 dots either way. The
  animations: 2 frames of the ground reaction (`dm_char_set`) or 10 of the air one (13/10 to 12 by
  strength), 13/16 + (vector + 2)/4 (a vector past 16 counts from 32), then 13/21 + the same once
  falling. Unless the reaction is 2 (`dm_buttobi_ng`) or the hit ends an air combo, the record's
  byte 6 (else 16) counts down each frame; once it has run out and he falls faster than 6 dots a
  frame he recovers (13/30), and landing first he bounces into it at half his fall's speed. Both
  frames that start the recovery move him twice (`pl_act_set` runs the act again that frame). He
  keeps his speeds and the 0.6875 fall until 13/30 has played (its first frame counts two), then
  falls in 1/11 (`pl_sjump_ret`, `jump_ret_set`) 0.375 dots a frame faster, no faster than 10
  (`pl_fall_limit`), from a top at `sjump_fall_tbl` (Ryu −80: 0.3125), and lands in 1/3
  (`pl_land_set`). Without the recovery he lands lying (13/26). Measured: Magneto's s.HP and s.LP
  and Ryu's Shoryuken on each other, Psylocke's Psy-Blade and the Corridor's launch, to 0.4 dots
  and the frame of every animation (`tests/autotest/blow_check.ts`).
- **Hit check** (`hit.c hit_ck_side`, `hit_ck_work`): each frame, after the moves, an attacker
  whose `hit_flag` is clear and whose `atck_flag` is set is checked against each fighter of the
  other side whose `hit_box_no` is clear and whose `dm_flag` is set. `pl_main.c` sets `dm_flag`
  each frame after the act and clears it while `catch_ng_timer` runs (counted down before the act)
  or while the fighter throws or is thrown: `act_get_up` sets the timer to 1 every get-up frame,
  `act_change_assist` to 2 every frame of an assist's jump in, so an assist can't be hit until the
  second frame after he lands. A move re-arms its attack in its own code when a frame's `cg_type`
  code comes (`s_pl00.c` stand_mk: sets `atck_no`, clears `hit_flag` and `cg_type`;
  `s_pl08.c spin_move`, the Psy-Blade: when `cg_type` changes, so its frames, all coded 1 after the
  first four, hit twice). A shot's pieces share one hit (`HIT_OWNER` copies `hit_flag` to the
  owner). An attacker's first contact sets its `hit_flag`, so it strikes one fighter a frame, and
  a fighter struck that frame has `hit_box_no` set, out of the other attackers' checks. A thrown
  fighter (act 0x1F) has `dm_flag` clear through his fall and the floor, until he gets up. The
  check runs on the boxes the frame's acts set, before any reaction: on a contact frame both
  fighters are checked in the pose of the act the hit cuts, and an act on its last frame shows it,
  so a jab cut as it comes out still strikes and both hits of a trade land. The boxes
  (`hit_box_ck`): a centre and half-sizes in dots (×5/3 across, ×2.142857 up, the x turned by
  `disp_dir`), and a hit needs the centres' distance strictly under the half-sizes' sum on both
  axes (`box_ck`, the throws' test through `catch_box_ck`, accepts equal). Stepping the explorer's
  scenes by these rules (`boxstep.ts`) meets all 683 planned contacts on their frame.
- **Turning** (`pl_act.c pl_turn_ck`): a free fighter whose opponent is more than 14 dots past him
  (`DOT_X(14)` on the facing side) turns first, in N_TURN standing or N_CROUCH_TURN crouching, and
  the act returns before it reads the stick. A get-up ends standing: Magneto's cross-up tri-jump
  j.HK, 19.3 dots behind Ryu and 31 up on frame 1, hits him in the standing reaction (13/1) in every
  cell, a crouch held or not (traces `tjx_*`). The True Reversals Shoryuken against both cross-ups
  (the j.HK and the Psy-Blade) comes out turned, toward Magneto, on frame 1 (`dd` 0), and lands
  about 44 dots that way (traces `tjx_srk_tr`, `dashpsy_srk_tr`). With the call pressed, the Psy-Blade
  cell's two recordings disagree: the call run has the Shoryuken on 1 (airborne on 9), the trace
  has Ryu in the crouching guard (5/4, 5/7) taking the blade once on 2 (`dashpsy_srk_tr_call`).
- **Captain Commando's Corridor** (`shl38_00.c shl38_00_corridor_init`): an assist's shot takes
  record 64 of his file (78 and 49 are his own special's), hit stop 12 and, its `atck_kind` 0x20,
  guard stun 18: Magneto blocking it on 37 is free on 68, as measured.
- **An assist's jump in** (`pl_act.c pl_assist_in_set`): 64 dots up, 640 units behind, across in 21
  frames; falling 0.75 dots a frame more each frame, with the rise set to come down in 20, so he
  is down on his 21st frame: called on frame 1, Captain Commando lands on 23.
- **A throw's grab** freezes both for 10 frames: each thrower's own catch set-up sets it
  (`s_pl2c.c pl2c_catch_set`, `s_pl00.c nml_p_set`; 160 sites in the character code set 10).
- **Guard stun** (`pl_dmg.c guard_char_set`): the record's byte 0x14, else 18, or 14 and 11 for
  the two lighter strengths only when the record's `atck_kind` has no bits in its top half. Some
  characters' light normals carry such bits and get 18: Sentinel's and Hulk's cr.LK and s.LP
  among them. Magneto's j.HK has 14 in byte 0x14 (its strength says 18); Psylocke's Psy-Blade
  assist, a special, 18.
- **Air guard:** a guard in the air (pl_dmg.c `guard_char_set`, its air branch) takes
  `dm_back_set` instead of the steps: `back_spd_tbl[n]` (chrdef.c, 1280 to 5120 in 256ths of a
  dot) with n the record's power (byte 9) moved by `weight_diff_tbl` on the two `weight_tbl`
  entries (`dm_back_no_get`), no faster than 19 dots. Its acc.x is cut to 1/256, a rising speed
  to none and a falling one to 1/16. `act_air_guard_hold` (pl_main.c) calls `pl_jump_move`, which
  holds spd.x inside the jump's limits (`jump_limit_tbl`, `sjump_limit_tbl`, chrmove.c: Ryu's
  1280, 5 dots a frame) and adds it, then, while `guard_timer` lasts, `back_move_wall`, which adds
  it again. Ryu guarding Magneto's s.HP (record 2: power 15, guard time 0, so 18 frames) in the
  air goes back 10 dots a frame for 18 frames after the hit stop, then 5, falling from rest at
  his jump's gravity (0.42 dots a frame each frame): measured 9.9 to 10.0 a frame in the thr4
  chicken-jump and up-back traces. `act_air_recover` (pl_act.c) sets `sjump_flag`, so a guard in
  the fall out of an air recovery is held to `sjump_limit_tbl` (Ryu 1024, 4 dots): 8 dots a frame
  in the crhp_hi:crhp:ub trace (record of Magneto's cr.HP), each frame 0.009 less (the acc.x cut
  to 1/256, added by `back_move_wall`). That fall is 10.1 dots on the first free frame and 0.33
  more each frame after (6/0 while ↖ or ← is held); the guard sets it to 0.375 dots, then the
  same 0.33 a frame each frame. `act_air_guard_hold` sets the jump's fall (1/9, `Char_Jump` 9)
  once the guard time is over and `pl_guard_dir_ck` finds no attack out: Ryu guarding the thr4
  s.HP shows 6/2 to frame 40 (18 frames after the hit stop), 1/9 on 41 in the air, and lands on 42.
- **Air proximity guard:** with ↖ held in a jump, an attack of the other side out (`em_atck_out_ck`)
  turns the jump into `act_air_guard` with no contact, from his second frame in the air (Ryu: frame
  5 of a back jump). `act_air_guard_start` plays 6/0 until `pl_char_move` reaches its last entry
  (Ryu: 7 frames shown), then `act_air_guard_hold` shows 6/1 and, with nothing out, sets 1/9 for
  the rest of the flight (`pl_jump_move` carries on throughout). Traced: late ub, Magneto's cr.LK
  out on frame 5, 6/0 5 to 11, 6/1 on 12, 1/9 from 13.
- **Guard held out of a stun:** a guard stun ending while an attack of the other side is still out
  keeps the stun's own guard (5/3, crouching 5/7; `act_guard_hold`) until none is, then the guard's
  end (5/2) for 6 frames before the walk. Magneto's cr.HP (9/2) carries the attack flag
  (`cg_atck_flag` & 0xE0 >= 0x80) for its first 35 frames, held by the hit stop: blocked on frame 1
  with no cancel, Ryu holding ← stays in 5/3 to frame 37, 5/2 from 38, walks from 44. Cancelled
  (Flight on 2), the stun ends on its own frame (29), then 5/2 to 35 and the walk from 36.
- **Jump:** `act_jump` (pl_act.c) takes the direction from the lever (`jump_dir`: forward, back,
  or straight up) and `pl_jump_spd_set` its speeds from `jump_spd_tbl` (chrmove.c). Ryu leaves the
  ground on frame 4 and his feet are up for as long as `jumpHeight` stays above the floor: 46
  frames straight up and forwards (landing on 50), 48 back (landing on 52), measured in the bait
  traces. With the lever still up on landing he jumps again: the landing (1/3, 1/4, 1/5) for one
  frame, then the next pre-jump, a 52-frame cycle for the back jump; at the eye's wall
  (`pl_wall_ck`) the back jump goes straight up.
- **Reaction:** `dm_char_set` picks the hit's group 13 animation (cr.LK, `K_LOW`: 13/3; j.HK,
  strength 0x20: 13/1), which runs its own length after the held frames: 13/3 11 frames, 13/1 18.
  A guard holds 5/3 past its guard time while ← is held, and 5/2 follows on release.
- **Marks and sounds:** the hit mark (+0x0B) shows from the frame after the contact; the fighter hit
  doesn't flash. A guard plays common sound 37 (`guard_mark_set`; 38 for a metal fighter) with the
  guard mark. A hit plays `hit_se_tbl[hit_se]` and the victim's voices 42 and 43 (`dm_se_req`).
- **Hyper combo and snapback stop** (decomp `pl_sub.c` `hyper_stop_set`, `pl_hyper_stop_ck`,
  `all_move.c`, `pl_main.c` `player_move`, `hyper_ef.c`): a hyper's flash (`pl_hyper_flash`, from
  `pl_hyper_start`) and the snapback's (`pl_snap_flash`) set their side's bit in the caller's
  `hyper_stop_flag` (+0x248), copy it to `vs_sys_work.game_stop` (0x8C2895F6, a bit for each side)
  and zero `hyper_stop_timer` (+0x249). While `game_stop` is set:
  - every fighter of the other side, point and partners, is skipped (`player_move` returns): its
    animation, place and timers (guard stun, hit stun, hit stop, an assist's own count) stand still.
    The caller's own side moves only where `stop_move_flag` (+0x3F0) is set, else only its
    animation's jump frames step (`pl_frame_jump`);
  - the effect and shell chains (`CHAIN_PLS`, `CHAIN_SHL`: projectiles, Captain's Corridor) don't
    run, only their `_ST` chains; the hit check finds nothing; the screen is drawn at half
    brightness (`bright_set( 0.5f )`) and the other side's fighters take colour 2.
  - The stop lasts while the caller is in the hyper (`act_st` N_SUPER or N_CHANGE, `routine_1`
    PL_NORM): `pl_hyper_stop_ck` clears the bit on the first frame the caller is in any other act or
    is hit. Otherwise the flash effect (`hyper_ef_set`, its `nml` kinds 0, 4, 5 and 6, the
    snapback's) ends it after 45 frames (`timer0` 44), and gives every fighter of the other side not
    being thrown `hit_stop` = 10: they stay frozen 10 frames more while the caller moves on. The
    level-up flash (kind 1) counts 20 frames once the caller's `stop_move_flag` is clear.
  - Kind 0 and 5 also set the caller's `catch_ng_timer` and `nml_catch_ng_timer` to 12 (kind 4:
    30) and `dm_flag` (+0x19D) to 0 as the stop ends.
  - The traces log `game_stop` (`stop`), each side's `hyper_stop_flag`, `hyper_stop_timer` and
    `stop_move_flag`, and `hyper_bg_req` (0x8C289666). A trace has a row for every game frame, the
    frozen ones included, so its frame numbers count the stop.
  - Measured under Magneto's Magnetic Shockwave and snapbacks (the wake-up traces): `game_stop` is
    set 46 frames (his `hyper_stop_flag` 45). Every fighter (Magneto, Ryu, Captain Commando,
    Psylocke) and the camera keep their sprite, place and counters through it; Magneto's sprite
    changes 2 frames before it and holds. Magneto moves on the frame after it; Ryu's side 10 frames
    later (the `hit_stop` set on its last frame), unless a hit lands first: the snapback hits Ryu
    on the frame after the stop. `hyper_bg_req` is 17 from the Shockwave's stop's first frame for
    76 to 81 frames; the snapback sets none. The EM Disruptor, a special, has no stop. The stop's
    first frame after the start of act 29 varies with the hit stop the move is entered in: +23
    (Shockwave from a hit), +27 (Shockwave cancelled from a block), +14 (snapback), +8 (snapback
    chained from the cr.MP), so the scenes take it from each run's trace (`stop`).
- **Captain Commando called in the get-up** (the wake-up traces): he is off the screen on frame 1,
  jumps in (1/1) from frame 2 at 64 dots up, 78.5 at the top on 8, 7.5 on 22, moving 18.3 dots a
  frame; he lands on 23 (0/17). With Ryu hit he starts to leave (24/4) on 24. He starts on frame 2
  336 dots behind Ryu's place on frame 1 and, where nothing pushes him, lands 48 in front of it
  (`pl_act.c` `pl_assist_in_set`: his `change_in_ofs`, then 640 units back over 21 frames). Every
  assist lands by its own entry in `chrdef.c` `change_in_ofs_tbl` (by character and assist type,
  dots, negative in front of the caller): Captain Commando β (the Corridor)
  48 in front, Psylocke α (the blade) 80 in front, from the caller's place at the call as the
  pushes have left it (Psylocke's landing pushes Ryu back before Captain's call). The jump-in
  crosses at the same speed whatever
  the assist does next, and lands on the same place whether or not it is hit later. The
  entry never sets the air stance, so his push box is a standing one in the air: landing in front
  of Magneto, the two move apart half the overlap each (measured: from frame 21, 4, 9 and 9 dots).
  - Hit, he stays on the screen: a happy birthday's flight stops him 211 dots from the middle while
    Ryu's snapback flight goes on.
  - A snapback that hits both Ryu and Captain Commando (a happy birthday) stops each of them once
    and launches them alike: Captain holds 13/2 to the frame Ryu leaves the ground, then rises
    (13/17) and falls (13/22) at Ryu's height frame for frame and Ryu's speed back, until the
    screen's edge stops him.
  - After Psylocke's blade has launched both (Magneto's A1 + cr.MK chain with Ryu's call), the
    snapback (action 29, attack 63) cancelling the cr.MK hits both in the air after its 46-frame
    stop. Started the frame after her last blade hit (38 after the meaty cr.LK and the slp, her
    last hit on 37; 43 after the late, 42; 53 after the cross-up tri-jump, 52) it lands on 95, 100
    and 110; two frames later (meaty, slp) or one (late) it hits Ryu alone, one later after the
    tri-jump it misses (`test_wakeup_hit.py` 'snp probe'). Captain holds beside Ryu from the blade
    to the snapback's hit (c_x − r_x about 22 dots toward Magneto; 24 after the late; 1.4 away
    from him after the tri-jump), then flies with him at his height and speed to the screen's edge.
  - Ryu's heavy Hadoken (↓↘→ + HP, action 21, attack 49, animation 21/1): the fireball (21/12) is
    made 6 frames into the animation, 96 dots ahead and 113 up of him, and flies 9 dots a frame
    (`move_effects.js`). After a blocked meaty cr.LK or s.LP, the motion started so HP lands on his
    free frame (23) starts it on 24 (27 after the cross-up tri-jump, once he has turned); Magneto's
    shimmy blocks it on 31 (1 chip damage), his s.HP or walk-in throw after the meaty cr.LK, and
    another tri-jump, are hit by it on 31 (14 damage). Pressed while still in block stun (a chained
    cr.MK, cr.HK or launcher) the motion is lost (`test_wakeup2.py` 'fb').
  - After a blocked tri-jump, Magneto's cr.LK → cr.MK with A1 pressed from 28 (front) or 33 (cross-up):
    Psylocke (her `be` flag set) appears on 29 / 34 and her Psy-Blade (`act` special) starts on
    51 / 56, hitting 4 frames later. It catches Ryu's jab mash, throw mash, stand guard and jump back
    (`test_wakeup2.py` 'crmk', res 'psy').
  - After the front tri-jump's ↓+LK hit with Ryu's call (Magneto on the ground from 14): cr.LP
    (attack 6) on 14, cr.MP (attack 7) on 28, which hits Ryu and Captain together on 37 (7 each)
    and pops them up. The snapback pressed on 38 or 39 starts on 42 or 43, cancelling the cr.MP,
    and hits both on 99 or 100 (9 to Ryu, 10 to Captain), Ryu crouching or standing. Pressed on
    37 it starts on 41 and hits only Captain against the crouch (both against a standing Ryu);
    pressed on 40 or 41 against the crouch nothing starts; from 42 (starting on 46, after the
    cr.MP's recovery) it hits both again.
  - After the dash over (A1 on -26, ↗ on -22, the air dash → on -8) with Ryu's call, the blade hits
    Ryu alone on 2 and 9 and launches him: airborne 7 to 45, top 236 units on 28, down on 46.
    Captain lands on 23 about 60 units from Ryu on Magneto's side and holds there to about 65. The
    snapback's action 29 starts 4 frames after the A1 press, `game_stop` 8 frames after that, and
    the fist reaches more than 233 units and less than 296. Magneto lands on 36 296 units behind
    Ryu: started on 37, the earliest, it hits only Captain. With the air dash ↘ (LP+HP on 3) on -10
    (on -12 the jump is too low for it) he lands on 23 about 180 units behind Ryu (44 behind on frame
    0), and a snapback pressed on 24 to 33 hits both on 85 to 94; the dash ↘ on -8 or -6 does too.
    Low behind Ryu on frame 1 (y 34), he is hit on 4 by the True Reversals Shoryuken (21 damage),
    which whiffs the air dash →. Without True Reversals the ↘ version's blade hits the Shoryuken's
    start, blocks leave Magneto 19 ahead (17 with the dash →) and hits 2 more.
  - Psylocke's assist blade, hitting Ryu and Captain together as he leaves (meaty cr.LK with the
    call, Ryu answering ↘), launches them alike: both hold 13/0 from the hit (30) to the frame they
    leave the ground (35), rise in 13/16 and fall in 13/21 (110 dots at the top on 56), a second blade
    hit in the air shows 13/10 for 14 frames, and both land on 74 (13/26), lie on 86 (13/31) and get
    up on 95 (17/0); Captain hops off (24/2) the next frame, held at the screen's edge until then.
  - After the front tri-jump's ↓+LK and cr.LK combo on a crouching Ryu with the call (Psy-Blade,
    Ryu holding ←): Ryu slides 45 dots by 36 (17 from 12 to 15, 30 from 26 to 36), walks back
    (0/3) on 37 and 38 and guards the blade (5/0) from its first frame, 39; it is blocked on 42
    (5/3 to 66, then 5/2 to 72, 30 dots of push) while the same blade hits Captain, 69 dots from
    her, and launches him (13/16 on 48, 142 dots up on 68). Captain, landed on 23 at 167 and hit by
    Magneto's cr.MK on 28 (13/4, hit stop 10), slides 48 dots to 38 and 18 more after the blade.
    Psylocke lands 59 dots in front of Magneto on 38; her guard lets go when she starts to fall
    (1/9 on 66).
  - An assist called in lands change_in_ofs_tbl's value (chrdef.c, by character and assist type)
    in front of its caller, sign reversed: Captain Commando's β −48 gives 48 dots, Psylocke's α −80
    gives 80.
  - Another hit on him as he leaves (the front tri-jump's ↓+LK) keeps him on the ground in 13/0 for the hit
    stun Ryu takes from the same hit; he stands one frame (0/17) and hops off (24/2) at once.
  - Over a Magneto who has flown (Flight), the Corridor whiffs with Captain landing between the
    two points.
- **A blocked heavy's push back** runs on after the block's guard stop: Ryu, crouch-guarding
  Magneto's cr.HP, slides 77 dots over the 19 frames after the 11-frame stop, slowing.
- **Footage:** a Flycast clip shows each traced frame's state one frame later.
- **Draw order, facing and see-through** (decomp `disp.c` `prio_disp`, `sprite.c` `col_send`, `pl_sub.c`
  `pl_prio_set`; a work's `prio` +0x024, `sub_prio` +0x031, `alpha` +0x108, `disp_dir` +0x130,
  `cg_prio` +0x148):
  - Works are drawn by priority 0 to 15 at depths 15 to 29 by twos (0 to 7), 10 to 13 (8 to 11) and
    30 to 33 (12 to 15); a smaller depth is nearer, and each sprite drawn adds 0.001 to its
    priority's depth. Within a priority, `sub_prio` orders them, lowest first.
  - The fighters take priorities 1 to 6 each frame: `team × 5 − pl_no + cg_prio − prio_ofs`, plus 16
    for a normal, 32 for a special or hyper, 8 in the air, less 8 or 16 in `routine_1` 1 or 2, less 32
    hit, blocking or down. The six values are sorted as unsigned bytes (a negative one counts as the
    largest; on a tie the higher `work_no` first) and take 6 down to 1 in that order: the smallest
    gets 6 and is drawn furthest back, the largest gets 1 and is drawn nearest. An effect copies its maker's `prio` when made, unless its code
    sets one: 0 and 8 to 11 put it in front of every fighter, 7 and 12 to 15 behind every fighter.
  - `disp_dir` 1 draws a sprite mirrored, facing right. An effect copies its maker's; some code turns
    it (`disp_dir ^= 1`: Iron Man's Repulsor Blast, the Corridor's side pillars, `shl38`) or sets a
    constant. With a constant, most code picks the pictures by the maker's facing instead (Omega
    Red's coil negates its direction when he faces right, `shl30_01`), so the piece still mirrors
    with him; Fatal Claw's two slashes (1 and 0, `shl07_02`) keep their facing on the screen.
  - Every sprite goes to the translucent list with `spr.trnsl = alpha`; the palettes' alpha nibbles
    are all 15. An effect starts at its maker's `alpha` (1.0, `CHAR_PART_COPY` copies +0x0DC to
    +0x19C), and some code lowers or fades it (Cable's Viper Beam 0.5, `pls17_00`).
  - Colour 2 (`pl_color_set`, the other side in a hyper's stop) sets `trans_flag` on the fighter's 8
    palette lines; `col_send` then sends each colour with red, green and blue halved, alpha kept.
- **Measured motion** (`tools/measure_motion.py`, `web/src/design/measured_motion.json`):
  - Ryu's Shoryuken (21/2) stays on the floor through its first 9 frames and rises from frame 9:
    68 dots up at its top, a 55-frame path that lands 44 dots ahead. Guarded on its first active
    frame, it reaches the top as Magneto's s.LP hits.
  - The Shoryuken's act (`s_pl00.c` `sp_shouryu`) steps its animation on the ground until a frame
    without a mark (`cg_type`, the frame's byte 1: 280 and 281 carry 0x80, 282 none), leaves the
    ground there at 8 dots a frame up, 6 across (`shouryu_init`), slowing by 0.5 up and 0.4375
    across; across stops when its speed would turn, and from the top it falls by 0.75 a frame
    (`shouryu_gravity`). Falling (`shouryu_fall`) it steps the animation only while the frame has
    no mark, so 284 (marked) waits from its start (frame 24) to the landing (frame 39, 17 frames in
    all), then 285, 103, 69, 103 and 102 play on the ground to frame 55. The same wait is in Ken's
    and Akuma's Shoryuken and in some 30 other acts (`s_pl02.c` to `s_pl36.c`); a jump's normals
    step every frame and go back to the jump's pose at their end (`pl_jump_ret`), and the
    knock-downs hold by their animation's loop.
  - A launch (`pl_dmg.c` `dm_blow_set`) first shows a hit animation by strength and stance: on the
    ground `dm_char_set`'s (a heavy standing 13/2) for 2 frames after the hit stop, in the air stance
    `dm_air_char_set`'s (13/10 to 13/12, a heavy 13/12) for 10. Then the flight's: 13/17 for a
    knock-down (`dm_07_1`), 13/34 for a snapback on the point (`dm_snap_fly`), which lands in 13/13
    and leaves in 13/34. Measured: Magneto's snapback on Ryu standing shows 13/2 for 6 frames (a
    4-frame stop) then 13/34; chained from the cr.MP, with Ryu still in its stun, 13/12 for 14 then
    13/34. A launch by Psylocke's blade from the ground (`dm_spark`) keeps the ground's 13/0 until
    the fighter leaves the ground and flies in 13/16 up and 13/21 down; a hit in that flight shows
    13/10, and the flight's animation starts over after it. The hit stop holds the launch's
    animation: after it, it goes on from its second frame (13/12: 351 through the stop, then 352,
    353, 354 for 4, 353, 352, 351).
  - A hit stop that starts in one step runs on into the next with the same animation: Magneto's
    meaty cr.LK holds Ryu's 13/3 on its first frame for 12 frames, and it goes on from there (345 on
    frame 14, 344 on 20).
  - A juggle hit in the frames the defender is held after a super's stop (the stop's length plus
    10) ends the hold there: he is still where the stop found him until then, and his flight plays
    from the hit.
  - Magneto's tri-jump from a stand (↓, then ↑ and the air dash ↘, j.LK): 2 frames crouching (3/1),
    the super jump's start 3 frames on the ground (1/6, its first frame a tick short), its rise 5
    (15.4 dots a frame), the air dash 5 (26/7 from its frame 2, from 47.7 dots down 6.7 a frame, 18
    dots across on its first frame and 8.4 a frame after, on its own 5 frames: the j.LK's first is
    where the dash's last left him; Ryu's push box then pushes him out 8, 16 and 8 dots), the j.LK from 21 dots, down 6.3 a frame outside its hit stop, to the landing on frame
    29; landing 21 frames (1/4), then 3/0 for 11 with ↓ held (from its frame 2).
  - Hit in the air, a fighter takes his reaction by the attack: Magneto's s.LP gives Ryu 13/10 (held
    through the hit stop), his s.HP a launch through 13/12, 13/18 and 13/23, the Shoryuken Magneto
    13/12, 13/16 and 13/21; each ends with the recovery 13/30 and the landing (3/0). He goes away
    from the attacker, facing him.
  - Thrown by Magneto's 15/0, Ryu is held 54 dots up at once (16/0), then cycles 16/0, 16/3 and 16/4
    against Magneto (16/3 and 16/4 swing him over to Magneto's front), and is flung away in 13/0 at
    about 13 dots a frame.
  - Walking after his guard stun with the arrow still held, Ryu goes back (0/3) at 3 dots a frame,
    or forwards (0/2) at 4 when the cross-up has turned him to face that way (← in `sg`, → in
    `xg`).
  - Walking pace, the median of every walking frame clear of the other point (more than 56 dots
    apart): Ryu 3 dots a frame back (0/3), 4 forwards (0/2); Magneto 2.5 back, 3 forwards. These
    are walk_spd_tbl's (chrmove.c) values over 256: Ryu 1024 and −768, Magneto 768 and −640. Walking
    into the other point both move half the overlap (`push_both`): Ryu's 4 becomes 2 a frame each.
    Walking away from each other, the two points stop 345.6 dots apart.
  - Ryu's push block with his call pressed on frame 1 and nothing to block (the bait) is a back
    dash: 2/1 for 2 frames (act 11, 11 dots back), then the HP's cr.HP (9/2, act 20), which slides
    on with the dash, 99 dots more, slowing to a stop 18 frames in. Without the call the same
    inputs are a cr.HP from a crouch (3/1), in place. Against the s.LP, which passes over him,
    holding ↙ gives the crouching guard (5/4) on 1 and 2, then the cr.HP (9/2) from 3, active on 12
    (traces `slp_pb`).
  - The mashed cr.LP: the press on frame 1 is lost (3/0 on 1) and the first jab (9/0) starts on 2,
    active on 5 (traces `*_mash`). A jab that hits or is blocked chains the cr.MP (9/1, record 7):
    the next LP press after its hit stop starts it on 16, active from 22 (hit stop 11). It hits
    Magneto again in the jab's stun, crouching reactions (13/6, then 13/7) where he crouched
    (traces `late_mash`, `slp_mash`, `thr1_mash`); against the bait Magneto blocks the jab and the
    cr.MP whiffs before his s.LP (traces `bait_mash`). A jab that whiffs is followed by the next
    after a frame crouched (3/1), every 16 frames (24, 40, 56: `hit2_meaty_lo+call_shimmy_mash`).
  - Against the late cr.LK the mashing defender guards from the low's first frame (5), as the
    proximity guard has it (`em_atck_out_ck`, trace `late_sg`).
  - Magneto's s.LP → LK pressed while chainable comes out as the chained cr.MK (10/1) from 19,
    active 21 (trace `slp_sg`). His cr.LP: start-up 4, active 3, 17 in all.
  - Ryu's stepping punch (20/0): its position moves 2 dots a frame on its 19th to 30th frames
    (sprites 270 to 272, `cg_type` 1), 24 dots in all, counted outside the hit stops; the rest of
    the 64-dot step is in the sprites. Both hit stops (10 and 12) lengthen it (traces `*_tech`).
  - The tech mash's stepping punch against the bait: Ryu walks in (0/2, 4 dots a frame) on 1 to 4,
    the punch (20/0) from 5; Magneto guards it twice, on 27 (hit stop 10) and 41 (12), and with
    the call the Corridor between them on 37 (12).
  - Ryu's Shoryuken blocked by the bait: Magneto's s.LP hits him at the top of the rise on 36,
    5 dots in front of his start and 68 up, and he falls from there (13/10, 13/23, 13/30).
  - After the throws' s.HP (thr1 over on 44, thr4 on 50) Magneto, still holding →, walks in (0/2,
    3 dots a frame) where Ryu guarded it (`sg`, `cg`, ↖ and the chicken guards); where the s.HP
    hit (the test holds ↙ 2 frames after Magneto's hit) or with the call (↙ from 20) he crouches
    (3/1).
  - Push block: the blocked attacker stays in his attack (no guard) and is pushed back about 197
    dots, from 12 frames after the contact (16 dots a frame at first); the defender moves 6 to 8.
  - Captain Commando (Ryu's call, A1 in the get-up) is in the air from frame 2 (1/1), on the floor
    on 23, and starts his Corridor (22/8) on 24. With Ryu hit or thrown on 23 he goes into 24/4 on
    24 and hops off (24/2) on 66: `act_change_assist_end` sets `timer0` 40 and leaves once it counts
    below zero. No cell of the first decision hits him.
  - The Corridor on Magneto (16 call cells hit him, 57 see it guarded). Hit on the floor (frame 36
    to 37) he holds a ground reaction for 14 frames, standing 13/2 or crouching 13/8, hit stop 12,
    then 13/17 launches him along Captain's facing at 12.76 world units a frame across and about
    22 a frame up at first, slowing by about 0.75 a frame each frame: about 790 units up at the
    peak on 82 (13/22), falling in 13/30 from 90. The traces show one Corridor hit, no camera
    fields, and his x held about 570 units from Ryu's (the farthest two points get apart).
    Guarded, he guards from 24 (5/4 crouching, 5/0 standing after the bait and the Psy-Blade) to
    68, then 5/6, crouching from 74.
  - The tech row with the call (cr.LK, s.LP and tri-jump front meaties): Ryu, hit on frame 1, is
    free on 23, steps (0/2) and does the stepping punch (20/0) from 25. Magneto guards the Corridor
    on 37 crouching (5/7, hit stop 12) and the stepping punch's two hits land on him in it: 47
    (13/7, Ryu's hit stop 10, `r_se` 150) and 61 (13/8, hit stop 12, a slide of about 130 world
    units from 75). Captain's hit stop counts down from the guard alone: neither hit is the
    Corridor's. Magneto stays on the floor, crouching from 98. Without the call the same stepping
    punch is guarded standing on the same frames.
  - Psylocke's Psy-Blade (21/12) starts on frame −1 after 20 frames in the air (1/1, to frame −3)
    and one landed (0/0, frame −2). Whiffed, she
    rises to 85 dots by frame 21, falls in 1/9 on 22 to 42, lands in 21/14 on 43 to 57, stands on 58
    and is in 24/4 from 59; guarded, all of it comes 4 frames later (its hit stop). She stays in
    24/4 to the end of every trace (at least 68 frames). It hits twice, on frames 2 and 9 (hit stop
    4 each): the second launches a standing Ryu out of 13/0 into 13/10, or hits his standing guard
    again; it passes over a crouch (one guard, on 2).
  - Magneto's opening before the throws (thr1, thr4): he comes down from the knockdown's j.HP
    (11/2, then 1/10), lands (1/3) on −25 and walks in (0/2, 3 dots a frame). From −16 his push box
    meets Ryu's, who is getting up (17/0): both are on the ground, so each moves half the overlap
    (`pl_push` `push_both`), Magneto on at about 1.5 dots a frame and Ryu back 29 dots by frame 1.
  - Magneto's opening in the other cells: the same fall and landing at 31 on −25. Before a ground
    meaty he walks in for 2 frames (to about 22) and floats in 0/4 (155 to 168, sinking 6 dots)
    until his attack; a crouching attack (the cr.LK, the cr.HP) has 3/0 for its 2 frames before.
    Before the bait he plays the whole landing (1/3, 220 to 229) to −7 and walks back (0/3), 2.5
    dots a frame, from −6.
    Before the tri-jump in front: landed to −18, 3/0 on −17 and −16, the super jump straight up
    (1/6) from −15 (off the floor on −11), the air dash down-forward (26/7) from −7 and the j.LK
    (12/0) from −2; against a fighter crouching on frame 1 (the crouch guard, the Shoryuken's
    motion, the mashed cr.LP, the push block) all of it a frame earlier. Before the cross-up: 3/0
    on −24 and −23, the forward super jump (1/7) from −22 (off the floor on −18), the air dash
    (26/7) from −10 and the j.HK (12/2) from −7.
  - Ryu holding ↖ against the frame-1 throw's s.HP guards it from frame 1 (5/0, 5/3 from 6 to
    34) and is in the air on 35: the air guard (6/0) to 41, 6/1 on 42, 1/9 from 43. He goes back
    4.12 dots a frame and up 10.0, 19.6, 28.7 … to his top, 123.6, on 58 (24 frames after 34): a
    parabola.
  - After the tri-jump's ↓+LK in front: pushed out of Ryu to 3 by frame 0, it holds there through
    the hit stop (1 to 11), lands (1/4) on 12 at 9 and crouches (3/0) from 14.
  - The Psy-Blade on a crouching Ryu: 13/6 from the contact, then the same launch (13/10 on 7).
  - `pl_frame_jump` (pl_sub.c) steps the animation once, then with low bits n in the old frame's
    `cg_prm` reloads the frame n − 1 before it (`cg_adrs` from before the step), its counter one
    longer, and steps it once: that frame starts again at its full length. Its "same frame: stay"
    test compares an unsigned copy of `cg_prm` with the signed field, so for a jump code (bit 7) it
    never passes and the reload comes on every hit stop frame, whether or not the step left the
    frame. The reload doesn't set `frame_box`: the boxes stay those of the frame the step reached.
    Magneto's j.HK (661 to 663 0x80, 663 0x83: back 2) cycles 661, 662, 663. Psylocke's blade
    (539 0x81, back 0) holds 539 with its counter at 2 through both hit stops (traces
    `dashpsy_*`), so the frame after each stop is 539 again, then 540 and 541: its second hit
    (539 again, `cg_type` 1) comes on frame 9, guarded or hit. On hit the first lifts Ryu (13/0
    or 13/6, then 13/16 on 8) and the second catches him in the air (13/10).
  - The True Reversals Shoryuken cells with the call: Captain comes in on frame 1 and the
    Shoryuken starts on frame 1, as without the call. It hits Magneto on 4 against the meaties,
    the s.LP, both tri-jumps, the throws and the late low, and the Corridor finds him down
    (whiff); it hits Psylocke on 4 and Magneto guards the Corridor on 37; against the bait it is
    guarded on 4, Magneto's s.LP hits Ryu on 35 and the Corridor hits Magneto on 37; against the
    dash-in cross-up it whiffs and Magneto guards the Corridor on 37.
    Every character's `plXX_com_ck` (Ryu's `pl00_com_ck`, 0x0CE3001C in his overlay) tries
    `pl_v_combi_ck`, then `pl_assist_ck` (0x8C054B34), and returns as soon as a call goes
    through, before any special is read. The A1 press on −12 starts `partner_ck`'s 16-frame count
    (0x8C054634, `assist_timer` +0x24A: 4 on frame 0), and the call goes through in the first
    command check that runs with Ryu standing. True Reversals runs that check (`pl_wait_com_ck`,
    0x8C053CF4) inside the get-up's last step, with the buffered LP made to read as changed; the
    call goes through there (count 0, `delay_change_flag` +0x29C set), so the wrapper runs the
    check once more and the Shoryuken is read. Frame 1's second pass (`pl_act_set`'s
    `move_again_flag`) reads LP as held, not changed, so that reread is the Shoryuken's only
    chance. Measured (`tests/autotest/test_tr_assist.py`, against the bait): with A1 on −12 or
    −13, or pressed with the LP, both come on frame 1; A1 on −14 runs its count out in the
    wrapper's check (no call) and the Shoryuken starts on frame 1. In the original game the same
    call goes through on frame 1's second pass (pressed on −13 or later; on −14 the count runs out
    there and no partner comes), and the frame-2 Shoryuken comes out on 2.

## Shared character tables (1ST_READ.BIN)

`tools/game_tables.py` reads these into `web/src/design/game_tables.json` (file offset = address −
0x8C010000); each equals the decompilation's initialiser in `chrdef.c`, `chrmove.c` or `pl_main.c`.
By character id (`pl_type`, 59 rows) unless noted.

| Address | Table | Shape |
|---|---|---|
| 8C14E6F0 | `guard_back_tbl` (push block, static in `act_guard_back`; code at 8C04929C points to it) | 28 |
| 8C14F13C | `dm_pow_tbl` | 16 |
| 8C14F15C | `back_spd_tbl` | 16 |
| 8C14F17C–8C14F1C6 | `back_step_0`..`4`, each ending in −1; `back_step_tbl` (8C14F1D4) points to them | 5 lists |
| 8C14F1E8 | `weight_tbl` (no symbol; found by its bytes, just before `weight_diff_tbl`) | 59 |
| 8C14F223 | `weight_diff_tbl` | 16 |
| 8C14F2DE | `pl_size_tbl` (no symbol; the first number is the camera's `size_top`) | 59 × 4 |
| 8C14F52C | `armor_tbl` (no symbol; matched by its bytes only) | 59 × 2 |
| 8C14F618 | `prio_ofs_tbl` (no symbol) | 59 |
| 8C14F654 | `change_in_ofs_tbl` | 59 × 3 |
| 8C14F7B8 | `walk_spd_tbl` | 59 × 2 |
| 8C14F8A4 | `walk_spd_up_tbl` (no symbol) | 59 × 2 |
| 8C14F990 | `walk_spd_armor_tbl` | 59 × 2 |
| 8C14FA7C | `jump_spd_tbl`: up, forward, back × spd.y, acc.y, spd.x, acc.x | 118 × 3 × 4 |
| 8C15058C | `jump_limit_tbl` | 59 × 2 |
| 8C150678 | `jump_limit_up_tbl` (no symbol) | 59 × 2 |
| 8C150764 | `sjump_spd_tbl` | 59 × 3 × 4 |
| 8C150CEC | `sjump_limit_tbl` | 59 × 2 |
| 8C150DD8 | `sjump_limit_up_tbl` (no symbol) | 59 × 2 |
| 8C150EC4 | `sjump_fall_tbl` | 59 |
| 8C138D40 | `hit_se_tbl` (sound.c; no symbol; its one reference is the literal at 8C0423E4) | 29 |

`pl_jump_spd_set` reads only rows 0–58 of `jump_spd_tbl` (the code at 8C04FCCA indexes
`pl_type * 12 + (jump_dir + 1) * 4`); rows 59–117 repeat them, except row 107. The forward entry's
spd.x is negative in the file. `chrmove.c` has no speed-up jump table: `pl_jump_spd_set` multiplies
by 1.25, 1.5 or 1.1 in code. The stop values of `hyper_ef.c` (timer 44, 20, 64, 92; hit stop 10
and 1) are immediates in its code, not data.

## Unused animations and dead move routines

Each character's animations sit in section 5 of `PLxx_DAT.BIN`, which the game keeps at the
character's +0x168 (`tools/sprite_dump.py`). `docs/anim_groups.js` lists the 656 animations that
nothing plays, 95 of them a single frame long. 230 of them are duplicates: each picture they show
(a frame's sprite cells and zoom, with the marks an always-on overlay reads) is one another
animation of the character shows, and the other way round; 213 copy a played animation. 3 of them are undetermined: Felicia's 27/4–27/6
come only from her special 21/20 at attack level 2, which only the computer opponent's script
data could give. `tools/anim_verdicts.json` holds what was read by hand from the code: where and
how the game plays 405 animations whose number the code works out in a match (an aim, a piece, a
random pose), or which share their frames with a played entry, and why nothing plays the rest. The audit counts any code
that sets an animation, even code that never runs. So these move routines, whole in the code with
their animations and hit records, are found only by their move type (`pl_sp_type`), which nothing
assigns, or by their command table, which nothing checks:

| Character | Move | Routine | Animations (group/entry) | Why it never runs |
|---|---|---|---|---|
| Silver Samurai (2f) | Bushin (hyper): a stance and a chain of five after-images (`shl2f_03`), no hit and no meter | `s_pl2f.c sp_bushin` | 21/15, 21/16; the after-images play 20/3, 20/4 | `com_bushin` (↓↙← + both kicks) never checked. The Mayhem features `samurai_bushin` and `samurai_bushin_shadows` check it |
| Silver Samurai (2f) | vanish into a ribbon and back, ground or air | `s_pl2f.c sp_09` | 21/19 | type 9 never assigned; no command |
| Dan (23) | Air Hisshou Buraiken (hyper), 10 hits, records 0x4D/0x4E | `s_pl23.c sp_jburaiken` | 22/4, 22/5 | `com_jburaiken` (air ↓↙← + LK+HK) never checked; its hit count never ends |
| Bone Wolverine (39) | Fatal Claw (hyper), record 0x44, effect `shl07_02` | `s_pl39.c sp_fatal` | 22/11 or 22/12, 22/13, jump 1/1 from frame 8 | `com_fatal` never checked; type 6 never assigned |
| Bone Wolverine (39) | Berserker Charge (hyper): `speed_up_timer` 480, record 0x60 | `s_pl39.c sp_charge` | 22/14 | `com_charge` never checked; type 7 never assigned |
| Bone Wolverine (39) | Berserker Slash, records 90–92 | `s_pl39.c sp_slash` | 21/36, 21/39, 21/40, 21/41–43 | `com_slash` never checked; type 3 never assigned |
| Chun-Li (1b) | Shichisei Ranka (air hyper throw), records 0x5D, 0x22 | `s_pl1b.c sp_shichisei` | 22/11–22/15, all one 5-frame placeholder that runs into 15/2 | `com_shichisei` never checked; the art is not in the data |
| Mega Man (1c) | Rockman 10th Anniversary logo in a projection bubble (sprites 263, 264) | none | 25/13 and 26/13, one animation (offset 0x6C14) | no `pl_char_set` of 25/13 or 26/13; no animation runs into it |
| Mega Man (1c), Roll (1d) | Dr. Light talking in a projection bubble, facing the other way from 27/36 (Mega Man's sprites 292–301, Roll's 859–868) | none | 27/37 | no `char_set` of 27/37 and no `pls1c_00_data` entry for it; no animation runs into it. Rush's wins show 27/36 |

### Turning on Bushin and the sliding Sonic Hurricane

Both moves are whole routines that nothing calls. Each can be shown by changing bytes in place,
with no added code, at the cost of one move the character already has. The features
`samurai_bushin` and `guile_sonic_slide` add a command instead, and keep every move.

A character's code is on the disc six times (`S_PLxxA`–`F.BIN`, one for each team slot), so an
edit in it goes into all six files at the same file offset.

**Bushin in place of Toki-Hyo and Toki-En** (one byte a file):

| Where | Bytes | What it does |
|---|---|---|
| `S_PL2FA`–`F.BIN` 0x348 | `0A E2` → `04 E2` | `elem_k_ck`: ↓↙← + kick starts `pl_sp_type` 4 (Bushin), not 10 |

It needs a bar to start, because `elem_k_ck` checks for one, and spends none.

**The sliding Sonic Hurricane in place of the Sonic Hurricane** (one pointer a file, and one byte):

| Where | Bytes | What it does |
|---|---|---|
| `S_PL02A`–`F.BIN` 0x253C | `E4 11 06 8C` → `80 1A 06 8C` | `hurricane_move` makes `shl02_04`, not `shl02_01` |
| `1ST_READ.BIN` 0x8C061B74 | `05 E6` → `04 E6` | `shl02_04_init` plays 23/4, which has an attack box, not 23/5, which has none |

With the first edit alone the boom slides out and never hits. With both it hits 8 times.

**With their own commands** (the two features). Each points the character's literal of
`pl_vcounter_ck` (`S_PL2F` 0xC8, `S_PL02` 0xC4) at a piece of new code (`tools/move_command.py`)
that calls it, then reads one more command:

| Step | Bushin | Sliding Sonic Hurricane |
|---|---|---|
| Command | the game's own `com_bushin`, ↓↙← + both kicks | a new record, ↓↙← + both punches |
| Meter | none | 1 bar, checked before it starts |
| Start | `com_sw_set`, `pl_sp_type` 4, `act_st_set(N_SUPER)` | the same, with `routine_3` 1 to mark it |
| More | nothing | entry 0 of `shl02_01_boom_jmp` (0x8C151E88) makes `shl02_04` when `routine_3` is 1, and the 23/4 byte above |

What the moves are, once on:

- **Bushin** is a stance of 45 frames and five after-images behind him, 32 dots apart and 8
  frames apart, that stand for 120 frames and dissolve. They have no attack box and can't be hit.
  `bushin_move` counts `type` down from 3 and nothing reads it. There is no more of it in the code.
- **The sliding boom** starts at 8 dots a frame, slows by 1/8 dot a frame to a stop, and hits every
  12 frames for 92 frames. Its first hit uses attack 0, his standing LP, because `shl02_04` sets its
  own attack number after 12 frames: the same 4 damage, but no chip. All 8 hits combo.
- `shl02_05` is only a picture (23/7) that slides out with the boom. The feature makes it too. The
  boom works without it.

**The finished versions** are features of their own, so the moves as the game holds them stay
available:

- **`guile_sonic_slide_finish`** goes with `guile_sonic_slide`. The boom's last hit starts with 8 of
  its 92 frames left. Entry 1 of `shl02_04_jmp` (0x8C151ED0) points at a piece that calls
  `shl02_04_move` and from that frame sets `atck_no` to 0x41 (`pl02_at_hurricane_end`), the Sonic
  Hurricane's own last hit. It does 20 damage before scaling and knocks the opponent away. All 8
  hits combo.
- **`samurai_bushin_shadows`** takes the place of `samurai_bushin`. In X-Men: Children of the Atom
  the images are shadows: they follow him in single file about 8 frames apart, repeat what he
  does, and hit on their own until enough hits or time have passed. Entry 1 of `shl2f_03_jmp`
  (0x8C15673C) points at a piece that does this with the game's own five images. The first image
  keeps a history of his position, picture, boxes and attack. Image k shows the entry
  8 × (k + 1) frames back, and enters itself in the hit check with `atck_flag` 0x40, which is a body
  attack without `HIT_OWNER`, so his own hit stop and chains are not touched. Its `hit_data_tbl`
  points at a private copy of the attack's record.

| Bushin | Children of the Atom | `samurai_bushin_shadows` |
|---|---|---|
| Cost | 71 of 142 X-Power | 1 bar |
| Shadows | about five, in his colors, behind him | the game's five images |
| Hits | 16 seen from heavy attacks. Heavy ones use them up sooner | 32 to spend: a heavy attack uses 2, others 1 |
| Time | short, not measured | 480 frames after the stance |
| Damage | about 13% for 16 heavy hits | a quarter of his own attack's, 1 at the least |
| Hit during the stance | he keeps them | he keeps those that formed |

An effect's work can hit like a character: any work entered with `hit_work_set` is checked with its
own `frame_box`, `hit_box_tbl`, position, facing and scale, and `pl_damage` credits the player at
`work_no`. An effect's work is only 0x1D0 bytes, so nothing past `act_st` can be read from it.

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

Anakaris's Pharaoh Magic (`s_pl04.c` `magic_shot`) makes its last shot with `shl04_00_set(pl, 2)`,
the coffin that drops from the top of the screen, then sets the coffin's dir (+0x22) to 1 when the
player holds Start. Nothing reads it. The coffin's first frame calls its setup through the table at
0x8C152070 by type: entry 2 (0x8C152078) is `shl04_00_magic_init` (0x8C064102), which turns it the
other way, sets its hit and ends with `pl_char_set(work, 22, 14)`. 22/15 shows the same pictures
with no boxes. Nothing plays 22/23, a big fist in a gold cuff (sprite 0x2D1, 160 by 120 dots,
centred on its position, one frame of 8 game frames that ends the animation, attack box 77:
32 by 80 dots against the coffin's box 81, 146 by 32), nor 22/24, a smaller fist (sprite 0x2D2,
box 78). The Mayhem feature `anakaris_fist` (`tools/anakaris_fist.py`) points entry 2 at a piece
that runs the setup, then sets 22/23 when dir is 1: the fist falls the coffin's way, does its damage,
shakes the screen as it lands and rises out of sight after its 8 frames.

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
has its own frames: 22/11 to 22/15 point at one 5-frame placeholder and 23/9 to 23/16 at her entrance. The
pictures' art is in her file, in no frame: sprites 433 to 437 are the five kanji, and 438 to 458 three star
flashes (small 438 to 443, medium 444 to 450, large 451 to 458), all centred on their origin. The
stars' cells ask for palette line 14, and she has lines 0 to 7, so the game draws them in whatever
is there. Their pixels are an eight-step ramp, which her line 2 (white to blue, the title's own
line) fits. That line 2 is the one meant is read from the art, not known. Section
5 holds six frame spans that no table, continuation or `pl_char_set2` reaches: +0x1714 (44
bytes), +0x1910 (24), +0x2840 (24), +0x31AC (164), +0x3380 (164) and +0x3DE4 (244). Grip 9
(section 3, 1024 bytes a victim, 8 a grip; 82 dots for Ryu) and the knock-away record's vector
(0x22 +8 = 4) both lie on the side away from her kick: as the data has it the caught victim is held
behind her, turned round (`xor #1,r0`, file 0x2F4A), and flung on backward. The dash is level, so
it reaches a standing opponent only from a low (tiger-knee) start; during the freeze `game_stop`
is 0 and the round's frame counter runs. The Mayhem feature `chun_li_shichisei`
(`tools/chun_li_shichisei.py`) checks the command, builds 22/11 and 22/14 from her jumping LK (a
level side kick, its attack box 42 to 66 dots above her origin; Kaku Yoku Da's kick has it 68 to
90 up, over a standing opponent from any dash height) in the span at +0x3DE4, and the kanji and the
stars from their own sprites in that span and the ones at +0x1714, +0x1910, +0x31AC and +0x3380
(the places stay the game's: `shl1b_00_10_pos` is MvC1's Big Dipper, 480 by 412 pixels), fills record 0x5D from her Senretsu
Kyaku kick (0x45), holds the freeze for 224 frames, and points kind 8's three routines at
a piece that adds, on the catch's first frame, `flash_white_set` (unless `Sys->no_flash_flag`),
a level-3 screen quake and `Vib_req(pl_no, 5)`; in the hold, the hyper background's colour (the
low four bits of `vs_sys_w->hyper_bg_req`, read each frame: 1 blue, 2 green, 3 red, 4 white)
stepping every 8 frames; and in the hold's last 24 frames, every 2nd frame, a `hitmark_set` kind-4
spark at a random point on the victim with `hit_se_req(victim, 3)`, the common bank's heavy hit
sound. A hit's sound is `dm_se_req` (0x8C0422FE): the record's `hit_se` (+0xD) picks one of 29
entries of `hit_se_tbl` (sound.c; 0xFF is silent), `heavy_se` may swap it on the combo's first
hit, and `pl_se_req` (0x8C04223A) plays it panned to the fighter's place on screen;
`hit_se_req(pl_w, no)` (0x8C0424A6) plays sound `no` the same way. Chun-Li's records use sounds
0 to 3 (3 on her hypers' hits, `hit_se` 8 and 12). It keeps the data's hold, which is MvC1's:
the victim behind her back, drawn behind her (`catch_pos_set`: a grip with prio > 0 puts the
thrower in front; a smaller `prio` draws nearer, `pl_prio_set`), turned round and flung on
backward (36 damage on Ryu: 4 and 32). A white flash (flash mode 1) draws no sprites and no stage, only the far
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

Colossus's lift-and-hurl animations are in `PL32_DAT.BIN` (group 15, section 5): 15/11 (32 frames,
0x3C74 into the section) crouches and reaches (frames 0 to 11), raises both arms straight up
(frames 12 and 13; 13 has `cg_type` 1), winds up one arm (14 to 21) and throws (22, `cg_type` 1),
then strides (23 to 31); 15/19 (9 frames, 0x3BBC) is a two-handed hurl, `cg_type` 1 on frames 4
and 8; 15/12 (0x4274, two frames of 8, looping) leans back with both arms up behind his head and
the legs tucked, as in a jump; 15/20 (0x3EF8) is a lunging one-hand reach (frame 0, 16 frames)
and then six frames curled in a tumbling ball. None of them has a grip or a frame box. His
throws are `pl32_catch` by `catch_no`: 0 and 4 the Giant Swing (15/0 to 15/2, record 0x20, 24
damage, its toss `damage_type` 0x22, `FLY_SCREEN`), 1 the kick throw (15/3: lifted onto his
shoulders on grips 8, 10, 11, 12, 14 and 15, a hop, a sit-out slam; 15/23 is its frames 4 to 8;
record 0x21, 16, `catch_type` 2) and 2 the punch throw (15/6, a bridge suplex backward; record
0x22, 16, `catch_type` 16); `pl32_hold`'s table has five entries, for `catch_no` 0 to 4. His
special moves are types 0 to 6 (`pl32_sp_atck`), his commands use `com_w0` to `com_w3`, and his
Super Armor is ↓↙← + both punches. His routine table `pl32_tbl` is at file 0x3380 of
`S_PL32A.BIN` to `S_PL32F.BIN` (six copies loaded 0x8000 apart from 0x8CE30000): `pl_tbl[1]`
`pl32_com_ck` +0x1C, `[8]` `pl32_sp_atck` +0x24DC, `[10]` `pl32_catch_set` +0x28DC, `[11]`
`pl32_catch` +0x2FE8, `[12]` `pl32_hold` +0x3204 from the slot. His hold table (section 3, file
0x11B9A0: a row of 128 grips for each victim, 8 bytes each: x, y, the victim's group-16 pose,
dir, prio, turn) has grips 27 to 127 empty for every victim but Servbot (whose row has data from
80 on); grip x is negative in front of him. Grip 14, the kick throw's victim lying flat over him,
is pose 15 (flat) for every victim. His hit records 0x24 to 0x2F (section 8) are empty.

A thrower holds his victim only while he sets `catch_flag` (+0x1EA) each frame of `PL_CATCH`
(routine_1 1); a frame without it, `pl_caught` drops the victim. The engine calls the thrower's
`pl_tbl[12]` on the victim each frame to place him. While a throw holds, neither fighter can be
hit: `pl_main` clears `dm_flag` each frame for `PL_CATCH` and for `PL_CAUGHT` with no
`catch_type`. The throw check (`pl_catch_ck`, 0x8C045790: the thrower's frame's throw box, and
`catch_stance_ck`, `catch_ck`) refuses a lying target (`pl_stance` 3), a target in hit or block
stun or guarding, and one in the air; `pl_catch_set` (0x8C0522E0) does not check: it links the
two, calls the thrower's `pl_tbl[10]`, sets routine_1 1 and 2 (`PL_CAUGHT`, action 31) and copies
`catch_no` to the victim. Cyclops's command throw is that check behind a command record (→↘↓↙← +
punch, `com_catch`). A held victim is let go when the thrower sets his `catch_type`: 1
`caught_blow` throws him along the record in his `atck_no` (`catch_blow_spd_fix`: angle (40 −
vector) & 31 of 32 steps, so 24 is straight forward and 0 straight up; `FLY_SCREEN` in its
`damage_type` sets `fly_screen_flag` +0x235, the screen following him), 2 `caught_slam` slams him.
`jump_dir` +0x1D3 is −1 straight up, 0 forward and 1 back (`pl_jump_spd_set`).

Normal and command throws start from a throw box: `pl_catch_ck`, or `pl_catch_ck2` (0x8C0457E0), which leaves out the
stance rules. With no one in reach a normal throw's press is the normal attack (`pl_nml_atck_ck`),
and a command throw is its whiff. Four command throws are only done in reach: Akuma's →↘↓↙← + HK and Dhalsim's
→↘↓↙← + HP are the Tatsumaki and the Yoga Flame out of it, Cyclops's →↘↓↙← + punch is
his Optic Sweep, and Zangief's ↓↙← + LP is a jab. A finished command asks `com_ok` (0x8C055920; the command record
in r5: its direction count +0, flags +2, move number +4) if its move may start. Holds taken off a hit
(`pl_sp_catch_ck`, `pl_ef_catch_set`) don't use the throw box. `tools/tandem.py` lists the
command throws by their records (`THROWS`).

The Mayhem feature `colossus_lift` (`tools/colossus_lift.py`) is the overhead lift of Children of
the Atom as a command throw: ↓↙← + one punch on the ground, on command work `com_w11` (+0x3C4);
with both punches the same motion stays his Super Armor (the hook passes both-punch presses on
to `pl32_com_ck`). With the opponent lying within 270 units across and 24 of his floor, or in
reach of `pl_catch_ck` with Colossus's x moved 70 units forward for the check alone (so his
throw box reaches 70 units further and every throw rule still holds), it sets throw number 5
(with the no-escape bits, 0xC5) and calls `pl_catch_set`; with neither it starts special move 7,
which holds 15/20's reach (given his standing body boxes) for 41 game frames. It points
`pl32_tbl[1]`, `[8]`, `[10]`, `[11]` and `[12]` at code that handles those and passes the rest
on to his own. The lift plays 15/11 from frame 4 and holds frame 13; the victim is placed from
frame 12 on, on grips 27 to 33 (15/11 frames 12 to 21, 15/19 frames 0 to 4, 15/12, and 33 the
hold's grip with pose 14 for a hit), each made from that victim's grip 14 moved up to his hands.
Holding him, ↑ jumps that way (`pl_jump_spd_set`; a super jump when ↓ came in the 12 frames
before) on 15/12, back to 15/11 frame 13 on landing; → or ← alone do nothing. Each landing hits
him: his `atck_no` record 0x27 (6 damage) or after a super jump 0x29 (12; the landing clears
`sjump_flag` +0x1FC, so it leaves −1 in his `timer1` for the hit),
`dm_hit_w` Colossus, `catch_damage` (0x8C05933C, which applies the record and draws no mark),
`combo_hit` (0x8C059F64, the combo count), `catch_pos_set` to put him at the hit's grip first
(the engine places a held victim after the thrower's routine, so his position is still the
last frame's), `hit_mark_set` (0x8C0FDAB6: a mark at a fighter's position plus an offset; here
mark 0, 130 units above him) and `down_se_req` (0x8C0423AC, the sound of a body against a wall:
48, or 49 for a heavy fighter), then 10 frames at grip 33; a landing that knocks him out lets
him go. ↓ + punch or kick hands over to his kick throw (`catch_no` 1) at 15/23, or in the air at
its fall 15/7, so he lands in the sit-out slam; its record is 0x28 (0x21, his kick throw's, with
30 damage), written over 0x21 after `pl32_catch` sets it while +0x2B7 (unused `tlocal` byte) is
set, which only the lift's pile driver sets and every throw start clears; ← + punch to his punch
throw (`catch_no` 2) at 15/6 frame 2; → or no direction + punch plays 15/19 and lets go on its
`cg_type` frame with `catch_type` 1 and record 0x26 (0x20 without `FLY_SCREEN`); kick with no
direction, → or ← (turning round), and punch or kick in the air without ↓, play 15/11 from frame
14 and let go on frame 22 with record 0x24 (record 0x20 with 28 damage, vector 27 and power 16)
on the ground and from a super jump, or 0x25 (the same without `FLY_SCREEN`) from a normal jump.
Each throw has his yell (`pl_voice_req`, 0x8C042008): voice 6, his punch throw's (15/6 frame 5,
which the suplex plays itself), on the hurl and the throws across the screen; voice 5, his kick
throw's (15/3 frame 2), on the pile drivers and on the throw from a super jump. A voice or sound
an animation frame asks for is its byte 12 (`cg_se` +0x14C: 1 to 63 a voice, 0x80 on a sound).
300 game frames after the grab (`timer0`; the throws stop it), or once the victim has made 24
new presses of a button or the stick before a throw (`lever_sw_renda_ck`, 0x8C055D7A, counted
in +0x2B5) and 120 game frames have passed (`timer0` down to 180), he is let go with `pl_act_set(victim, N_AIR_RECOVER)` (0x8C0532A8, action 15) and a
hop, and Colossus stands (`pl_stand_ret`) or falls (`pl_jump_ret`). Measured against Ryu
(`tests/autotest/test_colossus_lift.py`): his crouching HK leaves Ryu lying and the lift takes him
if it comes before Ryu's wake-up; it takes him standing 170 units away, not 210; Ryu is held 236
units above Colossus's feet; a jump carries him 144 units forward or back, a super jump to 548;
the pile driver does 22, the suplex 16 and the hurl 24; the throw across the screen does 28 and
peaks at 857 (1,275 from a super jump), reaching the stage's edge with the screen following, or
about 560 units on screen from a normal jump; a Ryu mashing LP and LK every frame breaks free
120 game frames after the grab (95 screen frames at turbo speed), and his next press there can turn the air recovery into an air attack.

Its anti-air twin is ←↓↙ + one punch on the ground (the motion of Zangief's Iron Body), on
command work `com_w12` (+0x3CC), checked after the lift's record; it starts special move 8.
`com_nml_ck` waits for the punch 15 game frames after the last direction (a light button needs
2 of them left, a heavy one 4), so a punch 10 frames late gives a crouching normal; the hook adds
8 frames to the anti-air's wait when its motion completes. It plays 15/10 (32 frames, unused),
whose frames 0 to 10 are 15/19's 8 to 3 and back to 8 (reaching up and forward and bringing the
arms down, 39 game frames, the end on 10) and frames 11 to 15 15/19's 4 to 0 (the pull over,
`cg_type` and the end on 15), with the hurl's grips and his standing body boxes, so he can be hit
all through it. In its game frames 6 to 19 (rising and reaching) the opponent is grabbed if he is
in the air (`pl_stance` 2), with the lift's other conditions, his position from 120 units behind
Colossus to 360 ahead and up to 340 above the floor, ahead and up adding to 530 at most (the
move's sprite on those frames, 15/19 frames 6 to 3, reaches 70 behind, 220 ahead and 364 up; the
fists reach higher only nearer him, about 215 ahead and 280 to 320 up at their highest, frame 3); `catch_set` then plays 15/10 from frame
11 (12 when caught from game frame 18) and the pickup ends on 15/11 frame 13, the lift's hold.
With no grab the move ends with frame 10 and he stands. Measured against Ryu: a jump-in is
grabbed 147 units ahead and 240 up, a jump straight up just ahead 162 ahead and 232 up, ones 216
and 312 ahead at 203 up, a fall from a super jump 132 ahead at 258 up; a super jump rising past him (600 to 720
units over him in the window) or falling past him above his fists (700 to 386 up in the window)
is not grabbed, nor is a standing Ryu or one jumping 400 units away. A flying Sentinel 205 up is
grabbed 320 ahead, 274 up 242 ahead but not 258.

Dhalsim's counter poses are in `PL25_DAT.BIN` (group 21, section 5): 21/8 (the pose for 60 frames,
then five frames of 6: a lunging palm), 21/9 (the same crouching) and 21/10 (the pose
hovering about 28 units up, then four frames of a flying lunge), all on his body frame boxes
48, 49 and 50 with no attack box; 20/10 to 20/12 are their first frames alone (60 frames each)
on frame boxes 44 to 46, whose catch zones are hit boxes 46 (50 to 120 units ahead, 64 to 172
up), 47 (down to the floor) and 48 (96 to 208 up). Nothing plays any of them. The game's counter
stance is `push_ck` (0x8C045C0C), run before the hit check each frame: a fighter with
`ATR_COUNTER` (0x80) in `dm_attr` +0x1AE whose frame box's `atck_box2` is 0 or less (the low 13
bits a hit box) catches any opponent fighter's attack box that touches it, projectiles never;
the counterer gets hitstop 10, `dm_flag` 0 that frame, `catch_ng_timer` 8 and `ATR_COUNTER`
cleared, the attacker hitstop 11, and `clash_mark_set` plays the clash and sound 63. It doesn't
look at the attack's kind or record who it was. Cammy's Cannon Revenge sets the flag over
her animation's marked frames and flashes her through nine palettes (`ef_color_set`,
0x8C03544C); Magneto's Forcefield for 16 frames (20 for the light one).

The Mayhem feature `dhalsim_counter` (`tools/dhalsim_counter.py`) plays them as three counters,
all on ←↓↙ (one record on command work `com_w11`, +0x3C4), move number 14: + punch the medium
counter (21/8) and + kick the low counter (21/9) on the ground, + any button the air counter
(21/10) in the air. Frame boxes 44 to 46 become the poses' first frames with his body boxes and
a counter box: the low counter's zone 47, and for the medium and air counters a new zone, hit box
161 (from just behind him to 167 ahead, 150 below his feet to 249 up), which reaches jump-ins.
Frame boxes 79, 85 and 111 (unused) give the strike's frames 1 to 3 an attack box (hit box 159
for the low strike, 0 to 333 units ahead and 257 up; 160 for the others, 0 to 300 ahead and 43
below to 386 up). In the air the stance drifts as air Yoga Fire does (`sp_fire` in
`s_pl25.c`): his speed across divided by 16 and up by 8, no push across, gravity divided by 64.
Each frame of the catch window the stance sets `ATR_COUNTER` only while no opponent has an
attack under way (`cg_atck_flag` +0x14A & 0xE0) that it doesn't counter, by the attack's record
(byte 2: & 0x0F 4 a low, 0x20 a hyper combo) and the attacker's stance: the low counter takes
lows from the ground, the medium counter anything but a low, the air counter anything, hyper
combos never. Dhalsim blinks white meanwhile (`ef_color_set` with his get-up glow's palette
`pl_color` × 5 + 4, 3 frames on, 3 off). The pose lasts 60 game frames; the window is game
frames 3 to 42 for LP and LK, 3 to 22 for HP and HK. The flag gone, the strike plays with hit
record 0x28 (his c.HK's knock-down, 18 damage) or 0x29 (Sabretooth's HP Berserker Claw, record
0x31 of `PL2B_DAT.BIN`, 18 damage, at vector 0, straight up, and power 11). After the heavy
strike's hit he vanishes (21/5 from frame 15), waits hidden until the victim's rising speed
(+0x60) falls to 15 or less (at most 40 frames), forms 30 units short of him and 30 above (21/6
frames 2 to 6, 10 frames, in the air: `pl_air_set` 0x8C053082) and falls free in a super jump
(`sjump_flag` +0x1FC set to 1, so `pl_jump_ret` 0x8C05176E goes on to `pl_sjump_ret`). From
Yoga Float his flying flag (+0x201, 1) stays set through the counter; then `sjump_flag` stays 0
and he goes back to his flight (act 24). A counter that catches goes free at once; one whose pose runs out holds its last frame 10 more
game frames (`routine_2` 6), open to hits and with no control, falling in the air with his super
jump's gravity (−64 in `sjump_spd_tbl`, about 0.54 units a frame a frame). Measured against Ryu
(`tests/autotest/test_dhalsim_counter.py`): the heavy pop peaks 416 units up from the ground,
about 500 from the air; Dhalsim is free 18 to 21 screen frames before Ryu lands, 58 units from
him and 25 to 40 below; in a jump forward the air stance drifts 20 units forward; the 18-frame
strike lands on a Shoryuken after its invincible start.

The Mayhem feature `morrigan_shower` (`tools/morrigan_shower.py`) is a Finishing Shower:
↓↙← + LP+HP on the ground or in the air, 1 bar, on command work `com_w11` (+0x3C4), with the air
Soul Fist's rule in the air (once per normal jump through `jump_com_cnt` +0x1D4, any number in a
super jump). Its record has no ground or air flag (0x8100, `COM_HYPER | COM_ALL_SW`). It points
`pl03_tbl[1]` (file 0x535C, +0x24 in each copy) at code that checks it first and `pl_sp_tbl[10]`
(file 0x54E4, one of the table's `sp_soul` fillers) at its routine, special move 10 under `act_st`
29. She holds her place (speeds 0, her stance as it was) on 22/0, 22/1 and 22/2, which nothing else
plays, with her jump's body boxes (frame box 3 in place of 1); 22/0's last frame (`cg_type` 1)
starts the hyper and has her Finishing Shower shout (voice 26 in `cg_se`). From the flash the bats
leave in bursts of 6, 12 frames apart, the first 4 frames in; `timer1` (+0x1E) holds how many (16),
and each punch newly pressed (`pl_now_lvbt` +0x348 & 0x0300) before the second burst leaves (while
`routine_3`, the count fired, is at most 6) adds one, up to 20. Each bat is `shl03_00_set(her, 1,
n)`, the air Soul Fist's work, with its routine (`jmp_addr` +0x10) changed to the bat's;
`shl03_00` only stores `n` in `sub_type` (+0x21), so the bat keeps its own facts there: bits 0-1 its
launch point, bit 2 the first bat, bit 3 launched facing left, bits 4-6 its place in the burst.
`shl03_00_set` returns nothing in r0, so the new work is the one `work_get` put at the end of the
shots' chain, `Work_chain_end[CHAIN_SHL]` (0x8C287A98). One shot sound (`pl_se_req` 72) plays a
burst. The bat runs `shl03_00_init`, then takes record 0x4D (a copy of the ground Shower's 0x45,
reaction 2, heavy, with damage 4), one of four launch points on her wings (40 to 62 dots behind
her, 36 to 108 above) and 22/3, whose 9 flash frames (11 game frames) have no boxes and whose bat
frames carry frame box 0x3A (attack box 71: x 8, w 14, y −2, h 11). It leaves along her facing at
9 dots a frame, at 40, 28, 16, 4, −8 or −20 degrees up from level by its place in the burst, and
flies straight 6 frames. Its point on her opponent's point is his middle (40 dots above his feet)
moved by two draws of `nlRand` (0x8C11E730), up to 12 dots across and 25 up or down (15 to 65
dots above his feet, on his body), kept in units in its `timer0` and `timer1` (+0x1C, +0x1E, which
`shl03_00` never uses). Every frame after, in dots, it aims straight at the point while it is
within 3 degrees of its heading and otherwise turns 3 degrees toward it. It gives up when the point
is more than 120 degrees off its heading, or when the new heading would be more than 90 degrees
from its launch heading (their dot product below 0): `routine_2` (+6, which `shl03_00` never uses
either) = 1, and it flies straight on until it leaves the screen's side, reaches the floor or 90
frames pass (`routine_3` counts them, then `routine_0` = 2, `shl03_00_end`). When it hits or
reaches the floor it plays 22/4, its burst (`pl_char_set(Char_Super, 4)`); the air Soul Fist's
own burst is 21/14, and 22/6 is one of Morrigan's own poses, with her voice. The first bat
(`sub_type` bit 2) leaves level at 14 dots a frame, steers from its next frame and starts on 22/3's
first bat frame (`pl_char_set2`, frame 9), with record 0x4E: 0x4D with reaction 0 (the heavy
ground reaction, 24 frames) and power 0. Each burst's sixth bat takes record 0x4F instead: 0x4D
with `NO_CHIP` (0x02) in `hit_flag` (byte 0x12), so a guard takes no chip from it; the others chip
1 each (a hyper's chip, damage / 8, at least 1). A ground hit's slide (`dm_zuri`'s
`guard_back_set`) is the step table of the record's strength, 78 dots for heavy (130 units on Ryu,
out of the following bats' way), unless the striking work's `atck_attr` (+0x1AC) has
`ATR_BACK_WORK` (0x1000): then it is `back_spd_tbl` by the power (with the weights), away from that
work; the first bat has it, and Ryu moves under 10 units. With all fired she holds 22/2 for 48
frames, then stands, or falls with a jump's gravity, and lands free. It is a delayed hyper combo
too: `pl_delay_hyper_ck` runs the point's partner's `pl_tbl[13]` (`TBL_DELAY_CK`, file 0x538C,
`pl03_delay_ck` at +0x614) during the point's hyper, with the point's buttons copied in, never
her `pl_tbl[1]`. That entry points at code that checks the same command on `com_w11` and a bar,
sets `delay_sp_type` (+0x258) to 10 and returns 1, or goes on to `pl03_delay_ck`. The point tags
out (`act_st` 28), and `act_change_hyper_move` starts the move once she lands, standing. As a
delayed hyper (`team_type` +0x255 = 6) the move sets `stop_move_flag` (+0x3F0) 0xFF and
`stop_move_timer` (+0x3F1) 16 at its start and the timer to 2 each frame of the wings, both 0 at
the flash, as her own Finishing Shower does, so she moves through her partner's flash. A delayed
hyper always starts on the floor, so no partner can come in with an air hyper. Measured against Ryu
(`tests/autotest/test_morrigan_shower.py`): from a jump straight up with Ryu across the screen she
holds 266 units up; her flash stops the fight for 36 frames (`game_stop`), in which her routine
doesn't run, so the first burst leaves 3 frames after the stop ends, while Ryu still has 6 of the
10 frames of `hit_stop` its end gives him. The bats' straight-stretch headings run from 20 degrees
down to 40 up; no bat turns more than 3 degrees in a game frame or ends up more than 90 degrees
from its launch heading. 14 of the 16 hit as one combo, 41 damage (4, 4, 4, 3 ... 2), the first 22
frames into the firing and the second 7 frames later, Ryu on his feet between; on the ground from
200 units away, 14, 41, the first two 2 frames apart; mashed early from 300 units away, 20 bats and
20 hits, 47; mashed after the second burst, 16 bats. Guarding, 14 chips of 1 and no hit. In a jump
right over Ryu, up to 11 bats give up at once and 5 hit; in a super jump over him none hits; a
super jump forward by Ryu as she spreads her wings, from 300 units away, leaves none hitting. A second
Shower as soon as she can move after the first finds Ryu out of his hit stun: its first hit starts a
new combo. With Ryu on point and Morrigan his partner, the command during his Shinku Hadouken brings
her in with the Shower: 16 bats, 2 bars in all.

The Mayhem feature `teabag` (`tools/teabag.py`), Tea Bag Balance, hooks two calls. The literal
0x8C047B40, `pl_move_fight`'s call of `pl_wall_ck` (every fight frame, hit stop included), goes to
`teabag.code`: a fighter whose act (+0x1D0) is crouching down (5) this frame and wasn't on its last
frame, with the opposing point (+0x20C) in the fight, lying down (stance +0x1F9 = 3) or getting up
(`routine_1` 0, act 17) and less than 144 units away in x, plays `hit_se_req` sound 0 on it, a
`hit_mark_set` mark 2 and `pl_gauge_add` 9. The stance alone isn't enough: `act_get_up` makes it
crouching (1) as soon as the lying animation ends. Each side's timer in `teabag.state` restarts at
30 frames, counted down on the side's point's frame. Entry 1 of `ef12_main`'s table (0x8C160B04,
`ef12_run`) goes to `teabag.word`: once the timer runs out and the side's word work waits (type 0
or 1), it starts word 6 (VERY GOOD) and announcer line 23 ("Marvelous!"), and clears `work3` (the
bonus line) while that word shows. At the round's end (type 5) the side's timer and word flag clear.

The other move types nothing assigns either run a used routine or set no animation: Hulk 1, 7
and 8; Juggernaut 5, 6 and 8 (`pl_stand_ret`); Storm 7, 9 and 10 (empty routines); Silver Samurai
12; Omega Red 13 to 15; Iron Man 9; Thanos 5 and 7; Jin 6; Sabretooth 6. Mega Man's 13 is past the
end of his routine table. Juggernaut's `unused_jmp` plays 20/3, which his live code also plays.

Among the animations nothing plays, those with art that no played animation shows include six
borrowed-power animations of Rogue's (21/14 to 21/17, 21/21, 21/31, which nothing sets; the new
art is mostly the effects drawn on her own body frames), Colossus's lift-and-hurl set (15/10 to 15/22 and 20/8,
with no boxes and no hold grips; the Mayhem feature `colossus_lift` plays 15/11, 15/12, 15/19
and 15/20, and makes 15/10 pieces of 15/19), Dhalsim's counter poses (21/8 to 21/10, played by
the Mayhem feature `dhalsim_counter`), Sakura's chain of sweeps (22/11) and Spiral's six-armed kick
(20/4, frames 5 to 8).

Rogue's code also holds complete borrowed moves (Ken's Shoryuken and Shoryu-Reppa, Zangief's
Screw Piledriver, Cammy's drill, Wolverine's Berserker Barrage and Barrage X, Akuma's Shun Goku
Satsu, Juggernaut's charge into a crawl), each behind a check of `power_type` (her work +0x2A8).
Power Drain and Goodnight Sugah set it to the drained character's id and call `power_set`, which
writes her own id (0x0A) back before it returns, so no check ever passes and none of those moves
runs. The move viewer marks them "never runs".

The Mayhem feature `rogue_steal_moves` (`tools/rogue_steal_moves.py`) lets the checks pass. It edits
bytes in place in her code (S_PL0AA to F.BIN, one copy a slot, 0x8000 apart from 8CE30000; offsets in the
file):

- 0x46D8, the store in `power_set`, is a nop. `power_type` keeps the character she stole from until the
  power ends.
- `pl0a_main` ends a power at `lose` (0x5A0), which sets `power_type` to her own id. The Attack, Defense,
  Heavy Armor and Hyper Armor timers go there at 0. The Speed (0x528) and Super Armor (0x560) timers only stop,
  so the edit sends them there too, in the same 5 instructions.

A tag in clears `tlocal` (`pl0a_tlocal_init`, 0x4910), `power_type` with it, and so do her win pose and Anakaris's
curse.

A power's number comes from a byte per character id (`power_no`, 0x508C in the same files): 1 Attack,
2 Defense, 3 Speed, 4 Super Armor, 5 Life. Power 6 is Gauge Up, a hyper combo bar at once with its own
pop-up, and no character has it. The Mayhem feature `rogue_plus_bar` (`tools/rogue_plus_bar.py`) gives it
to the characters picked. Rogue's own byte has to stay 0, because `power_set` runs on her when a power ends.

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

Some unplayed animations (duplicates left out) join a played animation of the same character:
their first picture is the played one's last, or their last the played one's first (the same
sprite cells and zoom, or the same cells a few dots away, or the next sprite number sharing most
cells), through a picture no more than three of the character's played animations show and not
the stand or crouch. Psylocke's 15/1 starts on her punch throw's (15/0) last picture and stands
her up, between the punch and kick throws `pl08_catch_set` sets (15/0, 15/2). Venom's 21/10
starts on Web Throw (H)'s 21/6, hauls back and reaches out again. SonSon's 20/1 starts on her j.MK's
(12/1) last picture and plants the staff; her 21/21 starts on the assist's healing peach (21/20)
and turns it into a small peach with its leaf. Cable's 22/7 (26 frames) ends on win pose 2's (19/1) first picture.
Roll's 22/28 (Roll in her armour, a white silhouette, then Roll without it: Hyper Roll's
22/2 backwards) ends on 22/2's first picture. Akuma's 21/23 starts on his air kick throw's (15/4) last picture and rolls him down.
Dark Sakura's 22/13 ends on 22/14's first picture (the next sprite, 56% of its cells), between
the played 22/12 and 22/14. Cammy's 7/1 starts on her s.LK's (8/0) last picture and turns into a
rising punch. Dhalsim's 15/3 starts on the Yoga Strike pin (15/2, the next sprite, 64% of its cells) and
springs him up into a flip.
Bison's 20/0 starts on the flight take-off's (20/3) psycho shadow and ends in his cape; his 23/16
starts on the Psycho Crusher flash 27/12. Ken's 21/19 starts lying down and ends on the rolling
get-up's (17/3) first picture. Storm's 21/22 and 23/18 (40 dots higher) start on the after-image
27/21 and spin out into twisters. War Machine's and Iron Man's 20/8 end on their c.LK's (10/0)
first picture. Spiral's 6/3, 6/4 and 6/5 start on the air guard's (6/0) last picture and turn her
upright three ways. Colossus's 15/18 starts on Power Tackle's (21/0) last picture and his 15/21
ends on the variable counter's coming-in picture (24/1), both in the lift-and-hurl set. Thanos's
22/6 is Gauntlet Reality's ice pillar (22/0, which rises from flat) sinking back down, and ends
on 22/0's first picture. Jin's 7/3 and
9/3 start on his s.LP's (7/0) and c.LP's (9/0) last pictures. Servbot's 22/8 ends on King
Servbot's 22/14 (the next sprite, 69% of its cells, 4 dots lower). The thrown poses 16/7 of
Zangief, Anakaris, Hulk, Chun-Li and Sakura are their crouching hit pictures (13/7 or 13/8).

## Unused engine code

Engine code that no character owns, whole in the build, that never runs or never takes effect. Read
from the NAOMI decomp unless the row says the disc.

| What | Where | Why it never takes effect |
|---|---|---|
| Online match rules | `pl_sw.c` `net_rule_set` copies `net_w.rule[0..15]` into Sys (the game struct, `*(0x8C26823C)`) | Called only from `game.c` `game_root_init` when `home_mode` is HOME_NETWORK. The US home menu turns HOME_NETWORK into HOME_ARCADE (`dc/home_menu.c` `home_menu_decide`), and the network menu's body is switched off (`dc/net_menu.c`). `dc/system.c` `sys_set_load` clears Sys +0x52 to +0x58. |
| The rules' effects | gauge_double +0x52 (`pl_dmg.c` `gauge_add`, the gauge ×2), red_vital_keep +0x53 (`vital_red_recover`), vital_drain +0x54 (`vital_drain_move`, a point every 100 frames, from `pl_team.c`), red_vital_rule +0x55 (`dm_red_set`, `guard_ef_set`: 1 none, 2 all), guard_dm_rule +0x56 (`guard_ef_set`: 1 no chip, 2 double), share_vital +0x57 (`team_ko_set`), one_char +0x58 (`pl_sub.c`, `vs_sys.c` `ko_ck`, `pl_dmg.c`), armor_all +0xB3 (`pl_main.c` `pl_move_fight`), partner_ng +0xB5 and partner_free +0xB6 (rule 15 = 1 or 2, `pl_com.c` `partner_ck`) | Nothing but `net_rule_set` sets them. Rule 14 (+0xB4, also `sel_w.same_flag` in `select.c`, the same character on both sides) and rule 11's bit 2 (+0xB7) are copied and never read. delay_hyper_free (+0xAC, rule 12, `pl_act.c` `act_st_set`) is also training's settings item, so it does come on. |
| Network helpers | `pl_sw.c` `net_rule_init` (the defaults), `net_pause_set`, `net_pause_move` | Never called. |
| Short recovery roll, animation 17/1 | Get-up setup, action 17 of the action-init table 0x8C14EA7C, at 0x8C0538D2 (`pl_act.c` `act_get_up`) | It writes atck_level + 1 (0 for a light button, 1 for a heavy one, from `com_sw_set`) into the animation index +0x158, then the branch's delay slot at 0x8C053940 (`mov.b r3,@(r0,r14)`, disc) writes 2 over it. Every forward recovery roll is 17/2, 42 frames. 17/1 runs 18 frames. Marvelous Mayhem's Quick Rise (`patches/quick_rise.patch`) replaces that store with a nop: a light button rolls 17/1 and a heavy one 17/2 (measured), the computer picks one at random, and the training dummy's recovery sets atck_level 1, so it rolls 17/2. Anakaris has no 17/1 (nor have Abyss's forms): his short roll lasts as long as his rise in place, 24 screen frames at the training disc's speed against 14 with Sakura or Morrigan on point (`tools/autotest/knockdown_spar.py`), and plays out with no freeze. |
| guard_ng_timer +0x1F0 | Read by `pl_guard_req_ck`, `pl_air_guard_req_ck`, `pl_guard_req_now_ck`, `pl_guard_ok` and the computer's `em_script.c` `guard`, counted down in `pl_main.c` `pl_move_fight` | Nothing sets it. Marvelous Mayhem's Heavy Armor sets it (`tools/armor.py`). |
| walk_ng_flag +0x29D | `pl_act.c` `pl_stand_ck`, called from the stand and walk checks in `pl_main.c` | Nothing sets it. While set it would put a free fighter back in N_STAND instead of walking. |
| Action 16, N_FALL | `pl_act.c` `act_fall` (into the air with no speed, gravity 0.375, jump animation 9), `pl_main.c` `act_fall` (moves, may block in the air, lands) | In both action tables, never started. On the disc none of pl_act_set's (0x8C0532A8) 91 literal-pool and 98 direct callers passes 16. |
| Entrance wait | `vs_sys.c` `vs_move_appear` | `vs_timer = 90` is written over at once by 250, the READY wait. A retune, not a lost mechanic. |

The get-up animations: 17/0 the rise in place (jump_dir -1, after lying down), 17/1 the short
forward roll (played only with Marvelous Mayhem's Quick Rise), 17/2 the long forward roll (jump_dir 0, the recovery roll after a throw
or a hit reaction that sets ukemi_flag), 17/3 the back roll (jump_dir 1, set by `pl_dm.c`
`dm_down_hit_move` when a fighter hit while down lands with down_hit_flag set, so after an OTG).

The Japanese Dreamcast release had online play through Capcom's Matching Service. Which of these
rules its network menu offered is not checked: no Japanese disc has been read.

## Mega Man's and Roll's helpers and items

Mega Man's and Roll's helpers, items and pictures are animations of their own files (`PL1C`,
`PL1D`), played by the shared effects `pls1c_00` to `pls1c_07` with the master player's file. In
both files groups 25 and 26 hold the same offsets (26/I is 25/I); the code plays group 25 and
nothing plays group 26. In Mega Man's file (`tools/sprites.py mega --group 25` draws them all):

| What | Animations | Played by |
|---|---|---|
| Rush | 25/0 stand, 25/4 walk (3.5 dots a frame), 25/5 run (4.25), 25/6 turn, 25/12 beam in, 25/14 Mega Man's win (Dr. Light at sprite 576), 25/15 beam out, 25/18 Roll's win | the helper beside a point Mega Man (`pls1c_03`, made by `pls1c_02` at the round's start); `pls1c_07` kinds 3, 4 and 8 |
| Beat | 25/19, a flying loop of sprites 578 to 585, 4 dots a frame in from the screen's edge, 96 dots below its top | `pls1c_07` kinds 0 (Hyper Mega Man) and 1 (Beat Plane) |
| Eddie | 25/20 stand, 25/21 run, 25/22 throw, 25/23 beam in, 25/24 beam out | `pls1c_04` (the item call, `sp_item_sel`, Mega Man on 21/12); `pls1c_07` kind 2 (Hyper Mega Man) |
| Items | Rock Ball 27/11, Tornado Hold 27/12, Leaf Shield 27/10 (types 0, 1, 2), each with 27/9 behind and 27/8 in front | `pls1c_05`: thrown 27 dots above Eddie, 1.5 dots a frame forward, 6 up, gravity 0.25; they rest 10 dots above the floor |
| Item names | 27/13 ROCK BALL, 27/14 TORNADO HOLD, 27/15 LEAF SHIELD | `pls1c_00` kinds 47 to 49: one pass of the picture where the item was, then sideways at 2 dots a frame, 2 more each frame, off the screen |
| Dr. Light | 27/36 (sprites 282 to 291) | `pls1c_00` kind 7 (Roll's win, on Rush) and kind 51 (Mega Man's wins 5, 7, 8 and 9, on Rush) |

A player takes an item by touching it (`pls1c_05_hit_ck`); no animation of the player's goes with
it. Mega Man walks at 3.5 dots a frame (`walk_spd_tbl` 0x1C: 896, in 1/256 units × 5/3).

27/36 alternates two kinds of sprite every 2 game frames: 282, 284, ... draw Dr. Light alone on
palette line 7 (line 2 + the layer's 5), set to effect colour 57 + 87 × colour by
`ef_color_set`; 283, 285, ... add cells on line 0 + 5, a lab backdrop in the colour's line 5.
`ef_color_set(w, no, col, cnt)` copies effect palette `col` into line `no`; the file's effect
palettes follow its 48 colour lines and 8 status sets of `col_cnt` lines, so effect palette `col`
is file palette 56 + `col` in both files (`col_cnt` 1).

The sounds that go with them (`tools/sounds.py` plays each):

- Taking an item (`pls1c_05_hit`, for Mega Man or Roll touching it) plays common sound 42
  (`pl_se_req( ew, 42 )`): playback record 36, sample 64 of `SE_COMN.BIN` at 11025 Hz, volume
  0x50 of 0x7F, 0.66 s. The same sound is common sound 42 for any work that asks for it
  (`shl10_04.c`, `shl13_00.c`, `shl15_00.c`, `shl3a_04.c`, `s_pl14.c`).
- Eddie beaming in (`pls1c_04_drop_init`) plays Mega Man's voice 33 (`pl_voice_req( ew, 33 )`):
  record 20, sample 22 of `PL1C_VOI.BIN` at 12001 Hz, 0.26 s. Nothing sounds when he throws an
  item.
- Beat (`pls1c_07`), the items in flight (`pls1c_05`), their names (`pls1c_00`) and Rush ask for
  no sound in code, and none of their animations (25/0 to 25/24, 27/8 to 27/15) carries a
  frame sound (`cg_se`).

## Sound banks

Sounds are asked for by bank and request number (`sound.c`):

| Call | Bank | File |
|---|---|---|
| `pl_se_req( w, n )`, `com_se_req( n )` | common, 0x3C (`BANK_COMMON`) | `SE_COMN.BIN` |
| `na_req( n )`: the announcer and the menus | 0x3D (`BANK_NA`) | `SE_COMN.BIN` |
| `voice_req`, `pl_voice_req( w, n )` (n 0 to 63) | the character's id | `PLxx_VOI.BIN` |
| an animation frame's `cg_se` (`cg_se_req`, when the frame starts) | 1 to 63: the character's voice; 0x80 to 0xD0: common sound `cg_se` − 0x80 | |

`pl_se_req` and `voice_req` pan by where the work is on the screen: (x − 320) / 5, from −64 to
63. With `Sys->voice_type` set, `voice_tbl` swaps a character's voice numbers (0xFE: none).

The files are DTPK banks:

- **Header**: words at 0x2C (request groups), 0x30 (playback records), 0x3C (samples).
- **Request groups**: a count less one, then a word for each group, its kind (high byte: 0xA9 a
  bank of requests), its bank number (next byte) and its offset (low half). `SE_COMN.BIN`
  holds banks 0x3C and 0x3D, `PL1C_VOI.BIN` bank 0x1C. A group is a count less one, then each
  request's offset, all from the chunk's start.
- **A request** is a track: C0, then events DF *record* *volume* (volume of 0x7F), each ended by
  8*h* (the last event; *h* adds 0x80 × *h* to the record) or by 00 and a delay in milliseconds
  (seven bits a byte, the high bit on all but the last) to the next event; FF ends it. C0 A0 00
  80 FF plays nothing. A delay spans the event before it: Sentinel's voice 0 is record 0
  (0.408 s), 406 ms, then record 1.
- **Playback records**: 0x40 bytes each from 0x50 into the chunk. Byte 2 is the sample, bytes 10
  and 11 the rate: semitones from 44100 Hz (signed) and 64ths of a semitone (0xE800 is
  11025 Hz, 0xF400 22050 Hz).
- **Samples**: a count less one, then 16 bytes each: the file offset (low 23 bits; 0x01000000
  4-bit Yamaha ADPCM, 0x00800000 8-bit PCM, neither 16-bit), loop start and end in samples, a
  channel flag (0x80 stereo) and the size in bytes.

The combo words (`ef12.c`) ask for the announcer's lines 16 to 23 by the combo's length through
`ef12_se_tbl` (0x8C160AF0, by word kind): 3 hits 16, 4 hits 17, 6 hits 19, 8 hits 18, 10 hits 20,
30 hits 21, 50 hits 22, 100 or more 23. Line 23 is "Marvelous!" (heard on a test disc that gave it
to 8-hit combos).

Sounds of some moves, from their animation frames' `cg_se` and their effects' code:

- **Ryu's Shinkuu Hadouken** (22/4): frame 4 his voice 20 (0.87 s), frame 27 his voice 21
  (0.79 s), frame 28 common sound 72 (`cg_se` 0xC8, 1.09 s), the beam. The beam (`shl00_01`: a
  head and a line of twelve parts behind it) asks for voice 43 when it ends
  (`shl00_01_end`), an empty request in `PL00_VOI.BIN` (0.001 s, silent).
- **Mega Man's Charged Mega Buster** (21/0): frame 9 his voice 24 (0.80 s).

## Sources

- gibletto/mvc2-naomi-dc — https://github.com/gibletto/mvc2-naomi-dc :
  `symbols_dc.txt`, `functions.tsv`, `pointers_dc.tsv`, `mvc2dc.sub` (link order and
  section placement), `include/load.h` (RAM buffers), `src/dc/strt1.src`,
  `src/dc/strt2.c` (stack, section init), `src/dc/istack.src`, `src/dc/system.c`
  (malloc heap, vertex buffers), `src/dc/am_load.c` (voice staging).
  For Bone Wolverine's Berserker Charge: `src/s_pl39.c` (`sp_charge`, `pl39_com_ck`), `src/s_pl07.c`,
  `src/pls07_00.c`, `src/pl_sub.c` (`pl_hyper_start`, `pl_hyper_flash`), `src/pl_act.c` (`act_st_set`).
  For the sounds of moves: `src/shl00_01.c` (Shinkuu Hadouken's beam), `src/sound.c`.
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

### Ken's Shoryuken against Magneto (`wakeup_all "def ken: srk vs meaty (True Reversals)"`, ALLCHARS_TRACE)

- Ken's HP Shoryuken (21/3, act 21) hits Magneto three times (s_pl27.c shouryuu_hits: 1 hit for
  LP, 3 for HP; Akuma's s_pl1e.c the same). The first two land on the ground, on frame 3 and
  about 14, each with its hit stop. Ken leaves the ground on 30.
- The act's speeds (shouryuu_init): 8 dots across for LP and 20 units (12 dots) for HP, slowing
  0.729 units a frame (Akuma: 0.5 dots); up 8 dots (LP) or 16 (HP), 0.5 less a frame, 0.75 once
  past the top. Ryu's: 10 units (6 dots) LP, 10 dots HP, the same slowing. Ken's HP goes 160
  dots forward and 264 up (the trace: 159.7 and 264.0 by frame 71).
- Magneto, hit on 3, is launched by the second hit (40 units up on 15) and carried up with Ken
  (590 dots up on 71).
- The cell's spacing on frame 1 is 110 units (66 dots).

