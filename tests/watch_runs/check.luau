-- What others see of a race and a ride, on the real RaceWatch, RaceFollow and WatchArrows.
--   lune run tests/watch_runs/check.luau
-- 1. A place on the oval and how far along it is are each other's opposite.
-- 2. From the character's place alone, as it reaches another screen (20 times a second, late, and
--    smoothed), a watcher sees what was hit. No arrows show over a racer.
-- 3. What they pass stays up for a while, also over the line on Auto and after the finish.
-- 4. The obstacles of a few racers show, and nothing is left behind afterwards.
-- 5. Over a bull, each arrow falls into the loop of its button as the buck lands, bursts where it
--    was when they pressed, and it says how it went, also when word of that is early or late.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local Vector3 = roblox.Vector3
-- Lune's own lookAt faces the wrong way when it isn't along an axis.
local CFrame = setmetatable({
	lookAt = function(from, to)
		local back = (from - to).Unit
		local right = Vector3.yAxis:Cross(back).Unit
		return roblox.CFrame.fromMatrix(from, right, back:Cross(right), back)
	end,
}, { __index = roblox.CFrame }) :: any

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- The stand-in for Roblox -----------------------------------------------------
local clock = 1000
local alive: { [any]: boolean } = {} -- everything made and not destroyed
local function make(class: string)
	local t = { ClassName = class, Name = class, attributes = {} } :: any
	alive[t] = true
	function t:IsA(c)
		return c == class or (c == "BasePart" and class == "Part")
	end
	function t:GetAttribute(name)
		return self.attributes[name]
	end
	function t:WaitForChild(name)
		return self[name]
	end
	function t:FindFirstChild(name)
		return self[name]
	end
	function t:PivotTo(cf)
		self.Pivot = cf
	end
	function t:AddTag() end
	function t:IsDescendantOf(other)
		local up = self.Parent
		while up and up ~= other do
			up = up.Parent
		end
		return up == other
	end
	function t:GetDescendants()
		return self.parts or {}
	end
	function t:Destroy()
		alive[self] = nil
	end
	return t
end
local function count(class: string, name: string?): number
	local n = 0
	for t in alive do
		if t.ClassName == class and (not name or t.Name == name) then
			n += 1
		end
	end
	return n
end

local me = make("Player")
me.PlayerGui = make("PlayerGui")
local everyone = { me }
local frame: (number) -> ()
local fakeWorkspace = make("Workspace")
fakeWorkspace.CurrentCamera = make("Camera")
fakeWorkspace.Terrain = make("Terrain")
function fakeWorkspace:GetServerTimeNow()
	return clock
end
local services: { [string]: any } = {
	Workspace = fakeWorkspace,
	Players = { LocalPlayer = me, PlayerRemoving = { Connect = function() end }, GetPlayers = function()
		return everyone
	end },
	RunService = { PreRender = { Connect = function(_, f)
		frame = f
	end } },
	UserInputService = { TouchEnabled = false },
}
local stubs: { [string]: any } = {
	["src/shared/AnimalNav"] = { ground = function()
		return 2
	end },
	["src/shared/Animals"] = { TAG = "a", speed = function()
		return 20
	end },
	["src/shared/Training/RaceThemes"] = setmetatable({}, { __index = function()
		return { size = 1 }
	end }),
	["src/shared/Training/Models"] = { race = function(_, piece, at)
		local model = make("Model")
		model.Name, model.Pivot = piece, at
		local part = make("Part")
		part.LocalTransparencyModifier = 0
		model.parts = { part }
		return model
	end },
	-- tests/race_surprises checks how they look
	["src/client/Training/RaceSurprises"] = { herd = function()
		local model = make("Model")
		model.Name = "Herd"
		return { model = model, place = function() end }
	end, tornado = function()
		local model = make("Model")
		model.Name = "Tornado"
		return { model = model, place = function() end }
	end },
	["src/client/AnimalAnimator"] = { setOverride = function() end },
	["src/client/Training/RaceLook"] = { buildBird = function()
		return make("Model")
	end },
	["src/client/UI/Art"] = { icon = function(parent, picture, props)
		local label = make("ImageLabel")
		label.picture, label.Parent = picture, parent
		for key, value in props do
			label[key] = value
		end
		return label
	end },
	["src/client/UI/Components"] = { frame = function(props)
		local frame = make("Frame")
		for key, value in props do
			frame[key] = value
		end
		return frame
	end, label = function(props)
		local label = make("TextLabel")
		for key, value in props do
			label[key] = value
		end
		return label
	end },
	["src/client/UI/Theme"] = { Colors = {}, Fonts = {}, corner = function() end, tween = function() end, textStroke = function() end },
}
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
				task = { delay = function() end },
				os = { clock = function()
					return clock
				end },
				warn = function(...)
					check("no warnings", false, table.concat({ ... }, " "))
				end,
				Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = CFrame, Color3 = roblox.Color3, Enum = roblox.Enum, UDim2 = roblox.UDim2, UDim = roblox.UDim, Rect = roblox.Rect,
				Instance = { new = make }, ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint,
				NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint, NumberRange = roblox.NumberRange,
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

