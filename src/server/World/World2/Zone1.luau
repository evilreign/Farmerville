--!strict
-- Mine Entrance: an old mine, with a railway beside the trail, carts, lanterns and the
-- timber that holds the roof up. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

local TRACK = 10.8 -- studs west of the trail's middle
local PIECE = 10 -- the length of one W2_MineRails
local PILLAR = 40 -- the height of W2_MinePillar

-- Along the railway: { studs in, what stands on it }.
local ON_TRACK = {
	{ 52, "W2_MineCart" },
	{ 92, "W2_MineCartGold" },
	{ 158, "W2_MineHandcar" },
	{ 250, "W2_MineCart" },
	{ 262, "W2_MineCartGold" },
	{ 348, "W2_MineCart" },
}
-- Cribs of timber from floor to roof: { side, studs in, studs from the wall }.
local PILLARS = { { 1, 96, 15 }, { -1, 82, 14 }, { -1, 166, 16 }, { 1, 300, 15 }, { -1, 262, 15 }, { 1, 342, 11 } }
local TIPPLE = { x = 47, along = 209 }

local function build(kit: Types.Kit, zone)
	local layout = kit.layout
	local link = layout.toLocal(layout.LINK_PORTAL_CFRAME.Position) -- built by Portal.luau
	kit.take(link.X, link.Z, layout.LINK_CLEAR_RADIUS)
	local function yawAt(z: number): number
		return kit.facing(layout.trailX(z + 4) - layout.trailX(z - 4), 8)
	end
	for along = PIECE / 2, zone.top - zone.bottom - PIECE / 2, PIECE do
		local z = zone.top - along
		local x = layout.trailX(z) - TRACK
		kit.put("W2_MineRails", x, z, yawAt(z), { flat = true })
		kit.take(x, z, 6)
	end
	for _, item in ON_TRACK do
		local z = zone.top - item[1] :: number
		-- Half a stud up: its wheels stand on the rails.
		kit.put(item[2] :: string, layout.trailX(z) - TRACK, z, yawAt(z), { sink = -0.03, lamp = false })
	end

	local z = zone.top - TIPPLE.along
	kit.put("W2_MineTippleHouse", TIPPLE.x, z, kit.facing(-1, 0))
	kit.take(TIPPLE.x, z, 19)

	for _, spot in PILLARS do
		local side, at = spot[1], zone.top - spot[2]
		local x = side * (layout.halfWidth(at, side) - spot[3])
		kit.put("W2_MinePillar", x, at, kit.facing(-side, 0), { scale = (kit.headroom(x, at) + 1.5) / PILLAR, lamp = false })
		kit.take(x, at, 8)
	end
end

return {
	look = {
		ambient = Color3.fromRGB(176, 152, 130),
		haze = Color3.fromRGB(150, 122, 98),
		density = 0.24,
		tint = Color3.fromRGB(255, 244, 226),
	},
	floor = Enum.Material.Asphalt,
	wall = Enum.Material.Rock,
	acrossTrail = {
		{ name = "W2_MineTimberArch", along = 74, r = 22 },
		{ name = "W2_MineTimberArch", along = 200, r = 22, lamp = false },
		{ name = "W2_MineTimberArch", along = 324, r = 22, lamp = false },
	},
	props = {
		{ name = "W2_MineCartTipped", count = 1, r = 8, near = 44 },
		{ name = "W2_MineWinch", count = 2, r = 6.5, near = 36, inward = true, lamp = false },
		{ name = "W2_MineWorkbench", count = 2, r = 6, near = 34, inward = true, lamp = false },
		{ name = "W2_MinePowderStore", count = 2, r = 6.5, near = 26, inward = true, lamp = false },
		{ name = "W2_MineSpoil", count = 3, r = 6.5, near = 36 },
		{ name = "W2_MineBoulders", count = 5, r = 7.5, near = 26 },
		{ name = "W2_MineCrates", count = 4, r = 5, near = 40, inward = true },
		{ name = "W2_MineBarrels", count = 3, r = 4, near = 40, inward = true, lamp = false },
		{ name = "W2_MineToolRack", count = 2, r = 5, near = 30, inward = true },
		{ name = "W2_MineSignpost", count = 1, r = 4, near = 60, inward = true, lamp = false },
		{ name = "W2_MineLanternPost", count = 6, r = 2.5, inward = true, scale = NumberRange.new(1, 1.1) },
	},
	hanging = {
		{ name = "W2_MineHangLantern", count = 5, r = 9, scale = NumberRange.new(1, 1.25) },
		{ name = "W2_MineHangRock", count = 14, r = 7, scale = NumberRange.new(0.7, 1.3) },
	},
	small = { W2_MineStones = 4, W2_MinePlanks = 1, W2_MineFern = 4 },
	smallCount = 80,
	build = build,
} :: Types.Scenery
