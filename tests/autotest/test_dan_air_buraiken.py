"""Dan's air Hisshou Buraiken (dan_air_buraiken, tools/dan_air_buraiken.py): Dan on point
against Ryu. Down, down-back, back + LK+HK in a jump is the hyper combo on the feature's
build, and the air Dankuukyaku on the original game.
"""
from dsl import test, METER_LEVEL

SP_TYPE = 0x1E9          # pl_sp_type: 12 the air Buraiken, 13 the air Dankuukyaku
N_SUPER = 29             # act_st of a hyper combo
STANCE, DOWN = 0x1F9, 3  # pl_stance; STANCE_DOWN, lying
JBURAIKEN, JDANKU = 12, 13
GROUND = 5               # pl23_sp_buraiken
AIR_CLOSE = 50           # demo: the gap for the cr.HP (the push boxes stop them at 80)
AIR_LK = 110             # demo: j.LP pressed once Dan has risen to this far below Ryu
AIR_GAP = 2              # demo: frames from the j.LP hitting to pressing LK


def watch(s):
    s.watch('w', act=s.pt[0].act, sp=s.pt[0].field(SP_TYPE), r2=s.pt[0].r2, y=s.pt[0].y,
            hp=s.pt[1].health, bars=f'u8(0x{METER_LEVEL:08X})',
            bg=s.pt[0].field(0x327, 's8'), dflag=s.pt[0].field(0x3F9),
            ract=s.pt[1].act, combo=s.pt[1].field(0x270, 's16'), ry=s.pt[1].y, rx=s.pt[1].x,
            stance=s.pt[1].field(STANCE))


def rows(r):
    return [d for _, _, d in r.watches.get('w', [])]


def in_move(r, sp):
    return any(d['act'] == N_SUPER and d['sp'] == sp for d in rows(r))


def last_hit_row(r):
    """The row of the last health drop."""
    rs, last = rows(r), None
    for a, b in zip(rs, rs[1:]):
        if b['hp'] < a['hp']:
            last = b
    return last


def air_buraiken(s, shots=True, guard=False):
    """Down, down-back, back, then up-forward to jump, both kicks just after take-off:
    the move holds Dan at that height, low enough to reach a standing Ryu. guard: Ryu
    holds a standing guard from the end of the hyper's flash."""
    watch(s)
    s.p1.seq([(2, [], 2), (1, [], 2), (4, [], 2), (9, [], 4), (9, ['LK', 'HK'], 3), (5, [], 1)])
    if guard:
        s.until(f'{s.pt[0].field(0x3F9)}~=0', 60, 'the flash')
        s.p2.hold(4)
    s.wait(60)
    if shots:
        s.shot('kicking')
    s.wait(65)
    if shots:
        s.shot('last_kick')
    s.wait(120)
    s.neutral(300)
    if shots:
        s.shot('landed')
    if guard:
        s.p2.release()
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', hp=s.pt[1].health, act=s.pt[0].act,
           y=s.pt[0].y, bg=s.pt[0].field(0x327, 's8'), dflag=s.pt[0].field(0x3F9))


def spike(r):
    """The last hit, the j.HP: where Ryu goes from it. Returns (frames to the floor, x travel,
    drop, lying on the floor), or None if nothing hit."""
    w = r.watches.get('w', [])
    last = None
    for k in range(1, len(w)):
        if w[k][2]['hp'] < w[k - 1][2]['hp']:
            last = k
    if last is None:
        return None
    v0, hit = w[last][0], w[last][2]
    for v, _, d in w[last:]:
        if d['ry'] < 1 and d['stance'] == DOWN:
            return v - v0, abs(d['rx'] - hit['rx']), hit['ry'], True
    return None, None, hit['ry'], False


def spiked(r):
    sp = spike(r)
    r.say(f'last hit: Ryu from y {sp and round(sp[2])} to the floor in {sp and sp[0]} frames, '
          f'{sp and sp[1] is not None and round(sp[1])} units across')
    if sp is None or not sp[3]:
        return r.true(False, 'Ryu after the j.HP', 'lying on the floor', sp)
    frames, across, drop, _ = sp
    if drop < 1:
        return r.true(across < 30, 'Ryu after the j.HP', 'knocked flat where he stood', round(across))
    return r.true(frames <= 30 and across < drop / 2, 'Ryu after the j.HP',
                  'driven to the floor, mostly down', (frames, round(across), round(drop)))


def one_combo(r, total=40):
    """Ten hits, the victim's combo count 1 to 10, the ground Buraiken's damage."""
    d = r.drops('w', 'hp')
    counts = [x['combo'] for x in rows(r)]
    r.say(f'damage per hit {d}, total {sum(d)}; combo counts {sorted(set(counts))}')
    return (r.eq(len(d), 10, 'hits') and r.true(max(counts, default=0) >= 10, 'combo count', 'reaches 10', max(counts, default=0))
            and r.eq(sum(d), total, 'total damage'))


