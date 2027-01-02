-- What admins change on the map in the game (src/server/LiveMap.luau, AdminService).
--   lune run tests/live_map/check.luau
-- Real servers of the module, each with a small world of its own, around one store, on a made-up clock.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local S = require("../leaving/server")
local T = require("../village_props/world")
local Instance, CFrame, Vector3 = roblox.Instance, roblox.CFrame, roblox.Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

-------------------------------------------------------------------------------
-- A world, and servers that hold one
-------------------------------------------------------------------------------
-- What stands in it: { folder, name, x, z, tag or "prompt" }
local MAP = {
	{ "Nature/Trees", "Oak", 0, 0 },
	{ "Nature/Trees", "Oak", 20, 0 },
	{ "Nature/Trees", "Oak", 40, 0 },
	{ "Village/Props", "Prop_Cart", 60, 0 },
	{ "Village/Props", "Prop_Fan", 70, 0, "FV_Spin" },
	{ "Village/Props", "Prop_Shop", 80, 0, "prompt" },
	{ "Village/Props", "Prop_Spot", 90, 0, "FV_Something" },
	{ "Village/Gates", "Gate", 100, 0 },
	{ "Portal", "Arch", 110, 0 },
	{ "World1/Props", "W1_Rock", 5000, 0 },
}
local function buildWorld(map: any, place: any)
	local world = Instance.new("Folder")
	world.Name, world.Parent = "World", place
	for _, one in map do
		local folder = world
		for name in string.gmatch(one[1], "[^/]+") do
			local inside = folder:FindFirstChild(name)
			if not inside then
				inside = Instance.new("Folder")
				inside.Name, inside.Parent = name, folder
			end
			folder = inside
		end
		local model, part = Instance.new("Model"), Instance.new("Part")
		model.Name = one[2]
		part.Name, part.Size, part.CFrame, part.Parent = "Body", Vector3.new(2, 6, 2), CFrame.new(one[3], 3, one[4]), model
		model.PrimaryPart = part
		if one[5] == "prompt" then
			Instance.new("ProximityPrompt").Parent = part
		elseif one[5] then
			model:AddTag(one[5])
		end
		model.Parent = folder
	end
end

local store = S.newStore()
local topic: { { server: any, f: (any) -> () } } = {}
local deliver = true -- whether the servers hear each other
-- What WorldBuilder.worldAt says
local function copyWorld(at: any): number
	return if at.X > 7500 then 2 elseif at.X > 2500 then 1 else 0
end

