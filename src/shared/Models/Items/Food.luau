-- Food display models (2 x 2 x 2). Food is not placeable; these models are used
-- for shop viewport icons and inventory previews, so each one is a small,
-- detailed still life whose richness matches its rarity.

local Build = require(script.Parent.Parent.Parent.Util.Build)

local MAT = Enum.Material
local rgb = Color3.fromRGB
local rad = math.rad
local TAU = math.pi * 2

local BURLAP = rgb(168, 140, 98)
local GRAIN = rgb(204, 170, 96)
local HAY = rgb(212, 182, 102)
local GOLD = rgb(212, 168, 78)
local OAK = rgb(139, 104, 72)

local function d(props)
	props.decor = true
	return props
end

local function goldProps(props)
	props.Material = MAT.Metal
	props.Color = props.Color or GOLD
	props.Reflectance = 0.15
	props.decor = true
	return props
end

local items = {}

---------------------------------------------------------------------------
-- Common: Basic Grain Mix. A tied burlap sack with grain spilling out.
---------------------------------------------------------------------------
items.food_common = function(model: Model, size: Vector3, rng: Random)
	Build.part(d({
		Name = "Sack",
		Size = Vector3.new(1.15, 1.05, 0.85),
		CFrame = CFrame.new(0.05, 0.55, 0.15) * CFrame.Angles(0, rad(-12), rad(-3)),
		Material = MAT.Fabric,
		Color = Build.vary(BURLAP, rng, 0.01, 0.03, 0.04),
		Parent = model,
	}))
	-- Rounded shoulders.
	for _, x in { -0.3, 0.38 } do
		Build.ball(d({
			Name = "SackShoulder",
			Diameter = 0.72,
			CFrame = CFrame.new(x, 1.05, 0.15),
			Material = MAT.Fabric,
			Color = Build.vary(BURLAP, rng, 0.01, 0.03, 0.04),
			Parent = model,
		}))
	end
	Build.ball(d({
		Name = "SackBelly",
		Diameter = 0.9,
		CFrame = CFrame.new(0.05, 0.45, -0.1),
		Material = MAT.Fabric,
		Color = Build.vary(BURLAP, rng, 0.01, 0.03, 0.04),
		Parent = model,
	}))
	-- Gathered neck tied with twine, and the flopped top.
	Build.cylinder(d({
		Name = "Neck",
		Height = 0.32,
		Diameter = 0.36,
		CFrame = CFrame.new(0.05, 1.45, 0.15),
		Material = MAT.Fabric,
		Color = rgb(156, 128, 88),
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "Twine",
		Height = 0.08,
		Diameter = 0.42,
		CFrame = CFrame.new(0.05, 1.42, 0.15),
		Material = MAT.Fabric,
		Color = rgb(196, 170, 120),
		Parent = model,
	}))
	for i = 1, 3 do
		Build.wedge(d({
			Name = "Ruffle",
			Size = Vector3.new(0.06, 0.32, 0.3),
			CFrame = CFrame.new(0.05, 1.7, 0.15) * CFrame.Angles(0, rad(i * 120), 0) * CFrame.new(0, 0, -0.12) * CFrame.Angles(rad(-25), 0, 0),
			Material = MAT.Fabric,
			Color = Build.vary(BURLAP, rng),
			Parent = model,
		}))
	end
	-- Stencilled label.
	Build.part(d({
		Name = "Label",
		Size = Vector3.new(0.6, 0.38, 0.02),
		CFrame = CFrame.new(0.02, 0.72, -0.28) * CFrame.Angles(0, rad(-12), rad(-3)),
		Material = MAT.SmoothPlastic,
		Color = rgb(226, 212, 178),
		Parent = model,
	}))
	for i = 1, 2 do
		Build.part(d({
			Name = "LabelStripe",
			Size = Vector3.new(0.46, 0.05, 0.02),
			CFrame = CFrame.new(0.02, 0.66 + i * 0.07, -0.295) * CFrame.Angles(0, rad(-12), rad(-3)),
			Material = MAT.SmoothPlastic,
			Color = rgb(120, 62, 44),
			Parent = model,
		}))
	end
	-- Spilled grain heap and kernels.
	Build.ball(d({
		Name = "GrainHeap",
		Diameter = 0.56,
		CFrame = CFrame.new(-0.55, 0.12, -0.6),
		Material = MAT.Pebble,
		Color = GRAIN,
		Parent = model,
	}))
	for _ = 1, 6 do
		Build.ball(d({
			Name = "Kernel",
			Diameter = 0.09,
			CFrame = CFrame.new(rng:NextNumber(-0.9, 0.3), 0.05, rng:NextNumber(-0.9, -0.5)),
			Material = MAT.Pebble,
			Color = Build.vary(GRAIN, rng, 0.03, 0.1, 0.12),
			Parent = model,
		}))
	end
