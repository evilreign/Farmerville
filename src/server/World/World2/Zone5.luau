--!strict
-- Crystal Caverns: crystals as big as houses, and what the old people of Agartha built to
-- honour them. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

local HEART = { along = 209, x = 42 }
local SHRINE = { along = 167, x = -56 }
local FALLS = { along = 312, side = 1, inWall = 10 } -- studs from the wall to its middle

local function build(kit: Types.Kit, zone)
	local z = zone.top - HEART.along
	kit.put("W2_CrystalHeart", HEART.x, z, kit.facing(-1, 0.2))
	kit.take(HEART.x, z, 30)
	z = zone.top - SHRINE.along
	kit.put("W2_CrystalShrine", SHRINE.x, z, kit.facing(1, 0.2))
	kit.take(SHRINE.x, z, 15)
	z = zone.top - FALLS.along
	local x = FALLS.side * (kit.layout.halfWidth(z, FALLS.side) - FALLS.inWall)
	kit.put("W2_CrystalFalls", x, z, kit.facing(-FALLS.side, 0), { scale = 0.9 })
	kit.take(x, z, 22)
end

return {
	look = {
		ambient = Color3.fromRGB(182, 176, 218),
		haze = Color3.fromRGB(138, 128, 206),
		density = 0.23,
		tint = Color3.fromRGB(246, 240, 255),
	},
	floor = Enum.Material.Limestone,
	wall = Enum.Material.Slate,
	acrossTrail = { { name = "W2_CrystalArch", along = 84, r = 32 } },
	keepWall = { { side = 1, along = 312, room = 24 } },
	props = {
		-- one of each big thing first, so that all of them find a place
		{ name = "W2_CrystalPool", count = 1, r = 22, near = 36, inward = true },
		{ name = "W2_CrystalBeam", count = 1, r = 21, near = 34, scale = NumberRange.new(0.75, 0.82) },
		{ name = "W2_CrystalSpireTwin", count = 1, r = 18, near = 32 },
		{ name = "W2_CrystalFallenColumn", count = 1, r = 17, near = 38 },
		{ name = "W2_CrystalBalanced", count = 1, r = 16, near = 36, inward = true },
		{ name = "W2_CrystalSpireCyan", count = 1, r = 16, near = 32 },
		{ name = "W2_CrystalSpireRose", count = 1, r = 15, near = 36 },
		{ name = "W2_CrystalSplitBoulder", count = 1, r = 15, near = 38, inward = true },
		{ name = "W2_CrystalSpireViolet", count = 1, r = 14, near = 32 },
		{ name = "W2_CrystalRock_A", count = 1, r = 14, near = 28 },
		{ name = "W2_CrystalRock_B", count = 1, r = 11, near = 40 },
		-- then the rest
		{ name = "W2_CrystalBeam", count = 1, r = 21, near = 34, scale = NumberRange.new(0.75, 0.82) },
		{ name = "W2_CrystalFallenColumn", count = 1, r = 17, near = 38 },
		{ name = "W2_CrystalSpireTwin", count = 2, r = 18, near = 32 },
		{ name = "W2_CrystalSpireViolet", count = 3, r = 14, near = 32 },
		{ name = "W2_CrystalSpireCyan", count = 3, r = 16, near = 32 },
		{ name = "W2_CrystalSpireRose", count = 3, r = 15, near = 36 },
		{ name = "W2_CrystalSplitBoulder", count = 1, r = 15, near = 38, inward = true },
		{ name = "W2_CrystalRuneColumn", count = 4, r = 7, near = 44, inward = true },
		{ name = "W2_CrystalRock_A", count = 2, r = 14, near = 28 },
		{ name = "W2_CrystalRock_B", count = 4, r = 11, near = 40 },
		{ name = "W2_CrystalLamp", count = 9, r = 3, scale = NumberRange.new(1, 1.05) },
	},
	hanging = {
		{ name = "W2_CrystalHang_A", count = 7, r = 12 },
		{ name = "W2_CrystalHang_B", count = 8, r = 8 },
		{ name = "W2_CrystalHangRock", count = 6, r = 9 },
	},
	small = { W2_CrystalShards = 2, W2_CrystalStones = 3, W2_CrystalGrass = 5 },
	smallCount = 80,
	build = build,
} :: Types.Scenery