local guid = 0
local imported = true -- whether the pieces to add are in the game
-- holds: the worlds of this place
local function newServer(map: any, holds: { number }?, studio: string?, extra: any?): any
	local server: any = { told = {}, requests = {}, admins = {} }
	local place = Instance.new("Folder")
	buildWorld(map, place)
	server.world = place:FindFirstChild("World")
	if extra then
		extra:Clone().Parent = server.world.Village.Props
	end
	local players, closing = {}, {}
	local left: { (any) -> () } = {}
	local services: any
	services = {
		Workspace = place,
		Players = { GetPlayers = function()
			return players
		end, PlayerRemoving = { Connect = function(_, f)
			table.insert(left, f)
		end } },
		RunService = { IsStudio = function()
			return studio ~= nil
		end, IsRunning = function()
			return studio == "play"
		end },
		CollectionService = { GetTags = function(_, inst)
			return inst:GetTags()
		end, AddTag = function(_, inst, tag)
			inst:AddTag(tag)
		end },
		HttpService = { GenerateGUID = function()
			guid += 1
			return "G" .. guid
		end },
		DataStoreService = { GetDataStore = function(_, name)
			assert(name == "FarmervilleMap_v1")
			return store
		end },
		MessagingService = { PublishAsync = function(_, _, data)
			for _, one in topic do
				if deliver then
					S.task.delay(0.5, one.f, { Data = data })
				end
			end
		end, SubscribeAsync = function(_, _, f)
			table.insert(topic, { server = server, f = f })
		end },
	}
	local anything: any
	anything = setmetatable({}, { __index = function()
		return anything
	end, __call = function()
		return anything
	end, __iter = function()
		return next, {}
	end })
	local stubs = {
		["src/shared/Util/Assets"] = { get = function(_, name)
			return if imported then name else nil
		end, spawn = function(name)
			local model = Instance.new("Model")
			model.Name = name
			for _, part in { "Body", "Soft", "Glow" } do
				local made = Instance.new("Part")
				made.Name, made.Size, made.CFrame, made.Parent = part, Vector3.new(2, 2, 2), CFrame.new(), model
			end
			model.PrimaryPart = model:FindFirstChild("Body")
			return model
		end },
		["src/shared/Config/Places"] = { holds = function(world)
			return not holds or table.find(holds, world) ~= nil
		end },
		["src/shared/Config/Worlds"] = { HOME = 0, LIST = { { id = 1 }, { id = 2 } } },
		["src/server/WorldBuilder"] = { worldAt = copyWorld },
		["src/server/Services/AdminList"] = setmetatable({}, { __index = function()
			return function(who)
				local id = if type(who) == "table" then who.UserId else who
				return server.admins[id] == true
			end
		end }),
		["src/server/Services/Net"] = {
			register = function(name, f)
				server.requests[name] = f
			end,
			fail = function(why)
				return { ok = false, error = why }
			end,
			addStateProvider = function() end,
			check = setmetatable({ cframe = function(value)
				return if typeof(value) == "CFrame" then value else nil
			end }, { __index = anything }),
		},
	}
	local loaded = {}
	services.ReplicatedStorage = { Shared = T.node("src/shared") }
	local REAL = { ["src/shared/MapThings"] = true, ["src/shared/MapPieces"] = true, ["src/server/LiveMap"] = true, ["src/server/Services/AdminService"] = true }
	local function load(module: any): any
		local path = module.path
		if path == nil then
			return anything
		elseif stubs[path] then
			return stubs[path]
		elseif not REAL[path] then
			return anything
		elseif loaded[path] == nil then
			local own = table.clone(T.env)
			own.script, own.require, own.task, own.workspace = T.node(path), load, S.task, place
			own.game = { GetService = function(_, name)
				return services[name] or anything
			end, BindToClose = function(_, f)
				table.insert(closing, f)
			end }
			own.warn = function() end
			own.print = function() end
			own.typeof = typeof
			-- Lune hands out a new value for the same instance each time, so it can't be found in a table.
			own.byInstance = function()
				local list: { any } = {}
				return setmetatable({}, { __index = function(_, inst)
					for _, one in list do
						if one[1] == inst then
							return one[2]
						end
					end
					return nil
				end, __newindex = function(_, inst, value)
					for i, one in list do
						if one[1] == inst then
							table.remove(list, i)
							break
						end
					end
					if value ~= nil then
						table.insert(list, { inst, value })
					end
				end })
			end
			local source, n = fs.readFile(path .. ".luau"), 0
			source, n = string.gsub(source, "local entryOf: %b{} = {}", "local entryOf = byInstance()")
			assert(n == (if path == "src/server/LiveMap" then 1 else 0), path)
			loaded[path] = luau.load(source, { debugName = path, environment = own, injectGlobals = true })()
		end
		return loaded[path]
	end
	server.map = load(T.node("src/server/LiveMap"))
	server.admin = function()
		return load(T.node("src/server/Services/AdminService"))
	end
	function server.join(id: number): any
		local player = { UserId = id, Name = "Player" .. id }
		table.insert(players, player)
		return player
	end
	function server.leave(player: any)
		table.remove(players, table.find(players, player))
		for _, f in left do
			S.task.spawn(f, player)
		end
	end
	function server.close()
		for _, f in closing do
			S.task.spawn(f)
		end
	end
	-- The thing with this name closest to x
	function server.at(name: string, x: number): any
		local best, nearest = nil, 0.5
		for _, d in server.world:GetDescendants() do
			if d.Name == name and d:IsA("Model") and math.abs(T.getPivot(d).X - x) < nearest then
				best, nearest = d, math.abs(T.getPivot(d).X - x)
			end
		end
		return best
	end
	if studio ~= "edit" then
		server.map.start()
	end
	S.run(2)
	return server
end
-- Runs a request that may wait for the store.
local function ask(f: any, ...): any
	local result: any = nil
	S.task.spawn(function(...)
		result = f(...)
	end, ...)
	S.run(20)
	return result
end
local function to(x: number, turn: number?): any
	return CFrame.new(x, 3, 0) * CFrame.Angles(0, math.rad(turn or 0), 0)
end

-------------------------------------------------------------------------------
local a, b = newServer(MAP), newServer(MAP)
local ann, bob = a.join(1), b.join(2)

