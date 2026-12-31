-- Rides the bull with the real BullGame, BullUI, Link and BullRide against a small stand-in for Roblox.
--   lune run tests/bull_ride/check.luau
-- 1. A disc is in the loop of the button to press, opposite to the buck,
--    just as the buck lands.
-- 2. Pressing then holds you on; a press long before does nothing, just before or the wrong button misses.
-- 3. On Auto the discs of the next ride come down before it starts, and don't jump when it does.
-- 4. Auto, Leave, the level bar and the loops don't cover each other on a computer or a phone.
-- 5. The server, stepping the same presses, gets the same ride.
-- 6. In the tutorial the bull, the discs and the camera stand still for each tip, and a press
--    just after one is as good as ever.
-- 7. Every buck in a row makes the bull faster and pays more, up to 50%; a mistake puts both back.
-- 8. No two bulls are the same, and their combos leave time for thumbs.
-- With a folder and a screen size it also writes what is on the screen, for a picture:
--   lune run tests/bull_ride/check.luau /tmp/shots 1280 760
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local UDim2, Vector2, Vector3, CFrame, Color3, Enum = roblox.UDim2, roblox.Vector2, roblox.Vector3, roblox.CFrame, roblox.Color3, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

---------------------------------------------------------------------------
-- Time
---------------------------------------------------------------------------
local clock = 100
local sleeping = {}
local fakeTask = {}
function fakeTask.spawn(f, ...)
	local co = if type(f) == "thread" then f else coroutine.create(f)
	local ok, err = coroutine.resume(co, ...)
	assert(ok, err)
	return co
end
fakeTask.defer = fakeTask.spawn
function fakeTask.wait(s)
	table.insert(sleeping, { at = clock + (s or 0), co = coroutine.running() })
	return coroutine.yield()
end
function fakeTask.delay(s, f)
	table.insert(sleeping, { at = clock + s, co = coroutine.create(f) })
end

---------------------------------------------------------------------------
-- Instances: tables that remember what was set, with parents and signals
---------------------------------------------------------------------------
local function signal()
	local s = { fns = {} }
	function s:Connect(f)
		table.insert(self.fns, f)
		return { Disconnect = function()
			local i = table.find(self.fns, f)
			if i then
				table.remove(self.fns, i)
			end
		end }
	end
	function s:Fire(...)
		for _, f in table.clone(self.fns) do
			f(...)
		end
	end
	return s
end

local screen = Vector2.new(1280, 760)
local methods = {}
local meta = {}
local EVENTS = { InputBegan = true, InputEnded = true, MouseEnter = true, MouseLeave = true, MouseButton1Down = true, MouseButton1Up = true, Activated = true, Destroying = true }
local DEFAULTS = {
	Size = UDim2.new(), Position = UDim2.new(), AnchorPoint = Vector2.zero, Visible = true, Rotation = 0, ZIndex = 1, Text = "", Scale = 1, Transparency = 0,
	BackgroundTransparency = 0, ImageTransparency = 0, TextTransparency = 0, Thickness = 1, Enabled = true, ImageColor3 = Color3.new(1, 1, 1), BackgroundColor3 = Color3.new(1, 1, 1), Image = "",
}
function meta.__index(self, key)
	local p = rawget(self, "p")
	if methods[key] then
		return methods[key]
	elseif p[key] ~= nil then
		return p[key]
	elseif EVENTS[key] then
		p[key] = signal()
		return p[key]
	elseif key == "AbsoluteSize" then
		return screen -- only asked of roots, which fill the screen
	end
	return DEFAULTS[key]
end
function meta.__newindex(self, key, value)
	local p = rawget(self, "p")
	if key == "Parent" then
		if p.Parent then
			table.remove(p.Parent.children, table.find(p.Parent.children, self) :: number)
		end
		if value then
			table.insert(value.children, self)
		end
	end
	p[key] = value
end
local function make(class: string)
	return setmetatable({ p = { ClassName = class, Name = class }, children = {} }, meta) :: any
end
function methods:GetPropertyChangedSignal(key)
	local name = "changed " .. key
	self.p[name] = self.p[name] or signal()
	return self.p[name]
end
function methods:GetDescendants()
	return {}
end
function methods:GetChildren()
	return table.clone(self.children)
end
function methods:FindFirstChildOfClass(class)
	for _, c in self.children do
		if c.ClassName == class then
			return c
		end
	end
	return nil
end
function methods:FindFirstChild(name)
	for _, c in self.children do
		if c.Name == name then
			return c
		end
	end
	return nil
end
function methods:IsDescendantOf()
	return true
end
function methods:Destroy()
	self.Parent = nil
