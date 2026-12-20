"""Every animation of every character, sorted the way a player thinks of the character, for
docs/moves.html's animation list.

  python tools/anim_groups.py PATH [OUT]

PATH is a checkout of the NAOMI decompilation of Marvel vs. Capcom 2
(git clone https://github.com/gibletto/mvc2-naomi-dc). Writes docs/anim_groups.js (or OUT).
It reads the data the viewer already has, made on your own computer: docs/sprites/PLxx.js
(tools/sprite_dump.py: each character's groups of animations and where each goes on to),
move_list.js, move_sequences.js, move_effects.js, anim_audit.js and move_names.js. Only
numbers and names go into the output: no art.

The output:

  window.MVC2_ANIM_GROUPS[character id] = {
    groups: [ { name, items: [ { name, anims, source, note? } ] } ],
    used: [ { anims, kind, text, code, item?, with? } ],
    unsorted: [ { anim, state, why, ref?, dup?, lines?, lines_from? } ],
    no_shared?: [group]
  }

  groups    in a fixed order (CATEGORIES below), those with nothing left out; a few characters
            have a group of their own (CHAR_GROUPS: Servbots, Rush & Beat, The Commandos, Drones)
            after Assists & team
  name      what a player would call it: 'Hadouken (L)', 'Hit crouching (H)', 'Hadouken
            fireball (L)'. A move's strength, ground or air form and the like are in brackets
  anims     [group, animation] pairs, the order the game plays them, one per animation (two
            entries of a group that point at the same animation count once)
  source    the code that plays it: 'pl_act.c act_walk' (the engine every character runs),
            's_pl00.c sp_hadou' (the character's own file), 'shl00_00.c' (an effect's file)
  note      what else is worth knowing: what the code's comments say, a case it needs
  used      animations the game plays that the steps below can't place, read by hand from the
            code (tools/anim_verdicts.json): kind (move, effect, win, intro, throw, assist,
            system, shared), text (where and how the game plays them), code (the routine), item
            ([group index, item index] of the move that plays them, when it has one) or with
            (the played [group, animation] they are shown with: for shared, the entry with the
            same frames)
  unsorted  the animations nothing plays, each once: state 'unused', or 'undetermined' when a
            number the code works out in a match might still reach it; why says which; dup,
            when every picture it shows is one another animation shows and the other way round
            (pictures below), whatever the timing or order: [group, animation] of that one, a
            played animation if one matches, else the first unsorted one
            lines, when the game's code recolours its pictures' palette lines where it plays them
            (ef_color_set; recolour_unsorted below): {line: [file palette for LP, LK, HP, HK, A1,
            A2]}, and lines_from, where those colours come from

Every animation (a distinct animation offset among a character's groups) is in at least one
item or in unsorted. One that several moves play is in each of them; it is first put in
the item of the first of these that sorts it:

  1. the engine's own animations, from the shared code (src/pl_act.c, pl_main.c, pl_dmg.c,
     pl_dm.c, pl_fly.c): the numbers each act sets, read by hand into SHARED below.
  2. the arcade move list (move_list.js): each move, and each of its variants (strength,
     ground or air, hit or miss) as an item of its own; variants that play the same
     animations share one. The engine's common moves (stand, walk, jump, guard...) are left
     to 1, which names them more finely. A move whose first animation the move's routine
     doesn't set, while it sets others, gets those (run -v to see which).
  3. the normals' buttons (move_sequences.js MVC2_NORMALS) the move list leaves out (the
     super jump's own normals).
  4. the effects (move_effects.js): each effect a move spawns, named after what its file
     (src/shlXX_YY.c, plsXX_YY.c) says it is; an effect that hits or flies is a projectile.
  5. the move code's sequences (move_sequences.js) the move list does not have.
  6. an animation another one goes on to (the animation data's next): the same item.
  7. the character's own code (anim_audit.js): the routine that sets it, followed up the
     calls of the character's file (src/s_plXX.c) to the move that runs it; else named from
     the routine.
  8. the effects' own code (anim_audit.js): named after the effect file.

The win poses' routines are named in the code (plXX_def.h CHxx_WIN_KO0, CHxx_LOSE,
CHxx_TM_DRAW; win_ko, win_time, lose_time_ko, draw_time): the move list's 'Win pose' takes
only those that are wins, the rest are named for what they are.

Run with -v to print, for each character, the labels of the existing data this tool finds
wrong (a win pose that is a loss, an effect's strength the move cannot have).
"""
import glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')

CATEGORIES = ['Standing & movement', 'Crouching', 'Jumping', 'Dashing & flight', 'Guarding',
              'Normal attacks', 'Command normals', 'Throws', 'Special moves', 'Hyper combos',
              'Assists & team', None,   # the character's own groups go here
              'Taunt, intro & win', 'Getting hit', 'Knockdown & recovery',
              'Status (dizzy, burn, shock…)', 'Projectiles', 'Effects & particles']
STAND, CROUCH, JUMP, DASH, GUARD, NORMAL, CMD, THROW, SPECIAL, HYPER, TEAM, _, WIN, HIT, DOWN, \
    STATUS, PROJ, EFFECT = CATEGORIES

