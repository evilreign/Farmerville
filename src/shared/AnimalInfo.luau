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

local Goods = require(script.Parent.Config.Goods)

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
	-- The item it produces (Config/Goods.luau), or nil for a species that has none
	-- yet: it can't be collected from, and nothing about an item is shown for it.
	product: string?,
}

type Base = {
	space: number,
	maxWater: number,
	maxFood: number,
	waterPerHour: number,
	foodPerHour: number,
	growSeconds: number,
}

-- How fast an animal grows its item without any water, of the usual speed. Thirst
-- does nothing worse than this, and one drink ends it.
AnimalInfo.DRY_GROWTH = 0.5

-- Every species at size 1. Everything except growSeconds is multiplied by the
-- animal's size. What each one gives is in Config/Goods.luau.
AnimalInfo.SPECIES = {
	Horse = {
		space = 20,
		maxWater = 100,
		maxFood = 100,
		waterPerHour = 30,
		foodPerHour = 20,
		growSeconds = 20 * 60,
	},
	Cow = {
		space = 15,
		maxWater = 140,
		maxFood = 120,
		waterPerHour = 40,
		foodPerHour = 25,
		growSeconds = 15 * 60,
	},
	Sheep = {
		space = 8,
		maxWater = 60,
		maxFood = 60,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 10 * 60,
	},
	Goat = {
		space = 8,
		maxWater = 60,
		maxFood = 60,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 10 * 60,
	},
	Pig = {
		space = 10,
		maxWater = 80,
		maxFood = 90,
		waterPerHour = 25,
		foodPerHour = 20,
		growSeconds = 10 * 60,
	},
	Buffalo = {
		space = 24,
		maxWater = 160,
		maxFood = 150,
		waterPerHour = 45,
		foodPerHour = 30,
		growSeconds = 22 * 60,
	},
	Donkey = {
		space = 16,
		maxWater = 90,
		maxFood = 90,
		waterPerHour = 28,
		foodPerHour = 18,
		growSeconds = 14 * 60,
	},
	Llama = {
		space = 14,
		maxWater = 80,
		maxFood = 80,
		waterPerHour = 22,
		foodPerHour = 16,
		growSeconds = 14 * 60,
	},
	Chicken = {
		space = 2,
		maxWater = 20,
		maxFood = 20,
		waterPerHour = 8,
		foodPerHour = 6,
		growSeconds = 4 * 60,
	},
	Duck = {
		space = 2,
		maxWater = 25,
		maxFood = 20,
		waterPerHour = 10,
		foodPerHour = 6,
		growSeconds = 3 * 60,
	},
	Turkey = {
		space = 4,
		maxWater = 30,
		maxFood = 30,
		waterPerHour = 10,
		foodPerHour = 8,
		growSeconds = 7 * 60,
	},
	Ostrich = {
		space = 16,
		maxWater = 80,
		maxFood = 90,
		waterPerHour = 25,
		foodPerHour = 20,
		growSeconds = 20 * 60,
	},
	Emu = {
		space = 12,
		maxWater = 70,
		maxFood = 70,
		waterPerHour = 22,
		foodPerHour = 16,
		growSeconds = 18 * 60,
	},
	Rabbit = {
		space = 2,
		maxWater = 15,
		maxFood = 15,
		waterPerHour = 6,
		foodPerHour = 5,
		growSeconds = 4 * 60,
	},
	Frog = {
		space = 1,
		maxWater = 20,
		maxFood = 10,
		waterPerHour = 10,
		foodPerHour = 3,
		growSeconds = 3 * 60,
	},
	TreeFrog = {
		space = 2,
		maxWater = 25,
		maxFood = 12,
		waterPerHour = 12,
		foodPerHour = 4,
		growSeconds = 20 * 60,
	},
	Toucan = {
		space = 3,
		maxWater = 30,
		maxFood = 30,
		waterPerHour = 12,
		foodPerHour = 8,
		growSeconds = 22 * 60,
	},
	Koala = {
		space = 8,
		maxWater = 50,
		maxFood = 70,
		waterPerHour = 12,
		foodPerHour = 18,
		growSeconds = 25 * 60,
	},
	Sloth = {
		space = 10,
		maxWater = 60,
		maxFood = 70,
		waterPerHour = 12,
		foodPerHour = 14,
		growSeconds = 30 * 60,
	},
	Lemur = {
		space = 7,
		maxWater = 50,
		maxFood = 55,
		waterPerHour = 18,
		foodPerHour = 14,
		growSeconds = 25 * 60,
	},
	Flamingo = {
		space = 8,
		maxWater = 50,
		maxFood = 45,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 22 * 60,
	},
	Macaque = {
		space = 10,
		maxWater = 60,
		maxFood = 70,
		waterPerHour = 18,
		foodPerHour = 18,
		growSeconds = 25 * 60,
	},
	GiantTortoise = {
		space = 18,
		maxWater = 80,
		maxFood = 100,
		waterPerHour = 14,
		foodPerHour = 14,
		growSeconds = 35 * 60,
	},
	Crocodile = {
		space = 28,
		maxWater = 150,
		maxFood = 130,
		waterPerHour = 40,
		foodPerHour = 24,
		growSeconds = 30 * 60,
	},
	Hippo = {
		space = 30,
		maxWater = 200,
		maxFood = 180,
		waterPerHour = 55,
		foodPerHour = 36,
		growSeconds = 30 * 60,
	},
	-- Jungle, Zone 6
	KomodoDragon = {
		space = 18,
		maxWater = 90,
		maxFood = 120,
		waterPerHour = 26,
		foodPerHour = 24,
		growSeconds = 30 * 60,
	},
	Anaconda = {
		space = 18,
		maxWater = 100,
		maxFood = 120,
		waterPerHour = 28,
		foodPerHour = 24,
		growSeconds = 30 * 60,
	},
	Gorilla = {
		space = 24,
		maxWater = 130,
		maxFood = 160,
		waterPerHour = 38,
		foodPerHour = 32,
		growSeconds = 32 * 60,
	},
	Jaguar = {
		space = 20,
		maxWater = 110,
		maxFood = 130,
		waterPerHour = 32,
		foodPerHour = 28,
		growSeconds = 32 * 60,
	},
	Tiger = {
		space = 26,
		maxWater = 140,
		maxFood = 160,
		waterPerHour = 40,
		foodPerHour = 32,
		growSeconds = 38 * 60,
	},
	-- Savannah, Zone 7
	Iguana = {
		space = 5,
		maxWater = 50,
		maxFood = 45,
		waterPerHour = 14,
		foodPerHour = 12,
		growSeconds = 25 * 60,
	},
	Armadillo = {
		space = 6,
		maxWater = 55,
		maxFood = 60,
		waterPerHour = 16,
		foodPerHour = 14,
		growSeconds = 28 * 60,
	},
	Vulture = {
		space = 8,
		maxWater = 55,
		maxFood = 70,
		waterPerHour = 18,
		foodPerHour = 16,
		growSeconds = 30 * 60,
	},
	Warthog = {
		space = 14,
		maxWater = 110,
		maxFood = 110,
		waterPerHour = 32,
		foodPerHour = 24,
		growSeconds = 30 * 60,
	},
	Baboon = {
		space = 12,
		maxWater = 90,
		maxFood = 100,
		waterPerHour = 28,
		foodPerHour = 22,
		growSeconds = 32 * 60,
	},
	-- Savannah, Zone 8
	Meerkat = {
		space = 5,
		maxWater = 55,
		maxFood = 55,
		waterPerHour = 18,
		foodPerHour = 16,
		growSeconds = 28 * 60,
	},
	Zebra = {
		space = 20,
		maxWater = 130,
		maxFood = 130,
		waterPerHour = 36,
		foodPerHour = 26,
		growSeconds = 33 * 60,
	},
	Gazelle = {
		space = 12,
		maxWater = 90,
		maxFood = 85,
		waterPerHour = 26,
		foodPerHour = 20,
		growSeconds = 30 * 60,
	},
	Hyena = {
		space = 18,
		maxWater = 110,
		maxFood = 130,
		waterPerHour = 32,
		foodPerHour = 28,
		growSeconds = 35 * 60,
	},
	KingCobra = {
		space = 16,
		maxWater = 95,
		maxFood = 120,
		waterPerHour = 28,
		foodPerHour = 24,
		growSeconds = 38 * 60,
	},
	-- Savannah, Zone 9
	Giraffe = {
		space = 30,
		maxWater = 150,
		maxFood = 190,
		waterPerHour = 42,
		foodPerHour = 38,
		growSeconds = 38 * 60,
	},
	Cheetah = {
		space = 20,
		maxWater = 100,
		maxFood = 130,
		waterPerHour = 30,
		foodPerHour = 28,
		growSeconds = 38 * 60,
	},
	Rhino = {
		space = 32,
		maxWater = 170,
		maxFood = 200,
		waterPerHour = 48,
		foodPerHour = 40,
		growSeconds = 42 * 60,
	},
	Lion = {
		space = 28,
		maxWater = 150,
		maxFood = 170,
		waterPerHour = 42,
		foodPerHour = 34,
		growSeconds = 40 * 60,
	},
	Elephant = {
		space = 36,
		maxWater = 220,
		maxFood = 260,
		waterPerHour = 60,
		foodPerHour = 50,
		growSeconds = 45 * 60,
	},
} :: { [string]: Base }

