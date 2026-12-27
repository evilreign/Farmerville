-- Runs the real race on the racer's long course against a small stand-in for Roblox.
--   lune run tests/long_race/check.luau
--   lune run tests/long_race/check.luau <tier> <s> <out.json>   where everything stands, for a preview
-- 1. The course round Farmerville has no kinks, is two races long, and closes on itself.
-- 2. It keeps off the houses, the gates, the farms and the oval. What it does run over is
--    small, goes while the race lasts, and comes back. (farm.json: what stands there.)
-- 3. A whole race and the next one on auto: the racer round Farmerville and their real
--    character on the oval stay level, nothing on screen jumps at the finish line, there is
--    always track underfoot and ahead, and no parts are made once it is under way.
-- 4. The slowest race still ends before the server gives up on it.
-- 5. In the tutorial everything stands still for each tip, which comes before what it is about
--    is too close to do anything about.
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
local hurried = {}
local quietNow, quieted = false, 0
fakes["src/client/Training/RaceSound"] = { new = function()
	return { go = function() end, stop = function() end, pause = function(on)
		quietNow = on
		quieted += if on then 1 else 0
	end, hurry = function(on)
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

local cards = {}
fakes["src/client/UI/TutorialCard"] = { tip = function(words)
	table.insert(cards, words.text)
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
	for _, o in Rules.course(12345, tier) do
		o.s += if s >= L then L else 0
		if o.s > s - 10 and o.s < s + 260 then
			put({ kind = "race", piece = piece[o.kind], Scale = 1 }, Course.at(o.s, Layout.laneOffset(Rules.laneOf(o, Rules.TIERS[tier], 0))) * CFrame.Angles(0, math.pi, 0))
		end
	end
	local function row(cf)
		return { cf:GetComponents() }
	end
	fs.writeFile(process.args[3], serde.encode("json", {
		things = out,
		gone = gone,
		runner = row(Course.at(s, Layout.laneOffset(2)) + Vector3.new(0, GROUND, 0)),
		rooster = row(Course.at(s + 6, Layout.ROOSTER_OFFSET) + Vector3.new(0, GROUND, 0)),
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
		if item.folder == "Village.Buildings" or item.folder == "Village.Gates" or distance(item) > 14 then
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
		all, popped, hurried = {}, {}, {}
		listener = "Camera"
		table.clear(streamed)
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
		local lowest, highest = math.huge, -math.huge -- the racer's feet above the ground
		local eye = math.huge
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
				local feet = body.Position.Y - self.feet - GROUND
				lowest, highest = math.min(lowest, feet), math.max(highest, feet)
				eye = math.min(eye, self.camera.CFrame.Position.Y - GROUND)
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
		check(name .. "the farms along both races are asked for", #streamed == 8, #streamed)
		-- What stands on the ground, what lies on it, and what stands on the track.
		local buried = {}
		for _, t in all do
			local y = if t.ClassName == "Part" and t.CFrame then t.CFrame.Position.Y + t.Size.Y / 2 - GROUND else nil
			if y and (y < 0.25 or y > 0.6) then
				buried[t.Name] = y
			elseif t.kind == "race" then
				local up = t.Pivot.Position.Y - GROUND
				local onGround = t.piece == "Rail" or t.piece == "Arch" or t.piece == "DecorB"
				local ok_ = if onGround then math.abs(up) < 0.01 else up > 0.25 and up < 4.2 -- a roller turns about its middle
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
		check(name .. "the racer runs on top of the track", lowest > 0.25 and lowest < 0.4 and highest < 5.5, string.format("%.2f to %.2f", lowest, highest))
		check(name .. "the camera and the rooster are above it", eye > 4 and math.abs(bird.Pivot.Position.Y - GROUND - Course.HEIGHT) < 0.01, eye)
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

-- 5. -------------------------------------------------------------------------------------
local Tips = load("src/client/Tutorial/Tips")
for _, tier in { 1, 9, 18 } do
	Tips.begin("race")
	all, popped, cards, quieted = {}, {}, {}, 0
	local link: any = { sim = Rules.new(11 + tier, tier), auto = false, clear = function() end, refused = false, paused = 0 }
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
				if o.kind == "roller" then
					for lane = 1, 3 do
						cost[lane] = if math.abs(lane - Rules.laneOf(o, sim.tier, sim.tick + (o.s - sim.s) / (sim.v * Config.TICK))) < 0.9 then 9 else 0
					end
				else
					cost[o.lane] = if o.kind == "bale" then 9 elseif o.kind == "corn" then -1 else 1
				end
			end
			local best = 1
			for lane = 2, 3 do
				if cost[lane] < cost[best] then
					best = lane
				end
			end
			if best ~= sim.lane then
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
		while true do
			clock_ += 1 / 60
			now_ = clock_
			local ended = fn(1 / 60)
			if link.paused == 1 then
				seconds += 1 / 60
				if before and #cards == wasOpen then
					moved = math.max(moved, (body.Position - before).Magnitude, (self.camera.CFrame.Position - view).Magnitude)
					loud = loud or not quietNow or self.velocity ~= nil
				elseif link.sim.tick > 0 then
					for i = link.sim.nextObstacle, #link.sim.obstacles do
						local o = link.sim.obstacles[i]
						if o.row > 0 then
							tooClose = math.min(tooClose, (o.s - link.sim.s) / link.sim.v)
							break
						end
					end
				end
				wasOpen, before, view = #cards, body.Position, self.camera.CFrame.Position
				open += 1
				if open % 180 == 0 then
					input({ UserInputType = { Name = "Keyboard" }, KeyCode = "Space" })
				end
			else
				before, open = nil, 0
				loud = loud or quietNow
			end
			if ended then
				return true
			end
		end
	end
	local ok, result = pcall(RaceGame.run, session, 11, tier, 1, link)
	local name = `tier {tier} in the tutorial: `
	local first = { "Beat the rooster!", "Press A or D to go around", "Press Space to jump", "Grab it to run faster!" }
	local right = #cards >= 4 and #cards <= 5
	for i, text in first do
		right = right and table.find(cards, text) ~= nil
	end
	check(name .. "a tip about each new thing", ok and result == true and right, if ok then table.concat(cards, " / ") else result)
	check(name .. "racer and camera stand still, and the music", moved < 1e-3 and not loud and quieted == #cards, moved)
	check(name .. "there is time to do it afterwards", tooClose > 0.6, string.format("%.2f seconds", tooClose))
	check(name .. "who does what they say never falls", link.sim.hits == 0, link.sim.hits)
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
