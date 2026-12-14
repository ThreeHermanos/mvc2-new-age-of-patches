# Patch notes review: facts, repetition, credits and docs

> Since this review, Dramatic Battle has been renamed **Variable Cross** (after MvC1's mechanic): feature id `variable_cross`, `tools/variable_cross.py`. The review below keeps the old name and line numbers as they were.

Review of every card on the patch notes page (21 New Age of Patches, 19 Marvelous Mayhem), the credits, and the README and docs. It was checked against `patches/`, the generators in `tools/` and the NAOMI decompilation. Branch `move-viewer-hit-data` at 7704976. `patch_notes.xlsx` and `web/src/data/notes.json` match row for row, so there is no Custom Combo text to reconcile. **No text has been changed yet.**

How it was checked: seven read-only checkers each took a group of cards, and their full tables (claim, verdict, evidence) are in the appendix. The headline findings below were re-read in the code before being listed here (file:line given). The appendix rows marked OK were not all re-checked.

## Status (after the go-ahead)

Done, not committed:

- **1a fixed.** The cards are fixed in `patch_notes.xlsx`. The docs are fixed in `tools/README.md` (now lists every tool), `docs/command-line.md` (a new Settings table), `features.txt` (the TAC comment) and the `wall_jump.py` docstring.
- **1b reworded, and the repeats in 2a, 2b and 2d cut.** This was all in the xlsx: about 45 cells. Two titles were renamed: "Normalize hitstun from medium attacks" and "Damage taken capped at 112.5%".
- **2c added: a Basics sheet in the xlsx.** `patch_notes.py` reads it into `notes.json` (`basics`). The page shows it in a Basics dialog, opened from each page's header and from "(see Basics)" in a card. Locked characters' reasons are now written under each roster.
- **3 done (credits).**
  - mvc2-naomi-dc's credit now names the patch generators.
  - The footer credits Sources wherever the docs pages are carried.
  - The README has a short Credits section.
  - `docs/sources.html` rebuilt on its own (`vite build --mode sources`). It also carries the Game Mechanics session's uncommitted new credits.

Still open:

- Play tests, answered:
  - Cammy: roughly the same damage (slightly less without scaling, two fewer hits). Card reworded.
  - Felicia: the ball clashes with enemy projectiles only, not the opponent. Card reworded.
  - Sentinel's laser: no new cancel was wanted. The game's super-jump cancel needs a hit that knocks an airborne opponent upward (pl_com.c:263-274), so one is unlikely; a quick test settles it.
  - Flight from hitstun or a throw: it can't. The gate itself checks no state, but the command reader it calls (com_nml_ck, 0x8C054E58) ends in com_ok, and Flight's record (kind 0x8000, no COM_FREE) makes that run sp_ok_ck, which refuses anything but routine_1 == PL_NORM (pl_com.c:988-999, 1022-1038). Being hit, throwing and being thrown are other routines. No fix needed.
- Unverified in code, left as written:
  - Short Jump's "4 frames; 5 for Zangief".
  - Samurai's "not into a hyper combo".
  - Parry's "beta".

---

## 1. Facts against the code

### 1a. Wrong or out of date (fix these first)

| Card | Claim | What the code does | Evidence |
|---|---|---|---|
| Cyclops: Safe air throw | "hopped twice as high as other characters" | Twice Spider-Man's **launch speed** with the same gravity, so about **4×** as high and twice as long rising. "Other characters" is really Spider-Man only. | `patches/cyclops_airthrow.patch` header (21.43 vs 10.71); decomp `s_pl06.c:2680` vs `s_pl0c.c:3501` |
| Extended ground combos (NAP) | Problem: these four's light/medium ground attacks counted 2–4× "as other attacks". Consequences: "instead of being hit hardest by the shorter infinite limit". | **Every** character's ground normals weigh 4/2/1 (L/M/H), and air normals weigh 1. These four aren't hit harder; they're the four that get the exemption. Some of their follow-up hits are untouched (Wolverine's s.MP/s.MK second hits, Silver Samurai's s.MP second hit and repeated c.LP). "Only 20 ground hits" holds for lights only. | `patches/ground_normal_weights.patch:1-8`; PL07/PL2F hit records 0x19–0x1C |
| Custom Combo | "how many frames apart they are (4 to 16; 1 to 30 with the build command)" | The menu offers 4, 6, 8, 10, 12, 16, 20, 24, 32; the command takes **1 to 32**. | `tools/custom_combo_shadows.py:39,44-46` (`MAX_DELAY` 32) |
| Custom Combo | "Each has three menus" / "A cancel never becomes a dash" | There's a **fourth** menu, "Dash out of a cancel" (No dash out / Dash out). "Never a dash" is only the default. | `custom_combo_shadows.py:48,111`; `custom_combo.py` `code_cancel` |
| Custom Combo | Repeats: "2 times, then 4, 8, 16, 32, until you do a different string" | The repeat count stops at 8 (up to 256×), and it also resets after a string that misses or a gap of more than **120 frames**. A string also ends when the character leaves the normal without a cancel, so linked normals are separate strings. "MP/MK" in the example aren't MvC2 buttons. | `custom_combo.py:246-247` (`REPEAT_GAP` 120, `REPEAT_MAX` 8) |
| Custom Combo | "No auto cancel keeps only the shadows and the glow" | The shadow damage scaling and the repeat-dizzy cost stay on too. | `custom_combo_hits.py`, `custom_combo.py` (neither checks the auto flag) |
| Custom Combo, Dramatic Battle | "10 seconds (600 frames)" | 600 frames is about **8 s** at turbo by the project's own rule (75 frames a second). The Flight card and `docs/command-line.md` say 8 s; these two cards say 10. | `tools/flight_time.py:12-18` |
| Air Dash | "Everyone else's dash plays their jump animation, except Captain America's" | **M. Bison** keeps his own animation group 26 too. | `tools/magic_rom_gen.py:134` `KEEP_GROUP26 = {0x26, 0x0B}` |
| Extra Jump | "Each extra jump is a fresh jump, so the character's air normals **and air specials** can be used again" | Only the air normals come back; air specials (+0x1D4) and air dashes (+0x1D5) stay used. The jumps come back at the next take-off or wall jump, not on landing. | decomp `pl_air_jump_ck` `pl_act.c:262-302`; `tools/extra_jump.py` |
| Infinite Air Moves | "only an air recovery or unflying lifts that limit"; "as many air attacks as they like in any jump" | The game's own double jump also refills air normals. In a normal jump, air normals are still refused after an air special or an air block, until landing. | `extra_jump.py:16,26-37`; decomp `jump_atck_ck` `pl_act.c:791-797` |
| Universal Cancel | "any normal, special or hyper move" | Cancels actions 0x14, 0x15 and 0x1D only. Command normals (down-forward + HP/HK, action 0x22) can't be cancelled. | `tools/universal_cancel.py:239-247` |
| Universal Cancel | "Not during Team Hyper Combos" | Only the team hyper's **flash** is excluded; after it, LP+HK cancels the point character's part. | `universal_cancel.py:131-132,143` |
| Parry | "You can parry while standing, walking, jumping, crouching or in blockstun" | Close. But you **can't** parry while flying (with Flight too), air dashing, turning round, standing up from a crouch, falling, wall jumping or after an air recovery. Down does nothing in the air. The lockout is 24 frames, not 23. | `tools/parry.py:104-108` (`FREE`, `TOTAL` 33, `LOCK` 23) |
| Cammy: Air Killer Bee Assault | "for slightly less damage" | The raw total drops by 2, but with hyper damage scaling the 3-hit version does about the same or slightly more. Needs one recording to settle. | decomp `chrdef.c` `dm_hit_rate_tbl` |
| `tools/README.md`, `features.txt:572` | TAC: "tag during a normal or special, also from the air" | TAC works **in the air only** (the card is right). | `tools/tac.py` |
| `docs/command-line.md` | "Only `stamina` and `flight_time` take `=` values" | Seven do: also `flight_speed`, `flight_takeoff`, `extra_jump_count`, `custom_combo_shadows`, `air_dash_speed`. | `features.txt` `@` tokens |
| `tools/README.md` | `custom_combo_draw.py`: "as `custom_combo.config` says, 2 and 8 frames by default" | There's no `custom_combo.config`; the settings are `custom_combo_shadows`. | `tools/custom_combo_draw.py:70` |
| `tools/wall_jump.py:98-104` (docstring) | A wall jump doesn't reset Extra Jump's count; Extra Jump's air jump comes before the wall jump | `extra_jump.py` now does the opposite on both counts (the card follows the code). | `tools/wall_jump.py`, `tools/extra_jump.py` |

### 1b. Imprecise (true in part; reword)

- **Throw tech → super jump:** the claim that the character "falls with super jump gravity" is imprecise. The arc is the same; what changes is the capped fall speed, stick steering, and air attacks without the normal-jump limits. Air attacks are the change players will notice.
- **Permanent Unfly:** "unless the flight started from a normal jump" is really "unless the character hasn't landed since a normal jump". So there is also no refill after a throw-tech knock-away, or when flying before the character's first landing. *Fixed 2026-12-12: the patch now marks the normal-jump start itself (+0x1D8 = 0x11), so the round's first flight refills, and Mayhem's Flight keeps a normal jump's own allotment instead of refilling; the Fix text says "unless the flight started in a normal jump".*
- **Felicia: Cat Spike:** "only clashes with enemy projectiles" is imprecise. Any enemy attack can now strike the ball, normals included, and a struck ball disappears. Worth one play test.
- **Normalize stun from medium attacks:**
  - The card gives no numbers. Hitstun goes from 11 to 18 frames; blockstun from 11 to 14, with medium pushback.
  - "Stun" can be read as dizzy; the dizzy value isn't touched.
  - Other mediums still have a light reaction: SonSon s.MP/s.MK, Spider-Man j.MP/j.MK, Shuma c.MP.
- **Damage taken capped at 112%:** the cap is 112.5% (36/32), and the old values are 137.5% and 118.75%. The card's 137/118 disagree with the Custom Stamina table's 137.5/118.8.
- **Colossus:** "about 15% shorter" is right (52 → 44 ticks). That's about 6 frames at turbo, against a gap of about 6 frames in the one recording, so "recovers in time to block" is borderline. Say "about 6 frames sooner".
- **Amingo / Jill:** "like other launcher assists" is imprecise; neither new α is a launcher move. It means "jumps in close, like the launcher assists". Jill's slide knocks down, so "start a combo" is doubtful. Amingo's β still comes in at the old distance (160, twice α's 80).
- **Sentinel: Blockable Laser:** "Nothing else about the move changes" is imprecise. The new attacking flag is also read by the CPU's guard logic and the super-jump-cancel check (`em_ck.c:96/121`, `pl_com.c:263`). Test that no new cancel appears.
- **Quicker Training Mode:** the card doesn't say that from controller 2 the joining player takes side 1, or that both players stay in for later Training games.
- **Flight:**
  - "Speed: 400 to 1000" is really six presets (400, 500, 600, 700, 800, 1000) with no Custom (`tools/flight_speed.py:19-22`). The command takes 100 to 2000.
  - The early takeoff cancel takes a new stick direction too, not only a button.
  - "Normal speed is a little slower": it's about 60 frames a second against 75, so a fifth slower.
  - It doesn't say whether the command works on the ground (the gate has no state check).
- **Air Dash:**
  - "Slow … slower and longer" is imprecise. Both styles move for 24 frames; Slow only has a longer start, so it covers less distance.
  - "The twelve characters with an air dash of their own" leaves out the four "Not affected", who have one too.
  - Magic ROM calls Omega Red's dash "forward-only"; Air Dash calls it Forward + back cancel.
- **Magic ROM / Air Dash:**
  - Neither gives the air dash command: a direction + LP+HP in the air (the forward dashers can also double-tap forward).
  - Magic ROM doesn't say Colossus and Thanos's j.MP/j.MK go from 12 to 20, or that Akuma and Ken's are already 20.
- **Armor:**
  - The limit is points, not hits: 60, with lights 20, mediums 40 and heavies 50. Most hypers and many specials are worth 60 or more and get through at once (`tools/armor.py:30-34`).
  - "After a pause in the hits" is 50 frames.
  - Knocked down should be listed with the no-armour cases.
- **Wall Jump:** it leaves out the game's own limits (`wall_jump.py:24-34`):
  - once per jump
  - not after an air dash, and no air dash after it
  - only 112–480 dots above the floor
  - up held as well gives a higher kick
- **Speed-Up:**
  - It doesn't say that the opponent gains only half the usual meter from the sped-up character's normals.
  - The alternate-command list matches the code; only "Charlie, Cammy" is out of order.
- **Custom Stamina:**
  - The column "Original stamina" is really damage taken (higher = weaker).
  - The "112% cap" preset is 112.5%.
- **Extended ground combos (any character):** "two to four times" leaves out the random 0–2 the game adds to every counted hit.
- **Blackheart:** he can block only once he has reappeared, not during the 16 hidden frames.
- **Short Jump:**
  - "Works wherever a normal jump does" doesn't cover double jumps, which are never shortened.
  - "4 frames; 5 for Zangief" rests only on the tool's docstring; the code waits for the first airborne animation frame.
- **Custom Combo:**
  - The cancel window is 30 frames after the hit (`custom_combo.py:211`).
  - It can also start during a normal attack or an air dash. "Dashing" means a forward dash only.
  - It ends if the character is tagged out for more than 180 frames (`:212`).
  - Shadow hits build meter.
  - Pieces a projectile spawns mid-flight hit for full damage.
- **TAC:** "once per combo, and never back into the character who started the combo" is really "no one who has already been on point in this combo". So a combo has two TACs at most.
- **Dramatic Battle:**
  - "The side's hyper combos cost no meter" is imprecise: the bars aren't spent, but starting a hyper still needs the bars (`dramatic.py:388-415` only frees the subtraction). After spending exactly 2 or 4 bars, no hyper is possible until a bar builds. This is the claim most likely to mislead.
  - If the called partner can't come, the other one does (`dramatic.py:906-911`).
  - The background also changes colour every 4 frames.
  - The point character's portrait shows too.
  - If the point character is knocked out, the called partner takes over.
  - Not beta anywhere (confirmed). The 2/4-bar cost agrees in the card, the patch and the docstring.
- **Silver Samurai: Teleport:**
  - "Once per jump in the air" is true for normal jumps only. In a super jump there's no limit, and each air teleport resets the jump count, so they chain (`samurai_teleport.py:160-166,377-379`).
  - LK/HK "on the ground" is really "level with the opponent", so in the air when they are.
  - Toki-Rai's lightning element itself is a hyper combo (worth saying, since it costs a bar).

### 1c. Confirmed correct (highlights)

- **Custom Combo:** shadow damage ½ / ¼ / 1 point, at least 1, chip included; 1 bar; the Zangief/Doom/M. Bison command; the Captain America and Ruby Heart exception.
- **Dramatic Battle:** 2 bars per partner, 4 for both; with 2–3 bars and both buttons, the first partner comes for 2; 600 frames; the violet timer bar; delayed hypers off; end-of-time rules; ground only; people only. Not beta.
- **Samurai teleport:** the lightning element, the command, the held-button table (Spiral's own), invulnerable while gone, about 44 frames (under 3/4 s), and Bushin never used by the game.
- **Character lists:** Magic ROM (9 not affected, the Recommended 32 and its 14 left out), Air Dash, Flight's six flyers, the Dhalsim/M. Bison exclusion, Speed-Up's 26 on the alternate command, the native double/triple jumpers, the 9 native wall jumpers, every stamina value.
- **Numbers:** Universal Cancel (½ bar = 72/144, the one-frame input window), Parry's 10-frame tap, True Reversals' 10-frame buffer, the air dash speeds 800–1500 and Custom 300–3000, flight time 1–32767 and takeoff lengths 10–36, Magic ROM's stun values (14/20/16), wave dash 3/6/12 → 8, Tron's 15 → 10, Quicker Training's 220 bytes.

### 1d. Can't be checked from code

- "Switch glitch", the opening Magneto cr.LK, and Sentinel's corner advantage.
- Whether a projectile special's hit opens Custom Combo's cancel window.
- Parry's "beta" label (no code marks it).
- The name "Marvel vs. Capcom's Dramatic Battle". It's a naming choice: one player driving both characters is closer to MvC1's Duo Team Attack.


## 2. Repetition, and where each fact should live

How the page shows text matters here. A Marvelous Mayhem card shows its **Description** when collapsed and again when expanded, with the **Details** in a dialog. So the Details are always read after the Description, and needn't restate it. A New Age of Patches card shows its **Fix** when collapsed, then Problem / Fix / Consequences when expanded. The page also prints some things by itself: "Can't be combined with X. Checking one unchecks the other." (`web/src/components/Card.tsx` `Clash`), the locked characters with their reason as a tooltip (`Roster.tsx`), "(own)" in menus, and the stamina editor's help line and per-character original value (`RowParts.tsx:48,55`).

### 2a. Facts the page already prints by itself (cut from the card text)

| Fact | Said in the card text of | Printed by the page | Proposal |
|---|---|---|---|
| "Can't be combined with … checking one unchecks the other" | Custom Stamina, Extended ground combos for any character | `Clash` line under every conflicting card | Cut both sentences. Keep only what the Clash line can't say ("the characters you pick here replace that patch's four"). |
| Locked characters and why | Magic ROM (Magneto; the 9 with their own dash), Air Dash ("Not affected: …"), Flight (Dhalsim, M. Bison), Speed-Up (Wolverine, Spiral), Wall Jump (the 9 native wall jumpers) | Roster lists them locked, reason in a tooltip | Either keep the card sentence and drop nothing (tooltips are hover-only, so phones never see them), **or (recommended)** show the reason as visible text under the roster once ("Always on: Wolverine, Spiral — they have their own") and cut the card sentences. A small `Roster.tsx` change. |
| "Pick which characters get it in the expanded row (all of them by default)" / "Every character can have it; pick the ones you want" / "Pick the characters" | Universal Cancel, Parry, Infinite Air, Short Jump, Extra Jump, Custom Combo, Wall Jump, Armor | The roster itself | Cut; say it once in the shared "How the page works" note (2c). |
| "For everyone" / "Style for everyone" menus, "(own)" marker | Air Dash, Flight, Custom Combo | The menus | Say once in 2c; cards keep only what an option *does*. |
| Original stamina per character | Custom Stamina (whole table), Damage taken cap (list of 137% / 118–125% characters) | Stamina editor tooltips ("Original: N (x%)") | Keep the table in **one** place: the Custom Stamina card. The damage cap card says "the 11 characters above 112% (see Custom Stamina's table)" and keeps only the names it changes. |

### 2b. Facts said in more than one card (pick one home)

| Fact | Where it appears now | Home | Elsewhere |
|---|---|---|---|
| "Starts like a hyper combo: the screen freezes and darkens, portrait and flash play, the character can act the moment the flash ends" | Speed-Up, Custom Combo (word for word); Dramatic Battle (team-hyper version) | Shared "Basics" section: "Activation flash" | One phrase: "starts with a hyper combo flash (see Basics)". |
| Frames vs seconds, turbo ≈ 75 frames/s | Flight ("Its times are at turbo speed…"), `docs/command-line.md`; Custom Combo and Dramatic Battle say "10 seconds (600 frames)", which contradicts Flight's own scale (600 frames ≈ 8 s at turbo) | Basics: "Frames and seconds" | Cards give frames only, or frames with one consistent seconds figure. |
| Command-overlap rule ("the command doesn't also do a special that shares its motion… or a kick normal") and the back, down, down-back alternate | Flight, Speed-Up, Custom Combo | Basics: "Commands" | Each card keeps its own command and its own list of characters on the alternate. |
| Speed-Up and Flight share quarter circle back + LK+HK | Speed-Up ("and so do characters given flight by Flight"); Flight is silent | Speed-Up card (it's the one that moves) | Flight card: one clause "(Speed-Up moves to its alternate command for these characters)" — or nothing. |
| Meter costs (½, 1, 1, 1, 2/4 bars) | Each card, twice in most (Description and Details) | Each card's Description, once | Details don't repeat the cost; Basics gets a one-line cost table. |
| Normal-jump vs super-jump state, one block in the air, guard break | Protection from guard breaks for incoming characters, … after teched throw | Basics: "Jumps" (or the incoming-character card) | The throw-tech card says "comes down in super jump state (see …)". |
| Air-attack allotment and unfly | Permanent Unfly, Infinite Air Moves, Universal Cancel ("air attacks available again"), Extra Jump | Basics: "Jumps" | Cards name the effect only. |
| Dizzy / infinite limit, ground hits counting 2–4× air hits | Dizzy sooner, Extended ground combos (NAP), Extended ground combos for any character, Custom Combo | Basics: "Dizzy" (or the NAP "Dizzy sooner" card) | The Mayhem ground-combos card currently re-explains the NAP card; cut to "the every-character version of …". |
| "Recommended 32" = first Magic ROM lineup, and who it leaves out | Magic ROM, Air Dash | Magic ROM | Air Dash: cut (or "same as Magic ROM's"). |
| The six forward dashers trade their dash for the 8-way one | Magic ROM details, Air Dash details (twice within Air Dash: style list and last paragraph) | Air Dash | Magic ROM: "includes Air Dash's 8-way style (see Air Dash)". |
| Assist rewrites: "jumps in just in front of the point character, like other launcher assists"; "doesn't cover an approach or extend a combo" | Amingo, Jill (same sentences) | Fine as is: they're separate cards a player reads alone | Optional: merge into one "Useful assists" card with a table (Amingo α/β, Jill α). |
| "For people only, not the computer" | TAC, Dramatic Battle | Each card (short) | Keep. |

### 2c. Proposed new shared section: "Basics" (one place, linked from cards)

A short block at the top of the Marvelous Mayhem page (collapsed by default), or a third tab, holding the facts above once:

1. **Commands**: notation (qcb, hcb, LP…HK, assist 1/2), the alternate back, down, down-back commands and why they exist, and the rule that a new command never also fires the special or normal that shares its motion.
2. **Meter**: one line per feature that spends bars.
3. **Activation flash**: what "starts like a hyper combo" means.
4. **Frames and seconds**: the game runs at 60 frames a second at normal speed, about 75 at turbo; numbers on the page are frames.
5. **Jumps**: normal vs super jump state, the air-attack allotment, unfly.
6. **Dizzy and the infinite limit**: the counter, how ground hits weigh more, what New Age of Patches changes.
7. **Picking characters**: rosters, locked characters, "For everyone", "(own)", Recommended 32, Pick characters…, conflicting features.

Each card then links "(see Basics)" where it leans on one of these. The xlsx can hold it as a third sheet ('Basics': heading, text), read by `tools/patch_notes.py` into `notes.json`, so it's still edited in the xlsx.

### 2d. Repeats within one card (Description vs Details)

Rule proposed: the Details start where the Description ends; they never restate the command, cost or duration the Description already gives.

Repeats found, card by card (cut from the Details unless noted):

| Card | Said twice |
|---|---|
| Flight | "Quarter circle back + LK+HK starts flight, and the same command ends it." word for word in the Description and the Details. Also the 600/800 speeds, Sentinel's 16-frame takeoff, Magneto's 600 default, "drops straight into a fall" and the six flyers trading their flight each appear twice. The Details' first list and the "Per character" list describe the same four settings. Merge into one list. |
| Air Dash | The speed menu is described three times. The style owners are named three times: the style list, the "(own)" paragraph, and the last paragraph about the six forward dashers. |
| Magic ROM | The Description's three additions are listed again as bullets. Keep the bullets and shorten the Description to one line. |
| Parry | The Description's second paragraph and the Details' first sentence are nearly the same. "Beta" is in the title and the Description. |
| Speed-Up | The command, one bar, 480 frames and "faster" are in both. |
| Custom Combo | The command, one bar and 10 seconds are in both. |
| Dramatic Battle | The command, 2 bars and 10 seconds are in both. |
| Silver Samurai: Teleport | The lightning element, the command, "like Spiral's teleport" and the unused Bushin animations are in both. |
| Universal Cancel | "Works during the super flash" is in the Description and has its own paragraph. |
| Custom Stamina | "Characters you don't change keep the original game's stamina" is in both. |
| Armor | "Super Armor (the default)" is in both. |
| Extended ground combos (any) | "Ground combos can run much longer before the dizzy" is in both. |
| Permanent Unfly | The normal-jump exception is in the Fix and twice in the Consequences. |
| Felicia: Cat Spike | Enemy projectiles are mentioned three times. |
| Extended ground combos (NAP), No moving until the round starts | The Problem is restated in the Consequences. |
| Across NAP cards | "2 player game where both characters make choices" (incoming characters) and "2 player experience where each player makes choices" (Dizzy sooner) are near copies. Keep one. |

---

## 3. Credits and code docs

### 3a. Credits (`web/src/credits.tsx`, shown on the Sources page and the move viewer's About tab)

- **The patch notes page credits no one.** Its footer has "By Three Hermanos Games. Programmed with heavy use of AI…", and the Sources link only shows when the page is opened locally (`App.tsx` footer, `isLocal()`). The README has no credits section either. Yet the patch generators lean on mvc2-naomi-dc:
  - `armor.py`, `dramatic.py`, `samurai_teleport.py`, `true_reversal.py`, `wall_jump.py` and `shadow_projectiles.py` all cite it.
  - Its credit entry lists only the move viewer and memory map tools, not the patches.

  Proposal:
  - Add "the patches (Armor, Dramatic Battle, …) and their generators" to its `what`.
  - Show the Sources link in the public footer too, or put a one-line "Credits" in the footer and the README that links to the Sources page.

  The Sources page would then be the one place for credits, with the footer and README only linking to it.
- **Entries with no trace in the repo:** PalMod, MvC2: Deconstructed, the anotak data, mvc2-port-and-decomp, the Cheat Engine trainer and the Demul hitbox viewer. No file in `tools/`, `web/src` or `docs/*.md` names them, whereas the other entries are named where they're used. Keep them if they were consulted; the "what" text can't be checked from code.
- **License tags** that could be checked: mvc2-naomi-dc's AGPL-3.0 matches its LICENSE file. TCRF's "CC BY 3.0" and SuperCombo's "CC BY-SA" weren't checked (they would need the web).
- **The Sources page's "About the memory map" note** repeats `docs/memory-layout.md`. That is memory-map scope, so it's left alone here.
- **"Made with AI"** is said twice: in the README section and the page footer. Both are short and reach different readers, so keep both.

### 3b. README.md

- **Out of date:**
  - "`tools/README.md` lists every tool: the builder, the generators for Magic ROM and flight, …": there are now 20 generators and 7 settings tools.
  - "check confirms that every patch applies on its own and that no two patches touch the same bytes" is fine, but it's also in `patches/README.md` and `docs/command-line.md`.
- **Repeated:**
  - The two quick starts repeat `docs/install-program.md` and `docs/install-python.md` step for step. This is intentional (short and long versions), so leave it.
  - "The page explains what every patch does and why" is the right single pointer to feature facts. The README states no feature facts of its own beyond the one-line intro, which is good.

### 3c. `tools/README.md`

- **Generators missing from the table:** `wall_jump.py`, `armor.py`, `true_reversal.py`, `samurai_teleport.py`, `dramatic.py` (all in `mvc2.GENERATED`), and `air_dash_speed.py` (an `@` settings tool).
- **Other tools not listed:** `game_files.py`, `build_site.py`, `ram_watch.py`, and the move-viewer and memory-map data tools (`move_list.py`, `move_sequences.py`, `move_effects.py`, `anim_audit.py`, `anim_groups.py`, `memory_map_data.py`). Those last six are out of this review's scope, but the table claims to be every tool.
- **Wrong:**
  - `tac.py` is described as "tag during a normal or special, also from the air". It's air only.
  - `custom_combo_draw.py` refers to a `custom_combo.config` that doesn't exist.
  - `char_table.py` says it's shared by four tools; `wall_jump.py` and `armor.py` use it too.
  - `parry.py` says "Parry, beta".
- **Repetition:** the feature blurbs in the table restate the cards (TAC, Custom Combo, Quicker Training). **Proposal:** each row says what files the tool writes and names the feature; what the feature does lives on the card only.
- "Generated patches are not committed…" is said in `AGENTS.md`, `patches/README.md` and `tools/README.md`. **Home:** `patches/README.md`; the other two link to it.

### 3d. `docs/command-line.md`

- **Wrong:** "Only `stamina` and `flight_time` take `=` values" (see 1a).
- **Repeated:** the flight-time paragraph restates the Flight card: 600 frames, 8 s at turbo, 75 frames a second, 480/900 and whose they are. **Proposal:** keep the syntax and allowed range, then link to the page for what the numbers mean, or to the shared "Frames and seconds" note.
- The stamina paragraph (1/32 steps, 24–44, 1–255) duplicates the stamina editor's help line. That's fine: this page is for people typing commands, and it gives the syntax, not gameplay.
- **Missing:** the per-character settings now on the page: `flight_speed`, `flight_takeoff`, `extra_jump_count`, `custom_combo_shadows` (incl. `_delay` 1–32, `_cancel`, `_dash`), `air_dash_speed`, and the style features `air_dash_slow/forward/back_cancel`. **Proposal:** one table, generated or written once: setting, values, default.

### 3e. `patches/features.txt` comments

- Line 572: TAC "tag during a normal or special, also in the air". It's air only.
- The Custom Combo settings comment (lines 643-646) is right: 1–32 and `_dash`. The card is what's out of date.

---

## 4. Proposed order of work (after your OK)

1. Fix every WRONG/OUTDATED row in 1a. The card ones go in `patch_notes.xlsx`; the docs ones in `tools/README.md`, `docs/command-line.md`, `features.txt:572` and the `wall_jump.py` docstring. Then `python tools/patch_notes.py`.
2. Reword the 1b items you want. Some of them need your call on how much detail players want (Armor's 60 points, Wall Jump's limits, Parry's states).
3. Cut the repeats in 2a/2b/2d.
4. If you want it: the shared **Basics** section (2c) as a new xlsx sheet, read by `patch_notes.py` and shown on the page, plus the visible locked-character reasons. This changes `web/src`, `notes.json`'s shape and `patch_notes.py`.
5. Credits: extend mvc2-naomi-dc's entry to the patches, and link Sources from the public footer and the README.

Four things need a play test before the text is final: Cammy's damage, Felicia's ball being struck by normals, Sentinel's laser cancels, and Flight started from hitstun or a throw.

---

## Appendix: the checkers' full tables

Written by the read-only checkers; the headline items above were re-read in the code, the rest were not all re-checked.

### check_nap1

### Fact check: New Age of Patches cards, xlsx rows 5-16

Sources: repo `` (patches/*.patch, patches/features.txt, game/ files),
decomp `.../scratchpad/decomp/full` (written DECOMP below), symbols_dc.txt for DC addresses.
Opinion sentences are marked "opinion" and are not checked.

#### Protection from guard breaks for incoming characters (incoming_super_jump)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "after a snapback or point character kill" | OK | 0x8C04419C = `change_in` (symbols_dc.txt:10559); its callers are `change_next` (KO) and `change_snap` (DECOMP src/pl_team.c:308-324, 509-524) | - |
| 2 | "they are in normal jump state" | OK | `change_in` sets `act_st_set(N_JUMP_AIR)` and `jump_atk_cnt = JATK_ONE`, and never touches sjump_flag (pl_team.c:270-301); patch header says action 0x03, +0x1FC = 0 | - |
| 3 | "only allowed to block once in the air" | OK (a bit loose) | In a normal jump, `pl_air_guard_req_ck` calls `pl_guard_ok`, then `jump_atck_ck`, which returns 0 once `air_guard_cnt` is non-zero (pl_act.c:743-753, 780-795). `air_guard_cnt++` runs only when `!sjump_flag` (pl_dmg.c:569). Hits that keep the character in its first air guard are still blocked (`act_st == N_AIR_GUARD` returns 1, pl_act.c:783). So the limit is one block string, not one hit. | Optional: "can only start one air block per normal jump" |
| 4 | "Some guard break setups are basically guaranteed..." | opinion | - | - |
| 5 | "drops in with a super jump and can block as many times as needed" | OK | The patch writes action 0x0E and +0x1FC = 2 (incoming_super_jump.patch). `jump_atck_ck` returns 1 whenever sjump_flag != 0 (pl_act.c:793), and air_guard_cnt is not counted in a super jump (pl_dmg.c:569) | - |
| 6 | (side effect) | MISSING | The same `jump_atck_ck` early-out also lifts the normal-jump attack limits: no one-attack limit, and the air-special/air-guard lockouts are gone. Super-jump air also caps the fall speed (`pl_fall_limit`, pl_main.c:764) | Could add: "they can also attack freely on the way down, like in any super jump" |
| 7 | "moves the game toward a 2 player game..." | opinion | - | - |

#### Dizzy sooner, shorter infinites (infinite_rework)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "The opponent spins out in half as many hits." | OK (approximate) | The counter `stun_cnt` (+0x1E1) is reset to 80 at 10 sites (pl_dmg.c:1347,1497; pl_main.c:331,1497,1584,1631,1678; pl_sub.c:205,267,362). The patch changes all 10 to 40. Each hit takes piyo + `stun_rnd_tbl` (0/1/2, average +0.5; chrdef.c:37-40), and the hit that would empty the counter leaves it at 1 instead (pl_dmg.c:362). So it is "about half" (an air-normal string: about 27 hits instead of about 54), not exactly half. | Fine as is; "about half as many hits" if you want precision |
| 2 | "spins out" | OK | At 0 the reaction is 3, `dm_piyo`: knocked up, dm_flag = 0, counter refilled (pl_dmg.c:233, dm_piyo) | - |
| 3 | (missing) the counter also refills after 60 frames without a hit | MISSING | pl_main.c:331 (`stun_reset_timer`); the 40 also applies there. Hits with piyo 0 (most supers) don't count at all (pl_dmg.c:359-360) | Optional |
| 4 | "Infinites are boring..." / "single player training mode" / "saving their lives" / "more time to enjoy..." | opinion | - | - |

#### Back dash out of proximity guard (proximity_guard_backdash)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Attacking causes an opponent who holds back to proximity guard" | OK | `pl_guard_req_ck` (0x8C0526D6) enters N_GUARD when back is held and `em_atck_out_ck` sees an attack (pl_act.c:725-737) | - |
| 2 | "From that pose they can't back dash or walk backwards" | OK | `dash_cancel_ck` (0x8C054298) clears the dash input when guard_back_flag <= 0 (pl_com.c:190-200). Guard is set to 0 on entry (pl_work.h:188) | - |
| 3 | "Double-tap back, or press two punches, to dash out" | OK | The patched gate passes +0x1DD == 0 through to dash detection. The guard-start sub-state now checks dash before attacks (proximity_guard_backdash.patch, 0x8C048F3A/46) | - |
| 4 | "Two punches while actually blocking a hit is still push-block" | OK | +0x1DD > 0 (set to 20 by a guarded hit, pl_dmg.c:558) keeps the original 0x0300 check, giving guard_back_flag = -1 (pl_com.c:194-197) | - |
| 5 | "cr.HP will probably activate instead of back dashing" | OK | The original guard-start pose (0x8C048F2C act_guard_start) checked attacks before the dash, so two punches gave a punch, and HP wins over LP (pl_act.c:183-186). The patch comment says the same | - |
| 6 | "1-frame push blocks are riskier, because if you miss, a back dash comes out" | OK | Two punches pressed before the hit is blocked (+0x1DD == 0) now dash instead of doing nothing | - |
| 7 | "Spamming attacks takes away..." / "opens up the reliability..." | opinion | - | - |

#### Permanent Unfly (unfly_refill)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Leaving flight always gives a fresh set of air attacks" | OK (wording) | Flight init (0x8C0536C4 `act_fly`) now sets +0x1D6 `jump_atk_cnt` = 0xFF, the same value an air recovery gives (pl_main.c:1892, pl_act.c:1477). That is 15 punches and 15 kicks (JATK masks, pl_work.h:606-608), more than a normal jump's 0x11. The refill happens when flight starts, not when it ends | - |
| 2 | "unless the flight started from a normal jump" | IMPRECISE | The real test is +0x1D8 `sjump_cnt` != 0. It is 0 after a normal jump starts (pl_act.c:1271) and stays 0 until a landing (patched `pl_land_set` sets 7). It is also 0 after a throw-tech knock-away (pl_act.c:1614) and at match start (`pl_work_clear` memsets the work, pl_sub.c:111/130). So flight from the ground before the character has landed even once in the match gets no refill. The same goes for a flight in the same airtime as a normal jump, even after an air dash or getting hit | "unless the character hasn't landed since a normal jump" (the match-start case is an edge case; it may be worth testing) |
| 3 | "the normal jump one-attack rule still applies" | OK | `jump_atck_ck` needs both JATK nibbles, so after one attack string no new attack starts (pl_act.c:795; JATK_ONE 0x11) | - |
| 4 | "It's annoying..." / "I know Sentinel didn't need a buff..." | opinion | - | - |

#### No moving until the round starts (no_preround_movement)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Nobody can move until the match actually starts" | OK | `appear_wait` (0x8C0476B8) waited for `vs_st > VS_APPEAR` (pl_main.c appear_wait). The patch makes it `> VS_READY` (VS_* in vs_sys.h:7-12). In the original, the Ready phase ran with `ctrl_flag = CTRL_WALK` (vs_sys.c:183), so walking was allowed | - |
| 2 | (patch comment) "Ready (~3.3 s)" | n/a, not on card | The Ready phase is 250 frames, about 4.2 s (vs_sys.c:181), and the second message comes 60 frames before it ends (vs_sys.c:191) | (not on card; the patch comment is slightly off) |
| 3 | "removing switch glitch" | UNVERIFIABLE | The card doesn't define the glitch. The patch only keeps the character in intro mode until VS_FIGHT, so all player input in mode 1 is blocked until then. Whether that covers "switch glitch" needs the glitch's input/timing | Name or describe the glitch, or test it |
| 4 | "magneto next to you with a glitched 1-frame cr.LK" | UNVERIFIABLE | Describes original play; this would need a recording | - |
| 5 | "Opening gambit is stupid..." / "Certain match ups made the opening gambit give a distinct advantage..." | opinion | - | - |

#### Protection from guard breaks after teched throw (throw_tech_super_jump)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "sometimes knocked up into the air" | OK | `act_escape` (0x8C053B88): type 0 is airborne, otherwise ground (pl_act.c:1607-1640) | - |
| 2 | "came down in normal jump state, allowing for guard break set ups" | OK | `act_escape` sets sjump_flag = 0 (pl_act.c:1615). When the knock-away ends, `pl_jump_ret2` therefore picks N_JUMP_AIR (pl_act.c:91-100), with the one-air-guard rule (see incoming_super_jump #3) | - |
| 3 | "Sentinel in the corner got a big advantage" | opinion / unverifiable | - | - |
| 4 | "comes down in super jump state" | OK | The patch stores 2 in +0x1FC (0x8C053BCE), so `pl_jump_ret2` calls `pl_sjump_ret` (pl_act.c:95, 106-112) | - |
| 5 | "the same state an unteched throw already leaves its victim in" | OK | Air recovery sets sjump_flag = 1 (pl_main.c:1892-1894, pl_act.c:1477-1479) | - |
| 6 | "The teched character falls with super jump gravity, so the arc is slightly different" | IMPRECISE | The knock-away arc itself (spd.y 5.5, acc -0.25 in DOT units, pl_act.c:1622-1623) doesn't change. After it, `jump_ret_set` sets gravity to -0.375 in both states (pl_act.c:121). The character's own super-jump fall rate applies only if it is still rising when the knock-away ends (`pl_sjump_top_ck`, pl_sub.c). The certain differences are the 10-unit fall-speed cap (`pl_fall_limit`) and stick steering after 7 frames (`pl_sjump_ctrl`) | "falls as in a super jump (it can be steered and its fall speed is capped), so the arc can differ slightly" |
| 7 | "The thrower and throws that aren't teched are unchanged" | OK | Only the airborne branch's store changes. The ground copy at 0x8C053C32 is untouched (patch comment) | - |
| 8 | (side effect) | MISSING | In super jump the teched character can also attack/air-special freely on the way down (`jump_atck_ck` early-out, pl_act.c:793) | Optional |

#### Extended ground combos for characters with standing attack infinites (ground_normal_weights)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "For Wolverine, Rogue, Spiral and Silver Samurai, light and medium ground attacks counted two to four times as much ... as other attacks" | IMPRECISE (misleading) | The numbers are right (L 4, M 2, H and air normals 1; game/PL07/0A/31/2F section 8). But every character's ground normals weigh 4/2/1 (DECOMP data/hit_dt00-3a.c records 0-11; tools/ground_combos.py docstring "weighted 4/2/1 for L/M/H in every character's file"; DC PL00/PL2C checked too). With the random +0-2 added to each hit, the real ratios are about 3x (light) and 1.7x (medium) | "Light and medium ground attacks count two to four times as much as other attacks (for every character); these four rely on ground chains for their infinites" |
| 2 | "With the shorter dizzy limit, their ground combos would end almost immediately" | IMPRECISE | This is true of every character's ground chains, not just these four | - |
| 3 | "Their ground attacks count the same as air attacks" | IMPRECISE | Only records 0-11 are changed. Follow-up ground hits keep weight 2 or 4. Wolverine: record 0x1B s.MK 2nd hit = 2, 0x1C s.MP 2nd hit = 2, and 0x19/0x1A (unnamed light records) = 4 (game/PL07_DAT.BIN 0x102ca0 + r*28 + 4). Silver Samurai: 0x1A s.MP 2nd hit = 2, 0x1C c.LP repeated = 4, 0x19 = 4 (PL2F 0x124920). Names from DECOMP data/hit_dt07.c, hit_dt2f.c. Rogue and Spiral have none | "Their basic ground normals count the same as air attacks" (or extend the patch to those records) |
| 4 | "normally you could only do 20 ground hits before they spin out" | IMPRECISE | 80 / 4 = 20 counts light hits only and ignores the random +0-2 (average +0.5) and the "stops at 1" rule. That gives about 18-19 light hits, about 32 medium hits, and about 54 heavy/air hits. Under the new 40 limit, about half of each | "only about 20 light attacks" |
| 5 | "These four characters keep working ground combos instead of being hit hardest by the shorter infinite limit" | WRONG | No character is hit harder than the others, since all have the same 4/2/1 ground weights (see #1). These four get an exemption that the other 52 don't | "These four keep working ground combos under the shorter limit" |
| 6 | "Speed infinites ... are gimmicky but why punish..." | opinion | - | - |
| 7 | can't be combined | MISSING | `ground_combos` (Mayhem) has `!ground_normal_weights` (features.txt:772-828) | Optional: "Replaced by Mayhem's Extended ground combos if you pick that" |

#### Storm: Capture bug fixed (storm_captured_guard)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "like Cable's grenade or Magneto's Hyper Grav" | OK | Poses 0x12 and 0x03 of anim group 0x10 (patch comment, from ram/storm.thr) | - |
| 2 | "the game treated her as if she were attacking" / "stuck in a guard pose any time they held back" | OK | `pl_guard_req_ck` enters guard when back is held and `em_atck_out_ck` (0x8C0529EC) finds an attack flag (pl_act.c:725-737). Storm's held poses have byte 10 = 0x80 (PL2A 0x114602.. in storm_captured_guard.patch) | - |
| 3 | "the same as every other character" | OK (per patch comment) | The patch comment says every other character has 0 on these poses. I did not re-scan the other 55 files | - |
| 4 | "can move freely, including walking back, while she is held" | OK | The only guard trigger removed is Storm's own flag. Her partners' attacks can still trigger proximity guard | - |
| 5 | (scope) | IMPRECISE (minor) | Group 0x10 is used by every capture/throw hold (action 0x1F), not only "capture moves" | Optional: "grabbed by a throw or capture move" |

#### Felicia: Cat Spike fixed (felicia_cat_spike)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "acted like it belonged to the other team" | OK | `shl20_00_spike_init` sets `ew->pl_no = master pl_no` and then `pl_no ^= 1` (DECOMP src/shl20_00.c:98, 108; DC 0x8C0926D0 `xor #1,r0`) | - |
| 2 | "cancelled out her own partners' projectiles and passed straight through the enemy's" | OK | The ball is a HIT_OBJ work, "a player's attack strikes it too" (pl_work.h:548), registered in its pl_no list (`hit_work_set`, hit.c:276-283). Attacks check only the other side's list (hit.c:62-66) | - |
| 3 | "only clashes with enemy projectiles" / "the ball can stop enemy projectiles" | IMPRECISE | Because it is a HIT_OBJ, any enemy attack can now strike it (normals too), not only projectiles. Felicia's own attacks can no longer strike it. The patch comment says the ball's motion doesn't depend on being struck by her, but a struck ball switches to its hit animation and ends (`shl20_00_spike_fly`, shl20_00.c:157-161), so this should be checked in game | "the ball is on Felicia's side: enemy attacks and projectiles hit it, her partners' don't" (after an in-game check) |

#### Tron Bonne: weaker ring assist (tron_ring_assist)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Each ring ... did 15 damage" | OK | game/PL10_DAT.BIN record 60 (0x3C, "Gustaff's fire assist", hit_dt10.c) byte 0 = 0x0F at 0x120090 | - |
| 2 | "three times her normal version of the same move" | OK | Record 7 (ATCK_CROUCH_MP) damage = 5 (game/PL10_DAT.BIN 0x11fa00 + 7*28) | - |
| 3 | "Each ring does 10 damage" | OK | 0x120090 0f -> 0a | Could add: "(still twice her c.MP)" |
| 4 | "very easy, very damaging combos" / "still pretty strong I think" | opinion | Supporting fact from the patch: the first 4 hits of a combo are unscaled (HOW_THE_GAME_WORKS.md, combo scaling) | - |

#### Juggernaut: Power-up glow (juggernaut_powerup_flash)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Tagging out while powered up keeps the power-up forever, but the glow disappears" | OK | `pl29_main` returns at once when pw_on/pw_set are 0 (DECOMP s_pl29.c pl29_main). atck_pow (+0x205) is cleared only inside that routine's `off:` path (s_pl29.c:257). No main-program code clears it (only read at pl_dmg.c:418). The tag-out clear of +0x2A8/2A9 is from the patch comment | - |
| 2 | "he now glows for as long as it lasts" | OK | The patch jumps to the palette-cycle code while +0x205 != 0 (juggernaut_powerup_flash.patch) | - |
| 3 | "boosted damage" | MISSING (detail) | 1.5x (atck_pow 48/32, s_pl29.c:980). The normal power-up ends after his next hit lands (`hit_flag`, s_pl29.c:260-263); the glitched one doesn't | Optional: "1.5x damage" |
| 4 | "Both players can see..." | OK | Follows from #2 | - |

#### Cyclops: Safe air throw (cyclops_airthrow)
| # | Claim | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "hopped twice as high as other characters" | WRONG | His launch speed is twice Spider-Man's: DOT_Y(10) vs DOT_Y(5) (DECOMP s_pl06.c:2680 `jump_p_catch_fire`; s_pl0c.c:3501), with the same gravity -DOT_Y(0.375) (s_pl06.c:2681, s_pl0c.c:3502). Rise height goes with speed squared, so he rose about 4x as high (about 286 vs 71 units above the release point), and his rise time was twice as long | "hopped up twice as fast (about four times as high) as Spider-Man" |
| 2 | "as other characters" | UNVERIFIABLE | The patch only compares Spider-Man. No survey of the other characters' post-throw hops was found | "than Spider-Man" |
| 3 | "landed after his opponent had recovered" | OK (per patch measurement) | Patch comment: victim recovered 18 frames before he landed | - |
| 4 | "His hop matches Spider-Man's, so he lands in time" | OK | S_PL06A-F 0x3B04: 21.4286 -> 10.7143 (= DOT_Y(5)); about 23 fewer airborne frames (patch comment). Only the vertical speed matches; horizontal stays DOT_X(2) vs Spider-Man's DOT_X(4) with drag | - |
| 5 | "Air throw becomes a real option..." | opinion | - | - |

#### Repeats within the card
- unfly_refill: the Fix says "unless the flight started from a normal jump", and the Consequences repeat it ("unfly is not awarded from a flight that originated from a normal jump ... the normal jump one-attack rule still applies"). "You don't have to develop the skill of tracking" restates the Problem.
- ground_normal_weights: "counted two to four times as much" (Problem) is restated as "Ground hits contribute way more to dizzy" (Consequences). "Their ground combos would end almost immediately" / "keep a fair length under the new limit" is restated as "keep working ground combos instead of being hit hardest by the shorter infinite limit".
- felicia_cat_spike: the point about enemy projectiles appears three times: "passed straight through the enemy's", "only clashes with enemy projectiles", "the ball can stop enemy projectiles".
- no_preround_movement: opening gambit and switch glitch appear in both the Problem and the Consequences.
- proximity_guard_backdash: "can't back dash or walk backwards" (Problem) is restated as "Players can reliably move back ... by back dashing" (Consequences). This is mild.
- Across cards (not within one): the closing line "2 player game where both characters make choices" (incoming_super_jump) nearly repeats "2 player experience where each player makes choices" (infinite_rework).

#### Top problems
1. cyclops_airthrow: "hopped twice as high" is wrong. He launched at twice Spider-Man's speed with the same gravity, so he rose about 4x as high (s_pl06.c:2680 vs s_pl0c.c:3501). "Other characters" is only Spider-Man.
2. ground_normal_weights: "being hit hardest by the shorter infinite limit" is wrong, and the Problem implies the 4/2/1 weights are special to these four. Every character's ground normals weigh 4/2/1 (data/hit_dt*.c, tools/ground_combos.py). "Their ground attacks count the same as air attacks" is also imprecise. Wolverine's s.MP/s.MK second hits (2), Silver Samurai's s.MP second hit (2) and repeated c.LP (4), and records 0x19/0x1A (4) are untouched. "Only 20 ground hits" holds only for light attacks, ignoring the random bonus.
3. throw_tech_super_jump: "falls with super jump gravity" is imprecise. Gravity after the knock-away is -0.375 in both states unless it is still rising. The real changes are the capped fall speed, stick steering, and free air attacks.
4. unfly_refill: "unless the flight started from a normal jump" is imprecise. The test is "hasn't landed since a normal jump", so it also covers flight after a throw-tech knock-away and flight from the ground before the character's first landing in the match.
5. felicia_cat_spike: "only clashes with enemy projectiles" is imprecise. Any enemy attack now strikes the ball, and Felicia's own attacks no longer do. Check in game that the Cat Spike still looks and works right.

### check_nap2

### Fact check: New Age of Patches cards, xlsx rows 17-25

Repo: `` (read only). Decomp = `.../decomp/full`.
Every old-byte check in the 11 patches below matches `game/` (my own script, not `mvc2.py check`).
`patches/amingo_assist.patch` is committed in this repo (fd8c740), not untracked.

Units: an animation frame's byte 2 (`cg_ctr`) counts game-logic frames ("ticks"). The game runs 7 ticks per 6 shown
frames at normal speed and 5 per 4 at turbo (decomp `docs/HOW_THE_GAME_WORKS.md:329-333`).

#### Normalize stun from medium attacks (medium_stun)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | Morrigan j.MP, SonSon c.MP, Strider s.MK, M. Bison s.MK "stun like a medium attack now" | OK | morrigan_jmp.patch (PL03 rec 13 0x90->0xA0), sonson_cmp.patch (PL14 rec 7 0x90->0xA0), strider_bison_smk.patch (PL05/PL26 rec 4 0x10->0x20). Record numbers match `ATCK_JUMP_MP`=0x0D, `ATCK_CROUCH_MP`=7, `ATCK_STAND_MK`=4 (decomp include/pl_work.h:560-573). Byte 3 = `damage_kind`, K_LV 0x10/0x20 = light/medium (include/pl_data.h:62, hit_equ.h:14-16) | - |
| 2 | "stunned like light attacks ... low stun duration" (what "stun" means) | IMPRECISE | The strength byte picks the hit animation: Char_Damage anims last 11 / 18 / 24 ticks for light / medium / heavy (same in PL00, 03, 07, 14, 27, 2C). Dizzy "stun" (`piyo`, byte 4) is not changed | Say "hit stun" and give the numbers: hit stun 11 -> 18 frames |
| 3 | (not on card) blocked hits change too | MISSING | Default guard time by strength: light 11, medium 14 (decomp src/pl_dmg.c:538-546). All 4 records have guard_time 0, so blockstun goes 11 -> 14. Pushback on block/hit also switches to the medium step table (guard_back_set, pl_dmg.c:712-714) | Add: "Blocked, they now hold the opponent 3 frames longer and push a little further, like other mediums" |
| 4 | "Certain medium attacks" (implied: these 4 are the ones) | MISSING | Other medium normals still have a light strength in their common records: SonSon s.MP (rec 1) and s.MK (rec 4) = 0x90, and both are used (decomp s_pl14.c:442, :514); Spider-Man j.MP (rec 13) and j.MK (rec 16) = 0x10; Shuma c.MP (rec 7) = 0x90 | Decide whether they are intended; if they stay, fine, but don't imply the list is complete |
| 5 | "typical magic series combos would drop" | UNVERIFIABLE | Opinion/play-feel; no recording in the patch | - |
| 6 | "More time to follow up after they hit" | OK | 7 more ticks of hit stun (row 2) | - |

Repeats within the card:
- None significant.

#### Cammy: Air Killer Bee Assault no longer drops (cammy_kba)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "finishing grab now comes after 3 dive hits instead of 5" | OK | cammy_kba_three_hits.patch: S_PL24A-F 0x30AC `mov #5,r0` -> `mov #3,r0` (hits-left counter) | - |
| 2 | "the dives reach twice as far above and below her" | IMPRECISE | cammy_kba_tall_hitbox.patch doubles the half-height of the 9 dive attack boxes (0x66, 0x68-0x6F), keeping their centres. The centres sit 26-101 units off her origin (PL24 section 7 boxes y = -100..-26), so the box is twice as tall around its own centre, not twice as far from her | "the dives' hit boxes are twice as tall" |
| 3 | "finishing throw does 40 damage instead of 34" | OK | PL24 rec 38 byte 0 at 0xA7008: 0x22 -> 0x28 | - |
| 4 | "making up most of the two skipped hits" | OK | Dive records 74-91 do 4 each (8 total); +6 raw | - |
| 5 | "finishes reliably once it connects, for slightly less damage" | WRONG (likely) | Raw total is 2 less, but scaling makes it equal or higher. All dive hits and the finisher are A_HYPER, scaled, counted (rec 74-91: atck_kind 0x20, hit_flag 0x04; rec 38: 0x60, 0x00). Hyper scaling row (src/chrdef.c:124-129, pl_dmg.c:396-400): 32,32,32,32,31,30,29,28,27,26,24,22,20... With the finisher at combo hit index j (j>=3), patched minus vanilla = (36*r[j] - 4*r[j+1] - 34*r[j+2])/32 = +0.25 (j=3), +0.3 (j=4), +1.6 (j=8), +3 (j=10); hyper-chain row: +0.75 at j=3. Never less, apart from per-hit rounding. Assumes the finisher's damage goes through the normal calc_damage path; confirm with one recorded run | "for about the same damage (a little more when it ends a long combo)" |
| 6 | "first dive is also easier to land on an opponent slightly above or below her" | OK | Patch comment: the same boxes are used by the first dive | - |
| 7 | Problem: "knock the opponent too high or just barely miss" | OK | Patch comment (recorded drop: 3 hits, then 4 misses) | - |

Repeats within the card:
- "dives reach twice as far above and below" (Fix) and "first dive ... easier to land on an opponent slightly above or below" (Consequences) say nearly the same thing.

#### Colossus: Faster Super Dive recovery (colossus_superdive_recovery)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "landing recovery is about 15% shorter" | OK | PL32 group 22 anim 2 durations 40,4,4,4 (verified) = 52 ticks; patch 0x12FA3A 0x28->0x20 gives 44. 8/52 = 15.4% | Better to give the frames: "8 frames shorter (52 -> 44)", about 6.4 shown frames at turbo, 6.9 at normal speed |
| 2 | "Colossus recovers in time to block" | UNVERIFIABLE | The patch comment's recording says Ken stood up ~6 frames before Colossus could act; the change saves 8 ticks (~6.4 shown frames at turbo). That is barely enough against that one wake-up, and other characters' wake-up times are not checked | Test against a few characters, or say "recovers about 6 frames sooner, enough to block a normal wake-up" |
| 3 | "You should not be punished for successfully hitting" | UNVERIFIABLE | Opinion | - |

Repeats within the card:
- Problem "allowing for him to be punished" and Consequence "You should not be punished" say the same thing.

#### Damage taken capped at 112% (damage_taken_cap)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "up to 137% for Akuma, Roll and Bone Wolverine" | IMPRECISE | 1ST_READ 0x8C14F4B6 table (= tools/stamina.py ORIG): 0x1D Roll, 0x1E Akuma, 0x39 Bone Wolverine = 44/32 = 137.5%. The list is right but the value is truncated | "137.5%" (stamina.py `percent()` and the Mayhem stamina page show 137.5%) |
| 2 | "118-125% for Marrow, Morrigan, SonSon, Anakaris, Spider-Man, Strider and Wolverine" | IMPRECISE | Morrigan, SonSon, Marrow = 38 (118.75%, the page shows 118.8%); Anakaris, Strider, Wolverine, Spider-Man = 40 (125%). The list is complete: no one else is above 36 except Servbot (44) | "119-125%" or "118.8-125%" |
| 3 | "Nobody takes more than 112% ... except Servbot, who stays at 137%" | IMPRECISE | Cap is 36/32 = 112.5% (patch writes 0x24). Servbot 0x3A not touched (44 = 137.5%) | "112.5%" (title too), or say "about 112%" |
| 4 | "Characters who already took 112% or less are unchanged" | OK | Only the 10 bytes above 36 are edited; Psylocke, Iceman, Felicia, Dan, Cammy, Dhalsim, Shuma at 36 stay | - |
| 5 | (not on card) can't be built with Marvelous Mayhem's custom stamina | MISSING | features.txt:509 `stamina: @stamina !damage_taken_cap` (same bytes). The page unchecks the other one | Optional one-liner: "Replaced by Marvelous Mayhem's custom stamina when that is picked" |
| 6 | "A couple of combos could end them"; "For some reason the developers thought Wolverine..."; "kinda pointless..." | UNVERIFIABLE | Opinion | - |

Repeats within the card:
- "Keep them average/weak by upgrading them all to 112%" repeats the Fix ("Nobody takes more than 112%").

#### Sentinel: Blockable Laser (sentinel_laser_guard)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "final hit of his crouching HP laser" | OK | Action 0x14 = `N_NML_ATCK` (decomp include/pl_def.h:89); cr.HP is s_pl34.c crouch_punch_move case 2, routine_3 0-3, and sub-state 3 plays `Char_Crouch_P` 3 (s_pl34.c:723-735) | - |
| 2 | "the game stopped treating Sentinel as attacking, so the opponent dropped out of guard" | OK | That animation (0x127C68, 13 frames x 3 ticks) has `cg_atck_flag` 0x40; the proximity-guard threat check needs >= 0x80 (pl_act.c:822-834) | - |
| 3 | "usually one jumping into the beam or being hit on wake up" | UNVERIFIABLE | From play; the recording in the patch comment doesn't say how they were hit | - |
| 4 | "counts as attacking for the whole beam" | OK | Frames 1-4 (12 ticks, the beam) 0x40 -> 0x80; frames 5-13 (recovery) stay 0x40, which matches "the beam" | - |
| 5 | "Nothing else about the move changes" | IMPRECISE | Two other readers test `(cg_atck_flag & 0xE0) >= 0x80`: the CPU's attack checks (em_ck.c:96, :121), so CPU opponents now guard it too, and the super-jump-cancel gate (pl_com.c:263, :279-281, called every frame of a normal, pl_main.c:1123). Super-jump cancel on frames 1-4 may now be possible if the beam's hit sets Sentinel's `hit_flag`; needs a test | Test the cancel; if it holds, say "Nothing else changes for a human opponent" or add "CPU opponents block it too" |
| 6 | "Sentinel doesn't need this resource ... Less cheese, more gameplay." | UNVERIFIABLE | Opinion | - |

Repeats within the card:
- Fix "an opponent holding back stays in guard and blocks it" and Consequence "The laser can be blocked all the way through" say the same thing.

#### Iceman can wave dash; Spiral's wave dash is easier (wavedash_crouch)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Iceman's crouch-down lasted only 3 frames" | OK | PL09 group 3 anim 0 at 0xECF68: 1+1+1 | - |
| 2 | "(most characters: 12)" | OK | Walked group 3 anim 0 in every PLxx: 36 of 56 sum to 12; others 8-17 (Guile, Venom, BB Hood, Colossus already 8), plus odd data for Jill (39) and Sentinel | - |
| 3 | "Spiral ... crouch-down lasted 6 frames" | OK | PL31 at 0x117E10: 2+2+2 | - |
| 4 | "Their crouch-down lasts 8 frames ... drop into the crouch as fast as before, then hold the crouched pose longer" | OK | Iceman last frame 1->6 (1+1+6), Spiral 2->4 (2+2+4); only the last frame changes | - |
| 5 | "second dash only comes out while the character is still crouching down" / "pressing both punches right after crouching gives a dash" | OK | Patch comment: during action 5 (crouch-down) down+PP starts a dash; in action 6 it's a crouching punch | - |
| 6 | "so the second dash always came out as a crouching punch" | UNVERIFIABLE | Comes from one recording ("Iceman: always, in a recording") | - |
| 7 | Frame counts in general | OK | These are game-logic frames; about 0.8x as many shown frames at turbo. No fix needed unless other cards use shown frames | - |

Repeats within the card:
- "8 frames" appears in the Fix and again in the Consequences ("8 frames instead of 6"). Spiral's 6 frames is in the Problem and again in the Consequences.
- "Spiral could already wave dash" is in the Problem and again in the Consequences.

#### Amingo: Useful assists replace heal and defense buff (amingo_assist)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "α ... heals the point character a little" and "β ... raises defense" were "the same fruit toss" | OK | Decomp s_pl15.c:2060-2075: personal 0 and 1 both start special 4 (`sp_bite`); shl15_00.c:350-360: β `def_plus_set(360 frames)`, α `vital_add_dmg(20)`. (The decomp calls the effect "a bite"; "fruit" is the in-game look) | - |
| 2 | "γ, the cactus dash" / "γ is unchanged" | OK | Special 2 Kaze no Sakebi ("A rolling dash", s_pl15.c:1050); patch keeps γ -> 2 and γ jump-in 128 | - |
| 3 | "α is his crouching heavy punch" | OK | Special 4 now plays group 9 index 2 (cr.HP) with hit record 8 (`ATCK_CROUCH_HP`), heavy | - |
| 4 | "jumps in just in front of the point character, like other launcher assists" | IMPRECISE | α jump-in 160 -> 80 (1ST_READ 0x8C14F6D2). 80 is the most common forward value in the table at 0x8C14F654 (38 of 177 slots; e.g. Ryu β). But cr.HP is not his launcher: the launcher is the down-forward+HP command attack (`pl15_upper`, record 0x40 with BLACK_COMBO, hit_flag 0x46); record 8 has no BLACK_COMBO and reaction 0 (pushback). "launcher assists" can read as "α launches" | "jumps in just in front of the point character, where most anti-air and launcher assists appear" (and don't imply it launches) |
| 5 | "β is his anti-air special" | OK | β -> special 1 Midori no Kanki (pl15_def.h:7), a rising move (start/rise/fall/land, s_pl15.c:1538-1587) | Name it: "β is Midori no Kanki, his rising anti-air special" |
| 6 | (not on card) where β appears | MISSING | β's jump-in stays 160 (the old fruit distance), twice α's 80, so the anti-air comes out farther in front | Add "β appears farther in front" if that matters to players |
| 7 | "His team no longer gets the small heal or defense boost" | OK | Special 4 no longer spawns the effect; nothing else selects it | - |
| 8 | "α and β are attacks that can cover a dash in or catch a jump-in" | UNVERIFIABLE | Opinion/play-feel | - |

Repeats within the card:
- Problem "Neither covers an approach or extends a combo" and Consequence "can cover a dash in or catch a jump-in" are the same point stated twice.
- "γ is unchanged" (Fix) is implied again by "three different assists".

#### Jill: Sliding kick assist instead of a heal (jill_assist)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Her α assist only healed the point character a little" | OK | Decomp s_pl11.c:3382-3390: personal 0 -> `pl11_sp_heal` (9) | - |
| 2 | "α is her crouching heavy kick, the sliding kick" | OK | Special 9 now plays group 10 index 2 with record 11 (cr.HK) and hands off to her cr.HK slide code (decomp `slide_move`, s_pl11.c:739-760) | - |
| 3 | "jumps in just in front of the point character, like other launcher assists" | IMPRECISE | α jump-in 112 -> 80 (1ST_READ 0x8C14F6BA). The slide isn't a launcher (record 11: reaction 4 = swept, no BLACK_COMBO) | Same wording fix as Amingo row 4 |
| 4 | "β and γ are unchanged" | OK | β special 4 (Charging Stars), γ special 5 (Grenade); the patch touches only special 9 and the α distance | - |
| 5 | "slides in low" | OK | Record 11 atck_kind 0x04 = A_LO (must be blocked crouching) | - |
| 6 | "can cover a dash in or start a combo" | IMPRECISE | Record 11 reaction 4 (AS, "the feet swept away", hit_equ.h:8): a hit knocks down, so it ends a combo rather than starting one, unless the point can hit a downed opponent (OTG) | "can cover a dash in, and knocks down" |
| 7 | "Her team no longer gets the small heal" | OK | Heal code is no longer reached (patch comment) | - |

Repeats within the card:
- "sliding kick" (Fix) and "slides in low" (Consequences); "only healed ... a little" (Problem) and "no longer gets the small heal" (Consequences).

#### Quicker Training Mode (quick_training)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Training starts with the hyper combo gauge on infinite" | OK | tools/quick_training.py `human()`: after the game's reset it sets settings+13 = 1 and gs+0xAA = 1 at every Training game start (hooked through literal 0x8C036920) | - |
| 2 | "The gauge can still be turned off in the training menu" | OK | It is the menu's own setting (+13), so the menu still changes it. Note: it comes back on at the next Training start, the same way the game's reset used to set it back to off | Optional: "until the next Training start" |
| 3 | "Player 2 presses Start on the second controller while player 1 is still picking their three characters" | OK | `code_join`: Training only (gs+76 == 2), the starting side's picked count < 3 (cmp/hs #3), Start new this frame | - |
| 4 | "then picks their own team and plays side 2, like the training menu's 2P re-pick" | OK | Join sets 2P control HUMAN (ccc+4 = 2), ccc+15 = 0 (each cursor its own controller), proxy -1, char select state reset | - |
| 5 | (side) "plays side 2" | MISSING | If Training was started from the second controller, the first controller joins as side 1 (code_join: "else joining: side 1"; patch header says so) | Add "(or side 1, if Training was started from controller 2)" |
| 6 | (not on card) two players stay | MISSING | `human()` keeps HUMAN when gs+24 == 3, so later Training games keep both players | Optional: "Both players stay in for the next Training games" |
| 7 | "otherwise side 2 is the training dummy as usual" | OK | Once the starting player has 3 characters the join check exits; the dummy's team is theirs to pick | - |
| 8 | "Only Training mode changes" | OK | The join is gated on mode 2; `human()` runs only at a Training game start (0x8C036816 call) | - |
| 9 | "adds a little new code (about 220 bytes, in the game's free space)" | OK | Generated pieces: `quick_training.join` 0xA0 = 160 bytes + `quick_training.human` 0x3C = 60 bytes = 220 exactly (patches/quick_training.patch) | Could say "220 bytes" |
| 10 | "Unlike the other fixes, this one adds ... new code" | OK | No other [base] feature's patch has a `piece` line | - |
| 11 | Problem: "trips to the training menu: ... gauge to infinite, and ... the 2P re-pick" | OK | Matches the game's settings reset (ccc+4 = 0, +13 = 0 at each Training start, per tool docstring) | - |

Repeats within the card:
- The Fix ("a second player can join at Training's character select by pressing Start") and the Consequences (row 3-4 text) describe the join twice. The second version has more detail, so the Fix could be cut to "and a second player can join (see below)".

#### Top problems
1. **cammy_kba, "for slightly less damage": WRONG (likely).** The raw damage is 2 less, but with the game's hyper scaling (chrdef.c `dm_hit_rate_tbl`) the 3-hit version does the same or more: +0.25 to +3 points depending on where the finisher lands in the combo. Better: "for about the same damage". This assumes the finisher's damage uses the normal scaling path; one recording would confirm it.
2. **medium_stun is incomplete and vague.** Other medium normals still have a light reaction: SonSon s.MP and s.MK (used, s_pl14.c:442/514), Spider-Man j.MP and j.MK, Shuma c.MP. The card also leaves out the numbers (hit stun 11 -> 18 frames) and that blockstun rises 11 -> 14 with medium pushback. "Stun" could be read as dizzy.
3. **damage_taken_cap percentages are truncated.** The cap is 112.5% (36/32), not 112%, and the old values are 137.5% and 118.75% (the Mayhem stamina page shows 112.5/118.8/137.5). The card also doesn't mention the conflict with Mayhem `stamina`. The character lists are correct.
4. **amingo_assist / jill_assist, "like other launcher assists": IMPRECISE.** Neither α is a launcher. Amingo's launcher is the down-forward+HP move (record 0x40, BLACK_COMBO); the new α is his cr.HP normal (record 8, pushback). Jill's slide knocks down (reaction 4), so "start a combo" is doubtful. Amingo's β still appears at the old 160 distance.
5. **sentinel_laser_guard, "Nothing else about the move changes": IMPRECISE.** The 0x80 flag on beam frames 1-4 is also read by the CPU's guard logic (em_ck.c) and by the super-jump-cancel gate (pl_com.c:263). A cancel during the beam may now be possible; needs a test.
6. **colossus, "recovers in time to block": UNVERIFIABLE/borderline.** The saving is 8 ticks (about 6.4 shown frames at turbo) against the ~6-frame gap in the recording. "About 15%" is right (52 -> 44), but a frame count would be clearer.
7. **quick_training omissions.** The joining player is side 1 when Training was started from controller 2, and both players stay for later Training games. "About 220 bytes" is exactly 220.

### check_rom

### Fact check: Magic ROM, Air Dash, Flight (sheet 'Marvelous Mayhem' rows 5-7)

Repo: `` (read only). Paths below are relative to it.
Stun values were read from `game/PLxx_DAT.BIN` with the same record logic as `tools/magic_rom_gen.py` `records()` / `char_patch()` (script: scratchpad `rom_stun.py`).

#### Magic ROM (magic_rom)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Make ROM part of any character's kit" | IMPRECISE | 46 can take it (`CANDIDATES`, magic_rom_gen.py:100-108); Magneto has it already, 9 others can't (row 2) | "...part of almost any character's kit" (or leave it, since the details list the exceptions) |
| 2 | "Magneto is in the list, always checked" | OK | patch_notes.py:189-190 `fixed=[(MAGNETO, "Magic ROM is Magneto's own kit")]`; Roster.tsx:84-85 disabled checked box | |
| 3 | Not affected: Blackheart, Dhalsim, Doom, Iron Man, SonSon, Spider-Man, Storm, Venom, War Machine | OK | char_table.IDS (56) minus CANDIDATES (46) minus Magneto = exactly these 9; page reason "Has an air dash of their own" (patch_notes.py:191) | |
| 4 | "The 8-way air dash (the Air Dash feature's 8-way style)" | OK | features.txt:51-96 `magic_rom.<c>` needs `+air_dash.<c>`; air_patch() routes to R_8WAY (magic_rom_gen.py:815-820) | |
| 5 | (how to air dash) | MISSING | The dash is started by both punches (LP+HP) in the air with a direction: `pl_air_dash_sw_ck` `sw_now_ck(pl_w, 0x0300,...)`, `dir = pl_sw_new & KEY_LEVER` (decomp src/pl_com.c:162-183); the hook calls it (AIRDASH = 0x8C054184) | Add "LP+HP in the air, in any of 8 directions" (Air Dash card too) |
| 6 | "Chun-Li, Anakaris, Morrigan, Rogue, Tron and Omega Red trade their own forward-only air dash for it" | IMPRECISE | List matches `FORWARD_DASH` (magic_rom_gen.py:107). But Omega Red's own dash is "Forward + back cancel" (OWN_STYLE, :153-156; Air Dash card says so) and Tron's own has a start in place (air_dash_speed.py docstring "own code: a start in place") | "...trade their own forward air dash for it" |
| 7 | d+LK "uses their jumping LK animation and hitbox" | OK | dlk swaps only the hit record after the selector picked j.LK (record J) (magic_rom_gen.py:368-397); new record R = copy of j.LK's record (:845-853) | |
| 8 | d+LK "knocks an airborne opponent slightly downward instead of the usual air reel" | OK | record byte 1 bit 6 cleared, byte 8 = 26 (down), byte 9 = 2 (`CLEAR_B1`, `ANGLE`, `SPEED`, :163-164, :848-849) | |
| 9 | d+LK "stuns for 14 frames (Akuma and Ken keep their jumping LK's 20)" | OK | `nr[6] = max(jl[6], 14)`: every j.LK is 10 (Colossus, Thanos 8) -> 14; Akuma (rec 22) and Ken (rec 20) are 20 -> 20 | |
| 10 | (d+LK damage) | MISSING | The record is a copy of the j.LK record, so damage etc. are the character's j.LK's | "...same damage as their jumping LK" |
| 11 | (which "down") | MISSING | Test is `+0x1FA & 0x1000` (atck_lever has KEY_DOWN) (magic_rom_gen.py:387-390, key.h KEY_DOWN 0x1000): down-forward and down-back count too | optional: "down (or a down diagonal)+LK" |
| 12 | "Jumping MP and MK stun for 20 frames, like Magneto's (most were 16)" | OK | Data: 42 of 46 had 16; Magneto 20 | |
| 13 | (exceptions to "most were 16") | MISSING | Akuma and Ken already 20 (no change, :858); Colossus and Thanos were 12 (+8) | "(most were 16; Colossus and Thanos 12; Akuma and Ken already 20)" |
| 14 | "Cyclops, Zangief and Anakaris keep their own air down+LK" | OK | `OWN_DOWN_LK = {0x06, 0x01, 0x04}` (:114); they still get the MP/MK stun | |
| 15 | "Charlie keeps his own down+LK animation and hitbox, with the Magic ROM hit" | OK | `TAKEOVER_DOWN_LK = {0x21: 21}` (:117); his own record's stun 10 -> 14 | |
| 16 | "Recommended 32" = first lineup, left out Cable, Zangief, Juggernaut, Servbot, Strider, Hulk, Spiral, Sentinel and the six forward dashers | OK | `ORIGINAL` excludes {0x17,0x01,0x29,0x3A,0x05,0x0D,0x31,0x34} + FORWARD_DASH (:110-112); features.txt:48 `magic_rom` has 32; patch_notes.py:189 rec=ORIGINAL | |
| 17 | (Air Dash style on a Magic ROM character) | MISSING | No conflict between magic_rom.<c> and air_dash_slow/forward/back_cancel.<c> (features.txt has none); a style picked on the Air Dash row goes on top of Magic ROM's 8-way dash | optional: "An Air Dash style picked for the same character replaces the 8-way dash" |

Repeats within the card:
- The summary names the three additions and the details list the same three again as bullets (a normal expansion, but "8-way air dash" and "longer hitstun on jumping MP and MK" are said twice word for word).
- "the six forward dashers" (Recommended line) restates the names already listed in the air dash bullet.

#### Air Dash (air_dash)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | Styles "8-way, Slow, Forward only, or Forward + back cancel" | OK | `row_styles()` labels (magic_rom_gen.py:178-181, 646-649) | |
| 2 | "The two forward styles also take a speed" | OK | air_dash.speed read only in the forward and Omega branches of code_route (:490-498, :564-571) | |
| 3 | "8-way: Storm, Magneto and Dhalsim's. Any of the 8 directions, fast." | OK | NATIVE_8WAY (:143); 1250 at 0x8C05B1E6 (`mov.w` literal, r5 = 1250), 24 frames | |
| 4 | "Slow: Iron Man, War Machine and Doom's ... slower and longer" | IMPRECISE | Slow route: 4-frame wind-up, then 24 moving frames at 1000 (literal at 0x8C05AFE2); 8-way: 24 frames at 1250. It's only longer by the 4-frame start (and it covers less distance); for a picked character the routing ends it on the last moving frame, without the end animation (:596-622) | "slower, with a short start" |
| 5 | "Forward only: the dash always goes forward, whatever direction is held" | OK | +0x22 = 2 at start and on the route's first frame (code_start :433-437, code_route :477-484) | |
| 6 | "Forward + back cancel: ... short pause in the air (10 frames), then a level dash forward that slows down; pressing back ends it" | OK | OMEGA_STARTUP 10, 16 frames at 800 slowing 0.3125, level (:194, :516-595); a fresh press of back after the first frame stops x speed, then air neutral (:536-549) | |
| 7 | (how long the forward styles last) | MISSING | Forward only uses the 8-way route: 24 frames at any speed; Forward + back cancel: 10 + 16 frames. Chun-Li's own lasts 16 frames (air_dash_speed.py docstring), so hers on ours goes farther even at 950 | optional: "Forward only lasts 24 frames (the 8-way dash's); Forward + back cancel 10 still + 16 moving" |
| 8 | Speeds "800 Omega Red and Tron, 950 Chun-Li, Anakaris and Rogue, 1000 Iron Man, War Machine and Doom, 1250 Storm, Magneto and Dhalsim), 1500, or Custom ... 300 to 3000" | OK | `PRESETS`, `MIN, MAX = 300, 3000` (air_dash_speed.py:28-32); `custom` shown as "Custom…" (Roster.tsx:25). 1250/1000 confirmed in 1ST_READ; 950/60 float in S_PL1BA 0x1370 (Chun-Li) and S_PL0AA 0xFB4 (Rogue); 800/60 in S_PL30A 0x2D94 (Omega Red), S_PL10A (Tron). Anakaris's 950 not found in S_PL04A as either float: from the tool's docstring only | |
| 9 | (Morrigan's speed) | MISSING | Morrigan is an own Forward-only dasher but no preset names her; her own speed is not in the tool | Name it, or drop her from "the game's own speeds" framing |
| 10 | "'Style's own' keeps 1250 for Forward only and 800 for Forward + back cancel" | OK | 0 -> KFWD 1250 / KOMEGA 800 (:497-498, :570-571); PRESETS[0] = ["Style's own", 0] | |
| 11 | "each character has a style menu and a speed menu, and the buttons beside 'Style for everyone' set every character to one style" | OK | Roster.tsx:64-69 ("Style for everyone:" buttons, which also tick every character), :96-108 | |
| 12 | (speed for everyone; menu name) | MISSING | There is also a "For everyone:" speed menu (Roster.tsx:70-78); the menu is titled "Forward dash speed" (air_dash_speed.py:62), not "Forward speed" | Mention the "For everyone" speed menu; use the page's name |
| 13 | Twelve own-dash characters start on their own style, "(own)": 8-way Storm/Magneto/Dhalsim; Slow Iron Man/War Machine/Doom; Forward only Chun-Li/Anakaris/Morrigan/Rogue/Tron; Forward + back cancel Omega Red | OK | `OWN_STYLE` (:153-156), `own_styles()` (:652-657), "(own)" at Roster.tsx:99 | |
| 14 | "Left that way, they keep their own dash and aren't changed at all. Pick another style or a speed ... they get ours" | OK | model.ts `isOwn` (style == own and every cset at default) leaves them out of the build; `rIds` | Note: Magic ROM on the same character still gives them our dash (row 17 above) |
| 15 | "The twelve characters with an air dash of their own" | IMPRECISE | Spider-Man, Venom, SonSon (own route R_PERCHAR) and Blackheart (R_BLACKHEART) have own dashes too (:140-145); the Magic ROM card counts them as "already have an air dash" | "The twelve whose own air dash we can replace" |
| 16 | "Not affected (their own dash works differently): Blackheart, SonSon, Spider-Man, Venom" | OK | char_table.IDS minus AIR_IDS (52) = these 4; page reason patch_notes.py:193 | |
| 17 | "'Recommended 32' picks the same 32 characters as Magic ROM's" | OK | patch_notes.py:192 rec = mg.ORIGINAL | |
| 18 | "Storm, Magneto, Dhalsim, Iron Man, War Machine and Doom keep their own dash animations. Everyone else's dash plays their jump animation, except Captain America's" | WRONG | `KEEP_GROUP26 = {0x26, 0x0B}` (:134): M. Bison also keeps his own group 26 ("M. Bison's is unused"), so his dash does not play his jump. His group 26 holds real animation data (pointer differs from group 1 in PL26_DAT.BIN) | "...except Captain America's (his shield's animations) and M. Bison's (his own unused dash animations)" (what Bison's looks like needs a play test) |
| 19 | Captain America's plays "his shield's animations, since his flying shield uses the same ones" | OK | KEEP_GROUP26 comment (:130-133) | |
| 20 | Six forward dashers "trade their own air dash for ours whenever they're changed (double-tapping forward still dashes)" | OK | DASH_FIRST: our P+P check runs before their chain (:120, gate :342-358). Their own double-tap check (`pl_air_dash_ck`, decomp pl_com.c:116, 0x8C053F6E) still sets action 0x1A, which their route byte now sends to our route | |
| 21 | "Zangief's air dash is checked before his other air moves, so his lariat (P+P) doesn't take the input" | OK | `DASH_FIRST = {0x01} | ...` (:120); AIR_HEADER 2. | |
| 22 | (how to air dash) | MISSING | LP+HP in the air with a direction (decomp pl_com.c:162-183); the forward dashers can also double-tap forward | Add the command |

Repeats within the card:
- The speed menu is described three times: "The two forward styles also take a speed" (summary), "each character also has a speed menu for the two forward styles", and "each character has a style menu and a speed menu".
- "Chun-Li, Anakaris, Morrigan, Rogue, Tron and Omega Red trade their own air dash for ours whenever they're changed" repeats "Pick another style or a speed for one and they get ours instead" from the own-style paragraph.
- The style owners are named in the style list (8-way: Storm, Magneto and Dhalsim's; Slow: Iron Man, War Machine and Doom's), again in the speed presets, and a third time in the "(own)" paragraph.

#### Flight (flight)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Give flight to characters who can't already fly, and let the six who can trade theirs for it" | OK | `NEW_IDS` (48) / `FLYERS` (6) (flight.py:143-147) | |
| 2 | "Quarter circle back + LK+HK starts flight, and the same command ends it" | OK | REC_BYTES = Storm's record: down, down-back, back, then LK+HK (0x0060) together (flight.py:221-223); gate2 starts or calls FLY_END (:341-354) | |
| 3 | (where it works) | MISSING | flight.gate tests only team_no (+0x411) and the table, then reads the command (flight.py:270-299). It runs from `pl_wait_com_ck`, which `pl_move_fight` calls every frame (decomp pl_main.c:244), so it also works on the ground. There's no state check, so a play test should cover hitstun and throws | "Works on the ground or in the air" |
| 4 | Takeoff "rises in their jump animation for 16 frames after the first (Sentinel's takeoff length) before they can steer" | OK | RISE 6.4286, SLOW -0.5357, END -2.4: rise < END on the 17th tick (flight.py:183-185, code_tick :438-455); group 1 index 0 = jump (:400-406) | |
| 5 | "From the 9th frame on, pressing a button ends the takeoff early" | IMPRECISE | The test is any nonzero +0x34E (code_tick :459-462) = `pl_sw_now`, the newly pressed stick **and** buttons (decomp pl_sub.c:728, key.h KEY_LEVER 0x3C00). A new stick direction also ends it. 9th tick is right (rise < EARLY 1.9 from tick 9) | "...pressing a button or a new direction ends the takeoff early" |
| 6 | Speed "every flyer ... 600 except Sentinel ... (800). Flight characters fly at 600 unless you pick another speed" | OK | 1ST_READ 0x8C05AC22: `cmp/eq #0x34` -> literal 800 (0x8C05AC56), else 600 (0x8C05AC58); `own_speed()` (flight.py:206-207). Sentinel picked for Flight starts on 800 | |
| 7 | In flight: falling animation; flyers keep theirs | OK | FALL = group 1 index 10 (flight.py:167, anim :642-655); flyers keep group 26 (:647-649) | |
| 8 | "Air attacks are unlimited" | OK | +0x1D6 = 0xFF at every (re)start (code_init :622-624; docstring step 2) | |
| 9 | Flight ends on the command, a hit, a rising/diving move or time | OK | FLY_END (gate2); `dm_w->fly_flag = 0` on a hit (decomp pl_dmg.c:229) and on being thrown (pl_act.c:574); code_land | |
| 10 | "Time limit ... (Magneto's 600 frames by default), counted from takeoff" | OK | `stamp` sets +0x568 before `start` (flight.py:503-529); DURATION 600 | |
| 11 | "Air attacks don't pause it" | OK | The timer counts while +5 (routine_1) == 0 (code_land :554-561); air normals stay in PL_NORM | |
| 12 | (what does pause it) | MISSING | The timer holds while routine_1 != PL_NORM, i.e. while throwing (PL_CATCH) (decomp pl_work.h 005, HOW_THE_GAME_WORKS.md "routine_1") | optional: "Throws pause it" |
| 13 | "When it runs out ... drops straight into a fall, cutting off an air normal; a special, throw or hyper finishes first" | OK | at 0: GROUNDING action -> timer kept at 1, else FLY_END (flight.py:562-572) | |
| 14 | "Its times are at turbo speed, which runs about 75 frames a second; normal speed is a little slower" | UNVERIFIABLE / IMPRECISE | 75 comes from a play test (flight_time.py:13-17: "Magneto's 600 took 8 seconds"), not from code. The same docstring puts normal speed at about 60 a second (600 = ~10 s): 20% slower, not "a little". The frame counts are game frames at any speed; only the "~8 s" labels assume turbo | "The seconds in the menu are at turbo speed (about 75 frames a second); at normal speed (about 60) they last a quarter longer" |
| 15 | Rising/diving moves end flight (Guile's flash kick, Zangief's spinning piledriver); Ryu's fireball and hurricane kick keep flying | OK (examples partly UNVERIFIABLE) | code_land :573-588: action 0x15/0x1C/0x1D with +0x60 or +0x6C nonzero clears +0x201. Commit 071acca names the piledriver and uppercuts; Guile's flash kick from the air and Ryu's hurricane kick having no vertical speed are not checked in code | Play-test Guile if the example stays |
| 16 | "starting or ending flight interrupts an attack in progress. Ending flight drops the character straight into a fall" | OK | set_action(0x18) / FLY_END are called from the gate, which runs every frame with no attack check (see row 3) | |
| 17 | "The command doesn't also do a special that shares its motion (Ryu's hurricane kick) or a jumping HK" | OK | memset +0x364 (104 bytes) and clears +0x348/+0x34E (gate2 :330-340) | |
| 18 | Per-character menus: "four menus, and 'For everyone' sets one for all" | OK | patch_notes.py:199-200 (Takeoff, Takeoff length, Speed, Flight time); Roster.tsx:70-78 | |
| 19 | Takeoff: "Cancellable ... No cancel ... Instant" | OK | flight_takeoff.py:82-83 labels; 'hold' puts EARLY = END, 'instant' = zero record (flight.py:226-236) | |
| 20 | Takeoff length "10 to 36 frames: Iron Man 10, War Machine 13, Doom 14, Sentinel 16 (the default), Dhalsim and M. Bison 19, Magneto 24, Storm 36 ... same height either way" | OK | flight_takeoff.py:36-38 PRESETS (page has no Custom; the command line takes 4-48); k = 16/frames scaling keeps the height (flight.py:226-236) | |
| 21 | "Speed: 400 to 1000" | IMPRECISE | The page offers only 400, 500, 600, 700, 800, 1000, with no Custom (flight_speed.py:21-22, row_char_setting has no 'custom'); the command line takes 100-2000 | "Speed: 400, 500, 600, 700, 800 or 1000" |
| 22 | Flight time 480/600/900 presets, "Custom ... 1 to 32767" | OK | flight_time.py:33-35, 77-82 (`custom: [1, 32767]`); page labels are "480 (~6.4 s)", "600 (~8 s)", "900 (~12 s)" (names not shown) | |
| 23 | Flyers "start on their own flight, marked '(own)': takeoff (Sentinel's cancellable, the rest No cancel, at their own lengths), speed and time" | OK | OWN_TAKEOFF, OWN_TIME (flight.py:157-159); 'own' maps in flight_takeoff/speed/time row settings; "(own)" Roster.tsx:23 | |
| 24 | "Left that way, they keep their own flight and aren't changed at all" | OK | roster own {flyer: 0} + `isOwn` (patch_notes.py:198, model.ts:100-104) | |
| 25 | Changed flyers keep "their own takeoff and flight animations and their flight specials"; their rising/diving moves don't end flight | OK | step 1-3 docstring; NATIVE timer held at 0x7FFF (`hold`); code_land `tst r7` skips them (:576-577) | |
| 26 | (flyers' takeoff motion under Flight) | MISSING | Their takeoff rise becomes Sentinel's curve scaled to their length (takeoff_record), not their own (the flyers' own rise 12.857 / slow 0.268, per the side-session notes), so their height can differ from their own | optional |
| 27 | "Dhalsim and M. Bison are left out because their own moves use the game's flight flag" | OK | OWN_FLAG (flight.py:144); page reason patch_notes.py:197 | |
| 28 | "Mega Man and Roll can't start it during Beat Plane" | OK | gate: +0x201 nonzero and not MARK -> chain (flight.py:280-286); Beat Plane sets 1 (docstring :125) | |

Repeats within the card:
- **Confirmed:** "Quarter circle back + LK+HK starts flight, and the same command ends it." is in the summary and again, word for word, as the 2nd line of the details.
- 600 / Sentinel 800 is stated twice: the "Speed:" bullet in the details, then again in the per-character "Speed: 400 to 1000 (600 is every flyer's but Sentinel's, which is 800)".
- Sentinel's takeoff is described twice: in the "Takeoff:" bullet (16 frames, 9th frame cancel), then again in the per-character "Cancellable (Sentinel's: a button ends it from about halfway)" and "Sentinel 16 (the default)".
- Magneto's 600 is the default twice: "Time limit: ... (Magneto's 600 frames by default)" and "600 (Magneto, Dhalsim, M. Bison; the default)".
- "drops straight into a fall" is said twice: in "Time limit" ("the character drops straight into a fall") and in "Flight cancels attacks" ("Ending flight drops the character straight into a fall").
- The six flyers trading their flight is in the summary ("let the six who can trade theirs for it") and again in the last paragraph ("Change any of their settings and they fly with Flight instead"). "flyers keep their own flight animations" (In flight bullet) repeats "keeping their own takeoff and flight animations" (last paragraph).

#### Top problems
- **Air Dash (WRONG):** the card says "Everyone else's dash plays their jump animation, except Captain America's", but M. Bison also keeps his own group 26 (`KEEP_GROUP26 = {0x26, 0x0B}`, tools/magic_rom_gen.py:134), so his dash doesn't play his jump.
- **Flight (IMPRECISE):** "Speed: 400 to 1000" reads like a range. The page offers only 400/500/600/700/800/1000, with no Custom (tools/flight_speed.py:21-22).
- **Flight (IMPRECISE):** the takeoff is ended early by any new input in +0x34E (`pl_sw_now`), which includes the stick, not just "pressing a button".
- **Flight (UNVERIFIABLE/IMPRECISE):** "about 75 frames a second ... normal speed is a little slower" comes from a play test. The tool's own note says normal speed is about 60 a second (Magneto's 600 = ~8 s turbo, ~10 s normal), which is not "a little".
- **Air Dash (IMPRECISE):** Slow is "longer" only by its 4-frame start. Both styles move for 24 frames, and Slow covers less distance.
- **Magic ROM and Air Dash (MISSING):** neither card gives the air dash command (LP+HP in the air with a direction; the forward dashers can also double-tap forward). Magic ROM also leaves out that Colossus and Thanos's MP/MK go from 12 to 20, and that Akuma and Ken's are already 20.
- **Flight (MISSING):** the card doesn't say the flight command works on the ground. The gate has no state check at all, so play-test it in hitstun and throws.
- **Repeat:** Flight says "Quarter circle back + LK+HK starts flight, and the same command ends it." in both the summary and the details. Other repeats are listed per card.

### check_moves

### Fact-check: Universal Cancel, Parry, Infinite Air Moves, Short Jump, True Reversals

Repo: `` (read only). Decomp = `.../scratchpad/decomp/full`.
Action numbers are from decomp `include/pl_def.h:69-102` (0 stand, 1 walk, 2 jump takeoff, 3 jump air, 4 land,
5/6 crouch, 7 stand up, 8/9 turn, 0x0A/0x0B dash, 0x0D/0x0E super jump, 0x0F air recover, 0x10 fall,
0x11 get up, 0x12/0x13 guard, 0x14 normal, 0x15 special, 0x18 fly, 0x19 wall jump, 0x1A air dash,
0x1C change, 0x1D super, 0x1E throw, 0x22 N_CMD_ATCK "the down-forward attack").

#### Universal Cancel (universal_cancel)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Press LP+HK" | OK | `BUTTONS = 0x0220` (LP 0x0200 + HK 0x0020), universal_cancel.py:183, check at :224-230 | |
| 2 | "during any normal, special or hyper move" | IMPRECISE | Only actions 0x14, 0x15, 0x1D are accepted (universal_cancel.py:186, :239-247). Every character's down-forward attack (df+HP or df+HK, `cmd_atck_sw_tbl`, decomp src/chrdef.c:216; started by `pl_cmd_atck_ck`, src/pl_act.c:228-246) runs as action 0x22 `N_CMD_ATCK`, so it is a normal that **can't** be cancelled. | "during a normal (except the down-forward attack), special or hyper move" – or add 0x22 to the check if it should be cancellable. |
| 3 | "for half a bar of meter" | OK | `HALF = 72`, 144 fill per bar (:49-51, :185, :258-269), borrows a level when the fill is short | |
| 4 | "It works during a hyper combo's super flash too" | OK | step 7/8, `code_inflash` / `code_entry` (:97-153, :419-607) | |
| 5 | "flashes with the hyper combo burst" | OK | `FLASH = 0x8C0FFADC`, 100 units above the feet (:72-77, :294-316) | |
| 6 | "On the ground ... straight back to standing" | OK | `set_action(0)` after zeroing velocity (:630-642) | Optional: it also turns to face the opponent (`FACE` 0x8C05218A, :631-633) – worth saying for cross-ups. |
| 7 | "dashes forward if forward or down-forward is held" | IMPRECISE | Tests only the forward bit 0x0800 of facing-relative held (+0x34A) (:625-629), so up-forward also dashes | "if forward (or any forward diagonal) is held" |
| 8 | "In the air they go to super jump mode, with their air attacks available again" | IMPRECISE | Sets +0x1FC = 2 and +0x1D6 = 17 (air normals), then 0x8C05176E (:643-658). The air-special count +0x1D4 (`jump_com_cnt`, decomp include/pl_work.h:179) is not reset, so "air attacks" is true of air normals only | "with their air normals available again" |
| 9 | "flying ... stay in flight" | OK | +0x201 checked, end-of-air-move routine goes to N_FLY when `fly_flag` is set (:644-647; decomp src/pl_act.c:91-101 `pl_jump_ret2`) | |
| 10 | "go down together (a frame apart at most)" | OK | one new this frame (+0x34E) and neither held two frames ago (+0x344) (:231-238) | |
| 11 | "with the other two attack buttons let go" | OK | `ATTACKS = 0x0360` mask must equal 0x0220 (:227-230) | |
| 12 | "Throws and dashes can't be cancelled" | OK | 0x1E / 0x0A / 0x0B / 0x1A not in the list (:239-247) | Also hit, block, jump, air dash – fine as is. |
| 13 | "with less than half a bar it does nothing" | OK | `bt exit` when level 0 and fill < 72 (:259-263) | |
| 14 | "No move uses LP+HK, so nothing else changes" | UNVERIFIABLE | Only asserted in the docstring (:26-27, "No move's command record or button check uses LP+HK"); no scan in the tool | Keep; would need a scan of every PLxx command table to confirm. |
| 15 | Flash: "flash and freeze play out in full, then the hyper is cancelled before any of it comes out" | OK | PENDING noted in the flash, consumed on the first frame after the freeze, before the action tick (:128-149, :454-462) | |
| 16 | "a Delayed Hyper Combo partner's flash too" | OK | type-1 darkening hooked (`DARK1_STATE1`, :110-115, :206-208, :719-720) | |
| 17 | "for half a bar on top of the hyper's own" | OK | :19-20, :152 ("The hyper's bar(s) stay spent") | |
| 18 | "the opponent stays frozen a moment longer, as after any super flash" | OK (vague) | the darkening gives the other side 10 frames of hitstop when the freeze ends (:105-108) | Could say "about 10 frames". |
| 19 | "Pressing it after the hyper's command but before its flash does nothing" | OK | entry: hyper with no FLASHED -> nothing (:144, :463-470) | |
| 20 | "Not during Team Hyper Combos" | IMPRECISE | Only the **flash** of a team hyper is excluded (types 4, 5, :125-126, :524-526). `inflash` still sets FLASHED for team hypers (:131-132), so after the flash the point's team hyper (action 0x1D) can be cancelled with the usual LP+HK (:143). The sentence reads as "team hypers can't be cancelled at all". | "Not in a Team Hyper Combo's flash" (or state that after the flash it can be cancelled, if intended). |
| 21 | "in the flash only LP+HK works (LP+HP is the hyper buttons)" | OK | `inflash` checks `BUTTONS` only (:550-560) | |
| 22 | Option label "LP+HP too" | OK | `row_options()` (:698-702) | |
| 23 | "LP+HP is checked a frame after you press it: if the punches start a hyper, you get the hyper and no cancel" | OK | step 6, `code_pp` (:78-96, :341-405): before normal/special, now hyper -> back | |
| 24 | "cancelled one frame after the press (LP+HK still cancels on the frame you press it)" | OK | pp reads +0x342 (last frame); otherwise falls to `lphk` (:355-388) | |
| 25 | "If the punches start a normal or a special on that frame (Zangief's lariat...), that gets cancelled; if they start a dash, there's no cancel" | OK | before 0x14/0x15 and now 0x14/0x15 -> cancel; now 0x0A -> back (:371-388) | |
| 26 | "A hyper can still be cancelled with LP+HP" | OK | before 0x1D, now 0x14/0x15/0x1D -> cancel (:389-392) | |
| 27 | (LP+HP input rules) | MISSING | LP+HP also needs no kick held and both punches within a frame (+0x342/+0x344/+0x346, :355-370) – the card states the mash rules for LP+HK only | Add "same rules: together, kicks let go". |
| 28 | "Pick which characters get it ... (all of them by default)" | OK | roster default = every id (tools/patch_notes.py:123, :166-177, :207); option byte `OPT_PP` is one global byte (:168) | |

Repeats within the card:
- "It works during a hyper combo's super flash too" (summary) and "It also works in a hyper combo's super flash" (details, paragraph 3).
- Half a bar is stated three times (summary; "with less than half a bar it does nothing"; "half a bar on top of the hyper's own").
- The landing state is said twice: paragraph 1 (stand / dash forward / super jump mode) and again in the flash paragraph "(dashing with forward held; in the air, super jump mode)".

#### Parry (beta) (parry)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "(beta, still being tested)" | UNVERIFIABLE | Nothing in the code or the patch comments says beta (grep: only commit titles 734c1ae / 6f4695e and .claude/backup/RELEASE_NOTES.md:62). Status label, not a code fact | Owner's call. |
| 2 | "Tap forward (or down, for lows)" | OK | forward = 0x0800, down = 0x1000 new presses (+0x34E, facing-relative) start the timers (parry.py:28-30, :230-245) | |
| 3 | "no damage, no chip" | OK | health +0x420 saved and restored around the block result (:46-48, :435-444) | |
| 4 | "the attacker stays frozen a little longer than you" | MISSING (number) | `STALL = 8` frames of extra hitstop for the attacker (:114, :516-519); the defender is also freed on the last frozen frame (hitstop==1 -> 0, :64-67, :246-255) | Say "8 frames longer". |
| 5 | "long enough to punish a light attack" | UNVERIFIABLE | Depends on each light attack's recovery; the code only gives the 8 frames | |
| 6 | "your character flashes and holds the guard pose through the freeze, with a parry sound" | IMPRECISE | flash 0x8C0FFADC at the feet and sound 66 (:516-527) are right, but Ryu shows his raised-arm special animation instead of the guard pose on the ground (`POSES = {0x00: 17}`, :59-63, :120, `code_pose` :298-342) | Add "(Ryu raises his arm instead)". Side note: the docstring and HEADER say animation 18, the table says 17 (:59, :120, :544) – comments only. |
| 7 | "when it ends you're free ... Buttons you press during the freeze come out on your first free frame" | OK | +0x352 cleared at the parry, then ORed into +0x348/+0x34E on the last frozen frame and the move checks run (:54-57, :64-72, :462-502). Attack buttons only (`BUTTONS = 0x0360`) | Optional: "attack buttons". |
| 8 | "Forward parries mids and overheads, down parries mids and lows" | OK | forward on the ground: anything but a low (height 4); down: ground only, not an overhead (height 2) (:41-44, :414-430) | |
| 9 | "in the air forward parries anything" | OK | `tst r7,r7; bt yes` (:417-418) | |
| 10 | (down in the air) | MISSING | "down is for the ground" (:426-427): tapping down in the air does nothing | Add "down doesn't parry in the air". |
| 11 | "The tap counts for 10 frames" | OK | timer starts at 33, live while > 23 (`TOTAL`, `LOCK`, :105-106, :408, :414-425) = 10 frames | |
| 12 | "Every hit of a multi-hit move needs its own tap" | OK | a parry clears both timers (:432-434), so a new tap is needed and counts at once | |
| 13 | "locks that direction out for 23 frames" | IMPRECISE | Timer values 23..1 are the lockout, but a press is only seen when the timer reads 0 at the start of the tick (:236-243): the frame that counts 1 -> 0 also ignores presses. A missed tap's direction can tap again 34 frames after the first press (10 live + 24 locked). Re-tapping inside the 10 live frames doesn't restart it either. | "for about 24 frames after the 10" or "a new tap counts 34 frames after a missed one". Minor. |
| 14 | "You can parry while standing, walking, jumping, crouching or in blockstun" | OK | `FREE` = actions 0-6, 0x0D, 0x0E, 0x12, 0x13 (:107-108, :373-384) and +0x05 == 0 (:355-357) | |
| 15 | "but not in hitstun or during your own attacks and dashes" | MISSING | Also not while **flying** (0x18 – everyone with the Flight feature, plus Storm, Magneto, etc.), turning round (0x08/0x09, e.g. on a cross-up), standing up from a crouch (0x07), falling (0x10), wall jumping (0x19), air dashing (0x1A), after an air recovery (0x0F), or getting up (0x11) | Add "or flying, turning round or getting up". Flying is the one players will hit. |
| 16 | "Holding back still blocks as usual" | OK | back (+0x34A & 0x0400) held -> game's own guard (:358-362) | |
| 17 | "unblockable hits can't be parried" | OK | hit record byte 2 & 8 (:395-399) | |
| 18 | "Pick which characters get it ... (all of them by default)" | OK | patch_notes.py:123, :207 (`parry.chars`, :579-580) | |

Repeats within the card:
- The Description's second paragraph ("Tap forward (or down, for lows) ... no damage, no chip, and the attacker stays frozen a little longer than you") is restated almost word for word in the Details' first paragraph ("Tap forward ... or tap down. You take no damage and no chip ... the attacker stays frozen a little longer").
- "beta" appears in the title and again in "(beta, still being tested)".
- "Forward parries mids and overheads, down parries mids and lows" restates the summary's "(or down, for lows)".

#### Infinite Air Moves (infinite_air)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "as many air attacks as they like in any jump" | IMPRECISE | The allotment +0x1D6 is refilled to 0xFF on every action change (infinite_air.py:18-22, `code()` :49-58), but the game's other gate on air normals in a normal jump is untouched: `jump_atck_ck` refuses an air normal once an air special was done (`jump_com_cnt` +0x1D4) or after air-blocking (`air_guard_cnt` +0x210, "no jump attack after one until landing") (decomp src/pl_act.c:791-797, include/pl_work.h:179, :230; used by `pl_nml_atck_ck` src/pl_act.c:188) | "as many air normals as they like, until they do an air special or block in the air" |
| 2 | "Normally a normal jump allows only a limited set of air attacks" | OK | 0x11 at the jump's start, one per button group (punches low nibble, kicks high) (:9-14; extra_jump.py:15-16) | Could say "one punch and one kick chain". |
| 3 | "only an air recovery or unflying (the 'unfly' bug) lifts that limit" | WRONG | The game's own air jump (double jump: Strider, Cyclops, Cap, Marrow, Roll, B.B. Hood, Cammy, Psylocke, Chun-Li) also sets +0x1D6 = 0x11, fresh air normals (tools/extra_jump.py:26-37). The unfly/air-recovery value 0xFF is 15 of each, a raised limit, not none (infinite_air.py:14-16) | "only a double jump, an air recovery or unflying (the 'unfly' bug) refills or raises it" |
| 4 | "refills every time the character does anything" | IMPRECISE | Refill is in `set_act_raw` 0x8C0530D8, i.e. on every action change (:18-22, hook :24-33) | "every time the character's action changes (any attack, jump or landing)" |
| 5 | "Air specials keep their usual limit" | OK | +0x1D4 not touched (:13) | |
| 6 | "Super jumps already had no limit and are unchanged" | OK | "Super jumps ignore it" (:14); decomp `jump_atck_ck` returns 1 for `sjump_flag`/`fly_flag` (src/pl_act.c:793) | |
| 7 | "Pick which characters ... (all of them by default)" | OK | patch_notes.py:123, :207; `infinite_air.chars` (:47-48, :104-105) | |

Repeats within the card:
- Summary "as many air attacks as they like in any jump" and details "so it never runs out: normal jumps, after an air recovery, after unflying, everywhere" say the same thing.

#### Short Jump (short_jump)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "about half as high" | OK | rise speed x `SCALE = 0.7`, gravity unchanged -> 0.49 of the height (short_jump.py:43-46, :80, :148-150) | |
| 2 | "lands sooner" | OK | air time x 0.7 (:45-46) | Could say "about 30% sooner". |
| 3 | "before your character leaves the ground (4 frames after the jump starts; 5 for Zangief)" | UNVERIFIABLE | The code doesn't count frames: it checks up (+0x340 & 0x2000) on the takeoff frame, which is whenever the jump animation reaches its first airborne frame (:47-52, :141-146). 4/5 is stated in the docstring (:33-34; also extra_jump.py:13 "4-frame pre-jump") but not computed by any tool | Fine to keep; confirming needs a pass over each PLxx jump animation (group 1, byte 1 & 0x0F). |
| 4 | "or within 3 frames after" | OK | `WINDOW = 3`; `air` runs from the frame after takeoff, cmp/hi frames-since-takeoff > 3 (:59-68, :81, :184-189) | |
| 5 | "Holding up jumps as usual" | OK | (:53-58) | |
| 6 | "Up-forward and up-back work the same way, and the short jump covers less distance" | OK | only bit 0x2000 is tested; horizontal speed unchanged, air time 0.7 -> about 70% of the distance (:46) | Could say "about 30% less distance". |
| 7 | "works wherever a normal jump does, including jump cancels" | IMPRECISE / MISSING | Only the first jump from the ground (action 2 takeoff) is shortened; a double jump in the air (the game's own or Extra Jump's) is not (:21-22; extra_jump.py:26-37: the air jump doesn't change action). CPU jumps go through it too (:75-77) | Add "not double jumps". |
| 8 | "Super jumps are unchanged" | OK | +0x1FC != 0 left alone (:50-52, :124-127) | |
| 9 | "Every character can have it; pick the ones you want" | IMPRECISE | Page roster default is every character (patch_notes.py:206, `roster(... )` default = keys(ids) :177), same as the other picker cards, which say "(all of them by default)" | Use the same sentence as the other cards: "Pick which characters get it in the expanded row (all of them by default)." |

Repeats within the card:
- None of note (summary "goes about half as high ... lands sooner" vs details "covers less distance" are complementary).

#### True Reversals (true_reversal)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "A special move or hyper combo done while getting up comes out on the first frame the character can act" | OK | wrapper reruns `pl_wait_com_ck` 0x8C053CF4 on the frame the get-up ends (true_reversal.py:21-37, :115-138) | |
| 2 | "In the original game a special or hyper can't be done while the character gets up" | OK | `sp_ng_act_tbl[17]` = 1 (decomp src/pl_com.c:1010-1013), used at :1036, :1054, :1081 | |
| 3 | "a button pressed then is lost, so it had to be pressed on exactly the first free frame" | OK | the command reader fires on the button's change that frame only (true_reversal.py:15-20) | |
| 4 | "the last frames of the get-up, or of the roll of a quick recovery" | OK | rise and roll entries of the step table 0x8C14E6D4 wrapped (:21-24, :64-66, :166-169) | |
| 5 | "(the button counts for 10 frames)" | OK | `WINDOW = 10`, timer reset on each new change, buffer emptied when it reaches 0 (:66, :94-110) | |
| 6 | "press the button" | MISSING | The buffer takes any change of an attack button ((+0x34A ^ +0x34C) & 0x0360, :88-93), so letting go of a held button (negative edge) is buffered too, as the game's own command reader allows | Optional: "press (or let go of) the button". |
| 7 | "Only the attack buttons are buffered, not the assist buttons or Start" | OK | `BUTTONS = 0x0360` (:67, :92) | |
| 8 | (normals) | MISSING (minor) | Normal attacks and throws are not buffered: only commands waiting for a button come out; +0x348 is not touched (:38-39) | Optional: "Normal attacks aren't buffered." |

Repeats within the card:
- Summary "comes out on the first frame the character can act" and details "the move starts as the get-up ends" say the same thing.

#### Top problems
- **Infinite Air Moves, "only an air recovery or unflying lifts that limit": WRONG.** The game's own double jump also refills air normals (+0x1D6 = 0x11, tools/extra_jump.py:26-37), and unfly's 0xFF is 15 of each, not unlimited.
- **Infinite Air Moves, "as many air attacks as they like in any jump": overstated.** In a normal jump, air normals are still refused after an air special or an air block until landing (`jump_atck_ck`, decomp src/pl_act.c:791-797). The feature doesn't touch +0x1D4 or +0x210.
- **Universal Cancel, "any normal": not quite.** The down-forward attack (action 0x22 `N_CMD_ATCK`, df+HP or df+HK, one per character) isn't in the cancellable list (0x14/0x15/0x1D, universal_cancel.py:239-247).
- **Universal Cancel, "Not during Team Hyper Combos": misleading.** Only the flash is excluded. After the flash the point's team hyper can be cancelled (FLASHED is set for team hypers, :131-132, :143).
- **Parry, list of states it works in: incomplete.** It can't be done while flying (0x18), turning round (0x08/0x09), standing up from a crouch, falling, wall jumping, air dashing or after an air recovery (`FREE`, parry.py:107-108). Flying matters most because of the Flight feature.
- **Parry: smaller gaps.** The "23-frame" lockout works out to 24 frames in practice (a new tap counts 34 frames after a missed one). Down does nothing in the air. Ryu shows a raised-arm pose instead of the guard pose. The extra freeze is 8 frames, which the card doesn't give.
- **Short Jump: double jumps aren't covered.** "Works wherever a normal jump does" doesn't apply to double jumps, which are never shortened. Its picker sentence also differs from the other cards (all characters are on by default).

### check_cc

### Fact check: Custom Combo and MvC2 TAC (sheet 'Marvelous Mayhem')

Repo checked: ``, branch `move-viewer-hit-data` at 7704976 (the card text in the dump matches `web/src/data/notes.json`). Tool paths below are relative to the repo.

#### Custom Combo (custom_combo)

| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Half circle back + LP+HP spends one bar" | OK | `custom_combo.py` REC_BYTES:219 (forward, down-forward, down, down-back, back, then 0x0300 all pressed). It needs a bar (`code_start`, LEVEL test :503-509), and `code_go` calls pl_hyper_flash with r6=1 (:549-552). Decomp pl_sub.c:1241 `pl_gauge_sub(pl_w, no)`. | — |
| 2 | "starts like a hyper combo: the screen freezes and darkens and the portrait and flash play" | OK | `code_go` → 0x8C050962 = pl_hyper_flash (symbols_dc.txt:10909). In pl_sub.c:1234-1257 it calls hyper_stop_set, hyper_flash_set, pl_voice_req and pl_pic_set (the portrait). | — |
| 3 | "the character can act the moment the flash ends" | OK | `speed_up.py`:61-73 (freeze count HOLD; "when the darkening ends the freeze the character acts at once"). `custom_combo.py` docstring step 3. | — |
| 4 | "for 10 seconds (600 frames)" | IMPRECISE | DURATION = 600 (`custom_combo.py`:210). The project's own convention is 75 frames a second at turbo speed (`flight_time.py`:15-18; `custom_combo_shadows.py`:20-21), so this is 8 s at turbo and 10 s only at normal speed. The timer also pauses in super freezes but runs during hitstop (docstring step 1/4). | "for 600 frames (about 8 seconds at turbo speed, 10 at normal speed)". Same fix in the summary. |
| 5 | "the character glows" | OK | `code_go` glow object 0x8C0F047C, GLOW_COLOR 0 (:565-568). | — |
| 6 | "blue shadows follow them ... two, 8 and 16 frames behind, unless you change them" | OK | SHADOWS, DELAY = 2, 8 (`custom_combo.py`:235). SHADOW_RGB (0.3, 0.5, 1.0) in `custom_combo_draw.py`:78. Shadow k is k*DELAY frames behind (`custom_combo_hits.py` capture :203-237). | — |
| 7 | "Every hit or block ... lands again as each shadow catches up ... with two shadows one hit becomes three" | OK | `custom_combo_hits.py` code_capture queues one replay per shadow for the character's own body hits (victim +0x1B8 == attacker, :177-180). | — |
| 8 | "first shadow's do half ..., the second's a quarter, and a third shadow's 1 point each (rounded down, but always at least 1...)" | OK | `code_scale` :529-553: SHIFTS (1, 2), ONE_FROM = 3. A result of 0 becomes 1. A hit that does 0 damage stays 0. The damage is scaled before dm_red_set (`code_damage`, literal 0x8C056540), so red life, life and KO all use it. | — (optional: "a hit that does no damage still does none") |
| 9 | "blocked hits' chip damage too" | OK | `code_chip` :578-592 scales dm_calc's result inside guard_ef_set (literal 0x8C0577D0). The game then divides by 8 with a minimum of 1 (docstring step 4). So shadow chip = (scaled)/8, at least 1. | — |
| 10 | "Otherwise they push back and count toward the combo and the infinite limit like any hit" | OK | The replay goes through the game's contact routine 0x8C055EDC (`code_fire`). Docstring "Rules at the due frame" covers pushback, combo counter and the anti-infinite counter. | — |
| 11 | (missing) shadow hits also build meter for both sides; they don't freeze the character or open the cancel window; they are dropped if the opponent is KO'd, thrown, invulnerable or can't be hit in that state (e.g. knocked down) when they come due | MISSING | `custom_combo_hits.py` docstring :73-74, :93-106; `code_check` :355-451; `code_fire` restores the attacker's hitstop (:505-508). | Add one short sentence, e.g. "They build meter as usual, don't freeze the character, and miss if the opponent can't be hit by then (knocked down, invulnerable)." |
| 12 | "Projectiles too: ... each shadow throws its own ... from where that shadow is ... with that shadow's lower damage" | OK | `shadow_projectiles.py` docstring steps 1-3 (record, fire with the history's render fields, MARK byte +0x117). The `capture` proj path sets custom_combo_hits.shadow = k (`custom_combo_hits.py`:247-264). | — |
| 13 | (missing) objects a projectile spawns mid-flight do full damage | MISSING (minor) | `shadow_projectiles.py`:58 "An object a projectile makes later in its flight isn't marked (full damage)". Side-session notes, Known limits. | Optional: "(pieces a projectile spawns later in its flight hit for full damage)". |
| 14 | "Captain America's and Ruby Heart's are the exception" | OK | `shadow_projectiles.py`:64-65. features.txt:659, :667 have no shadow_projectiles patch for them. Cammy and Colossus have none either (features.txt:681, :695), but they have no projectiles, so leaving them out is correct. 52 files in patches/shadow_projectiles/ = 56 - 4. | — |
| 15 | "Assists still hit once, as usual" | OK | Replays are queued only when the attacker's own Custom Combo slot is on (`code_capture` :187-191), and an assist partner normally isn't in Custom Combo. | — |
| 16 | "any normal or special that hits or is blocked can be cancelled into another normal or special, just by attacking or doing a special's command" | IMPRECISE | The window is WINDOW = 30 frames from the start of the hit's hitstop (`custom_combo.py`:211, step 4). The card never says it is limited. A cancel can also go into a hyper (step 6: "start a special or hyper"), which then ends Custom Combo. An air cancel gives the air normals back (AIR_ALLOT 17, `code_cancel` :727-729). | Add "within 30 frames of the hit". Optional: "(air cancels give back the air normals)". |
| 17 | "The usual chain rules come first ... (jab, then jab again gives the medium), and only other buttons cancel" | OK | `code_chain` :587-653 (chain table +0x3F4, contact, air check). Docstring step 5. | — |
| 18 | "Starting a hyper combo ends Custom Combo at once, shadows and all" | OK | `code_refresh` :357-365 (action 0x1D with +0x327 → off). Pending shadow hits are dropped (ENDS_WITH_COMBO, `custom_combo_hits.py`:134, :364-369), and so are shadow projectiles (`shadow_projectiles.py`:37-39). The drawing stops at time left 0. | — |
| 19 | "A cancel never becomes a dash: pressing both punches together gives the heavy punch instead, and a double tap made during the move is forgotten." | OUTDATED / IMPRECISE | This is only the default. Each character has a 4th menu, "Dash out of a cancel" (`custom_combo_shadows.py`:48, :111-112; `custom_combo.py` DASH, `code_cancel` :664-669). With it set, LP+HP or a double tap dashes out of the move. The page shows this menu (`patch_notes.py`:204 uses all of row_char_settings). | "Unless 'Dash out' is picked for the character, a cancel never becomes a dash: ..." |
| 20 | "A string is the normals between two cancels (chains stay in one string; specials don't count)" | IMPRECISE | A string ends on ANY frame the character isn't in a normal: a cancel, a special, back to neutral after the normal recovers, being hit (`code_refresh` :371-375 calls string_end whenever the action != 0x14; docstring step 8). So linked normals with no cancel are separate strings, and jab (recover), jab (recover) is a repeat. | "A string is a run of normals with no break: chains stay in one string; a cancel, a special or the normal ending breaks it." |
| 21 | "When a string that hits is the same as the one before it ..." | OK | Checksum of the normals' animations (`code_normal` :753-792), compared with the previous string's (`code_string_end` :869-871). The previous string must also have hit, because a string with no hits clears it (:933-936). | — |
| 22 | (missing) the repeat must come within 120 frames | MISSING | REPEAT_GAP = 120 (`custom_combo.py`:246, check at :872-877): if more than 120 frames pass between the previous string's end and this one's end, the count starts again. | "... the same as the one before it, ending within 120 frames of it ..." |
| 23 | "counts double when it ends, and doubles again with each repeat in a row: 2 times, then 4, 8, 16, 32, until you do a different string" | IMPRECISE | Extra = (2^r - 1) x the loss, r capped at REPEAT_MAX = 8, so it stops at 256 times (:247, :878-884, :913-916). The count also starts over after a string that misses or after the 120-frame gap (:877, :933-936), not only after a different string. | "... 2 times, then 4, 8, 16 and so on (up to 256), until a different string, a string that misses, or a pause of more than 120 frames." |
| 24 | "what it took from the opponent's dizzy meter (shadows' hits included)" | OK | Meter +0x1E1 is saved at the string's first own hit, before that hit's stun is taken (`code_tally` :833-835; tally runs in dm_red_set, pl_dmg.c:321, before the stun at :359-366). At the end the code takes saved minus now. Known limit: shadow hits left over from the previous string landing meanwhile count too. | — |
| 25 | "This never dizzies by itself; it leaves the opponent one hit from dizzy at most." | OK | Result floored at 1 (:917-920). Skipped when the meter is ≤ 1 or the opponent is dizzy-proof (+0x1DF/+0x1E0, :892-905). Game rule pl_dmg.c:362-365: at 1, any hit with stun subtracts to 0 and dizzies (line 233). | — |
| 26 | "Varied strings like LP, MP, then LK, MP, then LK, MK cost nothing extra" | IMPRECISE | The logic is right (each string is compared only with the one just before it). But MvC2 has no MP/MK buttons: a medium comes from pressing a light again (the card itself says "jab, then jab again gives the medium"). "LP, MP" reads as two different buttons. The same goes for the earlier "jab, medium punch". | Use move names ("light punch, medium punch; light kick, medium punch; ...") or say "LP, LP (the medium)". |
| 27 | "Only the character's own normals make a string." | OK | `code_normal` runs only from nml_atck_set (literal 0x8C051A8C). `code_tally` skips shadow hits (custom_combo_hits.shadow), projectiles and other objects (+0x1B4 != +0x1B8) and non-normals (:800-816). | — |
| 28 | "It can be started from standing, walking, crouching, jumping, dashing, super jumping or flying, but not while being hit or blocking." | IMPRECISE / MISSING | ALLOWED = [0,1,2,3,4,5,6,0x0A,0x0D,0x0E,0x14,0x18,0x1A] (`custom_combo.py`:216; names in decomp include/pl_def.h:69-99). This also allows **during a normal attack** (0x14 N_NML_ATCK) and **an air dash** (0x1A), and landing (4). "Dashing" is forward dash only: back dash (0x0B) is not allowed. Also not allowed: during a special, a throw, a hyper, turning round, or standing up from a crouch (7). | "... standing, walking, crouching, jumping, forward dashing, super jumping, flying or air dashing, and out of a normal attack; not during a special, a throw, a back dash, or while being hit or blocking." |
| 29 | "Zangief, Doom and M. Bison start it with back, down, down-back + LP+HP instead" | OK | REC_ALT :221. ALT_IDS asserted [0x01, 0x0F, 0x26] (:268-269) = zangief, doom, m_bison (char_table.slug). | — |
| 30 | "Doom's and Bison's hyper combos are half circle back + LP+HP, and Zangief's 360 hyper passes through it" | OK | `hcb_punches()` :253-265 finds Doom and Bison. ALSO_ALT = (0x01,) Zangief (:215). | — |
| 31 | "Each has three menus" | OUTDATED | There are four: Shadows, Frames between shadows, Automatic cancelling, Dash out of a cancel (`custom_combo_shadows.py`:103-112). | "Each has four menus: ..., and whether a cancel can dash ('Dash out')." |
| 32 | "how many shadows (none to 3)" | OK | SHADOW_PRESETS None, 1, 2, 3 (`custom_combo_shadows.py`:43); MAX_SHADOWS 3. | — |
| 33 | "how many frames apart they are (4 to 16; 1 to 30 with the build command)" | WRONG / OUTDATED | Menu presets are 4, 6, 8, 10, 12, 16, 20, 24, 32 (`custom_combo_shadows.py`:44-46). The build command takes 1 to 32 (KINDS delay lo=1, hi=MAX_DELAY=32, :39; `custom_combo.py`:235). features.txt:644 ("1-32") is right. "1-30" is the old text kept in `custom_combo.py` write_features `old=` (:990). | "(4 to 32; any number from 1 to 32 with the build command)". |
| 34 | "\"No auto cancel\" keeps only the shadows and the glow for that character, with the game's own chains and cancels" | IMPRECISE | With auto cancel off, only the cancel window stays shut (`code_refresh` :425-429). Shadow damage scaling and the repeat-dizzy cost still apply: string_end still runs on every frame that isn't a normal. | "... keeps the shadows, the glow and the dizzy cost of repeats, with the game's own chains and cancels." |
| 35 | "The \"For everyone\" menus set one for all" | OK | `web/src/components/Roster.tsx`:70. `custom_combo_shadows.py` KINDS 'shadows'/'delay'/'cancel'/'dash' apply to every character, under any per-character setting (:84). | — |
| 36 | (missing) being tagged out for more than 180 frames ends it | MISSING (minor) | GAP = 180 (`custom_combo.py`:212, step 2). | Optional: "Tagging out ends it." |
| 37 | Projectile specials open the cancel window when the projectile hits | UNVERIFIABLE | The window opens on the *character's* own hitstop (+0x1A0, `code_refresh` :406-432). A projectile hit puts hitstop on the projectile object, not obviously on its owner (`custom_combo_hits.py`:40-41 "hitstop on both" = victim and attacker object). It needs a live test (fireball hits from full screen, then press a button). | If confirmed, "a special that hits" should say "with the character's own attack". |

##### Repeats within the card
- The summary's "Half circle back + LP+HP spends one bar" is repeated word for word as the first sentence of the details.
- "for 10 seconds" is in both the summary and details ("10 seconds (600 frames)").
- The summary's "any normal or special that connects can be cancelled into another" is restated in details paragraph 4 ("any normal or special that hits or is blocked can be cancelled into another normal or special").
- The summary's "shadows follow the character and repeat their hits and projectiles" overlaps details paragraphs 1-3. That is expected for a summary, but noted.
- "two, 8 and 16 frames behind, unless you change them" (para 1) and the menus paragraph both describe the shadow count and spacing defaults and ranges.

##### Outside the card (same feature)
- `tools/README.md`:35 says the shadows are "as many and as far apart as `custom_combo.config` says". That piece doesn't exist: it is `custom_combo.shadows` (custom_combo_shadows feature).
- The `custom_combo_shadows.py` `edits()` docstring (:61-62) lists keys without `_dash` (minor; code handles it).

#### MvC2 TAC (tac)

| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "with the usual tag buttons (LP+LK for the first partner, HP+HK for the second)" | OK | LP_LK, HP_HK = 0x0240, 0x0120 (`tac.py`:119). Partner 1/2 at :331-349. | — |
| 2 | "for 1 bar of meter" | OK | The level byte must be ≥ 1 and loses 1 (`code_tick` :403-411). | — |
| 3 | "It works in the air only, whenever the opponent is in hitstun" | OK | +0x1F9 == 2 required (:292-295). The opponent's +5 == 3 (:279-283). | — |
| 4 | "during a jump or super jump, an air normal or special, a flight or an air dash" | OK (illustrative) | Any airborne action except a tag (0x1C) or a hyper (0x1D with the hyper mark) (:296-304). The point must not be hit or thrown itself (+5 == 0, :276-278). | — |
| 5 | "On the ground the tag buttons do what they always do" | OK | Not airborne → `orig`, the game's own tick and tag check (:294-295). | — |
| 6 | "Both buttons pressed during the hit's freeze count too" | OK | Both held (+0x340) and one new now (+0x348) or in the hitstop just over (+0x352) (:323-345). | — |
| 7 | "The move is cut short and the point character calls their partner straight away and leaves" | OK | Action set to 0x1C, state 0 (:436-447). `code_keep` zeroes the 16-frame call wait (+0x1C) (:494-496). | — |
| 8 | "A tag from the air, even from a super jump, stays at that height" | OK | `code_keep` restores y and +0x1F9 = 2 for air tags (:497-505). | — |
| 9 | "a quarter faster across the screen" | OK | TAG_BOOST 0.25 x its x speed added per frame while the partner is airborne in its tag attack (:118, :184-191). | — |
| 10 | "as much higher than usual as the opponent is above the floor" | OK | `code_place` adds opponent y - floor when > 0 (:529-542). | — |
| 11 | "The tag attack plays out in full, and the partner recovers the moment they land" | OK | Recovery mark 1 → 2 in air → standing neutral on the first grounded frame (:168-213). | — |
| 12 | "Each character can be brought in by a TAC once per combo, and never back into the character who started the combo" | IMPRECISE | The side's mask gets both the partner's bit and the bit of whoever tagged out, at every TAC (:412-422). So no one who has been on point in the combo can be TAC'd in, which means at most 2 TACs a combo. "never back into the character" is awkward wording. The mask clears when the opponent leaves hitstun (:250-261). | "Each character can be on point only once per combo: no TAC brings back someone already used in it, the starter included (so at most two TACs a combo)." |
| 13 | "Not during a flying screen" | OK | The opponent's +0x234 (last hit sends into a flying screen) must be 0 (:284-287). | — |
| 14 | "not during a hyper combo, so mashing one out never tags by accident" | OK | Action 0x1D with slot +3 (hyper mark) refused (:219-247, :299-304). Specials using 0x1D (Cammy's Cannon Drill, Ken's roll) can be TAC'd after their first frame (docstring :48-50). | — |
| 15 | "the partner has to be alive and not on screen as an assist" | OK | +0x2A0 == 0 (free), +0x420 != 0 (alive), and not in action 0x1C (:363-375). | — |
| 16 | (missing) if the pressed partner can't come in (assisting, KO'd), the other partner comes instead; but if the pressed one was already used in this combo, nothing happens | MISSING | `try`/`next` loop tries the other partner (:358-401). An already-used partner → `orig`, the other isn't tried (:389-393). | Optional: "If that partner can't come in, the other one does, as with a normal tag." |
| 17 | "For people only, not the computer" | OK | +0x525 == 0 required (:268-271). | — |
| 18 | "It works for every character" | OK | No per-character table. One feature, `tac: tac` (features.txt:573). | — |

##### Repeats within the card
- The summary's "in the middle of an air combo" and the details' "It works in the air only, whenever the opponent is in hitstun" describe the same condition. That's acceptable, since the details refine it.
- Otherwise no repeats: the buttons and bar cost appear only in the summary.

##### Outside the card (same feature)
- `patches/features.txt`:572 ("MvC2 TAC: tag during a normal or special, also in the air") and `tools/README.md`:33 ("tag during a normal or special, also from the air") are OUTDATED. The code is air-only and never works on the ground (`tac.py`:6-7, :294-295). The card ("air only") is right.

#### Top problems
1. **Custom Combo, frames-between-shadows range is wrong:** the card says "4 to 16; 1 to 30 with the build command". The menu actually offers 4 to 32 (4, 6, 8, 10, 12, 16, 20, 24, 32) and the command takes 1 to 32 (`custom_combo_shadows.py`:39, :44-46; MAX_DELAY 32).
2. **Custom Combo, "three menus" is outdated:** there is a 4th menu, "Dash out of a cancel" (`custom_combo_shadows.py`:48, :111). So "A cancel never becomes a dash" is only the default and should say so.
3. **Custom Combo, start states:** the card leaves out that it can start out of a normal attack (0x14) and from an air dash (0x1A). "Dashing" means forward dash only, not back dash (ALLOWED, `custom_combo.py`:216).
4. **Custom Combo, repeat-dizzy rule:**
   - The 120-frame window is missing (REPEAT_GAP).
   - The doubling caps at 256x (REPEAT_MAX 8), not at the listed 32.
   - The count also resets after a string that misses or after a pause.
   - A string ends whenever the normal ends, not only at cancels: linked normals are separate strings.
   - "MP"/"MK" aren't MvC2 buttons.
5. **Custom Combo, "10 seconds":** 600 frames is about 8 s at turbo speed, by the project's own 75 fps convention (`flight_time.py`:15-18). It is 10 s only at normal speed.
6. **Custom Combo, "No auto cancel keeps only the shadows and the glow":** the shadow damage scaling and the repeat-dizzy cost stay on too.
7. **Custom Combo, cancel window length is missing:** it is 30 frames from the hit (WINDOW).
8. **TAC card is accurate.** The "once per combo" wording is imprecise (anyone already on point in the combo is barred, so at most 2 TACs). `features.txt`:572 and `tools/README.md`:33 are OUTDATED ("during a normal or special, also from the air"); the code is air-only.

### check_misc

### Fact-check: Marvelous Mayhem cards (Blackheart dash, Stamina, Speed-Up, Ground combos, Extra Jump, Wall Jump, Armor)

Repo: `` (read only). Decomp: `.../decomp/full`.
Card text from `xlsx_dump.txt` lines 284-404.

#### Blackheart: Act after his dash teleport (blackheart_dash_cancel)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Once Blackheart reappears from his dash teleport (forward or back)" | OK | patches/blackheart_dash_cancel.patch: byte 0 00->01 from the reappearance frame on, groups (2,0)/(2,4)/(2,5) forward and (2,1)/(2,6)/(2,7) back; the 16 frames before he reappears are left alone | - |
| 2 | "cancelled like anyone else's dash: block, crouch, jump, attack or dash again" | OK (IMPRECISE: list short) | decomp src/pl_main.c:671-727 act_dash/act_back_dash: once cg_prm != 0 the normal checks run: pl_dash_set, pl_sjump_set, pl_cmd_atck_ck, pl_nml_atck_ck, pl_guard_req_ck, pl_jump_ck, pl_crouch_now_ck | Optionally add "super jump" (pl_sjump_set is also checked) |
| 3 | "nothing could interrupt his dash until its last few frames" | OK | pl_main.c:674/701: `PL_BLACKHEART && !cg_prm` skips every check; patch header: only the 12-frame recovery had byte 0 set (after 16 frames hidden + ~28-frame pause) | - |
| 4 | "the game forces the attacker back in with a dash ... Cable's Air Hyper Viper Beam hit him" | UNVERIFIABLE | Only the patch comment (lines 7-10) says so; the flying-screen forced dash isn't checked here | Needs a play test or the flying-screen return code; fine as anecdote |
| 5 | "Now he can block it." | IMPRECISE | He can block from the reappearance frame on; during the 16 hidden frames he still can't (patch comment line 16) | "Now he can block it once he has reappeared." |
| 6 | "he can teleport behind the opponent and attack right away" | OK (plausible) | Forward teleport moves 240 px (patch comment line 4); attack check is live on the reappearance frame | - |

Repeats within the card
- None.

#### Custom Stamina (stamina)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Set how much damage each character takes, one by one or with presets" | OK | tools/stamina.py:1-14 (byte per character at 0x8C14F4B6, 32 = 100%); web/src/components/RowParts.tsx:28-63 | - |
| 2 | "Characters you don't change keep the original game's stamina" | OK | stamina.py `edits()` only writes named characters whose value differs from ORIG | - |
| 3 | Presets: original, 112% cap, 100%, ½×, 2×, 3× | OK | RowParts.tsx:38-46 (Original, conflict presets from patch_notes.py:231-236 = damage_taken_cap, All 100%, scale 0.5/2/3, clamped 1-255; all originals are even so ½× is exact) | - |
| 4 | "to the New Age of Patches 112% cap" (sets every character) | IMPRECISE | patches/damage_taken_cap.patch: only the 10 characters above 112.5% are lowered to 36 (112.5%); Servbot stays 137.5% | "...to the New Age of Patches cap (no one above 112.5% except Servbot)" |
| 5 | "Can't be combined with 'Damage taken capped at 112%' ... Checking one unchecks the other" | OK | features.txt:509 `stamina: @stamina !damage_taken_cap`; mvc2.py:287-291 conflicts both ways; web/src/model.ts:53-56 unchecks | - |
| 6 | "since both set the same values" | OK | both write 1ST_READ 0x8C14F4B6+id | ("same bytes" is more exact) |
| 7 | Table of original values (137.5% ... 75%, 56 characters) | OK | Recomputed from stamina.ORIG (matches game/1ST_READ.BIN at 0x8C14F4B6, checked): every row and every name matches exactly | - |
| 8 | Column heading "Original stamina" with 137.5% for the frailest | IMPRECISE | The value is damage TAKEN (higher = weaker), stamina.py:6-7 | Head the column "Original damage taken" |
| 9 | (missing) allowed range | MISSING (minor) | stamina.py MIN/MAX 1-255 = 3.1%-796.9%; every hit still does at least 1 point. Shown by the editor's help text (RowParts.tsx:48), so optional on the card | - |

Repeats within the card
- "Characters you don't change keep the original game's stamina." appears word for word in both the summary and the details.

#### Speed-Up (speed_up)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Quarter circle back + LK+HK spends one bar" | OK | speed_up.py REC_QCB (down, down-back, back + 0x0060); code_go `mov #1,r6` to HYPER_START 0x8C050962 = pl_hyper_flash -> pl_gauge_sub(1) (pl_sub.c:1241) | - |
| 2 | "for 480 frames" / "as long as Wolverine's" | OK | speed_up.py DURATION = 480, written to +0x3EA (code_go) | - |
| 3 | "walk, dash, jump and attack faster" | OK | speed_up.py docstring step 1 (+0x200 speed_up_flag drives movement/jump/anim) | - |
| 4 | Alternate command for "Characters who fly, or who already have a move on QCB+LK+HK" and "characters given flight by Flight" | OK | `command()` = RDP if FLYERS or kicks_qcb(); code_gate switches QCB->RDP when Flight's table marks the character | - |
| 5 | The list "Back, down, down-back + LK+HK: Charlie, Cammy, ... War Machine" (26) | OK (order) | Ran `command()` over speed_up.IDS: exactly the same 26 names. Only "Charlie, Cammy" is out of alphabetical order | Swap to "Cammy, Charlie" |
| 6 | "screen freezes and darkens and the portrait and flash play, with everyone frozen" | OK | pl_hyper_flash (pl_sub.c:1234-1257): hyper_stop_set, pl_pic_set (portrait), flash, voice; HOLD/THAW freeze in speed_up.py | - |
| 7 | "The character can act the moment the flash ends" | OK | speed_up.py HOLD comment; pause only with option speed_up_pause | - |
| 8 | "glow as Wolverine does" | OK | GLOW 0x8C0F047C, GLOW_COLOR 2 = Wolverine's | - |
| 9 | "their own attacks build no meter while it lasts (being hit still does)" | OK | METER_GAIN_AT patch -> pl_gauge_add returns while speed_up_flag && routine_1 <= PL_CATCH (pl_dmg.c:594-599); defender gain uses gauge_add directly (pl_dmg.c:680) | - |
| 10 | (missing) opponent's meter | MISSING | METER_HALF_AT patch makes pl_atck_gauge_add halve gauge_no (pl_act.c:537-541) and the opponent's gain from a normal reads it (pl_dmg.c:677) | Add: "and the opponent gains only half the usual meter when hit by their normals" |
| 11 | "It can't be used again until it runs out" | OK | code_start: +0x200 and +0x3EA must be 0 | - |
| 12 | Start states: "standing, walking, crouching, jumping, a forward dash, a super jump, flight, an air dash or a normal attack" | OK | ALLOWED = actions 0-6, 0x0A, 0x0D, 0x0E, 0x14, 0x18, 0x1A; names from decomp include/pl_def.h:69-102 (N_DASH=10, N_SJUMP 13/14, N_NML_ATCK 20, N_FLY 24, N_AIR_DASH 26) | - |
| 13 | "can't start during a special, throw or hyper, or while being hit or blocking" | OK | N_SPECIAL 21, N_SUPER 29, N_CATCH 30, N_DAMAGE 32, N_GUARD 18/19 not in MASK; act_st is set to N_DAMAGE on hits (pl_dmg.c:293) | - |
| 14 | "doesn't also do a special that shares its motion, or a kick normal" | OK | code_start: CONSUME, memset +0x364 (104), +0x348/+0x34E cleared | - |
| 15 | "With no bar, or while already sped up, the command does whatever it would" | OK | code_start `nomatch` -> GATE_ON 0x8C053D00 without consuming | - |
| 16 | "Wolverine and Spiral are in the list, always checked ... (his Berserker Charge, her Speed Dance, same timer)" | OK | speed_up.OWN excluded from IDS; tools/patch_notes.py:201-202 `fixed=[(0x07,'Has his own Berserker Charge'),(0x31,'Has her own Speed Dance')]` | - |
| 17 | "Rogue can be picked, and the speed-up she steals with a kiss works as before" | OK | Rogue (0x0A) in IDS; kiss sets the same timer, so Speed-Up just refuses while it runs | - |
| 18 | "Options: a pause after the flash, and ground only" | OK | speed_up.row_options(): 'Pause after the flash' (PAUSE_FRAMES = 20), 'Ground only' (+0x1F9 == 2 refused) | - |

Repeats within the card
- "Quarter circle back + LK+HK spends one bar" is in the summary and again opening the details.
- The back, down, down-back alternative is given in the summary (parenthesis) and again in the details.
- "480 frames" and "walk, dash, jump and attack faster" are in both the summary and the details.

#### Extended ground combos for any character (ground_combos)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "attacks never count more than an air attack toward the infinite limit" | OK | ground_combos.py: every hit-record weight (byte 4, piyo) > 1 set to 1; air normals (records 12-17) are 1 in 335 of 336 records | - |
| 2 | "light and medium ground attacks count two to four times as much as air attacks" | IMPRECISE | Weights 4/2/1 (224 L=4, 220 M=2 of 224); but every counted hit also adds a random 0-2 (stun_rnd_tbl, decomp src/chrdef.c:37, avg +0.5; pl_dmg.c:359-366), so on average a light takes ~3x and a medium ~1.7x an air normal | "weigh two to four times" or "light ground attacks count about three times as much, mediums almost twice" |
| 3 | "standing and crouching normals, and the few specials and other moves that count extra" | OK | 240 records above 1 outside 0-11 across 53 characters (~4-5 each; e.g. Juggernaut 12, Shuma 10, Iceman 8s) | - |
| 4 | "Moves that don't count at all (most specials and hypers) still don't" | OK | records 18+: hyper 669/680 weigh 0, special 1077/1129 weigh 0; 0 stays 0 | - |
| 5 | "the ground normals of Wolverine, Rogue, Spiral and Silver Samurai only" | OK | patches/ground_normal_weights.patch (records 0-11 only, those four files) | - |
| 6 | "can't be combined: checking one unchecks the other, and the characters you pick here replace that patch's four" | OK | features.txt:772-828 every ground_combos id has `!ground_normal_weights`; conflicts both ways (mvc2.py:287-291) | - |
| 7 | "Pick any characters" | OK | patch_notes.py:205 roster of ground_combos.IDS (every character but Abyss) | - |

Repeats within the card
- "ground combos can run much longer before the dizzy" closes both the summary and the details.

#### Extra Jump (extra_jump)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "a double jump, or a triple jump: press up again in the air" | OK | extra_jump.py code_air -> game's pl_air_jump_ck (decomp pl_act.c:262-302): up let go, then held | - |
| 2 | "out of a normal jump, a super jump (stays a super jump) or an air normal once it has finished" | OK | hooks in the jump (0x8C048310/38C) and super jump (0x8C048AEC/B8C) ticks; pl_air_jump_ck keeps sjump_flag (pl_act.c:293-297) | - |
| 3 | "Each extra jump is a fresh jump, so the character's air normals and air specials can be used again" | WRONG | pl_air_jump_ck resets only jump_atk_cnt (air normals, pl_act.c:287); it does NOT clear jump_com_cnt (+0x1D4, "air specials done in this jump") nor jump_dash_cnt (+0x1D5); code_air only rewrites +0x1D9. Air specials that check jump_com_cnt (e.g. s_pl00.c:175, s_pl02.c:167) stay used up | "...so the character's air normals can be used again (air specials and air dashes already used stay used)" |
| 4 | "Landing gives the jumps back" | IMPRECISE | The count (extra_jump.state) is reset on action 2's tick (take-off from the ground or a wall) and the super jump start (code_ground), not on landing | "The next jump from the ground (or a wall jump) gives the jumps back"; same in normal play |
| 5 | "Double (2 jumps in all) or Triple (3)" | OK | extra_jump_count.py PRESETS; build command allows 2-5 (MIN/MAX), page offers 2 and 3 | Optional: "(up to 5 with the build command)" |
| 6 | "Psylocke and Chun-Li triple jump; Strider, Cyclops, Captain America, Marrow, Roll, B.B. Hood and Cammy double jump" | OK | extra_jump.native_jumps() on game/1ST_READ.BIN: Psylocke 2, Chun-Li 2, the other seven 1 | - |
| 7 | "Picking one of them with the jumps they already have changes nothing" | OK | code_air: COUNT == NATIVE -> the game's own air jump | - |
| 8 | "Picking another count replaces their own air jump ... Chun-Li on Double ... Cyclops on Triple" | OK | code_air: count != native -> +0x1D9 reset each time, limit = extra_jump.count | - |

Repeats within the card
- Double/triple is in the summary and again as "Double (2 jumps in all) or Triple (3)" (light).

#### Wall Jump (wall_jump)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "jump toward the edge of the screen, then press away from the wall to kick off it" | OK | wall_jump.py docstring 24-32: against an edge (+0x1FD) with the stick held away (raw +0x340) | - |
| 2 | "as Chun-Li, Marrow and Strider do" | OK | all three in native() | - |
| 3 | "A wall jump gives back Extra Jump's jumps" | OK | extra_jump.py hooks action 2's tick (patches/extra_jump.patch 8C14E604 -> extra_jump.ground), which the wall jump passes through | - |
| 4 | Native list "Strider, Wolverine, Spider-Man, Marrow, Chun-Li, Mega Man, Felicia, Sabretooth and Bone Wolverine ... always checked" | OK | wall_jump.native() on game/1ST_READ.BIN returns exactly these 9; patch_notes.py:216-218 fixed 'Already wall jumps in the original game'; features.txt:902 leaves them out | - |
| 5 | (missing) limits | MISSING | Game check (wall_jump.py docstring 30-34): only once per jump and not after an air dash (+0x1D5 == 0; the wall jump also uses it up, so no air dash after it); only between 112 and 480 dots above the floor; holding up too gives a higher, steeper kick | Add one line: "Once per jump, not after an air dash (and no air dash after it), and not too close to the floor. Hold up as well for a higher one." |
| 6 | (missing) what it restores | MISSING (minor) | act 0x19 first frame: +0x1D4 = 0 and +0x1D6 = 0x11 (air specials and normals back); works out of a super jump too (both ticks) | Optional |

Repeats within the card
- None.

Side note (not card text): tools/wall_jump.py's docstring (about lines 98-104) says Extra Jump's count is NOT reset by a wall jump and that Extra Jump's air jump comes before the wall jump; both are stale against tools/extra_jump.py (reset on action 2's tick; hook at the game's air-jump call, after the wall jump). The card follows the current code.

#### Armor (super_armor)
| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Super Armor (the default), like Juggernaut, Hulk and Sentinel get from some of their moves" | OK | timed armour set by s_pl29.c (Juggernaut), s_pl0d.c:276 (Hulk), s_pl34.c:331 (Sentinel); ROW_KINDS default super_armor (patch_notes.py:130) | - |
| 2 | "Hyper Armor, like Mecha Zangief's" | OK | s_pl01.c:3798 armor_flag = ARMOR_HEAVY; ours uses bit 0x40 on the same path (armor.py code_damage; pl_dmg.c:263) | - |
| 3 | "it applies to every character you pick (a build has one style or the other)" | OK | armor.py docstring 9-11 (super_armor.only conflict), ROW_KINDS | - |
| 4 | "on the ground, a hit doesn't stagger ... shake, take the damage and a little push back, and carry on" | OK | pl_dmg.c:225-273 (damage applied by dm_data_set, then armor_back_set + hit mark, return); armor_hit_shake | - |
| 5 | "The hits taken add up, and the hit that reaches the armour's limit gets through" | IMPRECISE / MISSING number | armor_ck (pl_dmg.c:2571-2585): each hit adds its own value (hit record `jug`, byte 0x0F) and the hit that brings the total to armor_max = 60 (armor_tbl, chrdef.c:154: 50,60 for every selectable character) gets through. Values across all PLxx_DAT.BIN: light normals 20, mediums 40, heavies 50; 594 of 675 hyper hits and 735 of 1128 special hits are 60-100, so they get through at once. It is points, not a hit count: 2 lights or 1 medium are absorbed, the next hit gets through; one heavy is absorbed; most hyper combos are never absorbed | "Each hit adds to a limit of 60: lights 20, mediums 40, heavies 50; most hyper combos and many specials (60 or more) get through at once." |
| 6 | "The count starts again once the character is free, or after a pause in the hits" (how long) | MISSING number | armor_wait = armor_time = 50 frames, set on each absorbed hit; at 0 the count is cleared (pl_dmg.c:2537, 2576); the count is also cleared when the limit hit gets through (2580) | "...or 50 frames after the last absorbed hit" |
| 7 | "In the air, in hitstun or dizzy there is no armour" | OK (one case missing) | armor_ck returns 1 for routine_1 != 0, STANCE_AIR, STANCE_DOWN, N_DIZZY, KO | Add "or knocked down" |
| 8 | Hyper: "no hit staggers ... on the ground, in the air or in the middle of a move" | OK | armor_flag path (pl_dmg.c:263-272) has no stance/routine test | - |
| 9 | "They can still be knocked out, and they can still block and be thrown" | OK | KO branch comes before the armour branch (pl_dmg.c:240); guard is only skipped for ARMOR_HEAVY (0x80), ours is 0x40 (pl_dmg.c:204) | - |
| 10 | "point character only, not for a partner called in as an assist" | OK | armor.py code_rule/code_damage test team_no (+0x411) == 0 | - |

Repeats within the card
- "Super Armor (the default)" appears in the summary and again in the details.

#### Top problems
1. Extra Jump: "air normals and air specials can be used again" is WRONG. The game's air jump (pl_air_jump_ck, decomp pl_act.c:262-302) only resets the air normals (jump_atk_cnt). Used air specials (+0x1D4) and air dashes (+0x1D5) stay used, and the patch does not clear them either. Fix: "so the character's air normals can be used again."
2. Armor: the card says "the hits taken add up" to a limit but gives no number, and it is points, not hits. Each hit adds its hit-record value (lights 20, mediums 40, heavies 50, most hypers and many specials 60-100) toward a limit of 60 (armor_tbl). So most hyper combos get through at once.
3. Armor: the "pause in the hits" that resets the count is 50 frames after the last absorbed hit (armor_time, pl_dmg.c:2537/2576). Also add "knocked down" to the no-armour cases.
4. Speed-Up (missing): while sped up, the opponent gains only half the usual meter from the character's normals (pl_atck_gauge_add halves gauge_no, which dm_gauge_add reads). Also, "Charlie, Cammy" is out of alphabetical order; the 26 names match the code exactly.
5. Wall Jump (missing): only once per jump; not after an air dash, and no air dash after it; needs some height (112-480 dots above the floor); holding up gives a higher kick.
6. Imprecise, minor:
   - Stamina: the "112% cap" preset leaves Servbot at 137.5% and caps at 112.5%.
   - Stamina: the column "Original stamina" is really damage taken.
   - Ground combos: "two to four times" ignores the random +0-2 added to every counted hit (light is about 3x, medium about 1.7x).
   - Extra Jump: the jumps come back on the next take-off, not on landing.
   - Blackheart: he can block only once he has reappeared.

### check_new

#### Dramatic Battle (dramatic)

Repo: . Decomp = .../decomp/full/src. Card text = xlsx_dump.txt lines 414-426.

| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "Quarter circle back + an assist button" | OK | tools/dramatic.py:194 REC = DOWN, DOWN\|BACK, BACK, ASSIST(0x90) | |
| 2 | "spends 2 bars" / "for 2 bars" / "both ... for 4 bars" | OK | dramatic.py:136 COST_ONE, COST_BOTH = 2, 4; activate 891-917 | |
| 3 | No longer beta; card, patch comment and docstring agree on costs | OK | No "beta" anywhere for dramatic (features.txt:955 plain `dramatic: dramatic`; dump has no "(beta)"); docstring:5,16 uses COST_ONE/COST_BOTH; patch header (dramatic.py:1370, patches/dramatic.patch:3) "2 levels; both assists, 4" | |
| 4 | "assist 1 brings in the first partner, + assist 2 the second" | OK | activate 899-905: bit 0x80 (assist 1, as partner_ck pl_com.c: no==1/3 -> 0x0080, team_w[1]) keeps team_w[1], else swaps to team_w[2] | |
| 5 | "(with 2 or 3 bars, they bring in one partner, the first, for 2)" | OK | 889-893: both held but level < 4 -> 'one'; 0x80 set -> first; 914-917 needs 2 | |
| 6 | (missing) the called partner can't come in -> the other comes instead | MISSING | 906-911: avail(r11) fails -> 'other' -> r12; with both + 4 bars but one partner out/red-wait/on screen, it falls to one partner for 2 bars (894-895 -> 'one'). docstring:7-8 says "the other if that one is out" | Add: "If that partner can't come in, the other does; with both buttons and only one partner free, that one comes in for 2." |
| 7 | (missing) under 2 bars, nothing new happens | MISSING | activate returns 0 -> combi jumps to the game's pl_v_combi_ck (1195-1197) and the rest of the command check: QCB + one assist calls the assist; QCB + both assists with 1+ bar is the game's normal team hyper combo (pl_com.c pl_v_combi_ck needs only lvl >= 1) | Optional: "With fewer than 2 bars the buttons do what they always did (an assist call, or a team hyper combo)." |
| 8 | "the screen flashes and freezes and the portraits of the characters coming in slide on" | IMPRECISE | activate 924-928: hyper_team_bit = the point's bit OR the called partner's, so the point's portrait shows too; freeze FREEZE = 40 frames (190) | "the portraits of the point character and those coming in slide on" |
| 9 | "the partner drops in just behind the point character" | OK | code_enter 1244-1257: NEAR = 40 dots behind, from 192 dots up (1363), straight down (1313) | |
| 10 | "the second comes from the far side of the screen, and its portrait shows on that side" | OK | enter 1259-1282: edge behind the opponent (target's pl_dir ^1), 80 dots beyond it; activate 955-973 pl_pic_set with disp_dir flipped | |
| 11 | "For 10 seconds (600 frames)" | OK | 135-137 SECONDS = 10, DURATION = 600; flash 1059-1060 sets it after the 40-frame freeze | |
| 12 | (missing) the 10 s keep running through hyper combo freezes | MISSING | The countdown is in dramatic.frame (after pl_push_ck), and pl_work_move runs every frame incl. game_stop (all_move.c:17-18; pl_team.c:57-93, skipped only on slow-motion frames) | Optional: "The 10 seconds run on during hyper combo freezes." |
| 13 | "staying in when they land" | OK | code_team_end 551-591 skips team_end_ck for a side in DB | |
| 14 | "all playing from your controller as the point character faces (a partner facing the other way still goes forward when you hold forward)" | OK | code_start 292-314: team_no 0 for its frame; L/R of pad_sw.now swapped when pl_dir differs from the point's | |
| 15 | "they walk, jump, block, attack, and do their special moves and hyper combos" | OK | team_no 0 for own frame (start/back) + GATES 177-186 (blocking, throws, damage read unk_212) | |
| 16 | "A partner's hyper combo freezes the fight and shows its portrait" | OK | code_stop 1089-1165 runs pl_hyper_stop_ck/clr for DB partners too | |
| 17 | "the background flashes as it does after Black Hayato's hyper combo" | IMPRECISE | frame 484-503: hyper_bg_tm = 5 (as Black Hayato, s_pl12.c:598) AND hyper_bg_req colour cycled 1-3 every 4 frames. Black Hayato only holds hyper_bg_tm = 5 (steady hyper background; it flashes his own colours, s_pl12.c:600-607), never cycles hyper_bg_req (no hyper_bg_req in s_pl12.c) | "the background stays darkened as during Black Hayato's hyper combo, and changes colour every few frames" (or drop the comparison) |
| 18 | "the side's hyper combos cost no meter" | IMPRECISE | code_gauge 388-415 makes pl_gauge_sub free while time > 1, but each hyper's command still checks the side's level (e.g. s_pl00.c:206 `if( !*pl_w->gauge_level ) return 0`, :236 `< 3` for level 3). Spending exactly 2 (or 4) bars leaves 0, so no hyper at all until a bar is built. Also free: anything else paid via pl_gauge_sub (snapbacks pl_sub.c:1265/1355, Speed Up speed_up.py:59); Universal Cancel's half bar is not (it subtracts directly) | "the side's hyper combos don't use up meter, but each still needs the bars it would cost (1, or 3 for a level 3)" |
| 19 | "Delayed hyper combos don't work then" | OK | code_start 326-328 clears delay_flag (+0x3F9) each frame on a side in DB; pl_main.c:245 only checks delay hyper when set | |
| 20 | "A violet timer bar under the point character's vital ... as with Speed Up" | OK | flash 1061-1065 Timer_Gauge_Set colour 5 = gauge.c:116 {r .75, g .25, b 1.0} (violet); Speed Up uses the same routine with colour 2 (speed_up.py:127-128) | |
| 21 | "If the time runs out while one of the side is in a hyper combo, it waits for that to finish" | OK | frame 451-476: on the last frame, waits while game_stop or any side character is act_st N_SUPER | |
| 22 | "no new hyper combo can be started while it waits" | OK | code_start 329-335: time == 1 -> gauge_level points at dramatic.zero | |
| 23 | "the partner you called stays in as the point character and the others hop out, as from a tag" | OK | code_end 680-756; code_sync 654-663 act_st_set(N_CHANGE), change_type 2 | |
| 24 | "(with both buttons, the first partner stays in)" | OK | both: r11 = team_w[1] stored as "called" (992) | |
| 25 | "It ends at once if the point character is knocked out or the round ends" | OK (incomplete) | frame 438-450: vs_st >= 5, point changed or vital <= 0 -> endnow -> END | Add "(the partner you called takes over as point)" - code_end swaps if the partner is in and alive; docstring:21-22 says so, card doesn't |
| 26 | "a partner knocked out during it leaves the fight as an assist does" | OK | start 284-285 (KO'd partner not put on point), sync 636-639 leaves it to the game | |
| 27 | "on the ground only" | OK | activate 822-825 pl_stance != AIR | |
| 28 | "whenever a special move could be done (so it can cancel a normal attack)" | OK | activate 860-865 sp_ok_ck; also not blocking (826-832), team_ng_timer 0 (818-821) | |
| 29 | "The same rules as a team hyper combo ... not while a partner is on the screen or the assists aren't ready" | IMPRECISE | be_cnt > 1 (833-840) matches pl_v_combi_ck; but "assists aren't ready" is DB's own: the opponent's assist_dm_cnt (841-859, as partner_ck, not pl_v_combi_ck) and the partner alive/not red-wait (avail). A team hyper doesn't block on these or on blocking | Fine as is for players; or "the same rules as calling an assist, on the ground" |
| 30 | "The command is read before the assist call, so the button doesn't also call an assist" | OK | combi hooks pl_v_combi_ck, first in every com_ck (s_pl2f.c:144 order); activate also zeroes assist_timer/change_timer (978-982) | |
| 31 | "no assist can be called during it" | OK (edge) | combi returns 0 during DB, so pl_assist_ck runs, but partner_ck needs be_cnt <= 1 (pl_com.c partner_ck) and a DB partner is on screen. Exception: the home rule "partners at any time" (Sys->partner_free) skips that check, so the partner not in (single DB) could be called | Optional: also say tags and team hyper combos can't be done (combi 1183-1186 'none'; be_cnt) |
| 32 | "For people only, not the computer" | OK | activate 807-810 cpu_flag | |
| 33 | "Marvel vs. Capcom's Dramatic Battle" | UNVERIFIABLE | Not code. In MvC1, Dramatic Battle is a two-player mode; one player controlling both characters with meter is closer to MvC1's Duo Team Attack | Consider "inspired by Marvel vs. Capcom's Dramatic Battle / Duo Team Attack" |
| 34 | docstring: "the called partner, still in and standing" (dramatic.py:105) | IMPRECISE (docstring) | code_end 694-700 checks be_flag and vital, not stance | docstring: "still in and alive" |

Repeats within the card:
- "10 seconds" (summary) and "For 10 seconds (600 frames)" (details).
- "spends 2 bars" (summary) and "+ assist 2 the second, for 2 bars" (details).
- "both copying your inputs" (summary) and "all playing from your controller" (details).
- "fights beside the point character" in the summary and again in the details.

#### Silver Samurai: Teleport (samurai_teleport)

| # | Claim (short quote) | Verdict | Evidence | Suggested fix |
|---|---|---|---|---|
| 1 | "only with lightning element (Toki-Rai) on" | OK | samurai_teleport.py:153-156 elem == 1; s_pl2f.c:1667-1680 punch -> elem 1; :82 com_elem_p "Toki-Rai (lightning)" | |
| 2 | "after Toki-Rai, quarter circle back + a punch" | OK | s_pl2f.c:82 DOWN, DOWN\|BACK, BACK, PUNCH, COM_HYPER (it's a hyper combo, 1 bar: elem_p_ck checks gauge_level) | Optional: "(a hyper combo)" |
| 3 | (missing) the element doesn't last | MISSING | s_pl2f.c:1686 TM_ELEM = 0x480 (1152 frames, ~19 s) | Optional: "the element lasts about 19 seconds" |
| 4 | "Forward, down, down-forward + LK or HK" | OK | REC 102: FORWARD, DOWN, DOWN\|FORWARD, KICK (0x60) | |
| 5 | "on the ground or once per jump in the air" | IMPRECISE | 157-170: jump_com_cnt only checked in a normal jump; any number in a super jump (163-164). And coming back in the air gives a fresh jump with jump_com_cnt = 0 (377-379), so an air teleport that ends in the air can be done again, chained without landing | "on the ground, or in the air: once a jump (any number in a super jump), and again after each one that brings him back in the air" |
| 6 | "dissolves upwards, is gone for a moment (he can't be hit or thrown then)" | OK | s2 308-317: disp_flag 0, catch_ng_timer 2; pl_main.c:309 clears dm_flag while catch_ng_timer is set; gone 9 frames (WAIT = 8, 80) | |
| 7 | Held table: nothing over head; LP above left; HP above right; LK ground left; HK ground right | OK (with caveat) | PLACES 108 = Spiral's tele_pos_tbl (s_pl31.c:1405): (0,128), (-128,192), (128,192), (-256,0), (256,0) from the opponent, on screen not by facing | |
| 8 | "LK/HK: on the ground" | IMPRECISE | y offset 0 is added to the opponent's pos.y (366-369), so against an airborne opponent he comes back level with them in the air (373 'above the floor' -> air) | "level with the opponent (on the ground if they are)" |
| 9 | (missing) which button wins if several are held | MISSING (minor) | 337-352: fixed priority HK > LK > HP > LP; the computer always goes over the head (329-332) | Optional |
| 10 | "as he comes back" (buttons read then) | OK | read at the end of s2 (333-334, pl_new_lvbt held) | |
| 11 | "He faces the opponent" | OK | 396 pl_dir_set (also at start, 279) | |
| 12 | "The whole move takes under 3/4 of a second" | OK (tight) | SPEED 3 (81): ANIM_OUT 7x6 = 42 ticks = 14 frames, gone 9, ANIM_IN 12x5 = 60 ticks = 20 frames; +1 start frame (s0 steps nothing) = 44 frames = 0.733 s < 45. Docstring says 43 (leaves out the start frame). pl_char_move ends on the tick leaving the CG_END frame (pl_char.c:97-111), so no extra frame. Frame counts per animation are from the tool's comments, not re-read from the art | |
| 13 | "quicker than Spiral's teleport" | OK | Spiral's 24 + 17 + 24 = 65 frames (81 comment) vs 44 | |
| 14 | "Then he stands, or falls if he comes back in the air: hold left or right as he starts to fall to drift that way" | OK | s3 402-432: spd.x +/-3 dots a frame from held 0x0800/0x0400 (screen left/right), pl_jump_ret / pl_stand_ret | |
| 15 | "It can be cancelled like any special (with Universal Cancel, say)" | OK | act_st N_SPECIAL (184-187); universal_cancel.py:13-14 cancels normal/special/hyper states | |
| 16 | "but not into a hyper combo" | UNVERIFIABLE (plausible) | docstring:24 "its frames are not attack frames"; hypers use sp_ok_hyper_ck (pl_com.c com_ok 996-997), which this move's animations would have to satisfy; not traced into sp_ok_hyper_ck | Needs sp_ok_hyper_ck traced or a test |
| 17 | (implicit) it can cancel a normal | - | REC flags 0 -> com_ok uses sp_ok_ck (pl_com.c:999), as his other specials | Optional: say it cancels normals like his specials |
| 18 | "Bushin, a hyper combo left in the game's data that it never lets him do" | OK | s_pl2f.c:80 com_bushin defined; pl2f_com_ck 142-158 never checks it; include/pl2f_def.h:10 "its command is never checked" | |
| 19 | "The dissolving and forming are the after-images of Bushin ... never been seen in play" | OK | shl2f_03.c: after-images play (20,4) then (20,3) = ANIM_IN/ANIM_OUT (84-85); shl2f_03_set only called from bushin_init (s_pl2f.c:1160) | |
| 20 | "Like Spiral's teleport" | OK | same position table (#7); Spiral reads LP/HP/LK/HK held the same way (s_pl31.c:1411-1418) | |
| 21 | (missing) the move gives a little meter | MISSING (minor) | s0 287 pl_gauge_add(2), as Bison's warp | Optional |

Repeats within the card:
- Lightning element/Toki-Rai named in the summary and again in the details.
- Command given in both (summary "a kick", details "LK or HK").
- "Like Spiral's teleport ... where the buttons you hold say" (summary) and "where the buttons you're holding ... say, as Spiral's teleport does" (details).
- Bushin "that the game never lets him do" (summary) and "a hyper combo ... that it never lets him do" (details).

#### Top problems

- Dramatic Battle, "the side's hyper combos cost no meter": they aren't spent, but each hyper still needs its bars (s_pl00.c:206/236 level checks). After spending exactly 2 or 4 bars the side can't do any hyper combo until it builds a bar. (IMPRECISE, the one most likely to mislead.)
- Dramatic Battle: if the called partner can't come in, the other comes in instead; with both buttons and only one partner free, one comes in for 2 bars (dramatic.py:894-911). Not on the card. (MISSING)
- Dramatic Battle, "as after Black Hayato's hyper combo": Black Hayato's background stays steady. DB also changes the background colour every 4 frames (dramatic.py:484-503 vs s_pl12.c:598). (IMPRECISE)
- Dramatic Battle: the portraits include the point character's, not only those coming in (dramatic.py:924-928). If the point is knocked out, the partner you called takes over as point; the card leaves this out. (IMPRECISE/MISSING)
- Samurai teleport, "once per jump in the air": unlimited in a super jump. Each teleport that ends in the air resets jump_com_cnt (samurai_teleport.py:163-164, 377-379), so air teleports can be chained. (IMPRECISE)
- Samurai teleport, LK/HK "on the ground": he comes back level with the opponent, so in the air if they're airborne (samurai_teleport.py:366-373). (IMPRECISE)
- No WRONG or OUTDATED claims. The 2/4-bar cost and non-beta status agree across the card, patch header and docstring. The 600 frames, violet timer bar, disabled delayed hypers, end-of-time rules, ground/special-cancel rule, humans-only check and blocked assist calls all match the code. The teleport timing (about 44 frames, 0.73 s) and the Bushin claim check out.
