-- RestartService: an admin restarts this server, or every one that is as old or older (and all of
-- the worlds' other places, Config/Places.luau), and
-- everybody in it comes back on the newest published version of the game.
--
--   RestartService.isStopover() / runStopover()   first of all on every server, see below
--   RestartService.start()                        on a normal server
--   RestartService.ask(everywhere) -> Result      AdminService, after checking that it is an admin
--   RestartService.rejoin(player, message)        AdminService: one player leaves and comes straight
--                                                 back, for another of their saves. `message` is what
--                                                 they read if they have to join again by themselves
--
-- How it goes: everyone sees a countdown (the Workspace attribute RestartsAt), their screen is
-- covered (the Player attribute MovingOn), their farms are saved, and all of them together go to
-- the stopover: a reserved server of this same place. Roblox starts a new server with the newest
-- version, so it knows which one that is. It holds no farms and only sends them on, together, to
-- a normal server. Straight there isn't possible: Roblox could put them back in the server they
-- come from. If they still end up in an old one, it sends them on again, MAX_ROUNDS times.
-- Anybody who can't be moved stays and plays on.
--
-- The rest of leaving (trades, an animal on a lasso, the last save) is as ever: init.server and
-- PlayerData. Roblox restarts servers itself too: Creator Hub > Server management.

local HttpService = game:GetService("HttpService")
local MessagingService = game:GetService("MessagingService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TeleportService = game:GetService("TeleportService")
local Workspace = game:GetService("Workspace")

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local RestartService = {}

RestartService.WARNING = 30 -- seconds from the button to the move
local COVER = 1 -- seconds until every screen is covered
local TOPIC = "RestartServers"
local TOGETHER = 50 -- the most players Roblox moves at once
local TRIES = 4
local LEAVING = 25 -- seconds to wait for a player to be gone before trying again
local MAX_ROUNDS = 3
local GATHER = 15 -- seconds the stopover waits for the others
local SETTLE = 3 -- and then for the old server to close
local STAYED = "We couldn't move you to a new server, so you stay in this one. Your farm is safe, just play on!"

local restarting = false -- from the button until everyone is gone, or somebody had to stay
local closed = false -- the move has begun: whoever joins now is sent on

-- What a player brings along: { version, rounds, count, vip }. It has been on their computer, so
-- it only ever decides where they go themselves.
local function brought(player: Player): { version: number, rounds: number, count: number, vip: string? }
	local ok, data = pcall(function()
		return player:GetJoinData().TeleportData
	end)
	local from: any = if ok and type(data) == "table" then data else {}
	local function number(value: any): number
		return if Net.check.finite(value) then value else 0
	end
	return { version = number(from.version), rounds = number(from.rounds), count = number(from.count), vip = if type(from.vip) == "string" then from.vip else nil }
end

local refused: { [Player]: boolean } = {}

local function stillHere(players: { Player }): { Player }
	local here = {}
	for _, player in players do
		if player.Parent == Players then
			table.insert(here, player)
		end
	end
	return here
end

-- Moves them, and gives back whoever is still here after TRIES times. optionsFor(try) says where to.
local function send(players: { Player }, optionsFor: (number) -> TeleportOptions): { Player }
	for try = 1, TRIES do
		local here = stillHere(players)
		-- One player can hold up the whole group, so after the first time each goes alone.
		local size = if try == 1 then TOGETHER else 1
		local going: { Player } = {}
		for first = 1, #here, size do
			local group = table.move(here, first, math.min(first + size - 1, #here), 1, {})
			for _, player in group do
				refused[player] = nil
			end
			local ok, err = pcall(function()
				TeleportService:TeleportAsync(game.PlaceId, group, optionsFor(try))
			end)
			if ok then
				table.move(group, 1, #group, #going + 1, going)
			else
				warn("[RestartService] teleport failed:", err)
			end
		end
		local stop = os.clock() + LEAVING
		while os.clock() < stop do
			local waiting = false
			for _, player in stillHere(going) do
				waiting = waiting or not refused[player]
			end
			if not waiting then
				break
			end
			task.wait(0.25)
		end
		if #stillHere(players) == 0 then
			break
		elseif try < TRIES then
			task.wait(2 * try)
		end
	end
	for _, player in players do
		refused[player] = nil
	end
	return stillHere(players)
end

local function toStopover(players: { Player }, rounds: number): { Player }
	if #players == 0 then
		return {}
	end
	local id = HttpService:GenerateGUID(false)
	return send(players, function()
		local options = Instance.new("TeleportOptions")
		options.ReservedServerId = id
		-- A private server that somebody pays for: they go back to that one.
		options:SetTeleportData({ rounds = rounds, count = #players, vip = if game.PrivateServerId ~= "" then game.PrivateServerId else nil })
		return options
	end)
end

local function reopen(players: { Player })
	restarting, closed = false, false
	for _, player in players do
		if player.Parent == Players then
			player:SetAttribute("MovingOn", nil)
			Net.notify(player, STAYED, "error")
		end
	end
end

-- Saves them all at the same time. Gives back whose farm is safe, and whose isn't.
local function save(players: { Player }): ({ Player }, { Player })
	local safe: { Player }, unsafe: { Player } = {}, {}
	for _, player in players do
		task.spawn(function()
			local ok, saved = pcall(PlayerData.save, player)
			-- Still loading, or without a farm to save: nothing gets lost.
			local nothing = not PlayerData.isLoaded(player) or PlayerData.isUnsaved(player) or not PlayerData.keepsSaves()
			table.insert(if (ok and saved) or nothing then safe else unsafe, player)
		end)
	end
	while #safe + #unsafe < #players do
		task.wait(0.1)
	end
	return safe, unsafe
end

local function restart()
	if restarting then
		return
	end
	restarting = true
	Workspace:SetAttribute("RestartsAt", Workspace:GetServerTimeNow() + RestartService.WARNING)
	task.wait(RestartService.WARNING)
	closed = true
	local players = Players:GetPlayers()
	for _, player in players do
		player:SetAttribute("MovingOn", true)
	end
	Workspace:SetAttribute("RestartsAt", nil)
	task.wait(COVER)
	local safe, stay = save(players)
	for _, player in toStopover(safe, 1) do
		table.insert(stay, player)
	end
	if #stay > 0 then
		reopen(stay)
	end
end

local function onJoin(player: Player)
	local from = brought(player)
	if not closed and from.version <= game.PlaceVersion then
		return
	end
	if from.rounds < MAX_ROUNDS then
		player:SetAttribute("MovingOn", true)
		local stay = toStopover({ player }, from.rounds + 1)
		if #stay > 0 then
			reopen(stay)
		end
	elseif closed then
		reopen({})
	end
end

function RestartService.rejoin(player: Player, message: string)
	if not RunService:IsStudio() then
		player:SetAttribute("MovingOn", true)
		toStopover({ player }, 1)
	end
	if player.Parent == Players then
		player:Kick(message)
	end
end

function RestartService.ask(everywhere: boolean): any
	if RunService:IsStudio() then
		return Net.fail("Studio has no other servers to go to. This works in the published game.")
	end
	if restarting then
		return Net.fail("This server is already restarting.")
	end
	if everywhere then
		local ok, err = pcall(function()
			MessagingService:PublishAsync(TOPIC, { version = game.PlaceVersion, place = game.PlaceId })
		end)
		if not ok then
			warn("[RestartService] publishing failed:", err)
			return Net.fail("The other servers couldn't be reached, so nothing was restarted. Please try again.")
		end
	end
	task.spawn(restart)
	return { ok = true, seconds = RestartService.WARNING, noStateChange = true }
end

local function watchRefusals()
	TeleportService.TeleportInitFailed:Connect(function(player, result, message)
		warn(string.format("[RestartService] %s couldn't be moved: %s %s", player.Name, tostring(result), tostring(message)))
		refused[player] = true
	end)
end

function RestartService.start()
	if RunService:IsStudio() then
		return
	end
	watchRefusals()
	Players.PlayerAdded:Connect(onJoin)
	for _, player in Players:GetPlayers() do
		task.spawn(onJoin, player)
	end
	-- An admin on another server: PlaceVersion says whether this one is newer than theirs.
	task.spawn(function()
		for try = 1, 6 do
			local ok, err = pcall(function()
				MessagingService:SubscribeAsync(TOPIC, function(message)
					local data = message.Data
					if type(data) ~= "table" or not Net.check.finite(data.version) then
						return
					end
					-- Each of our places counts its own versions, so from another one there is nothing to compare.
					if (data.place ~= nil and data.place ~= game.PlaceId) or game.PlaceVersion <= data.version then
						restart()
					end
				end)
			end)
			if ok then
				return
			end
			warn("[RestartService] can't hear the other servers yet:", err)
			task.wait(10 * try)
		end
	end)
end

-- The game uses no other reserved servers.
function RestartService.isStopover(): boolean
	return game.PrivateServerId ~= "" and game.PrivateServerOwnerId == 0 and not RunService:IsStudio()
end

function RestartService.runStopover()
	Players.CharacterAutoLoads = false
	Workspace:SetAttribute("Stopover", true) -- the client only shows its loading screen
	watchRefusals()
	local since: number? = nil
	while true do
		task.wait(0.5)
		local players = Players:GetPlayers()
		if #players == 0 then
			since = nil
			continue
		end
		since = since or os.clock()
		local count, rounds, vip = 0, 0, nil :: string?
		for _, player in players do
			local from = brought(player)
			count, rounds, vip = math.max(count, from.count), math.max(rounds, from.rounds), vip or from.vip
		end
		if #players < count and os.clock() - (since :: number) < GATHER then
			continue
		end
		task.wait(SETTLE)
		local stay = send(Players:GetPlayers(), function(try)
			local options = Instance.new("TeleportOptions")
			-- Its owner may have closed it meanwhile: the last time anywhere is good.
			if vip and try < TRIES then
				options.VipServerId = vip
			end
			options:SetTeleportData({ version = game.PlaceVersion, rounds = rounds })
			return options
		end)
		for _, player in stay do
			player:Kick("The server has restarted and your farm is saved. Join again to play on!")
		end
		since = nil
	end
end

return RestartService