# ---- 3. the engine's animations: (category, name, [(group, animation)], source, note) ----
# pl_def.h names the groups; the numbers are what each routine passes to pl_char_set.
FLY_DIRS = ['up', 'up and back', 'back', 'down and back', 'down', 'down and forward', 'forward', 'up and forward']
SHARED = [
    (STAND, 'Stand', [(0, 0)], 'pl_act.c act_stand', None),
    (STAND, 'Stand (heavy armour)', [(0, 1)], 'pl_act.c act_stand', 'While a move gives heavy armour (armor_flag ARMOR_HEAVY).'),
    (STAND, 'Walk forward', [(0, 2)], 'pl_act.c act_walk', None),
    (STAND, 'Walk back', [(0, 3)], 'pl_act.c act_walk', None),
    (STAND, 'Walk forward (heavy armour)', [(0, 8)], 'pl_act.c act_walk', 'While a move gives heavy armour.'),
    (STAND, 'Walk back (heavy armour)', [(0, 9)], 'pl_act.c act_walk', 'While a move gives heavy armour.'),
    (STAND, 'Walk forward: stopping', [(0, 4)], 'pl_main.c act_walk', 'When the stick is let go mid-walk (Captain Commando and Servbot run code of their own).'),
    (STAND, 'Walk back: stopping', [(0, 5)], 'pl_main.c act_walk', 'When the stick is let go mid-walk (Captain Commando and Servbot run code of their own).'),
    (STAND, 'Step forward (before the fight)', [(0, 6)], 'pl_main.c act_walk', 'The short steps of the round start, when only walking is allowed (vs_sys ctrl_flag CTRL_WALK).'),
    (STAND, 'Step back (before the fight)', [(0, 7)], 'pl_main.c act_walk', 'The short steps of the round start, when only walking is allowed (vs_sys ctrl_flag CTRL_WALK).'),
    (STAND, 'Turn around', [(4, 0)], 'pl_act.c act_turn', None),
    (CROUCH, 'Crouch', [(3, 0), (3, 1), (3, 2)], 'pl_act.c act_crouch, act_crouching, act_stand_up', 'Going down, held, standing up.'),
    (CROUCH, 'Turn around (crouching)', [(4, 1)], 'pl_act.c act_crouch_turn', None),
    (JUMP, 'Neutral jump', [(1, 0), (1, 3)], 'pl_act.c act_jump, pl_land_set', 'The jump, then its landing.'),
    (JUMP, 'Forward jump', [(1, 1), (1, 4)], 'pl_act.c act_jump, pl_land_set', 'The jump, then its landing.'),
    (JUMP, 'Back jump', [(1, 2), (1, 5)], 'pl_act.c act_jump, pl_land_set', 'The jump, then its landing.'),
    (JUMP, 'Super jump (up)', [(1, 6)], 'pl_act.c act_sjump', None),
    (JUMP, 'Super jump (forward)', [(1, 7)], 'pl_act.c act_sjump', None),
    (JUMP, 'Super jump (back)', [(1, 8)], 'pl_act.c act_sjump', None),
    (JUMP, 'Falling (neutral)', [(1, 9)], 'pl_act.c jump_ret_set, act_fall', 'Back into the jump after a move in the air, or falling from no speed.'),
    (JUMP, 'Falling (forward)', [(1, 10)], 'pl_act.c jump_ret_set', 'Back into a forward jump after a move in the air.'),
    (JUMP, 'Falling (back)', [(1, 11)], 'pl_act.c jump_ret_set', 'Back into a back jump after a move in the air; also leaving on a tag.'),
    (DASH, 'Dash forward', [(2, 0)], 'pl_act.c act_dash', None),
    (DASH, 'Dash back', [(2, 1)], 'pl_act.c act_back_dash', None),
    (DASH, 'Flight: take-off', [(2, 4)], 'pl_fly.c fly_start_init', None),
    (DASH, 'Flight: take-off (rising)', [(20, 2), (20, 3)], 'pl_fly.c fly_start5', None),
    (DASH, 'Flying (still)', [(26, 1)], 'pl_act.c act_fly', None),
] + [(DASH, f'Flying {d}', [(26, 2 + k)], 'pl_fly.c fly_dir_set', 'fly_char_tbl: the stick held this way' + (', or let go' if d == 'forward' else '') + '.')
     for k, d in enumerate(FLY_DIRS)] + \
    [(DASH, f'Flying: stopping (from {d})', [(26, 10 + k)], 'pl_fly.c fly_stop_set', 'fly_stop_tbl' + ('; also from flying still.' if d == 'up' else '.'))
     for k, d in enumerate(FLY_DIRS)] + [
    (GUARD, 'Standing guard', [(5, 0), (5, 1), (5, 2)], 'pl_act.c act_guard; pl_main.c act_guard_start, act_guard_hold', 'Raising the guard, holding it, lowering it.'),
    (GUARD, 'Standing guard: blocking a hit', [(5, 3)], 'pl_dmg.c guard_char_set', None),
    (GUARD, 'Crouching guard', [(5, 4), (5, 5), (5, 6)], 'pl_act.c act_guard; pl_main.c act_guard_start, act_guard_hold', 'Raising the guard, holding it, lowering it.'),
    (GUARD, 'Crouching guard: blocking a hit', [(5, 7)], 'pl_dmg.c guard_char_set', 'Also a standing guard against a low attack.'),
    (GUARD, 'Air guard', [(6, 0), (6, 1)], 'pl_act.c act_air_guard; pl_main.c act_air_guard_start', 'Raising the guard, holding it.'),
    (GUARD, 'Air guard: blocking a hit', [(6, 2)], 'pl_dmg.c guard_char_set', None),
    (THROW, 'Breaking a throw (in the air)', [(13, 32)], 'pl_act.c act_escape', None),
    (THROW, 'Breaking a throw (on the ground)', [(13, 33)], 'pl_act.c act_escape', None),
    (TEAM, 'Tag in', [(24, 0)], 'pl_main.c act_change_tag_init', None),
    (TEAM, 'Variable counter: coming in', [(24, 1)], 'pl_main.c act_change_vcounter_init', None),
    (TEAM, 'Tag out: hopping off', [(24, 2)], 'pl_main.c act_change_out_bound', 'Then Falling (back) off the screen.'),
    (TEAM, 'Called as an assist: jumping in', [(24, 3)], 'pl_main.c act_change_call', None),
    (TEAM, 'Assist: leaving', [(24, 4)], 'pl_main.c act_change_assist_end', None),
] + [(HIT, f'Hit standing, upper body ({s})', [(13, k)], 'pl_dmg.c dm_char_set', 'A hit with its own strength (K_LV_MASK) that is not low.' if k == 0 else None)
     for k, s in enumerate('LMH')] + \
    [(HIT, f'Hit standing, lower body ({s})', [(13, 3 + k)], 'pl_dmg.c dm_char_set', 'A low hit (K_LOW), or one whose strength comes from its damage.' if k == 0 else None)
     for k, s in enumerate('LMH')] + \
    [(HIT, f'Hit crouching ({s})', [(13, 6 + k)], 'pl_dmg.c dm_char_set', None) for k, s in enumerate('LMH')] + \
    [(HIT, f'Hit in the air ({s})', [(13, 10 + k)], 'pl_dmg.c dm_air_char_set', 'Also the knock-out blow.' if k == 0 else None) for k, s in enumerate('LMH')] + [
    (HIT, 'Hit while lying down', [(13, 13)], 'pl_dmg.c dm_air', 'An attack that hits a knocked-down player (dm_no 24).'),
    (DOWN, 'Swept off the feet', [(13, 9)], 'pl_dmg.c dm_sweep', None),
] + [(DOWN, f'Knocked away: sent {d}', [(13, 16 + k)], 'pl_dm.c dm_blow_char_set', 'The rising part, picked by the angle of the knock-back (dm_dir).' if k == 0 else None)
     for k, d in enumerate(['straight up', 'up at an angle', 'level', 'down at an angle', 'straight down'])] + \
    [(DOWN, f'Knocked away: falling (sent {d})', [(13, 21 + k)], 'pl_dm.c dm_fall_char_set', 'The falling part, by the same angle.' if k == 0 else None)
     for k, d in enumerate(['straight up', 'up at an angle', 'level', 'down at an angle', 'straight down'])] + [
    (DOWN, 'Knocked down: hitting the floor', [(13, 26)], 'pl_dmg.c dm_down_set; pl_dm.c', 'Landing from a knock-back, and the start of a dizzy.'),
    (DOWN, 'Thrown: slammed down', [(13, 27)], 'pl_main.c caught_slam_fly', None),
    (DOWN, 'Blown away', [(13, 28)], 'pl_dmg.c dm_away, dm_piyo; pl_dm.c dm_bound_fly', 'Knocked far away, and knocked up into a dizzy.'),
    (DOWN, 'Bouncing off the floor', [(13, 29)], 'pl_dmg.c dm_bound; pl_dm.c dm_away_fly, dm_bound_hop', None),
    (DOWN, 'Air recovery', [(13, 30)], 'pl_act.c act_air_recover', 'Righting itself in the air after a knock-back; also a tag out from the air.'),
    (DOWN, 'Lying on the floor', [(13, 31)], 'pl_act.c act_down; pl_dm.c dm_dizzy_down', None),
    (DOWN, 'Snapped out (snapback)', [(13, 34)], 'pl_dm.c dm_snap_fly, dm_snap_down', None),
    (DOWN, 'Get up', [(17, 0)], 'pl_act.c act_get_up', 'Also the end of a dizzy (pl_dm.c dm_dizzy_wait).'),
    (DOWN, 'Get up: rolling forward', [(17, 2)], 'pl_act.c act_get_up', None),
    (DOWN, 'Get up: rolling back', [(17, 3)], 'pl_act.c act_get_up', None),
    (STATUS, 'Dizzy', [(14, 0)], 'pl_act.c act_dizzy', 'Also held by some catching shots (Tron, Ruby Heart, Shuma-Gorath, ...).'),
]
# entries of the engine's groups that no code reaches, and why
SHARED_UNREACHED = {(17, 1): 'act_get_up sets 1 and then 2 for a forward roll: 1 is never played'}


def abyss_ids(dec):
    """the characters ABYSS_CK (include/pl_def.h) names: every hit on them goes to pl_dmg.c
    abyss_damage instead of the reactions, and the throw checks (hit.c, pl_act.c) pass them by"""
    inc = os.path.join(dec, 'include')
    m = re.search(r'#define\s+ABYSS_CK\b[^\n]*', open(os.path.join(inc, 'pl_def.h'), encoding='utf-8', errors='replace').read())
    names = set(re.findall(r'PLB\d\(\s*(PL_\w+)\s*\)', m.group(0))) if m else set()
    ids = set()
    for k, v in re.findall(r'#define\s+(PL_\w+)\s+(0x[0-9A-Fa-f]+|\d+)', open(os.path.join(inc, 'fighter.h'), encoding='utf-8', errors='replace').read()):
        if k in names: ids.add(int(v, 0))
    return ids


# animations only code that never runs plays, whose items the move list doesn't already mark:
# Rogue's borrowed moves sit behind power_type checks, and power_set writes her own id back
# before any of them reads it (s_pl0a.c drain_move, sugah_rise, power_set)
NEVER_RUNS = {
    0x0A: ({(7, 3), (7, 4), (15, 3), (15, 4), (15, 5), (15, 6), (15, 9), (15, 10), (21, 18), (21, 20), (21, 26), (21, 27),
            (21, 33), (21, 34), (21, 37), (21, 38), (21, 40), (21, 41), (21, 48), (21, 49), (21, 53), (22, 5), (22, 10),
            (22, 11), (22, 12), (22, 14), (22, 15), (23, 4), (23, 5), (23, 7), (23, 8), (23, 9), (23, 10), (23, 11), (23, 12),
            (27, 13), (27, 14), (27, 15), (27, 16), (27, 17)},
           'Never runs in the game: only a borrowed move plays it, behind a power_type check that power_set\'s write-back of '
           'Rogue\'s own id keeps from passing.',
           {(7, 3): 'Charge (stolen from Juggernaut)', (7, 4): 'Crawl after the charge (stolen from Juggernaut)',
            (15, 3): 'Screw Piledriver throw (stolen from Zangief)'}),
}


# the reactions abyss_damage plays itself: abyss_dm_zuri, when a hit lands during one of his
# moves or is the knock-out blow (in his normal state or in the air the armour takes it). It never
# knocks him down or dizzies him, so the shared knockdown, dizzy and throw entries are left out
ABYSS_HITS = [(HIT, f'Hit during a move ({s})', [(13, k)], 'pl_dmg.c abyss_damage, abyss_dm_zuri',
               'Every hit goes to abyss_damage. In his normal state or in the air his armour takes it; '
               'a hit during one of his moves, or the knock-out blow, plays this by its strength.' if k == 0 else None)
              for k, s in enumerate('LMH')]
ABYSS_NO_REACTION = ('the reactions (pl_dmg.c dm_char_set, dm_air_char_set, dm_tbl) are never run for him: '
                     'ABYSS_CK sends every hit to abyss_damage, which plays only 13/0 to 13/2 and never knocks him down or dizzies him, '
                     'and the throw checks pass him by')
# the group a routine's animation goes in when nothing better is known
GROUP_CAT = {0: STAND, 1: JUMP, 2: DASH, 3: CROUCH, 4: STAND, 5: GUARD, 6: GUARD, 7: NORMAL, 8: NORMAL,
             9: NORMAL, 10: NORMAL, 11: NORMAL, 12: NORMAL, 13: HIT, 14: STATUS, 15: THROW, 16: HIT,
             17: DOWN, 18: WIN, 19: WIN, 20: CMD, 21: SPECIAL, 22: HYPER, 23: EFFECT, 24: TEAM,
             25: EFFECT, 26: DASH, 27: EFFECT}

# a character's own group for effects whose file or move matches: {id: [(regex, group)]}
CHAR_GROUPS = {
    0x10: [(r'Servbot', 'Servbots')],                       # Tron Bonne: the Servbots she throws and calls
    0x1c: [(r'\bRush\b|\bBeat\b', 'Rush & Beat')],           # Mega Man
    0x1d: [(r'\bRush\b|\bBeat\b', 'Rush & Beat')],           # Roll
    0x38: [(r'shl38_01', 'The Commandos')],                 # Captain Commando: Hoover, Ginzu and Mack
    0x34: [(r'drones?\b', 'Drones')],                       # Sentinel
}

# effect names the file headers can't give: {(id, effect file): name}
EFFECT_NAMES = {
    (0x00, 'shl00_01'): 'Shinkuu Hadouken beam',
    (0x00, 'pls00_01'): 'Shinkuu Hadouken: glow beside Ryu',
    (0x00, 'pls00_02'): 'Shinkuu Tatsumaki Senpuukyaku: whirlwind on the ground',
    (0x1e, 'shl1e_01'): 'Messatsu Gou Hadou beam',
}

SETTER_FILE = {}   # an effect setter's file, when its name doesn't say
LEVEL_RANK = {'L': 0, 'M': 1, 'H': 2, 'L/M': 0.5, 'M/H': 1.5, 'L/H': 0.7}


