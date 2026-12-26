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
	alsoAt: "training"?, -- a second shop that sells the same line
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
		alsoAt = "training",
		title = "Bucket",
		blurb = "Carry more water in one trip. Filling up takes no longer.",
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
		blurb = "The big boost: multiplies the Strength XP of every bull ride.",
		stat = "strength",
		effect = "%sx Strength XP",
		color = Color3.fromRGB(222, 170, 90),
		tiers = {
			{ name = "Old Rope", cost = 0, value = 1 },
			{ name = "Ranch Lasso", cost = 1000, value = 2.5 },
			{ name = "Braided Lasso", cost = 6000, value = 5 },
			{ name = "Leather Lasso", cost = 30000, value = 8.5 },
			{ name = "Silver Lasso", cost = 250000, value = 14 },
			{ name = "Golden Lasso", cost = 1500000, value = 20 },
		},
	},
	{
		id = "boots",
		shop = "training",
		title = "Boots",
		blurb = "The big boost: multiplies the Speed XP of every race.",
		stat = "speed",
		effect = "%sx Speed XP",
		color = Color3.fromRGB(196, 100, 70),
		tiers = {
			{ name = "Worn Sneakers", cost = 0, value = 1 },
			{ name = "Rubber Boots", cost = 1000, value = 2.5 },
			{ name = "Trail Boots", cost = 6000, value = 5 },
			{ name = "Cowboy Boots", cost = 30000, value = 8.5 },
			{ name = "Spurred Boots", cost = 250000, value = 14 },
			{ name = "Winged Boots", cost = 1500000, value = 20 },
		},
	},
	-- The two training minigames (docs/TRAINING.md), bought where you play them. A
	-- tier is a tougher rooster or bull and a new look. value = the XP of a flawless
	-- round. A bull gives about twice what the same tier of race does, because a ride takes
	-- about twice as long: on Auto both come to the same XP a minute.
	-- Not a boost, so no `stat`. These are the small, slow steps: about tier 4 at
	-- level 40 and tier 9 near level 200. Dusty's lassos and boots are the big ones.
	{
		id = "race",
		shop = "race",
		title = "Rooster race",
		blurb = "A stranger rooster and a whole new course. Dusty's boots multiply the Speed it gives.",
		effect = "Up to %s Speed XP a race",
		color = Color3.fromRGB(96, 170, 230),
		tiers = {
			{ name = "Clucky's Farm Run", cost = 0, value = 50 },
			{ name = "Dusty's Cattle Trail", cost = 100, value = 100 },
			{ name = "Sheriff Strut's Main Street", cost = 3000, value = 200 },
			{ name = "Nugget's Gold Mine", cost = 25000, value = 325 },
			{ name = "Mossbeak's Wild Wood", cost = 150000, value = 475 },
			{ name = "Frostfeather's Glacier", cost = 350000, value = 650 },
			{ name = "Magmaclaw's Volcano", cost = 1000000, value = 850 },
			{ name = "Hydracluck's Castle", cost = 3000000, value = 1100 },
			{ name = "Cosmocluck's Galaxy", cost = 8000000, value = 1400 },
		},
	},
	{
		id = "bull",
		shop = "bull",
		title = "Mechanical bull",
		blurb = "A meaner machine with a whole new look. Dusty's lassos multiply the Strength it gives.",
		effect = "Up to %s Strength XP a ride",
		color = Color3.fromRGB(222, 96, 70),
		tiers = {
			{ name = "Barrel Buck", cost = 0, value = 100 },
			{ name = "Rusty Bucker", cost = 100, value = 200 },
			{ name = "Ranch Hereford", cost = 3000, value = 400 },
			{ name = "Saloon Bronco", cost = 25000, value = 650 },
			{ name = "Rodeo Champion", cost = 150000, value = 1000 },
			{ name = "Iron Longhorn", cost = 350000, value = 1400 },
			{ name = "Midnight Outlaw", cost = 1000000, value = 1800 },
			{ name = "Molten Diablo", cost = 3000000, value = 2400 },
			{ name = "Thunder Titan", cost = 8000000, value = 3000 },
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

-- What a shop sells: its own lines, then the ones it shares with another shop.
function Upgrades.soldAt(shop: string): { Line }
	local own, shared = {}, {}
	for _, line in Upgrades.LINES do
		if line.shop == shop then
			table.insert(own, line)
		elseif line.alsoAt == shop then
			table.insert(shared, line)
		end
	end
	return table.move(shared, 1, #shared, #own + 1, own)
end

-- "1,500" would need the client's helpers, so numbers are written plainly.
function Upgrades.describe(line: Line, tier: number): string
	return string.format(line.effect, string.format("%g", line.tiers[tier].value))
end

return Upgrades
