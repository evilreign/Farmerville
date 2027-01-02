-- Leaving the game with an animal: what is saved, with the real server code against a
-- pretend data store (tests/leaving/server.luau).
--   lune run tests/leaving/check.luau
-- Every time the rest of the save has to be the same, with exactly one new animal, and an
-- old save may never replace a newer one.
local process = require("@lune/process")
local serde = require("@lune/serde")
local World = require("./server")

-- To see an older PlayerData fail: lune run tests/leaving/check.luau <file>
local swap = if process.args[1] then { ["src/server/Services/PlayerData"] = process.args[1] } else nil

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function count(t: any): number
	local n = 0
	for _ in t do
		n += 1
	end
	return n
end
local function difference(a: any, b: any, at: string): string?
	if type(a) ~= "table" or type(b) ~= "table" then
		return if a == b or (type(a) == "number" and type(b) == "number" and math.abs(a - b) < 1e-6) then nil else string.format("%s: %s, now %s", at, tostring(a), tostring(b))
	end
	for key, value in a do
		local found = difference(value, b[key], at .. "." .. tostring(key))
		if found then
			return found
		end
	end
	for key in b do
		if a[key] == nil then
			return at .. "." .. tostring(key) .. " is new"
		end
	end
	return nil
end

-- A farm that has been played on.
local function farm(server: any, userId: number): string
	local PlayerData = server.PlayerData
	local data = PlayerData.defaultData()
	data.coins, data.landTier, data.barnTier, data.rebirths = 123456 + userId, 2, 2, 1
	data.barn = { x = 0, z = 20, yaw = 0 }
	data.inventory = { trough_plastic = 3, feedtrough_plastic = 2 }
	data.items = { { uid = "trough1", id = "trough_plastic", x = 1, y = 0.4, z = 22, yaw = 0, water = 5 } }
	data.levels.speed = { level = 7, xp = 3 }
	data.tickets = { ["1_1"] = 4 }
	data.unlockedZone = 2
	for i, placed in { false, { x = 0, z = 20, yaw = 0 } } :: { any } do
		table.insert(data.animals, { uid = "old" .. i, variant = "Cow_Holstein", size = 1.2, name = "Bess " .. i, water = 9, food = 9, grow = 10, placed = placed or nil })
	end
	data.index = { Cow_Holstein = { ["1"] = 2 } }
	return serde.encode("json", PlayerData.serialize(PlayerData.sanitize(PlayerData.serialize(data))))
end

