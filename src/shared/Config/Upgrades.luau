--!strict
-- What Dusty's and Marina's stalls, the minigames and the well sell (docs/UPGRADES.md).
-- Every price and boost is here; land and barn tiers are in Progression.luau.
--
-- A line is bought one tier at a time and never lost, not even by a rebirth.
-- Tier 1 is what every player starts with.

local Water = require(script.Parent.Water)

local Upgrades = {}

export type Tier = { name: string, cost: number, value: number }
export type Line = {
	id: string,
	-- "training": Dusty's stall. "water": a page of Marina's (client UpgradeUI). The well is
	-- there and also at the well itself. "race" and "bull" are bought at the thing
	-- itself. "none": no longer sold, but who has it keeps it.
	shop: "water" | "training" | "race" | "bull" | "none",
	title: string,
	blurb: string,
	stat: string?, -- "speed" or "strength": value multiplies the XP from training it
	effect: string, -- string.format pattern for describe()
	color: Color3,
	tiers: { Tier },
}

-- The bucket's own numbers are in Water.BUCKETS.
-- Ten times as much each time, up to the molten one. Then about an hour of what a player earns by then
-- (docs/UPGRADES.md).
local BUCKET_COSTS = { 0, 10000, 100000, 1000000, 10000000, 100000000, 1000000000, 4000000000, 12000000000, 40000000000 }
local bucketTiers: { Tier } = {}
for i, bucket in Water.BUCKETS do
	bucketTiers[i] = { name = bucket.name, cost = BUCKET_COSTS[i], value = bucket.capacity }
end

