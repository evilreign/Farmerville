-- Water-themed decorations: birdbath, pump, wishing well, rain chain, koi pond,
-- tiered fountain, rock waterfall and the Mythic moonlit spring.
-- Each builder adds parts around the origin (base at Y = 0, front facing -Z).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Build = require(ReplicatedStorage.Shared.Util.Build)

local M = Enum.Material
local rgb = Color3.fromRGB
local V3 = Vector3.new
local CF = CFrame.new
local ANG = CFrame.Angles
local rad = math.rad
local PI = math.pi
local vary = Build.vary

local SPARKLES = "rbxasset://textures/particles/sparkles_main.dds"
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"

-- Palette from docs/ART_STYLE.md plus rarity accents.
local C = {
	oak = rgb(139, 104, 72),
	timber = rgb(86, 62, 44),
	cream = rgb(236, 226, 204),
	stone = rgb(150, 144, 132),
	slate = rgb(74, 80, 88),
	shingle = rgb(112, 78, 58),
	terracotta = rgb(186, 98, 62),
	iron = rgb(46, 46, 50),
	brass = rgb(212, 168, 78),
	grass = rgb(104, 140, 60),
	leaf = rgb(62, 102, 46),
	leafLight = rgb(124, 162, 72),
	moss = rgb(88, 120, 52),
	cobble = rgb(132, 124, 112),
	lamp = rgb(255, 196, 128),
	water = rgb(64, 120, 140),
	fall = rgb(168, 214, 232),
	foam = rgb(222, 238, 242),
	marble = rgb(232, 228, 220),
	copper = rgb(184, 115, 70),
	verdigris = rgb(96, 150, 130),
	gold = rgb(222, 178, 82),
	purple = rgb(92, 54, 120),
	pink = rgb(255, 150, 210),
	cyan = rgb(110, 230, 255),
	violet = rgb(170, 120, 255),
	barnRed = rgb(142, 52, 40),
	sage = rgb(128, 150, 112),
}

local D = { decor = true }

local function merge(parent: Instance, mat: Enum.Material, color: Color3, extra: { [string]: any }?): { [string]: any }
	local p: { [string]: any } = { Parent = parent, Material = mat, Color = color }
	if extra then
		for k, v in extra do
			p[k] = v
		end
	end
	return p
end

local function blk(parent, size: Vector3, cf: CFrame, mat, color, extra: { [string]: any }?): BasePart
	local p = merge(parent, mat, color, extra)
	p.Size = size
	p.CFrame = cf
	return Build.part(p)
end

local function wdg(parent, size: Vector3, cf: CFrame, mat, color, extra: { [string]: any }?): BasePart
	local p = merge(parent, mat, color, extra)
	p.Size = size
	p.CFrame = cf
	return Build.wedge(p)
end

-- Cylinder whose axis is the CFrame's UpVector.
local function cyl(parent, height: number, diameter: number, cf: CFrame, mat, color, extra: { [string]: any }?): BasePart
	local p = merge(parent, mat, color, extra)
	p.Height = height
	p.Diameter = diameter
	p.CFrame = cf
	return Build.cylinder(p)
end

local function ball(parent, d: number, at: Vector3 | CFrame, mat, color, extra: { [string]: any }?): BasePart
	local p = merge(parent, mat, color, extra)
	p.Diameter = d
	p.CFrame = if typeof(at) == "Vector3" then CF(at) else at
	return Build.ball(p)
end

-- Round rod from a to b.
local function rod(parent, a: Vector3, b: Vector3, d: number, mat, color, extra: { [string]: any }?): BasePart
	return Build.cylinderBetween(a, b, d, merge(parent, mat, color, extra))
end

-- Square beam from a to b (w across, t thick).
local function bar(parent, a: Vector3, b: Vector3, w: number, t: number, mat, color, extra: { [string]: any }?, up: Vector3?): BasePart
	local p = merge(parent, mat, color, extra)
	p.Width = w
	p.Thickness = t
	return Build.beam(a, b, p, up)
end

-- A flat triangle a-b-c made of two wedges (thickness thick).
local function tri(parent, a: Vector3, b: Vector3, c: Vector3, thick: number, mat, color, extra: { [string]: any }?)
	local ab, ac, bc = b - a, c - a, c - b
	local abd, acd, bcd = ab:Dot(ab), ac:Dot(ac), bc:Dot(bc)
	if abd > acd and abd > bcd then
		c, a = a, c
	elseif acd > bcd and acd > abd then
		a, b = b, a
	end
	ab, ac, bc = b - a, c - a, c - b
	local right = ac:Cross(ab).Unit
	local up = bc:Cross(right).Unit
	local back = bc.Unit
	local height = math.abs(ab:Dot(up))
	local w1 = wdg(parent, V3(thick, height, math.abs(ab:Dot(back))), CFrame.fromMatrix((a + b) / 2, right, up, back), mat, color, extra)
	local w2 = wdg(parent, V3(thick, height, math.abs(ac:Dot(back))), CFrame.fromMatrix((a + c) / 2, -right, up, -back), mat, color, extra)
	return w1, w2
end

-- Small random hand-made rotation.
local function tilt(rng: Random, deg: number?): CFrame
	local d = deg or 3
	return ANG(rad(rng:NextNumber(-d, d)), rad(rng:NextNumber(-d, d)), rad(rng:NextNumber(-d, d)))
end

-- Position on a circle; theta 0 is the front (-Z), increasing clockwise seen from above.
local function polar(theta: number, r: number, y: number, center: Vector3?): Vector3
	local c = center or V3(0, 0, 0)
	return V3(c.X + r * math.sin(theta), y, c.Z - r * math.cos(theta))
end

-- CFrame at pos with -Z looking at the centre (X runs along the circle).
local function facing(pos: Vector3, center: Vector3?): CFrame
	local c = center or V3(0, 0, 0)
	return CFrame.lookAt(pos, V3(c.X, pos.Y, c.Z))
end

local function tuft(parent, pos: Vector3, rng: Random, scale: number?)
	local s = scale or 1
	for i = 1, 3 do
		local h = (0.45 + rng:NextNumber() * 0.35) * s
		wdg(
			parent,
			V3(0.05, h, 0.22 * s),
			CF(pos) * ANG(0, rad(i * 120 + rng:NextNumber(-20, 20)), 0) * ANG(rad(rng:NextNumber(-12, 12)), 0, 0) * CF(0, h / 2, 0),
			M.Grass,
			vary(C.grass, rng, 0.02, 0.1, 0.1),
			D
		)
	end
end

local function flower(parent, pos: Vector3, h: number, color: Color3, rng: Random, bloomMat: Enum.Material?, extra: { [string]: any }?)
	local top = (CF(pos) * ANG(rad(rng:NextNumber(-8, 8)), 0, rad(rng:NextNumber(-8, 8))) * CF(0, h, 0)).Position
	rod(parent, pos, top, 0.05, M.Grass, vary(C.leaf, rng), D)
	local bloomExtra = extra or D
	return ball(parent, 0.2 + rng:NextNumber() * 0.08, top, bloomMat or M.SmoothPlastic, vary(color, rng, 0.02, 0.08, 0.06), bloomExtra)
