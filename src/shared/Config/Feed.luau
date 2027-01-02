--!strict
-- The food system's numbers: food troughs, bags of animal feed, and which animal
-- eats what. FeedService runs the rules (docs/FEED.md); the meshes come from Blender.

local Animals = require(script.Parent.Parent.Animals)
local OpenZones = require(script.Parent.Parent.OpenZones)
local Orders = require(script.Parent.Orders)
local Rarity = require(script.Parent.Rarity)
local Water = require(script.Parent.Water)

local Feed = {}

-- Food troughs match the water troughs in size, basin, capacity and price.
Feed.TROUGHS = {} :: { Water.Trough }
Feed.TROUGHS_BY_ID = {} :: { [string]: Water.Trough }
local NAMES = {
	trough_plastic = "Plastic Food Trough",
	trough_wooden = "Wooden Food Trough",
	trough_aluminum = "Aluminum Food Trough",
	trough_concrete = "Concrete Food Trough",
	trough_gilded = "Gilded Wooden Food Trough",
	trough_marble = "Marble Food Trough",
}
for _, water in Water.TROUGHS do
	local trough = table.clone(water)
	trough.id = "feed" .. water.id
	trough.name = NAMES[water.id]
	trough.asset = "Feed" .. water.asset
	table.insert(Feed.TROUGHS, trough)
	Feed.TROUGHS_BY_ID[trough.id] = trough
end

-- What the feeders sold before turned into: the trough nearest in price then, never a
-- cheaper one. `size` is the old one's footprint, to see if the new one fits its place.
Feed.REPLACED = {
	feeder_pail = { id = "feedtrough_plastic", size = Vector2.new(3, 3) },
	feeder_trough = { id = "feedtrough_plastic", size = Vector2.new(8, 3) },
	feeder_hayrack = { id = "feedtrough_wooden", size = Vector2.new(8, 4) },
	feeder_hopper = { id = "feedtrough_concrete", size = Vector2.new(6, 6) },
	feeder_auto = { id = "feedtrough_gilded", size = Vector2.new(8, 8) },
	feeder_banquet = { id = "feedtrough_marble", size = Vector2.new(14, 6) },
} :: { [string]: { id: string, size: Vector2 } }

-- Is there room for the new trough where the old feeder stood?
function Feed.fitsOldSpot(oldId: string): boolean
	local old = Feed.REPLACED[oldId]
	local size = Feed.TROUGHS_BY_ID[old.id].size
	return size.X <= old.size.X + 0.2 and size.Z <= old.size.Y + 0.2
end

-- Each species' rarity, by the zone it is caught in: a new one every two zones. It decides
-- both the plainest feed it eats and the plainest fence that holds it (Catalog.fenceFor).
-- Zones 10 to 18 are World 2's.
local ZONE_TIERS = { 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9 }
local open = OpenZones.of(Animals.ZONES)
local topTier = 1 -- the rarest animals that players can get to
local tierOf: { [string]: number } = {}
for zone, list in Animals.ZONES do
	for _, species in list do
		tierOf[species] = ZONE_TIERS[zone]
	end
	if open[zone] then
		topTier = math.max(topTier, ZONE_TIERS[zone])
	end
end

-- What a bag costs: this many times what the first animal of its rarity pays for one item,
-- sold without an order (Orders.SPECIES_PRICE). The first animal is the weakest one of the
-- first zone with that rarity. 0.77 makes Common feed 200 coins. Every price follows when
-- the payouts change.
Feed.PAYOUTS_PER_BAG = 0.77

-- What the first animal of each rarity pays. One without a zone, or whose first animal gives
-- nothing yet, goes on from the rarities before it, by the same step as between the last two.
local firstPayouts: { number } = {}
for tier in Rarity.LIST do
	local zone = table.find(ZONE_TIERS, tier)
	local list = if zone then Animals.ZONES[zone] else nil
	local price = if list then Orders.SPECIES_PRICE[list[1]] else nil
	if price then
		firstPayouts[tier] = price
	else
		firstPayouts[tier] = firstPayouts[tier - 1] ^ 2 / firstPayouts[tier - 2]
	end
end

-- 231,000 becomes 230,000: two digits are enough on a price tag.
local function bagPrice(tier: number): number
	local exact = firstPayouts[tier] * Feed.PAYOUTS_PER_BAG
	local step = 10 ^ math.max(math.floor(math.log10(exact)) - 1, 0)
	return math.floor(exact / step + 0.5) * step
end

