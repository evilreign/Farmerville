-- Animals keep off the paths of a farm: the real FarmAnimalService on a pretend server
-- (tests/leaving/server.luau), and PathGround by itself.
--   lune run tests/path_animals/check.luau
local serde = require("@lune/serde")
local roblox = require("@lune/roblox")
local World = require("../leaving/server")
local Vector2 = roblox.Vector2

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local HALF = 40 -- the pen is square, round (0, 0)

-- `size` of each animal at its place, in a pen with those paths. What they did in `seconds`.
local function farm(faces: { any }?, animals: { { number } }, seconds: number): any
	local store = World.newStore()
	local first = World.newServer(store).PlayerData
	local data = first.defaultData()
	data.landTier, data.barnTier = 5, 1
	data.barn = { x = 0, z = 75, yaw = 0 }
	for i, one in animals do
		table.insert(data.animals, { uid = "a" .. i, variant = "Pig_Pink", size = one[3], name = "a" .. i, water = 1e6, food = 1e6, grow = 10, placed = { x = one[1], z = one[2], yaw = i } })
	end
	store.saved.u_1 = serde.encode("json", first.serialize(data))
	local server = World.newServer(store)
	server.run("src/shared/AnimalNav").body = function(model)
		local size = model:GetAttribute("Size")
		return { side = 0.8 * size + 0.7, spine = 1.2 * size, height = 2 * size }
	end
	local v = Vector2.new
	local corners = { v(-HALF, -HALF), v(HALF, -HALF), v(HALF, HALF), v(-HALF, HALF) }
	local fences = {}
	for i, a in corners do
		table.insert(fences, { id = "f" .. i, a = a, b = corners[i % 4 + 1], tier = 99 })
	end
	server.PlotService.fencesOf = function()
		return fences
	end
	local pens = nil
	server.PlotService.pensOf = function(player)
		local plot = server.plots[player]
		pens = pens or plot and server.run("src/shared/FarmPens").build(fences, plot.data.barn, server.run("src/shared/Config/Progression").BARN_TIERS[1])
		return pens
	end
	server.PlotService.penAt = function(_, x, z)
		return if math.abs(x) < HALF and math.abs(z) < HALF then { key = "pen", area = 4 * HALF * HALF } else nil
	end
	local paved = if faces then { low = faces, loft = {} } else nil
	server.PlotService.pathsOf = function()
		return paved
	end
	local PathGround = server.run("src/shared/PathGround")
	local ground = PathGround.new(faces or {})
	local Animals = server.Animals
	local out = { legs = 0, over = 0, stops = 0, fast = 0, slow = 0, rested = 0, longest = 0, moved = {}, server = server }
	local moveTo = Animals.moveTo
	local seen = {}
	Animals.moveTo = function(model, target, gait, speed, back)
		local uid = model:GetAttribute("AnimalUid")
		local cf = server.plots[server.player].info.cframe
		local from, to = cf:PointToObjectSpace(Animals.currentCFrame(model).Position), cf:PointToObjectSpace(target)
		local a, b = v(from.X, from.Z), v(to.X, to.Z)
		local d = b - a
		if d.Magnitude > 1 then
			local s = seen[uid]
			if s and s.on then
				local waited = World.now() - s.at
				out.rested += waited
				out.longest = math.max(out.longest, waited)
			end
			local size = model:GetAttribute("Size")
			local h = math.atan2(d.Y, d.X)
			local on = PathGround.on(ground, b, h, { side = 0.8 * size, spine = 1.2 * size })
			seen[uid] = { on = on, at = World.now() + d.Magnitude / speed }
			out.legs += 1
			out.moved[uid] = (out.moved[uid] or 0) + 1
			out.stops += if on then 1 else 0
			if PathGround.on(ground, (a + b) / 2, h, { side = 0, spine = d.Magnitude / 2 }) then
				out.over += 1
				local walk = Animals.pace("Pig", "Walk", size)
				if speed > walk * 1.4 then
					out.fast += 1
				else
					out.slow += 1
				end
			end
		end
		return moveTo(model, target, gait, speed, back)
	end
	server.player = server.join(1)
	local start = os.clock()
	World.run(seconds)
	out.took = os.clock() - start
	server.close(true)
	return out
