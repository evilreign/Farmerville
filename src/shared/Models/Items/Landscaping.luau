-- Landscaping builders (Diana's Decorations): path tiles, hedges, walls, mounds,
-- beds, trees, a pond and a garden shed. Built around the origin, base at
-- Y = 0, inside `size`, front facing -Z. The Root part is added by
-- Models/init.luau.
--
-- Path tiles are very flat: their top surface is a collidable floor that
-- players walk on, never higher than the item's size Y.

local Build = require(script.Parent.Parent.Parent.Util.Build)

local MAT = Enum.Material
local rgb = Color3.fromRGB
local rad = math.rad
local TAU = math.pi * 2

local OAK = rgb(139, 104, 72)
local DARK_TIMBER = rgb(86, 62, 44)
local CREAM = rgb(236, 226, 204)
local STONE = rgb(150, 144, 132)
local COBBLE = rgb(132, 124, 112)
local SLATE = rgb(96, 102, 110)
local MEADOW = rgb(104, 140, 60)
local LEAF_DEEP = rgb(62, 102, 46)
local LEAF_LIGHT = rgb(124, 162, 72)
local WATER = rgb(64, 120, 140)
local SHINGLE = rgb(112, 78, 58)

local FLOWER_COLOURS = {
	rgb(218, 86, 108), -- rose
	rgb(236, 196, 80), -- buttercup
	rgb(150, 112, 200), -- lavender
	rgb(240, 232, 214), -- daisy cream
	rgb(226, 132, 64), -- marigold
	rgb(232, 150, 186), -- pink
}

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
			Color = Build.vary(MEADOW, rng, 0.02, 0.1, 0.12),
			decor = true,
			Parent = model,
		})
	end
end

