-- Fence builders: nine tiers of straight fence runs, built from parts. They stand in until
-- the Blender fences are imported (Models/FenceMesh.luau).
--
-- fences[itemId](model, length, height, rng) builds ONE straight run along local X
-- from -length/2 to +length/2, centred on Z = 0, base at Y = 0, no thicker than
-- 1.2 studs. Every run has a post centred exactly on BOTH end points, so joined
-- sections share overlapping posts and corners look clean at any angle.
-- Infill (pickets, bars, stones) is counted from the length, never stretched.
--
-- Posts and rails collide (animals are contained) and stay CanQuery so players
-- can click a fence to see its enclosure; small ornaments are decor.
--
-- Colours that appear on the shared end posts are picked once per section, so
-- the two sections meeting at a joint draw identical overlapping posts.

local Build = require(script.Parent.Parent.Parent.Util.Build)
local FenceMesh = require(script.Parent.Parent.FenceMesh)

local MAT = Enum.Material
local rgb = Color3.fromRGB
local rad = math.rad

local function tilt(rng: Random, deg: number): CFrame
	return CFrame.Angles(
		rad(rng:NextNumber(-deg, deg)),
		rad(rng:NextNumber(-deg, deg)),
		rad(rng:NextNumber(-deg, deg))
	)
end

-- A small tuft of grass blades (decor) at ground level.
local function tuft(model: Model, pos: Vector3, rng: Random, scale: number?)
	local s = scale or 1
	for i = 1, 3 do
		local h = rng:NextNumber(0.35, 0.7) * s
		Build.wedge({
			Name = "Grass",
			Size = Vector3.new(0.06, h, 0.28 * s),
			CFrame = CFrame.new(pos + Vector3.new(rng:NextNumber(-0.15, 0.15), h / 2, rng:NextNumber(-0.1, 0.1)))
				* CFrame.Angles(rad(rng:NextNumber(-12, 12)), rad(i * 120 + rng:NextNumber(-20, 20)), 0),
			Material = MAT.Grass,
			Color = Build.vary(rgb(104, 140, 60), rng, 0.02, 0.1, 0.12),
			decor = true,
			Parent = model,
		})
	end
end

-- Evenly spaced infill positions between two post faces.
local function spread(inner: number, spacing: number): { number }
	local out = {}
	if inner <= spacing * 0.6 then
		return out
	end
	local n = math.max(1, math.floor(inner / spacing))
	local step = inner / n
	for i = 1, n do
		table.insert(out, -inner / 2 + step * (i - 0.5))
	end
	return out
end

local fences = {}

---------------------------------------------------------------------------
-- Tier 1: Split-Rail. Round log posts, three rough split rails.
---------------------------------------------------------------------------
fences.fence_t1 = function(model: Model, length: number, height: number, rng: Random)
	local half = length / 2
	local postH = height - 0.15
	local postColor = Build.vary(rgb(112, 84, 58), rng, 0.01, 0.04, 0.04)
	local endGrain = rgb(168, 134, 96)
	local dirt = rgb(96, 76, 54)
	for _, x in { -half, half } do
		Build.cylinder({
			Name = "Post",
			Height = postH,
			Diameter = 0.72,
			CFrame = CFrame.new(x, postH / 2, 0),
			Material = MAT.Wood,
			Color = postColor,
			Parent = model,
		})
		-- Sawn top showing lighter end grain, with a weathered bevel ring.
		Build.cylinder({
			Name = "PostBevel",
			Height = 0.1,
			Diameter = 0.64,
			CFrame = CFrame.new(x, postH + 0.05, 0),
			Material = MAT.Wood,
			Color = endGrain,
			decor = true,
			Parent = model,
		})
		-- Trampled dirt ring where the post meets the ground.
		Build.cylinder({
			Name = "Footing",
			Height = 0.08,
			Diameter = 1.15,
			CFrame = CFrame.new(x, 0.04, 0),
			Material = MAT.Ground,
			Color = dirt,
			decor = true,
			Parent = model,
		})
	end

	-- Three hewn rails; the top one is sun-bleached. They run through both posts.
	local railHeights = { height * 0.26, height * 0.52, height * 0.78 }
	for i, y in railHeights do
		local base = i == 3 and rgb(160, 128, 94) or rgb(128, 96, 66)
		local sag = rng:NextNumber(-0.06, 0.02)
		local zOff = (i % 2 == 0) and 0.07 or -0.07
		Build.part({
			Name = "Rail",
			Size = Vector3.new(length + 0.2, 0.4, 0.34),
			CFrame = CFrame.new(0, y + sag, zOff)
				* CFrame.Angles(rad(rng:NextNumber(-6, 6)), 0, rad(rng:NextNumber(-0.6, 0.6) / math.max(1, length / 4))),
			Material = MAT.Wood,
			Color = Build.vary(base, rng, 0.01, 0.05, 0.06),
			Parent = model,
		})
		-- Split face: a slightly lighter flat facet on the rail's top edge.
		if length > 2 then
			Build.part({
				Name = "RailFacet",
				Size = Vector3.new(length - 0.6, 0.06, 0.22),
				CFrame = CFrame.new(0, y + sag + 0.2, zOff - 0.02),
				Material = MAT.Wood,
				Color = Build.vary(rgb(176, 142, 104), rng, 0.01, 0.04, 0.05),
				decor = true,
				Parent = model,
			})
		end
	end

	-- Wooden pegs through the rails where they meet the posts (inner side).
	if length > 1.6 then
		for _, x in { -half + 0.45, half - 0.45 } do
			Build.cylinder({
				Name = "Peg",
				Height = 0.5,
				Diameter = 0.12,
				CFrame = CFrame.new(x, railHeights[2], 0.07) * CFrame.Angles(rad(90), 0, 0),
				Material = MAT.Wood,
				Color = rgb(92, 68, 48),
				decor = true,
				Parent = model,
			})
		end
	end

	-- Long runs get a thinner lashed stake in the middle to carry the rails.
	if length >= 5.5 then
		local x = rng:NextNumber(-0.4, 0.4)
		local h = height * 0.84
		Build.cylinder({
			Name = "Stake",
			Height = h,
			Diameter = 0.42,
			CFrame = CFrame.new(x, h / 2, 0.3) * CFrame.Angles(rad(rng:NextNumber(-2, 2)), 0, rad(rng:NextNumber(-2, 2))),
			Material = MAT.Wood,
			Color = Build.vary(rgb(104, 78, 54), rng),
			Parent = model,
		})
		Build.cylinder({
			Name = "Lashing",
			Height = 0.18,
			Diameter = 0.5,
			CFrame = CFrame.new(x, railHeights[3], 0.3),
			Material = MAT.Fabric,
			Color = rgb(150, 128, 92),
			decor = true,
			Parent = model,
		})
	end

	-- Meadow grass growing up around the bottom of the run.
	local tufts = math.max(1, math.floor(length / 2.5))
	for _ = 1, tufts do
		tuft(model, Vector3.new(rng:NextNumber(-half + 0.5, half - 0.5), 0, rng:NextNumber(-0.35, 0.35)), rng)
	end
