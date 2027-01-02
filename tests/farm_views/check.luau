-- The farm world's layout: is there room for every farm, and can they see each other?
--   lune run tests/farm_views/check.luau [seed] [out.json]
-- Builds the real scenery and village (without the market) and checks that
-- 1. the farms keep apart and stay inside the wall, and each has a path from its gate;
-- 2. little stands between them: rays from each farm to every other one, past the trees and
--    houses. A tree is a trunk with a crown on it;
--    (low scenes fill the land between, World/Village: Village.SCENES);
-- 3. no house is on a farm, on a path or in the way of the chicken race, and the arrows to it
--    and to the bulls can be seen from the spawn.
-- Roblox's own random numbers differ from the ones here, so try a few seeds.
-- With a file name it writes what stands where, to draw a map from. After a change of the layout
-- write tests/long_race/farm.json with it, which the other checks go by.
local fs = require("@lune/fs")
local process = require("@lune/process")
local serde = require("@lune/serde")
local T = require("../village_props/world")
local Vector3, CFrame = T.Vector3, T.CFrame

T.seed = tonumber(process.args[1]) or 0
local failed = 0
local function check(ok: boolean, what: string)
	print((if ok then "ok    " else "FAIL  ") .. what)
	if not ok then
		failed += 1
	end
end

for _, name in { "Props", "Buildings", "Flowers", "Trees", "Bushes", "Rocks", "Lamps", "Grass" } do
	local into = T.category(name)
	for _, file in fs.readDir("assets/" .. name) do
		if string.match(file, "%.glb$") and not string.match(file, "^FarmPack_") then
			for model, parts in T.readGlb("assets/" .. name .. "/" .. file) do
				T.template(into, model, parts)
			end
		end
	end
end
local world = T.Instance.new("Folder")
world.Name = "World"
world.Parent = T.place
local shared = T.replicated.Shared
local WL = T.load(shared.Config.WorldLayout)
local Course = T.load(shared.Training.LongCourse)
local Training = T.load(shared.Config.TrainingLayout)
local Nature = T.load(T.node("src/server/World/Nature"))
Nature.build(world)
T.load(T.node("src/server/World/Village")).build(world)

-- What stands there ----------------------------------------------------------------------
type Item = { folder: string, name: string, box: any, size: any, pivot: any }
local items: { Item } = {}
for _, place in { world.Nature, world.Village } do
	for _, folder in place:GetChildren() do
		if folder.Name ~= "Grass" and folder.Name ~= "Boundary" and (folder.Name ~= "Flowers" or place.Name == "Village") then
			for _, m in folder:GetChildren() do
				if m:IsA("Model") then
					local box, size = m:GetBoundingBox()
					table.insert(items, { folder = place.Name .. "." .. folder.Name, name = m.Name, box = box, size = size, pivot = T.getPivot(m), tree = m:GetAttribute("AssetCategory") == "Trees" })
				end
			end
		end
	end
end
local s = Nature.stats
print(string.format("      %d farms, %d trees, %d bushes, %d rocks, %d flowers", WL.PLOT_COUNT, s.trees, s.bushes, s.rocks, s.flowers))

-- 1. -------------------------------------------------------------------------------------
local HALF = WL.PLOT_MAX_SIZE / 2
local apart, out, gates = math.huge, 0, 0
for _, plot in WL.PLOTS do
	for u = -HALF, HALF, 16 do
		for _, edge in { { u, -HALF }, { u, HALF }, { -HALF, u }, { HALF, u } } do
			local p = plot.cframe:PointToWorldSpace(Vector3.new(edge[1], 0, edge[2]))
			out = math.max(out, p.Magnitude)
			for _, other in WL.PLOTS do
				if other ~= plot then
					local q = other.cframe:PointToObjectSpace(p)
					apart = math.min(apart, Vector3.new(math.max(math.abs(q.X) - HALF, 0), 0, math.max(math.abs(q.Z) - HALF, 0)).Magnitude)
				end
			end
		end
	end
	local gate = (plot.cframe * CFrame.new(0, 0, -HALF - 26)).Position
	for _, path in WL.PATHS do
		if path.plot == plot.id and (path.points[1] - T.env.Vector2.new(gate.X, gate.Z)).Magnitude < 1 then
			gates += 1
		end
	end
