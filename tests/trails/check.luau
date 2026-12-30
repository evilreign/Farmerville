-- Wild animals keep off the trail: the real Animals.wander, Trails and PathGround on the real
-- valleys, with nothing else in the way but the walls.
--   lune run tests/trails/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector2, Vector3, CFrame = roblox.Vector2, roblox.Vector3, roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function node(path: string): any
	return setmetatable({ path = path }, { __index = function(_, key)
		return node(if key == "Parent" then (string.gsub(path, "/[^/]+$", "")) else path .. "/" .. key)
	end })
end
local cf = setmetatable({ lookAt = function(at)
	return CFrame.new(at)
end }, { __index = CFrame })
local loaded = {}
local env = { Vector2 = Vector2, Vector3 = Vector3, CFrame = cf, Color3 = roblox.Color3, Enum = roblox.Enum, NumberRange = roblox.NumberRange }
local function load(at: any): any
	if loaded[at.path] == nil then
		local e = table.clone(env)
		e.script, e.require = at, load
		loaded[at.path] = luau.load(fs.readFile(at.path .. ".luau"), { debugName = at.path, environment = e })()
	end
	return loaded[at.path]
end
local function shared(name: string): any
	return load(node("src/shared/" .. name))
end
local Trails, PathGround, PenWalk, Valleys, WorldLayout = shared("Trails"), shared("PathGround"), shared("PenWalk"), shared("Valleys"), shared("Config/WorldLayout")

local clock = 0
local rng = { new = function()
	return { NextNumber = function(_, a, b)
		return (a or 0) + math.random() * ((b or 1) - (a or 0))
	end }
end }
math.randomseed(7)
local WALK = 5
local source = string.match(fs.readFile("src/shared/Animals.luau"), "\nlocal LONGEST_LEG = .-\nend\nlocal PATH_PACE.-\nend\n") :: string
local Animals: any = { pace = function(_, gait)
	return if gait == "Run" then WALK * 2 else WALK
end, sizeOf = function()
	return 1
end, turnRate = function()
	return PenWalk.TURN_RATE
end }
local thread
local herd = false -- are others now and then in the way?
local still = table.clone(env) -- no time passes while it thinks (tests/herd_load is about that)
still.os = { clock = function()
	return 0
end }
luau.load("local Animals, Random, PenWalk, PathGround, AnimalNav, AnimalHerd, task = ...\n" .. source, { environment = still })(Animals, rng, PenWalk, PathGround, {
	PADDING = 0.7,
	body = function(model)
		return model.body
	end,
	around = function()
		return {}
	end,
	walls = function(_, here)
		return here.walls or {}
	end,
	footing = function(from, dir, want)
		-- The walls of the valley.
		local valley = Valleys.at(Vector3.new(from.X, 0, from.Y))
		if valley then
			for t = 2, want, 2 do
				local p = valley.layout.toLocal(Vector3.new(from.X + dir.X * t, 0, from.Y + dir.Y * t))
				if valley.layout.floorDistance(p.X, p.Z) > -3 then
					return t - 2
				end
			end
		end
		return want
	end,
}, {
	near = function()
		return {}
	end,
	crowded = function()
		return false
	end,
	limit = function(_, _, _, t)
		return if herd and math.random() < 0.4 then t * math.random() else t
	end,
}, { spawn = function(f)
	thread = coroutine.create(f)
end, wait = coroutine.yield })

type Seen = { seconds: number, on: number, stops: number, walks: number, crossings: number, far: number }
-- One animal for so long, from `at`, wandering as ChaseService lets it.
local function roam(at: any, radius: number, body: any, seconds: number, off: boolean?): Seen
	local seen = { seconds = seconds, on = 0, stops = 0, walks = 0, crossings = 0, far = 0 }
	local pivot = CFrame.new(at) * CFrame.Angles(0, math.random() * 6, 0)
	local covers = function(p)
		local ground = Trails.near(p, 60)
		return ground ~= nil and PathGround.on(ground, p, 0, { side = 0, spine = 0 })
	end
	local model: any = { Parent = 1, body = body, GetPivot = function()
		return pivot
	end, GetAttribute = function()
		return "Cow"
	end }
	Animals.setState = function() end
	Animals.moveTo = function(_, to, _, speed)
		local from = Vector2.new(pivot.X, pivot.Z)
		local goal = Vector2.new(to.X, to.Z)
		local d = goal - from
		local over = false
		for i = 0, 9 do
			if covers(from + d * (i / 10)) then
				seen.on += d.Magnitude / speed / 10
				over = true
			end
		end
		seen.walks += 1
		seen.crossings += if over then 1 else 0
		seen.stops += if covers(goal) then 1 else 0
		local z = Vector3.new(-d.X, 0, -d.Y).Unit
		pivot = CFrame.fromMatrix(to, Vector3.yAxis:Cross(z).Unit, Vector3.yAxis, z)
		return d.Magnitude / speed
	end
	local middle = Trails.beside(Vector2.new(at.X, at.Z))
	Animals.wander(model, if off then at else Vector3.new(middle.X, 0, middle.Y), radius, if off then nil else Trails.near)
	local t = 0
	while t < seconds do
		local ok, wait = coroutine.resume(thread)
		assert(ok, wait)
		t += wait
		local p = Vector2.new(pivot.X, pivot.Z)
		if coroutine.status(thread) == "suspended" and covers(p) then
			seen.on += if wait < 0.2 then wait else 0
		end
	end
	return seen
