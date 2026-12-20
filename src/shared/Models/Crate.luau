-- Crate display model for the decoration shop (4 x 4 x 4).
--
-- build(model, crate) builds an iron-banded wooden crate around the origin with
-- its base at Y = 0, front facing -Z: plank sides with a frame, a lid, a painted
-- emblem panel on the front in crate.color with a theme symbol, and a glowing
-- rarity seam under the lid. The Grand Festival crate is gilded: gold bands and
-- corners, a crown on the lid and drifting sparkles.

local Build = require(script.Parent.Parent.Util.Build)

local MAT = Enum.Material
local rgb = Color3.fromRGB
local rad = math.rad
local TAU = math.pi * 2

local CREAM = rgb(236, 226, 204)
local IRON = rgb(52, 50, 52)
local GOLD = rgb(212, 168, 78)

local function seedFor(id: string): number
	local h = 7
	for i = 1, #id do
		h = (h * 31 + string.byte(id, i)) % 2147483647
	end
	return h
end

local function d(props)
	props.decor = true
	return props
end

-- Theme symbols painted on the emblem disc. `at` is the CFrame at the disc's
-- front face centre (local -Z points out of the crate).
local symbols = {}

symbols.crate_garden = function(model: Model, at: CFrame, color: Color3, rng: Random)
	for i = 1, 5 do
		local a = (i / 5) * TAU
		Build.ball(d({
			Name = "Petal",
			Diameter = 0.34,
			CFrame = at * CFrame.new(math.cos(a) * 0.26, math.sin(a) * 0.26, -0.02),
			Material = MAT.SmoothPlastic,
			Color = Build.vary(CREAM, rng, 0.01, 0.03, 0.03),
			Parent = model,
		}))
	end
	Build.ball(d({
		Name = "FlowerHeart",
		Diameter = 0.26,
		CFrame = at * CFrame.new(0, 0, -0.08),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 190, 70),
		Parent = model,
	}))
	Build.part(d({
		Name = "Leaf",
		Size = Vector3.new(0.34, 0.14, 0.04),
		CFrame = at * CFrame.new(0.3, -0.45, -0.02) * CFrame.Angles(0, 0, rad(30)),
		Material = MAT.SmoothPlastic,
		Color = rgb(70, 110, 52),
		Parent = model,
	}))
end

symbols.crate_rustic = function(model: Model, at: CFrame, color: Color3, rng: Random)
	local wood = rgb(92, 66, 46)
	local segs = 8
	local r = 0.42
	for i = 1, segs do
		local a = (i / segs) * TAU
		Build.part(d({
			Name = "WheelRim",
			Size = Vector3.new(TAU * r / segs * 1.08, 0.08, 0.05),
			CFrame = at * CFrame.new(0, 0, -0.02) * CFrame.Angles(0, 0, a) * CFrame.new(0, r, 0),
			Material = MAT.SmoothPlastic,
			Color = wood,
			Parent = model,
		}))
	end
	for i = 1, 4 do
		Build.part(d({
			Name = "WheelSpoke",
			Size = Vector3.new(0.05, 2 * r, 0.04),
			CFrame = at * CFrame.new(0, 0, -0.02) * CFrame.Angles(0, 0, (i / 4) * math.pi),
			Material = MAT.SmoothPlastic,
			Color = wood,
			Parent = model,
		}))
	end
	Build.cylinder(d({
		Name = "WheelHub",
		Height = 0.08,
		Diameter = 0.18,
		CFrame = at * CFrame.new(0, 0, -0.05) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Metal,
		Color = IRON,
		Parent = model,
	}))
end

symbols.crate_lighting = function(model: Model, at: CFrame, color: Color3, rng: Random)
	Build.part(d({
		Name = "Flame",
		Size = Vector3.new(0.42, 0.42, 0.05),
		CFrame = at * CFrame.new(0, 0.12, -0.02) * CFrame.Angles(0, 0, rad(45)),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 120, 50),
		Parent = model,
	}))
	Build.ball(d({
		Name = "FlameBody",
		Diameter = 0.48,
		CFrame = at * CFrame.new(0, -0.08, -0.01),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 120, 50),
		Parent = model,
	}))
	Build.ball(d({
		Name = "FlameHeart",
		Diameter = 0.26,
		CFrame = at * CFrame.new(0, -0.1, -0.12),
		Material = MAT.Neon,
		Color = rgb(255, 220, 140),
		Parent = model,
	}))
	Build.part(d({
		Name = "Wick",
		Size = Vector3.new(0.4, 0.08, 0.04),
		CFrame = at * CFrame.new(0, -0.42, -0.02),
		Material = MAT.SmoothPlastic,
		Color = rgb(70, 52, 40),
		Parent = model,
	}))
