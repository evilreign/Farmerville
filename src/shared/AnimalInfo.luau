--!strict
-- What an owned animal needs and gives, worked out from its species and size,
-- and the roll that decides how big a new animal is. Pure numbers with no
-- Roblox services, used by the server and the client.
--
--   AnimalInfo.derive("Horse_Bay", 1.67)  -> { space, maxWater, maxFood, ... }
--   AnimalInfo.rollSize(rng)              -> 1, 1.24, 2.32, ...
--   AnimalInfo.label("Horse_Bay")         -> "Bay Horse"
--   AnimalInfo.label("Horse_Bay", 2.3)    -> "Big Bay Horse"
--   AnimalInfo.sizeClass(2.3)             -> { id = "Big", name = "Big", ... } or nil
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
	Sheep = {
		space = 8,
		maxWater = 60,
		maxFood = 60,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 25 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Goat = {
		space = 8,
		maxWater = 60,
		maxFood = 60,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 25 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Pig = {
		space = 10,
		maxWater = 80,
		maxFood = 90,
		waterPerHour = 25,
		foodPerHour = 20,
		growSeconds = 25 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Buffalo = {
		space = 24,
		maxWater = 160,
		maxFood = 150,
		waterPerHour = 45,
		foodPerHour = 30,
		growSeconds = 45 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Donkey = {
		space = 16,
		maxWater = 90,
		maxFood = 90,
		waterPerHour = 28,
		foodPerHour = 18,
		growSeconds = 40 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Llama = {
		space = 14,
		maxWater = 80,
		maxFood = 80,
		waterPerHour = 22,
		foodPerHour = 16,
		growSeconds = 40 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Chicken = {
		space = 2,
		maxWater = 20,
		maxFood = 20,
		waterPerHour = 8,
		foodPerHour = 6,
		growSeconds = 10 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Duck = {
		space = 2,
		maxWater = 25,
		maxFood = 20,
		waterPerHour = 10,
		foodPerHour = 6,
		growSeconds = 12 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Turkey = {
		space = 4,
		maxWater = 30,
		maxFood = 30,
		waterPerHour = 10,
		foodPerHour = 8,
		growSeconds = 20 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Ostrich = {
		space = 16,
		maxWater = 80,
		maxFood = 90,
		waterPerHour = 25,
		foodPerHour = 20,
		growSeconds = 45 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Emu = {
		space = 12,
		maxWater = 70,
		maxFood = 70,
		waterPerHour = 22,
		foodPerHour = 16,
		growSeconds = 40 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Rabbit = {
		space = 2,
		maxWater = 15,
		maxFood = 15,
		waterPerHour = 6,
		foodPerHour = 5,
		growSeconds = 10 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
	Frog = {
		space = 1,
		maxWater = 20,
		maxFood = 10,
		waterPerHour = 10,
		foodPerHour = 3,
		growSeconds = 15 * 60,
		product = AnimalInfo.PRODUCT_WIP,
	},
} :: { [string]: Needs }

-- Variants whose name isn't "<colour> <species>".
AnimalInfo.LABELS = {
	Cow_Bull = "Bull",
	Pig_Hog = "Hog",
	Duck_Mallard = "Mallard Duck",
	Frog_Tree = "Tree Frog",
} :: { [string]: string }

-- Food and water of an animal that has just been caught.
AnimalInfo.START_WATER = 10
AnimalInfo.START_FOOD = 10

AnimalInfo.MAX_NAME_LENGTH = 24

export type SizeOdds = { size: number, chance: number }

-- Size odds: the share of all animals that are at least each size. In between,
-- and past the last entry, sizes get exponentially rarer, so there is no
-- maximum. The first entry is the share that are bigger than 1x; the rest are
-- exactly 1x, the smallest size.
AnimalInfo.SIZE_ODDS = {
	{ size = 1, chance = 0.67 },
	{ size = 2, chance = 0.05 },
	{ size = 5, chance = 1 / 200 },
	{ size = 10, chance = 1 / 2000 },
} :: { SizeOdds }

-- Animals over these sizes belong to a class with its own wording, for every
-- species. Nothing extra is saved: the size is, and the class follows from it.
-- Use `id` for rules that depend on the class (special items later).
export type SizeClass = {
	id: string,
	name: string,
	above: number, -- the size must be more than this
}

-- Largest first.
AnimalInfo.SIZE_CLASSES = {
	{ id = "Gigantic", name = "Gigantic", above = 10 },
	{ id = "Huge", name = "Huge", above = 5 },
	{ id = "Big", name = "Big", above = 2 },
} :: { SizeClass }

-- The class of an animal this size, or nil for an ordinary one.
function AnimalInfo.sizeClass(size: number): SizeClass?
	for _, class in AnimalInfo.SIZE_CLASSES do
		if size > class.above then
			return class
		end
	end
	return nil
end

-- "Wild Horse" -> "Big Wild Horse" when the size has a class.
function AnimalInfo.withClass(name: string, size: number): string
	local class = AnimalInfo.sizeClass(size)
	return if class then class.name .. " " .. name else name
end

-- "Horse_Bay" -> "Horse"
function AnimalInfo.speciesOf(variant: string): string
	return string.match(variant, "^([^_]+)") or variant
end

-- "Horse_Bay" -> "Bay Horse", the name an animal has until the player renames
-- it. With a size, the class comes first: "Big Bay Horse".
function AnimalInfo.label(variant: string, size: number?): string
	local species, colour = string.match(variant, "^([^_]+)_(.+)$")
	local name = AnimalInfo.LABELS[variant] or if species and colour then colour .. " " .. species else variant
	return AnimalInfo.withClass(name, size or 1)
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
	local index = 2
	while index < #AnimalInfo.SIZE_ODDS and size > AnimalInfo.SIZE_ODDS[index].size do
		index += 1
	end
	local a, b = AnimalInfo.SIZE_ODDS[index - 1], AnimalInfo.SIZE_ODDS[index]
	return a.chance * (b.chance / a.chance) ^ ((size - a.size) / (b.size - a.size))
end

-- Rolls a size, in steps of 0.01. `rng` is a Random.
function AnimalInfo.rollSize(rng: { NextNumber: (any) -> number }): number
	local roll = 1 - rng:NextNumber() -- (0, 1], so the log is always finite
	if roll > AnimalInfo.SIZE_ODDS[1].chance then
		return 1
	end
	-- The size that this share of animals reach: chanceOfAtLeast backwards.
	local index = 2
	while index < #AnimalInfo.SIZE_ODDS and roll < AnimalInfo.SIZE_ODDS[index].chance do
		index += 1
	end
	local a, b = AnimalInfo.SIZE_ODDS[index - 1], AnimalInfo.SIZE_ODDS[index]
	local size = a.size + (b.size - a.size) * math.log(roll / a.chance) / math.log(b.chance / a.chance)
	return math.max(1.01, math.floor(size * 100) / 100)
end

-- 1.67 -> "1.67x", 2 -> "2x"
function AnimalInfo.sizeText(size: number): string
	local s = string.format("%.2f", size)
	s = string.gsub(string.gsub(s, "0+$", ""), "%.$", "")
	return s .. "x"
end

return AnimalInfo