local Layout = load("src/shared/Config/TrainingLayout")
local RoosterRace = load("src/shared/Training/RoosterRace")
local BullRide = load("src/shared/Training/BullRide")
local UIArt = load("src/shared/Config/UIArt")
local WatchArrows = load("src/client/Training/WatchArrows")
load("src/client/Training/RaceWatch").start()

-- 1 ---------------------------------------------------------------------------
do
	local worst = 0
	for s = 0, Layout.TRACK_LENGTH - 0.5, 0.5 do
		for _, offset in { -4, 0, 6 } do
			local at = Layout.trackAt(s, offset).Position
			local off = math.abs(Layout.trackDistance(at.X, at.Z) - s)
			worst = math.max(worst, math.min(off, Layout.TRACK_LENGTH - off), math.abs(Layout.trackOffset(at.X, at.Z) - offset))
		end
	end
	check("a place on the oval says how far along it is", worst < 0.01, worst)
end

-- A racer ---------------------------------------------------------------------
local Config = load("src/shared/Training/Config")
local FEET, COUNTDOWN = 3, Config.COUNTDOWN
local LATE = 0.12 -- seconds until others get to see where they are
-- Goes for a free lane or jumps, and makes a mistake now and then.
local function newRacer(tier: number, careless: number, seed: number)
	local dice = { x = seed * 7919 % 2147483647 + 1 }
	local function chance(): number
		dice.x = dice.x * 48271 % 2147483647
		return dice.x / 2147483647
	end
	local racer = make("Player")
	local character, root = make("Model"), make("Part")
	racer.Character, character.HumanoidRootPart = character, root
	local sim = RoosterRace.new(seed, tier)
	local self = { player = racer, root = root, sim = sim, hits = 0, corn = 0, races = 1, decided = {}, trail = {}, wait = 0 }
	local function tell(token: number, rolling: boolean, began: number)
		racer.attributes = { Race = token, RaceTier = tier, RaceSeed = self.sim.seed, RaceNext = self.sim.seed + 1, RaceRolling = rolling, RaceBegan = began }
	end
	tell(1, false, clock + COUNTDOWN)
	self.began = clock + COUNTDOWN
	local function decide(): number?
		local now = self.sim
		if self.wait > 0 then
			self.wait -= 1
			return nil
		end
		local o = now.obstacles[now.nextObstacle]
		if not o or now.jump > 0 or math.abs(now.lane - now.lanePos) > 0.01 then
			return nil
		end
		local away = (o.s - now.s) / now.v
		local row = {}
		for i = o.index, #now.obstacles do
			if now.obstacles[i].s ~= o.s then
				break
			end
			row[now.obstacles[i].lane] = now.obstacles[i].kind
		end
		local kind = row[now.lane]
		if self.decided[o] == nil then
			self.decided[o] = chance() < careless -- lets this one hit them
		end
		if self.decided[o] or not kind or kind == "corn" or kind == "roller" or kind == "bull" or kind == "tornado" then
			return nil
		elseif kind == "bale" or kind == "hole" then
			if away < 0.8 then
				self.wait = 4
				local free = if now.lane == 1 then 2 elseif now.lane == 3 then 2 else (if row[1] ~= "bale" then 1 else 3)
				return if free > now.lane then RoosterRace.LEFT else RoosterRace.RIGHT
			end
		elseif away < 0.25 then
			return RoosterRace.JUMP
		end
		return nil
	end
	function self.step(auto: boolean)
		if clock < self.began or self.sim.done then
			return
		end
		while self.sim.tick * Config.TICK < clock - self.began and not self.sim.done do
			local press = decide()
			self.sim:step(press)
			for _, event in self.sim.events do
				if event.kind == "corn" then
					self.corn += 1
				elseif event.obstacle and event.kind ~= "clear" and event.kind ~= "perfect" and event.kind ~= "close" and event.kind ~= "crack" and event.kind ~= "hole" and event.kind ~= "out" then
					self.hits += 1
				end
			end
		end
		if self.sim.done and auto then
			self.races += 1
			self.began += self.sim.tick * Config.TICK
			self.sim = RoosterRace.carryOn(self.sim, self.sim.seed + 1, tier)
			tell(self.races, true, self.began)
		end
	end
	-- Where they are, sent 20 times a second and smoothed over LATE on the watcher's screen.
	function self.place()
		local now = self.sim
		if #self.trail == 0 or clock - self.trail[#self.trail].at >= 0.05 then
			local t = if now.jump > 0 then now.jump / RoosterRace.JUMP_TICKS else 0
			local at = Layout.trackAt(now.s, Layout.laneOffset(now.lanePos)).Position
			table.insert(self.trail, { at = clock, p = Vector3.new(at.X, 2 + FEET + 4 * 4.6 * t * (1 - t), at.Z) })
		end
		local shown = clock - LATE
		while #self.trail > 2 and self.trail[2].at <= shown do
			table.remove(self.trail, 1)
		end
		local a, b = self.trail[1], self.trail[2] or self.trail[1]
		local along = if b.at > a.at then math.clamp((shown - a.at) / (b.at - a.at), 0, 1) else 1
		root.Position = a.p + (b.p - a.p) * along
	end
	return self
