-- An animal that ran off the farm is gone for good after ten minutes: the real
-- FarmAnimalService, AnimalService and PlayerData on a pretend server (tests/leaving/server.luau).
--   lune run tests/stray/check.luau
local serde = require("@lune/serde")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local store, server, player, Chase
local function join()
	server = World.newServer(store)
	Chase = server.run("src/server/Services/ChaseService")
	function Chase.remove(model)
		model:Destroy()
	end
	server.PlotService.penAt = function(_, x, z)
		return if math.abs(x) < 20 and z < -10 and z > -50 then { key = "pen", area = 1600 } else nil
	end
	server.PlotService.pensOf = function()
		return nil
	end
	server.run("src/shared/PenWalk").leg = function()
		return nil, 0, true
	end
	player = server.join(1)
	World.run(12)
end
local function start(animals: { any })
	store = World.newStore()
	local PlayerData = World.newServer(store).PlayerData
	local data = PlayerData.defaultData()
	data.landTier, data.barnTier = 2, 2
	data.barn = { x = 0, z = 20, yaw = 0 }
	for _, one in animals do
		table.insert(data.animals, { uid = one[1], variant = "Pig_Pink", size = 1, name = one[1], water = 9, food = 9, grow = 10, placed = one[2] })
	end
	store.saved.u_1 = serde.encode("json", PlayerData.serialize(data))
	join()
end
local function record(uid: string): any
	for _, rec in server.PlayerData.get(player).animals do
		if rec.uid == uid then
			return rec
		end
	end
	return nil
end
local function model(uid: string): any
	for _, one in server.animals() do
		if one:GetAttribute("AnimalUid") == uid then
			return one
		end
	end
	return nil
end
local function told(text: string): number
	local count = 0
	for _, line in server.told do
		count += if string.find(line, text, 1, true) then 1 else 0
	end
	return count
end
local OUTSIDE = { x = 0, z = -300, yaw = 0 }
local PEN = { x = 5, z = -30, yaw = 0 }
local GONE = "for too long, and is gone for good"

print("-- it runs off")
start({ { "Out", table.clone(OUTSIDE) }, { "Home", table.clone(PEN) }, { "Bag" } })
check("it is loose, and its owner knows how long they have", record("Out").placed.loose == true and told("Out ran off your farm! Catch it within 10 minutes, or it's gone for good.") == 1)
World.run(520)
check("nothing yet after almost nine minutes", record("Out") ~= nil and model("Out") ~= nil and told("within a minute") == 0)
local left = model("Out"):GetAttribute("LooseLeft")
check("the panel has the time left", left > 60 and left < 85, left)
World.run(30)
check("one warning in the last minute", told("Out is still on the loose! Catch it within a minute") == 1 and record("Out") ~= nil)
World.run(60)
check("gone after ten minutes, model and all", record("Out") == nil and model("Out") == nil and told("Out was on the loose " .. GONE) == 1)
World.run(1300)
check("the one in its pen and the one in the bag stay", record("Home") ~= nil and model("Home") ~= nil and record("Bag") ~= nil and told(GONE) == 1)
server.leave(player)
World.run(10)
join()
check("still gone after joining again", record("Out") == nil and record("Home") ~= nil)

print("-- a chase")
start({ { "Out", table.clone(OUTSIDE) } })
World.run(560)
model("Out"):SetAttribute("ChasedBy", 1)
World.run(120)
check("never taken away in the middle of a chase", record("Out") ~= nil and model("Out") ~= nil)
Chase.catchHandlers[1](player, model("Out"))
World.run(700)
check("caught: in the bag, for good", record("Out") ~= nil and record("Out").placed == nil and told(GONE) == 0)
start({ { "Out", table.clone(OUTSIDE) } })
World.run(560)
model("Out"):SetAttribute("ChasedBy", 1)
World.run(60)
model("Out"):SetAttribute("ChasedBy", nil)
World.run(60)
check("it got away: its time goes on", record("Out") == nil)

print("-- leaving and joining")
start({ { "Out", table.clone(OUTSIDE) } })
World.run(400)
local before = record("Out").placed.strayed
server.leave(player)
World.run(3000)
join()
local after = record("Out") and record("Out").placed.strayed
check("no time goes by while its owner is away, and it doesn't start over", after ~= nil and after >= before and after < before + 20, after)
check("and they are told", told("Out is on the loose near your farm! Catch it within 3 minutes") == 1, table.concat(server.told, " | "))
World.run(200)
check("gone when the rest is over", record("Out") == nil)
start({ { "Old", { x = 0, z = -150, yaw = 0, loose = true } }, { "Older", { x = 0, z = -150, yaw = 0, loose = true } } })
check("one from before this rule gets the full ten minutes", (record("Old").placed.strayed or 0) < 15 and told("2 of your animals are on the loose") == 1, table.concat(server.told, " | "))

for _, one in World.errors do
	check("no errors", false, one)
end
if failed > 0 then
	error(failed .. " failed")
end
print("all ok")
