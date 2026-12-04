-- MvC2 test helper: P2 auto-blocks while an incoming character (after a KO or
-- snapback) is falling in, and logs the incoming character's state each time it
-- changes to autoblock_log.txt (next to flycast.exe).
--
-- Character records: 6 x 0x5A4 bytes from 0x8C268340 (slots 0/2/4 = P1, 1/3/5 = P2)
--   +0x000 active      +0x007 entry flag (1 = incoming entry)  +0x038 Y (float)
--   +0x1D0 action (0x03 normal jump, 0x0E super jump, 0x04 landing)
--   +0x1D2 facing (1 = facing right)   +0x1FC super jump flag (0 normal, 1 up, 2 down)

local CHAR_BASE, CHAR_SIZE = 0x8C268340, 0x5A4
local P2_SLOTS = { 1, 3, 5 }
local PORT = 2                     -- controller port B (Player 2)
local LEFT, RIGHT = 0x40, 0x80     -- Dreamcast D-pad bits

local mem, input = flycast.memory, flycast.input
local frame, held, errors = 0, 0, 0
local tracking = {}                -- slot -> last logged state string
local status = "waiting for incoming character"
local log = io.open("autoblock_log.txt", "a")

local function L(msg)
  if log then
    log:write(os.date("%H:%M:%S "), string.format("f%-7d ", frame), msg, "\n")
    log:flush()
  end
end

local function airborne(base)
  local y = mem.read32(base + 0x38)
  return y ~= 0 and y ~= 0x80000000
end

local function state(base)
  return string.format("action=%02X superjump_flag=%d entry=%d y_bits=%08X",
    mem.read8(base + 0x1D0), mem.read8(base + 0x1FC), mem.read8(base + 7),
    mem.read32(base + 0x38))
end

local function vblank()
  frame = frame + 1
  if frame == 60 then L("vblank running") end
  local want = 0
  for _, slot in ipairs(P2_SLOTS) do
    local b = CHAR_BASE + slot * CHAR_SIZE
    local act = mem.read8(b + 0x1D0)
    if tracking[slot] == nil then
      if mem.read8(b) == 1 and mem.read8(b + 7) == 1 and airborne(b)
          and (act == 0x03 or act == 0x0E) then
        tracking[slot] = state(b)
        L(string.format("slot %d INCOMING  %s", slot, tracking[slot]))
      end
    else
      local s = state(b)
      if s:sub(1, 30) ~= tracking[slot]:sub(1, 30) then   -- action/flag/entry changed
        L(string.format("slot %d           %s", slot, s))
      end
      tracking[slot] = s
      if not airborne(b) or mem.read8(b) ~= 1 then
        L(string.format("slot %d LANDED    %s", slot, s))
        tracking[slot] = nil
      end
    end
    if tracking[slot] ~= nil then
      want = (mem.read8(b + 0x1D2) == 1) and LEFT or RIGHT   -- hold away from facing
    end
  end
  if held ~= 0 and held ~= want then input.releaseButtons(PORT, held) end
  if want ~= 0 then input.pressButtons(PORT, want) end      -- re-press every frame
  held = want
  status = (want == 0) and "waiting for incoming character"
        or ("HOLDING BLOCK (" .. ((want == LEFT) and "left" or "right") .. ")")
end

local function overlay()
  pcall(function()
    flycast.ui.beginWindow("P2 auto-block", 10, 10, 260, 0)
    flycast.ui.text(status)
    flycast.ui.endWindow()
  end)
end

flycast_callbacks = {
  vblank = function()
    local ok, err = pcall(vblank)
    if not ok and errors < 5 then errors = errors + 1; L("ERROR " .. tostring(err)) end
  end,
  overlay = overlay,
}

L("script loaded")