end

symbols.crate_water = function(model: Model, at: CFrame, color: Color3, rng: Random)
	Build.ball(d({
		Name = "Drop",
		Diameter = 0.5,
		CFrame = at * CFrame.new(0, -0.12, -0.01),
		Material = MAT.SmoothPlastic,
		Color = CREAM,
		Parent = model,
	}))
	Build.part(d({
		Name = "DropTip",
		Size = Vector3.new(0.35, 0.35, 0.05),
		CFrame = at * CFrame.new(0, 0.1, -0.02) * CFrame.Angles(0, 0, rad(45)),
		Material = MAT.SmoothPlastic,
		Color = CREAM,
		Parent = model,
	}))
	Build.ball(d({
		Name = "DropShine",
		Diameter = 0.12,
		CFrame = at * CFrame.new(-0.1, -0.06, -0.2),
		Material = MAT.SmoothPlastic,
		Color = rgb(250, 250, 244),
		Parent = model,
	}))
end

symbols.crate_leisure = function(model: Model, at: CFrame, color: Color3, rng: Random)
	Build.cylinder(d({
		Name = "Sun",
		Height = 0.06,
		Diameter = 0.4,
		CFrame = at * CFrame.new(0, 0, -0.03) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.SmoothPlastic,
		Color = rgb(244, 206, 96),
		Parent = model,
	}))
	for i = 1, 8 do
		Build.part(d({
			Name = "SunRay",
			Size = Vector3.new(0.07, 0.18, 0.04),
			CFrame = at * CFrame.new(0, 0, -0.02) * CFrame.Angles(0, 0, (i / 8) * TAU) * CFrame.new(0, 0.34, 0),
			Material = MAT.SmoothPlastic,
			Color = rgb(244, 206, 96),
			Parent = model,
		}))
	end
end

symbols.crate_whimsy = function(model: Model, at: CFrame, color: Color3, rng: Random)
	for i = 1, 5 do
		Build.part(d({
			Name = "StarPoint",
			Size = Vector3.new(0.2, 0.2, 0.04),
			CFrame = at * CFrame.new(0, 0, -0.02) * CFrame.Angles(0, 0, (i / 5) * TAU) * CFrame.new(0, 0.24, 0) * CFrame.Angles(0, 0, rad(45)),
			Material = MAT.SmoothPlastic,
			Color = rgb(250, 226, 140),
			Parent = model,
		}))
	end
	Build.cylinder(d({
		Name = "StarHeart",
		Height = 0.06,
		Diameter = 0.3,
		CFrame = at * CFrame.new(0, 0, -0.03) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.SmoothPlastic,
		Color = rgb(250, 226, 140),
		Parent = model,
	}))
	Build.ball(d({
		Name = "Twinkle",
		Diameter = 0.1,
		CFrame = at * CFrame.new(0.42, 0.4, -0.04),
		Material = MAT.Neon,
		Color = rgb(255, 236, 200),
		Parent = model,
	}))
end

symbols.crate_grand = function(model: Model, at: CFrame, color: Color3, rng: Random)
	-- A little crown with gem dots.
	Build.part(d({
		Name = "CrownBand",
		Size = Vector3.new(0.7, 0.18, 0.05),
		CFrame = at * CFrame.new(0, -0.2, -0.03),
		Material = MAT.Metal,
		Color = GOLD,
		Reflectance = 0.15,
		Parent = model,
	}))
	for i = -2, 2 do
		Build.part(d({
			Name = "CrownPoint",
			Size = Vector3.new(0.16, 0.16, 0.05),
			CFrame = at * CFrame.new(i * 0.15, -0.02 + (i == 0 and 0.12 or (math.abs(i) == 1 and 0.04 or 0)), -0.03) * CFrame.Angles(0, 0, rad(45)),
			Material = MAT.Metal,
			Color = GOLD,
			Reflectance = 0.15,
			Parent = model,
		}))
	end
	for i = -1, 1 do
		Build.ball(d({
			Name = "CrownGem",
			Diameter = 0.09,
			CFrame = at * CFrame.new(i * 0.22, -0.2, -0.07),
			Material = MAT.Glass,
			Color = (i == 0) and rgb(170, 40, 60) or rgb(80, 60, 170),
			Parent = model,
		}))
	end
end

local Crate = {}