end

---------------------------------------------------------------------------
-- Tier 2: Painted Picket. Cream pickets with a scalloped top, sage-green caps.
---------------------------------------------------------------------------
fences.fence_t2 = function(model: Model, length: number, height: number, rng: Random)
	local half = length / 2
	local cream = rgb(236, 226, 204)
	local sage = rgb(84, 116, 80)
	local postW = 0.6
	local postH = height - 0.62
	for _, x in { -half, half } do
		Build.part({
			Name = "Post",
			Size = Vector3.new(postW, postH, postW),
			CFrame = CFrame.new(x, postH / 2, 0),
			Material = MAT.Wood,
			Color = cream,
			Parent = model,
		})
		Build.part({
			Name = "PostCap",
			Size = Vector3.new(0.76, 0.14, 0.76),
			CFrame = CFrame.new(x, postH + 0.07, 0),
			Material = MAT.Wood,
			Color = sage,
			decor = true,
			Parent = model,
		})
		Build.ball({
			Name = "Finial",
			Diameter = 0.44,
			CFrame = CFrame.new(x, postH + 0.14 + 0.2, 0),
			Material = MAT.Wood,
			Color = cream,
			decor = true,
			Parent = model,
		})
	end

	-- Backer rails behind the pickets and a sage kickboard along the bottom.
	local inner = length - postW
	if inner > 0.05 then
		for _, y in { 1.15, height - 1.75 } do
			Build.part({
				Name = "Rail",
				Size = Vector3.new(inner + 0.1, 0.3, 0.22),
				CFrame = CFrame.new(0, y, 0.2),
				Material = MAT.Wood,
				Color = Build.vary(rgb(226, 214, 190), rng, 0.01, 0.03, 0.03),
				Parent = model,
			})
		end
		Build.part({
			Name = "Kickboard",
			Size = Vector3.new(inner + 0.1, 0.32, 0.16),
			CFrame = CFrame.new(0, 0.16, 0.12),
			Material = MAT.Wood,
			Color = Build.vary(sage, rng, 0.01, 0.03, 0.04),
			Parent = model,
		})
	end

	-- Pickets with pointed tips; heights dip in a gentle scallop between posts.
	local pickW = 0.36
	local tipSide = pickW / math.sqrt(2)
	for _, x in spread(inner, 0.66) do
		local t = (inner > 0) and (x / (inner / 2)) or 0
		local top = height - 0.75 - 0.55 * (1 - t * t)
		local bottom = 0.36
		local h = top - bottom
		local c = Build.vary(cream, rng, 0.005, 0.03, 0.04)
		Build.part({
			Name = "Picket",
			Size = Vector3.new(pickW, h, 0.12),
			CFrame = CFrame.new(x, bottom + h / 2, 0) * CFrame.Angles(0, 0, rad(rng:NextNumber(-0.8, 0.8))),
			Material = MAT.Wood,
			Color = c,
			CanQuery = false,
			Parent = model,
		})
		Build.part({
			Name = "PicketTip",
			Size = Vector3.new(tipSide, tipSide, 0.12),
			CFrame = CFrame.new(x, top, 0) * CFrame.Angles(0, 0, rad(45)),
			Material = MAT.Wood,
			Color = c,
			decor = true,
			Parent = model,
		})
	end

	-- A few tufts at the base.
	if length > 2 then
		tuft(model, Vector3.new(rng:NextNumber(-half + 0.4, half - 0.4), 0, rng:NextNumber(-0.4, 0.4)), rng, 0.8)
	end
