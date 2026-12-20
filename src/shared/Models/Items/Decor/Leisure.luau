-- Leisure decorations: bench, picnic table, hammock, porch swing, gazebo,
-- pergola, bandstand and the Mythic floating garden isle.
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
-- Park Bench (Common): slatted oak on wrought iron ends.
---------------------------------------------------------------------------
items.deco_bench = function(model: Model, size: Vector3, rng: Random)
	local wood = rgb(156, 118, 80)
	for i = 0, 3 do
		blk(model, V3(5.4, 0.14, 0.3), CF(0, 1.55, -0.55 + i * 0.36) * tilt(rng, 0.5), M.Wood, vary(wood, rng))
	end
	for _, t in { 0.2, 0.5, 0.8 } do
		local pos = V3(0, 1.85 + t * 1.6, 0.88 + t * 0.27)
		blk(model, V3(5.4, 0.3, 0.12), CF(pos) * ANG(rad(9.5), 0, 0) * tilt(rng, 0.4), M.Wood, vary(wood, rng))
	end
	for _, x in { -2.55, 2.55 } do
		bar(model, V3(x, 0, -0.65), V3(x, 1.5, -0.6), 0.14, 0.14, M.Metal, vary(C.iron, rng))
		bar(model, V3(x, 0, 0.75), V3(x, 3.6, 1.2), 0.14, 0.14, M.Metal, vary(C.iron, rng))
		bar(model, V3(x, 1.45, -0.8), V3(x, 1.45, 0.95), 0.12, 0.12, M.Metal, vary(C.iron, rng), D)
		bar(model, V3(x, 1.5, -0.7), V3(x, 2.3, -0.78), 0.1, 0.1, M.Metal, vary(C.iron, rng), D)
		bar(model, V3(x, 2.36, -0.9), V3(x, 2.36, 0.95), 0.22, 0.12, M.Wood, vary(wood, rng))
		ball(model, 0.28, V3(x, 2.3, -0.95), M.Metal, vary(C.iron, rng), D)
		blk(model, V3(0.3, 0.06, 0.3), CF(x, 0.03, -0.65), M.Metal, vary(C.iron, rng), D)
	end
	rod(model, V3(-2.55, 0.4, 0.05), V3(2.55, 0.4, 0.05), 0.1, M.Metal, vary(C.iron, rng), D)
	tuft(model, V3(-2.8, 0, -0.9), rng, 0.7)
	tuft(model, V3(2.75, 0, 1.0), rng, 0.7)
	seat(model, V3(4.6, 0.2, 1.2), CF(0, 1.72, -0.05))
end

---------------------------------------------------------------------------
-- Picnic Table (Common): A-frame table and benches with a gingham cloth.
---------------------------------------------------------------------------
items.deco_picnic_table = function(model: Model, size: Vector3, rng: Random)
	local wood = rgb(150, 112, 76)
	for i = 0, 4 do
		blk(model, V3(6.6, 0.18, 0.54), CF(0, 2.7, -1.12 + i * 0.56) * tilt(rng, 0.4), M.Wood, vary(wood, rng))
	end
	for _, x in { -2.2, 2.2 } do
		blk(model, V3(0.3, 0.2, 2.8), CF(x, 2.51, 0), M.Wood, vary(C.timber, rng), D)
	end
	for _, z in { -2.4, 2.4 } do
		for k = 0, 1 do
			blk(model, V3(6.6, 0.15, 0.45), CF(0, 1.55, z + (k - 0.5) * 0.48) * tilt(rng, 0.4), M.Wood, vary(wood, rng))
		end
	end
	for _, x in { -2.5, 2.5 } do
		bar(model, V3(x, 0, -1.9), V3(x, 2.6, 0.45), 0.2, 0.3, M.Wood, vary(C.timber, rng))
		bar(model, V3(x, 0, 1.9), V3(x, 2.6, -0.45), 0.2, 0.3, M.Wood, vary(C.timber, rng))
		blk(model, V3(0.25, 0.25, 5.7), CF(x, 1.35, 0), M.Wood, vary(C.timber, rng), D)
	end
	-- gingham cloth
	local red = rgb(176, 60, 52)
	blk(model, V3(3.6, 0.04, 3.1), CF(0, 2.81, 0) * ANG(0, rad(rng:NextNumber(-4, 4)), 0), M.Fabric, vary(red, rng, 0.01, 0.03, 0.03), D)
	for _, z in { -1.56, 1.56 } do
		blk(model, V3(3.6, 0.4, 0.04), CF(0, 2.62, z), M.Fabric, vary(red, rng, 0.01, 0.03, 0.03), D)
	end
	local stripe = { Transparency = 0.35, decor = true }
	for _, z in { -0.9, 0, 0.9 } do
		blk(model, V3(3.6, 0.012, 0.3), CF(0, 2.836, z), M.Fabric, C.cream, stripe)
	end
	for _, x in { -1.35, -0.45, 0.45, 1.35 } do
		blk(model, V3(0.3, 0.012, 3.1), CF(x, 2.842, 0), M.Fabric, C.cream, stripe)
	end
	-- wicker basket and a jar of wildflowers
	blk(model, V3(0.9, 0.35, 0.6), CF(1.3, 3.0, 0.3) * ANG(0, rad(15), 0), M.Fabric, vary(rgb(184, 146, 96), rng), D)
	rod(model, V3(0.9, 3.15, 0.2), V3(1.3, 3.4, 0.3), 0.06, M.Wood, C.timber, D)
	rod(model, V3(1.3, 3.4, 0.3), V3(1.7, 3.15, 0.4), 0.06, M.Wood, C.timber, D)
	cyl(model, 0.3, 0.35, CF(-1.2, 2.98, -0.2), M.Glass, rgb(200, 226, 230), { Transparency = 0.45, decor = true })
	flower(model, V3(-1.2, 2.95, -0.2), 0.3, rgb(240, 214, 110), rng)
	flower(model, V3(-1.15, 2.95, -0.15), 0.25, rgb(240, 236, 226), rng)
	flower(model, V3(-1.25, 2.95, -0.25), 0.28, rgb(170, 140, 220), rng)
	seat(model, V3(5.5, 0.2, 0.9), CF(0, 1.72, -2.4) * ANG(0, PI, 0))
	seat(model, V3(5.5, 0.2, 0.9), CF(0, 1.72, 2.4))