check("a move is seen at once in its own server", a.map.move(ann, a.at("Oak", 20), to(25, 90)).unsaved == 1 and a.at("Oak", 25) ~= nil and a.at("Oak", 20) == nil)
check("with its turn", math.abs(T.getPivot(a.at("Oak", 25)).LookVector.X) > 0.99)
S.run(5)
check("but in no other before it is saved", b.at("Oak", 20) ~= nil and store.writes == 0)
a.map.delete(ann, a.at("Prop_Cart", 60))
check("a deleted thing is gone, and a fan may be moved", a.at("Prop_Cart", 60) == nil and a.map.move(ann, a.at("Prop_Fan", 70), to(72)).ok)
check("a part of a thing counts as the thing", a.map.move(ann, a.at("Prop_Fan", 72):FindFirstChild("Body"), to(74)).unsaved == 3 and a.at("Prop_Fan", 74) ~= nil)
check("the tag comes along", a.at("Prop_Fan", 74):HasTag("FV_Spin"))

for _, one in { { "Prop_Shop", 80 }, { "Prop_Spot", 90 }, { "Gate", 100 }, { "Arch", 110 } } do
	local thing = a.at(one[1], one[2])
	check(one[1] .. " stays put", not a.map.move(ann, thing, to(0)).ok and not a.map.delete(ann, thing).ok and a.at(one[1], one[2]) ~= nil)
end
check("nonsense is refused", not a.map.move(ann, "Oak", to(0)).ok and not a.map.move(ann, a.world, to(0)).ok and not a.map.delete(ann, nil).ok)
check("nothing leaves the world or falls out of it", not a.map.move(ann, a.at("Oak", 0), to(5000)).ok and not a.map.move(ann, a.at("Oak", 0), CFrame.new(0, -400, 0)).ok)

local result = ask(a.map.save, ann)
check("saving works", result.ok and result.count == 3 and result.unsaved == 0 and store.writes == 1, result.error)
check("and the other server follows within seconds", b.at("Oak", 25) ~= nil and b.at("Oak", 20) == nil and b.at("Prop_Cart", 60) == nil and b.at("Prop_Fan", 74) ~= nil)
check("the same kind of tree next to it stays", b.at("Oak", 0) ~= nil and b.at("Oak", 40) ~= nil)
local c = newServer(MAP)
check("a new server has it from the start", c.at("Oak", 25) ~= nil and c.at("Prop_Cart", 60) == nil and math.abs(T.getPivot(c.at("Oak", 25)).LookVector.X) > 0.99)

-- Undo, putting back, bringing back
a.map.undo(ann)
check("undo after saving", a.at("Prop_Fan", 72) ~= nil)
a.map.undo(ann)
a.map.undo(ann)
check("undo brings back what was deleted", a.at("Prop_Cart", 60) ~= nil and a.at("Prop_Fan", 70) ~= nil)
a.map.undo(ann)
check("and the first one, then there is no more", a.at("Oak", 20) ~= nil and not a.map.undo(ann).ok)
check("discard goes back to what was saved", a.map.discard(ann).unsaved == 0 and a.at("Oak", 25) ~= nil and a.at("Prop_Cart", 60) == nil and a.at("Prop_Fan", 74) ~= nil)
result = b.map.bringBack(bob, Vector3.new(0, 3, 0))
check("another admin in another server brings it back", result.ok and result.distance == 60 and b.at("Prop_Cart", 60) ~= nil and not b.map.bringBack(bob, Vector3.zero).ok)
b.map.reset(bob, b.at("Oak", 25))
check("and puts a tree back", b.at("Oak", 20) ~= nil and not b.map.reset(bob, b.at("Oak", 20)).ok)
deliver = false
ask(b.map.save, bob)
check("a message that got lost", a.at("Oak", 25) ~= nil)
S.run(310)
check("is made up for in five minutes", a.at("Oak", 20) ~= nil and a.at("Prop_Cart", 60) ~= nil and a.at("Prop_Fan", 74) ~= nil and c.at("Oak", 20) ~= nil)
deliver = true

-- Two at once
a.map.move(ann, a.at("Oak", 0), to(3))
b.map.move(bob, b.at("Oak", 40), to(44))
ask(b.map.save, bob)
check("someone else's save leaves mine alone", a.at("Oak", 3) ~= nil and a.at("Oak", 44) ~= nil)
ask(a.map.save, ann)
check("and both are kept", b.at("Oak", 3) ~= nil and b.at("Oak", 44) ~= nil)

