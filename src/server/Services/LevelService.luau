--!strict
-- Levels, XP and rebirth, server side (docs/LEVELS.md; numbers in
-- Shared/Config/Levels.luau).
--
--   LevelService.start()
--   LevelService.load(player)                 after PlayerData.load
--   LevelService.award(player, stat, baseXp)  -> { ok, gained, level, xp, needed, limit, levelsGained, atLimit }
--        stat is "speed" or "strength". The rebirth and shop multipliers are applied here.
--        XP may be a fraction, so a game can pay it in small parts; `gained` isn't rounded. It is
--        what counted: less than was paid when the player has outgrown their upgrades.
--   LevelService.info(player, stat)           -> { level, xp, needed, limit }?
--   LevelService.addTrainingBoost(fn)         fn(player, stat) -> multiplier, 1 = no boost
--   LevelService.setReach(fn)                 fn(player, stat, level) -> the level XP drops off from, and what
--                                                to buy when `level` is past it
--   LevelService.earnCoins(player, amount)    -> coins paid, with the rebirth bonus. For anything a
--                                                player earns by playing; not refunds or admin gifts.
--   LevelService.skipLevels(player, stat, n)  admin menu: up n levels
--   LevelService.refreshRunSpeed(player)      after Riding.SPEED on their character changed
--   LevelService.LevelledUp / Rebirthed       BindableEvents: (player, stat, level) / (player, count)
--
-- Request: Rebirth { confirmed = true } -> { rebirths }
--
-- The levels go in the Player attributes "Speed" and "Strength", which ChaseService reads. Speed also sets how fast the player
-- runs (Levels.runSpeed), also on the back of an animal (Shared/Riding.luau).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Levels = require(Shared:WaitForChild("Config"):WaitForChild("Levels"))
local Riding = require(Shared:WaitForChild("Riding"))

local Net = require(script.Parent.Net)
local PlayerData = require(script.Parent.PlayerData)

local LevelService = {}

LevelService.LevelledUp = Instance.new("BindableEvent")
LevelService.Rebirthed = Instance.new("BindableEvent")

local boosts: { (any, Levels.Stat) -> number } = {}
local reachOf: ((any, Levels.Stat, number) -> (number, string?))? = nil -- none: XP never drops off

local function setRunSpeed(character: Model?, speed: number)
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		local riding = (character :: Model):GetAttribute(Riding.SPEED)
		humanoid.WalkSpeed = Levels.runSpeed(speed) * (if type(riding) == "number" then riding else 1)
	end
end

function LevelService.refreshRunSpeed(player: any)
	local data = PlayerData.get(player)
	if data then
		setRunSpeed(player.Character, data.levels.speed.level)
	end
end

local function publish(player: any, data: any)
	setRunSpeed(player.Character, data.levels.speed.level)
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

-- Everyone gets it, so nearby players see the effects too. training: earned in a minigame,
-- where it shows at once (client LevelUp).
local function celebrate(player: any, kind: string, level: number, training: boolean?)
	for _, other in Players:GetPlayers() do
		Net.fireCelebration(other, { userId = player.UserId, kind = kind, level = level, training = training })
	end
end

function LevelService.addTrainingBoost(fn: (any, Levels.Stat) -> number)
	table.insert(boosts, fn)
end

function LevelService.setReach(fn: (any, Levels.Stat, number) -> (number, string?))
	reachOf = fn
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

-- `xp` is the final XP, multipliers included. reach: the level it drops off from.
local function apply(player: any, data: any, stat: Levels.Stat, xp: number, training: boolean?, reach: number?): any
	local limit = Levels.limit(data.rebirths)
	local before: Levels.Entry = data.levels[stat]
	local after, levelsGained, gained = Levels.add(before, xp, limit, reach)
	data.levels[stat] = after
	if gained > 0 then
		PlayerData.markDirty(player)
		publish(player, data)
		Net.pushState(player)
	end
	if levelsGained > 0 then
		celebrate(player, stat, after.level, training)
		LevelService.LevelledUp:Fire(player, stat, after.level)
	end
	local result: any = describe(after, data.rebirths)
	result.ok = true
	result.gained = gained
	result.levelsGained = levelsGained
	result.atLimit = after.level >= limit
	return result