end

local function rock(parent, size: Vector3, pos: Vector3, rng: Random, color: Color3?, mat: Enum.Material?, deg: number?, extra: { [string]: any }?): BasePart
	return blk(parent, size, CF(pos) * tilt(rng, deg or 5), mat or M.Rock, vary(color or C.stone, rng, 0.02, 0.06, 0.1), extra)
end

-- A thin moss cap following a (possibly tilted) part's top face.
local function mossOn(parent, part: BasePart, rng: Random, fx: number?, fz: number?)
	local s = part.Size
	blk(
		parent,
		V3(s.X * (fx or 0.7), 0.1, s.Z * (fz or 0.6)),
		part.CFrame * CF(rng:NextNumber(-0.1, 0.1) * s.X, s.Y / 2 + 0.03, rng:NextNumber(-0.1, 0.1) * s.Z),
		M.LeafyGrass,
		vary(C.moss, rng, 0.02, 0.08, 0.1),
		D
	)
end

local function waterDisc(parent, d: number, pos: Vector3, color: Color3?): BasePart
	return cyl(parent, 0.08, d, CF(pos), M.Glass, color or C.water, { Transparency = 0.35, Reflectance = 0.15, decor = true })
end

local FALL_PROPS = { Transparency = 0.5, Reflectance = 0.1, decor = true }

type EmitterOpts = {
	texture: string?,
	rate: number?,
	life: { number },
	speed: { number },
	spread: number?,
	accel: Vector3?,
	color: Color3?,
	color2: Color3?,
	size: { number },
	trans: number?,
	emission: number?,
	influence: number?,
	dir: Enum.NormalId?,
	drag: number?,
}

local function emitter(part: BasePart, o: EmitterOpts): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Texture = o.texture or SPARKLES
	e.Rate = math.min(o.rate or 5, 18)
	e.Lifetime = NumberRange.new(o.life[1], o.life[2])
	e.Speed = NumberRange.new(o.speed[1], o.speed[2])
	e.SpreadAngle = Vector2.new(o.spread or 15, o.spread or 15)
	e.Acceleration = o.accel or V3(0, 0, 0)
	local c1 = o.color or C.cyan
	e.Color = ColorSequence.new(c1, o.color2 or c1)
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, o.size[1]), NumberSequenceKeypoint.new(1, o.size[2]) })
	local t = o.trans or 0.2
	e.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.15, t),
		NumberSequenceKeypoint.new(1, 1),
	})
	e.LightEmission = o.emission or 0.5
	e.LightInfluence = o.influence or 0.3
	e.EmissionDirection = o.dir or Enum.NormalId.Top
	e.Drag = o.drag or 0
	e.Rotation = NumberRange.new(0, 360)
	e.RotSpeed = NumberRange.new(-40, 40)
	e.Parent = part
	return e
end

local function glow(part: BasePart, color: Color3, range: number, brightness: number): Light
	return Build.light(part, "Point", { Color = color, Range = range, Brightness = brightness, Shadows = false })
end

-- An invisible anchored Seat so players can sit. The character faces the CFrame's LookVector.
local function seat(parent, size: Vector3, cf: CFrame): Seat
	local s = Instance.new("Seat")
	s.Name = "Seat"
	s.Anchored = true
	s.Size = size
	s.CFrame = cf
	s.Transparency = 1
	s.CanCollide = false
	s.CanQuery = false
	s.CanTouch = true
	s.CastShadow = false
	s.Material = M.SmoothPlastic
	s.TopSurface = Enum.SurfaceType.Smooth
	s.BottomSurface = Enum.SurfaceType.Smooth
	s.Parent = parent
	return s
end

-- A sub-model animated on the client (tag FV_Spin or FV_Bob). Set WorldPivot after adding parts.
local function animModel(parent: Instance, name: string, tag: string, attrs: { [string]: any }): Model
	local m = Build.model(name, parent)
	for k, v in attrs do
		m:SetAttribute(k, v)
	end
	m:AddTag(tag)
	return m
end

local items = {}

---------------------------------------------------------------------------
-- Stone Birdbath (Uncommon): carved limestone bowl on a fluted column, a robin.
---------------------------------------------------------------------------
items.deco_birdbath = function(model: Model, size: Vector3, rng: Random)
	local lime = rgb(198, 190, 174)
	blk(model, V3(2.4, 0.35, 2.4), CF(0, 0.175, 0) * ANG(0, rad(rng:NextNumber(-4, 4)), 0), M.Limestone, vary(lime, rng))
	blk(model, V3(1.8, 0.3, 1.8), CF(0, 0.5, 0) * ANG(0, rad(45), 0), M.Limestone, vary(lime, rng))
	cyl(model, 0.2, 1.1, CF(0, 0.75, 0), M.Limestone, vary(lime, rng), D)
	cyl(model, 2.2, 0.75, CF(0, 1.95, 0), M.Limestone, vary(lime, rng))
	for i = 1, 8 do
		local a = i / 8 * 2 * PI
		blk(model, V3(0.1, 1.9, 0.1), CF(math.cos(a) * 0.36, 1.95, math.sin(a) * 0.36) * ANG(0, -a, 0), M.Limestone, vary(lime, rng, 0.01, 0.04, 0.12), D)
	end
	cyl(model, 0.22, 1.15, CF(0, 3.11, 0), M.Limestone, vary(lime, rng), D)
	cyl(model, 0.2, 1.5, CF(0, 3.3, 0), M.Limestone, vary(lime, rng))
	cyl(model, 0.2, 2.2, CF(0, 3.48, 0), M.Limestone, vary(lime, rng))
	cyl(model, 0.25, 2.85, CF(0, 3.69, 0), M.Limestone, vary(lime, rng))
	waterDisc(model, 2.5, V3(0, 3.78, 0))
	-- moss creeping over the plinth
	for _, p in { V3(0.8, 0.37, 0.75), V3(-0.85, 0.37, -0.6), V3(0.55, 0.67, -0.55) } do
		blk(model, V3(0.6, 0.06, 0.45), CF(p) * ANG(0, rad(rng:NextNumber(0, 90)), 0), M.LeafyGrass, vary(C.moss, rng), D)
	end
	-- a little robin perched on the rim
	local bp = V3(0.9, 3.98, -0.85)
	local bf = CFrame.lookAt(bp, bp + V3(-0.9, 0, 0.85))
	ball(model, 0.34, bf, M.SmoothPlastic, rgb(122, 88, 62), D)
	ball(model, 0.22, bf * CF(0, -0.03, -0.12), M.SmoothPlastic, rgb(196, 110, 64), D)
	ball(model, 0.22, bf * CF(0, 0.16, -0.15), M.SmoothPlastic, rgb(110, 80, 58), D)
	wdg(model, V3(0.05, 0.05, 0.1), bf * CF(0, 0.15, -0.3), M.SmoothPlastic, C.brass, D)
	blk(model, V3(0.12, 0.04, 0.25), bf * CF(0, 0.06, 0.24) * ANG(rad(20), 0, 0), M.SmoothPlastic, rgb(92, 66, 48), D)
	tuft(model, V3(1.15, 0, 0.95), rng, 0.8)
	tuft(model, V3(-1.05, 0, -1.1), rng, 0.8)