-- Trouble with the store
local calls = store.calls
store.fails = function()
	return "before"
end
a.map.move(ann, a.at("Oak", 3), to(6))
result = ask(a.map.save, ann)
check("when Roblox can't save it says so, after four tries", not result.ok and store.calls == calls + 4 and a.at("Oak", 6) ~= nil)
store.fails = function(n)
	return if n == calls + 5 then "after" else nil
end
result = ask(a.map.save, ann)
check("and the next time it works, also if the answer got lost once", result.ok and result.unsaved == 0 and b.at("Oak", 6) ~= nil, result.error)
store.slow = function()
	return 3
end
S.task.spawn(a.map.save, ann)
a.map.move(ann, a.at("Oak", 6), to(7))
local saved
S.task.spawn(function()
	saved = a.map.save(ann)
end)
a.map.move(ann, a.at("Oak", 7), to(8))
S.run(20)
check("what moves during a save isn't lost", saved.ok and saved.unsaved == 1 and a.at("Oak", 8) ~= nil and b.at("Oak", 7) ~= nil)
store.slow = function()
	return 0.2
end

-- Leaving, and the server closing
a.leave(ann)
S.run(5)
check("leaving saves", b.at("Oak", 8) ~= nil)
b.map.move(bob, b.at("Oak", 8), to(9))
b.close()
S.run(5)
check("and so does a server that closes", c.at("Oak", 9) ~= nil)

-- An update of the game
local updated = table.clone(MAP)
updated[1] = { "Nature/Trees", "Oak", 0.3, 0.2 } -- a hair off, as a new bake may be
updated[3] = { "Nature/Trees", "Oak", 47, 0 } -- somewhere else
table.remove(updated, 5) -- the fan is out
local d = newServer(updated)
check("after an update it is still moved", d.at("Oak", 9) ~= nil and d.at("Oak", 0.3) == nil)
check("what the update moved stands where the update says", d.at("Oak", 47) ~= nil and d.at("Oak", 44) == nil)
local dan = d.join(4)
d.map.move(dan, d.at("Oak", 9), to(12))
ask(d.map.save, dan)
local count = 0
for _ in store.read("World0").edits do
	count += 1
end
check("and it stays one change in the store, next to the ones that wait", count == 3, count)
check("servers of before the update follow too", c.at("Oak", 12) ~= nil)

-- Each place only its own world
local far = newServer(MAP, { 1 })
local fay = far.join(5)
far.map.move(fay, far.at("W1_Rock", 5000), to(5010))
ask(far.map.save, fay)
check("world 1 has a key of its own", store.read("World1") ~= nil and c.at("W1_Rock", 5010) ~= nil)
check("and its place leaves the farm's alone", far.at("Oak", 0) ~= nil)

-- Studio
local play = newServer(MAP, nil, "play")
local pat = play.join(6)
local before = store.saved.World0
play.map.move(pat, play.at("Oak", 0), to(30))
ask(play.map.save, pat)
check("playing in Studio has a map of its own", store.saved.World0 == before and store.read("Studio_World0") ~= nil)
local edit = newServer(MAP, nil, "edit")
local text = ask(edit.map.intoStudio)
check("and the changes can be taken into the place file", type(text) == "string" and edit.at("Oak", 12) ~= nil and edit.at("Prop_Fan", 74) ~= nil and edit.at("W1_Rock", 5010) ~= nil, text)
text = ask(edit.map.intoStudio)
check("twice does no harm", type(text) == "string" and edit.at("Oak", 12) ~= nil)

-- Only for admins
c.admin().start()
local cat = c.join(7)
cat.GetAttribute = function() end
local names = { "AdminMapMove", "AdminMapAdd", "AdminMapDelete", "AdminMapReset", "AdminMapBringBack", "AdminMapUndo", "AdminMapDiscard", "AdminMapSave" }
for _, name in names do
	local answer = c.requests[name](cat, { thing = c.at("Oak", 12), cframe = to(13) })
	check(name .. " is refused to a player", answer.ok == false and c.at("Oak", 12) ~= nil)
end
c.admins[7] = true
check("and works for an admin", c.requests.AdminMapMove(cat, { thing = c.at("Oak", 12), cframe = to(13) }).ok and c.at("Oak", 13) ~= nil and not c.requests.AdminMapMove(cat, { thing = c.at("Oak", 13) }).ok)

