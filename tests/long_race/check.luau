-- Runs the real race on the racer's long course against a small stand-in for Roblox.
--   lune run tests/long_race/check.luau
--   lune run tests/long_race/check.luau <tier> <s> <out.json>   where everything stands, for a preview
-- 1. The long course has no kinks, is as long as the race, and carries on past the finish.
-- 2. Nothing big stands on or near the track.
-- 3. A whole race and the next one on auto: the racer on the long course and their real
--    character on the oval stay level, nothing on screen jumps at the finish line, there is
--    always track underfoot and ahead, and no parts are made once it is under way.
-- 4. The slowest race still ends before the server gives up on it.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")
local Vector3, Color3 = roblox.Vector3, roblox.Color3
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

local Random = {
	new = function(seed: number)
		local state = seed % 2147483647 + 1
		local rng = {}
		function rng:NextNumber(a, b)
			state = state * 48271 % 2147483647
			local u = state / 2147483647
			return if a then a + (b - a) * u else u
		end
		function rng:NextInteger(a, b)
			return math.floor(self:NextNumber() * (b - a + 1)) + a
		end
		for _ = 1, 3 do
			rng:NextNumber()
		end
		return rng
	end,
}

-- Parts and models: a table that holds what is set on it.
local all = {}
local function thing(class: string)
	local t = { ClassName = class, Children = {}, Pivot = CFrame.new(), Scale = 1 }
	table.insert(all, t)
	function t:IsA(c)
		return c == class or (c == "BasePart" and class == "Part")
	end
	function t:GetChildren()
		return self.Children
	end
	function t:GetDescendants()
		return {}
	end
	function t:PivotTo(cf)
		self.Pivot = cf
	end
	function t:GetPivot()
		return self.Pivot
	end
	function t:ScaleTo(s)
		self.Scale = s
	end
	function t:GetScale()
		return self.Scale
	end
	function t:AddTag() end
	function t:Destroy()
		self.gone = true
	end
	return t
end

local anything: any = setmetatable({}, {
	__index = function(self, key)
		return if key == "Name" then "x" else self
	end,
	__call = function(self)
		return self
	end,
})

local phone = false
local popped = {}
local listener = "Camera"
local fakes: { [string]: any } = {}
local cache = {}
local services = {
	GuiService = { ReducedMotionEnabled = false },
	SoundService = { SetListener = function(_, kind)
		listener = kind
	end },
}
local workspace_ = { Terrain = { GetMaterialColor = function(_, material)
	return if string.find(material, "Grass") then Color3.fromRGB(128, 192, 72) else Color3.fromRGB(218, 194, 150)
end } }
services.Workspace = workspace_
local Enum = setmetatable({ ListenerType = { ObjectPosition = "ObjectPosition", Camera = "Camera" } }, {
	__index = function(_, group)
		return setmetatable({}, { __index = function(_, item)
			return group .. "." .. item
		end })
	end,
})

-- `script.Parent.X` and `Shared.A.B` become paths.
local function node(path: string): any
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "WaitForChild" then
				return function(_, name)
					return node(path .. "/" .. name)
				end
			elseif key == "Parent" then
				return node((string.match(path, "^(.*)/[^/]+$")) :: string)
			end
			return node(path .. "/" .. key)
		end,
	})
end
services.ReplicatedStorage = { WaitForChild = function(_, name)
	return node("src/" .. string.lower(name))
end }

local function load(path: string): any
	path = string.gsub(path, "^src/Shared", "src/shared")
	if fakes[path] then
		return fakes[path]
	elseif cache[path] then
		return cache[path]
	end
	local code = fs.readFile(path .. ".luau")
	local out = luau.load(code, {
		debugName = path,
		environment = setmetatable({
			script = node(path),
			require = function(n)
				return load(n.path)
			end,
			game = { GetService = function(_, name)
				return services[name] or anything
			end },
			Instance = { new = thing },
			Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = CFrame, Color3 = Color3, Enum = Enum,
			NumberRange = roblox.NumberRange, Random = Random, workspace = workspace_,
			warn = print,
		}, { __index = getfenv() }) :: any,
	})()
	cache[path] = out
	return out