# ---------------------------------------------------------------- reading the data
def js_globals(path):
    """{name: value} of each window.NAME = <json> in a generated script"""
    if not os.path.exists(path): return {}
    t = open(path, encoding='utf-8').read(); out = {}; dec = json.JSONDecoder()
    for m in re.finditer(r'window\.(MVC2_\w+)\s*=\s*', t):
        try: out[m.group(1)] = dec.raw_decode(t, m.end())[0]
        except ValueError: pass
    return out


def load_char(cid):
    p = os.path.join(DOCS, 'sprites', f'PL{cid:02X}.js')
    if not os.path.exists(p): return None
    t = open(p, encoding='utf-8').read()
    d = json.JSONDecoder().raw_decode(t, t.index(']=') + 2)[0]
    return {'groups': d['groups'], 'next': {int(k): v[1] for k, v in d['anims'].items()},
            'caught': d.get('caught') or [], 'name': d['name'],
            'frames': {int(k): v[0] for k, v in d['anims'].items()}, 'sprites': d['sprites'], 'zoom': d.get('zoom') or []}


def pictures(C, p, marks):
    """The set of distinct pictures animation p shows (its own frames, without timing, order or
    repeats): each frame's sprite cells [x, y, part, flags, palette line] and zoom record, with
    its marks (bytes 0-1 cg_prm/cg_type, 16-17 cg_rival) when the character has an overlay that
    reads them (move_effects.js MVC2_OVERLAYS: Magneto's cape...)."""
    sp, zoom, out = C['sprites'], C['zoom'], set()
    for f in C['frames'].get(p, []):
        n = f[1] & 0x7fff; cells = sp[n] if n < len(sp) and sp[n] else []
        h = f[2]; z = int(h[26:28], 16)
        out.add((tuple(tuple(c[:5]) for c in cells), tuple(zoom[z]) if 0 < z < len(zoom) and zoom[z] else (),
                 (h[0:4], h[32:36]) if marks else None))
    return frozenset(out)


# ---------------------------------------------------------------- palette lines the code recolours
# ef_color_set(w, no, col, cnt) (pl_char.c) copies effect palettes col..col+cnt-1 into the
# player's palette lines no.. for as long as the move runs: what is drawn in those lines takes
# the effect palettes (file palette 48 + 8 * col_cnt + col, after the 48 colour lines and the 8
# status sets). An animation nothing plays has no move to do that for it, so it takes the lines
# of the played animations that draw the same pictures.
EF_CALL = re.compile(r'ef_color_set\(\s*(\w+)\s*,\s*(\d+)\s*,\s*([^,;]+?)\s*,\s*(\d+)\s*\)')
PARITY = re.compile(r'if\s*\(\s*(!?)\s*\(?\s*pl_w->pl_color\s*&\s*1\s*\)?\s*\)')


def eff_line(line):
    """the colour line a cell's palette line stands for: a line past a colour's 8 (Blackheart's
    23/10 has 26) is the same line of a palette further along the window, another player's
    (sprite.c: col_no * 16 + the cell's line), drawn here with the character's own"""
    return line if line < 8 else line & 7


def color_calls(body, fn):
    """[(line, [effect palette per colour LP..A2, None where the call doesn't apply], code)] of
    the ef_color_set calls in a function body, in code order; a colour test (pl_color & 1)
    before a call keeps it to the colours it holds for. Calls whose palette the colour alone
    doesn't give (a timer, a table) are left out."""
    out = []
    for m in EF_CALL.finditer(body):
        pre = body[:m.start()]; tests = list(PARITY.finditer(pre)); par = None
        if tests:
            t = tests[-1]; neg = bool(t.group(1))
            par = (0 if neg else 1) if 'else' not in pre[t.end():] else (1 if neg else 0)
        vals = []
        for c in range(6):
            e = m.group(3).replace('pl_w->pl_color', str(c)).replace('ew->pl_color', str(c))
            v = eval(e) if re.fullmatch(r'[\d\s+*()]+', e) else None
            vals.append(None if par is not None and c % 2 != par else v)
        if any(v is not None for v in vals):
            code = f"{fn}: ef_color_set({m.group(2)}, {m.group(3)}, {m.group(4)})"
            for k in range(int(m.group(4))):
                out.append((int(m.group(2)) + k, [None if v is None else v + k for v in vals], code))
    return out


def recolour_unsorted(cid, C, groups, used, unsorted, effects, dec):
    """Give each animation nothing plays the palette lines the game's code gives its pictures:
    u['lines'] {line: [file palette per colour LP..A2]} and u['lines_from'] (where they come
    from), for those the code recolours.

    1. a move's recolours: the ef_color_set calls of the routines its item names and those they
       call or list in a routine table (the character's own files), and of its effects (their
       palette calls, move_effects.js pal_expr); an effect also takes the recolours of the move
       that spawns it
    2. a played sprite takes a line's recolour when every played animation that draws it gives
       that line the same one
    3. an animation nothing plays takes, line by line, what its played sprites have, or else
       what the played sprites drawing the same sprite parts in that line have (the most of its
       cells); a line no played sprite draws in its own colours takes the recolour of the
       nearest played animation in the table that draws that line"""
    hx = f'{cid:02x}'; funcs = {}; tables = {}
    for p in [os.path.join(dec, 'src', f's_pl{hx}.c')] + sorted(glob.glob(os.path.join(dec, 'src', f'pls{hx}_*.c')) + glob.glob(os.path.join(dec, 'src', f'shl{hx}_*.c'))):
        if not os.path.exists(p): continue
        t = open(p, encoding='utf-8', errors='replace').read(); f = os.path.basename(p)
        for k, (b, _) in c_functions(t).items(): funcs[k] = (b, f)
        for m in re.finditer(r'(\w+)\s*\[\s*\w*\s*\]\s*(?:\)\s*\([^)]*\))?\s*=\s*\{([^;]*)\}\s*;', t):
            tables[m.group(1)] = set(re.findall(r'\b(\w+)\b', m.group(2)))
    edges = {}
    for k, (b, _) in funcs.items():
        toks = set(re.findall(r'\b(\w+)\b', b)); e = toks & set(funcs)
        for tb in toks & set(tables): e |= tables[tb] & set(funcs)
        edges[k] = e - {k}
    def recol(roots):
        seen, st, s = [], list(roots), set(roots)
        while st:
            f = st.pop(0); seen.append(f)
            for n in sorted(edges.get(f, ())):
                if n not in s: s.add(n); st.append(n)
        rc = {}
        for f in seen:
            for ln, vals, code in color_calls(funcs[f][0], f'{funcs[f][1]} {f}'):
                if ln in rc: rc[ln] = ([a if a is not None else b for a, b in zip(rc[ln][0], vals)], rc[ln][1])
                else: rc[ln] = (vals, code)
        return rc
    m = re.search(r'col_cnt_tbl\[\d*\]\s*=\s*\{([^}]*)\}', open(os.path.join(dec, 'src', 'pl_data_tbl.c'), encoding='utf-8', errors='replace').read())
    cnt = [int(x) for x in re.findall(r'-?\d+', m.group(1))] if m else []
    first = 48 + 8 * (cnt[cid] if cid < len(cnt) else 1)
    sp, frames = C['sprites'], C['frames']
    def offset(a):
        g, i = a
        return C['groups'][g][i] if g < len(C['groups']) and i < len(C['groups'][g] or []) else 0
    def sprites_of(a): return {f[1] & 0x7fff for f in frames.get(offset(a), [])}
    def cells(n): return (sp[n] if n < len(sp) else None) or []
    def lines_of(n): return {eff_line(c[4]) for c in cells(n)}

    # 1. each played animation's recolours, with the animation (and item) they are seen in
    arc = {}; played = set(); item_rc = {}
    def put(a, rc, src):
        d = arc.setdefault(a, {})
        for ln, (v, code) in rc.items():
            if ln in d and d[ln][0] != v: d[ln] = ('X', None, None)
            elif ln not in d: d[ln] = (v, code, src)
    for gi, g in enumerate(groups):
        for ii, it in enumerate(g['items']):
            rc = recol([t for t in re.findall(r'\b(\w+)\b', it['source']) if t in funcs])
            item_rc[(gi, ii)] = rc
            for a in it['anims']: played.add(tuple(a)); put(tuple(a), rc, it['name'])
    for u in used:
        for a in u['anims']:
            played.add(tuple(a))
            if 'item' in u: put(tuple(a), item_rc.get(tuple(u['item']), {}), groups[u['item'][0]]['items'][u['item'][1]]['name'])
    for e in effects:
        rc = {}
        for pa in e.get('player', []):
            for (gi, ii), r in item_rc.items():
                if pa in groups[gi]['items'][ii]['anims']:
                    for ln, v in r.items(): rc.setdefault(ln, v)
        for m in re.finditer(r'ef_color_set\(([^)]*)\)', e.get('pal_expr') or ''):
            for ln, vals, code in color_calls(f"ef_color_set( pl_w, {m.group(1)} )", e['effect']): rc.setdefault(ln, (vals, code))
        for a in e.get('anims', []): put(tuple(a), rc, e.get('name') or e['effect'])
    # 2. a played sprite's lines
    votes = {}
    for a in played:
        d = arc.get(a, {})
        for n in sprites_of(a):
            for ln in lines_of(n):
                v = d.get(ln)
                votes.setdefault(n, {}).setdefault(ln, {})[None if v is None else 'X' if v[0] == 'X' else tuple(v[0])] = (a, v)
    sprite_rc = {}
    for n, d in votes.items():
        for ln, vs in d.items():
            if len(vs) == 1:
                k, (a, v) = next(iter(vs.items()))
                if k and k != 'X': sprite_rc.setdefault(n, {})[ln] = (k, a, v[1], v[2])
    shown_plain = {ln for d in votes.values() for ln, vs in d.items() if None in vs}
    part_rc = {}
    for n, d in votes.items():
        for c in cells(n):
            ln = eff_line(c[4])
            if len(d.get(ln, {})) == 1: part_rc.setdefault((c[2], ln), set()).add(sprite_rc.get(n, {}).get(ln))
    order = sorted({(g, i) for g, row in enumerate(C['groups']) for i in range(len(row or []))})
    pos = {a: k for k, a in enumerate(order)}
    # 3. the animations nothing plays
    for u in unsorted:
        a = tuple(u['anim']); ns = sprites_of(a); res = {}
        for ln in sorted({ln for n in ns for ln in lines_of(n)}):
            tally = {}
            for n in ns:
                if n in votes:
                    if len(votes[n].get(ln, {})) == 1:
                        r = sprite_rc.get(n, {}).get(ln); tally.setdefault(r and r[0], [0, r])[0] += len(cells(n))
                    continue
                for c in cells(n):
                    if eff_line(c[4]) == ln and len(part_rc.get((c[2], ln), ())) == 1:
                        r = next(iter(part_rc[(c[2], ln)])); tally.setdefault(r and r[0], [0, r])[0] += 1
            how = 'pictures'
            if not tally and ln not in shown_plain:
                best = None
                for b in played:
                    for n in sprites_of(b):
                        r = sprite_rc.get(n, {}).get(ln)
                        if r and (best is None or abs(pos.get(b, 1e9) - pos[a]) < best[0]): best = (abs(pos.get(b, 1e9) - pos[a]), r)
                if best: tally[best[1][0]] = [1, best[1]]; how = 'nearest'
            if tally:
                k, (_, r) = max(tally.items(), key=lambda kv: kv[1][0])
                if k: res[ln] = ([None if v is None else first + v for v in k], r, how)
        if res:
            u['lines'] = {str(ln): v for ln, (v, _, _) in res.items()}
            ln, (v, r, how) = next(iter(res.items()))
            seen_in = f"{r[1][0]}/{r[1][1]} ({r[3]})"
            u['lines_from'] = (f"its pictures are drawn in {seen_in}, where {r[2]} recolours line {ln}" if how == 'pictures'
                               else f"no played animation draws its pictures and the game never shows line {ln} in its own colours: taken from the nearest played animation drawing that line, {seen_in} ({r[2]})")


