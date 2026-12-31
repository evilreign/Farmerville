-- Runs the real race on the racer's long course against a small stand-in for Roblox.
--   lune run tests/long_race/check.luau
--   lune run tests/long_race/check.luau <tier> <s> <out.json>   where everything stands, for a preview
-- 1. The course round Farmerville has no kinks, is two races long, and closes on itself.
-- 2. It keeps off the houses, the gates, the farms and the oval. What it does run over is
--    small, goes while the race lasts, and comes back. (farm.json: what stands there.)
-- 3. A whole race and the next one on auto: the racer round Farmerville and their real
--    character on the oval stay level, nothing on screen jumps at the finish line, there is
--    always track underfoot and ahead, and no parts are made once it is under way.
-- 4. A bridge stands wherever it crosses a farm's path, high enough to walk under. Each has
--    one of its own obstacles on top, and every row near it is seen in good time.
-- 5. The slowest race still ends before the server gives up on it.
-- 6. In the tutorial everything stands still for each tip, the weight that swings from a bridge
--    too, and a tip comes before what it is about is too close to do anything about.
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

local GROUND = 2 -- how high the terrain is in the published place, all along the course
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
	local t = { ClassName = class, Children = {}, Pivot = CFrame.new(), Scale = 1, Transparency = 0 }
	table.insert(all, t)
	function t:IsA(c)
		return c == class or (c == "BasePart" and class == "Part") or (c == "PVInstance" and (class == "Part" or class == "Model"))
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
local now_ = 0
local popped = {}
local over: { any } = {} -- small words in the world
local runnerAt: () -> any = function() end
local streamed = {}
local listener = "Camera"
local fakes: { [string]: any } = {}
local cache = {}
local services = {
	GuiService = { ReducedMotionEnabled = false },
	Players = { LocalPlayer = { RequestStreamAroundAsync = function(_, position)
		table.insert(streamed, position)
	end } },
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
			task = { spawn = function(f) f() end },
			os = { clock = function()
				return now_
			end },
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
local imported = true
fakes["src/shared/Training/Models"] = { race = model("race"), bridge = function(_, name, cf)
	if not imported then
		return nil
	end
	local m = thing("Model")
	m.Pivot, m.kind, m.piece = cf, "bridge", name
	return m
end }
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
	return GROUND
end }
fakes["src/shared/Util/Ground"] = { terrainY = function()
	return GROUND
end }
fakes["src/shared/Chase/AnimationInfo"] = {}
fakes["src/client/AnimalAnimator"] = { setOverride = function() end }
fakes["src/client/Training/Input"] = { bind = function()
	return function() end
end, hold = function() end, swipe = function()
	return function() end
end }
fakes["src/client/Training/Link"] = {}
fakes["src/client/Training/Session"] = {}
local bird
fakes["src/client/Training/RaceLook"] = { showBird = function() end, buildBird = function()
	bird = thing("Model")
	return bird
end }
local dangers = { made = 0, gone = 0, placed = 0, arrows = 0, holes = 0, cleared = 0 }
fakes["src/client/Training/RaceDanger"] = { new = function()
	dangers.made += 1
	return { place = function(_, turn)
		dangers.placed += 1
		dangers.arrows += if turn then 1 else 0
	end, destroy = function()
		dangers.gone += 1
	end }
end }
local surprises = { herd = 0, tornado = 0, signs = 0, boards = 0, gone = 0 }
fakes["src/client/Training/RaceSurprises"] = { -- tests/race_surprises checks how they look
	herd = function()
		surprises.herd += 1
		local m = thing("Folder")
		return { model = m, place = function(at, o)
			surprises.at = at(o.s, 0)
		end }
	end,
	RIDE_ENDS = 130,
	ride = function(past, _, across)
		return math.max(past, 0), across, 0, math.clamp((past - 100) / 30, 0, 1)
	end,
	tornado = function()
		surprises.tornado += 1
		local m = thing("Folder")
		return { model = m, place = function(_, _, gone)
			surprises.gone = math.max(surprises.gone, gone)
		end }
	end,
	sign = function()
		surprises.signs += 1
		return thing("Folder")
	end,
	hole = function(_, lying, from)
		dangers.holes += if lying(from + 6, 12).Y > GROUND + 5 then 1 else 0 -- up on the bridge
		return { update = function() end, clear = function()
			dangers.cleared += 1
		end }
	end,
	boards = function(_, lying, from, to)
		return { update = function(s)
			surprises.boards += if s > from and s < to and lying(s).Y > GROUND + 1 then 1 else 0
		end, clear = function() end }
	end,
}
local hurried = {}
local played: { [string]: number } = {}
local quietNow, quieted = false, 0
fakes["src/client/Training/RaceSound"] = { new = function()
	return { go = function() end, stop = function() end, warn = function() end, near = function() end, play = function(name)
		played[name] = (played[name] or 0) + 1
	end, pause = function(on)
		quietNow = on
		quieted += if on then 1 else 0
	end, hurry = function(on)
		table.insert(hurried, on)
	end }
end }
local left, streaks, heats = 0, {}, {}
fakes["src/client/Training/Streak"] = { heels = function() end, flames = function() end, heat = function(_, bonus, hot)
	table.insert(heats, if hot then bonus else 0)
end }
fakes["src/client/Training/TrainingUI"] = {
	cut = function() end,
	pop = function(_, text)
		table.insert(popped, text)
	end,
	above = function(_, position, text)
		table.insert(over, { text = text, away = (position - runnerAt()).Magnitude, up = position.Y - runnerAt().Y })
	end,
	raceBar = function()
		return { destroy = function() end, streak = function(count)
			table.insert(streaks, count)
		end, update = function(_, _, studs)
			left = studs
		end }
	end,
}

