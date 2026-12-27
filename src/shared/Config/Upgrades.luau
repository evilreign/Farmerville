--!strict
-- What Dusty's and Marina's stalls, the minigames and the well sell (docs/UPGRADES.md).
-- Every price and boost is here; land and barn tiers are in Progression.luau.
--
-- A line is bought one tier at a time and never lost, not even by a rebirth.
-- Tier 1 is what every player starts with.

local Water = require(script.Parent.Water)

local Upgrades = {}

-- reach: for the training lines, see Upgrades.reach.
export type Tier = { name: string, cost: number, value: number, reach: number? }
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
-- Each costs about 10 to 30 minutes of what a player earns at that point (docs/UPGRADES.md).
local BUCKET_COSTS = { 0, 10000, 100000, 1000000, 50000000 }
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
		blurb = "Carry more water in one trip. Filling up takes no longer.",
		effect = "Holds %s water",
		color = Color3.fromRGB(86, 160, 220),
		tiers = bucketTiers,
	},
	{
		id = "well",
		shop = "water",
		title = "Well",
		blurb = "Draw more water at a time, so your bucket fills sooner.",
		effect = "%sx water at a time",
		color = Color3.fromRGB(86, 160, 220),
		tiers = wellTiers,
	},
	{
		id = "pasture",
		shop = "none", -- the well took its place (owner's request)
		title = "Pasture",
		blurb = "Richer grazing. Every animal on your farm gets hungry and thirsty more slowly.",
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
		blurb = "The big boost: multiplies the Strength XP of every bull ride, and lets you train further.",
		stat = "strength",
		effect = "%sx Strength XP",
		color = Color3.fromRGB(222, 170, 90),
		tiers = {
			{ name = "Old Rope", cost = 0, value = 1, reach = 0 },
			{ name = "Ranch Lasso", cost = 1000, value = 3, reach = 5 },
			{ name = "Braided Lasso", cost = 6000, value = 9, reach = 11 },
			{ name = "Leather Lasso", cost = 30000, value = 27, reach = 18 },
			{ name = "Silver Lasso", cost = 400000, value = 80, reach = 39 },
			{ name = "Golden Lasso", cost = 5000000, value = 240, reach = 62 },
			{ name = "Frost Lasso", cost = 1000000000, value = 480, reach = 210 },
			{ name = "Molten Lasso", cost = 4000000000, value = 960, reach = 460 },
			{ name = "Thunder Lasso", cost = 12000000000, value = 1900, reach = 760 },
			{ name = "Diamond Lasso", cost = 30000000000, value = 3800, reach = 1110 },
			{ name = "Cosmic Lasso", cost = 75000000000, value = 7600, reach = math.huge },
		},
	},
	{
		id = "boots",
		shop = "training",
		title = "Boots",
		blurb = "The big boost: multiplies the Speed XP of every race, and lets you train further.",
		stat = "speed",
		effect = "%sx Speed XP",
		color = Color3.fromRGB(196, 100, 70),
		tiers = {
			{ name = "Worn Sneakers", cost = 0, value = 1, reach = 0 },
			{ name = "Rubber Boots", cost = 1000, value = 3, reach = 5 },
			{ name = "Trail Boots", cost = 6000, value = 9, reach = 11 },
			{ name = "Cowboy Boots", cost = 30000, value = 27, reach = 18 },
			{ name = "Spurred Boots", cost = 400000, value = 80, reach = 39 },
			{ name = "Winged Boots", cost = 5000000, value = 240, reach = 62 },
			{ name = "Frost Boots", cost = 1000000000, value = 480, reach = 210 },
			{ name = "Molten Boots", cost = 4000000000, value = 960, reach = 460 },
			{ name = "Thunder Boots", cost = 12000000000, value = 1900, reach = 760 },
			{ name = "Diamond Boots", cost = 30000000000, value = 3800, reach = 1110 },
			{ name = "Cosmic Boots", cost = 75000000000, value = 7600, reach = math.huge },
		},
	},
	-- The two training minigames (docs/TRAINING.md), bought where you play them. A
	-- tier is a tougher rooster or bull and a new look. value = the XP of a flawless
	-- round, twice the tier before (owner's request: an upgrade has to be felt). A race is shorter
	-- than a ride, so it gives less: 87% to 91% of the same tier of bull up to
	-- the seventh, 84% to 85% up to the tenth and about 80% on the rest. Both then come to about the
	-- same XP a minute, and a tier up in one beats the other (owner's request). Check that with both games'
	-- real lengths when either changes.
	-- reach = the level it trains to before XP drops off, and that of boots and lassos comes on
	-- top. Both lines have the same, so Speed and Strength need the same coins.
	-- Not a boost, so no `stat`. There are two for each zone of World 1, priced to be bought
	-- around the time a player gets there.
	{
		id = "race",
		shop = "race",
		title = "Rooster race",
		blurb = "A stranger rooster and a whole new course. Dusty's boots multiply the Speed it gives.",
		effect = "Up to %s Speed XP a race",
		color = Color3.fromRGB(96, 170, 230),
		tiers = {
			{ name = "Clucky's Farm Run", cost = 0, value = 100, reach = 8 },
			{ name = "Pippin's Apple Orchard", cost = 100, value = 200, reach = 14 },
			{ name = "Dusty's Cattle Trail", cost = 600, value = 400, reach = 19 },
			{ name = "Casey's Railroad", cost = 2500, value = 800, reach = 25 },
			{ name = "Sheriff Strut's Main Street", cost = 7500, value = 1600, reach = 32 },
			{ name = "Six-Peck Pete's Canyon", cost = 20000, value = 3200, reach = 39 },
			{ name = "Nugget's Gold Mine", cost = 50000, value = 6400, reach = 50 },
			{ name = "Rumblebeak's Temple", cost = 120000, value = 12800, reach = 61 },
			{ name = "Mossbeak's Wild Wood", cost = 250000, value = 25600, reach = 74 },
			{ name = "Boocluck's Haunted Hollow", cost = 500000, value = 51200, reach = 87 },
			{ name = "Frostfeather's Glacier", cost = 1000000, value = 102000, reach = 101 },
			{ name = "Captain Cluckbeard's Cove", cost = 2000000, value = 205000, reach = 116 },
			{ name = "Magmaclaw's Volcano", cost = 4000000, value = 410000, reach = 133 },
			{ name = "Cogsworth's Clockwork City", cost = 8000000, value = 819000, reach = 151 },
			{ name = "Hydracluck's Castle", cost = 12000000, value = 1640000, reach = 171 },
			{ name = "Thunderplume's Cloud Kingdom", cost = 20000000, value = 3280000, reach = 192 },
			{ name = "Cosmocluck's Galaxy", cost = 35000000, value = 6550000, reach = 215 },
			{ name = "King Gemcluck's Palace", cost = 60000000, value = 13100000, reach = 240 },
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
			{ name = "Barrel Buck", cost = 0, value = 110, reach = 8 },
			{ name = "Haystack Hank", cost = 100, value = 226, reach = 14 },
			{ name = "Rusty Bucker", cost = 600, value = 458, reach = 19 },
			{ name = "Tractor Toro", cost = 2500, value = 919, reach = 25 },
			{ name = "Ranch Hereford", cost = 7500, value = 1840, reach = 32 },
			{ name = "Prairie Bison", cost = 20000, value = 3680, reach = 39 },
			{ name = "Saloon Bronco", cost = 50000, value = 7370, reach = 50 },
			{ name = "Carousel King", cost = 120000, value = 15200, reach = 61 },
			{ name = "Rodeo Champion", cost = 250000, value = 29900, reach = 74 },
			{ name = "Cactus Jack", cost = 500000, value = 60100, reach = 87 },
			{ name = "Iron Longhorn", cost = 1000000, value = 128000, reach = 101 },
			{ name = "Frozen Fury", cost = 2000000, value = 257000, reach = 116 },
			{ name = "Midnight Outlaw", cost = 4000000, value = 515000, reach = 133 },
			{ name = "Bone Rattler", cost = 8000000, value = 1030000, reach = 151 },
			{ name = "Molten Diablo", cost = 12000000, value = 2080000, reach = 171 },
			{ name = "Emerald Dragon", cost = 20000000, value = 4150000, reach = 192 },
			{ name = "Thunder Titan", cost = 35000000, value = 8330000, reach = 215 },
			{ name = "Cosmic Taurus", cost = 60000000, value = 16700000, reach = 240 },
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
		out[id] = math.floor(math.clamp(tier, 1, #Upgrades.BY_ID[id].tiers))
	end
	return out
end

-- Tiers as they are saved; Upgrades.clean reads them back. One of the new runs or bulls
-- counts as the old one after it; only the last, 18, comes back from an old server as 17.
function Upgrades.toSave(tiers: Tiers): { [string]: number }
	local out: { [string]: number } = table.clone(tiers)
	out.layout = LAYOUT
	for id in SIX_TO_NINE do
		out[id .. "18"] = tiers[id]
		out[id] = math.min(tiers[id] // 2 + 1, 9)
	end
	return out
end

-- The two lines that train a stat: the minigame and the gear.
local TRAINS = { speed = { "race", "boots" }, strength = { "bull", "lasso" } } :: { [string]: { string } }

-- The level a stat trains to with these tiers before its XP drops off (Levels.counts):
-- what the minigame reaches, and what the gear adds to it. Without end with the best gear.
function Upgrades.reach(tiers: Tiers, stat: string): number
	local total = 0
	for _, id in TRAINS[stat] do
		total += Upgrades.BY_ID[id].tiers[tiers[id]].reach or 0
	end
	return total
end

-- What a player who has outgrown their tiers should buy: the cheapest upgrade that gets them
-- past their level, or the cheapest there is when neither does. Nil when there is nothing left.
function Upgrades.nextFor(tiers: Tiers, stat: string, level: number): (Line?, Tier?)
	local reach = Upgrades.reach(tiers, stat)
	local best: Line?, bestTier: Tier?, bestHelps = nil, nil, false
	for _, id in TRAINS[stat] do
		local line = Upgrades.BY_ID[id]
		local after = line.tiers[tiers[id] + 1]
		if after then
			local helps = reach + (after.reach or 0) - (line.tiers[tiers[id]].reach or 0) > level
			if not bestTier or (helps and not bestHelps) or (helps == bestHelps and after.cost < bestTier.cost) then
				best, bestTier, bestHelps = line, after, helps
			end
		end
	end
	return best, bestTier
end

local function short(cost: number): string
	if cost >= 1e9 then
		return string.format("%gB", cost / 1e9)
	elseif cost >= 1e6 then
		return string.format("%gM", cost / 1e6)
	end
	return (string.gsub(string.format("%d", cost), "^(%d+)(%d%d%d)$", "%1,%2"))
end

-- Why XP is slow and what to do about it, or nil while it isn't. Short: on a phone it has one line.
function Upgrades.slowAdvice(tiers: Tiers, stat: string, level: number): string?
	if level < Upgrades.reach(tiers, stat) then
		return nil
	end
	local line, tier = Upgrades.nextFor(tiers, stat, level)
	if not line or not tier then
		return nil
	end
	return string.format(
		"You've outgrown this %s. Buy %s%s for %s coins.",
		if stat == "speed" then "run" else "bull",
		tier.name,
		if line.stat then " from Dusty" else "",
		short(tier.cost)
	)
end

-- What this tier of a training line changes: "2x the XP you got before, for 6 more levels".
-- Nil for the farm's lines. Every step in XP should be at least 2, or a player can't feel it.
function Upgrades.xpStep(line: Line, tier: number): string?
	if tier < 2 or not (line.stat or line.shop == "race" or line.shop == "bull") then
		return nil
	end
	local now, before = line.tiers[tier], line.tiers[tier - 1]
	local step = math.floor(now.value / before.value * 10 + 0.5) / 10
	local more = (now.reach or 0) - (before.reach or 0)
	return string.format("%gx the XP you got before, %s", step, if more == math.huge then "at any level" else string.format("for %d more levels", more))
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

-- "%g" alone writes a million and up as 1e+06.
local function plain(value: number): string
	if value < 1e6 then
		return string.format("%g", value)
	end
	return string.format("%.3g million", value / 1e6)
end

-- For gear also how many levels further it trains.
function Upgrades.describe(line: Line, tier: number): string
	local info = line.tiers[tier]
	local text = string.format(line.effect, plain(info.value))
	if line.stat and info.reach and info.reach > 0 then
		text ..= if info.reach == math.huge then ", at any level" else string.format(", +%d levels", info.reach)
	end
	return text
end

return Upgrades
