-- Parry practice (tools/autotest/parry_demo.py --practice): side 1 is the person's, side 2 the script's.
-- Every so often side 2's point does its own attack: a hyper, the moment its taunt ends, or a fireball with no
-- taunt, from wherever it stands and toward the side the person is on. The script never tags and never moves anyone:
-- a snapback brings in the next one to practice against. parry_demo.py puts EVENTS, FOES (each side 2 character's
-- attack, in team order, false for none: parry_scenes.py, FOES), SELFTEST, TIMER, WAIT_MIN and WAIT_MAX (screen
-- frames) in front of this file, then parry_pads.lua.

local VS, RATE, CNT = 0x8C2895F0, 0x8C289620, 0x8C289621
local CHARS, SIZE = 0x8C268340, 0x5A4          -- the six characters, sides in turn: point, point, second ...
local LIVE = 23                       -- a tap's timer is live above this (tools/parry.py, LOCK)
local LEVER, FWD = 0x34A, 0x0800      -- the directions held, turned by the way he faces
local FREEZE, ACT, HURT, GUARD, HP = 0x1A0, 0x1D0, 0x05, 0x1DE, 0x420

local function free(p) return u8(p + ACT) <= 1 and u8(p + FREEZE) == 0 end
-- the attack of side 2's point, by its place in the team
local function attack(p) return FOES[((p - CHARS) // SIZE >> 1) + 1] or nil end
local function game(n) return math.floor(n * 5 / 4 + 0.5) end        -- screen frames to game frames
local function frames(n) return n .. (n == 1 and ' frame' or ' frames') end

local state, n, v, wait, last = 'boot', 0, 0, 0, nil
local round, count, best, cleared, miss, blocked = 0, 0, 0, 0, nil, false
local result = 'Get ready'
local told, no_tap = false, nil
local kind, first                      -- light or heavy, and the frame of the first contact
local foe, list, quiet, taunted, went = nil, nil, 0, false, false   -- the attack, its presses, frames with no contact

-- How fast the game runs over a round: 100 is full speed (59.94 screen frames a second), and the longest
-- gap between two frames.
local began, prev, ticks, longest, slow = nil, nil, 0, 0, nil
local function clock_start() began, prev, ticks, longest = os.clock(), os.clock(), 0, 0 end
local function clock_tick()
  if not began then return end
  local t = os.clock()
  ticks, longest, prev = ticks + 1, math.max(longest, t - prev), t
end
local function speed() return math.floor(ticks / 59.94 / math.max(os.clock() - began, .001) * 100 + .5) end

local function next_round()
  state, n, wait = 'wait', 0, math.random(WAIT_MIN, WAIT_MAX)
  if foe and foe.wait then wait = math.random(foe.wait[1], foe.wait[2]) end
end

local function finish()
  best = math.max(best, count)
  if count > 0 and not miss and not blocked then cleared = cleared + 1 end
  local s = count .. ' parried'
  if miss then
    s = s .. (miss.late and ', then ' .. frames(miss.late) .. ' late' or ', then ' .. miss.why)
  elseif blocked then
    s = s .. ', blocked the rest'
  end
  if kind then s = kind .. ', ' .. s end
  result = s
  slow = speed()
  say(string.format('ROUND %d: %s: %s (first contact on frame %s, speed %d%%, longest frame %d ms)', round, foe.name, s,
                    first or '-', slow, math.floor(longest * 1000 + .5)))
  next_round()
end

local function watch(a)
  local t = TIMER + (a >> 9) - (CHARS >> 9)
  local now = { fwd = u8(t), down = u8(t + 1), hp = s16(a + HP), hurt = u8(a + HURT), lever = mem.read16(a + LEVER) & 0x3C00,
                act = u8(a + ACT), stop = u8(a + FREEZE) }
  if last then
    -- why the last try at forward was no tap (parry.tick's rules), for a miss within 15 frames of it
    if now.lever & FWD ~= 0 and last.lever & FWD == 0 and last.fwd == 0 and now.fwd == 0 then
      no_tap = { at = v, why = now.lever ~= FWD and 'forward came with up or down' or "forward didn't start from neutral" }
    elseif last.fwd > LIVE and now.fwd > 1 and last.fwd - now.fwd > 2 then      -- cut short (it counts 1 or 2 a screen frame)
      no_tap = { at = v, why = now.lever == FWD and last.lever == FWD and 'forward was held too long'
                               or 'the stick moved on after the tap' }
    end
    local act, was = u8(a + ACT), count
    local tap = math.max(last.fwd, last.down)
    -- a parry: his freeze begins in the guard, with no blockstun (a block always has some)
    if now.stop > last.stop and (act == 0x12 or act == 0x13) and u8(a + GUARD) == 0 and now.hp >= last.hp then
      count = count + 1
    elseif now.hurt ~= 0 and last.hurt == 0 and not miss then
      miss = { at = v }
      if last.fwd <= LIVE and last.down > LIVE and u8(a + 0x1F9) == 2 then miss.why = 'down does not parry in the air'
      elseif tap <= LIVE and no_tap and v - no_tap.at <= 15 then miss.why = no_tap.why
      elseif tap > LIVE and tap <= LIVE + 2 and last.act <= 6 then miss.why = '1 frame early'    -- it ran out on this frame
      elseif tap > LIVE then miss.why = string.format('hit with a tap still live, %s (action %02X)',
                                                 last.act == 0x14 and 'mid-attack' or last.act > 6 and 'mid-move' or 'free', last.act)
      elseif tap > 0 then miss.why = frames(LIVE + 1 - tap) .. ' early'
      else miss.why = 'no tap' end
      miss.none = tap == 0
    elseif u8(a + GUARD) ~= 0 and not miss then
      blocked = true
    end
    if count > was or now.hurt ~= 0 or u8(a + GUARD) ~= 0 then quiet, first = 0, first or v end
    if miss and miss.none and not miss.late and v > miss.at and v - miss.at <= 15 and now.fwd > LIVE then
      miss.late = game(v - miss.at)              -- the tap came after the hit
    end
  end
  last = now
end

local function step()
  local a, b = PT(0), PT(1)
  if a == 0 or b == 0 then return end
  if state == 'boot' then
    if u8(VS) == 4 and u8(a + 4) == 1 and u8(b + 4) == 1 then say('READY'); next_round() end
    return
  end
  n = n + 1
  clock_tick()
  if state == 'wait' then
    pad(2, 0)
    foe = attack(b)
    -- no wait for the person to stand still, only for the end of a hit
    if foe and n >= wait and free(b) and u8(a + HURT) == 0 and u8(a + FREEZE) == 0 then
      for i = 0, 5 do
        local p = CHARS + i * SIZE
        if s16(p + HP) > 0 then mem.write16(p + HP, 144); mem.write16(p + 0x424, 144) end
      end
      local k = math.random(#foe.moves)
      list, kind, first = foe.moves[k], foe.kinds[k], nil
      round, count, miss, blocked, last, quiet = round + 1, 0, nil, false, nil, 0
      no_tap = nil
      taunted, went = false, false
      state, n, v = foe.taunt and 'taunt' or 'turn', 0, -1
      clock_start()
    end
  elseif state == 'turn' then
    if u8(CNT) == u8(RATE) then state = 'play' end
  elseif state == 'taunt' then
    -- 8 frames to turn round, then Start and light kick together: the taunt (Start alone pauses)
    -- (pressed again if it didn't come out)
    taunted = taunted or n > 8 and u8(b + ACT) > 1
    pad(2, not taunted and n % 30 >= 8 and n % 30 < 11 and (START | B.LK) or 0)
    if u8(b + HURT) ~= 0 then
      result = 'You hit him first'
      say(string.format('ROUND %d: hit out of the taunt', round)); next_round()
    elseif (taunted or n > 100) and n > 20 and free(b) and u8(CNT) == u8(RATE) then
      if not taunted then say('ERROR no taunt') end
      state, v = 'play', -1
    end
  end
  if state ~= 'play' then return end
  v, quiet = v + 1, quiet + 1
  went = went or u8(b + ACT) > 1
  if not went and v > 25 then v = 0 end                      -- the command didn't come out: again
  if v < 12 then list.right = facing_right(b) end
  pad(2, (press(list, v, 2)))
  watch(a)
  if SELFTEST then mem.write8(TIMER + (a >> 9) - (CHARS >> 9), 33) end      -- a fresh tap on every frame
  if attack(b) ~= foe then
    next_round()                                    -- another character is in: snapped back, or knocked out
  elseif u8(b + HURT) ~= 0 and v < 30 then
    result = 'You hit him first'
    say(string.format('ROUND %d: hit before the hyper', round)); next_round()
  elseif (first and quiet > foe.quiet or v > foe.least) and free(b) and u8(a + HURT) == 0 then
    finish()
  elseif v > 1200 then
    finish()
  end
end

flycast_callbacks = {
  vblank = function()
    local ok, err = pcall(step)
    if not ok and state ~= 'dead' then say('ERROR ' .. tostring(err)); state = 'dead' end
  end,
  overlay = function()
    if state == 'boot' then return end
    local ok, err = pcall(function()
      flycast.ui.beginWindow('Parry practice', 10, 10, 400, 0)
      if foe then flycast.ui.text(foe.name) end
      if state == 'play' then
        flycast.ui.text('Parried:  ' .. count)
      else
        flycast.ui.text('Last:  ' .. result)
      end
      flycast.ui.text(string.format('Best:  %d     All parried:  %d of %d rounds', best, cleared,
                                    state == 'wait' and round or math.max(round - 1, 0)))
      if slow and slow < 97 then flycast.ui.text(string.format('The game is running slow:  %d%%', slow)) end
      flycast.ui.endWindow()
    end)
    if not ok and not told then told = true; say('ERROR ' .. tostring(err)) end
  end,
}