end


-- Counts what falls over and what is taken, by looking at the models.
local function things(): number
	return count("Model", "Hurdle") + count("Model", "Bale") + count("Model", "Mud") + count("Model", "Boost") + count("Model", "Roller") + count("Model", "Herd") + count("Model", "Tornado")
end
-- Also how soon after they are passed the first of them goes: `soonest`, in seconds.
local passed: { [any]: number } = {}
local soonest = math.huge
local known: { [any]: boolean } = {}
local lastClear: { [any]: number } = {} -- how clear each obstacle was the frame before
local popped = 0 -- obstacles that came or went at once
local nearest = math.huge -- how close to a racer something appeared, once they had set off
local function watch(racers: { any }, seconds: number, auto: boolean, from: number?): (number, number)
	local most, tumbled = 0, 0
	local down: { [any]: boolean } = {}
	for t in lastClear do
		if not alive[t] then
			lastClear[t] = nil -- between two times of watching
		end
	end
	local began = clock
	while clock - began < seconds do
		clock += 1 / 60
		for _, racer in racers do
			racer.step(auto)
			racer.place()
		end
		if not from or clock - began >= from then
			frame(1 / 60)
		end
		for t, at in passed do
			if not alive[t] then
				soonest = math.min(soonest, clock - at)
				passed[t] = nil
			end
		end
		if #racers == 1 then
			local racer = racers[1]
			local running = clock - racer.began > 1 or racer.races > 1
			local here = Layout.trackDistance(racer.root.Position.X, racer.root.Position.Z)
			for t in alive do
				if (t.Name == "Hurdle" or t.Name == "Bale" or t.Name == "Mud") and t.Pivot and not known[t] then
					known[t] = true
					if running and not from then
						nearest = math.min(nearest, (Layout.trackDistance(t.Pivot.Position.X, t.Pivot.Position.Z) - here) % Layout.TRACK_LENGTH)
					end
				end
			end
			local at = racers[1].root.Position
			for t in alive do
				if (t.Name == "Hurdle" or t.Name == "Bale" or t.Name == "Mud") and not passed[t] and t.Pivot and (t.Pivot.Position - at).Magnitude < 4 then
					passed[t] = clock
				end
			end
		end
		for t, was in lastClear do
			if not alive[t] then
				if was < 0.85 then -- what was taken fades quickly
					popped += 1
				end
				lastClear[t] = nil
			end
		end
		for t in alive do
			if t.parts then
				local is = t.parts[1].LocalTransparencyModifier
				if math.abs(is - (lastClear[t] or 1)) > 0.09 then
					popped += 1
				end
				lastClear[t] = is
			end
		end
		local up = 0
		for t in alive do
			if t.ClassName == "Model" and t.Pivot and t.Name ~= "Model" and t.Name ~= "WatchedRooster" then
				up += 1
				if not down[t] and t.Pivot.UpVector.Y < 0.9 and t.Name ~= "Roller" then
					down[t] = true
					tumbled += 1
				end
			end
		end
		most = math.max(most, up)
	end
	return most, tumbled
