--!strict
-- Lava Fields: a river of lava runs from three great falls, beside the trail and under a
-- bridge, to a warm pool among fire lilies. (Types.luau says what every field is.)
local Types = require(script.Parent.Types)

-- The landmark, with its back to the west wall and a little turned to whoever comes up the trail.
local FALLS = { x = -58.5, along = 324, yaw = 1.3 }
local SPOUT = Vector3.new(-0.15, 0, 16) -- where its lava runs out over the rim, from its middle

-- The river's pieces: where each one's lava comes in and goes out, from its middle, and which
-- way it runs there (as a yaw). Turned back to front, a piece bends or bows the other way.
type Piece = { from: Vector3, to: Vector3, yawFrom: number, yawTo: number }
local HALF_BEND = math.rad(24)
local PIECES: { [string]: Piece } = {
	W2_LavaRiver_A = { from = Vector3.new(-23, 0, 2.05), to = Vector3.new(23, 0, 2.05), yawFrom = math.pi / 2, yawTo = math.pi / 2 },
	W2_LavaRiver_B = {
		from = Vector3.new(-12.2, 0, -1.74),
		to = Vector3.new(12.2, 0, -1.74),
		yawFrom = math.pi / 2 - HALF_BEND,
		yawTo = math.pi / 2 + HALF_BEND,
	},
}
-- From the falls towards the zone's gate: { piece, back to front, turned on by }.
local RIVER = {
	{ "W2_LavaRiver_B", true, -0.28 },
	{ "W2_LavaRiver_B", true, -0.07 },
	{ "W2_LavaRiver_B", false, 0.14 },
	{ "W2_LavaRiver_A", false, 0.07 },
	{ "W2_LavaRiver_A", true, -0.14 },
	{ "W2_LavaRiver_B", true, -0.07 },
}
local BRIDGE_AFTER = 4 -- the bridge spans the river at the end of this piece
local POOL_REACH = 8.5 -- from the pool's middle to the river's end in its rim

-- What stands where: { model, x, studs in, looks towards x, studs in, room, options }.
local PLACES = {
	-- Way in: lamps, and a small fall on the left before the first arch.
	{ "W2_LavaLamp", -10, 36, 2, 36, 3 },
	{ "W2_LavaLamp", 14.5, 36, 2, 36, 3 },
	{ "W2_LavaCascade", -59, 70, -20, 50, 12 },
	{ "W2_LavaFireLily", -42, 78, 0, 60, 4, { lamp = false } },
	{ "W2_LavaBasaltSteps", 58, 66, 20, 46, 14 },
	{ "W2_LavaObsidianShards", -33, 36, 0, 20, 6 },
	-- The pool where the river ends: a garden of fire lilies.
	{ "W2_LavaFireLily", -46, 141, -33, 131, 4, { scale = 1.15 } },
	{ "W2_LavaFireLily", -49, 128, -33, 131, 4 },
	{ "W2_LavaFireLily", -40, 116, -33, 131, 4, { scale = 1.25 } },
	{ "W2_LavaLamp", -19, 121, -33, 131, 3 },
	{ "W2_LavaObsidianShards", -61, 125, -33, 131, 6.5, { scale = 1.15 } },
	{ "W2_LavaBasaltSteps", -60, 102, -20, 110, 14 },
	-- East: a fall between two tunnels.
	{ "W2_LavaCascade", 65, 167, 5, 163, 12, { scale = 1.15 } },
	{ "W2_LavaFireLily", 49, 157, 5, 150, 4, { scale = 1.2, lamp = false } },
	{ "W2_LavaFireLily", 47, 179, 5, 165, 4, { lamp = false } },
	{ "W2_LavaLamp", 37, 168, 5, 168, 3 },
	-- West: over the bridge to the forge, by the river's warmth.
	{ "W2_LavaMagmaForge", -61, 209, -20, 206, 11, { scale = 1.1 } },
	{ "W2_LavaLamp", -45, 198, -30, 206, 3 },
	{ "W2_LavaLamp", -45, 218, -30, 206, 3 },
	{ "W2_LavaBasaltBoulders", -68, 192, -30, 206, 7 },
	{ "W2_LavaObsidianShards", -63, 228, -30, 206, 6.5 },
	-- East: the little volcano.
	{ "W2_LavaVolcanoCone", 53, 262, 0, 236, 19, { scale = 1.15 } },
	{ "W2_LavaFireLily", 29, 270, 0, 240, 4, { scale = 1.2, lamp = false } },
	{ "W2_LavaFireLily", 34, 244, 0, 230, 4, { lamp = false } },
	-- Round the falls, and the far corner across from them.
	{ "W2_LavaFireLily", -35, 342, 0, 310, 4, { scale = 1.3, lamp = false } },
	{ "W2_LavaObsidianShards", -44, 356, 0, 320, 6.5, { scale = 1.2 } },
	{ "W2_LavaLamp", -27, 334, 0, 320, 3 },
	{ "W2_LavaCascade", 59, 350, 0, 320, 12, { scale = 1.1 } },
	{ "W2_LavaFireLily", 41, 342, 0, 310, 4, { scale = 1.2, lamp = false } },
	{ "W2_LavaObsidianShards", 58, 331, 0, 310, 6.5, { scale = 1.25 } },
	{ "W2_LavaLamp", -12, 383, 0, 383, 3 },
}