-- Variants whose name isn't "<colour> <species>".
AnimalInfo.LABELS = {
	Cow_Bull = "Bull",
	Pig_Hog = "Hog",
	Duck_Mallard = "Mallard Duck",
	Frog_Tree = "Leaf Frog", -- a green farm frog; the jungle's tree frogs are a species of their own
	TreeFrog_RedEye = "Red-Eyed Tree Frog",
	TreeFrog_Blue = "Blue Tree Frog",
	TreeFrog_Golden = "Golden Tree Frog",
	TreeFrog_Strawberry = "Strawberry Tree Frog",
	GiantTortoise_Star = "Star Tortoise",
	Lemur_Ringtail = "Ring-Tailed Lemur",
	Gazelle_Thomson = "Thomson's Gazelle",
	Lion_Lioness = "Lioness",
} :: { [string]: string }

-- Species whose name isn't their id.
AnimalInfo.SPECIES_NAMES = {
	TreeFrog = "Tree Frog",
	GiantTortoise = "Giant Tortoise",
	KomodoDragon = "Komodo Dragon",
	KingCobra = "King Cobra",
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
	{ size = 6, chance = 1 / 2000 },
	{ size = 10, chance = 1 / 8000 },
	{ size = 12, chance = 1 / 80000 }, -- much rarer from 10x on
} :: { SizeOdds }