end

---------------------------------------------------------------------------
-- Uncommon: Hearty Hay Bundle. A twine-tied bundle with clover sprigs.
---------------------------------------------------------------------------
items.food_uncommon = function(model: Model, size: Vector3, rng: Random)
	local bundle = CFrame.new(0, 0.5, 0.1) * CFrame.Angles(0, rad(18), 0)
	Build.part(d({
		Name = "Hay",
		Size = Vector3.new(1.6, 0.9, 0.95),
		CFrame = bundle,
		Material = MAT.Grass,
		Color = Build.vary(HAY, rng),
		Parent = model,
	}))
	Build.part(d({
		Name = "HayTop",
		Size = Vector3.new(1.5, 0.2, 0.8),
		CFrame = bundle * CFrame.new(0, 0.5, 0) * CFrame.Angles(0, 0, rad(2)),
		Material = MAT.Grass,
		Color = Build.vary(rgb(224, 196, 118), rng),
		Parent = model,
	}))
	for _, x in { -0.42, 0.42 } do
		Build.part(d({
			Name = "Twine",
			Size = Vector3.new(0.07, 0.94, 0.99),
			CFrame = bundle * CFrame.new(x, 0, 0),
			Material = MAT.Fabric,
			Color = rgb(150, 112, 70),
			Parent = model,
		}))
	end
	-- Loose straws poking out of the ends.
	for _ = 1, 8 do
		local side = rng:NextNumber() < 0.5 and -1 or 1
		Build.part(d({
			Name = "Straw",
			Size = Vector3.new(0.4, 0.04, 0.04),
			CFrame = bundle * CFrame.new(side * 0.85, rng:NextNumber(-0.35, 0.4), rng:NextNumber(-0.4, 0.4)) * CFrame.Angles(0, rad(rng:NextNumber(-30, 30)), rad(rng:NextNumber(-30, 30))),
			Material = MAT.Grass,
			Color = Build.vary(HAY, rng, 0.02, 0.1, 0.12),
			Parent = model,
		}))
	end
	-- Clover sprigs tucked into the top and lying in front.
	local sprigs = { Vector3.new(-0.3, 1.05, 0.0), Vector3.new(0.35, 1.08, 0.2), Vector3.new(0.6, 0.06, -0.75) }
	for i, p in sprigs do
		local up = i < 3 and 0.3 or 0.02
		Build.cylinderBetween(p, p + Vector3.new(0, up, -0.1), 0.04, d({
			Name = "CloverStem",
			Material = MAT.Grass,
			Color = rgb(86, 128, 54),
			Parent = model,
		}))
		local head = p + Vector3.new(0, up, -0.1)
		for k = 1, 3 do
			local a = (k / 3) * TAU
			Build.ball(d({
				Name = "CloverLeaf",
				Diameter = 0.14,
				CFrame = CFrame.new(head + Vector3.new(math.cos(a) * 0.08, 0, math.sin(a) * 0.08)),
				Material = MAT.LeafyGrass,
				Color = Build.vary(rgb(84, 138, 60), rng),
				Parent = model,
			}))
		end
		if i ~= 2 then
			Build.ball(d({
				Name = "CloverFlower",
				Diameter = 0.16,
				CFrame = CFrame.new(head + Vector3.new(0, 0.1, 0)),
				Material = MAT.Fabric,
				Color = Build.vary(rgb(232, 170, 196), rng),
				Parent = model,
			}))
		end
	end