end

---------------------------------------------------------------------------
-- Hand Water Pump (Common): cast iron pump on a stone pad over an oak tub.
---------------------------------------------------------------------------
items.deco_hand_pump = function(model: Model, size: Vector3, rng: Random)
	local tub = V3(0, 0, -0.75)
	cyl(model, 1.1, 2.4, CF(tub + V3(0, 0.55, 0)), M.WoodPlanks, vary(C.oak, rng))
	for i = 1, 8 do
		local a = i / 8 * 2 * PI
		blk(model, V3(0.06, 1.0, 0.06), CF(tub + V3(math.cos(a) * 1.2, 0.55, math.sin(a) * 1.2)) * ANG(0, -a, 0), M.Wood, vary(C.timber, rng), D)
	end
	cyl(model, 0.1, 2.46, CF(tub + V3(0, 0.25, 0)), M.CorrodedMetal, vary(C.iron, rng), D)
	cyl(model, 0.1, 2.46, CF(tub + V3(0, 0.9, 0)), M.CorrodedMetal, vary(C.iron, rng), D)
	cyl(model, 0.06, 2.42, CF(tub + V3(0, 1.08, 0)), M.Wood, vary(C.timber, rng), D)
	waterDisc(model, 2.2, tub + V3(0, 1.02, 0))
	-- stone pad
	blk(model, V3(2.6, 0.3, 1.4), CF(0, 0.15, 1.2) * ANG(0, rad(rng:NextNumber(-3, 3)), 0), M.Granite, vary(C.stone, rng))
	blk(model, V3(1.0, 0.06, 0.7), CF(-0.7, 0.32, 1.35) * ANG(0, rad(12), 0), M.LeafyGrass, vary(C.moss, rng), D)
	-- pump
	local px = 1.25
	cyl(model, 0.2, 0.85, CF(0, 0.4, px), M.CorrodedMetal, vary(C.iron, rng))
	cyl(model, 2.6, 0.55, CF(0, 1.6, px), M.CorrodedMetal, vary(C.iron, rng))
	cyl(model, 0.12, 0.66, CF(0, 1.2, px), M.Metal, vary(C.iron, rng), D)
	cyl(model, 0.2, 0.7, CF(0, 2.95, px), M.CorrodedMetal, vary(C.iron, rng), D)
	ball(model, 0.5, V3(0, 3.12, px), M.CorrodedMetal, vary(C.iron, rng), D)
	bar(model, V3(0, 2.4, 1.0), V3(0, 2.3, -0.05), 0.24, 0.22, M.CorrodedMetal, vary(C.iron, rng), D)
	blk(model, V3(0.24, 0.2, 0.2), CF(0, 2.18, -0.05), M.CorrodedMetal, vary(C.iron, rng), D)
	-- handle
	rod(model, V3(0, 3.1, 1.4), V3(0, 4.35, 1.92), 0.12, M.Metal, vary(C.iron, rng), D)
	ball(model, 0.22, V3(0, 4.4, 1.92), M.Wood, vary(C.timber, rng), D)
	blk(model, V3(0.16, 0.4, 0.2), CF(0, 3.2, 1.55), M.Metal, vary(C.iron, rng), D)
	-- trickle
	rod(model, V3(0, 2.1, -0.05), V3(0, 1.04, -0.05), 0.1, M.Glass, C.fall, FALL_PROPS)
	cyl(model, 0.03, 0.45, CF(0, 1.07, -0.05), M.SmoothPlastic, C.foam, { Transparency = 0.5, decor = true })
	tuft(model, V3(1.3, 0, 0.2), rng, 0.8)
	tuft(model, V3(-1.35, 0, 0.4), rng, 0.9)
	tuft(model, V3(-1.1, 0.3, 1.7), rng, 0.6)
end

---------------------------------------------------------------------------
-- Wishing Well (Uncommon): fieldstone well, timber posts, shingled roof, bucket.
---------------------------------------------------------------------------
items.deco_wishing_well = function(model: Model, size: Vector3, rng: Random)
	local green = rgb(84, 116, 80)
	cyl(model, 0.1, 6.8, CF(0, 0.05, 0), M.Ground, vary(rgb(104, 86, 64), rng), D)
	-- two courses of stones
	for course = 0, 1 do
		for i = 1, 8 do
			local a = (i + course * 0.5) / 8 * 2 * PI
			local p = polar(a, 2.7, 0.43 + course * 0.85)
			local s = rock(model, V3(2.0, 0.82, 0.75), p, rng, C.stone, if i % 3 == 0 then M.Slate else M.Cobblestone, 2)
			s.CFrame = facing(p) * tilt(rng, 2)
			if (i + course) % 4 == 0 then
				blk(model, V3(0.9, 0.3, 0.06), s.CFrame * CF(0, -0.15, 0.4), M.LeafyGrass, vary(C.moss, rng), D)
			end
		end
	end
	-- cap stones
	for i = 1, 8 do
		local a = (i + 0.25) / 8 * 2 * PI
		local p = polar(a, 2.75, 1.86)
		blk(model, V3(2.15, 0.28, 0.95), facing(p) * tilt(rng, 1.5), M.Granite, vary(rgb(162, 156, 144), rng))
	end
	cyl(model, 1.2, 4.6, CF(0, 0.6, 0), M.Slate, rgb(44, 48, 50), D)
	waterDisc(model, 4.5, V3(0, 1.24, 0), rgb(42, 84, 96))
	-- posts and windlass
	for _, x in { -2.75, 2.75 } do
		blk(model, V3(0.5, 6.0, 0.5), CF(x, 4.7, 0) * tilt(rng, 1), M.Wood, vary(C.oak, rng))
		bar(model, V3(x, 7.85, -3.1), V3(x, 10.4, 0), 0.3, 0.3, M.Wood, vary(C.timber, rng), D)
		bar(model, V3(x, 7.85, 3.1), V3(x, 10.4, 0), 0.3, 0.3, M.Wood, vary(C.timber, rng), D)
		blk(model, V3(0.3, 0.3, 6.3), CF(x, 7.8, 0), M.Wood, vary(C.timber, rng), D)
	end
	rod(model, V3(-2.5, 5.6, 0), V3(2.5, 5.6, 0), 0.45, M.Wood, vary(C.oak, rng))
	rod(model, V3(-0.7, 5.6, 0), V3(0.7, 5.6, 0), 0.62, M.Fabric, vary(rgb(176, 150, 110), rng), D)
	rod(model, V3(3.0, 5.6, 0), V3(3.15, 5.0, 0), 0.12, M.CorrodedMetal, C.iron, D)
	rod(model, V3(3.15, 5.0, 0), V3(3.45, 5.0, 0), 0.16, M.Wood, C.timber, D)
	rod(model, V3(0, 5.3, 0), V3(0, 3.45, 0), 0.08, M.Fabric, rgb(176, 150, 110), D)
	-- bucket
	cyl(model, 0.75, 0.8, CF(0, 3.0, 0), M.WoodPlanks, vary(C.oak, rng), D)
	cyl(model, 0.08, 0.84, CF(0, 3.15, 0), M.CorrodedMetal, C.iron, D)
	rod(model, V3(-0.4, 3.35, 0), V3(0.4, 3.35, 0), 0.06, M.CorrodedMetal, C.iron, D)
	-- roof: ridge at 10.5, eaves at 7.9
	local rise, run = 2.6, 3.25
	local a = math.atan2(rise, run)
	local slope = math.sqrt(rise * rise + run * run)
	for _, side in { -1, 1 } do
		local eave = V3(0, 7.9, side * run)
		local u = V3(0, rise, -side * run).Unit
		local n = V3(0, math.cos(a), side * math.sin(a))
		local ang = ANG(side * a, 0, 0)
		for row = 0, 2 do
			local s = 0.7 + row * 1.35
			local center = eave + u * s * (slope / 4.16) + n * (0.12 + row * 0.05)
			blk(model, V3(6.7, 0.22, 1.62), CF(center) * ang, M.RoofShingles, vary(C.shingle, rng, 0.015, 0.06, 0.1))
		end
		blk(model, V3(6.8, 0.28, 0.12), CF(0, 7.82, side * 3.3), M.Wood, vary(green, rng))
	end
	blk(model, V3(6.9, 0.4, 0.4), CF(0, 10.52, 0) * ANG(rad(45), 0, 0), M.Wood, vary(C.timber, rng), D)
	tuft(model, V3(2.6, 0, -2.6), rng)
