--!strict
-- Gem Tunnels: the old main tunnel, with gold and gems in the walls. (Types.luau says what
-- every field is.) The gems are large and stand well apart: no crusts and no clusters.
local Types = require(script.Parent.Types)

-- Set into the walls, between the animal tunnels: { model, side, studs in, scale, studs from
-- the floor's edge to the model's middle }.
local WALLS = {
	{ "W2_GemWall_B", 1, 66, 1, 2 },
	{ "W2_GemWall_C", -1, 92, 0.95, 2 },
	{ "W2_GemStrongroom", 1, 167, 0.9, 3 },
	{ "W2_GemMotherlode", -1, 209, 0.8, -1.5 },
	{ "W2_GemWall_A", 1, 262, 0.95, 2 },
	{ "W2_GemWall_B", -1, 306, 1, 2 },
	{ "W2_GemWall_A", -1, 344, 0.9, 2 },
	{ "W2_GemWall_B", 1, 354, 0.9, 2 },
}
local ROOM = { 15, 24, 21, 26, 20, 16, 18, 14 } -- studs of wall each takes, both ways

local keepWall = {}
for i, w in WALLS do
	table.insert(keepWall, { side = w[2] :: number, along = w[3] :: number, room = ROOM[i] })
end

-- Pieces of the old line: { x, studs in, lengths of track, cart }.
local LINES = {
	{ -50, 52, 3, "W2_GemCart" },
	{ 50, 166, 2, "W2_GemGoldCart" },
	{ -53, 290, 3, "W2_GemGoldCart" },
}
local TRACK = 12

-- Rock columns from the floor to the ceiling: { x, studs in, turn }.
local PILLARS = { { -48, 131, 1.2 }, { 48, 236, -1.3 }, { 50, 92, -1.2 }, { -42, 344, 1.4 } }
local PILLAR_HEIGHT = 36

local function build(kit: Types.Kit, zone: any)
	local layout = kit.layout
	for i, w in WALLS do
		local name, side, z, scale, out = w[1] :: string, w[2] :: number, zone.top - (w[3] :: number), w[4] :: number, w[5] :: number
		local slope = (layout.halfWidth(z - 6, side) - layout.halfWidth(z + 6, side)) / 12
		local n = Vector3.new(-side, 0, -slope).Unit
		local x = side * layout.halfWidth(z, side)
		kit.put(name, x - n.X * out, z - n.Z * out, kit.facing(n.X, n.Z), { scale = scale })
		if i == 4 then -- nothing in the way of the great sapphire
			kit.take(x + n.X * 30, z + n.Z * 30, 14)
		end
		for k = -1, 1 do
			kit.take(x + n.Z * k * ROOM[i] * 0.6, z - n.X * k * ROOM[i] * 0.6, 9)
		end
	end
	for _, line in LINES do
		local x, z = line[1] :: number, zone.top - (line[2] :: number)
		local lengths = line[3] :: number
		for k = 1, lengths do
			local at = z - TRACK * (k - 1)
			-- The cart's model has its own piece of track.
			if k == lengths - 1 then
				kit.put(line[4] :: string, x, at, 0)
			else
				kit.put("W2_GemRails", x, at, 0, { flat = true })
			end
			kit.take(x, at, 7)
		end
		kit.put("W2_GemRailsEnd", x, z - TRACK * lengths, math.pi)
		kit.take(x, z - TRACK * lengths, 7)
	end
	for _, p in PILLARS do
		local x, z = p[1], zone.top - p[2]
		-- Hung from the ceiling at just the size that reaches the floor.
		kit.hang("W2_GemPillar", x, z, p[3], { scale = (kit.ceilingY(x, z) + 2.5) / PILLAR_HEIGHT })
		kit.take(x, z, 9)
	end
end

return {
	look = {
		ambient = Color3.fromRGB(200, 176, 164),
		haze = Color3.fromRGB(140, 112, 106),
		density = 0.2,
		tint = Color3.fromRGB(255, 240, 226),
	},
	floor = Enum.Material.Asphalt,
	wall = Enum.Material.Rock,
	keepWall = keepWall,
	acrossTrail = {
		{ name = "W2_GemFrameArch", along = 60, r = 23 },
		{ name = "W2_GemArch", along = 190, r = 27, scale = 1.2 },
		{ name = "W2_GemFrameArch", along = 290, r = 23, lamp = false },
	},
	build = build,
	props = {
		{ name = "W2_GemLift", count = 1, r = 11, near = 34, inward = true },
		{ name = "W2_GemSluice", count = 1, r = 10, near = 40, inward = true },
		{ name = "W2_GemScale", count = 1, r = 6, near = 44, inward = true },
		{ name = "W2_GemTippedCart", count = 2, r = 7, near = 40 },
		{ name = "W2_GemAmethyst", count = 2, r = 7, near = 40, inward = true },
		{ name = "W2_GemSapphire", count = 1, r = 6, near = 44, inward = true },
		{ name = "W2_GemRuby", count = 2, r = 6, near = 44, inward = true },
		{ name = "W2_GemEmerald", count = 2, r = 6, near = 44, inward = true, lamp = false },
		{ name = "W2_GemTopaz", count = 2, r = 5, near = 44, inward = true, lamp = false },
		{ name = "W2_GemGoldRock", count = 3, r = 8, near = 36, inward = true },
		{ name = "W2_GemGoldStack", count = 2, r = 5, near = 40 },
		{ name = "W2_GemToolRack", count = 2, r = 6, near = 36, inward = true },
		{ name = "W2_GemStalagmite", count = 5, r = 5, near = 30 },
		{ name = "W2_GemGoldRubble", count = 5, r = 6, near = 40 },
		{ name = "W2_GemLantern", count = 5, r = 3, inward = true },
	},
	hanging = { { name = "W2_GemStalactite", count = 12, r = 6 } },
	small = { W2_GemStones = 1 },
	smallCount = 30,
} :: Types.Scenery
