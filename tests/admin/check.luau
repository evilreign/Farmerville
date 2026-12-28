-- The Admin menu's exact spawning and teleporting to a player: the real AdminService, AdminList,
-- TravelService and RideService on a pretend server (tests/leaving/server.luau).
--   lune run tests/admin/check.luau
local roblox = require("@lune/roblox")
local World = require("../leaving/server")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local server = World.newServer(World.newStore())
local admin, friend = server.join(1), server.join(2)
World.run(5)
local AdminList = server.real("AdminList", { ["src/server/Admins"] = { "player1" } })
local blocked: string? = nil
server.TravelService.addBlocker(function(player)
	return if player == admin then blocked else player.chasing
end)

-- What the spawning asks ChaseService for, and how much room there is
local spawned: { any } = {}
local room, crowd = math.huge, 0
local Chase = server.run("src/server/Services/ChaseService")
function Chase.crowdSize()
	return crowd
end
function Chase.spawnSized(centre, _, size, finish, variant)
	if #spawned >= room then
		return nil
	end
	table.insert(spawned, { variant = variant, size = size, finish = finish })
	crowd += 1
	local model = server.Animals.build(variant, size, finish)
	model:PivotTo(CFrame.new(centre + Vector3.new(30, 0, 40)))
	return model
end
function server.Animals.list()
	return { { Name = "Horse_Bay" }, { Name = "Dodo_Gray" } }
end
server.run("src/shared/Util/Ground").feetToPivot = function()
	return 3
end
-- What happens to their tickets is in tests/ticket_refund.
local passes: { any } = {}
local Tickets = setmetatable({ brought = function(player, zone)
	table.insert(passes, { player, zone or "none" })
end }, { __index = function()
	return function() end
end })
local Finish = { has = function(variant)
	return variant == "Horse_Bay"
end }
-- AdminService is loaded with this in place of the look that nothing has here.
local AdminService = server.real("AdminService", { ["src/shared/FinishLook"] = Finish, ["src/server/Services/TicketService"] = Tickets })
AdminService.start()

local function ask(name: string, payload: any, who: any?, seconds: number?): any
	local answer: any = nil
	server.ask(name, who or admin, payload, function(result)
		answer = result
	end)
	World.run(seconds or 1)
	return answer
end

print("-- who may")
for _, request in { { "AdminSpawnExact", { variant = "Horse_Bay", size = 2 } }, { "AdminVisit", { userId = 2 } }, { "AdminBring", { userId = 2 } } } do
	check(request[1] .. ": not an admin with their perks off", ask(request[1], request[2]).error == "Admins only.")
	friend:SetAttribute(AdminList.PERKS_ON, true)
	check(request[1] .. ": nobody else", ask(request[1], if request[2].userId then { userId = 1 } else request[2], friend).error == "Admins only.")
	friend:SetAttribute(AdminList.PERKS_ON, nil)
