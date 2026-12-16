-- Recorder for a person playing (tools/autotest/record_play.py): once a vblank,
-- from the moment the fight is live, one CSV row of the pads and both point
-- characters. record_play.py puts OUT in front of this file.
--
-- Columns: vbl, the game's frame counter (0x8C26825C), speed_rate and speed_cnt
-- (turbo: two logic frames on one pad reading when speed_cnt runs out), the
-- super-flash stop flag, Flycast's buttons and trigger axes for ports 1 and 2,
-- then for each side's point character (s1_, s2_): action, previous action, x, y,
-- hitstop, guard timer, combo counter, dizzy counter +0x1E1, air allotment
-- +0x1D6, health, dizzy flag +0x233, and the game's own pad words (+0x340 held,
-- +0x348 new, +0x34A lever). ev: HIT when side 1's combo counter goes up or side
-- 2's health drops; DROP when side 1's combo counter goes back to 0; RESET when
-- the frame counter goes back (a state load).

local mem, input = flycast.memory, flycast.input
local function u8(a) return mem.read8(a) & 0xFF end
local function u16(a) return mem.read16(a) & 0xFFFF end
local function u32(a) return mem.read32(a) & 0xFFFFFFFF end
local function s16(a) local v = u16(a); if v >= 0x8000 then v = v - 0x10000 end; return v end
local function f32(a) return (string.unpack('<f', string.pack('<I4', u32(a)))) end
local function PT(side) return u32(0x8C289608 + side * 12) end
local VS = 0x8C2895F0

local function btn(p) local ok, v = pcall(input.getButtons, p); return ok and v or -1 end
local function axis(p, a) local ok, v = pcall(input.getAxis, p, a); return ok and v or -1 end

local f = io.open(OUT, 'w')
local cols = {'vbl', 'frame', 'rate', 'spd', 'stop', 'b1', 'l1', 'r1', 'b2', 'l2', 'r2'}
local per = {'act', 'oact', 'x', 'y', 'hs', 'guard', 'cc', 'stun', 'atk', 'hp', 'dz', 'held', 'new', 'lever'}
for side = 1, 2 do for _, c in ipairs(per) do cols[#cols + 1] = 's' .. side .. '_' .. c end end
cols[#cols + 1] = 'ev'
f:write(table.concat(cols, ','), '\n')

local vbl, ready, last_frame, last_cc, last_hp = 0, false, nil, 0, nil

local function side_cols(t, p)
  t[#t + 1] = u8(p + 0x1D0); t[#t + 1] = u8(p + 0x1D1)
  t[#t + 1] = string.format('%.1f', f32(p + 0x34)); t[#t + 1] = string.format('%.1f', f32(p + 0x38))
  t[#t + 1] = u8(p + 0x1A0); t[#t + 1] = u8(p + 0x1DE); t[#t + 1] = s16(p + 0x260)
  t[#t + 1] = u8(p + 0x1E1); t[#t + 1] = u8(p + 0x1D6); t[#t + 1] = s16(p + 0x420)
  t[#t + 1] = u8(p + 0x233)
  t[#t + 1] = string.format('%04X', u16(p + 0x340)); t[#t + 1] = string.format('%04X', u16(p + 0x348))
  t[#t + 1] = string.format('%04X', u16(p + 0x34A))
end

flycast_callbacks = {
  vblank = function()
    vbl = vbl + 1
    local p0, p1 = PT(0), PT(1)
    if not ready then
      if u8(VS) == 4 and p0 ~= 0 and p1 ~= 0 and u8(p0 + 4) == 1 and u8(p1 + 4) == 1 then
        ready = true
        local r = io.open(READY_FILE, 'w'); if r then r:write(vbl, '\n'); r:close() end
      else
        return
      end
    end
    if p0 == 0 or p1 == 0 then return end
    local frame = u32(0x8C26825C)
    local t = {vbl, frame, u8(VS + 0x30), u8(VS + 0x31), u8(VS + 6),
               btn(1), axis(1, 5), axis(1, 6), btn(2), axis(2, 5), axis(2, 6)}
    side_cols(t, p0)
    side_cols(t, p1)
    local ev = {}
    if last_frame and frame < last_frame then ev[#ev + 1] = 'RESET' end
    local cc, hp = s16(p0 + 0x260), s16(p1 + 0x420)
    if cc > last_cc or (last_hp and hp < last_hp) then ev[#ev + 1] = 'HIT' end
    if cc == 0 and last_cc > 0 then ev[#ev + 1] = 'DROP' end
    t[#t + 1] = table.concat(ev, ' ')
    last_frame, last_cc, last_hp = frame, cc, hp
    f:write(table.concat(t, ','), '\n')
    if vbl % 30 == 0 then f:flush() end
  end,
}