end
-- 2, 3 and 4 --------------------------------------------------------------------
fakeWorkspace.CurrentCamera.CFrame = CFrame.new(Layout.TRACK_CFRAME.Position + Vector3.new(0, 20, 0))
for _, tier in { 1, 9, 18 } do
	for _, careless in { 0, 0.3 } do
		local racer = newRacer(tier, careless, 40 + tier)
		everyone = { me, racer.player }
		local most, tumbled = watch({ racer }, COUNTDOWN + 60, true)
		local name = `course {tier}, {if careless > 0 then "careless" else "careful"}: `
		check(name .. "races on Auto", racer.races >= 2, racer.races)
		check(name .. "no arrows over them", count("BillboardGui") == 0)
		check(name .. "obstacles show, but not many", most >= 12 and most <= 40, most)
		if careless > 0 then
			check(name .. "what they run into falls over", racer.hits > 3 and tumbled > 0 and tumbled <= racer.hits + 1, `{tumbled}, and they hit {racer.hits} things, puddles too`)
		end
		everyone = { me }
		-- (RaceWatch forgets who left when PlayerRemoving fires, and who stopped at their next frame.)
		everyone = { me, racer.player }
		racer.player.attributes = {}
		frame(1 / 60)
		local left = things()
		clock += 2.9
		frame(1 / 60)
		check(name .. "what is up stays for three seconds after they stop", left > 0 and things() > 0, `{left}, then {things()}`)
		clock += 0.2
		frame(1 / 60)
		check(name .. "and then fades", things() > 0)
		for _ = 1, 62 do
			clock += 1 / 60
			frame(1 / 60)
		end
		check(name .. "nothing is left behind", things() == 0)
	end