end
check(WL.PLOT_COUNT == 7, "there are seven farms")
check(apart > 75, string.format("two farms are at least %.0f studs apart", apart))
check(out < WL.BOUNDARY_RADIUS - 60, string.format("they reach %.0f studs from the middle, the wall is at %d", out, WL.BOUNDARY_RADIUS))
check(gates == WL.PLOT_COUNT, "a path starts at every gate")

-- 2. -------------------------------------------------------------------------------------
-- Does a ray from a to b pass through this one?
local function blocks(item, a, b): boolean
	local flat = Vector3.new(1, 0, 1)
	local centre = item.box.Position
	local along = (b - a) * flat
	local len = along.Magnitude
	local t0 = ((centre - a) * flat):Dot(along) / (len * len)
	if t0 <= 0 or t0 >= 1 then
		return false
	end
	local reach = math.max(item.size.X, item.size.Z)
	local miss = (a + (b - a) * t0 - centre) * flat
	if miss.Magnitude > reach then
		return false
	end
	local y = a.Y + (b.Y - a.Y) * t0
	local foot = centre.Y - item.size.Y / 2
	if y > foot + item.size.Y then
		return false
	end
	if item.tree then
		return miss.Magnitude < (if y > foot + item.size.Y * (if string.find(item.name, "Birch") then 0.45 else 0.35) then reach * 0.42 else 1.2)
	end
	for i = -6, 6 do
		local p = item.box:PointToObjectSpace(a + (b - a) * math.clamp(t0 + i / 6 * reach / len, 0, 1))
		if math.abs(p.X) < item.size.X / 2 and math.abs(p.Z) < item.size.Z / 2 then
			return true
		end
	end
	return false
end
local tall = {}
for _, item in items do
	if item.size.Y > 5 and (item.tree or item.folder == "Village.Buildings" or item.folder == "Nature.Bushes") then
		table.insert(tall, item)
	end
end
local rays, stopped, worst, by = 0, 0, 0, {}
for _, from in WL.PLOTS do
	for _, to in WL.PLOTS do
		if from ~= to then
			local n, hit = 0, 0
			for _, eye in { { 0, -HALF - 6 }, { 0, 0 }, { -70, -60 }, { 70, -60 } } do
				local a = (from.cframe * CFrame.new(eye[1], 9, eye[2])).Position
				for x = -90, 90, 30 do
					for _, y in { 5, 14 } do
						local b = (to.cframe * CFrame.new(x, y, 0)).Position
						local seen = {}
						for _, item in tall do
							if blocks(item, a, b) then
								seen[if item.tree then "trees" elseif item.folder == "Village.Buildings" then "houses" else "bushes"] = true
							end
						end
						n += 1
						if next(seen) then
							hit += 1
						end
						for kind in seen do
							by[kind] = (by[kind] or 0) + 1
						end
					end
				end
			end
			rays += n
			stopped += hit
			worst = math.max(worst, hit / n)
		end
	end
end
local share = stopped / rays
check(share < 0.17, string.format("%.0f%% of the views from farm to farm are blocked, at most %.0f%% between two of them (trees %.0f%%, houses %.0f%%, bushes %.0f%%)",
	share * 100, worst * 100, (by.trees or 0) / rays * 100, (by.houses or 0) / rays * 100, (by.bushes or 0) / rays * 100))

-- 3. -------------------------------------------------------------------------------------
local houses, onFarm, onPath, onCourse = 0, math.huge, math.huge, math.huge
for _, item in items do
	if item.folder == "Village.Buildings" then
		houses += 1
		for u = -0.5, 0.5, 0.125 do
			for _, edge in { { u, -0.5 }, { u, 0.5 }, { -0.5, u }, { 0.5, u } } do
				local p = item.box:PointToWorldSpace(Vector3.new(edge[1] * item.size.X, 0, edge[2] * item.size.Z))
				onFarm = math.min(onFarm, (WL.distanceToPlot(p.X, p.Z)))
				onPath = math.min(onPath, WL.distanceToPath(p.X, p.Z))
				local _, offset = Course.nearest(p.X, p.Z)
				onCourse = math.min(onCourse, math.abs(offset))
			end
		end
	end
