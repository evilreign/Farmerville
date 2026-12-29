--!strict
-- The Breakthrough: the wall where the first dinosaurs appear. (Types.luau says what every field is.)
-- Up to the broken wall it is still the mine, and the miners' things stand where the valley is too
-- narrow for a chase anyway. Behind it lies the lost world, open in the middle for running.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Build = require(ReplicatedStorage.Shared.Util.Build)
local World2Layout = require(ReplicatedStorage.Shared.Config.World2Layout)
local Types = require(script.Parent.Types)

local WALL = World2Layout.BREAKTHROUGH.along -- studs in from the gate; the valley is about 140 wide there
local PI = math.pi

local function build(kit: Types.Kit, zone: { top: number, bottom: number })
	-- x is measured from the trail, along from the zone's gate
	local function spot(x: number, along: number): (number, number)
		local z = zone.top - along
		return kit.layout.trailX(z) + x, z
	end
	local function stand(name: string, x: number, along: number, yaw: number, r: number, opts: Types.Options?)
		local px, pz = spot(x, along)
		kit.put(name, px, pz, yaw, opts)
		kit.take(px, pz, r)
	end

	-- The wall, from one side of the cave to the other
	stand("W2_BreakBreachArch", 0, WALL, 0, 6)
	stand("W2_BreakWallA", -56.5, WALL, 0, 15)
	stand("W2_BreakWallB", 54.5, WALL, 0, 13)
	for x = -40, 40, 10 do
		local px, pz = spot(x, WALL)
		kit.take(px, pz, 9)
	end

	-- The light of the lost world falls out through the hole, onto the mine's floor
	local lightX, lightZ = spot(0, WALL + 14)
	local glow = Build.part({
		Name = "BreakthroughLight",
		Size = Vector3.new(1, 1, 1),
		CFrame = CFrame.new(kit.layout.toWorld(lightX, 18, lightZ)) * CFrame.Angles(math.rad(20), math.pi, 0), -- out to the gate, and down
		Transparency = 1,
		decor = true,
		Parent = kit.folder,
	})
	local beam = Instance.new("SpotLight")
	beam.Color = Color3.fromRGB(196, 255, 150)
	beam.Range = 56
	beam.Brightness = 3
	beam.Angle = 95
	beam.Shadows = false
	beam.Parent = glow

	-- What the miners left in front of it
	stand("W2_BreakDrill", -29, 37, PI, 10)
	stand("W2_BreakRailEnd", 27, 36, PI, 8)
	stand("W2_BreakScaffoldFrame", 47, 50, -0.12, 7)
	stand("W2_BreakBlastBox", -14, 25, 0.5, 5)
	stand("W2_BreakRubble", -45, 50, 0.3, 7)

	for along = 30, 50, 10 do -- nothing grows on this side
		for x = -60, 60, 12 do
			local px, pz = spot(x, along)
			kit.take(px, pz, 8)
		end
	end

	-- And just behind it
	stand("W2_BreakWarningSign", 17, 80, -0.25, 5)
	stand("W2_BreakLookoutFrame", -30, 84, PI, 9)
	stand("W2_BreakLanternPost", -14, 82, 0, 3)
	stand("W2_BreakLanternPost", 13, 108, PI, 3)

	-- Tracks: something big walked up to the wall, had a look and went back into the ferns
	local step = 12
	local from, to = Vector3.new(34, 0, 226), Vector3.new(4, 0, 92)
	local way = (to - from).Unit
	local aside = Vector3.new(way.Z, 0, -way.X)
	for i = 0, math.floor((to - from).Magnitude / step) do
		local p = from + way * (i * step) + aside * (if i % 2 == 0 then 2.6 else -2.6)
		local z = zone.top - p.Z
		-- `along` grows towards -Z, so the way it walks is (way.X, -way.Z) in the zone
		kit.put("W2_BreakFootprint", p.X, z, kit.facing(way.X, -way.Z), { flat = true, sink = -0.13 }) -- on the floor of W2_Path_3
	end

	-- Plants with wide crowns may lean over each other and the walls, but not over the trail: `foot` is
	-- the room their foot needs, `crown` how far they reach. Each goes where most room is left, of a few tries.
	local function grow(name: string, count: number, foot: number, crown: number, near: number, from: number, upTo: number, opts: { flat: boolean?, inward: boolean? }?)
		local o = opts or {}
		local mine: { Vector3 } = {}
		for _ = 1, count do
			local best: Vector3?, room = nil, -1
			for _ = 1, 160 do
				local x, z = kit.rng:NextNumber(-80, 80), kit.rng:NextNumber(zone.bottom, zone.top - WALL - 12)
				if kit.open(x, z, foot) and math.abs(x - kit.layout.trailX(z)) > 9 + crown and kit.layout.floorDistance(x, z) > -near then
					local gap = math.huge
					for _, p in mine do
						gap = math.min(gap, (p.X - x) ^ 2 + (p.Z - z) ^ 2)
					end
					if gap > room then
						best, room = Vector3.new(x, 0, z), gap
					end
				end
			end
			if not best then
				return
			end
			table.insert(mine, best)
			local yaw = if o.inward then kit.facing(kit.layout.trailX(best.Z) - best.X, 0) + kit.rng:NextNumber(-0.3, 0.3) else kit.rng:NextNumber(0, 2 * PI)
			kit.put(name, best.X, best.Z, yaw, { scale = kit.rng:NextNumber(from, upTo), flat = o.flat })
			kit.take(best.X, best.Z, foot)
		end
	end
	grow("W2_BreakFossilSlab", 2, 11, 11, 24, 1, 1.1, { inward = true })
	grow("W2_BreakDigFrame", 2, 9, 11, 30, 1, 1, { inward = true })
	grow("W2_BreakGreatPine", 6, 6, 18, 30, 0.82, 0.95)
	grow("W2_BreakTreeFern", 13, 3.5, 15, 44, 0.7, 1)
	grow("W2_BreakCycad", 11, 4, 11.5, 48, 0.8, 1.1)
	grow("W2_BreakFernBush", 24, 3.5, 7, 52, 0.8, 1.3, { flat = true })
end

return {
	look = {
		ambient = Color3.fromRGB(196, 200, 164),
		haze = Color3.fromRGB(174, 196, 146),
		density = 0.26,
		tint = Color3.fromRGB(255, 246, 214),
	},
	floor = Enum.Material.Asphalt,
	beyond = { along = WALL, floor = Enum.Material.LeafyGrass }, -- the sheet of ground in W2_Path_3 fades one into the other (BLENDS in world2_paths.py)
	wall = Enum.Material.Rock,
	props = {
		{ name = "W2_BreakFallenTrunk", count = 3, r = 9, near = 40 },
		{ name = "W2_BreakAmber", count = 6, r = 6, near = 44, inward = true },
		{ name = "W2_BreakHorsetails", count = 9, r = 4.5, near = 42, scale = NumberRange.new(0.85, 1.3) },
		{ name = "W2_BreakLanternPost", count = 2, r = 3, near = 60, inward = true },
	},
	hanging = {
		{ name = "W2_BreakSunstone", count = 7, r = 12, scale = NumberRange.new(0.9, 1.3) },
		{ name = "W2_BreakVines", count = 14, r = 6, scale = NumberRange.new(0.9, 1.4) },
	},
	small = { W2_BreakSprout = 3, W2_BreakChips = 1 },
	smallCount = 90,
	build = build,
} :: Types.Scenery
