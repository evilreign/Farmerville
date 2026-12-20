-- Water container builders (no rarity: bigger holds more, fancier lasts longer).
-- Each builder adds parts to `model` around the origin, base at Y = 0, inside
-- `size`, front facing -Z. The Root part is added by Models/init.luau.

local Build = require(script.Parent.Parent.Parent.Util.Build)

local MAT = Enum.Material
local rgb = Color3.fromRGB
local rad = math.rad
local TAU = math.pi * 2

local WATER = rgb(64, 120, 140)
local OAK = rgb(139, 104, 72)
local DARK_TIMBER = rgb(86, 62, 44)
local IRON = rgb(58, 56, 58)
local STONE = rgb(150, 144, 132)
local COPPER = rgb(184, 115, 70)
local PATINA = rgb(98, 152, 132)

local function tilt(rng: Random, deg: number): CFrame
	return CFrame.Angles(
		rad(rng:NextNumber(-deg, deg)),
		rad(rng:NextNumber(-deg, deg)),
		rad(rng:NextNumber(-deg, deg))
	)
end

-- A flat water surface disc or block (decor).
local function waterDisc(model: Model, cf: CFrame, diameter: number)
	return Build.cylinder({
		Name = "Water",
		Height = 0.06,
		Diameter = diameter,
		CFrame = cf,
		Material = MAT.Glass,
		Color = WATER,
		Transparency = 0.35,
		Reflectance = 0.15,
		decor = true,
		Parent = model,
	})
end

local function waterBlock(model: Model, cf: CFrame, size: Vector3)
	return Build.part({
		Name = "Water",
		Size = size,
		CFrame = cf,
		Material = MAT.Glass,
		Color = WATER,
		Transparency = 0.35,
		Reflectance = 0.15,
		decor = true,
		Parent = model,
	})
end

local function tuft(model: Model, pos: Vector3, rng: Random, scale: number?)
	local s = scale or 1
	for i = 1, 3 do
		local h = rng:NextNumber(0.35, 0.75) * s
		Build.wedge({
			Name = "Grass",
			Size = Vector3.new(0.06, h, 0.3 * s),
			CFrame = CFrame.new(pos + Vector3.new(rng:NextNumber(-0.15, 0.15), h / 2, rng:NextNumber(-0.12, 0.12)))
				* CFrame.Angles(rad(rng:NextNumber(-12, 12)), rad(i * 120 + rng:NextNumber(-20, 20)), 0),
			Material = MAT.Grass,
			Color = Build.vary(rgb(104, 140, 60), rng, 0.02, 0.1, 0.12),
			decor = true,
			Parent = model,
		})
	end
end

-- A ring of wooden staves (barrels, buckets, tanks). flare > 0 widens the top.
local function staves(model: Model, base: CFrame, radius: number, height: number, n: number, thick: number, color: Color3, rng: Random, flare: number)
	local w = TAU * radius / n * 1.06
	for i = 1, n do
		local a = (i / n) * TAU
		Build.part({
			Name = "Stave",
			Size = Vector3.new(w, height, thick),
			CFrame = base * CFrame.Angles(0, a, 0) * CFrame.new(0, height / 2, -radius) * CFrame.Angles(rad(-flare), 0, 0),
			Material = MAT.Wood,
			Color = Build.vary(color, rng, 0.012, 0.05, 0.08),
			Parent = model,
		})
	end
end

local function hoop(model: Model, cf: CFrame, diameter: number, color: Color3?)
	return Build.cylinder({
		Name = "Hoop",
		Height = 0.16,
		Diameter = diameter,
		CFrame = cf,
		Material = MAT.CorrodedMetal,
		Color = color or IRON,
		decor = true,
		Parent = model,
	})
end

-- A curved handle made of short cylinder segments.
local function arcHandle(model: Model, centre: Vector3, radiusX: number, rise: number, lean: number, diameter: number, color: Color3, material: Enum.Material)
	local segs = 6
	local prev
	for k = 0, segs do
		local t = k / segs * math.pi
		local up = math.sin(t) * rise
		local p = centre + Vector3.new(math.cos(t) * radiusX, up * math.cos(lean), up * math.sin(lean))
		if prev then
			Build.cylinderBetween(prev, p, diameter, {
				Name = "Handle",
				Material = material,
				Color = color,
				decor = true,
				Parent = model,
			})
		end
		prev = p
	end
end

local items = {}

---------------------------------------------------------------------------
-- Wooden Water Bucket (3 x 3 x 3)
---------------------------------------------------------------------------
items.water_bucket = function(model: Model, size: Vector3, rng: Random)
	local r0 = 1.0
	local h = 2.0
	local flare = 4
	local function rAt(y)
		return r0 + (y - h / 2) * math.tan(rad(flare))
	end
	-- Damp ground patch.
	Build.cylinder({
		Name = "WetGround",
		Height = 0.05,
		Diameter = 2.9,
		CFrame = CFrame.new(0.1, 0.025, 0.05),
		Material = MAT.Mud,
		Color = rgb(84, 70, 52),
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "Bottom",
		Height = 0.2,
		Diameter = 2 * rAt(0.1),
		CFrame = CFrame.new(0, 0.12, 0),
		Material = MAT.Wood,
		Color = DARK_TIMBER,
		Parent = model,
	})
	staves(model, CFrame.new(0, 0.02, 0), r0, h, 12, 0.14, OAK, rng, flare)
	for _, y in { 0.38, 1.66 } do
		hoop(model, CFrame.new(0, y, 0), 2 * rAt(y) + 0.2)
	end
	waterDisc(model, CFrame.new(0, 1.76, 0), 2 * rAt(1.76) - 0.1)
	-- Iron ears and a bail handle resting back.
	for _, s in { -1, 1 } do
		Build.part({
			Name = "Ear",
			Size = Vector3.new(0.12, 0.34, 0.24),
			CFrame = CFrame.new(s * (rAt(1.9) + 0.1), 1.9, 0),
			Material = MAT.CorrodedMetal,
			Color = IRON,
			decor = true,
			Parent = model,
		})
	end
	arcHandle(model, Vector3.new(0, 1.92, 0), rAt(1.9) + 0.14, 0.95, rad(28), 0.08, rgb(70, 64, 60), MAT.CorrodedMetal)
	-- A wooden dipper hooked over the rim.
	local cupPos = Vector3.new(0.35, 1.72, -0.25)
	Build.cylinder({
		Name = "DipperCup",
		Height = 0.32,
		Diameter = 0.55,
		CFrame = CFrame.new(cupPos),
		Material = MAT.Wood,
		Color = rgb(166, 128, 88),
		decor = true,
		Parent = model,
	})
	Build.cylinderBetween(cupPos + Vector3.new(0.1, 0.1, -0.1), Vector3.new(0.95, 2.4, -1.15), 0.1, {
		Name = "DipperHandle",
		Material = MAT.Wood,
		Color = rgb(150, 112, 76),
		decor = true,
		Parent = model,
	})
	tuft(model, Vector3.new(-1.1, 0, -0.9), rng, 0.9)
	tuft(model, Vector3.new(1.15, 0, 0.8), rng, 0.8)
