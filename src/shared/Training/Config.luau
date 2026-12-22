--!strict
-- Tuning for the two training minigames (docs/TRAINING.md): the stump pull
-- (strength) and the rooster race (speed). Server and client both read this.

local Config = {}

export type Kind = "strength" | "speed"

-- Both games run in fixed steps, so the server can replay a round exactly.
Config.TICK = 1 / 30

-- Player attribute the server sets while a round is on. The level-up
-- animation waits for it, and wild animals and shops can check it.
Config.BUSY_ATTRIBUTE = "InMinigame"

-- XP for a flawless round at tier 1, before the rebirth and shop multipliers.
-- An average round gives about two thirds of it.
Config.PERFECT_XP = 18

-- A round's XP is PERFECT_XP * tier.xp * (WIN_FLOOR + (1 - WIN_FLOOR) * score),
-- or PERFECT_XP * tier.xp * FAIL_SHARE * how far you got when the rope snaps,
-- or PERFECT_XP * tier.xp * LOSS_SHARE * score when the rooster wins, so
-- standing still or running into everything is never worth it.
Config.WIN_FLOOR = 0.3
Config.FAIL_SHARE = 0.25
Config.LOSS_SHARE = 0.35

-- The server refuses a result that arrives sooner than the round can last, or
-- much later (someone running it in slow motion).
Config.EARLY_SLACK = 0.5
Config.LATE_SLACK = 9
Config.ROUND_LIMIT = 90 -- a round nobody finished is dropped after this long
Config.COUNTDOWN = 3 -- seconds of 3, 2, 1 before a round
Config.COOLDOWN = 1 -- between rounds
Config.REACH = 26 -- how far from the station's prompt a round can start

export type StumpTier = {
	name: string,
	level: number, -- strength level that unlocks it
	xp: number,
	model: string,
	scale: number,
	soil: number, -- studs of root below the ground at scale 1 (assets/blender/training.py, STUMP_SOIL)
	height: number, -- studs of trunk above it
	radius: number,
	zone: number, -- half the height of the green band (the gauge runs 0 to 1)
	drift: number, -- how quickly the band moves about
	pull: number, -- seconds in the band to pull it right out
}
Config.STUMPS = {
	{ name = "Young stump", level = 1, xp = 1, model = "W1_Train_StumpA", scale = 1, soil = 2.0, height = 2.4, radius = 1.25, zone = 0.16, drift = 0.8, pull = 13 },
	{ name = "Oak stump", level = 4, xp = 1.5, model = "W1_Train_StumpB", scale = 1, soil = 2.8, height = 3.2, radius = 2.0, zone = 0.14, drift = 1.0, pull = 14 },
	{ name = "Old oak stump", level = 7, xp = 2.2, model = "W1_Train_StumpC", scale = 0.85, soil = 3.6, height = 4.0, radius = 2.9, zone = 0.125, drift = 1.15, pull = 15 },
	{ name = "Ancient stump", level = 12, xp = 4, model = "W1_Train_StumpC", scale = 1.05, soil = 3.6, height = 4.0, radius = 2.9, zone = 0.11, drift = 1.3, pull = 16 },
	{ name = "Giant's stump", level = 18, xp = 8, model = "W1_Train_StumpC", scale = 1.3, soil = 3.6, height = 4.0, radius = 2.9, zone = 0.1, drift = 1.45, pull = 17 },
} :: { StumpTier }

export type RaceTier = {
	name: string,
	level: number, -- speed level that unlocks it
	xp: number,
	variant: string, -- which chicken plays the rooster
	size: number,
	speed: number, -- your running speed, studs per second
	rooster: number, -- the rooster's speed as a share of yours
	gap: number, -- studs between obstacle rows
}
Config.ROOSTERS = {
	{ name = "Clucky", level = 1, xp = 1, variant = "Chicken_White", size = 1.7, speed = 26, rooster = 0.94, gap = 30 },
	{ name = "Speckles", level = 4, xp = 1.5, variant = "Chicken_Speckled", size = 1.8, speed = 29, rooster = 0.96, gap = 30 },
	{ name = "Red Thunder", level = 7, xp = 2.2, variant = "Chicken_Brown", size = 1.9, speed = 32, rooster = 0.975, gap = 30 },
	{ name = "Midnight", level = 12, xp = 4, variant = "Chicken_Black", size = 2.1, speed = 35.5, rooster = 0.99, gap = 30 },
	{ name = "The Champion", level = 18, xp = 8, variant = "Chicken_White", size = 2.6, speed = 39, rooster = 1.005, gap = 30 },
} :: { RaceTier }

function Config.tiers(kind: Kind): { { name: string, level: number, xp: number } }
	return if kind == "strength" then Config.STUMPS :: any else Config.ROOSTERS :: any
end

-- The hardest tier a level has unlocked.
function Config.bestTier(kind: Kind, level: number): number
	local best = 1
	for i, tier in Config.tiers(kind) do
		if level >= tier.level then
			best = i
		end
	end
	return best
end

export type Result = {
	won: boolean,
	score: number, -- 0 to 1
	progress: number, -- how far the round got, 0 to 1
	ticks: number, -- how long it lasted
	detail: { [string]: number },
}

function Config.baseXp(kind: Kind, tierIndex: number, result: Result): number
	local full = Config.PERFECT_XP * Config.tiers(kind)[tierIndex].xp
	if not result.won then
		return math.floor(full * (if kind == "strength" then Config.FAIL_SHARE * result.progress else Config.LOSS_SHARE * result.score) + 0.5)
	end
	return math.floor(full * (Config.WIN_FLOOR + (1 - Config.WIN_FLOOR) * result.score) + 0.5)
end

function Config.stars(result: Result): number
	if not result.won then
		return 0
	end
	return if result.score >= 0.85 then 3 elseif result.score >= 0.55 then 2 else 1
end

return Config