end
check(houses == 13, houses .. " houses")
check(onFarm > 5 and onPath > 3 and onCourse > Training.RAIL_OFFSET + 3, string.format("they are %.1f studs from a farm, %.1f from a path and %.1f from the middle of the race's course", onFarm, onPath, onCourse))
local scenes = world.Village:GetAttribute("Scenes")
check(scenes >= 36, scenes .. " little scenes between the market and the farms")
-- Every path has a signpost at the market, and one that is missing from a baked world goes up.
do
	local Village = T.load(T.node("src/server/World/Village"))
	local function posts()
		local out = {}
		for _, sign in world.Village.Signposts:GetChildren() do
			if sign.Name == "Signpost" then
				table.insert(out, sign)
			end
		end
		return out
	end
	check(#posts() == WL.PLOT_COUNT, #posts() .. " signposts at the market, one for each farm")
	check(Village.ensureSignposts(world) == 0, "none of them is missing")
	for _, path in WL.PATHS do
		local last, mine, near = path.points[#path.points], nil, math.huge
		for _, sign in posts() do
			local p = sign:GetPivot().Position
			local d = (Vector3.new(p.X, 0, p.Z) - Vector3.new(last.X, 0, last.Y)).Magnitude
			if d < near then
				mine, near = sign, d
			end
		end
		mine:Destroy()
		local put = Village.ensureSignposts(world)
		local at = nil
		for _, sign in posts() do
			at = if sign:GetPivot().Position ~= nil then sign:GetPivot().Position else at
		end
		check(put == 1 and #posts() == WL.PLOT_COUNT, string.format("farm %d's goes up again, %.0f studs from the lane's middle, at %.0f, %.0f", path.plot, (at * Vector3.new(1, 0, 1)).Magnitude, at.X, at.Z))
	end
end
local up = Vector3.new(0, 6, 0)
for what, view in { ["the chicken run"] = { WL.CHICKEN_RUN_SIGNS[1], WL.SPAWN_CFRAME.Position + up }, ["the bucking bulls"] = { WL.BULL_SIGNS[1], WL.SPAWN_CAMERA + up } } do
	local sign, spawn = view[1], view[2]
	local at, near = Vector3.new(sign.x, 6, sign.z), math.huge
	for _, item in items do
		if item.size.Y > 4 then
			for t = 0, 1, 0.05 do
				local p = item.box:PointToObjectSpace(spawn:Lerp(at, t))
				near = math.min(near, Vector3.new(math.max(math.abs(p.X) - item.size.X / 2, 0), 0, math.max(math.abs(p.Z) - item.size.Z / 2, 0)).Magnitude)
			end
		end
	end
	check(near > 2, string.format("nothing tall within %.1f studs of the view from the spawn to the arrow to %s", near, what))
end

local out_ = process.args[2]
local function row(item): { any }
	local _, turn = item.box:ToOrientation()
	local _, pivotTurn = item.pivot:ToOrientation()
	local p, q = item.pivot.Position, item.box.Position
	local r = { item.folder, item.name, p.X, p.Z, q.X, q.Z, item.size.X, item.size.Y, item.size.Z, math.deg(turn), math.deg(pivotTurn), p.Y + 2 }
	for i = 3, #r do
		r[i] = math.round(r[i] * 10) / 10
	end
	return r
end
if out_ and string.match(out_, "farm%.json$") then
	local rows = {}
	for _, item in items do
		local at, near = item.box.Position, item.folder == "Village.Buildings" or item.folder == "Village.Gates"
		for s = 0, Course.LOOP, 10 do
			near = near or ((Course.at(s).Position - at) * Vector3.new(1, 0, 1)).Magnitude < 60
		end
		if near then
			table.insert(rows, serde.encode("json", row(item)))
		end
	end
	fs.writeFile(out_, '{"about":"What stands within 60 studs of the course, and every house and gate. Written by tests/farm_views/check.luau. Folder, name, pivot x z, middle x z, size x y z, turn of the box, turn of the pivot, pivot y.",\n"items":[\n'
		.. table.concat(rows, ",\n") .. "\n]}\n")
elseif out_ then
	local plots, paths, list = {}, {}, {}
	for _, item in items do
		table.insert(list, row(item))
	end
	for _, plot in WL.PLOTS do
		table.insert(plots, { plot.center.X, plot.center.Z, plot.yaw })
	end
	for _, path in WL.PATHS do
		local pts = {}
		for _, p in path.points do
			table.insert(pts, { p.X, p.Y })
		end
		table.insert(paths, pts)
	end
	fs.writeFile(out_, serde.encode("json", { items = list, plots = plots, paths = paths }))
end
print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