# ---------------------------------------------------------------- reading the code
def c_functions(text):
    """{name: (body, comment before it)} of a C file's functions"""
    clean = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text, flags=re.S)
    clean = re.sub(r'"(\\.|[^"\\])*"', '""', clean)
    out = {}; depth = 0; i = 0; last = 0; start = None; name = None
    while i < len(clean):
        ch = clean[i]
        if ch == '{':
            if depth == 0:
                m = re.search(r'(\w+)\s*\(([^;{}()]|\([^()]*\))*\)\s*$', clean[last:i])
                name = m.group(1) if m and m.group(1) not in ('if', 'while', 'for', 'switch') else None
                start = i
                if name and '=' in clean[last:i][:m.start()]: name = None   # a table
                if name:
                    pre = text[max(0, last - 600):last + m.start()]
                    cm = [re.sub(r'\s+', ' ', x).strip(' *=-') for x in re.findall(r'/\*(.*?)\*/', pre, re.S)]
                    cm = [x for x in cm if re.search(r'[a-z]{3}', x)]
                    out[name] = (None, cm[-1] if cm else '')
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                if name: out[name] = (clean[start:i + 1], out[name][1])
                name = None; last = i + 1
        elif ch == ';' and depth == 0:
            last = i + 1
        i += 1
    return {k: v for k, v in out.items() if v[0]}


def header_comment(text):
    m = re.match(r'\s*/\*(.*?)\*/', text, re.S)
    return re.sub(r'\s+', ' ', m.group(1)).strip() if m else ''


ARTICLES = r'^(the|a|an|his|her|its|their|one|two|three|four|five|six|seven|eight|nine|ten|twelve|each|every|some|all|other|small|big|large)\s+'
NOUNS = {'copy': 'after-image', 'copies': 'after-images', 'double': 'double'}
VAGUE = re.compile(r'\b(kinds?|pictures?|works?|module|sprites?|animations?|things?)\b', re.I)
def effect_noun(head):
    """what an effect file's header says the effect is: 'fireball', 'Sonic Boom', 'optic blast'"""
    if not head: return ''
    m = re.match(r"(?:The (.+?) of )?([^'(:]+?)'s (.+?)(?: \((?:character|the character)[^)]*\))?(?::|,| \(|$)", head)
    if not m: return ''
    of, noun = m.group(1), m.group(3)
    if re.search(r'\b(that|which|of)\b', m.group(2)) or '(' in noun: return ''
    if of: noun = noun + ' ' + of
    noun = re.sub(r"^and [^']+'s ", '', noun)
    if re.match(r'(player )?((first|second|third|fourth|fifth) )?effects?( \d+)?$', noun):
        rest = head[m.end():].strip()
        if '):' in head[m.start(3):m.start(3) + 80]: rest = head[head.index('):', m.start(3)) + 2:].strip()
        elif ':' in rest[:60]: rest = rest[rest.index(':') + 1:].strip()
        rest = re.split(r'[,;.:]| which | that | while | when | as | until | where | for | from | by | on him| on her| in front| beside| round| over |\(', rest)[0]
        for _ in range(3): rest = re.sub(ARTICLES, '', rest.strip(), flags=re.I)
        rest = re.sub(r'\s+of (him|her|it|them|his|her|its)\b.*$', '', rest)
        noun = rest
    noun = re.split(r'\s(?:set|sets|that|which|who|is|are|stands?|flies|fly|rides?|drawn|put|made|sent|thrown|shown|held|left|in|on|at|with|to|of (?:his|her|its|the)|he|she|they|it|him|her|his|its)\b', ' ' + noun.strip())[0]
    noun = re.sub(r'\b(\w+teen|twenty|thirty|forty|fifty|sixty|hundred|\d+)\s+', '', noun.strip())
    noun = re.sub(r'\s+', ' ', noun).strip()
    noun = NOUNS.get(noun.lower(), noun)
    if VAGUE.search(noun) or len(noun.split()) > 4: return ''
    words = noun.split()
    return ' '.join(words[:5]) if 0 < len(words) <= 7 else ''


# ---------------------------------------------------------------- naming routines
WORDS = {'sp': '', 'atck': 'attack', 'nml': 'normal', 'j': 'air', 'sjump': 'super jump', 'catch': 'throw',
         'chouhatsu': 'taunt', 'appear': 'entrance', 'lose': 'loss', 'ko': 'KO', 'init': 'start',
         'move': '', 'set': '', 'ret': 'return', 'noki': 'back dash', 'upper': 'launcher', 'fly': 'flight',
         'zero': 'variable counter', 'gattai': 'team hyper combo', 'stand': 'standing', 'crouch': 'crouching',
         'p': 'punch', 'k': 'kick', 'lp': 'LP', 'mp': 'MP', 'hp': 'HP', 'lk': 'LK', 'mk': 'MK', 'hk': 'HK',
         'jhp': 'jumping HP', 'jhk': 'jumping HK', 'cpu': 'computer', 'dm': 'hit', 'fwd': 'forward',
         'tbl': '', 'sub': '', 'ck': 'check', 'jmp': '', 'e': '(alternative)', 'jp': 'jumping punch',
         'jk': 'jumping kick'}
def humanize(fn):
    t = [w for w in re.sub(r'^pl[0-9a-f]{2}_', '', fn).split('_') if w]
    out = []
    for w in t:
        w2 = WORDS.get(w, w)
        if w2 and (not out or out[-1] != w2): out.append(w2)
    s = ' '.join(out).strip() or fn
    return s[0].upper() + s[1:]


def routine_cat(fn, g):
    f = fn.lower()
    if 'chouhatsu' in f or 'taunt' in f: return WIN
    if re.search(r'appear|(^|_)win|lose|draw', f): return WIN
    if re.search(r't_kick|assist|zero|gattai|change|call', f): return TEAM
    if g in (15,) or re.search(r'catch|throw|nage', f): return THROW
    if re.search(r'(^|_)(dash|noki|fly|air_dash)', f) and g in (0, 1, 2, 26): return DASH
    if re.search(r'upper', f): return CMD
    return GROUP_CAT.get(g, EFFECT)


def merge_labels(lbls):
    """one label for variants that play the same: ['L, ground', 'H, ground'] -> 'ground'"""
    lbls = [l for l in lbls if l is not None]
    if len(lbls) <= 1: return lbls[0] if lbls else ''
    parts = []
    for l in lbls:
        toks = [t for t in re.split(r'[,\s]+', l) if t]
        lv = {c for t in toks if re.fullmatch(r'[LMH](/[LMH])*', t) for c in t.split('/')}
        parts.append((lv, ' '.join(t for t in toks if not re.fullmatch(r'[LMH](/[LMH])*', t))))
    forms = {f for _, f in parts}; lv = set().union(*(l for l, _ in parts))
    if len(forms) == 1:
        f = forms.pop(); st = '' if {'L', 'H'} <= lv or not lv else '/'.join(c for c in 'LMH' if c in lv)
        return ', '.join(x for x in (st, f) if x)
    if all(l == parts[0][0] for l, _ in parts):
        st = '' if {'L', 'H'} <= parts[0][0] or not parts[0][0] else '/'.join(c for c in 'LMH' if c in parts[0][0])
        fs = '' if forms in ({'ground', 'air'}, {'air', 'ground'}) else '/'.join(sorted(forms, key=lambda x: FORMS.index(x) if x in FORMS else 50))
        return ', '.join(x for x in (st, fs) if x)
    return ' / '.join(lbls)


FORMS = ['ground', 'standing', 'crouching', 'air', 'up', 'forward', 'back', 'miss', 'blocked/miss', 'blocked', 'hit',
         'blocked/hit', 'in place', 'roll forward', 'roll back']
def label_rank(lbl):
    """the order of a move's variants: ground before air, then light before heavy"""
    if not lbl: return (0, 0, 0, '')
    toks = [t for t in re.split(r'[,\s]+', lbl) if t]
    lv = next((LEVEL_RANK[t] for t in toks if t in LEVEL_RANK), 0)
    rest = ' '.join(t for t in toks if t not in LEVEL_RANK)
    form = FORMS.index(rest) if rest in FORMS else (FORMS.index(toks[-1]) if toks[-1] in FORMS else 50)
    return (1, form, lv, lbl)


