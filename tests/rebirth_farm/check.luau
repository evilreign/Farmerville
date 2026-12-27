-- The land and barn that come with rebirths (Progression.REBIRTH_TIERS, PlotService.growForRebirths).
--   lune run tests/rebirth_farm/check.luau [rebirths]    only farms that had that many before (quicker)
-- 1. Every barn in the table has the land it needs, and nothing ever gets smaller.
-- 2. A save grows to its rebirths, wherever its barn stands, and what stands in and around the
--    barn goes with its walls: nothing in a wall, off the land, in another thing or gone, and
--    pens, animals, stacks and paths stay as they were (BarnGrowth). A farm whose barn grew over
--    things before that was there is put right (PlotService.repairBarn), and only once.
-- 3. Who has more than their rebirths give keeps it, and with BY_REBIRTH off nothing grows.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Stands for anything the server needs that these checks don't.
local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
})

-- The shared modules are real, except what builds models; a path stands for a ModuleScript.
local function isReal(path: string): boolean
	if string.match(path, "^src/shared/Models") or string.match(path, "^src/shared/Util/") then
		return false
	end
	return string.match(path, "^src/shared/") ~= nil or string.match(path, "PlotService$") ~= nil
end
local handlers: { [string]: (any, any) -> any } = {}
local guid = 0
local loaded: { [string]: any } = {
	["src/server/Services/Net"] = setmetatable({
		register = function(action, handler)
			handlers[action] = handler
		end,
		fail = function(message)
			return { ok = false, error = message }
		end,
	}, { __index = anything }),
}
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "FindFirstChild" then
				return function() end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/[^/]+$") :: string else path .. "/" .. key)
		end,
	})
end
local function load(path: string): any
	if loaded[path] == nil then
		if not isReal(path) then
			return anything
		end
		loaded[path] = luau.load(luau.compile(fs.readFile(path .. ".luau")), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					if name == "HttpService" then
						return { GenerateGUID = function()
							guid += 1
							return string.format("%010d", guid)
						end }
					end
					return if name == "ReplicatedStorage" then { Shared = node("src/shared") } else anything
				end },
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				warn = function(...)
					check("no warnings", false, table.concat({ ... }, " "))
				end,
				Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3,
				Enum = roblox.Enum, Instance = { new = function()
					return anything
				end },
				Random = anything, RaycastParams = anything, OverlapParams = anything, workspace = anything, task = anything, Font = anything,
			},
		})()
	end
	return loaded[path]
end

local Progression = load("src/shared/Config/Progression")
local PlotService = load("src/server/Services/PlotService")
local TIERS = Progression.REBIRTH_TIERS
local LAST = #TIERS

local before = { land = 1, barn = 1 }
for rebirths = 0, LAST do
	local tier = TIERS[rebirths]
	local size = Progression.LAND_TIERS[tier.land].size
	check(
		string.format("%d rebirths: %d x %d, %s", rebirths, size, size, Progression.BARN_TIERS[tier.barn].name),
		Progression.BARN_TIERS[tier.barn].minLandTier <= tier.land and tier.land >= before.land and tier.barn >= before.barn
	)
	before = tier
