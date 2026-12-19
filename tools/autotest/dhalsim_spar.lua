-- A sparring partner for Dhalsim's counters (tools/autotest/spar.py): side 2 is
-- played by this script, side 1 by the person. spar.py puts EVENTS, DRILL, GAP, LEAD,
-- WRONG and SELFTEST in front of this file.
--
-- DRILL nil (react): whenever Dhalsim (side 1's point) starts a counter stance, side 2's
-- point steps into range and attacks with what that stance counters: the medium counter
-- a standing HP or a jump-in HK in turn (a heavy one, whose window is 20 frames, the
-- standing HP), the low counter a crouching LK, the air counter (in the air) a Shoryuken
-- (LP). WRONG = true attacks with what it doesn't counter instead (the medium counter a
-- crouching LK, the low counter a standing HP, or after a light one a standing HP and a
-- deep jump-in HK in turn; in the air there is none). After a heavy counter's teleport, the result says how Dhalsim falls.
--
-- DRILL a list of attacks (mid, low, jump, dp): side 2 attacks on its own, the list in
-- turn and round again, GAP seconds apart. Each attack's label goes to EVENTS (spar.py
-- prints it) LEAD seconds before it comes. The Shoryuken comes instead whenever Dhalsim
-- is in the air after its label: once his air counter is armed, or after 40 frames up.
--
-- IDLE: side 2 never attacks; each counter's line says how long Dhalsim was busy and
-- how much of it was the recovery after a whiff.
--
-- SELFTEST: the script plays side 1 too (react: a counter every 3 s, cycling kinds and
-- strengths; drill: the right counter for each attack), and every result goes to EVENTS.

local mem, input = flycast.memory, flycast.input
local function u8(a) return mem.read8(a) & 0xFF end
local function u16(a) return mem.read16(a) & 0xFFFF end
local function u32(a) return mem.read32(a) & 0xFFFFFFFF end
local function s16(a) local v = u16(a); if v >= 0x8000 then v = v - 0x10000 end; return v end
local function f32(a) return (string.unpack('<f', string.pack('<I4', u32(a)))) end
local function wf(a, v) mem.write32(a, string.unpack('<I4', string.pack('<f', v))) end
local function PT(side) return u32(0x8C289608 + side * 12) end
local VS = 0x8C2895F0

-- Flycast's Dreamcast pad bits
local UP, DOWN, LEFT, RIGHT = 0x10, 0x20, 0x40, 0x80
local B = { LP = 0x400, HP = 0x200, LK = 0x04, HK = 0x02 }

local SP_TYPE, ACT, R2, R3 = 0x1E9, 0x1D0, 6, 7
local N_SPECIAL, SP_COUNTER = 21, 14

local out = io.open(EVENTS, 'w')
local function say(...) out:write(table.concat({...}, ' '), '\n'); out:flush() end

local function facing_right(p) return u8(p + 0x1D2) == 1 end
local function in_air(p) return f32(p + 0x38) > 30 end

local function dir_bits(d, right)
  if d == 5 then return 0 end
  local fwd, back = RIGHT, LEFT
  if not right then fwd, back = LEFT, RIGHT end
  local m = 0
  if d >= 7 then m = m | UP end
  if d <= 3 then m = m | DOWN end
  if d == 3 or d == 6 or d == 9 then m = m | fwd end
  if d == 1 or d == 4 or d == 7 then m = m | back end
  return m
end

-- One sequence per port: {dir, button names, vblanks}
local pads = { [1] = { pressed = 0 }, [2] = { pressed = 0 } }
local function play(port, seq) pads[port].seq, pads[port].si, pads[port].n = seq, 1, 0 end

local function apply(port)
  local st, pt = pads[port], PT(port - 1)
  local mask = 0
  if st.seq and pt ~= 0 then
    local e = st.seq[st.si]
    if e then
      mask = dir_bits(e[1], facing_right(pt))
      for _, b in ipairs(e[2]) do mask = mask | B[b] end
      st.n = st.n + 1
      if st.n >= e[3] then st.si, st.n = st.si + 1, 0 end
    else
      st.seq = nil
    end
  end
  local off = st.pressed & ~mask
  if off ~= 0 then input.releaseButtons(port, off) end
  if mask ~= 0 then input.pressButtons(port, mask) end
  st.pressed = mask
end

