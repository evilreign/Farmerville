--!strict
-- Every item that can be bought in Farmerville.
--
-- Categories:
--   Fence       placed as straight runs inside a plot; joined runs make enclosures
--   Water       placeable water containers (no rarity: bigger / more efficient costs more)
--   Feeder      placeable food containers
--   Food        consumable food, kept in the inventory (not placed)
--   Landscaping placeable paths, hedges, walls and plants (Builder's Yard)
--   Decoration  placeable flair; sold in the rotating shop and in crates
--
-- size is the item's bounding box in studs (X = width, Y = height, Z = depth)
-- when placed with no rotation. Models are built to fit inside it, with the
-- model pivot at the bottom centre.

local Catalog = {}

export type Item = {
	id: string,
	name: string,
	category: "Fence" | "Water" | "Feeder" | "Food" | "Landscaping" | "Decoration",
	theme: string?, -- decorations only: which crate category it belongs to
	rarity: string?, -- nil for water containers
	price: number,
	placeable: boolean,
	size: Vector3,
	description: string,
	stats: { [string]: any }?,
}

local items: { Item } = {}
local byId: { [string]: Item } = {}

local function add(item: Item)
	assert(not byId[item.id], "duplicate item id " .. item.id)
	table.insert(items, item)
	byId[item.id] = item
end

---------------------------------------------------------------------------
-- Fences: price is per 8-stud section. Higher tiers are for rarer animals.
-- An enclosure's tier is the lowest tier of any section in it.
---------------------------------------------------------------------------
Catalog.FENCE_SECTION_LENGTH = 8

local fences = {
	{ "fence_t1", "Split-Rail Fence", "Common", 25, 5, "Rough-hewn oak rails. Holds Common animals." },
	{ "fence_t2", "Painted Picket Fence", "Uncommon", 60, 5, "Crisp white pickets with a cap rail. Holds up to Uncommon animals." },
	{ "fence_t3", "Fieldstone & Timber Wall", "Rare", 150, 6, "Mortared fieldstone base with timber rails. Holds up to Rare animals." },
	{ "fence_t4", "Wrought Iron Fence", "Epic", 400, 7, "Forged iron bars with stone pillars. Holds up to Epic animals." },
	{ "fence_t5", "Gilded Royal Fence", "Legendary", 1000, 8, "Marble pillars and gold-trimmed ironwork. Holds up to Legendary animals." },
	{ "fence_t6", "Starlight Crystal Fence", "Mythic", 2500, 9, "Glowing crystal pylons joined by light. Holds any animal." },
}
for i, f in fences do
	add({
		id = f[1],
		name = f[2],
		category = "Fence",
		rarity = f[3],
		price = f[4],
		placeable = true,
		size = Vector3.new(Catalog.FENCE_SECTION_LENGTH, f[5], 1.2),
		description = f[6],
		stats = { tier = i, supportsRarity = f[3], height = f[5] },
	})
end

---------------------------------------------------------------------------
-- Water containers: capacity is how much water it holds; efficiency is a
-- multiplier on how long that water lasts for animals.
---------------------------------------------------------------------------
local water = {
	{ "water_bucket", "Wooden Water Bucket", 150, Vector3.new(3, 3, 3), 25, 1.0, "A banded oak bucket. Small but handy." },
	{ "water_trough_small", "Timber Water Trough", 600, Vector3.new(8, 3, 4), 80, 1.0, "A plank trough for a small pen." },
	{ "water_trough_stone", "Stone Water Trough", 1800, Vector3.new(12, 4, 5), 200, 1.1, "Carved granite. Keeps water cool and clean." },
	{ "water_rain_barrel", "Rain Barrel Collector", 3500, Vector3.new(5, 8, 5), 150, 1.3, "Gutter-fed barrel that tops itself up." },
	{ "water_auto", "Copper Auto-Waterer", 8000, Vector3.new(6, 6, 6), 300, 1.5, "Float-valve bowls that refill as animals drink." },
	{ "water_pump", "Windmill Well Pump", 25000, Vector3.new(12, 30, 12), 800, 1.75, "A tall windmill that pumps groundwater into a tank." },
	{ "water_spring", "Spring Reservoir", 75000, Vector3.new(16, 7, 16), 2000, 2.0, "A stone-lined spring pool. Never runs dry for long." },
}
for _, w in water do
	add({
		id = w[1],
		name = w[2],
		category = "Water",
		rarity = nil,
		price = w[3],
		placeable = true,
		size = w[4],
		description = w[7],
		stats = { capacity = w[5], efficiency = w[6] },
	})
end

---------------------------------------------------------------------------
-- Feeders: placeable containers that hold food.
---------------------------------------------------------------------------
local feeders = {
	{ "feeder_pail", "Feed Pail", "Common", 120, Vector3.new(3, 3, 3), 20, "A tin pail for scattering feed." },
	{ "feeder_trough", "Wooden Feed Trough", "Common", 500, Vector3.new(8, 3, 3), 60, "A long V-trough on legs." },
	{ "feeder_hayrack", "Hay Rack", "Uncommon", 1500, Vector3.new(8, 7, 4), 120, "Slatted rack piled with hay." },
	{ "feeder_hopper", "Grain Hopper", "Rare", 5000, Vector3.new(6, 10, 6), 300, "Gravity-fed hopper on a timber stand." },
	{ "feeder_auto", "Automatic Feeder", "Epic", 15000, Vector3.new(8, 9, 8), 700, "Clockwork dispenser that portions meals." },
	{ "feeder_banquet", "Golden Banquet Trough", "Legendary", 50000, Vector3.new(14, 5, 6), 1500, "A gilded trough fit for prize animals." },
}
for _, f in feeders do
	add({
		id = f[1],
		name = f[2],
		category = "Feeder",
		rarity = f[3],
		price = f[4],
		placeable = true,
		size = f[5],
		description = f[7],
		stats = { capacity = f[6] },
	})
end

---------------------------------------------------------------------------
-- Food: bought by rarity. Rarer animals will need rarer food.
-- Price is per portion; shops sell portions in packs.
---------------------------------------------------------------------------
local foods = {
	{ "food_common", "Basic Grain Mix", "Common", 10, "Oats, corn and barley. Feeds Common animals." },
	{ "food_uncommon", "Hearty Hay Bundle", "Uncommon", 30, "Sweet meadow hay with clover. Feeds up to Uncommon animals." },
	{ "food_rare", "Premium Pellets", "Rare", 90, "Balanced pellets with minerals. Feeds up to Rare animals." },
	{ "food_epic", "Gourmet Harvest Medley", "Epic", 280, "Apples, carrots and honeyed grains. Feeds up to Epic animals." },
	{ "food_legendary", "Golden Harvest Feast", "Legendary", 900, "Golden wheat and orchard fruit. Feeds up to Legendary animals." },
	{ "food_mythic", "Starfruit Ambrosia", "Mythic", 3000, "Shimmering fruit from beyond the meadow. Feeds any animal." },
}
for _, f in foods do
	add({
		id = f[1],
		name = f[2],
		category = "Food",
		rarity = f[3],
		price = f[4],
		placeable = false,
		size = Vector3.new(2, 2, 2),
		description = f[5],
		stats = { foodTier = f[3] },
	})
end

---------------------------------------------------------------------------
-- Landscaping (Builder's Yard): always in stock.
---------------------------------------------------------------------------
local landscaping = {
	{ "land_path_cobble", "Cobblestone Path Tile", 40, Vector3.new(8, 0.4, 8), "An 8x8 patch of rounded cobbles." },
	{ "land_path_gravel", "Gravel Path Tile", 25, Vector3.new(8, 0.3, 8), "Crunchy pea gravel with a timber edge." },
	{ "land_path_flagstone", "Flagstone Steps", 60, Vector3.new(8, 0.4, 8), "Irregular slate stepping stones in grass." },
	{ "land_path_boardwalk", "Boardwalk Tile", 75, Vector3.new(8, 0.8, 8), "Weathered planks on low joists." },
	{ "land_hedge", "Boxwood Hedge", 120, Vector3.new(8, 4, 3), "A neatly clipped low hedge." },
	{ "land_hedge_tall", "Tall Privet Hedge", 220, Vector3.new(8, 9, 3.5), "A dense, tall hedge for privacy." },
	{ "land_stone_wall", "Dry Stone Wall", 260, Vector3.new(8, 4, 2.5), "Stacked fieldstone, decorative only." },
	{ "land_gravel_yard", "Gravel Yard", 300, Vector3.new(16, 0.3, 16), "A large gravel pad for work areas." },
	{ "land_grass_mound", "Grass Mound", 200, Vector3.new(12, 3, 12), "A gentle grassy hillock." },
	{ "land_flower_bed", "Raised Flower Bed", 350, Vector3.new(8, 2.5, 4), "Timber bed bursting with flowers." },
	{ "land_planter", "Planter Box", 180, Vector3.new(4, 3, 4), "A square planter with a shrub." },
	{ "land_tree_oak", "Young Oak Tree", 600, Vector3.new(14, 22, 14), "A sturdy oak with a full canopy." },
	{ "land_tree_birch", "Silver Birch", 700, Vector3.new(10, 26, 10), "A slender white-barked birch." },
	{ "land_tree_pine", "Scots Pine", 650, Vector3.new(10, 30, 10), "A tall evergreen pine." },
	{ "land_pond", "Small Pond", 2500, Vector3.new(16, 1.5, 12), "A reed-fringed pond with lily pads." },
	{ "land_shed", "Garden Shed", 4000, Vector3.new(10, 11, 8), "A timber shed with a shingle roof." },
}
for _, l in landscaping do
	add({
		id = l[1],
		name = l[2],
		category = "Landscaping",
		rarity = "Common",
		price = l[3],
		placeable = true,
		size = l[4],
		description = l[5],
	})
end

---------------------------------------------------------------------------
-- Decorations, grouped into crate themes.
---------------------------------------------------------------------------
Catalog.DECORATION_THEMES = { "Garden", "Rustic", "Lighting", "Water", "Leisure", "Whimsy" }

local decorations = {
	-- Garden
	{ "deco_flowerpot", "Terracotta Flower Pot", "Garden", "Common", 200, Vector3.new(3, 3, 3), "A glazed pot of geraniums." },
	{ "deco_gnome", "Garden Gnome", "Garden", "Common", 300, Vector3.new(2, 3, 2), "A cheerful gnome with a red cap." },
	{ "deco_birdhouse", "Painted Birdhouse", "Garden", "Uncommon", 800, Vector3.new(3, 8, 3), "A little cottage on a post." },
	{ "deco_topiary", "Topiary Spiral", "Garden", "Uncommon", 1100, Vector3.new(4, 9, 4), "A boxwood clipped into a spiral." },
	{ "deco_rose_arch", "Rose Arbor Arch", "Garden", "Rare", 3000, Vector3.new(8, 11, 4), "A white arch climbing with roses." },
	{ "deco_sundial", "Bronze Sundial", "Garden", "Rare", 2400, Vector3.new(4, 4, 4), "A bronze dial on a stone plinth." },
	{ "deco_greenhouse", "Victorian Greenhouse", "Garden", "Epic", 9500, Vector3.new(14, 13, 10), "Glass panes, white iron and potted plants." },
	{ "deco_cherry_tree", "Cherry Blossom Tree", "Garden", "Legendary", 32000, Vector3.new(18, 20, 18), "Drifting pink blossom all year round." },
	{ "deco_eternal_bloom", "Eternal Bloom Tree", "Garden", "Mythic", 120000, Vector3.new(20, 24, 20), "A tree of glowing petals that never fall." },
	-- Rustic
	{ "deco_hay_bale", "Hay Bale Stack", "Rustic", "Common", 180, Vector3.new(6, 4, 4), "Golden bales tied with twine." },
	{ "deco_barrel", "Oak Barrel", "Rustic", "Common", 220, Vector3.new(3, 4, 3), "An iron-banded cask." },
	{ "deco_milk_cans", "Milk Churns", "Rustic", "Common", 260, Vector3.new(4, 3, 3), "A trio of steel churns." },
	{ "deco_wheelbarrow", "Wheelbarrow", "Rustic", "Uncommon", 700, Vector3.new(3, 3, 6), "A timber barrow full of soil." },
	{ "deco_wagon_wheel", "Wagon Wheel Display", "Rustic", "Uncommon", 900, Vector3.new(5, 6, 3), "Old wheels leaning on a post." },
	{ "deco_hay_wagon", "Hay Wagon", "Rustic", "Rare", 3500, Vector3.new(8, 7, 14), "A four-wheeled cart loaded with hay." },
	{ "deco_scarecrow", "Scarecrow", "Rustic", "Rare", 2600, Vector3.new(5, 9, 2), "Straw stuffed and dapper." },
	{ "deco_windmill", "Farm Windmill", "Rustic", "Epic", 11000, Vector3.new(12, 26, 12), "A miniature stone windmill with turning sails." },
	{ "deco_water_wheel", "Mill Water Wheel", "Rustic", "Legendary", 36000, Vector3.new(10, 16, 16), "A turning wheel feeding a stone millrace." },
	{ "deco_golden_carriage", "Golden Harvest Carriage", "Rustic", "Mythic", 140000, Vector3.new(10, 12, 18), "A gilded carriage overflowing with golden wheat." },
	-- Lighting
	{ "deco_lantern_post", "Lantern Post", "Lighting", "Common", 250, Vector3.new(2, 7, 3), "A crook post with a hanging lantern." },
	{ "deco_torch", "Garden Torch", "Lighting", "Common", 150, Vector3.new(1, 5, 1), "A bamboo torch with a warm flame." },
	{ "deco_string_lights", "String Light Poles", "Lighting", "Uncommon", 900, Vector3.new(16, 10, 1), "Festoon bulbs strung between posts." },
	{ "deco_lamp_post", "Victorian Lamp Post", "Lighting", "Uncommon", 1200, Vector3.new(3, 13, 3), "Cast iron with a glass lantern head." },
	{ "deco_fire_pit", "Stone Fire Pit", "Lighting", "Rare", 2800, Vector3.new(7, 3, 7), "Crackling logs ringed by stones." },
	{ "deco_lantern_arch", "Paper Lantern Arch", "Lighting", "Epic", 8500, Vector3.new(12, 12, 4), "Glowing paper lanterns on a timber arch." },
	{ "deco_crystal_lamp", "Crystal Lamp", "Lighting", "Legendary", 28000, Vector3.new(4, 12, 4), "A floating crystal casting soft light." },
	{ "deco_aurora_beacon", "Aurora Beacon", "Lighting", "Mythic", 110000, Vector3.new(8, 22, 8), "A spire that paints the sky with colour." },
	-- Water
	{ "deco_birdbath", "Stone Birdbath", "Water", "Common", 300, Vector3.new(3, 4, 3), "A carved bowl on a fluted column." },
	{ "deco_hand_pump", "Hand Water Pump", "Water", "Common", 350, Vector3.new(3, 5, 4), "A cast iron pump over a tub." },
	{ "deco_wishing_well", "Wishing Well", "Water", "Uncommon", 1100, Vector3.new(7, 11, 7), "Stone well with a shingled roof and bucket." },
	{ "deco_rain_chain", "Rain Chain Basin", "Water", "Uncommon", 800, Vector3.new(3, 9, 3), "Copper cups chiming into a basin." },
	{ "deco_koi_pond", "Koi Pond", "Water", "Rare", 4000, Vector3.new(14, 2, 10), "Stone-edged pond with lilies and koi." },
	{ "deco_tiered_fountain", "Tiered Fountain", "Water", "Epic", 12000, Vector3.new(10, 10, 10), "Three marble tiers of falling water." },
	{ "deco_waterfall", "Rock Waterfall", "Water", "Legendary", 38000, Vector3.new(14, 14, 12), "A mossy rock cascade into a pool." },
	{ "deco_moonwell", "Moonlit Spring", "Water", "Mythic", 130000, Vector3.new(12, 8, 12), "A silver pool that glows under any sky." },
	-- Leisure
	{ "deco_bench", "Park Bench", "Leisure", "Common", 250, Vector3.new(6, 4, 3), "Slatted oak bench with iron arms." },
	{ "deco_picnic_table", "Picnic Table", "Leisure", "Common", 400, Vector3.new(7, 3, 6), "A sturdy table with gingham cloth." },
	{ "deco_hammock", "Hammock", "Leisure", "Uncommon", 1000, Vector3.new(12, 6, 4), "A rope hammock on timber posts." },
	{ "deco_porch_swing", "Porch Swing", "Leisure", "Uncommon", 1200, Vector3.new(8, 9, 5), "A swing bench on an A-frame." },
	{ "deco_gazebo", "Garden Gazebo", "Leisure", "Rare", 4000, Vector3.new(14, 14, 14), "An octagonal timber gazebo." },
	{ "deco_pergola", "Vine Pergola", "Leisure", "Epic", 9000, Vector3.new(14, 11, 10), "Beams draped with flowering wisteria." },
	{ "deco_bandstand", "Bandstand", "Leisure", "Legendary", 30000, Vector3.new(18, 16, 18), "A grand painted bandstand with a domed roof." },
	{ "deco_floating_isle", "Floating Garden Isle", "Leisure", "Mythic", 125000, Vector3.new(14, 20, 14), "A drifting island of grass, flowers and a tiny tree." },
	-- Whimsy
	{ "deco_mushroom_ring", "Mushroom Ring", "Whimsy", "Common", 200, Vector3.new(6, 2, 6), "A fairy ring of spotted toadstools." },
	{ "deco_weathervane", "Rooster Weathervane", "Whimsy", "Common", 280, Vector3.new(3, 9, 3), "A copper rooster atop a post." },
	{ "deco_signpost", "Village Signpost", "Whimsy", "Uncommon", 700, Vector3.new(4, 9, 4), "Arrows pointing to faraway places." },
	{ "deco_beehives", "Beehives", "Whimsy", "Uncommon", 1000, Vector3.new(7, 4, 3), "A pair of painted hives on a stand." },
	{ "deco_fairy_house", "Fairy Mushroom House", "Whimsy", "Rare", 3200, Vector3.new(6, 8, 6), "A giant toadstool with a tiny door." },
	{ "deco_hot_air_balloon", "Tethered Hot Air Balloon", "Whimsy", "Epic", 12000, Vector3.new(14, 34, 14), "A striped balloon bobbing on its ropes." },
	{ "deco_dragon_topiary", "Dragon Topiary", "Whimsy", "Legendary", 34000, Vector3.new(16, 14, 8), "A hedge sculpted into a sleeping dragon." },
	{ "deco_rainbow_arch", "Rainbow Arch", "Whimsy", "Mythic", 150000, Vector3.new(24, 14, 4), "A shimmering rainbow you can walk under." },
}
for _, d in decorations do
	add({
		id = d[1],
		name = d[2],
		category = "Decoration",
		theme = d[3],
		rarity = d[4],
		price = d[5],
		placeable = true,
		size = d[6],
		description = d[7],
	})
end

---------------------------------------------------------------------------
-- Crates: sold by the decoration shop. Opening one rolls a rarity, then a
-- random decoration of that rarity from the crate's theme(s).
-- rarityBoost multiplies the crate weight of each rarity above Common by
-- boost^(order - 1), so a boost above 1 makes rare rolls more likely.
---------------------------------------------------------------------------
export type Crate = {
	id: string,
	name: string,
	themes: { string },
	price: number,
	rarityBoost: number,
	color: Color3,
	description: string,
}

Catalog.CRATES = {
	{ id = "crate_garden", name = "Garden Crate", themes = { "Garden" }, price = 1500, rarityBoost = 1, color = Color3.fromRGB(120, 180, 90), description = "Pots, topiary, arches and blossom trees." },
	{ id = "crate_rustic", name = "Rustic Crate", themes = { "Rustic" }, price = 1500, rarityBoost = 1, color = Color3.fromRGB(176, 124, 72), description = "Barrels, wagons, windmills and farmyard charm." },
	{ id = "crate_lighting", name = "Lighting Crate", themes = { "Lighting" }, price = 2000, rarityBoost = 1, color = Color3.fromRGB(250, 196, 92), description = "Lanterns, lamps, fire pits and glowing wonders." },
	{ id = "crate_water", name = "Water Feature Crate", themes = { "Water" }, price = 2500, rarityBoost = 1, color = Color3.fromRGB(86, 168, 220), description = "Birdbaths, wells, ponds and fountains." },
	{ id = "crate_leisure", name = "Leisure Crate", themes = { "Leisure" }, price = 2000, rarityBoost = 1, color = Color3.fromRGB(214, 120, 96), description = "Benches, swings, gazebos and bandstands." },
	{ id = "crate_whimsy", name = "Whimsy Crate", themes = { "Whimsy" }, price = 3000, rarityBoost = 1, color = Color3.fromRGB(190, 120, 230), description = "Fairy houses, balloons, topiary dragons and rainbows." },
	{ id = "crate_grand", name = "Grand Festival Crate", themes = Catalog.DECORATION_THEMES, price = 15000, rarityBoost = 1.8, color = Color3.fromRGB(255, 210, 110), description = "Any theme, with much better odds of rare finds." },
} :: { Crate }

local cratesById: { [string]: Crate } = {}
for _, c in Catalog.CRATES do
	cratesById[c.id] = c
end
Catalog.CRATES_BY_ID = cratesById

Catalog.ITEMS = items
Catalog.BY_ID = byId

function Catalog.get(id: string): Item?
	return byId[id]
end

function Catalog.byCategory(category: string): { Item }
	local out = {}
	for _, item in items do
		if item.category == category then
			table.insert(out, item)
		end
	end
	return out
end

-- The rotating decoration shop restocks every ROTATION_SECONDS. Every server
-- picks the same stock because the pick is seeded by the time window.
Catalog.ROTATION_SECONDS = 30 * 60
Catalog.ROTATION_SLOTS = 8

return Catalog