-- Nothing in the save but the new animals may differ. Animals walk about and get hungry.
local function compare(before: any, after: any, new: number, open: boolean?): string?
	local a, b = table.clone(before), table.clone(after)
	if b.session and b.session.open ~= (open == true) then
		return "session.open is " .. tostring(b.session.open)
	end
	for _, key in { "savedAt", "session", "index", "orders", "newItems", "newIndex" } do
		a[key], b[key] = nil, nil
	end
	a.animals, b.animals = {}, {}
	local seen = {}
	for _, animal in after.animals do
		if seen[animal.uid] then
			return "the same animal twice"
		end
		seen[animal.uid] = animal
	end
	for _, animal in before.animals do
		local now = seen[animal.uid]
		if not now or now.name ~= animal.name or now.size ~= animal.size or (now.placed == nil) ~= (animal.placed == nil) then
			return animal.name .. " changed or is gone"
		end
	end
	if count(seen) ~= #before.animals + new then
		return string.format("%d new animals, not %d", count(seen) - #before.animals, new)
	end
	return difference(a, b, "save")
end

local store, first
local function start(players: number): ({ any }, { any })
	store = World.newStore()
	first = World.newServer(store, swap)
	local all, before = {}, {}
	for i = 1, players do
		store.saved["u_" .. i] = farm(first, i)
		before[i] = store.read("u_" .. i)
	end
	for i = 1, players do
		all[i] = first.join(i)
	end
	World.run(12)
	return all, before
end
local function saved(i: number): any
	return store.read("u_" .. i)
end
local function expect(name: string, before: any, i: number, new: number, open: boolean?)
	local wrong = compare(before, saved(i), new, open)
	check(name, wrong == nil, wrong)
end

-------------------------------------------------------------------------------
print("-- leaving")
local players, before = start(1)
first.catch(players[1], "Horse_Bay", 2)
World.run(5)
first.leave(players[1])
World.run(10)
expect("with a caught animal: it is in the save, and nothing else changed", before[1], 1, 1)
local new
for _, animal in saved(1).animals do
	new = if string.sub(animal.uid, 1, 3) ~= "old" then animal else new
end
check("in the barn, the right kind and size, with its own name", new and new.placed ~= nil and new.variant == "Horse_Bay" and new.size == 2 and #new.name > 0)
check("counted once in the index", saved(1).index.Horse_Bay ~= nil and count(saved(1).index.Horse_Bay) == 1)

players, before = start(1)
first.catch(players[1], "Horse_Bay", 2)
World.run(0.1)
first.leave(players[1])
World.run(10)
expect("before the lasso was even on", before[1], 1, 1)

players, before = start(1)
World.run(5)
first.leave(players[1])
World.run(10)
expect("without one: no new animal", before[1], 1, 0)

players, before = start(1)
first.catch(players[1], "Horse_Bay", 2)
players[1].CharacterRemoving:Fire()
first.leave(players[1])
World.run(10)
expect("dying and leaving at once: one animal", before[1], 1, 1)

players, before = start(1)
store.slow = function()
	return 5
end
World.task.spawn(first.PlayerData.save, players[1]) -- an autosave, still going
World.run(1)
first.catch(players[1], "Horse_Bay", 2)
World.run(1)
first.leave(players[1])
World.run(30)
expect("while an autosave is still going", before[1], 1, 1)

players, before = start(1)
store.slow = function()
	return 5
end
first.PlayerData.markDirty(players[1])
World.task.spawn(first.PlayerData.save, players[1])
World.run(1)
first.PlayerData.get(players[1]).coins += 50
first.PlayerData.markDirty(players[1])
World.run(10)
first.heartbeat:Fire(first.PlayerData.AUTOSAVE_SECONDS + 1)
World.run(10)
check("coins earned during an autosave are in the next one", saved(1).coins == before[1].coins + 50, saved(1).coins)

print("-- naming")
for _, stage in { "the name box is open", "the name is being checked", "the name was just saved" } do
	players, before = start(1)
	first.catch(players[1], "Horse_Bay", 2)
	World.run(5)
	first.LeadService.bringHome(players[1])
	World.run(1)
	local uid = first.named[1].uid
	if stage ~= "the name box is open" then
		first.filterTakes = if stage == "the name is being checked" then 3 else 0.1
		first.ask("RenameAnimal", players[1], { uid = uid, name = "Comet" })
		World.run(1)
	end
	first.leave(players[1])
	World.run(15)
	expect("leaving while " .. stage, before[1], 1, 1)
	for _, animal in saved(1).animals do
		if animal.uid == uid then
			check("  its name", if stage == "the name was just saved" then animal.name == "Comet" else #animal.name > 0, animal.name)
		end
	end
end

print("-- the server closing")
for _, closersFirst in { true, false } do
	for _, slow in { 0.2, 6 } do
		players, before = start(8)
		store.slow = function()
			return slow
		end
		for i, player in players do
			if i % 2 == 0 then
				World.task.spawn(first.PlayerData.save, player)
			end
			if i ~= 8 then
				first.catch(player, "Horse_Bay", i)
			end
		end
		World.run(1)
		first.close(closersFirst)
		World.run(30)
		local wrong: string? = nil
		for i in players do
			local found = compare(before[i], saved(i), if i == 8 then 0 else 1)
			wrong = wrong or (found and "player " .. i .. ": " .. found)
		end
		check(string.format("8 players, 7 with an animal, %s, answers take %g s", if closersFirst then "closing first" else "players gone first", slow), wrong == nil, wrong)
	end
end

print("-- saving fails or is slow")
for _, how in { "before", "after" } do
	players, before = start(1)
	first.catch(players[1], "Horse_Bay", 2)
	World.run(5)
	local from = store.calls
	store.fails = function(n)
		return if n <= from + 4 then how else nil
	end
	first.leave(players[1])
	World.run(40)
	expect("4 failures in a row, " .. (if how == "after" then "though it was written" else "nothing written"), before[1], 1, 1)
end
players, before = start(1)
first.catch(players[1], "Horse_Bay", 2)
World.run(5)
store.fails = function()
	return "before"
end
first.leave(players[1])
World.run(60)
check("it never works: the last save stays as it was", compare(before[1], saved(1), 0, true) == nil, compare(before[1], saved(1), 0, true))
check("and the server has let go of them", not first.PlayerData.isLoaded(players[1]))

print("-- rejoining another server at once")
local function rejoin(name: string, slow: number, wait: number, sameServer: boolean?)
	players, before = start(1)
	first.catch(players[1], "Horse_Bay", 2)
	World.run(5)
	store.slow = function()
		return slow
	end
	local second = if sameServer then first else World.newServer(store, swap)
	first.leave(players[1])
	World.run(wait)
	store.slow = function()
		return 0.2 -- only what the old server sent is slow
	end
	local again = second.join(1)
	World.run(60)
	local data = second.PlayerData.get(again)
	check(name .. ": the animal is there", data ~= nil and #data.animals == 3, data and #data.animals)
	if data then
		data.coins += 77
	end
	second.leave(again)
	World.run(60)
	before[1].coins += 77
	expect("  and leaving there keeps it all", before[1], 1, 1)
end
rejoin("quick answers", 0.2, 0, false)
rejoin("answers take 4 s", 4, 0.5, false)
rejoin("answers take 14 s", 14, 1, false)
rejoin("the same server", 4, 0.5, true)

players, before = start(1)
first.catch(players[1], "Horse_Bay", 2)
World.run(5)
local from = store.calls
store.fails = function(n)
	return if n > from and n <= from + 3 then "before" else nil
end
first.leave(players[1])
World.run(0.5)
store.fails = function(n)
	return if n == from + 1 or n == from + 3 then "before" else nil
end
local second = World.newServer(store, swap)
local again = second.join(1)
World.run(60)
check("the old server has to try again: the animal is there", #second.PlayerData.get(again).animals == 3)

-- The old server is stuck for longer than anyone waits.
players, before = start(1)
first.catch(players[1], "Horse_Bay", 2)
World.run(5)
store.slow = function()
	return 50
end
first.leave(players[1])
World.run(0.1)
store.slow = function()
	return 0.2
end
second = World.newServer(store, swap)
again = second.join(1)
World.run(35)
local data = second.PlayerData.get(again)
check("the old server is stuck: they can play after 30 s", data ~= nil)
if data then
	data.coins += 1000
end
second.leave(again)
World.run(60)
before[1].coins += 1000
expect("  and its late save doesn't replace the newer one", before[1], 1, 0)

-- A server that crashed never closed its visit.
players, before = start(1)
second = World.newServer(store, swap)
again = second.join(1)
World.run(35)
check("after a crash the farm loads again", second.PlayerData.get(again) ~= nil and second.PlayerData.get(again).coins == before[1].coins)
second.leave(again)
World.run(10)
expect("  and saves again", before[1], 1, 0)

print("-- leaving during the loading screen")
store = World.newStore()
first = World.newServer(store, swap)
store.saved.u_1 = farm(first, 1)
before = { saved(1) }
store.slow = function()
	return 3
end
local early = first.join(1)
World.run(1)
first.leave(early)
World.run(30)
expect("while the farm is loading", before[1], 1, 0)
check("nothing is left behind", not first.PlayerData.isLoaded(early))
early = first.join(1)
World.run(1)
first.close(true)
World.run(30)
expect("and when the server closes then", before[1], 1, 0)

store = World.newStore()
first = World.newServer(store, swap)
local novice = first.join(5)
World.run(3)
check("a new player starts like before", first.PlayerData.get(novice).tutorial.step == first.PlayerData.defaultData().tutorial.step and first.PlayerData.get(novice).coins == first.PlayerData.defaultData().coins)
local fresh = first.PlayerData.serialize(first.PlayerData.get(novice))
second = World.newServer(store, swap)
first.catch(novice, "Horse_Bay", 1)
first.leave(novice)
novice = second.join(5)
World.run(40)
check("a new player's first animal survives a rejoin", #second.PlayerData.get(novice).animals == 1)
check("  with the starter gift once", difference(fresh.inventory, second.PlayerData.get(novice).inventory, "inventory") == nil)

store = World.newStore()
first = World.newServer(store, swap)
store.saved.u_1 = farm(first, 1)
before = { saved(1) }
store.fails = function()
	return "after"
end
early = first.join(1)
World.run(30)
check("the farm can't be loaded: they are told", string.find(first.told[#first.told], "nothing you do now is saved", 1, true) ~= nil, first.told[#first.told])
first.catch(early, "Horse_Bay", 1)
store.fails = function() end
first.leave(early)
World.run(5)
expect("  and the farm they have stays as it is", before[1], 1, 0)

print("-- all of it mixed up")
-- One player hops between three servers 150 times, catching and earning, with answers that
-- take up to 5 seconds and a third of them failing.
local seed = 11
local function dice(): number
	seed = (seed * 16807) % 2147483647
	return seed / 2147483647
end
store = World.newStore()
local servers = {}
for i = 1, 3 do
	servers[i] = World.newServer(store, swap)
end
store.saved.u_1 = farm(servers[1], 1)
before = { saved(1) }
local inARow = 0
store.slow = function()
	return dice() * 5
end
store.fails = function()
	local fail = dice() < 0.33 and inARow < 3
	inARow = if fail then inARow + 1 else 0
	return if not fail then nil elseif dice() < 0.5 then "before" else "after"
end
local caught, wrong = 0, nil :: string?
for hop = 1, 150 do
	local server = servers[math.ceil(dice() * 3)]
	local hopper = server.join(1)
	World.run(dice() * 60)
	local here = server.PlayerData.get(hopper)
	if here and not (server.PlayerData.isUnsaved and server.PlayerData.isUnsaved(hopper)) then
		here.coins += 1
		before[1].coins += 1
		if dice() < 0.3 then
			World.task.spawn(server.PlayerData.save, hopper)
			World.run(dice() * 2)
		end
		if dice() < 0.7 then
			server.catch(hopper, "Horse_Bay", 1)
			caught += 1
			World.run(dice() * 5)
		end
	end
	server.leave(hopper)
	World.run(dice() * 3)
	if hop % 10 == 0 then
		World.run(90)
		wrong = wrong or compare(before[1], saved(1), caught)
	end
end
check(string.format("150 visits, %d animals: every one is there once, and every coin", caught), wrong == nil, wrong)

-- During an update some servers still run the version without visits.
players, before = start(1)
local bare = saved(1)
bare.session = nil
store.saved.u_1 = serde.encode("json", bare)
first.leave(players[1])
World.run(10)
expect("a save by the version before this one is no obstacle", before[1], 1, 0)

-------------------------------------------------------------------------------
print("-- your own animal on the leash")
local function walkOut(): (any, any)
	players, before = start(1)
	local player = players[1]
	first.ask("LeashAnimal", player, { uid = "old2", on = true })
	local plot = first.plots[player].info.cframe
	player.Character:PivotTo(plot + (plot * World.vector(0, 3, -45) - plot.Position))
	World.run(6)
	local animal
	for _, one in first.animals() do
		animal = if one:GetAttribute("AnimalUid") == "old2" then one else animal
	end
	return player, animal
end
local function atHome(player: any, animal: any): boolean
	local p = first.plots[player].info.cframe:PointToObjectSpace(animal:GetPivot().Position)
	return math.abs(p.X) < 25 and math.abs(p.Z - 20) < 25
end
local function near(player: any, animal: any): boolean
	return (animal:GetPivot().Position - player.Character:GetPivot().Position).Magnitude < 20
end
local function isHome(name: string, player: any, animal: any)
	check(name, atHome(player, animal) and animal:GetAttribute("Leashed") == nil and animal:GetAttribute("LedBy") == nil and animal.Parent ~= nil)
end
local player, animal = walkOut()
check("it follows its owner out of the barn", near(player, animal) and not atHome(player, animal) and animal:GetAttribute("Leashed") == true)
for _, where in { "within Farmerville", "to another world" } do
	player, animal = walkOut()
	first.TravelService.leaving(player, if where == "within Farmerville" then 0 else 1)
	player.Character:PivotTo(if where == "within Farmerville" then player.Character:GetPivot() + World.vector(300, 0, 0) else first.portal)
	World.run(3)
	isHome("a teleport " .. where .. " sends it home", player, animal)
	World.run(20)
	check("  where it stays", atHome(player, animal))
end
player, animal = walkOut()
first.respawn(player)
World.run(3)
isHome("a respawn sends it home", player, animal)
first.ask("LeashAnimal", player, { uid = "old2", on = true })
World.run(3)
check("and it can go out again", animal:GetAttribute("Leashed") == true)
player, animal = walkOut()
first.ask("LeashAnimal", player, { uid = "old2", on = false })
World.run(3)
isHome("so does taking the leash off", player, animal)
for _, how in { "leaving the game", "the server closing", "a teleport and leaving at once" } do
	player, animal = walkOut()
	if how == "the server closing" then
		first.close(true)
	else
		if how ~= "leaving the game" then
			first.TravelService.leaving(player, 0)
		end
		first.leave(player)
	end
	World.run(20)
	expect(how .. " on a walk: nothing changed", before[1], 1, 0)
	for _, one in saved(1).animals do
		if one.uid == "old2" then
			check("  and its place is in the barn", one.placed ~= nil and math.abs(one.placed.x) < 25 and math.abs(one.placed.z - 20) < 25)
		end
	end
end

for i, message in World.errors do
	if i <= 5 then
		print(message)
	end
end
check("no errors in the server code", #World.errors == 0, #World.errors)
if failed > 0 then
	error(failed .. " failed")
end
