--!strict
-- What the upgrade shop and the training shop sell (docs/UPGRADES.md). Every
-- price and boost is here; land and barn tiers are in Progression.luau.
--
-- A line is bought one tier at a time and never lost, not even by a rebirth.
-- Tier 1 is what every player starts with.

local Water = require(script.Parent.Water)

local Upgrades = {}

export type Tier = { name: string, cost: number, value: number }
export type Line = {
	id: string,
	shop: string, -- key of Upgrades.SHOPS
	title: string,
	blurb: string,
	stat: string?, -- "speed" or "strength": value multiplies the XP from training it
	effect: string, -- string.format pattern for describe()
	color: Color3,
	tiers: { Tier },
}

export type Shop = {
	id: string,
	title: string, -- on the sign and the window
	npcName: string,
	tagline: string,
	accent: Color3,
	outfit: { shirt: Color3, pants: Color3, skin: Color3 }, -- the stand-in figure's
	stall: string, -- assets
	npc: string,
}

Upgrades.SHOPS = {
	upgrades = {
		id = "upgrades",
		title = "Juniper's Upgrades",
		npcName = "Juniper",
		tagline = "Bigger land, a grander barn, better farm gear, and a fresh start.",
		accent = Color3.fromRGB(150, 108, 190),
		outfit = { shirt = Color3.fromRGB(142, 98, 184), pants = Color3.fromRGB(86, 112, 150), skin = Color3.fromRGB(148, 102, 74) },
		stall = "Stall_Upgrades",
		npc = "NPC_Upgrades",
	},
	training = {
		id = "training",
		title = "Dusty's Training Gear",
		npcName = "Dusty",
		tagline = "Better lassos build strength faster. Better boots build speed faster.",
		accent = Color3.fromRGB(196, 80, 66),
		outfit = { shirt = Color3.fromRGB(204, 74, 66), pants = Color3.fromRGB(86, 112, 150), skin = Color3.fromRGB(196, 144, 108) },
		stall = "Stall_Training",
		npc = "NPC_Training",
	},
} :: { [string]: Shop }

-- The bucket's own numbers are in Water.BUCKETS.
local BUCKET_COSTS = { 0, 1500, 6000, 25000, 90000 }
local bucketTiers: { Tier } = {}
for i, bucket in Water.BUCKETS do
	bucketTiers[i] = { name = bucket.name, cost = BUCKET_COSTS[i], value = bucket.capacity }
end

Upgrades.LINES = {
	{
		id = "bucket",
		shop = "upgrades",
		title = "Bucket",
		blurb = "Carry more water from the well in one trip. A full fill always takes 8 seconds.",
		effect = "Holds %s water",
		color = Color3.fromRGB(86, 160, 220),
		tiers = bucketTiers,
	},
	{
		id = "pasture",
		shop = "upgrades",
		title = "Pasture",
		blurb = "Richer grazing. Every animal on your farm gets hungry and thirsty more slowly.",
		effect = "Animals eat and drink %s%% less",
		color = Color3.fromRGB(98, 170, 92),
		tiers = { -- value = percent saved
			{ name = "Plain Meadow", cost = 0, value = 0 },
			{ name = "Clover Patch", cost = 3000, value = 10 },
			{ name = "Herb Meadow", cost = 12000, value = 20 },
			{ name = "Lush Pasture", cost = 45000, value = 30 },
			{ name = "Golden Meadow", cost = 150000, value = 40 },
		},
	},
	{
		id = "lasso",
		shop = "training",
		title = "Lassos",
		blurb = "More Strength XP every time you train.",
		stat = "strength",
		effect = "%sx Strength XP",
		color = Color3.fromRGB(222, 170, 90),
		tiers = {
			{ name = "Old Rope", cost = 0, value = 1 },
			{ name = "Ranch Lasso", cost = 2000, value = 1.25 },
			{ name = "Braided Lasso", cost = 8000, value = 1.5 },
			{ name = "Leather Lasso", cost = 30000, value = 2 },
			{ name = "Silver Lasso", cost = 100000, value = 2.5 },
			{ name = "Golden Lasso", cost = 300000, value = 3 },
		},
	},
	{
		id = "boots",
		shop = "training",
		title = "Boots",
		blurb = "More Speed XP every time you train.",
		stat = "speed",
		effect = "%sx Speed XP",
		color = Color3.fromRGB(196, 100, 70),
		tiers = {
			{ name = "Worn Sneakers", cost = 0, value = 1 },
			{ name = "Rubber Boots", cost = 2000, value = 1.25 },
			{ name = "Trail Boots", cost = 8000, value = 1.5 },
			{ name = "Cowboy Boots", cost = 30000, value = 2 },
			{ name = "Spurred Boots", cost = 100000, value = 2.5 },
			{ name = "Winged Boots", cost = 300000, value = 3 },
		},
	},
	-- The two training minigames (docs/TRAINING.md), bought where you play them. A
	-- tier is a tougher rooster or bull and a new look. value = the XP of a flawless
	-- round. Not a boost, so no `stat`.
	{
		id = "race",
		shop = "race",
		title = "Rooster race",
		blurb = "A stranger rooster and a whole new course. Every round gives more Speed.",
		effect = "Up to %s Speed XP a race",
		color = Color3.fromRGB(96, 170, 230),
		tiers = {
			{ name = "Clucky's Farm Run", cost = 0, value = 12 },
			{ name = "Mossbeak's Wild Wood", cost = 500, value = 15 },
			{ name = "Frostfeather's Glacier", cost = 1000, value = 20 },
			{ name = "Magmaclaw's Volcano", cost = 2000, value = 26 },
			{ name = "Hydracluck's Castle", cost = 3500, value = 34 },
			{ name = "Cosmocluck's Galaxy", cost = 5500, value = 44 },
		},
	},
	{
		id = "bull",
		shop = "bull",
		title = "Mechanical bull",
		blurb = "A meaner machine with a whole new look. Every ride gives more Strength.",
		effect = "Up to %s Strength XP a ride",
		color = Color3.fromRGB(222, 96, 70),
		tiers = {
			{ name = "Rusty Bucker", cost = 0, value = 12 },
			{ name = "Saloon Bronco", cost = 500, value = 15 },
			{ name = "Iron Longhorn", cost = 1000, value = 20 },
			{ name = "Midnight Outlaw", cost = 2000, value = 26 },
			{ name = "Molten Diablo", cost = 3500, value = 34 },
			{ name = "Thunder Titan", cost = 5500, value = 44 },
		},
	},
} :: { Line }

Upgrades.BY_ID = {} :: { [string]: Line }
for _, line in Upgrades.LINES do
	Upgrades.BY_ID[line.id] = line
end

-- The bucket keeps its tier with its water (data.bucket); the others are in
-- data.upgrades.
Upgrades.SAVED = { "pasture", "lasso", "boots", "race", "bull" }

export type Tiers = { [string]: number }

-- A valid copy of saved tiers. Anything missing or broken is tier 1.
function Upgrades.clean(raw: any): Tiers
	local out: Tiers = {}
	for _, id in Upgrades.SAVED do
		local tier = if type(raw) == "table" then raw[id] else nil
		if type(tier) ~= "number" or tier ~= tier then
			tier = 1
		end
		out[id] = math.floor(math.clamp(tier, 1, #Upgrades.BY_ID[id].tiers))
	end
	return out
end

-- "1,500" would need the client's helpers, so numbers are written plainly.
function Upgrades.describe(line: Line, tier: number): string
	return string.format(line.effect, string.format("%g", line.tiers[tier].value))
end

return Upgrades
