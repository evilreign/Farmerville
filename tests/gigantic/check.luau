-- A gigantic animal can be put in any pen with enough space, whatever its long body reaches
-- over: the real FarmAnimalService on a pretend server (tests/leaving/server.luau).
--   lune run tests/gigantic/check.luau
local serde = require("@lune/serde")
local roblox = require("@lune/roblox")
local World = require("../leaving/server")
local CFrame, Vector2 = roblox.CFrame, roblox.Vector2

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local GIANT, NORMAL = 11.7, 1 -- a Brachiosaurus of that size needs 702 Sq Ft
local store = World.newStore()
local first = World.newServer(store).PlayerData
local data = first.defaultData()
data.landTier, data.barnTier = 3, 1
data.barn = { x = 0, z = 40, yaw = 0 }
for uid, size in { Giant = GIANT, Normal = NORMAL } do
	table.insert(data.animals, { uid = uid, variant = "Brachiosaurus_Moss", size = size, name = uid, water = 900, food = 900, grow = 10 })
end
store.saved.u_1 = serde.encode("json", first.serialize(data))

local server = World.newServer(store)
-- 4 studs wide and 12 long, times its size.
server.run("src/shared/AnimalNav").body = function(model)
	local size = model:GetAttribute("Size")
	return { side = 2 * size + 0.7, spine = 4 * size, height = 6 * size }
end
server.run("src/server/Services/Net").check.cframe = function(value)
	return value
end
local fences = {}
server.PlotService.fencesOf = function()
	return fences
end
local player = server.join(1)
World.run(12)
local plot = server.plots[player]
plot.records.t = { uid = "t", id = "trough_wooden", x = 10, y = 0, z = -30, yaw = 0 }

-- A square pen round (0, -24), and the farm as it is with that.
local function penOf(width: number)
	local half, v = width / 2, Vector2.new
	local corners = { v(-half, -24 - half), v(half, -24 - half), v(half, -24 + half), v(-half, -24 + half) }
	fences = {}
	for i, a in corners do
		table.insert(fences, { id = "f" .. i, a = a, b = corners[i % 4 + 1] })
	end
	plot.pens = server.run("src/shared/FarmPens").build(fences, plot.data.barn, server.run("src/shared/Config/Progression").BARN_TIERS[1])
end
penOf(75.4)

local function ask(uid: string, x: number, z: number, really: boolean?): any
	return server.requests.PlaceAnimal(player, { uid = uid, cframe = plot.info.cframe * CFrame.new(x, 0, z), check = not really })
end
local function record(uid: string): any
	for _, rec in server.PlayerData.get(player).animals do
		if rec.uid == uid then
			return rec
		end
	end
	return nil
end

local AnimalInfo = server.run("src/shared/AnimalInfo")
check("it needs about 700", math.abs(AnimalInfo.derive("Brachiosaurus_Moss", GIANT).space - 700) < 5, AnimalInfo.derive("Brachiosaurus_Moss", GIANT).space)
check("the trough and the barn it reaches over don't matter", ask("Giant", 0, -24).problem == nil, ask("Giant", 0, -24).problem)
check("its middle can't be on the trough", ask("Giant", 10, -30).problem == "Something is in the way", ask("Giant", 10, -30).problem)
check("nor can an ordinary one stand in it", ask("Normal", 10, -26).problem == "Something is in the way", ask("Normal", 10, -26).problem)
check("an ordinary one beside it is fine", ask("Normal", 0, -24).problem == nil, ask("Normal", 0, -24).problem)
penOf(60)
check("a pen that is too small still says so", string.find(ask("Giant", 0, -24).problem or "", "Not enough room") ~= nil, ask("Giant", 0, -24).problem)
local refused = ask("Giant", 0, -24, true)
check("turned down, it stays safe in the bag", not refused.ok and record("Giant").placed == nil and #server.animals() == 0)
penOf(75.4)
check("placed", ask("Giant", 0, -24, true).ok and record("Giant").placed ~= nil and #server.animals() == 1)
World.run(1500)
local placed = record("Giant") and record("Giant").placed
check("25 minutes later it is still in its pen, and not loose", placed ~= nil and not placed.loose and server.PlotService.penAt(player, placed.x, placed.z) ~= nil, placed and `{placed.x}, {placed.z}`)

for _, one in World.errors do
	check("no errors", false, one)
end
if failed > 0 then
	error(failed .. " failed")
end
print("all ok")