end
function methods:IsA(class)
	return self.ClassName == class
end

---------------------------------------------------------------------------
-- Services and modules
---------------------------------------------------------------------------
local tweens = {}
local services: { [string]: any } = {}
services.TweenService = { Create = function(_, object, info, goal)
	return { Play = function()
		for key, to in goal do
			table.insert(tweens, { object = object, key = key, from = object[key], to = to, began = clock, time = info.Time })
		end
	end, Cancel = function() end }
end }
local lastInput = Enum.UserInputType.Keyboard
services.UserInputService = { TouchEnabled = false, KeyboardEnabled = true, InputBegan = signal(), LastInputTypeChanged = signal(), GetLastInputType = function()
	return lastInput
end }
services.GuiService = { ReducedMotionEnabled = false }
services.ContentProvider = { PreloadAsync = function() end }
local bound = {}
services.ContextActionService = {
	BindActionAtPriority = function(_, name, fn, _, _, ...)
		for _, key in { ... } do
			bound[key.Name] = fn
		end
	end,
	UnbindAction = function() end,
}
local camera = make("Camera")
camera.ViewportSize, camera.CFrame = screen, CFrame.new()
local fakeWorkspace = make("Workspace")
fakeWorkspace.CurrentCamera = camera

local stubs: { [string]: any } = {}
local loaded: { [string]: any } = {}
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "Parent" then
				return node(string.match(path, "^(.*)/[^/]+$") :: string)
			elseif key == "WaitForChild" or key == "FindFirstChild" then
				return function(_, name)
					return node(path .. "/" .. name)
				end
			end
			return node(path .. "/" .. key)
		end,
	})
end
services.ReplicatedStorage = { WaitForChild = function()
	return node("src/shared")
end, FindFirstChild = function()
	return node("src/shared")
end }
local function load(path: string)
	if stubs[path] then
		return stubs[path]
	end
	if loaded[path] == nil then
		loaded[path] = luau.load(luau.compile(fs.readFile(path .. ".luau")), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					return services[name] or {}
				end },
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				workspace = fakeWorkspace,
				task = fakeTask,
				os = { clock = function()
					return clock
				end },
				typeof = function(v)
					return if type(v) == "table" and getmetatable(v :: any) == meta then "Instance" else typeof(v)
				end,
				warn = function(...)
					check("no warnings", false, table.concat({ ... }, " "))
				end,
				Vector3 = Vector3, Vector2 = Vector2, CFrame = CFrame, Color3 = Color3, Enum = Enum, UDim2 = UDim2, UDim = roblox.UDim, Rect = roblox.Rect, Font = roblox.Font,
				Instance = { new = make }, ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint,
				NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint,
				TweenInfo = { new = function(t)
					return { Time = t }
				end },
				-- Any generator will do, as long as a seed always gives the same ride.
				Random = { new = function(seed)
					local x = seed % 2147483646 + 1
					local function nextOne()
						x = x * 48271 % 2147483647
						return x / 2147483647
					end
					return { NextNumber = function(_, a, b)
						return (a or 0) + nextOne() * ((b or 1) - (a or 0))
					end, NextInteger = function(_, a, b)
						return a + math.floor(nextOne() * (b - a + 1))
					end }
				end },
			},
		})()
	end
	return loaded[path]
end

local playerGui = make("PlayerGui")
stubs["src/client/Training/Faces"] = {}
stubs["src/client/Context"] = { playerGui = playerGui }
stubs["src/client/LevelUp"] = { live = function() end, seen = function() end, shine = function() end }
stubs["src/client/State"] = { current = { levels = { strength = { level = 12, limit = 50, xp = 340, needed = 900 } }, rebirth = { ready = false } }, Changed = signal() }
stubs["src/shared/Training/BullModels"] = { LOOKS = setmetatable({}, { __index = function()
	return { steam = Color3.new(1, 1, 1) }
end }) }
local rig = setmetatable({ pad = CFrame.new(), solid = {}, model = make("Model") }, { __index = function()
	return function() end
end }) :: any
function rig.mount()
	return { release = function() end, hatOff = function() end }
end
function rig.saddle()
	return CFrame.new(0, 5, 0)
end
stubs["src/client/Training/BullLook"] = { rig = function()
	return rig
end, setMine = function() end }
stubs["src/client/Training/BullRig"] = { WHIP_CLIPS = {}, newShow = function()
	return {}
end }
stubs["src/client/Training/Session"] = {}
local cards = {}
stubs["src/client/UI/TutorialCard"] = { tip = function(words)
	table.insert(cards, words.text)
	return { ready = function() end, close = function() end }
end }