end

---------------------------------------------------------------------------
-- Tier 3: Fieldstone & Timber Wall. Mortared stone base, stone pillars,
-- heavy timber rails with iron brackets.
---------------------------------------------------------------------------
fences.fence_t3 = function(model: Model, length: number, height: number, rng: Random)
	local half = length / 2
	local stone = rgb(150, 144, 132)
	local slate = rgb(96, 102, 110)
	local pillarW = 1.1
	local baseH = 2.2
	local pillarColor = Build.vary(stone, rng, 0.01, 0.03, 0.04)

	for _, x in { -half, half } do
		local pH = height - 0.55
		Build.part({
			Name = "Pillar",
			Size = Vector3.new(pillarW, pH, pillarW),
			CFrame = CFrame.new(x, pH / 2, 0),
			Material = MAT.Cobblestone,
			Color = pillarColor,
			Parent = model,
		})
		Build.part({
			Name = "PillarCap",
			Size = Vector3.new(1.2, 0.22, 1.2),
			CFrame = CFrame.new(x, pH + 0.11, 0),
			Material = MAT.Slate,
			Color = slate,
			Parent = model,
		})
		Build.part({
			Name = "PillarTop",
			Size = Vector3.new(0.72, 0.33, 0.72),
			CFrame = CFrame.new(x, pH + 0.22 + 0.165, 0),
			Material = MAT.Slate,
			Color = rgb(108, 114, 120),
			decor = true,
			Parent = model,
		})
	end

	local inner = length - pillarW
	if inner > 0.05 then
		-- Dark footing course, mortared wall body and a slate coping.
		Build.part({
			Name = "Footing",
			Size = Vector3.new(inner + 0.1, 0.4, 1.16),
			CFrame = CFrame.new(0, 0.2, 0),
			Material = MAT.Rock,
			Color = Build.vary(rgb(104, 100, 92), rng),
			Parent = model,
		})
		Build.part({
			Name = "Wall",
			Size = Vector3.new(inner + 0.1, baseH - 0.4, 1.0),
			CFrame = CFrame.new(0, 0.4 + (baseH - 0.4) / 2, 0),
			Material = MAT.Cobblestone,
			Color = Build.vary(stone, rng, 0.01, 0.04, 0.05),
			Parent = model,
		})
		Build.part({
			Name = "Coping",
			Size = Vector3.new(inner + 0.1, 0.24, 1.16),
			CFrame = CFrame.new(0, baseH + 0.12, 0),
			Material = MAT.Slate,
			Color = Build.vary(slate, rng, 0.01, 0.03, 0.04),
			Parent = model,
		})

		-- Accent stones standing proud of both faces.
		for _, side in { -1, 1 } do
			local n = math.floor(inner / 2.4)
			for _ = 1, n do
				local w = rng:NextNumber(0.7, 1.2)
				local x = rng:NextNumber(-inner / 2 + w / 2, inner / 2 - w / 2)
				Build.part({
					Name = "Stone",
					Size = Vector3.new(w, rng:NextNumber(0.4, 0.65), 0.16),
					CFrame = CFrame.new(x, rng:NextNumber(0.7, baseH - 0.5), side * 0.54) * tilt(rng, 3),
					Material = MAT.Granite,
					Color = Build.vary(rgb(160, 152, 138), rng, 0.02, 0.06, 0.1),
					decor = true,
					Parent = model,
				})
			end
			-- Moss creeping along the wall base.
			if inner > 1.5 then
				Build.part({
					Name = "Moss",
					Size = Vector3.new(inner * rng:NextNumber(0.3, 0.6), 0.22, 0.12),
					CFrame = CFrame.new(rng:NextNumber(-inner / 5, inner / 5), 0.45, side * 0.55),
					Material = MAT.LeafyGrass,
					Color = Build.vary(rgb(78, 104, 52), rng),
					decor = true,
					Parent = model,
				})
			end
		end

		-- Two heavy timber rails let into the pillars.
		local pTop = height - 0.55
		for i, frac in { 0.42, 0.86 } do
			local y = baseH + 0.24 + (pTop - baseH - 0.24) * frac
			Build.part({
				Name = "Rail",
				Size = Vector3.new(inner + 0.3, 0.46, 0.38),
				CFrame = CFrame.new(0, y, 0) * CFrame.Angles(rad(rng:NextNumber(-1, 1)), 0, 0),
				Material = MAT.Wood,
				Color = Build.vary(i == 2 and rgb(120, 92, 66) or rgb(92, 68, 48), rng, 0.01, 0.04, 0.05),
				Parent = model,
			})
			if inner > 1 then
				for _, s in { -1, 1 } do
					Build.part({
						Name = "Bracket",
						Size = Vector3.new(0.12, 0.56, 0.46),
						CFrame = CFrame.new(s * (inner / 2 - 0.12), y, 0),
						Material = MAT.CorrodedMetal,
						Color = rgb(70, 62, 56),
						decor = true,
						Parent = model,
					})
				end
			end
		end
	end

	for _ = 1, math.max(1, math.floor(length / 3)) do
		local side = rng:NextNumber() < 0.5 and -1 or 1
		tuft(model, Vector3.new(rng:NextNumber(-half + 0.6, half - 0.6), 0, side * 0.62), rng, 0.9)
	end
