--!strict
-- The water system's numbers: troughs, buckets and how fast water moves.
-- The meshes come from assets/blender/water.py. WaterService runs the rules.

local Water = {}

export type Trough = {
	id: string,
	name: string,
	rarity: string, -- shown on its card (client UI/TroughCard.luau)
	price: number,
	capacity: number,
	size: Vector3, -- exactly the mesh's size, so it is placed unscaled
	asset: string,
	-- Inside of the basin, for the water surface: length (X) and width (Z) at
	-- the floor and when full, and the heights of both.
	basin: { floor: Vector2, full: Vector2, floorY: number, fullY: number, round: boolean? },
	color: Color3, -- for the stand-in built from parts until the mesh is imported
	material: Enum.Material,
	description: string,
}

-- The food troughs cost the same (Config/Feed.luau). The steep steps are the owner's request.
Water.TROUGHS = {
	{
		id = "trough_plastic", name = "Plastic Trough", rarity = "Common", price = 500, capacity = 200,
		size = Vector3.new(6.565, 2.2, 3.1), asset = "Trough_Plastic",
		basin = { floor = Vector2.new(5.1, 2.2), full = Vector2.new(5.4, 2.5), floorY = 0.32, fullY = 1.9 },
		color = Color3.fromRGB(68, 142, 210), material = Enum.Material.SmoothPlastic,
		description = "A light plastic tub with handles.",
	},
	{
		id = "trough_wooden", name = "Wooden Trough", rarity = "Uncommon", price = 2000, capacity = 600,
		size = Vector3.new(7.8, 2.65, 3.66), asset = "Trough_Wooden",
		basin = { floor = Vector2.new(6.66, 2.5), full = Vector2.new(6.66, 2.5), floorY = 0.82, fullY = 2.25 },
		color = Color3.fromRGB(176, 128, 86), material = Enum.Material.Wood,
		description = "Strong oak boards held by iron bands.",
	},
	{
		id = "trough_aluminum", name = "Aluminum Trough", rarity = "Rare", price = 50000, capacity = 1500,
		size = Vector3.new(10.435, 2.6, 4.53), asset = "Trough_Aluminum",
		basin = { floor = Vector2.new(9.45, 3.85), full = Vector2.new(9.45, 3.85), floorY = 0.27, fullY = 2.3, round = true },
		color = Color3.fromRGB(190, 200, 210), material = Enum.Material.Metal,
		description = "A shiny metal tub that never rusts.",
	},
	{
		id = "trough_concrete", name = "Concrete Trough", rarity = "Epic", price = 750000, capacity = 3000,
		size = Vector3.new(12, 2.8, 5.188), asset = "Trough_Concrete",
		basin = { floor = Vector2.new(10.25, 3.25), full = Vector2.new(10.6, 3.6), floorY = 0.77, fullY = 2.5 },
		color = Color3.fromRGB(184, 181, 177), material = Enum.Material.Concrete,
		description = "Thick, tough walls. Big animals can't budge it!",
	},
	{
		id = "trough_gilded", name = "Gilded Wooden Trough", rarity = "Legendary", price = 10000000, capacity = 5000,
		size = Vector3.new(12.65, 3.8, 4.85), asset = "Trough_Gilded",
		basin = { floor = Vector2.new(11.05, 3.25), full = Vector2.new(11.3, 3.5), floorY = 1.17, fullY = 2.95 },
		color = Color3.fromRGB(214, 164, 72), material = Enum.Material.Wood,
		description = "Dark wood with shiny gold trim.",
	},
	{
		id = "trough_marble", name = "Marble Trough", rarity = "Mythic", price = 100000000, capacity = 8000,
		size = Vector3.new(14.8, 3.7, 5.8), asset = "Trough_Marble",
		basin = { floor = Vector2.new(12.75, 3.75), full = Vector2.new(13.1, 4.1), floorY = 1.52, fullY = 3.35 },
		color = Color3.fromRGB(240, 240, 242), material = Enum.Material.Marble,
		description = "Fancy white marble, fit for a king.",
	},
} :: { Trough }

Water.TROUGHS_BY_ID = {} :: { [string]: Trough }
for _, t in Water.TROUGHS do
	Water.TROUGHS_BY_ID[t.id] = t
end

-- What saves from before the six troughs turn into: the new trough nearest in
-- price then, never a cheaper one unless nothing dearer exists.
Water.REPLACED = {
	water_bucket = "trough_plastic",
	water_trough_small = "trough_wooden",
	water_trough_stone = "trough_aluminum",
	water_rain_barrel = "trough_aluminum",
	water_auto = "trough_concrete",
	water_pump = "trough_gilded",
	water_spring = "trough_marble",
} :: { [string]: string }

-- Buckets, by tier. The upgrade shop sells the later ones (prices in
-- Upgrades.luau). Every one fills in 8 seconds at a tier 1 well and empties in 2.
export type Bucket = {
	tier: number,
	name: string,
	capacity: number,
	fillRate: number, -- units per second at a tier 1 well
	pourRate: number, -- units per second into a trough
	asset: string,
	color: Color3,
}