-- The server: the same rides, stepped from what was sent.
local BullRide = load("src/shared/Training/BullRide")
local Config = load("src/shared/Training/Config")
local seeds = { 11, 22, 33, 44, 55, 66 }
local given = 1
local server = { sim = nil :: any, done = {} :: { any } }
local tier = 1
local pauses = {}
stubs["src/client/Net"] = { request = function(name, m)
	if name == "TrainPause" then
		table.insert(pauses, m.on)
		return { ok = true }
	end
	local sim = server.sim
	local i = 1
	while sim.tick < m.tick do
		local input = nil
		if m.inputs[i] == sim.tick + 1 then
			input = m.inputs[i + 1]
			i += 2
		end
		sim:step(input)
	end
	if name == "TrainResult" then
		table.insert(server.done, sim)
		server.sim = BullRide.carryOn(sim, seeds[given], tier)
		given += 1
		return { ok = true, gained = 0, total = 0, next = { token = given, seed = seeds[given] } }
	end
	return { ok = true, gained = 0 }
end }

local BullGame = load("src/client/Training/BullGame")
local Link = load("src/client/Training/Link")
local TrainingUI = load("src/client/Training/TrainingUI")
local LevelBar = load("src/client/Training/LevelBar")

---------------------------------------------------------------------------
-- A ride: `frame` is called every frame until it returns true
---------------------------------------------------------------------------
local DT = 1 / 60
type Ride = { link: any, hud: any, step: () -> boolean }
local function ride(auto: boolean): Ride
	given = 2
	server.sim, server.done = BullRide.new(seeds[1], tier), {}
	local link = Link.new("strength", { token = 1, seed = seeds[1], tier = tier, next = { token = 2, seed = seeds[2] } }, auto)
	local over = false
	local fn: any
	local root = make("Part")
	root.CFrame, root.Position = CFrame.new(), Vector3.zero
	local track = setmetatable({}, { __index = function()
		return function() end
	end })
	local cleaning = {}
	local session = {
		character = make("Model"), folder = make("Folder"), root = root, camera = camera, feet = 3,
		maid = { give = function(_, f)
			table.insert(cleaning, f)
		end },
		track = function()
			return track
		end,
		play = function() end, puff = function() end,
		run = function(_, f)
			fn = f
			return true
		end,
	}
	BullGame.run(session :: any, seeds[1], tier, 1, link)
	return {
		link = link,
		hud = playerGui:FindFirstChild("BullRide").children[1],
		step = function()
			clock += DT
			for i = #sleeping, 1, -1 do
				if sleeping[i] and sleeping[i].at <= clock then
					fakeTask.spawn(table.remove(sleeping, i).co)
				end
			end
			for i = #tweens, 1, -1 do
				local t = tweens[i]
				local k = math.clamp((clock - t.began) / t.time, 0, 1)
				t.object[t.key] = if type(t.to) == "number" then t.from + (t.to - t.from) * k else t.from:Lerp(t.to, k)
				if k >= 1 then
					table.remove(tweens, i)
				end
			end
			if not over then
				over = fn(DT) == true
				if over then
					for _, f in cleaning do
						f()
					end
				end
			end
			return over
		end,
	}
end

local KEYS = { "A", "D", "W", "S" }
local function press(button: number)
	bound[KEYS[button]](nil, Enum.UserInputState.Begin)
	bound[KEYS[button]](nil, Enum.UserInputState.End)
end

local function discs(hud): { any }
	local out = {}
	for _, c in hud:FindFirstChild("Loops").children do
		if string.sub(c.Name, 1, 4) == "Disc" and c.Visible then
			table.insert(out, c)
		end
	end
	return out
end