end
local function show(o: any): string
	return `{o.legs} walks, {o.over} over a path, {o.stops} stop on one, {o.fast} fast {o.slow} slow, longest rest there {math.round(o.longest * 10) / 10} s, {math.round(o.took * 1000)} ms`
end
local function all(o: any, count: number, least: number): boolean
	for i = 1, count do
		if (o.moved["a" .. i] or 0) < least then
			return false
		end
	end
	return true
end

local Faces, tiles = nil, nil
do
	local server = World.newServer(World.newStore())
	Faces = server.run("src/shared/PathFaces")
	tiles = function(x1, z1, x2, z2)
		local list = {}
		for x = x1, x2, 8 do
			for z = z1, z2, 8 do
				table.insert(list, Faces.square(x, z, 0, 8, 8))
			end
		end
		return list
	end
	local G = server.run("src/shared/PathGround")
	local road = G.new(tiles(20, -40, 20, 40)) -- from x = 16 to 24
	local body = { side = 1, spine = 2 }
	local p, o = Vector2.new(5, 0), Vector2.zero
	local t, cut = G.leg(road, p, 0, 8, 30, body, false)
	check("a short walk stays as it is", t == 8 and not cut, t)
	t, cut = G.leg(road, p, 0, 15, 30, body, false)
	check("it stops before the path", t and t > 8 and t <= 9 and cut, t)
	local crosses
	t, cut, crosses = G.leg(road, p, 0, 15, 30, body, true)
	check("or goes on to the far side", t and t >= 21 and t < 22.5 and not cut and crosses, t)
	t = G.leg(road, p, 0, 15, 20, body, true)
	check("not if that is too far", t and t <= 9, t)
	t, cut, crosses = G.leg(road, Vector2.new(20, 0), 0, 3, 30, body, false)
	check("it leaves the path it is on", t and t >= 6 and t < 7.5 and crosses, t)
	check("nowhere to go", (G.leg(G.new(tiles(-40, -40, 40, 40)), o, 0, 10, 20, body, true)) == nil)
	check("far from any path", not G.near(road, Vector2.new(-60, 0), 30) and G.near(road, o, 30))
end

local herd = {}
for i = 1, 10 do
	table.insert(herd, { -30 + (i % 5) * 7, -20 + i * 4, 1 })
end
local MINUTES = 20 * 60
local cross = tiles(4, -36, 4, 36)
local before = farm(nil, herd, MINUTES)
print("      no paths: " .. show(before))
local road = farm(cross, herd, MINUTES)
print("      a path through the pen: " .. show(road))
check("they hardly ever stop on it", road.stops <= road.legs * 0.01, road.stops)
check("some still cross, quickly", road.fast > 20 and road.slow <= road.fast * 0.05, `{road.fast}, {road.slow}`)
check("all keep walking", all(road, 10, 25))

local on = farm(cross, { { 4, -20, 1 }, { 4, 0, 1 }, { 4, 20, 1 } }, 20)
check("those that are on it when the farm loads walk off", all(on, 3, 1) and on.stops == 0, show(on))

local paved = farm(tiles(-36, -36, 36, 36), herd, MINUTES)
print("      all path: " .. show(paved))
check("in a pen that is all path they live as before", all(paved, 10, 25) and paved.legs < before.legs * 1.3 and paved.fast < paved.legs * 0.1)
check("and rest there", paved.longest > 5)

local yard = farm(tiles(-28, -28, 28, 28), herd, MINUTES)
print("      a wide yard with grass round it: " .. show(yard))
check("they get off a wide yard", yard.stops < yard.legs * 0.35 and all(yard, 10, 20), yard.stops)

local big = farm(cross, { { -20, -10, 5 }, { -20, 15, 5 } }, MINUTES)
print("      very large animals: " .. show(big))
check("they don't stop on it either and don't get stuck", big.stops <= big.legs * 0.05 and all(big, 2, 25), big.stops)

for _, one in World.errors do
	check("no errors", false, one)
end
if failed > 0 then
	error(failed .. " failed")
end
print("all ok")