local LAVA_LIGHT = Color3.fromRGB(255, 118, 34)

-- Long stones from the ceiling: { x, studs in, scale }.
local HANGING = {
	{ -26, 74, 1.1 }, { 32, 92, 1.3 }, { 4, 118, 0.9 }, { -44, 122, 1.2 }, { 46, 138, 1 }, { -10, 156, 1.35 }, { 28, 178, 1.1 },
	{ -46, 190, 1 }, { 10, 208, 1.2 }, { 44, 222, 1.3 }, { -26, 236, 1.1 }, { 18, 268, 1.35 }, { -40, 278, 1 }, { 38, 304, 1.1 }, { 4, 322, 1.2 },
}
local PLATE, PLATE_REACH = 1.8, 8 -- how thick and how wide the stone is that they hang from

-- Lamps along the trail: { studs in, side }.
local TRAIL_LAMPS = { { 100, -1 }, { 146, 1 }, { 170, -1 }, { 232, 1 }, { 276, 1 } }

-- Kept open, so that nothing hides the scene behind: { x, studs in, room }.
local CLEAR = { { -47, 293, 9 }, { -43, 208, 9 }, { 25, 250, 9 }, { 50, 166, 6 }, { -46, 60, 6 } }

local function build(kit: Types.Kit, zone)
	local layout = kit.layout
	-- One light for each thing that glows: its gold streaks need none of their own.
	local function put(name: string, x: number, z: number, yaw: number, opts: any?, range: number?): Model?
		local o = table.clone(opts or {})
		local dark = o.lamp == false
		o.lamp = false
		local model = kit.put(name, x, z, yaw, o)
		local lava = model and model:FindFirstChild("GlowLava", true)
		if lava and lava:IsA("BasePart") and not dark then
			kit.lamp(lava, LAVA_LIGHT, range or 22, if range then 1.6 else 1.1)
		end
		return model
	end
	-- The falls light up everything round them.
	put("W2_LavaFalls", FALLS.x, zone.top - FALLS.along, FALLS.yaw, nil, 60)
	for side = -1, 1 do
		local turn = CFrame.Angles(0, FALLS.yaw, 0)
		local p = turn * Vector3.new(side * 22, 0, 0)
		kit.take(FALLS.x + p.X, zone.top - FALLS.along + p.Z, 17)
	end

	-- The river, piece by piece.
	local yaw = FALLS.yaw
	local spout = CFrame.Angles(0, yaw, 0) * SPOUT
	local at = Vector3.new(FALLS.x, 0, zone.top - FALLS.along) + spout
	for i, step in RIVER do
		local name, back = step[1] :: string, step[2] :: boolean
		local piece = PIECES[name]
		local from, to = piece.from, piece.to
		local yawFrom, yawTo = piece.yawFrom, piece.yawTo
		if back then
			from, to, yawFrom, yawTo = to, from, yawTo + math.pi, yawFrom + math.pi
		end
		local turned = yaw + (step[3] :: number) - yawFrom
		local turn = CFrame.Angles(0, turned, 0)
		local middle = at - turn * from
		put(name, middle.X, middle.Z, turned, { flat = true, lamp = i % 2 == 0 })
		local stop = middle + turn * to
		for t = 0, 1, 0.25 do
			local p = at:Lerp(stop, t)
			kit.take(p.X, p.Z, 7)
		end
		at, yaw = stop, turned + yawTo
		if i == BRIDGE_AFTER then
			put("W2_LavaStoneBridge", at.X, at.Z, yaw)
			local along = CFrame.Angles(0, yaw, 0) * Vector3.new(14, 0, 0)
			kit.take(at.X - along.X, at.Z - along.Z, 7)
			kit.take(at.X + along.X, at.Z + along.Z, 7)
		end
	end
	local pool = at + CFrame.Angles(0, yaw, 0) * Vector3.new(0, 0, POOL_REACH)
	put("W2_LavaPool", pool.X, pool.Z, yaw + math.pi)
	kit.take(pool.X, pool.Z, 11)

	for _, place in PLACES do
		local name, x, along = place[1] :: string, place[2] :: number, place[3] :: number
		local towardX, towardAlong = place[4] :: number, place[5] :: number
		put(name, x, zone.top - along, kit.facing(towardX - x, along - towardAlong), place[7] :: any)
		kit.take(x, zone.top - along, place[6] :: number)
	end
	for _, spot in CLEAR do
		kit.take(spot[1], zone.top - spot[2], spot[3])
	end
	-- Where the ceiling slopes they go deeper into it, so that no edge of the plate shows.
	for _, spot in HANGING do
		local x, z, scale = spot[1], zone.top - spot[2], spot[3]
		local model = kit.hang("W2_LavaHangingBasalt", x, z, kit.rng:NextNumber(0, math.pi * 2), { scale = scale, lamp = false })
		local highest = 0
		for turn = 0, 7 do
			local a = turn * math.pi / 4
			highest = math.max(highest, kit.headroom(x + math.cos(a) * PLATE_REACH * scale, z + math.sin(a) * PLATE_REACH * scale))
		end
		local lift = highest + PLATE * scale - (kit.headroom(x, z) + 2.5)
		if model and lift > 0 then
			model:PivotTo(model:GetPivot() + Vector3.new(0, lift, 0))
		end
	end
	for _, lamp in TRAIL_LAMPS do
		local z = zone.top - lamp[1]
		local x = layout.trailX(z) + lamp[2] * 11.5
		put("W2_LavaLamp", x, z, kit.facing(-lamp[2], 0))
		kit.take(x, z, 2.5)
	end
end

return {
	look = {
		ambient = Color3.fromRGB(204, 164, 146),
		haze = Color3.fromRGB(176, 108, 80),
		density = 0.28,
		tint = Color3.fromRGB(255, 238, 222),
	},
	floor = Enum.Material.Pavement,
	wall = Enum.Material.Basalt,
	acrossTrail = {
		{ name = "W2_LavaEmberArch", along = 58, r = 22, scale = 1.1 },
		{ name = "W2_LavaEmberArch", along = 362, r = 22, scale = 1.05 },
	},
	props = {
		{ name = "W2_LavaBasaltBoulders", count = 10, r = 7.5, near = 24, scale = NumberRange.new(0.9, 1.3) },
		{ name = "W2_LavaObsidianShards", count = 3, r = 6.5, near = 30 },
		{ name = "W2_LavaFireLily", count = 7, r = 4, near = 46, lamp = false },
	},
	small = { W2_LavaEmberStone = 1 },
	smallCount = 45,
	keepWall = { { side = -1, along = 324, room = 35 } },
	build = build,
} :: Types.Scenery
