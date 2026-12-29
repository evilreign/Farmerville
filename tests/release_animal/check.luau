-- Letting an animal go: the real ReleaseService, FarmAnimalService, AnimalService, LeadService
-- and PlayerData on a pretend server (tests/leaving/server.luau).
--   lune run tests/release_animal/check.luau
local CFrame = require("@lune/roblox").CFrame
local serde = require("@lune/serde")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end

local store = World.newStore()
do
	local PlayerData = World.newServer(store).PlayerData
	local data = PlayerData.defaultData()
	data.landTier, data.barnTier = 2, 2
	data.barn = { x = 0, z = 20, yaw = 0 }
	for i = 1, 14 do
		table.insert(data.animals, { uid = "A" .. i, variant = "Pig_Pink", size = 2, finish = if i == 1 then "Gold" else nil, name = "A" .. i, water = 7, food = 3, grow = 11 })
	end
	data.animals[14].placed = { x = 5, z = 5, yaw = 0 }
	store.saved.u_1 = serde.encode("json", PlayerData.serialize(data))
end
local server = World.newServer(store)
local Chase = server.run("src/server/Services/ChaseService")
local models = {}
local fails = false
function Chase.letOut(at, variant, size, finish)
	if fails then
		return nil
	end
	local attributes: any = { Variant = variant, Size = size, Finish = finish }
	local model = { Parent = true, at = at }
	function model.GetAttribute(_, key)
		return attributes[key]
	end
	function model.SetAttribute(_, key, value)
		attributes[key] = value
	end
	table.insert(models, model)
	return model
end
function Chase.remove(model)
	model.Parent = nil
end
local player, other = server.join(1), server.join(2)
World.run(12)
local Farm = server.run("src/server/Services/FarmAnimalService")
local Animals = server.run("src/server/Services/AnimalService")
local Release = server.run("src/server/Services/ReleaseService")
do
	local plot = server.PlotService.getPlotState(server.PlotService.getPlotId(player)).info.cframe
	check("knows whose farm a spot is on", Farm.farmAt(plot.Position) == player and Farm.farmAt((plot * CFrame.new(0, 0, 900)).Position) == nil)
end
local land: any = nil
Farm.farmAt = function()
	return land
end
local function ask(who, uid: any, confirmed: any?)
	local result: any = nil
	server.ask("ReleaseAnimal", who, { uid = uid, confirmed = confirmed }, function(answer)
		result = answer
	end)
	return result
end
local function has(who, uid: string): boolean
	return Animals.find(who, uid) ~= nil
end

check("asks to be confirmed", not ask(player, "A1").ok and has(player, "A1"))
check("not somebody else's animal", not ask(other, "A1", true).ok and has(player, "A1"))
check("not one that stands on the farm", not ask(player, "A14", true).ok and has(player, "A14"))
local Trading = server.run("src/shared/Config/Trading")
player:SetAttribute(Trading.ATTRIBUTE, true)
check("not during a trade", not ask(player, "A1", true).ok and has(player, "A1"))
player:SetAttribute(Trading.ATTRIBUTE, nil)
land = other
check("not on somebody else's farm", not ask(player, "A1", true).ok and has(player, "A1"))
land = player
fails = true
check("kept when there is no room for it", not ask(player, "A1", true).ok and has(player, "A1"))
fails = false
check("nothing came out so far", #models == 0, #models)

local before = #server.PlayerData.get(player).animals
local result = ask(player, "A1", true)
check("on their own farm: let go", result.ok and not has(player, "A1") and #models == 1, result.error)
check("the same animal, out in the world", models[1]:GetAttribute("Variant") == "Pig_Pink" and models[1]:GetAttribute("Size") == 2 and models[1]:GetAttribute("Finish") == "Gold")
check("wary of the one who let it go, not of others", models[1]:GetAttribute("Wary_1") ~= nil and models[1]:GetAttribute("Wary_2") == nil)
check("only once", not ask(player, "A1", true).ok and #models == 1 and #server.PlayerData.get(player).animals == before - 1)
World.run(5)
local saved = store.saved.u_1
check("saved at once", string.find(saved, '"A1"', 1, true) == nil and string.find(saved, '"A2"', 1, true) ~= nil)

local function indexed(who): number
	local n = 0
	for _, sections in server.PlayerData.get(who).index do
		for _, count in sections do
			n += count
		end
	end
	return n
end
local mine, theirs = indexed(player), indexed(other)
local rec = Animals.capture(other, "Pig_Pink", 2, "Gold", Animals.released[models[1]])
check("whoever catches it owns it, as hungry and as grown as it was", rec and has(other, rec.uid) and rec.food == 3 and rec.water == 7 and rec.grow == 11 and rec.finish == "Gold")
check("and it counts in their index", indexed(other) > theirs)
Animals.capture(player, "Pig_Pink", 2, nil, { by = 1, water = 1, food = 1, grow = 1 })
check("your own back again doesn't", indexed(player) == mine)
models[1].Parent = nil

for i = 2, 11 do
	assert(ask(player, "A" .. i, true).ok, i)
end
check("ten at the same time", not ask(player, "A12", true).ok and has(player, "A12"))
models[2]:SetAttribute("ChasedBy", 2)
models[3]:SetAttribute("LedBy", 2)
World.run(560)
check("still there after nine minutes", models[4].Parent ~= nil)
World.run(60)
check("gone after ten", models[4].Parent == nil and models[11].Parent == nil)
check("but not out of a chase or off a lasso", models[2].Parent ~= nil and models[3].Parent ~= nil)
models[2]:SetAttribute("ChasedBy", nil)
World.run(10)
check("gone once it got away", models[2].Parent == nil and models[3].Parent ~= nil)
check("room for more again", ask(player, "A12", true).ok)

print(if failed == 0 then "All good." else failed .. " failed.")
if failed > 0 then
	error("failed")
end
