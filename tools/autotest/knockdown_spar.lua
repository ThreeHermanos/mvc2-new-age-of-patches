-- A sparring partner for get-ups (tools/autotest/knockdown_spar.py): side 2's point is
-- played by this script, side 1 by the person. knockdown_spar.py puts EVENTS, MOVES and
-- GAP in front of this file.
--
-- Every GAP seconds, when both points are free on the ground, side 2 steps into range
-- and does the next of MOVES in turn:
--   trip    a crouching HK (a sweep: the get-up after it is always 17/0, in place)
--   throw   forward + HP up close (roll out on landing with back, down-back, down and
--           a button: LP or LK the short roll, HP or HK the long one)
-- Each of side 1's get-ups goes to EVENTS: its animation (17/n) and how many screen
-- frames it took.

local mem, input = flycast.memory, flycast.input
local function u8(a) return mem.read8(a) & 0xFF end
local function u32(a) return mem.read32(a) & 0xFFFFFFFF end
local function f32(a) return (string.unpack('<f', string.pack('<I4', u32(a)))) end
local function wf(a, v) mem.write32(a, string.unpack('<I4', string.pack('<f', v))) end
local function PT(side) return u32(0x8C289608 + side * 12) end
local VS = 0x8C2895F0

local UP, DOWN, LEFT, RIGHT = 0x10, 0x20, 0x40, 0x80
local B = { LP = 0x400, HP = 0x200, LK = 0x04, HK = 0x02 }
local ACT, ANIM_NO, ANIM_GRP = 0x1D0, 0x158, 0x159
local N_GET_UP = 17

local out = io.open(EVENTS, 'w')
local function say(...) out:write(table.concat({...}, ' '), '\n'); out:flush() end

local function facing_right(p) return u8(p + 0x1D2) == 1 end
local function on_ground(p) return f32(p + 0x38) < 1 end
local function free(p) return u8(p + ACT) <= 1 and on_ground(p) end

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

local pad = { pressed = 0 }
local function play(seq) pad.seq, pad.si, pad.n = seq, 1, 0 end
local function apply()
  local pt = PT(1)
  local mask = 0
  if pad.seq and pt ~= 0 then
    local e = pad.seq[pad.si]
    if e then
      mask = dir_bits(e[1], facing_right(pt))
      for _, b in ipairs(e[2]) do mask = mask | B[b] end
      pad.n = pad.n + 1
      if pad.n >= e[3] then pad.si, pad.n = pad.si + 1, 0 end
    else
      pad.seq = nil
    end
  end
  local off = pad.pressed & ~mask
  if off ~= 0 then input.releaseButtons(2, off) end
  if mask ~= 0 then input.pressButtons(2, mask) end
  pad.pressed = mask
end

local MOVE = {
  trip = { gap = 95, seq = { {2, {}, 2}, {2, {'HK'}, 3}, {2, {}, 4}, {5, {}, 1} }, what = 'crouching HK (trip)' },
  throw = { gap = 45, seq = { {6, {}, 2}, {6, {'HP'}, 3}, {5, {}, 1} }, what = 'throw (forward + HP)',
            hint = 'roll out: back, down-back, down + LP/LK (short) or HP/HK (long)' },
}

local vbl, live, at, mi = 0, false, 0, 1
local rise = nil        -- side 1's get-up under way: its start and animation

flycast_callbacks = {
  vblank = function()
    vbl = vbl + 1
    local me, ryu = PT(0), PT(1)
    if me == 0 or ryu == 0 then return end
    if not live then
      if u8(VS) == 4 and u8(me + 4) == 1 and u8(ryu + 4) == 1 then
        live, at = true, vbl + 120
        say('READY', 'moves: ' .. table.concat(MOVES, ', ') .. ', every ' .. GAP .. ' s')
      end
      return
    end

    -- side 1's get-ups
    local act = u8(me + ACT)
    if act == N_GET_UP and not rise then
      rise = { start = vbl, grp = u8(me + ANIM_GRP), no = u8(me + ANIM_NO) }
    elseif rise and act == N_GET_UP and u8(me + ANIM_NO) ~= rise.no then
      rise.no = u8(me + ANIM_NO)
    elseif rise and act ~= N_GET_UP then
      local kind = ({ [0] = 'in place', [1] = 'SHORT forward roll (quick rise)', [2] = 'long forward roll',
                      [3] = 'back roll' })[rise.no] or '?'
      local why = ''
      if rise.no == 1 or rise.no == 2 then        -- the roll's choice: the computer's, or the button's strength (+0x1A3)
        why = u8(me + 0x525) ~= 0 and ' (computer-controlled)' or
              (u8(me + 0x1A3) == 0 and ' (light button)' or ' (heavy button)')
      end
      say('GET-UP', rise.grp .. '/' .. rise.no, kind .. ':', vbl - rise.start, 'screen frames' .. why)
      rise = nil
    end

    -- side 2's next move
    if vbl >= at and not pad.seq and free(me) and free(ryu) then
      local m = MOVE[MOVES[mi]]
      local dx = f32(ryu + 0x34) - f32(me + 0x34)
      local side = dx >= 0 and 1 or -1
      wf(ryu + 0x34, f32(me + 0x34) + side * m.gap)      -- steps into range
      play(m.seq)
      say('MOVE', m.what .. (m.hint and (' -> ' .. m.hint) or ''))
      mi = mi % #MOVES + 1
      at = vbl + math.floor(GAP * 60)
    end
    apply()
  end,
}