end

---------------------------------------------------------------------------
-- Tier 4: Wrought Iron. Granite pillars with ball finials, limestone kerb,
-- forged bars with spear tips, deep purple painted collars.
---------------------------------------------------------------------------
fences.fence_t4 = function(model: Model, length: number, height: number, rng: Random)
	local half = length / 2
	local granite = rgb(128, 124, 120)
	local lime = rgb(206, 198, 178)
	local iron = rgb(46, 46, 50)
	local purple = rgb(78, 52, 104)
	local pillarW = 1.0
	local pTop = height - 1.2

	for _, x in { -half, half } do
		Build.part({
			Name = "PillarPlinth",
			Size = Vector3.new(1.2, 1.3, 1.2),
			CFrame = CFrame.new(x, 0.65, 0),
			Material = MAT.Granite,
			Color = rgb(112, 108, 104),
			Parent = model,
		})
		Build.part({
			Name = "Pillar",
			Size = Vector3.new(pillarW, pTop - 1.3, pillarW),
			CFrame = CFrame.new(x, 1.3 + (pTop - 1.3) / 2, 0),
			Material = MAT.Granite,
			Color = granite,
			Parent = model,
		})
		Build.part({
			Name = "Collar",
			Size = Vector3.new(1.04, 0.16, 1.04),
			CFrame = CFrame.new(x, pTop - 0.3, 0),
			Material = MAT.SmoothPlastic,
			Color = purple,
			decor = true,
			Parent = model,
		})
		Build.part({
			Name = "PillarCap",
			Size = Vector3.new(1.2, 0.26, 1.2),
			CFrame = CFrame.new(x, pTop + 0.13, 0),
			Material = MAT.Limestone,
			Color = lime,
			Parent = model,
		})
		Build.cylinder({
			Name = "FinialNeck",
			Height = 0.3,
			Diameter = 0.46,
			CFrame = CFrame.new(x, pTop + 0.26 + 0.15, 0),
			Material = MAT.Limestone,
			Color = lime,
			decor = true,
			Parent = model,
		})
		Build.ball({
			Name = "Finial",
			Diameter = 0.6,
			CFrame = CFrame.new(x, pTop + 0.56 + 0.29, 0),
			Material = MAT.Granite,
			Color = rgb(140, 136, 130),
			decor = true,
			Parent = model,
		})
	end

	local inner = length - pillarW
	if inner > 0.05 then
		Build.part({
			Name = "Kerb",
			Size = Vector3.new(inner + 0.1, 1.0, 0.9),
			CFrame = CFrame.new(0, 0.5, 0),
			Material = MAT.Limestone,
			Color = Build.vary(rgb(190, 182, 162), rng, 0.01, 0.03, 0.04),
			Parent = model,
		})
		Build.part({
			Name = "KerbCoping",
			Size = Vector3.new(inner + 0.1, 0.18, 1.06),
			CFrame = CFrame.new(0, 1.09, 0),
			Material = MAT.Limestone,
			Color = lime,
			Parent = model,
		})
		local bottomY = 1.5
		local topY = height - 1.75
		Build.part({
			Name = "Rail",
			Size = Vector3.new(inner + 0.1, 0.16, 0.18),
			CFrame = CFrame.new(0, bottomY, 0),
			Material = MAT.CorrodedMetal,
			Color = rgb(58, 52, 50),
			Parent = model,
		})
		Build.part({
			Name = "Rail",
			Size = Vector3.new(inner + 0.1, 0.16, 0.18),
			CFrame = CFrame.new(0, topY, 0),
			Material = MAT.Metal,
			Color = iron,
			Parent = model,
		})
		Build.part({
			Name = "RailTrim",
			Size = Vector3.new(inner + 0.1, 0.08, 0.12),
			CFrame = CFrame.new(0, topY - 0.45, 0),
			Material = MAT.Metal,
			Color = iron,
			decor = true,
			Parent = model,
		})
		for i, x in spread(inner, 0.75) do
			local barTop = topY + 0.45
			local barH = barTop - 1.18
			Build.part({
				Name = "Bar",
				Size = Vector3.new(0.12, barH, 0.12),
				CFrame = CFrame.new(x, 1.18 + barH / 2, 0) * CFrame.Angles(0, rad(i % 2 == 0 and 45 or 0), 0),
				Material = MAT.Metal,
				Color = Build.vary(iron, rng, 0, 0.02, 0.04),
				CanQuery = false,
				Parent = model,
			})
			Build.part({
				Name = "SpearTip",
				Size = Vector3.new(0.2, 0.2, 0.08),
				CFrame = CFrame.new(x, barTop + 0.04, 0) * CFrame.Angles(0, 0, rad(45)),
				Material = MAT.Metal,
				Color = iron,
				decor = true,
				Parent = model,
			})
		end
	end