end
check("nothing came of it", #spawned == 0)
admin:SetAttribute(AdminList.PERKS_ON, true)

print("-- exactly this animal")
local result = ask("AdminSpawnExact", { variant = "Horse_Bay", size = 3.374, finish = "Gold" })
check("a gold horse of 3.37x", result.ok and result.size == 3.37 and result.count == 1 and result.distance == 50 and result.label == "Big Gold Horse" and #spawned == 1 and spawned[1].variant == "Horse_Bay" and spawned[1].size == 3.37 and spawned[1].finish == "Gold", result.error or result.label)
table.clear(spawned)
result = ask("AdminSpawnExact", { variant = "Dodo_Gray", size = 25, count = 10 })
check("ten of the biggest dodos", result.ok and result.count == 10 and #spawned == 10 and spawned[10].size == 25 and spawned[10].finish == nil, result.error)
table.clear(spawned)
for name, payload in {
	["no animal"] = { size = 1 },
	["one that isn't there"] = { variant = "Horse_Purple", size = 1 },
	["no size"] = { variant = "Horse_Bay" },
	["too small"] = { variant = "Horse_Bay", size = 0.5 },
	["too big"] = { variant = "Horse_Bay", size = 25.01 },
	["a finish that isn't one"] = { variant = "Horse_Bay", size = 1, finish = "Ruby" },
	["a look that isn't imported"] = { variant = "Dodo_Gray", size = 1, finish = "Gold" },
	["eleven"] = { variant = "Horse_Bay", size = 1, count = 11 },
	["none"] = { variant = "Horse_Bay", size = 1, count = 0 },
	["half"] = { variant = "Horse_Bay", size = 1, count = 1.5 },
} :: { [string]: any } do
	result = ask("AdminSpawnExact", payload)
	check("refused: " .. name, result and not result.ok and type(result.error) == "string" and #spawned == 0, result and result.ok)
end
room = 3
result = ask("AdminSpawnExact", { variant = "Horse_Bay", size = 2, count = 5 })
check("room for three of five", result.ok and result.count == 3)
result = ask("AdminSpawnExact", { variant = "Horse_Bay", size = 2, count = 5 })
check("no room at all", not result.ok and string.find(result.error, "no room", 1, true) ~= nil, result.error)
crowd = 300
result = ask("AdminSpawnExact", { variant = "Horse_Bay", size = 2 })
check("300 is enough", not result.ok and string.find(result.error, "already 300", 1, true) ~= nil, result.error)

print("-- to a player")
local floor, wallAt = 0, nil :: any
server.workspace.Raycast = function(_, from, way)
	return if from.Y >= floor and from.Y + way.Y <= floor then { Position = Vector3.new(from.X, floor, from.Z) } else nil
end
server.workspace.Spherecast = function(_, _, _, way)
	return if wallAt and wallAt(way) then {} else nil
end
server.workspace.Blockcast = function() -- for the check against flying: everybody stands on something
	return {}
end
function admin.RequestStreamAroundAsync(_, position)
	admin.streamed = position
	World.task.wait(1)
end
local function put(who: any, at: Vector3)
	who.Character:PivotTo(CFrame.new(at))
end
local function at(who: any): Vector3
	return who.Character.root.CFrame.Position
end
local function flat(a: Vector3, b: Vector3): number
	return Vector3.new(a.X - b.X, 0, a.Z - b.Z).Magnitude
end
local trips = {}
server.TravelService.onTravel(function(player, from, to)
	table.insert(trips, { player, from, to })
end)
local portal1 = server.TravelService.spots(1).portal.Position
local portal2 = server.TravelService.spots(2).portal.Position
for name, spot in { ["on the farm world"] = Vector3.new(900, 3, 40), ["in World 1"] = Vector3.new(portal1.X + 60, 43, portal1.Z), ["in World 2, down in the cave"] = Vector3.new(portal2.X, portal2.Y - 90, portal2.Z + 30) } do
	put(admin, Vector3.new(0, 3, 0))
	floor = spot.Y - 3
	put(friend, spot)
	table.clear(trips)
	result = ask("AdminVisit", { userId = 2 }, admin, 3)
	check(name .. ": beside them, on their floor", result.ok and result.name == "Player2" and math.abs(flat(at(admin), spot) - 5) < 0.01 and math.abs(at(admin).Y - spot.Y) < 0.01, tostring(at(admin)) .. " " .. tostring(result.error))
	local toThem = (spot - at(admin)).Unit
	check(name .. ": facing them", toThem:Dot(admin.Character.root.CFrame.LookVector) > 0.99)
	check(name .. ": the land was sent first", admin.streamed == spot)
	local world = server.TravelService.worldOf(friend)
	check(name .. ": the other services hear of the trip", if world == 0 then #trips == 0 else #trips == 1 and trips[1][1] == admin and trips[1][3] == world, #trips)
	check(name .. ": they stay where they are", at(friend) == spot)
end

floor = 0
put(friend, Vector3.new(900, 200, 40))
result = ask("AdminVisit", { userId = 2 }, admin, 3)
check("someone in the air: on the ground under them", result.ok and math.abs(at(admin).Y - 3) < 0.01 and flat(at(admin), at(friend)) < 6, at(admin))
put(friend, Vector3.new(900, 3, 40))
wallAt = function(way)
	return way.X ~= 0 and math.abs(way.X) > 1
end
result = ask("AdminVisit", { userId = 2 }, admin, 3)
check("walls on both sides: behind them", result.ok and math.abs(at(admin).Z - 45) < 0.01, at(admin))
wallAt = function()
	return true
end
result = ask("AdminVisit", { userId = 2 }, admin, 3)
check("walls all round: in the same spot", result.ok and flat(at(admin), at(friend)) < 0.01, at(admin))
wallAt = nil

local moved = Vector3.new(700, 3, -40)
server.ask("AdminVisit", admin, { userId = 2 }, function(answer)
	result = answer
end)
World.run(0.5)
put(friend, moved)
World.run(3)
check("they walked on while it loaded: to where they are now", result.ok and flat(at(admin), moved) < 6, at(admin))

local before = at(admin)
local function refused(name: string, id: any, words: string)
	result = ask("AdminVisit", { userId = id }, admin, 3)
	check("refused: " .. name, not result.ok and string.find(result.error, words, 1, true) ~= nil and at(admin) == before, result.error)
end
refused("nobody", nil, "left the game")
refused("someone who isn't here", 77, "left the game")
refused("yourself", 1, "That's you")
blocked = "Finish the chase first!"
refused("during a chase", 2, "Finish the chase")
blocked = nil
admin:SetAttribute("InMinigame", true)
refused("during training", 2, "training")
admin:SetAttribute("InMinigame", nil)
friend.Character.humanoid.Health = 0
refused("someone who just died", 2, "on their feet")
friend.Character.humanoid.Health = 100

print("-- a player to the admin")
local LoadedLayout = server.run("src/shared/Config/World1Layout")
function friend.RequestStreamAroundAsync(_, position)
	friend.streamed = position
	friend.covered = friend:GetAttribute("BroughtTo")
	World.task.wait(1)
end
local function bring(seconds: number?): any
	return ask("AdminBring", { userId = 2 }, admin, seconds or 4)
end
local zone3 = LoadedLayout.toWorld(0, 0, (LoadedLayout.ZONES[3].top + LoadedLayout.ZONES[3].bottom) / 2)
for name, spot in { ["on a farm"] = Vector3.new(900, 3, 40), ["in a zone of World 1"] = zone3 + Vector3.new(0, 3, 0) } do
	put(friend, Vector3.new(0, 3, 0))
	put(admin, spot)
	floor = spot.Y - 3
	table.clear(passes)
	table.clear(trips)
	table.clear(server.told)
	result = bring()
	check(name .. ": they stand beside the admin", result.ok and result.name == "Player2" and flat(at(friend), spot) < 5.01 and math.abs(at(friend).Y - spot.Y) < 0.01, tostring(at(friend)) .. " " .. tostring(result.error))
	check(name .. ": the admin stays", at(admin) == spot)
	check(name .. ": their screen was covered, and isn't any more", friend.covered == "Player1" and friend:GetAttribute("BroughtTo") == nil)
	check(name .. ": they are told", #server.told == 1 and string.find(server.told[1], "Player1 brought you", 1, true) ~= nil, server.told[1])
	local far = server.TravelService.worldOf(admin) ~= 0
	check(name .. ": the lasso and the gates hear of it first", #passes == 1 and passes[1][1] == friend and passes[1][2] == (if far then 3 else "none") and #trips == (if far then 1 else 0), passes[1] and passes[1][2])
end

floor = 0
put(admin, Vector3.new(900, 3, 40))
local home = Vector3.new(0, 3, 0)
put(friend, home)
local function stays(name: string, words: string)
	result = bring()
	check("stays: " .. name, result ~= nil and not result.ok and string.find(result.error, words, 1, true) ~= nil and at(friend) == home and friend:GetAttribute("BroughtTo") == nil, result and result.error)
end
friend.chasing = "Finish the chase first!"
stays("in a chase", "middle of a chase")
friend.chasing = nil
friend:SetAttribute("InMinigame", true)
stays("in training", "is training")
friend:SetAttribute("InMinigame", nil)
friend.Character.humanoid.Health = 0
stays("just died", "on their feet")
friend.Character.humanoid.Health = 100
admin:SetAttribute("InMinigame", true)
stays("while the admin trains", "your training")
admin:SetAttribute("InMinigame", nil)
floor = -1e6
stays("nothing under the admin", "no ground")
put(admin, portal2 + Vector3.new(0, 3, 30))
floor = portal2.Y
stays("a world that isn't open", "isn't open yet")
put(admin, Vector3.new(900, 150, 40))
floor = 0
result = bring()
check("the admin is in the air: on the ground under them", result.ok and math.abs(at(friend).Y - 3) < 0.01, at(friend))
put(friend, home)

server.ask("AdminBring", admin, { userId = 2 }, function(answer)
	result = answer
end)
World.run(1)
check("a second time while they are on their way", string.find(tostring(bring(0.1).error), "already on their way", 1, true) ~= nil)
friend.chasing = "Finish the chase first!"
server.ask("AdminBring", admin, { userId = 2 })
World.run(4)
check("a chase began meanwhile: they stay in it", at(friend) == home and friend:GetAttribute("BroughtTo") == nil, at(friend))
friend.chasing = nil
put(admin, before)

server.ask("AdminVisit", admin, { userId = 2 }, function(answer)
	result = answer
end)
World.run(0.5)
server.leave(friend)
World.run(3)
check("they left while it loaded", not result.ok and string.find(result.error, "no longer there", 1, true) ~= nil and at(admin) == before, result.error)

print("-- the check against flying")
server.workspace.Blockcast = function() end
for i = 0, 20 do
	AdminService._watch(admin, i)
end
check("leaves the admin where they arrived", at(admin) == before)

check("no errors", #World.errors == 0, World.errors[1])
print(if failed == 0 then "All good." else failed .. " FAILED")
require("@lune/process").exit(if failed == 0 then 0 else 1)
