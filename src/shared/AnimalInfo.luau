--!strict
-- What an owned animal needs and gives, worked out from its species and size,
-- and the roll that decides how big a new animal is. Pure numbers with no
-- Roblox services, used by the server and the client.
--
--   AnimalInfo.derive("Horse_Bay", 1.67)  -> { space, maxWater, maxFood, ... }
--   AnimalInfo.rollSize(rng)              -> 1, 1.24, 2.32, ...
--   AnimalInfo.label("Horse_Bay")         -> "Bay Horse"
--   AnimalInfo.label("Horse_Bay", 2.3)    -> "Big Bay Horse"
--   AnimalInfo.label("Horse_Bay", 2.3, "Gold") -> "Big Gold Horse"
--   AnimalInfo.sizeClass(2.3)             -> { id = "Big", name = "Big", ... } or nil
--
-- A captured animal is saved as an AnimalRecord (PlayerData, data.animals).
-- Only what can't be worked out is saved; the rest comes from derive(), so
-- changing a number here changes it for every animal already caught.

local Finishes = require(script.Parent.Config.Finishes)
local Goods = require(script.Parent.Config.Goods)

local AnimalInfo = {}

export type AnimalRecord = {
	uid: string,
	variant: string, -- "Horse_Bay"
	size: number, -- 1 = the smallest and most common
	finish: string?, -- "Gold" or "Diamond" (Config/Finishes.luau); nil = ordinary
	name: string, -- chosen by the player
	water: number, -- current amount, 0..maxWater
	food: number, -- current amount, 0..maxFood
	grow: number, -- seconds of growth so far
	homeward: boolean?, -- on its way to the barn from a world in another place (LeadService.welcome)
	placed: { x: number, z: number, yaw: number, loose: boolean?, up: boolean? }?, -- plot-local; nil = in the bag; loose = ran off (see PlayerData)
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

-- How fast an animal grows its item without any water or without any food, of the
-- usual speed. Hunger and thirst do nothing worse than this, not even together,
-- and one drink or bite ends it.
AnimalInfo.STARVED_GROWTH = 0.5

function AnimalInfo.growthPace(water: number, food: number): number
	return if water > 0 and food > 0 then 1 else AnimalInfo.STARVED_GROWTH
end

-- How fast an animal goes through food while its item waits to be harvested, of the usual
-- speed. Water goes on as usual.
AnimalInfo.READY_APPETITE = 0.5

-- How many seconds of eating at the usual speed `seconds` come to. `growth` is how much its
-- item grows in a second: it slows down from the moment that is ready.
function AnimalInfo.eatingSeconds(info: Needs, grow: number, growth: number, seconds: number): number
	if not info.product then
		return seconds -- never has anything to harvest
	end
	local before = math.clamp((info.growSeconds - grow) / growth, 0, seconds)
	return before + (seconds - before) * AnimalInfo.READY_APPETITE
end

-- How fast a farm goes on while its owner is out of the game, of the usual speed
-- (server/Services/OfflineFarm.luau): items growing, and animals getting hungry and
-- thirsty and emptying their troughs.
AnimalInfo.OFFLINE_GROWTH = 0.25
AnimalInfo.OFFLINE_APPETITE = 0.25

-- At this share of full or less it goes to eat or drink.
AnimalInfo.NEEDY_AT = 0.75

function AnimalInfo.isNeedy(amount: number, max: number): boolean
	return amount <= max * AnimalInfo.NEEDY_AT
end

-- At this share of full or less its owner is told: a bubble over it
-- (client/NeedBubbles.luau), and the count on joining (OfflineFarm.report).
AnimalInfo.LOW_AT = 0.2

function AnimalInfo.isLow(amount: number, max: number): boolean
	return amount <= max * AnimalInfo.LOW_AT
end

-- Every species at size 1. Everything except growSeconds is multiplied by the
-- animal's size. What each one gives is in Config/Goods.luau.
AnimalInfo.SPECIES = {
	Horse = {
		space = 20,
		maxWater = 100,
		maxFood = 100,
		waterPerHour = 30,
		foodPerHour = 20,
		growSeconds = 360,
	},
	Cow = {
		space = 15,
		maxWater = 140,
		maxFood = 120,
		waterPerHour = 40,
		foodPerHour = 25,
		growSeconds = 300,
	},
	Sheep = {
		space = 8,
		maxWater = 60,
		maxFood = 60,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 180,
	},
	Goat = {
		space = 8,
		maxWater = 60,
		maxFood = 60,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 180,
	},
	Pig = {
		space = 10,
		maxWater = 80,
		maxFood = 90,
		waterPerHour = 25,
		foodPerHour = 20,
		growSeconds = 180,
	},
	Buffalo = {
		space = 24,
		maxWater = 160,
		maxFood = 150,
		waterPerHour = 45,
		foodPerHour = 30,
		growSeconds = 420,
	},
	Donkey = {
		space = 16,
		maxWater = 90,
		maxFood = 90,
		waterPerHour = 28,
		foodPerHour = 18,
		growSeconds = 240,
	},
	Llama = {
		space = 14,
		maxWater = 80,
		maxFood = 80,
		waterPerHour = 22,
		foodPerHour = 16,
		growSeconds = 240,
	},
	Chicken = {
		space = 2,
		maxWater = 20,
		maxFood = 20,
		waterPerHour = 8,
		foodPerHour = 6,
		growSeconds = 75,
	},
	Duck = {
		space = 2,
		maxWater = 25,
		maxFood = 20,
		waterPerHour = 10,
		foodPerHour = 6,
		growSeconds = 60,
	},
	Turkey = {
		space = 4,
		maxWater = 30,
		maxFood = 30,
		waterPerHour = 10,
		foodPerHour = 8,
		growSeconds = 120,
	},
	Ostrich = {
		space = 16,
		maxWater = 80,
		maxFood = 90,
		waterPerHour = 25,
		foodPerHour = 20,
		growSeconds = 360,
	},
	Emu = {
		space = 12,
		maxWater = 70,
		maxFood = 70,
		waterPerHour = 22,
		foodPerHour = 16,
		growSeconds = 330,
	},
	Rabbit = {
		space = 2,
		maxWater = 15,
		maxFood = 15,
		waterPerHour = 6,
		foodPerHour = 5,
		growSeconds = 75,
	},
	Frog = {
		space = 1,
		maxWater = 20,
		maxFood = 10,
		waterPerHour = 10,
		foodPerHour = 3,
		growSeconds = 60,
	},
	TreeFrog = {
		space = 2,
		maxWater = 25,
		maxFood = 12,
		waterPerHour = 12,
		foodPerHour = 4,
		growSeconds = 390,
	},
	Toucan = {
		space = 3,
		maxWater = 30,
		maxFood = 30,
		waterPerHour = 12,
		foodPerHour = 8,
		growSeconds = 450,
	},
	Koala = {
		space = 8,
		maxWater = 50,
		maxFood = 70,
		waterPerHour = 12,
		foodPerHour = 18,
		growSeconds = 480,
	},
	Sloth = {
		space = 10,
		maxWater = 60,
		maxFood = 70,
		waterPerHour = 12,
		foodPerHour = 14,
		growSeconds = 600,
	},
	Lemur = {
		space = 7,
		maxWater = 50,
		maxFood = 55,
		waterPerHour = 18,
		foodPerHour = 14,
		growSeconds = 480,
	},
	Flamingo = {
		space = 8,
		maxWater = 50,
		maxFood = 45,
		waterPerHour = 18,
		foodPerHour = 12,
		growSeconds = 450,
	},
	Macaque = {
		space = 10,
		maxWater = 60,
		maxFood = 70,
		waterPerHour = 18,
		foodPerHour = 18,
		growSeconds = 480,
	},
	GiantTortoise = {
		space = 18,
		maxWater = 80,
		maxFood = 100,
		waterPerHour = 14,
		foodPerHour = 14,
		growSeconds = 690,
	},
	Crocodile = {
		space = 28,
		maxWater = 150,
		maxFood = 130,
		waterPerHour = 40,
		foodPerHour = 24,
		growSeconds = 600,
	},
	Hippo = {
		space = 30,
		maxWater = 200,
		maxFood = 180,
		waterPerHour = 55,
		foodPerHour = 36,
		growSeconds = 600,
	},
	-- Jungle, Zone 6
	KomodoDragon = {
		space = 18,
		maxWater = 90,
		maxFood = 120,
		waterPerHour = 26,
		foodPerHour = 24,
		growSeconds = 600,
	},
	Anaconda = {
		space = 18,
		maxWater = 100,
		maxFood = 120,
		waterPerHour = 28,
		foodPerHour = 24,
		growSeconds = 600,
	},
	Gorilla = {
		space = 24,
		maxWater = 130,
		maxFood = 160,
		waterPerHour = 38,
		foodPerHour = 32,
		growSeconds = 630,
	},
	Jaguar = {
		space = 20,
		maxWater = 110,
		maxFood = 130,
		waterPerHour = 32,
		foodPerHour = 28,
		growSeconds = 630,
	},
	Tiger = {
		space = 26,
		maxWater = 140,
		maxFood = 160,
		waterPerHour = 40,
		foodPerHour = 32,
		growSeconds = 750,
	},
	-- Savannah, Zone 7
	Iguana = {
		space = 5,
		maxWater = 50,
		maxFood = 45,
		waterPerHour = 14,
		foodPerHour = 12,
		growSeconds = 480,
	},
	Armadillo = {
		space = 6,
		maxWater = 55,
		maxFood = 60,
		waterPerHour = 16,
		foodPerHour = 14,
		growSeconds = 540,
	},
	Vulture = {
		space = 8,
		maxWater = 55,
		maxFood = 70,
		waterPerHour = 18,
		foodPerHour = 16,
		growSeconds = 600,
	},
	Warthog = {
		space = 14,
		maxWater = 110,
		maxFood = 110,
		waterPerHour = 32,
		foodPerHour = 24,
		growSeconds = 600,
	},
	Baboon = {
		space = 12,
		maxWater = 90,
		maxFood = 100,
		waterPerHour = 28,
		foodPerHour = 22,
		growSeconds = 630,
	},
	-- Savannah, Zone 8
	Meerkat = {
		space = 5,
		maxWater = 55,
		maxFood = 55,
		waterPerHour = 18,
		foodPerHour = 16,
		growSeconds = 540,
	},
	Zebra = {
		space = 20,
		maxWater = 130,
		maxFood = 130,
		waterPerHour = 36,
		foodPerHour = 26,
		growSeconds = 660,
	},
	Gazelle = {
		space = 12,
		maxWater = 90,
		maxFood = 85,
		waterPerHour = 26,
		foodPerHour = 20,
		growSeconds = 600,
	},
	Hyena = {
		space = 18,
		maxWater = 110,
		maxFood = 130,
		waterPerHour = 32,
		foodPerHour = 28,
		growSeconds = 690,
	},
	KingCobra = {
		space = 16,
		maxWater = 95,
		maxFood = 120,
		waterPerHour = 28,
		foodPerHour = 24,
		growSeconds = 750,
	},
	-- Savannah, Zone 9
	Giraffe = {
		space = 39,
		maxWater = 150,
		maxFood = 190,
		waterPerHour = 42,
		foodPerHour = 38,
		growSeconds = 750,
	},
	Cheetah = {
		space = 20,
		maxWater = 100,
		maxFood = 130,
		waterPerHour = 30,
		foodPerHour = 28,
		growSeconds = 750,
	},
	Rhino = {
		space = 42,
		maxWater = 170,
		maxFood = 200,
		waterPerHour = 48,
		foodPerHour = 40,
		growSeconds = 840,
	},
	Lion = {
		space = 28,
		maxWater = 150,
		maxFood = 170,
		waterPerHour = 42,
		foodPerHour = 34,
		growSeconds = 780,
	},
	Elephant = {
		space = 47,
		maxWater = 220,
		maxFood = 260,
		waterPerHour = 60,
		foodPerHour = 50,
		growSeconds = 900,
	},
	-- World 2: Mine Entrance, then Gem Tunnels and The Breakthrough
	Skunk = {
		space = 9,
		maxWater = 50,
		maxFood = 55,
		waterPerHour = 15,
		foodPerHour = 12,
		growSeconds = 720,
	},
	RedFox = {
		space = 14,
		maxWater = 80,
		maxFood = 85,
		waterPerHour = 24,
		foodPerHour = 19,
		growSeconds = 730,
	},
	BighornSheep = {
		space = 24,
		maxWater = 130,
		maxFood = 140,
		waterPerHour = 36,
		foodPerHour = 28,
		growSeconds = 750,
	},
	Wolverine = {
		space = 18,
		maxWater = 110,
		maxFood = 130,
		waterPerHour = 32,
		foodPerHour = 28,
		growSeconds = 770,
	},
	Cougar = {
		space = 26,
		maxWater = 130,
		maxFood = 155,
		waterPerHour = 37,
		foodPerHour = 32,
		growSeconds = 775,
	},
	Dodo = {
		space = 10,
		maxWater = 50,
		maxFood = 60,
		waterPerHour = 16,
		foodPerHour = 12,
		growSeconds = 780,
	},
	Procoptodon = {
		space = 26,
		maxWater = 140,
		maxFood = 150,
		waterPerHour = 40,
		foodPerHour = 30,
		growSeconds = 810,
	},
	IrishElk = {
		space = 36,
		maxWater = 165,
		maxFood = 185,
		waterPerHour = 45,
		foodPerHour = 37,
		growSeconds = 840,
	},
	Andrewsarchus = {
		space = 38,
		maxWater = 180,
		maxFood = 200,
		waterPerHour = 50,
		foodPerHour = 40,
		growSeconds = 870,
	},
	Megatherium = {
		space = 46,
		maxWater = 215,
		maxFood = 245,
		waterPerHour = 58,
		foodPerHour = 47,
		growSeconds = 900,
	},
	Compsognathus = {
		space = 12,
		maxWater = 60,
		maxFood = 70,
		waterPerHour = 18,
		foodPerHour = 14,
		growSeconds = 840,
	},
	Protoceratops = {
		space = 24,
		maxWater = 130,
		maxFood = 140,
		waterPerHour = 36,
		foodPerHour = 28,
		growSeconds = 870,
	},
	Gallimimus = {
		space = 38,
		maxWater = 170,
		maxFood = 190,
		waterPerHour = 46,
		foodPerHour = 38,
		growSeconds = 900,
	},
	Plateosaurus = {
		space = 44,
		maxWater = 210,
		maxFood = 240,
		waterPerHour = 56,
		foodPerHour = 46,
		growSeconds = 930,
	},
	Kentrosaurus = {
		space = 46,
		maxWater = 220,
		maxFood = 250,
		waterPerHour = 58,
		foodPerHour = 48,
		growSeconds = 960,
	},
	-- World 2, zone 4 (Glowcap Forest)
	Microraptor = {
		space = 14,
		maxWater = 70,
		maxFood = 80,
		waterPerHour = 20,
		foodPerHour = 16,
		growSeconds = 975,
	},
	Psittacosaurus = {
		space = 20,
		maxWater = 110,
		maxFood = 120,
		waterPerHour = 31,
		foodPerHour = 25,
		growSeconds = 990,
	},
	GlowcapStag = {
		space = 30,
		maxWater = 150,
		maxFood = 165,
		waterPerHour = 41,
		foodPerHour = 33,
		growSeconds = 1005,
	},
	Iguanodon = {
		space = 48,
		maxWater = 230,
		maxFood = 260,
		waterPerHour = 60,
		foodPerHour = 50,
		growSeconds = 1020,
	},
	Arthropleura = {
		space = 32,
		maxWater = 150,
		maxFood = 170,
		waterPerHour = 41,
		foodPerHour = 34,
		growSeconds = 1035,
	},
	-- World 2, zone 5 (Crystal Caverns)
	Carbuncle = {
		space = 12,
		maxWater = 65,
		maxFood = 70,
		waterPerHour = 20,
		foodPerHour = 15,
		growSeconds = 1050,
	},
	Caihong = {
		space = 14,
		maxWater = 70,
		maxFood = 80,
		waterPerHour = 21,
		foodPerHour = 16,
		growSeconds = 1065,
	},
	Pulmonoscorpius = {
		space = 26,
		maxWater = 140,
		maxFood = 155,
		waterPerHour = 40,
		foodPerHour = 31,
		growSeconds = 1080,
	},
	Ankylosaurus = {
		space = 50,
		maxWater = 235,
		maxFood = 270,
		waterPerHour = 62,
		foodPerHour = 52,
		growSeconds = 1095,
	},
	Kosmoceratops = {
		space = 48,
		maxWater = 230,
		maxFood = 260,
		waterPerHour = 60,
		foodPerHour = 50,
		growSeconds = 1110,
	},
	-- World 2, zone 6 (Frozen Vault)
	Leaellynasaura = {
		space = 11,
		maxWater = 55,
		maxFood = 65,
		waterPerHour = 17,
		foodPerHour = 13,
		growSeconds = 1125,
	},
	DireWolf = {
		space = 20,
		maxWater = 120,
		maxFood = 140,
		waterPerHour = 34,
		foodPerHour = 30,
		growSeconds = 1140,
	},
	WoollyRhino = {
		space = 43,
		maxWater = 180,
		maxFood = 210,
		waterPerHour = 50,
		foodPerHour = 42,
		growSeconds = 1155,
	},
	Yeti = {
		space = 28,
		maxWater = 150,
		maxFood = 180,
		waterPerHour = 42,
		foodPerHour = 36,
		growSeconds = 1170,
	},
	WoollyMammoth = {
		space = 47,
		maxWater = 225,
		maxFood = 260,
		waterPerHour = 60,
		foodPerHour = 50,
		growSeconds = 1185,
	},
	-- World 2, zone 7 (Bone Canyon)
	Velociraptor = {
		space = 18,
		maxWater = 90,
		maxFood = 100,
		waterPerHour = 26,
		foodPerHour = 20,
		growSeconds = 1200,
	},
	Pteranodon = {
		space = 22,
		maxWater = 115,
		maxFood = 125,
		waterPerHour = 32,
		foodPerHour = 25,
		growSeconds = 1215,
	},
	Pachycephalosaurus = {
		space = 34,
		maxWater = 160,
		maxFood = 175,
		waterPerHour = 44,
		foodPerHour = 35,
		growSeconds = 1230,
	},
	Utahraptor = {
		space = 40,
		maxWater = 185,
		maxFood = 205,
		waterPerHour = 50,
		foodPerHour = 41,
		growSeconds = 1245,
	},
	Stegosaurus = {
		space = 48,
		maxWater = 230,
		maxFood = 260,
		waterPerHour = 60,
		foodPerHour = 50,
		growSeconds = 1260,
	},
	-- World 2, zone 8 (Lava Fields)
	FireSalamander = {
		space = 26,
		maxWater = 140,
		maxFood = 130,
		waterPerHour = 38,
		foodPerHour = 26,
		growSeconds = 1275,
	},
	Concavenator = {
		space = 42,
		maxWater = 200,
		maxFood = 230,
		waterPerHour = 54,
		foodPerHour = 44,
		growSeconds = 1290,
	},
	Carnotaurus = {
		space = 46,
		maxWater = 220,
		maxFood = 255,
		waterPerHour = 58,
		foodPerHour = 49,
		growSeconds = 1305,
	},
	Spinosaurus = {
		space = 50,
		maxWater = 250,
		maxFood = 270,
		waterPerHour = 66,
		foodPerHour = 52,
		growSeconds = 1320,
	},
	TRex = {
		space = 52,
		maxWater = 240,
		maxFood = 290,
		waterPerHour = 62,
		foodPerHour = 56,
		growSeconds = 1335,
	},
	-- World 2, zone 9 (Golden City)
	Griffin = {
		space = 30,
		maxWater = 170,
		maxFood = 185,
		waterPerHour = 48,
		foodPerHour = 38,
		growSeconds = 1350,
	},
	Tsintaosaurus = {
		space = 46,
		maxWater = 225,
		maxFood = 255,
		waterPerHour = 59,
		foodPerHour = 49,
		growSeconds = 1365,
	},
	Quetzalcoatlus = {
		space = 40,
		maxWater = 190,
		maxFood = 215,
		waterPerHour = 52,
		foodPerHour = 42,
		growSeconds = 1380,
	},
	Giganotosaurus = {
		space = 54,
		maxWater = 250,
		maxFood = 290,
		waterPerHour = 64,
		foodPerHour = 54,
		growSeconds = 1395,
	},
	Brachiosaurus = {
		space = 60,
		maxWater = 280,
		maxFood = 330,
		waterPerHour = 70,
		foodPerHour = 60,
		growSeconds = 1410,
	},
} :: { [string]: Base }

-- Variants whose name isn't "<colour> <species>".
AnimalInfo.LABELS = {
	Cow_Bull = "Bull",
	RedFox_Red = "Red Fox",
	RedFox_Silver = "Silver Fox",
	RedFox_Cross = "Cross Fox",
	RedFox_Platinum = "Platinum Fox",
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
	Quetzalcoatlus_DarkGrey = "Dark Grey Quetzalcoatlus",
	Quetzalcoatlus_TealCrest = "Teal-Crested Quetzalcoatlus",
	Brachiosaurus_SlateBlue = "Slate Blue Brachiosaurus",
	Brachiosaurus_ClayRed = "Clay Red Brachiosaurus",
} :: { [string]: string }

-- Species whose name isn't their id.
AnimalInfo.SPECIES_NAMES = {
	TreeFrog = "Tree Frog",
	GiantTortoise = "Giant Tortoise",
	KomodoDragon = "Komodo Dragon",
	KingCobra = "King Cobra",
	RedFox = "Red Fox",
	BighornSheep = "Bighorn Sheep",
	IrishElk = "Irish Elk",
	GlowcapStag = "Glowcap Stag",
	DireWolf = "Dire Wolf",
	WoollyRhino = "Woolly Rhino",
	WoollyMammoth = "Woolly Mammoth",
	FireSalamander = "Fire Salamander",
	TRex = "T. Rex",
} :: { [string]: string }

-- Food and water of an animal that has just been caught.
AnimalInfo.START_WATER = 10
AnimalInfo.START_FOOD = 10
-- It has its first item almost ready: seconds until then, once it is on the farm.
AnimalInfo.FIRST_HARVEST = 30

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
	{ id = "Gigantic", name = "Gigantic", above = 5.5 },
	{ id = "Huge", name = "Huge", above = 3.5 },
	{ id = "Big", name = "Big", above = 1.75 },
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

-- Variants with a body of their own, which a gold or diamond one still shows.
local OWN_BODY = { Cow_Bull = true, Pig_Hog = true, Lion_Lioness = true } :: { [string]: boolean }

-- "Horse_Bay" -> "Horse", "Cow_Bull" -> "Cow_Bull": the body all colours of it share.
function AnimalInfo.bodyOf(variant: string): string
	return if OWN_BODY[variant] then variant else AnimalInfo.speciesOf(variant)
end

-- "RainbowBlack" -> "Rainbow Black", "BlackAndGold" -> "Black and Gold": a colour as players read it.
function AnimalInfo.colourName(colour: string): string
	local spaced = string.gsub(colour, "(%l)(%u)", "%1 %2")
	return (string.gsub(spaced, " And ", " and "))
end

-- A saved name. Colours of two words were once run together ("RainbowBlack Caihong"): an
-- animal still called that gets its proper name, one a player chose stays.
function AnimalInfo.savedName(name: string, variant: string): string
	local species, colour = string.match(variant, "^([^_]+)_(.+)$")
	if species and colour and AnimalInfo.colourName(colour) ~= colour and name == colour .. " " .. AnimalInfo.speciesName(species) then
		return AnimalInfo.label(variant)
	end
	return name
end

-- "Horse_Bay" -> "Bay Horse", the name an animal has until the player renames
-- it. With a size, the class comes first: "Big Bay Horse". A gold or diamond one
-- has lost its colour: "Big Gold Horse".
function AnimalInfo.label(variant: string, size: number?, finishId: string?): string
	local species, colour = string.match(variant, "^([^_]+)_(.+)$")
	local finish = Finishes.get(finishId)
	local name
	if finish then
		name = finish.name .. " " .. (if OWN_BODY[variant] then AnimalInfo.LABELS[variant] else AnimalInfo.speciesName(AnimalInfo.speciesOf(variant)))
	else
		name = AnimalInfo.LABELS[variant] or if species and colour then AnimalInfo.colourName(colour) .. " " .. AnimalInfo.speciesName(species) else AnimalInfo.speciesName(variant)
	end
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
		space = round1(base.space * size),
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

-- The biggest an admin can spawn. Wild ones have no maximum, but over 12x is 1 in 80,000.
AnimalInfo.MAX_SPAWN_SIZE = 25

-- 1.67 -> "1.67x", 2 -> "2x"
function AnimalInfo.sizeText(size: number): string
	local s = string.format("%.2f", size)
	s = string.gsub(string.gsub(s, "0+$", ""), "%.$", "")
	return s .. "x"
end

return AnimalInfo
