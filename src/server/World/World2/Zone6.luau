--!strict
-- Frozen Vault: an ice cavern with the great door the old people of Agartha sealed their
-- treasure behind. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

-- { side, studs in, studs from the wall to its middle, scale }: both stand in the wall.
local DOOR = { side = -1, along = 209, inWall = 13, scale = 0.85 }
local FALLS = { side = 1, along = 167, inWall = 8, scale = 0.82 }

local function build(kit: Types.Kit, zone)
	local function inWall(name: string, spot, room: number)
		local z = zone.top - spot.along
		local x = spot.side * (kit.layout.halfWidth(z, spot.side) - spot.inWall)
		kit.put(name, x, z, kit.facing(-spot.side, 0), { scale = spot.scale })
		kit.take(x, z, room)
	end
	inWall("W2_FrostVaultDoor", DOOR, 34)
	inWall("W2_FrostFalls", FALLS, 20)
end

return {
	look = {
		ambient = Color3.fromRGB(152, 172, 198),
		haze = Color3.fromRGB(164, 202, 234),
		density = 0.25,
		tint = Color3.fromRGB(246, 250, 255),
	},
	floor = Enum.Material.Ice,
	wall = Enum.Material.Glacier,
	skin = "frost",
	acrossTrail = { { name = "W2_FrostArch", along = 341, r = 30 } },
	keepWall = {
		{ side = DOOR.side, along = DOOR.along, room = 30 },
		{ side = FALLS.side, along = FALLS.along, room = 20 },
	},
	props = {
		-- one of each big thing first, so that all of them find a place
		{ name = "W2_FrostLake", count = 1, r = 21, near = 36 },
		{ name = "W2_FrostColumnFallen", count = 1, r = 18, near = 40 },
		{ name = "W2_FrostIceTower_B", count = 1, r = 16, near = 32 },
		{ name = "W2_FrostIceTower_A", count = 1, r = 15, near = 32 },
		{ name = "W2_FrostTree", count = 1, r = 14, near = 36 },
		{ name = "W2_FrostSled", count = 1, r = 14, near = 44 },
		{ name = "W2_FrostSpire", count = 1, r = 12, near = 34 },
		{ name = "W2_FrostChest", count = 1, r = 11, near = 40, inward = true },
		{ name = "W2_FrostRelic", count = 1, r = 10, near = 40, inward = true },
		-- then the rest
		{ name = "W2_FrostColumnFallen", count = 1, r = 18, near = 40 },
		{ name = "W2_FrostIceTower_A", count = 2, r = 15, near = 32 },
		{ name = "W2_FrostIceTower_B", count = 2, r = 16, near = 32 },
		{ name = "W2_FrostTree", count = 4, r = 14, near = 36 },
		{ name = "W2_FrostSpire", count = 3, r = 12, near = 34 },
		{ name = "W2_FrostTreeSmall", count = 5, r = 9, near = 42 },
		{ name = "W2_FrostColumn", count = 4, r = 9, near = 44 },
		{ name = "W2_FrostChest", count = 1, r = 11, near = 40, inward = true },
		{ name = "W2_FrostRelic", count = 1, r = 10, near = 40, inward = true },
		{ name = "W2_FrostRock_A", count = 4, r = 9, near = 36 },
		{ name = "W2_FrostRock_B", count = 4, r = 9, near = 36 },
		{ name = "W2_FrostDrift", count = 5, r = 9, near = 40, flat = true },
		{ name = "W2_FrostLantern", count = 8, r = 5, inward = true, scale = NumberRange.new(1, 1.1) },
	},
	hanging = {
		{ name = "W2_FrostIcicle_A", count = 7, r = 10 },
		{ name = "W2_FrostIcicle_B", count = 7, r = 8 },
		{ name = "W2_FrostCurtain", count = 5, r = 13 },
	},
	small = { W2_FrostSnowMound = 5, W2_FrostShards = 1, W2_FrostGrass = 3 },
	smallCount = 80,
	build = build,
} :: Types.Scenery
