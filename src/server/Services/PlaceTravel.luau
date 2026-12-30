-- PlaceTravel: takes a player to a world that is in another place (Shared/Config/Places.luau).
-- TravelService and PlotService decide who may go, and call this for the trip itself.
--
--   PlaceTravel.go(player, worldId, spot?) -> (ok, message?)   waits until they are gone, or until it
--       turned out that they have to stay. spot: where in that world, for who meets them there
--   PlaceTravel.isGoing(player)
--   PlaceTravel.arrival(player) -> Trip?    how they got here from another of our places. nil: they
--       just joined. It has been on their computer, so it never says what they may do
--   PlaceTravel.arrived(player)             once their data is here
--   PlaceTravel.start()
--
-- Their farm is saved first. The last save is the one of leaving, as ever (init.server), and the
-- next server waits for it (PlayerData, "One server at a time").
--
-- Which server they get: from a private server, that one's own server of the other place. Else, on
-- the way home, the farm server they came from, and on the way out the one where the others from
-- their farm server went last (MemoryStore), so friends stay together. When that one is full or
-- gone, any other. Every server says there that it is open and, as it closes, that it isn't: asking
-- Roblox for one that is gone costs the player several seconds.

local MemoryStoreService = game:GetService("MemoryStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TeleportService = game:GetService("TeleportService")

local Places = require(ReplicatedStorage.Shared.Config.Places)
local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)

local AdminList = require(script.Parent.AdminList)
local PlayerData = require(script.Parent.PlayerData)

local PlaceTravel = {}

PlaceTravel.ATTRIBUTE = "ChangingPlace" -- on the player, the world they are on their way to
PlaceTravel.LEAVING = 15 -- seconds to wait for a player to be gone before trying again
local TRIES = 3 -- any server, after the one with their friends
local ASKING = 3 -- the longest wait for which server that is
local TOGETHER = "WorldServers" -- MemoryStore map: "<world>_<farm server>" -> the server they went to
local OPEN = "OpenServers" -- MemoryStore map: server -> true
local REMEMBER = 3600 -- seconds
-- What an admin switched on goes along: it isn't a new visit.
local PERKS = { AdminList.PERKS_ON, "BattlesOff", "MatchAnimalStats" }

export type Trip = { home: string?, spot: string?, perks: { [string]: boolean } }

local trips: { [any]: Trip } = setmetatable({}, { __mode = "k" }) :: any
local going: { [any]: boolean } = setmetatable({}, { __mode = "k" }) :: any
local refused: { [any]: boolean } = setmetatable({}, { __mode = "k" }) :: any

function PlaceTravel.isGoing(player: any): boolean
	return going[player] == true
end

function PlaceTravel.arrival(player: any): Trip?
	if trips[player] == nil then
		local ok, data = pcall(function()
			return player:GetJoinData().TeleportData
		end)
		local raw: any = if ok and type(data) == "table" then data.trip else nil
		if type(raw) ~= "table" then
			return nil
		end
		local perks = {}
		for _, name in PERKS do
			perks[name] = type(raw.perks) == "table" and raw.perks[name] == true
		end
		trips[player] = {
			home = if type(raw.home) == "string" and #raw.home > 0 and #raw.home <= 64 then raw.home else nil,
			spot = if type(raw.spot) == "string" and #raw.spot <= 64 then raw.spot else nil,
			perks = perks,
		}
	end
	return trips[player]
end

-- The farm server this player's trip started from.
local function homeOf(player: any): string?
	if Places.holds(Worlds.HOME) then
		return if game.PrivateServerId == "" and game.JobId ~= "" then game.JobId else nil
	end
	local trip = PlaceTravel.arrival(player)
	return trip and trip.home
end

local function friendsMap(): any
	return MemoryStoreService:GetHashMap(TOGETHER)
end

function PlaceTravel.arrived(player: any)
	local trip = PlaceTravel.arrival(player)
	if not trip then
		return
	end
	if AdminList.isListed(player) then
		for name, on in trip.perks do
			if on then
				player:SetAttribute(name, true)
			end
		end
	end
	local here = Places.here()
	if here and trip.home and game.PrivateServerId == "" then
		task.spawn(pcall, function()
			friendsMap():SetAsync(here .. "_" .. trip.home, game.JobId, REMEMBER)
		end)
	end
end

