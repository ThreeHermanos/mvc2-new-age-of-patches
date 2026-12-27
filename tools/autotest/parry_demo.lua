-- Plays a Parry demo scene over and over (tools/autotest/parry_demo.py puts EVENTS, NAME, GAP, FOE, TAPS,
-- PUNISH, TOTAL, LENGTH, TIMER and PAUSE in front of this file, and parry_pads.lua). FOE, TAPS and PUNISH are
-- {frame, dir, {buttons}, frames held}, from the scene's first frame.

local VS, RATE, CNT = 0x8C2895F0, 0x8C289620, 0x8C289621
local CAM, CAM_TARGET = 0x8C1F9CD8, 0x8C1F9CE4

local state, n, v, last = 'boot', 0, 0, nil
local count, hurt, dealt, take, tap_shown = 0, 0, 0, 0, 0

local function free(p) return u8(p + 0x1D0) <= 1 and u8(p + 0x1A0) == 0 end

local function step()
  local a, b = PT(0), PT(1)
  if a == 0 or b == 0 then return end
  if state == 'boot' then
    if u8(VS) == 4 and u8(a + 4) == 1 and u8(b + 4) == 1 then state, n = 'settle', 0; say('READY') end
    return
  end
  n = n + 1
  if state == 'settle' then                       -- both free again: back to the start positions
    if not (free(a) and free(b) and u8(VS + 6) == 0) then n = 0 end
    if n >= 30 then state, n = 'place', 0 end
  elseif state == 'place' then
    if n <= 12 then
      wf(CAM, 0.0); wf(CAM_TARGET, 0.0)
      wf(a + 0x34, -GAP / 2); wf(b + 0x34, GAP / 2)
      for _, p in ipairs({ a, b }) do mem.write16(p + 0x420, 144); mem.write16(p + 0x424, 144) end
    elseif n >= 12 + PAUSE and u8(CNT) == u8(RATE) and free(a) and free(b) then
      state, v, last = 'play', -1, nil            -- a frame just after a turbo frame, as in the tests
      count, hurt, dealt, take = 0, 0, 0, take + 1
    end
  end
  if state ~= 'play' then return end
  v = v + 1
  pad(2, (press(FOE, v, 2)))
  local m, e = 0, nil
  if #TAPS > 0 then m, e = press(TAPS, v, 1) end
  if e then tap_shown = 8 end
  if m == 0 and #TAPS > 0 then m = press(PUNISH, v, 1) end
  pad(1, m)
  local now = { tap = u8(TIMER), hp = s16(a + 0x420), foe = s16(b + 0x420) }
  if last then
    if last.tap > 23 and now.tap <= 1 and u8(a + 0x1D0) == 0x12 and u8(a + 0x1DE) == 0 and now.hp >= last.hp then
      count = count + 1
    end
    if now.hp < last.hp then hurt = hurt + last.hp - now.hp end
    if now.foe < last.foe then dealt = dealt + last.foe - now.foe end
  end
  last = now
  if v >= LENGTH then
    pad(1, 0); pad(2, 0)
    say(string.format('TAKE %d: %d of %d hits parried, Ryu took %d, the punish did %d', take, count, TOTAL, hurt, dealt))
    state, n = 'settle', 0
  end
end

flycast_callbacks = {
  vblank = function()
    local ok, err = pcall(step)
    if not ok and state ~= 'dead' then say('ERROR ' .. tostring(err)); state = 'dead' end
  end,
  overlay = function()
    if state == 'boot' then return end
    if tap_shown > 0 then tap_shown = tap_shown - 1 end
    pcall(function()
      flycast.ui.beginWindow(NAME, 10, 10, 330, 0)
      flycast.ui.text(tap_shown > 0 and 'Stick:  >>> FORWARD <<<' or 'Stick:')
      flycast.ui.text(string.format('Parried:  %d of %d', count, TOTAL))
      flycast.ui.text(string.format('Damage to Ryu:  %d', hurt))
      flycast.ui.endWindow()
    end)
  end,
}