local ATTACK = {
  mid = { gap = 100, seq = { {5, {}, 2}, {5, {'HP'}, 3}, {5, {}, 1} }, what = 'standing HP',
          how = 'medium counter: back, down, down-back + punch' },
  low = { gap = 100, seq = { {2, {}, 2}, {2, {'LK'}, 3}, {5, {}, 1} }, what = 'crouching LK',
          how = 'low counter: back, down, down-back + kick' },
  jump = { gap = 300, seq = { {9, {}, 3}, {5, {}, 22}, {5, {'HK'}, 3}, {5, {}, 1} }, what = 'jump-in HK',
           how = 'medium counter: back, down, down-back + punch' },
  jump_deep = { gap = 300, seq = { {9, {}, 3}, {5, {}, 28}, {5, {'HK'}, 3}, {5, {}, 1} }, what = 'deep jump-in HK',
                how = 'medium counter: back, down, down-back + punch' },
  dp = { gap = 90, seq = { {6, {}, 2}, {2, {}, 2}, {3, {'LP'}, 3}, {5, {}, 1} }, what = 'Shoryuken',
         how = 'air counter: jump, then in the air back, down, down-back + any button' },
}
local KIND = { [0] = 'medium', [1] = 'low', [2] = 'air' }

local alt = false
local function answer(kind, air, heavy)
  if air then return ATTACK.dp end
  if WRONG then
    if kind == 1 and not heavy then         -- the jump-in lands after a heavy stance's 20 frames
      alt = not alt
      return alt and ATTACK.mid or ATTACK.jump_deep
    end
    if kind == 1 then return ATTACK.mid end
    return ({ [0] = ATTACK.low })[kind]
  end
  if kind == 0 and not heavy then
    alt = not alt
    return alt and ATTACK.mid or ATTACK.jump
  end
  return ({ [0] = ATTACK.mid, [1] = ATTACK.low })[kind]
end