def corner(s):
    """Ryu backs into the corner (guarding as he walks), Dan follows, then both let go."""
    s.p2.hold(4)
    s.p1.hold(6)
    s.wait(400)
    s.p2.release()
    s.p1.release()
    s.close_in(80)
    s.neutral()


@test('dan_air_buraiken', 'down, down-back, back + LK+HK in a jump, Ryu in the corner: the air '
      'Buraiken hits 10 times for 1 bar and lands', p1='dan+ryu+akuma', timeout=300, original=True)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    corner(s)
    air_buraiken(s)

    if s.original:
        s.check('no air hyper: the air Dankuukyaku instead', lambda r: (
            r.true(not in_move(r, JBURAIKEN), 'air Buraiken (act 29, type 12)', 'never', '')
            and r.true(any(d['sp'] == JDANKU and d['act'] == 21 for d in rows(r)),
                       'air Dankuukyaku (act 21, type 13)', 'seen', sorted({(d['act'], d['sp']) for d in rows(r)}))
            and r.eq(r['after.bars'], 3, 'bars after')))
        return

    def started(r):
        return r.true(in_move(r, JBURAIKEN), 'act 29 with pl_sp_type 12', 'seen',
                      sorted({(d['act'], d['sp']) for d in rows(r)}))
    s.check('the air Buraiken starts', started)
    s.check('it costs 1 bar', lambda r: r.eq(r['after.bars'], 2, 'bars after (3 before)'))

    s.check('10 hits in one combo, the ground Buraiken\'s 40', one_combo)
    s.check('the last hit, his j.HP, knocks Ryu flat', spiked)

    def dark(r):
        d = last_hit_row(r)
        return r.true(d is not None and d['bg'] != 0 and d['dflag'] != 0,
                      'hyper_bg and delay_flag on the last hit', 'both set', d)
    s.check('the dark screen and DHC window last to the last hit', dark)

    def lands(r):
        ok = r['after.y'] is not None and abs(r['after.y']) < 1 and r['after.act'] <= 1
        return r.true(ok, 'Dan after', 'standing on the floor, free', (r['after.act'], r['after.y']))
    s.check('he lands and is free', lands)

    def closes(r):
        return r.true(r['after.bg'] == 0 and r['after.dflag'] == 0, 'hyper_bg and delay_flag once he has landed',
                      'both 0', (r['after.bg'], r['after.dflag']))
    s.check('the dark screen and DHC window close on their own after the move', closes)


@test('dan_air_buraiken', 'the air Buraiken mid-screen: the kicks hold Ryu in reach', p1='dan+ryu+akuma',
      timeout=300)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(80)
    s.neutral()
    air_buraiken(s, shots=False)

    s.check('10 hits in one combo, the ground Buraiken\'s 40', one_combo)
    s.check('the last hit, his j.HP, knocks Ryu flat', spiked)


@test('dan_air_buraiken', 'the air Buraiken in the corner, Ryu guarding standing from the end of '
      'the flash', p1='dan+ryu+akuma', timeout=300)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    corner(s)
    air_buraiken(s, shots=False, guard=True)

    s.check('he can\'t guard after the first kick: 10 hits in one combo, 40', one_combo)


def launched(s, how):
    """cr.HP, the super jump toward him after it, then the air Buraiken: 'early' as soon as he is up,
    'level' once he has risen to Ryu's height, 'jlk' after a j.LK that hits."""
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(80)
    s.neutral()
    watch(s)
    s.watch('g', gap=s.dist())
    s.p1.seq([(2, [], 2), (2, ['HP'], 3), (5, [], 1)])
    s.until(f'{s.pt[1].y}>8', 40, 'Ryu launched')
    s.p1.seq([(9, [], 3), (5, [], 1)])                 # super jump toward him
    if how == 'early':
        s.until(f'{s.pt[0].y}>40', 40, 'super jump')
    elif how == 'level':
        s.until(f'{s.pt[0].y}>{s.pt[1].y}-120', 60, 'nearing Ryu\'s height')
    else:
        # -100 to -150 hit from every turbo step; at -90 a step later he has risen past Ryu
        s.until(f'{s.pt[0].y}>{s.pt[1].y}-120', 60, 'near Ryu')
        s.p1.press('LK', frames=2)
        s.until(f'{s.pt[1].field(0x270, "s16")}>=2', 30, 'the j.LK hits')
    s.p1.motion('214', 'LK', 'HK')
    s.wait(40)
    s.shot('air_kicks')
    s.wait(200)
    s.neutral(400)
    s.unwatch('g')
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', act=s.pt[0].act, y=s.pt[0].y)

    def what(r):
        rs = rows(r)
        d = r.drops('w', 'hp')
        hit_y = [round(b['ry']) for a, b in zip(rs, rs[1:]) if b['hp'] < a['hp']]
        start = next((x for x in rs if x['act'] == N_SUPER), None)
        gaps = [round(g['gap']) for _, _, g in r.watches.get('g', [])]
        r.say(f'damage per hit {d} (launcher first), total {sum(d)}; Ryu y at the hits {hit_y}; '
              f'combo counts {sorted({x["combo"] for x in rs})}; at the start Dan y '
              f'{start and round(start["y"])}, Ryu y {start and round(start["ry"])}; x gaps {min(gaps, default=None)}..{max(gaps, default=None)}')
        return (r.true(in_move(r, JBURAIKEN), 'air Buraiken in the super jump', 'seen', '')
                and r.eq(r['after.bars'], 2, 'bars after'))
    s.check('the air Buraiken starts in the super jump (what it does on an airborne Ryu: see the detail)', what)
    s.check('the last hit, his j.HP, spikes Ryu to the floor', spiked)