# ---------------------------------------------------------------- one character
class Char:
    def __init__(self, cid, C, data, dec):
        self.cid = cid; self.C = C; self.data = data; self.dec = dec
        G = C['groups']
        self.at = lambda g, i: (G[g][i] if 0 <= g < len(G) and G[g] and 0 <= i < len(G[g]) else 0)
        self.first = {}   # pointer -> its first (g, i)
        for g, l in enumerate(G):
            for i, p in enumerate(l or []):
                if p and p not in self.first: self.first[p] = (g, i)
        self.items = []   # [{cat, name, anims, ptrs, source, note}]
        self.index = {}   # (cat, name) -> item
        self.home = {}    # pointer -> item it was first sorted into
        self.problems = []

    # -- items
    def item(self, cat, name, source, note=None):
        k = (cat, name)
        if k not in self.index:
            it = {'cat': cat, 'name': name, 'anims': [], 'ptrs': [], 'source': source, 'note': note}
            self.index[k] = it; self.items.append(it)
        it = self.index[k]
        if note and not it['note']: it['note'] = note
        if source and source not in it['source']: it['source'] = (it['source'] + '; ' if it['source'] else '') + source
        return it

    def put(self, it, g, i, after=None, only_new=False):
        p = self.at(g, i)
        if not p: return False
        if only_new and p in self.home: return False
        if p in it['ptrs']: return False
        if after is not None and after in it['ptrs']:
            k = it['ptrs'].index(after) + 1
            while k < len(it['ptrs']) and it['ptrs'][k] in self.cont_added: k += 1
            it['ptrs'].insert(k, p); it['anims'].insert(k, [g, i])
        else:
            it['ptrs'].append(p); it['anims'].append([g, i])
        self.home.setdefault(p, it)
        return True

    def add(self, cat, name, anims, source, note=None, only_new=False):
        anims = [(g, i) for g, i in anims if self.at(g, i)]
        if only_new: anims = [(g, i) for g, i in anims if self.at(g, i) not in self.home]
        if not anims: return None
        it = self.item(cat, name, source, note)
        for g, i in anims: self.put(it, g, i)
        return it