-- So are the well's, in Water.WELLS. The first one is a goal for after the first hour
-- (owner's request): it should take a while to get.
local WELL_COSTS = { 0, 100000, 1000000, 10000000, 100000000 }
local wellTiers: { Tier } = {}
for i, well in Water.WELLS do
	wellTiers[i] = { name = well.name, cost = WELL_COSTS[i], value = well.draw }
end

Upgrades.LINES = {
	{
		id = "bucket",
		shop = "water",
		title = "Bucket",
		blurb = "Carry more water in one trip. It fills up just as fast!",
		effect = "Holds %s water",
		color = Color3.fromRGB(86, 160, 220),
		tiers = bucketTiers,
	},
	{
		id = "well",
		shop = "water",
		title = "Well",
		blurb = "Pull up more water at a time, so your bucket fills faster!",
		effect = "%sx water at a time",
		color = Color3.fromRGB(86, 160, 220),
		tiers = wellTiers,
	},
	{
		id = "pasture",
		shop = "none", -- the well took its place (owner's request)
		title = "Pasture",
		blurb = "Tastier grass! All your animals get hungry and thirsty more slowly.",
		effect = "Animals eat and drink %s%% less",
		color = Color3.fromRGB(98, 170, 92),
		tiers = { -- value = percent saved
			{ name = "Plain Meadow", cost = 0, value = 0 },
			{ name = "Clover Patch", cost = 3000, value = 10 },
			{ name = "Herb Meadow", cost = 20000, value = 20 },
			{ name = "Lush Pasture", cost = 150000, value = 30 },
			{ name = "Golden Meadow", cost = 25000000, value = 40 },
		},
	},
	{
		id = "lasso",
		shop = "training",
		title = "Lassos",
		blurb = "A big boost! Every bull ride gives you lots more Strength XP.",
		stat = "strength",
		effect = "%sx Strength XP",
		color = Color3.fromRGB(222, 170, 90),
		tiers = {
			{ name = "Old Rope", cost = 0, value = 1 },
			{ name = "Ranch Lasso", cost = 700, value = 4 },
			{ name = "Braided Lasso", cost = 3500, value = 16 },
			{ name = "Leather Lasso", cost = 15000, value = 64 },
			{ name = "Silver Lasso", cost = 250000, value = 250 },
			{ name = "Golden Lasso", cost = 7000000, value = 1000 },
			{ name = "Frost Lasso", cost = 400000000, value = 3000 },
			{ name = "Molten Lasso", cost = 1200000000, value = 9000 },
			{ name = "Thunder Lasso", cost = 4000000000, value = 27000 },
			{ name = "Diamond Lasso", cost = 12000000000, value = 80000 },
			{ name = "Cosmic Lasso", cost = 35000000000, value = 240000 },
		},
	},
	{
		id = "boots",
		shop = "training",
		title = "Boots",
		blurb = "A big boost! Every race gives you lots more Speed XP.",
		stat = "speed",
		effect = "%sx Speed XP",
		color = Color3.fromRGB(196, 100, 70),
		tiers = {
			{ name = "Worn Sneakers", cost = 0, value = 1 },
			{ name = "Rubber Boots", cost = 700, value = 4 },
			{ name = "Trail Boots", cost = 3500, value = 16 },
			{ name = "Cowboy Boots", cost = 15000, value = 64 },
			{ name = "Spurred Boots", cost = 250000, value = 250 },
			{ name = "Winged Boots", cost = 7000000, value = 1000 },
			{ name = "Frost Boots", cost = 400000000, value = 3000 },
			{ name = "Molten Boots", cost = 1200000000, value = 9000 },
			{ name = "Thunder Boots", cost = 4000000000, value = 27000 },
			{ name = "Diamond Boots", cost = 12000000000, value = 80000 },
			{ name = "Cosmic Boots", cost = 35000000000, value = 240000 },
		},
	},
	-- The two training minigames (docs/TRAINING.md), bought where you play them. A
	-- tier is a tougher rooster or bull and a new look. value = the XP of a flawless
	-- round, without a hot streak. A race pays RoosterRace.PAYS of it and up to 40% more on a streak, which comes
	-- to the whole of it for a good player. A bull gives 65% of the race of its tier: the streak pays up
	-- to 50% more and makes rides shorter. Both then come to about the same XP a minute for a good player,
	-- who gets 9 bucks or rows in 10 right, and a tier up in one beats the other (owner's request). Check that
	-- with `lune run tests/bull_ride/balance.luau` when either changes.
	-- Not a boost, so no `stat`. There are two for each zone of World 1, priced to be bought
	-- around the time a player gets there. Each gives 2.5 times the one before (2.2 from tier 14), and
	-- the boots and lassos 4 times, 3 from tier 7. Levels.GROWTH goes with it.
	{
		id = "race",
		shop = "race",
		title = "Rooster race",
		blurb = "A wilder rooster and a brand new track! Dusty's boots make it give even more Speed.",
		effect = "%s Speed XP a race, and a little more on a hot streak",
		color = Color3.fromRGB(96, 170, 230),
		tiers = {
			{ name = "Clucky's Farm Run", cost = 0, value = 100 },
			{ name = "Pippin's Apple Orchard", cost = 100, value = 250 },
			{ name = "Dusty's Cattle Trail", cost = 600, value = 625 },
			{ name = "Casey's Railroad", cost = 1800, value = 1600 },
			{ name = "Sheriff Strut's Main Street", cost = 5000, value = 3900 },
			{ name = "Six-Peck Pete's Canyon", cost = 12000, value = 9800 },
			{ name = "Nugget's Gold Mine", cost = 30000, value = 24000 },
			{ name = "Rumblebeak's Temple", cost = 80000, value = 61000 },
			{ name = "Mossbeak's Wild Wood", cost = 200000, value = 150000 },
			{ name = "Boocluck's Haunted Hollow", cost = 500000, value = 380000 },
			{ name = "Frostfeather's Glacier", cost = 1500000, value = 950000 },
			{ name = "Captain Cluckbeard's Cove", cost = 3000000, value = 2400000 },
			{ name = "Magmaclaw's Volcano", cost = 7000000, value = 6000000 },
			{ name = "Cogsworth's Clockwork City", cost = 14000000, value = 14000000 },
			{ name = "Hydracluck's Castle", cost = 30000000, value = 31000000 },
			{ name = "Thunderplume's Cloud Kingdom", cost = 70000000, value = 68000000 },
			{ name = "Cosmocluck's Galaxy", cost = 200000000, value = 150000000 },
			{ name = "King Gemcluck's Palace", cost = 500000000, value = 330000000 },
			{ name = "Drillbeak's Drillworks", cost = 1000000000, value = 730000000 },
			{ name = "Batwick's Echo Cavern", cost = 2000000000, value = 1600000000 },
			{ name = "Geodine's Geode Grotto", cost = 3000000000, value = 3500000000 },
			{ name = "Magnus's Lodestone Loop", cost = 4500000000, value = 7700000000 },
			{ name = "Triceracluck's Lost Valley", cost = 6500000000, value = 17000000000 },
			{ name = "Ugg's Stone Age Village", cost = 9500000000, value = 37000000000 },
			{ name = "Luna's Moonmoth Grove", cost = 14000000000, value = 82000000000 },
			{ name = "Snapcluck's Hungry Garden", cost = 20000000000, value = 180000000000 },
			{ name = "Maestro Chime's Singing Crystals", cost = 30000000000, value = 400000000000 },
			{ name = "Krakenpeck's Sunless Sea", cost = 44000000000, value = 880000000000 },
			{ name = "Ragnar's Viking Vault", cost = 65000000000, value = 1900000000000 },
			{ name = "Aurora's Palace of Lights", cost = 95000000000, value = 4200000000000 },
			{ name = "Tyrannocluck's Bone Canyon", cost = 140000000000, value = 9300000000000 },
			{ name = "Pharaoh Cluckhamun's Tomb", cost = 200000000000, value = 21000000000000 },
			{ name = "Forgewing's Titan Forge", cost = 300000000000, value = 45000000000000 },
			{ name = "Ember's Firebird Nest", cost = 440000000000, value = 99000000000000 },
			{ name = "Vimana's Skyships of Agartha", cost = 650000000000, value = 220000000000000 },
			{ name = "Solarius's Inner Sun", cost = 950000000000, value = 480000000000000 },
		},
	},
	{
		id = "bull",
		shop = "bull",
		title = "Mechanical bull",
		blurb = "A meaner bull with a brand new look! Dusty's lassos make it give even more Strength.",
		effect = "%s Strength XP a ride, and up to half more on a hot streak",
		color = Color3.fromRGB(222, 96, 70),
		tiers = {
			{ name = "Barrel Buck", cost = 0, value = 65 },
			{ name = "Haystack Hank", cost = 100, value = 165 },
			{ name = "Rusty Bucker", cost = 600, value = 405 },
			{ name = "Tractor Toro", cost = 1800, value = 1050 },
			{ name = "Ranch Hereford", cost = 5000, value = 2550 },
			{ name = "Prairie Bison", cost = 12000, value = 6400 },
			{ name = "Saloon Bronco", cost = 30000, value = 15500 },
			{ name = "Carousel King", cost = 80000, value = 40000 },
			{ name = "Rodeo Champion", cost = 200000, value = 98000 },
			{ name = "Cactus Jack", cost = 500000, value = 250000 },
			{ name = "Iron Longhorn", cost = 1500000, value = 620000 },
			{ name = "Frozen Fury", cost = 3000000, value = 1550000 },
			{ name = "Midnight Outlaw", cost = 7000000, value = 3900000 },
			{ name = "Bone Rattler", cost = 14000000, value = 9100000 },
			{ name = "Molten Diablo", cost = 30000000, value = 20000000 },
			{ name = "Emerald Dragon", cost = 70000000, value = 44000000 },
			{ name = "Thunder Titan", cost = 200000000, value = 98000000 },
			{ name = "Cosmic Taurus", cost = 500000000, value = 215000000 },
			-- World 2. A bull and the race beside it cost the same. The first jump is 2 times and the others about
			-- 1.5 (owner's request: 1 billion and then 1.4 was too close). Steeper ones make World 2 a lot longer (docs/UPGRADES.md).
			{ name = "Minecart Maverick", cost = 1000000000, value = 475000000 },
			{ name = "Drillhorn", cost = 2000000000, value = 1050000000 },
			{ name = "Geode Grinder", cost = 3000000000, value = 2300000000 },
			{ name = "Ruby Rampage", cost = 4500000000, value = 5000000000 },
			{ name = "Amber Ancient", cost = 6500000000, value = 11000000000 },
			{ name = "Tricerabull", cost = 9500000000, value = 24000000000 },
			{ name = "Glowcap Stomper", cost = 14000000000, value = 53000000000 },
			{ name = "Moonmoth", cost = 20000000000, value = 115000000000 },
			{ name = "Prism Breaker", cost = 30000000000, value = 260000000000 },
			{ name = "Crystal Scorpion", cost = 44000000000, value = 570000000000 },
			{ name = "Mammoth Mauler", cost = 65000000000, value = 1250000000000 },
			{ name = "Aurora Yak", cost = 95000000000, value = 2700000000000 },
			{ name = "Canyon Colossus", cost = 140000000000, value = 6000000000000 },
			{ name = "Tyrant Rex", cost = 200000000000, value = 13500000000000 },
			{ name = "Phoenix Fury", cost = 300000000000, value = 29000000000000 },
			{ name = "Core Crusher", cost = 440000000000, value = 64000000000000 },
			{ name = "Golden Griffin", cost = 650000000000, value = 145000000000000 },
			{ name = "The Inner Sun", cost = 950000000000, value = 310000000000000 },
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

-- The race and the bull had six tiers, then nine, and now eighteen. A save keeps the look
-- it paid for. `layout` says how many tiers `race` and `bull` count: none = six, 2 = nine.
-- The tiers out of eighteen are saved next to them, as `race18` and `bull18`: a server
-- that still runs the nine-tier game reads `race` and `bull` as it always did, and drops
-- the other two when it saves, so a player can go back and forth between old and new.
-- Tiers past eighteen come after those, so `race18` and `bull18` count them too. A server that
-- knows fewer tiers than a save has plays with its own last one and keeps the saved one in
-- `raceAbove` and `bullAbove`, so that it can hand it on.
local LAYOUT = 2
local SIX_TO_NINE: { [string]: { number } } = { race = { 1, 5, 6, 7, 8, 9 }, bull = { 1, 4, 6, 7, 8, 9 } }

local function moved(id: string, tier: number, layout: any): number
	local old = math.floor(tier)
	if layout ~= LAYOUT then
		old = SIX_TO_NINE[id][math.clamp(old, 1, 6)]
	end
	return math.clamp(old, 1, 9) * 2 - 1 -- a new one came in after each of the nine
end

local function isTier(tier: any): boolean
	return type(tier) == "number" and tier == tier
end

-- A valid copy of saved tiers. Anything missing or broken is tier 1.
function Upgrades.clean(raw: any): Tiers
	local out: Tiers = {}
	for _, id in Upgrades.SAVED do
		local tier: any = 1
		if type(raw) == "table" then
			if SIX_TO_NINE[id] and isTier(raw[id .. "18"]) then
				tier = raw[id .. "18"]
			elseif isTier(raw[id]) then
				tier = if SIX_TO_NINE[id] then moved(id, raw[id], raw.layout) else raw[id]
			end
		end
		local last = #Upgrades.BY_ID[id].tiers
		out[id] = math.floor(math.clamp(tier, 1, last))
		if SIX_TO_NINE[id] and tier > last and tier < math.huge then
			out[id .. "Above"] = math.floor(tier)
		end
	end
	return out
end

-- Tiers as they are saved; Upgrades.clean reads them back. One of the new runs or bulls
-- counts as the old one after it; only the last, 18, comes back from an old server as 17.
function Upgrades.toSave(tiers: Tiers): { [string]: number }
	local out: { [string]: number } = table.clone(tiers)
	out.layout = LAYOUT
	for id in SIX_TO_NINE do
		local above = tiers[id .. "Above"]
		out[id .. "Above"] = nil :: any
		out[id .. "18"] = if above and tiers[id] == #Upgrades.BY_ID[id].tiers then above else tiers[id]
		out[id] = math.min(tiers[id] // 2 + 1, 9)
	end
	return out
end

-- How much more XP this tier of a training line gives than the one before: "1.8x the XP
-- you got before". Nil for the farm's lines. Every step should be at least 2, or a
-- player can't feel it.
function Upgrades.xpStep(line: Line, tier: number): string?
	if tier < 2 or not (line.stat or line.shop == "race" or line.shop == "bull") then
		return nil
	end
	local step = line.tiers[tier].value / line.tiers[tier - 1].value
	return string.format("%gx the XP you got before", math.floor(step * 10 + 0.5) / 10)
end

-- What a shop, or a page of one, sells.
function Upgrades.soldAt(shop: string): { Line }
	local lines = {}
	for _, line in Upgrades.LINES do
		if line.shop == shop then
			table.insert(lines, line)
		end
	end
	return lines
end

local LARGE = {
	{ from = 1e15, word = "quadrillion" },
	{ from = 1e12, word = "trillion" },
	{ from = 1e9, word = "billion" },
	{ from = 1e6, word = "million" },
}

-- "1,500" would need the client's helpers, so numbers are written plainly.
function Upgrades.describe(line: Line, tier: number): string
	local value = line.tiers[tier].value
	for _, size in LARGE do
		if value >= size.from then
			return string.format(line.effect, string.format("%g %s", value / size.from, size.word))
		end
	end
	return string.format(line.effect, string.format("%g", value))
end

return Upgrades
