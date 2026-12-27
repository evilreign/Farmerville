-- Servers of two versions side by side, as on the night of a publish: the real code of both,
-- on the same pretend data store.
--   mkdir /tmp/old && git archive 2b7e6313 src | tar x -C /tmp/old      (place version 81)
--   lune run tests/leaving/versions.luau /tmp/old
local process = require("@lune/process")
local serde = require("@lune/serde")
local World = require("./server")

local OLD = assert(process.args[1], "say which folder the other version's src is in")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local store: any
local function newServer(): any
	return World.newServer(store)
end
local function oldServer(): any
	return World.newServer(store, nil, OLD)
end
local function saved(): any
	return store.read("u_1")
end
local function quick(): number
	return 0.2
end

-- A farm that has been played on, written by a server of version 81.
local COINS = 123456
local function begin(): any
	store = World.newStore()
	local old = oldServer()
	local PlayerData = old.PlayerData
	local data = PlayerData.defaultData()
	data.coins, data.landTier, data.barnTier, data.rebirths = COINS, 2, 2, 1
	data.barn = { x = 0, z = 20, yaw = 0 }
	data.inventory = { trough_plastic = 3, feedtrough_plastic = 2 }
	data.items = {
		{ uid = "trough1", id = "trough_plastic", x = 1, y = 0.4, z = 22, yaw = 0, water = 5 },
		{ uid = "path1", id = "path_dirt", x = -20, y = 0, z = -20, yaw = 0 },
	}
	data.levels.speed = { level = 7, xp = 3 }
	data.tickets = { ["1_1"] = 4 }
	data.unlockedZone = 2
	data.tutorial = { step = "market" }
	data.upgrades.lasso = 2
	for i = 1, 3 do
		table.insert(data.animals, { uid = "old" .. i, variant = "Cow_Holstein", size = 1.2, name = "Bess " .. i, water = 9, food = 9, grow = 10, placed = if i > 1 then { x = i * 4 - 10, z = 20, yaw = 0 } else nil })
	end
	data.index = { Cow_Holstein = { ["1"] = 3 } }
	store.saved.u_1 = serde.encode("json", PlayerData.serialize(PlayerData.sanitize(PlayerData.serialize(data))))
	return old
end

