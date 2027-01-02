-- What counts as newly found in the animal index, with the real server code (tests/leaving/server.luau).
--   lune run tests/new_finds/check.luau
-- The number and the "New" on the cards: tests/menus/check.luau.
local process = require("@lune/process")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local store = World.newStore()
local server = World.newServer(store)
local me = server.join(1)
World.run(5)
local function listed(): string
	local refs = {}
	for ref in server.PlayerData.get(me).newIndex do
		table.insert(refs, ref)
	end
	table.sort(refs)
	return table.concat(refs, " ")
end
local AnimalService = server.run("src/server/Services/AnimalService")
local function catch(variant: string, size: number, finish: string?)
	AnimalService.capture(me, variant, size, finish)
end
local function seen(refs: any): any
	local answer: any
	server.ask("IndexSeen", me, { refs = refs }, function(result)
		answer = result
	end)
	World.run(1)
	return answer
end

check("nothing at first", listed() == "", listed())
catch("Cow_Holstein", 1)
check("the first of a kind", listed() == "Normal/Cow_Holstein", listed())
check("looked at", seen({ "Normal/Cow_Holstein", "nonsense", 5 }).ok and listed() == "", listed())
catch("Cow_Holstein", 1.2)
check("a second one is not new", listed() == "", listed())
catch("Cow_Holstein", 2)
check("but a Big one is", listed() == "Big/Cow_Holstein", listed())
catch("Horse_Bay", 1, "Gold")
check("a gold one is new in both", listed() == "Big/Cow_Holstein Gold/Horse_Bay Normal/Horse_Bay", listed())
seen({ "Gold/Horse_Bay" })
catch("Horse_Black", 1, "Gold")
check("another color has the same gold card", listed() == "Big/Cow_Holstein Normal/Horse_Bay Normal/Horse_Black", listed())
check("a bad request changes nothing", not seen(nil).ok and listed() ~= "")

server.leave(me)
World.run(10)
server = World.newServer(store)
me = server.join(1)
World.run(5)
check("still new on another server", listed() == "Big/Cow_Holstein Normal/Horse_Bay Normal/Horse_Black", listed())

local AnimalIndex = server.run("src/shared/AnimalIndex")
local cleaned = AnimalIndex.cleanNew({ ["Big/Cow_Holstein"] = true, ["Huge/Cow_Holstein"] = true, junk = true, [3] = true }, { Cow_Holstein = { Big = 1 } })
check("a save keeps only what was caught", cleaned["Big/Cow_Holstein"] and next(cleaned, "Big/Cow_Holstein") == nil and next(AnimalIndex.cleanNew(nil, {})) == nil)

print(if failed == 0 then "All good." else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