end

---------------------------------------------------------------------------
-- Hammock (Uncommon): striped rope hammock between timber posts; gently bobs.
---------------------------------------------------------------------------
items.deco_hammock = function(model: Model, size: Vector3, rng: Random)
	local rope = rgb(176, 150, 110)
	for _, sx in { -1, 1 } do
		local x = sx * 5.5
		blk(model, V3(1.0, 0.3, 1.0), CF(x, 0.15, 0) * tilt(rng, 2), M.Cobblestone, vary(C.stone, rng))
		blk(model, V3(0.6, 5.5, 0.6), CF(x, 2.85, 0) * tilt(rng, 1), M.Wood, vary(C.oak, rng))
		bar(model, V3(x, 3.9, 0), V3(x, 0, -1.7), 0.3, 0.3, M.Wood, vary(C.timber, rng))
		bar(model, V3(x, 3.9, 0), V3(x, 0, 1.7), 0.3, 0.3, M.Wood, vary(C.timber, rng))
		blk(model, V3(0.75, 0.15, 0.75), CF(x, 5.67, 0), M.Metal, vary(C.copper, rng), D)
		ball(model, 0.35, V3(x, 5.9, 0), M.Metal, vary(C.verdigris, rng), D)
		cyl(model, 0.3, 0.72, CF(x, 4.5, 0), M.Fabric, vary(rope, rng), D)
		blk(model, V3(0.12, 0.5, 0.65), CF(x - sx * 0.34, 4.0, 0), M.Wood, vary(rgb(84, 116, 80), rng), D)
		tuft(model, V3(x + sx * 0.2, 0, -1.2), rng, 0.8)
		tuft(model, V3(x - sx * 0.3, 0, 1.3), rng, 0.8)
	end
	local bob = animModel(model, "Hammock", "FV_Bob", { BobHeight = 0.12, BobPeriod = 3.2 })
	local cols = { C.cream, C.sage, C.cream, C.terracotta }
	local n = 8
	local function sag(x: number): Vector3
		return V3(x, 2.3 + 1.0 * (x / 3.6) ^ 2, 0)
	end
	for i = 0, n - 1 do
		local p0, p1 = sag(-3.6 + i * 7.2 / n), sag(-3.6 + (i + 1) * 7.2 / n)
		local dir = (p1 - p0).Unit
		bar(bob, p0 - dir * 0.05, p1 + dir * 0.05, 2.2, 0.1, M.Fabric, vary(cols[i % 4 + 1], rng, 0.01, 0.04, 0.05))
	end
	for _, sx in { -1, 1 } do
		rod(bob, V3(sx * 3.75, 3.32, -1.25), V3(sx * 3.75, 3.32, 1.25), 0.16, M.Wood, vary(C.oak, rng), D)
		for _, z in { -1.15, 0, 1.15 } do
			rod(bob, V3(sx * 3.75, 3.32, z), V3(sx * 5.15, 4.5, 0), 0.06, M.Fabric, vary(rope, rng), D)
		end
	end
	blk(bob, V3(0.9, 0.35, 1.6), CF(-2.85, 3.13, 0) * ANG(0, 0, rad(-28)), M.Fabric, vary(rgb(226, 214, 190), rng), D)
	bob.WorldPivot = CF(0, 2.8, 0)
	seat(model, V3(2, 0.2, 1.5), CF(0, 2.45, 0))
end