-- Bags of feed, one per rarity, named after a zone it is for, with its
-- rarity in the name (the name is printed on the bag:
-- assets/blender/feed_bag_art.py). A bag feeds animals of its own tier and every
-- tier below. `units` is what one bag holds.
export type Bag = {
	id: string,
	tier: number, -- the rarity's order: 1 Common .. 9 Divine
	rarity: string,
	name: string,
	price: number,
	units: number,
	asset: string,
	pile: string,
	colors: { Color3 }, -- of the grains in the feed, the main one first
	description: string,
}

local rgb = Color3.fromRGB
local bags = {
	{ "food_common", "Meadow's Common Grain Mix", 100, { rgb(214, 168, 88), rgb(176, 122, 56), rgb(234, 198, 120), rgb(240, 176, 52) }, "Oats, corn and barley from the clover meadow." },
	{ "food_uncommon", "Mossy Uncommon Palm Hay", 175, { rgb(146, 172, 74), rgb(104, 138, 54), rgb(188, 196, 104), rgb(222, 206, 128) }, "Soft hay with moss and palm leaves." },
	{ "food_rare", "Lagoon's Rare Lily Pellets", 250, { rgb(156, 112, 80), rgb(120, 84, 62), rgb(184, 142, 104), rgb(72, 146, 214) }, "Pellets with water lilies from the lagoon." },
	{ "food_epic", "Baobab's Epic Harvest Medley", 350, { rgb(238, 138, 48), rgb(198, 58, 66), rgb(232, 190, 104), rgb(140, 84, 196) }, "Apples, carrots and grains from under the baobabs." },
	{ "food_legendary", "Red Rock's Legendary Harvest Feast", 475, { rgb(250, 190, 48), rgb(214, 142, 28), rgb(255, 220, 108), rgb(206, 70, 44) }, "Golden wheat and fruit from the red rocks." },
	{ "food_mythic", "Gem Tunnel's Mythic Ambrosia", 650, { rgb(255, 132, 172), rgb(226, 62, 126), rgb(255, 218, 104), rgb(150, 92, 226) }, "Starfruit that ripened among the gems." },
	{ "food_exotic", "Glowcap's Exotic Forest Mix", 850, { rgb(54, 202, 184), rgb(22, 132, 134), rgb(250, 240, 212), rgb(104, 164, 78) }, "Glowing mushroom caps and forest leaves." },
	{ "food_ancient", "Amber's Ancient Fern Crunch", 1100, { rgb(246, 138, 40), rgb(176, 84, 28), rgb(255, 194, 92), rgb(110, 140, 62) }, "Crisp ferns in sweet amber sap." },
	{ "food_divine", "Sunfire's Divine Eternal Feast", 1400, { rgb(244, 84, 44), rgb(190, 34, 36), rgb(255, 204, 72), rgb(255, 244, 206) }, "Grain ripened by a sun that never sets." },
} :: { { any } }

Feed.BAGS = {} :: { Bag }
Feed.BAGS_BY_ID = {} :: { [string]: Bag }
for tier, b in bags do
	local rarity = Rarity.LIST[tier].name
	local bag: Bag = {
		id = b[1],
		tier = tier,
		rarity = rarity,
		name = b[2],
		price = bagPrice(tier),
		units = b[3],
		asset = "FeedBag_" .. rarity,
		pile = "FeedPile_" .. rarity,
		colors = b[4],
		description = b[5],
	}
	Feed.BAGS[tier] = bag
	Feed.BAGS_BY_ID[bag.id] = bag
end

-- How rare an animal is: 1 Common .. 9 Divine. Its fence goes by this (Catalog.fenceFor).
function Feed.tierOfSpecies(species: string): number
	return tierOf[species] or 1
end

-- The best feed before there were ones past Mythic.
Feed.OLD_BEST = 6

-- The plainest feed it eats: of its own rarity. `old`: it has stood on the farm since Mythic
-- was the best there was (placed.oldFeed), so it still eats that, until it is picked up.
function Feed.feedTierOfSpecies(species: string, old: boolean?): number
	local tier = Feed.tierOfSpecies(species)
	return if old then math.min(tier, Feed.OLD_BEST) else tier
end

-- The rarity of an animal, by name: "Common" .. "Divine".
function Feed.rarityOfSpecies(species: string): string
	return Rarity.LIST[Feed.tierOfSpecies(species)].name
end

-- Is there an animal yet that needs a feed or fence this good? If not, its card in the shop says so.
function Feed.isNeeded(tier: number): boolean
	return tier <= topTier
end

-- The last zone whose animals are of this rarity or a plainer one. A fence of this tier holds them,
-- and a bag of this tier feeds them.
function Feed.lastZone(tier: number): number
	local last = 1
	for zone in open do
		if ZONE_TIERS[zone] <= tier then
			last = math.max(last, zone)
		end
	end
	return last