---------------------------------------------------------------------------
-- Pictures of the screen
---------------------------------------------------------------------------
local folder, wide, high = process.args[1], tonumber(process.args[2]), tonumber(process.args[3])
if folder then
	local function plain(v: any): any
		local t = typeof(v)
		if t == "UDim2" then
			return { v.X.Scale, v.X.Offset, v.Y.Scale, v.Y.Offset }
		elseif t == "Vector2" then
			return { v.X, v.Y }
		elseif t == "Color3" then
			return { math.round(v.R * 255), math.round(v.G * 255), math.round(v.B * 255) }
		elseif t == "UDim" then
			return { v.Scale, v.Offset }
		elseif t == "Font" then
			return { v.Family, v.Weight.Name }
		elseif t == "EnumItem" then
			return v.Name
		elseif t == "NumberSequence" or t == "ColorSequence" then
			local points = {}
			for _, k in v.Keypoints do
				table.insert(points, { k.Time, plain(k.Value) })
			end
			return points
		elseif t == "number" or t == "string" or t == "boolean" then
			return v
		end
		return nil
	end
	local function dump(o: any): any
		local out = { children = {} }
		for key, v in o.p do
			out[key] = plain(v)
		end
		for _, c in o.children do
			if c.Visible then
				table.insert(out.children, dump(c))
			end
		end
		return out
	end
	screen = Vector2.new(wide or 1280, high or 760)
	camera.ViewportSize = screen
	if process.args[4] == "touch" then
		lastInput = Enum.UserInputType.Touch
	end
	tier = tonumber(process.args[5]) or 1
	-- Pretend the pictures are uploaded: their ids are their file names.
	if process.args[6] ~= "plain" then
		for name, art in load("src/shared/Config/UIArt").Ride do
			art.id = name
		end
	end
	local r = ride(true)
	TrainingUI.overlay("strength", true, function() end, function() end)
	LevelBar.new("strength")
	fs.writeDir(folder)
	local count, judged = 0, 0
	for frame = 1, 60 * 16 do
		local sim = r.link.sim
		local buck = sim.bucks[sim.at]
		-- Rides well, but for the seventh buck.
		if buck and sim:left(buck) <= (if sim.at % 3 == 2 then -4 else 0) and sim.at ~= 7 and judged ~= sim.at then
			judged = sim.at
			press(buck.press)
		end
		r.step()
		if frame > 60 * 3 and frame % 2 == 0 then
			count += 1
			fs.writeFile(string.format("%s/%04d.json", folder, count), serde.encode("json", { tick = sim.pos, at = sim.at, bucks = sim.bucks, stepEnds = sim.stepEnds, screens = dump(playerGui).children }))
		end
	end
	print("wrote", count)
	process.exit(0)
end