end

local COW = { side = 1.3 + 0.7, spine = 2.5, height = 4 }
local GIANT = { side = 6 + 0.7, spine = 12, height = 20 }
local function zones(body: any, off: boolean?, spread: number): (Seen, number)
	local sum: Seen = { seconds = 0, on = 0, stops = 0, walks = 0, crossings = 0, far = 0 }
	local least = math.huge
	for zone = 1, 18 do
		local valley, line = Valleys.zone(zone)
		for i = 1, 4 do
			local z = line.bottom + 62 + (line.top - 85 - line.bottom - 62) * (i - 0.5) / 4
			local x = if off then (math.random() - 0.5) * 68 else valley.layout.trailX(z) + (math.random() - 0.5) * spread
			local s = roam(valley.layout.toWorld(x, 0, z), 36, body, 400, off)
			least = math.min(least, s.walks)
			for k, v in s :: any do
				(sum :: any)[k] += v
			end
		end
	end
	return sum, least
end
local function show(s: Seen, least: number): string
	return string.format("%.1f%% of the time over the trail, %d of %d walks touch it, %d end on it, at least %d walks each", s.on / s.seconds * 100, s.crossings, s.walks, s.stops, least)
end

local before, l0 = zones(COW, true, 68)
print("      without this: " .. show(before, l0))
local after, l1 = zones(COW, false, 68)
print("      with it, some start on the trail: " .. show(after, l1))
check("hardly ever on it", after.on / after.seconds < 0.01 and after.stops <= 2)
check("and they keep walking", l1 > 25, l1)
herd = true
local busy, l2 = zones(COW, false, 68)
print("      among others: " .. show(busy, l2))
check("also when others cut their walks short", busy.on / busy.seconds < 0.02 and busy.stops <= busy.walks * 0.01 and l2 > 25)
herd = false
local big, l3 = zones(GIANT, false, 68)
print("      giants: " .. show(big, l3))
check("giants too, without getting stuck", big.on / big.seconds < 0.05 and l3 > 15)

-- Back over the trail, when its circle is on the other side.
do
	local valley, line = Valleys.zone(2)
	local z = (line.top + line.bottom) / 2
	local from = valley.layout.toWorld(valley.layout.trailX(z) - 30, 0, z)
	local real = Trails.beside
	Trails.beside = function()
		local to = valley.layout.toWorld(valley.layout.trailX(z) + 30, 0, z)
		return Vector2.new(to.X, to.Z)
	end
	local s = roam(from, 30, COW, 300)
	Trails.beside = real
	check("it goes over the trail once to get back to its circle", s.crossings == 1 and s.stops == 0, s.crossings)
end

-- Where the server puts them.
local wrong, tight = 0, math.huge
for zone = 1, 18 do
	local valley, line = Valleys.zone(zone)
	local L = valley.layout
	for z = line.bottom + 62, line.top - 85 do
		for _, side in { -1, 1 } do
			for _, out in { 0, 1 } do
				local x = Trails.spot(L, z, side, out)
				wrong += if (x - L.trailX(z)) * side < 15 or L.floorDistance(x, z) > -8 then 1 else 0
				tight = math.min(tight, (x - L.trailX(z)) * side)
			end
		end
	end
end
check("spots are beside the trail and on the floor, all the way", wrong == 0, `{wrong}, nearest {math.round(tight)}`)

-- Strays between the farms.
local line = WorldLayout.PATHS[1].points
local on = line[math.floor(#line / 2)]
-- Several of them: how often one goes over it differs a lot from one to the next.
local stray = { walks = 0, crossings = 0, stops = 0 }
local fewest = math.huge
for _ = 1, 20 do
	local s = roam(Vector3.new(on.X, 0, on.Y), 18, COW, 400)
	stray.walks += s.walks
	stray.crossings += s.crossings
	stray.stops += s.stops
	fewest = math.min(fewest, s.walks)
end
check("strays leave the dirt path they stand on, and stay off", stray.stops == 0 and stray.crossings <= stray.walks * 0.08 and fewest > 25, `{stray.crossings} of {stray.walks} walks`)
check("far from any path there is nothing to mind", Trails.near(Vector2.new(5000, 5000), 50) == nil)

if failed > 0 then
	error(failed .. " failed")
end
print("all ok")
