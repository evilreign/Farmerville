-- TravelService: moving players between worlds through the portal.
--
--   TravelService.travel(player, worldId, spot?) -> (ok, message?)   0 = the farm world.
--       spot: another one there than the usual: "entry" (Spots), or what an onArrive listener there
--       knows. A world in another place (Config/Places.luau) is a teleport by PlaceTravel: this
--       returns once they are gone, and their data here with them
--   TravelService.arrive(player)   init.server, once their data is loaded: who may not be in this
--       place goes to the farm, and the others get to the spot their trip was to
--   TravelService.onArrive(fn)     fn(player, spot?), for who came here from another place, or
--       joined in a place without farms
--   TravelService.put(player, cframe) -> boolean   waits for their character and stands it there
--   TravelService.worldOf(player) -> number     the world the player stands in
--   TravelService.isBuilt(worldId) -> boolean   there is ground to arrive on, open or not
--   TravelService.isReady(worldId) -> boolean   open, and really built
--   TravelService.mayVisit(player, worldId) -> boolean   ready, or built and this player is an
--       admin with their perks on: they can look round a world before it opens
--   TravelService.mayUsePortal(player, worldId) -> boolean   may visit, and has unlocked it
--       (Worlds.LIST `unlock`; an admin with their perks on needs no unlock)
--   TravelService.onTravel(fn)     fn(player, fromWorldId, toWorldId), called just
--       before a player changes world within this place, also by the Home and Market buttons.
--       Going to another place is leaving this server, which has the same end
--   TravelService.onTeleport(fn)   fn(player), just before any of these teleports, also one
--       within the same world (My Farm or Market from Farmerville), but not for a rider there,
--       who stays on their animal (RideService.travel)
--   TravelService.leaving(player, toWorldId)    fires both for other teleports
--   TravelService.addBlocker(fn)   fn(player) -> message? says why a player can't
--       teleport now (ChaseService: in the middle of a chase)
--   TravelService.setFarmSpot(fn)  fn(player) -> CFrame? on the ground: where the portal to
--       the farm world puts a player (PlotService: their farm). nil = beside the portal there
--   TravelService.loadAhead(player, position) -> (ok, message?)   before any teleport the player
--       asks for: sends them the land there first. Waits; false = they can no longer go
--   TravelService.blocked(player) -> message?   ask this before any teleport the player asks for
--
-- World 1's own spots come from Shared/Config/World1Layout (ARRIVAL_CFRAME,
-- PORTAL_CFRAME: on the ground, LookVector = front).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Config = Shared.Config
local Ground = require(Shared.Util.Ground)
local Sitting = require(Shared.Util.Sitting)
local Places = require(Config.Places)
local WorldLayout = require(Config.WorldLayout)
local Tutorial = require(Config.Tutorial)
local Worlds = require(Config.Worlds)

local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)
local PlaceTravel = require(script.Parent.PlaceTravel)
local PlayerData = require(script.Parent.PlayerData)

local TravelService = {}

TravelService.PORTAL_REACH = 40 -- studs from the portal a trip can start
TravelService.STREAM_TIMEOUT = 6 -- longest wait for the destination to stream in

-- entry: where players come in who don't come by portal (World 2: out of the mine, World 1: back up out of it).
export type Spots = { arrival: CFrame, portal: CFrame, entry: CFrame? }

-- Where a world's portal and arrival spot are (nil: no such world yet).
function TravelService.spots(worldId: number): Spots?
	if worldId == Worlds.HOME then
		return { arrival = WorldLayout.PORTAL_ARRIVAL_CFRAME, portal = WorldLayout.PORTAL_CFRAME }
	end
	local module = Config:FindFirstChild("World" .. worldId .. "Layout")
	if module then
		local layout = require(module) :: any
		return { arrival = layout.ARRIVAL_CFRAME, portal = layout.PORTAL_CFRAME, entry = layout.ENTRY_ARRIVAL_CFRAME }
	end
	return nil
end

-- A world can be in the code but missing from an older baked place. Never send
-- anyone where there is no ground to stand on.
local built: { [number]: boolean } = {}
function TravelService.isBuilt(worldId: number): boolean
	if not Places.holds(worldId) or Places.here() == worldId then
		return true -- it has a place of its own
	end
	if not built[worldId] then
		local spots = TravelService.spots(worldId)
		local hit = spots and Workspace:Raycast(spots.arrival.Position + Vector3.new(0, 6, 0), Vector3.new(0, -16, 0))
		built[worldId] = hit ~= nil
	end
	return built[worldId]