end
do
	local racer = newRacer(5, 0, 77)
	everyone = { me, racer.player }
	check("obstacles are up long before a racer gets there, also over the line", nearest > 150 and nearest < math.huge, nearest)
	-- Somebody comes halfway.
	watch({ racer }, COUNTDOWN + 12, true, 1000)
	watch({ racer }, 0.1, true)
	check("somebody who comes halfway sees the obstacles", things() > 3, things())
	watch({ racer }, 10, true)
	local many = { racer }
	everyone = { me, racer.player }
	for i = 1, 6 do
		local other = newRacer(3, 0.1, 100 + i)
		table.insert(many, other)
		table.insert(everyone, other.player)
	end
	local most = watch(many, 20, true)
	check("with seven racers the obstacles stay few", most <= 96, most)
	check("what they pass stays up for two seconds or more", soonest >= 2 and soonest < math.huge, soonest)
	check("everything fades in and out", popped == 0, popped)
	racer.player.attributes.RaceHeat = 0.2
	frame(1 / 60)
	local burning = {}
	for t in alive do
		if t.ClassName == "ParticleEmitter" and t.Enabled then
			table.insert(burning, t)
		end
	end
	check("a hot streak shows as flames at both heels", #burning == 2, #burning)
	racer.player.attributes.RaceHeat = nil
	frame(1 / 60)
	check("and they go out with it", #burning == 2 and not burning[1].Enabled and not burning[2].Enabled)
	me.attributes.Race = 5
	frame(1 / 60)
	check("no flames are left behind either", count("Attachment", "StreakFlame") == 0)
	check("none of it while you race yourself", things() == 0 and count("Model", "WatchedRooster") == 0)
	me.attributes = {}
end

-- 5 -----------------------------------------------------------------------------
do
	local PLACES = { [BullRide.LEFT] = 0.125, [BullRide.DOWN] = 0.375, [BullRide.UP] = 0.625, [BullRide.RIGHT] = 0.875 }
	local DISCS = { UIArt.Ride.DiscLeft, UIArt.Ride.DiscRight, UIArt.Ride.DiscUp, UIArt.Ride.DiscDown }
	local LOOPS = { UIArt.Ride.LoopLeft, UIArt.Ride.LoopRight, UIArt.Ride.LoopUp, UIArt.Ride.LoopDown }
	local function pictures(name: string): { any }
		local out = {}
		for t in alive do
			if t.ClassName == "ImageLabel" and t.Name == name then
				table.insert(out, t)
			end
		end
		return out
	end
	local function near(a: number, b: number): boolean
		return math.abs(a - b) < 1e-6
	end
	-- How late the server's word is on the watcher's screen, in ticks: behind what is shown, or ahead of it.
	for _, delay in { -4, 0, 5 } do
		local sim, seen = BullRide.new(12, 4), BullRide.new(12, 4)
		local ride = WatchArrows.ride(CFrame.new(5, 2, 5))
		local loops = {}
		for _, loop in pictures("Loop") do
			for button, art in LOOPS do
				if loop.picture == art then
					loops[button] = loop
				end
			end
		end
		local aligned, landed, most, misplaced, late = 0, 0, 0, 0, 0
		local marks, sent = {}, {} :: { { at: number, text: string } }
		local said: { [any]: boolean } = {}
		local words = {}
		local row, jumped, steps = "", 0, 0
		local expected = {}
		local text = ""
		local last = {} -- where each disc was the frame before
		for frameNo = 1, 1200 do
			-- The rider: some presses are off, one in six is wrong or left out.
			local buck = sim.bucks[sim.at]
			local input = nil
			if buck and not sim.done then
				local n = sim.at
				local off = ({ 0, 3, -4, 5, -11, 99 })[n % 6 + 1]
				if n % 6 ~= 5 and -sim:left(buck) + 1 >= off then
					input = if n % 12 == 6 then buck.press % 4 + 1 else buck.press
				end
			end
			sim:step(input)
			for _, event in sim.events do
				if event.buck then
					table.insert(marks, string.sub(event.kind, 1, 1) .. math.round(sim.pos - event.buck.tick))
					table.insert(expected, event.kind)
					local from = math.max(1, #marks - 4)
					table.insert(sent, { at = frameNo + delay, text = (sim.at - 1) .. ":" .. table.concat(marks, ",", from) })
				end
			end
			while sent[1] and sent[1].at <= frameNo do
				text = (table.remove(sent, 1) :: any).text
			end
			ride.show(seen, sim.pos, text, 0)
			local discs = pictures("Disc")
			local falling = 0
			for _, d in discs do
				for button, art in DISCS do
					if d.picture == art and not near(d.Position.X.Scale, loops[button].Position.X.Scale) then
						misplaced += 1
					end
				end
				if last[d] ~= d.Position.Y.Scale then
					falling += 1
				end
				last[d] = d.Position.Y.Scale
			end
			most = math.max(most, falling)
			local dots = {}
			for t in alive do
				if t.Name == "Mark" then
					table.insert(dots, t)
				end
			end
			table.sort(dots, function(a, b)
				return a.Position.X.Scale < b.Position.X.Scale
			end)
			local now = ""
			for _, dot in dots do
				now ..= if dot.Text == "" then "." elseif dot.Text == "X" then "x" else "o"
			end
			if now ~= row then
				local filled = string.gsub(row, "%.", "")
				if string.sub(now, 1, #filled) == filled and #now == #row and #filled < #row then
					-- one more, and the others are where they were
				elseif row == "" and string.gsub(now, "%.", "") == "" then
					-- the places of the first step
				elseif #filled == #row and string.match(now, "^[ox]%.*$") and #now == seen.stepLast[steps + 2] - seen.stepLast[steps + 1] then
					steps += 1
				else
					jumped += 1
				end
				row = now
			end
			for t in alive do
				if t.Name == "Rating" and not said[t] then
					said[t] = true
					table.insert(words, string.lower(string.sub(t.Text, 1, 1)))
				end
			end
			if sim.done then
				break
			end
		end
		ride.destroy()
		for _, d in pictures("Disc") do
			d:Destroy()
		end
		for _, d in pictures("Loop") do
			d:Destroy()
		end
		for t in alive do
			if t.ClassName == "TextLabel" then
				alive[t] = nil
			end
		end
		local right = 0
		for i, word in words do
			if word == string.sub(expected[i], 1, 1) then
				right += 1
			end
		end
		local name = `word {delay} ticks late: `
		check(name .. "every arrow falls in the column of its loop", misplaced == 0, misplaced)
		check(name .. "it says how each one went", right >= #expected - 1 and #expected >= 5 and #words <= #expected, `{right} of {#expected}`)
		check(name .. "stars and X's stay in their places, and start over with each step", jumped == 0 and steps >= 2, `{jumped} jumps, {steps} new steps`)
		check(name .. "two or three arrows at a time", most >= 2 and most <= 4, most)
	end
	-- An arrow fills its loop as the buck lands, and bursts where it was when they pressed.
	local sim = BullRide.new(12, 4)
	local ride = WatchArrows.ride(CFrame.new())
	local buck = sim.bucks[1]
	local function first()
		local lowest = nil :: any
		for _, d in pictures("Disc") do
			if d.picture == DISCS[buck.press] and near(d.Position.X.Scale, PLACES[buck.press]) and (not lowest or d.Position.Y.Scale > lowest.Position.Y.Scale) then
				lowest = d
			end
		end
		return lowest
	end
	local loopY = pictures("Loop")[1].Position.Y.Scale
	ride.show(sim, buck.tick - 5, "", 0)
	check("an arrow is above its loop before", first().Position.Y.Scale < loopY)
	ride.show(sim, buck.tick, "", 0)
	check("in it as the buck lands", near(first().Position.Y.Scale, loopY))
	ride.show(sim, buck.tick + 5, "", 0)
	local label = first()
	check("and below it after", label.Position.Y.Scale > loopY)
	ride.show(sim, buck.tick + 6, "1:p0", 1)
	check("a perfect press bursts in the middle of the loop, also when word of it is late", near(label.Position.Y.Scale, loopY))
	-- The hot streak: from three in a row on, not before its arrow is there, and gone with a mistake.
	local function streak(): string?
		for t in alive do
			if t.Name == "Count" then
				return if t.Parent.Visible then t.Text else nil
			end
		end
		return "missing"
	end
	ride.show(sim, sim.bucks[2].tick + 6, "2:p0,p0", 2)
	check("two in a row is no hot streak yet", streak() == nil, streak())
	ride.show(sim, sim.bucks[3].tick - 8, "3:p0,p0,p0", 3)
	check("the third doesn't count before its arrow is there", streak() == nil, streak())
	ride.show(sim, sim.bucks[3].tick + 6, "3:p0,p0,p0", 3)
	check("three in a row shows", streak() == "3 HOT STREAK", streak())
	ride.show(sim, sim.bucks[4].tick + 9, "4:p0,p0,p0,m8", 0)
	check("and a miss takes it away", streak() == nil, streak())
	local read = WatchArrows.read("7:p1,g-4,m8")
	check("the marks are of the right bucks", read[5].how == "p" and read[6].off == -4 and read[7].how == "m" and read[8] == nil and read[4] == nil)
	check("nonsense is nothing", next(WatchArrows.read("1101")) == nil and next(WatchArrows.read("")) == nil)
	ride.destroy()
end

print(if failed == 0 then "All good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