end

---------------------------------------------------------------------------
-- Rain Chain Basin (Uncommon): copper cups chiming down into a copper bowl.
---------------------------------------------------------------------------
items.deco_rain_chain = function(model: Model, size: Vector3, rng: Random)
	local bz = -0.35
	cyl(model, 0.4, 2.0, CF(0, 0.2, bz), M.Granite, vary(C.stone, rng))
	cyl(model, 0.5, 2.6, CF(0, 0.65, bz), M.Metal, vary(C.copper, rng))
	cyl(model, 0.1, 2.75, CF(0, 0.92, bz), M.Metal, vary(rgb(160, 98, 60), rng), D)
	waterDisc(model, 2.4, V3(0, 0.9, bz))
	for i = 1, 3 do
		local a = i * 2.1
		blk(model, V3(0.4, 0.25, 0.05), CF(math.cos(a) * 1.29, 0.6, bz + math.sin(a) * 1.29) * ANG(0, -a + PI / 2, 0), M.Metal, vary(C.verdigris, rng), D)
	end
	for i = 1, 3 do
		ball(model, 0.25, V3(rng:NextNumber(-0.6, 0.6), 0.8, bz + rng:NextNumber(-0.6, 0.6)), M.Pebble, vary(rgb(170, 160, 146), rng), D)
	end
	-- post, arm and brace
	blk(model, V3(0.7, 0.35, 0.7), CF(0, 0.175, 1.15), M.Cobblestone, vary(C.stone, rng))
	blk(model, V3(0.4, 8.7, 0.4), CF(0, 4.55, 1.15) * tilt(rng, 0.6), M.Wood, vary(C.timber, rng))
	blk(model, V3(0.5, 0.12, 0.5), CF(0, 8.95, 1.15), M.Metal, vary(C.copper, rng), D)
	ball(model, 0.28, V3(0, 9.1, 1.15), M.Metal, vary(C.verdigris, rng), D)
	bar(model, V3(0, 8.55, 1.35), V3(0, 8.55, -0.6), 0.3, 0.3, M.Wood, vary(C.timber, rng))
	bar(model, V3(0, 7.3, 1.0), V3(0, 8.45, 0.25), 0.16, 0.16, M.Wood, vary(rgb(84, 116, 80), rng), D)
	cyl(model, 0.35, 0.6, CF(0, 8.22, bz), M.Metal, vary(C.copper, rng), D)
	-- chain of cups
	rod(model, V3(0, 8.05, bz), V3(0, 1.1, bz), 0.06, M.Metal, rgb(140, 86, 54), D)
	rod(model, V3(0, 8.0, bz), V3(0, 0.92, bz), 0.15, M.Glass, C.fall, FALL_PROPS)
	for i = 0, 7 do
		local y = 7.7 - i * 0.85
		local col = if rng:NextNumber() < 0.3 then C.verdigris else C.copper
		cyl(model, 0.35, 0.5, CF(0, y, bz) * ANG(0, rad(i * 25), 0), M.Metal, vary(col, rng, 0.02, 0.08, 0.1), D)
		cyl(model, 0.06, 0.56, CF(0, y + 0.18, bz), M.Metal, vary(C.copper, rng), D)
	end
	tuft(model, V3(1.1, 0, 0.9), rng, 0.8)
	tuft(model, V3(-1.15, 0, 0.8), rng, 0.8)
	flower(model, V3(0.9, 0, -1.3), 0.6, rgb(150, 120, 200), rng)
	flower(model, V3(-1.0, 0, -1.2), 0.5, rgb(240, 220, 120), rng)
end