---------------------------------------------------------------------------
-- Porch Swing (Uncommon): painted swing bench hanging from an A-frame.
---------------------------------------------------------------------------
items.deco_porch_swing = function(model: Model, size: Vector3, rng: Random)
	local paint = rgb(120, 146, 110)
	for _, sx in { -1, 1 } do
		local x = sx * 3.6
		for _, sz in { -1, 1 } do
			bar(model, V3(x, 0, sz * 2.1), V3(x, 8.45, 0), 0.4, 0.4, M.Wood, vary(C.oak, rng))
			blk(model, V3(0.7, 0.2, 0.7), CF(x, 0.1, sz * 2.05), M.Cobblestone, vary(C.stone, rng), D)
			tuft(model, V3(x - sx * 0.2, 0, sz * 1.6), rng, 0.7)
		end
		bar(model, V3(x, 3.0, -1.4), V3(x, 3.0, 1.4), 0.25, 0.3, M.Wood, vary(C.timber, rng), D)
		blk(model, V3(0.55, 0.9, 0.9), CF(x, 8.0, 0), M.Wood, vary(C.timber, rng), D)
	end
	blk(model, V3(8.0, 0.5, 0.5), CF(0, 8.6, 0), M.Wood, vary(C.oak, rng))
	for _, sx in { -1, 1 } do
		for _, z in { -0.45, 0.85 } do
			ball(model, 0.16, V3(sx * 2.4, 8.33, z), M.Metal, C.iron, D)
		end
	end
	local bob = animModel(model, "Swing", "FV_Bob", { BobHeight = 0.15, BobPeriod = 2.6 })
	for i = 0, 3 do
		blk(bob, V3(5.2, 0.12, 0.36), CF(0, 1.7, -0.65 + i * 0.4) * tilt(rng, 0.4), M.Wood, vary(paint, rng, 0.01, 0.04, 0.06))
	end
	for _, t in { 0.15, 0.5, 0.85 } do
		blk(bob, V3(5.2, 0.3, 0.1), CF(0, 2.0 + t * 1.3, 0.78 + t * 0.22) * ANG(rad(10), 0, 0), M.Wood, vary(paint, rng, 0.01, 0.04, 0.06))
	end
	for _, sx in { -1, 1 } do
		local x = sx * 2.6
		blk(bob, V3(0.2, 0.3, 1.7), CF(x, 1.62, 0), M.Wood, vary(paint, rng, 0.01, 0.04, 0.06))
		bar(bob, V3(x, 1.6, 0.75), V3(x, 3.35, 1.05), 0.16, 0.16, M.Wood, vary(paint, rng, 0.01, 0.04, 0.06), D)
		bar(bob, V3(x, 2.4, -0.85), V3(x, 2.4, 0.85), 0.18, 0.12, M.Wood, vary(C.cream, rng, 0.01, 0.02, 0.03), D)
		bar(bob, V3(x, 1.6, -0.75), V3(x, 2.4, -0.78), 0.14, 0.14, M.Wood, vary(paint, rng, 0.01, 0.04, 0.06), D)
		rod(bob, V3(sx * 2.4, 8.3, -0.45), V3(x, 2.42, -0.78), 0.07, M.Metal, C.iron, D)
		rod(bob, V3(sx * 2.4, 8.3, 0.85), V3(x, 3.35, 1.05), 0.07, M.Metal, C.iron, D)
		blk(bob, V3(0.9, 0.8, 0.25), CF(sx * 1.6, 2.45, 0.62) * ANG(rad(12), 0, rad(sx * 6)), M.Fabric, vary(rgb(168, 70, 58), rng), D)
	end
	blk(bob, V3(4.8, 0.2, 1.2), CF(0, 1.86, -0.05), M.Fabric, vary(rgb(230, 214, 184), rng), D)
	bob.WorldPivot = CF(0, 5, 0)
	seat(model, V3(4, 0.2, 1.1), CF(0, 2.06, -0.05))
end

