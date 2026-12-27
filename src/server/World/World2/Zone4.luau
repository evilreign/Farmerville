--!strict
-- Glowcap Forest: giant glowing mushrooms, with an old house in the greatest of them.
-- (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

-- { studs in, studs from the middle }: on the outside of the trail's bends, between two tunnels.
local GREAT = { along = 167, x = 41 }
local HUT = { along = 209, x = -55 }

local function build(kit: Types.Kit, zone)
	local z = zone.top - GREAT.along
	kit.put("W2_GlowGreatCap", GREAT.x, z, kit.facing(-1, 0.25))
	kit.take(GREAT.x, z, 24)
	z = zone.top - HUT.along
	kit.put("W2_GlowHut", HUT.x, z, kit.facing(1, 0.2))
	kit.take(HUT.x, z, 13)
end

return {
	look = {
		ambient = Color3.fromRGB(164, 194, 206),
		haze = Color3.fromRGB(106, 164, 190),
		density = 0.24,
		tint = Color3.fromRGB(232, 248, 255),
	},
	floor = Enum.Material.Limestone,
	wall = Enum.Material.Slate,
	acrossTrail = { { name = "W2_GlowArch", along = 80, r = 32 } },
	props = {
		{ name = "W2_GlowPool", count = 2, r = 14, near = 34, inward = true },
		{ name = "W2_GlowCap_B", count = 4, r = 12, near = 34 },
		{ name = "W2_GlowCap_A", count = 4, r = 18, near = 30 },
		{ name = "W2_GlowCap_C", count = 3, r = 12, near = 30, inward = true },
		{ name = "W2_GlowCap_D", count = 4, r = 15, near = 32 },
		{ name = "W2_GlowFallenCap", count = 1, r = 16, near = 36 },
		{ name = "W2_GlowRootTangle", count = 2, r = 10, near = 34 },
		{ name = "W2_GlowMossRock_A", count = 3, r = 8, near = 34 },
		{ name = "W2_GlowMossRock_B", count = 3, r = 7, near = 34 },
		{ name = "W2_GlowCapYoung", count = 6, r = 5, near = 44 },
		{ name = "W2_GlowTrailCaps", count = 6, r = 5, near = 50 },
		{ name = "W2_GlowCurlFern", count = 7, r = 5, near = 40 },
		{ name = "W2_GlowReeds", count = 5, r = 4, near = 44, lamp = false },
		{ name = "W2_GlowLantern", count = 6, r = 3.5, inward = true, scale = NumberRange.new(1, 1.1) },
	},
	hanging = {
		{ name = "W2_GlowHangVeil", count = 8, r = 10 },
		{ name = "W2_GlowHangRoots", count = 8, r = 9 },
	},
	small = { W2_GlowSmallCaps = 3, W2_GlowMossMound = 4, W2_GlowFernTuft = 5 },
	smallCount = 90,
	build = build,
} :: Types.Scenery