end

local function model(kind: string)
	return function(tier: number, piece: string, cf: any)
		local m = thing("Model")
		m.Pivot, m.kind, m.piece, m.tier = cf, kind, piece, tier
		return m
	end
end
fakes["src/shared/Training/Models"] = { race = model("race") }
fakes["src/shared/Training/RaceSigns"] = { write = function() end }
fakes["src/shared/Util/Assets"] = { place = function(category, rng, at, o)
	local m = thing("Model")
	m.kind, m.piece = "asset", category
	m.Pivot = CFrame.new(at) * CFrame.Angles(0, rng:NextNumber(0, 6), 0)
	m.Scale = if o.scaleRange then rng:NextNumber(o.scaleRange.Min, o.scaleRange.Max) else 1
	m.pick = rng:NextInteger(0, 1000)
	return m
end }
fakes["src/client/PhoneMode"] = { level = function()
	return if phone then 1 else 0
end }
fakes["src/shared/Animals"] = { TAG = "FV_Animal", speed = function()
	return 14
end }
fakes["src/shared/AnimalNav"] = { ground = function()
	return 2
end }
fakes["src/shared/Chase/AnimationInfo"] = {}
fakes["src/client/AnimalAnimator"] = { setOverride = function() end }
fakes["src/client/Training/Input"] = { bind = function()
	return function() end
end, hold = function() end }
fakes["src/client/Training/Link"] = {}
fakes["src/client/Training/Session"] = {}
local bird
fakes["src/client/Training/RaceLook"] = { showBird = function() end, buildBird = function()
	bird = thing("Model")
	return bird
end }
local hurried = {}
fakes["src/client/Training/RaceSound"] = { new = function()
	return { go = function() end, stop = function() end, hurry = function(on)
		table.insert(hurried, on)
	end }
end }
local left = 0
fakes["src/client/Training/TrainingUI"] = {
	cut = function() end,
	pop = function(_, text)
		table.insert(popped, text)
	end,
	raceBar = function()
		return { destroy = function() end, update = function(_, _, studs)
			left = studs
		end }
	end,
}

local Rules = load("src/shared/Training/RoosterRace")
local Layout = load("src/shared/Config/TrainingLayout")
local Config = load("src/shared/Training/Config")
local Course = load("src/shared/Training/LongCourse")
local RaceCourse = load("src/client/Training/RaceCourse")
local L = Course.LENGTH

if #process.args >= 3 then
	local tier, s = tonumber(process.args[1]) :: number, tonumber(process.args[2]) :: number
	local course = RaceCourse.new(tier, thing("Folder"))
	for _ = 1, 40 do
		course.follow(s)
	end
	local out = {}
	local function put(t: any, cf: any)
		if cf then
			table.insert(out, {
				name = t.Name, kind = t.kind, piece = t.piece, pick = t.pick, scale = t.Scale, cf = { cf:GetComponents() },
				size = t.Size and { t.Size.X, t.Size.Y, t.Size.Z }, material = t.Material, transparency = t.Transparency,
				color = t.Color and { t.Color.R, t.Color.G, t.Color.B },
			})
		end
	end
	for _, t in all do
		if t.ClassName == "Part" then
			put(t, t.CFrame or CFrame.new(t.Position))
		elseif t.ClassName == "Model" then
			put(t, t.Pivot)
		end
	end
	local piece = { hurdle = "Hurdle", bale = "Bale", mud = "Mud", corn = "Boost", roller = "Roller" }
	for _, o in Rules.course(12345, tier) do
		if o.s > s - 10 and o.s < s + 260 then
			put({ kind = "race", piece = piece[o.kind], Scale = 1 }, Course.at(o.s, Layout.laneOffset(Rules.laneOf(o, Rules.TIERS[tier], 0))) * CFrame.Angles(0, math.pi, 0))
		end
	end
	local function row(cf)
		return { cf:GetComponents() }
	end
	fs.writeFile(process.args[3], serde.encode("json", {
		things = out,
		runner = row(Course.at(s, Layout.laneOffset(2))),
		rooster = row(Course.at(s + 6, Layout.ROOSTER_OFFSET)),
		eye = row(CFrame.lookAt(Course.at(s - 15, 1).Position + Vector3.new(0, 9.5, 0), Course.at(s + 16, 1).Position + Vector3.new(0, 1.5, 0))),
		high = row(CFrame.lookAt(Course.at(s - 48, 0).Position + Vector3.new(0, 34, 0), Course.at(s + 90, 0).Position)),
	}))
	process.exit(0)