end

Feed.TROUGH_REACH = Water.TROUGH_REACH
Feed.POUR_SECONDS = 5 -- to empty a full bag
Feed.TEAR_SECONDS = 1.4 -- the length of the Feed_Tear clip
Feed.RIP_AT = 0.78 -- when the strip comes off in it
Feed.TILT_SECONDS = 0.35 -- from tipping the bag to the first grain

-- How far from the trough's edge to stand, so that the feed falls just inside the
-- wall. `reach`: how far ahead of the player the bag's mouth is. `atEnd`: at one of its
-- short sides.
function Feed.standOff(trough: Water.Trough, reach: number, atEnd: boolean): number
	local wall = (if atEnd then trough.size.X - trough.basin.full.X else trough.size.Z - trough.basin.full.Y) / 2
	return math.max(reach - wall - 0.35, 0.9)
end

-------------------------------------------------------------------------------
-- What lies in a trough: units of each feed, by bag id
-------------------------------------------------------------------------------
export type Mix = { [string]: number }

function Feed.total(mix: Mix?): number
	local sum = 0
	for _, n in mix or {} :: Mix do
		sum += n
	end
	return sum
end

-- How much of it an animal of this tier can eat.
function Feed.edible(mix: Mix?, tier: number): number
	local sum = 0
	for id, n in mix or {} :: Mix do
		if Feed.BAGS_BY_ID[id].tier >= tier then
			sum += n
		end
	end
	return sum
end

-- Takes up to `amount` that an animal of this tier can eat, the plainest feed
-- first. Returns what it got.
function Feed.take(mix: Mix, tier: number, amount: number): number
	local got = 0
	for i = tier, #Feed.BAGS do
		local id = Feed.BAGS[i].id
		local bite = math.min(mix[id] or 0, amount - got)
		if bite > 0 then
			got += bite
			local left = (mix[id] or 0) - bite
			mix[id] = if left > 1e-6 then left else nil
		end
	end
	return got
end

-- The feed there is most of.
function Feed.mostOf(mix: Mix?): Bag?
	local best, most = nil, 0
	for _, bag in Feed.BAGS do
		local n = if mix then mix[bag.id] or 0 else 0
		if n > most then
			best, most = bag, n
		end
	end
	return best
end

-- The bag a player pours when they would want `wanted`: that one if they have it, else the
-- nearest plainer one, else the nearest better one.
function Feed.nearestOwned(inventory: { [string]: number }, wanted: Bag): Bag?
	local function owned(from: number, to: number, step: number): Bag?
		for tier = from, to, step do
			local bag = Feed.BAGS[tier]
			if (inventory[bag.id] or 0) > 0 then
				return bag
			end
		end
		return nil
	end
	return owned(wanted.tier, 1, -1) or owned(wanted.tier + 1, #Feed.BAGS, 1)
end

local function finite(v: any): boolean
	return type(v) == "number" and v == v and math.abs(v) ~= math.huge
end

-- A saved mix without anything invalid, never more than `capacity` in all.
function Feed.cleanMix(raw: any, capacity: number): Mix?
	if type(raw) ~= "table" then
		return nil
	end
	local out: Mix = {}
	local room = capacity
	for _, bag in Feed.BAGS do
		local n = raw[bag.id]
		if finite(n) and n > 0 and room > 0 then
			out[bag.id] = math.min(n, room)
			room -= out[bag.id]
		end
	end
	return if next(out) then out else nil
end

-------------------------------------------------------------------------------
-- A player's bags. data.inventory counts them, the opened one included, and
-- data.feedOpen[id] is what is left in the opened one (nil: all still sewn shut).
-------------------------------------------------------------------------------
function Feed.cleanOpen(raw: any, inventory: { [string]: number }): Mix
	local out: Mix = {}
	if type(raw) == "table" then
		for id, bag in Feed.BAGS_BY_ID do
			local n = raw[id]
			if finite(n) and n > 0 and n <= bag.units and (inventory[id] or 0) > 0 then
				out[id] = n
			end
		end
	end
	return out
end

-- Puts loose feed back into bags, as when its trough is packed up.
function Feed.giveBack(data: any, mix: Mix?)
	for id, n in mix or {} :: Mix do
		local size = Feed.BAGS_BY_ID[id].units
		local count = data.inventory[id] or 0
		local open = data.feedOpen[id]
		local units = n + (if open then (count - 1) * size + open else count * size)
		local bagsNow = math.ceil(units / size - 1e-6)
		local rest = units - (bagsNow - 1) * size
		data.inventory[id] = bagsNow
		data.feedOpen[id] = if rest < size - 1e-6 then rest else nil
	end
end

return Feed
