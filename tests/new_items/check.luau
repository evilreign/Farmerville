-- What counts as new in the inventory, with the real server code (tests/leaving/server.luau).
--   lune run tests/new_items/check.luau
-- The number and the "New" on the cards: tests/menus/check.luau.
local fs = require("@lune/fs")
local process = require("@lune/process")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local store = World.newStore()
local server = World.newServer(store)
local NewItems = server.run("src/shared/NewItems")
local me = server.join(1)
World.run(5)
local function data(): any
	return server.PlayerData.get(me)
end
local function listed(): string
	NewItems.prune(data())
	local refs = {}
	for ref in data().newItems do
		table.insert(refs, ref)
	end
	table.sort(refs)
	return table.concat(refs, " ")
end
local function mark(ref: string)
	NewItems.mark(data(), ref)
end

check("the starter gift is not new", listed() == "", listed())
data().inventory.fence_t1 = 5
data().goods.cow_milk = 2
data().crates.crate_water = 1
for _, ref in { "item/fence_t1", "good/cow_milk", "crate/crate_water", "item/trough_wooden" } do
	mark(ref)
end
data().inventory.trough_wooden = nil
check("only what is in the inventory", listed() == "crate/crate_water good/cow_milk item/fence_t1", listed())
data().goods.cow_milk = nil
check("sold: no longer new", listed() == "crate/crate_water item/fence_t1", listed())

table.insert(data().animals, { uid = "a1", variant = "Cow_Holstein", size = 1, name = "Moo", water = 1, food = 1, grow = 0 })
mark("animal/a1")
check("an animal in the bag", string.find(listed(), "animal/a1", 1, true) ~= nil)

server.leave(me)
World.run(10)
server = World.newServer(store)
me = server.join(1)
World.run(5)
check("still new on another server", listed() == "animal/a1 crate/crate_water item/fence_t1", listed())

local answer: any
server.ask("NewItemsSeen", me, { refs = { "crate/crate_water", "nonsense", 5 } }, function(result)
	answer = result
end)
World.run(1)
check("seen: only that one is no longer new", answer.ok and listed() == "animal/a1 item/fence_t1", listed())
server.ask("NewItemsSeen", me, {}, function(result)
	answer = result
end)
World.run(1)
check("a bad request changes nothing", not answer.ok and listed() == "animal/a1 item/fence_t1")

data().animals[1].placed = { x = 0, z = 20, yaw = 0 }
check("on the farm it isn't in the inventory", listed() == "item/fence_t1", listed())
data().animals[1].placed = nil
check("and picked up again it is not new", listed() == "item/fence_t1", listed())

local cleaned = NewItems.clean({ ["item/fence_t1"] = true, ["item/gone"] = true, hammer = true, [3] = true })
check("a save keeps only real things", cleaned["item/fence_t1"] and next(cleaned, "item/fence_t1") == nil and next(NewItems.clean(nil)) == nil)

-- Everything that gives something says so.
for file, marks in { ShopService = 1, CrateService = 2, FarmAnimalService = 1, LeadService = 2, TradeService = 3, AdminService = 1 } do
	local _, n = string.gsub(fs.readFile("src/server/Services/" .. file .. ".luau"), "NewItems%.mark%(", "")
	check(file .. " marks what it gives", n == marks, n)
end

print(if failed == 0 then "All good." else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