end

-- Training pays every second or so, and auto goes on for hours, so a player hears
-- this once and then not again for a while. The level bar and the cards of the
-- minigames say it all the time (client Training).
local MAXED_AGAIN = 5 * 60 -- seconds
local toldMaxed: { [any]: { [string]: number } } = setmetatable({}, { __mode = "k" }) :: any

local function tellMaxed(player: any, data: any, stat: Levels.Stat)
	local limit = Levels.limit(data.rebirths)
	local advice = Levels.maxedAdvice(data.levels, data.rebirths, stat)
	local told = toldMaxed[player] or {}
	toldMaxed[player] = told
	local now = os.clock()
	if advice and (not told[stat] or now - told[stat] >= MAXED_AGAIN) then
		told[stat] = now
		Net.notify(player, string.format("%s is maxed out at level %d, so XP doesn't count. %s", Levels.NAMES[stat], limit, advice), "info")
	end
end

-- The same for a player whose upgrades don't take them further. A new tier may be outgrown at once,
-- so what it says is part of what is remembered.
local toldSlow: { [any]: { [string]: number } } = setmetatable({}, { __mode = "k" }) :: any

local function tellSlow(player: any, advice: string)
	local told = toldSlow[player] or {}
	toldSlow[player] = told
	local now = os.clock()
	if not told[advice] or now - told[advice] >= MAXED_AGAIN then
		told[advice] = now
		Net.notify(player, advice .. " XP is very slow until then.", "info")
	end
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
		if baseXp > 0 then
			tellMaxed(player, data, stat)
		end
		return apply(player, data, stat, 0)
	end
	local reach: number? = nil
	if reachOf then
		reach = reachOf(player, stat, data.levels[stat].level)
	end
	local result = apply(player, data, stat, baseXp * LevelService.trainingMultiplier(player, stat), true, reach)
	if reachOf and baseXp > 0 and not result.atLimit then
		local _, advice = reachOf(player, stat, result.level)
		if advice then
			tellSlow(player, advice)
		end
	end
	return result
end

-- Admin menu: up some levels in a stat, never past the limit.
function LevelService.skipLevels(player: any, stat: Levels.Stat, count: number): any
	local data = PlayerData.get(player)
	local entry: Levels.Entry = data.levels[stat]
	local target = math.min(entry.level + count, Levels.limit(data.rebirths))
	local xp = 0
	for level = entry.level, target - 1 do
		xp += Levels.needed(level)
	end
	return apply(player, data, stat, math.max(0, xp - entry.xp))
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
	-- Only these two fields. Coins, the farm, animals, gear and upgrades stay, and
	-- PlotService makes the farm bigger (Rebirthed).
	data.rebirths += 1
	data.levels = Levels.fresh()
	toldMaxed[player] = nil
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
		player.CharacterAdded:Connect(function(character)
			-- The Humanoid may arrive after the character does.
			if character:WaitForChild("Humanoid", 10) then
				local current = PlayerData.get(player)
				if current then
					setRunSpeed(character, current.levels.speed.level)
				end
			end
		end)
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
		if reachOf then
			for _, stat in Levels.STATS do
				local info = state.levels[stat]
				if info.level < info.limit then
					local _, advice = reachOf(player, stat, info.level)
					info.slow = advice
				end
			end
		end
		state.rebirth = {
			count = data.rebirths,
			ready = blocker == nil,
			reason = blocker,
			trainingMultiplier = now.trainingMultiplier,
			coinMultiplier = now.coinMultiplier,
		}
		-- The very multiplier award() uses, so a sign-up card can say what a round pays.
		state.trainingBoost = {
			speed = LevelService.trainingMultiplier(player, "speed"),
			strength = LevelService.trainingMultiplier(player, "strength"),
		}
	end)
end

return LevelService