end

---------------------------------------------------------------------------
-- Rare: Premium Pellets. A folded kraft bag with a blue label and a scoop.
---------------------------------------------------------------------------
items.food_rare = function(model: Model, size: Vector3, rng: Random)
	local bag = CFrame.new(0.2, 0.75, 0.25) * CFrame.Angles(0, rad(-15), 0)
	Build.part(d({
		Name = "Bag",
		Size = Vector3.new(1.1, 1.5, 0.66),
		CFrame = bag,
		Material = MAT.Cardboard,
		Color = rgb(196, 170, 128),
		Parent = model,
	}))
	Build.part(d({
		Name = "BagFold",
		Size = Vector3.new(1.12, 0.14, 0.3),
		CFrame = bag * CFrame.new(0, 0.8, -0.05) * CFrame.Angles(rad(12), 0, 0),
		Material = MAT.Cardboard,
		Color = rgb(182, 156, 116),
		Parent = model,
	}))
	-- Blue label with a cream band and a slate badge.
	Build.part(d({
		Name = "Label",
		Size = Vector3.new(0.9, 0.8, 0.02),
		CFrame = bag * CFrame.new(0, -0.05, -0.34),
		Material = MAT.SmoothPlastic,
		Color = rgb(62, 96, 150),
		Parent = model,
	}))
	Build.part(d({
		Name = "LabelBand",
		Size = Vector3.new(0.9, 0.14, 0.02),
		CFrame = bag * CFrame.new(0, 0.18, -0.355),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 226, 204),
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "Badge",
		Height = 0.02,
		Diameter = 0.32,
		CFrame = bag * CFrame.new(0, -0.18, -0.36) * CFrame.Angles(rad(90), 0, 0),
		Material = MAT.Slate,
		Color = rgb(150, 170, 196),
		Parent = model,
	}))
	-- Slate bowl of pellets in front.
	local bowl = Vector3.new(-0.45, 0, -0.5)
	Build.cylinder(d({
		Name = "Bowl",
		Height = 0.28,
		Diameter = 0.9,
		CFrame = CFrame.new(bowl + Vector3.new(0, 0.14, 0)),
		Material = MAT.Slate,
		Color = rgb(88, 98, 110),
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "BowlRim",
		Height = 0.05,
		Diameter = 0.96,
		CFrame = CFrame.new(bowl + Vector3.new(0, 0.29, 0)),
		Material = MAT.Slate,
		Color = rgb(110, 120, 132),
		Parent = model,
	}))
	for i = 1, 9 do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(0, 0.3)
		Build.cylinder(d({
			Name = "Pellet",
			Height = 0.14,
			Diameter = 0.08,
			CFrame = CFrame.new(bowl + Vector3.new(math.cos(a) * r, 0.33 + (i % 3) * 0.02, math.sin(a) * r)) * CFrame.Angles(rad(85), rad(rng:NextNumber(0, 180)), 0),
			Material = MAT.Pebble,
			Color = Build.vary(rgb(122, 108, 66), rng),
			Parent = model,
		}))
	end
	-- A metal scoop lying beside the bowl.
	Build.cylinder(d({
		Name = "Scoop",
		Height = 0.4,
		Diameter = 0.3,
		CFrame = CFrame.new(0.55, 0.15, -0.7) * CFrame.Angles(rad(90), rad(40), 0),
		Material = MAT.Metal,
		Color = rgb(170, 174, 178),
		Parent = model,
	}))
end