---------------------------------------------------------------------------
-- Garden Gazebo (Rare): octagonal timber gazebo on a fieldstone plinth with
-- a blue-grey slate roof and a brass finial.
---------------------------------------------------------------------------
items.deco_gazebo = function(model: Model, size: Vector3, rng: Random)
	local t8 = PI / 8
	cyl(model, 0.85, 11.2, CF(0, 0.45, 0), M.Cobblestone, vary(C.stone, rng))
	for k = 0, 7 do
		blk(model, V3(4.75, 1.1, 0.5), facing(polar(k * PI / 4, 5.6, 0.55)) * ANG(0, 0, rad(rng:NextNumber(-0.5, 0.5))), M.Cobblestone, vary(C.stone, rng))
	end
	cyl(model, 0.2, 11.0, CF(0, 1.0, 0), M.WoodPlanks, vary(C.oak, rng))
	blk(model, V3(3.2, 0.9, 0.55), CF(0, 0.45, -6.1), M.Granite, vary(C.stone, rng))
	blk(model, V3(3.2, 0.45, 0.5), CF(0, 0.225, -6.6), M.Granite, vary(C.stone, rng))
	local rp = 5.35 / math.cos(t8)
	for k = 0, 7 do
		blk(model, V3(0.5, 7.0, 0.5), facing(polar(t8 + k * PI / 4, rp, 4.6)), M.Wood, vary(C.oak, rng))
	end
	-- railings on seven sides, front left open
	for k = 1, 7 do
		local f = facing(polar(k * PI / 4, 5.35, 0))
		blk(model, V3(3.95, 0.18, 0.25), f * CF(0, 3.6, 0), M.Wood, vary(C.cream, rng, 0.01, 0.02, 0.03))
		bar(model, (f * CF(-1.85, 1.15, 0)).Position, (f * CF(1.85, 3.5, 0)).Position, 0.14, 0.14, M.Wood, vary(C.oak, rng), D)
		bar(model, (f * CF(1.85, 1.15, 0)).Position, (f * CF(-1.85, 3.5, 0)).Position, 0.14, 0.14, M.Wood, vary(C.oak, rng), D)
	end
	-- built-in bench at the back
	local bf = facing(polar(PI, 4.8, 2.3))
	blk(model, V3(3.6, 0.15, 0.8), bf, M.Wood, vary(C.oak, rng))
	blk(model, V3(0.15, 1.2, 0.6), bf * CF(-1.5, -0.6, 0), M.Wood, vary(C.timber, rng), D)
	blk(model, V3(0.15, 1.2, 0.6), bf * CF(1.5, -0.6, 0), M.Wood, vary(C.timber, rng), D)
	seat(model, V3(3, 0.2, 0.7), CF(0, 2.45, 4.8))
	-- ring beams
	for k = 0, 7 do
		blk(model, V3(4.45, 0.45, 0.35), facing(polar(k * PI / 4, 5.35, 8.0)), M.Wood, vary(C.timber, rng))
	end
	-- slate roof
	local apex = V3(0, 12.3, 0)
	local slateCol = rgb(90, 100, 112)
	for k = 0, 7 do
		local c0 = polar(t8 + (k - 1) * PI / 4, 6.5, 8.3)
		local c1 = polar(t8 + k * PI / 4, 6.5, 8.3)
		tri(model, apex, c0, c1, 0.3, M.Slate, vary(slateCol, rng, 0.01, 0.05, 0.08))
		blk(model, V3(2 * 6.5 * math.sin(t8), 0.35, 0.12), facing(polar(k * PI / 4, 6.5 * math.cos(t8), 8.2)), M.Wood, vary(C.cream, rng, 0.01, 0.02, 0.03), D)
		bar(model, polar(t8 + k * PI / 4, 6.5, 8.45), V3(0, 12.45, 0), 0.22, 0.22, M.Wood, vary(C.timber, rng), D)
	end
	cyl(model, 0.6, 0.9, CF(0, 12.5, 0), M.Metal, vary(C.brass, rng), { Reflectance = 0.15, decor = true })
	ball(model, 0.6, V3(0, 13.0, 0), M.Metal, vary(C.brass, rng), { Reflectance = 0.15, decor = true })
	-- hanging lantern
	rod(model, V3(0, 12.0, 0), V3(0, 9.95, 0), 0.06, M.Metal, C.iron, D)
	blk(model, V3(0.5, 0.7, 0.5), CF(0, 9.6, 0), M.Glass, rgb(255, 226, 180), { Transparency = 0.4, decor = true })
	local bulb = ball(model, 0.22, V3(0, 9.6, 0), M.Neon, C.lamp, D)
	glow(bulb, C.lamp, 14, 0.9)
end