local function counter_seq(motion, button)
  local seq = {}
  if motion == 'jump421' then
    seq = { {8, {}, 3}, {5, {}, 3} }
    motion = '421'
  end
  for c in motion:gmatch('%d') do seq[#seq + 1] = { tonumber(c), {}, 2 } end
  seq[#seq + 1] = { tonumber(motion:sub(-1)), { button }, 3 }
  seq[#seq + 1] = { 5, {}, 1 }
  return seq
end

-- side 1 played by the script (SELFTEST): react mode's counters in turn; drill mode's
-- counter for each attack (light buttons: the whole-second window)
local TESTS = {
  { '421', 'LP' }, { '421', 'HP' }, { '421', 'LK' }, { '421', 'HK' },
  { '421', 'LP' }, { 'jump421', 'LP' }, { 'jump421', 'HK' },
}
local DRILL_COUNTER = { mid = { '421', 'LP' }, low = { '421', 'LK' }, jump = { '421', 'LP' },
                        dp = { 'jump421', 'LP' } }

local vbl, live, was_stance, next_test, ti = 0, false, false, 0, 1
local watch = nil      -- the attack being played: its start and both health bars
local drill = { i = 1, state = 'wait', at = 0 }

local function stance_on(dh) return u8(dh + ACT) == N_SPECIAL and u8(dh + SP_TYPE) == SP_COUNTER end

local function report()
  local fall = ''
  if watch.fall then fall = watch.flying ~= 0 and '; then flies on (Yoga Flight)' or
    watch.fall == 0 and '; then falls in a normal jump' or '; then falls in a super jump' end
  say('RESULT', watch.label .. ':', watch.caught and 'COUNTERED' or 'not countered',
      '- Dhalsim took', watch.lost, ', Ryu took', watch.olost .. fall)
  if SELFTEST and not watch.caught then
    say('  (Ryu', watch.dist, 'away, Dhalsim', watch.up, 'up at the attack; stance routine up to', watch.r2 .. ')')
  end
  watch = nil
end

local function attack(dh, op, a, label)
  if watch then report() end            -- the last attack's result before the next
  local dx = f32(op + 0x34) - f32(dh + 0x34)
  local side = dx >= 0 and 1 or -1
  if math.abs(dx) > a.gap + 10 or math.abs(dx) < a.gap - 30 then
    wf(op + 0x34, f32(dh + 0x34) + side * a.gap)   -- steps into range
  end
  play(2, a.seq)
  watch = { start = vbl, hp = s16(dh + 0x420), ohp = s16(op + 0x420), lost = 0, olost = 0, caught = false,
            label = label, r2 = 0, dist = math.floor(math.abs(f32(op + 0x34) - f32(dh + 0x34))),
            up = math.floor(f32(dh + 0x38)) }
end

local idle = nil         -- IDLE: the counter under way: its start and recovery frames

local function idle_track(dh)
  local on = stance_on(dh)
  if on and u8(dh + R2) == 1 and not idle then
    local r3 = u8(dh + R3)
    idle = { start = vbl, rec = 0, what = KIND[r3 & 3] .. ' counter, ' .. ((r3 & 0x10) ~= 0 and 'heavy' or 'light')
             .. ((r3 & 0x20) ~= 0 and ', in the air' or '') }
  elseif idle and on and u8(dh + R2) == 6 then
    idle.rec = idle.rec + 1
  elseif idle and not on then
    local g = function(n) return math.floor(n * 5 / 4 + 0.5) end      -- 4 screen frames to 5 game frames
    say('COUNTER', idle.what .. ':', 'busy', g(vbl - idle.start), 'game frames, the last', g(idle.rec),
        'the recovery (hittable)')
    idle = nil
  end
end

local function react(dh, op)
  if IDLE then return idle_track(dh) end
  local stance = stance_on(dh) and u8(dh + R2) == 1
  if stance and not was_stance then
    local r3 = u8(dh + R3)
    local kind, heavy, air = r3 & 3, (r3 & 0x10) ~= 0, (r3 & 0x20) ~= 0
    local a = answer(kind, air, heavy)
    local o_act = u8(op + ACT)
    local what = KIND[kind] .. ' counter, ' .. (heavy and 'heavy' or 'light') .. (air and ', in the air' or '')
    if a and o_act <= 1 then
      say('ATTACK', a.what, '(' .. what .. ')')
      attack(dh, op, a, a.what)
    else
      say('STANCE', what, '- opponent busy (act ' .. o_act .. ')')
    end
  end
  was_stance = stance
end

local function run_drill(dh, op)
  local key = DRILL[drill.i]
  local a = ATTACK[key]
  if drill.state == 'wait' and vbl >= drill.at and not watch then
    say('NEXT', a.what, '->', a.how)
    drill.state, drill.at, drill.since = 'armed', vbl + math.floor(LEAD * 60), nil
    if SELFTEST then
      local c = DRILL_COUNTER[key]
      drill.input = { at = key == 'dp' and vbl + 20 or key == 'jump' and drill.at + 10 or drill.at - 30,
                      seq = counter_seq(c[1], c[2]) }
    end
  elseif drill.state == 'armed' then
    local go = vbl >= drill.at
    if key == 'dp' then                 -- whenever he is in the air after the label
      if in_air(dh) then drill.since = drill.since or vbl else drill.since = nil end
      go = drill.since ~= nil and (stance_on(dh) or vbl - drill.since >= 40)
    end
    if go and u8(op + ACT) <= 1 then
      say('ATTACK', a.what)
      attack(dh, op, a, a.what)
      drill.state, drill.at = 'wait', vbl + math.floor(GAP * 60)
      drill.i = drill.i % #DRILL + 1
    end
  end
  if drill.input and vbl >= drill.input.at then
    play(1, drill.input.seq)
    drill.input = nil
  end
end

flycast_callbacks = {
  vblank = function()
    vbl = vbl + 1
    local dh, op = PT(0), PT(1)
    if dh == 0 or op == 0 then return end
    if not live then
      if u8(VS) == 4 and u8(dh + 4) == 1 and u8(op + 4) == 1 then
        live = true
        next_test = vbl + 120
        drill.at = vbl + 120
        say('READY', DRILL and ('drill: ' .. table.concat(DRILL, ', ')) or IDLE and 'idle: Ryu stands still'
            or 'react: start a counter and Ryu attacks into it')
      end
      return
    end

    if DRILL then run_drill(dh, op) else react(dh, op) end

    if watch then
      if u8(dh + SP_TYPE) == SP_COUNTER and u8(dh + R2) >= 2 then watch.caught = true end
      if u8(dh + SP_TYPE) == SP_COUNTER then watch.r2 = math.max(watch.r2, u8(dh + R2)) end
      local hp, ohp = s16(dh + 0x420), s16(op + 0x420)      -- training refills: count each drop
      if hp < watch.hp then watch.lost = watch.lost + watch.hp - hp end
      if ohp < watch.ohp then watch.olost = watch.olost + watch.ohp - ohp end
      watch.hp, watch.ohp = hp, ohp
      if watch.caught and watch.r2 >= 3 and not watch.fall and u8(dh + ACT) ~= N_SPECIAL and in_air(dh) then
        watch.fall = u8(dh + 0x1FC)       -- free after the teleport: sjump_flag
        watch.flying = u8(dh + 0x201)     -- and his flying flag (a counter from Yoga Flight)
      end
      local long = watch.r2 >= 3 and not watch.fall    -- the teleport still under way
      if vbl - watch.start > (long and 240 or 90) then report() end
    end

    if SELFTEST and not DRILL and vbl >= next_test and not watch and u8(dh + ACT) <= 1 then
      local t = TESTS[ti]
      play(1, counter_seq(t[1], t[2]))
      say('INPUT', t[1], t[2])
      ti = ti % #TESTS + 1
      next_test = vbl + 180
    end
    if SELFTEST then apply(1) end     -- otherwise side 1 is the person's pad alone
    apply(2)
  end,
}