---------------------------------------------------------------------------
-- Epic: Gourmet Harvest Medley. Wicker basket of apples and carrots, a honey
-- jar, and a deep purple ribbon.
---------------------------------------------------------------------------
items.food_epic = function(model: Model, size: Vector3, rng: Random)
	local wicker = rgb(176, 136, 84)
	-- Basket: staves around a base, with woven bands.
	local n = 12
	local r = 0.62
	for i = 1, n do
		local a = (i / n) * TAU
		Build.part(d({
			Name = "Wicker",
			Size = Vector3.new(TAU * r / n * 1.1, 0.7, 0.08),
			CFrame = CFrame.new(-0.2, 0, 0.1) * CFrame.Angles(0, a, 0) * CFrame.new(0, 0.38, -r) * CFrame.Angles(rad(-8), 0, 0),
			Material = MAT.Fabric,
			Color = Build.vary(wicker, rng, 0.01, 0.05, 0.08),
			Parent = model,
		}))
	end
	for _, y in { 0.2, 0.5, 0.72 } do
		Build.cylinder(d({
			Name = "Weave",
			Height = 0.06,
			Diameter = 2 * (r + (y - 0.38) * math.tan(rad(8))) + 0.1,
			CFrame = CFrame.new(-0.2, y, 0.1),
			Material = MAT.Fabric,
			Color = rgb(150, 112, 66),
			Parent = model,
		}))
	end
	-- Handle arc with a purple ribbon bow.
	local prev
	for k = 0, 6 do
		local t = k / 6 * math.pi
		local p = Vector3.new(-0.2 + math.cos(t) * 0.66, 0.72 + math.sin(t) * 0.75, 0.1)
		if prev then
			Build.cylinderBetween(prev, p, 0.07, d({
				Name = "Handle",
				Material = MAT.Fabric,
				Color = rgb(150, 112, 66),
				Parent = model,
			}))
		end
		prev = p
	end
	for _, s in { -1, 1 } do
		Build.part(d({
			Name = "Ribbon",
			Size = Vector3.new(0.24, 0.16, 0.04),
			CFrame = CFrame.new(-0.2 + s * 0.14, 1.42, 0.1) * CFrame.Angles(0, 0, rad(s * 25)),
			Material = MAT.Fabric,
			Color = rgb(96, 58, 128),
			Parent = model,
		}))
	end
	-- Apples and carrots heaped in the basket.
	for i = 1, 5 do
		local a = (i / 5) * TAU
		Build.ball(d({
			Name = "Apple",
			Diameter = 0.34,
			CFrame = CFrame.new(-0.2 + math.cos(a) * 0.32, 0.78 + (i % 2) * 0.08, 0.1 + math.sin(a) * 0.32),
			Material = MAT.SmoothPlastic,
			Color = Build.vary(i % 3 == 0 and rgb(196, 160, 60) or rgb(178, 40, 36), rng),
			Parent = model,
		}))
	end
	for i = 1, 3 do
		local cf = CFrame.new(-0.2 + (i - 2) * 0.18, 0.95, 0.15) * CFrame.Angles(rad(-35 + i * 8), rad(i * 50), 0)
		Build.cylinder(d({
			Name = "Carrot",
			Height = 0.6,
			Diameter = 0.14,
			CFrame = cf,
			Material = MAT.SmoothPlastic,
			Color = Build.vary(rgb(226, 120, 40), rng),
			Parent = model,
		}))
		Build.part(d({
			Name = "CarrotTop",
			Size = Vector3.new(0.18, 0.2, 0.05),
			CFrame = cf * CFrame.new(0, 0.38, 0),
			Material = MAT.LeafyGrass,
			Color = rgb(84, 136, 54),
			Parent = model,
		}))
	end
	-- Honey jar with a gingham lid cloth and twine.
	local jar = Vector3.new(0.62, 0, -0.45)
	Build.cylinder(d({
		Name = "HoneyJar",
		Height = 0.6,
		Diameter = 0.44,
		CFrame = CFrame.new(jar + Vector3.new(0, 0.3, 0)),
		Material = MAT.Glass,
		Color = rgb(222, 150, 40),
		Transparency = 0.15,
		Reflectance = 0.15,
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "JarCloth",
		Height = 0.1,
		Diameter = 0.56,
		CFrame = CFrame.new(jar + Vector3.new(0, 0.64, 0)),
		Material = MAT.Fabric,
		Color = rgb(150, 70, 70),
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "JarTwine",
		Height = 0.04,
		Diameter = 0.47,
		CFrame = CFrame.new(jar + Vector3.new(0, 0.56, 0)),
		Material = MAT.Fabric,
		Color = rgb(196, 170, 120),
		Parent = model,
	}))
	Build.part(d({
		Name = "JarLabel",
		Size = Vector3.new(0.3, 0.2, 0.02),
		CFrame = CFrame.new(jar + Vector3.new(0, 0.3, -0.225)),
		Material = MAT.SmoothPlastic,
		Color = rgb(236, 226, 204),
		Parent = model,
	}))
	-- A loose apple and honey dipper in front.
	Build.ball(d({
		Name = "Apple",
		Diameter = 0.34,
		CFrame = CFrame.new(-0.55, 0.17, -0.75),
		Material = MAT.SmoothPlastic,
		Color = rgb(170, 36, 34),
		Parent = model,
	}))
	Build.cylinderBetween(Vector3.new(0.1, 0.06, -0.8), Vector3.new(0.75, 0.1, -0.85), 0.06, d({
		Name = "Dipper",
		Material = MAT.Wood,
		Color = OAK,
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "DipperHead",
		Height = 0.2,
		Diameter = 0.16,
		CFrame = CFrame.new(0.08, 0.08, -0.8) * CFrame.Angles(0, 0, rad(90)),
		Material = MAT.Wood,
		Color = rgb(196, 140, 60),
		Parent = model,
	}))
