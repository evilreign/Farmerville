-- Farmerville, World 1 and World 2 in places of their own: three pretend servers with the real main
-- script, TravelService, PlaceTravel, MineService and PlayerData (tests/leaving/server.luau), and
-- teleports that take a player from one to the other.
--   lune run tests/places/check.luau
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local FARM = 80522668374362
local IDS = { [0] = FARM, [1] = 111, [2] = 222 }
local store: any, memory: any
local servers: { any } = {}
local TRIP = 3 -- seconds between leaving one server and joining the next

local function wait(seconds: number)
	World.run(seconds)
end

-- options: job, vip, split (false: worlds 1 and 2 have no place yet)
local function newServer(worldId: number, options: any?): any
	local o = options or {}
	local server
	server = World.newServer(store, nil, nil, function(made, run)
		made.id, made.job, made.vip, made.calls = worldId, o.job or "job" .. (#servers + 1), o.vip, {}
		made.game.PlaceId, made.game.JobId = IDS[worldId], made.job
		made.game.PrivateServerId, made.game.PrivateServerOwnerId = o.vip or "", if o.vip then 5 else 0
		local Places = run("src/shared/Config/Places")
		Places.IDS[1], Places.IDS[2] = if o.split ~= false then IDS[1] else nil, if o.split ~= false then IDS[2] else nil
		run("src/shared/Config/World2Layout")
		local onRefusal: any
		made.services.TeleportService = {
			TeleportInitFailed = { Connect = function(_, f)
				onRefusal = f
			end },
			TeleportAsync = function(_, place, group, where)
				local player = group[1]
				table.insert(made.calls, { place = place, options = where })
				if made.down then
					error("HTTP 500")
				end
				local to: any = nil
				for _, other in servers do
					local fits = IDS[other.id] == place and other.vip == where.VipServerId
					if fits and not other.full and (where.ServerInstanceId == nil or where.ServerInstanceId == other.job) then
						to = to or other
					end
				end
				World.task.delay(1, function()
					if not to then
						onRefusal(player, "GameEnded", "no such server")
						return
					end
					made.leave(player)
					World.task.wait(TRIP)
					local arrived = to.join(player.UserId, where.data)
					to.last = arrived
				end)
			end,
		}
		made.services.MemoryStoreService = { GetHashMap = function()
			return { SetAsync = function(_, key, value)
				memory[key] = value
			end, GetAsync = function(_, key)
				return memory[key]
			end }
		end }
	end)
	if worldId > 0 and o.split ~= false then
		server.PlotService.claim = function() end
	end
	server.visits = {}
	server.real("MineService", { ["src/server/Services/TicketService"] = setmetatable({ visit = function(_, world, zone)
		table.insert(server.visits, { world = world, zone = zone })
	end }, { __index = function()
		return function() end
	end }) }).start()
	table.insert(servers, server)
	return server
end

local function fresh()
	store, memory, servers = World.newStore(), {}, {}
end
-- TeleportOptions, which the stand-in Instance doesn't have.
local things = getmetatable(World.newServer(World.newStore()).join(1))
function things.SetTeleportData(self, data)
	self.data = data
end

local function stand(player: any, at: any)
	player.Character:PivotTo(at)
end
local function travel(server: any, player: any, worldId: number, spot: string?): (boolean?, string?)
	local ok, message
	World.task.spawn(function()
		ok, message = server.TravelService.travel(player, worldId, spot)
	end)
	wait(12)
	return ok, message
end
local function dataOf(server: any, player: any): any
	return server.PlayerData.get(player)
end
local function seasoned(server: any, player: any)
	local data = dataOf(server, player)
	data.tutorial.step = server.run("src/shared/Config/Tutorial").DONE
	data.coins = 500
	data.autoTickets = true
end

print("-- there and back")
fresh()
local farm, w1, w2 = newServer(0), newServer(1), newServer(2)
local other = newServer(1)
local ann = farm.join(1)
wait(5)
seasoned(farm, ann)
check("the farm's place holds only the farm", farm.TravelService.worldOf(ann) == 0 and farm.run("src/shared/Config/Places").holds(0) and not farm.run("src/shared/Config/Places").holds(1))
check("World 1 can be visited, World 2 not yet", farm.TravelService.mayUsePortal(ann, 1) and not farm.TravelService.mayUsePortal(ann, 2))
local ok = travel(farm, ann, 1)
local there = w1.last
check("the portal takes them to World 1's place", ok == true and ann.Parent == nil and there ~= nil and farm.calls[1].place == IDS[1])
check("with what they own", dataOf(w1, there).coins == 500 and w1.PlayerData.isUnsaved(there) == false)
check("they are in World 1", w1.TravelService.worldOf(there) == 1)
local bob = farm.join(2)
wait(5)
seasoned(farm, bob)
servers[2], servers[4] = servers[4], servers[2] -- Roblox would now pick the other one
travel(farm, bob, 1)
check("a friend from the same farm server gets the same World 1 server", w1.last.UserId == 2 and farm.calls[2].options.ServerInstanceId == w1.job)

print("-- the farm goes on meanwhile")
dataOf(w1, there).coins = 900
local uid
do
	local animals = dataOf(w1, there).animals
	table.insert(animals, { uid = "cow", variant = "Cow_Holstein", size = 1, name = "Bella", water = 0, food = 0, grow = 0, placed = { x = 0, z = 20, yaw = 0 } })
	local saved = dataOf(w1, there)
	saved.awaySince = nil -- as if they had left the farm just now, with that cow
	saved.awaySince = 1800000000 + math.floor(World.now())
	saved.tripSince = saved.awaySince
end
wait(100)
w1.catch(there, "Horse_Bay", 2)
wait(5)
local extra = newServer(0, { job = "elsewhere" })
servers[1], servers[#servers] = extra, servers[1]
ok = travel(w1, there, 0, "shop_market")
local back = farm.last
check("home goes to the farm server they came from", ok == true and back ~= nil and back.UserId == 1 and w1.calls[1].options.ServerInstanceId == farm.job)
local data = dataOf(farm, back)
check("with the coins of the trip", data.coins == 900, data.coins)
local cow, horse
for _, animal in data.animals do
	if animal.uid == "cow" then
		cow = animal
	elseif animal.variant == "Horse_Bay" then
		horse = animal
	end
end
-- Thirsty and hungry animals grow at half speed; away from the game it would be a quarter of that.
check("the cow grew as if they had been there", cow and cow.grow > 45 and cow.grow < 70, cow and cow.grow)
check("no trip is left to count", data.tripSeconds == nil and data.awaySince == nil)
check("the animal on the lasso is in the barn", horse ~= nil and horse.placed ~= nil and horse.homeward == nil)
check("and can be named now", #farm.named == 1 and farm.named[1].uid == horse.uid and #w1.named == 0)
check("the market is where they asked to go", w1.calls[1].options.data.trip.spot == "shop_market")

print("-- through the mine")
data.unlocks.mine = true
travel(farm, back, 1)
there = w1.last
local at = w1.run("src/shared/Config/World1Layout").MINE.door
stand(there, w1.run("src/shared/Config/World1Layout").ENTRY_ARRIVAL_CFRAME)
local answer
w1.ask("EnterMine", there, {}, function(result)
	answer = result
end)
wait(12)
local down = w2.last
check("down to World 2's place", answer and answer.ok and down ~= nil, answer and answer.error)
local cave = w2.run("src/shared/Config/World2Layout")
check("in the tunnel, not at the portal", down and (down.Character.root.Position - cave.ENTRY_ARRIVAL_CFRAME.Position).Magnitude < 8)
check("they have been there now", dataOf(w2, down).unlocks.visited2 == true)
check("the portals still don't go there", not w2.TravelService.mayUsePortal(down, 2))
answer = nil
w2.ask("LeaveMine", down, {}, function(result)
	answer = result
end)
wait(12)
local up = w1.last
check("and back up to the old mine", answer and answer.ok and up.Parent ~= nil and (up.Character.root.Position - at).Magnitude < 15, answer and answer.error)
check("to look round without a ticket", #w1.visits == 2 and w1.visits[1].zone == 9)
travel(w1, up, 0)
check("home from there is still the first farm server", farm.last.UserId == 1 and farm.last ~= back)

print("-- who may not be there")
local lost = w2.join(7)
wait(15)
check("a new player who joins somebody in World 2 goes to the farm", lost.Parent == nil and w2.calls[#w2.calls].place == FARM)
lost = w1.join(8)
wait(15)
check("in World 1 too: the farm comes first", lost.Parent == nil and w1.calls[#w1.calls].place == FARM)
local cheat = w2.join(9, { trip = { home = 5, spot = "entry", perks = { AdminPerksOn = true, Other = true } } })
wait(15)
check("what a computer says opens nothing", cheat.Parent == nil and not cheat:GetAttribute("AdminPerksOn") and not cheat:GetAttribute("Other"))
local odd = farm.join(10, { trip = { home = {}, spot = 5, perks = 3 } })
wait(5)
check("nonsense does no harm", dataOf(farm, odd) ~= nil)

print("-- when it doesn't work")
local cat = farm.join(3)
wait(5)
seasoned(farm, cat)
farm.down = true
local why
World.task.spawn(function()
	ok, why = farm.TravelService.travel(cat, 1)
end)
wait(1)
check("the screen is covered, and nothing else can start", cat:GetAttribute("ChangingPlace") == 1 and farm.TravelService.blocked(cat) ~= nil)
wait(60)
check("they stay, and hear why", ok == false and cat.Parent ~= nil and why ~= nil and cat:GetAttribute("ChangingPlace") == nil, why)
check("and can play on", farm.TravelService.blocked(cat) == nil and dataOf(farm, cat).coins == 500)
farm.down = false
w1.full = true
memory["1_" .. farm.job] = w1.job
ok = travel(farm, cat, 1)
wait(10)
check("full server: another one", ok == true and other.last ~= nil and other.last.UserId == 3)
local eli = farm.join(4)
wait(5)
seasoned(farm, eli)
memory["1_" .. farm.job] = "closed long ago"
local asked = #farm.calls
travel(farm, eli, 1)
check("a server that has closed isn't asked for", #farm.calls == asked + 1 and farm.calls[#farm.calls].options.ServerInstanceId == nil and other.last.UserId == 4)
store.fails = function()
	return "before"
end
local dan = other.last
ok, why = nil, nil
World.task.spawn(function()
	ok, why = other.TravelService.travel(dan, 0)
end)
wait(20)
check("without a save nobody is moved", ok == false and dan.Parent ~= nil, why)
store.fails = function()
	return nil
end

print("-- a private server")
fresh()
farm, w1 = newServer(0, { vip = "mine" }), newServer(1)
local private = newServer(1, { vip = "mine" })
local eve = farm.join(1)
wait(5)
seasoned(farm, eve)
travel(farm, eve, 1)
check("goes on in the same private server", private.last ~= nil and w1.last == nil)
travel(private, private.last, 0)
check("and back", farm.last ~= nil and farm.last.UserId == 1)

print("-- a server that was still starting when they came")
fresh()
farm, w1, w2 = newServer(0), newServer(1), newServer(2)
for id, server in { w1, w2 } do
	local gil = farm.join(10 + id)
	wait(5)
	seasoned(farm, gil)
	dataOf(farm, gil).unlocks.world2 = true
	travel(farm, gil, id)
	-- A character here stands at the farm's old spawn first, as one that was there before the spawn moved.
	local spot = server.run("src/shared/Config/World" .. id .. "Layout").ARRIVAL_CFRAME.Position
	local where = server.last and server.last.Character.root.Position
	check("at World " .. id .. "'s portal, not where the market was", where and (where - spot).Magnitude < 8, where)
end

print("-- worlds without a place of their own")
fresh()
farm = newServer(0, { split = false })
local fay = farm.join(1)
wait(5)
check("the farm's place holds every world", farm.run("src/shared/Config/Places").holds(2) and farm.run("src/shared/Config/Places").here() == nil)
stand(fay, farm.portal)
check("a player at World 1's portal is in World 1", farm.TravelService.worldOf(fay) == 1)
check("nobody was teleported", #farm.calls == 0)

for _, message in World.errors do
	check("no errors", false, message)
end
if failed > 0 then
	error(failed .. " failed")
end
print("all fine")