end

---------------------------------------------------------------------------
-- Tier 5: Gilded Royal. Marble columns on plinths with gold urns, marble kerb
-- with a gold band, black ironwork with gold rails, tips and a crest.
---------------------------------------------------------------------------
fences.fence_t5 = function(model: Model, length: number, height: number, rng: Random)
	local half = length / 2
	local marble = rgb(232, 226, 214)
	local gold = rgb(212, 168, 78)
	local iron = rgb(40, 40, 46)
	local capY = height - 1.5

	local function goldProps(props)
		props.Material = MAT.Metal
		props.Color = gold
		props.Reflectance = 0.12
		return props
	end

	for _, x in { -half, half } do
		Build.part({
			Name = "PillarPlinth",
			Size = Vector3.new(1.2, 1.4, 1.2),
			CFrame = CFrame.new(x, 0.7, 0),
			Material = MAT.Marble,
			Color = rgb(222, 216, 204),
			Parent = model,
		})
		Build.cylinder({
			Name = "Pillar",
			Height = capY - 1.4,
			Diameter = 0.95,
			CFrame = CFrame.new(x, 1.4 + (capY - 1.4) / 2, 0),
			Material = MAT.Marble,
			Color = marble,
			Parent = model,
		})
		Build.cylinder(goldProps({
			Name = "GoldRing",
			Height = 0.16,
			Diameter = 1.06,
			CFrame = CFrame.new(x, 1.48, 0),
			decor = true,
			Parent = model,
		}))
		Build.cylinder(goldProps({
			Name = "GoldRing",
			Height = 0.16,
			Diameter = 1.06,
			CFrame = CFrame.new(x, capY - 0.1, 0),
			decor = true,
			Parent = model,
		}))
		Build.part({
			Name = "Capital",
			Size = Vector3.new(1.2, 0.36, 1.2),
			CFrame = CFrame.new(x, capY + 0.18, 0),
			Material = MAT.Marble,
			Color = marble,
			Parent = model,
		})
		Build.cylinder(goldProps({
			Name = "UrnBase",
			Height = 0.26,
			Diameter = 0.62,
			CFrame = CFrame.new(x, capY + 0.36 + 0.13, 0),
			decor = true,
			Parent = model,
		}))
		Build.ball(goldProps({
			Name = "Urn",
			Diameter = 0.62,
			CFrame = CFrame.new(x, capY + 0.62 + 0.28, 0),
			decor = true,
			Parent = model,
		}))
		Build.part(goldProps({
			Name = "UrnSpike",
			Size = Vector3.new(0.2, 0.2, 0.2),
			CFrame = CFrame.new(x, capY + 1.26, 0) * CFrame.Angles(rad(45), 0, rad(35)),
			decor = true,
			Parent = model,
		}))
	end

	local inner = length - 0.95
	if inner > 0.05 then
		Build.part({
			Name = "Kerb",
			Size = Vector3.new(inner + 0.1, 1.0, 0.95),
			CFrame = CFrame.new(0, 0.5, 0),
			Material = MAT.Marble,
			Color = Build.vary(rgb(220, 212, 198), rng, 0.01, 0.02, 0.03),
			Parent = model,
		})
		Build.part(goldProps({
			Name = "GoldBand",
			Size = Vector3.new(inner + 0.1, 0.1, 1.0),
			CFrame = CFrame.new(0, 1.05, 0),
			decor = true,
			Parent = model,
		}))
		Build.part({
			Name = "KerbCoping",
			Size = Vector3.new(inner + 0.1, 0.2, 1.1),
			CFrame = CFrame.new(0, 1.2, 0),
			Material = MAT.Marble,
			Color = marble,
			Parent = model,
		})

		local bottomY = 1.6
		local topY = height - 2.0
		Build.part({
			Name = "Rail",
			Size = Vector3.new(inner + 0.1, 0.16, 0.18),
			CFrame = CFrame.new(0, bottomY, 0),
			Material = MAT.Metal,
			Color = iron,
			Parent = model,
		})
		Build.part(goldProps({
			Name = "Rail",
			Size = Vector3.new(inner + 0.1, 0.2, 0.22),
			CFrame = CFrame.new(0, topY, 0),
			Parent = model,
		}))
		for _, x in spread(inner, 0.75) do
			local t = x / (inner / 2)
			local barTop = topY + 0.35 + 0.55 * t * t
			local barH = barTop - 1.3
			Build.part({
				Name = "Bar",
				Size = Vector3.new(0.12, barH, 0.12),
				CFrame = CFrame.new(x, 1.3 + barH / 2, 0),
				Material = MAT.Metal,
				Color = iron,
				CanQuery = false,
				Parent = model,
			})
			Build.part(goldProps({
				Name = "SpearTip",
				Size = Vector3.new(0.22, 0.22, 0.08),
				CFrame = CFrame.new(x, barTop + 0.05, 0) * CFrame.Angles(0, 0, rad(45)),
				decor = true,
				Parent = model,
			}))
		end

		-- Royal crest in the middle of longer sections.
		if inner >= 2.5 then
			local cy = (bottomY + topY) / 2
			Build.cylinder(goldProps({
				Name = "Crest",
				Height = 0.16,
				Diameter = 1.1,
				CFrame = CFrame.new(0, cy, 0) * CFrame.Angles(rad(90), 0, 0),
				decor = true,
				Parent = model,
			}))
			Build.cylinder({
				Name = "CrestInlay",
				Height = 0.2,
				Diameter = 0.7,
				CFrame = CFrame.new(0, cy, 0) * CFrame.Angles(rad(90), 0, 0),
				Material = MAT.Marble,
				Color = rgb(238, 232, 222),
				decor = true,
				Parent = model,
			})
			Build.part(goldProps({
				Name = "CrestGem",
				Size = Vector3.new(0.3, 0.3, 0.26),
				CFrame = CFrame.new(0, cy, 0) * CFrame.Angles(0, 0, rad(45)),
				decor = true,
				Parent = model,
			}))
		end
	end