local cards, cardEnds = {}, 0
fakes["src/client/UI/TutorialCard"] = { tip = function(words)
	table.insert(cards, words.text)
	cardEnds = if words.detail then 286 else 252 -- 130 down, and the lines in it on a touch screen
	return { ready = function() end, close = function() end }
end }
local input
services.UserInputService = { TouchEnabled = false, KeyboardEnabled = true, GetLastInputType = function()
	return { Name = "Keyboard" }
end, InputBegan = { Connect = function(_, f)
	input = f
	return { Disconnect = function() end }
end } }

local Rules = load("src/shared/Training/RoosterRace")
local Layout = load("src/shared/Config/TrainingLayout")
local Config = load("src/shared/Training/Config")
local Course = load("src/shared/Training/LongCourse")
local Bridges = load("src/shared/Training/Bridges")
local ClearWay = load("src/client/Training/ClearWay")
local WorldLayout = load("src/shared/Config/WorldLayout")
local RaceCourse = load("src/client/Training/RaceCourse")
local L = Course.LENGTH

-- The farm world as it is published: one part in each model.
local farm = {}
do
	local world = thing("Folder")
	local function child(parent, name, class)
		for _, c in parent.Children do
			if c.Name == name then
				return c
			end
		end
		local c = thing(class)
		c.Name, c.Parent = name, parent
		table.insert(parent.Children, c)
		return c
	end
	function world:FindFirstChild(name)
		return child(self, name, "Folder")
	end
	for _, row in serde.decode("json", fs.readFile("tests/long_race/farm.json")).items do
		local places = string.split(row[1], ".")
		if #places < 2 then
			continue
		end
		local folder = child(child(world, places[1], "Folder"), places[2], "Folder")
		local m = thing("Model")
		m.Name, m.Parent = row[2], folder
		m.Pivot = CFrame.new(row[3], row[12], row[4]) * CFrame.Angles(0, math.rad(row[11]), 0)
		local box = CFrame.new(row[5], row[8] / 2, row[6]) * CFrame.Angles(0, math.rad(row[10]), 0)
		local part = thing("Part")
		function m:GetBoundingBox()
			return box, Vector3.new(row[7], row[8], row[9])
		end
		function m:GetDescendants()
			return { part }
		end
		table.insert(folder.Children, m)
		table.insert(farm, { folder = row[1], name = row[2], model = m, part = part, box = box, size = Vector3.new(row[7], row[8], row[9]) })
	end
	workspace_.FindFirstChild = function(_, name)
		return if name == "World" then world else nil
	end
end

if #process.args >= 3 then
	local tier, s = tonumber(process.args[1]) :: number, tonumber(process.args[2]) :: number
	all = {}
	local course = RaceCourse.new(tier, thing("Folder"), s, GROUND)
	ClearWay.start()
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
	local gone = {}
	for i, item in farm do
		if item.part.Transparency == 1 then
			table.insert(gone, { item.folder, item.name, item.model.Pivot.Position.X, item.model.Pivot.Position.Z })
		end
	end
	local piece = { hurdle = "Hurdle", bale = "Bale", mud = "Mud", corn = "Boost", roller = "Roller" }
	local special = { hurdle = "BridgeBoards", bale = "BridgeGate" }
	for _, o in Rules.course((if s >= L then 1 else 0) + 2 * (tonumber(process.args[4] or "0") :: number), tier) do
		o.s += if s >= L then L else 0
		if o.s > s - 10 and o.s < s + 260 then
			local back = CFrame.Angles(0, math.pi, 0)
			local across = Layout.laneOffset(Rules.laneOf(o, Rules.TIERS[tier], 0))
			local up = Vector3.new(0, GROUND, 0)
			if o.swings then
				local hook = (Course.at(o.s, 1) + up) * back * CFrame.new(0, Bridges.HOOK, 0) * CFrame.Angles(0, 0, math.asin((across - 1) / 10.8))
				put({ kind = "race", piece = "BridgeGantry", Scale = 1 }, (Course.at(o.s) + up) * back)
				put({ kind = "race", piece = "BridgeSwing", Scale = 1 }, hook * CFrame.new(0, -Bridges.ROPE, 0))
				put({ kind = "race", piece = "Roller", Scale = 1 }, hook * CFrame.new(0, -12.7, 0))
			else
				put({ kind = "race", piece = o.bridge and special[o.kind] or piece[o.kind], Scale = 1 }, (Course.resting(o.s, across, if o.kind == "mud" then 6.2 else 3) + up) * back)
			end
		end
	end
	local function row(cf)
		return { cf:GetComponents() }
	end
	-- From `ds` studs on and `up` studs high, to another such point.
	local function look(ds, offset, up, ds2, offset2, up2)
		return row(CFrame.lookAt(Course.at(s + ds, offset).Position + Vector3.new(0, GROUND + up, 0), Course.at(s + ds2, offset2).Position + Vector3.new(0, GROUND + up2, 0)))
	end
	fs.writeFile(process.args[3], serde.encode("json", {
		things = out,
		gone = gone,
		runner = row(Course.at(s, Layout.laneOffset(2)) + Vector3.new(0, GROUND, 0)),
		rooster = row(Course.at(s + 6, Layout.ROOSTER_OFFSET) + Vector3.new(0, GROUND, 0)),
		eye = look(-15, 1, 9.5, 16, 1, 1.5),
		high = look(-48, 0, 34, 90, 0, 0),
		beside = look(-30, -40, 15, 2, 0, 3), -- with `s` the middle of a bridge: from the village's side
		path = look(-3, -44, 6, 1, 0, 4), -- and as someone on the path sees it
	}))
	process.exit(0)
