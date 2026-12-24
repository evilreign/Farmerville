--!strict
-- What the Upgrade Farm window and Dusty's Training Gear sell (docs/UPGRADES.md).
-- Every price and boost is here; land and barn tiers are in Progression.luau.
--
-- A line is bought one tier at a time and never lost, not even by a rebirth.
-- Tier 1 is what every player starts with.

local Water = require(script.Parent.Water)

local Upgrades = {}

export type Tier = { name: string, cost: number, value: number }
export type Line = {
	id: string,
	-- "farm": the Upgrade Farm window. "training": Dusty's stall. "race", "bull"
	-- and "well" are bought at the thing itself.
	shop: "farm" | "training" | "race" | "bull" | "well",
	title: string,
	blurb: string,
	stat: string?, -- "speed" or "strength": value multiplies the XP from training it
	effect: string, -- string.format pattern for describe()
	color: Color3,
	tiers: { Tier },
}

-- The bucket's own numbers are in Water.BUCKETS.
local BUCKET_COSTS = { 0, 1500, 6000, 25000, 1000000 }
local bucketTiers: { Tier } = {}
for i, bucket in Water.BUCKETS do
	bucketTiers[i] = { name = bucket.name, cost = BUCKET_COSTS[i], value = bucket.capacity }
end

-- So are the well's, in Water.WELLS.
local WELL_COSTS = { 0, 2000, 8000, 30000, 3000000 }
local wellTiers: { Tier } = {}
for i, well in Water.WELLS do
	wellTiers[i] = { name = well.name, cost = WELL_COSTS[i], value = well.draw }
end

Upgrades.LINES = {
	{
		id = "bucket",
		shop = "farm",
		title = "Bucket",
		blurb = "Carry more water from the well in one trip. Filling up takes no longer than before.",
		effect = "Holds %s water",
		color = Color3.fromRGB(86, 160, 220),
		tiers = bucketTiers,
	},
	{
		id = "well",
		shop = "well",
		title = "Well",
		blurb = "Draw more water at a time, so your bucket fills sooner.",
		effect = "%sx water at a time",
		color = Color3.fromRGB(86, 160, 220),
		tiers = wellTiers,
	},
	{
		id = "pasture",
		shop = "farm",
		title = "Pasture",
		blurb = "Richer grazing. Every animal on your farm gets hungry and thirsty more slowly.",
		effect = "Animals eat and drink %s%% less",
		color = Color3.fromRGB(98, 170, 92),
		tiers = { -- value = percent saved
			{ name = "Plain Meadow", cost = 0, value = 0 },
			{ name = "Clover Patch", cost = 3000, value = 10 },
			{ name = "Herb Meadow", cost = 12000, value = 20 },
			{ name = "Lush Pasture", cost = 45000, value = 30 },
			{ name = "Golden Meadow", cost = 7000000, value = 40 },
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
			{ name = "Leather Lasso", cost = 50000, value = 2 },
			{ name = "Silver Lasso", cost = 300000, value = 2.5 },
			{ name = "Golden Lasso", cost = 1500000, value = 3 },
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
			{ name = "Cowboy Boots", cost = 50000, value = 2 },
			{ name = "Spurred Boots", cost = 300000, value = 2.5 },
			{ name = "Winged Boots", cost = 1500000, value = 3 },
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
			{ name = "Clucky's Farm Run", cost = 0, value = 50 },
			{ name = "Dusty's Cattle Trail", cost = 100, value = 100 },
			{ name = "Sheriff Strut's Main Street", cost = 500, value = 150 },
			{ name = "Nugget's Gold Mine", cost = 2000, value = 220 },
			{ name = "Mossbeak's Wild Wood", cost = 5000, value = 340 },
			{ name = "Frostfeather's Glacier", cost = 12000, value = 640 },
			{ name = "Magmaclaw's Volcano", cost = 30000, value = 1280 },
			{ name = "Hydracluck's Castle", cost = 150000, value = 2560 },
			{ name = "Cosmocluck's Galaxy", cost = 750000, value = 5120 },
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
			{ name = "Barrel Buck", cost = 0, value = 50 },
			{ name = "Rusty Bucker", cost = 100, value = 100 },
			{ name = "Ranch Hereford", cost = 500, value = 150 },
			{ name = "Saloon Bronco", cost = 2000, value = 220 },
			{ name = "Rodeo Champion", cost = 5000, value = 340 },
			{ name = "Iron Longhorn", cost = 12000, value = 640 },
			{ name = "Midnight Outlaw", cost = 30000, value = 1280 },
			{ name = "Molten Diablo", cost = 150000, value = 2560 },
			{ name = "Thunder Titan", cost = 750000, value = 5120 },
		},
	},
} :: { Line }

Upgrades.BY_ID = {} :: { [string]: Line }
for _, line in Upgrades.LINES do
	Upgrades.BY_ID[line.id] = line
end

-- The bucket keeps its tier with its water (data.bucket); the others are in
-- data.upgrades.
Upgrades.SAVED = { "well", "pasture", "lasso", "boots", "race", "bull" }

export type Tiers = { [string]: number }

-- The race and the bull had six tiers before they had nine. A save from then keeps
-- the look it paid for: old tier -> new tier. `layout` tells the two apart.
local LAYOUT = 2
local MOVED: { [string]: { number } } = { race = { 1, 5, 6, 7, 8, 9 }, bull = { 1, 4, 6, 7, 8, 9 } }

-- A valid copy of saved tiers. Anything missing or broken is tier 1.
function Upgrades.clean(raw: any): Tiers
	local out: Tiers = { layout = LAYOUT }
	local old = type(raw) == "table" and raw.layout ~= LAYOUT
	for _, id in Upgrades.SAVED do
		local tier = if type(raw) == "table" then raw[id] else nil
		if type(tier) ~= "number" or tier ~= tier then
			tier = 1
		elseif old and MOVED[id] and tier > 1 then
			tier = MOVED[id][math.clamp(math.floor(tier), 1, 6)]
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
