-- Laying, moving and taking up paths on a farm, with the real server code (PlotService).
--   lune run tests/paths/build.luau
-- 1. A new or a moved path goes over all other kinds it overlaps, the others keep their order.
-- 2. What stands on a path stays on its surface, whatever goes over it or is taken away. A path
--    laid under all of a thing on the grass lifts it too.
-- 3. The models stand where a farm loaded from the same save would have them.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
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
local function same(value)
	return value
end
-- A model is only where it stands.
local function newModel(id: string)
	local at = roblox.CFrame.new()
	return setmetatable({
		id = id,
		PivotTo = function(_, cf)
			at = cf
		end,
		GetPivot = function()
			return at
		end,
	}, { __index = anything })
end
local uids = 0
local handlers: { [string]: (any, any) -> any } = {}
local loaded: { [string]: any } = {
	["src/server/Services/Net"] = setmetatable({
		check = { string = same, cframe = same, vector3 = same },
		register = function(action, handler)
			handlers[action] = handler
		end,
		fail = function(message)
			return { ok = false, error = message }
		end,
	}, { __index = anything }),
	["src/shared/Models/PathSurface"] = { apply = function(model, _, shape)
		model.shape = shape
	end, covered = function() end },
	["src/shared/Models"] = setmetatable({ build = newModel }, { __index = anything }),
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
-- The plots are the server's own; these checks put a farm on one.
local function source(path: string): string
	local text = fs.readFile(path .. ".luau")
	if string.match(path, "PlotService$") then
		text = string.gsub(text, "return PlotService%s*$", "PlotService._plotOf = plotOf\nreturn PlotService\n")
	end
	return text
end
local function load(path: string): any
	if loaded[path] == nil then
		if not isReal(path) then
			return anything
		end
		loaded[path] = luau.load(source(path), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					if name == "HttpService" then
						return { GenerateGUID = function()
							uids += 1
							return "uid" .. uids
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


local PathLayers = load("src/shared/PathLayers")
local PathShape = load("src/shared/PathShape")
-- All that is drawn of a path, in words.
local function drawn(shape: any): string
	local words = {}
	for _, l in shape.lines do
		table.insert(words, string.format("%.3f %.3f %.3f %.3f %s", l.x1, l.z1, l.x2, l.z2, l.other or ""))
	end
	for _, faces in { shape.faces or {}, shape.more } do
		table.insert(words, "/")
		for _, face in faces do
			for _, p in face do
				table.insert(words, string.format("%.3f %.3f", p.x, p.z))
			end
			table.insert(words, ";")
		end
	end
	return table.concat(words, ",")
end
local Progression = load("src/shared/Config/Progression")
local Catalog = load("src/shared/Config/Catalog")
local PlotService = load("src/server/Services/PlotService")
local CFrame = roblox.CFrame
local HOME = CFrame.new(100, 5, -40) * CFrame.Angles(0, math.pi / 2, 0)

local BARN = { x = 0, z = 60, yaw = 0 }
local function farm(items: { any })
	local player = {}
	local inventory = {}
	for id in PathLayers.LOOKS do
		inventory[id] = 1000
	end
	inventory.land_planter, inventory.deco_flowerpot = 1000, 1000
	local state = {
		info = { id = 1, cframe = HOME },
		model = anything, land = anything, locked = anything, items = anything, owner = player,
		data = { landTier = #Progression.LAND_TIERS, barnTier = 3, barn = table.clone(BARN), items = items, inventory = inventory },
		records = {}, models = {}, visualTier = 1,
	}
	PlotService._plotOf[player] = state
	return player, state
end
-- The height of a model above the plot.
local function height(state: any, uid: string): number
	return HOME:PointToObjectSpace(state.models[uid]:GetPivot().Position).Y
end
local function at(x: number, y: number, z: number, degrees: number?)
	return HOME * CFrame.new(x, y, z) * CFrame.Angles(0, math.rad(degrees or 0), 0)
end
local function place(player: any, id: string, x: number, z: number, degrees: number?, y: number?): string
	local result = handlers.Place(player, { itemId = id, cframe = at(x, y or 0, z, degrees) })
	assert(result.ok, result.error)
	return result.uid
end
local function kind(id: string): string
	return PathLayers.LOOKS[id].like or id
end
local function surface(state: any, uid: string): number
	return height(state, uid) + PathLayers.LOOKS[state.records[uid].id].top
end

-- Is one path drawn over another? The one below is cut.
local function over(state: any, a: string, b: string): boolean
	local order = {}
	for i, rec in state.data.items do
		order[rec.uid] = i
	end
	return order[a] > order[b] and state.models[b].shape.faces ~= nil and height(state, a) == height(state, b)
end

local player, state = farm({})
local dirt = place(player, "path_dirt", 0, 0)
local brick = place(player, "path_brick", 4, 0)
check("a new path goes over another kind", height(state, dirt) == 0 and over(state, brick, dirt))
local planter = place(player, "land_planter", 0, 0, 0, surface(state, brick))
local pot = place(player, "deco_flowerpot", 0, 0, 0, surface(state, brick) + 3)
local tree = place(player, "land_planter", 30, 0)
local mosaic = place(player, "path_mosaic", 0, 4)
check("the next goes over both", over(state, mosaic, brick) and over(state, mosaic, dirt) and over(state, brick, dirt))
check("things there stay on the surface", math.abs(height(state, planter) - surface(state, mosaic)) < 1e-4 and math.abs(height(state, pot) - height(state, planter) - 3) < 1e-4)
local result = handlers.Move(player, { uid = dirt, cframe = at(0, 0, 2) })
check("a moved path goes over too", result.ok and over(state, dirt, brick) and over(state, dirt, mosaic))
check("things stand on what is highest there now", math.abs(height(state, planter) - surface(state, dirt)) < 1e-4)
local h = height(state, mosaic)
result = handlers.Move(player, { uid = mosaic, cframe = at(0, h, 4, 180) })
check("turning keeps its place", result.ok and math.abs(height(state, mosaic) - h) < 1e-4 and state.records[mosaic].y == 0)
local more = place(player, "path_dirt", 3, 5, 33)
check("one of the same kind at any angle is level", height(state, more) == height(state, dirt))
check("and shows the same picture", state.models[more].shape.frame.yaw == state.models[dirt].shape.frame.yaw and state.models[more].shape.frame.x == state.models[dirt].shape.frame.x)
for _, uid in { dirt, brick, mosaic, more } do
	assert(handlers.Store(player, { uid = uid }).ok)
end
check("with every path taken up, things are on the ground", height(state, planter) == 0 and math.abs(height(state, pot) - 3) < 1e-4 and height(state, tree) == 0)

local under = place(player, "path_dirt", 30, 0)
check("a path laid under a thing lifts it", math.abs(height(state, tree) - surface(state, under)) < 1e-4)
local above = place(player, "path_brick", 31, 3)
check("and another one leaves it there", math.abs(height(state, tree) - surface(state, above)) < 1e-4 and height(state, above) == 0)
local shed = place(player, "land_planter", -30, 0)
place(player, "path_dirt", -27, 0)
check("one under a part of it doesn't", height(state, shed) == 0)

local barn = BARN.x - Progression.barnFootprint(Progression.BARN_TIERS[3]).X / 2 + 4
local inside = place(player, "path_dirt", barn, 60, 0, 0.4)
local inBarn = place(player, "land_planter", barn, 60, 0, surface(state, inside))
local outside = place(player, "path_brick", barn - 6, 60)
check("a path beside the barn leaves the one on its floor", math.abs(height(state, inside) - 0.4) < 1e-4 and height(state, outside) == 0)
local second = place(player, "path_log", barn + 4, 60, 0, 0.4)
check("one in the barn goes over the other there", math.abs(height(state, inside) - 0.4) < 1e-4 and over(state, second, inside))
check("and what stands there stays on the surface", math.abs(height(state, inBarn) - surface(state, second)) < 1e-4)
local wasAt = table.clone(state.data.barn)
Progression.BARN_MOVES = false
result = handlers.Move(player, { uid = "barn", cframe = at(8, 0, 40) })
check("the barn stays put", not result.ok and state.data.barn.x == wasAt.x and state.data.barn.z == wasAt.z
	and math.abs(height(state, inBarn) - surface(state, second)) < 1e-4)
-- It can be switched on again.
Progression.BARN_MOVES = true
result = handlers.Move(player, { uid = "barn", cframe = at(8, 0, 40) })
check("the barn takes them along", result.ok and math.abs(height(state, inBarn) - surface(state, second)) < 1e-4, result.error)

-- Building at random. After every step nothing may sink or float, and the order must hold.
local ids = {}
for id in PathLayers.LOOKS do
	table.insert(ids, id)
end
table.sort(ids)
local steps, wrong = 0, {}
for run = 1, 40 do
	player, state = farm({})
	local free = run % 4 == 0
	local on = {} -- [thing] = its height over the path that carries it
	local function spot(): (number, number)
		return if free then math.random() * 32 - 16 else math.random(-4, 4) * 4, if free then math.random() * 32 - 16 else math.random(-4, 4) * 4
	end
	local function top(x: number, z: number): number?
		local best: number? = nil
		for uid, rec in state.records do
			if PathLayers.LOOKS[rec.id] and height(state, uid) > -0.5 then
				local size = Catalog.get(rec.id).size
				local l = (CFrame.new(rec.x, 0, rec.z) * CFrame.Angles(0, rec.yaw, 0)):PointToObjectSpace(roblox.Vector3.new(x, 0, z))
				if math.abs(l.X) < size.X / 2 + 0.01 and math.abs(l.Z) < size.Z / 2 + 0.01 then
					best = math.max(best or -1, surface(state, uid))
				end
			end
		end
		return best
	end
	for step = 1, 50 do
		steps += 1
		local x, z = spot()
		local paths = {}
		for uid, rec in state.records do
			if PathLayers.LOOKS[rec.id] then
				table.insert(paths, uid)
			end
		end
		table.sort(paths)
		local what = math.random(10)
		local new: string? = nil
		if what <= 6 or #paths == 0 then
			new = place(player, ids[math.random(#ids)], x, z, if free then math.random(360) else math.random(4) * 90)
		elseif what == 7 then
			new = paths[math.random(#paths)]
			local rec = state.records[new]
			if math.abs(rec.x - x) + math.abs(rec.z - z) < 0.1 then
				new = nil
			else
				assert(handlers.Move(player, { uid = new, cframe = at(x, 0, z) }).ok)
			end
		elseif what == 8 then
			assert(handlers.Store(player, { uid = paths[math.random(#paths)] }).ok)
		else
			local y = top(x + 0.5, z + 0.5)
			if not y then
				on[place(player, "deco_flowerpot", x + 0.5, z + 0.5)] = "grass"
			else
				on[place(player, "deco_flowerpot", x + 0.5, z + 0.5, 0, y)] = "path"
			end
		end
		local function bad(text: string)
			table.insert(wrong, string.format("farm %d step %d: %s", run, step, text))
		end
		for uid in on do
			local rec = state.records[uid]
			local y = top(rec.x, rec.z) or 0
			-- On the grass, with paths under only a part of it, it stays there.
			if on[uid] == "grass" then
				local all = true
				for _, corner in { { 0, 0 }, { -1.5, -1.5 }, { -1.5, 1.5 }, { 1.5, -1.5 }, { 1.5, 1.5 } } do
					all = all and top(rec.x + corner[1], rec.z + corner[2]) ~= nil
				end
				y = if all then y else 0
				on[uid] = if all then "path" else "grass"
			elseif not top(rec.x, rec.z) then
				on[uid] = "grass"
			end
			if math.abs(height(state, uid) - y) > 3e-3 then -- a model is left where it is for less than 1e-3
				bad(string.format("a thing is at %.3f, the surface at %.3f", height(state, uid), y))
			end
		end
		for _, uid in paths do
			local a, b = state.records[uid], new and state.records[new]
			if a and height(state, uid) > 1e-4 then
				bad("a path is raised")
			end
		end
		local again = PathLayers.lay(state.data.items, state.data.barn, Progression.BARN_TIERS[3])
		for uid, p in again do
			if math.abs(p.y + p.lift - height(state, uid)) > 2e-3 then
				bad("a loaded farm would look different")
			end
		end
		-- What was kept from earlier changes gives the same picture as working it all out again.
		if step % 4 == 0 then
			local recs, lifts = {}, {}
			for _, rec in state.data.items do
				if again[rec.uid] then
					table.insert(recs, rec)
					table.insert(lifts, again[rec.uid].lift)
				end
			end
			for i, shape in PathShape.join(recs, lifts) do
				if drawn(shape) ~= drawn(rawget(state.models[recs[i].uid], "shape")) then
					bad("an old outline is kept for " .. recs[i].id)
				end
			end
		end
	end
end
-- Curved tiles: what is drawn changes and comes back, nothing on the farm moves.
do
	local function looks(): (string, number)
		local out, curved = {}, 0
		for uid, model in state.models do
			local shape = rawget(model, "shape")
			local lines = {}
			for _, l in if shape then shape.lines else {} do
				table.insert(lines, string.format("%.3f %.3f %.3f %.3f", l.x1, l.z1, l.x2, l.z2))
			end
			table.insert(out, uid .. string.format(" %.4f ", height(state, uid)) .. table.concat(lines, ","))
			curved += if shape and shape.curved then 1 else 0
		end
		table.sort(out)
		return table.concat(out, "\n"), curved
	end
	local before, none = looks()
	assert(not handlers.SetCurvedPath(player, { uid = "nothing", on = true }).ok)
	local uids = {}
	for uid, rec in state.records do
		if PathLayers.isPath(rec.id) then
			table.insert(uids, uid)
			assert(not handlers.SetCurvedPath(player, { uid = uid }).ok)
			assert(handlers.SetCurvedPath(player, { uid = uid, on = true }).ok and rec.curved)
		end
	end
	local round, some = looks()
	for _, uid in uids do
		assert(handlers.SetCurvedPath(player, { uid = uid, on = false }).ok and state.records[uid].curved == nil)
	end
	local result = handlers.Place(player, { itemId = "path_dirt", cframe = at(-30, 0, -30), curved = true })
	check("a tile can be placed curved", result.ok and state.records[result.uid].curved == true)
	assert(handlers.Move(player, { uid = result.uid, cframe = at(-30, 0, -20) }).ok)
	check("and stays so when it is moved", state.records[result.uid].curved == true)
	assert(handlers.Store(player, { uid = result.uid }).ok)
	check("tiles curved and straight again", none == 0 and some > 0 and round ~= before and looks() == before, some .. " paths with a round corner")
end
check("building at random", #wrong == 0, if #wrong > 0 then #wrong .. " wrong, " .. wrong[1] else steps .. " steps")

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