end

-- 1. -------------------------------------------------------------------------------------
local bend, step_ = 0, 0
for s = -100, L * 2, 1 do
	local a, b = Course.at(s), Course.at(s + 1)
	bend = math.max(bend, math.deg(math.acos(math.clamp(a.LookVector:Dot(b.LookVector), -1, 1))))
	step_ = math.max(step_, math.abs(((b.Position - a.Position) * Vector3.new(1, 0, 1)).Magnitude - 1))
end
check("a stud along the course is a stud", step_ < 0.005, step_)
check("the bends are gentle, with no kinks", bend < 0.6, string.format("%.2f degrees a stud", bend))
check("half of it is as long as the race, three laps of the oval", L == Rules.DISTANCE and math.abs(L - 3 * Layout.TRACK_LENGTH) < 1e-6, L)
local again = 0
for s = 0, 400, 7 do
	local a, b = Course.at(s, 3), Course.at(s + Course.LOOP, 3)
	again = math.max(again, (a.Position - b.Position).Magnitude, (a.LookVector - b.LookVector).Magnitude)
end
check("after two races it is back where it began", again < 0.01, again)
check("lanes are on the same side as on the oval", (function()
	local flip = false
	for _, at in { Course.at, Layout.trackAt } do
		local side = at(10, 5).Position - at(10, 0).Position
		flip = flip or side:Dot(at(10, 0).RightVector) > -4.9
	end
	return not flip
end)())

local out, right = 0, true
for s = 0, Course.LOOP, 13 do
	for _, offset in { -40, -7, 0, 12, 40 } do
		local p = Course.at(s, offset).Position
		local s2, offset2 = Course.nearest(p.X, p.Z)
		out = math.max(out, math.abs(offset2 - offset), math.min((s2 - s) % Course.LOOP, (s - s2) % Course.LOOP))
	end
	right = right and Course.at(s):PointToObjectSpace(Vector3.zero).X > 150
end
check("the nearest point on it is found", out < 0.1, out)
check("the village is always on the runner's right", right)

-- 2. -------------------------------------------------------------------------------------
-- From the middle line to each thing's box, seen from above.
local function distance(item): number
	local nearest = math.huge
	for s = 0, Course.LOOP, 2 do
		local p = item.box:PointToObjectSpace(Course.at(s).Position)
		local x, z = math.max(math.abs(p.X) - item.size.X / 2, 0), math.max(math.abs(p.Z) - item.size.Z / 2, 0)
		nearest = math.min(nearest, math.sqrt(x * x + z * z))
	end
	return nearest
end
local EDGE = Layout.RAIL_OFFSET + 1 -- the outside of the fence
local house, gate = math.huge, math.huge
for _, item in farm do
	if item.folder == "Village.Buildings" then
		house = math.min(house, distance(item))
	elseif item.folder == "Village.Gates" then
		gate = math.min(gate, distance(item))
	end
end
check("it keeps off the houses", house > EDGE + 2, house)
check("it keeps off the farms' gates", gate > EDGE + 2, gate)
local beside = math.huge -- where the tornado runs along, 15 studs out (RaceSurprises.ride)
for _, item in farm do
	if item.folder == "Village.Buildings" or item.folder == "Village.Gates" then
		for s = 0, Course.LOOP, 2 do
			for _, across in { -15, 15 } do
				local p = item.box:PointToObjectSpace(Course.at(s, across).Position)
				beside = math.min(beside, math.max(math.abs(p.X) - item.size.X / 2, math.abs(p.Z) - item.size.Z / 2))
			end
		end
	end
