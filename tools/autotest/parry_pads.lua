-- Memory and pad helpers of parry_demo.lua and parry_practice.lua (parry_demo.py joins the files).

local mem, input = flycast.memory, flycast.input
local function u8(a) return mem.read8(a) & 0xFF end
local function s16(a) local v = mem.read16(a) & 0xFFFF; if v >= 0x8000 then v = v - 0x10000 end; return v end
local function u32(a) return mem.read32(a) & 0xFFFFFFFF end
local function f32(a) return (string.unpack('<f', string.pack('<I4', u32(a)))) end
local function wf(a, v) mem.write32(a, string.unpack('<I4', string.pack('<f', v))) end
local function PT(side) return u32(0x8C289608 + side * 12) end
local UP, DOWN, LEFT, RIGHT = 0x10, 0x20, 0x40, 0x80
local B = { LP = 0x400, HP = 0x200, LK = 0x04, HK = 0x02 }
local START = 0x08

local out = io.open(EVENTS, 'w')
local function say(s) out:write(s, '\n'); out:flush() end

local function facing_right(p) return u8(p + 0x1D2) == 1 end
local function bits(d, right)
  local fwd, back = RIGHT, LEFT
  if not right then fwd, back = LEFT, RIGHT end
  local m = 0
  if d <= 3 then m = m | DOWN end
  if d >= 7 then m = m | UP end
  if d == 3 or d == 6 or d == 9 then m = m | fwd end
  if d == 1 or d == 4 or d == 7 then m = m | back end
  return m
end

local pressed = { 0, 0 }
local function pad(port, mask)
  local off = pressed[port] & ~mask
  if off ~= 0 then input.releaseButtons(port, off) end
  if mask ~= 0 then input.pressButtons(port, mask) end
  pressed[port] = mask
end

-- The press of a list held on frame f, turned by the way the character faced when the list began.
local function press(list, f, port)
  if f == list[1][1] then list.right = facing_right(PT(port - 1)) end
  for _, e in ipairs(list) do
    if f >= e[1] and f < e[1] + e[4] then
      local m = bits(e[2], list.right)
      for _, b in ipairs(e[3]) do m = m | B[b] end
      return m, e
    end
  end
  return 0
end

