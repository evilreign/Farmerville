--!strict
-- Bone Canyon: a canyon under the earth where giants of the past lie asleep. The way in leads under a rib arch,
-- past the explorers' dig, to the giant itself, which lies between the two eastern tunnels with its face to whoever
-- comes in. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

local PILLAR = 38 -- the height of W2_BoneCanyonPillar

-- The giant: between the lanes of the two eastern tunnels, which leave it 78 studs.
local GIANT = { along = 209, x = 47, scale = 0.84 }

type Spot = { name: string, side: number, along: number, wall: number, r: number, look: number?, scale: number?, lamp: boolean? }
-- `side` -1 west, 1 east; `along` studs in; `wall` studs from the wall to its middle; faces the trail `look` studs further
-- in (below 0: back towards the way in).
local SCENES: { Spot } = {
	-- Left of the way in: two tusks before a column, and a back that rises out of the ground.
	{ name = "W2_BoneTuskPair", side = -1, along = 47, wall = 14, r = 8, look = -20 },
	{ name = "W2_BoneSpineRidge", side = -1, along = 88, wall = 21, r = 12 },
	-- Right: the explorers' dig, with what they have found so far.
	{ name = "W2_BoneDigCamp", side = 1, along = 100, wall = 17, r = 13, look = -34 },
	{ name = "W2_BoneFossilSlab", side = 1, along = 72, wall = 13, r = 8, look = -30 },
	{ name = "W2_BoneHalf", side = 1, along = 80, wall = 31, r = 5 },
	{ name = "W2_BoneCanyonRock", side = 1, along = 124, wall = 18, r = 7 },
	-- Left, across from the giant: a cage of ribs to run through.
	{ name = "W2_BoneRibCageArch", side = -1, along = 167, wall = 29, r = 13 },
	-- Left, further in: the explorers' finds, set up to look at.
	{ name = "W2_BoneFossilSlabLeaf", side = -1, along = 249, wall = 17, r = 8, look = -6 },
	{ name = "W2_BoneFossilSlab", side = -1, along = 269, wall = 17, r = 8, look = 6 },
	-- Right, past the second tunnel: the legs of a giant that is still standing, and the back of one that isn't.
	{ name = "W2_BoneGiantLeg", side = 1, along = 299, wall = 25, r = 7, look = -26, scale = 1.35 },
	{ name = "W2_BoneGiantLeg", side = 1, along = 322, wall = 22, r = 7, look = -26, scale = 1.35 },
	{ name = "W2_BoneSpineRidge", side = 1, along = 352, wall = 16, r = 12, look = -20 },
	-- Left, before the way out: a great horned head, asleep.
	{ name = "W2_BoneDragonSkull", side = -1, along = 340, wall = 17, r = 12, look = -34, scale = 1.3 },
}
-- Columns of rock from floor to ceiling: { side, studs in, studs from the wall }.
local PILLARS = { { 1, 48, 10 }, { -1, 57, 7 }, { -1, 167, 5 }, { 1, 209, 3 }, { -1, 260, 4 }, { 1, 308, 4 }, { -1, 368, 9 }, { 1, 376, 8 } }
-- Lanterns beside the trail: { side, studs in }.
local LANTERNS = { { 1, 36 }, { -1, 98 }, { 1, 132 }, { -1, 176 }, { 1, 184 }, { -1, 236 }, { 1, 240 }, { -1, 288 }, { 1, 312 }, { -1, 340 }, { 1, 368 } }

local function build(kit: Types.Kit, zone)
	local layout = kit.layout
	local function towardsTrail(x: number, z: number, look: number): number
		return kit.facing(layout.trailX(z - look) - x, -look)
	end

	local z = zone.top - GIANT.along
	kit.put("W2_BoneGiantSkeletonFrame", GIANT.x, z, kit.facing(-1, 0), { scale = GIANT.scale })
	for along = -30, 30, 15 do
		kit.take(GIANT.x, z + along, 15)
	end

	for _, s in SCENES do
		local at = zone.top - s.along
		local x = s.side * (layout.halfWidth(at, s.side) - s.wall)
		kit.put(s.name, x, at, towardsTrail(x, at, s.look or 0), { scale = s.scale, lamp = s.lamp })
		kit.take(x, at, s.r)
	end

	for _, p in PILLARS do
		local side, at = p[1], zone.top - p[2]
		local x = side * (layout.halfWidth(at, side) - p[3])
		local scale = (kit.ceilingY(x, at) + 2) / PILLAR
		kit.put("W2_BoneCanyonPillar", x, at, kit.facing(-side, 0), { scale = scale })
		-- The ceiling rises away from the wall: a head of rock closes the gap on that side.
		kit.hang("W2_BoneCanyonCap", x - side * 4, at, kit.facing(-side, 0), { scale = scale })
		kit.take(x, at, 9 * scale)
	end

	for _, l in LANTERNS do
		local at = zone.top - l[2]
		local x = layout.trailX(at) + l[1] * 15
		-- The lantern hangs towards the trail.
		kit.put("W2_BoneLantern", x, at, if l[1] > 0 then math.pi else 0)
		kit.take(x, at, 3.5)
	end
end

return {
	look = {
		ambient = Color3.fromRGB(190, 150, 132),
		haze = Color3.fromRGB(182, 124, 94),
		density = 0.28,
		tint = Color3.fromRGB(255, 238, 222),
	},
	floor = Enum.Material.Pavement,
	wall = Enum.Material.Basalt,
	acrossTrail = {
		{ name = "W2_BoneRibArch", along = 92, r = 28, scale = 1.15 },
		{ name = "W2_BoneRibArch", along = 326, r = 28, scale = 1.05 },
	},
	props = {
		{ name = "W2_BoneCanyonRock", count = 16, r = 7, near = 22, inward = true, scale = NumberRange.new(0.9, 1.4) },
		{ name = "W2_BoneTuskPair", count = 2, r = 8, near = 26, inward = true },
		{ name = "W2_BoneHalf", count = 7, r = 6, near = 44, inward = true, scale = NumberRange.new(0.9, 1.4) },
	},
	hanging = {
		{ name = "W2_BoneStoneDrip", count = 16, r = 9, scale = NumberRange.new(0.8, 1.7) },
	},
	small = { W2_BonePebble = 1 },
	smallCount = 50,
	build = build,
} :: Types.Scenery