end
check("the foot of the tornado beside the track keeps off the houses and gates", beside > 0, beside)
local plot, oval, yard = math.huge, math.huge, math.huge
for s = 0, Course.LOOP, 2 do
	local p = Course.at(s).Position
	plot = math.min(plot, (WorldLayout.distanceToPlot(p.X, p.Z)))
	oval = math.min(oval, Layout.trackOffset(p.X, p.Z))
	yard = math.min(yard, (p - Layout.YARD_CFRAME.Position).Magnitude - 38)
end
check("it keeps off the farms", plot > EDGE + 2, plot)
check("it keeps off the oval", oval > 2 * EDGE + 10, oval)
check("it keeps off the bulls", yard > EDGE + 10, yard)
local arch = math.huge -- the widest is 36.4 studs
for _, item in farm do
	if item.folder == "Village.Buildings" or item.folder == "Village.Gates" then
		for _, s in { 0, L } do
			for across = -18.5, 18.5, 1 do
				local p = item.box:PointToObjectSpace(Course.at(s, across).Position)
				arch = math.min(arch, math.max(math.abs(p.X) - item.size.X / 2, math.abs(p.Z) - item.size.Z / 2))
			end
		end
	end
end
check("nothing big where the two arches stand", arch > 6, arch)
local way = ClearWay.start()
local kinds, wrong, left_ = {}, 0, 0
for _, item in farm do
	local gone = item.part.Transparency == 1
	if gone then
		kinds[item.folder] = (kinds[item.folder] or 0) + 1
		if item.folder == "Village.Buildings" or item.folder == "Village.Gates" or distance(item) > 16 then
			wrong += 1
		end
	elseif string.find(item.folder, "^[NV]") and distance(item) < Layout.RAIL_OFFSET then
		left_ += 1
	end
end
local list = {}
for folder, count in kinds do
	table.insert(list, count .. " " .. folder)