---------------------------------------------------------------------------
-- Koi Pond (Rare): stone ring, lily pads, slowly circling koi, a rockery.
---------------------------------------------------------------------------
items.deco_koi_pond = function(model: Model, size: Vector3, rng: Random)
	local pc = V3(-1.5, 0, 0)
	cyl(model, 0.1, 8.6, CF(pc + V3(0, 0.05, 0)), M.Pebble, vary(rgb(84, 92, 80), rng), D)
	waterDisc(model, 8.5, pc + V3(0, 0.7, 0))
	local slateBlue = rgb(110, 118, 128)
	for i = 1, 20 do
		local a = i / 20 * 2 * PI + rng:NextNumber(-0.05, 0.05)
		local big = i % 2 == 0
		local s = if big then V3(1.45, 0.85, 1.1) else V3(1.2, 0.65, 0.95)
		local p = polar(a, 4.3 + rng:NextNumber(-0.08, 0.08), s.Y / 2 - 0.04, pc)
		local mat = if i % 3 == 0 then M.Slate elseif i % 3 == 1 then M.Granite else M.Rock
		local col = if i % 3 == 0 then slateBlue else C.stone
		local st = blk(model, s, facing(p, pc) * tilt(rng, 4), mat, vary(col, rng, 0.02, 0.06, 0.1))
		if i % 4 == 0 then
			mossOn(model, st, rng)
		end
	end
	-- koi circling the pond
	local koiModel = animModel(model, "Koi", "FV_Spin", { SpinAxis = V3(0, 1, 0), SpinSpeed = 10 })
	local koiColors = {
		{ rgb(232, 118, 40), rgb(238, 232, 222) },
		{ rgb(238, 232, 222), rgb(220, 80, 40) },
		{ rgb(240, 180, 70), rgb(238, 232, 222) },
		{ rgb(226, 92, 46), rgb(40, 40, 44) },
	}
	for i, radius in { 1.6, 2.5, 3.1, 2.0 } do
		local a = i * 1.7
		local p = V3(pc.X + math.cos(a) * radius, 0.42 + i * 0.03, math.sin(a) * radius)
		local t = V3(math.sin(a), 0, -math.cos(a))
		local f = CFrame.lookAt(p, p + t)
		local cols = koiColors[i]
		rod(koiModel, (f * CF(0, 0, 0.3)).Position, (f * CF(0, 0, -0.3)).Position, 0.28, M.SmoothPlastic, cols[1], D)
		ball(koiModel, 0.28, f * CF(0, 0, -0.32), M.SmoothPlastic, cols[1], D)
		wdg(koiModel, V3(0.04, 0.26, 0.3), f * CF(0, 0, 0.55), M.SmoothPlastic, cols[1], { Transparency = 0.15, decor = true })
		blk(koiModel, V3(0.16, 0.06, 0.26), f * CF(0, 0.12, -0.05), M.SmoothPlastic, cols[2], D)
	end
	koiModel.WorldPivot = CF(pc + V3(0, 0.45, 0))
	-- lily pads and lotus
	local padSpots = { V3(-3.6, 0, -1.8), V3(-2.4, 0, 2.6), V3(0.6, 0, 1.9), V3(-0.4, 0, -2.9), V3(-4.4, 0, 1.0) }
	for i, sp in padSpots do
		cyl(model, 0.04, 0.9 + rng:NextNumber() * 0.4, CF(sp + V3(0, 0.76, 0)) * ANG(0, rng:NextNumber(0, 6), 0), M.SmoothPlastic, vary(rgb(78, 128, 60), rng), D)
		if i <= 2 then
			local lc = sp + V3(0.1, 0.82, 0.1)
			ball(model, 0.18, lc, M.SmoothPlastic, rgb(240, 210, 110), D)
			for k = 1, 4 do
				wdg(model, V3(0.12, 0.2, 0.22), CF(lc) * ANG(0, k * PI / 2, 0) * CF(0, 0.02, 0.14), M.SmoothPlastic, vary(rgb(240, 170, 192), rng), D)
			end
		end
	end
	-- rockery on the right
	local b1 = rock(model, V3(1.8, 1.2, 1.5), V3(4.7, 0.55, 1.6), rng, C.stone, M.Rock, 8)
	rock(model, V3(1.3, 0.9, 1.2), V3(5.7, 0.4, 0.3), rng, slateBlue, M.Slate, 8)
	local b3 = rock(model, V3(1.0, 0.7, 0.9), V3(4.5, 0.32, -0.7), rng, C.stone, M.Granite, 8)
	mossOn(model, b1, rng)
	mossOn(model, b3, rng)
	-- bamboo spout trickling into the pond
	local bamboo = rgb(176, 170, 104)
	cyl(model, 1.8, 0.22, CF(4.0, 0.9, -2.2), M.Wood, vary(bamboo, rng))
	cyl(model, 0.06, 0.26, CF(4.0, 1.2, -2.2), M.Wood, vary(rgb(150, 140, 84), rng), D)
	rod(model, V3(4.1, 1.62, -2.2), V3(2.45, 1.3, -1.9), 0.16, M.Wood, vary(bamboo, rng), D)
	rod(model, V3(2.45, 1.26, -1.9), V3(2.45, 0.72, -1.9), 0.07, M.Glass, C.fall, FALL_PROPS)
	-- cattails and irises
	for i = 1, 4 do
		local base = V3(3.4 + rng:NextNumber(-0.4, 0.5), 0, 2.9 + rng:NextNumber(-0.4, 0.5))
		local h = 1.5 + rng:NextNumber() * 0.4
		local top = (CF(base) * ANG(rad(rng:NextNumber(-6, 6)), 0, rad(rng:NextNumber(-6, 6))) * CF(0, h, 0)).Position
		rod(model, base, top, 0.06, M.Grass, vary(C.leaf, rng), D)
		cyl(model, 0.35, 0.15, CF(top - V3(0, 0.2, 0)), M.Fabric, vary(rgb(110, 74, 48), rng), D)
	end
	for i = 1, 2 do
		local base = V3(5.8 + i * 0.4, 0, -1.6 - i * 0.5)
		flower(model, base, 1.0, rgb(120, 100, 200), rng)
		wdg(model, V3(0.05, 1.0, 0.2), CF(base + V3(0.1, 0.5, 0)) * ANG(0, rad(30 * i), rad(8)), M.Grass, vary(C.leafLight, rng), D)
		wdg(model, V3(0.05, 0.8, 0.2), CF(base + V3(-0.1, 0.4, 0.05)) * ANG(0, rad(-40 * i), rad(-10)), M.Grass, vary(C.leafLight, rng), D)
	end
	tuft(model, V3(6.2, 0, 2.6), rng, 0.8)
end

