--!strict
-- Levels, XP and rebirth, server side (docs/LEVELS.md; numbers in
-- Shared/Config/Levels.luau).
--
--   LevelService.start()
--   LevelService.load(player)                 after PlayerData.load
--   LevelService.award(player, stat, baseXp)  -> { ok, gained, level, xp, needed, limit, levelsGained, atLimit }
--        stat is "speed" or "strength". The rebirth and shop multipliers are applied here.
--   LevelService.info(player, stat)           -> { level, xp, needed, limit }?
--   LevelService.addTrainingBoost(fn)         fn(player, stat) -> multiplier, 1 = no boost
--   LevelService.earnCoins(player, amount)    -> coins paid, with the rebirth bonus. For anything a
--                                                player earns by playing; not refunds or admin gifts.
--   LevelService.skipLevel(player, stat)      admin menu: up one level
--   LevelService.LevelledUp / Rebirthed       BindableEvents: (player, stat, level) / (player, count)
--
-- Request: Rebirth { confirmed = true } -> { rebirths }
--
-- The level is the stat: it is copied to the Player attributes "Speed" and
-- "Strength", which ChaseService reads.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared:WaitForChild("Config"):WaitForChild("Levels"))
local Progression = require(Shared:WaitForChild("Config"):WaitForChild("Progression"))

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local LevelService = {}

LevelService.LevelledUp = Instance.new("BindableEvent")
LevelService.Rebirthed = Instance.new("BindableEvent")

local boosts: { (any, Levels.Stat) -> number } = {}

local function publish(player: any, data: any)
	player:SetAttribute("Speed", data.levels.speed.level)
	player:SetAttribute("Strength", data.levels.strength.level)
end

local function describe(entry: Levels.Entry, rebirths: number)
	return {
		level = entry.level,
		xp = math.floor(entry.xp),
		needed = Levels.needed(entry.level),
		limit = Levels.limit(rebirths),
	}
end

-- Everyone gets it, so nearby players see the effects too.
local function celebrate(player: any, kind: string, level: number)
	for _, other in Players:GetPlayers() do
		Net.fireCelebration(other, { userId = player.UserId, kind = kind, level = level })
	end
end

function LevelService.addTrainingBoost(fn: (any, Levels.Stat) -> number)
	table.insert(boosts, fn)
end

function LevelService.trainingMultiplier(player: any, stat: Levels.Stat): number
	local data = PlayerData.get(player)
	local total = Levels.rebirthPreview(if data then data.rebirths else 0).trainingMultiplier
	for _, fn in boosts do
		local ok, value = pcall(fn, player, stat)
		if ok and Net.check.finite(value) and value > 0 then
			total *= value
		else
			warn("[LevelService] a training boost failed:", value)
		end
	end
	return total
end

function LevelService.info(player: any, stat: Levels.Stat): any
	local data = PlayerData.get(player)
	return if data then describe(data.levels[stat], data.rebirths) else nil
end

-- `gained` is the final XP, multipliers included.
local function apply(player: any, data: any, stat: Levels.Stat, gained: number): any
	local limit = Levels.limit(data.rebirths)
	local after, levelsGained = Levels.add(data.levels[stat], gained, limit)
	data.levels[stat] = after
	if gained > 0 then
		PlayerData.markDirty(player)
		publish(player, data)
		Net.pushState(player)
	end
	if levelsGained > 0 then
		celebrate(player, stat, after.level)
		LevelService.LevelledUp:Fire(player, stat, after.level)
	end
	local result: any = describe(after, data.rebirths)
	result.ok = true
	result.gained = math.floor(gained + 0.5)
	result.levelsGained = levelsGained
	result.atLimit = after.level >= limit
	return result
end

function LevelService.award(player: any, stat: Levels.Stat, baseXp: number): any
	local data = PlayerData.get(player)
	if not data then
		return Net.fail("Your farm is still loading. Try again in a moment.")
	end
	if not Levels.isStat(stat) or not Net.check.finite(baseXp) or baseXp < 0 then
		warn("[LevelService] bad award:", stat, baseXp)
		return Net.fail("Something went wrong. Please try again.")
	end
	if data.levels[stat].level >= Levels.limit(data.rebirths) then
		return apply(player, data, stat, 0)
	end
	return apply(player, data, stat, baseXp * LevelService.trainingMultiplier(player, stat))
end

-- Admin menu: up one level in a stat, never past the limit.
function LevelService.skipLevel(player: any, stat: Levels.Stat): any
	local data = PlayerData.get(player)
	local entry: Levels.Entry = data.levels[stat]
	if entry.level >= Levels.limit(data.rebirths) then
		return apply(player, data, stat, 0)
	end
	return apply(player, data, stat, Levels.needed(entry.level) - entry.xp)
end

function LevelService.coinMultiplier(player: any): number
	local data = PlayerData.get(player)
	return Levels.rebirthPreview(if data then data.rebirths else 0).coinMultiplier
end

function LevelService.earnCoins(player: any, amount: number): number
	local data = PlayerData.get(player)
	if not data or not Net.check.finite(amount) or amount <= 0 then
		return 0
	end
	local paid = math.floor(amount * LevelService.coinMultiplier(player) + 0.5)
	data.coins += paid
	PlayerData.markDirty(player)
	Net.pushState(player)
	return paid
end

local function rebirth(player: any, payload: any): any
	if payload.confirmed ~= true then
		return Net.fail("Confirm the rebirth first.")
	end
	local data = PlayerData.get(player)
	local blocker = Levels.rebirthBlocker(data.levels, data.rebirths)
	if blocker then
		return Net.fail(blocker)
	end
	-- Only these three fields. The farm, animals, gear and upgrades stay.
	data.rebirths += 1
	data.levels = Levels.fresh()
	data.coins = Progression.STARTING_COINS
	PlayerData.markDirty(player)
	publish(player, data)
	task.spawn(PlayerData.save, player) -- too big a step to wait for the autosave
	celebrate(player, "rebirth", data.rebirths)
	LevelService.Rebirthed:Fire(player, data.rebirths)
	return { ok = true, rebirths = data.rebirths } -- Net pushes the new state
end

function LevelService.load(player: any)
	local data = PlayerData.get(player)
	if data then
		publish(player, data)
	end
end

function LevelService.start()
	Net.register("Rebirth", rebirth)
	Net.addStateProvider(function(player, state)
		local data = PlayerData.get(player)
		local now = Levels.rebirthPreview(data.rebirths)
		local blocker = Levels.rebirthBlocker(data.levels, data.rebirths)
		state.levels = {
			speed = describe(data.levels.speed, data.rebirths),
			strength = describe(data.levels.strength, data.rebirths),
		}
		state.rebirth = {
			count = data.rebirths,
			ready = blocker == nil,
			reason = blocker,
			trainingMultiplier = now.trainingMultiplier,
			coinMultiplier = now.coinMultiplier,
		}
	end)
end

return LevelService
