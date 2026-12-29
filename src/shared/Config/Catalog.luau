--!strict
-- Every item that can be bought in Farmerville.
--
-- Categories:
--   Fence       placed as straight runs inside a plot; joined runs make enclosures
--   Water       placeable troughs (no rarity: bigger costs more)
--   FoodTrough  placeable troughs for animal feed (the same six as for water)
--   Food        bags of animal feed, held in the hand and poured into a food trough
--   Landscaping placeable paths, hedges, walls and plants
--   Decoration  placeable flair
-- Landscaping and decorations only come out of Diana's crates (CRATES below).
--
-- size is the item's bounding box in studs (X = width, Y = height, Z = depth)
-- when placed with no rotation. Models are built to fit inside it, with the
-- model pivot at the bottom centre.

local OpenZones = require(script.Parent.Parent.OpenZones)
local Feed = require(script.Parent.Feed)
local Rarity = require(script.Parent.Rarity)
local Water = require(script.Parent.Water)

local Catalog = {}

export type Item = {
	id: string,
	name: string,
	category: "Fence" | "Water" | "FoodTrough" | "Food" | "Landscaping" | "Decoration",
	theme: string?, -- landscaping and decorations: the crate it comes out of
	grandOnly: boolean?, -- only the Grand Festival Crate has it, not its theme's own crate
	rarity: string?, -- nil for troughs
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
-- An enclosure is as strong as the weakest section an animal can leave it through
-- (FarmPens). Which one an animal needs is Catalog.fenceFor. Fences can't be sold, so a
-- price is only what a pen costs. Set against the coins in hand (not only the income) of a
-- player who catches the first animal that needs that fence, in Zone 3, 5, 7, 9 and 11:
-- 8 sections, a 16 x 16 stud pen for one or two animals, cost about what they have then, or
-- a few minutes more. The last three are for Zones 13, 15 and 17 (World 2's 4, 6 and 8): 8 sections
-- cost about as much as the tickets on the way there (tests/rarity_fences). The second fence stays close to the first (owner's request).
---------------------------------------------------------------------------
Catalog.FENCE_SECTION_LENGTH = 8
-- The best fence, for any animal, before the ones past Mythic (FarmAnimalService, tierOf).
Catalog.OLD_BEST_FENCE = 6

local fences = {
	{ "fence_t1", "Split-Rail Fence", "Common", 25, 5, "Simple, sturdy wooden rails. Holds Common animals." },
	{ "fence_t2", "Painted Picket Fence", "Uncommon", 100, 5, "A cheerful white picket fence. Holds Common and Uncommon animals." },
	{ "fence_t3", "Fieldstone & Timber Wall", "Rare", 12000, 6, "Big stones with strong wooden rails. Holds animals up to Rare." },
	{ "fence_t4", "Wrought Iron Fence", "Epic", 100000, 7, "Tough iron bars between stone posts. Holds animals up to Epic." },
	{ "fence_t5", "Gilded Royal Fence", "Legendary", 1000000, 8, "Marble posts and shiny gold. Fancy! Holds animals up to Legendary." },
	{ "fence_t6", "Starlight Crystal Fence", "Mythic", 10000000, 9, "Glowing crystals joined by beams of light. Holds animals up to Mythic." },
	{ "fence_t7", "Glowcap Grove Fence", "Exotic", 40000000, 9, "Twisty roots under big glowing mushrooms. Holds animals up to Exotic." },
	{ "fence_t8", "Amber Tusk Fence", "Ancient", 150000000, 10, "Mammoth tusks and big blocks of glowing amber. Holds animals up to Ancient." },
	{ "fence_t9", "Eternal Sun Fence", "Divine", 600000000, 10, "Black stone and gold, with a sun in every piece. Holds any animal." },
}

-- " Zones 1 to 6.", for the zones that players can get to; "" for a fence whose animals aren't there yet.
local function fenceZones(tier: number): string
	if tier == #fences or not Feed.isNeeded(tier) then
		return ""
	end
	local last = Feed.lastZone(tier)
	local world = OpenZones.worldOf(last)
	return if world > 1 then " Every zone up to " .. OpenZones.label(last) .. "." elseif last > 2 then " Zones 1 to " .. last .. "." else " Zones 1 and " .. last .. "."
end

for i, f in fences do
	add({
		id = f[1],
		name = f[2],
		category = "Fence",
		rarity = f[3],
		price = f[4],
		placeable = true,
		size = Vector3.new(Catalog.FENCE_SECTION_LENGTH, f[5], 1.2),
		-- Which zones those are goes by Feed, like all that has to do with an animal's rarity.
		description = f[6] .. fenceZones(i),
		stats = { tier = i, supportsRarity = f[3], height = f[5] },
	})
end

---------------------------------------------------------------------------
-- Troughs: defined in Config/Water.luau and Config/Feed.luau with the rest of
-- the water and food systems.
---------------------------------------------------------------------------
for category, troughs in { Water = Water.TROUGHS, FoodTrough = Feed.TROUGHS } do
	for _, t in troughs do
		add({
			id = t.id,
			name = t.name,
			category = category :: any,
			rarity = nil,
			price = t.price,
			placeable = true,
			size = t.size,
			description = t.description,
			stats = { capacity = t.capacity },
		})
	end
end

---------------------------------------------------------------------------
-- Animal feed: one bag per rarity, also in Config/Feed.luau.
---------------------------------------------------------------------------
for _, bag in Feed.BAGS do
	add({
		id = bag.id,
		name = bag.name,
		category = "Food",
		rarity = bag.rarity,
		price = bag.price,
		placeable = false,
		size = Vector3.new(1.7, 2.5, 0.9),
		description = bag.description,
		stats = { units = bag.units },
	})
end

---------------------------------------------------------------------------
-- Landscaping: paths, hedges and trees.
-- { id, name, theme, rarity, price, size, description }
---------------------------------------------------------------------------
local landscaping = {
	-- Path Crate
	{ "path_dirt", "Trodden Dirt Path", "Paths", "Common", 20, Vector3.new(8, 0.4, 8), "Packed earth that runs on from tile to tile." },
	{ "land_path_gravel", "Gravel Path Tile", "Paths", "Common", 25, Vector3.new(8, 0.3, 8), "Crunchy crushed stone, raked flat." },
	{ "land_path_cobble", "Cobblestone Path Tile", "Paths", "Common", 40, Vector3.new(8, 0.4, 8), "A patch of smooth, round cobblestones." },
	{ "land_gravel_yard", "Gravel Yard", "Paths", "Common", 300, Vector3.new(16, 0.3, 16), "A large gravel pad for work areas." },
	{ "land_path_flagstone", "Flagstone Steps", "Paths", "Uncommon", 60, Vector3.new(8, 0.4, 8), "Irregular slate stepping stones in grass." },
	{ "land_path_boardwalk", "Boardwalk Tile", "Paths", "Uncommon", 75, Vector3.new(8, 0.8, 8), "Weathered planks, level with the ground." },
	{ "path_brick", "Herringbone Brick Path", "Paths", "Uncommon", 90, Vector3.new(8, 0.4, 8), "Warm red bricks laid zigzag." },
	{ "path_log", "Log Slice Path", "Paths", "Rare", 240, Vector3.new(8, 0.4, 8), "Split logs laid flat in bark." },
	{ "path_mosaic", "Sunflower Mosaic", "Paths", "Rare", 320, Vector3.new(8, 0.4, 8), "Sunflowers laid in little painted tiles." },
	{ "path_brook", "Koi Brook Path", "Paths", "Epic", 1200, Vector3.new(8, 0.4, 8), "Stepping stones in a brook where koi swim." },
	{ "path_cogs", "Golden Clockwork Path", "Paths", "Legendary", 5000, Vector3.new(8, 0.4, 8), "Golden bricks round turning cogs that race when you step on them." },
	{ "path_dragon", "Dragon Scale Path", "Paths", "Mythic", 15000, Vector3.new(8, 0.4, 8), "Dragon scales over glowing embers. They rise and flare under your feet." },
	-- Fossilized Vault: a crate that isn't there yet (HELD_BACK)
	{ "land_dino_stones", "Dino Footprint Stepping Stones", "Fossils", "Legendary", 40000, Vector3.new(8, 0.6, 8), "Dinosaur footprints in stone. They slowly melt and harden again with the prints of another dinosaur." },
	-- Garden Crate
	{ "land_hedge", "Boxwood Hedge", "Garden", "Common", 120, Vector3.new(8, 4, 3), "A neatly clipped low hedge." },
	{ "land_stone_wall", "Dry Stone Wall", "Garden", "Common", 260, Vector3.new(8, 4, 2.5), "Stacked fieldstone, decorative only." },
	{ "land_planter", "Planter Box", "Garden", "Common", 180, Vector3.new(4, 3, 4), "A square planter with a shrub." },
	{ "land_hedge_tall", "Tall Privet Hedge", "Garden", "Uncommon", 220, Vector3.new(8, 9, 3.5), "A dense, tall hedge for privacy." },
	{ "land_flower_bed", "Raised Flower Bed", "Garden", "Uncommon", 350, Vector3.new(8, 2.5, 4), "Timber bed bursting with flowers." },
	{ "land_tree_oak", "Young Oak Tree", "Garden", "Uncommon", 600, Vector3.new(14, 22, 14), "A sturdy oak with a full canopy." },
	{ "land_tree_pine", "Scots Pine", "Garden", "Uncommon", 650, Vector3.new(10, 30, 10), "A tall evergreen pine." },
	{ "land_tree_birch", "Silver Birch", "Garden", "Uncommon", 700, Vector3.new(10, 26, 10), "A slender white-barked birch." },
	{ "land_shed", "Garden Shed", "Garden", "Rare", 4000, Vector3.new(10, 11, 8), "A timber shed with a shingle roof." },
	-- Water Feature Crate
	{ "land_pond", "Small Pond", "Water", "Uncommon", 2500, Vector3.new(16, 1.5, 12), "A reed-fringed pond with lily pads." },
}
for _, l in landscaping do
	add({
		id = l[1],
		name = l[2],
		category = "Landscaping",
		theme = l[3],
		rarity = l[4],
		price = l[5],
		placeable = true,
		size = l[6],
		description = l[7],
	})
end

---------------------------------------------------------------------------
-- Decorations, grouped into crate themes.
---------------------------------------------------------------------------
-- Too grand for their own theme's crate, whose one 1% find is its animated rare.
local GRAND_ONLY = { deco_grand_oak = true, deco_aurora_beacon = true, deco_moonwell = true }

Catalog.DECORATION_THEMES = { "Garden", "Rustic", "Lighting", "Water", "Leisure", "Whimsy" }

local decorations = {
	-- Garden
	{ "deco_flowerpot", "Terracotta Flower Pot", "Garden", "Common", 200, Vector3.new(3, 3, 3), "A glazed pot of geraniums." },
	{ "deco_gnome", "Garden Gnome", "Garden", "Common", 300, Vector3.new(2, 3, 2), "A cheerful gnome with a red cap." },
	{ "deco_birdhouse", "Painted Birdhouse", "Garden", "Uncommon", 800, Vector3.new(3, 8, 3), "A little cottage on a post." },
	{ "deco_topiary", "Topiary Spiral", "Garden", "Uncommon", 1100, Vector3.new(4, 9, 4), "A boxwood clipped into a spiral." },
	{ "deco_rose_arch", "Rose Arbor Arch", "Garden", "Rare", 3000, Vector3.new(8, 11, 4), "A white arch climbing with roses." },
	{ "deco_sundial", "Bronze Sundial", "Garden", "Rare", 2400, Vector3.new(4, 6, 4), "A bronze dial on a stone plinth." },
	{ "deco_greenhouse", "Victorian Greenhouse", "Garden", "Epic", 9500, Vector3.new(14, 13.5, 10), "Glass panes, white iron and potted plants." },
	{ "deco_golden_maple", "Golden Maple", "Garden", "Legendary", 32000, Vector3.new(18, 22, 18), "A painted autumn tree in warm gold and amber." },
	{ "deco_grand_oak", "Grand Old Oak", "Garden", "Mythic", 120000, Vector3.new(24, 30, 24), "A huge storybook oak that crowns any farm." },
	{ "deco_spirit_tree", "Spirit Tree", "Garden", "Mythic", 130000, Vector3.new(16, 20, 16), "A face asleep in the bark. Light climbs its roots, its eyes open, and spirits and petals circle it." },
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
	{ "deco_storm_cage", "Caged Lightning Storm", "Lighting", "Mythic", 125000, Vector3.new(8, 14, 8), "A real thunderstorm behind bars. Sometimes it gathers itself for one big bolt." },
	-- Water
	{ "deco_hand_pump", "Hand Water Pump", "Water", "Common", 350, Vector3.new(3, 5, 4), "A cast iron pump over a tub." },
	{ "deco_birdbath", "Stone Birdbath", "Water", "Uncommon", 900, Vector3.new(3, 4, 3), "A carved bowl on a fluted column." },
	{ "deco_wishing_well", "Wishing Well", "Water", "Uncommon", 1100, Vector3.new(7, 11, 7), "Stone well with a shingled roof and bucket." },
	{ "deco_rain_chain", "Rain Chain Basin", "Water", "Uncommon", 800, Vector3.new(3, 9, 3), "Copper cups chiming into a basin." },
	{ "deco_frog_pond", "Frog Pond", "Water", "Rare", 3800, Vector3.new(12, 3, 10), "Frogs on lily pads that croak, hop and dive." },
	{ "deco_koi_pond", "Koi Pond", "Water", "Rare", 4000, Vector3.new(14, 2, 10), "Stone-edged pond with lilies and koi." },
	{ "deco_tiered_fountain", "Tiered Fountain", "Water", "Epic", 12000, Vector3.new(10, 10, 10), "Three marble tiers of falling water." },
	{ "deco_waterfall", "Rock Waterfall", "Water", "Legendary", 38000, Vector3.new(14, 14, 12), "A mossy rock cascade into a pool." },
	{ "deco_moonwell", "Moonlit Spring", "Water", "Mythic", 130000, Vector3.new(12, 8, 12), "A silver pool that glows under any sky." },
	{ "deco_rainbow_koi", "Rainbow Koi Pond", "Water", "Mythic", 135000, Vector3.new(16, 6, 16), "Shimmering koi in every color. Now and then they all leap at once in a rainbow." },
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
		grandOnly = GRAND_ONLY[d[1]],
	})
end

---------------------------------------------------------------------------
-- Crates: all that Diana sells. Opening one rolls a rarity, then one of the
-- crate's items of that rarity, each as likely as the next, and gives one of it.
---------------------------------------------------------------------------
export type Crate = {
	id: string,
	name: string,
	themes: { string },
	price: number,
	stockChance: number, -- percent of the restocks that Diana has it; the dearer, the less often
	stockMax: number, -- and then 1 to this many of it for each player
	chances: { [string]: number }?, -- percent by rarity, instead of Rarity's crateWeight
	decorationsOnly: boolean?, -- no landscaping
	color: Color3,
	description: string,
}

-- Each costs about four times the one before, up to the Grand one: some 15 minutes of what a
-- player earns by the time they get to it (docs/CRATES.md).
Catalog.CRATES = {
	{ id = "crate_path", name = "Path Crate", themes = { "Paths" }, price = 5000, stockChance = 95, stockMax = 3, color = Color3.fromRGB(196, 158, 108), description = "Paths of every kind, from dirt to dragon scales." },
	{ id = "crate_garden", name = "Garden Crate", themes = { "Garden" }, price = 20000, stockChance = 85, stockMax = 3, color = Color3.fromRGB(120, 180, 90), description = "Hedges, trees, pots, topiary and arches." },
	{ id = "crate_lighting", name = "Lights Crate", themes = { "Lighting" }, price = 1000000, stockChance = 55, stockMax = 2, color = Color3.fromRGB(250, 196, 92), description = "Lanterns, lamps, fire pits and glowing wonders." },
	{ id = "crate_rustic", name = "Rustic Crate", themes = { "Rustic" }, price = 75000, stockChance = 75, stockMax = 2, color = Color3.fromRGB(176, 124, 72), description = "Barrels, wagons, windmills and farmyard charm." },
	{ id = "crate_water", name = "Water Feature Crate", themes = { "Water" }, price = 4000000, stockChance = 45, stockMax = 1, color = Color3.fromRGB(86, 168, 220), description = "Birdbaths, wells, ponds and fountains." },
	{ id = "crate_leisure", name = "Leisure Crate", themes = { "Leisure" }, price = 250000, stockChance = 65, stockMax = 2, color = Color3.fromRGB(214, 120, 96), description = "Benches, swings, gazebos and bandstands." },
	{ id = "crate_whimsy", name = "Whimsy Crate", themes = { "Whimsy" }, price = 15000000, stockChance = 30, stockMax = 1, color = Color3.fromRGB(190, 120, 230), description = "Fairy houses, balloons, topiary dragons and rainbows." },
	{
		id = "crate_grand",
		name = "Grand Festival Crate",
		themes = Catalog.DECORATION_THEMES,
		decorationsOnly = true,
		price = 50000000,
		stockChance = 15,
		stockMax = 1,
		chances = { Rare = 40, Epic = 30, Legendary = 20, Mythic = 10 },
		color = Color3.fromRGB(255, 210, 110),
		description = "The finest of every theme. Nothing below Rare.",
	},
} :: { Crate }

local cratesById: { [string]: Crate } = {}
for _, c in Catalog.CRATES do
	cratesById[c.id] = c
end
Catalog.CRATES_BY_ID = cratesById

-- Finished but not given out: no crate rolls or shows them, and the chances of the rest fill up
-- the 100%. Take an item out of this list to put it in its crates.
Catalog.HELD_BACK = { land_dino_stones = true } :: { [string]: boolean }

-- Items that are no longer in the game, with the coins each one is worth. PlayerData takes them
-- out of a save when it loads and pays for them, rounded up to whole coins in all.
Catalog.REMOVED = {
	land_grass_mound = 2500 / 3, -- three came in a Garden Crate, which was 2,500 then
} :: { [string]: number }

function Catalog.isCrateItem(item: Item): boolean
	return item.category == "Landscaping" or item.category == "Decoration"
end

-- What a crate can give, rarest last, and the exact chance of each (0 to 1, adding
-- up to 1). The server rolls from this and the shop shows it, so they always agree.
export type Odd = { item: Item, chance: number }
local oddsCache: { [string]: { Odd } } = {}

function Catalog.crateOdds(crate: Crate): { Odd }
	local cached = oddsCache[crate.id]
	if cached then
		return cached
	end
	local pools: { [string]: { Item } } = {}
	local total = 0
	local function weight(info: Rarity.RarityInfo): number
		local chances = crate.chances
		return if chances then chances[info.name] or 0 else info.crateWeight
	end
	for _, info in Rarity.LIST do
		local pool = {}
		for _, item in items do
			if
				weight(info) > 0
				and Catalog.isCrateItem(item)
				and not Catalog.HELD_BACK[item.id]
				and item.rarity == info.name
				and item.theme
				and table.find(crate.themes, item.theme)
				and not (crate.decorationsOnly and item.category ~= "Decoration")
				and not (item.grandOnly and #crate.themes == 1)
			then
				table.insert(pool, item)
			end
		end
		pools[info.name] = pool
		if #pool > 0 then
			total += weight(info)
		end
	end
	local out: { Odd } = {}
	for _, info in Rarity.LIST do
		local pool = pools[info.name]
		for _, item in pool do
			table.insert(out, { item = item, chance = weight(info) / total / #pool })
		end
	end
	oddsCache[crate.id] = out
	return out
end

Catalog.ITEMS = items
Catalog.BY_ID = byId

function Catalog.get(id: string): Item?
	return byId[id]
end

-- The plainest fence that holds a species is of its own rarity, the same one as its feed
-- (Feed.tierOfSpecies is the one place that decides it).
function Catalog.fenceFor(species: string): Item
	return Catalog.fenceOfTier(Feed.tierOfSpecies(species))
end

function Catalog.fenceOfTier(tier: number): Item
	return byId["fence_t" .. math.clamp(tier, 1, #fences)]
end

-- "Wrought Iron Fence (Epic) or better"
function Catalog.fenceNeed(species: string): string
	local item = Catalog.fenceFor(species)
	return string.format("%s (%s)", item.name, item.rarity or "Common") .. (if (item.stats :: any).tier < #fences then " or better" else "")
end

-- Food and water troughs.
function Catalog.isTrough(id: string): boolean
	local item = byId[id]
	return item ~= nil and (item.category == "Water" or item.category == "FoodTrough")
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

-- Diana restocks every ROTATION_SECONDS: each crate by its stockChance, and then 1 to stockMax
-- of it. Every server rolls the same (ShopService.stockForWindow), and each player has their own.
Catalog.ROTATION_SECONDS = 10 * 60

return Catalog
