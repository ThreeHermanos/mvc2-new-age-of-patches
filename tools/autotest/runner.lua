-- MvC2 autotest: the in-emulator half of tools/autotest.
--
-- Flycast runs this file (the sandbox's emu.cfg names it as LuaFileName). The
-- Python side writes it as a session file: `PLAN = {...}` followed by this code.
-- Everything here runs on Flycast's vblank callback, once a screen frame, so
-- inputs and memory reads are frame-exact and no OS-level input is used.
--
-- PLAN = {
--   out = 'path/results.txt',   -- where the log goes (one line per event)
--   map = { LP = {btn = 0x400}, A1 = {axis = 5}, ... },  -- game button -> pad
--   ready = 'lua expression',   -- true once the fight can be played
--   ready_timeout = 5400,       -- vblanks to wait for it
--   settle = 30,                -- vblanks after ready before the first test
--   tests = { {name = 'x', steps = {...}}, ... },
-- }
-- Steps (op = ...): wait n | wait_game n | until cond timeout [label] |
--   hold port dir btn [track] | release port | seq port {{d, b, n}...} |
--   pick port cond label yes-seq no-seq |
--   poke addr size value | pin addr size value | unpin addr |
--   snap name {{key, expr}...} | watch name {{key, expr}...} | unwatch name |
--   mark name | note text | fail text when cond
--
-- Log lines (space separated; the Python side parses them):
--   BOOT, READY vbl, T name, V test snap key value,
--   S test watch vbl gframe v1 v2 ..., M test name vbl gframe, E test text,
--   N test text, END test, DONE, LUAERR text

local mem, input, emu = flycast.memory, flycast.input, flycast.emulator
local out = io.open(PLAN.out, 'w')
local vbl = 0
local current = '-'

local function W(...)
  local parts = {}
  for i = 1, select('#', ...) do parts[#parts + 1] = tostring((select(i, ...))) end
  out:write(table.concat(parts, ' '), '\n')
end

-- Memory: addresses are Dreamcast addresses (0x8Cxxxxxx).
function u8(a) return mem.read8(a) & 0xFF end
function u16(a) return mem.read16(a) & 0xFFFF end
function u32(a) return mem.read32(a) & 0xFFFFFFFF end
function s8(a) local v = u8(a); if v >= 0x80 then v = v - 0x100 end; return v end
function s16(a) local v = u16(a); if v >= 0x8000 then v = v - 0x10000 end; return v end
function s32(a) local v = u32(a); if v >= 0x80000000 then v = v - 0x100000000 end; return v end
function f32(a) return (string.unpack('<f', string.pack('<I4', u32(a)))) end
function w8(a, v) mem.write8(a, v & 0xFF) end
function w16(a, v) mem.write16(a, v & 0xFFFF) end
function w32(a, v) mem.write32(a, v & 0xFFFFFFFF) end
function wf(a, v) mem.write32(a, (string.unpack('<I4', string.pack('<f', v)))) end
-- The point character of a side (0 or 1): vs_sys_work.team_w[side][0].
function PT(side) return u32(0x8C289608 + side * 12) end
function GFRAME() return u32(0x8C26825C) end
function VBL() return vbl end

local function writer(size)
  if size == 8 then return w8 elseif size == 16 then return w16
  elseif size == 32 then return w32 elseif size == 'f' then return wf end
  error('bad size ' .. tostring(size))
end

local function compile(expr)
  expr = expr:gsub("!=", "~=")
  local f, err = load('return ' .. expr, expr, 't')
  if not f then error('bad expression: ' .. expr .. ': ' .. err) end
  return f
end

local function fmt(v)
  if type(v) == 'number' and math.type(v) == 'float' then return string.format('%.4f', v) end
  if v == nil then return 'nil' end
  return tostring(v)
end

-- Input: per port, a held direction and buttons, plus a running sequence.
local DIRS = { UP = 0x10, DOWN = 0x20, LEFT = 0x40, RIGHT = 0x80 }
local ports = {}
for p = 1, 2 do ports[p] = { dir = 5, btn = {}, seq = nil, pressed = 0, axes = {} } end

local function facing_right(port)
  local b = PT(port - 1)
  if b == 0 then return port == 1 end
  return u8(b + 0x1D2) == 1
end

-- Numpad direction (relative to facing: 6 = forward) -> pad bits.
local function dir_bits(port, d, right)
  if d == nil or d == 5 then return 0 end
  local fwd, back = DIRS.RIGHT, DIRS.LEFT
  if not right then fwd, back = DIRS.LEFT, DIRS.RIGHT end
  local m = 0
  if d == 7 or d == 8 or d == 9 then m = m | DIRS.UP end
  if d == 1 or d == 2 or d == 3 then m = m | DIRS.DOWN end
  if d == 3 or d == 6 or d == 9 then m = m | fwd end
  if d == 1 or d == 4 or d == 7 then m = m | back end
  return m
end

-- A tracked hold (hold ... track): forward and back are toward and away from the
-- other side's point as it stands on this frame, not as this side faces, so a held
-- guard switches sides the frame the points cross over. Equal x keeps the last side.
local function toward_right(p, st)
  local me, op = PT(p - 1), PT(2 - p)
  if me ~= 0 and op ~= 0 then
    local dx = f32(op + 0x34) - f32(me + 0x34)
    if dx > 0 then st.track_right = true elseif dx < 0 then st.track_right = false end
  end
  if st.track_right == nil then st.track_right = facing_right(p) end
  return st.track_right
end

local function apply_inputs()
  for p = 1, 2 do
    local st = ports[p]
    local d, btn = st.dir, {}
    for _, b in ipairs(st.btn) do btn[#btn + 1] = b end
    local right, seq_dir = st.right, false
    if st.seq then
      local e = st.seq[st.si]
      if e then
        if e.d and e.d ~= 5 then d, seq_dir = e.d, true end
        for _, b in ipairs(e.b or {}) do btn[#btn + 1] = b end
      end
    end
    if st.track and not seq_dir then right = toward_right(p, st) end
    if right == nil then right = facing_right(p) end
    local mask, axes = dir_bits(p, d, right), {}
    for _, name in ipairs(btn) do
      local m = PLAN.map[name]
      if not m then error('unknown button ' .. name) end
      if m.btn then mask = mask | m.btn end
      if m.axis then axes[m.axis] = true end
    end
    if st.seq and st.seq[st.si] and st.seq[st.si].raw then
      mask = st.seq[st.si].raw          -- a recorded pad: Flycast's own button bits, as pressed
    end
    local off = st.pressed & ~mask
    if off ~= 0 then input.releaseButtons(p, off) end
    if mask ~= 0 then input.pressButtons(p, mask) end
    st.pressed = mask
    for ax, _ in pairs(st.axes) do if not axes[ax] then input.setAxis(p, ax, 0) end end
    for ax, _ in pairs(axes) do input.setAxis(p, ax, 65535) end
    st.axes = axes
  end
end

local function advance_seqs()
  for p = 1, 2 do
    local st = ports[p]
    if st.seq then
      st.left = st.left - 1
      if st.left <= 0 then
        st.si = st.si + 1
        local e = st.seq[st.si]
        if e then st.left = e.n or 1 else st.seq = nil end
      end
    end
  end
end

local function clear_inputs()
  for p = 1, 2 do
    local st = ports[p]
    st.dir, st.btn, st.seq, st.right, st.track, st.track_right = 5, {}, nil, nil, nil, nil
  end
end

-- Watches: sampled every vblank, logged when a value changes.
local watches = {}
local pins = {}

local function run_watches()
  for name, w in pairs(watches) do
    local vals = {}
    local changed = w.last == nil
    for i, e in ipairs(w.fns) do
      local ok, v = pcall(e)
      v = ok and fmt(v) or 'err'
      vals[i] = v
      if w.last and w.last[i] ~= v then changed = true end
    end
    if changed then
      W('S', current, name, vbl, GFRAME(), table.concat(vals, ' '))
      w.last = vals
    end
  end
end

local video_hook = nil                 -- set while a test is filmed (--video): runs every frame
local function yield()
  if video_hook then video_hook() end
  coroutine.yield()
end


local function wait_until(f, timeout)
  for _ = 1, timeout do
    if f() then return true end
    yield()
  end
  return f()
end

local ops = {}
function ops.wait(s) for _ = 1, s.n do yield() end end
function ops.wait_game(s)
  local start = GFRAME()
  if not wait_until(function() return GFRAME() - start >= s.n end, s.n * 4 + 60) then
    error('game frames did not advance')
  end
end
ops['until'] = function(s)
  local f = compile(s.cond)
  if not wait_until(f, s.timeout or 600) then
    error('timed out waiting for ' .. (s.label or s.cond))
  end
end
function ops.hold(s)
  local st = ports[s.port]
  st.dir, st.btn = s.dir or 5, s.btn or {}
  if s.dir and s.dir ~= 5 then st.right = facing_right(s.port) else st.right = nil end
  st.track, st.track_right = s.track or nil, nil
end
function ops.release(s)
  local st = ports[s.port]
  st.dir, st.btn, st.right, st.track, st.track_right = 5, {}, nil, nil, nil
end
function ops.seq(s)
  local st = ports[s.port]
  st.right = facing_right(s.port)
  st.seq, st.si, st.left = s.seq, 1, (s.seq[1] and s.seq[1].n) or 1
  if s.async then return end
  while st.seq do yield() end
  st.right = nil
end
-- Walk a side's point toward the other until `gap` apart or it stops getting closer
-- (the push boxes: two Ryus stop at 80).
function ops.approach(s)
  local st = ports[s.port]
  st.dir, st.btn, st.right = 6, {}, facing_right(s.port)
  local function d() return math.abs(f32(PT(0) + 0x34) - f32(PT(1) + 0x34)) end
  local best, still = d(), 0
  for _ = 1, s.timeout or 300 do
    yield()
    local now = d()
    if now <= s.gap then break end
    if now < best - 0.5 then best, still = now, 0 else still = still + 1 end
    if still >= 10 then break end
  end
  st.dir, st.right = 5, nil
  W('N', current, string.format('approach: %.1f apart', d()))
  if d() > s.gap + 40 then error(string.format('could not get within %d (%.1f apart)', s.gap, d())) end
end
function ops.poke(s) writer(s.size)(s.addr, s.value) end
function ops.poke_pt(s) writer(s.size)(PT(s.side) + s.off, s.value) end
function ops.poke_gs(s) w8(u32(0x8C26823C) + s.off, s.value) end
function ops.pin(s) pins[s.addr] = { writer(s.size), s.value }; writer(s.size)(s.addr, s.value) end
function ops.unpin(s) pins[s.addr] = nil end
function ops.snap(s)
  for _, kv in ipairs(s.exprs) do
    local ok, v = pcall(compile(kv[2]))
    W('V', current, s.name, kv[1], ok and fmt(v) or 'err')
  end
end
function ops.watch(s)
  local fns = {}
  for i, kv in ipairs(s.exprs) do fns[i] = compile(kv[2]) end
  watches[s.name] = { fns = fns }
  W('W', current, s.name, table.concat((function()
    local k = {}; for i, kv in ipairs(s.exprs) do k[i] = kv[1] end; return k end)(), ' '))
end
function ops.unwatch(s) watches[s.name] = nil end
-- Expressions can read the screen frame (VBL()) and the frame of each mark in this
-- test so far (MARKS.name): "frames since" sums for s.punish's `left`, say.
MARKS = {}
function VBL() return vbl end
function ops.mark(s) MARKS[s.name] = vbl; W('M', current, s.name, vbl, GFRAME(), os.time()) end
function ops.note(s) W('N', current, s.text) end
-- Plays one of two input sequences, chosen by a condition read on this frame.
function ops.pick(s)
  local yes = compile(s.cond)() and true or false
  W('N', current, 'pick ' .. s.label .. ' ' .. (yes and 'yes' or 'no'))
  local seq = yes and s.yes or s.no
  -- an empty branch plays nothing: the sequence already playing on the port goes on
  if #seq == 0 then return end
  ops.seq({port = s.port, seq = seq, async = s.async})
end
function ops.fail(s) if compile(s.cond)() then error(s.text) end end

local function run_steps(steps)
  for _, s in ipairs(steps) do
    local f = ops[s.op]
    if not f then error('unknown op ' .. tostring(s.op)) end
    f(s)
  end
end

-- Flycast hotkeys (a state kept in memory: save, load). A save from inside this
-- callback deadlocks Flycast, so run.py presses the key in the window and answers
-- in ack.txt.
local req_n = 0
function request(key, arg)
  req_n = req_n + 1
  if arg then W('REQ', req_n, key, arg) else W('REQ', req_n, key) end
  out:flush()
  local ack = PLAN.out:gsub('results%.txt$', 'ack.txt')
  for _ = 1, 900 do
    yield()
    local f = io.open(ack, 'r')
    if f then
      local s = f:read('*a'); f:close()
      if tonumber(s) == req_n then return true end
    end
  end
  return false
end

-- Back to a saved state ('load': the fight's start, in memory; 'cpload': the
-- checkpoint, on disk): the game frame it came back to, once the game's clock has
-- gone back, or nil.
--
-- It doesn't wait for run.py's answer: it watches for the first screen frame
-- after the load (the game's clock gone back), which is the same frame of the
-- saved state every time, and returns on it; so every test that loads a state
-- carries on from the same frame. (Waiting for the answer let a varying number
-- of frames run first.)
-- Which slot holds what. Normally the fight's start is in memory ('load') and a
-- test's checkpoint on disk ('cpload'). When the disk slot holds the cached boot
-- (run.py's boot cache), that exact frame is the fight's start, and checkpoints go
-- in memory: a memory save lands whenever Flycast reads the key, a few idle frames
-- later or sooner from run to run, so starting from it wasn't repeatable.
local START_LOAD, CP_SAVE, CP_LOAD = 'load', 'cpsave', 'cpload'

local function load_state(key)
  clear_inputs()
  local before = GFRAME()
  req_n = req_n + 1
  W('REQ', req_n, key or 'load'); out:flush()
  for _ = 1, 300 do
    yield()
    local g = GFRAME()
    if g < before then return g end
  end
  return nil
end

-- Checkpoints (s.checkpoint in dsl.py): a test's state saved once, on disk, for
-- the tests after it whose steps up to it are the same. A kept checkpoint (keep) also
-- carries what the saving test logged before it: its marks here (shifted onto the loading
-- test's screen frames), its rows and notes in run.py; one with settle runs on to the game
-- frame `settle` after its step, so every test carries on from the same frame however late
-- the save landed.
local cp = { key = nil, gf = nil }
local SETUP_OPS = { watch = true, unwatch = true, pin = true, unpin = true, hold = true, release = true }

-- Hold the emulator inside this callback until run.py has sent a key (its ack):
-- no frames run while it is on its way.
local function request_held(key, arg)
  req_n = req_n + 1
  if arg then W('REQ', req_n, key, arg) else W('REQ', req_n, key) end
  out:flush()
  -- up to 15 s: Flycast's own screenshot now and then takes about 5 s to be saved
  local ack, t0 = PLAN.out:gsub('results%.txt$', 'ack.txt'), os.clock()
  while os.clock() - t0 < 15 do
    local f = io.open(ack, 'r')
    if f then
      local v = f:read('*a'); f:close()
      if tonumber(v) == req_n then return true end
    end
  end
  return false
end

-- --video: every frame from here captured (the emulator is held while each is
-- saved), frame skip off so each is drawn. Frame k of the clip (1-based) is the
-- screen at vblank first_vbl + k - 1, the vblank numbering of the watch rows and
-- marks. A test films from its first step, or from its checkpoint when it resumes
-- there, or between its clip_start and clip_stop steps if it has them.
-- For a clip's sound (sound.py) the same frames play at normal speed with no pictures:
-- PLAN.sound is a folder, and a file is written there on the clip's first frame and one
-- (.end) after its last, which the recorder logs against the sound. The sound chip's
-- master volume is 0 up to the clip's first frame and for 45 frames after its last, so the
-- recording's sound begins as long after the first mark as this Flycast's sound runs late, which
-- is a different time on every start, and lasts as long as the clip's frames (sound.problem).
-- A state load brings the game's volume back, so a clip that starts on one is heard from the frame
-- before its first: a third file (.early) says so.
local MVOL, volume = 0xA0702800, nil   -- the sound chip's master volume, and the game's own setting of it
local open = false                     -- it was up during the frame before this one
local function mute()
  local v = u8(MVOL)
  open = v ~= 0
  if open then volume = v end
  w8(MVOL, 0)
end
local film = nil                       -- { name, dir, first_vbl, first_gf, n }
local function sound_mark(f, tail)
  local h = io.open(PLAN.sound .. f.dir .. tail, 'w')
  if h then h:write(tostring(vbl)); h:close() end
end
local function film_stop()
  if not film then return end
  video_hook = nil
  local muted = PLAN.sound and film.n > 0
  if muted then sound_mark(film, '.end') end
  W('CLIP', film.name, film.dir, film.first_vbl or -1, film.first_gf or -1, film.n)
  film = nil
  if muted then
    for _ = 1, 45 do mute(); yield() end
  end
end
local function film_start(name)
  if not (PLAN.video or PLAN.sound) or film then return end
  pcall(function() flycast.config.video.SkipFrame = 0 end)
  local f = { name = name, dir = string.format('%s_%s', PLAN.shot_prefix or 's', name), n = 0 }
  film = f
  W('VIDEO', name, f.dir, vbl, GFRAME())
  video_hook = function()
    if f.n >= (PLAN.video_max or 1500) then return end
    if f.n == 0 then f.first_vbl, f.first_gf = vbl, GFRAME() end
    f.n = f.n + 1
    if PLAN.sound then
      if f.n == 1 then
        w8(MVOL, volume or 15)
        sound_mark(f, '')
        if open then sound_mark(f, '.early') end
      end
      return
    end
    request_held('frame', string.format('%s/%05d', f.dir, f.n))
  end
end
local function test_films_itself(t)
  for _, st in ipairs(t.steps) do if st.op == 'clip_start' then return true end end
  return false
end

-- A screenshot of the window, for a person to see what happened (run.py puts the
-- original game's and the fix's side by side). Flycast is paused while it's taken.
--
-- The emulator is held inside this frame callback until run.py has the picture
-- (it doesn't step while the callback runs), so the window shows this very frame,
-- fast-forward or not. Frame skip is off for one frame first, so it is drawn.
function ops.shot(s)
  if PLAN.sound then return end           -- taken already, while it was filmed
  local file = string.format('%s_%s_%s', PLAN.shot_prefix or 's', current, s.label)
  local skip
  pcall(function() skip = flycast.config.video.SkipFrame; flycast.config.video.SkipFrame = 0 end)
  yield(); yield()
  local got = request_held('shot', file)
  if skip then pcall(function() flycast.config.video.SkipFrame = skip end) end
  if got then W('SHOT', current, s.label, file .. '.png') else W('N', current, 'shot ' .. s.label .. ' not taken') end
  if film and film.n > 0 then W('VSHOT', current, s.label, film.n) end   -- the clip's frame (1-based)
end

-- s.punish (dsl.py): choose the follow-up on this very frame and start it now.
-- Read: the distance, the frames the other side has left before it is free (the
-- test's expression; none: no limit), and its guard: guarding (action 0x12) or not,
-- and its stance (+0x1F9: 0 standing, 1 crouching, 2 in the air). A candidate fits
-- when its reach for that stance covers the distance (after its approach: a dash
-- adds its distance; a walk closes any gap at its speed), it gets through that guard
-- (`beats`; anything does when the other side isn't guarding), and its first active
-- frame comes in time: lag + approach frames + startup <= left (the press reaches
-- the game `lag` frames on, on frame P say, and the move is active from P + startup
-- - 1: Magneto's s.LP reaching the game on 72 hits on 74). The pick: the soonest
-- active frame, then no approach before an approach, then the longer reach. Logged
-- as snaps <name>.index (1-based; 0: none fitted, the fallback ran), .dist, .left,
-- .guard ('none', 'stand', 'crouch', 'air'), .frames (the pick's frames to active),
-- and a note with every candidate's verdict.
local STANCES = { [0] = 'stand', [1] = 'crouch', [2] = 'air' }
function ops.punish(s)
  local function val(e)
    if e == nil then return nil end
    if type(e) == 'number' then return e end
    return tonumber(compile(e)())
  end
  local d = val(s.dist) or math.huge
  local left = val(s.left)                       -- nil: no limit
  local stance = STANCES[val(s.opp_stance) or 0] or 'stand'
  local guarding = val(s.opp_act) == 0x12
  local guard = guarding and stance or 'none'
  local lag = s.lag or 0
  local best, bi, bt, why = nil, nil, nil, {}
  for i, c in ipairs(s.cands) do
    local r = type(c.reach) == 'table' and c.reach[stance] or (type(c.reach) == 'number' and c.reach or nil)
    local ap, frames, ok, reason = c.approach, 0, true, nil
    local beats = not guarding
    for _, b in ipairs(c.beats or {}) do if b == 'any' or b == stance then beats = true end end
    if r == nil then ok, reason = false, 'no reach on a ' .. stance .. 'ing target'
    elseif not beats then ok, reason = false, 'blocked by a ' .. stance .. 'ing guard'
    elseif ap and ap.kind == 'walk' then
      frames = math.max(0, math.ceil((d - r) / ap.speed))
    elseif ap and ap.kind == 'dash' then
      frames = ap.frames
      if d > r + ap.dist then ok, reason = false, string.format('reach %s + dash %s < %s', fmt(r), fmt(ap.dist), fmt(d)) end
    elseif d > r then ok, reason = false, string.format('reach %s < %s', fmt(r), fmt(d)) end
    local t = lag + frames + c.startup
    if ok and left and t > left then ok, reason = false, string.format('active in %d, %s left', t - 1, fmt(left)) end
    why[#why + 1] = string.format('%s%s: %s', c.name, ap and (' (' .. ap.kind .. ')') or '',
                                  ok and string.format('fits, active in %d', t - 1) or reason)
    if ok then
      local rank = { t, ap and 1 or 0, -r }
      local better = not best
      if best then
        for k = 1, 3 do if rank[k] ~= bt[k] then better = rank[k] < bt[k]; break end end
      end
      if better then best, bi, bt = c, i, rank end
    end
  end
  local nm = s.name or 'choice'
  W('V', current, nm, 'index', bi or 0)
  W('V', current, nm, 'dist', fmt(d))
  W('V', current, nm, 'left', left and fmt(left) or 'nil')
  W('V', current, nm, 'guard', guard)
  W('V', current, nm, 'frames', best and (bt[1] - 1) or 'nil')
  local head = string.format('%s: guard %s, distance %s, %s frames left, lag %d', nm, guard, fmt(d),
                             left and fmt(left) or 'no limit on the', lag)
  if not best then
    W('N', current, head .. '; none fits: the fallback. ' .. table.concat(why, '; '))
    run_steps(s.fallback or {})
    return
  end
  W('N', current, string.format('%s; chose %s%s. %s', head, best.name,
                                best.approach and (' after a ' .. best.approach.kind) or '', table.concat(why, '; ')))
  local seq, ap = {}, best.approach
  if ap and ap.kind == 'walk' then
    -- closed loop: toward the other point until the move reaches (or the walk's time is up),
    -- then the move. Tracked: a point that has just landed over the other side still faces
    -- the old way for a few frames, and "forward" as faced walks him away.
    local st = ports[s.port]
    st.dir, st.btn, st.right, st.track, st.track_right = 6, {}, nil, true, nil
    local r = type(best.reach) == 'table' and best.reach[stance] or best.reach
    for _ = 1, ap.timeout or 120 do
      if (val(s.dist) or math.huge) <= r then break end
      yield()
    end
    st.dir, st.track, st.track_right = 5, nil, nil
  elseif ap and ap.kind == 'dash' then
    local n = 0
    for _, e in ipairs(ap.seq) do seq[#seq + 1] = e; n = n + e.n end
    if ap.frames > n then seq[#seq + 1] = { d = 5, b = {}, n = ap.frames - n } end
  end
  for _, e in ipairs(best.seq) do seq[#seq + 1] = e end
  ops.seq({ port = s.port, seq = seq, async = s.async })
end

function ops.clip_start(s) film_start(current) end
function ops.clip_stop(s) film_stop() end
-- a file written on this frame (its vblank inside), for a tool outside watching the game in
-- real time
function ops.touch(s)
  local f = io.open(s.path, 'w')
  if f then f:write(tostring(vbl)); f:close() end
end

-- CP test name vbl gframe key mode veq: mode save/load (kept: ksave/kload); veq, the
-- saving test's screen frame for this game frame (run.py shifts its rows by it)
local function at_checkpoint(name, key, mode, veq)
  for _, w in pairs(watches) do w.last = nil end      -- a full row of every watch from here
  W('CP', current, name, vbl, GFRAME(), key or '-', mode or '-', veq or vbl)
end

local PORT_KEYS = { 'dir', 'btn', 'right', 'track', 'track_right' }
local function port_state()
  local held = {}
  for p = 1, 2 do
    held[p] = {}
    for _, k in ipairs(PORT_KEYS) do held[p][k] = ports[p][k] end
  end
  return held
end
local function set_ports(held)
  for p = 1, 2 do for _, k in ipairs(PORT_KEYS) do ports[p][k] = held[p][k] end end
end

-- on to game frame `target`, the checkpoint's step + its settle
local function settle_to(name, target)
  if GFRAME() > target then
    error(string.format('checkpoint %s: on game frame %d, past %d: settle longer', name, GFRAME(), target))
  end
  for _ = 1, 600 do
    if GFRAME() >= target then return end
    yield()
  end
  error('checkpoint ' .. name .. ': game frames did not advance')
end

function ops.checkpoint(s)
  if s.settle then
    -- a sequence playing can't be carried over: no checkpoint, the test plays on whole
    for p = 1, 2 do
      if ports[p].seq then
        W('N', current, 'checkpoint ' .. s.name .. ' skipped: a sequence plays on port ' .. p)
        for _ = 1, s.settle do yield() end              -- as s.wait(settle)
        return
      end
    end
  end
  local held = {}
  for p = 1, 2 do local st = ports[p]; held[p] = { st.dir, st.btn, st.right } end
  local ports0 = port_state()
  cp.key, cp.gf = nil, nil
  -- Frame skip off: fast-forward then runs at the screen's 60 frames a second, so
  -- the save lands a frame or two after this step, not dozens (turbo).
  local skip
  pcall(function() skip = flycast.config.video.SkipFrame; flycast.config.video.SkipFrame = 0 end)
  local g0, seen = GFRAME(), {}
  seen[g0] = vbl
  if not request_held(CP_SAVE) then error('checkpoint: Flycast did not take the save key') end
  for _ = 1, 30 do                                    -- the save happens as the key is read
    yield()
    local g = GFRAME()
    if seen[g] == nil then seen[g] = vbl end
  end
  if skip then pcall(function() flycast.config.video.SkipFrame = skip end) end
  local g1 = GFRAME()
  local g = load_state(CP_LOAD)                        -- back to the saved frame, as the others will be
  if not (g and g >= g0 and g <= g1) then
    error(string.format('checkpoint: the load came back to game frame %s, not one in %d-%d',
                        tostring(g), g0, g1))
  end
  cp.key, cp.gf = s.key, g
  for p = 1, 2 do local st = ports[p]; st.dir, st.btn, st.right = held[p][1], held[p][2], held[p][3] end
  W('N', current, string.format('checkpoint %s saved at game frame %d, %d frames after the step',
                                s.name, g, g - g0))
  if s.keep then
    set_ports(ports0)
    cp.g0, cp.veq, cp.ports, cp.marks = g0, seen[g], ports0, {}
    for k, v in pairs(MARKS) do cp.marks[k] = v end
    at_checkpoint(s.name, s.key, 'ksave', seen[g])
  else
    at_checkpoint(s.name, s.key, 'save')
  end
  if s.settle then settle_to(s.name, g0 + s.settle) end
end

-- A test whose checkpoint is saved: load it, set up the runner as the steps before
-- it left it, and run the rest. False if it couldn't (the test then starts over).
local function from_checkpoint(t)
  -- the last of its checkpoints that is the one saved
  local ci
  for k, st in ipairs(t.steps) do
    if st.op == 'checkpoint' and cp.key ~= nil and st.key == cp.key then ci = k end
  end
  if not ci then return false end
  local g = load_state(CP_LOAD)
  if g ~= cp.gf then
    W('N', t.name, 'checkpoint load failed (game frame ' .. tostring(g) .. '): from the start')
    cp.key = nil
    return false
  end
  for k = 1, ci - 1 do
    local st = t.steps[k]
    if SETUP_OPS[st.op] then ops[st.op](st) end
  end
  local s = t.steps[ci]
  if s.keep then
    set_ports(cp.ports)
    for k, v in pairs(cp.marks) do MARKS[k] = v + (vbl - cp.veq) end
    at_checkpoint(s.name, s.key, 'kload', vbl)
  else
    at_checkpoint(s.name, s.key, 'load')
  end
  if s.settle then settle_to(s.name, cp.g0 + s.settle) end
  local clip_before = false             -- a clip_start before the checkpoint starts here
  for k = 1, ci - 1 do if t.steps[k].op == 'clip_start' then clip_before = true end end
  if clip_before or not test_films_itself(t) then film_start(t.name) end   -- filmed from the checkpoint
  local rest = {}
  for k = ci + 1, #t.steps do rest[#rest + 1] = t.steps[k] end
  run_steps(rest)
  return true
end

-- Between tests: let the fight settle, then health, meter and places as at the start.
function reset(start)
  clear_inputs()
  wait_until(function()
    return u8(0x8C2895F6) == 0 and u8(PT(0) + 0x1D0) <= 1 and u8(PT(1) + 0x1D0) <= 1
  end, 900)
  for k = 0, 5 do
    local b = 0x8C268340 + k * 0x5A4
    w16(b + 0x420, 144); w16(b + 0x424, 144)
  end
  for _, z in ipairs(PLAN.reset_zero or {}) do         -- features' own state (from the build)
    for a = z[1], z[1] + z[2] - 1 do w8(a, 0) end
  end
  for k = 0, 5 do
    local b = 0x8C268340 + k * 0x5A4
    w16(b + 0x3EA, 0)                    -- Speed-Up's timer
  end
  w8(0x8C212CCC + 13, 1)                 -- Training's infinite gauge back on
  w8(u32(0x8C26823C) + 0xAA, 1)
  -- The places, held for a second: the camera follows the points slowly (its own
  -- smoothing, from state not found in memory yet), and until it is back the
  -- screen's edges would push them in from wherever it was left.
  local mid = (start[0].x + start[1].x) / 2
  for a = 1, 60 do
    for side = 0, 1 do
      wf(PT(side) + 0x34, start[side].x)
      wf(PT(side) + 0x5C, 0.0); wf(PT(side) + 0x60, 0.0)
    end
    if a == 1 then
      for _, c in ipairs({0x8C26A524, 0x8C26A530, 0x8C26A56C, 0x8C26A578, 0x8C26A5C4, 0x8C26A5D0}) do
        wf(c, mid)                       -- the camera's x (six copies) and the screen's edges
      end
      wf(0x8C26A5A0, mid - 320); wf(0x8C26A5A4, mid + 320)
    end
    yield()
  end
  for _ = 1, 20 do yield() end
end

local function main()
  W('BOOT')
  local t_boot = os.time()
  local run_skip
  if PLAN.boot_skip then                 -- draw fewer frames while it boots (nothing to see)
    pcall(function() run_skip = flycast.config.video.SkipFrame; flycast.config.video.SkipFrame = PLAN.boot_skip end)
  end
  local ready = compile(PLAN.ready)
  local from_cache = false
  if PLAN.boot_cache_load then
    -- The fight's start as an earlier boot of this same build left it (run.py's
    -- boot cache, in Flycast's disk state slot): load it instead of booting. If the
    -- fight isn't live soon after, the boot just carries on.
    if request('cpload') then
      for _ = 1, 120 do
        yield()
        if ready() then from_cache = true; break end
      end
    end
    W('BOOTCACHE', from_cache and 'loaded' or 'missed')
  end
  -- preround: both sides hold forward from the round intro (phases 1-3) on, through
  -- the settle after the round goes live. PRE_MOVE / PRE_MOVE2: how far side 1 / 2
  -- walked before the round went live; PRE_HELD: intro frames held; LIVE_MOVE1 /
  -- LIVE_MOVE2: vblanks from the round going live to that side's first step (-1: none)
  PRE_MOVE, PRE_MOVE2, PRE_HELD, LIVE_MOVE1, LIVE_MOVE2 = 0, 0, 0, -1, -1
  local pre_x = {}
  local function booting()
    if PLAN.preround then
      local ph = u8(0x8C2895F0)
      if ph >= 1 and ph <= 3 and PT(0) ~= 0 and PT(1) ~= 0 then
        -- --video: the round intro itself is filmed, from its first frame on through
        -- the test (one clip, under the session's one test)
        if not film then film_start(PLAN.tests[1].name) end
        PRE_HELD = PRE_HELD + 1
        ports[1].dir, ports[1].right = 6, true
        ports[2].dir, ports[2].right = 6, false
        local x1, x2 = f32(PT(0) + 0x34), f32(PT(1) + 0x34)
        pre_x[1], pre_x[2] = pre_x[1] or x1, pre_x[2] or x2
        PRE_MOVE = math.max(PRE_MOVE, math.abs(x1 - pre_x[1]))
        PRE_MOVE2 = math.max(PRE_MOVE2, math.abs(x2 - pre_x[2]))
      end
    end
    if vbl % 100 == 0 then                 -- heartbeat: the game's state while it boots
      W('B', vbl, os.time() - t_boot, string.format('status=%d mode=%d phase=%d', u8(0x8C268254),
        u8(u32(0x8C26823C) + 0x4C), u8(0x8C2895F0)))
    end
    return ready()
  end
  if not wait_until(booting, PLAN.ready_timeout or 5400) then
    W('LUAERR fight never became ready')
    W('DONE')
    return
  end
  W('READY', vbl, os.time() - t_boot)
  if run_skip and not film then pcall(function() flycast.config.video.SkipFrame = run_skip end) end
  -- the game's speed: an extra logic frame each speed_rate screen frames (6, 4, 2 by
  -- the turbo setting; 0 = none), on the same pad reading (s_play.c play_move)
  W('N', '-', string.format('game speed: speed_rate=%d speed_cnt=%d', u8(0x8C2895F0 + 0x30), u8(0x8C2895F0 + 0x31)))
  if PLAN.preround then
    -- still holding forward: the first frame each side steps once the round is live.
    -- Timed from the frame it goes live, before the wall-clock wait below: walking in,
    -- the two meet within about 25 frames, and a later start would see no step.
    local live, x0 = vbl, { f32(PT(0) + 0x34), f32(PT(1) + 0x34) }
    for _ = 1, math.max(PLAN.settle or 30, 60) do
      yield()
      if LIVE_MOVE1 < 0 and math.abs(f32(PT(0) + 0x34) - x0[1]) > 0.5 then LIVE_MOVE1 = vbl - live end
      if LIVE_MOVE2 < 0 and math.abs(f32(PT(1) + 0x34) - x0[2]) > 0.5 then LIVE_MOVE2 = vbl - live end
    end
    clear_inputs()
  end
  if PLAN.fast_boot then
    -- run.py fast-forwards the boot (Flycast's Tab); wait here, in the idle fight,
    -- until it has put the speed back (go.txt), or 15 s. In turbo (the default)
    -- the tests run fast-forwarded too: this callback still runs once an emulated
    -- frame, so inputs and reads stay frame-exact; only the drawing skips frames.
    W('FFWAIT')
    local go, t0 = PLAN.out:gsub('results%.txt$', 'go.txt'), os.time()
    while os.time() - t0 < 15 do
      for _ = 1, 10 do yield() end
      local f = io.open(go, 'r')
      if f then f:close(); break end
    end
    if not PLAN.turbo or film then
      pcall(function() flycast.config.video.SkipFrame = 0 end) -- draw every frame again
    end
  end
  -- The first 48 frames of a live round refuse every throw (bit 8 of vs_sys_work's ctrl_flag,
  -- 0x8C2895F1: the throw check pl_catch_ck reads it). How far into them the wait above ends is
  -- wall-clock, so a state saved inside them can make throws miss: let them pass first.
  if not PLAN.preround then
    wait_until(function() return u8(0x8C2895F1) & 8 == 0 end, 300)
  end
  for _ = 1, PLAN.settle or 30 do yield() end
  -- Where the fight started: each test is put back here (Flycast can't save a
  -- state from inside this callback, so the tests share one fight).
  local start = {}
  for side = 0, 1 do start[side] = { x = f32(PT(side) + 0x34), y = f32(PT(side) + 0x38) } end
  -- Each test after the first starts from this moment again: a state saved in
  -- memory and loaded back (the same RAM, so the same fight to the frame). The
  -- reset by hand below is used only if Flycast didn't load it.
  local saved = false
  local disk_start = false              -- the disk slot holds the cached boot: the fight's start
  if from_cache then
    -- The fast-forward wait above ends on a wall-clock signal, so a varying number of
    -- idle frames have run: back to the cached moment itself. Every session of this
    -- build then starts on the same game frame, as the boot that saved it did.
    local g = load_state('cpload')
    disk_start = g ~= nil
    W('N', '-', 'boot cache: back to the cached frame ' .. tostring(g))
  end
  if PLAN.boot_cache_save and not from_cache then
    -- this build's first boot: keep the fight's start on disk for the next launch
    if request_held('cpsave') then
      for _ = 1, 30 do yield() end
      W('BOOTCACHE', 'saved')
      disk_start = load_state('cpload') ~= nil   -- and start from that frame, as later runs will
    end
  end
  if PLAN.states then                 -- every test starts from it, one test or many
    if disk_start then
      START_LOAD, CP_SAVE, CP_LOAD = 'cpload', 'save', 'load'
      saved = true
      W('N', '-', 'tests start from the cached boot (disk slot); checkpoints in memory')
    else
      saved = request('save')
      for _ = 1, 30 do yield() end       -- the save happens as the key is read
      W('N', '-', 'state saved: ' .. tostring(saved))
    end
  end
  for i, t in ipairs(PLAN.tests) do
    current = t.name
    MARKS = {}
    W('T', t.name, vbl, GFRAME())
    local ok, err = pcall(function()
      if from_checkpoint(t) then return end
      -- every test, the first too, starts from the saved state: the same fight to the
      -- frame wherever it is in the session, and on every build
      -- (The first test of a session that starts from the disk slot is on that frame
      -- already: the load just above put it there, and loading it again wouldn't take
      -- the game's clock back, so load_state couldn't see it happen.)
      if (i > 1 or saved) and not (i == 1 and disk_start) then
        if not (saved and load_state(START_LOAD)) then
          if saved then W('N', t.name, 'state load failed: reset by hand') end
          reset(start)
        end
      end
      -- filmed from here, its first step: each test starts from the saved state, so
      -- its clip on two builds starts on the same game frame
      if not test_films_itself(t) then film_start(t.name) end
      run_steps(t.steps)
    end)
    film_stop()
    if not ok then W('E', current, tostring(err)) end
    watches, pins = {}, {}
    clear_inputs()
    W('END', t.name, vbl, GFRAME())
    current = '-'
    yield()
  end
  W('DONE')
end

local co = coroutine.create(main)
local finished = false

local function tick()
  vbl = vbl + 1
  for a, p in pairs(pins) do p[1](a, p[2]) end
  if PLAN.sound and not film then mute() end
  if not finished then
    local ok, err = coroutine.resume(co)
    if not ok then W('LUAERR', tostring(err)); W('DONE'); finished = true end
    if coroutine.status(co) == 'dead' then finished = true end
  end
  apply_inputs()
  advance_seqs()
  run_watches()
  out:flush()
end

local function overlay()
  if film then return end                -- not in the pictures
  pcall(function()
    flycast.ui.beginWindow('autotest', 10, 10, 300, 0)
    flycast.ui.text(finished and 'done' or ('test: ' .. current))
    flycast.ui.endWindow()
  end)
end

flycast_callbacks = {
  vblank = function()
    local ok, err = pcall(tick)
    if not ok then W('LUAERR', tostring(err)); out:flush() end
  end,
  overlay = overlay,
}
