--!strict
-- What an owned animal needs and gives, worked out from its species and size,
-- and the roll that decides how big a new animal is. Pure numbers with no
-- Roblox services, used by the server and the client.
--
--   AnimalInfo.derive("Horse_Bay", 1.67)  -> { space, maxWater, maxFood, ... }
--   AnimalInfo.rollSize(rng)              -> 1, 1.24, 2.32, ...
--   AnimalInfo.label("Horse_Bay")         -> "Bay Horse"
--
-- A captured animal is saved as an AnimalRecord (PlayerData, data.animals).
-- Only what can't be worked out is saved; the rest comes from derive(), so
-- changing a number here changes it for every animal already caught.

local AnimalInfo = {}

export type AnimalRecord = {
	uid: string,
	variant: string, -- "Horse_Bay"
	size: number, -- 1 = the smallest and most common
	name: string, -- chosen by the player
	water: number, -- current amount, 0..maxWater
	food: number, -- current amount, 0..maxFood
	grow: number, -- seconds of growth so far
	placed: { x: number, z: number, yaw: number, loose: boolean? }?, -- plot-local; nil = in the bag; loose = ran off
}

export type Needs = {
	-- Fenced space one animal takes up, in the same space the fence pop-up
	-- shows (Progression.SQ_STUDS_PER_UNIT square studs each).
	space: number,
	maxWater: number,
	maxFood: number,
	waterPerHour: number,
	foodPerHour: number,
	-- Seconds until it can be harvested. The same at every size.
	growSeconds: number,
	-- The item it produces.
	product: string,
}

-- Shown until animals produce something.
AnimalInfo.PRODUCT_WIP = "W.I.P."

-- Every species at size 1. Everything except growSeconds and product is
-- multiplied by the animal's size.
AnimalInfo.SPECIES = {
	Horse = {
		space = 20,
		maxWater = 100,
		maxFood = 100,
		waterPerHour = 30,
		foodPerHour = 20,
		growSeconds = 45 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Cow = {
		space = 15,
		maxWater = 140,
		maxFood = 120,
		waterPerHour = 40,
		foodPerHour = 25,
		growSeconds = 30 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
} :: { [string]: Needs }

-- Food and water of an animal that has just been caught.
AnimalInfo.START_WATER = 10
AnimalInfo.START_FOOD = 10

AnimalInfo.MAX_NAME_LENGTH = 24

-- Size odds: BASE_CHANCE of all animals are exactly 1x, the smallest size.
-- The rest are bigger, and the chance of reaching a size shrinks by the same
-- factor for every extra 1x, chosen so that DOUBLE_CHANCE reach 2x or more.
-- There is no maximum.
AnimalInfo.BASE_CHANCE = 0.33
AnimalInfo.DOUBLE_CHANCE = 0.05

-- "Horse_Bay" -> "Horse"
function AnimalInfo.speciesOf(variant: string): string
	return string.match(variant, "^([^_]+)") or variant
end

-- "Horse_Bay" -> "Bay Horse". The name an animal has until the player renames it.
function AnimalInfo.label(variant: string): string
	local species, colour = string.match(variant, "^([^_]+)_(.+)$")
	return if species and colour then colour .. " " .. species else variant
end

local function round1(n: number): number
	return math.floor(n * 10 + 0.5) / 10
end

function AnimalInfo.derive(variant: string, size: number): Needs
	local base = AnimalInfo.SPECIES[AnimalInfo.speciesOf(variant)] or AnimalInfo.SPECIES.Horse
	return {
		space = round1(base.space * size),
		maxWater = math.floor(base.maxWater * size + 0.5),
		maxFood = math.floor(base.maxFood * size + 0.5),
		waterPerHour = round1(base.waterPerHour * size),
		foodPerHour = round1(base.foodPerHour * size),
		growSeconds = base.growSeconds,
		product = base.product,
	}
end

-- The chance (0..1) that a new animal is at least this big.
function AnimalInfo.chanceOfAtLeast(size: number): number
	if size <= 1 then
		return 1
	end
	local bigger = 1 - AnimalInfo.BASE_CHANCE
	return bigger * (AnimalInfo.DOUBLE_CHANCE / bigger) ^ (size - 1)
end

-- Rolls a size, in steps of 0.01. `rng` is a Random.
function AnimalInfo.rollSize(rng: { NextNumber: (any) -> number }): number
	if rng:NextNumber() < AnimalInfo.BASE_CHANCE then
		return 1
	end
	local perStep = math.log(AnimalInfo.DOUBLE_CHANCE / (1 - AnimalInfo.BASE_CHANCE))
	local u = 1 - rng:NextNumber() -- (0, 1], so the log is always finite
	local size = 1 + math.log(u) / perStep
	return math.max(1.01, math.floor(size * 100) / 100)
end

-- 1.67 -> "1.67x", 2 -> "2x"
function AnimalInfo.sizeText(size: number): string
	local s = string.format("%.2f", size)
	s = string.gsub(string.gsub(s, "0+$", ""), "%.$", "")
	return s .. "x"
end

return AnimalInfo
