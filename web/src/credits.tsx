/* Every outside source the site's pages and tools draw on, credited in one place: the Sources
   page (docs/sources.html) shows them all, and the move viewer's About tab its own. */
export interface Credit { name: string; url: string; by?: string; license?: string; what: string; pages: ('moves' | 'memory' | 'tools' | 'design')[];
  /** what it is used for, by topic, when `what` can't say it in a few sentences (the Sources page only) */ uses?: Topic[] }
/** a titled list, one fact an item. `backticks` in an item mark file and routine names (Marked) */
export interface Topic { title: string; items: string[] }

export const CREDITS: Credit[] = [
  { name: 'mvc2-naomi-dc', url: 'https://github.com/gibletto/mvc2-naomi-dc', by: 'gibletto', license: 'AGPL-3.0', pages: ['moves', 'memory', 'tools', 'design'],
    what: 'A byte-matching decompilation of the NAOMI (arcade) version, whose code matches the Dreamcast one. The patches, the tools and every page here draw on it, along with its docs/HOW_THE_GAME_WORKS.md.',
    uses: [
      { title: 'The patches', items: [
        'The patch generators read it for how the game\'s systems work before changing them: `armor.py`, `variable_cross.py`, `samurai_teleport.py`, `dan_air_buraiken.py`, `speed_up.py`, `true_reversal.py`, `wall_jump.py`, `shadow_projectiles.py` and others.',
        'The patch notes\' facts are checked against it.',
      ] },
      { title: 'Armor', items: [
        'Its code tells the game\'s three armors apart, and the Armor feature\'s types follow them.',
        'Hulk, Juggernaut and Sentinel keep a timed armor on (`pl_dmg.c` `armor_ck`, `s_pl0d.c` `pl0d_main`).',
        'Colossus\'s `ARMOR_ON` comes from his Super Armor hyper (`s_pl32.c` `sp_armor_move`).',
        'Mecha Zangief\'s `ARMOR_HEAVY` also stops every guard (`s_pl01.c` `iron_move`, `pl_act.c` `pl_guard_ok`).',
        'Nothing in the game sets the guard lock `guard_ng_timer` (`pl_main.c`).',
      ] },
      { title: 'Moves and animations nothing plays', items: [
        'Its command tables and move routines show the moves no input starts, such as Dan\'s air Hisshou Buraiken (`s_pl23.c` `com_jburaiken`, `sp_jburaiken`).',
        'They show why that move\'s kicks do not hold a standing opponent: `buraiken_move` pins him and the air routine does not.',
        'They show how the angle in a hit record sends the victim (`pl_dmg.c` `dm_spd_get`), for the j.HP spike that ends the air Buraiken.',
        'Its Dreamcast symbols place those routines in his code copies.',
        'Its animation calls show the pictures nothing plays, such as Mega Man\'s Rockman 10th Anniversary bubble (25/13 and 26/13, with no `pl_char_set` of either) and a second Dr. Light bubble (27/37).',
      ] },
      { title: 'The move viewer\'s data', items: [
        'The tools read it to work out what each move plays (`move_sequences.py`, `move_list.py`, `anim_audit.py`), and the effects each move spawns and where (`move_effects.py`).',
        'It shows how palettes and status colors are used.',
        'It gives the names of fields, structs, animation groups and special moves.',
        'The wake-up matrix reads it for what a special really plays on its first frames. Dan\'s Kouryuuken sets one animation and then another, and Cable\'s Psimitar steps its first frame at once.',
      ] },
      { title: 'The memory map', items: [
        'Its Dreamcast build matches our 1ST_READ.BIN byte for byte.',
        'Its `symbols_dc.txt`, `pointers_dc.tsv`, `mvc2dc.sub`, `include/load.h` and start-up code give the memory map its sections, modules, variable names, buffers, stacks and heap.',
      ] },
      { title: 'Simulation: hits and launches', items: [
        'The wake-up explorer\'s main scenes and the media simulation (`web/src/design/hitsim.ts`, `tools/simulate.py`) read it for what a contact does to both fighters.',
        'Hit stop, and the attacker\'s frames that play through it while his place holds: `hit.c`, `pl_main.c`, `pl_frame_jump`.',
        'The shake: `pl_dmg.c` `dm_ko_shake`.',
        'The reaction: `dm_char_set`.',
        'A launch\'s animations: `dm_blow_set`, `dm_air_char_set`, `dm_07_1`, `dm_snap_fly`, and `dm_spark` for Psylocke\'s blade.',
        'The hit\'s and guard\'s sounds: `sound.c` `dm_se_req`, `hit_se_tbl`, `guard_mark_set`.',
      ] },
      { title: 'Simulation: movement and the stage', items: [
        'The acts that wait on a marked frame for the ground: `s_pl00.c` `shouryu_fall`, with Ken\'s and Akuma\'s `shouryuu_init` speeds and `shouryuu_hits` counts in `s_pl27.c` and `s_pl1e.c`.',
        'Each character\'s walking pace: `chrmove.c` `walk_spd_tbl`.',
        'A jump\'s direction and flight, and a jump again with the lever still up on landing: `pl_act.c` `act_jump`, `pl_jump_spd_set`, `chrmove.c` `jump_spd_tbl`.',
        'The slide\'s step tables and direction: `guard_back_set`, `back_set_nml`.',
        'The walls, 285 units either side of the eye: `pl_sub.c` `pl_wall_ck`.',
        'The stage\'s ends, which the explorer\'s view and the clips follow the camera within: `scr.c` `stage_left`, `stage_right`, `scr_x_limit`.',
        'The push boxes that part two fighters (`web/src/design/push.ts`): `pl_sub.c` `pl_push_ck`, `pl_push`\'s rules for who moves, and `hit_box_tbl`\'s push boxes. `push_both` gives each fighter half of the overlap, which halves a walk into the other point.',
      ] },
      { title: 'Simulation: guarding', items: [
        'The guard that any attack of the other side\'s point or assist brings out: `pl_guard_req_ck`, `em_atck_out_ck`.',
        'A guard stun held while an attack is still out: `act_guard_hold`, `em_atck_out_ck`, `cg_atck_flag`.',
        'The knock-back of a guard in the air: `pl_dmg.c` `guard_char_set`\'s air branch, `dm_back_set`, `dm_back_no_get`, `chrdef.c` `back_spd_tbl`, `weight_tbl` and `weight_diff_tbl`. It has the super jump\'s limit after an air recovery (`pl_act.c` `act_air_recover`).',
        'A guard in the air with no contact, and its end back into the jump\'s fall: `pl_main.c` `act_air_guard`, `act_air_guard_start`, `act_air_guard_hold`, `pl_guard_dir_ck`.',
        'What carries an air guard: `pl_main.c` `act_air_guard_hold`, `pl_sub.c` `pl_jump_move` with `chrmove.c` `jump_limit_tbl` and `sjump_limit_tbl`, `pl_dmg.c` `back_move_wall`.',
      ] },
      { title: 'Simulation: assists', items: [
        'Where an assist called in lands, by character and assist type, and its stance in the air: `pl_act.c` `pl_assist_in_set`, `chrdef.c` `change_in_ofs_tbl`, `pl_main.c` `act_change_assist_move`. `web/src/design/profile.ts` reads it for any character.',
        'How long a leaving assist stands before it hops off: `pl_main.c` `act_change_assist_end`.',
      ] },
      { title: 'Drawing the sprites', items: [
        'The sprite renderers (`web/src/moves/render.ts`, `tools/sprites.py`) read it for how the game draws.',
        'The draw priorities and their depths: `disp.c` `prio_disp`, `sprite.c` `col_send`. The fighters\' order each frame: `pl_sub.c` `pl_prio_set`.',
        'Each effect\'s own facing (`disp_dir`) and how solid it is (`alpha`, `spr.trnsl`).',
        'The hyper stop\'s half-bright screen, with the other side drawn in color 2: `all_move.c` `bright_set`, `pl_color_set`.',
        'What the hyper stop holds and for how long, the other side 10 frames more: `pl_sub.c` `hyper_stop_set`, `pl_hyper_stop_ck`, `hyper_ef.c`.',
        'The turn of the spark hit marks by the hit record\'s vector: `hit_spark.c`, `pl_dmg.c` `dm_hitmark_set`.',
      ] },
    ] },
  { name: 'mvc2-skin-studio', url: 'https://github.com/t3chnicallyinclined/mvc2-skin-studio', by: 't3chnicallyinclined', license: 'MIT', pages: ['moves', 'memory', 'tools'],
    what: 'Worked out the LZSS compression of the sprite pixels and the sprite record layout first.' },
  { name: 'PalMod', url: 'https://github.com/Preppy/PalMod', by: 'Preppy, with DrewDos, Magnetro and eidrian', license: 'BSD 3-Clause', pages: ['moves', 'design'],
    what: 'Its MvC2 palette tables (mvc2_descs.h) name what every palette line is for: the body, and each projectile, effect and super palette. The names in the colours panel.' },
  { name: 'DTPKDump', url: 'https://github.com/Preppy/DTPKDump', by: 'Preppy', pages: ['memory', 'tools'],
    what: 'The layout of the game\'s DTPK sound banks (SE_COMN.BIN, PLxx_VOI.BIN): request tracks, playback records with their rates, and ADPCM samples. tools/sounds.py reads the banks with it, and the memory map\'s sound notes (Mega Man\'s item pickup is common sound 42) rest on it.' },
  { name: 'MvC2: Deconstructed', url: 'https://zachd.com/mvc2/', by: 'Preppy', pages: ['moves'],
    what: 'Notes on how the game\'s data is laid out, used to check the palette and animation findings.' },
  { name: 'MvC2 attack and animation data', url: 'https://zachd.com/mvc2/data/anotak/', by: 'anotak, with Preppy, Insanius, mountainmanjed and contributors', pages: ['moves', 'design'],
    what: 'Per-character attack tables (damage, hit stop, element, reactions) and animation group lists read from the game data, used to check the move viewer\'s groups and hit data.' },
  { name: 'marvelous2', url: 'https://github.com/mountainmanjed/marvelous2', by: 'mountainmanjed', pages: ['moves', 'memory'],
    what: 'A labelled disassembly of the US Dreamcast build: the sprite and animation format and the draw order. Its memory/work.asm and pl_mem.asm add globals to the memory map (unlocks, game speed, the random number, the move entry tables).' },
  { name: 'mvc2-port-and-decomp', url: 'https://github.com/g-guthrie/mvc2-port-and-decomp', by: 'g-guthrie', pages: ['moves'],
    what: 'A PS2 decompilation and port. Its renderer notes confirm that each sprite piece picks its own palette line.' },
  { name: 'mvc2-dc', url: 'https://github.com/devin-thomas/mvc2-dc', by: 'devin-thomas', license: 'MIT', pages: ['memory'],
    what: 'A Dreamcast decompilation project at an early stage. Its memory map confirms the overall layout (1ST_READ.BIN at 0x8C010000; it puts the data at about 0x8C140000, the start-up\'s own table says 0x8C143C00), and its notes give the libraries\' versions.' },
  { name: 'mvc2-oracle', url: 'https://github.com/t3chnicallyinclined/mvc2-oracle', by: 't3chnicallyinclined', pages: ['memory'],
    what: 'Its memory map (docs/MVC2-MEMORY-MAP.md) of the match state, meter, camera and object pool, checked against the decomp: most agree, and the memory map notes where its names differ.' },
  { name: 'Marvel vs. Capcom 2 cheat codes', url: 'https://almarsguides.com/retro/walkthroughs/Dreamcast/Games/MarvelVsCapcom2/CodeBreaker/', by: 'Almar\'s Guides', pages: ['memory'],
    what: 'CodeBreaker codes, read as plain RAM writes: each character\'s health (confirming the structs\' order), the meter levels, the shop\'s points and experience, and the unlock flags.' },
  { name: 'libretro-database cheats', url: 'https://github.com/libretro/libretro-database/tree/master/cht/Sega%20-%20Dreamcast', by: 'the libretro community', pages: ['memory'],
    what: 'The same codes in Marvel vs. Capcom 2 (USA).cht, used to check them.' },
  { name: 'The Cutting Room Floor (arcade)', url: 'https://tcrf.net/Marvel_vs._Capcom_2:_New_Age_of_Heroes_(Arcade)', by: 'its contributors', license: 'CC BY 3.0', pages: ['moves'],
    what: 'Notes on the arcade version, among them an unused "lose" animation for Abyss\'s first form: a lead when the character data was searched for animations nothing plays.' },
  { name: 'The Spriters Resource: Tomichin (Marvel vs. Capcom)', url: 'https://www.spriters-resource.com/arcade/marvelvscapcom/sheet/46336', by: 'Ragey', pages: ['moves'],
    what: 'Its notes say unused Tomichin sprites are left in Servbot\'s MvC2 data; checked against Servbot\'s unplayed animations, none of which is a Tomichin sequence.' },
  { name: 'The Cutting Room Floor', url: 'https://tcrf.net/Marvel_vs._Capcom_2:_New_Age_of_Heroes_(Dreamcast)', by: 'its contributors', license: 'CC BY 3.0', pages: ['memory'],
    what: 'Notes on the Dreamcast version: the US release cut the Japanese online mode, which fits the modem library never running.' },
  { name: 'Street Fighter Alpha 3: Sakura', url: 'https://wiki.supercombo.gg/w/Street_Fighter_Alpha_3/Sakura', by: 'the SuperCombo community, with StrategyWiki (strategywiki.org/wiki/Street_Fighter_Alpha/Sakura) and the Street Fighter Wiki on Fandom (streetfighter.fandom.com/wiki/Haru_Ichiban)', license: 'CC BY-SA', pages: ['moves'],
    what: 'Haru Ichiban in SFA3: quarter circle back twice + kick, the kick picks the level, level 1 four sweeps and a finisher that knocks the opponent away, invincible to frame 9. Sakura\'s unused MvC2 animation 22/11 is that level 1, which the Mayhem feature sakura_haru_ichiban plays.' },
  { name: 'Marvel Super Heroes: Captain America', url: 'https://rq87.flyingomelette.com/RQ/Marvel/MSH/cap.html', by: 'RQ87 (also the Marvel Super Heroes vs. Street Fighter page, rq87.flyingomelette.com/RQ/Marvel/MSHSF/cap.html)', pages: ['moves', 'memory'],
    what: 'Shield Slash in the older games: LP low, MP straight, HP diagonally up on the ground, and LP diagonally down, MP straight, HP diagonally up in the air. MvC2 kept two of each, and the Mayhem feature captain_shield_throws brings back the other two.' },
  { name: 'Marvel vs. Capcom: Chun-Li', url: 'https://streetfighter.fandom.com/wiki/Shichisei_Senkuu_Kyaku', by: 'the Street Fighter Wiki on Fandom (Shichisei Senkuu Kyaku and Shichisei Ranka), with the SuperCombo wiki (UMvC3 and MvC2 Chun-Li), RQ87 (rq87.flyingomelette.com), Arcade Quartermaster (arcadequartermaster.com/mvc1_5.html) and the Shoryuken wiki (Chun Li (MVC))', license: 'CC BY-SA', pages: ['moves', 'memory'],
    what: 'Shichisei Senkuu Kyaku, her Marvel vs. Capcom air hyper: in the air ↓↘→ + LK+HK, 1 bar, a dashing flying kick that freezes the opponent while the Big Dipper\'s seven stars appear, then knocks them away. MvC2\'s unused sp_shichisei is that move (Shichisei Ranka, the decompilation\'s name, is her Marvel vs. Capcom 3 hyper), which the Mayhem feature chun_li_shichisei plays.' },
  { name: 'Marvel vs. Capcom 2 – 2000 Developer Interview', url: 'https://shmuplations.com/marvelvscapcom2/', by: 'shmuplations, translating Arcadia\'s March 2000 interview with Tatsuya Nakae and Yoshihiro Sudo', pages: ['design'],
    what: 'The director on the game\'s balance: fewer ukemi (recovery) options, to weaken wake-up attacks. The Mayhem feature quick_rise plays the short roll the game has but never uses.' },
  { name: 'Marvel vs. Capcom 2 FAQ (Dreamcast)', url: 'https://www.cheathappens.com/text/mvc2faq.zip.txt', by: 'John Malone', pages: ['moves', 'design'],
    what: 'Move names, inputs and assist types, checked against the names and inputs the move list takes from the game\'s code. Only facts are used; the FAQ\'s text is the author\'s.' },
  { name: 'Marvel vs. Capcom 2 Move List and Guide', url: 'https://gamefaqs.gamespot.com/arcade/562932-marvel-vs-capcom-2/faqs/7603', by: 'Kao Megura', pages: ['moves'],
    what: 'The standard move-name reference, used to cross-check names.' },
  { name: 'Marvel vs Capcom 2 on the SuperCombo wiki', url: 'https://wiki.supercombo.gg/w/Marvel_vs_Capcom_2/System', by: 'the SuperCombo community', license: 'CC BY-SA', pages: ['moves', 'design'],
    what: 'Glossary and frame-data conventions the move viewer\'s terms follow.' },
  { name: 'MvC2 Cheat Engine trainer', url: 'https://github.com/lord-yoshi/MvC2-CE-Trainer-Script', by: 'Lord_Yoshi', pages: ['moves'],
    what: 'A hitbox overlay and frame step for checking moves against the running game.' },
  { name: 'MvC2 Hitbox Viewer & Data Tool (Demul)', url: 'https://archive.supercombo.gg/t/mvc2-hitbox-viewer-data-tool-for-demul-0-7a310715/176626', by: 'Jesuszilla', pages: ['moves'],
    what: 'An early hitbox viewer; its notes that projectiles and sparks share one object list.' },
  { name: 'Turbo Speed Mechanics', url: 'https://sonichurricane.com/?p=1864', by: 'Sonic Hurricane', pages: ['design', 'tools'],
    what: 'How Capcom\'s turbo speeds add internal frames at a fixed interval, and what that does to 1-frame links. The game\'s own code (play_move, speed_rate) gives MvC2\'s intervals; the autotest measures them.' },
  { name: 'Magnetro Presents: MvC2 Magneto Tech', url: 'https://hitboxarcade.com/blogs/hit-box/magnetro-presents-mvc2-magneto-tech', by: 'Magnetro (David Avila), on the Hit Box blog', pages: ['design'],
    what: 'Magneto\'s cr.LK start-up, his instant overhead and high/low tricks, compared in the game mechanics page with the disc\'s frame data. His identity from ComboVid\'s interview, Five Questions with David "Magnetro" Avila (combovid.com/?p=4214).' },
  { name: 'Marvel vs Capcom 2 Magneto FAQ v1.52', url: 'https://www.video-games-museum.com/en/faqs/Dreamcast/8171-Marvel-vs-Capcom-2-New-Age-of-Heroes.pdf', by: '3pwood', pages: ['design'],
    what: 'Magneto\'s assist types, team hypers and crossover counters, checked against the code (it is right that β is the short Hyper Grav).' },
  { name: 'Marvel vs Capcom 2 Advanced Strategies', url: 'https://www.video-games-museum.com/en/faqs/Dreamcast/8180-Marvel-vs-Capcom-2-New-Age-of-Heroes.pdf', by: 'Mazroth', pages: ['design'],
    what: 'The normal-jump guard break and Magneto\'s "triangle jump", compared with the code.' },
  { name: 'Marvel vs Capcom 2 FAQ, parts 42 to 44', url: 'https://www.ludo.guide/guide/marvel-vs-capcom-2-new-age-of-heroes/marvel-vs-capcom-2-new-age-of-heroes-part-42', by: 'ludo.guide', pages: ['design'],
    what: 'Throw, tech and roll inputs, air dash types and DHC damage, compared with the code.' },
  { name: 'The Fighting Game Glossary', url: 'https://glossary.infil.net/', by: 'Infil', pages: ['design'],
    what: 'The general terms the game mechanics page uses: meaty, reversal, option select, shimmy, tri-jump.' },
  { name: 'Playing to Win', url: 'https://www.sirlin.net/ptw', by: 'David Sirlin', pages: ['design'],
    what: 'Yomi, the guessing game the wake-up interaction chart lays out.' },
  { name: 'Option select explainers', url: 'https://www.youtube.com/watch?v=rBLpz369i7Q', by: 'Sea Leaf Dojo, and Ghetto Shampoo (youtube.com/watch?v=aHHoGHcgK9k)', pages: ['design'],
    what: 'What an option select is, before the page lists the ones MvC2\'s code makes.' },
  { name: 'JoJo\'s Bizarre Adventure: the Tandem command list', url: 'https://renote.net/articles/35221', by: 'renote.net, with the player blogs glahirahi2525.livedoor.blog/archives/27234507.html and jojo.sblo.jp, and Japanese Wikipedia\'s page on the game', pages: ['tools'],
    what: 'How JoJo\'s programmed Tandem works: its command and cost, the freeze the moves are pressed in, the Stand rushing in to do them while the player\'s character is free, and charge moves with no charge. The Marvelous Mayhem feature tandem follows it.' },
  { name: 'Wake-up jumps in other Capcom games', url: 'https://wiki.supercombo.gg/w/JoJo%27s_Bizarre_Adventure:_Heritage_for_the_Future/In-depth_System_Info', by: 'the SuperCombo wiki (JoJo HFTF system page) and Shoryuken.com (TOOLASSISTED on Marvel vs. Capcom: Infinite)', pages: ['design'],
    what: 'Hurt boxes that turn into air boxes on the first pre-jump frame, so lows whiff: the same mechanism the game mechanics page reads from MvC2\'s data and code.' },
  { name: 'Analysis: What Makes a Move Overpowered?', url: 'https://www.youtube.com/watch?v=uQnfm911Xoc', by: 'Core-A Gaming', pages: ['design'],
    what: 'General analysis of what makes a move dominate.' },
  { name: 'Magneto videos', url: 'https://www.youtube.com/watch?v=IWW2IkIsfGk', by: 'magnetro2k (MvC2 - Magneto Tutorial) and Romneto (tri-jump and unfly combos)', pages: ['design'],
    what: 'Magneto\'s tri-jump, flight and unfly as played, for the movement section.' },
];

/** an item's text, with its `backticked` names as code */
export const Marked = ({ text }: { text: string }) => <>{text.split('`').map((t, k) => k % 2 ? <code key={k}>{t}</code> : t)}</>;

/** the credits as cards */
export function CreditList({ page, Wrap }: { page?: Credit['pages'][number]; Wrap?: (p: { children: React.ReactNode; k: number }) => React.ReactNode }) {
  const list = CREDITS.filter(c => !page || c.pages.includes(page));
  return <>{list.map((c, k) => {
    const body = <><b><a href={c.url}>{c.name}</a></b>{c.by ? <span className="note"> by {c.by}</span> : null}
      <div>{c.what}{c.license ? ' ' + c.license + '.' : ''}</div></>;
    return Wrap ? <Wrap key={k} k={k}>{body}</Wrap> : <div className="credit" key={k}>{body}</div>;
  })}</>;
}