---------------------------------------------------------------------------
-- 1 and 2
---------------------------------------------------------------------------
local OPPOSITE = { 2, 1, 4, 3 }
for _, t in { 1, 9, 18 } do
	tier = t
	local r = ride(false)
	local sim = r.link.sim
	local worst, wrongLoop, seenAtOnce, opposite = 0, 0, 0, true
	local judged = 0
	while not sim.done do
		local buck = sim.bucks[sim.at]
		if buck and sim:left(buck) <= 0 and judged ~= sim.at then
			-- Halfway through the tick of the buck: the disc is in its button.
			judged = sim.at
			opposite = opposite and buck.press == OPPOSITE[buck.way]
			local best: any = nil
			for _, c in discs(r.hud) do
				if best == nil or c.Position.Y.Offset > best.Position.Y.Offset then
					best = c
				end
			end
			local names = { "Left", "Right", "Up", "Down" }
			local open = r.hud:FindFirstChild("Loops"):FindFirstChild("Loop" .. names[buck.press])
			worst = math.max(worst, math.abs(best.Position.Y.Offset - open.Position.Y.Offset))
			if math.abs(best.Position.X.Offset - open.Position.X.Offset) > 6 then
				wrongLoop += 1
			end
			press(buck.press)
		end
		seenAtOnce = math.max(seenAtOnce, #discs(r.hud))
		r.step()
	end
	check(`tier {t}: every press is opposite to the buck`, opposite)
	check(`tier {t}: discs are in the loop as the buck lands`, worst < 16 and wrongLoop == 0, `{math.round(worst)} px off at most`)
	check(`tier {t}: pressing then holds on to the end, all perfect`, sim.won and sim.perfects == #sim.bucks, sim.perfects)
	check(`tier {t}: two or three discs in sight, or a whole combo`, seenAtOnce >= 2 and seenAtOnce <= 5, seenAtOnce)
	local ended = 0
	while not r.step() do
		ended += 1
	end
	check(`tier {t}: the ride's screen goes away`, playerGui:FindFirstChild("BullRide") == nil, ended)
end

tier = 1
do
	local function kindOf(before: number, button: (buck: any) -> number): string?
		local sim = BullRide.new(5, 1)
		local buck = sim.bucks[1]
		while sim:left(buck) > before + 1 do
			sim:step(nil)
		end
		sim:step(button(buck))
		return if sim.events[1] then sim.events[1].kind else nil
	end
	local right = function(b)
		return b.press
	end
	check("a press while the disc is far away does nothing", kindOf(16, right) == nil and kindOf(40, right) == nil)
	check("a press just before it counts is too soon", kindOf(8, right) == "early" and kindOf(15, right) == "early")
	check("a press at the edge of the button is good", kindOf(7, right) == "good" and kindOf(-7, right) == "good")
	check("a press on the dot is perfect", kindOf(0, right) == "perfect")
	check("the way of the buck itself is wrong", kindOf(0, function(b)
		return b.way
	end) == "wrong")
	-- The rating shows once, over the right loop, clear of the loop and of the ones beside it.
	do
		table.clear(playerGui.children)
		local r = ride(false)
		local sim = r.link.sim
		local plan = { perfect = 0, good = 5, early = -10, wrong = 0, missed = 99 }
		local texts = { perfect = "Perfect!", good = "Good!", early = "Early!", wrong = "Wrong!", missed = "Missed!" }
		local order = { "perfect", "good", "early", "wrong", "missed", "good", "perfect" }
		local names = { "Left", "Right", "Up", "Down" }
		local pressedAt = 0
		for i, how in order do
			local buck = sim.bucks[i]
			while buck.quality == nil do
				if sim:left(buck) <= 1 - plan[how] and pressedAt ~= i then
					pressedAt = i
					press(if how == "wrong" then buck.way else buck.press)
				end
				r.step()
			end
			local area = r.hud:FindFirstChild("Loops")
			local found = {}
			for _, c in area.children do
				if c.Name == "Rating" and c.Text == texts[how] then
					table.insert(found, c)
				end
			end
			local loop = area:FindFirstChild("Loop" .. names[buck.press])
			local label = found[#found]
			check(`rating {how} is right above its loop`, label ~= nil and label.Position.X.Offset == loop.Position.X.Offset and label.Position.Y.Offset + 17 <= loop.Position.Y.Offset - loop.Size.Y.Offset / 2 and label.ZIndex < 4)
		end
		playerGui:FindFirstChild("BullRide"):Destroy()
	end
	-- Hammering all the buttons, or one, has to end in the dirt.
	for _, every in { 1, 3, 5, 10 } do
		local fell = 0
		for seed = 1, 40 do
			local sim = BullRide.new(seed, 1)
			local n = 0
			while not sim.done do
				n += 1
				sim:step(if n % every == 0 then n // every % 4 + 1 else nil)
			end
			fell += if sim.won then 0 else 1
		end
		check(`hammering every {every} ticks doesn't ride it out`, fell >= 38, `{fell} of 40 fell`)
	end
	-- What a ride pays (docs/LEVELS.md, "Pace, by the minute"): being a little late costs little, mashing pays little.
	for _, tier in { 1, 14, 18 } do
		local function perMinute(press: (sim: any, n: number) -> number?): number
			local share, ticks = 0, 0
			for seed = 1, 60 do
				local sim = BullRide.new(seed, tier, true)
				local n = 0
				while not sim.done do
					n += 1
					sim:step(press(sim, n))
				end
				share += sim.share
				ticks += sim.tick
			end
			return share / ticks
		end
		local function late(by: number)
			return function(sim)
				local buck = sim.bucks[sim.at]
				return if buck and sim:left(buck) <= 1 - by then buck.press else nil
			end
		end
		local best = perMinute(late(0))
		local good = perMinute(late(BullRide.PERFECT + 1)) / best
		check(`bull {tier}: only Good presses pay over 0.9 of only Perfect ones, and less than them`, good > 0.9 and good < 1, good)
		check(`bull {tier}: sitting there pays nothing`, perMinute(function() return nil end) == 0)
		for _, every in { 1, 3, 5, 10, 16 } do
			local mashed = perMinute(function(_, n) return if n % every == 0 then n // every % 4 + 1 else nil end) / best
			check(`bull {tier}: hammering every {every} ticks pays under a third of a good ride`, mashed < 1 / 3, mashed)
		end
	end
end

---------------------------------------------------------------------------
-- 8: moves, and every bull its own
---------------------------------------------------------------------------
do
	local Styles = load("src/shared/Training/BullStyles")
	check("every bull has a temper", #Styles.LIST == #BullRide.TIERS)
	local known, says, twins = {}, {}, 0
	local shortest, warned, longest, slowest, worth, unknown, same = math.huge, math.huge, 0, 0, true, 0, 0
	local tooLong, never = {}, {}
	for t, style in Styles.LIST do
		local key = table.concat(style.moves, " ") .. table.concat(style.plan) .. style.rhythm
		twins += if known[key] or says[style.says] then 1 else 0
		known[key], says[style.says] = true, true
		local most = 0
		for _, limit in Styles.LONGEST do
			if t <= limit.tier then
				most = limit.bucks
				break
			end
		end
		for _, id in style.moves do
			unknown += if Styles.MOVES[id] then 0 else 1
			if #Styles.MOVES[id].ways > most then
				table.insert(tooLong, t .. " " .. id)
			end
		end
		local base, ticks = BullRide.TIERS[t], 0
		local done = {}
		for seed = 1, 60 do
			local sim, again = BullRide.new(seed, t), BullRide.new(seed, t)
			local sums = { 0, 0, 0, 0, 0 }
			for i, buck in sim.bucks do
				sums[buck.step] += buck.weight
				same += if again.bucks[i].tick == buck.tick and again.bucks[i].way == buck.way then 0 else 1
				if i > 1 then
					shortest = math.min(shortest, buck.tick - sim.bucks[i - 1].tick)
				end
			end
			for _, sum in sums do
				worth = worth and math.abs(sum - BullRide.BUCKS) < 1e-9
			end
			for _, move in sim.moves do
				done[move.id] = true
				warned = math.min(warned, sim.bucks[move.first].tick - move.warn)
			end
			ticks += sim.stepEnds[5] / 60
		end
		for _, id in style.moves do
			if not done[id] then
				table.insert(never, t .. " " .. id)
			end
		end
		local before = BullRide.START + 20 * base.gap + 5 * (base.good + 5) + 4 * BullRide.REST
		longest, slowest = math.max(longest, ticks / before), math.min(if slowest == 0 then 9 else slowest, ticks / before)
	end
	check("no two bulls are the same", twins == 0 and unknown == 0)
	check("long combos wait for later bulls", #tooLong == 0, table.concat(tooLong, ", "))
	check("each does all of its moves", #never == 0, table.concat(never, ", "))
	check("a seed always gives the same ride", same == 0)
	check("every step is worth four bucks", worth)
	check("at full speed two presses are over a quarter of a second apart", shortest / 1.5 / 30 > 0.25, shortest / 45)
	check("a move is announced over 0.7 seconds before, at full speed", warned / 45 > 0.7, warned / 45)
	-- Each move's own clips: a buck lands at each Hit, on the beat that BullRig starts and speeds them up by.
	local clips = load("src/shared/Clips/Bull").clips
	local source = fs.readFile("src/client/Training/BullRig.luau")
	local lead, beat = string.match(source, "MOVE_LEAD, MOVE_BEAT = ([%d.]+), ([%d.]+)")
	local wrong = {}
	for id, move in Styles.MOVES do
		for _, mirrored in if move.mirror then { "", "_M" } else { "" } do
			for whose, late in { Bull = 0, Ride = 0.05 } do -- the rider is a moment behind the bull
				local name = whose .. "_Move_" .. string.upper(string.sub(id, 1, 1)) .. string.sub(id, 2) .. mirrored
				local hits = {}
				for _, key in if clips[name] then clips[name].keys else {} do
					if table.find(key.markers, "Hit") then
						table.insert(hits, key.t - late)
					end
				end
				local fine = #hits == #move.beats
				for i, at in hits do
					fine = fine and math.abs(at - tonumber(lead) - move.beats[i] * tonumber(beat)) < 0.002
				end
				if not fine then
					table.insert(wrong, name)
				end
			end
		end
	end
	check("every move has clips that land on its beats", #wrong == 0, table.concat(wrong, ", "))
	check("a ride takes about as long as twenty single bucks", longest < 1.2 and slowest > 0.9, `{slowest} to {longest}`)
end

---------------------------------------------------------------------------
-- 7: a streak speeds the bull up and pays more
---------------------------------------------------------------------------
for _, t in { 1, 18, 36 } do
	-- skip: the buck to miss, if any
	local function play(sim: any, skip: number?): any
		local seen = { bonus = {}, slowest = math.huge, fastest = 0, last = 0, hit = 0 }
		while not sim.done do
			local buck, at = sim.bucks[sim.at], sim.at
			sim:step(if buck and sim:left(buck) <= 1 and at ~= skip then buck.press else nil)
			if sim.at > at then
				table.insert(seen.bonus, sim:bonus())
			end
			seen.fastest = math.max(seen.fastest, sim.pace)
		end
		return seen
	end
	local first = BullRide.new(7, t)
	local seen = play(first)
	local up = true
	for i, bonus in seen.bonus do
		up = up and math.abs(bonus - math.min(0.5, i * 0.05)) < 1e-9
	end
	check(`tier {t}: each buck in a row adds 5% speed, up to 50%`, up and #seen.bonus == #first.bucks and seen.fastest == 1.5, seen.fastest)
	check(`tier {t}: a flawless first ride pays extra, and keeps three stars`, first.share > 1.2 and first.share < 1.5 and math.abs(first:result().share - 1) < 1e-9, first.share)
	local second = BullRide.carryOn(first, 8, t)
	play(second)
	check(`tier {t}: on Auto the next one pays 50% extra, and never more`, math.abs(second.share - 1.5) < 1e-9 and second.perfects == #second.bucks, second.share)
	check(`tier {t}: and takes two thirds of the time`, second.tick < first.stepEnds[5] * 0.72, second.tick)
	local slip = BullRide.carryOn(first, 8, t)
	local after = play(slip, 6)
	check(`tier {t}: a mistake takes it all back`, after.bonus[5] == 0.5 and after.bonus[6] == 0 and math.abs(after.bonus[7] - 0.05) < 1e-9 and slip.won and slip.share < 1.4, slip.share)
	-- At full speed a press may be as far off as ever, and never counts for the buck before.
	local worst = math.huge
	for seed = 1, 40 do
		local sim = BullRide.new(seed, t)
		sim.pace = 1.5
		for i, buck in sim.bucks do
			sim.at = i
			local before = sim:room(buck)
			-- In a combo the time between two is shared, but there are always 4 ticks each way.
			worst = math.min(worst, if buck.move and sim.moves[buck.move].first ~= i then before - 3 else sim:lead(buck) - sim.tier.good)
		end
	end
	check(`tier {t}: at full speed there is room between two bucks`, worst >= 1, worst)
end
tier = 1
do
	table.clear(playerGui.children)
	local r = ride(false)
	local sim = r.link.sim
	local top = nil
	local ok, hidden = true, true
	while sim.at <= 14 do
		local buck, at = sim.bucks[sim.at], sim.at
		if sim:left(buck) <= 0 and at ~= 13 then
			press(buck.press)
		end
		r.step()
		if not top then
			for _, c in r.hud.children do
				if c:FindFirstChild("Streak") then
					top = c
				end
			end
		end
		if sim.at > at then
			local row, extra = top:FindFirstChild("Streak"), top:FindFirstChild("ExtraXp")
			local count, words, fire = row:FindFirstChild("Count").Text, row:FindFirstChild("Caption").Text, row:FindFirstChild("Flame").Visible
			if at == 13 then
				hidden = count == "0" and words == "IN A ROW" and not fire and not extra.Visible
			elseif at < 13 then
				ok = ok and count == tostring(at) and fire == (at >= 3) and words == (if at >= 3 then "HOT STREAK" else "IN A ROW") and extra.Visible and extra.Text == `+{math.min(50, at * 5)}% XP`
			end
		end
	end
	check("the number counts every buck in a row, and the hot streak shows from the third", ok)
	check("a mistake puts it back to 0", hidden)
	playerGui:FindFirstChild("BullRide"):Destroy()
end

---------------------------------------------------------------------------
-- 3 and 5: two rides on Auto, the second one falling off, which ends it
---------------------------------------------------------------------------
do
	local r = ride(true)
	local sim = r.link.sim
	local rides, judged = 1, 0
	local early, jump, gained = 0, 0, {}
	local before: { [any]: number } = {}
	while rides <= 2 and not sim.done or sim.won do
		local buck = sim.bucks[sim.at]
		if rides ~= 2 and buck and sim:left(buck) <= 0 and judged ~= sim.at then
			judged = sim.at
			press(buck.press)
		end
		if not buck then
			early = math.max(early, #discs(r.hud))
		end
		r.step()
		local swapped = r.link.sim ~= sim
		local now = {}
		for _, c in discs(r.hud) do
			now[c.Name .. math.round(c.Position.X.Offset / 8)] = c.Position.Y.Offset
		end
		if swapped then
			gained[rides] = sim
			if rides == 1 then
				-- Every disc that was there is still there, only a bit further down.
				local kept = 0
				for name, y in before do
					for name2, y2 in now do
						if string.match(name, "^%a+") == string.match(name2, "^%a+") and y2 >= y and y2 - y < 12 then
							kept += 1
							break
						end
					end
				end
				for _ in before do
					jump += 1
				end
				jump -= kept
			end
			sim, judged = r.link.sim, 0
			rides += 1
		end
		before = now
	end
	check("Auto: the next ride's discs are on their way before it starts", early >= 1, early)
	check("Auto: and don't jump as it does", jump == 0)
	gained[2] = sim
	for _ = 1, 300 do
		r.step()
	end
	check("Auto: a fall ends it", gained[1].won and rides == 2 and not sim.won and r.link.sim == sim)
	check("Auto: and asking for the next ride gets nowhere", not r.link.again())
	local same = #server.done == 1
	for i, s in server.done do
		same = same and s.done and s.won == gained[i].won and s.share == gained[i].share and s.held == gained[i].held
	end
	check("the server gets the first ride as it was", same)
end

---------------------------------------------------------------------------
-- 6: the tutorial
---------------------------------------------------------------------------
for _, t in { 1, 9, 18 } do
	tier = t
	table.clear(cards)
	table.clear(pauses)
	table.clear(playerGui.children)
	local Tips = load("src/client/Tutorial/Tips")
	Tips.begin("bull")
	local r = ride(false)
	local sim = r.link.sim
	local judged, still, frames, moved, open = 0, 0, 0, false, nil
	local function picture(): string
		local out = { sim.tick }
		for _, n in { camera.CFrame:GetComponents() } do
			table.insert(out, math.round(n * 1e4))
		end
		for _, c in discs(r.hud) do
			table.insert(out, tostring(c.Position))
		end
		return table.concat(out, " ")
	end
	while not sim.done and frames < 60 * 200 do
		frames += 1
		if Tips.isOpen() then
			still += 1
			if open and open ~= picture() then
				moved = true
			end
			open = picture()
			if still % 200 == 0 then
				services.UserInputService.InputBegan:Fire({ UserInputType = Enum.UserInputType.Keyboard, KeyCode = Enum.KeyCode.Space })
			end
			press(1) -- mashing meanwhile
		else
			open = nil
		end
		local buck = sim.bucks[sim.at]
		-- Misses the third.
		if buck and sim:left(buck) <= 0 and judged ~= sim.at and pauses[#pauses] ~= true then
			judged = sim.at
			if sim.at ~= 3 then
				press(buck.press)
			end
		end
		r.step()
	end
	local names = { "A", "D", "W", "S" }
	local wanted = { "Stay on the bull!", `Press {names[sim.bucks[1].press]} when the disc is in its loop`, "A miss costs you grip" }
	check(`tier {t} in the tutorial: its three tips`, table.concat(cards, "/") == table.concat(wanted, "/"), table.concat(cards, " / "))
	check(`tier {t} in the tutorial: nothing moves meanwhile`, not moved and still >= 590, `{still} frames`)
	check(`tier {t} in the tutorial: the server hears of each pause and its end`, #pauses == 6 and pauses[5] == true and pauses[6] == false, #pauses)
	check(`tier {t} in the tutorial: every other press is perfect`, sim.won and sim.perfects == #sim.bucks - 1, sim.perfects)
	Tips.begin("done")
	playerGui:FindFirstChild("BullRide"):Destroy()
end
tier = 1

---------------------------------------------------------------------------
-- 4: what is where, in the pixels of the root
---------------------------------------------------------------------------
for _, size in { Vector2.new(1920, 1080), Vector2.new(1280, 720), Vector2.new(844, 390), Vector2.new(667, 375), Vector2.new(1024, 768), Vector2.new(390, 844) } do
	screen = size
	camera.ViewportSize = size
	camera:GetPropertyChangedSignal("ViewportSize"):Fire()
	table.clear(playerGui.children)
	local r = ride(false)
	TrainingUI.overlay("strength", false, function() end, function() end)
	LevelBar.new("strength")
	local scale = load("src/client/UI/Components").currentScale
	local w, h = size.X / scale, size.Y / scale
	local function box(o)
		local k = 1
		for _, c in o.children do
			if c.ClassName == "UIScale" then
				k = c.Scale
			end
		end
		local ow, oh = o.Size.X.Offset * k, o.Size.Y.Offset * k
		local x, y = o.Position.X.Scale * w + o.Position.X.Offset - o.AnchorPoint.X * ow, o.Position.Y.Scale * h + o.Position.Y.Offset - o.AnchorPoint.Y * oh
		return { x, y, x + ow, y + oh, name = o.Name }
	end
	local boxes = { box(r.hud:FindFirstChild("Loops")), box(playerGui:FindFirstChild("TrainingLevel").children[1]:FindFirstChild("LevelBar")), box(playerGui:FindFirstChild("TrainingLevel").children[1]:FindFirstChild("LevelUp")) }
	for _, o in playerGui:FindFirstChild("TrainingOverlay").children[1].children do
		if o.Name == "Button" then
			table.insert(boxes, box(o))
		end
	end
	local ok, why = #boxes == 5, ""
	for i, a in boxes do
		if a[1] < 0 or a[2] < 0 or a[3] > w or a[4] > h then
			ok, why = false, a.name .. " is off the screen"
		end
		for j = i + 1, #boxes do
			local b = boxes[j]
			if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4] then
				ok, why = false, a.name .. " and " .. b.name
			end
		end
	end
	check(`{size.X} x {size.Y}: nothing covers anything`, ok, if why ~= "" then why else nil)
end

print(if failed == 0 then "All good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