end

---------------------------------------------------------------------------
-- Legendary: Golden Harvest Feast. A gold-trimmed crate holding a golden wheat
-- sheaf and golden apples.
---------------------------------------------------------------------------
items.food_legendary = function(model: Model, size: Vector3, rng: Random)
	local crateCF = CFrame.new(0, 0, 0.1) * CFrame.Angles(0, rad(-10), 0)
	-- Crate: plank sides and gold corners.
	for i = 0, 3 do
		local long = i % 2 == 0
		local w = long and 1.6 or 1.1
		local off = long and 0.55 or 0.8
		for b = 0, 1 do
			Build.part(d({
				Name = "CratePlank",
				Size = Vector3.new(w, 0.28, 0.1),
				CFrame = crateCF * CFrame.Angles(0, i * math.pi / 2, 0) * CFrame.new(0, 0.18 + b * 0.31, -off),
				Material = MAT.WoodPlanks,
				Color = Build.vary(rgb(150, 112, 74), rng),
				Parent = model,
			}))
		end
	end
	Build.part(d({
		Name = "CrateFloor",
		Size = Vector3.new(1.55, 0.08, 1.05),
		CFrame = crateCF * CFrame.new(0, 0.06, 0),
		Material = MAT.WoodPlanks,
		Color = rgb(120, 88, 58),
		Parent = model,
	}))
	for _, x in { -0.8, 0.8 } do
		for _, z in { -0.55, 0.55 } do
			Build.part(goldProps({
				Name = "GoldCorner",
				Size = Vector3.new(0.14, 0.66, 0.14),
				CFrame = crateCF * CFrame.new(x, 0.33, z),
				Parent = model,
			}))
		end
	end
	Build.part(goldProps({
		Name = "GoldRim",
		Size = Vector3.new(1.66, 0.05, 0.08),
		CFrame = crateCF * CFrame.new(0, 0.66, -0.57),
		Parent = model,
	}))
	Build.cylinder(goldProps({
		Name = "GoldMedallion",
		Height = 0.04,
		Diameter = 0.3,
		CFrame = crateCF * CFrame.new(0, 0.34, -0.62) * CFrame.Angles(rad(90), 0, 0),
		Parent = model,
	}))
	-- Golden wheat sheaf: fanned stalks, ears at the top, tied in the middle.
	local stalkGold = rgb(222, 184, 92)
	local base = Vector3.new(0, 0.3, 0.1)
	for i = 1, 11 do
		local a = (i / 11) * TAU
		local lean = rng:NextNumber(0.12, 0.3)
		local top = Vector3.new(math.cos(a) * lean, 1.65 + rng:NextNumber(-0.1, 0.12), 0.1 + math.sin(a) * lean)
		local bottom = Vector3.new(math.cos(a) * 0.12, 0.3, 0.1 + math.sin(a) * 0.12)
		Build.cylinderBetween(bottom, top, 0.05, d({
			Name = "Stalk",
			Material = MAT.Grass,
			Color = Build.vary(stalkGold, rng, 0.01, 0.05, 0.06),
			Parent = model,
		}))
		local dir = (top - bottom).Unit
		Build.cylinderBetween(top, top + dir * 0.3, 0.12, goldProps({
			Name = "WheatEar",
			Color = Build.vary(rgb(226, 186, 84), rng, 0.01, 0.04, 0.05),
			Parent = model,
		}))
	end
	Build.cylinder(goldProps({
		Name = "SheafBand",
		Height = 0.12,
		Diameter = 0.42,
		CFrame = CFrame.new(base + Vector3.new(0, 0.55, 0)),
		Color = rgb(196, 150, 60),
		Parent = model,
	}))
	-- Golden apples nestled around the sheaf.
	for i = 1, 3 do
		local a = rad(200 + i * 45)
		Build.ball(goldProps({
			Name = "GoldenApple",
			Diameter = 0.3,
			CFrame = CFrame.new(math.cos(a) * 0.55, 0.72, 0.1 + math.sin(a) * 0.35),
			Color = Build.vary(rgb(228, 186, 80), rng, 0.01, 0.03, 0.04),
			Parent = model,
		}))
	end
	local sparkle = Instance.new("ParticleEmitter")
	sparkle.Name = "GoldSparkle"
	sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparkle.Rate = 3
	sparkle.Lifetime = NumberRange.new(0.8, 1.6)
	sparkle.Speed = NumberRange.new(0.2, 0.5)
	sparkle.LightEmission = 0.8
	sparkle.Color = ColorSequence.new(rgb(255, 226, 150))
	sparkle.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.12),
		NumberSequenceKeypoint.new(1, 0),
	})
	sparkle.Parent = model:FindFirstChild("SheafBand")