-- A flower: thin stem and a blossom ball (both decor).
local function flower(model: Model, base: Vector3, height: number, rng: Random, color: Color3?, bloom: number?)
	local c = color or FLOWER_COLOURS[rng:NextInteger(1, #FLOWER_COLOURS)]
	local top = base + Vector3.new(rng:NextNumber(-0.12, 0.12), height, rng:NextNumber(-0.12, 0.12))
	Build.cylinderBetween(base, top, 0.06, {
		Name = "Stem",
		Material = MAT.Grass,
		Color = Build.vary(rgb(86, 124, 54), rng),
		decor = true,
		Parent = model,
	})
	Build.ball({
		Name = "Blossom",
		Diameter = bloom or rng:NextNumber(0.3, 0.42),
		CFrame = CFrame.new(top),
		Material = MAT.SmoothPlastic,
		Color = Build.vary(c, rng, 0.015, 0.06, 0.08),
		decor = true,
		Parent = model,
	})
end

-- Tapered multi-part trunk from `base`, returning the top point.
local function trunk(model: Model, base: Vector3, segments: { { number } }, color: Color3, rng: Random, lean: number): Vector3
	local p = base
	local dir = Vector3.new(rng:NextNumber(-lean, lean), 1, rng:NextNumber(-lean, lean)).Unit
	for i, seg in segments do
		local h, d = seg[1], seg[2]
		local q = p + dir * h
		Build.cylinderBetween(p - dir * 0.15, q, d, {
			Name = "Trunk",
			Material = MAT.Wood,
			Color = Build.vary(color, rng, 0.01, 0.04, 0.05),
			CanCollide = i == 1,
			CastShadow = true,
			Parent = model,
		})
		p = q
		dir = (dir + Vector3.new(rng:NextNumber(-lean, lean), 0, rng:NextNumber(-lean, lean))).Unit
	end
	return p
end

-- Root flares: wedges around the trunk base, high side against the trunk.
local function rootFlares(model: Model, radius: number, count: number, size: Vector3, color: Color3, rng: Random)
	for i = 1, count do
		local a = (i / count) * TAU + rng:NextNumber(-0.3, 0.3)
		local dir = Vector3.new(math.cos(a), 0, math.sin(a))
		local pos = dir * (radius + size.Z / 2 - 0.1) + Vector3.new(0, size.Y / 2, 0)
		Build.wedge({
			Name = "RootFlare",
			Size = size,
			CFrame = CFrame.lookAt(pos, pos + dir),
			Material = MAT.Wood,
			Color = Build.vary(color, rng, 0.01, 0.04, 0.06),
			decor = true,
			Parent = model,
		})
	end
end

local function leafBall(model: Model, pos: Vector3, d: number, color: Color3, rng: Random, collide: boolean?)
	return Build.ball({
		Name = "Leaves",
		Diameter = d,
		CFrame = CFrame.new(pos),
		Material = MAT.LeafyGrass,
		Color = Build.vary(color, rng, 0.02, 0.07, 0.08),
		CanCollide = collide == true,
		CanQuery = collide == true,
		CastShadow = true,
		CanTouch = false,
		Parent = model,
	})
end

local function branch(model: Model, a: Vector3, b: Vector3, d: number, color: Color3, rng: Random)
	Build.cylinderBetween(a, b, d, {
		Name = "Branch",
		Material = MAT.Wood,
		Color = Build.vary(color, rng, 0.01, 0.04, 0.05),
		decor = true,
		Parent = model,
	})
end

local items = {}

---------------------------------------------------------------------------
-- Path tiles (8 x ~0.4 x 8)
---------------------------------------------------------------------------
items.land_path_cobble = function(model: Model, size: Vector3, rng: Random)
	-- The walkable floor: cobblestone-textured slab.
	Build.part({
		Name = "Floor",
		Size = Vector3.new(7.2, 0.3, 7.2),
		CFrame = CFrame.new(0, 0.15, 0),
		Material = MAT.Cobblestone,
		Color = Build.vary(COBBLE, rng, 0.01, 0.03, 0.04),
		Parent = model,
	})
	-- Granite kerb setts around the edge, slightly proud.
	for i = 0, 3 do
		local cf = CFrame.Angles(0, i * math.pi / 2, 0)
		Build.part({
			Name = "Kerb",
			Size = Vector3.new(i % 2 == 0 and 8.0 or 7.2, 0.36, 0.4),
			CFrame = cf * CFrame.new(0, 0.18, -3.8),
			Material = MAT.Granite,
			Color = Build.vary(rgb(146, 140, 130), rng),
			Parent = model,
		})
	end
	-- Individually raised cobbles in a few tones so the surface isn't flat.
	for _ = 1, 12 do
		Build.part({
			Name = "Cobble",
			Size = Vector3.new(rng:NextNumber(0.45, 0.65), 0.08, rng:NextNumber(0.4, 0.55)),
			CFrame = CFrame.new(rng:NextNumber(-3.2, 3.2), 0.33, rng:NextNumber(-3.2, 3.2)) * CFrame.Angles(0, rad(rng:NextNumber(0, 90)), 0),
			Material = MAT.Cobblestone,
			Color = Build.vary(rgb(146, 136, 122), rng, 0.02, 0.06, 0.12),
			decor = true,
			Parent = model,
		})
	end
	-- Moss in the joints near the edges.
	for _ = 1, 3 do
		Build.part({
			Name = "Moss",
			Size = Vector3.new(rng:NextNumber(0.6, 1.2), 0.04, 0.25),
			CFrame = CFrame.new(rng:NextNumber(-3, 3), 0.31, (rng:NextNumber() < 0.5 and -1 or 1) * 3.35) * CFrame.Angles(0, rad(rng:NextNumber(-15, 15)), 0),
			Material = MAT.LeafyGrass,
			Color = Build.vary(rgb(86, 116, 56), rng),
			decor = true,
			Parent = model,
		})
	end
end

items.land_path_gravel = function(model: Model, size: Vector3, rng: Random)
	Build.part({
		Name = "Floor",
		Size = Vector3.new(7.2, 0.22, 8.0),
		CFrame = CFrame.new(0, 0.11, 0),
		Material = MAT.Pebble,
		Color = Build.vary(rgb(170, 160, 142), rng, 0.01, 0.03, 0.04),
		Parent = model,
	})
	-- Darker wheel-rut bands worn into the gravel.
	for _, x in { -1.6, 1.6 } do
		Build.part({
			Name = "Rut",
			Size = Vector3.new(0.9, 0.04, 8.0),
			CFrame = CFrame.new(x + rng:NextNumber(-0.1, 0.1), 0.215, 0),
			Material = MAT.Pebble,
			Color = rgb(140, 130, 114),
			decor = true,
			Parent = model,
		})
	end
	-- Timber edge boards with little stakes.
	for _, s in { -1, 1 } do
		Build.part({
			Name = "Edge",
			Size = Vector3.new(0.4, 0.3, 8.0),
			CFrame = CFrame.new(s * 3.8, 0.15, 0),
			Material = MAT.Wood,
			Color = Build.vary(rgb(110, 84, 60), rng),
			Parent = model,
		})
		for z = -3, 3, 3 do
			Build.part({
				Name = "Stake",
				Size = Vector3.new(0.12, 0.28, 0.12),
				CFrame = CFrame.new(s * 4.06, 0.14, z),
				Material = MAT.Wood,
				Color = DARK_TIMBER,
				decor = true,
				Parent = model,
			})
		end
	end
	for _ = 1, 8 do
		local d = rng:NextNumber(0.22, 0.4)
		Build.part({
			Name = "Stone",
			Size = Vector3.new(d, 0.08, d * 0.8),
			CFrame = CFrame.new(rng:NextNumber(-3.3, 3.3), 0.25, rng:NextNumber(-3.8, 3.8)) * CFrame.Angles(0, rad(rng:NextNumber(0, 180)), 0),
			Material = MAT.Pebble,
			Color = Build.vary(STONE, rng, 0.02, 0.06, 0.14),
			decor = true,
			Parent = model,
		})
	end
end

items.land_path_flagstone = function(model: Model, size: Vector3, rng: Random)
	Build.part({
		Name = "Turf",
		Size = Vector3.new(8.0, 0.15, 8.0),
		CFrame = CFrame.new(0, 0.075, 0),
		Material = MAT.Grass,
		Color = Build.vary(MEADOW, rng, 0.01, 0.04, 0.05),
		Parent = model,
	})
	-- Irregular slate flagstones on a jittered 3 x 3 grid.
	for gx = -1, 1 do
		for gz = -1, 1 do
			local w = rng:NextNumber(1.9, 2.3)
			local d = rng:NextNumber(1.8, 2.2)
			Build.part({
				Name = "Flagstone",
				Size = Vector3.new(w, 0.2, d),
				CFrame = CFrame.new(gx * 2.55 + rng:NextNumber(-0.15, 0.15), 0.25, gz * 2.55 + rng:NextNumber(-0.15, 0.15))
					* CFrame.Angles(0, rad(rng:NextNumber(-12, 12)), 0),
				Material = MAT.Slate,
				Color = Build.vary(rgb(104, 108, 112), rng, 0.02, 0.06, 0.1),
				Parent = model,
			})
		end
	end
	-- Small filler stones and grass tufts in the joints.
	for _ = 1, 4 do
		Build.part({
			Name = "Filler",
			Size = Vector3.new(rng:NextNumber(0.5, 0.8), 0.16, rng:NextNumber(0.4, 0.7)),
			CFrame = CFrame.new(rng:NextNumber(-3.3, 3.3), 0.2, rng:NextNumber(-3.3, 3.3)) * CFrame.Angles(0, rad(rng:NextNumber(0, 90)), 0),
			Material = MAT.Slate,
			Color = Build.vary(rgb(120, 122, 124), rng),
			decor = true,
			Parent = model,
		})
	end
	for _, p in { Vector3.new(-1.28, 0.1, 0.4), Vector3.new(1.3, 0.1, -1.2) } do
		tuft(model, p, rng, 0.5)
	end
end

items.land_path_boardwalk = function(model: Model, size: Vector3, rng: Random)
	-- Low joists running along Z.
	for _, x in { -3.4, 0, 3.4 } do
		Build.part({
			Name = "Joist",
			Size = Vector3.new(0.45, 0.5, 8.0),
			CFrame = CFrame.new(x, 0.25, 0),
			Material = MAT.Wood,
			Color = Build.vary(DARK_TIMBER, rng),
			Parent = model,
		})
	end
	-- Weathered planks across X with small gaps.
	local n = 10
	local pitch = 8.0 / n
	for i = 1, n do
		local z = -4 + (i - 0.5) * pitch
		local tone = (i % 3 == 0) and rgb(160, 132, 100) or rgb(138, 108, 78)
		Build.part({
			Name = "Plank",
			Size = Vector3.new(8.0, 0.22, pitch - 0.07),
			CFrame = CFrame.new(rng:NextNumber(-0.08, 0.08), 0.61, z) * CFrame.Angles(0, 0, rad(rng:NextNumber(-0.4, 0.4))),
			Material = MAT.WoodPlanks,
			Color = Build.vary(tone, rng, 0.01, 0.05, 0.06),
			Parent = model,
		})
	end
	-- Nail lines over each joist.
	for _, x in { -3.4, 0, 3.4 } do
		Build.part({
			Name = "Nails",
			Size = Vector3.new(0.08, 0.02, 7.6),
			CFrame = CFrame.new(x, 0.73, 0),
			Material = MAT.Metal,
			Color = rgb(70, 66, 62),
			decor = true,
			Parent = model,
		})
	end
end

---------------------------------------------------------------------------
-- Hedges
---------------------------------------------------------------------------
local function hedge(model: Model, length: number, height: number, depth: number, color: Color3, rng: Random, clumps: number)
	local r = depth * 0.22
	local bodyTop = height - r
	-- Mulch strip and woody base.
	Build.part({
		Name = "Mulch",
		Size = Vector3.new(length, 0.14, depth + 0.3),
		CFrame = CFrame.new(0, 0.07, 0),
		Material = MAT.Ground,
		Color = rgb(84, 64, 46),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "Hedge",
		Size = Vector3.new(length, bodyTop - 0.14, depth),
		CFrame = CFrame.new(0, 0.14 + (bodyTop - 0.14) / 2, 0),
		Material = MAT.LeafyGrass,
		Color = Build.vary(color, rng, 0.01, 0.04, 0.04),
		Parent = model,
	})
	-- Rounded top: a narrower block plus two cylinders along the edges.
	Build.part({
		Name = "HedgeTop",
		Size = Vector3.new(length, r, depth - 2 * r),
		CFrame = CFrame.new(0, bodyTop + r / 2, 0),
		Material = MAT.LeafyGrass,
		Color = Build.vary(color:Lerp(LEAF_LIGHT, 0.25), rng, 0.01, 0.04, 0.04),
		decor = true,
		Parent = model,
	})
	for _, s in { -1, 1 } do
		Build.cylinder({
			Name = "HedgeEdge",
			Height = length,
			Diameter = 2 * r,
			CFrame = CFrame.new(0, bodyTop, s * (depth / 2 - r)) * CFrame.Angles(0, 0, rad(90)),
			Material = MAT.LeafyGrass,
			Color = Build.vary(color:Lerp(LEAF_LIGHT, 0.15), rng, 0.01, 0.04, 0.04),
			decor = true,
			Parent = model,
		})
	end
	-- Leaf clumps breaking up the clipped faces.
	for _ = 1, clumps do
		local side = rng:NextNumber() < 0.5 and -1 or 1
		local d = rng:NextNumber(0.9, 1.4)
		leafBall(model, Vector3.new(rng:NextNumber(-length / 2 + 0.7, length / 2 - 0.7), rng:NextNumber(0.8, bodyTop - 0.4), side * (depth / 2 - d * 0.25)), d, color, rng)
	end
	-- Fresh light growth on top.
	for _ = 1, math.floor(clumps / 3) do
		local d = rng:NextNumber(0.7, 1.0)
		leafBall(model, Vector3.new(rng:NextNumber(-length / 2 + 0.6, length / 2 - 0.6), height - d / 2, rng:NextNumber(-0.3, 0.3)), d, LEAF_LIGHT, rng)
	end
end

items.land_hedge = function(model: Model, size: Vector3, rng: Random)
	hedge(model, 8, 4, 2.6, rgb(70, 106, 50), rng, 10)
end

items.land_hedge_tall = function(model: Model, size: Vector3, rng: Random)
	hedge(model, 8, 9, 3.0, rgb(58, 92, 44), rng, 16)
end

---------------------------------------------------------------------------
-- Dry Stone Wall (8 x 4 x 2.5)
---------------------------------------------------------------------------
items.land_stone_wall = function(model: Model, size: Vector3, rng: Random)
	Build.part({
		Name = "Core",
		Size = Vector3.new(7.6, 3.0, 1.6),
		CFrame = CFrame.new(0, 1.5, 0),
		Material = MAT.Rock,
		Color = rgb(104, 100, 92),
		Parent = model,
	})
	local courses = 4
	local courseH = 0.78
	for c = 1, courses do
		local depth = 2.4 - (c - 1) * 0.18 -- battered: narrower towards the top
		local x = -4.0
		local y = (c - 0.5) * courseH
		local offset = (c % 2 == 0) and rng:NextNumber(0.3, 0.6) or 0
		x += offset
		local first = true
		while x < 3.95 do
			local w = rng:NextNumber(0.9, 1.6)
			if first and offset > 0 then
				-- fill the stagger gap at the start of even courses
				Build.part({
					Name = "Stone",
					Size = Vector3.new(offset + 0.05, courseH * 0.9, depth),
					CFrame = CFrame.new(-4.0 + offset / 2, y, 0) * tilt(rng, 2),
					Material = MAT.Rock,
					Color = Build.vary(STONE, rng, 0.02, 0.06, 0.12),
					Parent = model,
				})
			end
			first = false
			w = math.min(w, 4.0 - x)
			if w < 0.35 then
				break
			end
			Build.part({
				Name = "Stone",
				Size = Vector3.new(w - 0.06, courseH * rng:NextNumber(0.82, 0.98), depth * rng:NextNumber(0.94, 1.0)),
				CFrame = CFrame.new(x + w / 2, y + rng:NextNumber(-0.04, 0.04), rng:NextNumber(-0.05, 0.05)) * tilt(rng, 3),
				Material = (rng:NextNumber() < 0.3) and MAT.Granite or MAT.Rock,
				Color = Build.vary(STONE, rng, 0.02, 0.07, 0.13),
				Parent = model,
			})
			x += w
		end
	end
	-- Coping of stones set on edge along the top.
	local n = 11
	for i = 1, n do
		local x = -4 + (i - 0.5) * (8 / n)
		local h = rng:NextNumber(0.75, 0.9)
		Build.part({
			Name = "Coping",
			Size = Vector3.new(0.6, h, 1.6),
			CFrame = CFrame.new(x, courses * courseH + h / 2 - 0.05, 0) * CFrame.Angles(0, 0, rad(rng:NextNumber(-10, 10))) * tilt(rng, 2),
			Material = MAT.Rock,
			Color = Build.vary(rgb(140, 134, 122), rng, 0.02, 0.06, 0.12),
			decor = i % 2 == 0,
			Parent = model,
		})
	end
	-- Moss on top and grass at the foot.
	for _ = 1, 3 do
		Build.part({
			Name = "Moss",
			Size = Vector3.new(rng:NextNumber(0.8, 1.4), 0.1, rng:NextNumber(0.5, 0.9)),
			CFrame = CFrame.new(rng:NextNumber(-3.2, 3.2), courses * courseH + 0.8, rng:NextNumber(-0.3, 0.3)) * CFrame.Angles(0, rad(rng:NextNumber(0, 180)), 0),
			Material = MAT.LeafyGrass,
			Color = Build.vary(rgb(84, 112, 52), rng),
			decor = true,
			Parent = model,
		})
	end
	for _, p in { Vector3.new(-2.5, 0, -1.3), Vector3.new(1.8, 0, 1.3), Vector3.new(3.4, 0, -1.25) } do
		tuft(model, p, rng)
	end
end

---------------------------------------------------------------------------
-- Gravel Yard (16 x 0.3 x 16)
---------------------------------------------------------------------------
items.land_gravel_yard = function(model: Model, size: Vector3, rng: Random)
	Build.part({
		Name = "Floor",
		Size = Vector3.new(15.2, 0.22, 15.2),
		CFrame = CFrame.new(0, 0.11, 0),
		Material = MAT.Pebble,
		Color = Build.vary(rgb(168, 158, 140), rng, 0.01, 0.03, 0.04),
		Parent = model,
	})
	for i = 0, 3 do
		Build.part({
			Name = "Sleeper",
			Size = Vector3.new(i % 2 == 0 and 16 or 15.2, 0.3, 0.4),
			CFrame = CFrame.Angles(0, i * math.pi / 2, 0) * CFrame.new(0, 0.15, -7.8),
			Material = MAT.Wood,
			Color = Build.vary(rgb(104, 80, 58), rng),
			Parent = model,
		})
	end
	-- Worn darker patches and scattered larger stones.
	for _ = 1, 3 do
		Build.cylinder({
			Name = "Worn",
			Height = 0.04,
			Diameter = rng:NextNumber(2.5, 4.0),
			CFrame = CFrame.new(rng:NextNumber(-4.5, 4.5), 0.215, rng:NextNumber(-4.5, 4.5)),
			Material = MAT.Pebble,
			Color = rgb(140, 130, 114),
			decor = true,
			Parent = model,
		})
	end
	for _ = 1, 10 do
		local d = rng:NextNumber(0.25, 0.5)
		Build.part({
			Name = "Stone",
			Size = Vector3.new(d, 0.1, d * 0.8),
			CFrame = CFrame.new(rng:NextNumber(-7, 7), 0.25, rng:NextNumber(-7, 7)) * CFrame.Angles(0, rad(rng:NextNumber(0, 180)), 0),
			Material = MAT.Pebble,
			Color = Build.vary(STONE, rng, 0.02, 0.06, 0.14),
			decor = true,
			Parent = model,
		})
	end
	for _, p in { Vector3.new(-7.3, 0.1, -7.3), Vector3.new(7.3, 0.1, 6.9), Vector3.new(-7.1, 0.1, 5.5) } do
		tuft(model, p, rng, 0.6)
	end
end

---------------------------------------------------------------------------
-- Grass Mound (12 x 3 x 12): stacked rings of wedges around octagonal cores.
---------------------------------------------------------------------------
items.land_grass_mound = function(model: Model, size: Vector3, rng: Random)
	local tiers = {
		-- { inner radius, outer radius, base y, height, colour }
		{ 3.2, 5.7, 0, 1.3, rgb(98, 136, 58) },
		{ 1.8, 3.6, 1.3, 1.0, rgb(108, 144, 62) },
		{ 0.7, 2.0, 2.3, 0.6, rgb(118, 152, 66) },
	}
	local spin = 0
	for _, t in tiers do
		local inner, outer, y0, h, col = t[1], t[2], t[3], t[4], t[5]
		-- Octagonal flat core.
		for k = 0, 1 do
			Build.part({
				Name = "MoundCore",
				Size = Vector3.new(inner * 2, h, inner * 2),
				CFrame = CFrame.new(0, y0 + h / 2, 0) * CFrame.Angles(0, spin + k * math.pi / 4, 0),
				Material = MAT.Grass,
				Color = Build.vary(col, rng, 0.01, 0.03, 0.04),
				Parent = model,
			})
		end
		-- Sloped skirt of wedges.
		local n = 10
		local depth = outer - inner
		local width = 2 * outer * math.tan(math.pi / n) * 1.02
		for i = 1, n do
			local a = spin + (i / n) * TAU
			local dir = Vector3.new(math.cos(a), 0, math.sin(a))
			local pos = dir * (inner + depth / 2) + Vector3.new(0, y0 + h / 2, 0)
			Build.wedge({
				Name = "MoundSlope",
				Size = Vector3.new(width, h, depth),
				CFrame = CFrame.lookAt(pos, pos + dir),
				Material = MAT.Grass,
				Color = Build.vary(col, rng, 0.01, 0.04, 0.05),
				Parent = model,
			})
		end
		spin += math.pi / n
	end
	-- Leafy clumps, wildflowers and a mossy rock.
	for _ = 1, 4 do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(3.6, 4.6)
		local d = rng:NextNumber(0.9, 1.3)
		leafBall(model, Vector3.new(math.cos(a) * r, 0.75 + d * 0.2, math.sin(a) * r), d, LEAF_DEEP, rng)
	end
	for _ = 1, 9 do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(1.5, 4.8)
		local y = (r > 3.4) and (1.3 * (5.7 - r) / 2.5) or (1.3 + 1.0 * math.clamp((3.6 - r) / 1.8, 0, 1))
		flower(model, Vector3.new(math.cos(a) * r, y, math.sin(a) * r), rng:NextNumber(0.4, 0.7), rng, nil, 0.26)
	end
	Build.part({
		Name = "Rock",
		Size = Vector3.new(1.4, 0.9, 1.1),
		CFrame = CFrame.new(-3.9, 0.55, 2.6) * tilt(rng, 12),
		Material = MAT.Rock,
		Color = Build.vary(STONE, rng),
		Parent = model,
	})
	Build.part({
		Name = "Moss",
		Size = Vector3.new(1.0, 0.1, 0.8),
		CFrame = CFrame.new(-3.9, 1.02, 2.6),
		Material = MAT.LeafyGrass,
		Color = Build.vary(rgb(84, 112, 52), rng),
		decor = true,
		Parent = model,
	})
	for _, p in { Vector3.new(5.0, 0, -2.4), Vector3.new(-2.2, 0, -5.1), Vector3.new(1.6, 0, 5.2) } do
		tuft(model, p, rng)
	end
end

---------------------------------------------------------------------------
-- Raised Flower Bed (8 x 2.5 x 4)
---------------------------------------------------------------------------
items.land_flower_bed = function(model: Model, size: Vector3, rng: Random)
	for c = 0, 1 do
		local y = 0.3 + c * 0.6
		for _, s in { -1, 1 } do
			Build.part({
				Name = "Sleeper",
				Size = Vector3.new(8.0, 0.58, 0.5),
				CFrame = CFrame.new(0, y, s * 1.75) * CFrame.Angles(0, 0, rad(rng:NextNumber(-0.5, 0.5))),
				Material = MAT.Wood,
				Color = Build.vary(c == 1 and rgb(132, 100, 70) or rgb(104, 78, 54), rng),
				Parent = model,
			})
			Build.part({
				Name = "Sleeper",
				Size = Vector3.new(0.5, 0.58, 3.0),
				CFrame = CFrame.new(s * 3.75, y, 0),
				Material = MAT.Wood,
				Color = Build.vary(c == 1 and rgb(132, 100, 70) or rgb(104, 78, 54), rng),
				Parent = model,
			})
		end
	end
	for _, x in { -3.75, 3.75 } do
		for _, z in { -1.75, 1.75 } do
			Build.part({
				Name = "CornerPost",
				Size = Vector3.new(0.56, 1.36, 0.56),
				CFrame = CFrame.new(x, 0.68, z),
				Material = MAT.Wood,
				Color = Build.vary(DARK_TIMBER, rng),
				Parent = model,
			})
			Build.part({
				Name = "PostCap",
				Size = Vector3.new(0.64, 0.08, 0.64),
				CFrame = CFrame.new(x, 1.4, z),
				Material = MAT.Wood,
				Color = rgb(160, 130, 96),
				decor = true,
				Parent = model,
			})
		end
	end
	Build.part({
		Name = "Soil",
		Size = Vector3.new(7.0, 0.2, 3.0),
		CFrame = CFrame.new(0, 1.1, 0),
		Material = MAT.Ground,
		Color = rgb(78, 58, 42),
		Parent = model,
	})
	-- Foliage mounds.
	for i = 1, 8 do
		local d = rng:NextNumber(0.9, 1.3)
		leafBall(model, Vector3.new(-3.0 + (i - 0.5) * 0.75 + rng:NextNumber(-0.2, 0.2), 1.2 + d * 0.15, rng:NextNumber(-0.8, 0.8)), d, (i % 2 == 0) and LEAF_DEEP or rgb(90, 130, 58), rng)
	end
	-- Flowers: a mix of heights, taller towards the back.
	for i = 1, 16 do
		local x = -3.1 + (i - 0.5) * (6.2 / 16) + rng:NextNumber(-0.15, 0.15)
		local z = rng:NextNumber(-1.1, 1.1)
		local h = 0.55 + (z + 1.1) / 2.2 * 0.6 + rng:NextNumber(0, 0.25)
		flower(model, Vector3.new(x, 1.2, z), h, rng)
	end
	-- Lavender spikes along the back.
	for i = 1, 4 do
		Build.cylinder({
			Name = "Lavender",
			Height = 0.5,
			Diameter = 0.14,
			CFrame = CFrame.new(-2.6 + (i - 1) * 1.7, 2.15, 1.15) * CFrame.Angles(0, 0, rad(rng:NextNumber(-8, 8))),
			Material = MAT.Fabric,
			Color = Build.vary(rgb(132, 104, 190), rng),
			decor = true,
			Parent = model,
		})
	end
	tuft(model, Vector3.new(-4.0, 0, -2.05), rng)
	tuft(model, Vector3.new(3.95, 0, 2.05), rng)
end

---------------------------------------------------------------------------
-- Planter Box (4 x 3 x 4)
---------------------------------------------------------------------------
items.land_planter = function(model: Model, size: Vector3, rng: Random)
	for i = 0, 3 do
		local cf = CFrame.Angles(0, i * math.pi / 2, 0)
		for b = 0, 1 do
			Build.part({
				Name = "Board",
				Size = Vector3.new(3.4, 0.78, 0.22),
				CFrame = cf * CFrame.new(0, 0.25 + b * 0.8 + 0.39, -1.7),
				Material = MAT.WoodPlanks,
				Color = Build.vary((b == 1) and rgb(150, 116, 82) or rgb(128, 96, 66), rng),
				Parent = model,
			})
		end
		-- Base skirting.
		Build.part({
			Name = "Skirt",
			Size = Vector3.new(3.5, 0.25, 0.3),
			CFrame = cf * CFrame.new(0, 0.125, -1.72),
			Material = MAT.Wood,
			Color = DARK_TIMBER,
			Parent = model,
		})
	end
	for _, x in { -1.75, 1.75 } do
		for _, z in { -1.75, 1.75 } do
			Build.part({
				Name = "CornerPost",
				Size = Vector3.new(0.42, 1.95, 0.42),
				CFrame = CFrame.new(x, 0.975, z),
				Material = MAT.Wood,
				Color = Build.vary(DARK_TIMBER, rng),
				Parent = model,
			})
			Build.part({
				Name = "PostCap",
				Size = Vector3.new(0.52, 0.1, 0.52),
				CFrame = CFrame.new(x, 2.0, z),
				Material = MAT.Wood,
				Color = CREAM,
				decor = true,
				Parent = model,
			})
		end
	end
	Build.part({
		Name = "Soil",
		Size = Vector3.new(3.3, 0.2, 3.3),
		CFrame = CFrame.new(0, 1.7, 0),
		Material = MAT.Ground,
		Color = rgb(78, 58, 42),
		decor = true,
		Parent = model,
	})
	-- Rounded shrub of clustered leaf balls.
	leafBall(model, Vector3.new(0, 2.1, 0), 1.8, rgb(72, 110, 52), rng, true)
	for i = 1, 5 do
		local a = (i / 5) * TAU + rng:NextNumber(-0.2, 0.2)
		local d = rng:NextNumber(1.1, 1.4)
		leafBall(model, Vector3.new(math.cos(a) * 0.7, 1.9 + rng:NextNumber(0, 0.3), math.sin(a) * 0.7), d, (i % 2 == 0) and LEAF_DEEP or LEAF_LIGHT, rng)
	end
	for _ = 1, 4 do
		local a = rng:NextNumber(0, TAU)
		Build.ball({
			Name = "Blossom",
			Diameter = 0.26,
			CFrame = CFrame.new(math.cos(a) * 1.05, rng:NextNumber(2.0, 2.6), math.sin(a) * 1.05),
			Material = MAT.SmoothPlastic,
			Color = Build.vary(rgb(240, 232, 214), rng),
			decor = true,
			Parent = model,
		})
	end
end

---------------------------------------------------------------------------
-- Trees
---------------------------------------------------------------------------
items.land_tree_oak = function(model: Model, size: Vector3, rng: Random)
	local bark = rgb(92, 72, 54)
	rootFlares(model, 0.7, 5, Vector3.new(0.7, 1.4, 1.2), bark, rng)
	local top = trunk(model, Vector3.new(0, 0, 0), { { 4.5, 1.7 }, { 4.0, 1.35 }, { 3.0, 1.0 } }, bark, rng, 0.05)
	-- Main limbs spreading into the crown.
	local limbs = {}
	for i = 1, 4 do
		local a = (i / 4) * TAU + rng:NextNumber(-0.3, 0.3)
		local from = Vector3.new(0, rng:NextNumber(7.5, 9.5), 0) + Vector3.new(top.X, 0, top.Z) * 0.6
		local to = Vector3.new(math.cos(a) * 3.4, rng:NextNumber(12, 13.5), math.sin(a) * 3.4)
		branch(model, from, to, 0.6, bark, rng)
		table.insert(limbs, to)
	end
	-- Canopy: dark underside, mid ring, light top.
	leafBall(model, Vector3.new(top.X, 15, top.Z), 8, LEAF_DEEP, rng, true)
	for i = 1, 6 do
		local a = (i / 6) * TAU + rng:NextNumber(-0.25, 0.25)
		local d = rng:NextNumber(5.4, 6.2)
		local r = rng:NextNumber(3.2, 3.7)
		leafBall(model, Vector3.new(math.cos(a) * r, rng:NextNumber(13.4, 15.2), math.sin(a) * r), d, rgb(76, 116, 50), rng)
	end
	for i = 1, 3 do
		local a = (i / 3) * TAU + rng:NextNumber(-0.4, 0.4)
		leafBall(model, Vector3.new(math.cos(a) * 1.8, rng:NextNumber(17.6, 18.6), math.sin(a) * 1.8), rng:NextNumber(4.4, 5.0), LEAF_LIGHT, rng)
	end
	for i = 1, 4 do
		local p = limbs[i]
		leafBall(model, Vector3.new(p.X * 1.45, p.Y - 1.2, p.Z * 1.45), rng:NextNumber(2.4, 3.0), rgb(68, 108, 48), rng)
	end
end

items.land_tree_birch = function(model: Model, size: Vector3, rng: Random)
	local bark = rgb(222, 218, 206)
	rootFlares(model, 0.4, 3, Vector3.new(0.4, 0.9, 0.7), rgb(120, 110, 96), rng)
	local base = Vector3.new(0, 0, 0)
	local top = trunk(model, base, { { 6.5, 0.95 }, { 6.0, 0.78 }, { 5.5, 0.58 } }, bark, rng, 0.04)
	-- Dark bark marks (lenticels) and a darker fissured base.
	Build.cylinder({
		Name = "BarkBase",
		Height = 1.6,
		Diameter = 1.02,
		CFrame = CFrame.new(0, 0.8, 0),
		Material = MAT.Wood,
		Color = rgb(70, 64, 58),
		decor = true,
		Parent = model,
	})
	for _ = 1, 4 do
		local y = rng:NextNumber(2.0, 13.0)
		local a = rng:NextNumber(0, TAU)
		local t = y / 18
		local p = Vector3.new(top.X * t, y, top.Z * t)
		Build.part({
			Name = "BarkMark",
			Size = Vector3.new(0.45, 0.07, 0.06),
			CFrame = CFrame.new(p) * CFrame.Angles(0, a, 0) * CFrame.new(0, 0, -0.42 + (y / 13) * 0.1),
			Material = MAT.Wood,
			Color = rgb(52, 48, 44),
			decor = true,
			Parent = model,
		})
	end
	for i = 1, 3 do
		local a = (i / 3) * TAU + rng:NextNumber(-0.4, 0.4)
		local from = Vector3.new(top.X * 0.6, rng:NextNumber(10, 13), top.Z * 0.6)
		branch(model, from, Vector3.new(math.cos(a) * 2.4, from.Y + 3, math.sin(a) * 2.4), 0.28, bark, rng)
	end
	-- Light, airy canopy in an upright oval with drooping lower clumps.
	local tiers = { { 13.5, 2.6, 4, 3.8 }, { 16.5, 2.4, 4, 4.0 }, { 19.5, 1.9, 3, 3.6 }, { 22.3, 1.0, 2, 3.0 } }
	for ti, t in tiers do
		local y, r, n, d = t[1], t[2], t[3], t[4]
		for i = 1, n do
			local a = (i / n) * TAU + ti * 0.7 + rng:NextNumber(-0.2, 0.2)
			leafBall(model, Vector3.new(top.X * 0.5 + math.cos(a) * r, y + rng:NextNumber(-0.5, 0.5), top.Z * 0.5 + math.sin(a) * r), d * rng:NextNumber(0.9, 1.1), (ti >= 3) and rgb(150, 176, 82) or rgb(128, 160, 70), rng)
		end
	end
	leafBall(model, Vector3.new(top.X, 24.3, top.Z), 2.6, rgb(156, 182, 88), rng)
end

items.land_tree_pine = function(model: Model, size: Vector3, rng: Random)
	local barkLow = rgb(88, 72, 62)
	local barkHigh = rgb(176, 104, 62) -- Scots pine's orange upper bark
	rootFlares(model, 0.55, 4, Vector3.new(0.5, 1.1, 0.9), barkLow, rng)
	local p1 = trunk(model, Vector3.new(0, 0, 0), { { 10, 1.25 } }, barkLow, rng, 0.02)
	local p2 = trunk(model, p1, { { 8.5, 0.95 }, { 7.0, 0.62 } }, barkHigh, rng, 0.03)
	local needles = rgb(52, 86, 58)
	-- Clumped crown on the upper trunk, flat-ish layers with short branches.
	local layers = { { 16.5, 2.9, 4, 3.6 }, { 20.0, 2.6, 4, 3.4 }, { 23.2, 2.0, 3, 3.2 }, { 26.0, 1.2, 2, 2.8 } }
	for li, l in layers do
		local y, r, n, d = l[1], l[2], l[3], l[4]
		local t = (y - 10) / 15.5
		local cx = p1.X + (p2.X - p1.X) * t
		local cz = p1.Z + (p2.Z - p1.Z) * t
		for i = 1, n do
			local a = (i / n) * TAU + li * 0.9 + rng:NextNumber(-0.25, 0.25)
			local tip = Vector3.new(cx + math.cos(a) * r, y + rng:NextNumber(-0.4, 0.4), cz + math.sin(a) * r)
			if li <= 2 then
				branch(model, Vector3.new(cx, y - 0.8, cz), tip, 0.3, barkHigh, rng)
			end
			leafBall(model, tip, d * rng:NextNumber(0.9, 1.08), Build.vary(needles, rng, 0.01, 0.05, 0.06), rng)
		end
	end
	leafBall(model, Vector3.new(p2.X, 28.2, p2.Z), 3.0, rgb(58, 94, 62), rng)
	-- Fallen cones at the foot.
	for _ = 1, 3 do
		Build.part({
			Name = "Cone",
			Size = Vector3.new(0.22, 0.3, 0.22),
			CFrame = CFrame.new(rng:NextNumber(-2.5, 2.5), 0.12, rng:NextNumber(-2.5, 2.5)) * CFrame.Angles(rad(80), rad(rng:NextNumber(0, 180)), 0),
			Material = MAT.Wood,
			Color = rgb(120, 86, 56),
			decor = true,
			Parent = model,
		})
	end
end

---------------------------------------------------------------------------
-- Small Pond (16 x 1.5 x 12): elliptical stone ring, water, reeds, lilies.
---------------------------------------------------------------------------
items.land_pond = function(model: Model, size: Vector3, rng: Random)
	local A, B = 7.0, 5.0
	-- Dark pond bed and water tiled without overlap so the surface reads clean.
	local tiles = {
		{ 0, 6.0, 8.6 },
		{ 4.0, 2.0, 6.8 },
		{ -4.0, 2.0, 6.8 },
		{ 5.7, 1.4, 4.4 },
		{ -5.7, 1.4, 4.4 },
	}
	for _, t in tiles do
		Build.part({
			Name = "PondBed",
			Size = Vector3.new(t[2] + 0.02, 0.6, t[3]),
			CFrame = CFrame.new(t[1], 0.3, 0),
			Material = MAT.Mud,
			Color = rgb(44, 54, 46),
			Parent = model,
		})
		Build.part({
			Name = "Water",
			Size = Vector3.new(t[2], 0.06, t[3]),
			CFrame = CFrame.new(t[1], 0.85, 0),
			Material = MAT.Glass,
			Color = WATER,
			Transparency = 0.35,
			Reflectance = 0.15,
			decor = true,
			Parent = model,
		})
	end
	-- Stone edge ring around the ellipse, stones following the tangent.
	local n = 20
	for i = 1, n do
		local t = (i / n) * TAU
		local pos = Vector3.new(math.cos(t) * A, 0, math.sin(t) * B)
		local tangent = Vector3.new(-math.sin(t) * A, 0, math.cos(t) * B).Unit
		local h = rng:NextNumber(0.8, 1.25)
		local w = rng:NextNumber(2.0, 2.4)
		Build.part({
			Name = "EdgeStone",
			Size = Vector3.new(w, h, 1.4),
			CFrame = CFrame.lookAt(pos + Vector3.new(0, h / 2 - 0.05, 0), pos + Vector3.new(0, h / 2 - 0.05, 0) + tangent:Cross(Vector3.yAxis)) * tilt(rng, 4),
			Material = (i % 3 == 0) and MAT.Granite or MAT.Rock,
			Color = Build.vary(STONE, rng, 0.02, 0.06, 0.12),
			Parent = model,
		})
		if i % 5 == 0 then
			Build.part({
				Name = "Moss",
				Size = Vector3.new(w * 0.6, 0.08, 0.8),
				CFrame = CFrame.lookAt(pos + Vector3.new(0, h - 0.03, 0), pos + Vector3.new(0, h - 0.03, 0) + tangent:Cross(Vector3.yAxis)),
				Material = MAT.LeafyGrass,
				Color = Build.vary(rgb(84, 112, 52), rng),
				decor = true,
				Parent = model,
			})
		end
	end
	-- Reed clumps (kept low to stay within the pond's height).
	for _, c in { Vector3.new(-5.2, 0, 2.3), Vector3.new(5.6, 0, -1.4), Vector3.new(1.5, 0, 4.0) } do
		for k = 1, 5 do
			local base = c + Vector3.new(rng:NextNumber(-0.4, 0.4), 0.5, rng:NextNumber(-0.3, 0.3))
			local top = base + Vector3.new(rng:NextNumber(-0.25, 0.25), rng:NextNumber(0.8, 1.1), rng:NextNumber(-0.25, 0.25))
			Build.cylinderBetween(base, top, 0.07, {
				Name = "Reed",
				Material = MAT.Grass,
				Color = Build.vary(rgb(110, 138, 62), rng, 0.02, 0.08, 0.1),
				decor = true,
				Parent = model,
			})
			if k == 1 then
				Build.cylinder({
					Name = "Cattail",
					Height = 0.35,
					Diameter = 0.16,
					CFrame = CFrame.new(top),
					Material = MAT.Fabric,
					Color = rgb(102, 66, 40),
					decor = true,
					Parent = model,
				})
			end
		end
	end
	-- Lily pads with blossoms.
	for i = 1, 7 do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(0.25, 0.7)
		local p = Vector3.new(math.cos(a) * A * r, 0.89, math.sin(a) * B * r)
		Build.cylinder({
			Name = "LilyPad",
			Height = 0.03,
			Diameter = rng:NextNumber(0.7, 1.1),
			CFrame = CFrame.new(p),
			Material = MAT.LeafyGrass,
			Color = Build.vary(rgb(82, 124, 58), rng),
			decor = true,
			Parent = model,
		})
		if i % 2 == 1 then
			Build.ball({
				Name = "LilyFlower",
				Diameter = 0.28,
				CFrame = CFrame.new(p + Vector3.new(0.12, 0.08, 0.05)),
				Material = MAT.SmoothPlastic,
				Color = Build.vary(i % 3 == 0 and rgb(240, 232, 214) or rgb(236, 168, 196), rng),
				decor = true,
				Parent = model,
			})
		end
	end
	for _, p in { Vector3.new(-7.4, 0, -1.8), Vector3.new(7.3, 0, 2.2), Vector3.new(-2.6, 0, 5.4), Vector3.new(3.4, 0, -5.2) } do
		tuft(model, p, rng, 0.9)
	end
end

---------------------------------------------------------------------------
-- Garden Shed (10 x 11 x 8)
---------------------------------------------------------------------------
items.land_shed = function(model: Model, size: Vector3, rng: Random)
	local wallColor = rgb(118, 132, 104) -- sage-green stained boards
	local trim = CREAM
	local halfW, halfD = 4.2, 3.15
	local floorTop = 0.8
	local wallTop = 7.0
	local wallH = wallTop - floorTop

	-- Stone footings and the plank floor.
	for _, x in { -3.8, 3.8 } do
		for _, z in { -2.8, 2.8 } do
			Build.part({
				Name = "Footing",
				Size = Vector3.new(0.9, 0.42, 0.9),
				CFrame = CFrame.new(x, 0.21, z) * CFrame.Angles(0, rad(rng:NextNumber(-8, 8)), 0),
				Material = MAT.Granite,
				Color = Build.vary(STONE, rng),
				Parent = model,
			})
		end
	end
	Build.part({
		Name = "Floor",
		Size = Vector3.new(2 * halfW, 0.4, 2 * halfD),
		CFrame = CFrame.new(0, 0.6, 0),
		Material = MAT.WoodPlanks,
		Color = rgb(120, 92, 66),
		Parent = model,
	})

	local function wall(name: string, size3: Vector3, cf: CFrame)
		return Build.part({
			Name = name,
			Size = size3,
			CFrame = cf,
			Material = MAT.WoodPlanks,
			Color = Build.vary(wallColor, rng, 0.01, 0.03, 0.04),
			Parent = model,
		})
	end
	-- Front wall with a door opening.
	local doorW, doorH = 2.6, 5.0
	local sideW = halfW - doorW / 2
	for _, s in { -1, 1 } do
		wall("Wall", Vector3.new(sideW, wallH, 0.3), CFrame.new(s * (doorW / 2 + sideW / 2), floorTop + wallH / 2, -halfD + 0.15))
	end
	wall("Wall", Vector3.new(doorW, wallH - doorH, 0.3), CFrame.new(0, floorTop + doorH + (wallH - doorH) / 2, -halfD + 0.15))
	-- Back wall and left wall.
	wall("Wall", Vector3.new(2 * halfW, wallH, 0.3), CFrame.new(0, floorTop + wallH / 2, halfD - 0.15))
	wall("Wall", Vector3.new(0.3, wallH, 2 * halfD - 0.6), CFrame.new(-halfW + 0.15, floorTop + wallH / 2, 0))
	-- Right wall with a window opening.
	local winW, winBottom, winTop = 2.2, 3.6, 5.4
	local inner = 2 * halfD - 0.6
	local sideD = (inner - winW) / 2
	local rx = halfW - 0.15
	wall("Wall", Vector3.new(0.3, winBottom - floorTop, inner), CFrame.new(rx, (floorTop + winBottom) / 2, 0))
	wall("Wall", Vector3.new(0.3, wallTop - winTop, inner), CFrame.new(rx, (winTop + wallTop) / 2, 0))
	for _, s in { -1, 1 } do
		wall("Wall", Vector3.new(0.3, winTop - winBottom, sideD), CFrame.new(rx, (winBottom + winTop) / 2, s * (winW / 2 + sideD / 2)))
	end

	-- Battens on the walls (board-and-batten look).
	local function batten(cf: CFrame, h: number)
		Build.part({
			Name = "Batten",
			Size = Vector3.new(0.16, h, 0.06),
			CFrame = cf,
			Material = MAT.Wood,
			Color = Build.vary(wallColor:Lerp(rgb(90, 100, 80), 0.4), rng, 0.01, 0.03, 0.04),
			decor = true,
			Parent = model,
		})
	end
	for x = -3.6, 3.6, 0.9 do
		batten(CFrame.new(x, floorTop + wallH / 2, halfD + 0.03), wallH)
		if math.abs(x) > doorW / 2 + 0.2 then
			batten(CFrame.new(x, floorTop + wallH / 2, -halfD - 0.03), wallH)
		end
	end
	for z = -2.4, 2.4, 0.95 do
		batten(CFrame.new(-halfW - 0.03, floorTop + wallH / 2, z) * CFrame.Angles(0, rad(90), 0), wallH)
		if math.abs(z) > winW / 2 + 0.2 then
			batten(CFrame.new(halfW + 0.03, floorTop + wallH / 2, z) * CFrame.Angles(0, rad(90), 0), wallH)
		end
	end
	-- Cream corner boards and a plate under the roof on the long sides.
	for _, x in { -halfW, halfW } do
		for _, z in { -halfD, halfD } do
			Build.part({
				Name = "CornerBoard",
				Size = Vector3.new(0.42, wallH + 0.1, 0.42),
				CFrame = CFrame.new(x, floorTop + wallH / 2, z),
				Material = MAT.Wood,
				Color = trim,
				Parent = model,
			})
		end
		Build.part({
			Name = "TopPlate",
			Size = Vector3.new(0.4, 0.5, 2 * halfD),
			CFrame = CFrame.new(x, wallTop + 0.25, 0),
			Material = MAT.Wood,
			Color = trim,
			Parent = model,
		})
	end

	-- Door: vertical planks with a Z-brace, iron hinges and a latch.
	local doorZ = -halfD - 0.02
	for i = 1, 3 do
		Build.part({
			Name = "DoorPlank",
			Size = Vector3.new(doorW / 3 - 0.04, doorH - 0.1, 0.16),
			CFrame = CFrame.new(-doorW / 2 + (i - 0.5) * doorW / 3, floorTop + doorH / 2, doorZ),
			Material = MAT.WoodPlanks,
			Color = Build.vary(rgb(142, 52, 40), rng, 0.01, 0.04, 0.05),
			Parent = model,
		})
	end
	for _, y in { floorTop + 0.8, floorTop + doorH - 0.8 } do
		Build.part({
			Name = "DoorRail",
			Size = Vector3.new(doorW - 0.2, 0.36, 0.1),
			CFrame = CFrame.new(0, y, doorZ - 0.12),
			Material = MAT.Wood,
			Color = rgb(124, 46, 36),
			decor = true,
			Parent = model,
		})
	end
	Build.beam(Vector3.new(-doorW / 2 + 0.3, floorTop + 0.9, doorZ - 0.12), Vector3.new(doorW / 2 - 0.3, floorTop + doorH - 0.9, doorZ - 0.12), {
		Name = "DoorBrace",
		Width = 0.34,
		Thickness = 0.1,
		Material = MAT.Wood,
		Color = rgb(124, 46, 36),
		decor = true,
		Parent = model,
	}, Vector3.new(0, 0, -1))
	for _, y in { floorTop + 0.8, floorTop + doorH - 0.8 } do
		Build.part({
			Name = "Hinge",
			Size = Vector3.new(0.9, 0.14, 0.06),
			CFrame = CFrame.new(-doorW / 2 + 0.45, y, doorZ - 0.19),
			Material = MAT.Metal,
			Color = rgb(46, 46, 50),
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "Latch",
		Size = Vector3.new(0.4, 0.12, 0.12),
		CFrame = CFrame.new(doorW / 2 - 0.35, floorTop + 2.8, doorZ - 0.2),
		Material = MAT.Metal,
		Color = rgb(46, 46, 50),
		decor = true,
		Parent = model,
	})
	-- Door frame trim.
	for _, s in { -1, 1 } do
		Build.part({
			Name = "DoorTrim",
			Size = Vector3.new(0.24, doorH + 0.2, 0.1),
			CFrame = CFrame.new(s * (doorW / 2 + 0.12), floorTop + doorH / 2 + 0.1, -halfD - 0.05),
			Material = MAT.Wood,
			Color = trim,
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "DoorTrim",
		Size = Vector3.new(doorW + 0.7, 0.26, 0.12),
		CFrame = CFrame.new(0, floorTop + doorH + 0.15, -halfD - 0.06),
		Material = MAT.Wood,
		Color = trim,
		decor = true,
		Parent = model,
	})

	-- Window: frame, glass, muntins, sill and a flower box.
	local wx = halfW + 0.02
	local wy = (winBottom + winTop) / 2
	Build.part({
		Name = "Glass",
		Size = Vector3.new(0.06, winTop - winBottom, winW),
		CFrame = CFrame.new(halfW - 0.15, wy, 0),
		Material = MAT.Glass,
		Color = rgb(168, 190, 196),
		Transparency = 0.45,
		Reflectance = 0.2,
		Parent = model,
	})
	for _, s in { -1, 1 } do
		Build.part({
			Name = "WindowFrame",
			Size = Vector3.new(0.14, winTop - winBottom + 0.3, 0.18),
			CFrame = CFrame.new(wx, wy, s * (winW / 2 + 0.09)),
			Material = MAT.Wood,
			Color = trim,
			decor = true,
			Parent = model,
		})
		Build.part({
			Name = "WindowFrame",
			Size = Vector3.new(0.14, 0.18, winW + 0.36),
			CFrame = CFrame.new(wx, s > 0 and winTop + 0.09 or winBottom - 0.09, 0),
			Material = MAT.Wood,
			Color = trim,
			decor = true,
			Parent = model,
		})
	end
	Build.part({
		Name = "Muntin",
		Size = Vector3.new(0.08, winTop - winBottom, 0.08),
		CFrame = CFrame.new(halfW - 0.1, wy, 0),
		Material = MAT.Wood,
		Color = trim,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "Muntin",
		Size = Vector3.new(0.08, 0.08, winW),
		CFrame = CFrame.new(halfW - 0.1, wy, 0),
		Material = MAT.Wood,
		Color = trim,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "Sill",
		Size = Vector3.new(0.4, 0.12, winW + 0.5),
		CFrame = CFrame.new(halfW + 0.15, winBottom - 0.22, 0),
		Material = MAT.Wood,
		Color = trim,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "FlowerBox",
		Size = Vector3.new(0.55, 0.5, winW + 0.2),
		CFrame = CFrame.new(halfW + 0.36, winBottom - 0.55, 0),
		Material = MAT.WoodPlanks,
		Color = rgb(142, 52, 40),
		decor = true,
		Parent = model,
	})
	for i = 1, 6 do
		local z = -winW / 2 + (i - 0.5) * (winW / 6)
		if i % 2 == 0 then
			leafBall(model, Vector3.new(halfW + 0.4, winBottom - 0.2, z), 0.5, LEAF_DEEP, rng)
		end
		Build.ball({
			Name = "Blossom",
			Diameter = 0.28,
			CFrame = CFrame.new(halfW + 0.4 + rng:NextNumber(-0.1, 0.1), winBottom - 0.05 + rng:NextNumber(0, 0.25), z),
			Material = MAT.SmoothPlastic,
			Color = Build.vary(FLOWER_COLOURS[(i % #FLOWER_COLOURS) + 1], rng),
			decor = true,
			Parent = model,
		})
	end

	-- Gable roof: ridge along Z, slopes falling to the long sides.
	local eaveX, eaveY = 5.0, 6.9
	local ridgeY = 10.4
	local run, rise = eaveX, ridgeY - eaveY
	local slopeLen = math.sqrt(run * run + rise * rise)
	local pitch = math.atan2(rise, run)
	local roofD = 8.0
	for _, s in { -1, 1 } do
		local theta = -s * pitch
		local mid = Vector3.new(s * eaveX / 2, (eaveY + ridgeY) / 2, 0)
		local normal = Vector3.new(s * math.sin(pitch), math.cos(pitch), 0)
		local cf = CFrame.new(mid + normal * 0.1) * CFrame.Angles(0, 0, theta)
		Build.part({
			Name = "RoofDeck",
			Size = Vector3.new(slopeLen + 0.1, 0.2, roofD),
			CFrame = cf,
			Material = MAT.WoodPlanks,
			Color = rgb(96, 74, 54),
			Parent = model,
		})
		local rows = 6
		local step = (slopeLen - 0.3) / rows
		for k = 0, rows - 1 do
			Build.part({
				Name = "Shingles",
				Size = Vector3.new(step + 0.18, 0.12, roofD - 0.05),
				CFrame = cf * CFrame.new(s * (slopeLen / 2 - 0.1 - step / 2 - k * step), 0.15 + (rows - k) * 0.01, 0),
				Material = MAT.RoofShingles,
				Color = Build.vary(SHINGLE, rng, 0.012, 0.05, 0.07),
				decor = true,
				Parent = model,
			})
		end
		-- Fascia along the eave and barge boards along both gable edges.
		Build.part({
			Name = "Fascia",
			Size = Vector3.new(0.12, 0.34, roofD),
			CFrame = CFrame.new(s * (eaveX - 0.02), eaveY - 0.02, 0),
			Material = MAT.Wood,
			Color = trim,
			decor = true,
			Parent = model,
		})
		for _, z in { -roofD / 2 + 0.06, roofD / 2 - 0.06 } do
			Build.part({
				Name = "BargeBoard",
				Size = Vector3.new(slopeLen, 0.34, 0.12),
				CFrame = CFrame.new(mid.X, mid.Y - 0.05, z) * CFrame.Angles(0, 0, theta),
				Material = MAT.Wood,
				Color = trim,
				decor = true,
				Parent = model,
			})
		end
	end
	Build.part({
		Name = "RidgeCap",
		Size = Vector3.new(0.6, 0.24, roofD + 0.05),
		CFrame = CFrame.new(0, ridgeY + 0.3, 0),
		Material = MAT.Slate,
		Color = rgb(84, 80, 78),
		decor = true,
		Parent = model,
	})
	-- Gable triangles front and back, with a small round vent at the front.
	local gableH = ridgeY - wallTop - 0.15
	for _, z in { -halfD + 0.15, halfD - 0.15 } do
		for _, s in { -1, 1 } do
			Build.wedge({
				Name = "Gable",
				Size = Vector3.new(0.3, gableH, halfW),
				CFrame = CFrame.new(s * halfW / 2, wallTop + gableH / 2, z) * CFrame.Angles(0, -s * rad(90), 0),
				Material = MAT.WoodPlanks,
				Color = Build.vary(wallColor, rng, 0.01, 0.03, 0.04),
				Parent = model,
			})
		end
	end
	Build.cylinder({
		Name = "Vent",
		Height = 0.12,
		Diameter = 0.9,
		CFrame = CFrame.new(0, wallTop + 1.2, -halfD - 0.02) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Wood,
		Color = trim,
		decor = true,
		Parent = model,
	})
	Build.cylinder({
		Name = "VentHole",
		Height = 0.14,
		Diameter = 0.6,
		CFrame = CFrame.new(0, wallTop + 1.2, -halfD - 0.03) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Wood,
		Color = rgb(52, 40, 32),
		decor = true,
		Parent = model,
	})

	-- A lantern beside the door.
	Build.part({
		Name = "LanternBracket",
		Size = Vector3.new(0.1, 0.1, 0.6),
		CFrame = CFrame.new(doorW / 2 + 0.75, floorTop + doorH - 0.2, -halfD - 0.3),
		Material = MAT.Metal,
		Color = rgb(46, 46, 50),
		decor = true,
		Parent = model,
	})
	local lamp = Build.part({
		Name = "Lantern",
		Size = Vector3.new(0.4, 0.55, 0.4),
		CFrame = CFrame.new(doorW / 2 + 0.75, floorTop + doorH - 0.55, -halfD - 0.55),
		Material = MAT.Glass,
		Color = rgb(255, 214, 150),
		Transparency = 0.2,
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "LanternCap",
		Size = Vector3.new(0.5, 0.1, 0.5),
		CFrame = CFrame.new(doorW / 2 + 0.75, floorTop + doorH - 0.24, -halfD - 0.55),
		Material = MAT.Metal,
		Color = rgb(46, 46, 50),
		decor = true,
		Parent = model,
	})
	Build.light(lamp, "Point", {
		Color = rgb(255, 196, 128),
		Brightness = 0.9,
		Range = 10,
		Shadows = false,
	})

	-- A rake leaning by the door and flagstones at the threshold.
	Build.cylinderBetween(Vector3.new(-2.0, 0.05, -halfD - 0.6), Vector3.new(-2.3, 4.6, -halfD - 0.1), 0.12, {
		Name = "RakeHandle",
		Material = MAT.Wood,
		Color = rgb(166, 128, 88),
		decor = true,
		Parent = model,
	})
	Build.part({
		Name = "RakeHead",
		Size = Vector3.new(1.1, 0.12, 0.12),
		CFrame = CFrame.new(-2.0, 0.12, -halfD - 0.62),
		Material = MAT.Metal,
		Color = rgb(70, 70, 74),
		decor = true,
		Parent = model,
	})
	for i, p in { Vector3.new(-0.2, 0.08, -3.55), Vector3.new(0.4, 0.08, -3.75) } do
		Build.part({
			Name = "Flagstone",
			Size = Vector3.new(1.3, 0.16, 0.9 - i * 0.1),
			CFrame = CFrame.new(p) * CFrame.Angles(0, rad(rng:NextNumber(-15, 15)), 0),
			Material = MAT.Slate,
			Color = Build.vary(SLATE, rng),
			Parent = model,
		})
	end
	for _, p in { Vector3.new(-4.4, 0, -3.3), Vector3.new(4.5, 0, 3.4), Vector3.new(-4.5, 0, 2.0), Vector3.new(3.0, 0, -3.6) } do
		tuft(model, p, rng, 1.1)
	end
end

return { items = items }