-- Adding pieces
store.saved.World0 = nil
local one, two = newServer(MAP), newServer(MAP)
local amy, ben = one.join(21), two.join(22)
local PIE = "Prop_Mkt_Pie"
local function pies(server: any): number
	local n = 0
	for _, d in server.world:GetDescendants() do
		n += if d.Name == PIE then 1 else 0
	end
	return n
end
check("only pieces of the list can be added", not one.map.add(amy, "Prop_Cart", to(30)).ok and not one.map.add(amy, nil, to(30)).ok and not one.map.add(amy, PIE, CFrame.new(0, -400, 0)).ok)
result = one.map.add(amy, PIE, to(30, 90))
check("a piece is added", result.ok and result.unsaved == 1 and result.name == PIE and one.at(PIE, 30) ~= nil and math.abs(T.getPivot(one.at(PIE, 30)).LookVector.X) > 0.99, result.error)
local glow = one.at(PIE, 30):FindFirstChild("Glow"):FindFirstChildOfClass("PointLight")
check("its leaves are soft, and its lantern is lit at night", one.at(PIE, 30):FindFirstChild("Soft").CanCollide == false and one.at(PIE, 30):FindFirstChild("Body").CanCollide and glow:HasTag("NightLight"))
one.map.undo(amy)
check("undo takes it away", one.at(PIE, 30) == nil and one.map.save(amy).unsaved == 0)
one.map.add(amy, PIE, to(30))
one.map.add(amy, PIE, to(35))
one.map.move(amy, one.at(PIE, 35), to(37))
check("it can be moved, but has no first place", one.at(PIE, 37) ~= nil and not one.map.reset(amy, one.at(PIE, 37)).ok)
result = ask(one.map.save, amy)
check("saved, the other server has both", result.ok and result.unsaved == 0 and two.at(PIE, 30) ~= nil and two.at(PIE, 37) ~= nil, result.error)
local three = newServer(MAP)
check("and a new one too, once each", three.at(PIE, 30) ~= nil and three.at(PIE, 37) ~= nil)
two.map.move(ben, two.at(PIE, 30), to(32))
two.map.delete(ben, two.at(PIE, 37))
ask(two.map.save, ben)
check("somebody else moves one and deletes the other", one.at(PIE, 32) ~= nil and one.at(PIE, 30) == nil and one.at(PIE, 37) == nil and three.at(PIE, 32) ~= nil)
result = three.map.bringBack(three.join(23), Vector3.new(37, 3, 0))
check("which can be brought back", result.ok and three.at(PIE, 37) ~= nil)
imported = false
local four = newServer(MAP)
check("without the models nothing breaks", four.at(PIE, 32) == nil and not four.map.add(four.join(24), PIE, to(50)).ok)
imported = true
S.run(310)
check("and they come once it has them", four.at(PIE, 32) ~= nil and pies(four) == 1)
-- Into the place file and published from there
local file = newServer(MAP, nil, "edit")
ask(file.map.intoStudio)
ask(file.map.intoStudio)
check("taken into the place file it is there once", pies(file) == 1 and file.at(PIE, 32) ~= nil, pies(file))
check("and carries its key", file.at(PIE, 32):GetAttribute("FV_Added") ~= nil)
local published = newServer(MAP, nil, nil, file.at(PIE, 32))
check("a server of that place doesn't make a second one", pies(published) == 1 and published.at(PIE, 32) ~= nil, pies(published))
published.map.move(published.join(25), published.at(PIE, 32), to(34))
check("and it can still be moved", published.at(PIE, 34) ~= nil and pies(published) == 1)
-- Another world of the same place, and the most there can be
check("in World 1 it goes in that world's folder", one.map.add(amy, PIE, to(5020)).ok and string.find(one.at(PIE, 5020):GetFullName(), "World1") ~= nil)
local more = 0
while one.map.add(amy, PIE, to(200)).ok and more < 400 do
	more += 1
end
check("there is a most", more == 299, more)
check("and adding is for admins, with a place to go", one.map.discard(amy).unsaved == 0 and pies(one) == 1)
one.admin().start()
one.admins[21] = true
amy.GetAttribute = function() end
check("an admin's request adds it", one.requests.AdminMapAdd(amy, { asset = PIE, cframe = to(50) }).ok and not one.requests.AdminMapAdd(amy, { asset = PIE }).ok and one.at(PIE, 50) ~= nil)
one.map.discard(amy)