end

-- 1. -------------------------------------------------------------------------------------
local bend, step_ = 0, 0
for s = -100, L * 2, 1 do
	local a, b = Course.at(s), Course.at(s + 1)
	bend = math.max(bend, math.deg(math.acos(math.clamp(a.LookVector:Dot(b.LookVector), -1, 1))))
	step_ = math.max(step_, math.abs((b.Position - a.Position).Magnitude - 1))
end
check("a stud along the course is a stud", step_ < 0.005, step_)
check("the bends are gentle, with no kinks", bend < 0.5, string.format("%.2f degrees a stud", bend))
check("it is as long as the race, three laps of the oval", L == Rules.DISTANCE and math.abs(L - 3 * Layout.TRACK_LENGTH) < 1e-6, L)
local again = 0
for s = 0, 400, 7 do
	local a, b = Course.at(s, 3), Course.at(s + L, 3)
	again = math.max(again, (a.Position + Course.SHIFT - b.Position).Magnitude, (a.LookVector - b.LookVector).Magnitude)
end
check("past the finish it is the same again", again < 0.01, again)
check("lanes are on the same side as on the oval", (function()
	local flip = false
	for _, at in { Course.at, Layout.trackAt } do
		local side = at(10, 5).Position - at(10, 0).Position
		flip = flip or side:Dot(at(10, 0).RightVector) > -4.9
	end
	return not flip
end)())

-- 2. -------------------------------------------------------------------------------------
local nearest = math.huge
for tier = 1, #Rules.TIERS do
	all = {}
	RaceCourse.new(tier, thing("Folder"))
	for _, t in all do
		if t.piece == "DecorA" or t.piece == "Trees" then
			for s = -60, L + 400, 4 do
				local d = (t.Pivot.Position - Course.at(s).Position) * Vector3.new(1, 0, 1)
				-- What it reaches: the widest DecorA is 11.2 studs, the crown of a tree about 25.
				nearest = math.min(nearest, d.Magnitude - (if t.piece == "DecorA" then 5.6 * t.Scale else 14 * t.Scale))
			end
		end
	end
end
check("big scenery stays off the track, all 18 courses", nearest > Layout.RAIL_OFFSET + 2, nearest)

