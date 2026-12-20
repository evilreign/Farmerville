-- Feeder builders: placeable food containers from a tin pail up to a gilded
-- banquet trough. Built around the origin, base at Y = 0, inside `size`,
-- front facing -Z. The Root part is added by Models/init.luau.

local Build = require(script.Parent.Parent.Parent.Util.Build)

local MAT = Enum.Material
local rgb = Color3.fromRGB
local rad = math.rad
local TAU = math.pi * 2

local OAK = rgb(139, 104, 72)
local DARK_TIMBER = rgb(86, 62, 44)
local IRON = rgb(58, 56, 58)
local GRAIN = rgb(204, 170, 96)
local HAY = rgb(212, 182, 102)
local SAGE = rgb(84, 116, 80)
local BRASS = rgb(212, 168, 78)
local GOLD = rgb(212, 168, 78)
local MARBLE = rgb(232, 226, 214)
local PURPLE = rgb(78, 52, 104)

local function tilt(rng: Random, deg: number): CFrame
	return CFrame.Angles(
		rad(rng:NextNumber(-deg, deg)),
		rad(rng:NextNumber(-deg, deg)),
		rad(rng:NextNumber(-deg, deg))
	)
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

local function grainBits(model: Model, centre: Vector3, spread: number, count: number, rng: Random, color: Color3?)
	for _ = 1, count do
		Build.ball({
			Name = "Kernel",
			Diameter = rng:NextNumber(0.1, 0.16),
			CFrame = CFrame.new(centre + Vector3.new(rng:NextNumber(-spread, spread), 0.05, rng:NextNumber(-spread, spread))),
			Material = MAT.Pebble,
			Color = Build.vary(color or GRAIN, rng, 0.02, 0.08, 0.1),
			decor = true,
			Parent = model,
		})
	end
end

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

local function goldProps(props)
	props.Material = MAT.Metal
	props.Color = props.Color or GOLD
	props.Reflectance = 0.12
	return props
end

local items = {}

---------------------------------------------------------------------------
-- Feed Pail (3 x 3 x 3): ribbed galvanised tin pail heaped with grain.
---------------------------------------------------------------------------
items.feeder_pail = function(model: Model, size: Vector3, rng: Random)
	local tin = rgb(156, 160, 162)
	Build.cylinder({
		Name = "Base",
		Height = 0.12,
		Diameter = 1.85,
		CFrame = CFrame.new(0, 0.06, 0),
		Material = MAT.Metal,
		Color = rgb(120, 122, 124),
		Parent = model,
	})
	local y = 0.1
	for i, d in { 1.9, 2.04, 2.18 } do
		Build.cylinder({
			Name = "Body",
			Height = 0.62,
			Diameter = d,
			CFrame = CFrame.new(0, y + 0.31, 0),
			Material = MAT.Metal,
			Color = Build.vary(tin, rng, 0, 0.02, 0.04),
			Reflectance = 0.05,
			Parent = model,
		})
		-- Rolled rib between sections.
		Build.cylinder({
			Name = "Rib",
			Height = 0.07,
			Diameter = d + 0.07,
			CFrame = CFrame.new(0, y + 0.62, 0),
			Material = MAT.Metal,
			Color = rgb(136, 140, 142),
			decor = true,
			Parent = model,
		})
		y += 0.62
		local _ = i
	end
	Build.cylinder({
		Name = "Rim",
		Height = 0.12,
		Diameter = 2.34,
		CFrame = CFrame.new(0, y + 0.02, 0),
		Material = MAT.Metal,
		Color = rgb(170, 172, 174),
		decor = true,
		Parent = model,
	})
	-- Grain fill and a soft heap on top.
	Build.cylinder({
		Name = "Grain",
		Height = 0.1,
		Diameter = 2.08,
		CFrame = CFrame.new(0, y - 0.12, 0),
		Material = MAT.Pebble,
		Color = GRAIN,
		decor = true,
		Parent = model,
	})
	Build.ball({
		Name = "GrainHeap",
		Diameter = 1.3,
		CFrame = CFrame.new(0.1, y - 0.42, -0.05),
		Material = MAT.Pebble,
		Color = Build.vary(GRAIN, rng),
		decor = true,
		Parent = model,
	})
	-- Ears and a wire bail handle.
	for _, s in { -1, 1 } do
		Build.part({
			Name = "Ear",
			Size = Vector3.new(0.1, 0.3, 0.22),
			CFrame = CFrame.new(s * 1.17, y - 0.15, 0),
			Material = MAT.Metal,
			Color = rgb(120, 122, 124),
			decor = true,
			Parent = model,
		})
	end
	arcHandle(model, Vector3.new(0, y - 0.1, 0), 1.2, 0.9, rad(-32), 0.07, rgb(110, 112, 114), MAT.Metal)
	Build.cylinder({
		Name = "HandleGrip",
		Height = 0.55,
		Diameter = 0.16,
		CFrame = CFrame.new(0, y - 0.1 + 0.9 * math.cos(rad(-32)), 0.9 * math.sin(rad(-32))) * CFrame.Angles(0, 0, rad(90)),
		Material = MAT.Wood,
		Color = OAK,
		decor = true,
		Parent = model,
	})
	-- A tin scoop and spilled grain on the ground.
	Build.cylinder({
		Name = "Scoop",
		Height = 0.5,
		Diameter = 0.45,
		CFrame = CFrame.new(1.05, 0.22, -1.05) * CFrame.Angles(rad(80), rad(30), 0),
		Material = MAT.Metal,
		Color = tin,
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "Spill",
		Height = 0.04,
		Diameter = 1.1,
		CFrame = CFrame.new(0.7, 0.02, -1.0),
		Material = MAT.Pebble,
		Color = Build.vary(GRAIN, rng),
		decor = true,
		Parent = model,
	})
	grainBits(model, Vector3.new(0.4, 0, -1.2), 0.4, 5, rng)
	tuft(model, Vector3.new(-1.15, 0, 0.9), rng, 0.8)
end