end

function TravelService.isReady(worldId: number): boolean
	local world = Worlds.get(worldId)
	return world ~= nil and world.open and TravelService.isBuilt(worldId)
end

function TravelService.mayVisit(player: any, worldId: number): boolean
	return TravelService.isReady(worldId) or (AdminList.isAdmin(player) and TravelService.isBuilt(worldId))
end

function TravelService.mayUsePortal(player: any, worldId: number): boolean
	if not TravelService.mayVisit(player, worldId) then
		return false
	end
	local world = Worlds.get(worldId)
	local unlock = world and world.unlock
	return unlock == nil or AdminList.isAdmin(player) or PlayerData.get(player).unlocks[unlock] == true
end

local function rootOf(player: any): (Model?, BasePart?)
	local character = player.Character
	if not character or not character.Parent then
		return nil, nil
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local root = character:FindFirstChild("HumanoidRootPart")
	if not root or (humanoid and humanoid.Health <= 0) then
		return nil, nil
	end
	return character, root
end

-- Worlds are thousands of studs apart, so the nearest portal decides.
local function standsIn(player: any): number
	local _, root = rootOf(player)
	local best, bestDistance = Worlds.HOME, math.huge
	if root then
		for _, world in Worlds.LIST do
			local spots = TravelService.spots(world.id)
			local distance = if spots then (spots.portal.Position - root.CFrame.Position).Magnitude else math.huge
			if distance < bestDistance then
				best, bestDistance = world.id, distance
			end
		end
	end
	return best
end

function TravelService.worldOf(player: any): number
	return Places.here() or standsIn(player)
end

local listeners: { (any, number, number) -> () } = {}
function TravelService.onTravel(fn: (any, number, number) -> ())
	table.insert(listeners, fn)
end

local teleportListeners: { (any) -> () } = {}
function TravelService.onTeleport(fn: (any) -> ())
	table.insert(teleportListeners, fn)
end

function TravelService.leaving(player: any, toWorldId: number)
	local from = TravelService.worldOf(player)
	for _, fn in teleportListeners do
		local ok, err = pcall(fn, player)
		if not ok then
			warn("[Travel] onTeleport listener failed: " .. tostring(err))
		end
	end
	if from == toWorldId then
		return
	end
	for _, fn in listeners do
		local ok, err = pcall(fn, player, from, toWorldId)
		if not ok then
			warn("[Travel] onTravel listener failed: " .. tostring(err))
		end
	end
end

local blockers: { (any) -> string? } = {}
function TravelService.addBlocker(fn: (any) -> string?)
	table.insert(blockers, fn)
end

function TravelService.blocked(player: any): string?
	for _, fn in blockers do
		local message = fn(player)
		if message then
			return message
		end
	end
	return nil
end

local farmSpot: ((any) -> CFrame?)? = nil
function TravelService.setFarmSpot(fn: (any) -> CFrame?)
	farmSpot = fn
end

local function arrivalFor(player: any, worldId: number): CFrame
	local own = if worldId == Worlds.HOME and farmSpot then farmSpot(player) else nil
	return own or (TravelService.spots(worldId) :: Spots).arrival
end

local travelling: { [any]: boolean } = {}

function TravelService.loadAhead(player: any, position: Vector3): (boolean, string?)
	if travelling[player] then
		return false, "You're already on your way."
	end
	travelling[player] = true
	pcall(function()
		player:RequestStreamAroundAsync(position, TravelService.STREAM_TIMEOUT)
	end)
	travelling[player] = nil
	-- They may have died, left or started a chase in the meantime.
	if not rootOf(player) then
		return false, "You can't travel right now."
	end
	local why = TravelService.blocked(player)
	return why == nil, why
end