-- 3. -------------------------------------------------------------------------------------
local RaceGame = load("src/client/Training/RaceGame")
for _, onPhone in { false, true } do
	for _, tier in { 1, 9, 18 } do
		phone = onPhone
		all, popped, hurried = {}, {}, {}
		listener = "Camera"
		local races = 0
		local link: any = { sim = Rules.new(11, tier), auto = true, nextSeed = 12, clear = function() end }
		function link.step()
			link.sim:step(nil)
		end
		function link.again()
			races += 1
			if races > 1 then
				return false
			end
			link.sim = Rules.carryOn(link.sim, 12, tier)
			link.auto, link.nextSeed = false, nil
			return true
		end
		local held: any = { CFrame = CFrame.new() }
		local body: any = setmetatable({}, { __index = function(_, k)
			return if k == "Position" then held.CFrame.Position else held[k]
		end, __newindex = held })
		local real, cleanups = nil, {}
		local worst, jump, gaps = 0, 0, 0
		local session: any = {
			root = { Position = Vector3.zero }, feet = 3, folder = thing("Folder"),
			camera = { FieldOfView = 70, CFrame = CFrame.new() },
			maid = { give = function(_, f)
				table.insert(cleanups, f)
			end },
		}
		function session:standIn()
			return true
		end
		function session:body()
			return body
		end
		function session:play() end
		function session:track()
			return {}
		end
		function session:overlay() end
		function session:puff() end
		function session:stand(cf)
			real = cf
		end
		function session:look(goal, dt, quick)
			self.camera.CFrame = self.camera.CFrame:Lerp(goal, 1 - math.exp(-quick * dt))
		end
		function session:run(fn)
			local before, frames = nil, 0
			while true do
				frames += 1
				local was = link.sim
				local ended = fn(1 / 60)
				-- Where the racer is on the screen.
				local seen = (self.camera.CFrame:Inverse() * body.CFrame).Position
				if before and frames > 200 and not was.done and not link.sim.done then
					jump = math.max(jump, (seen - before).Magnitude)
				end
				before = seen
				-- How far each of the two has got.
				local s = L - left
				if not link.sim.done and link.sim.tick > 0 then
					local lane = Layout.laneOffset(link.sim.lanePos)
					worst = math.max(worst, ((real.Position - Layout.trackAt(s, lane).Position) * Vector3.new(1, 0, 1)).Magnitude,
						((body.Position - Course.at(s, lane).Position) * Vector3.new(1, 0, 1)).Magnitude)
				end
				-- Track from behind the camera to the end of what is up.
				if frames > 60 and frames % 20 == 0 then
					for ahead = -20, (if onPhone then 220 else 310), 5 do
						local at = Course.at(s + ahead)
						local found = false
						for _, t in all do
							if t.Name == "Track" then
								local p = t.CFrame:PointToObjectSpace(at.Position)
								if math.abs(p.X) < 1.5 and math.abs(p.Z) <= t.Size.Z / 2 then
									found = true
									break
								end
							end
						end
						if not found then
							gaps += 1
						end
					end
				end
				if ended then
					return true
				end
				if frames > 60 * 200 then
					error("the race never ends")
				end
			end
		end
		local slabs = 0
		local ok, result = pcall(RaceGame.run, session, 11, tier, 1, link)
		for _, t in all do
			if t.Name == "Track" then
				slabs += 1
			end
		end
		local name = string.format("tier %d%s: ", tier, if onPhone then " on a phone" else "")
		check(name .. "two races run to the end", ok and result == true and races == 2, if ok then nil else result)
		check(name .. "racer and real character are equally far, in the same lane", worst < 0.6, worst)
		check(name .. "nothing jumps, not even at the finish line", jump < 1.2, jump)
		check(name .. "track all the way", gaps == 0, gaps)
		check(name .. "lengths of track are used again", slabs <= (if onPhone then 26 else 34), slabs .. " slabs")
		check(name .. "the music hurries once a race", table.concat((function()
			local t = {}
			for _, on in hurried do
				table.insert(t, tostring(on))
			end
			return t
		end)(), " ") == "true false true")
		check(name .. "sound is heard from the real character, and put back", listener == "ObjectPosition")
		for _, f in cleanups do
			if type(f) == "function" then
				f()
			end
		end
		check(name .. "the camera hears again afterwards", listener == "Camera")
	end
end

-- 4. -------------------------------------------------------------------------------------
local longest = 0
for tier = 1, #Rules.TIERS do
	for seed = 1, 12 do
		local sim = Rules.new(seed, tier)
		while not sim.done do
			sim:step(nil)
		end
		if sim.s < L then
			longest = math.huge
		end
		longest = math.max(longest, sim.tick * Config.TICK)
	end
end
check("someone who never presses anything still finishes", longest < Rules.MAX_TICKS * Config.TICK, string.format("%.0f seconds", longest))
check("the longest race fits in the server's limit", Config.COUNTDOWN + Rules.MAX_TICKS * Config.TICK + Config.LATE_SLACK < Config.ROUND_LIMIT)

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