end
check("the last one is the best there is", before.land == #Progression.LAND_TIERS and before.barn == #Progression.BARN_TIERS)

local function fits(data: any): boolean
	local size = Progression.barnFootprint(Progression.BARN_TIERS[data.barnTier])
	return PlotService.footprintInside(Progression.LAND_TIERS[data.landTier].size / 2, data.barn.x, data.barn.z, 0, size.X, size.Y)
end

---------------------------------------------------------------------------
-- What stands in and around the barn goes with it (BarnGrowth). Farms are made up here the
-- way players build them, for every way through the table.
---------------------------------------------------------------------------
local BarnPen = load("src/shared/BarnPen")
local BarnWalls = load("src/shared/BarnWalls")
local FarmPens = load("src/shared/FarmPens")
local FenceGraph = load("src/shared/FenceGraph")
local PathLayers = load("src/shared/PathLayers")
local Catalog = load("src/shared/Config/Catalog")
local V2 = roblox.Vector2

local function corner(rec: any): (number, number, number, number) -- middle and half size, unturned things only
	local size = Catalog.get(rec.id).size
	local turned = math.abs(math.sin(rec.yaw)) > 0.5
	return rec.x, rec.z, (if turned then size.Z else size.X) / 2, (if turned then size.X else size.Z) / 2
end

-- How far two unturned things are in each other.
local function overlap(a: any, b: any): number
	if a.len or b.len or PathLayers.isPath(a.id) or PathLayers.isPath(b.id) then
		return 0
	end
	local ah, bh = Catalog.get(a.id).size.Y, Catalog.get(b.id).size.Y
	if a.y + ah < b.y + 0.1 or b.y + bh < a.y + 0.1 then
		return 0
	end
	local ax, az, aw, ad = corner(a)
	local bx, bz, bw, bd = corner(b)
	return math.max(math.min(aw + bw - math.abs(ax - bx), ad + bd - math.abs(az - bz)), 0)
end

local function builder(landTier: number, barnTier: number, barn: any)
	local self = { data = { landTier = landTier, barnTier = barnTier, barn = barn, items = {}, animals = {}, inventory = {}, feedOpen = {}, rebirths = 0 } }
	local tier = Progression.BARN_TIERS[barnTier]
	local half = Progression.LAND_TIERS[landTier].size / 2
	local count = 0
	self.tier, self.half = tier, half
	-- Building coordinates to the plot.
	function self.at(x: number, z: number)
		return BarnPen.fromBuilding(barn, tier, V2.new(x, z))
	end
	function self.put(id: string, x: number, z: number, y: number?, yaw: number?, free: boolean?): any
		local p = self.at(x, z)
		count += 1
		local rec = { uid = "i" .. count, id = id, x = p.X, y = y or 0, z = p.Y, yaw = yaw or 0 } :: any
		local _, _, w, d = corner(rec)
		if math.abs(rec.x) + w > half or math.abs(rec.z) + d > half or BarnWalls.blocks(barn, tier, rec) then
			return nil
		end
		if not free then
			for _, other in self.data.items do
				if overlap(rec, other) > 0.01 then
					return nil
				end
			end
		end
		table.insert(self.data.items, rec)
		return rec
	end
	-- A fence through these points (building coordinates), in sections.
	function self.fence(points: { { number } }): boolean
		local new = {}
		for i = 2, #points do
			local a, b = self.at(points[i - 1][1], points[i - 1][2]), self.at(points[i][1], points[i][2])
			local n = math.ceil((b - a).Magnitude / 8 - 1e-3)
			for k = 1, n do
				local p, q = a:Lerp(b, (k - 1) / n), a:Lerp(b, k / n)
				if math.max(math.abs(p.X), math.abs(p.Y), math.abs(q.X), math.abs(q.Y)) > half - 0.6 or BarnWalls.blocksRun(barn, tier, p, q) then
					return false
				end
				local way, m = q - p, (p + q) / 2
				count += 1
				table.insert(new, { uid = "f" .. count, id = "fence_t2", x = m.X, y = 0, z = m.Y, yaw = math.atan2(-way.Y, way.X), len = way.Magnitude })
			end
		end
		table.move(new, 1, #new, #self.data.items + 1, self.data.items)
		return true
	end
	function self.animal(x: number, z: number, up: boolean?)
		local p = self.at(x, z)
		table.insert(self.data.animals, { placed = { x = p.X, z = p.Y, yaw = 0, up = up } })
	end
	return self
end

local function farmOf(data: any): any
	local segments = {}
	for _, rec in data.items do
		if rec.len then
			local a, b = PlotService.fenceEnds(rec)
			table.insert(segments, { id = rec.uid, a = a, b = b, tier = 2 })
		end
	end
	return FarmPens.build(segments, data.barn, Progression.BARN_TIERS[data.barnTier])
end

local function copy(value: any): any
	if type(value) ~= "table" then
		return value
	end
	local out = {}
	for k, v in value do
		out[k] = copy(v)
	end
	return out
end

local function total(data: any): { [string]: number }
	local n = {}
	for _, rec in data.items do
		n[rec.id] = (n[rec.id] or 0) + 1
	end
	for id, count in data.inventory do
		n[id] = (n[id] or 0) + count
	end
	return n
end

local only = tonumber(process.args[1])
local handedBack, farms, problems = 0, 0, {}
local seen = {}
local function problem(name: string, what: string)
	if not seen[name .. what] then
		seen[name .. what] = true
		table.insert(problems, name .. ": " .. what)
	end
end

-- Grows a farm and looks for everything that may not happen. Returns the records before and
-- after by uid.
local function grow(name: string, farm: any, to: number, mayLose: boolean?): (any, any, any)
	local data = farm.data
	local was = copy(data)
	local before, stoodAt = farmOf(was), {}
	for _, rec in was.items do
		stoodAt[rec.uid] = rec
	end
	data.rebirths = to
	local _, growth = PlotService.growForRebirths(data)
	farms += 1
	local tier, half = Progression.BARN_TIERS[data.barnTier], Progression.LAND_TIERS[data.landTier].size / 2
	local after, now = farmOf(data), {}
	if not growth then
		return stoodAt, stoodAt, growth
	end
	if not fits(data) then
		problem(name, "the barn doesn't fit")
	end
	local had, has = total(was), total(data)
	for id, n in had do
		if (has[id] or 0) < n then
			problem(name, id .. " is gone")
		end
	end
	for _, rec in data.items do
		if now[rec.uid] then
			problem(name, "two have one uid")
		end
		now[rec.uid] = rec
	end
	handedBack += #growth.stored
	if #growth.stored > 0 and not mayLose then
		problem(name, #growth.stored .. " went back to the inventory, such as " .. growth.stored[1].id)
	end
	for _, rec in data.items do
		local old = stoodAt[rec.uid]
		if BarnWalls.blocks(data.barn, tier, rec) then
			problem(name, rec.id .. " is in a wall")
		end
		local size = Catalog.get(rec.id).size
		if not PlotService.footprintInside(half + 0.5, rec.x, rec.z, rec.yaw, rec.len or size.X, if rec.len then 1.2 else size.Z) then
			problem(name, rec.id .. " is outside the land")
		end
		if old and not old.len and not PathLayers.isPath(rec.id) then
			local function floor(r, d)
				local t = Progression.BARN_TIERS[d.barnTier]
				return if r.y >= t.groundHeight - 1 then "loft" elseif BarnPen.covers(d.barn, t, r.x, r.z) then "barn" else "grass"
			end
			local f = floor(old, was)
			if f ~= floor(rec, data) then
				problem(name, rec.id .. " went from the " .. f .. " to the " .. floor(rec, data))
			end
			local up = if f == "loft" then tier.groundHeight - Progression.BARN_TIERS[was.barnTier].groundHeight else 0
			if math.abs(rec.y - old.y - up) > 0.17 then
				problem(name, rec.id .. " has the wrong height")
			end
			if f == "grass" and (FenceGraph.enclosureAt(before.graph, old.x, old.z) == nil) ~= (FenceGraph.enclosureAt(after.graph, rec.x, rec.z) == nil) then
				problem(name, rec.id .. " left its pen, or came into one")
			end
		end
	end
	for i, a in data.items do
		for j = i + 1, #data.items do
			local b = data.items[j]
			local p, q = stoodAt[a.uid], stoodAt[b.uid]
			if overlap(a, b) > 0.16 + (if p and q then overlap(p, q) else 0) then
				problem(name, a.id .. " and " .. b.id .. " are in each other")
			end
		end
	end
	if #growth.stored == 0 then
		for _, rec in was.items do
			if rec.len and FarmPens.ofFence(before, rec.uid).enclosed and not FarmPens.ofFence(after, rec.uid).enclosed then
				problem(name, "a pen is open")
			end
		end
		for door in before.open do
			if not after.open[door] then
				problem(name, "the pen at the door " .. door .. " isn't joined to the barn any more")
			end
		end
	end
	for i, animal in data.animals do
		local p, q = was.animals[i].placed, animal.placed
		local a, b = FarmPens.at(before, p.x, p.z), FarmPens.at(after, q.x, q.z)
		if (a == nil) ~= (b == nil) or (a and b and (a.inside ~= b.inside or (a.yard > 0) ~= (b.yard > 0))) then
			problem(name, "an animal isn't in its pen any more")
		end
	end
	return stoodAt, now, growth
end

local function each(run: (from: number, to: number, make: () -> any, where: string) -> ())
	for from = 0, LAST - 1 do
		for to = from + 1, if only == nil or only == from then LAST else -1 do
			for spot = 0, 5 do
				local tier = TIERS[from]
				local size = Progression.barnFootprint(Progression.BARN_TIERS[tier.barn])
				local half = Progression.LAND_TIERS[tier.land].size / 2
				run(from, to, function()
					local barn = { x = 0, z = half - 6 - size.Y / 2, yaw = 0 } -- where every barn is
					if spot > 0 then -- one that was moved before that was turned off
						local sx, sz = ({ 0, -1, 1, -1, 1 })[spot], ({ 0, -1, -1, 1, 1 })[spot]
						barn = { x = sx * (half - size.X / 2), z = sz * (half - size.Y / 2), yaw = 0 }
					end
					return builder(tier.land, tier.barn, barn)
				end, string.format("%d to %d, spot %d", from, to, spot))
			end
		end
	end
end

local BALE, TROUGH = "deco_hay_bale", "trough_plastic"
local started = os.clock()
each(function(from, to, make, where)
	local farm = make()
	local W, D = farm.tier.width / 2, farm.tier.depth / 2
	local G = farm.tier.groundHeight
	local grown = Progression.BARN_TIERS[TIERS[to].barn]
	local dW, dD = grown.width / 2 - W, grown.depth / 2 - D
	local mid = function(data)
		return BarnPen.centre(data.barn, Progression.BARN_TIERS[data.barnTier])
	end

	-- Things right at each wall, on both sides, keep their distance to it.
	local at = {
		{ farm.put(TROUGH, W + 1.55, D - 6, 0, math.pi / 2), 1, nil },
		{ farm.put(TROUGH, -W - 1.55, 0, 0, math.pi / 2), -1, nil },
		{ farm.put(TROUGH, -W + 5, -D - 1.55), nil, -1 },
		{ farm.put(TROUGH, -W + 5, D + 1.55), nil, 1 },
		{ farm.put(TROUGH, W - 2.55, 2, 0.4, math.pi / 2), 1, nil },
		{ farm.put(TROUGH, W - 5, D - 2.55, 0.4), nil, 1 },
		{ farm.put(TROUGH, W - 2.55, -2, G, math.pi / 2), 1, nil },
	}
	farm.put(TROUGH, 0, 0, 0.4)
	farm.animal(1, 5)
	farm.animal(W - 6, 5, true)
	local centre = mid(farm.data)
	local was, now = grow("at the walls, " .. where, farm, to)
	local moved = mid(farm.data) - centre
	for i, entry in at do
		local rec = entry[1]
		if rec and now[rec.uid] then
			local d = V2.new(now[rec.uid].x - was[rec.uid].x, now[rec.uid].z - was[rec.uid].z) - moved
			if (entry[2] and math.abs(d.X - entry[2] * dW) > 0.01) or (entry[3] and math.abs(d.Y - entry[3] * dD) > 0.01) then
				problem("at the walls, " .. where, "thing " .. i .. " isn't at its wall")
			end
		end
	end

	-- Pens at the side door, at the front door, round a corner, and all round the barn.
	local door = BarnPen.doors(farm.data.barn, farm.tier)[3]
	local s = BarnPen.toBuilding(farm.data.barn, farm.tier, door.centre.X, door.centre.Y).Y
	local front = BarnPen.doors(farm.data.barn, farm.tier)[1].half
	local porch = if farm.tier.tier >= 9 then front * 2 + 1.5 else 0
	local f = math.max(front, porch) + 0.6
	local pens = {
		side = { { W, s - 5 }, { W + 14, s - 5 }, { W + 14, s + 6 }, { W, s + 6 } },
		front = { { -f, -D }, { -f, -D - 10 }, { f, -D - 10 }, { f, -D } },
		corner = { { f, -D }, { f, -D - 9 }, { W + 11, -D - 9 }, { W + 11, s + 6 }, { W, s + 6 } },
		around = { { -W - 5, -D - 5 }, { W + 9, -D - 5 }, { W + 9, D + 5 }, { -W - 5, D + 5 }, { -W - 5, -D - 5 } },
		halfway = { { -f, -D }, { -f, -D - 9 }, { W + 12, -D - 9 }, { W + 12, D + 4 }, { 4, D + 4 }, { 4, D } },
		slanted = { { W, s - 6 }, { W + 12, s - 10 }, { W + 16, s + 10 }, { W, s + 7 } },
	}
	for name, points in pens do
		farm = make()
		if farm.fence(points) then
			if name == "around" then
				farm.put(TROUGH, 0, -D - 2.8)
				farm.put(TROUGH, W + 2, D + 2.8)
			elseif name == "front" then
				farm.put(TROUGH, 0, -D - 7)
				farm.animal(0, -D - 4)
			else
				farm.put(TROUGH, W + 8, s, 0, math.pi / 2)
				farm.animal(W + 4, s + 2)
			end
			farm.put(TROUGH, W + 20, s)
			grow("pen " .. name .. ", " .. where, farm, to)
		end
	end

	-- Two pens that share a fence, one of them at the barn, and a fence round all of the land.
	farm = make()
	local ring = farm.half - 2
	local c = mid(farm.data)
	farm.fence({ { -ring - c.X, -ring - c.Y }, { ring - c.X, -ring - c.Y }, { ring - c.X, ring - c.Y }, { -ring - c.X, ring - c.Y }, { -ring - c.X, -ring - c.Y } })
	if farm.fence(pens.side) then
		farm.fence({ { W + 14, s - 5 }, { W + 24, s - 5 }, { W + 24, s + 6 }, { W + 14, s + 6 } })
		farm.put(TROUGH, W + 19, s)
		farm.animal(W + 19, s + 2)
	end
	farm.put(TROUGH, 0, -D - 5)
	grow("ring, " .. where, farm, to)

	-- Stalls in the barn, bales on each other up in the loft, a path all round with a lamp on it.
	farm = make()
	farm.fence({ { W - 1, 3 }, { W - 9, 3 }, { W - 9, 11 }, { W - 1, 11 } })
	farm.put(TROUGH, W - 5, 6, 0.4)
	farm.animal(W - 5, 9)
	for i = 0, 2 do
		farm.put(BALE, W - 6 - i * Catalog.get(BALE).size.X, -D + 6, G)
	end
	farm.put(BALE, W - 6, -D + 6, G + Catalog.get(BALE).size.Y, 0)
	local tiles = {}
	local x0, z0 = W + 4, D + 4
	local nx, nz = math.ceil(2 * x0 / 8), math.ceil(2 * z0 / 8)
	for i = 0, nx do
		table.insert(tiles, farm.put("path_dirt", -x0 + i * 2 * x0 / nx, -z0))
		table.insert(tiles, farm.put("path_dirt", -x0 + i * 2 * x0 / nx, z0))
	end
	for i = 1, nz - 1 do
		table.insert(tiles, farm.put("path_dirt", -x0, -z0 + i * 2 * z0 / nz))
		table.insert(tiles, farm.put("path_dirt", x0, -z0 + i * 2 * z0 / nz))
	end
	local lamp = farm.put(TROUGH, 0, -z0, 0.16)
	local whole = #tiles == 2 * (nx + 1) + 2 * (nz - 1)
	local _, on = grow("in the barn, " .. where, farm, to)
	-- Still one path, with the lamp on it.
	local laid, reached, todo = {}, 0, {}
	for _, rec in farm.data.items do
		if PathLayers.isPath(rec.id) then
			table.insert(laid, rec)
		end
	end
	if whole then
		local done = { [laid[1]] = true }
		todo = { laid[1] }
		while #todo > 0 do
			local rec = table.remove(todo)
			reached += 1
			for _, other in laid do
				if not done[other] and PathLayers.touches(rec, other) then
					done[other] = true
					table.insert(todo, other)
				end
			end
		end
		if reached ~= #laid then
			problem("in the barn, " .. where, "the path has a gap")
		end
	end
	if lamp and on[lamp.uid] then
		local under = false
		for _, rec in laid do
			under = under or (math.abs(rec.x - on[lamp.uid].x) <= 4.01 and math.abs(rec.z - on[lamp.uid].z) <= 4.01)
		end
		if math.abs(on[lamp.uid].y - (if under then 0.16 else 0)) > 0.001 then
			problem("in the barn, " .. where, "what stood on the path floats")
		end
	end
end)

-- Full farms, with things wherever there is room.
do
	local seed = 7
	local function random(low: number, high: number): number
		seed = (seed * 16807) % 2147483647
		return low + (high - low) * seed / 2147483647
	end
	local ids = {}
	for _, item in Catalog.byCategory("Decoration") do
		table.insert(ids, item.id)
	end
	table.insert(ids, TROUGH)
	local function fill(farm: any, tries: number)
		local W, D, G = farm.tier.width / 2, farm.tier.depth / 2, farm.tier.groundHeight
		for i = 1, tries do
			local floor = i % 3
			local x, z = random(-W - 25, W + 25), random(-D - 25, D + 25)
			if floor > 0 then
				x, z = random(-W + 7, W), random(-D, D - 1)
			end
			farm.put(ids[math.floor(random(1, #ids + 0.999))], math.round(x), math.round(z), if floor == 2 then G elseif floor == 1 then 0.4 else 0, if random(0, 1) > 0.5 then math.pi / 2 else 0)
		end
	end
	each(function(from, to, make, where)
		local farm = make()
		fill(farm, 90)
		grow("full, " .. where, farm, to)

		-- The same on land that is as big as it will be, with the barn 6 studs from its edge and
		-- things behind it: some of them have to go elsewhere, or back to the inventory.
		local land = TIERS[to].land
		local size = Progression.barnFootprint(Progression.BARN_TIERS[TIERS[from].barn])
		farm = builder(land, TIERS[from].barn, { x = 0, z = Progression.LAND_TIERS[land].size / 2 - 6 - size.Y / 2, yaw = 0 })
		local back = farm.tier.depth / 2
		for i = 0, 3 do
			farm.put(TROUGH, -farm.tier.width / 2 + 3 + i * 7, back + 2)
		end
		farm.fence({ { -farm.tier.width / 2 - 8, back + 5 }, { farm.tier.width / 2, back + 5 } })
		fill(farm, 150)
		grow("no room, " .. where, farm, to, true)
	end)
end
-- Farms whose barn grew before things went along: it grew from its middle, and only that.
local repaired, put = 0, 0
each(function(from, to, make, where)
	where = "repair, " .. where
	local farm = make()
	local W, D = farm.tier.width / 2, farm.tier.depth / 2
	local s = -D + 0.3 * farm.tier.depth
	local fenced = farm.fence({ { W, s - 5 }, { W + 14, s - 5 }, { W + 14, s + 6 }, { W, s + 6 } })
	local inPen = if fenced then farm.put(TROUGH, W + 10, s + 1, 0, math.pi / 2) else nil
	if inPen then
		farm.animal(W + 4, s + 3)
	end
	farm.fence({ { -W - 1, -D - 1 }, { 0, -D - 1 }, { W + 1, -D - 1 } })
	local wall = farm.put(TROUGH, -W - 1.6, 4, 0, math.pi / 2)
	local loft = farm.put(BALE, W - 5, 4, farm.tier.groundHeight)
	local top = if loft then farm.put(BALE, W - 5, 4, farm.tier.groundHeight + 4) else nil
	local data = farm.data
	local old = copy(data)
	data.landTier, data.barnTier, data.rebirths = TIERS[to].land, TIERS[to].barn, to
	local tier = Progression.BARN_TIERS[data.barnTier]
	if not fits(data) then
		return -- it was pulled inward then
	end
	-- What the player did after that: a trough in the new barn, one at its wall, and one far off.
	local later = {}
	for i, at in { { tier.width / 2 - 2.6, -2, 0.4 }, { -tier.width / 2 - 1.6, -8, 0 }, { 0, -tier.depth / 2 - 30, 0 } } do
		local p = BarnPen.fromBuilding(data.barn, tier, V2.new(at[1], at[2]))
		later[i] = { uid = "n" .. i, id = TROUGH, x = p.X, y = at[3], z = p.Y, yaw = math.pi / 2 }
		table.insert(data.items, later[i])
	end
	local settled = copy(later)
	local grewInto, brokePen = false, false
	for _, rec in data.items do
		if rec.y < 0.3 and (BarnWalls.blocks(data.barn, tier, rec) or BarnPen.covers(data.barn, tier, rec.x, rec.z)) then
			grewInto = true
			brokePen = brokePen or (rec.len ~= nil and BarnPen.toBuilding(data.barn, tier, rec.x, rec.z).Y > -D)
		end
	end
	local had = total(data)
	local _, freed, stored = PlotService.repairBarn(data)
	repaired += 1
	put += stored
	local has = total(data)
	for id, n in had do
		if (has[id] or 0) < n then
			problem(where, id .. " is gone")
		end
	end
	if grewInto ~= (freed > 0) then
		problem(where, "nothing was freed")
	end
	local here = {}
	for _, rec in data.items do
		here[rec.uid] = rec
		local low = rec.y < 0.3
		if BarnWalls.blocks(data.barn, tier, rec) then
			problem(where, rec.id .. " is still in a wall")
		elseif low and BarnPen.covers(data.barn, tier, rec.x, rec.z) and (BarnPen.nearest(data.barn, tier, V2.new(rec.x, rec.z)) - V2.new(rec.x, rec.z)).Magnitude > 0.05 then
			problem(where, rec.id .. " is still under the barn")
		end
	end
	for i, rec in later do
		if i ~= 2 and (rec.x ~= settled[i].x or rec.z ~= settled[i].z or here[rec.uid] ~= rec) then
			problem(where, "a thing that was fine moved")
		end
	end
	if loft and (loft.y ~= tier.groundHeight or (top and top.y ~= tier.groundHeight + 4)) then
		problem(where, "the loft's things aren't on the loft")
	end
	if inPen and brokePen and stored == 0 then
		local pens = farmOf(data)
		if not FarmPens.at(pens, inPen.x, inPen.z) or not pens.open.Side1 then
			problem(where, "the pen isn't closed, or not joined to the barn")
		end
		local q = data.animals[1].placed
		if BarnPen.covers(old.barn, Progression.BARN_TIERS[old.barnTier], q.x, q.z) or not FarmPens.at(pens, q.x, q.z) then
			problem(where, "the animal isn't in its pen")
		end
	end
	local once = copy(data.items)
	if PlotService.repairBarn(data) then
		problem(where, "it is repaired again the next time")
	end
	for i, rec in once do
		if rec.x ~= data.items[i].x or rec.z ~= data.items[i].z then
			problem(where, "it moves again the next time")
		end
	end
end)
table.sort(problems)
for i = 1, math.min(#problems, 40) do
	print("  " .. problems[i])
end
check("what stands in and around the barn goes with it", #problems == 0, string.format("%d problems on %d farms, %d things handed back; %d farms repaired, %d back; %.0f s", #problems, farms, handedBack, repaired, put, os.clock() - started))

local function save(rebirths: number, land: number, barn: number)
	return { rebirths = rebirths, landTier = land, barnTier = barn, barn = { x = 0, z = 0, yaw = 0 }, items = {}, animals = {}, inventory = {}, coins = 1e12 }
end
local rich = save(1, 6, 2)
local landGrew, barnGrew = PlotService.growForRebirths(rich)
check("more land than the rebirths give stays, and the barn still grows", rich.landTier == 6 and rich.barnTier == 3 and not landGrew and barnGrew)
check("nothing is for sale", not handlers.UpgradeLand({}, {}).ok and not handlers.UpgradeBarn({}, {}).ok)

Progression.BY_REBIRTH = false
local bought = save(5, 2, 2)
landGrew, barnGrew = PlotService.growForRebirths(bought)
check("for coins, rebirths give nothing", bought.landTier == 2 and bought.barnTier == 2 and not landGrew and not barnGrew)
Progression.BY_REBIRTH = true

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