function Crate.build(model: Model, crate: any)
	local rng = Random.new(seedFor(crate.id))
	local grand = crate.id == "crate_grand"
	local accent: Color3 = crate.color
	local plank = grand and rgb(124, 70, 48) or rgb(150, 112, 74)
	local bandColor = grand and GOLD or IRON
	local bandMat = grand and MAT.Metal or MAT.CorrodedMetal

	local H = 3.4 -- body height
	local half = 1.9

	-- Inner core (mostly hidden) so gaps between planks read as dark depth.
	Build.part({
		Name = "Core",
		Size = Vector3.new(3.5, H - 0.1, 3.5),
		CFrame = CFrame.new(0, 0.05 + (H - 0.1) / 2, 0),
		Material = MAT.Wood,
		Color = rgb(58, 42, 30),
		Parent = model,
	})
	-- Plank sides: three horizontal planks per face with gaps.
	for i = 0, 3 do
		local face = CFrame.Angles(0, i * math.pi / 2, 0)
		for p = 0, 2 do
			Build.part({
				Name = "Plank",
				Size = Vector3.new(3.3, 1.02, 0.16),
				CFrame = face * CFrame.new(0, 0.2 + 0.55 + p * 1.08, -half + 0.12) * CFrame.Angles(0, 0, rad(rng:NextNumber(-0.4, 0.4))),
				Material = MAT.WoodPlanks,
				Color = Build.vary(plank, rng, 0.012, 0.05, 0.07),
				Parent = model,
			})
		end
		-- Frame boards top and bottom of each face.
		for _, y in { 0.12, H - 0.08 } do
			Build.part(d({
				Name = "Frame",
				Size = Vector3.new(3.4, 0.24, 0.2),
				CFrame = face * CFrame.new(0, y, -half + 0.08),
				Material = MAT.Wood,
				Color = Build.vary(plank:Lerp(rgb(70, 50, 36), 0.35), rng, 0.01, 0.03, 0.04),
				Parent = model,
			}))
		end
		-- Two bands wrapping the crate.
		for _, y in { 0.9, H - 0.9 } do
			Build.part(d({
				Name = "Band",
				Size = Vector3.new(3.6, 0.22, 0.06),
				CFrame = face * CFrame.new(0, y, -half - 0.01),
				Material = bandMat,
				Color = bandColor,
				Reflectance = grand and 0.15 or 0,
				Parent = model,
			}))
		end
	end
	-- Corner posts with metal corner caps.
	for _, x in { -half + 0.18, half - 0.18 } do
		for _, z in { -half + 0.18, half - 0.18 } do
			Build.part({
				Name = "CornerPost",
				Size = Vector3.new(0.44, H, 0.44),
				CFrame = CFrame.new(x, H / 2, z),
				Material = MAT.Wood,
				Color = Build.vary(plank:Lerp(rgb(70, 50, 36), 0.4), rng),
				Parent = model,
			})
			for _, y in { 0.2, H - 0.2 } do
				Build.part(d({
					Name = "CornerCap",
					Size = Vector3.new(0.52, 0.42, 0.52),
					CFrame = CFrame.new(x, y, z),
					Material = bandMat,
					Color = bandColor,
					Reflectance = grand and 0.15 or 0,
					Parent = model,
				}))
			end
		end
	end

	-- Rarity glow seam under the lid.
	local seam = Build.part(d({
		Name = "GlowSeam",
		Size = Vector3.new(3.74, 0.08, 3.74),
		CFrame = CFrame.new(0, H + 0.04, 0),
		Material = MAT.Neon,
		Color = accent,
		Parent = model,
	}))
	Build.light(seam, "Point", {
		Color = accent,
		Brightness = 0.7,
		Range = 9,
		Shadows = false,
	})
	-- Lid: slab, three top planks and two cleats, slightly ajar.
	local lid = CFrame.new(0, H + 0.08, 0) * CFrame.Angles(rad(-1.2), 0, 0)
	Build.part({
		Name = "Lid",
		Size = Vector3.new(3.9, 0.24, 3.9),
		CFrame = lid * CFrame.new(0, 0.12, 0),
		Material = MAT.Wood,
		Color = plank:Lerp(rgb(70, 50, 36), 0.3),
		Parent = model,
	})
	for p = -1, 1 do
		Build.part(d({
			Name = "LidPlank",
			Size = Vector3.new(3.7, 0.1, 1.18),
			CFrame = lid * CFrame.new(0, 0.29, p * 1.22),
			Material = MAT.WoodPlanks,
			Color = Build.vary(plank, rng, 0.012, 0.05, 0.07),
			Parent = model,
		}))
	end
	for _, x in { -1.4, 1.4 } do
		Build.part(d({
			Name = "LidCleat",
			Size = Vector3.new(0.3, 0.08, 3.8),
			CFrame = lid * CFrame.new(x, 0.38, 0),
			Material = bandMat,
			Color = bandColor,
			Reflectance = grand and 0.15 or 0,
			Parent = model,
		}))
	end

	-- Rope handles on both sides.
	for _, s in { -1, 1 } do
		local prev
		for k = 0, 4 do
			local t = k / 4 * math.pi
			local p = Vector3.new(s * (half + 0.12), 2.1 - math.sin(t) * 0.35, math.cos(t) * 0.55)
			if prev then
				Build.cylinderBetween(prev, p, 0.12, d({
					Name = "Rope",
					Material = MAT.Fabric,
					Color = rgb(186, 160, 112),
					Parent = model,
				}))
			end
			prev = p
		end
	end

	-- Painted emblem panel on the front.
	local panel = CFrame.new(0, 1.75, -half - 0.06)
	Build.part(d({
		Name = "EmblemBoard",
		Size = Vector3.new(1.7, 1.7, 0.08),
		CFrame = panel,
		Material = MAT.Wood,
		Color = grand and rgb(70, 40, 90) or rgb(86, 62, 44),
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "EmblemRing",
		Height = 0.06,
		Diameter = 1.56,
		CFrame = panel * CFrame.new(0, 0, -0.05) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Metal,
		Color = grand and GOLD or rgb(196, 152, 76),
		Reflectance = 0.12,
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "Emblem",
		Height = 0.06,
		Diameter = 1.36,
		CFrame = panel * CFrame.new(0, 0, -0.08) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.SmoothPlastic,
		Color = accent,
		Parent = model,
	}))
	local symbol = symbols[crate.id]
	if symbol then
		symbol(model, panel * CFrame.new(0, 0, -0.12), accent, rng)
	end
	-- Rivets at the panel corners.
	for _, x in { -0.72, 0.72 } do
		for _, y in { -0.72, 0.72 } do
			Build.ball(d({
				Name = "Rivet",
				Diameter = 0.12,
				CFrame = panel * CFrame.new(x, y, -0.05),
				Material = MAT.Metal,
				Color = bandColor,
				Parent = model,
			}))
		end
	end

	if grand then
		-- Gilded crown on the lid.
		local crownBase = lid * CFrame.new(0, 0.42, 0)
		Build.cylinder(d({
			Name = "CrownRing",
			Height = 0.18,
			Diameter = 1.2,
			CFrame = crownBase * CFrame.new(0, 0.09, 0),
			Material = MAT.Metal,
			Color = GOLD,
			Reflectance = 0.15,
			Parent = model,
		}))
		Build.cylinder(d({
			Name = "CrownVelvet",
			Height = 0.2,
			Diameter = 1.0,
			CFrame = crownBase * CFrame.new(0, 0.1, 0),
			Material = MAT.Fabric,
			Color = rgb(110, 36, 56),
			Parent = model,
		}))
		for i = 1, 6 do
			local a = (i / 6) * TAU
			Build.part(d({
				Name = "CrownPoint",
				Size = Vector3.new(0.2, 0.2, 0.2),
				CFrame = crownBase * CFrame.new(math.cos(a) * 0.52, 0.28, math.sin(a) * 0.52) * CFrame.Angles(rad(45), 0, rad(35)),
				Material = MAT.Metal,
				Color = GOLD,
				Reflectance = 0.15,
				Parent = model,
			}))
		end
		Build.ball(d({
			Name = "CrownJewel",
			Diameter = 0.26,
			CFrame = crownBase * CFrame.new(0, 0.3, 0),
			Material = MAT.Glass,
			Color = rgb(255, 220, 140),
			Reflectance = 0.3,
			Parent = model,
		}))
		local sparkle = Instance.new("ParticleEmitter")
		sparkle.Name = "Festival"
		sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		sparkle.Rate = 6
		sparkle.Lifetime = NumberRange.new(1, 2.2)
		sparkle.Speed = NumberRange.new(0.3, 0.8)
		sparkle.SpreadAngle = Vector2.new(60, 60)
		sparkle.LightEmission = 1
		sparkle.Color = ColorSequence.new(rgb(255, 226, 150), rgb(255, 180, 220))
		sparkle.Size = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.18),
			NumberSequenceKeypoint.new(1, 0),
		})
		sparkle.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.1),
			NumberSequenceKeypoint.new(1, 1),
		})
		sparkle.Parent = seam
	end
end

return Crate