end

---------------------------------------------------------------------------
-- Mythic: Starfruit Ambrosia. Glowing starfruit in a crystal bowl.
---------------------------------------------------------------------------
items.food_mythic = function(model: Model, size: Vector3, rng: Random)
	local pink = rgb(255, 140, 220)
	local cyan = rgb(110, 230, 255)
	local violet = rgb(168, 120, 255)
	-- Dark velvet cushion base with a marble disc.
	Build.cylinder(d({
		Name = "Plinth",
		Height = 0.2,
		Diameter = 1.8,
		CFrame = CFrame.new(0, 0.1, 0),
		Material = MAT.Marble,
		Color = rgb(214, 208, 228),
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "Cushion",
		Height = 0.14,
		Diameter = 1.5,
		CFrame = CFrame.new(0, 0.27, 0),
		Material = MAT.Fabric,
		Color = rgb(70, 46, 100),
		Parent = model,
	}))
	-- Crystal bowl: stem, foot and a faceted glass bowl.
	Build.cylinder(d({
		Name = "BowlFoot",
		Height = 0.08,
		Diameter = 0.7,
		CFrame = CFrame.new(0, 0.38, 0),
		Material = MAT.Glass,
		Color = rgb(206, 196, 255),
		Transparency = 0.3,
		Reflectance = 0.25,
		Parent = model,
	}))
	Build.cylinder(d({
		Name = "BowlStem",
		Height = 0.3,
		Diameter = 0.18,
		CFrame = CFrame.new(0, 0.55, 0),
		Material = MAT.Glass,
		Color = rgb(206, 196, 255),
		Transparency = 0.3,
		Parent = model,
	}))
	for i = 1, 8 do
		local a = (i / 8) * TAU
		Build.part(d({
			Name = "BowlFacet",
			Size = Vector3.new(0.5, 0.42, 0.05),
			CFrame = CFrame.Angles(0, a, 0) * CFrame.new(0, 0.9, -0.55) * CFrame.Angles(rad(-28), 0, 0),
			Material = MAT.Glass,
			Color = rgb(214, 204, 255),
			Transparency = 0.35,
			Reflectance = 0.3,
			Parent = model,
		}))
	end
	Build.cylinder(d({
		Name = "BowlBase",
		Height = 0.06,
		Diameter = 0.8,
		CFrame = CFrame.new(0, 0.72, 0),
		Material = MAT.Glass,
		Color = rgb(214, 204, 255),
		Transparency = 0.3,
		Parent = model,
	}))
	-- Two glowing starfruit: five Neon fins around a glassy core.
	local function starfruit(cf: CFrame, color: Color3)
		Build.cylinder(d({
			Name = "StarCore",
			Height = 0.55,
			Diameter = 0.22,
			CFrame = cf * CFrame.Angles(0, 0, rad(90)),
			Material = MAT.Glass,
			Color = color,
			Transparency = 0.1,
			Parent = model,
		}))
		for k = 1, 5 do
			Build.part(d({
				Name = "StarFin",
				Size = Vector3.new(0.5, 0.2, 0.08),
				CFrame = cf * CFrame.Angles((k / 5) * TAU, 0, 0) * CFrame.new(0, 0.12, 0),
				Material = MAT.Neon,
				Color = color,
				Parent = model,
			}))
		end
	end
	starfruit(CFrame.new(-0.15, 1.0, 0.05) * CFrame.Angles(0, rad(25), rad(10)), rgb(255, 214, 120))
	starfruit(CFrame.new(0.2, 1.18, -0.08) * CFrame.Angles(0, rad(-40), rad(-18)), pink)
	-- A cut star slice leaning on the plinth.
	local slice = CFrame.new(0.62, 0.42, -0.5) * CFrame.Angles(rad(70), 0, 0)
	for k = 1, 5 do
		Build.part(d({
			Name = "SliceFin",
			Size = Vector3.new(0.08, 0.18, 0.06),
			CFrame = slice * CFrame.Angles(0, (k / 5) * TAU, 0) * CFrame.new(0, 0, -0.1),
			Material = MAT.Neon,
			Color = cyan,
			Parent = model,
		}))
	end
	-- Floating motes, soft light and sparkles.
	local glow = Build.ball(d({
		Name = "Mote",
		Diameter = 0.12,
		CFrame = CFrame.new(-0.5, 1.55, 0.2),
		Material = MAT.Neon,
		Color = cyan,
		Parent = model,
	}))
	Build.ball(d({
		Name = "Mote",
		Diameter = 0.09,
		CFrame = CFrame.new(0.55, 1.7, -0.1),
		Material = MAT.Neon,
		Color = violet,
		Parent = model,
	}))
	Build.light(glow, "Point", {
		Color = rgb(220, 160, 255),
		Brightness = 0.8,
		Range = 8,
		Shadows = false,
	})
	local sparkle = Instance.new("ParticleEmitter")
	sparkle.Name = "Ambrosia"
	sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparkle.Rate = 6
	sparkle.Lifetime = NumberRange.new(1, 2)
	sparkle.Speed = NumberRange.new(0.2, 0.5)
	sparkle.SpreadAngle = Vector2.new(180, 180)
	sparkle.LightEmission = 1
	sparkle.LightInfluence = 0
	sparkle.Color = ColorSequence.new(cyan, pink)
	sparkle.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.14),
		NumberSequenceKeypoint.new(1, 0),
	})
	sparkle.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.1),
		NumberSequenceKeypoint.new(1, 1),
	})
	sparkle.Parent = model:FindFirstChild("BowlBase")
end

return { items = items }