end

---------------------------------------------------------------------------
-- Tier 6: Starlight Crystal. Glowing crystal pylons joined by a ribbon of light
-- and a shimmering force-field veil.
---------------------------------------------------------------------------
fences.fence_t6 = function(model: Model, length: number, height: number, rng: Random)
	local half = length / 2
	local basalt = rgb(52, 56, 72)
	local crystal = rgb(196, 178, 255)
	local core = rgb(168, 120, 255)
	local cyan = rgb(110, 230, 255)
	local pink = rgb(255, 140, 220)
	local crystalH = height - 2.4
	local tips = {}

	for idx, x in { -half, half } do
		Build.cylinder({
			Name = "PylonBase",
			Height = 0.6,
			Diameter = 1.2,
			CFrame = CFrame.new(x, 0.3, 0),
			Material = MAT.Basalt,
			Color = basalt,
			Parent = model,
		})
		Build.cylinder({
			Name = "PylonRing",
			Height = 0.16,
			Diameter = 1.08,
			CFrame = CFrame.new(x, 0.68, 0),
			Material = MAT.Marble,
			Color = rgb(214, 208, 228),
			decor = true,
			Parent = model,
		})
		local crystalPart = Build.part({
			Name = "Pylon",
			Size = Vector3.new(0.8, crystalH, 0.8),
			CFrame = CFrame.new(x, 0.76 + crystalH / 2, 0) * CFrame.Angles(0, rad(45), 0),
			Material = MAT.Glass,
			Color = crystal,
			Transparency = 0.35,
			Reflectance = 0.2,
			CastShadow = false,
			Parent = model,
		})
		local corePart = Build.part({
			Name = "PylonCore",
			Size = Vector3.new(0.28, crystalH - 0.5, 0.28),
			CFrame = CFrame.new(x, 0.76 + crystalH / 2, 0) * CFrame.Angles(0, rad(45), 0),
			Material = MAT.Neon,
			Color = core,
			decor = true,
			Parent = model,
		})
		-- Crystal point: a cube balanced on its corner.
		local tip = Build.part({
			Name = "PylonTip",
			Size = Vector3.new(0.62, 0.62, 0.62),
			CFrame = CFrame.new(x, 0.76 + crystalH + 0.45, 0) * CFrame.Angles(rad(45), 0, rad(35.26)),
			Material = MAT.Glass,
			Color = rgb(220, 206, 255),
			Transparency = 0.25,
			Reflectance = 0.25,
			decor = true,
			Parent = model,
		})
		tips[idx] = tip
		-- Small crystal shards growing at the base (pink and cyan).
		for s = 1, 2 do
			local ang = rad(rng:NextNumber(0, 360))
			local off = Vector3.new(math.cos(ang) * 0.3, 0, math.sin(ang) * 0.26)
			local h = rng:NextNumber(0.6, 1.0)
			Build.part({
				Name = "Shard",
				Size = Vector3.new(0.18, h, 0.18),
				CFrame = CFrame.new(Vector3.new(x, 0.6 + h / 2 - 0.1, 0) + off)
					* CFrame.Angles(rad(rng:NextNumber(-25, 25)), rad(45), rad(rng:NextNumber(-25, 25))),
				Material = MAT.Glass,
				Color = s == 1 and pink or cyan,
				Transparency = 0.2,
				decor = true,
				Parent = model,
			})
		end
		if idx == 1 then
			-- One soft light per section (the left pylon of each section).
			Build.light(corePart, "Point", {
				Color = rgb(186, 156, 255),
				Brightness = 0.8,
				Range = 12,
				Shadows = false,
			})
		end
		local _ = crystalPart
	end

	local inner = length - 0.8
	if inner > 0.05 then
		Build.part({
			Name = "Sill",
			Size = Vector3.new(inner + 0.1, 0.5, 0.8),
			CFrame = CFrame.new(0, 0.25, 0),
			Material = MAT.Basalt,
			Color = Build.vary(basalt, rng, 0.01, 0.03, 0.04),
			Parent = model,
		})
		Build.part({
			Name = "SillInlay",
			Size = Vector3.new(inner + 0.1, 0.06, 0.84),
			CFrame = CFrame.new(0, 0.46, 0),
			Material = MAT.Neon,
			Color = cyan,
			decor = true,
			Parent = model,
		})
		-- The shimmering veil that actually holds the animals in.
		local veilTop = height - 2.2
		local veil = Build.part({
			Name = "Veil",
			Size = Vector3.new(inner + 0.1, veilTop - 0.5, 0.08),
			CFrame = CFrame.new(0, 0.5 + (veilTop - 0.5) / 2, 0),
			Material = MAT.ForceField,
			Color = rgb(150, 120, 255),
			CastShadow = false,
			Parent = model,
		})
		for i, y in { height * 0.36, height * 0.66 } do
			Build.part({
				Name = "LightRail",
				Size = Vector3.new(inner + 0.1, 0.1, 0.1),
				CFrame = CFrame.new(0, y, 0),
				Material = MAT.Neon,
				Color = i == 1 and cyan or pink,
				CastShadow = false,
				Parent = model,
			})
		end
		if inner > 2 then
			local sparkle = Instance.new("ParticleEmitter")
			sparkle.Name = "Starlight"
			sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
			sparkle.Rate = math.clamp(inner * 0.6, 1, 5)
			sparkle.Lifetime = NumberRange.new(1.5, 3)
			sparkle.Speed = NumberRange.new(0.2, 0.6)
			sparkle.SpreadAngle = Vector2.new(180, 180)
			sparkle.LightEmission = 1
			sparkle.LightInfluence = 0
			sparkle.Color = ColorSequence.new(cyan, pink)
			sparkle.Size = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0.18),
				NumberSequenceKeypoint.new(1, 0),
			})
			sparkle.Transparency = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 0.2),
				NumberSequenceKeypoint.new(1, 1),
			})
			sparkle.Parent = veil
		end
	end

	-- A ribbon of light strung between the crystal points.
	if length > 1.2 then
		local a0 = Instance.new("Attachment")
		a0.Name = "BeamStart"
		a0.Parent = tips[1]
		local a1 = Instance.new("Attachment")
		a1.Name = "BeamEnd"
		a1.Parent = tips[2]
		local beam = Instance.new("Beam")
		beam.Name = "Starlight"
		beam.Attachment0 = a0
		beam.Attachment1 = a1
		beam.Color = ColorSequence.new(cyan, pink)
		beam.LightEmission = 1
		beam.LightInfluence = 0
		beam.Brightness = 2
		beam.Width0 = 0.32
		beam.Width1 = 0.32
		beam.FaceCamera = true
		beam.Segments = 8
		beam.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.1),
			NumberSequenceKeypoint.new(0.5, 0.35),
			NumberSequenceKeypoint.new(1, 0.1),
		})
		beam.Parent = tips[1]
	end
