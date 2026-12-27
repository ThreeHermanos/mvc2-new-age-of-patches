-- Parry practice (tools/autotest/parry_demo.py --practice): side 1 is the person's, side 2 the script's.
-- Every so often side 2 taunts, then does its hyper the moment the taunt ends. parry_demo.py puts EVENTS,
-- NAME, GAP, FOE, TAPS (for --selftest, else empty), TOTAL, TIMER, WAIT_MIN and WAIT_MAX (screen frames)
-- in front of this file, then parry_pads.lua.

local VS, RATE, CNT = 0x8C2895F0, 0x8C289620, 0x8C289621
local CHARS = 0x8C268340
local LIVE = 23                       -- a tap's timer is live above this (tools/parry.py, LOCK)
local FREEZE, ACT, HURT, GUARD, HP = 0x1A0, 0x1D0, 0x05, 0x1DE, 0x420

local function free(p) return u8(p + ACT) <= 1 and u8(p + FREEZE) == 0 end
local function game(n) return math.floor(n * 5 / 4 + 0.5) end        -- screen frames to game frames
local function frames(n) return n .. (n == 1 and ' frame' or ' frames') end

local state, n, v, wait, last = 'boot', 0, 0, 0, nil
local round, count, best, cleared, miss, blocked = 0, 0, 0, 0, nil, false
local result = 'Get ready'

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
end

local function finish()
  best = math.max(best, count)
  if count >= TOTAL and not miss then cleared = cleared + 1 end
  local s = string.format('%d of %d parried', count, TOTAL)
  if miss then
    s = s .. (miss.late and ', then ' .. frames(miss.late) .. ' late' or ', then ' .. miss.why)
  elseif blocked then
    s = s .. ', blocked the rest'
  end
  result = s
  slow = speed()
  say(string.format('ROUND %d: %s (speed %d%%, longest frame %d ms)', round, s, slow, math.floor(longest * 1000 + .5)))
  next_round()
end

local function watch(a)
  local t = TIMER + (a >> 9) - (CHARS >> 9)
  local now = { fwd = u8(t), down = u8(t + 1), hp = s16(a + HP), hurt = u8(a + HURT) }
  if last then
    local act = u8(a + ACT)
    local tap = math.max(last.fwd, last.down)
    if tap > LIVE and now.fwd <= 1 and now.down <= 1 and (act == 0x12 or act == 0x13)
       and u8(a + GUARD) == 0 and now.hp >= last.hp then
      count = count + 1
    elseif now.hurt ~= 0 and last.hurt == 0 and not miss then
      miss = { at = v }
      if tap > LIVE then miss.why = 'hit with a tap still live (mid-move, or the wrong direction)'
      elseif tap > 0 then miss.why = frames(LIVE + 1 - tap) .. ' early'
      else miss.why = 'no tap' end
      miss.none = tap == 0
    elseif u8(a + GUARD) ~= 0 and not miss then
      blocked = true
    end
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
    if n >= wait and free(a) and free(b) and f32(a + 0x38) == f32(a + 0x41C) then
      local ax, bx = f32(a + 0x34), f32(b + 0x34)
      if math.abs(math.abs(bx - ax) - GAP) > 10 then             -- steps into range, away from the wall
        local side = bx >= ax and 1 or -1
        if math.abs(ax) > 300 then side = ax > 0 and -1 or 1 end
        wf(b + 0x34, ax + side * GAP)
      end
      for _, p in ipairs({ a, b }) do mem.write16(p + HP, 144); mem.write16(p + 0x424, 144) end
      round, count, miss, blocked, last = round + 1, 0, nil, false, nil
      state, n = 'taunt', 0
      clock_start()
    end
  elseif state == 'taunt' then
    -- 8 frames to turn round, then Start and light kick together: the taunt (Start alone pauses)
    pad(2, n >= 8 and n < 11 and (START | B.LK) or 0)
    if u8(b + HURT) ~= 0 then
      result = 'You hit him first'
      say(string.format('ROUND %d: hit out of the taunt', round)); next_round()
    elseif n > 20 and free(b) and u8(CNT) == u8(RATE) then
      if n < 40 then say('ERROR no taunt') end
      state, v = 'play', -1
    end
  end
  if state ~= 'play' then return end
  v = v + 1
  pad(2, (press(FOE, v, 2)))
  if #TAPS > 0 then pad(1, (press(TAPS, v, 1))) end
  watch(a)
  if u8(b + HURT) ~= 0 and v < 30 then
    result = 'You hit him first'
    say(string.format('ROUND %d: hit before the hyper', round)); next_round()
  elseif v > 120 and free(b) and u8(a + HURT) == 0 then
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
    pcall(function()
      flycast.ui.beginWindow('Parry ' .. NAME, 10, 10, 400, 0)
      if state == 'play' then
        flycast.ui.text(string.format('Parried:  %d of %d', count, TOTAL))
      else
        flycast.ui.text('Last:  ' .. result)
      end
      flycast.ui.text(string.format('Best:  %d of %d     All parried:  %d of %d rounds', best, TOTAL, cleared,
                                    state == 'wait' and round or math.max(round - 1, 0)))
      if slow and slow < 97 then flycast.ui.text(string.format('The game is running slow:  %d%%', slow)) end
      flycast.ui.endWindow()
    end)
  end,
}
