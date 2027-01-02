-- AdminLevels: the Admin menu's Levels page, server side. It sets anybody's Speed and Strength: your
-- own, somebody's in this server, and by username also of a player in another server or offline.
--
--   AdminLevels.start()                     hears the other servers
--   AdminLevels.find(player, { userId } or { name }) -> Result
--       AdminFindLevels: { userId, name, displayName, speed, strength, rebirths, limit, where }
--       where: "here", "elsewhere" (in another server) or "away"
--   AdminLevels.set(player, { userId, speed, strength }) -> Result
--       AdminSetLevels: { speed, strength, where }. Refused when a level is over the limit of their
--       rebirths (Levels.limit), because loading the save would lower it again
-- AdminService checks first that it is an admin who asks.
--
-- Somebody who isn't here is changed in their save (PlayerData.editLevels). When another server has
-- them, that one is told to save now, which brings the new levels in. Roblox doesn't promise that such a
-- message arrives: without it they come with the next save there, or when the player joins again.

local MessagingService = game:GetService("MessagingService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Levels = require(ReplicatedStorage.Shared.Config.Levels)
local LevelService = require(script.Parent.LevelService)
local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local AdminLevels = {}

local TOPIC = "LevelEdits"
local MAX_ID = 2 ^ 53

local function hereById(userId: any): any
	for _, one in Players:GetPlayers() do
		if one.UserId == userId then
			return one
		end
	end
	return nil
end

-- Who was typed: "@Name", capitals don't matter. Nil and why when there is nobody.
local function idOf(typed: string): (number?, string?)
	local name = string.match(typed, "^%s*@?([%w_]+)%s*$")
	if not name or #name < 3 or #name > 20 then
		return nil, "Type their username, the one with the @."
	end
	for _, one in Players:GetPlayers() do
		if string.lower(one.Name) == string.lower(name) then
			return one.UserId, nil
		end
	end
	local ok, found = pcall(function()
		return Players:GetUserIdFromNameAsync(name)
	end)
	if ok and type(found) == "number" then
		return found, nil
	elseif ok or string.find(string.lower(tostring(found)), "unknown user", 1, true) then
		return nil, string.format("Nobody on Roblox is called @%s.", name)
	end
	warn("[AdminLevels] looking up a name failed:", found)
	return nil, "Roblox couldn't look up that name. Try again in a moment."
end

-- The data of somebody in this server, or why it can't be changed now.
local function dataOf(other: any): (any, string?)
	local data = PlayerData.get(other)
	if not data then
		return nil, other.DisplayName .. "'s farm is still loading. Try again in a moment."
	elseif PlayerData.isUnsaved(other) then
		return nil, other.DisplayName .. "'s farm couldn't be loaded, so nothing of this visit is saved. They should join again first."
	elseif PlayerData.isLeaving(other) then
		return nil, other.DisplayName .. " is just leaving. Try again in a moment."
	end
	return data, nil
end

function AdminLevels.find(_player: any, payload: any): any
	local userId = Net.check.int(payload.userId, 1, MAX_ID)
	if not userId then
		local typed = Net.check.string(payload.name)
		if not typed then
			return Net.fail("Bad request.")
		end
		local found, why = idOf(typed)
		if not found then
			return Net.fail(why or "Bad request.")
		end
		userId = found
	end
	local result: any = { ok = true, noStateChange = true, userId = userId }
	local other = hereById(userId)
	if other then
		local data, why = dataOf(other)
		if not data then
			return Net.fail(why or "That didn't work.")
		end
		result.name, result.displayName, result.where = other.Name, other.DisplayName, "here"
		result.speed, result.strength, result.rebirths = data.levels.speed.level, data.levels.strength.level, data.rebirths
	else
		local away, why = PlayerData.editLevels(userId :: number)
		if not away then
			return Net.fail(why or "That didn't work.")
		end
		local ok, name = pcall(function()
			return Players:GetNameFromUserIdAsync(userId)
		end)
		result.name = if ok and type(name) == "string" then name else string.match(tostring(payload.name), "[%w_]+")
		result.displayName, result.where = result.name, if away.open then "elsewhere" else "away"
		result.speed, result.strength, result.rebirths = away.speed, away.strength, away.rebirths
	end
	result.limit = Levels.limit(result.rebirths)
	return result
end

function AdminLevels.set(player: any, payload: any): any
	local userId = Net.check.int(payload.userId, 1, MAX_ID)
	local speed, strength = Net.check.int(payload.speed, 1, MAX_ID), Net.check.int(payload.strength, 1, MAX_ID)
	if not userId or not speed or not strength then
		return Net.fail("Bad request.")
	end
	local wanted = { speed = speed, strength = strength }
	local other = hereById(userId)
	if not other then
		local away, why = PlayerData.editLevels(userId, wanted)
		if not away then
			return Net.fail(why or "That didn't work.")
		end
		if away.waiting then
			task.spawn(function()
				-- They may have come here meanwhile, and Studio can't reach the other servers.
				local came = hereById(userId)
				if came then
					PlayerData.save(came)
				elseif not RunService:IsStudio() then
					local ok, err = pcall(function()
						MessagingService:PublishAsync(TOPIC, { userId = userId })
					end)
					if not ok then
						warn("[AdminLevels] the other servers couldn't be told:", err)
					end
				end
			end)
		end
		return { ok = true, noStateChange = true, speed = away.speed, strength = away.strength, where = if away.open then "elsewhere" else "away" }
	end
	local data, why = dataOf(other)
	if not data then
		return Net.fail(why or "That didn't work.")
	end
	local limit = Levels.limit(data.rebirths)
	if speed > limit or strength > limit then
		return Net.fail(string.format("With %d rebirth%s %s levels can't go over %d.", data.rebirths, if data.rebirths == 1 then "" else "s", if other == player then "your" else "their", limit))
	end
	LevelService.setLevels(other, wanted)
	task.spawn(PlayerData.save, other)
	if other ~= player then
		Net.notify(other, string.format("An admin set your levels: Speed %d, Strength %d.", speed, strength), "info")
	end
	return { ok = true, noStateChange = other ~= player, speed = speed, strength = strength, where = "here" }
end

local function hear(message: any)
	local data = message.Data
	local other = if type(data) == "table" then hereById(data.userId) else nil
	if other and PlayerData.get(other) then
		PlayerData.save(other)
	end
end

function AdminLevels.start()
	if RunService:IsStudio() then
		return
	end
	task.spawn(function()
		for try = 1, 6 do
			local ok, err = pcall(function()
				MessagingService:SubscribeAsync(TOPIC, hear)
			end)
			if ok then
				return
			end
			warn("[AdminLevels] can't hear the other servers yet:", err)
			task.wait(10 * try)
		end
	end)
end

return AdminLevels