-- The crates are thinned out, once
local CRATES = {}
for i = 0, 19 do
	table.insert(CRATES, { "Village/Props", "Crate", i * 40, 0 })
end
table.insert(CRATES, { "Village/Props", "Barrel", 20, 0 })
store.saved.World0 = nil
local function crates(server: any): { number }
	local list = {}
	for _, d in server.world:GetDescendants() do
		if d.Name == "Crate" then
			table.insert(list, math.round(T.getPivot(d).X))
		end
	end
	table.sort(list)
	return list
end
-- As it was before: an admin moves one beside another
store.saved.World0 = nil
store.fails = function()
	return "before"
end
local early = newServer(CRATES)
check("no crate goes while the store is out of reach", #crates(early) == 20)
store.fails = function()
	return nil
end
local eve = early.join(8)
early.map.move(eve, early.at("Crate", 40), to(126))
ask(early.map.save, eve)
local tidied = newServer(CRATES)
S.run(5)
local now = crates(tidied)
check("most crates go", #now >= 5 and #now <= 8, table.concat(now, " "))
check("not the one that was moved, nor the one it was put beside", table.find(now, 126) ~= nil and table.find(now, 120) ~= nil, table.concat(now, " "))
check("nor anything else", tidied.at("Barrel", 20) ~= nil)
local tim = tidied.join(9)
check("one can be brought back", tidied.map.bringBack(tim, Vector3.new(0, 3, 0)).ok and #crates(tidied) == #now + 1)
ask(tidied.map.save, tim)
local later = newServer(CRATES)
S.run(5)
check("and it isn't taken away again", #crates(later) == #now + 1 and #crates(early) == #now + 1, #crates(later))

-- The fences with things inside are thinned out, once, each with what is in it
local PENS = { { "Village/Fences", "RailFence", 0, 900 }, { "Village/Props", "HayBale", 15, 900 }, { "Village/Props", "HayBale", 17, 900 } } -- a fence along a path, hay beside it
for i = 1, 8 do
	local x = i * 60
	for _, one in { { "Fences", "RailFence", 0, 0 }, { "Props", "HayBale", 5, 0 }, { "Props", "Trough", -6, 0 }, { "Props", "MilkChurn", 0, 8 }, { "Props", "Cart", 20, 0 }, { "Props", "Bench", 12, 0 } } do
		table.insert(PENS, { "Village/" .. one[1], one[2], x + one[3], one[4] })
	end
end
local function pens(server: any): (number, number, number)
	local fences, whole, things = 0, 0, 0
	for i = 1, 8 do
		local n = 0
		for _, one in { { "RailFence", 0 }, { "HayBale", 5 }, { "Trough", -6 }, { "MilkChurn", 0 }, { "Cart", 20 } } do
			n += if server.at(one[1], i * 60 + one[2]) then 1 else 0
		end
		fences += if server.at("RailFence", i * 60) then 1 else 0
		whole += if n == 5 then 1 else 0
		things += n
	end
	return fences, whole, things
end
store.saved.World0 = nil
store.fails = function()
	return "before"
end
early = newServer(PENS)
store.fails = function()
	return nil
end
local moe = early.join(31)
early.map.move(moe, early.at("HayBale", 125), to(127)) -- in the second one
ask(early.map.save, moe)
local fenced = newServer(PENS)
S.run(5)
local fences, whole, things = pens(fenced)
check("most fenced spots go, and one that an admin changed stays", fences == 3 and fenced.at("HayBale", 127) ~= nil and fenced.at("RailFence", 120) ~= nil and fenced.at("Cart", 140) ~= nil, fences)
check("each goes whole or stays whole", whole == 2 and things == 14, whole .. " " .. things)
check("a fence along a path stays, and benches", fenced.at("RailFence", 0) ~= nil and fenced.at("HayBale", 15) ~= nil and fenced.at("Bench", 72) ~= nil and fenced.at("Bench", 492) ~= nil)
check("the crates' mark doesn't stop it", store.read("World0").thinned == true)
local ida = fenced.join(32)
fenced.map.bringBack(ida, Vector3.new(300, 3, 0))
ask(fenced.map.save, ida)
local again = newServer(PENS)
S.run(5)
local _, _, after = pens(again)
check("and it happens only once", after == things + 1, after)

check("no errors", #S.errors == 0, S.errors[1])
print(if failed == 0 then "all fine" else failed .. " failed")
if failed > 0 then
	error("failed")
end
