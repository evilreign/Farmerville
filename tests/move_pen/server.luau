-- "Move all": a closed pen moves as one, and so does a whole path, with the real server code (PlotService, PenGroup).
--   lune run tests/move_pen/server.luau
-- Either all of it moves or nothing does, and nothing is lost, doubled or left behind.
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

local Progression = load("src/shared/Config/Progression")
local PlotService = load("src/server/Services/PlotService")
local CFrame, Vector3 = roblox.CFrame, roblox.Vector3
local HOME = CFrame.new(100, 5, -40) * CFrame.Angles(0, math.pi / 2, 0)
local BARN = { x = 0, z = 40, yaw = 0 }
local TIER = Progression.BARN_TIERS[3]
local LEFT = -(TIER.width + TIER.penDepth) / 2 -- the outside of the left wall


local PathLayers = load("src/shared/PathLayers")
local FarmPens = load("src/shared/FarmPens")
local HALF_LAND = Progression.LAND_TIERS[#Progression.LAND_TIERS].size / 2

local names = 0
local function rec(id: string, x: number, z: number, more: any?): any
	names += 1
	local one: any = { uid = "u" .. names, id = id, x = x, y = 0, z = z, yaw = 0 }
	for key, value in more or {} do
		one[key] = value
	end
	return one
end
-- A rectangle of fences 8 studs long, with a gate in front.
local function pen(x0: number, z0: number, wide: number, deep: number): { any }
	local list = {}
	for x = x0 + 4, x0 + wide - 4, 8 do
		table.insert(list, rec("fence_t1", x, z0, { len = 8, gate = if x == x0 + 4 then 1 else nil }))
		table.insert(list, rec("fence_t1", x, z0 + deep, { len = 8 }))
	end
	for z = z0 + 4, z0 + deep - 4, 8 do
		table.insert(list, rec("fence_t1", x0, z, { len = 8, yaw = math.pi / 2 }))
		table.insert(list, rec("fence_t1", x0 + wide, z, { len = 8, yaw = math.pi / 2 }))
	end
	return list
end
local player: any, state: any
local function farm(...: { any })
	local items = {}
	for _, list in { ... } do
		for _, one in list do
			table.insert(items, one)
		end
	end
	player = {}
	state = {
		info = { id = 1, cframe = HOME },
		model = anything, land = anything, locked = anything, items = anything, owner = player,
		data = { landTier = #Progression.LAND_TIERS, barnTier = 3, barn = table.clone(BARN), items = items, inventory = { fence_t1 = 100, path_brick = 5 } },
		records = {}, models = {}, visualTier = 1,
	}
	for _, one in items do
		state.records[one.uid] = one
		state.models[one.uid] = newModel(one.id)
		state.models[one.uid]:PivotTo(HOME * CFrame.new(one.x, one.y, one.z))
	end
	state.laid = PathLayers.lay(items, state.data.barn, TIER)
	PlotService._plotOf[player] = state
end
-- Moves the pen of `fence` by (dx, dz), turned by `degrees` round that fence.
local function moveAll(fence: any, dx: number, dz: number, degrees: number?): any
	local cf = HOME * CFrame.new(fence.x + dx, 0, fence.z + dz) * CFrame.Angles(0, fence.yaw + math.rad(degrees or 0), 0)
	return handlers.MovePen(player, { uid = fence.uid, cframe = cf })
end
local function copy(): { [string]: any }
	local out = {}
	for uid, one in state.records do
		out[uid] = table.clone(one)
	end
	return out
end
local function same(before: { [string]: any }, but: (any) -> boolean): string?
	for uid, one in state.records do
		local was = before[uid]
		if not but(was) and (math.abs(one.x - was.x) + math.abs(one.z - was.z) + math.abs(one.y - was.y) > 1e-4) then
			return one.id .. " " .. uid
		end
	end
	return nil
end
local function total(): string
	local records, models = 0, 0
	for _ in state.records do
		records += 1
	end
	for _ in state.models do
		models += 1
	end
	return records .. " " .. models .. " " .. #state.data.items
end
local function areaAt(x: number, z: number): number
	local found = PlotService.penAt(player, x, z)
	return if found then found.area else 0
end
local function nobody(): boolean
	return false
end

-- A pen with a trough, a pot on a planter, a path in it and a path that leads into it.
local walls = pen(-80, -80, 24, 16)
local trough, planter, pot = rec("trough_wooden", -70, -72), rec("land_planter", -62, -72), rec("deco_flowerpot", -62, -72, { y = 3 })
local inPath, wayIn, outside = rec("path_brick", -70, -70), rec("path_brick", -76, -80), rec("deco_gnome", -90, -72)
farm(walls, { trough, planter, pot, inPath, wayIn, outside })
local count, before = total(), copy()
local result = moveAll(walls[1], 40, 8)
check("the pen moves", result.ok, result.error)
check("everything in it goes along", same(before, function(one)
	return one.uid ~= wayIn.uid and one.uid ~= outside.uid
end) == nil and trough.x == -30 and pot.x == -22 and inPath.x == -30 and math.abs(pot.y - planter.y - 3) < 1e-4)
check("what is outside or leads in stays", wayIn.x == -76 and outside.x == -90)
check("nothing is lost or doubled", total() == count, total())
check("it is closed there, and gone where it was", areaAt(-30, -64) > 0 and areaAt(-70, -72) == 0)
check("its gate is still its only gate", walls[1].gate ~= nil and walls[2].gate == nil)
local stands = true
for uid, one in state.records do
	stands = stands and (HOME:PointToObjectSpace(state.models[uid]:GetPivot().Position) - Vector3.new(one.x, one.y, one.z)).Magnitude < 0.5
end
check("the models stand where the records say", stands)

-- Turned all the way round it is where it was, to the hair.
before = copy()
for _ = 1, 4 do
	result = moveAll(walls[1], 0, 0, 90)
	assert(result.ok, result.error)
end
check("four quarter turns bring it back", same(before, nobody) == nil, same(before, nobody))
result = moveAll(walls[1], 0, 0, 45)
check("it can stand at an angle", result.ok and areaAt(trough.x, trough.z) > 0, result.error)

-- All or nothing.
local function refuses(name: string, answer: any, why: string)
	local was = before
	check(name, not answer.ok and answer.error == why and same(was, nobody) == nil and total() == count, answer.error)
end
walls = pen(-80, -80, 16, 16)
trough = rec("trough_wooden", -72, -72)
local tree = rec("land_tree_pine", -40, -72)
farm(walls, { trough, tree }, pen(-80, -40, 16, 16))
count, before = total(), copy()
refuses("not half over the edge of the land", moveAll(walls[1], -HALF_LAND + 76, 0), "All of it has to be on your land.")
refuses("not through the barn", moveAll(walls[1], 80 + LEFT - 8, 112), "The barn is in the way.")
refuses("not round the barn", moveAll(walls[1], 80 + LEFT + TIER.width / 2 - 8, 112), "The barn is in the way.")
refuses("not onto a tree", moveAll(walls[1], 32, 0), "Scots Pine is in the way.")
refuses("not over another pen", moveAll(walls[1], 4, 36), "Another fence is in the way.")
refuses("not with a broken place", handlers.MovePen(player, { uid = walls[1].uid }), "That isn't a fence.")
refuses("not by something else than a fence", handlers.MovePen(player, { uid = trough.uid, cframe = HOME }), "That isn't a fence.")
check("right against another pen is fine", moveAll(walls[1], 0, 24).ok and areaAt(-72, -48) > 0 and areaAt(-72, -32) > 0)

-- Two pens that share a fence.
local left, right = pen(-80, -80, 16, 16), {}
for _, one in pen(-64, -80, 16, 16) do
	if one.x ~= -64 then
		table.insert(right, one)
	end
end
farm(left, right)
before = copy()
result = moveAll(left[1], 40, 0)
check("pens that share a fence go together", result.ok and same(before, function()
	return true
end) == nil and areaAt(-32, -72) > 0 and areaAt(-16, -72) > 0 and right[1].x == before[right[1].uid].x + 40, result.error)

-- A pen in a pen.
local big, small = pen(-80, -80, 48, 48), pen(-64, -64, 16, 16)
farm(big, small, { rec("trough_wooden", -56, -56) })
before = copy()
result = moveAll(small[1], 0, 100)
check("the small one goes alone", result.ok and big[1].x == before[big[1].uid].x and small[1].z == before[small[1].uid].z + 100 and areaAt(-56, 44) > 0, result.error)
moveAll(small[1], 0, -100)
result = moveAll(big[1], 16, 4)
check("the big one takes it along", result.ok and math.abs(small[1].x - before[small[1].uid].x - 16) + math.abs(small[1].z - before[small[1].uid].z - 4) < 1e-4, result.error or small[1].x)

-- Not a pen to move.
local open = pen(-80, -80, 16, 16)
table.remove(open)
farm(open)
check("an open pen has no Move all", moveAll(open[1], 40, 0).error == "Only a closed pen can be moved all at once.")
local LOW = 40 - TIER.depth / 2
local yard = {}
for _, one in pen(LEFT - 16, LOW, 16, 16) do
	if one.x ~= LEFT then
		table.insert(yard, one)
	end
end
farm(yard)
check("the barn closes this one", areaAt(LEFT - 8, LOW + 8) > 0)
check("and so it stays", moveAll(yard[1], -20, 0).error == "The barn is one side of this pen, so it can't move all at once. Move or store its fences one by one.")

-- The barn grew over a pen.
local loft = TIER.groundHeight
local over = pen(LEFT - 8, LOW + 4, 16, 16)
local out, inBarn, up = rec("trough_wooden", LEFT - 4, LOW + 12), rec("trough_wooden", LEFT + 4, LOW + 12), rec("trough_wooden", LEFT + 4, LOW + 12)
up.y = loft
farm(over, { out, inBarn, up })
before = copy()
result = moveAll(over[1], -30, 0)
check("a pen that the barn grew over comes out", result.ok and over[1].x == before[over[1].uid].x - 30, result.error)
check("with what stands outside, and not what is in the barn", out.x == before[out.uid].x - 30 and inBarn.x == before[inBarn.uid].x and up.x == before[up.uid].x)
over = pen(LEFT + 4, LOW + 4, 16, 16)
inBarn, up = rec("trough_wooden", LEFT + 12, LOW + 12), rec("trough_wooden", LEFT + 12, LOW + 12)
up.y = loft
farm(over, { inBarn, up })
before = copy()
result = moveAll(over[1], -40, 0)
check("one that is all in the barn too, with what is in it", result.ok and inBarn.x == before[inBarn.uid].x - 40 and up.x == before[up.uid].x, result.error)
local WIDE, DEEP = 72, 56
over = pen(LEFT - 10, LOW - 8, WIDE, DEEP)
inBarn = rec("trough_wooden", LEFT + 12, LOW + 12)
farm(over, { inBarn })
before = copy()
result = moveAll(over[1], 2, 0)
check("a pen round the barn can go a bit", result.ok and over[1].x == before[over[1].uid].x + 2 and inBarn.x == before[inBarn.uid].x, result.error)
check("but its fences don't go through the barn", not moveAll(over[1], 20, 0).ok)
result = nil
for _, one in pen(LEFT - 4, LOW + 4, 8, 8) do
	farm({ one })
	result = result or if handlers.Store(player, { uid = one.uid }).ok then nil else one.uid
end
check("every fence in the barn's walls can be stored", result == nil)

-- Paths and heights.
walls = pen(-80, -80, 16, 16)
trough = rec("trough_wooden", -68, -72)
local far = rec("path_brick", -26, -72)
farm(walls, { trough, far })
result = moveAll(walls[1], 40, 0)
local top = state.laid[far.uid].y + state.laid[far.uid].lift + PathLayers.LOOKS.path_brick.top
check("a thing that lands on a path stands on it", result.ok and math.abs(trough.y - top) < 1e-4, trough.y)
result = moveAll(walls[1], 0, 40)
check("and comes down again beside it", result.ok and math.abs(trough.y) < 1e-4, result.error or trough.y)

-- A whole path: tiles of two kinds round a corner, one half over another, and what is near them.
local function movePath(tile: any, dx: number, dz: number, degrees: number?): any
	local cf = HOME * CFrame.new(tile.x + dx, 0, tile.z + dz) * CFrame.Angles(0, tile.yaw + math.rad(degrees or 0), 0)
	return handlers.MovePath(player, { uid = tile.uid, cframe = cf })
end
local TOP = PathLayers.LOOKS.path_brick.top
local tiles = { rec("path_brick", -80, -80), rec("path_brick", -72, -80, { curved = true }), rec("path_dirt", -64, -80), rec("path_dirt", -64, -76), rec("path_brick", -64, -68, { yaw = math.pi / 2 }) }
local apart, lamp = rec("path_brick", -80, -60), rec("deco_gnome", -72, -80, { y = TOP })
local under = rec("path_mosaic", 0, -80)
farm(tiles, { apart, lamp, under })
count, before = total(), copy()
result = movePath(tiles[2], 72, 0)
local function isTile(one)
	return table.find({ tiles[1].uid, tiles[2].uid, tiles[3].uid, tiles[4].uid, tiles[5].uid }, one.uid) ~= nil
end
check("a whole path moves, of any kind", result.ok and result.moved == 5 and tiles[1].x == -8 and tiles[5].x == 8 and tiles[5].z == -68 and tiles[2].curved, result.error or result.moved)
check("a tile that doesn't touch it stays", apart.x == -80 and under.x == 0)
check("what stood on it stays and comes down", lamp.x == -72 and math.abs(lamp.y) < 1e-4, lamp.y)
check("nothing of it is lost or doubled", total() == count, total())
local order = {}
for _, one in state.data.items do
	table.insert(order, one.uid)
end
check("it lies over what is there, in its own order", table.find(order, under.uid) == 3 and table.find(order, tiles[3].uid) < table.find(order, tiles[4].uid))
farm(tiles)
before = copy()
for _ = 1, 4 do
	result = movePath(tiles[1], 0, 0, 90)
	assert(result.ok, result.error)
end
check("four quarter turns bring a path back", same(before, nobody) == nil, same(before, nobody))
farm(tiles)
count, before = total(), copy()
refuses("no tile over the edge of the land", movePath(tiles[1], HALF_LAND - tiles[5].x - 3, 0), "All of it has to be on your land.")
refuses("not under the barn's floor", movePath(tiles[1], -tiles[1].x + LEFT + 8, -tiles[1].z + 40), "The barn is in the way.")
refuses("not a path with a broken place", handlers.MovePath(player, { uid = tiles[1].uid }), "Pick one of your path tiles first.")
local reaches, floor = rec("path_brick", LEFT + 2, 40), rec("path_brick", LEFT + 10, 40, { y = 0.6 })
local way = rec("path_brick", LEFT - 6, 40)
farm({ way, reaches, floor })
result = movePath(way, -20, 0)
check("a path that reaches into the barn comes out", result.ok and reaches.x == LEFT - 18 and reaches.y == 0 and floor.x == LEFT + 10, result.error)
result = movePath(floor, 4, 0)
check("one in the barn moves about in there", result.ok and floor.x == LEFT + 14 and floor.y == 0.6, result.error)
result = movePath(floor, -60, 0)
check("and comes down to the grass outside", result.ok and floor.y == 0, result.error or floor.y)

-- "Store all": the fences that hang together, whether they close a pen or not.
walls = pen(-80, -80, 16, 16)
trough = rec("trough_wooden", -72, -72)
local spur = rec("fence_t2", -60, -80, { len = 8 }) -- goes on from a corner of the pen
local apart = rec("fence_t1", -40, -80, { len = 8 })
farm(walls, { trough, spur, apart })
local bag = table.clone(state.data.inventory)
local animals: { any } = {}
PlotService.penResidents[1] = function()
	return animals
end
local function cow(x: number, z: number, tier: number?): any
	return { x = x, z = z, tier = tier or 1 }
end
count, animals = total(), { cow(-72, -72) }
local function storeAll(fence: any, n: number?): any
	return handlers.StoreFences(player, { uid = fence.uid, count = n })
end
result = storeAll(walls[1], 9)
check("not with an animal in the pen", not result.ok and result.animals == 1 and total() == count and string.find(result.error, "An animal lives in there", 1, true) == 1, result.error)
animals = { cow(-72, -72), cow(-70, -72), cow(-74, -74) }
check("it says how many", string.find(storeAll(walls[1]).error, "3 animals", 1, true) == 1)
result = storeAll(spur, 1)
check("what only hangs on the pen can go", result.ok and result.stored == 1, result.error)
table.insert(state.data.items, spur)
state.records[spur.uid], state.models[spur.uid], state.pens = spur, newModel(spur.id), nil
state.data.inventory.fence_t2 = nil
animals = {}
result = handlers.StoreFences(player, { uid = walls[1].uid, check = true })
check("asked first, it only says which", result.ok and #result.uids == 9 and result.kept == 0 and total() == count)
check("not when the fences are others than the player saw", not storeAll(walls[1], 8).ok and total() == count)
check("nor by something else than a fence", not storeAll(trough).ok and not handlers.StoreFences(player, {}).ok)
result = storeAll(walls[1], 9)
check("all of them go in the bag, the gate too", result.ok and result.stored == 9 and state.data.inventory.fence_t1 == bag.fence_t1 + 8 and state.data.inventory.fence_t2 == 1, result.error)
check("and only they", total() == "2 2 2" and state.records[trough.uid] ~= nil and state.records[apart.uid] ~= nil, total())
check("the pen is gone", areaAt(-72, -72) == 0)
check("a second press finds nothing", not storeAll(walls[1], 9).ok and state.data.inventory.fence_t1 == bag.fence_t1 + 8)
-- Two runs that only meet at the barn are two.
local one = rec("fence_t1", LEFT - 4, 40, { len = 8 })
local two = rec("fence_t1", LEFT - 4, 30, { len = 8 })
farm({ one, two })
result = storeAll(one)
check("the barn doesn't tie fences together", result.ok and result.stored == 1 and state.records[two.uid] ~= nil, result.stored)

-- The animals are still in a pen without those fences.
local function held(): boolean
	for _, one in animals do
		if FarmPens.strengthAt(PlotService.pensOf(player), one.x, one.z) < one.tier then
			return false
		end
	end
	return true
end
-- Pens side by side, sharing the fences at x = -64.
local function sideBySide(): ({ any }, { any })
	local a, b = pen(-80, -80, 16, 16), {}
	for _, item in pen(-64, -80, 16, 16) do
		if item.x ~= -64 then
			table.insert(b, item)
		end
	end
	return a, b
end
local a, b = sideBySide()
farm(a, b)
animals = { cow(-72, -72) }
result = storeAll(b[1])
check("an empty pen beside theirs can go", result.ok and result.stored == 6 and held() and areaAt(-56, -72) == 0, result.error or result.stored)
check("their own can't", storeAll(a[1]).animals == 1 and held())
a, b = sideBySide()
farm(a, b)
local shared
for _, item in a do
	if item.x == -64 then
		shared = item
	end
end
result = storeAll(shared)
check("a fence between two pens can go: they are one pen then", result.ok and result.stored == 2 and held() and areaAt(-56, -72) == areaAt(-72, -72), result.error or result.stored)

-- A new pen round the old one, that uses two of its sides.
local function around(id: string): ({ any }, { any })
	local old, new = pen(-80, -80, 16, 16), {}
	for _, item in pen(-80, -80, 48, 48) do
		item.id = id
		local isOld = (item.z == -80 and item.x < -64) or (item.x == -80 and item.z < -64)
		if not isOld then
			table.insert(new, item)
		end
	end
	return old, new
end
local old, new = around("fence_t1")
farm(old, new)
local inner
for _, item in old do
	if item.x == -64 then
		inner = item
	end
end
result = storeAll(inner)
check("the old pen can go when a new one stands round it", result.ok and result.stored == 4 and held() and areaAt(-72, -72) == areaAt(-40, -40), result.error or result.stored)
-- The fences in the new pen are too weak for this one.
old, new = around("fence_t1")
for _, item in old do
	item.id = "fence_t3"
end
farm(old, new)
animals = { cow(-72, -72, 3) }
for _, item in old do
	if item.x == -64 then
		inner = item
	end
end
check("not when the new one is too weak", storeAll(inner).animals == 1 and held())
-- A pen that stands loose in another one.
old, new = pen(-64, -64, 16, 16), pen(-80, -80, 48, 48)
farm(old, new)
animals = { cow(-56, -56) }
result = storeAll(old[1])
check("a pen in a pen can go", result.ok and result.stored == 8 and held(), result.error)
-- Two pens with animals: the one behind the fence is what matters.
a, b = sideBySide()
farm(a, b)
animals = { cow(-72, -72), cow(-56, -72) }
check("only the animals that this fence holds are in the way", #PlotService.heldBy(player, a[1].uid) == 1 and PlotService.heldBy(player, a[1].uid)[1] == animals[1])
-- A pen that the barn closes.
farm(yard)
animals = { cow(LEFT - 8, LOW + 8), cow(0, 40) }
check("a pen at the barn: the one outside is in the way, the one in the barn isn't", storeAll(yard[1]).animals == 1, storeAll(yard[1]).animals)

-- A trough that sticks out of the pen doesn't end up in one that stands outside.
local sticks = rec("trough_wooden", -57, -72, { yaw = 0 })
local other = rec("trough_wooden", -20, -72)
farm(pen(-80, -80, 24, 16), { sticks, other })
local edge = state.data.items[1]
result = moveAll(edge, 29.5, 0)
check("a pen's trough can't go into another trough", not result.ok and sticks.x == -57, result.error)
check("the pen moves where they stay apart", moveAll(edge, 20, 0).ok and sticks.x == -37, sticks.x)

if failed > 0 then
	error(failed .. " failed")
end
print("all good")
