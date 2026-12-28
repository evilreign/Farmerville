--!strict
-- Golden City of Agartha: the lost city at the end of the world. A gate, then a processional
-- street of lamps, banners and golden lions between rows of houses; a garden to the left, the
-- market to the right, and at the far end the Palace of the Sun. (Types.luau says what every
-- field is.)
local Types = require(script.Parent.Types)

-- Everything is placed by hand: { name, x, studs in, faces, scale? }. Faces: "in" the trail,
-- "out" the wall, "up" the valley to the palace, "back" to the gate the player came through.
type Item = { any }

local HOUSES: { Item } = {
	-- the towers beside the city's gate
	{ "W2_GoldTower", -44, 65, "back", 0.95 },
	{ "W2_GoldTower", 42, 65, "back", 0.95 },
	-- the first street
	{ "W2_GoldHouse_C", -59, 89, "in", 1.06 },
	{ "W2_GoldHouse_B", 61, 84, "in" },
	{ "W2_GoldHouse_A", 60, 110, "in" },
	{ "W2_GoldHouse_C", 60, 133.5, "in" },
	-- behind the garden
	{ "W2_GoldHouse_A", -60, 148, "in" },
	{ "W2_GoldTower", -64, 165.5, "in", 0.9 },
	{ "W2_GoldHouse_B", -61, 187, "in" },
	-- round the market
	{ "W2_GoldHouse_A", 61, 229.5, "in", 0.95 },
	-- the arcade's street
	{ "W2_GoldHouse_B", -62, 241, "in" },
	{ "W2_GoldHouse_C", -61, 269, "in", 1.05 },
	{ "W2_GoldTower", -60, 288, "in", 0.95 },
	{ "W2_GoldHouse_B", 61, 294, "in", 1.05 },
	{ "W2_GoldHouse_A", 61, 321.5, "in" },
	-- beside the palace
	{ "W2_GoldHouse_A", -60, 342, "in", 1.05 },
	{ "W2_GoldHouse_C", 62, 346, "in" },
	{ "W2_GoldTower", -56, 368, "back", 1.15 },
	{ "W2_GoldTower", 63, 374, "back", 1.15 },
}

local SCENES: { Item } = {
	-- the garden: a lotus-roofed house to sit in, golden trees round it
	{ "W2_GoldPavilionArch", -32, 166, "in", 1.05 },
	{ "W2_GoldPlanter", -20, 150, "in" },
	{ "W2_GoldPlanter", -20, 182, "in" },
	{ "W2_GoldPlanter", -43, 153, "in" },
	{ "W2_GoldPlanter", -44, 184, "in", 1.1 },
	{ "W2_GoldTerraceWall", -32, 147, "back" },
	{ "W2_GoldTerraceWall", -32, 188, "up" },
	-- the market: stalls round a fountain, under the arcade
	{ "W2_GoldColonnadeArch", 64, 201, "in" },
	{ "W2_GoldSunFountain", 49, 204, "in", 0.9 },
	{ "W2_GoldMarketStall", 41, 230, "back" },
	{ "W2_GoldMarketStall", 44, 97, "in" },
	{ "W2_GoldMarketStall", 57, 177.5, "in" },
	{ "W2_GoldPlanter", 39, 187, "in" },
	-- the arcade
	{ "W2_GoldColonnadeArch", -30, 257, "in", 1.1 },
	{ "W2_GoldPlanter", -44, 284, "in" },
	{ "W2_GoldStatue", -28, 284, "in" },
	-- lamps away from the street
	{ "W2_GoldStreetLamp", 33, 199, "in" },
	{ "W2_GoldStreetLamp", 51, 219, "in" },
	{ "W2_GoldStreetLamp", -47, 167, "in" },
	{ "W2_GoldStreetLamp", -39, 245, "in" },
	{ "W2_GoldStreetLamp", -39, 269, "in" },
	{ "W2_GoldStreetLamp", -38, 328, "in" },
	{ "W2_GoldStreetLamp", 48, 326, "in" },
	-- in the gate's shadow
	{ "W2_GoldTreasureHeap", -45, 80, "in" },
	{ "W2_GoldMarketStall", 43, 113.5, "in" },
	{ "W2_GoldPlanter", 45, 126, "in" },
	{ "W2_GoldPlanter", 45, 274, "in" },
	{ "W2_GoldPlanter", 45, 303, "in" },
}

local PALACE = { x = 7, along = 367 }
-- Beside the trail, always in pairs: { studs in, name, studs from its middle }.
local PAIRS: { Item } = {
	{ 36, "W2_GoldPlanter", 20 },
	{ 82, "W2_GoldStatue", 15.5 },
	{ 148, "W2_GoldBanner", 12 },
	{ 196, "W2_GoldBanner", 12 },
	{ 244, "W2_GoldBanner", 12 },
	{ 274, "W2_GoldBanner", 12 },
	{ 100, "W2_GoldBanner", 12 },
}
local LAMPS = { 91, 115, 139, 163, 187, 211, 235, 259, 283, 302 }
local TILES = { 82, 127, 175, 223, 271 }
-- Great lanterns under the roof of the cave: { x, studs in, scale }.
local LANTERNS = { { -26, 100, 2.2 }, { 34, 134, 2.5 }, { -14, 190, 2.6 }, { 46, 214, 2.2 }, { -34, 236, 2.4 }, { 40, 262, 2.5 }, { -22, 296, 2.6 }, { 36, 326, 2.3 } }