def build(cid, data, dec):
    C = load_char(cid)
    if not C: return None
    X = Char(cid, C, data, dec); X.cont_added = set()
    sid = str(cid); hx = f'{cid:02x}'
    moves = data['list'].get(sid, [])
    audit = data['audit'].get('chars', {}).get(sid, {})
    names = data['names'].get(sid, {'sp': {}, 'at': {}})

    # the character's code: functions, the special move table, the win pose names
    funcs = {}; files = {}; ctext = ''
    for f in [f's_pl{hx}.c']:
        p = os.path.join(dec, 'src', f)
        if os.path.exists(p):
            ctext = open(p, encoding='utf-8', errors='replace').read()
            for k, v in c_functions(ctext).items():
                funcs[k] = v; files[k] = f
    # the win routine's tables, where it has them: win_ko_tbl (the KO poses, picked at random)
    # and win_tbl by the round's end (0 KO win, 1 KO loss, 2 time-out win, 3 time-out loss, 4 draw)
    win_by_table = {}
    ko = re.search(r'win_ko_tbl\[\d*\]\s*=\s*\{([^}]*)\}', ctext); wt = re.search(r'win_tbl\[5\]\s*=\s*\{([^}]*)\}', ctext)
    if ko and wt:
        kov = {int(x) for x in re.findall(r'-?\d+', ko.group(1))}
        for k, v in enumerate(int(x) for x in re.findall(r'-?\d+', wt.group(1))):
            if v not in kov: win_by_table.setdefault(v, 'Win pose (time-out win)' if k == 2 else 'Losing or draw pose')
    sp_func = {}   # function -> special move number
    for k, (body, _) in funcs.items():
        if re.fullmatch(rf'pl{hx}_sp_atck', k):
            tm = re.search(r'\{([^{}]*)\}\s*;', body)
            if tm:
                for n, fn in enumerate(re.findall(r'(\w+)\s*,', tm.group(1))): sp_func.setdefault(fn, n)
    calls = {k: set(re.findall(r'\b(\w+)\b', b)) & set(funcs) - {k} for k, (b, _) in funcs.items()}
    reach_memo = {}
    def reach(r):
        if r not in reach_memo:
            seen = {r}; st = [r]
            while st:
                for n in calls.get(st.pop(), ()):
                    if n not in seen: seen.add(n); st.append(n)
            reach_memo[r] = seen
        return reach_memo[r]
    win_names = {}
    hp = os.path.join(dec, 'include', f'pl{hx}_def.h')
    if os.path.exists(hp):
        for k, v in re.findall(rf'#define\s+CH{hx.upper()}_(\w+)\s+(\d+)', open(hp, encoding='utf-8', errors='replace').read()):
            win_names.setdefault(int(v), k)
    def aud(key, g, i):
        return (audit.get(key, {}).get(str(g), {}) or {}).get(str(i)) or []
    def where_fns(g, i):
        return [w.split(' ', 1)[1] for w in aud('self', g, i) if ' ' in w and w.startswith('s_pl')]

    # ---- 3 (first, so the engine's moves are their animations' homes). the engine's own
    abyss = cid in abyss_ids(dec)
    for cat, name, anims, src, note in (SHARED if not abyss else
                                        [e for e in SHARED if e[0] not in (HIT, DOWN, STATUS) and not e[1].startswith('Breaking a throw')] + ABYSS_HITS):
        if name.endswith(': stopping') and cid in (0x38, 0x3A): continue   # their own walk-stop code
        it = X.add(cat, name, anims, src, note)
        if it and cat in (THROW, TEAM): it['late'] = True   # after the character's own
    caught = [i for i in X.C['caught'] if X.at(16, i)]
    for key in ('shared', 'opp'):
        caught += [int(i) for i in (data['audit'].get(key, {}).get('16') or {})]
    caught = sorted(set(i for i in caught if X.at(16, i)))
    if not abyss:
        X.add(HIT, 'Being thrown (held)', [(16, i) for i in caught], 'pl_dm.c catch_pos_set',
              'The poses a thrower puts this character in: its grip table (section 3 of its data) picks one each frame.', only_new=True)

    # ---- 1. the move list
    roots = {}   # function -> [items]
    def win_kind(g, i):
        """what a group 19 animation is when it is not a KO win pose, by the routines that set
        it, the win tables or the define naming it; None: a win pose"""
        fs = where_fns(g, i); fns = ' '.join(fs); dn = win_names.get(i, '') if g == 19 else ''
        if 'chouhatsu' in fns: return 'taunt'
        if g == 19 and i in win_by_table: return win_by_table[i]
        if any(re.search(r'win_(ko|init|set|move|time_ko|\d)|^win$|win\d', f) and not re.search(r'win_time$|win_time_(init|set)', f) for f in fs) or dn.startswith('WIN_KO'):
            return None
        lose = bool(re.search(r'lose', fns) or dn.startswith('LOSE')); draw = bool(re.search(r'draw', fns) or dn.startswith('TM_DRAW'))
        time_only = not re.search(r'lose_time_ko|lose_(ko|init|set)\b|lose_ko', fns)
        if lose and draw: return 'Losing or draw pose' + (' (time over)' if time_only else '')
        if lose: return 'Losing pose' + (' (time over)' if time_only and 'lose_time' in fns else '')
        if draw: return 'Draw pose (time over)'
        if re.search(r'win_time', fns) or dn.startswith('WIN_TIME'): return 'Win pose (time-out win)'
        return None
    shared_moves = re.compile(r'^pl_(act|main)\.c ')
    deferred = []   # moves whose animations the move list has wrong: added after the rest
    fixed = {}      # their animations in the move list -> the right ones (for the assists that copy them)
    for m in moves:
        sec, routine = m['section'], m.get('routine') or ''
        if sec in ('Movement', 'Team and assist') and shared_moves.match(routine): continue
        name = m['name']
        if sec == 'Movement':
            n = name.lower()
            cat = (WIN if re.search(r'entrance|win pose|taunt', n) else
                   DASH if re.search(r'dash|fl(y|ight)|teleport', n) else
                   JUMP if 'jump' in n else CROUCH if 'crouch' in n else
                   GUARD if 'guard' in n else STAND)
        elif sec == 'Other':
            g0 = m['anims'][0][0] if m['anims'] else 21
            cat = HYPER if g0 == 22 or 'hyper' in (m.get('note') or '').lower() else GROUP_CAT.get(g0, SPECIAL)
            if cat in (STAND, JUMP, HIT): cat = SPECIAL
        else:
            cat = {'Normals': NORMAL, 'Command normals': CMD, 'Throws': THROW, 'Special moves': SPECIAL,
                   'Hyper combos': HYPER, 'Team and assist': TEAM}.get(sec, SPECIAL)
        if routine.startswith('pl_') and '.c ' in routine: src = routine
        else: src = f's_pl{hx}.c ' + re.sub(r'^\w+: ', '', routine) if routine else f's_pl{hx}.c'
        note = m.get('note') or None
        vs = [v for v in (m.get('variants') or []) if v.get('anims')]
        vs.sort(key=lambda v: label_rank(v['label']))
        entries = []
        if name == 'Win pose':
            k = 0
            for v in (vs or [{'label': '', 'anims': m['anims']}]):
                kinds = [win_kind(g, i) for g, i in v['anims']]
                kind = next((x for x in kinds if x), None)
                if kind and kind.startswith('Win pose'):
                    entries.append((kind, v['anims'])); continue
                if kind:
                    X.problems.append(f"move_list 'Win pose' {v['label']} {v['anims']} is {kind if kind != 'taunt' else 'the taunt'} (s_pl{hx}.c {', '.join(where_fns(*v['anims'][0]))})")
                    if kind != 'taunt': entries.append((kind, v['anims']))
                    continue
                k += 1; entries.append((f'Win pose {k}', v['anims']))
        elif sec == 'Team and assist' and not vs:
            an = [tuple(a) for a in m['anims']]
            for k, v in fixed.items():
                if tuple(an[:len(k)]) == k: an = list(v) + an[len(k):]; break
            entries.append((name, an))
        elif vs:
            byp = {}   # variants that play the same animations share an item
            for v in vs:
                lbl = '' if re.match(r'^\d+/\d+', v['label']) else v['label']
                byp.setdefault(tuple(X.at(*a) for a in v['anims']), (v['anims'], []))[1].append(lbl)
            for an, lbls in byp.values():
                lbl = merge_labels(lbls)
                entries.append((f'{name} ({lbl})' if lbl else name, an))
        else:
            entries.append((name, m['anims']))
        # a check of the move list: is the animation it shows for the move one the move's
        # routines set? If not, and they set others, those are the move's
        root = re.sub(r'^\w+: ', '', routine).split(' ')[-1] if routine else ''
        mroots = [root] if root in funcs else [fn for fn, n in sp_func.items() if n == m.get('sp')]
        if mroots and sec not in ('Team and assist', 'Normals', 'Throws') and name != 'Win pose':
            wrong = []
            for nm, an in entries:
                if not an: continue
                g, i = an[0]; fs = where_fns(g, i)
                if g in (0, 1, 2, 3, 4, 5, 6, 13, 16, 17) or not fs: continue
                if not any(f in reach(r) for r in mroots for f in fs): wrong.append((g, i, fs))
            if wrong:
                mine = []
                for gs, d in audit.get('self', {}).items():
                    for is_, ws in d.items():
                        g, i = int(gs), int(is_)
                        if 7 <= g <= 12 or not X.at(g, i): continue
                        if any(w.split(' ', 1)[-1] in reach(r) for r in mroots for w in ws) and X.at(g, i) not in [X.at(*a) for a in mine]:
                            mine.append((g, i))
                mine.sort()
                for g, i, fs in wrong:
                    X.problems.append(f"move_list '{name}' shows {g}/{i}, which {', '.join(fs[:3])} sets, not {', '.join(mroots)}"
                                      + (f"; {', '.join(mroots)} sets {' '.join(f'{a}/{b}' for a, b in mine)}" if mine else ''))
                if mine:
                    fixed[tuple(map(tuple, m['anims']))] = mine
                    deferred.append((cat, name, mine, src, (note + ' ' if note else '') + f"The move list gives {' '.join(f'{a}/{b}' for a, b in m['anims'])}; the code ({', '.join(mroots)}) sets these."))
                    continue
        made = []
        for nm, an in entries:
            it = X.add(cat, nm, an, src, note)
            if it: made.append(it)
        if root and root in funcs and not re.search(r'_sp_(atck|assist|zero|gattai)$|_atck_set$', root) and made:
            roots.setdefault(root, []).append(made[0])
        elif m.get('sp') is not None and made and sec in ('Special moves', 'Hyper combos', 'Other', 'Movement'):
            for fn, n in sp_func.items():
                if n == m['sp']: roots.setdefault(fn, []).append(made[0])

    for cat, name, mine, src, note in deferred:
        free = [a for a in mine if X.at(*a) not in X.home]
        X.add(cat, name, free or mine, src, note)

    # ---- 2. the normals the move list leaves out
    for key, plays in (data['normals'].get(sid) or {}).items():
        r, pk, no = map(int, key.split('/'))
        btn = ['LP', 'MP', 'HP', 'LK', 'MK', 'HK'][pk * 3 + no]
        for j, (stick, g, i, rec) in enumerate(plays):
            sj = stick.startswith('super jump'); st = re.sub(r'^super jump ?', '', stick)
            nm = ('Super jump' if sj else ['Standing', 'Crouching', 'Jumping'][r]) + ' ' + (f'{st} + ' if st and j else '') + btn
            X.add(NORMAL if not (st and j) else CMD, nm, [(g, i)], f's_pl{hx}.c pl{hx}_atck_set', None, only_new=True)

    # ---- 4. the effects
    sp_num = {}   # plXX_sp_hadou -> its special move number (plXX_def.h)
    if os.path.exists(hp):
        for k, v in re.findall(rf'#define\s+(pl{hx}_sp_\w+)\s+(\d+)', open(hp, encoding='utf-8', errors='replace').read()):
            sp_num[k] = int(v)
    played_by = {}   # pointer -> [(special move number, variant label)] from the move list
    for m in moves:
        if m['section'] == 'Team and assist': continue
        for v in (m.get('variants') or [{'label': None, 'anims': m['anims']}]):
            for g, i in v['anims']:
                played_by.setdefault(X.at(g, i), []).append((m.get('sp'), v['label']))
    # move_effects.py runs a move at atck_level 0, 1 and 2 and calls them L, M and H; a special
    # move's strength is only ever 0 (a light button) or 1 (a heavy one: pl_com.c, pl_act.c)
    three = {e['move'] for e in data['effects'].get(sid, []) if re.search(r'\bM\b', e.get('when') or '')}
    def special_level(w):
        """move_effects' 'when' for a special move with the strengths it can really have; None: it can't happen"""
        m = re.match(r'^([LMH](?:/[LMH])*)\b\s*(.*)$', w)
        if not m: return w
        lv = []
        for c in m.group(1).split('/'):
            c = {'L': 'L', 'M': 'H'}.get(c)
            if c and c not in lv: lv.append(c)
        if not lv: return None
        return ('/'.join(lv) + (' ' + m.group(2) if m.group(2) else '')).strip()
    heads = {}
    def file_of(setter):
        """the effect file a setter is in: pls00_01_set -> pls00_01; Shl38_set -> where it is defined"""
        m = re.match(r'(pls|shl)[0-9a-f]{2}_[0-9a-f]{2}', setter)
        if m: return m.group(0)
        if setter not in SETTER_FILE:
            SETTER_FILE[setter] = setter
            for p in glob.glob(os.path.join(dec, 'src', f'*{hx}_*.c')):
                if re.search(rf'^[\w \t\*]*\b{re.escape(setter)}\s*\([^;]*$', open(p, encoding='utf-8', errors='replace').read(), re.M):
                    SETTER_FILE[setter] = os.path.basename(p)[:-2]; break
        return SETTER_FILE[setter]
    def head_of(f):
        if f not in heads:
            p = os.path.join(dec, 'src', f + '.c')
            heads[f] = header_comment(open(p, encoding='utf-8', errors='replace').read()) if os.path.exists(p) else ''
        return heads[f]
    def char_group(text):
        for rx, grp in CHAR_GROUPS.get(cid, []):
            if re.search(rx, text): return grp
        return None
    def effect_name(f, move):
        """(name, tags): 'Hadouken fireball', ['in the air']"""
        tags = []
        base = re.sub(r'\s*\((hyper|level 3 hyper|the shared code|[^()]*hyper[^()]*|\w+_\w+)\)$', '', move or '').strip()
        base = re.sub(r',? as an assist$', '', base)
        pm = re.match(r'^(.+?) \((ground|air|in the air|L|H)\)$', base)
        if pm: base = pm.group(1); tags.append('air' if pm.group(2) == 'in the air' else pm.group(2))
        if re.match(r'every frame', base, re.I): base = ''
        if re.match(r'^pl[0-9a-f]{2}_\w+$', base): base = humanize(base)
        if base.endswith(' in the air'): base = base[:-11]; tags.append('in the air')
        base = base[:1].upper() + base[1:]
        if (cid, f) in EFFECT_NAMES: return EFFECT_NAMES[(cid, f)], tags
        noun = effect_noun(head_of(f))
        if not noun: return (f'{base} effect' if base else f'Effect ({f})'), tags
        if not base: return noun[0].upper() + noun[1:], tags
        if base.lower() in noun.lower(): return noun[0].upper() + noun[1:], tags
        caps = re.findall(r'(?<!^)\b[A-Z][\w-]+', noun)
        if any(c.lower() not in base.lower() for c in caps): return f'{base} effect', tags   # another move's
        if noun.split()[0].lower().rstrip('s') in [w.lower().rstrip('s') for w in base.split()]: return base, tags
        lw = set(w.lower() for w in re.findall(r'[\w-]+', base)); nw = [w.lower() for w in re.findall(r'[\w-]+', noun)]
        if nw and all(w in lw for w in nw): return base, tags
        if lw & set(nw) and noun[0].isupper(): return noun, tags
        return f'{base} {noun}', tags
    sp_name = {}   # special move number -> its name in the move list
    for m in moves:
        if m.get('sp') is not None and m['section'] != 'Team and assist': sp_name.setdefault(m['sp'], m['name'])
    def move_name(e):
        """the move list's name of the move that makes an effect, else move_effects' own"""
        sp = sp_num.get(e['move'])
        if sp in sp_name: return sp_name[sp]
        n = re.sub(r'\s*\((assist|hyper|level 3 hyper)\)$', '', e.get('name', ''))
        if re.fullmatch(r'\w+_\w+', n): n = humanize(n)
        n = re.sub(r'^Stand ', 'Standing ', re.sub(r'^Crouch ', 'Crouching ', re.sub(r'^Jump ', 'Jumping ', n)))
        return n[:1].upper() + n[1:]
    bad_level = 0
    for e in data['effects'].get(sid, []):
        an = [tuple(x) for x in e.get('anims') or []]; hit = [tuple(x) for x in e.get('hit_anims') or []]
        if not an and not hit: continue
        f = file_of((e.get('file') or e['effect']).replace('.c', ''))
        sp = sp_num.get(e['move'])
        nm, tags = effect_name(f, '' if e.get('engine') else move_name(e))
        # the strength or form: the move list's variant that plays the player's animation
        lbl = None; found = False; other = False
        for g, i in e.get('player') or []:
            for s2, l2 in played_by.get(X.at(g, i), []):
                if sp is None or s2 == sp:
                    found = True
                    if l2 and not re.match(r'^\d+/', l2): lbl = l2
                elif s2 is not None: other = True
            if found: break
        w = e.get('when')
        if not found and other and sp is not None and e['move'] in three and re.match(r'^[LMH/]*H\b', w or ''):
            X.problems.append(f"move_effects {e['move']} {f} 'when: {w}' starts on {e.get('player')}, another move's animation: a case the move cannot reach")
            continue
        if lbl is None and w:
            if sp is not None and e['move'] in three:
                w2 = special_level(w)
                if w2 != w: bad_level += 1
                if w2 is None: continue
                w = w2
            lbl = w
        tags = tags + ([lbl] if lbl else [])
        name = nm + (f" ({', '.join(tags)})" if tags else '')
        projectile = bool(e.get('spd')) or bool(hit) or bool(re.search(r'\bhits?\b', e.get('note') or ''))
        hd = head_of(f)
        if re.match(r'(Win pose|Entrance|Taunt|Losing|Draw)', nm): projectile = False
        cat = char_group(f + ' ' + hd.split(':', 1)[-1] + ' ' + nm) or (PROJ if projectile else EFFECT)
        cat = next((c for c, n in X.index if n == name and c in (PROJ, EFFECT)), cat)
        note = re.sub(r'^.*?\):\s*', '', hd)[:240] if hd else None
        it = X.add(cat, name, an + hit, f'{f}.c' + (f' (from {e["routine"]})' if e.get('routine') else ''), note)
        if it:
            it['base'] = nm; it['tags'] = tags
            if projectile and it['cat'] == EFFECT:   # one case of it hits or flies: a projectile
                del X.index[(EFFECT, name)]; it['cat'] = PROJ; X.index[(PROJ, name)] = it
    if bad_level:
        X.problems.append(f"move_effects: {bad_level} effect runs label a special move's strengths L/M/H (atck_level 0/1/2); a special's is 0 or 1, so its M is the H button and its H never happens")

    # ---- 5. the sequences the move list does not have
    seq_cat = {'15': THROW, '18': WIN, '19': WIN, '20': CMD, '21': SPECIAL, '22': HYPER}
    def flat(steps):
        o = []
        for x in steps:
            if isinstance(x, list): o.append(tuple(x[:2]))
            elif 'hold' in x: o.append(tuple(x['hold'][:2]))
            elif 'rep' in x: o += flat(x['rep'])
            else:
                for q in x['opts']: o += flat(q)
        return o
    for key, seqs in (data['seq'].get(sid) or {}).items():
        for s in seqs:
            for v in s['variants']:
                st = flat(v['steps'])
                if all(X.at(g, i) in X.home or not X.at(g, i) for g, i in st): continue
                # the item that already has the most of it, else a new one
                best = max(X.items, key=lambda it: sum(X.at(g, i) in it['ptrs'] for g, i in st), default=None)
                if best and any(X.at(g, i) in best['ptrs'] for g, i in st):
                    prev = None
                    for g, i in st:
                        p = X.at(g, i)
                        if p in best['ptrs']: prev = p; continue
                        if p and p not in X.home: X.put(best, g, i, after=prev); prev = p
                else:
                    lbl = v['label'] if v['label'] and not re.match(r'^\d+/', v['label']) else ''
                    nm = re.sub(r'\s*\((hyper|level 3 hyper)\)$', '', s['name'])
                    X.add(seq_cat.get(str(key), SPECIAL) if 'hyper' not in s['name'] else HYPER, f'{nm} ({lbl})' if lbl else nm,
                          st, f's_pl{hx}.c', None, only_new=True)

    # ---- 6. what animations go on to
    def follow():
        grew = True
        while grew:
            grew = False
            for p, it in list(X.home.items()):
                q = p; seen = set()
                while q and q not in seen:
                    seen.add(q); nx = X.C['next'].get(q, 0)
                    if nx and nx in X.first and nx not in X.home:
                        X.cont_added.add(nx)
                        X.put(it, *X.first[nx], after=q); grew = True
                    q = nx
    follow()

    # ---- 7. the character's own code
    def map_routine(fn):
        """the item of the move whose routine runs fn, when one move's does"""
        cands = [(len(reach(r)), r) for r in roots if fn in reach(r)]
        if not cands: return None
        cands.sort()
        best = [r for n, r in cands if n == cands[0][0]]
        its = {id(it): it for r in best for it in roots[r]}
        return list(its.values())[0] if len(its) == 1 else None
    NORMAL_CASE = ('A case of a normals routine that the button data leaves out: the routine picks '
                   'it by a held direction, the distance to the opponent, a chain or a state of the '
                   'character.')
    def place_routine(fns, extra=None):
        fn, gg, ii = fns[0]
        it = None
        for f2, g2, i2 in fns:
            it = map_routine(f2)
            if it: fn, gg, ii = f2, g2, i2; break
        if it:
            X.put(it, gg, ii)
            return
        wk = win_kind(gg, ii) if gg == 19 else None
        if wk == 'taunt': wk = 'Taunt'
        if gg == 19 and not wk and re.search(r'win', fn): wk = f'Win pose ({humanize(fn).lower()})'
        sp = next((sp_func[r] for r in sp_func if fn in reach(r)), None)
        spname = names.get('sp', {}).get(str(sp)) if sp is not None else None
        if wk: name, cat = wk, WIN
        elif spname and not re.search(r'appear|win|lose|draw', fn):
            cat = HYPER if gg == 22 or 'hyper' in spname else SPECIAL if gg in (21, 23, 25, 27) or gg < 7 else routine_cat(fn, gg)
            base = re.sub(r'\s*\((hyper|level 3 hyper)\)$', '', spname)
            base = base[0].upper() + base[1:]
            name = f'{base}: {humanize(fn).lower()}' if humanize(fn).lower() not in base.lower() else base
        else:
            cat = routine_cat(fn, gg); name = humanize(fn)
            if cat == THROW and 'throw' not in name.lower(): name += ' (throw)'
            if cat == WIN and re.search(r'appear', fn): name = 'Entrance' + ('' if name.lower() in ('entrance', 'entrance start') else f' ({name.lower()})')
        cmt = funcs.get(fn, (None, ''))[1]
        it = X.add(cat, name, [(gg, ii)], f'{files.get(fn, f"s_pl{hx}.c")} {fn}',
                   (cmt + '. ' if cmt and not cmt.endswith('.') else cmt + ' ' if cmt else '') + (extra or 'Which button or case plays it was not worked out.'))
    held = []
    for p, (g, i) in sorted(X.first.items(), key=lambda kv: kv[1]):
        if p in X.home: continue
        fns = []
        for gg, ii in [(gg, ii) for gg, l in enumerate(X.C['groups']) for ii, q in enumerate(l or []) if q == p]:
            fns += [(fn, gg, ii) for fn in where_fns(gg, ii) if fn not in [x[0] for x in fns]]
        if not fns: continue
        # the normals' groups: the button data (MVC2_NORMALS, from running the code) decides
        # them first, and the audit can pair a group with the wrong number there. A normals
        # routine's own setter is held back, not dropped: the button run presses each button
        # once, so it misses the cases a routine picks by a held direction, the range, a chain
        # or a state (Doom's down+j.HK, Dhalsim's far normals, Captain America's shieldless HP)
        if data['normals'].get(sid):
            kept = [x for x in fns if not (7 <= x[1] <= 12 or x[1] == 20) or x[0] not in reach(f'pl{hx}_atck_set')]
            if not kept:
                held.append((p, fns)); continue
            fns = kept
        place_routine(fns)
    follow()
    # what the button data and the other code left of the held-back normals' setters
    for p, fns in held:
        if p not in X.home: place_routine(fns, NORMAL_CASE)
    follow()

    # ---- 8. the effects' own code
    for p, (g, i) in sorted(X.first.items(), key=lambda kv: kv[1]):
        if p in X.home: continue
        ws = []
        for gg, l in enumerate(X.C['groups']):
            for ii, q in enumerate(l or []):
                # an effect's file that the audit lists under the character's own code counts too
                if q == p: ws += [(w, gg, ii) for w in aud('effect', gg, ii) + [w for w in aud('self', gg, ii) if re.match(r'(pls|shl)', w)]]
        if not ws: continue
        w, gg, ii = ws[0]
        f = w.split('.c')[0]
        spawned = [e for e in data['effects'].get(sid, []) if (e.get('file') or e['effect']).startswith(f) and not e.get('engine')]
        mv = move_name(spawned[0]) if spawned else ''
        nm, tags = effect_name(f, mv)
        if tags: nm += f" ({', '.join(tags)})"
        hd = head_of(f)
        projectile = bool(re.search(r'\bhits?\b|\bflies\b|\bshot\b|\bthrown\b', hd))
        cat = char_group(f + ' ' + hd.split(':', 1)[-1] + ' ' + nm) or (PROJ if projectile else EFFECT)
        X.add(cat, nm, [(gg, ii)], w, re.sub(r'^.*?\):\s*', '', hd)[:220] if hd else None)
    follow()

    # ---- unsorted
    unk = {}
    for u in data['audit'].get('unknown', {}).get(sid, []) + data['audit'].get('unknown', {}).get('shared', []):
        if u.get('g') is not None: unk.setdefault(u['g'], []).append(u)
    unexplained = {X.at(g, i) for g, i in data['unexplained'].get(sid, [])}
    unsorted = []
    for p, (g, i) in sorted(X.first.items(), key=lambda kv: kv[1]):
        if p in X.home: continue
        if (g, i) in SHARED_UNREACHED: why = SHARED_UNREACHED[(g, i)]
        elif abyss and g in (13, 14, 16, 17): why = ABYSS_NO_REACTION
        elif g == 16: why = "no thrower's grip table puts this character in it, and no code sets it"
        elif g in unk and not (g == 16 and caught):
            u = unk[g][0]; fn = u['where'].split(' ')[-1]
            mv = map_routine(fn) if u['where'].startswith('s_pl') else None
            what = mv['name'] if mv else effect_noun(head_of(u['where'].split('.c')[0])) if re.match(r'(pls|shl)', u['where']) else ''
            why = f"not found in the code; {u['where']}{' (' + what + ')' if what else ''} sets group {g} with a number not worked out ({u['expr']})"
        elif p in unexplained: why = 'not played by any code path found (no move, effect or other code the tools read plays it, nor runs on into it)'
        else: why = 'not played by any code path found'
        u = {'anim': [g, i], 'state': 'undetermined' if why.startswith('not found in the code;') else 'unused', 'why': why}
        if (g, i) in SHARED_UNREACHED or why == ABYSS_NO_REACTION: u['ref'] = 'code'
        unsorted.append(u)
    # the hand-read verdicts (tools/anim_verdicts.json): played ones leave unsorted for used
    H = data['verdicts'].get(sid, {})
    for k in ('unused', 'undetermined'):
        for v in H.get(k, []):
            for u in unsorted:
                if u['anim'] == v['anim']:
                    u['state'] = k; u['why'] = v['text'] + (f" ({v['code']})" if v.get('code') else '')
                    if v.get('ref'): u['ref'] = v['ref']
                    else: u.pop('ref', None)
    used_at = {X.at(g, i) for v in H.get('used', []) for g, i in v['anims']}
    unsorted = [u for u in unsorted if X.at(*u['anim']) not in used_at]
    # a duplicate: the same pictures as another animation of the character (a played one first,
    # else an earlier unsorted one)
    marks = bool(data['overlays'].get(sid))
    un = {X.at(*u['anim']) for u in unsorted}
    pics = {p: pictures(X.C, p, marks) for p in X.first}
    order = sorted(X.first, key=lambda p: (p in un, X.first[p]))
    for u in unsorted:
        p = X.at(*u['anim'])
        for q in order:   # the played ones, then the unsorted ones before it
            if q == p: break
            if pics[q] == pics[p]: u['dup'] = list(X.first[q]); break

    # ---- out, in the fixed order of the groups
    cats = [c for c in CATEGORIES if c]
    own = []
    for it in X.items:
        if it['cat'] not in cats and it['cat'] not in own: own.append(it['cat'])
    order = []
    for c in CATEGORIES:
        if c is None: order += own
        else: order.append(c)
    # effect items of one effect whose cases play the same animations: one item, 'L/H'
    for it in list(X.items):
        if 'base' not in it or not it['anims']: continue
        for o in X.items:
            if o is it or o.get('base') != it['base'] or o['cat'] != it['cat'] or not o['anims']: continue
            if o['ptrs'] == it['ptrs'] and len(o['tags']) == len(it['tags']) and o['tags'][:-1] == it['tags'][:-1]:
                if o['tags'] and it['tags']:
                    a, b = it['tags'][-1], o['tags'][-1]
                    it['tags'][-1] = a if b in a.split('/') else f'{a}/{b}'
                it['name'] = it['base'] + (f" ({', '.join(it['tags'])})" if it['tags'] else '')
                o['anims'] = []
    for it in X.items:
        if it.get('tags') and it['tags'][-1] in ('L/H', 'H/L', 'L/M/H', 'ground/air', 'air/ground'):
            it['tags'] = it['tags'][:-1]
            it['name'] = it['base'] + (f" ({', '.join(it['tags'])})" if it['tags'] else '')
    # two items of a group that play the same animations, under one move's name ('Captain Fire
    # (L, air)' and 'Captain Fire in the air (L)'): the second goes
    def base_of(n):
        b = n.partition(' (')[0]
        return b[:-11] if b.endswith(' in the air') else b
    for k, it in enumerate(X.items):
        if not it['anims'] or it['cat'] == TEAM: continue
        for o in X.items[k + 1:]:
            if o['cat'] == it['cat'] and o['ptrs'] == it['ptrs'] and o['anims'] and base_of(o['name']) == base_of(it['name']):
                o['anims'] = []
    groups = []
    for c in order:
        its = [it for it in X.items if it['cat'] == c and it['anims']]
        its.sort(key=lambda it: it.get('late', False))
        if not its: continue
        out = []
        for it in its:
            o = {'name': it['name'], 'anims': it['anims'], 'source': it['source']}
            if it['note']: o['note'] = it['note']
            nr = NEVER_RUNS.get(cid)
            if nr and all(tuple(a) in nr[0] for a in it['anims']) and 'never runs' not in it['name']:
                nm = nr[2].get(tuple(it['anims'][0]), it['name'])
                o['name'] = nm[:-1] + ', never runs)' if nm.endswith(')') and tuple(it['anims'][0]) in nr[2] else nm + ' (never runs)'
                o['note'] = nr[1] + (' ' + it['note'] if it['note'] else '')
            out.append(o)
        groups.append({'name': c, 'items': out})
    used = []
    for v in H.get('used', []):
        o = {'anims': v['anims'], 'kind': v['kind'], 'text': v['text'], 'code': v['code']}
        at = [(a, b) for a, gr in enumerate(groups) for b, it in enumerate(gr['items']) if it['name'] == v.get('item')]
        if v.get('item') and not at: X.problems.append(f"verdicts: no item named {v['item']!r}")
        if at: o['item'] = list(at[0])
        elif v.get('with'): o['with'] = v['with']
        used.append(o)
    recolour_unsorted(cid, C, groups, used, unsorted, data['effects'].get(sid, []), dec)
    sorted_n = len(X.home) + len({p for p in used_at if p not in X.home})
    out = {'groups': groups, 'used': used, 'unsorted': unsorted}
    if abyss: out['no_shared'] = [13, 14, 16, 17]   # the engine's reactions never run for him
    return out, X.problems, (sorted_n, len(unsorted))


