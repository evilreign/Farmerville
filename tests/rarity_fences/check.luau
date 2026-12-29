-- The rarity goes up every two zones through both worlds, and each has its own fence. The real
-- configs, FarmAnimalService and PlayerData on a pretend server (tests/leaving/server.luau).
--   lune run tests/rarity_fences/check.luau
local fs = require("@lune/fs")
local serde = require("@lune/serde")
local vector2 = require("@lune/roblox").Vector2
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local store = World.newStore()
local server = World.newServer(store)
local function config(name: string): any
	return server.run("src/shared/Config/" .. name)
end
local Feed, Catalog, Rarity, Worlds = config("Feed"), config("Catalog"), config("Rarity"), config("Worlds")
local Zones = server.Animals.ZONES

print("-- the rule")
for zone, list in Zones do
	local tier = math.ceil(zone / 2)
	for _, species in list do
		local fence = Catalog.fenceFor(species)
		if Feed.tierOfSpecies(species) ~= tier or fence.stats.tier ~= tier or fence.rarity ~= Rarity.LIST[tier].name or Feed.rarityOfSpecies(species) ~= fence.rarity then
			check(species, false, fence.name)
		end
		if Feed.feedTierOfSpecies(species) ~= math.min(tier, 6) then
			check(species .. "'s feed", false, Feed.feedTierOfSpecies(species))
		end
	end
	check(string.format("zone %d: %s", zone, Rarity.LIST[tier].name), #list > 0)
end
local fences = Catalog.byCategory("Fence")
check("a fence for every rarity", #fences == #Rarity.LIST, #fences)
for tier = 7, 9 do
	local tickets, pen = Worlds.costTo(2, 2 * tier - 1 - 9), 8 * fences[tier].price
	check(string.format("%s: 8 sections cost about the tickets there (%.2f)", fences[tier].name, pen / tickets), pen / tickets > 0.9 and pen / tickets < 1.4)
end
check("the best one says so", Catalog.fenceNeed("Brachiosaurus") == "Eternal Sun Fence (Divine)", Catalog.fenceNeed("Brachiosaurus"))
check("the others: or better", Catalog.fenceNeed("Microraptor") == "Glowcap Grove Fence (Exotic) or better", Catalog.fenceNeed("Microraptor"))
for _, fence in fences do
	print("      " .. fence.name .. ": " .. fence.description)
end
check("the best feed is for everyone", Feed.lastFedZone(6) == Feed.lastZone(9))
for _, crate in Catalog.CRATES do
	local sum, new = 0, false
	for _, odd in Catalog.crateOdds(crate) do
		sum += odd.chance
		new = new or Rarity.get(odd.item.rarity).order > 6
	end
	check(crate.name .. " is as it was", math.abs(sum - 1) < 1e-9 and not new, sum)
end

print("-- the models")
local Shapes = server.run("src/shared/Models/FenceShapes")
for tier = 1, 9 do
	local whole = Shapes.INSET[tier] ~= nil and Shapes.HINGE[tier] ~= nil and Shapes.MODELS["Fence_T" .. tier .. "_Post"] ~= nil
	for i in Shapes.PANELS do
		whole = whole and Shapes.MODELS["Fence_T" .. tier .. "_Panel" .. i] ~= nil
	end
	for i in Shapes.GATES do
		whole = whole and Shapes.MODELS["Fence_T" .. tier .. "_Gate" .. i] ~= nil
	end
	check("tier " .. tier .. " is all there", whole)
end
local mesh = fs.readFile("src/shared/Models/FenceMesh.luau")
for name, parts in Shapes.MODELS do
	for part in parts do
		local kind = string.gsub(part, "^Leaf[LR]", "")
		if kind ~= "" and kind ~= "Body" and not string.find(mesh, kind .. " = rgb", 1, true) then
			check(name .. "'s " .. part .. " has its colour", false)
		end
	end
end

print("-- on the farm")
local OLD, PEN = 6, { x = 0, z = -30 }
-- A farm with one pen of this fence and three animals: from zone 9, 14 and 18.
local function farm(tier: number, old: boolean): (any, (string) -> any, any)
	local animals = {}
	for i, variant in { "Lion", "Kosmoceratops", "Brachiosaurus" } do
		table.insert(animals, { uid = variant, variant = variant .. "_x", size = 1, name = variant, water = 900, food = 900, grow = 10, placed = { x = PEN.x + 9 * i - 18, z = PEN.z, yaw = 0 } })
	end
	local data = server.PlayerData.defaultData()
	data.animals, data.landTier, data.barn = animals, 5, { x = 0, z = 20, yaw = 0 }
	local save = server.PlayerData.serialize(data)
	check("a save says that it knows the new fences", save.nineFences == true)
	if old then
		save.nineFences = nil
	end
	store = World.newStore()
	store.saved.u_1 = serde.encode("json", save)
	local now = World.newServer(store)
	local FarmPens = now.run("src/shared/FarmPens")
	local r = 20
	local c = { vector2.new(PEN.x - r, PEN.z - r), vector2.new(PEN.x + r, PEN.z - r), vector2.new(PEN.x + r, PEN.z + r), vector2.new(PEN.x - r, PEN.z + r) }
	local segments = {}
	for i = 1, 4 do
		table.insert(segments, { id = "f" .. i, a = c[i], b = c[i % 4 + 1], tier = tier })
	end
	local pens = FarmPens.build(segments, nil, nil)
	now.PlotService.pensOf = function()
		return pens
	end
	now.PlotService.fencesOf = function()
		return segments
	end
	now.PlotService.penAt = function(_, x, z)
		return FarmPens.at(pens, x, z)
	end
	local player = now.join(1)
	World.run(20)
	return now, function(uid: string): any
		for _, one in now.animals() do
			if one:GetAttribute("AnimalUid") == uid and not one:GetAttribute("Loose") then
				return one:GetAttribute("WeakFence") == true
			end
		end
		return "gone"
	end, player
end

local now, weak, player = farm(OLD, true)
check("Starlight pen from before: holds the lion", weak("Lion") == false, weak("Lion"))
check("and all that stood in it", weak("Kosmoceratops") == false and weak("Brachiosaurus") == false, tostring(weak("Kosmoceratops")) .. tostring(weak("Brachiosaurus")))
World.run(1200)
check("20 minutes later nothing has left", weak("Brachiosaurus") == false and weak("Kosmoceratops") == false)
now.leave(player)
World.run(30)
local saved = store.read("u_1")
check("saved like that", saved.nineFences == true and saved.animals[3].placed.oldFence == true and saved.animals[1].placed.oldFence == nil)
local again = World.newServer(store)
local me = again.join(1)
World.run(20)
local rec = again.PlayerData.get(me).animals[3]
check("and read back", rec.placed.oldFence == true)
again.FarmAnimalService.toBag(me, rec)
check("picked up, it goes by the new rule", rec.placed == nil)

_, weak = farm(OLD, false)
check("a new Starlight pen: holds the lion", weak("Lion") == false, weak("Lion"))
check("but none past Mythic", weak("Kosmoceratops") == true and weak("Brachiosaurus") == true, tostring(weak("Kosmoceratops")) .. tostring(weak("Brachiosaurus")))
World.run(1200)
check("20 minutes later those have walked out, the lion hasn't", weak("Lion") == false and weak("Kosmoceratops") == "gone" and weak("Brachiosaurus") == "gone")
_, weak = farm(7, false)
check("Glowcap Grove holds zone 14, not zone 18", weak("Kosmoceratops") == false and weak("Brachiosaurus") == true)
_, weak = farm(9, false)
check("Eternal Sun holds them all", weak("Lion") == false and weak("Kosmoceratops") == false and weak("Brachiosaurus") == false)

check("no errors", #World.errors == 0, World.errors[1])
assert(failed == 0, failed .. " failed")
print("all good")