-- What makes a farm somebody's farm. Animals walk about and get hungry.
local function whole(data: any, coins: number, animals: number): string?
	if type(data) ~= "table" then
		return "there is no farm"
	elseif data.coins ~= coins then
		return string.format("%d coins, not %d", data.coins, coins)
	elseif #data.animals ~= animals then
		return string.format("%d animals, not %d", #data.animals, animals)
	end
	local seen = {}
	for _, animal in data.animals do
		if seen[animal.uid] then
			return "the same animal twice"
		end
		seen[animal.uid] = animal.name
	end
	for i = 1, 3 do
		if seen["old" .. i] ~= "Bess " .. i then
			return "Bess " .. i .. " is gone"
		end
	end
	if data.landTier ~= 2 or data.barnTier ~= 2 or data.rebirths ~= 1 or #data.items ~= 2 or data.items[1].uid ~= "trough1" then
		return "the land, the barn or what stands there changed"
	elseif data.inventory.trough_plastic ~= 3 or data.levels.speed.level ~= 7 or data.tickets["1_1"] ~= 4 or data.unlockedZone ~= 2 or data.upgrades.lasso ~= 2 or data.tutorial.step ~= "market" then
		return "the bag, levels, tickets, upgrades or tutorial changed"
	end
	return nil
end
local function expect(name: string, data: any, coins: number, animals: number)
	local wrong = whole(data, coins, animals)
	check(name, wrong == nil, wrong)
end
-- Earns a coin and brings an animal in through the gate.
local function play(server: any, player: any)
	server.PlayerData.get(player).coins += 1
	server.catch(player, "Horse_Bay", 1)
	server.LeadService.claim(player)
	server.PlayerData.markDirty(player)
end

-------------------------------------------------------------------------------
print("-- from version 81 to the new one, and back")
local old = begin()
local new = newServer()
local player = new.join(1)
World.run(1)
expect("an 81 save, without lock data, loads at once", new.PlayerData.get(player), COINS, 3)
World.run(20)
check("and nobody is sent away", player.kicked == nil)
new.leave(player)
World.run(3)

player = old.join(1)
World.run(30)
expect("81 loads what the new version saved", old.PlayerData.get(player), COINS, 3)
play(old, player)
old.leave(player)
World.run(3)
player = new.join(1)
World.run(1)
expect("81, then new: at once, with what happened on 81", new.PlayerData.get(player), COINS + 1, 4)
World.run(30)
play(new, player)
new.catch(player, "Horse_Bay", 2)
new.leave(player)
World.run(3)
expect("the new version saves over it", saved(), COINS + 2, 6)
player = old.join(1)
World.run(1)
expect("new, then 81: at once, with what happened on the new one", old.PlayerData.get(player), COINS + 2, 6)
play(old, player)
World.run(5)
old.leave(player)
World.run(3)
player = new.join(1)
World.run(1)
expect("and back to the new one", new.PlayerData.get(player), COINS + 3, 7)
new.leave(player)
World.run(3)
expect("and saved", saved(), COINS + 3, 7)

print("-- everyone's first join")
old = begin()
new = newServer()
local farm = store.saved.u_1
local all = {}
for i = 1, 8 do
	store.saved["u_" .. i] = farm
	all[i] = new.join(i)
end
World.run(0.5)
local loaded = 0
for _, one in all do
	loaded += if new.PlayerData.isLoaded(one) then 1 else 0
end
check("8 players with 81 saves: nobody waits", loaded == 8, loaded)
World.run(40)
local away = 0
for _, one in all do
	away += if one.kicked then 1 else 0
end
check("and nobody is sent away", away == 0, away)

print("-- both saving at about the same time")
-- 81's last save takes `late` seconds; they are on the new server after half a second. In
-- `stay` seconds they leave there, or 0: they stay.
for _, late in { 0.4, 0.6, 1, 3, 8, 13 } do
	for _, stay in { 0, 1, 7 } do
		old = begin()
		new = newServer()
		store.slow = quick
		player = old.join(1)
		World.run(5)
		play(old, player)
		store.slow = function()
			return late
		end
		old.leave(player)
		store.slow = quick
		World.run(0.5)
		local again = new.join(1)
		World.run(if stay > 0 then stay else 30)
		if again.Parent then
			new.leave(again)
		end
		World.run(40)
		again = new.join(1)
		World.run(3)
		expect(string.format("81's last save comes %g s after leaving, %s: it counts", late, if stay > 0 then "leaving again after " .. stay .. " s" else "staying"), new.PlayerData.get(again), COINS + 1, 4)
	end
end
-- The other way: the new server's last save comes in after a whole visit to 81.
begin()
old, new = oldServer(), newServer()
player = new.join(1)
World.run(30)
store.slow = function()
	return 20
end
new.leave(player)
store.slow = quick
World.run(1)
player = old.join(1)
World.run(5)
play(old, player)
old.leave(player)
World.run(30)
expect("the new server's late save doesn't replace a later visit to 81", saved(), COINS + 1, 4)

-- 81 doesn't wait, so it can load a farm before the new server has saved it. That costs what
-- happened since the save before, like between two servers of 81, but never the farm.
begin()
old, new = oldServer(), newServer()
player = new.join(1)
World.run(30)
play(new, player)
World.run(1)
World.task.spawn(new.PlayerData.save, player)
World.run(1)
play(new, player)
store.slow = function()
	return 3
end
new.leave(player)
store.slow = quick
World.run(0.5)
player = old.join(1)
World.run(10)
old.leave(player)
World.run(10)
expect("81 loads before the new server has saved: the farm of the save before", saved(), COINS + 1, 4)

-- Autosaves of both, with every shift between them.
local wrong: string? = nil
for shift = 0, 20 do
	old = begin()
	new = newServer()
	player = old.join(1)
	World.run(5)
	play(old, player)
	store.slow = function()
		return 1
	end
	World.task.spawn(old.PlayerData.save, player) -- the autosave they leave during
	World.run(1.1)
	old.leave(player)
	World.run(shift / 10)
	local again = new.join(1)
	World.run(shift / 10)
	World.task.spawn(new.PlayerData.save, again)
	World.run(30)
	if again.Parent then
		new.leave(again)
	end
	World.run(10)
	wrong = wrong or whole(saved(), COINS + 1, 4)
end
check("saves of both at 21 different moments", wrong == nil, wrong)

print("-- hopping at random")
local seed = tonumber(process.args[2]) or 5
local function dice(): number
	seed = (seed * 16807) % 2147483647
	return seed / 2147483647
end
begin()
local servers = { oldServer(), oldServer(), newServer(), newServer() }
local coins, animals, kicks, blocked = COINS, 3, 0, 0
wrong = nil
store.slow = function()
	return 0.1 + dice() * 0.9
end
for hop = 1, 100 do
	local server = servers[math.ceil(dice() * 4)]
	local hopper = server.join(1)
	World.run(4)
	if not server.PlayerData.isLoaded(hopper) then
		blocked += 1
	else
		if dice() < 0.8 then
			play(server, hopper)
			coins += 1
			animals += 1
		end
		if dice() < 0.4 then
			World.task.spawn(server.PlayerData.save, hopper)
			World.run(1)
		end
		World.run(dice() * 40)
	end
	if hopper.kicked then
		kicks += 1
	else
		server.leave(hopper)
	end
	World.run(1.5 + dice() * 5) -- Roblox takes at least that long to change servers
	wrong = wrong or whole(saved(), coins, animals)
end
check(string.format("100 visits to 4 servers, %d animals: nothing is lost", animals), wrong == nil, wrong)
check("nobody was kept waiting or sent away", kicks == 0 and blocked == 0, kicks .. " and " .. blocked)

print("-- back to version 81 for everyone")
begin()
new = newServer()
player = new.join(1)
World.run(30)
new.leave(player)
World.run(3)
old = oldServer()
player = old.join(1)
World.run(1)
expect("a farm saved by the new version", old.PlayerData.get(player), COINS, 3)
old.leave(player)
World.run(3)

new = newServer()
player = new.join(1)
World.run(3)
old = oldServer() -- the new server crashed: its visit is still open
player = old.join(1)
World.run(1)
expect("one whose server crashed", old.PlayerData.get(player), COINS, 3)
old.leave(player)
World.run(3)
new = newServer()
player = new.join(1)
World.run(1)
expect("and forward again, without a wait", new.PlayerData.get(player), COINS, 3)

local function same(a: any, b: any): boolean
	if type(a) ~= "table" or type(b) ~= "table" then
		return a == b
	end
	for key, value in a do
		if not same(value, b[key]) then
			return false
		end
	end
	for key in b do
		if a[key] == nil then
			return false
		end
	end
	return true
end
for _, how in { "crashed", "saved" } do
	store = World.newStore()
	old, new = oldServer(), newServer()
	player = new.join(1)
	World.run(3)
	if how == "saved" then
		new.leave(player)
		World.run(3)
	end
	player = old.join(1)
	World.run(1)
	local got, want = table.clone(old.PlayerData.get(player)), old.PlayerData.defaultData()
	local different = {}
	want.barn, got.awaySince, got.barn = nil, nil, nil
	for key in got do
		if not same(got[key], want[key]) and key ~= "orders" then
			table.insert(different, key)
		end
	end
	check("a new player whose first server " .. how .. " starts on 81 like any new player", #different == 0, table.concat(different, ", "))
	old.leave(player)
	World.run(3)
	player = new.join(1)
	World.run(1)
	check("  and goes on with the tutorial on the new one", new.PlayerData.get(player).tutorial.step == "race", new.PlayerData.get(player).tutorial.step)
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