---------------------------------------------------------------------------
-- Vine Pergola (Epic): timber beams draped with wisteria, ornate iron braces.
---------------------------------------------------------------------------
items.deco_pergola = function(model: Model, size: Vector3, rng: Random)
	local postXs = { -5.8, 0, 5.8 }
	for _, x in postXs do
		for _, z in { -3.8, 3.8 } do
			blk(model, V3(1.0, 0.4, 1.0), CF(x, 0.2, z) * tilt(rng, 1.5), M.Cobblestone, vary(C.stone, rng))
			blk(model, V3(0.6, 8.4, 0.6), CF(x, 4.6, z) * tilt(rng, 0.5), M.Wood, vary(C.oak, rng))
			local top = V3(x + rng:NextNumber(-0.05, 0.05), 8.8, z)
			rod(model, V3(x + 0.32, 0.4, z - 0.2), (CF(top) * CF(-0.3, 0, 0.32)).Position, 0.12, M.LeafyGrass, vary(C.leaf, rng), D)
			-- ornate iron knee braces toward the neighbouring posts
			for _, dx in { -1, 1 } do
				local nx = x + dx * 5.8
				if nx >= -5.9 and nx <= 5.9 then
					bar(model, V3(x + dx * 0.3, 7.4, z), V3(x + dx * 1.2, 8.8, z), 0.12, 0.12, M.Metal, vary(C.iron, rng), D)
				end
			end
		end
	end
	for _, z in { -3.8, 3.8 } do
		blk(model, V3(13.6, 0.7, 0.4), CF(0, 9.15, z), M.Wood, vary(C.timber, rng))
	end
	local rafterXs = {}
	for i = 0, 7 do
		local x = -6.3 + i * 1.8
		table.insert(rafterXs, x)
		blk(model, V3(0.3, 0.55, 9.6), CF(x, 9.775, 0) * ANG(0, rad(rng:NextNumber(-0.6, 0.6)), 0), M.Wood, vary(C.oak, rng))
	end
	for _, z in { -2.7, -0.9, 0.9, 2.7 } do
		blk(model, V3(13.4, 0.2, 0.2), CF(0, 10.15, z), M.Wood, vary(C.oak, rng), D)
	end
	-- wisteria racemes
	local wis = { rgb(176, 140, 210), rgb(150, 110, 190), rgb(205, 180, 230) }
	for i = 1, 18 do
		local x = rafterXs[rng:NextInteger(1, #rafterXs)] + rng:NextNumber(-0.5, 0.5)
		local z = rng:NextNumber(-3.6, 3.6)
		local top = 9.45 + rng:NextNumber(-0.1, 0.05)
		local len = 0.8 + rng:NextNumber() * 0.5
		ball(model, 0.7, V3(x, top - 0.25, z), M.SmoothPlastic, vary(wis[1], rng, 0.02, 0.06, 0.06), D)
		ball(model, 0.55, V3(x + rng:NextNumber(-0.08, 0.08), top - 0.25 - len * 0.6, z), M.SmoothPlastic, vary(wis[2], rng, 0.02, 0.06, 0.06), D)
		ball(model, 0.38, V3(x + rng:NextNumber(-0.1, 0.1), top - 0.25 - len * 1.05, z), M.SmoothPlastic, vary(wis[3], rng, 0.02, 0.06, 0.06), D)
	end
	-- leafy canopy on top
	for i = 1, 12 do
		local p = V3(rng:NextNumber(-6, 6), 10.25 + rng:NextNumber(0, 0.1), rng:NextNumber(-4, 4))
		ball(model, rng:NextNumber(1.3, 1.7), p, M.LeafyGrass, vary(if i % 2 == 0 then C.leaf else C.leafLight, rng, 0.02, 0.08, 0.1), D)
	end
	-- flagstone floor
	for ix, x in { -5.1, -1.7, 1.7, 5.1 } do
		for iz, z in { -2.5, 0, 2.5 } do
			blk(model, V3(3.3, 0.12, 2.3), CF(x + rng:NextNumber(-0.05, 0.05), 0.06, z) * ANG(0, rad(rng:NextNumber(-2, 2)), 0), M.Slate, vary(rgb(110, 116, 122), rng, 0.02, 0.06, 0.1), D)
		end
	end
	-- garden bench at the back
	for k = 0, 1 do
		blk(model, V3(3.2, 0.12, 0.4), CF(0, 1.5, 2.4 + k * 0.42), M.Wood, vary(C.oak, rng))
	end
	for _, x in { -1.4, 1.4 } do
		blk(model, V3(0.15, 1.45, 0.9), CF(x, 0.78, 2.6), M.Metal, vary(C.iron, rng), D)
	end
	blk(model, V3(3.2, 0.6, 0.1), CF(0, 2.25, 3.05) * ANG(rad(8), 0, 0), M.Wood, vary(C.oak, rng))
	seat(model, V3(2.8, 0.2, 0.8), CF(0, 1.65, 2.6))
	-- hanging lanterns
	for _, x in { -2.9, 2.9 } do
		rod(model, V3(x, 8.8, -3.8), V3(x, 7.95, -3.8), 0.05, M.Metal, C.iron, D)
		blk(model, V3(0.55, 0.1, 0.55), CF(x, 7.95, -3.8), M.Metal, C.iron, D)
		blk(model, V3(0.45, 0.6, 0.45), CF(x, 7.6, -3.8), M.Glass, rgb(255, 226, 180), { Transparency = 0.45, decor = true })
		local bulb = ball(model, 0.18, V3(x, 7.6, -3.8), M.Neon, C.lamp, D)
		glow(bulb, C.lamp, 12, 0.7)
	end
	local petals = blk(model, V3(12, 0.2, 8), CF(0, 9.3, 0), M.SmoothPlastic, wis[1], { Transparency = 1, decor = true })
	emitter(petals, {
		rate = 5,
		life = { 4, 6 },
		speed = { 0.2, 0.5 },
		spread = 30,
		accel = V3(0.15, -0.6, 0),
		color = wis[1],
		color2 = wis[3],
		size = { 0.18, 0.12 },
		trans = 0.1,
		emission = 0.2,
		influence = 1,
		dir = Enum.NormalId.Bottom,
		drag = 0.5,
	})
end

---------------------------------------------------------------------------
-- Bandstand (Legendary): raised octagonal stand, cast iron posts with gold
-- capitals, gingerbread arches, striped tin roof and a verdigris dome.
---------------------------------------------------------------------------
items.deco_bandstand = function(model: Model, size: Vector3, rng: Random)
	local t8 = PI / 8
	local cream = C.cream
	local green = rgb(52, 82, 62)
	local goldProps = { Reflectance = 0.2, decor = true }
	cyl(model, 2.0, 15.0, CF(0, 1.0, 0), M.Cobblestone, vary(C.stone, rng))
	for k = 0, 7 do
		local th = k * PI / 4
		blk(model, V3(6.35, 1.6, 0.3), facing(polar(th, 7.6, 0.8)), M.Brick, vary(rgb(150, 80, 64), rng, 0.01, 0.05, 0.06))
		blk(model, V3(6.4, 0.5, 0.4), facing(polar(th, 7.62, 1.85)), M.Wood, vary(cream, rng, 0.01, 0.02, 0.03))
	end
	cyl(model, 0.15, 15.0, CF(0, 2.05, 0), M.WoodPlanks, vary(rgb(160, 122, 84), rng))
	for i = 0, 3 do
		local topY = 2.0 - i * 0.5
		local depth = 0.6 + i * 0.4
		blk(model, V3(4.0, topY, depth), CF(0, topY / 2, -7.4 - depth / 2), M.Granite, vary(rgb(170, 164, 152), rng))
	end
	-- posts
	local rp = 7.0 / math.cos(t8)
	for k = 0, 7 do
		local th = t8 + k * PI / 4
		cyl(model, 7.3, 0.45, CF(polar(th, rp, 5.75)), M.Metal, vary(cream, rng, 0.01, 0.02, 0.03))
		cyl(model, 0.4, 0.7, CF(polar(th, rp, 2.3)), M.Metal, vary(green, rng), D)
		cyl(model, 0.35, 0.8, CF(polar(th, rp, 9.25)), M.Metal, vary(C.gold, rng, 0.01, 0.04, 0.04), goldProps)
	end
	-- railings on seven sides
	for k = 1, 7 do
		local f = facing(polar(k * PI / 4, 7.0, 0))
		blk(model, V3(5.35, 0.2, 0.3), f * CF(0, 4.7, 0), M.Wood, vary(cream, rng, 0.01, 0.02, 0.03))
		blk(model, V3(5.35, 0.15, 0.2), f * CF(0, 2.5, 0), M.Wood, vary(cream, rng, 0.01, 0.02, 0.03), D)
		for _, x in { -1.35, 0, 1.35 } do
			cyl(model, 2.05, 0.12, f * CF(x, 3.6, 0), M.Metal, vary(green, rng), D)
		end
	end
	-- gingerbread arches between the posts
	for k = 0, 7 do
		local a0 = polar(t8 + (k - 1) * PI / 4, rp, 8.4)
		local a1 = polar(t8 + k * PI / 4, rp, 8.4)
		local m1 = a0:Lerp(a1, 1 / 3) + V3(0, 0.65, 0)
		local m2 = a0:Lerp(a1, 2 / 3) + V3(0, 0.65, 0)
		bar(model, a0, m1, 0.12, 0.22, M.Wood, vary(cream, rng, 0.01, 0.02, 0.03), D)
		bar(model, m1, m2, 0.12, 0.22, M.Wood, vary(cream, rng, 0.01, 0.02, 0.03), D)
		bar(model, m2, a1, 0.12, 0.22, M.Wood, vary(cream, rng, 0.01, 0.02, 0.03), D)
	end
	-- striped eave roof
	for k = 0, 7 do
		local l0 = polar(t8 + (k - 1) * PI / 4, 8.4, 9.5)
		local l1 = polar(t8 + k * PI / 4, 8.4, 9.5)
		local u0 = polar(t8 + (k - 1) * PI / 4, 4.4, 11.0)
		local u1 = polar(t8 + k * PI / 4, 4.4, 11.0)
		local col = if k % 2 == 0 then vary(C.barnRed, rng, 0.01, 0.04, 0.05) else vary(cream, rng, 0.01, 0.02, 0.03)
		tri(model, l0, l1, u1, 0.25, M.Metal, col)
		tri(model, l0, u1, u0, 0.25, M.Metal, col)
		blk(model, V3(2 * 8.4 * math.sin(t8), 0.25, 0.12), facing(polar(k * PI / 4, 8.4 * math.cos(t8), 9.42)), M.Metal, vary(C.gold, rng, 0.01, 0.04, 0.04), goldProps)
	end
	cyl(model, 0.12, 9.0, CF(0, 10.98, 0), M.Wood, vary(cream, rng, 0.01, 0.02, 0.03), D)
	cyl(model, 0.6, 9.0, CF(0, 11.3, 0), M.Wood, vary(cream, rng, 0.01, 0.02, 0.03))
	cyl(model, 0.15, 9.15, CF(0, 11.62, 0), M.Metal, vary(C.gold, rng, 0.01, 0.04, 0.04), goldProps)
	-- verdigris dome
	local dome = { { 8.4, 11.85 }, { 7.8, 12.35 }, { 6.8, 12.85 }, { 5.4, 13.35 } }
	for _, l in dome do
		cyl(model, 0.5, l[1], CF(0, l[2], 0), M.Metal, vary(C.verdigris, rng, 0.01, 0.04, 0.05))
	end
	ball(model, 4.0, V3(0, 13.6, 0), M.Metal, vary(C.verdigris, rng, 0.01, 0.04, 0.05))
	cyl(model, 0.3, 0.3, CF(0, 15.65, 0), M.Metal, vary(C.gold, rng), goldProps)
	ball(model, 0.4, V3(0, 15.95, 0), M.Metal, vary(C.gold, rng), goldProps)
	-- lantern
	rod(model, V3(0, 10.95, 0), V3(0, 9.0, 0), 0.06, M.Metal, C.gold, D)
	cyl(model, 0.12, 0.7, CF(0, 8.95, 0), M.Metal, C.gold, goldProps)
	cyl(model, 0.7, 0.6, CF(0, 8.55, 0), M.Glass, rgb(255, 226, 180), { Transparency = 0.4, decor = true })
	local bulb = ball(model, 0.3, V3(0, 8.55, 0), M.Neon, C.lamp, D)
	glow(bulb, C.lamp, 18, 1)
	-- music stands
	for i = -1, 1 do
		local p = polar(PI + i * 0.5, 3.5, 2.1)
		rod(model, p, p + V3(0, 1.6, 0), 0.06, M.Metal, C.iron, D)
		blk(model, V3(0.9, 0.6, 0.04), facing(p + V3(0, 1.85, 0)) * ANG(rad(-20), 0, 0), M.Metal, C.iron, D)
	end
	local motes = blk(model, V3(8, 0.2, 8), CF(0, 10.6, 0), M.SmoothPlastic, C.gold, { Transparency = 1, decor = true })
	emitter(motes, {
		rate = 3,
		life = { 4, 6 },
		speed = { 0.2, 0.5 },
		spread = 40,
		accel = V3(0, -0.2, 0),
		color = rgb(255, 220, 140),
		size = { 0.2, 0 },
		trans = 0.2,
		emission = 1,
		influence = 0,
		dir = Enum.NormalId.Bottom,
	})
end

---------------------------------------------------------------------------
-- Floating Garden Isle (Mythic): a bobbing island over a glowing rune circle.
---------------------------------------------------------------------------
items.deco_floating_isle = function(model: Model, size: Vector3, rng: Random)
	-- rune circle on the ground
	for i = 1, 12 do
		blk(model, V3(1.5, 0.06, 0.18), facing(polar(i / 12 * 2 * PI, 3.2, 0.04)), M.Neon, if i % 2 == 0 then C.violet else C.cyan, { Transparency = 0.3, decor = true })
	end
	for i = 1, 6 do
		blk(model, V3(0.5, 0.05, 0.12), facing(polar(i / 6 * 2 * PI + 0.26, 2.2, 0.04)) * ANG(0, rad(45), 0), M.Neon, C.pink, { Transparency = 0.3, decor = true })
	end
	blk(model, V3(0.9, 0.06, 0.9), CF(0, 0.05, 0) * ANG(0, rad(45), 0), M.Neon, C.pink, { Transparency = 0.2, decor = true })
	for k = 0, 3 do
		local c = polar(PI / 4 + k * PI / 2, 4.6, 0)
		local col = if k % 2 == 0 then C.pink else C.violet
		local f = CF(c) * ANG(rad(rng:NextNumber(-15, 15)), rad(rng:NextNumber(0, 90)), rad(rng:NextNumber(-15, 15))) * CF(0, 0.6, 0)
		blk(model, V3(0.45, 1.3, 0.45), f, M.Glass, col, { Transparency = 0.25, Reflectance = 0.2 })
		if k % 2 == 0 then
			blk(model, V3(0.15, 1.0, 0.15), f, M.Neon, col, D)
		end
	end
	cyl(model, 4.5, 1.4, CF(0, 2.3, 0), M.ForceField, C.violet, { decor = true })
	-- the island
	local isle = animModel(model, "Isle", "FV_Bob", { BobHeight = 0.7, BobPeriod = 5.5 })
	local rockCol = rgb(122, 112, 100)
	cyl(isle, 0.6, 12.0, CF(0, 10.1, 0), M.Ground, vary(rgb(110, 84, 58), rng))
	cyl(isle, 0.3, 12.4, CF(0, 10.55, 0), M.Grass, vary(C.grass, rng))
	for i, l in { { 10.4, 9.3, 1.0 }, { 8.2, 8.2, 1.2 }, { 5.8, 7.0, 1.2 }, { 3.6, 5.8, 1.2 }, { 1.6, 4.7, 1.0 } } do
		cyl(isle, l[3], l[1], CF(0, l[2], 0) * ANG(0, i, 0), M.Rock, vary(rockCol, rng, 0.02, 0.06, 0.1))
	end
	for i = 1, 10 do
		local t = rng:NextNumber()
		local a = i / 10 * 2 * PI + rng:NextNumber(-0.2, 0.2)
		local p = polar(a, (5.0 - t * 4.0) * 0.9, 9.2 - t * 4.4)
		rock(isle, V3(1.8 - 0.9 * t, 1.4, 1.5 - 0.7 * t), p, rng, rockCol, if i % 2 == 0 then M.Slate else M.Rock, 20, D)
	end
	local crystalCols = { C.pink, C.cyan, C.violet }
	for i = 1, 5 do
		local a = i * 1.25
		local t = 0.3 + i * 0.1
		local base = polar(a, 5.2 - t * 4.2, 8.6 - t * 4)
		local dir = (polar(a, 1, 0) + V3(0, -1.2, 0)).Unit
		bar(isle, base, base + dir * 1.5, 0.35, 0.35, M.Neon, crystalCols[i % 3 + 1], { Transparency = 0.1, decor = true })
	end
	local tip = bar(isle, V3(0, 4.3, 0), V3(0, 3.0, 0), 0.45, 0.45, M.Neon, C.violet, { Transparency = 0.1, decor = true })
	glow(tip, C.violet, 16, 1.2)
	for i = 1, 4 do
		local a = i * 1.6 + 0.3
		rod(isle, polar(a, 5.3, 9.6), polar(a, 5.0, 8.2), 0.08, M.Wood, vary(rgb(96, 72, 50), rng), D)
	end
	for i = 1, 6 do
		tuft(isle, polar(i / 6 * 2 * PI + 0.4, 5.7, 10.7), rng, 0.9)
	end
	-- tiny blossom tree
	local trunk = vary(rgb(96, 72, 54), rng)
	rod(isle, V3(1.8, 10.6, 1.4), V3(1.6, 12.6, 1.2), 0.6, M.Wood, trunk)
	rod(isle, V3(1.6, 12.5, 1.2), V3(2.0, 14.4, 1.3), 0.45, M.Wood, trunk, D)
	rod(isle, V3(1.8, 13.4, 1.25), V3(0.8, 14.6, 0.6), 0.25, M.Wood, trunk, D)
	rod(isle, V3(1.8, 13.6, 1.25), V3(2.9, 14.8, 1.9), 0.25, M.Wood, trunk, D)
	local crown
	for i, b in { { 1.8, 15.6, 1.3, 3.0 }, { 0.6, 15.0, 0.6, 2.4 }, { 3.0, 15.2, 2.0, 2.4 }, { 1.6, 16.8, 1.0, 2.0 }, { 2.4, 16.3, 2.3, 1.8 } } do
		local p = ball(isle, b[4], V3(b[1], b[2], b[3]), M.LeafyGrass, vary(if i % 2 == 0 then C.leafLight else C.leaf, rng, 0.02, 0.08, 0.1), D)
		if i == 1 then
			crown = p
		end
	end
	for i = 1, 6 do
		local dir = V3(rng:NextNumber(-1, 1), rng:NextNumber(-0.3, 1), rng:NextNumber(-1, 1)).Unit
		ball(isle, 0.6, V3(1.8, 15.8, 1.3) + dir * 1.6, M.Neon, rgb(255, 180, 220), { Transparency = 0.2, decor = true })
	end
	-- flowers and shrubs
	local flowerCols = { rgb(255, 170, 210), rgb(240, 236, 226), rgb(240, 214, 110), rgb(170, 140, 230), rgb(140, 210, 255) }
	local placed = 0
	while placed < 12 do
		local p = polar(rng:NextNumber(0, 2 * PI), rng:NextNumber(1.0, 5.2), 10.7)
		if (p - V3(1.8, 10.7, 1.4)).Magnitude > 1.6 and (p - V3(-3.6, 10.7, 2.0)).Magnitude > 1.6 and (p - V3(-2.0, 10.7, -2.4)).Magnitude > 1.4 then
			placed += 1
			flower(isle, p, 0.4 + rng:NextNumber() * 0.3, flowerCols[placed % 5 + 1], rng)
		end
	end
	for _, b in { { -0.6, 11.1, -3.8, 1.2 }, { 0.2, 11.0, -3.6, 1.0 }, { 4.0, 11.1, -1.8, 1.3 }, { 4.6, 11.0, -1.0, 1.0 }, { 3.6, 10.95, -2.6, 0.8 }, { -0.1, 11.3, -3.9, 0.8 } } do
		ball(isle, b[4], V3(b[1], b[2], b[3]), M.LeafyGrass, vary(C.leaf, rng, 0.02, 0.08, 0.12), D)
	end
	-- little bench
	blk(isle, V3(1.8, 0.12, 0.5), CF(-2.0, 11.3, -2.4), M.Wood, vary(C.oak, rng))
	for _, x in { -2.75, -1.25 } do
		blk(isle, V3(0.12, 0.55, 0.45), CF(x, 10.98, -2.4), M.Wood, vary(C.timber, rng), D)
	end
	blk(isle, V3(1.8, 0.4, 0.08), CF(-2.0, 11.65, -2.15) * ANG(rad(8), 0, 0), M.Wood, vary(C.oak, rng), D)
	-- spring pool and the trickle falling off the edge
	local poolC = V3(-3.6, 10.72, 2.0)
	waterDisc(isle, 2.2, poolC)
	for i = 1, 5 do
		rock(isle, V3(0.6, 0.35, 0.5), polar(i / 5 * 2 * PI, 1.15, 10.8, poolC), rng, C.stone, M.Rock, 8, D)
	end
	local dir = V3(poolC.X, 0, poolC.Z).Unit
	bar(isle, dir * 5.0 + V3(0, 10.73, 0), dir * 6.2 + V3(0, 10.73, 0), 0.5, 0.06, M.Glass, C.water, { Transparency = 0.35, Reflectance = 0.15, decor = true })
	local fallPos = dir * 6.3
	blk(isle, V3(0.55, 6.4, 0.08), CFrame.lookAt(V3(fallPos.X, 7.5, fallPos.Z), V3(0, 7.5, 0)), M.Glass, C.fall, FALL_PROPS)
	local splash = blk(isle, V3(0.6, 0.2, 0.6), CF(fallPos.X, 4.2, fallPos.Z), M.SmoothPlastic, C.fall, { Transparency = 1, decor = true })
	emitter(splash, {
		rate = 10,
		life = { 1, 2 },
		speed = { 1, 2 },
		spread = 25,
		accel = V3(0, -3, 0),
		color = rgb(200, 236, 248),
		size = { 0.3, 0.05 },
		trans = 0.2,
		emission = 0.5,
		dir = Enum.NormalId.Bottom,
	})
	emitter(crown, {
		rate = 6,
		life = { 3, 5 },
		speed = { 0.2, 0.6 },
		spread = 180,
		accel = V3(0, -0.3, 0),
		color = rgb(255, 180, 220),
		color2 = rgb(200, 160, 255),
		size = { 0.25, 0 },
		trans = 0.1,
		emission = 1,
		influence = 0,
	})
	glow(crown, rgb(255, 170, 220), 12, 0.8)
	isle.WorldPivot = CF(0, 10, 0)
end

return { items = items }