Water.BUCKETS = {
	{ tier = 1, name = "Plastic Bucket", capacity = 100, fillRate = 12.5, pourRate = 50, asset = "Bucket_Plastic", color = Color3.fromRGB(220, 80, 68) },
	{ tier = 2, name = "Wooden Bucket", capacity = 250, fillRate = 31.25, pourRate = 125, asset = "Bucket_Wooden", color = Color3.fromRGB(196, 148, 96) },
	{ tier = 3, name = "Tin Bucket", capacity = 500, fillRate = 62.5, pourRate = 250, asset = "Bucket_Tin", color = Color3.fromRGB(180, 186, 196) },
	{ tier = 4, name = "Copper Bucket", capacity = 1000, fillRate = 125, pourRate = 500, asset = "Bucket_Copper", color = Color3.fromRGB(212, 122, 82) },
	{ tier = 5, name = "Golden Bucket", capacity = 2000, fillRate = 250, pourRate = 1000, asset = "Bucket_Golden", color = Color3.fromRGB(236, 194, 90) },
	{ tier = 6, name = "Frost Bucket", capacity = 3000, fillRate = 375, pourRate = 1500, asset = "Bucket_Frost", color = Color3.fromRGB(116, 188, 238) },
	{ tier = 7, name = "Molten Bucket", capacity = 4500, fillRate = 562.5, pourRate = 2250, asset = "Bucket_Molten", color = Color3.fromRGB(255, 122, 26) },
	{ tier = 8, name = "Thunder Bucket", capacity = 6500, fillRate = 812.5, pourRate = 3250, asset = "Bucket_Thunder", color = Color3.fromRGB(84, 82, 148) },
	{ tier = 9, name = "Diamond Bucket", capacity = 9000, fillRate = 1125, pourRate = 4500, asset = "Bucket_Diamond", color = Color3.fromRGB(190, 214, 250) },
	{ tier = 10, name = "Cosmic Bucket", capacity = 12000, fillRate = 1500, pourRate = 6000, asset = "Bucket_Cosmic", color = Color3.fromRGB(124, 62, 196) },
} :: { Bucket }

-- Wells, by tier. The Upgrade prompt at your own well, or a click on it, sells the later
-- ones (prices in Upgrades.luau). A better well gives more water at a time: `draw` multiplies
-- the bucket's fillRate, so a bucket fills in 8 / draw seconds. Every mesh has
-- the same footprint (Water.WELL_SIZE).
export type Well = {
	tier: number,
	name: string,
	draw: number,
	asset: string,
	stone: Color3, -- colours of the stand-in built from parts until the mesh is imported
	wood: Color3,
	roof: Color3,
}

Water.WELLS = {
	{ tier = 1, name = "Stone Well", draw = 1, asset = "Well_Farm", stone = Color3.fromRGB(196, 180, 152), wood = Color3.fromRGB(120, 86, 64), roof = Color3.fromRGB(148, 112, 86) },
	{ tier = 2, name = "Brick Well", draw = 1.5, asset = "Well_Brick", stone = Color3.fromRGB(192, 105, 78), wood = Color3.fromRGB(240, 240, 234), roof = Color3.fromRGB(204, 104, 70) },
	{ tier = 3, name = "Copper Well", draw = 2, asset = "Well_Copper", stone = Color3.fromRGB(178, 170, 176), wood = Color3.fromRGB(201, 121, 83), roof = Color3.fromRGB(110, 127, 156) },
	{ tier = 4, name = "Marble Well", draw = 3, asset = "Well_Marble", stone = Color3.fromRGB(240, 240, 242), wood = Color3.fromRGB(235, 188, 85), roof = Color3.fromRGB(80, 125, 183) },
	{ tier = 5, name = "Golden Well", draw = 4, asset = "Well_Golden", stone = Color3.fromRGB(235, 188, 85), wood = Color3.fromRGB(117, 74, 48), roof = Color3.fromRGB(240, 196, 96) },
} :: { Well }

Water.WELL_SIZE = Vector3.new(5.38, 10.975, 4.8) -- X along the roof ridge; no tier is bigger
Water.WELL_GAP = 5.2 -- from the barn's wall to the middle of the well

-- Middle of the well in barn space (front faces -Z, ground at Y = 0).
--   wallX: outer face of the right wall; doorZ, doorWidth: the first side door
function Water.wellPosition(wallX: number, doorZ: number, doorWidth: number): Vector3
	return Vector3.new(wallX + Water.WELL_GAP, 0, doorZ - doorWidth)
end

Water.WELL_REACH = 8 -- studs from the middle of the well
Water.TROUGH_REACH = 6 -- studs beyond the end of a trough
Water.PROMPT_TAG = "FV_WaterPrompt" -- prompts that only their OwnerUserId may see
Water.HELPS = "Helps" -- attribute: a prompt with that tag that everyone but its OwnerUserId may see
Water.MIN_HOLD = 0.25 -- seconds: the shortest hold

-- How long to hold E at a trough: until the bucket is empty or the trough is full.
function Water.pourSeconds(bucket: Bucket, inBucket: number, room: number): number
	return math.max(math.min(inBucket, room) / bucket.pourRate, Water.MIN_HOLD)
end

-- What the prompt at a trough says. With an empty bucket it still takes the bucket out.
function Water.pourText(inBucket: number): string
	return if inBucket > 0 then "Pour water" else "Bucket is empty"
end
Water.WELL_UPGRADE_PROMPT = "WellUpgradePrompt" -- the prompt at a well that opens its upgrade sign
Water.BLOCKED_TAG = "FV_TroughBlocked" -- troughs that animals can't get to

return Water