---------------------------------------------------------------------------
-- Tiered Fountain (Epic): octagonal marble basin, three tiers of falling water.
---------------------------------------------------------------------------
items.deco_tiered_fountain = function(model: Model, size: Vector3, rng: Random)
	local marble = C.marble
	cyl(model, 0.15, 10, CF(0, 0.075, 0), M.Cobblestone, vary(C.cobble, rng), D)
	for k = 0, 7 do
		local th = k * PI / 4
		local p = polar(th, 4.35, 0.75)
		local f = facing(p)
		blk(model, V3(3.62, 1.2, 0.6), f, M.Marble, vary(marble, rng, 0.01, 0.03, 0.05))
		blk(model, V3(3.85, 0.18, 0.85), f * CF(0, 0.69, 0), M.Marble, vary(rgb(240, 236, 228), rng, 0.01, 0.02, 0.04), D)
		blk(model, V3(2.4, 0.5, 0.05), f * CF(0, -0.05, 0.31), M.CeramicTiles, vary(C.purple, rng, 0.01, 0.05, 0.08), D)
		local cp = polar(th + PI / 8, 4.71, 0.8)
		blk(model, V3(0.72, 1.6, 0.72), facing(cp), M.Marble, vary(marble, rng, 0.01, 0.03, 0.05))
		ball(model, 0.45, cp + V3(0, 0.98, 0), M.Marble, vary(marble, rng), D)
	end
	cyl(model, 0.1, 8.3, CF(0, 0.2, 0), M.CeramicTiles, vary(rgb(70, 110, 118), rng), D)
	local basinWater = waterDisc(model, 8.4, V3(0, 1.0, 0))
	-- pedestal
	cyl(model, 0.5, 2.4, CF(0, 0.45, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.3, 1.6, CF(0, 0.85, 0), M.Marble, vary(marble, rng))
	cyl(model, 2.4, 1.1, CF(0, 2.2, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.15, 1.35, CF(0, 1.3, 0), M.Marble, vary(C.purple, rng, 0.01, 0.04, 0.06), D)
	cyl(model, 0.15, 1.35, CF(0, 3.3, 0), M.Marble, vary(marble, rng), D)
	-- tier 1
	cyl(model, 0.3, 2.6, CF(0, 3.55, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.3, 4.0, CF(0, 3.8, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.35, 5.2, CF(0, 4.1, 0), M.Marble, vary(marble, rng))
	local w1 = waterDisc(model, 4.8, V3(0, 4.25, 0))
	for i = 1, 10 do
		local a = i / 10 * 2 * PI
		ball(model, 0.32, V3(math.cos(a) * 2.6, 4.0, math.sin(a) * 2.6), M.Marble, vary(marble, rng), D)
	end
	-- tier 2
	cyl(model, 1.7, 0.8, CF(0, 5.1, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.12, 1.0, CF(0, 4.9, 0), M.Marble, vary(C.purple, rng, 0.01, 0.04, 0.06), D)
	cyl(model, 0.25, 1.8, CF(0, 6.05, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.25, 2.7, CF(0, 6.25, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.3, 3.4, CF(0, 6.5, 0), M.Marble, vary(marble, rng))
	waterDisc(model, 3.1, V3(0, 6.62, 0))
	-- tier 3
	cyl(model, 1.2, 0.55, CF(0, 7.25, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.2, 1.2, CF(0, 7.95, 0), M.Marble, vary(marble, rng))
	cyl(model, 0.25, 2.0, CF(0, 8.15, 0), M.Marble, vary(marble, rng))
	waterDisc(model, 1.75, V3(0, 8.26, 0))
	-- pinecone finial
	cyl(model, 0.6, 0.4, CF(0, 8.55, 0), M.Marble, vary(marble, rng), D)
	ball(model, 0.55, V3(0, 8.95, 0), M.Marble, vary(marble, rng), D)
	cyl(model, 0.3, 0.35, CF(0, 9.3, 0), M.Marble, vary(C.purple, rng, 0.01, 0.04, 0.06), D)
	local top = ball(model, 0.3, V3(0, 9.55, 0), M.Marble, vary(marble, rng), D)
	-- falling water curtains
	local function curtain(n: number, r: number, yTop: number, yBottom: number, w: number)
		local h = yTop - yBottom
		for i = 1, n do
			local a = (i + 0.5) / n * 2 * PI
			local p = V3(math.cos(a) * r, yBottom + h / 2, math.sin(a) * r)
			blk(model, V3(w, h, 0.06), facing(p), M.Glass, vary(C.fall, rng, 0.01, 0.05, 0.04), FALL_PROPS)
		end
	end
	curtain(12, 2.63, 4.0, 1.0, 0.34)
	curtain(8, 1.72, 6.4, 4.25, 0.3)
	curtain(6, 1.02, 8.1, 6.62, 0.26)
	cyl(model, 0.02, 5.8, CF(0, 1.05, 0), M.SmoothPlastic, C.foam, { Transparency = 0.75, decor = true })
	for i = 1, 3 do
		local p = polar(i * 2.1, 3.4, 1.06)
		cyl(model, 0.04, 0.9, CF(p) * ANG(0, i, 0), M.SmoothPlastic, vary(rgb(78, 128, 60), rng), D)
	end
	local lp = polar(2.1, 3.4, 1.12)
	ball(model, 0.22, lp, M.SmoothPlastic, rgb(240, 170, 192), D)
	-- spray from the top and mist on the basin
	emitter(top, {
		rate = 14,
		life = { 0.7, 1.1 },
		speed = { 3.5, 5 },
		spread = 18,
		accel = V3(0, -12, 0),
		color = rgb(200, 236, 248),
		size = { 0.25, 0.05 },
		trans = 0.2,
		emission = 0.4,
	})
	emitter(w1, {
		rate = 8,
		life = { 0.8, 1.4 },
		speed = { 0.5, 1.4 },
		spread = 30,
		accel = V3(0, -1, 0),
		color = rgb(210, 240, 250),
		size = { 0.3, 0.1 },
		trans = 0.4,
		emission = 0.3,
	})
	glow(basinWater, rgb(190, 230, 255), 12, 0.6)
end

---------------------------------------------------------------------------
-- Rock Waterfall (Legendary): mossy cliff, two-stage cascade, marble & gold pool.
---------------------------------------------------------------------------
items.deco_waterfall = function(model: Model, size: Vector3, rng: Random)
	local pc = V3(0, 0, -1.0)
	cyl(model, 0.1, 9.2, CF(pc + V3(0, 0.05, 0)), M.Pebble, vary(rgb(78, 86, 80), rng), D)
	local pool = waterDisc(model, 9.0, pc + V3(0, 0.75, 0))
	-- marble coping with gold inlay across the front
	for i = 0, 6 do
		local th = rad(-75 + i * 25)
		local p = polar(th, 4.6, 0.35, pc)
		local f = facing(p, pc)
		blk(model, V3(2.05, 0.7, 1.0), f * ANG(0, 0, rad(rng:NextNumber(-0.5, 0.5))), M.Marble, vary(C.marble, rng, 0.01, 0.03, 0.04))
		blk(model, V3(2.05, 0.06, 0.14), f * CF(0, 0.37, 0.38), M.Metal, vary(C.gold, rng, 0.01, 0.04, 0.04), { Reflectance = 0.2, decor = true })
	end
	for _, deg in { 100, 125, 150, -100, -125, -150 } do
		local p = polar(rad(deg), 4.8, 0.45, pc)
		local r = rock(model, V3(1.9, 0.95, 1.3), p, rng, C.stone, M.Rock, 6)
		if deg % 50 == 0 then
			mossOn(model, r, rng)
		end
	end
	-- the cliff
	local rocks = {
		{ -4.5, 2.5, 4.0, 4.5, 5, 3.5 },
		{ 4.5, 2.5, 4.0, 4.5, 5, 3.5 },
		{ 0, 3.5, 4.4, 4, 7, 3 },
		{ -3.8, 7.0, 4.2, 4, 4.5, 3.2 },
		{ 3.8, 6.8, 4.0, 4, 4.2, 3.4 },
		{ 0, 9.5, 4.3, 3.6, 5, 3 },
		{ -2.6, 11.0, 3.8, 3, 3.6, 2.8 },
		{ 2.6, 10.8, 3.9, 3.2, 3.4, 2.8 },
		{ 0, 12.8, 3.8, 3.2, 1.8, 2.6 },
		{ -3.2, 1.6, 1.6, 3.2, 3.2, 2.6 },
		{ 3.4, 1.4, 1.8, 3.0, 2.8, 2.8 },
		{ -5.4, 1.2, 0.8, 2.0, 2.4, 2.2 },
		{ 5.4, 1.0, 0.6, 2.0, 2.0, 2.0 },
		{ -2.4, 4.8, 2.4, 2.6, 3, 2.4 },
		{ 2.5, 4.6, 2.4, 2.8, 2.6, 2.4 },
		{ -1.9, 8.6, 2.6, 2.2, 2.6, 2.0 },
		{ 2.0, 8.4, 2.6, 2.2, 2.4, 2.0 },
		{ 0, 7.2, 1.4, 2.8, 1.0, 2.2 },
		{ 0, 11.6, 2.8, 2.2, 0.8, 1.8 },
	}
	local mats = { M.Rock, M.Slate, M.Basalt, M.Rock }
	local rockCols = { C.stone, rgb(120, 122, 118), rgb(108, 104, 98), rgb(138, 130, 116) }
	for i, r in rocks do
		local isChannel = i >= 18
		local part = rock(model, V3(r[4], r[5], r[6]), V3(r[1], r[2], r[3]), rng, rockCols[i % 4 + 1], mats[i % 4 + 1], if isChannel then 1.5 else 5)
		if not isChannel and i ~= 3 and i ~= 6 then
			mossOn(model, part, rng, 0.75, 0.65)
		end
	end
	-- cascade
	waterDisc(model, 2.4, V3(0, 7.76, 1.4))
	bar(model, V3(0, 12.0, 1.95), V3(0, 7.75, 1.55), 1.6, 0.12, M.Glass, C.fall, FALL_PROPS)
	bar(model, V3(0, 12.0, 1.85), V3(0, 7.75, 1.45), 1.0, 0.06, M.Glass, rgb(200, 232, 244), { Transparency = 0.6, decor = true })
	bar(model, V3(0, 7.62, 0.3), V3(0, 0.8, -0.25), 2.2, 0.12, M.Glass, C.fall, FALL_PROPS)
	bar(model, V3(0, 7.62, 0.2), V3(0, 0.8, -0.35), 1.4, 0.06, M.Glass, rgb(200, 232, 244), { Transparency = 0.6, decor = true })
	local foamProps = { Transparency = 0.3, decor = true }
	blk(model, V3(1.8, 0.14, 0.4), CF(0, 12.02, 1.95), M.SmoothPlastic, C.foam, foamProps)
	blk(model, V3(2.4, 0.14, 0.4), CF(0, 7.68, 0.4), M.SmoothPlastic, C.foam, foamProps)
	for i, off in { V3(-0.6, 0, -0.4), V3(0.6, 0, -0.2), V3(0, 0, -0.9) } do
		cyl(model, 0.1, 1.0 + i * 0.2, CF(V3(0, 0.82, -0.3) + off), M.SmoothPlastic, C.foam, { Transparency = 0.35 + i * 0.1, decor = true })
	end
	local splash = blk(model, V3(2.0, 0.2, 0.6), CF(0, 0.9, -0.4), M.SmoothPlastic, C.foam, { Transparency = 1, decor = true })
	emitter(splash, {
		rate = 16,
		life = { 0.6, 1.2 },
		speed = { 3, 5.5 },
		spread = 40,
		accel = V3(0, -10, 0),
		color = rgb(200, 236, 248),
		size = { 0.35, 0.05 },
		trans = 0.2,
		emission = 0.4,
	})
	emitter(splash, {
		texture = SMOKE,
		rate = 5,
		life = { 2.5, 4 },
		speed = { 0.4, 1 },
		spread = 50,
		color = rgb(220, 240, 248),
		size = { 1.5, 4 },
		trans = 0.82,
		emission = 0.2,
		influence = 0.8,
	})
	glow(pool, rgb(170, 230, 255), 14, 0.7)
	-- ferns
	local function fern(pos: Vector3, scale: number)
		for k = 1, 5 do
			local yaw = k * 72 + rng:NextNumber(-15, 15)
			blk(model, V3(0.35 * scale, 0.04, 1.3 * scale), CF(pos) * ANG(0, rad(yaw), 0) * ANG(rad(25), 0, 0) * CF(0, 0, -0.6 * scale), M.LeafyGrass, vary(C.leafLight, rng, 0.02, 0.08, 0.1), D)
		end
	end
	fern(V3(-5.4, 2.4, 0.6), 1)
	fern(V3(5.3, 2.0, 0.5), 0.9)
	fern(V3(-2.6, 6.3, 2.0), 0.8)
	fern(V3(2.7, 5.9, 2.0), 0.8)
	-- flowers on the ledges
	local flowerCols = { rgb(240, 236, 226), rgb(236, 160, 190), rgb(240, 214, 110), rgb(180, 150, 220) }
	for i, p in { V3(-3.2, 3.2, 1.0), V3(3.4, 2.8, 1.2), V3(-1.9, 9.9, 2.2), V3(2.0, 9.6, 2.2), V3(-3.8, 9.25, 3.2), V3(3.8, 8.9, 3.0), V3(-5.0, 2.4, 1.2), V3(4.9, 2.0, 0.2) } do
		flower(model, p, 0.5, flowerCols[i % 4 + 1], rng)
	end
	-- hanging vines on the rock faces
	for _, v in { { -1.4, 8.6, 1.55, 2.0 }, { 1.5, 8.2, 1.55, 1.6 }, { -1.5, 4.2, 1.15, 1.8 }, { 1.6, 4.0, 1.15, 1.5 }, { -4.6, 6.4, 2.55, 1.8 }, { 4.6, 6.2, 2.25, 1.4 } } do
		blk(model, V3(0.14, v[4], 0.05), CF(v[1], v[2], v[3]) * ANG(0, 0, rad(rng:NextNumber(-6, 6))), M.LeafyGrass, vary(C.leaf, rng, 0.02, 0.08, 0.1), D)
	end
	-- shrubs on top
	for _, b in { { -3.0, 13.1, 3.6, 1.4 }, { -2.2, 13.0, 3.9, 1.2 }, { -2.7, 13.5, 3.8, 1.0 }, { 2.9, 12.8, 3.8, 1.3 }, { 3.6, 12.6, 3.6, 1.0 } } do
		ball(model, b[4], V3(b[1], b[2], b[3]), M.LeafyGrass, vary(C.leaf, rng, 0.02, 0.08, 0.12), D)
	end
	for _, sp in { V3(-2.2, 0, -3.4), V3(2.4, 0, -2.6), V3(1.0, 0, -4.2) } do
		cyl(model, 0.04, 1.0, CF(sp + V3(0, 0.8, 0)) * ANG(0, rng:NextNumber(0, 6), 0), M.SmoothPlastic, vary(rgb(78, 128, 60), rng), D)
	end
end

---------------------------------------------------------------------------
-- Moonlit Spring (Mythic): silver-rimmed pool glowing from below, floating
-- motes and a slowly turning crescent moon.
---------------------------------------------------------------------------
items.deco_moonwell = function(model: Model, size: Vector3, rng: Random)
	local pale = rgb(220, 222, 232)
	cyl(model, 0.35, 11.6, CF(0, 0.175, 0), M.Marble, vary(pale, rng, 0.01, 0.02, 0.04))
	cyl(model, 0.35, 10.4, CF(0, 0.525, 0), M.Marble, vary(pale, rng, 0.01, 0.02, 0.04))
	for i = 1, 8 do
		local p = polar(i / 8 * 2 * PI + 0.2, 5.5, 0.37)
		blk(model, V3(0.35, 0.04, 0.12), facing(p), M.Neon, if i % 2 == 0 then C.cyan else C.violet, { Transparency = 0.2, decor = true })
	end
	for i = 1, 16 do
		local a = i / 16 * 2 * PI
		blk(model, V3(1.84, 0.7, 0.6), facing(polar(a, 4.5, 1.05)), M.Marble, vary(rgb(226, 228, 236), rng, 0.01, 0.02, 0.04))
		blk(model, V3(1.95, 0.16, 0.8), facing(polar(a, 4.55, 1.48)), M.Metal, vary(rgb(200, 206, 216), rng, 0.01, 0.02, 0.04), { Reflectance = 0.25, decor = true })
	end
	local gemCols = { C.cyan, C.violet, C.pink }
	for i = 1, 8 do
		local p = polar((i + 0.5) / 8 * 2 * PI, 4.55, 1.62)
		blk(model, V3(0.22, 0.22, 0.22), facing(p) * ANG(rad(45), 0, rad(45)), M.Neon, gemCols[i % 3 + 1], D)
	end
	local underglow = cyl(model, 0.06, 8.4, CF(0, 0.75, 0), M.Neon, rgb(90, 220, 255), { Transparency = 0.25, decor = true })
	local water = waterDisc(model, 8.6, V3(0, 1.25, 0), rgb(80, 150, 170))
	-- glowing lotus
	for i = 1, 3 do
		local lc = polar(i * 2.2 + 0.4, 2.4 + i * 0.3, 1.3)
		cyl(model, 0.04, 0.9, CF(lc) * ANG(0, i, 0), M.SmoothPlastic, vary(rgb(70, 120, 90), rng), D)
		ball(model, 0.2, lc + V3(0, 0.12, 0), M.Neon, C.pink, D)
		for k = 1, 4 do
			wdg(model, V3(0.14, 0.24, 0.26), CF(lc + V3(0, 0.12, 0)) * ANG(0, k * PI / 2 + i, 0) * CF(0, 0.02, 0.16), M.Glass, rgb(255, 170, 220), { Transparency = 0.2, decor = true })
		end
	end
	-- crystal clusters
	for k = 0, 3 do
		local c = polar(PI / 4 + k * PI / 2, 5.0, 0.7)
		local col = if k % 2 == 0 then C.violet else C.cyan
		for j, h in { 1.6, 1.1, 0.8 } do
			local off = V3((j - 2) * 0.35, 0, (j % 2) * 0.25)
			local f = CF(c + off) * ANG(rad(rng:NextNumber(-14, 14)), rad(45 + j * 20), rad(rng:NextNumber(-14, 14))) * CF(0, h / 2, 0)
			blk(model, V3(0.45, h, 0.45), f, M.Glass, vary(col, rng, 0.02, 0.05, 0.05), { Transparency = 0.25, Reflectance = 0.2, decor = true })
			if j == 1 then
				blk(model, V3(0.15, h * 0.8, 0.15), f, M.Neon, col, D)
			end
		end
	end
	-- moonflowers around the rim
	for i = 1, 8 do
		local p = polar(i / 8 * 2 * PI + rng:NextNumber(-0.2, 0.2), 5.1 + rng:NextNumber(-0.15, 0.2), 0.7)
		flower(model, p, 0.6 + rng:NextNumber() * 0.3, if i % 2 == 0 then rgb(200, 240, 255) else rgb(255, 200, 236), rng, M.Neon)
	end
	for i = 1, 4 do
		tuft(model, polar(i * PI / 2, 5.4, 0.7), rng, 0.7)
	end
	-- floating motes
	local motes = animModel(model, "Motes", "FV_Bob", { BobHeight = 0.6, BobPeriod = 4 })
	local moteCols = { C.cyan, C.pink, C.violet, rgb(230, 240, 255) }
	for i = 1, 12 do
		local p = polar(rng:NextNumber(0, 2 * PI), rng:NextNumber(0.5, 3.8), rng:NextNumber(2.2, 6.5))
		ball(motes, rng:NextNumber(0.18, 0.35), p, M.Neon, moteCols[i % 4 + 1], { Transparency = 0.1, decor = true })
	end
	motes.WorldPivot = CF(0, 4, 0)
	-- the crescent moon
	local moon = animModel(model, "Crescent", "FV_Spin", { SpinAxis = V3(0, 1, 0), SpinSpeed = 15 })
	local cy, R = 5.6, 1.1
	local n = 11
	local span = rad(280)
	local moonCore
	for i = 0, n - 1 do
		local phi = -span / 2 + (i + 0.5) / n * span
		local t = 0.08 + 0.42 * math.cos(phi / 2) ^ 2
		local rC = R - t / 2
		local pos = V3(-rC * math.cos(phi), cy + rC * math.sin(phi), 0)
		local segLen = 2 * R * math.sin(span / n / 2) * 1.12
		local part = blk(moon, V3(t, segLen, 0.25), CF(pos) * ANG(0, 0, PI - phi), M.Neon, rgb(225, 235, 255), D)
		if i == (n - 1) / 2 then
			moonCore = part
		end
	end
	ball(moon, 0.18, V3(0.9, cy + 0.9, 0), M.Neon, C.pink, D)
	ball(moon, 0.14, V3(1.1, cy - 0.6, 0), M.Neon, C.cyan, D)
	moon.WorldPivot = CF(0, cy, 0)
	emitter(underglow, {
		rate = 10,
		life = { 2.5, 4 },
		speed = { 0.6, 1.4 },
		spread = 20,
		accel = V3(0, 0.3, 0),
		color = C.cyan,
		color2 = C.pink,
		size = { 0.25, 0 },
		trans = 0.1,
		emission = 1,
		influence = 0,
	})
	emitter(water, {
		texture = SMOKE,
		rate = 4,
		life = { 4, 6 },
		speed = { 0.2, 0.5 },
		spread = 60,
		color = rgb(170, 220, 255),
		size = { 2, 4 },
		trans = 0.85,
		emission = 0.3,
		influence = 0.5,
	})
	glow(underglow, rgb(120, 220, 255), 16, 1.2)
	glow(moonCore, rgb(190, 200, 255), 12, 1)
end

return { items = items }