end
table.sort(list)
check("only small things on the track go, and all of them", wrong == 0 and left_ == 0 and #list > 0, table.concat(list, ", "))
local late = farm[1]
for _, item in farm do
	if item.part.Transparency == 1 then
		late = item
	end
end
way.stop()
local back = true
for _, item in farm do
	back = back and item.part.Transparency == 0
end
check("they come back after the race", back)
way = ClearWay.start()
late.part = thing("Part") -- Roblox takes one away and brings it again
late.model.GetDescendants = function()
	return { late.part }
end
for _ = 1, 200 do
	way.follow()
end
check("one that streams in during a race goes too", late.part.Transparency == 1)
way.stop()

-- 3. -------------------------------------------------------------------------------------
local RaceGame = load("src/client/Training/RaceGame")
for _, onPhone in { false, true } do
	for _, tier in { 1, 9, 18 } do
		phone = onPhone
		imported = tier ~= 9 -- or boards stand in for the bridges
		all, popped, hurried = {}, {}, {}
		listener = "Camera"
		table.clear(streamed)
		local races = 0
		local link: any = { sim = Rules.new(12, tier), auto = true, nextSeed = 13, clear = function() end }
		function link.step()
			link.sim:step(nil)
		end
		function link.again()
			races += 1
			if races > 1 then
				return false
			end
			link.sim = Rules.carryOn(link.sim, 13, tier)
			link.auto, link.nextSeed = false, nil
			return true
		end
		local held: any = { CFrame = CFrame.new() }
		local body: any = setmetatable({}, { __index = function(_, k)
			return if k == "Position" then held.CFrame.Position else held[k]
		end, __newindex = held })
		local real, cleanups = nil, {}
		local worst, jump, gaps, missing = 0, 0, 0, 0
		local deepest = 0 -- when they fall through the bridge
		local lowest, highest = math.huge, -math.huge -- the racer's feet above the ground
		local eye = math.huge
		local top, turn, look = 0, 0, nil
		local session: any = {
			character = thing("Model"), root = { Position = Vector3.zero }, feet = 3, folder = thing("Folder"),
			camera = { FieldOfView = 70, CFrame = CFrame.new() },
			maid = { give = function(_, f)
				table.insert(cleanups, f)
			end },
		}
		function session:standIn()
			return true
		end
		runnerAt = function()
			return held.CFrame.Position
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
				local s = L - left
				local up = if link.sim.tick > 0 and not link.sim.done then Bridges.height((math.min(races, 1) * L + s) % Course.LOOP) else nil
				local feet = body.Position.Y - self.feet - GROUND - (up or 0)
				if up then
					top = math.max(top, up)
					turn = math.max(turn, if look then math.deg(math.acos(math.clamp(look:Dot(self.camera.CFrame.LookVector), -1, 1))) else 0)
					look = if frames > 200 then self.camera.CFrame.LookVector else nil
				end
				feet = if (up or link.sim.tick == 0) and link.sim.falling == 0 then feet else Course.HEIGHT
				deepest = math.min(deepest, body.Position.Y - self.feet - GROUND - (up or 0))
				lowest, highest = math.min(lowest, feet), math.max(highest, feet)
				local under = Course.nearest(self.camera.CFrame.Position.X, self.camera.CFrame.Position.Z)
				eye = math.min(eye, self.camera.CFrame.Position.Y - GROUND - Bridges.height(under))
				-- How far each of the two has got.
				local s = L - left
				if not link.sim.done and link.sim.tick > 0 then
					local lane = Layout.laneOffset(link.sim.lanePos)
					worst = math.max(worst, ((real.Position - Layout.trackAt(s, lane).Position) * Vector3.new(1, 0, 1)).Magnitude,
						((body.Position - Course.at(math.min(races, 1) * L + s, lane).Position) * Vector3.new(1, 0, 1)).Magnitude)
				end
				-- Track from behind the camera to the end of what is up.
				if frames > 60 and frames % 20 == 0 then
					for ahead = -20, (if onPhone then 220 else 310), 5 do
						local at = Course.at(math.min(races, 1) * L + s + ahead)
						local found = imported and Bridges.height((math.min(races, 1) * L + s + ahead) % Course.LOOP) > 0
						for _, t in all do
							if (t.Name == "Track" and t.Transparency == 0) or t.Name == "Board" then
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
					-- The camera has turned round by now: all of it is still there, and so are the obstacles.
					for back = 0, (if onPhone then 240 else 330), 5 do
						local at = Course.at(math.min(races, 1) * L + s - back)
						local found = imported and Bridges.height((math.min(races, 1) * L + s - back) % Course.LOOP) > 0
						for _, t in all do
							if (t.Name == "Track" and t.Transparency == 0) or t.Name == "Board" then
								local p = t.CFrame:PointToObjectSpace(at.Position)
								found = found or (math.abs(p.X) < 1.5 and math.abs(p.Z) <= t.Size.Z / 2)
							end
						end
						missing += if found then 0 else 1
					end
					return true
				end
				if frames > 60 * 200 then
					error("the race never ends")
				end
			end
		end
		local slabs = 0
		local ok, result = pcall(RaceGame.run, session, 12, tier, 1, link)
		for _, t in all do
			if t.Name == "Track" then
				slabs += 1
			end
		end
		local name = string.format("tier %d%s: ", tier, if onPhone then " on a phone" else "")
		check(name .. "two races run to the end", ok and result == true and races == 2, if ok then nil else result)
		check(name .. "racer and real character are equally far, in the same lane", worst < 0.6, worst)
		check(name .. "nothing jumps, not even at the finish line", jump < 1.2, jump)
		check(name .. "the farms along both races are asked for", #streamed == 8, #streamed)
		-- What stands on the ground, what lies on it, and what stands on the track.
		local buried = {}
		for _, t in all do
			local at = if t.CFrame then t.CFrame else t.Pivot
			local s = Course.nearest(at.Position.X, at.Position.Z)
			local up_ = Bridges.height(s)
			local y = if t.ClassName == "Part" and t.CFrame then t.CFrame.Position.Y + t.Size.Y / 2 - GROUND - up_ else nil
			if y and t.Name == "Track" and t.Transparency == 0 and up_ > 0.05 then
				buried["track on a bridge"] = up_
			end
			local long = if t.kind == "race" and t.piece == "Mud" then 6.2 elseif t.Name == "Line" then 4.5 else nil
			if long then -- lies on it, all of it: the boards must not show through
				local base = if t.CFrame then t.CFrame * CFrame.new(0, -t.Size.Y / 2, 0) else t.Pivot
				for part = -4, 4 do
					local p = (base * CFrame.new(0, 0, part / 8 * long)).Position
					local over = p.Y - GROUND - Course.at((Course.nearest(p.X, p.Z))).Position.Y - Course.SURFACE
					local least, most = if t.Name == "Line" then -0.02 else -0.005, 0.2
					if over < least or over > most then
						buried[t.Name == "Line" and "a line" or "a puddle, over the track"] = over
					end
				end
			end
			if y and (y < 0.25 or y > 0.6) then
				buried[t.Name] = y
			elseif t.kind == "race" then
				local up = t.Pivot.Position.Y - GROUND - up_
				local onGround = t.piece == "Rail" or t.piece == "Arch"
				local ok_ = if string.sub(t.piece, 1, 6) == "Bridge" then up > -2.5 and up < 9 -- on the piers, or on the boards
					elseif t.piece == "DecorB" then math.abs(up) < 0.01 or up < -40 and up_ >= 0
					elseif onGround then math.abs(up - math.min(up_, 0.36)) < 0.35
					else up > 0.05 and up < 4.2 -- a roller turns about its middle
				if not ok_ then
					buried[t.piece] = up
				end
			end
		end
		local wrongs = {}
		for what, y in buried do
			table.insert(wrongs, string.format("%s at %.2f", tostring(what), y))
		end
		check(name .. "everything is at the height of the ground", #wrongs == 0, table.concat(wrongs, ", "))
		check(name .. "whoever falls through the bridge drops out of sight, and not into the ground", deepest < -4.5 and deepest > -Bridges.TOP, deepest)
		check(name .. "the racer runs on top of the track", lowest > 0.25 and lowest < 0.4 and highest < 5.5, string.format("%.2f to %.2f", lowest, highest))
		check(name .. "over the bridges, and the camera turns gently", top > Bridges.TOP - 0.01 and turn < 2, string.format("%.1f studs up, %.2f degrees a frame", top, turn))
		check(name .. "the camera and the rooster are above it", eye > 4 and math.abs(bird.Pivot.Position.Y - GROUND - Course.HEIGHT) < 0.01, eye)
		check(name .. "track all the way", gaps == 0, gaps)
		check(name .. "track all the way back from the finish", missing == 0, missing)
		check(name .. "lengths of track are used again", slabs <= (if onPhone then 50 else 66), slabs .. " slabs")
		check(name .. "the music hurries once a race", table.concat((function()
			local t = {}
			for _, on in hurried do
				table.insert(t, tostring(on))
			end
			return t
		end)(), " ") == "true false true")
		check(name .. "the streak shows at every step, and flames when it is hot", #streaks > 1000 and #streaks == #heats and (function()
			for i, count in streaks do
				if (heats[i] > 0) ~= (count >= Rules.HOT) then
					return false
				end
			end
			return true
		end)(), #streaks)
		check(name .. "sound is heard from the real character, and put back", listener == "ObjectPosition")
		for _, f in cleanups do
			if type(f) == "function" then
				f()
			end
		end
		check(name .. "the camera hears again afterwards", listener == "Camera")
	end
end

imported = true

-- 4. -------------------------------------------------------------------------------------
do
	-- Where the middle of each path meets the middle of the track, and how wide the way is.
	local crossings = {}
	local inside = false
	for s = 0, Course.LOOP, 0.5 do
		local p = Course.at(s).Position
		local d = WorldLayout.distanceToPath(p.X, p.Z)
		if d < 0 and not inside then
			table.insert(crossings, { from = s, to = s })
		end
		inside = d < 0
		if inside then
			crossings[#crossings].to = s
		end
	end
	local off, low = 0, math.huge
	for i, c in crossings do
		local bridge = Bridges.LIST[i]
		off = math.max(off, if bridge then math.abs((c.from + c.to) / 2 - bridge.s) else math.huge)
		low = math.min(low, Bridges.height(c.from), Bridges.height(c.to))
	end
	check("a bridge over the middle of every path", #crossings == #Bridges.LIST and off < 3, string.format("%d paths, at most %.1f studs off", #crossings, off))
	check("a player can walk under all of it", low - 0.9 > 4.8 and Bridges.TOP - 0.5 > 5.5, low)
	local steep = 0
	for s = 0, Course.LOOP, 0.5 do
		steep = math.max(steep, math.abs(Course.at(s + 0.5).Position.Y - Course.at(s).Position.Y) * 2)
	end
	check("the ramps are gentle", steep < 0.32, string.format("%.1f degrees", math.deg(math.atan(steep))))

	-- The racer's eyes `ahead` studs before a row, as RaceGame has the camera, over the track.
	local function high(s)
		return Course.HEIGHT + Bridges.height(s % Course.LOOP)
	end
	local function seen(at: number, ahead: number): boolean
		local s = at - ahead
		local x0, y0 = s - 15, (high(s - 15) + 2 * high(s) + high(s + 16)) / 4 + 9.5
		local y1 = high(at) + 1 -- half of the lowest thing you have to jump
		for x = s, at - 1 do
			if y0 + (y1 - y0) * (x - x0) / (at - x0) < high(x) then
				return false
			end
		end
		return true
	end
	local tight, fewest, rows, counted, count, tops = math.huge, math.huge, 0, 0, 0, 0
	local latest, lone, own = math.huge, 0, { hurdle = 0, bale = 0, roller = 0, hole = 0 } :: { [string]: number }
	local hung = true
	-- A half has as many as it has farms' paths: three or four.
	local halves = { 0, 0 }
	for _, bridge in Bridges.LIST do
		halves[if bridge.s < L then 1 else 2] += 1
	end
	local due = 0
	for tier = 1, #Rules.TIERS do
		local T = Rules.TIERS[tier]
		for seed = 1, 200 do
			local from = Rules.half(seed) * L
			due += halves[Rules.half(seed) + 1]
			local last, lastRow = nil, 0
			local n, swinging = 0, 0
			for _, o in Rules.course(seed, tier) do
				local at = from + o.s
				local bridge = Bridges.between(at, at)
				hung = hung and (not o.swings or o.kind == "roller" and bridge ~= nil and at == bridge.s and o.bridge)
				if o.row > lastRow then
					if bridge and at == bridge.s then
						tops += 1
						own[o.kind] = (own[o.kind] or 0) + 1
						swinging += if o.swings then 1 else 0
					end
					if Bridges.between(at - 60, at) then
						local ahead = 5
						while ahead < 90 and seen(at, ahead + 1) do
							ahead += 1
						end
						latest = math.min(latest, ahead / T.speed)
					end
					tight = math.min(tight, if last then (o.s - last) / T.gap else 9)
					last, lastRow = o.s, o.row
					n += 1
				end
			end
			lone += if T.rollers > 0 and (swinging < 1 or swinging > halves[Rules.half(seed) + 1] - 2) then 1 else 0
			fewest = math.min(fewest, n)
			count += 1
			if tier <= 18 then -- those of World 2 all have the wide gaps of the 18th, so they would pull the average down
				rows += n
				counted += 1
			end
		end
	end
	check("rows are as far apart as ever", tight >= 0.899, tight)
	check("every row by a bridge is in sight for more than a second", latest > 1, string.format("%.2f seconds", latest))
	check("a row on top of each bridge, of its own kinds", tops == due and own.hurdle + own.bale + own.roller + own.hole == tops and own.hole == count, string.format("%d to jump, %d to go round, %d swinging, %d that give way", own.hurdle, own.bale, own.roller, own.hole))
	check("something swings in every race, twice at most, and only from a bridge", hung and lone == 0)
	check("as many rows as ever", fewest >= 20 and rows / counted > 24.5, string.format("%.1f on average, at least %d", rows / counted, fewest))
	local far, quick = 0, 0
	for tier, T in Rules.TIERS do
		local o = { kind = "roller", swings = true, phase = 0, lane = 2 }
		for tick = 0, 400 do
			local lane, after = Rules.laneOf(o, T, tick), Rules.laneOf(o, T, tick + 1)
			far = math.max(far, math.abs(lane - 2))
			quick = math.max(quick, math.abs(after - lane) / Config.TICK / math.max(T.rollSpeed, 0.01))
		end
	end
	check("it swings from lane to lane, hardly quicker than things roll", far > 0.98 and far <= 1 and quick < 1.25, string.format("%.2f times", quick))
end

-- 5. -------------------------------------------------------------------------------------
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

-- 6. -------------------------------------------------------------------------------------
local Tips = load("src/client/Tutorial/Tips")
local everSwung, highest = false, math.huge
for _, case in { { 1, 11 }, { 9, 12 }, { 18, 13 }, { 15, 18 } } do
	local tier, seed = case[1], case[2]
	Tips.begin("race")
	all, popped, cards, quieted = {}, {}, {}, 0
	local link: any = { sim = Rules.new(seed, tier), auto = false, clear = function() end, refused = false, paused = 0 }
	function link.step()
		-- Does what the tips teach, as soon as it can be seen.
		local sim, action = link.sim, nil
		local row = {}
		for i = sim.nextObstacle, #sim.obstacles do
			local o = sim.obstacles[i]
			if o.row > 0 then
				if row[1] and row[1].row ~= o.row then
					break
				end
				table.insert(row, o)
			end
		end
		if row[1] and row[1].s - sim.s < 30 then
			local cost = { 0, 0, 0 }
			for _, o in row do
				if o.kind == "roller" or o.kind == "bull" or o.kind == "tornado" then
					for lane = 1, 3 do
						cost[lane] = if math.abs(lane - Rules.laneOf(o, sim.tier, sim.tick + (o.s - sim.s) / (sim.v * Config.TICK), lane)) < 0.9 then 9 else 0
					end
				else
					cost[o.lane] = if o.kind == "bale" or o.kind == "hole" then 9 elseif o.kind == "corn" then -1 else 1
				end
			end
			local best = 1
			for lane = 2, 3 do
				if cost[lane] < cost[best] then
					best = lane
				end
			end
			if sim.hole and best ~= sim.lane and (if best > sim.lane then sim.lane + 1 else sim.lane - 1) == sim.hole.lane then
				action = nil -- not into the hole beside them
			elseif best ~= sim.lane then
				action = if best > sim.lane then Rules.LEFT else Rules.RIGHT
			elseif cost[best] == 1 and row[1].s - sim.s < sim.v * 8 * Config.TICK then
				action = Rules.JUMP
			end
		end
		sim:step(action)
	end
	function link.again()
		return false
	end
	function link.settled()
		return true
	end
	function link.pause(on)
		link.paused += if on then 1 else -1
	end
	local held: any = { CFrame = CFrame.new() }
	local body: any = setmetatable({}, { __index = function(_, k)
		return if k == "Position" then held.CFrame.Position else held[k]
	end, __newindex = held })
	local moved, seconds, tooClose, loud = 0, 0, math.huge, false
	local clock_ = 0
	local session: any = {
		character = thing("Model"), root = { Position = Vector3.zero }, feet = 3, folder = thing("Folder"),
		camera = { FieldOfView = 70, CFrame = CFrame.new() }, maid = { give = function() end },
		standIn = function()
			return true
		end,
		body = function()
			return body
		end,
		track = function()
			return {}
		end,
		play = function() end, overlay = function() end, puff = function() end,
		stand = function(self, _, velocity)
			self.velocity = velocity
		end,
		look = function(self, goal, dt, quick)
			self.camera.CFrame = self.camera.CFrame:Lerp(goal, 1 - math.exp(-quick * dt))
		end,
	}
	function session:run(fn)
		local wasOpen, before, view, open = 0, nil, nil, 0
		local stood = {} -- where every model was
		while true do
			clock_ += 1 / 60
			now_ = clock_
			local ticked = link.sim.tick
			local ended = fn(1 / 60)
			if link.paused == 1 then
				seconds += 1 / 60
				if before and #cards == wasOpen then
					moved = math.max(moved, (body.Position - before).Magnitude, (self.camera.CFrame.Position - view).Magnitude)
					loud = loud or not quietNow or self.velocity ~= nil
					for t, at in if open % 20 == 0 then stood else {} do
						moved = math.max(moved, (t.Pivot.Position - at.Position).Magnitude, (t.Pivot.UpVector - at.UpVector).Magnitude)
					end
				elseif link.sim.tick > 0 then
					for i = link.sim.nextObstacle, #link.sim.obstacles do
						local o = link.sim.obstacles[i]
						if o.row > 0 then
							tooClose = math.min(tooClose, (o.s - link.sim.s) / link.sim.v)
							everSwung = everSwung or o.swings
							-- How far down the screen the top of it is, in units of the menus, and the tip.
							local top = Course.at(Rules.half(seed) * L + o.s).Position + Vector3.new(0, 4, 0)
							local seen = self.camera.CFrame:PointToObjectSpace(top)
							for _, high in { 682, 760, 1212 } do
								highest = math.min(highest, high / 2 * (1 - seen.Y / -seen.Z / math.tan(math.rad(self.camera.FieldOfView) / 2)) - cardEnds)
							end
							break
						end
					end
				end
				if not before or #cards ~= wasOpen then
					table.clear(stood)
					for _, t in all do
						if t.ClassName == "Model" and not t.gone then
							stood[t] = t.Pivot
						end
					end
				end
				wasOpen, before, view = #cards, body.Position, self.camera.CFrame.Position
				open += 1
				if open % 180 == 0 then
					input({ UserInputType = { Name = "Keyboard" }, KeyCode = "Space" })
				end
			else
				-- The server is told a moment before the game goes on: until then the music waits too.
				before, open = nil, 0
				loud = loud or (quietNow and link.sim.tick ~= ticked)
			end
			if ended then
				return true
			end
		end
	end
	local ok, result = pcall(RaceGame.run, session, seed, tier, 1, link)
	local name = `tier {tier}, seed {seed} in the tutorial: `
	local WORDS = { bale = "Press A or D to go around", hurdle = "Press Space to jump", corn = "Grab it to run faster!", roller = "It moves! Go around it" }
	local wanted = { ["Beat the rooster!"] = true }
	for _, o in link.sim.obstacles do
		if o.row > 0 and WORDS[o.kind] then
			wanted[WORDS[o.kind]] = true
		end
	end
	local right = true
	for _, text in cards do
		right = right and wanted[text]
		wanted[text] = nil
	end
	check(name .. "a tip about each new thing", ok and result == true and right and next(wanted) == nil, if ok then table.concat(cards, " / ") else result)
	check(name .. "racer, camera and every obstacle stand still, and the music", moved < 1e-3 and not loud and quieted == #cards, moved)
	check(name .. "there is time to do it afterwards", tooClose > 0.6, string.format("%.2f seconds", tooClose))
	check(name .. "who does what they say never falls", link.sim.hits == 0, link.sim.hits)
end
check("one of those tips was about a weight that swings", everSwung)
check("no tip covers what it is about", highest > 3, highest)

local words, astray = 0, 0
for _, w in over do
	words += 1
	astray += if w.away < 32 and w.up > 0 then 0 else 1
end
check("what goes wrong or right is said small, over what it is about", words > 10 and astray == 0, `{astray} of {words} astray`)
check("a sign floats over each danger until it is there", dangers.made > 20 and dangers.placed > dangers.made * 10 and dangers.arrows > dangers.placed / 2, dangers.made)
check("and a hole opens on one bridge a race", dangers.holes > 5 and dangers.cleared > 0 and dangers.holes - dangers.cleared <= 12, `{dangers.holes} holes, {dangers.cleared} cleared`)
check("each thing is heard", (played.count or 0) > 0 and (played.corn or 0) > 0 and (played.jump or 0) > 0 and (played.land or 0) > 0 and (played.crow or 0) + (played.cheer or 0) > 0 and (played.hot or 0) > 0)
check("the races had stampedes, tornadoes that lifted off, their signs, and boards that broke on a bridge",
	surprises.herd > 0 and surprises.tornado > 0 and surprises.gone == 1 and surprises.signs == surprises.herd + surprises.tornado and surprises.boards > 0,
	`{surprises.herd} stampedes, {surprises.tornado} tornadoes`)

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