local function isOpen(job: string): boolean
	local ok, open = pcall(function()
		return (MemoryStoreService:GetHashMap(OPEN) :: any):GetAsync(job)
	end)
	return not ok or open == true -- when nobody can say, trying it is what brings friends together
end

local function serverWithFriends(player: any, worldId: number): string?
	local home = homeOf(player)
	local found: string? = home
	if home and worldId ~= Worlds.HOME then
		local ok, answer = pcall(function()
			return friendsMap():GetAsync(worldId .. "_" .. home)
		end)
		found = if ok and type(answer) == "string" then answer else nil
	end
	return if found and isOpen(found) then found else nil
end

local function send(player: any, placeId: number, trip: Trip, route: (any) -> ()): boolean
	refused[player] = nil
	local ok, err = pcall(function()
		local options = Instance.new("TeleportOptions")
		route(options)
		options:SetTeleportData({ trip = trip })
		TeleportService:TeleportAsync(placeId, { player }, options)
	end)
	if not ok then
		warn("[PlaceTravel] teleport failed:", err)
		return player.Parent ~= Players
	end
	local stop = os.clock() + PlaceTravel.LEAVING
	while player.Parent == Players and not refused[player] and os.clock() < stop do
		task.wait(0.1)
	end
	return player.Parent ~= Players
end

local function leave(player: any, worldId: number, placeId: number, spot: string?): (boolean, string?)
	-- A private server that somebody pays for has servers of its own in the other places.
	local vip = game.PrivateServerId ~= "" and game.PrivateServerOwnerId ~= 0
	local friends: string?, asked = nil, vip
	if not vip then
		task.spawn(function() -- while the farm is being saved
			friends = serverWithFriends(player, worldId)
			asked = true
		end)
	end
	local saved = PlayerData.save(player)
	if not saved and PlayerData.keepsSaves() and not PlayerData.isUnsaved(player) then
		return false, "Your farm couldn't be saved just now, so you stay here. Please try again!"
	end
	local perks = {}
	for _, name in PERKS do
		perks[name] = player:GetAttribute(name) == true
	end
	local trip: Trip = { home = homeOf(player), spot = spot, perks = perks }
	local stop = os.clock() + ASKING
	while not asked and os.clock() < stop do
		task.wait(0.05)
	end
	if friends and send(player, placeId, trip, function(options)
		options.ServerInstanceId = friends
	end) then
		return true, nil
	end
	for try = 1, TRIES do
		if send(player, placeId, trip, function(options)
			if vip then
				options.VipServerId = game.PrivateServerId
			end
		end) then
			return true, nil
		elseif try < TRIES then
			task.wait(2 * try)
		end
	end
	return false, "We couldn't take you to " .. (Worlds.get(worldId) :: Worlds.World).name .. " right now. Please try again in a moment!"
end

function PlaceTravel.go(player: any, worldId: number, spot: string?): (boolean, string?)
	local placeId = Places.idOf(worldId)
	if not placeId then
		return false, "That world isn't open yet."
	elseif going[player] then
		return false, "You're already on your way."
	end
	going[player] = true
	player:SetAttribute(PlaceTravel.ATTRIBUTE, worldId)
	local ran, ok, message = pcall(leave, player, worldId, placeId, spot)
	if not ran then
		warn("[PlaceTravel]", ok)
		ok, message = player.Parent ~= Players, "You can't travel right now. Please try again!"
	end
	if not ok then
		going[player] = nil
		player:SetAttribute(PlaceTravel.ATTRIBUTE, nil)
	end
	return ok :: boolean, message
end

local function sayOpen()
	local job = game.JobId
	if job == "" or game.PrivateServerId ~= "" then
		return
	end
	local map: any = MemoryStoreService:GetHashMap(OPEN)
	local closed = false
	game:BindToClose(function()
		closed = true
		pcall(map.RemoveAsync, map, job)
	end)
	while not closed do
		pcall(map.SetAsync, map, job, true, REMEMBER)
		if closed then
			pcall(map.RemoveAsync, map, job) -- it was on its way as the server closed
		end
		task.wait(REMEMBER / 3)
	end
end

function PlaceTravel.start()
	task.spawn(pcall, sayOpen)
	TeleportService.TeleportInitFailed:Connect(function(player, result, message)
		if going[player] then
			warn(string.format("[PlaceTravel] %s couldn't be moved: %s %s", player.Name, tostring(result), tostring(message)))
			refused[player] = true
		end
	end)
end

return PlaceTravel
