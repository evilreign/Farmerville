-- LeaderboardService: the scores on the global leaderboards (Shared/Config/Leaderboards.luau,
-- docs/LEADERBOARDS.md).
--
--   LeaderboardService.start()          once, after World/Leaderboards.ensure
--   LeaderboardService.load(player)     their data is there
--   LeaderboardService.release(player)  before PlayerData forgets them
--
-- Every server, whichever world it has, writes the scores of its own players to an OrderedDataStore
-- per board, key "u_<UserId>". The places of one experience share those, so one board covers all
-- worlds. The servers with the farm read the top of each and hang it on the boards.
--
-- A score is a copy: PlayerData has the real numbers, so a write that fails is made up for by the next.

local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local UserService = game:GetService("UserService")

local Config = game:GetService("ReplicatedStorage").Shared.Config
local Leaderboards = require(Config.Leaderboards)
local Places = require(Config.Places)
local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local LeaderboardService = {}

local EXTRA = 10 -- read past the last row, to make up for admins that are left out
local FIRST_READ = 4 -- seconds after the start

local written: { [any]: { [string]: number } } = {} -- what this server last wrote for a player
local names: { [number]: { name: string, username: string } } = {}
local parts: { [string]: BasePart } = {}
local warned: { [string]: boolean } = {}

local function complain(what: string, err: any)
	if not warned[what] then
		warned[what] = true
		warn(string.format("[LeaderboardService] %s failed: %s", what, tostring(err)))
	end
end

local function ranked(player: any): boolean
	return Leaderboards.ADMINS or not AdminList.isListed(player)
end

-- Writes the scores that changed. Doesn't wait.
local function write(player: any)
	local data, last = PlayerData.get(player), written[player]
	-- Without their real save the numbers are those of a new farm.
	if not data or not last or not ranked(player) or PlayerData.isUnsaved(player) or not PlayerData.keepsSaves() then
		return
	end
	for _, board in Leaderboards.LIST do
		local score = Leaderboards.score(board.id, data)
		-- Spent it all: that has to be written too, but somebody who never had any stays out of the store.
		if score ~= last[board.id] and (Leaderboards.counts(board.id, score) or last[board.id] or data.earned > 0) then
			last[board.id] = score
			task.spawn(function()
				local ok, err = pcall(function()
					DataStoreService:GetOrderedDataStore(board.store):SetAsync("u_" .. player.UserId, score)
				end)
				if not ok then
					complain("writing", err)
					if last[board.id] == score then
						last[board.id] = -1 -- the next round tries again
					end
				end
			end)
		end
	end
end

function LeaderboardService.load(player: any)
	if PlayerData.get(player) then
		written[player] = {}
		write(player)
	end
end

function LeaderboardService.release(player: any)
	write(player)
	written[player] = nil
end

-- Display names for these ids, as far as Roblox gives them.
local function learnNames(ids: { number })
	local missing = {}
	for _, id in ids do
		if not names[id] then
			table.insert(missing, id)
		end
	end
	if #missing == 0 then
		return
	end
	local ok, err = pcall(function()
		for _, info in UserService:GetUserInfosByUserIdsAsync(missing) do
			names[info.Id] = { name = info.DisplayName, username = info.Username }
		end
	end)
	if not ok then
		complain("looking up names", err)
	end
end

-- The rows for the board, and everybody's place by user id.
local function read(board: Leaderboards.Board): ({ Leaderboards.Row }, { [number]: number })
	local page = DataStoreService:GetOrderedDataStore(board.store):GetSortedAsync(false, Leaderboards.RANKED):GetCurrentPage()
	local found: { Leaderboards.Row } = {}
	for _, entry in page do
		local id = tonumber(string.match(entry.key, "^u_(%d+)$"))
		if id and Leaderboards.counts(board.id, entry.value) then
			table.insert(found, { userId = id, name = "", score = entry.value })
		end
	end
	local ids = {}
	for i = 1, math.min(#found, Leaderboards.ROWS + EXTRA) do
		ids[i] = found[i].userId
	end
	learnNames(ids)
	local rows, places, place = {}, {}, 0
	for _, row in found do
		local known = names[row.userId]
		-- Somebody who became an admin after they got on the board.
		if known and not ranked({ Name = known.username }) then
			continue
		end
		place += 1
		places[row.userId] = place
		if place <= Leaderboards.ROWS then
			row.name = if known then known.name else "Farmer"
			table.insert(rows, row)
		end
	end
	return rows, places
end

local function refresh()
	for _, board in Leaderboards.LIST do
		local part = parts[board.id]
		if part then
			local ok, rows, places = pcall(read, board)
			if ok then
				part:SetAttribute("Rows", HttpService:JSONEncode(rows))
				part:SetAttribute("Read", true)
				for _, player in Players:GetPlayers() do
					player:SetAttribute(Leaderboards.RANK .. board.id, (places :: any)[player.UserId])
				end
			else
				complain("reading", rows) -- what hangs there stays
			end
		end
	end
end

function LeaderboardService.start(boards: { [string]: BasePart }?)
	parts = boards or {}
	Net.addStateProvider(function(player, state)
		if ranked(player) then
			local data = PlayerData.get(player)
			state.boards = {}
			for _, board in Leaderboards.LIST do
				state.boards[board.id] = Leaderboards.score(board.id, data)
			end
		end
	end)
	PlayerData.onClosing(function()
		for player in table.clone(written) do
			LeaderboardService.release(player)
		end
	end)
	task.spawn(function()
		while true do
			task.wait(Leaderboards.WRITE_SECONDS)
			for player in table.clone(written) do
				write(player)
			end
		end
	end)
	if Places.holds(0) and next(parts) then
		task.spawn(function()
			task.wait(FIRST_READ)
			while true do
				refresh()
				task.wait(Leaderboards.READ_SECONDS)
			end
		end)
	end
end

return LeaderboardService
