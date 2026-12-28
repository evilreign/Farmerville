-- TravelService: moving players between worlds through the portal.
--
--   TravelService.travel(player, worldId, arrival?) -> (ok, message?)   0 = the farm world.
--       arrival: another spot there than the usual one
--   TravelService.worldOf(player) -> number     the world the player stands in
--   TravelService.isBuilt(worldId) -> boolean   there is ground to arrive on, open or not
--   TravelService.isReady(worldId) -> boolean   open, and really built
--   TravelService.mayVisit(player, worldId) -> boolean   ready, or built and this player is an
--       admin with their perks on: they can look round a world before it opens
--   TravelService.mayUsePortal(player, worldId) -> boolean   may visit, and has unlocked it
--       (Worlds.LIST `unlock`; an admin with their perks on needs no unlock)
--   TravelService.onTravel(fn)     fn(player, fromWorldId, toWorldId), called just
--       before a player changes world, also by the Home and Market buttons
--   TravelService.onTeleport(fn)   fn(player), just before any of these teleports, also one
--       within the same world (My Farm or Market from Farmerville)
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
local WorldLayout = require(Config.WorldLayout)
local Worlds = require(Config.Worlds)

local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local TravelService = {}

TravelService.PORTAL_REACH = 40 -- studs from the portal a trip can start
TravelService.STREAM_TIMEOUT = 6 -- longest wait for the destination to stream in

-- link: a second portal, which players link to unlock the world; linkArrival: where they come
-- in before they have.
export type Spots = { arrival: CFrame, portal: CFrame, link: CFrame?, linkArrival: CFrame? }

-- Where a world's portal and arrival spot are (nil: no such world yet).
function TravelService.spots(worldId: number): Spots?
	if worldId == Worlds.HOME then
		return { arrival = WorldLayout.PORTAL_ARRIVAL_CFRAME, portal = WorldLayout.PORTAL_CFRAME }
	end
	local module = Config:FindFirstChild("World" .. worldId .. "Layout")
	if module then
		local layout = require(module) :: any
		return { arrival = layout.ARRIVAL_CFRAME, portal = layout.PORTAL_CFRAME, link = layout.LINK_PORTAL_CFRAME, linkArrival = layout.LINK_ARRIVAL_CFRAME }
	end
	return nil
end

-- A world can be in the code but missing from an older baked place. Never send
-- anyone where there is no ground to stand on.
local built: { [number]: boolean } = {}
function TravelService.isBuilt(worldId: number): boolean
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
function TravelService.worldOf(player: any): number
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

function TravelService.travel(player: any, worldId: number, to: CFrame?): (boolean, string?)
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
	local arrival = to or arrivalFor(player, worldId)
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
		humanoid.Sit = false
	end
	character:PivotTo(Ground.characterCFrame(character, arrival.Position, arrival.LookVector))
	return true, nil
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
	local function near(portal: CFrame?): boolean
		return root ~= nil and portal ~= nil and (root.CFrame.Position - portal.Position).Magnitude <= TravelService.PORTAL_REACH
	end
	if not near(spots.portal) and not near(spots.link) then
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