end

---------------------------------------------------------------------------
-- Tiers 7 to 9: plain ones in the colours of the Blender fences.
---------------------------------------------------------------------------
type Plain = { post: Color3, rail: Color3, glow: Color3, material: Enum.Material }
local PLAIN: { [number]: Plain } = {
	[7] = { post = rgb(104, 80, 92), rail = rgb(146, 112, 112), glow = rgb(70, 255, 214), material = MAT.Wood },
	[8] = { post = rgb(96, 98, 116), rail = rgb(244, 230, 198), glow = rgb(255, 150, 40), material = MAT.SmoothPlastic },
	[9] = { post = rgb(62, 52, 72), rail = rgb(232, 176, 62), glow = rgb(255, 92, 30), material = MAT.SmoothPlastic },
}
for tier, look in PLAIN do
	fences["fence_t" .. tier] = function(model: Model, length: number, height: number, _rng: Random)
		for _, x in { -length / 2, length / 2 } do
			Build.part({ Name = "Post", Size = Vector3.new(0.9, height - 1.2, 0.9), CFrame = CFrame.new(x, (height - 1.2) / 2, 0), Material = look.material, Color = look.post, Parent = model })
			Build.ball({ Name = "PostLight", Diameter = 1, CFrame = CFrame.new(x, height - 0.7, 0), Material = MAT.Neon, Color = look.glow, decor = true, Parent = model })
		end
		local inner = length - 0.9
		if inner > 0.05 then
			Build.part({ Name = "Kerb", Size = Vector3.new(inner, 0.9, 0.85), CFrame = CFrame.new(0, 0.45, 0), Material = look.material, Color = look.post, Parent = model })
			for _, y in { height * 0.35, height * 0.65 } do
				Build.part({ Name = "Rail", Size = Vector3.new(inner, 0.4, 0.4), CFrame = CFrame.new(0, y, 0), Material = look.material, Color = look.rail, Parent = model })
			end
		end
	end
