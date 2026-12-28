-- "Move all" takes the animals of the pen along, with the real FarmAnimalService
-- (tests/leaving/server.luau has the rest of the server).
--   lune run tests/move_pen/animals.luau
local serde = require("@lune/serde")
local roblox = require("@lune/roblox")
local World = require("../leaving/server")
local Vector2, CFrame = roblox.Vector2, roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local store = World.newStore()
local server = World.newServer(store)
local PlayerData = server.PlayerData
local data = PlayerData.defaultData()
data.coins, data.landTier, data.barnTier = 5, 2, 2
data.barn = { x = 0, z = 20, yaw = 0 }
local PLACES = { pen = { -20, -10 }, leashed = { -14, -16 }, outside = { 6, -10 }, barn = { -8, 20 } }
for name, at in PLACES do
	table.insert(data.animals, { uid = name, variant = "Cow_Holstein", size = 1, name = name, water = 90, food = 90, grow = 10, placed = { x = at[1], z = at[2], yaw = 1 } })
end
store.saved.u_1 = serde.encode("json", PlayerData.serialize(PlayerData.sanitize(PlayerData.serialize(data))))
local player = server.join(1)
World.run(12)

local plot = server.plots[player]
local FarmPens, PenGroup = server.run("src/shared/FarmPens"), server.run("src/shared/PenGroup")
local Progression = server.run("src/shared/Config/Progression")
local function v(x, z)
	return Vector2.new(x, z)
end
local corners = { v(-28, -24), v(-4, -24), v(-4, -2), v(-28, -2) }
local fences = {}
for i, a in corners do
	table.insert(fences, { id = "f" .. i, a = a, b = corners[i % 4 + 1] })
end
plot.pens = FarmPens.build(fences, plot.data.barn, Progression.BARN_TIERS[plot.data.barnTier])

local models, records = {}, {}
for _, model in server.animals() do
	models[model:GetAttribute("AnimalUid")] = model
end
for _, rec in plot.data.animals do
	records[rec.uid] = rec
end
local function where(name: string): Vector2
	local p = plot.info.cframe:PointToObjectSpace(server.Animals.currentCFrame(models[name]).Position)
	return v(p.X, p.Z)
end
for name, at in PLACES do
	server.Animals.halt(models[name])
	models[name]:PivotTo(plot.info.cframe * CFrame.new(at[1], 0, at[2]) * CFrame.Angles(0, 1, 0))
end
server.requests.LeashAnimal(player, { uid = "leashed", on = true })
local away = where("leashed")

local group = PenGroup.of(plot.pens, "f1")
local motion = PenGroup.motion({ x = 0, z = 0, yaw = 0 }, { x = 30, z = -20, yaw = math.pi / 2 })
local function goal(name: string): Vector2
	return v(PenGroup.moved(motion, PLACES[name][1], PLACES[name][2]))
end
check("the service listens", #server.PlotService.penMovers == 1)
server.PlotService.penMovers[1](player, group, motion)
check("an animal in the pen goes along", (where("pen") - goal("pen")).Magnitude < 0.01, where("pen"))
check("and that is saved", math.abs(records.pen.placed.x - goal("pen").X) < 0.01 and math.abs(records.pen.placed.z - goal("pen").Y) < 0.01)
check("it turned with the pen", math.abs(records.pen.placed.yaw - 1 - math.pi / 2) < 0.01, records.pen.placed.yaw)
check("one on the leash stays with its owner", (where("leashed") - away).Magnitude < 0.01)
check("but its place moves", math.abs(records.leashed.placed.x - goal("leashed").X) < 0.01 and math.abs(records.leashed.placed.z - goal("leashed").Y) < 0.01)
check("one beside the pen stays", (where("outside") - v(6, -10)).Magnitude < 0.01)
check("and so does one in the barn", (where("barn") - v(-8, 20)).Magnitude < 0.01)
check("no animal is lost or doubled", #plot.data.animals == 4 and #server.animals() == 4)

-- "Store all": who could get out?
local function penOf(sides: { any }): any
	return FarmPens.build(sides, plot.data.barn, Progression.BARN_TIERS[plot.data.barnTier])
end
local round = { v(10, -14), v(28, -14), v(28, 6), v(10, 6) }
local sides = {}
for i, a in round do
	table.insert(sides, { id = "g" .. i, a = a, b = round[i % 4 + 1], tier = 99 })
end
local strong, none = penOf(sides), penOf({})
local ask = server.PlotService.penResidents[1]
local function stuckAt(farm: any, id: string): number
	local _, free = FarmPens.storable(farm, id, ask(player))
	return #free
end
check("storing the fence would let out the one in it and the one on the leash", stuckAt(strong, "g1") == 2, stuckAt(strong, "g1"))
for _, side in sides do
	side.tier = 0
end
check("those that a weak fence can't hold anyway don't count", stuckAt(penOf(sides), "g1") == 0)

-- "Pick up all"
server.PlotService.heldBy = function(_, uid)
	local _, free = FarmPens.storable(strong, uid, ask(player))
	return if uid == "g1" then free else nil
end
check("not by something else than a fence", not server.requests.PickUpAnimals(player, { uid = "pen" }).ok and not server.requests.PickUpAnimals(player, {}).ok)
local picked = server.requests.PickUpAnimals(player, { uid = "g1" })
check("both go in the bag, also from the leash", picked.ok and picked.count == 2 and records.pen.placed == nil and records.leashed.placed == nil, picked.error)
check("the others stay out, and none is lost", records.outside.placed ~= nil and records.barn.placed ~= nil and #plot.data.animals == 4 and #server.animals() == 2, #server.animals())
check("then the fence can go", stuckAt(strong, "g1") == 0)
if failed > 0 then
	error(failed .. " failed")
end