-- Animals over these sizes belong to a class with its own wording, for every
-- species. Nothing extra is saved: the size is, and the class follows from it.
-- Use `id` for rules that depend on the class, such as sized goods.
export type SizeClass = {
	id: string,
	name: string,
	above: number, -- the size must be more than this
}

-- Largest first.
AnimalInfo.SIZE_CLASSES = {
	{ id = "Gigantic", name = "Gigantic", above = 6 },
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

-- "TreeFrog" -> "Tree Frog": a species as players read it.
function AnimalInfo.speciesName(species: string): string
	return AnimalInfo.SPECIES_NAMES[species] or species
end

-- "Horse_Bay" -> "Bay Horse", the name an animal has until the player renames
-- it. With a size, the class comes first: "Big Bay Horse".
function AnimalInfo.label(variant: string, size: number?): string
	local species, colour = string.match(variant, "^([^_]+)_(.+)$")
	local name = AnimalInfo.LABELS[variant] or if species and colour then colour .. " " .. AnimalInfo.speciesName(species) else AnimalInfo.speciesName(variant)
	return AnimalInfo.withClass(name, size or 1)
end

local function round1(n: number): number
	return math.floor(n * 10 + 0.5) / 10
end

function AnimalInfo.derive(variant: string, size: number): Needs
	local species = AnimalInfo.speciesOf(variant)
	local good = Goods.forSpecies(species)
	local base = AnimalInfo.SPECIES[species] or AnimalInfo.SPECIES.Horse
	return {
		-- Whole numbers, rounded down. The tiny extra keeps 20 x 1.15 at 23: in
		-- floating point it can come out just below.
		space = math.max(1, math.floor(base.space * size + 1e-6)),
		maxWater = math.floor(base.maxWater * size + 0.5),
		maxFood = math.floor(base.maxFood * size + 0.5),
		waterPerHour = round1(base.waterPerHour * size),
		foodPerHour = round1(base.foodPerHour * size),
		growSeconds = base.growSeconds,
		product = if good then good.name else nil,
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

-- A random size within one class, every size in it equally likely: "Big",
-- "Huge", "Gigantic" (up to a quarter bigger again, as it has no top), or "Normal"
-- for an ordinary animal. Nil for any other name. For the admin panel.
function AnimalInfo.rollSizeIn(classId: string, rng: { NextNumber: (any) -> number }): number?
	local top: number? = nil
	for _, class in AnimalInfo.SIZE_CLASSES do
		if class.id == classId then
			local span = (top or class.above * 1.25) - class.above
			return class.above + math.max(0.01, math.floor(rng:NextNumber() * span * 100) / 100)
		end
		top = class.above
	end
	if classId == "Normal" then
		return 1 + math.floor(rng:NextNumber() * ((top or 2) - 1) * 100) / 100
	end
	return nil
end

-- 1.67 -> "1.67x", 2 -> "2x"
function AnimalInfo.sizeText(size: number): string
	local s = string.format("%.2f", size)
	s = string.gsub(string.gsub(s, "0+$", ""), "%.$", "")
	return s .. "x"
end

return AnimalInfo