end

---------------------------------------------------------------------------
-- Timber Water Trough (8 x 3 x 4)
---------------------------------------------------------------------------
items.water_trough_small = function(model: Model, size: Vector3, rng: Random)
	-- Two sled-runner feet.
	for _, x in { -2.9, 2.9 } do
		Build.part({
			Name = "Foot",
			Size = Vector3.new(0.7, 0.6, 3.8),
			CFrame = CFrame.new(x, 0.3, 0) * tilt(rng, 1),
			Material = MAT.Wood,
			Color = Build.vary(DARK_TIMBER, rng),
			Parent = model,
		})
	end
	Build.part({
		Name = "Floor",
		Size = Vector3.new(7.3, 0.3, 2.7),
		CFrame = CFrame.new(0, 0.75, 0),
		Material = MAT.WoodPlanks,
		Color = rgb(96, 72, 50),
		Parent = model,
	})
	-- Side boards, two per side, each a slightly different weathered tone.
	for _, side in { -1, 1 } do
		for i, y in { 1.2, 2.0 } do
			Build.part({
				Name = "SideBoard",
				Size = Vector3.new(7.5, 0.8, 0.24),
				CFrame = CFrame.new(0, y, side * 1.36) * CFrame.Angles(0, 0, rad(rng:NextNumber(-0.4, 0.4))),
				Material = MAT.WoodPlanks,
				Color = Build.vary(i == 2 and rgb(150, 116, 82) or rgb(128, 96, 66), rng),
				Parent = model,
			})
		end
		-- Sun-bleached cap rail.
		Build.part({
			Name = "CapRail",
			Size = Vector3.new(7.8, 0.14, 0.42),
			CFrame = CFrame.new(0, 2.47, side * 1.36),
			Material = MAT.Wood,
			Color = Build.vary(rgb(176, 146, 110), rng),
			Parent = model,
		})
		-- Darker water-stain line just under the rim on the inside face.
		Build.part({
			Name = "Stain",
			Size = Vector3.new(7.2, 0.5, 0.04),
			CFrame = CFrame.new(0, 2.0, side * 1.22),
			Material = MAT.Wood,
			Color = rgb(78, 62, 46),
			decor = true,
			Parent = model,
		})
	end
	for _, s in { -1, 1 } do
		Build.part({
			Name = "EndBoard",
			Size = Vector3.new(0.3, 1.9, 2.96),
			CFrame = CFrame.new(s * 3.62, 1.55, 0),
			Material = MAT.WoodPlanks,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
		-- Iron corner straps (L brackets) on all four corners.
		for _, side in { -1, 1 } do
			Build.part({
				Name = "Strap",
				Size = Vector3.new(0.5, 1.5, 0.06),
				CFrame = CFrame.new(s * 3.45, 1.6, side * 1.5),
				Material = MAT.CorrodedMetal,
				Color = IRON,
				decor = true,
				Parent = model,
			})
			Build.part({
				Name = "Strap",
				Size = Vector3.new(0.06, 1.5, 0.5),
				CFrame = CFrame.new(s * 3.8, 1.6, side * 1.25),
				Material = MAT.CorrodedMetal,
				Color = IRON,
				decor = true,
				Parent = model,
			})
		end
	end
	waterBlock(model, CFrame.new(0, 2.2, 0), Vector3.new(7.0, 0.06, 2.4))
	-- A floating leaf or two.
	for _ = 1, 2 do
		Build.part({
			Name = "Leaf",
			Size = Vector3.new(0.3, 0.02, 0.18),
			CFrame = CFrame.new(rng:NextNumber(-3, 3), 2.24, rng:NextNumber(-0.9, 0.9)) * CFrame.Angles(0, rad(rng:NextNumber(0, 180)), 0),
			Material = MAT.LeafyGrass,
			Color = Build.vary(rgb(150, 132, 60), rng),
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "Puddle",
		Size = Vector3.new(2.2, 0.04, 1.4),
		CFrame = CFrame.new(1.6, 0.02, -1.7),
		Material = MAT.Mud,
		Color = rgb(80, 66, 50),
		decor = true,
		Parent = model,
	})
	for _, p in { Vector3.new(-3.7, 0, -1.6), Vector3.new(3.7, 0, 1.6), Vector3.new(-0.8, 0, 1.75) } do
		tuft(model, p, rng)
	end
end

---------------------------------------------------------------------------
-- Stone Water Trough (12 x 4 x 5)
---------------------------------------------------------------------------
items.water_trough_stone = function(model: Model, size: Vector3, rng: Random)
	local granite = rgb(140, 136, 128)
	for _, x in { -4.3, 4.3 } do
		Build.part({
			Name = "Plinth",
			Size = Vector3.new(1.8, 0.9, 4.4),
			CFrame = CFrame.new(x, 0.45, 0) * CFrame.Angles(0, rad(rng:NextNumber(-1.5, 1.5)), 0),
			Material = MAT.Granite,
			Color = Build.vary(rgb(118, 114, 108), rng),
			Parent = model,
		})
		Build.part({
			Name = "Moss",
			Size = Vector3.new(1.4, 0.12, 1.2),
			CFrame = CFrame.new(x + rng:NextNumber(-0.2, 0.2), 0.9, rng:NextNumber(-1.6, -1.2)),
			Material = MAT.LeafyGrass,
			Color = Build.vary(rgb(84, 110, 54), rng),
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "Basin",
		Size = Vector3.new(11.0, 0.6, 3.6),
		CFrame = CFrame.new(0, 1.2, 0),
		Material = MAT.Granite,
		Color = Build.vary(granite, rng),
		Parent = model,
	})
	for _, side in { -1, 1 } do
		Build.part({
			Name = "Wall",
			Size = Vector3.new(11.6, 2.7, 0.7),
			CFrame = CFrame.new(0, 0.9 + 1.35, side * 1.95),
			Material = MAT.Granite,
			Color = Build.vary(granite, rng, 0.01, 0.03, 0.05),
			Parent = model,
		})
		Build.part({
			Name = "Rim",
			Size = Vector3.new(11.9, 0.3, 0.9),
			CFrame = CFrame.new(0, 3.75, side * 1.95),
			Material = MAT.Granite,
			Color = Build.vary(rgb(158, 152, 142), rng),
			Parent = model,
		})
		-- Rounded outer lip of the rim.
		Build.cylinder({
			Name = "RimLip",
			Height = 11.9,
			Diameter = 0.34,
			CFrame = CFrame.new(0, 3.68, side * 2.38) * CFrame.Angles(0, 0, rad(90)),
			Material = MAT.Granite,
			Color = rgb(150, 145, 136),
			decor = true,
			Parent = model,
		})
		-- Darker weathering streaks down the outer face.
		for _ = 1, 3 do
			Build.part({
				Name = "Streak",
				Size = Vector3.new(rng:NextNumber(0.3, 0.7), rng:NextNumber(1.0, 2.0), 0.04),
				CFrame = CFrame.new(rng:NextNumber(-5, 5), rng:NextNumber(2.2, 2.8), side * 2.31),
				Material = MAT.Granite,
				Color = rgb(104, 104, 98),
				decor = true,
				Parent = model,
			})
		end
	end
	for _, s in { -1, 1 } do
		Build.part({
			Name = "EndWall",
			Size = Vector3.new(0.7, 2.7, 3.2),
			CFrame = CFrame.new(s * 5.45, 2.25, 0),
			Material = MAT.Granite,
			Color = Build.vary(granite, rng),
			Parent = model,
		})
		Build.part({
			Name = "EndRim",
			Size = Vector3.new(0.9, 0.29, 3.1),
			CFrame = CFrame.new(s * 5.5, 3.745, 0),
			Material = MAT.Granite,
			Color = Build.vary(rgb(158, 152, 142), rng),
			Parent = model,
		})
	end
	-- A carved overflow notch with a little drip channel at one end.
	Build.part({
		Name = "Notch",
		Size = Vector3.new(0.92, 0.2, 0.6),
		CFrame = CFrame.new(5.5, 3.62, -0.6),
		Material = MAT.Granite,
		Color = rgb(96, 96, 92),
		decor = true,
		Parent = model,
	})
	waterBlock(model, CFrame.new(0, 3.3, 0), Vector3.new(10.4, 0.06, 3.2))
	-- Moss on the rim corners and wet stain at the foot.
	for _, p in { Vector3.new(-5.6, 3.92, 2.1), Vector3.new(5.4, 3.92, -2.0) } do
		Build.part({
			Name = "Moss",
			Size = Vector3.new(0.9, 0.08, 0.7),
			CFrame = CFrame.new(p) * CFrame.Angles(0, rad(rng:NextNumber(0, 90)), 0),
			Material = MAT.LeafyGrass,
			Color = Build.vary(rgb(88, 116, 56), rng),
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "WetGround",
		Size = Vector3.new(2.4, 0.04, 1.6),
		CFrame = CFrame.new(5.2, 0.02, -1.6),
		Material = MAT.Mud,
		Color = rgb(78, 66, 52),
		decor = true,
		Parent = model,
	})
	-- Pebbles and grass around the base.
	for i = 1, 5 do
		local d = rng:NextNumber(0.3, 0.6)
		Build.ball({
			Name = "Pebble",
			Diameter = d,
			CFrame = CFrame.new(rng:NextNumber(-5.5, 5.5), d * 0.3, (i % 2 == 0 and 1 or -1) * rng:NextNumber(2.35, 2.5)),
			Material = MAT.Pebble,
			Color = Build.vary(STONE, rng, 0.02, 0.05, 0.12),
			decor = true,
			Parent = model,
		})
	end
	for _, p in { Vector3.new(-3, 0, -2.45), Vector3.new(2.5, 0, 2.45), Vector3.new(-5.6, 0, 2.3), Vector3.new(0.5, 0, -2.4) } do
		tuft(model, p, rng, 1.1)
	end
end

---------------------------------------------------------------------------
-- Rain Barrel Collector (5 x 8 x 5)
---------------------------------------------------------------------------
items.water_rain_barrel = function(model: Model, size: Vector3, rng: Random)
	-- Timber stand.
	for _, x in { -1.5, 1.5 } do
		for _, z in { -1.2, 1.5 } do
			Build.part({
				Name = "Leg",
				Size = Vector3.new(0.4, 1.2, 0.4),
				CFrame = CFrame.new(x, 0.6, z) * tilt(rng, 1),
				Material = MAT.Wood,
				Color = Build.vary(DARK_TIMBER, rng),
				Parent = model,
			})
		end
		Build.part({
			Name = "Brace",
			Size = Vector3.new(0.2, 0.25, 2.7),
			CFrame = CFrame.new(x, 0.5, 0.15),
			Material = MAT.Wood,
			Color = Build.vary(DARK_TIMBER, rng),
			decor = true,
			Parent = model,
		})
	end
	for i = 1, 3 do
		Build.part({
			Name = "StandBoard",
			Size = Vector3.new(3.8, 0.2, 0.92),
			CFrame = CFrame.new(0, 1.3, -1.25 + (i - 0.5) * 0.97),
			Material = MAT.WoodPlanks,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
	end

	-- The barrel: two rings of staves meeting at the bilge for a bulging shape.
	local bz = 0.2
	local base = CFrame.new(0, 1.4, bz)
	local half = 1.8
	local rMid = 1.3
	local f = 5
	local rEnd = rMid - half * math.tan(rad(f))
	staves(model, base, (rMid + rEnd) / 2, half, 12, 0.16, rgb(126, 90, 58), rng, f)
	staves(model, base * CFrame.new(0, half, 0) * CFrame.Angles(0, rad(15), 0), (rMid + rEnd) / 2, half, 12, 0.16, rgb(126, 90, 58), rng, -f)
	Build.cylinder({
		Name = "BarrelHead",
		Height = 0.2,
		Diameter = 2 * rEnd,
		CFrame = base * CFrame.new(0, 0.12, 0),
		Material = MAT.Wood,
		Color = DARK_TIMBER,
		Parent = model,
	})
	for _, y in { 0.25, 1.15, 2.45, 3.35 } do
		local r = rMid - math.abs(y - half) * math.tan(rad(f))
		hoop(model, base * CFrame.new(0, y, 0), 2 * r + 0.22)
	end
	waterDisc(model, base * CFrame.new(0, 3.35, 0), 2 * rEnd - 0.05)
	-- Brass spigot with a drip.
	local spigotY = 1.4 + 0.55
	Build.cylinder({
		Name = "Spigot",
		Height = 0.5,
		Diameter = 0.18,
		CFrame = CFrame.new(0, spigotY, bz - rMid + 0.05) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Metal,
		Color = rgb(196, 152, 76),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "SpigotHandle",
		Size = Vector3.new(0.4, 0.08, 0.1),
		CFrame = CFrame.new(0, spigotY + 0.14, bz - rMid - 0.1),
		Material = MAT.Metal,
		Color = rgb(196, 152, 76),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "Drip",
		Size = Vector3.new(0.06, 0.25, 0.06),
		CFrame = CFrame.new(0, spigotY - 0.25, bz - rMid - 0.17),
		Material = MAT.Glass,
		Color = WATER,
		Transparency = 0.3,
		decor = true,
		Parent = model,
	})
	-- A watering can waiting under the spigot.
	local can = Vector3.new(0.25, 0, -1.9)
	Build.cylinder({
		Name = "Can",
		Height = 0.7,
		Diameter = 0.6,
		CFrame = CFrame.new(can + Vector3.new(0, 0.35, 0)),
		Material = MAT.Metal,
		Color = rgb(96, 122, 100),
		decor = true,
		Parent = model,
	})
	Build.cylinderBetween(can + Vector3.new(0.25, 0.25, 0), can + Vector3.new(0.85, 0.75, 0), 0.1, {
		Name = "CanSpout",
		Material = MAT.Metal,
		Color = rgb(96, 122, 100),
		decor = true,
		Parent = model,
	})

	-- Back post holding a little shingled canopy with a copper gutter.
	Build.part({
		Name = "Post",
		Size = Vector3.new(0.4, 7.4, 0.4),
		CFrame = CFrame.new(0, 3.7, 2.15),
		Material = MAT.Wood,
		Color = Build.vary(DARK_TIMBER, rng),
		Parent = model,
	})
	local slope = rad(14)
	local roofCF = CFrame.new(0, 7.55, 1.4) * CFrame.Angles(-slope, 0, 0)
	Build.part({
		Name = "Canopy",
		Size = Vector3.new(4.6, 0.16, 2.3),
		CFrame = roofCF,
		Material = MAT.WoodPlanks,
		Color = rgb(110, 82, 58),
		Parent = model,
	})
	for i = 1, 3 do
		Build.part({
			Name = "Shingles",
			Size = Vector3.new(4.7, 0.1, 0.9),
			CFrame = roofCF * CFrame.new(0, 0.1 + i * 0.015, -1.05 + (i - 1) * 0.72) * CFrame.Angles(rad(-3), 0, 0),
			Material = MAT.RoofShingles,
			Color = Build.vary(rgb(112, 78, 58), rng),
			decor = true,
			Parent = model,
		})
	end
	for _, x in { -1.6, 1.6 } do
		Build.beam(Vector3.new(x * 0.1, 5.8, 2.0), Vector3.new(x, 7.3, 1.0), {
			Name = "Bracket",
			Width = 0.18,
			Thickness = 0.22,
			Material = MAT.Wood,
			Color = DARK_TIMBER,
			decor = true,
			Parent = model,
		})
	end
	-- Gutter along the low back edge, then a downpipe elbowing into the barrel.
	local gutterY = 7.05
	local gutterZ = 2.35
	Build.part({
		Name = "Gutter",
		Size = Vector3.new(4.6, 0.26, 0.3),
		CFrame = CFrame.new(0, gutterY, gutterZ),
		Material = MAT.Metal,
		Color = COPPER,
		decor = true,
		Parent = model,
	})
	local top = Vector3.new(1.2, gutterY - 0.1, gutterZ - 0.1)
	local bend = Vector3.new(1.18, 5.75, gutterZ - 0.12)
	local into = Vector3.new(0.7, 5.05, 0.9)
	for _, seg in { { top, bend }, { bend, into } } do
		Build.cylinderBetween(seg[1], seg[2], 0.3, {
			Name = "Downpipe",
			Material = MAT.Metal,
			Color = COPPER,
			decor = true,
			Parent = model,
		})
	end
	Build.ball({
		Name = "Elbow",
		Diameter = 0.32,
		CFrame = CFrame.new(bend),
		Material = MAT.Metal,
		Color = PATINA,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "Puddle",
		Size = Vector3.new(1.6, 0.04, 1.2),
		CFrame = CFrame.new(-0.3, 0.02, -1.6),
		Material = MAT.Mud,
		Color = rgb(80, 66, 50),
		decor = true,
		Parent = model,
	})
	tuft(model, Vector3.new(-2.0, 0, -1.8), rng)
	tuft(model, Vector3.new(2.0, 0, 2.0), rng)
end

---------------------------------------------------------------------------
-- Copper Auto-Waterer (6 x 6 x 6)
---------------------------------------------------------------------------
items.water_auto = function(model: Model, size: Vector3, rng: Random)
	Build.cylinder({
		Name = "Pad",
		Height = 0.3,
		Diameter = 5.9,
		CFrame = CFrame.new(0, 0.15, 0),
		Material = MAT.Slate,
		Color = rgb(88, 94, 102),
		Parent = model,
	})
	Build.cylinder({
		Name = "PadEdge",
		Height = 0.12,
		Diameter = 6.0,
		CFrame = CFrame.new(0, 0.06, 0),
		Material = MAT.Slate,
		Color = rgb(72, 76, 84),
		decor = true,
		Parent = model,
	})
	-- Central copper tank with riveted bands and patina streaks.
	local tankD = 2.2
	local tankTop = 4.2
	Build.cylinder({
		Name = "Tank",
		Height = tankTop - 0.3,
		Diameter = tankD,
		CFrame = CFrame.new(0, 0.3 + (tankTop - 0.3) / 2, 0),
		Material = MAT.Metal,
		Color = COPPER,
		Reflectance = 0.08,
		Parent = model,
	})
	for _, y in { 0.6, 2.2, 3.9 } do
		Build.cylinder({
			Name = "Band",
			Height = 0.18,
			Diameter = tankD + 0.1,
			CFrame = CFrame.new(0, y, 0),
			Material = MAT.Metal,
			Color = rgb(150, 92, 56),
			decor = true,
			Parent = model,
		})
	end
	for i = 1, 3 do
		local a = rad(rng:NextNumber(0, 360))
		Build.part({
			Name = "Patina",
			Size = Vector3.new(0.3, rng:NextNumber(0.8, 1.6), 0.04),
			CFrame = CFrame.Angles(0, a, 0) * CFrame.new(0, rng:NextNumber(1.0, 3.2), -tankD / 2 - 0.01),
			Material = MAT.CorrodedMetal,
			Color = Build.vary(PATINA, rng),
			decor = true,
			Parent = model,
		})
		local _ = i
	end
	Build.ball({
		Name = "Dome",
		Diameter = tankD,
		CFrame = CFrame.new(0, tankTop, 0),
		Material = MAT.Metal,
		Color = COPPER,
		Reflectance = 0.08,
		Parent = model,
	})
	Build.cylinder({
		Name = "FinialNeck",
		Height = 0.35,
		Diameter = 0.3,
		CFrame = CFrame.new(0, tankTop + tankD / 2 + 0.1, 0),
		Material = MAT.Metal,
		Color = rgb(196, 152, 76),
		decor = true,
		Parent = model,
	})
	Build.ball({
		Name = "Finial",
		Diameter = 0.42,
		CFrame = CFrame.new(0, tankTop + tankD / 2 + 0.42, 0),
		Material = MAT.Metal,
		Color = rgb(212, 168, 78),
		decor = true,
		Parent = model,
	})
	-- Pressure gauge on the front.
	local gauge = CFrame.new(0, 2.9, -tankD / 2 - 0.12)
	Build.cylinder({
		Name = "GaugeBezel",
		Height = 0.16,
		Diameter = 0.7,
		CFrame = gauge * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Metal,
		Color = rgb(196, 152, 76),
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "GaugeFace",
		Height = 0.04,
		Diameter = 0.56,
		CFrame = gauge * CFrame.new(0, 0, -0.08) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 226, 204),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "GaugeNeedle",
		Size = Vector3.new(0.03, 0.22, 0.02),
		CFrame = gauge * CFrame.new(0.04, 0.06, -0.11) * CFrame.Angles(0, 0, rad(-35)),
		Material = MAT.SmoothPlastic,
		Color = rgb(150, 40, 34),
		decor = true,
		Parent = model,
	})
	-- Valve wheel on the side.
	local valve = CFrame.new(tankD / 2 + 0.2, 1.6, 0)
	Build.cylinder({
		Name = "ValveStem",
		Height = 0.3,
		Diameter = 0.14,
		CFrame = valve * CFrame.new(-0.1, 0, 0) * CFrame.Angles(0, 0, rad(-90)),
		Material = MAT.Metal,
		Color = rgb(70, 66, 64),
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "ValveWheel",
		Height = 0.08,
		Diameter = 0.6,
		CFrame = valve * CFrame.new(0.06, 0, 0) * CFrame.Angles(0, 0, rad(-90)),
		Material = MAT.Metal,
		Color = rgb(142, 48, 40),
		decor = true,
		Parent = model,
	})
	-- Four float bowls on stands at the corners, fed by pipes from the tank.
	for i = 0, 3 do
		local a = rad(45 + i * 90)
		local dir = Vector3.new(math.cos(a), 0, math.sin(a))
		local p = dir * 2.65
		local bowlY = 1.9
		Build.cylinder({
			Name = "BowlStand",
			Height = bowlY - 0.3,
			Diameter = 0.32,
			CFrame = CFrame.new(p.X, 0.3 + (bowlY - 0.3) / 2, p.Z),
			Material = MAT.Metal,
			Color = rgb(150, 92, 56),
			Parent = model,
		})
		Build.cylinder({
			Name = "Bowl",
			Height = 0.5,
			Diameter = 1.4,
			CFrame = CFrame.new(p.X, bowlY + 0.25, p.Z),
			Material = MAT.Metal,
			Color = Build.vary(COPPER, rng, 0.01, 0.04, 0.05),
			Reflectance = 0.06,
			Parent = model,
		})
		Build.cylinder({
			Name = "BowlRim",
			Height = 0.08,
			Diameter = 1.5,
			CFrame = CFrame.new(p.X, bowlY + 0.5, p.Z),
			Material = MAT.Metal,
			Color = rgb(150, 92, 56),
			decor = true,
			Parent = model,
		})
		waterDisc(model, CFrame.new(p.X, bowlY + 0.52, p.Z), 1.26)
		Build.ball({
			Name = "Float",
			Diameter = 0.34,
			CFrame = CFrame.new(p.X - dir.X * 0.3, bowlY + 0.58, p.Z - dir.Z * 0.3),
			Material = MAT.Metal,
			Color = rgb(212, 168, 78),
			decor = true,
			Parent = model,
		})
		Build.cylinderBetween(Vector3.new(0, 1.1, 0) + dir * (tankD / 2 - 0.05), Vector3.new(p.X, 1.1, p.Z), 0.22, {
			Name = "FeedPipe",
			Material = MAT.Metal,
			Color = COPPER,
			decor = true,
			Parent = model,
		})
	end
end

---------------------------------------------------------------------------
-- Windmill Well Pump (12 x 30 x 12)
---------------------------------------------------------------------------
items.water_pump = function(model: Model, size: Vector3, rng: Random)
	local steel = rgb(150, 152, 150)
	local tz = 1.5 -- tower centre Z
	local baseHalf = 2.6
	local topHalf = 0.8
	local topY = 23
	local levels = { 0, 5.8, 11.4, 16.8, topY }
	local function corner(level: number, sx: number, sz: number): Vector3
		local y = levels[level]
		local h = baseHalf + (topHalf - baseHalf) * (y / topY)
		return Vector3.new(sx * h, y, tz + sz * h)
	end
	local signs = { { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } }

	-- Concrete footings and the four tapering legs.
	for _, s in signs do
		local b = corner(1, s[1], s[2])
		Build.part({
			Name = "Footing",
			Size = Vector3.new(0.9, 0.4, 0.9),
			CFrame = CFrame.new(b.X, 0.2, b.Z),
			Material = MAT.Concrete,
			Color = Build.vary(rgb(150, 146, 138), rng),
			Parent = model,
		})
		Build.beam(b + Vector3.new(0, 0.2, 0), corner(#levels, s[1], s[2]), {
			Name = "Leg",
			Width = 0.34,
			Thickness = 0.34,
			Material = MAT.Metal,
			Color = Build.vary(steel, rng, 0.005, 0.02, 0.04),
			Parent = model,
		})
	end
	-- Girts at each level and X-bracing on every face.
	for lv = 2, #levels do
		for f = 1, 4 do
			local s1 = signs[f]
			local s2 = signs[f % 4 + 1]
			local a = corner(lv, s1[1], s1[2])
			local b = corner(lv, s2[1], s2[2])
			Build.beam(a, b, {
				Name = "Girt",
				Width = 0.2,
				Thickness = 0.2,
				Material = MAT.Metal,
				Color = Build.vary(steel, rng, 0.005, 0.02, 0.05),
				decor = lv < #levels,
				Parent = model,
			})
			local a0 = corner(lv - 1, s1[1], s1[2])
			local b0 = corner(lv - 1, s2[1], s2[2])
			for _, pair in { { a0, b }, { b0, a } } do
				Build.cylinderBetween(pair[1], pair[2], 0.1, {
					Name = "Brace",
					Material = MAT.Metal,
					Color = rgb(128, 130, 130),
					decor = true,
					Parent = model,
				})
			end
		end
	end
	-- A short ladder up the back face (+Z) for maintenance.
	for _, x in { -0.35, 0.35 } do
		Build.part({
			Name = "LadderRail",
			Size = Vector3.new(0.1, topY - 1, 0.1),
			CFrame = CFrame.new(x, (topY - 1) / 2 + 0.5, tz + 0.2),
			Material = MAT.Metal,
			Color = steel,
			decor = true,
			Parent = model,
		})
	end
	for y = 2, topY - 1, 2.5 do
		Build.part({
			Name = "Rung",
			Size = Vector3.new(0.8, 0.08, 0.08),
			CFrame = CFrame.new(0, y, tz + 0.2),
			Material = MAT.Metal,
			Color = steel,
			decor = true,
			Parent = model,
		})
	end

	-- Platform, turntable, gearbox head and tail vane.
	Build.part({
		Name = "Platform",
		Size = Vector3.new(2.6, 0.2, 2.6),
		CFrame = CFrame.new(0, topY + 0.1, tz),
		Material = MAT.WoodPlanks,
		Color = rgb(118, 90, 64),
		Parent = model,
	})
	Build.cylinder({
		Name = "Turntable",
		Height = 0.4,
		Diameter = 1.2,
		CFrame = CFrame.new(0, topY + 0.4, tz),
		Material = MAT.Metal,
		Color = rgb(90, 92, 94),
		Parent = model,
	})
	local hubY = 25.2
	local hubZ = -0.8
	Build.part({
		Name = "Gearbox",
		Size = Vector3.new(1.0, 1.0, 2.2),
		CFrame = CFrame.new(0, hubY, tz - 0.9),
		Material = MAT.Metal,
		Color = rgb(142, 52, 40),
		Parent = model,
	})
	Build.part({
		Name = "GearboxHood",
		Size = Vector3.new(1.1, 0.2, 2.3),
		CFrame = CFrame.new(0, hubY + 0.6, tz - 0.9),
		Material = MAT.Metal,
		Color = rgb(120, 44, 34),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "GearboxNeck",
		Size = Vector3.new(0.6, hubY - 0.5 - (topY + 0.6), 0.6),
		CFrame = CFrame.new(0, (hubY - 0.5 + topY + 0.6) / 2, tz),
		Material = MAT.Metal,
		Color = rgb(100, 100, 102),
		Parent = model,
	})
	Build.beam(Vector3.new(0, hubY, tz + 0.2), Vector3.new(0, hubY + 0.3, 4.6), {
		Name = "TailBoom",
		Width = 0.18,
		Thickness = 0.18,
		Material = MAT.Metal,
		Color = steel,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "TailVane",
		Size = Vector3.new(0.08, 2.4, 2.6),
		CFrame = CFrame.new(0, hubY + 0.5, 4.5),
		Material = MAT.Metal,
		Color = rgb(142, 52, 40),
		Parent = model,
	})
	Build.part({
		Name = "TailVaneTrim",
		Size = Vector3.new(0.1, 1.9, 2.1),
		CFrame = CFrame.new(0, hubY + 0.5, 4.5),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 226, 204),
		decor = true,
		Parent = model,
	})

	-- The wind wheel: its own spinning sub-model (FV_Spin).
	local wheel = Instance.new("Model")
	wheel.Name = "WindWheel"
	local hub = CFrame.new(0, hubY, hubZ)
	local pivot = Build.part({
		Name = "SpinPivot",
		Size = Vector3.new(0.2, 0.2, 0.2),
		CFrame = hub,
		Transparency = 1,
		decor = true,
		Parent = wheel,
	})
	Build.cylinder({
		Name = "Hub",
		Height = 0.7,
		Diameter = 0.9,
		CFrame = hub * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Metal,
		Color = rgb(90, 92, 94),
		Parent = wheel,
	})
	Build.ball({
		Name = "HubCap",
		Diameter = 0.7,
		CFrame = hub * CFrame.new(0, 0, -0.4),
		Material = MAT.Metal,
		Color = rgb(142, 52, 40),
		decor = true,
		Parent = wheel,
	})
	local blades = 18
	local rIn, rOut = 1.2, 4.3
	for i = 1, blades do
		local a = (i / blades) * TAU
		local bladeColor = (i % 2 == 0) and rgb(176, 178, 174) or rgb(162, 164, 160)
		Build.part({
			Name = "Blade",
			Size = Vector3.new(0.85, rOut - rIn, 0.05),
			CFrame = hub * CFrame.Angles(0, 0, a) * CFrame.new(0, (rIn + rOut) / 2, 0) * CFrame.Angles(0, rad(28), 0),
			Material = MAT.Metal,
			Color = Build.vary(bladeColor, rng, 0, 0.02, 0.03),
			decor = true,
			Parent = wheel,
		})
		local chord = TAU * rOut / blades * 1.04
		Build.part({
			Name = "Ring",
			Size = Vector3.new(chord, 0.12, 0.16),
			CFrame = hub * CFrame.Angles(0, 0, a + math.pi / blades) * CFrame.new(0, rOut, 0),
			Material = MAT.Metal,
			Color = rgb(120, 122, 122),
			decor = true,
			Parent = wheel,
		})
		if i % 3 == 0 then
			Build.part({
				Name = "Spoke",
				Size = Vector3.new(0.12, rOut, 0.12),
				CFrame = hub * CFrame.Angles(0, 0, a) * CFrame.new(0, rOut / 2, 0.12),
				Material = MAT.Metal,
				Color = rgb(110, 112, 112),
				decor = true,
				Parent = wheel,
			})
		end
	end
	wheel.PrimaryPart = pivot
	wheel.WorldPivot = hub
	wheel:SetAttribute("SpinAxis", Vector3.new(0, 0, 1))
	wheel:SetAttribute("SpinSpeed", 40)
	wheel:AddTag("FV_Spin")
	wheel.Parent = model

	-- Pump rod down the tower into a cast iron pump head on a well pad.
	Build.cylinder({
		Name = "WellPad",
		Height = 0.3,
		Diameter = 2.2,
		CFrame = CFrame.new(0, 0.15, tz),
		Material = MAT.Concrete,
		Color = rgb(140, 136, 128),
		Parent = model,
	})
	Build.cylinder({
		Name = "PumpRod",
		Height = topY - 1.8,
		Diameter = 0.12,
		CFrame = CFrame.new(0, 1.8 + (topY - 1.8) / 2, tz),
		Material = MAT.Metal,
		Color = rgb(110, 110, 112),
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "PumpHead",
		Height = 1.6,
		Diameter = 0.6,
		CFrame = CFrame.new(0, 1.1, tz),
		Material = MAT.Metal,
		Color = IRON,
		Parent = model,
	})
	Build.cylinder({
		Name = "PumpCap",
		Height = 0.18,
		Diameter = 0.8,
		CFrame = CFrame.new(0, 1.95, tz),
		Material = MAT.Metal,
		Color = rgb(142, 52, 40),
		decor = true,
		Parent = model,
	})

	-- Stave water tank on a stone pad at the front right.
	local tank = Vector3.new(3.4, 0, -3.5)
	local tankR = 2.0
	Build.cylinder({
		Name = "TankPad",
		Height = 0.4,
		Diameter = 4.6,
		CFrame = CFrame.new(tank + Vector3.new(0, 0.2, 0)),
		Material = MAT.Cobblestone,
		Color = rgb(140, 134, 124),
		Parent = model,
	})
	staves(model, CFrame.new(tank + Vector3.new(0, 0.4, 0)), tankR, 2.8, 16, 0.18, rgb(128, 94, 62), rng, 0)
	for _, y in { 0.8, 1.8, 2.8 } do
		hoop(model, CFrame.new(tank + Vector3.new(0, y, 0)), 2 * tankR + 0.24)
	end
	Build.cylinder({
		Name = "TankFloor",
		Height = 0.2,
		Diameter = 2 * tankR,
		CFrame = CFrame.new(tank + Vector3.new(0, 0.5, 0)),
		Material = MAT.WoodPlanks,
		Color = DARK_TIMBER,
		Parent = model,
	})
	waterDisc(model, CFrame.new(tank + Vector3.new(0, 2.9, 0)), 2 * tankR - 0.1)
	-- Outlet pipe from the pump head arching into the tank.
	local p0 = Vector3.new(0.3, 1.6, tz - 0.25)
	local p1 = Vector3.new(1.4, 3.6, -1.2)
	local p2 = Vector3.new(2.6, 3.5, -2.4)
	for _, seg in { { p0, p1 }, { p1, p2 } } do
		Build.cylinderBetween(seg[1], seg[2], 0.24, {
			Name = "OutletPipe",
			Material = MAT.Metal,
			Color = rgb(96, 98, 100),
			decor = true,
			Parent = model,
		})
	end
	Build.ball({
		Name = "PipeJoint",
		Diameter = 0.28,
		CFrame = CFrame.new(p1),
		Material = MAT.Metal,
		Color = rgb(80, 82, 84),
		decor = true,
		Parent = model,
	})
	-- Brass tap low on the tank front with a trough-side puddle.
	Build.cylinder({
		Name = "TankTap",
		Height = 0.5,
		Diameter = 0.18,
		CFrame = CFrame.new(tank + Vector3.new(-0.6, 0.9, -tankR - 0.1)) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Metal,
		Color = rgb(196, 152, 76),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "Puddle",
		Size = Vector3.new(1.8, 0.04, 1.2),
		CFrame = CFrame.new(tank + Vector3.new(-0.8, 0.02, -2.3)),
		Material = MAT.Mud,
		Color = rgb(80, 66, 50),
		decor = true,
		Parent = model,
	})
	for _, p in { Vector3.new(-2.8, 0, -1.2), Vector3.new(2.8, 0, 4.2), Vector3.new(-3, 0, 4.0), Vector3.new(1.2, 0, -5.2), Vector3.new(5.4, 0, -1.2) } do
		tuft(model, p, rng, 1.2)
	end
end

---------------------------------------------------------------------------
-- Spring Reservoir (16 x 7 x 16)
---------------------------------------------------------------------------
items.water_spring = function(model: Model, size: Vector3, rng: Random)
	local centre = Vector3.new(0, 0, -0.6)
	local R = 5.7
	-- Pool bed: dark silt with a ring of pebbles showing through the water.
	Build.cylinder({
		Name = "PoolBed",
		Height = 0.3,
		Diameter = 11.6,
		CFrame = CFrame.new(centre + Vector3.new(0, 0.15, 0)),
		Material = MAT.Mud,
		Color = rgb(46, 56, 50),
		Parent = model,
	})
	Build.cylinder({
		Name = "PoolPebbles",
		Height = 0.3,
		Diameter = 7.0,
		CFrame = CFrame.new(centre + Vector3.new(0.4, 0.2, 0.3)),
		Material = MAT.Pebble,
		Color = rgb(96, 100, 88),
		decor = true,
		Parent = model,
	})
	waterDisc(model, CFrame.new(centre + Vector3.new(0, 0.85, 0)), 11.4)

	-- Ring of big fieldstones.
	local n = 18
	for i = 1, n do
		local a = (i / n) * TAU + rng:NextNumber(-0.05, 0.05)
		local h = rng:NextNumber(0.9, 1.45)
		local w = rng:NextNumber(2.2, 2.6)
		local d = rng:NextNumber(1.5, 1.9)
		Build.part({
			Name = "EdgeStone",
			Size = Vector3.new(w, h, d),
			CFrame = CFrame.new(centre) * CFrame.Angles(0, a, 0) * CFrame.new(0, h / 2 - 0.05, -R - 0.2) * tilt(rng, 4),
			Material = (i % 3 == 0) and MAT.Rock or MAT.Granite,
			Color = Build.vary(STONE, rng, 0.02, 0.06, 0.1),
			Parent = model,
		})
		-- Flat coping slabs on top of every other stone.
		if i % 2 == 0 then
			Build.part({
				Name = "Coping",
				Size = Vector3.new(w * 0.8, 0.22, d * 0.75),
				CFrame = CFrame.new(centre) * CFrame.Angles(0, a + rng:NextNumber(-0.05, 0.05), 0) * CFrame.new(0, h + 0.05, -R - 0.15) * tilt(rng, 3),
				Material = MAT.Slate,
				Color = Build.vary(rgb(120, 122, 118), rng),
				Parent = model,
			})
		end
		if i % 4 == 1 then
			Build.part({
				Name = "Moss",
				Size = Vector3.new(w * 0.6, 0.1, d * 0.5),
				CFrame = CFrame.new(centre) * CFrame.Angles(0, a, 0) * CFrame.new(0, h - 0.02, -R - 0.4),
				Material = MAT.LeafyGrass,
				Color = Build.vary(rgb(84, 112, 54), rng),
				decor = true,
				Parent = model,
			})
		end
	end

	-- Rocky grotto at the back where the spring rises.
	local grotto = {
		{ Vector3.new(0, 1.4, 6.4), Vector3.new(4.6, 2.8, 2.6) },
		{ Vector3.new(-2.8, 1.1, 6.2), Vector3.new(2.6, 2.2, 2.4) },
		{ Vector3.new(2.9, 1.0, 6.0), Vector3.new(2.4, 2.0, 2.2) },
		{ Vector3.new(-1.0, 3.6, 6.7), Vector3.new(3.2, 1.8, 2.0) },
		{ Vector3.new(1.4, 3.4, 6.6), Vector3.new(2.4, 1.6, 2.0) },
		{ Vector3.new(0.1, 5.2, 6.9), Vector3.new(2.4, 1.6, 1.6) },
		{ Vector3.new(-2.2, 2.9, 6.6), Vector3.new(1.6, 1.4, 1.6) },
	}
	for i, g in grotto do
		Build.part({
			Name = "GrottoRock",
			Size = g[2],
			CFrame = CFrame.new(g[1]) * tilt(rng, 6),
			Material = MAT.Rock,
			Color = Build.vary(rgb(122, 118, 110), rng, 0.02, 0.05, 0.1),
			Parent = model,
		})
		if i <= 5 then
			Build.part({
				Name = "Moss",
				Size = Vector3.new(g[2].X * 0.7, 0.14, g[2].Z * 0.6),
				CFrame = CFrame.new(g[1] + Vector3.new(rng:NextNumber(-0.2, 0.2), g[2].Y / 2, 0)) * CFrame.Angles(0, rad(rng:NextNumber(-10, 10)), 0),
				Material = MAT.LeafyGrass,
				Color = Build.vary(rgb(80, 112, 50), rng),
				decor = true,
				Parent = model,
			})
		end
	end
	-- Carved stone spout and the falling water.
	local spoutTip = Vector3.new(0, 4.3, 4.6)
	Build.part({
		Name = "Spout",
		Size = Vector3.new(0.9, 0.35, 1.8),
		CFrame = CFrame.new(spoutTip + Vector3.new(0, 0, 0.7)) * CFrame.Angles(rad(-6), 0, 0),
		Material = MAT.Limestone,
		Color = rgb(196, 188, 168),
		Parent = model,
	})
	Build.part({
		Name = "SpoutChannel",
		Size = Vector3.new(0.5, 0.06, 1.7),
		CFrame = CFrame.new(spoutTip + Vector3.new(0, 0.2, 0.7)) * CFrame.Angles(rad(-6), 0, 0),
		Material = MAT.Glass,
		Color = WATER,
		Transparency = 0.3,
		Reflectance = 0.15,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "Stream",
		Size = Vector3.new(0.5, spoutTip.Y - 0.85, 0.12),
		CFrame = CFrame.new(spoutTip.X, (spoutTip.Y + 0.85) / 2, spoutTip.Z - 0.25) * CFrame.Angles(rad(4), 0, 0),
		Material = MAT.Glass,
		Color = rgb(150, 190, 200),
		Transparency = 0.45,
		Reflectance = 0.15,
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "Splash",
		Height = 0.08,
		Diameter = 1.6,
		CFrame = CFrame.new(spoutTip.X, 0.9, spoutTip.Z - 0.4),
		Material = MAT.SmoothPlastic,
		Color = rgb(214, 226, 226),
		Transparency = 0.45,
		decor = true,
		Parent = model,
	})

	-- Reeds and cattails at the water's edge.
	for _, c in { Vector3.new(-3.7, 0, 2.0), Vector3.new(4.0, 0, 1.2), Vector3.new(-3.9, 0, -3.6) } do
		for k = 1, 5 do
			local h = rng:NextNumber(2.2, 3.6)
			local base = c + Vector3.new(rng:NextNumber(-0.5, 0.5), 0.6, rng:NextNumber(-0.5, 0.5))
			local top = base + Vector3.new(rng:NextNumber(-0.3, 0.3), h, rng:NextNumber(-0.3, 0.3))
			Build.cylinderBetween(base, top, 0.08, {
				Name = "Reed",
				Material = MAT.Grass,
				Color = Build.vary(rgb(110, 138, 62), rng, 0.02, 0.08, 0.1),
				decor = true,
				Parent = model,
			})
			if k <= 2 then
				Build.cylinder({
					Name = "Cattail",
					Height = 0.55,
					Diameter = 0.2,
					CFrame = CFrame.new(top - (top - base).Unit * 0.5),
					Material = MAT.Fabric,
					Color = Build.vary(rgb(102, 66, 40), rng),
					decor = true,
					Parent = model,
				})
			end
		end
	end
	-- Lily pads with a few pink blossoms.
	for i = 1, 6 do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(1.5, 4.2)
		local p = centre + Vector3.new(math.cos(a) * r, 0.9, math.sin(a) * r)
		Build.cylinder({
			Name = "LilyPad",
			Height = 0.04,
			Diameter = rng:NextNumber(0.8, 1.2),
			CFrame = CFrame.new(p),
			Material = MAT.LeafyGrass,
			Color = Build.vary(rgb(82, 124, 58), rng),
			decor = true,
			Parent = model,
		})
		if i % 2 == 0 then
			Build.ball({
				Name = "LilyFlower",
				Diameter = 0.3,
				CFrame = CFrame.new(p + Vector3.new(0.1, 0.1, 0.05)),
				Material = MAT.SmoothPlastic,
				Color = Build.vary(rgb(236, 170, 196), rng),
				decor = true,
				Parent = model,
			})
		end
	end
	-- Ferns tucked against the grotto.
	for _, c in { Vector3.new(-4.4, 0, 6.2), Vector3.new(4.5, 0, 6.0) } do
		for k = 1, 5 do
			Build.wedge({
				Name = "Frond",
				Size = Vector3.new(0.1, 1.4, 1.6),
				CFrame = CFrame.new(c + Vector3.new(0, 0.7, 0)) * CFrame.Angles(0, rad(k * 72 + rng:NextNumber(-10, 10)), 0) * CFrame.new(0, 0, -0.6) * CFrame.Angles(rad(20), 0, 0),
				Material = MAT.LeafyGrass,
				Color = Build.vary(rgb(74, 116, 52), rng),
				decor = true,
				Parent = model,
			})
		end
	end
	-- A small plank dipping step at the front.
	for i = 1, 3 do
		Build.part({
			Name = "DipBoard",
			Size = Vector3.new(0.7, 0.16, 2.2),
			CFrame = CFrame.new(-0.8 + i * 0.75 - 0.75, 1.55, -6.9) * CFrame.Angles(0, 0, rad(rng:NextNumber(-1, 1))),
			Material = MAT.WoodPlanks,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
	end
	for _, x in { -1.3, 1.3 } do
		Build.part({
			Name = "DipPost",
			Size = Vector3.new(0.3, 1.5, 0.3),
			CFrame = CFrame.new(x, 0.75, -7.6),
			Material = MAT.Wood,
			Color = DARK_TIMBER,
			Parent = model,
		})
	end
end

return { items = items }