end

---------------------------------------------------------------------------
-- Gates. Turns a finished run into a gate: everything between the two posts makes way for
-- two leaves in the fence's own colours.
---------------------------------------------------------------------------
type Look = { frame: Color3, fill: Color3, metal: Color3, material: Enum.Material, slats: number }
local GATE_LOOKS: { Look } = {
	{ frame = rgb(112, 84, 58), fill = rgb(160, 128, 94), metal = rgb(70, 74, 80), material = MAT.Wood, slats = 0 },
	{ frame = rgb(84, 116, 80), fill = rgb(236, 226, 204), metal = rgb(70, 74, 80), material = MAT.Wood, slats = 0.36 },
	{ frame = rgb(92, 68, 48), fill = rgb(150, 116, 82), metal = rgb(70, 62, 56), material = MAT.Wood, slats = 0.5 },
	{ frame = rgb(46, 46, 50), fill = rgb(46, 46, 50), metal = rgb(78, 52, 104), material = MAT.Metal, slats = 0.12 },
	{ frame = rgb(212, 168, 78), fill = rgb(40, 40, 46), metal = rgb(212, 168, 78), material = MAT.Metal, slats = 0.12 },
	{ frame = rgb(214, 208, 228), fill = rgb(110, 230, 255), metal = rgb(255, 140, 220), material = MAT.Neon, slats = 0.1 },
	{ frame = rgb(104, 80, 92), fill = rgb(146, 112, 112), metal = rgb(38, 186, 170), material = MAT.Wood, slats = 0.6 },
	{ frame = rgb(150, 92, 54), fill = rgb(244, 230, 198), metal = rgb(96, 98, 116), material = MAT.SmoothPlastic, slats = 0.3 },
	{ frame = rgb(62, 52, 72), fill = rgb(232, 176, 62), metal = rgb(232, 176, 62), material = MAT.SmoothPlastic, slats = 0.2 },
}
local POST_REACH = 0.4 -- a post's parts are centred this close to the end of the run

local function gate(model: Model, tier: number, length: number, height: number, opens: number)
	for _, d in model:GetChildren() do
		if d:IsA("BasePart") and math.abs(math.abs(d.CFrame.Position.X) - length / 2) > POST_REACH then
			d:Destroy()
		end
	end
	local look = GATE_LOOKS[tier]
	local top = height * 0.86
	local frame = FenceMesh.gateFrame(model)
	for _, side in { -1, 1 } do
		local leaf, hinge, width = FenceMesh.leaf(frame, tier, length, height, side, opens)
		local middle = hinge - side * width / 2
		local function piece(name: string, x: number, y: number, size: Vector3, color: Color3, material: Enum.Material?, roll: number?)
			Build.part({ Name = name, Size = size, CFrame = CFrame.new(x, y, 0) * CFrame.Angles(0, 0, roll or 0), Color = color, Material = material or look.material, decor = true, Parent = leaf })
		end
		local solid = if look.material == MAT.Neon then MAT.Metal else look.material
		for _, e in { -1, 1 } do
			piece("Stile", middle + e * (width / 2 - 0.12), 0.25 + (top - 0.25) / 2, Vector3.new(0.24, top - 0.25, 0.26), look.frame, solid)
		end
		local rails = if look.slats == 0 then { 0.6, 1.8, 3, top - 0.3 } else { 0.7, top - 0.6 }
		for _, y in rails do
			piece("Rail", middle, y, Vector3.new(width - 0.24, 0.3, 0.2), if look.slats == 0 then look.fill else look.frame, solid)
		end
		if look.slats > 0 then
			for _, x in spread(width - 0.5, math.max(0.56, look.slats * 1.15)) do
				piece("Slat", middle + x, 0.3 + (top - 0.3) / 2, Vector3.new(look.slats, top - 0.3, 0.12), look.fill)
			end
		end
		if solid == MAT.Wood then
			local rise, run = rails[#rails] - rails[1], math.max(0.1, width - 0.4)
			piece("Brace", middle, (rails[1] + rails[#rails]) / 2, Vector3.new(math.sqrt(rise * rise + run * run), 0.26, 0.24), look.frame, solid, -side * math.atan2(rise, run))
		end
		piece("Latch", hinge - side * (width - 0.12), 2.5, Vector3.new(0.3, 0.45, 0.34), look.metal, MAT.Metal)
	end
end

return { fences = fences, gate = gate }
