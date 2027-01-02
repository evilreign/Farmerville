-- AnimalService: the animals each player owns.
--
--   AnimalService.start()                          -- registers with Net
--   AnimalService.capture(player, variant, size, finish?, was?)   -- adds a new animal, returns its record.
--                                                  -- was: its entry in AnimalService.released
--   AnimalService.released[model]                  -- a wild animal that was somebody's (ReleaseService)
--   AnimalService.find(player, uid)                -- one of the player's records, or nil
--   AnimalService.remove(player, uid)              -- takes a record out and returns it (a trade)
--   AnimalService.give(player, record)             -- puts one in their bag that was somebody else's.
--                                                  -- It wasn't caught, so it isn't in their index
--
-- Records live in PlayerData (data.animals, see AnimalInfo.AnimalRecord) and
-- are sent to the client as PlayerState.animals. Every capture also counts
-- towards the player's animal index (data.index, sent as PlayerState.index). An
-- admin with their perks on gets data.indexAdmin instead, once they have filled or
-- cleared their index from the admin panel.
--
-- Request: RenameAnimal { uid, name } -> { name }

local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TextService = game:GetService("TextService")

local AnimalIndex = require(ReplicatedStorage.Shared.AnimalIndex)
local AnimalInfo = require(ReplicatedStorage.Shared.AnimalInfo)
local AdminList = require(script.Parent.AdminList)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local AnimalService = {}

function AnimalService.find(player: any, uid: any)
	local data = PlayerData.get(player)
	if data and type(uid) == "string" then
		for _, rec in data.animals do
			if rec.uid == uid then
				return rec
			end
		end
	end
	return nil
end

local function newUid(player: any): string
	while true do
		local uid = string.sub(string.gsub(HttpService:GenerateGUID(false), "-", ""), 1, 10)
		if not AnimalService.find(player, uid) then
			return uid
		end
	end
end

-- by: the UserId of who let it go. The rest is as it was then.
export type Released = { by: number, water: number, food: number, grow: number }
AnimalService.released = setmetatable({}, { __mode = "k" }) :: { [any]: Released }

-- Adds a freshly caught animal to the player's bag. Nil if their data isn't loaded.
function AnimalService.capture(player: any, variant: string, size: number, finish: string?, was: Released?)
	local data = PlayerData.get(player)
	if not data then
		return nil
	end
	local rec: AnimalInfo.AnimalRecord = {
		uid = newUid(player),
		variant = variant,
		size = size,
		finish = finish,
		name = AnimalInfo.label(variant, nil, finish),
		water = if was then was.water else AnimalInfo.START_WATER,
		food = if was then was.food else AnimalInfo.START_FOOD,
		grow = if was then was.grow else math.max(0, AnimalInfo.derive(variant, size).growSeconds - AnimalInfo.FIRST_HARVEST),
		placed = nil,
	}
	table.insert(data.animals, rec)
	if not was or was.by ~= player.UserId then -- your own back again is no new catch
		local first = AnimalIndex.record(data.index, variant, size, finish)
		if data.indexAdmin then
			local firstAdmin = AnimalIndex.record(data.indexAdmin, variant, size, finish)
			first = if AdminList.isAdmin(player) then firstAdmin else first
		end
		for _, ref in first do
			data.newIndex[ref] = true
		end
	end
	PlayerData.markDirty(player)
	Net.pushState(player)
	return rec
end

function AnimalService.remove(player: any, uid: string)
	local data = PlayerData.get(player)
	for i, rec in if data then data.animals else {} do
		if rec.uid == uid then
			PlayerData.markDirty(player)
			return table.remove(data.animals, i)
		end
	end
	return nil
end

function AnimalService.give(player: any, rec: any)
	local data = PlayerData.get(player)
	rec.placed = nil
	if AnimalService.find(player, rec.uid) then
		rec.uid = newUid(player) -- they are only different within one farm
	end
	table.insert(data.animals, rec)
	PlayerData.markDirty(player)
end

-- Trims, drops control characters and joins runs of spaces. Nil if nothing is
-- left or it is too long.
function AnimalService.cleanName(raw: any): string?
	local text = Net.check.string(raw, 200)
	if not text or not utf8.len(text) then
		return nil
	end
	text = string.gsub(text, "%c", " ")
	text = string.gsub(text, "%s+", " ")
	text = string.match(text, "^%s*(.-)%s*$") or ""
	local length = utf8.len(text) or 0
	if length == 0 or length > AnimalInfo.MAX_NAME_LENGTH then
		return nil
	end
	return text
end

local function rename(player: any, payload: any)
	local owned = AnimalService.find(player, payload.uid)
	if not owned then
		return Net.fail("That animal isn't yours.")
	end
	-- Back to the name it was caught with: ours, so there is nothing to check.
	if payload.name == AnimalInfo.label(owned.variant, nil, owned.finish) then
		owned.name = payload.name
		return { ok = true, name = owned.name }
	end
	local name = AnimalService.cleanName(payload.name)
	if not name then
		return Net.fail(string.format("Names need 1 to %d characters.", AnimalInfo.MAX_NAME_LENGTH))
	end
	-- Roblox requires its text filter on anything players write that others can see.
	local ok, filtered = pcall(function()
		return TextService:FilterStringAsync(name, player.UserId):GetNonChatStringForBroadcastAsync()
	end)
	if not ok then
		warn("[AnimalService] text filter failed:", filtered)
		return Net.fail("Couldn't check that name. Please try again.")
	end
	if filtered ~= name then
		return Net.fail("That name isn't allowed. Try another one.")
	end
	-- The filter yields, so look the animal up again.
	local rec = AnimalService.find(player, payload.uid)
	if not rec then
		return Net.fail("That animal isn't yours.")
	end
	rec.name = name
	return { ok = true, name = name }
end

function AnimalService.start()
	Net.register("RenameAnimal", rename)
	Net.register("IndexSeen", function(player, payload)
		if type(payload.refs) ~= "table" then
			return Net.fail("Bad request.")
		end
		local data = PlayerData.get(player)
		for _, ref in payload.refs do
			if type(ref) == "string" then
				data.newIndex[ref] = nil
			end
		end
		return { ok = true }
	end)
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		state.animals = if data then data.animals else {}
		state.index = if not data then {} elseif data.indexAdmin and AdminList.isAdmin(player) then data.indexAdmin else data.index
		state.newIndex = if data then data.newIndex else {}
	end)
end

return AnimalService