-- Laid into the floor: { name, x, studs in, runs across the valley?, scale }.
local PAVING: { Item } = {
	{ "W2_GoldSunPlaza", PALACE.x, 327, false, 1.15 },
	{ "W2_GoldSunPlaza", 49, 204, false, 0.7 },
	{ "W2_GoldSunPlaza", -32, 167, false, 1 },
	-- a small sun before every tunnel, where the animals come out
	{ "W2_GoldSunPlaza", -49, 120, false, 0.62 },
	{ "W2_GoldSunPlaza", 50, 158, false, 0.62 },
	{ "W2_GoldSunPlaza", -49, 214, false, 0.62 },
	{ "W2_GoldSunPlaza", 50, 260, false, 0.62 },
	{ "W2_GoldSunPlaza", -49, 310, false, 0.62 },
	{ "W2_GoldPavement", -46, 257, false },
	{ "W2_GoldPavement", -46, 273, false },
}
-- The street's pavements run beside the trail; side streets lead off to the doors: { side, studs in, pieces }.
local SLAB = 16 -- the length of one W2_GoldPavement
local STREET = { from = 74, to = 304, off = 12.6 }
local SIDE_STREETS = { { 1, 86, 2 }, { -1, 93, 2 }, { 1, 112, 1 }, { 1, 134, 2 }, { -1, 233, 3 }, { -1, 290, 2 }, { 1, 294, 2 } }

local function build(kit: Types.Kit, zone)
	local layout = kit.layout
	local function yawOf(faces: any, x: number, z: number): number
		if faces == "in" then
			return kit.facing(layout.trailX(z) - x, 0)
		elseif faces == "out" then
			return kit.facing(x - layout.trailX(z), 0)
		end
		return if faces == "up" then math.pi else 0
	end
	local function stand(items: { Item }, lamp: boolean)
		for _, item in items do
			local x, z = item[2], zone.top - item[3]
			kit.put(item[1], x, z, yawOf(item[4], x, z), { scale = item[5], lamp = lamp })
			kit.take(x, z, 11)
		end
	end

	local palace = kit.put("W2_GoldSunPalaceGate", PALACE.x, zone.top - PALACE.along, 0, { lamp = false })
	if palace then
		local sun = palace:FindFirstChild("GlowGold", true)
		if sun and sun:IsA("BasePart") then
			kit.lamp(sun, Color3.fromRGB(255, 214, 120), 60, 2)
		end
	end
	for side = -1, 1, 2 do
		local x = PALACE.x + side * 27
		kit.put("W2_GoldSunFountain", x, zone.top - 321, 0, { scale = 1.1 })
		kit.take(x, zone.top - 321, 11)
		kit.put("W2_GoldStatue", PALACE.x + side * 20, zone.top - 340, 0, { scale = 1.25 })
		kit.put("W2_GoldTreasureHeap", PALACE.x + side * 33, zone.top - 341, side * -0.4)
		-- the rock behind the palace, seen past its corners
		kit.put("W2_CoreCliff_A", side * 63, zone.bottom + 3, 0, { sink = 0.4 })
	end

	for _, item in PAVING do
		kit.put(item[1], item[2], zone.top - item[3], if item[4] then math.pi / 2 else 0, { scale = item[5], flat = true, sink = -0.08 })
	end
	for i = 0, (STREET.to - STREET.from) // SLAB do
		local z = zone.top - STREET.from - i * SLAB
		local yaw = kit.facing(layout.trailX(z + 4) - layout.trailX(z - 4), 8)
		for side = -1, 1, 2 do
			-- Never at one height: they overlap a little where the street bends.
			kit.put("W2_GoldPavement", layout.trailX(z) + side * STREET.off, z, yaw, { flat = true, sink = -0.12 - (i % 2) * 0.03 })
		end
	end
	for _, street in SIDE_STREETS do
		local z = zone.top - street[2]
		for i = 1, street[3] do
			local off = STREET.off + 5 + (i - 0.5) * SLAB
			kit.put("W2_GoldPavement", layout.trailX(z) + street[1] * off, z, math.pi / 2, { flat = true, sink = -0.04 })
		end
	end
	stand(HOUSES, false)
	stand(SCENES, true)

	for _, pair in PAIRS do
		local z = zone.top - pair[1]
		for side = -1, 1, 2 do
			local x = layout.trailX(z) + side * pair[3]
			-- Banners show their suns to whoever walks the street, the rest looks across it.
			kit.put(pair[2], x, z, if pair[2] == "W2_GoldBanner" then 0 else kit.facing(-side, 0.5))
			kit.take(x, z, 5)
		end
	end
	for _, along in LAMPS do
		local z = zone.top - along
		for side = -1, 1, 2 do
			kit.put("W2_GoldStreetLamp", layout.trailX(z) + side * 11.5, z, 0, { scale = 1.15 })
		end
	end
	for _, along in TILES do
		local z = zone.top - along
		kit.put("W2_GoldStreetTile", layout.trailX(z), z, 0, { scale = 1.9, flat = true, sink = -0.2 })
	end
	for _, spot in LANTERNS do
		kit.hang("W2_GoldHangingLight", spot[1], zone.top - spot[2], 0, { scale = spot[3], lamp = false })
	end
end

return {
	look = {
		ambient = Color3.fromRGB(246, 220, 184),
		haze = Color3.fromRGB(255, 194, 118),
		density = 0.28,
		tint = Color3.fromRGB(255, 246, 226),
	},
	floor = Enum.Material.Pavement, -- all the way: Roblox draws Brick 2 studs lower, which makes a step
	wall = Enum.Material.Basalt,
	closesEnd = true,
	acrossTrail = { { name = "W2_GoldCityGateArch", along = 63, r = 30, scale = 1.15 } },
	props = {},
	small = {},
	smallCount = 0,
	build = build,
} :: Types.Scenery