function TravelService.travel(player: any, worldId: number, spot: string?): (boolean, string?)
	local world = Worlds.get(worldId)
	if not world then
		return false, "That world doesn't exist."
	end
	if not TravelService.mayVisit(player, worldId) then
		return false, world.name .. " isn't open yet."
	end
	if not rootOf(player) then
		return false, "You can't travel right now."
	end
	local why = TravelService.blocked(player)
	if why then
		return false, why
	end
	if not Places.holds(worldId) then
		return PlaceTravel.go(player, worldId, spot)
	end
	local arrival = (if spot then (TravelService.spots(worldId) :: any)[spot] else nil) or arrivalFor(player, worldId)
	local ok, message = TravelService.loadAhead(player, arrival.Position)
	if not ok then
		return false, message
	end
	local character = rootOf(player)
	if not character then
		return false, "You can't travel right now."
	end
	TravelService.leaving(player, worldId)
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		Sitting.standUp(humanoid)
	end
	character:PivotTo(Ground.characterCFrame(character, arrival.Position, arrival.LookVector))
	return true, nil
end

local arriveListeners: { (any, string?) -> () } = {}
function TravelService.onArrive(fn: (any, string?) -> ())
	table.insert(arriveListeners, fn)
end

function TravelService.put(player: any, at: CFrame): boolean
	local stop = os.clock() + 10
	while not rootOf(player) and player.Parent and os.clock() < stop do
		task.wait(0.1)
	end
	pcall(function()
		player:RequestStreamAroundAsync(at.Position, TravelService.STREAM_TIMEOUT)
	end)
	local character = rootOf(player)
	if not character then
		return false
	end
	character:PivotTo(Ground.characterCFrame(character, at.Position, at.LookVector))
	return true
end

-- In a world's own place: why this player belongs on their farm first, or nil. Roblox lets people
-- join their friends here without coming through the farm.
local function strayed(player: any, worldId: number): string?
	local world, data = Worlds.get(worldId), PlayerData.get(player)
	if not world or PlayerData.isUnsaved(player) then
		return nil
	elseif not TravelService.mayVisit(player, worldId) then
		return world.name .. " isn't open yet."
	elseif not TravelService.mayUsePortal(player, worldId) and not (world.wayIn and data.unlocks[world.wayIn]) then
		return world.unlockHint or (world.name .. " isn't unlocked yet.")
	elseif not PlaceTravel.arrival(player) and data.tutorial.step ~= Tutorial.DONE then
		return "Your farm is waiting for you. Let's start there!"
	end
	return nil
end

function TravelService.arrive(player: any)
	PlaceTravel.arrived(player)
	local trip, here = PlaceTravel.arrival(player), Places.here()
	local why = if here then strayed(player, here) else nil
	if why then
		Net.notify(player, why, "info")
		task.spawn(PlaceTravel.go, player, Worlds.HOME)
		return
	end
	for _, fn in if trip or here then arriveListeners else {} do
		local ok, err = pcall(fn, player, trip and trip.spot)
		if not ok then
			warn("[Travel] onArrive listener failed: " .. tostring(err))
		end
	end
	-- Who joined while the server was still starting can stand where the farm's spawn was: the
	-- market's land is in this place too, without the market.
	if here and rootOf(player) and standsIn(player) ~= here then
		TravelService.put(player, (TravelService.spots(here) :: Spots).arrival)
	end
end

Net.register("UsePortal", function(player, payload)
	local worldId = Net.check.int(payload.worldId, 0, 100)
	if not worldId then
		return Net.fail("That world doesn't exist.")
	end
	local here = TravelService.worldOf(player)
	if worldId == here then
		return Net.fail("You're already here.")
	end
	local _, root = rootOf(player)
	local spots = TravelService.spots(here) :: Spots
	if not root or (root.CFrame.Position - spots.portal.Position).Magnitude > TravelService.PORTAL_REACH then
		return Net.fail("Walk up to the portal first.")
	end
	local world = Worlds.get(worldId)
	if world and TravelService.mayVisit(player, worldId) and not TravelService.mayUsePortal(player, worldId) then
		return Net.fail(world.unlockHint or (world.name .. " isn't unlocked yet."))
	end
	local ok, message = TravelService.travel(player, worldId)
	if not ok then
		return Net.fail(message :: string)
	end
	return { ok = true, noStateChange = true }
end)

function TravelService.start()
	PlaceTravel.start()
	TravelService.addBlocker(function(player)
		return if PlaceTravel.isGoing(player) then "You're already on your way." else nil
	end)
	Net.addStateProvider(function(player, state)
		-- String keys, because a table with gaps doesn't survive a remote.
		state.worlds = {}
		for _, world in Worlds.LIST do
			state.worlds[tostring(world.id)] = TravelService.mayUsePortal(player, world.id)
		end
	end)
end

function TravelService.release(player: any)
	travelling[player] = nil
end

return TravelService