---------------------------------------------------------------------------
-- Wooden Feed Trough (8 x 3 x 3): V-trough on crossed legs, full of grain.
---------------------------------------------------------------------------
items.feeder_trough = function(model: Model, size: Vector3, rng: Random)
	local bottomY = 1.5
	local boardW = 1.5
	for _, side in { -1, 1 } do
		local ang = side < 0 and rad(40) or rad(-40)
		local dir = Vector3.new(0, math.sin(rad(40)), side * math.cos(rad(40)))
		local centre = Vector3.new(0, bottomY, 0) + dir * (boardW / 2)
		Build.part({
			Name = "VBoard",
			Size = Vector3.new(7.4, 0.2, boardW),
			CFrame = CFrame.new(centre) * CFrame.Angles(ang, 0, 0),
			Material = MAT.WoodPlanks,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
		-- Sun-bleached lip along the top edge.
		local lip = Vector3.new(0, bottomY, 0) + dir * boardW
		Build.part({
			Name = "Lip",
			Size = Vector3.new(7.6, 0.18, 0.3),
			CFrame = CFrame.new(lip + Vector3.new(0, 0.02, 0)),
			Material = MAT.Wood,
			Color = Build.vary(rgb(176, 146, 110), rng),
			Parent = model,
		})
	end
	for _, s in { -1, 1 } do
		Build.part({
			Name = "EndBoard",
			Size = Vector3.new(0.24, 1.15, 2.5),
			CFrame = CFrame.new(s * 3.75, bottomY + 0.48, 0),
			Material = MAT.WoodPlanks,
			Color = Build.vary(DARK_TIMBER, rng),
			Parent = model,
		})
		-- Crossed legs.
		local x = s * 3.3
		for _, zs in { -1, 1 } do
			Build.beam(Vector3.new(x, 0, zs * 1.2), Vector3.new(x, bottomY + 0.7, -zs * 0.95), {
				Name = "Leg",
				Width = 0.28,
				Thickness = 0.3,
				Material = MAT.Wood,
				Color = Build.vary(DARK_TIMBER, rng),
				Parent = model,
			}, Vector3.xAxis)
		end
		Build.cylinder({
			Name = "Bolt",
			Height = 0.5,
			Diameter = 0.14,
			CFrame = CFrame.new(x, 0.71, 0.08) * CFrame.Angles(0, 0, rad(90)),
			Material = MAT.CorrodedMetal,
			Color = IRON,
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "Stretcher",
		Size = Vector3.new(6.6, 0.24, 0.24),
		CFrame = CFrame.new(0, 0.7, 0),
		Material = MAT.Wood,
		Color = Build.vary(DARK_TIMBER, rng),
		Parent = model,
	})
	-- Iron straps wrapping the V.
	for _, x in { -2.2, 2.2 } do
		for _, side in { -1, 1 } do
			local ang = side < 0 and rad(40) or rad(-40)
			local dir = Vector3.new(0, math.sin(rad(40)), side * math.cos(rad(40)))
			Build.part({
				Name = "Strap",
				Size = Vector3.new(0.18, 0.04, boardW),
				CFrame = CFrame.new(Vector3.new(x, bottomY, 0) + dir * (boardW / 2) - Vector3.new(0, 0.12, 0) * math.cos(rad(40)) + Vector3.new(0, 0, side * 0.08)) * CFrame.Angles(ang, 0, 0),
				Material = MAT.CorrodedMetal,
				Color = IRON,
				decor = true,
				Parent = model,
			})
		end
	end
	-- Grain filling the V, heaped in places.
	Build.part({
		Name = "Grain",
		Size = Vector3.new(7.3, 0.1, 1.85),
		CFrame = CFrame.new(0, 2.25, 0),
		Material = MAT.Pebble,
		Color = GRAIN,
		decor = true,
		Parent = model,
	})
	for i = 1, 4 do
		Build.ball({
			Name = "GrainHeap",
			Diameter = rng:NextNumber(0.8, 1.1),
			CFrame = CFrame.new(-2.8 + (i - 1) * 1.85 + rng:NextNumber(-0.3, 0.3), 2.05, rng:NextNumber(-0.1, 0.1)),
			Material = MAT.Pebble,
			Color = Build.vary(GRAIN, rng),
			decor = true,
			Parent = model,
		})
	end
	Build.cylinder({
		Name = "Spill",
		Height = 0.04,
		Diameter = 1.3,
		CFrame = CFrame.new(-1.2, 0.02, -1.0),
		Material = MAT.Pebble,
		Color = Build.vary(GRAIN, rng),
		decor = true,
		Parent = model,
	})
	grainBits(model, Vector3.new(-0.8, 0, -1.1), 0.5, 4, rng)
	for _, p in { Vector3.new(-3.8, 0, -1.2), Vector3.new(3.8, 0, 1.1), Vector3.new(1.5, 0, 1.3) } do
		tuft(model, p, rng)
	end
end

---------------------------------------------------------------------------
-- Hay Rack (8 x 7 x 4): slatted V rack over a trough with a little roof.
---------------------------------------------------------------------------
items.feeder_hayrack = function(model: Model, size: Vector3, rng: Random)
	local postZ = 1.65
	local rackTop = 5.0
	for _, x in { -3.6, 3.6 } do
		for _, z in { -postZ, postZ } do
			Build.part({
				Name = "Post",
				Size = Vector3.new(0.42, 5.7, 0.42),
				CFrame = CFrame.new(x, 2.85, z) * CFrame.Angles(0, rad(rng:NextNumber(-2, 2)), 0),
				Material = MAT.Wood,
				Color = Build.vary(DARK_TIMBER, rng),
				Parent = model,
			})
		end
		-- End frame cross pieces.
		for _, y in { 1.8, rackTop } do
			Build.part({
				Name = "EndRail",
				Size = Vector3.new(0.3, 0.28, 2 * postZ),
				CFrame = CFrame.new(x, y, 0),
				Material = MAT.Wood,
				Color = Build.vary(OAK, rng),
				Parent = model,
			})
		end
		Build.part({
			Name = "EndBoard",
			Size = Vector3.new(0.22, 0.9, 2 * postZ),
			CFrame = CFrame.new(x, 1.35, 0),
			Material = MAT.WoodPlanks,
			Color = Build.vary(SAGE, rng, 0.01, 0.04, 0.05),
			Parent = model,
		})
	end
	-- Trough below: floor and sage-painted boards.
	Build.part({
		Name = "TroughFloor",
		Size = Vector3.new(7.2, 0.2, 3.1),
		CFrame = CFrame.new(0, 0.95, 0),
		Material = MAT.WoodPlanks,
		Color = rgb(110, 84, 58),
		Parent = model,
	})
	for _, side in { -1, 1 } do
		Build.part({
			Name = "TroughBoard",
			Size = Vector3.new(7.2, 0.9, 0.2),
			CFrame = CFrame.new(0, 1.35, side * 1.6),
			Material = MAT.WoodPlanks,
			Color = Build.vary(SAGE, rng, 0.01, 0.04, 0.05),
			Parent = model,
		})
		-- Rack rails: one low at the centre line, one high at the outside.
		Build.part({
			Name = "RackRail",
			Size = Vector3.new(7.2, 0.22, 0.22),
			CFrame = CFrame.new(0, rackTop, side * postZ),
			Material = MAT.Wood,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
		Build.part({
			Name = "RackRail",
			Size = Vector3.new(7.2, 0.22, 0.22),
			CFrame = CFrame.new(0, 1.95, side * 0.3),
			Material = MAT.Wood,
			Color = Build.vary(OAK, rng),
			decor = true,
			Parent = model,
		})
		-- Slanted slats.
		local n = 9
		for i = 1, n do
			local x = -3.2 + (i - 0.5) * (6.4 / n)
			Build.beam(Vector3.new(x, 1.9, side * 0.3), Vector3.new(x, rackTop + 0.05, side * (postZ - 0.05)), {
				Name = "Slat",
				Width = 0.16,
				Thickness = 0.12,
				Material = MAT.Wood,
				Color = Build.vary(rgb(150, 116, 80), rng),
				CanQuery = false,
				Parent = model,
			})
		end
	end
	-- Hay piled in the rack: golden blocks and wedges, plus loose straws.
	local hayBlocks = {
		{ Vector3.new(-2.2, 3.0, 0), Vector3.new(2.2, 1.6, 1.6) },
		{ Vector3.new(0.2, 3.1, 0.1), Vector3.new(2.6, 1.8, 1.9) },
		{ Vector3.new(2.4, 3.0, -0.1), Vector3.new(2.0, 1.6, 1.7) },
		{ Vector3.new(-1.0, 4.1, 0.05), Vector3.new(2.8, 1.0, 2.4) },
		{ Vector3.new(1.6, 4.15, 0), Vector3.new(2.6, 1.0, 2.5) },
	}
	for _, h in hayBlocks do
		Build.part({
			Name = "Hay",
			Size = h[2],
			CFrame = CFrame.new(h[1]) * tilt(rng, 5),
			Material = MAT.Grass,
			Color = Build.vary(HAY, rng, 0.015, 0.08, 0.08),
			decor = true,
			Parent = model,
		})
	end
	for _, s in { -1, 1 } do
		Build.wedge({
			Name = "HayTop",
			Size = Vector3.new(6.2, 0.7, 1.4),
			CFrame = CFrame.new(0, 4.95, s * 0.7) * CFrame.Angles(0, s > 0 and math.pi or 0, 0) * tilt(rng, 2),
			Material = MAT.Grass,
			Color = Build.vary(rgb(222, 194, 116), rng),
			decor = true,
			Parent = model,
		})
	end
	for _ = 1, 18 do
		local side = rng:NextNumber() < 0.5 and -1 or 1
		local y = rng:NextNumber(2.5, 5.2)
		local zOut = 0.3 + (y - 1.9) / (rackTop - 1.9) * (postZ - 0.35)
		Build.part({
			Name = "Straw",
			Size = Vector3.new(0.05, 0.05, rng:NextNumber(0.6, 1.1)),
			CFrame = CFrame.new(rng:NextNumber(-3.2, 3.2), y, side * zOut) * CFrame.Angles(rad(rng:NextNumber(-40, 40)), rad(rng:NextNumber(-50, 50)), 0),
			Material = MAT.Grass,
			Color = Build.vary(HAY, rng, 0.02, 0.1, 0.12),
			decor = true,
			Parent = model,
		})
	end
	-- Hay that fell into the trough and onto the ground.
	Build.part({
		Name = "TroughHay",
		Size = Vector3.new(6.6, 0.3, 2.6),
		CFrame = CFrame.new(0, 1.2, 0) * tilt(rng, 1),
		Material = MAT.Grass,
		Color = Build.vary(HAY, rng),
		decor = true,
		Parent = model,
	})
	for _, p in { Vector3.new(-2.4, 0.06, -1.7), Vector3.new(1.9, 0.06, 1.7) } do
		Build.part({
			Name = "GroundHay",
			Size = Vector3.new(1.4, 0.12, 0.8),
			CFrame = CFrame.new(p) * CFrame.Angles(0, rad(rng:NextNumber(0, 180)), 0),
			Material = MAT.Grass,
			Color = Build.vary(HAY, rng),
			decor = true,
			Parent = model,
		})
	end

	-- Small gable roof with sage fascia boards.
	local pitch = rad(28)
	local ridgeY = 6.85
	local slopeLen = 2.35
	for _, side in { -1, 1 } do
		local dir = Vector3.new(0, -math.sin(pitch), side * math.cos(pitch))
		local c = Vector3.new(0, ridgeY - 0.12, 0) + dir * (slopeLen / 2)
		local cf = CFrame.new(c) * CFrame.Angles(side * pitch, 0, 0)
		Build.part({
			Name = "RoofBoard",
			Size = Vector3.new(8.0, 0.14, slopeLen),
			CFrame = cf,
			Material = MAT.WoodPlanks,
			Color = rgb(100, 76, 54),
			Parent = model,
		})
		for r = 1, 3 do
			Build.part({
				Name = "Shingles",
				Size = Vector3.new(8.0, 0.08, 0.9),
				CFrame = cf * CFrame.new(0, 0.1 + r * 0.012, side * (-slopeLen / 2 + 0.45 + (r - 1) * 0.72)) * CFrame.Angles(side * rad(3), 0, 0),
				Material = MAT.RoofShingles,
				Color = Build.vary(rgb(112, 78, 58), rng),
				decor = true,
				Parent = model,
			})
		end
		local eave = Vector3.new(0, ridgeY - 0.12, 0) + dir * slopeLen
		Build.part({
			Name = "Fascia",
			Size = Vector3.new(8.0, 0.3, 0.1),
			CFrame = CFrame.new(eave + Vector3.new(0, -0.08, 0)),
			Material = MAT.Wood,
			Color = SAGE,
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "Ridge",
		Size = Vector3.new(8.0, 0.22, 0.4),
		CFrame = CFrame.new(0, ridgeY + 0.02, 0),
		Material = MAT.Wood,
		Color = rgb(120, 92, 66),
		decor = true,
		Parent = model,
	})
	for _, x in { -3.6, 3.6 } do
		Build.part({
			Name = "RidgePost",
			Size = Vector3.new(0.3, ridgeY - 5.6, 0.3),
			CFrame = CFrame.new(x, (ridgeY + 5.6) / 2 - 0.1, 0),
			Material = MAT.Wood,
			Color = DARK_TIMBER,
			decor = true,
			Parent = model,
		})
	end
	for _, p in { Vector3.new(-3.9, 0, -1.9), Vector3.new(3.9, 0, 1.9), Vector3.new(0.4, 0, -1.95) } do
		tuft(model, p, rng)
	end
end

---------------------------------------------------------------------------
-- Grain Hopper (6 x 10 x 6): slate-blue bin with a stepped funnel and conical
-- slate cap on a timber stand, chute down to a feed tray.
---------------------------------------------------------------------------
items.feeder_hopper = function(model: Model, size: Vector3, rng: Random)
	local deckY = 5.0
	local legXZ = 2.25
	for _, x in { -legXZ, legXZ } do
		for _, z in { -legXZ, legXZ } do
			Build.part({
				Name = "Footing",
				Size = Vector3.new(0.8, 0.3, 0.8),
				CFrame = CFrame.new(x, 0.15, z) * CFrame.Angles(0, rad(rng:NextNumber(-8, 8)), 0),
				Material = MAT.Granite,
				Color = Build.vary(rgb(140, 134, 124), rng),
				Parent = model,
			})
			Build.part({
				Name = "Leg",
				Size = Vector3.new(0.5, deckY - 0.3, 0.5),
				CFrame = CFrame.new(x, 0.3 + (deckY - 0.3) / 2, z),
				Material = MAT.Wood,
				Color = Build.vary(DARK_TIMBER, rng),
				Parent = model,
			})
		end
	end
	local faces = {
		{ Vector3.new(-legXZ, 0, -legXZ), Vector3.new(legXZ, 0, -legXZ) },
		{ Vector3.new(legXZ, 0, -legXZ), Vector3.new(legXZ, 0, legXZ) },
		{ Vector3.new(legXZ, 0, legXZ), Vector3.new(-legXZ, 0, legXZ) },
		{ Vector3.new(-legXZ, 0, legXZ), Vector3.new(-legXZ, 0, -legXZ) },
	}
	for i, f in faces do
		Build.beam(f[1] + Vector3.new(0, 1.6, 0), f[2] + Vector3.new(0, 1.6, 0), {
			Name = "Girt",
			Width = 0.3,
			Thickness = 0.3,
			Material = MAT.Wood,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
		if i ~= 1 then -- leave the front open for the tray
			Build.beam(f[1] + Vector3.new(0, 1.7, 0), f[2] + Vector3.new(0, deckY - 0.3, 0), {
				Name = "Brace",
				Width = 0.22,
				Thickness = 0.22,
				Material = MAT.Wood,
				Color = Build.vary(OAK, rng),
				decor = true,
				Parent = model,
			})
		end
		-- Deck ring boards (open centre for the funnel).
		local mid = (f[1] + f[2]) / 2
		local along = (f[2] - f[1]).Unit
		Build.part({
			Name = "Deck",
			Size = Vector3.new(5.2, 0.24, 1.1),
			CFrame = CFrame.lookAt(Vector3.new(mid.X * 0.86, deckY + 0.12, mid.Z * 0.86), Vector3.new(mid.X * 0.86, deckY + 0.12, mid.Z * 0.86) + along:Cross(Vector3.yAxis)),
			Material = MAT.WoodPlanks,
			Color = Build.vary(rgb(128, 98, 70), rng),
			Parent = model,
		})
	end

	-- Stepped funnel (riveted steel rings) and the main bin.
	local slateBlue = rgb(98, 112, 128)
	local funnel = { { 0.9, 5.15 }, { 1.6, 5.45 }, { 2.4, 5.75 }, { 3.2, 6.05 }, { 4.0, 6.35 } }
	for _, f in funnel do
		Build.cylinder({
			Name = "Funnel",
			Height = 0.32,
			Diameter = f[1],
			CFrame = CFrame.new(0, f[2], 0),
			Material = MAT.Metal,
			Color = Build.vary(slateBlue, rng, 0.005, 0.03, 0.04),
			Parent = model,
		})
	end
	local binBottom, binTop = 6.5, 8.6
	Build.cylinder({
		Name = "Bin",
		Height = binTop - binBottom,
		Diameter = 4.4,
		CFrame = CFrame.new(0, (binBottom + binTop) / 2, 0),
		Material = MAT.Metal,
		Color = slateBlue,
		Reflectance = 0.05,
		Parent = model,
	})
	for _, y in { binBottom + 0.1, (binBottom + binTop) / 2, binTop - 0.05 } do
		Build.cylinder({
			Name = "Band",
			Height = 0.16,
			Diameter = 4.52,
			CFrame = CFrame.new(0, y, 0),
			Material = MAT.Metal,
			Color = rgb(150, 160, 170),
			decor = true,
			Parent = model,
		})
	end
	-- Sight glass showing the grain level.
	Build.part({
		Name = "SightGlass",
		Size = Vector3.new(0.4, 1.4, 0.1),
		CFrame = CFrame.new(0, 7.5, -2.2),
		Material = MAT.Glass,
		Color = GRAIN,
		Transparency = 0.2,
		decor = true,
		Parent = model,
	})
	-- Conical slate cap from stacked discs, with a ball finial.
	local cap = { { 4.8, 8.75 }, { 3.9, 9.0 }, { 2.9, 9.25 }, { 1.9, 9.48 }, { 0.9, 9.66 } }
	for i, c in cap do
		Build.cylinder({
			Name = "Cap",
			Height = 0.26,
			Diameter = c[1],
			CFrame = CFrame.new(0, c[2], 0),
			Material = MAT.Slate,
			Color = Build.vary(rgb(80, 88, 98), rng, 0.01, 0.03, 0.05),
			decor = i > 1,
			Parent = model,
		})
	end
	Build.ball({
		Name = "Finial",
		Diameter = 0.36,
		CFrame = CFrame.new(0, 9.8, 0),
		Material = MAT.Metal,
		Color = rgb(150, 160, 170),
		decor = true,
		Parent = model,
	})
	-- Chute down to the tray, with a gate lever.
	Build.cylinderBetween(Vector3.new(0, 5.1, 0), Vector3.new(0, 1.7, -1.9), 0.55, {
		Name = "Chute",
		Material = MAT.Metal,
		Color = rgb(120, 130, 140),
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "ChuteCollar",
		Height = 0.25,
		Diameter = 0.7,
		CFrame = CFrame.new(0, 3.4, -0.95) * CFrame.Angles(rad(-29), 0, 0),
		Material = MAT.Metal,
		Color = rgb(96, 104, 112),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "GateLever",
		Size = Vector3.new(0.08, 1.0, 0.08),
		CFrame = CFrame.new(0.45, 3.8, -1.0) * CFrame.Angles(0, 0, rad(-25)),
		Material = MAT.Metal,
		Color = IRON,
		decor = true,
		Parent = model,
	})
	Build.ball({
		Name = "LeverKnob",
		Diameter = 0.2,
		CFrame = CFrame.new(0.66, 4.25, -1.0),
		Material = MAT.Wood,
		Color = rgb(142, 52, 40),
		decor = true,
		Parent = model,
	})
	-- Feed tray at the front.
	Build.part({
		Name = "TrayFloor",
		Size = Vector3.new(3.0, 0.2, 1.4),
		CFrame = CFrame.new(0, 1.0, -2.0),
		Material = MAT.WoodPlanks,
		Color = rgb(118, 90, 64),
		Parent = model,
	})
	for _, s in { -1, 1 } do
		Build.part({
			Name = "TraySide",
			Size = Vector3.new(3.2, 0.5, 0.16),
			CFrame = CFrame.new(0, 1.3, -2.0 + s * 0.72),
			Material = MAT.WoodPlanks,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
		Build.part({
			Name = "TrayEnd",
			Size = Vector3.new(0.16, 0.5, 1.4),
			CFrame = CFrame.new(s * 1.52, 1.3, -2.0),
			Material = MAT.WoodPlanks,
			Color = Build.vary(OAK, rng),
			Parent = model,
		})
		Build.part({
			Name = "TrayLeg",
			Size = Vector3.new(0.24, 0.9, 0.24),
			CFrame = CFrame.new(s * 1.3, 0.45, -2.5),
			Material = MAT.Wood,
			Color = DARK_TIMBER,
			Parent = model,
		})
	end
	Build.part({
		Name = "TrayGrain",
		Size = Vector3.new(2.8, 0.1, 1.2),
		CFrame = CFrame.new(0, 1.42, -2.0),
		Material = MAT.Pebble,
		Color = GRAIN,
		decor = true,
		Parent = model,
	})
	Build.ball({
		Name = "TrayHeap",
		Diameter = 0.9,
		CFrame = CFrame.new(0.1, 1.2, -1.95),
		Material = MAT.Pebble,
		Color = Build.vary(GRAIN, rng),
		decor = true,
		Parent = model,
	})
	-- Ladder up the right side.
	for _, z in { -0.4, 0.4 } do
		Build.part({
			Name = "LadderRail",
			Size = Vector3.new(0.14, 5.4, 0.14),
			CFrame = CFrame.new(2.75, 2.6, z) * CFrame.Angles(0, 0, rad(-6)),
			Material = MAT.Wood,
			Color = Build.vary(OAK, rng),
			decor = true,
			Parent = model,
		})
	end
	for i = 1, 5 do
		local y = i * 0.95
		Build.part({
			Name = "Rung",
			Size = Vector3.new(0.1, 0.1, 0.9),
			CFrame = CFrame.new(2.75 + (2.6 - y) * math.tan(rad(6)) * -1 + 0, y, 0),
			Material = MAT.Wood,
			Color = OAK,
			decor = true,
			Parent = model,
		})
	end
	-- Two burlap grain sacks slumped against a leg.
	for i, p in { Vector3.new(-2.1, 0, 1.4), Vector3.new(-1.3, 0, 2.2) } do
		local h = 1.4 - i * 0.15
		Build.part({
			Name = "Sack",
			Size = Vector3.new(0.9, h, 0.7),
			CFrame = CFrame.new(p + Vector3.new(0, h / 2, 0)) * CFrame.Angles(0, rad(rng:NextNumber(-30, 30)), rad(rng:NextNumber(-6, 6))),
			Material = MAT.Fabric,
			Color = Build.vary(rgb(168, 140, 98), rng),
			decor = true,
			Parent = model,
		})
		Build.ball({
			Name = "SackTop",
			Diameter = 0.7,
			CFrame = CFrame.new(p + Vector3.new(0, h, 0)),
			Material = MAT.Fabric,
			Color = Build.vary(rgb(160, 132, 92), rng),
			decor = true,
			Parent = model,
		})
	end
	for _, p in { Vector3.new(2.6, 0, -2.6), Vector3.new(-2.6, 0, -2.5), Vector3.new(2.4, 0, 2.6) } do
		tuft(model, p, rng)
	end
end

---------------------------------------------------------------------------
-- Automatic Feeder (8 x 9 x 8): brass clockwork hopper under a glass dome on a
-- purple iron cabinet, turning gears, four portion dishes.
---------------------------------------------------------------------------
items.feeder_auto = function(model: Model, size: Vector3, rng: Random)
	Build.cylinder({
		Name = "Plinth",
		Height = 0.5,
		Diameter = 7.6,
		CFrame = CFrame.new(0, 0.25, 0),
		Material = MAT.Granite,
		Color = rgb(122, 118, 114),
		Parent = model,
	})
	Build.cylinder({
		Name = "PlinthTop",
		Height = 0.14,
		Diameter = 7.2,
		CFrame = CFrame.new(0, 0.57, 0),
		Material = MAT.Marble,
		Color = rgb(206, 200, 190),
		Parent = model,
	})
	-- Purple painted iron cabinet with brass corner trims.
	Build.part({
		Name = "Cabinet",
		Size = Vector3.new(3.6, 1.5, 3.6),
		CFrame = CFrame.new(0, 0.64 + 0.75, 0),
		Material = MAT.Metal,
		Color = PURPLE,
		Parent = model,
	})
	for _, x in { -1.8, 1.8 } do
		for _, z in { -1.8, 1.8 } do
			Build.part({
				Name = "CornerTrim",
				Size = Vector3.new(0.22, 1.6, 0.22),
				CFrame = CFrame.new(x, 0.64 + 0.8, z),
				Material = MAT.Metal,
				Color = BRASS,
				Reflectance = 0.12,
				decor = true,
				Parent = model,
			})
		end
	end
	Build.part({
		Name = "CabinetTop",
		Size = Vector3.new(3.9, 0.2, 3.9),
		CFrame = CFrame.new(0, 2.24, 0),
		Material = MAT.Metal,
		Color = BRASS,
		Reflectance = 0.12,
		Parent = model,
	})
	-- Brass hopper with bands.
	local hopperBottom, hopperTop = 2.34, 5.8
	Build.cylinder({
		Name = "Hopper",
		Height = hopperTop - hopperBottom,
		Diameter = 3.4,
		CFrame = CFrame.new(0, (hopperBottom + hopperTop) / 2, 0),
		Material = MAT.Metal,
		Color = rgb(196, 150, 70),
		Reflectance = 0.15,
		Parent = model,
	})
	for _, y in { hopperBottom + 0.2, hopperTop - 0.15 } do
		Build.cylinder({
			Name = "Band",
			Height = 0.22,
			Diameter = 3.55,
			CFrame = CFrame.new(0, y, 0),
			Material = MAT.Metal,
			Color = PURPLE,
			decor = true,
			Parent = model,
		})
	end
	-- Glass dome over a grain mound, with a warm inner glow.
	local grain = Build.ball({
		Name = "DomeGrain",
		Diameter = 2.6,
		CFrame = CFrame.new(0, hopperTop - 0.6, 0),
		Material = MAT.Pebble,
		Color = GRAIN,
		decor = true,
		Parent = model,
	})
	Build.light(grain, "Point", {
		Color = rgb(255, 196, 128),
		Brightness = 0.6,
		Range = 9,
		Shadows = false,
	})
	Build.ball({
		Name = "Dome",
		Diameter = 3.3,
		CFrame = CFrame.new(0, hopperTop, 0),
		Material = MAT.Glass,
		Color = rgb(220, 230, 236),
		Transparency = 0.55,
		Reflectance = 0.2,
		CastShadow = false,
		Parent = model,
	})
	Build.cylinder({
		Name = "SpireBase",
		Height = 0.5,
		Diameter = 0.5,
		CFrame = CFrame.new(0, hopperTop + 1.75, 0),
		Material = MAT.Metal,
		Color = BRASS,
		Reflectance = 0.12,
		decor = true,
		Parent = model,
	})
	Build.ball({
		Name = "SpireBall",
		Diameter = 0.5,
		CFrame = CFrame.new(0, hopperTop + 2.2, 0),
		Material = MAT.Metal,
		Color = BRASS,
		Reflectance = 0.15,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "SpireTip",
		Size = Vector3.new(0.2, 0.2, 0.2),
		CFrame = CFrame.new(0, hopperTop + 2.55, 0) * CFrame.Angles(rad(45), 0, rad(35)),
		Material = MAT.Metal,
		Color = BRASS,
		decor = true,
		Parent = model,
	})
	-- Clock face on the front.
	local clock = CFrame.new(0, 4.1, -1.72)
	Build.cylinder({
		Name = "ClockBezel",
		Height = 0.16,
		Diameter = 2.1,
		CFrame = clock * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Metal,
		Color = PURPLE,
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "ClockFace",
		Height = 0.06,
		Diameter = 1.8,
		CFrame = clock * CFrame.new(0, 0, -0.08) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 226, 204),
		decor = true,
		Parent = model,
	})
	for i = 1, 12 do
		local a = (i / 12) * TAU
		local big = i % 3 == 0
		Build.part({
			Name = "Tick",
			Size = Vector3.new(big and 0.08 or 0.05, big and 0.2 or 0.12, 0.03),
			CFrame = clock * CFrame.new(0, 0, -0.12) * CFrame.Angles(0, 0, a) * CFrame.new(0, 0.74, 0),
			Material = MAT.SmoothPlastic,
			Color = rgb(46, 46, 50),
			decor = true,
			Parent = model,
		})
	end
	for i, h in { { 0.5, rad(-60) }, { 0.7, rad(30) } } do
		Build.part({
			Name = "ClockHand",
			Size = Vector3.new(0.06, h[1], 0.03),
			CFrame = clock * CFrame.new(0, 0, -0.14 - i * 0.01) * CFrame.Angles(0, 0, h[2]) * CFrame.new(0, h[1] / 2, 0),
			Material = MAT.Metal,
			Color = rgb(40, 40, 44),
			decor = true,
			Parent = model,
		})
	end
	-- Gear train on the right side; each gear spins on the client (FV_Spin).
	local function gear(name: string, centre: Vector3, radius: number, teeth: number, speed: number)
		local g = Instance.new("Model")
		g.Name = name
		local cf = CFrame.new(centre)
		local pivot = Build.part({
			Name = "SpinPivot",
			Size = Vector3.new(0.1, 0.1, 0.1),
			CFrame = cf,
			Transparency = 1,
			decor = true,
			Parent = g,
		})
		Build.cylinder({
			Name = "GearDisc",
			Height = 0.2,
			Diameter = radius * 2,
			CFrame = cf * CFrame.Angles(0, 0, rad(-90)),
			Material = MAT.Metal,
			Color = BRASS,
			Reflectance = 0.15,
			decor = true,
			Parent = g,
		})
		Build.cylinder({
			Name = "GearHub",
			Height = 0.3,
			Diameter = radius * 0.5,
			CFrame = cf * CFrame.new(0.05, 0, 0) * CFrame.Angles(0, 0, rad(-90)),
			Material = MAT.Metal,
			Color = PURPLE,
			decor = true,
			Parent = g,
		})
		for i = 1, teeth do
			local a = (i / teeth) * TAU
			Build.part({
				Name = "Tooth",
				Size = Vector3.new(0.2, 0.24, 0.26),
				CFrame = cf * CFrame.Angles(a, 0, 0) * CFrame.new(0, radius + 0.08, 0),
				Material = MAT.Metal,
				Color = BRASS,
				decor = true,
				Parent = g,
			})
		end
		g.PrimaryPart = pivot
		g.WorldPivot = cf
		g:SetAttribute("SpinAxis", Vector3.new(1, 0, 0))
		g:SetAttribute("SpinSpeed", speed)
		g:AddTag("FV_Spin")
		g.Parent = model
	end
	gear("BigGear", Vector3.new(1.85, 3.6, 0.2), 1.1, 12, 24)
	gear("SmallGear", Vector3.new(1.85, 3.6 + 1.2, 0.2 + 1.2), 0.55, 8, -48)
	-- Four brass spouts into portion dishes on the plinth.
	for i = 0, 3 do
		local a = rad(45 + i * 90)
		local dir = Vector3.new(math.cos(a), 0, math.sin(a))
		local dish = dir * 2.75
		Build.cylinderBetween(Vector3.new(0, 3.0, 0) + dir * 1.6, dish + Vector3.new(0, 1.45, 0), 0.32, {
			Name = "Spout",
			Material = MAT.Metal,
			Color = BRASS,
			Reflectance = 0.12,
			decor = true,
			Parent = model,
		})
		Build.cylinder({
			Name = "Dish",
			Height = 0.4,
			Diameter = 1.4,
			CFrame = CFrame.new(dish + Vector3.new(0, 0.84, 0)),
			Material = MAT.Metal,
			Color = rgb(196, 150, 70),
			Reflectance = 0.1,
			Parent = model,
		})
		Build.cylinder({
			Name = "DishRim",
			Height = 0.08,
			Diameter = 1.52,
			CFrame = CFrame.new(dish + Vector3.new(0, 1.05, 0)),
			Material = MAT.Metal,
			Color = PURPLE,
			decor = true,
			Parent = model,
		})
		Build.ball({
			Name = "Portion",
			Diameter = 0.9,
			CFrame = CFrame.new(dish + Vector3.new(0, 0.85, 0)),
			Material = MAT.Pebble,
			Color = Build.vary(GRAIN, rng),
			decor = true,
			Parent = model,
		})
	end
end

---------------------------------------------------------------------------
-- Golden Banquet Trough (14 x 5 x 6): marble and gold, heaped with a feast.
---------------------------------------------------------------------------
items.feeder_banquet = function(model: Model, size: Vector3, rng: Random)
	Build.part({
		Name = "Plinth",
		Size = Vector3.new(13.4, 0.5, 5.4),
		CFrame = CFrame.new(0, 0.25, 0),
		Material = MAT.Marble,
		Color = rgb(214, 208, 196),
		Parent = model,
	})
	Build.part(goldProps({
		Name = "PlinthTrim",
		Size = Vector3.new(13.5, 0.08, 5.5),
		CFrame = CFrame.new(0, 0.46, 0),
		decor = true,
		Parent = model,
	}))
	-- Gilded claw feet.
	for _, x in { -5.6, 5.6 } do
		for _, z in { -1.9, 1.9 } do
			Build.cylinder(goldProps({
				Name = "FootStem",
				Height = 0.5,
				Diameter = 0.55,
				CFrame = CFrame.new(x, 0.75, z),
				Parent = model,
			}))
			Build.ball(goldProps({
				Name = "Foot",
				Diameter = 0.85,
				CFrame = CFrame.new(x, 0.75, z - 0.1 * (z > 0 and -1 or 1)),
				decor = true,
				Parent = model,
			}))
		end
	end
	-- Marble trough body.
	Build.part({
		Name = "Basin",
		Size = Vector3.new(11.8, 0.5, 4.0),
		CFrame = CFrame.new(0, 1.25, 0),
		Material = MAT.Marble,
		Color = MARBLE,
		Parent = model,
	})
	for _, side in { -1, 1 } do
		Build.part({
			Name = "Wall",
			Size = Vector3.new(12.4, 2.4, 0.5),
			CFrame = CFrame.new(0, 1.0 + 1.2, side * 2.2),
			Material = MAT.Marble,
			Color = Build.vary(MARBLE, rng, 0.005, 0.02, 0.03),
			Parent = model,
		})
		Build.part(goldProps({
			Name = "Rim",
			Size = Vector3.new(12.6, 0.2, 0.7),
			CFrame = CFrame.new(0, 3.5, side * 2.2),
			Parent = model,
		}))
		Build.part(goldProps({
			Name = "Band",
			Size = Vector3.new(12.42, 0.12, 0.54),
			CFrame = CFrame.new(0, 1.35, side * 2.2),
			decor = true,
			Parent = model,
		}))
		-- Crest medallions on the long faces.
		for _, x in { -3.6, 0, 3.6 } do
			local c = CFrame.new(x, 2.35, side * 2.5) * CFrame.Angles(rad(90), 0, 0)
			Build.cylinder(goldProps({
				Name = "Crest",
				Height = 0.12,
				Diameter = 1.1,
				CFrame = c,
				decor = true,
				Parent = model,
			}))
			Build.cylinder({
				Name = "CrestInlay",
				Height = 0.14,
				Diameter = 0.72,
				CFrame = c,
				Material = MAT.Marble,
				Color = rgb(240, 234, 224),
				decor = true,
				Parent = model,
			})
			Build.part(goldProps({
				Name = "CrestStar",
				Size = Vector3.new(0.3, 0.3, 0.18),
				CFrame = CFrame.new(x, 2.35, side * 2.56) * CFrame.Angles(0, 0, rad(45)),
				decor = true,
				Parent = model,
			}))
		end
	end
	for _, s in { -1, 1 } do
		Build.part({
			Name = "EndWall",
			Size = Vector3.new(0.5, 2.4, 4.9),
			CFrame = CFrame.new(s * 6.0, 2.2, 0),
			Material = MAT.Marble,
			Color = MARBLE,
			Parent = model,
		})
		-- Gilded scroll ends.
		for _, z in { -1.9, 1.9 } do
			Build.cylinder(goldProps({
				Name = "Scroll",
				Height = 0.9,
				Diameter = 1.1,
				CFrame = CFrame.new(s * 6.45, 3.2, z) * CFrame.Angles(rad(90), 0, 0),
				decor = true,
				Parent = model,
			}))
		end
		Build.part(goldProps({
			Name = "EndRim",
			Size = Vector3.new(0.7, 0.19, 4.9),
			CFrame = CFrame.new(s * 6.05, 3.505, 0),
			decor = true,
			Parent = model,
		}))
	end
	-- The feast: golden grain bed, heaps, apples, pears, grapes and carrots.
	Build.part({
		Name = "GrainBed",
		Size = Vector3.new(11.6, 0.2, 3.9),
		CFrame = CFrame.new(0, 3.2, 0),
		Material = MAT.Pebble,
		Color = rgb(222, 184, 92),
		decor = true,
		Parent = model,
	})
	for i = 1, 5 do
		Build.ball({
			Name = "GrainHeap",
			Diameter = rng:NextNumber(1.2, 1.6),
			CFrame = CFrame.new(-4.8 + (i - 1) * 2.4 + rng:NextNumber(-0.3, 0.3), 3.0, rng:NextNumber(-0.6, 0.6)),
			Material = MAT.Pebble,
			Color = Build.vary(rgb(222, 184, 92), rng),
			decor = true,
			Parent = model,
		})
	end
	for _ = 1, 9 do
		Build.ball({
			Name = "Apple",
			Diameter = rng:NextNumber(0.42, 0.52),
			CFrame = CFrame.new(rng:NextNumber(-5.3, 5.3), 3.45, rng:NextNumber(-1.5, 1.5)),
			Material = MAT.SmoothPlastic,
			Color = Build.vary(rgb(178, 40, 36), rng, 0.02, 0.06, 0.1),
			decor = true,
			Parent = model,
		})
	end
	for _ = 1, 3 do
		Build.ball({
			Name = "Pear",
			Diameter = 0.48,
			CFrame = CFrame.new(rng:NextNumber(-5, 5), 3.45, rng:NextNumber(-1.4, 1.4)),
			Material = MAT.SmoothPlastic,
			Color = Build.vary(rgb(176, 186, 74), rng),
			decor = true,
			Parent = model,
		})
	end
	for _, c in { Vector3.new(-2.4, 3.4, -0.9), Vector3.new(3.0, 3.4, 0.8) } do
		for k = 1, 5 do
			local off = Vector3.new((k % 3 - 1) * 0.2, (k > 3) and 0.18 or 0, (k % 2) * 0.18)
			Build.ball({
				Name = "Grape",
				Diameter = 0.24,
				CFrame = CFrame.new(c + off),
				Material = MAT.SmoothPlastic,
				Color = Build.vary(rgb(92, 50, 110), rng),
				decor = true,
				Parent = model,
			})
		end
	end
	for _ = 1, 3 do
		local p = Vector3.new(rng:NextNumber(-4.5, 4.5), 3.5, rng:NextNumber(-1.2, 1.2))
		local cf = CFrame.new(p) * CFrame.Angles(0, rad(rng:NextNumber(0, 180)), rad(80))
		Build.cylinder({
			Name = "Carrot",
			Height = 0.9,
			Diameter = 0.22,
			CFrame = cf,
			Material = MAT.SmoothPlastic,
			Color = Build.vary(rgb(226, 120, 40), rng),
			decor = true,
			Parent = model,
		})
		Build.part({
			Name = "CarrotTop",
			Size = Vector3.new(0.3, 0.06, 0.2),
			CFrame = cf * CFrame.new(0, 0.5, 0),
			Material = MAT.LeafyGrass,
			Color = rgb(84, 130, 54),
			decor = true,
			Parent = model,
		})
	end
	local sparkle = Instance.new("ParticleEmitter")
	sparkle.Name = "GoldSparkle"
	sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparkle.Rate = 4
	sparkle.Lifetime = NumberRange.new(1, 2)
	sparkle.Speed = NumberRange.new(0.3, 0.8)
	sparkle.SpreadAngle = Vector2.new(30, 30)
	sparkle.LightEmission = 0.8
	sparkle.Color = ColorSequence.new(rgb(255, 226, 150))
	sparkle.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.2),
		NumberSequenceKeypoint.new(1, 0),
	})
	sparkle.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.2),
		NumberSequenceKeypoint.new(1, 1),
	})
	sparkle.Parent = model:FindFirstChild("GrainBed")
end

return { items = items }