for _how in ('early', 'level', 'jlk'):
    def _mk(how):
        @test('dan_air_buraiken', f'after his launcher (cr.HP) and a super jump ({how}): the air Buraiken '
              'on an airborne Ryu', p1='dan+ryu+akuma', timeout=300)
        def _(s):
            launched(s, how)
    _mk(_how)


@test('dan_air_buraiken', 'the ground Hisshou Buraiken, for its damage', p1='dan+ryu+akuma',
      timeout=300)
def _(s):
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(80)
    s.neutral()
    watch(s)
    s.p1.motion('214', 'LK', 'HK')
    s.wait(240)
    s.neutral(300)
    s.unwatch('w')

    def dmg(r):
        d = r.drops('w', 'hp')
        r.say(f'damage per hit {d}, total {sum(d)}')
        return r.true(in_move(r, GROUND), 'ground Buraiken (type 5)', 'seen', '') and r.ge(len(d), 1, 'hits')
    s.check('the ground Buraiken hits', dmg)




@test('dan_air_buraiken', 'demo: air combo into the air Buraiken', p1='dan+ryu+akuma', timeout=400)
def _(s):
    """For the Reclaimed Assets highlight: cr.HP, a super jump after Ryu, j.LP, j.LK, then the air
    Buraiken, one combo through the j.HP spike. The clip runs from the first step (marked for
    record_sound.py) to a second after Dan lands."""
    s.clip_start()
    from record_sound import dsl_mark
    m = dsl_mark('demo-air-combo-into-the-air-buraiken')
    if m: s.touch(m)
    s.meter(0, bars=3)
    s.health(1)
    s.close_in(AIR_CLOSE)
    s.neutral(40)
    watch(s)
    s.watch('g', gap=s.dist())
    s.p1.seq([(2, [], 2), (2, ['HP'], 3), (5, [], 1)])
    s.until(f'{s.pt[1].y}>8', 40, 'Ryu launched')
    s.p1.seq([(9, [], 3), (5, [], 1)])                 # super jump toward him
    s.until(f'{s.pt[0].y}>{s.pt[1].y}-{AIR_LK}', 60, 'near Ryu')
    s.p1.press('LP', frames=2)
    s.until(f'{s.pt[1].field(0x270, "s16")}>=2', 30, 'the j.LP hits')
    s.wait(AIR_GAP)
    s.p1.press('LK', frames=2)
    s.until(f'{s.pt[1].field(0x270, "s16")}>=3', 30, 'the j.LK hits')
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].act}==29', 30, 'the hyper')
    s.wait(150)
    s.shot('spike')
    s.until(f'{s.pt[0].y}<1 and {s.pt[0].act}<=1', 200, 'Dan lands, free')
    s.neutral()
    s.wait(60)                                         # a second of both standing
    s.clip_stop()
    s.unwatch('g')
    s.unwatch('w')

    def combo(r):
        rs = rows(r)
        drops = [k for k in range(1, len(rs)) if rs[k]['hp'] < rs[k - 1]['hp']]
        if not drops:
            return r.true(False, 'hits', 'some', 0)
        span = [d['combo'] for d in rs[drops[0]:drops[-1] + 1]]
        r.say(f'damage per hit {r.drops("w", "hp")}; combo counts at the hits '
              f'{[rs[k]["combo"] for k in drops]}; lowest count between the first and last hit {min(span)}')
        return (r.true(in_move(r, JBURAIKEN), 'air Buraiken', 'seen', '')
                and r.true(min(span) >= 1, 'combo count from the first hit to the last', 'never back to 0', min(span))
                and r.ge(max(span), 13, 'combo count at the end'))
    s.check('one combo: cr.HP, j.LP, j.LK and the ten hits of the air Buraiken', combo)
    s.check('the last hit, his j.HP, spikes Ryu to the floor', spiked)