HEADER = '''/* Every animation of each character, sorted the way a player thinks of the character: what
   docs/moves.html's animation list shows. GENERATED by tools/anim_groups.py: do not edit. Read
   from the NAOMI decompilation of Marvel vs. Capcom 2 (github.com/gibletto/mvc2-naomi-dc): the
   engine's acts (src/pl_act.c, pl_main.c, pl_dmg.c, pl_dm.c, pl_fly.c and include/pl_def.h),
   each character's code (src/s_plXX.c) and effects (src/plsXX_YY.c, shlXX_YY.c), with the
   data of move_list.js, move_sequences.js, move_effects.js and anim_audit.js.

   MVC2_ANIM_GROUPS[character id] = {
     groups: [ { name, items: [ { name, anims, source, note? } ] } ]
       name     the group: Standing & movement, Crouching, Jumping, Dashing & flight, Guarding,
                Normal attacks, Command normals, Throws, Special moves, Hyper combos,
                Assists & team, a character's own (Servbots, Drones ...), Taunt, intro & win,
                Getting hit, Knockdown & recovery, Status (dizzy, burn, shock…), Projectiles,
                Effects & particles; those with no items are left out
       items    in move list order: light before heavy, ground before air
         name   what it is: 'Hadouken (L)', 'Hit crouching (H)', 'Hadouken fireball (L)'
         anims  [group, animation] in the order the game plays them, each animation once
         source the code that plays it ('pl_act.c act_walk', 's_pl00.c sp_hadou', 'shl00_00.c')
         note   what the code says of it, or a case it needs
     used: [ { anims, kind, text, code, item?, with? } ]   animations the game plays that the
       sorting can't place, read by hand from the code (tools/anim_verdicts.json)
         kind   move, effect, win, intro, throw, assist, system, shared (same frames as a
                played entry)
         text   where and how the game plays them; code: the routine
         item   [group index, item index] of the move that plays them; else with: the played
                [group, animation] they are shown with
     unsorted: [ { anim: [group, animation], state, why, ref?, dup? } ]   the animations nothing plays:
       state 'unused', or 'undetermined' when a number worked out in a match might reach it;
       ref 'code': an unused one some code would set, in a case that never comes up in the game
       (a store overwritten before it shows, a reaction the character never runs, a hand verdict
       marked so); without it, nothing in the code names it
       dup: the animation it duplicates (the same pictures, whatever the timing or order)
       lines: {palette line: [file palette per colour LP..A2]}, the colours the game's code gives
       its pictures where it plays them (ef_color_set); lines_from: where they come from
     no_shared: the groups whose shared engine code never runs for this character (Abyss: his
       hits go to abyss_damage), so the move viewer leaves the shared audit out for them
   }
   An animation several moves play is in each of their items. Used by moves.html. */
'''


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    verbose = '-v' in sys.argv
    if not args or not os.path.isdir(os.path.join(args[0], 'src')):
        sys.exit(__doc__)
    dec = args[0]
    out_path = args[1] if len(args) > 1 else os.path.join(DOCS, 'anim_groups.js')
    seqs = js_globals(os.path.join(DOCS, 'move_sequences.js'))
    hand = js_globals(os.path.join(DOCS, 'move_sequences_hand.js'))
    eff = js_globals(os.path.join(DOCS, 'move_effects.js'))
    seq = seqs.get('MVC2_SEQUENCES', {})
    for cid, secs in (hand.get('MVC2_SEQUENCES') or {}).items():
        for k, v in secs.items(): seq.setdefault(cid, {})[k] = v
    data = {
        'list': js_globals(os.path.join(DOCS, 'move_list.js')).get('MVC2_MOVE_LIST', {}),
        'normals': seqs.get('MVC2_NORMALS', {}), 'seq': seq,
        'effects': eff.get('MVC2_EFFECTS', {}), 'overlays': eff.get('MVC2_OVERLAYS', {}), 'unexplained': eff.get('MVC2_EFFECTS_UNEXPLAINED', {}),
        'audit': js_globals(os.path.join(DOCS, 'anim_audit.js')).get('MVC2_ANIM_AUDIT', {}),
        'names': js_globals(os.path.join(DOCS, 'move_names.js')).get('MVC2_MOVE_NAMES', {}),
        'verdicts': json.load(open(os.path.join(ROOT, 'tools', 'anim_verdicts.json'), encoding='utf-8')),
    }
    index = js_globals(os.path.join(DOCS, 'sprites', 'index.js')).get('MVC2_SPRITE_INDEX', [])
    if not index: sys.exit('docs/sprites/index.js is missing: run python tools/sprite_dump.py first')
    out = {}; tot = [0, 0]
    for cid, name in index:
        r = build(cid, data, dec)
        if not r: continue
        out[str(cid)], probs, (s, u) = r
        tot[0] += s; tot[1] += u
        print(f'{cid:2} {name:18} {s:4} sorted {u:4} unsorted')
        if verbose:
            for p in probs: print('     ', p)
    with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(HEADER)
        f.write('window.MVC2_ANIM_GROUPS=' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'{tot[0]} sorted, {tot[1]} unsorted; wrote {os.path.relpath(out_path, ROOT)}')


if __name__ == '__main__':
    main()
