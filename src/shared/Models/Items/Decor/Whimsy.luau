-- Whimsy decorations: mushroom ring, weathervane, signpost, beehives, fairy house,
-- hot air balloon, dragon topiary and the Mythic rainbow arch.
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

-- A toadstool: stem, a stepped cap closed by a ball (its lower half hides inside the steps), spots.
local function toadstool(parent: Instance, base: Vector3, s: number, rng: Random, capCol: Color3, spots: number)
	local stemH = 0.7 * s
	local f = CF(base) * tilt(rng, 6)
	cyl(parent, stemH, 0.28 * s, f * CF(0, stemH / 2, 0), M.Plaster, vary(C.cream, rng, 0.01, 0.04, 0.05), D)
	local top = f * CF(0, stemH, 0)
	cyl(parent, 0.12 * s, 0.85 * s, top * CF(0, 0.06 * s, 0), M.SmoothPlastic, vary(capCol, rng, 0.01, 0.05, 0.06), D)
	cyl(parent, 0.12 * s, 0.62 * s, top * CF(0, 0.18 * s, 0), M.SmoothPlastic, vary(capCol, rng, 0.01, 0.05, 0.06), D)
	ball(parent, 0.44 * s, top * CF(0, 0.24 * s, 0), M.SmoothPlastic, vary(capCol, rng, 0.01, 0.05, 0.06), D)
	local spotSpots = { CF(0.12 * s, 0.4 * s, 0.05 * s), CF(-0.36 * s, 0.1 * s, 0.05 * s), CF(0.05 * s, 0.32 * s, -0.2 * s) }
	for i = 1, spots do
		ball(parent, 0.12 * s, top * spotSpots[i], M.SmoothPlastic, vary(rgb(242, 234, 216), rng, 0.01, 0.03, 0.03), D)
	end
end

---------------------------------------------------------------------------
-- Mushroom Ring (Common): a fairy ring of spotted toadstools.
---------------------------------------------------------------------------
items.deco_mushroom_ring = function(model: Model, size: Vector3, rng: Random)
	cyl(model, 0.04, 5.4, CF(0, 0.02, 0), M.LeafyGrass, vary(rgb(76, 110, 48), rng), D)
	local scales = { 1.0, 0.7, 1.3, 0.8, 1.15, 0.75, 1.25 }
	for i, s in scales do
		local a = i / #scales * 2 * PI + rng:NextNumber(-0.15, 0.15)
		local col = if i == 4 then rgb(150, 100, 60) else rgb(190, 52, 40)
		toadstool(model, polar(a, 2.2 + rng:NextNumber(-0.15, 0.15), 0), s, rng, col, if i % 3 == 0 then 0 elseif i == 4 then 0 else 1)
	end
	tuft(model, V3(0.4, 0, -0.3), rng, 0.6)
	tuft(model, V3(-2.6, 0, 1.6), rng, 0.6)
end

---------------------------------------------------------------------------
-- Rooster Weathervane (Common): copper rooster atop an oak post.
---------------------------------------------------------------------------
items.deco_weathervane = function(model: Model, size: Vector3, rng: Random)
	blk(model, V3(1.0, 0.35, 1.0), CF(0, 0.175, 0) * tilt(rng, 2), M.Cobblestone, vary(C.stone, rng))
	cyl(model, 0.06, 1.8, CF(0, 0.03, 0), M.Ground, vary(rgb(104, 86, 64), rng), D)
	blk(model, V3(0.4, 6.2, 0.4), CF(0, 3.45, 0) * tilt(rng, 0.5), M.Wood, vary(C.oak, rng))
	blk(model, V3(0.55, 0.12, 0.55), CF(0, 6.61, 0), M.Metal, vary(C.copper, rng), D)
	rod(model, V3(0, 6.6, 0), V3(0, 7.95, 0), 0.1, M.Metal, C.iron, D)
	blk(model, V3(1.6, 0.06, 0.06), CF(0, 7.0, 0), M.Metal, C.iron, D)
	blk(model, V3(0.06, 0.06, 1.6), CF(0, 7.0, 0), M.Metal, C.iron, D)
	for _, p in { V3(0.8, 7.0, 0), V3(-0.8, 7.0, 0), V3(0, 7.0, 0.8), V3(0, 7.0, -0.8) } do
		ball(model, 0.14, p, M.Metal, vary(C.copper, rng), D)
	end
	local cu = rgb(150, 128, 96)
	rod(model, V3(-1.15, 7.6, 0), V3(1.0, 7.6, 0), 0.06, M.Metal, vary(C.copper, rng), D)
	tri(model, V3(1.0, 7.82, 0), V3(1.0, 7.38, 0), V3(1.4, 7.6, 0), 0.04, M.Metal, vary(C.copper, rng), D)
	tri(model, V3(-1.35, 7.9, 0), V3(-1.35, 7.3, 0), V3(-0.9, 7.6, 0), 0.04, M.Metal, vary(C.verdigris, rng), D)
	ball(model, 0.6, V3(0, 8.05, 0), M.Metal, vary(cu, rng), D)
	ball(model, 0.38, V3(0.27, 8.15, 0), M.Metal, vary(cu, rng), D)
	ball(model, 0.28, V3(0.34, 8.45, 0), M.Metal, vary(cu, rng), D)
	ball(model, 0.25, V3(0.4, 8.66, 0), M.Metal, vary(cu, rng), D)
	wdg(model, V3(0.06, 0.16, 0.22), CF(0.36, 8.86, 0) * ANG(0, rad(90), 0), M.Metal, rgb(170, 70, 50), D)
	wdg(model, V3(0.05, 0.07, 0.14), CF(0.58, 8.65, 0) * ANG(0, rad(-90), 0), M.Metal, C.brass, D)
	for _, ang in { 35, 55, 75 } do
		blk(model, V3(0.05, 0.55, 0.16), CF(-0.3, 8.2, 0) * ANG(0, 0, rad(ang)) * CF(0, 0.25, 0), M.Metal, vary(C.verdigris, rng), D)
	end
	rod(model, V3(0.05, 7.8, 0.08), V3(0.05, 7.62, 0.08), 0.04, M.Metal, cu, D)
	rod(model, V3(0.05, 7.8, -0.08), V3(0.05, 7.62, -0.08), 0.04, M.Metal, cu, D)
	tuft(model, V3(0.6, 0, -0.6), rng, 0.7)
	tuft(model, V3(-0.65, 0, 0.55), rng, 0.7)
end

---------------------------------------------------------------------------
-- Village Signpost (Uncommon): painted arrows pointing to faraway places.
---------------------------------------------------------------------------
items.deco_signpost = function(model: Model, size: Vector3, rng: Random)
	cyl(model, 0.06, 1.6, CF(0, 0.03, 0), M.Ground, vary(rgb(104, 86, 64), rng), D)
	for i = 1, 3 do
		rock(model, V3(0.5, 0.3, 0.4), polar(i * 2.1, 0.45, 0.12), rng, C.stone, M.Rock, 10, D)
	end
	blk(model, V3(0.45, 8.2, 0.45), CF(0, 4.1, 0) * tilt(rng, 0.8), M.Wood, vary(C.oak, rng))
	blk(model, V3(0.6, 0.12, 0.6), CF(0, 8.26, 0), M.Metal, vary(C.copper, rng), D)
	ball(model, 0.3, V3(0, 8.45, 0), M.Metal, vary(C.verdigris, rng), D)
	local signs = {
		{ 7.4, 20, 1.9, rgb(226, 214, 186) },
		{ 6.6, 160, 1.8, rgb(110, 140, 96) },
		{ 5.8, -45, 1.85, rgb(150, 64, 50) },
		{ 5.0, 110, 1.7, rgb(90, 110, 132) },
		{ 4.2, -150, 1.75, rgb(198, 160, 80) },
	}
	for _, sg in signs do
		local L = sg[3]
		local f = CF(0, sg[1], 0) * ANG(0, rad(sg[2]), 0) * tilt(rng, 1.5)
		local col = vary(sg[4], rng, 0.01, 0.05, 0.06)
		local plankLen = L - 0.65
		blk(model, V3(plankLen, 0.5, 0.1), f * CF(0.2 + plankLen / 2, 0, 0), M.Wood, col)
		local xe = 0.2 + plankLen
		tri(model, (f * CF(xe, 0.25, 0)).Position, (f * CF(xe, -0.25, 0)).Position, (f * CF(L, 0, 0)).Position, 0.1, M.Wood, col, D)
		local ink = rgb(58, 46, 38)
		blk(model, V3(plankLen * 0.6, 0.07, 0.02), f * CF(0.2 + plankLen * 0.5, 0.04, -0.06), M.SmoothPlastic, ink, D)
		blk(model, V3(plankLen * 0.4, 0.06, 0.02), f * CF(0.2 + plankLen * 0.45, -0.1, 0.06), M.SmoothPlastic, ink, D)
	end
	for i = 1, 4 do
		local y = 0.6 + i * 0.7
		blk(model, V3(0.35, 0.3, 0.06), CF(0, y, 0) * ANG(0, rad(i * 95), 0) * CF(0, 0, -0.25) * ANG(0, 0, rad(rng:NextNumber(-30, 30))), M.LeafyGrass, vary(C.leaf, rng, 0.02, 0.08, 0.1), D)
	end
	flower(model, V3(0.7, 0, -0.5), 0.5, rgb(240, 214, 110), rng)
	flower(model, V3(-0.6, 0, 0.7), 0.45, rgb(236, 160, 190), rng)
	tuft(model, V3(-0.7, 0, -0.5), rng, 0.8)
	tuft(model, V3(0.6, 0, 0.7), rng, 0.8)
end

---------------------------------------------------------------------------
-- Beehives (Uncommon): two painted hives with copper lids on a timber stand.
---------------------------------------------------------------------------
items.deco_beehives = function(model: Model, size: Vector3, rng: Random)
	for _, x in { -3.0, 3.0 } do
		for _, z in { -1.0, 1.0 } do
			blk(model, V3(0.3, 1.0, 0.3), CF(x, 0.5, z) * tilt(rng, 1), M.Wood, vary(C.timber, rng))
		end
	end
	for _, z in { -1.0, 1.0 } do
		blk(model, V3(6.6, 0.25, 0.3), CF(0, 1.1, z), M.Wood, vary(C.timber, rng))
	end
	for _, z in { -0.8, 0, 0.8 } do
		blk(model, V3(6.4, 0.12, 0.7), CF(0, 1.3, z), M.Wood, vary(C.oak, rng))
	end
	local hives = {
		{ -1.7, rgb(226, 204, 140), rgb(164, 196, 168) },
		{ 1.7, rgb(150, 170, 130), rgb(232, 222, 196) },
	}
	for _, h in hives do
		local x = h[1]
		blk(model, V3(2.0, 0.15, 2.0), CF(x, 1.435, 0), M.Wood, vary(C.timber, rng))
		blk(model, V3(1.6, 0.06, 0.45), CF(x, 1.47, -1.15) * ANG(rad(-10), 0, 0), M.Wood, vary(C.oak, rng), D)
		blk(model, V3(1.9, 1.0, 1.9), CF(x, 2.01, 0) * ANG(0, rad(rng:NextNumber(-1.5, 1.5)), 0), M.Wood, vary(h[2], rng, 0.01, 0.04, 0.05))
		blk(model, V3(1.9, 0.8, 1.9), CF(x, 2.91, 0) * ANG(0, rad(rng:NextNumber(-1.5, 1.5)), 0), M.Wood, vary(h[3], rng, 0.01, 0.04, 0.05))
		blk(model, V3(0.6, 0.12, 0.06), CF(x, 2.15, -0.96), M.Wood, rgb(70, 54, 40), D)
		blk(model, V3(0.6, 0.12, 0.06), CF(x, 2.95, -0.96), M.Wood, rgb(70, 54, 40), D)
		blk(model, V3(1.1, 0.1, 0.04), CF(x, 1.58, -0.96), M.SmoothPlastic, rgb(40, 32, 26), D)
		blk(model, V3(2.15, 0.18, 2.15), CF(x, 3.4, 0), M.Metal, vary(C.copper, rng))
		blk(model, V3(0.7, 0.22, 0.35), CF(x + 0.2, 3.6, 0.3) * ANG(0, rad(rng:NextNumber(-20, 20)), 0), M.Brick, vary(C.terracotta, rng), D)
		for b = 1, 2 do
			local p = V3(x + rng:NextNumber(-0.7, 0.7), 1.8 + rng:NextNumber(0, 1.0), -1.25 - rng:NextNumber(0, 0.15))
			ball(model, 0.14, p, M.SmoothPlastic, rgb(230, 180, 60), D)
			ball(model, 0.1, p + V3(0.08, 0, 0), M.SmoothPlastic, rgb(44, 36, 30), D)
		end
	end
	ball(model, 0.14, V3(0.1, 3.9, -0.6), M.SmoothPlastic, rgb(230, 180, 60), D)
	ball(model, 0.1, V3(0.18, 3.9, -0.6), M.SmoothPlastic, rgb(44, 36, 30), D)
	-- lavender at the stand's feet
	for _, cx in { -2.7, 2.6 } do
		for k = 1, 3 do
			local base = V3(cx + (k - 2) * 0.25, 0, -1.25 + (k % 2) * 0.12)
			local h = 0.7 + rng:NextNumber() * 0.25
			local top = (CF(base) * ANG(rad(rng:NextNumber(-10, 10)), 0, rad((k - 2) * 12)) * CF(0, h, 0)).Position
			rod(model, base, top, 0.05, M.Grass, vary(C.sage, rng), D)
			cyl(model, 0.35, 0.12, CF(top + V3(0, 0.12, 0)), M.Fabric, vary(rgb(150, 120, 200), rng), D)
		end
	end
	tuft(model, V3(-3.3, 0, 0.9), rng, 0.8)
	tuft(model, V3(3.3, 0, -0.4), rng, 0.8)
end

---------------------------------------------------------------------------
-- Fairy Mushroom House (Rare): a giant toadstool with a tiny door and lit windows.
---------------------------------------------------------------------------
items.deco_fairy_house = function(model: Model, size: Vector3, rng: Random)
	local stemCol = rgb(232, 220, 196)
	cyl(model, 0.4, 3.6, CF(0, 0.2, 0), M.Plaster, vary(stemCol, rng))
	cyl(model, 4.3, 3.0, CF(0, 2.55, 0), M.Plaster, vary(stemCol, rng))
	cyl(model, 0.12, 5.8, CF(0, 4.64, 0), M.Fabric, vary(rgb(214, 190, 160), rng), D)
	local capRed = rgb(176, 50, 42)
	for _, l in { { 6.0, 4.95 }, { 5.3, 5.45 }, { 4.4, 5.95 } } do
		cyl(model, 0.5, l[1], CF(0, l[2], 0), M.SmoothPlastic, vary(capRed, rng, 0.01, 0.04, 0.05))
	end
	ball(model, 3.6, V3(0, 6.2, 0), M.SmoothPlastic, vary(capRed, rng, 0.01, 0.04, 0.05))
	local spot = rgb(242, 234, 216)
	for i = 1, 3 do
		local a = i / 3 * 2 * PI + 0.5
		ball(model, 0.6, polar(a, 2.9, 5.0), M.SmoothPlastic, vary(spot, rng, 0.01, 0.03, 0.03), D)
		ball(model, 0.55, polar(a + 1.0, 2.55, 5.5), M.SmoothPlastic, vary(spot, rng, 0.01, 0.03, 0.03), D)
	end
	for _, dir in { V3(0.5, 0.75, -0.4), V3(-0.6, 0.6, 0.5) } do
		ball(model, 0.6, V3(0, 6.2, 0) + dir.Unit * 1.72, M.SmoothPlastic, vary(spot, rng, 0.01, 0.03, 0.03), D)
	end
	-- arched door
	blk(model, V3(1.25, 0.8, 0.08), CF(0, 0.8, -1.47), M.Wood, vary(C.timber, rng), D)
	cyl(model, 0.08, 1.25, CF(0, 1.2, -1.47) * ANG(rad(90), 0, 0), M.Wood, vary(C.timber, rng), D)
	blk(model, V3(1.0, 0.75, 0.14), CF(0, 0.775, -1.5), M.WoodPlanks, vary(C.oak, rng))
	cyl(model, 0.14, 1.0, CF(0, 1.15, -1.5) * ANG(rad(90), 0, 0), M.WoodPlanks, vary(C.oak, rng))
	ball(model, 0.12, V3(0.3, 0.9, -1.6), M.Metal, C.brass, { Reflectance = 0.2, decor = true })
	for _, y in { 0.6, 1.2 } do
		blk(model, V3(0.4, 0.06, 0.03), CF(-0.28, y, -1.58), M.Metal, C.iron, D)
	end
	-- round glowing windows
	local litWindow
	for _, a in { -0.65, 0.7 } do
		local pos = polar(a, 1.5, 2.9)
		local f = facing(pos)
		cyl(model, 0.06, 0.78, f * CF(0, 0, 0.0) * ANG(rad(90), 0, 0), M.Wood, vary(C.timber, rng), D)
		litWindow = cyl(model, 0.08, 0.6, f * CF(0, 0, 0.02) * ANG(rad(90), 0, 0), M.Glass, C.lamp, { Transparency = 0.1, decor = true })
		blk(model, V3(0.6, 0.05, 0.03), f * CF(0, 0, 0.075), M.Wood, C.timber, D)
		blk(model, V3(0.05, 0.6, 0.03), f * CF(0, 0, 0.075), M.Wood, C.timber, D)
	end
	glow(litWindow, C.lamp, 10, 0.6)
	-- chimney poking through the cap
	blk(model, V3(0.5, 1.4, 0.5), CF(1.4, 6.3, 1.4) * tilt(rng, 3), M.Cobblestone, vary(C.stone, rng))
	blk(model, V3(0.62, 0.12, 0.62), CF(1.4, 7.06, 1.4), M.Slate, vary(C.slate, rng), D)
	-- stepping stones, lantern, mailbox
	cyl(model, 0.1, 0.75, CF(0, 0.05, -2.0) * ANG(0, 0.3, 0), M.Slate, vary(rgb(120, 124, 128), rng), D)
	cyl(model, 0.1, 0.65, CF(0.35, 0.05, -2.6) * ANG(0, 0.9, 0), M.Slate, vary(rgb(120, 124, 128), rng), D)
	rod(model, V3(1.0, 0, -1.9), V3(1.0, 1.45, -1.9), 0.08, M.Metal, C.iron, D)
	rod(model, V3(1.0, 1.42, -1.9), V3(0.72, 1.42, -1.9), 0.05, M.Metal, C.iron, D)
	blk(model, V3(0.22, 0.3, 0.22), CF(0.72, 1.2, -1.9), M.Glass, rgb(255, 226, 180), { Transparency = 0.35, decor = true })
	local bulb = ball(model, 0.12, V3(0.72, 1.2, -1.9), M.Neon, C.lamp, D)
	glow(bulb, C.lamp, 8, 0.6)
	blk(model, V3(0.1, 0.8, 0.1), CF(-1.25, 0.4, -1.95), M.Wood, vary(C.oak, rng), D)
	blk(model, V3(0.3, 0.25, 0.45), CF(-1.25, 0.9, -1.95), M.Metal, vary(C.sage, rng), D)
	blk(model, V3(0.04, 0.18, 0.06), CF(-1.08, 1.05, -1.85), M.Metal, rgb(170, 60, 48), D)
	-- garden
	local flowerCols = { rgb(240, 214, 110), rgb(236, 160, 190), rgb(170, 140, 220), rgb(240, 236, 226) }
	for i = 1, 6 do
		local a = i / 6 * 2 * PI + 0.9
		flower(model, polar(a, 2.1 + rng:NextNumber(0, 0.4), 0), 0.4 + rng:NextNumber() * 0.3, flowerCols[i % 4 + 1], rng)
	end
	for i = 1, 3 do
		tuft(model, polar(i * 2.0 + 0.3, 1.9, 0), rng, 0.8)
	end
	blk(model, V3(1.0, 0.06, 0.6), CF(polar(2.4, 1.6, 0.41)) * ANG(0, 2.4, 0), M.LeafyGrass, vary(C.moss, rng), D)
	blk(model, V3(0.8, 0.06, 0.5), CF(polar(4.2, 1.6, 0.41)) * ANG(0, 4.2, 0), M.LeafyGrass, vary(C.moss, rng), D)
end

---------------------------------------------------------------------------
-- Tethered Hot Air Balloon (Epic): gored envelope in plum and cream, wicker
-- basket and burner, bobbing on its tethers.
---------------------------------------------------------------------------
items.deco_hot_air_balloon = function(model: Model, size: Vector3, rng: Random)
	-- landing pad
	blk(model, V3(6.0, 0.25, 6.0), CF(0, 0.125, 0), M.WoodPlanks, vary(C.oak, rng))
	blk(model, V3(6.2, 0.2, 0.3), CF(0, 0.1, -3.0), M.Wood, vary(C.timber, rng), D)
	blk(model, V3(6.2, 0.2, 0.3), CF(0, 0.1, 3.0), M.Wood, vary(C.timber, rng), D)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			cyl(model, 0.8, 0.22, CF(sx * 2.6, 0.55, sz * 2.6), M.Wood, vary(C.timber, rng), D)
		end
	end
	ball(model, 0.6, V3(-2.0, 0.5, -2.3), M.Fabric, vary(rgb(190, 170, 130), rng), D)
	ball(model, 0.55, V3(-1.5, 0.48, -2.5), M.Fabric, vary(rgb(190, 170, 130), rng), D)
	tuft(model, V3(3.3, 0, -2.4), rng)
	tuft(model, V3(-3.3, 0, 2.6), rng)

	local bob = animModel(model, "Balloon", "FV_Bob", { BobHeight = 0.6, BobPeriod = 6 })
	-- basket
	local wicker = rgb(168, 128, 82)
	blk(bob, V3(3.4, 0.2, 3.4), CF(0, 4.6, 0), M.WoodPlanks, vary(C.timber, rng))
	for _, sz in { -1, 1 } do
		blk(bob, V3(3.4, 2.8, 0.2), CF(0, 6.1, sz * 1.6), M.Fabric, vary(wicker, rng, 0.01, 0.04, 0.05))
		blk(bob, V3(0.2, 2.8, 3.4), CF(sz * 1.6, 6.1, 0), M.Fabric, vary(wicker, rng, 0.01, 0.04, 0.05))
		blk(bob, V3(3.45, 0.14, 0.04), CF(0, 5.6, sz * 1.72), M.Fabric, vary(rgb(120, 88, 56), rng), D)
		blk(bob, V3(0.04, 0.14, 3.45), CF(sz * 1.72, 5.6, 0), M.Fabric, vary(rgb(120, 88, 56), rng), D)
		blk(bob, V3(3.6, 0.3, 0.35), CF(0, 7.6, sz * 1.6), M.Leather, vary(rgb(96, 60, 40), rng), D)
		blk(bob, V3(0.35, 0.3, 3.6), CF(sz * 1.6, 7.6, 0), M.Leather, vary(rgb(96, 60, 40), rng), D)
		ball(bob, 0.5, V3(sz * 1.95, 6.6, sz * 0.8), M.Fabric, vary(rgb(190, 170, 130), rng), D)
		ball(bob, 0.5, V3(-sz * 0.8, 6.5, sz * 1.95), M.Fabric, vary(rgb(190, 170, 130), rng), D)
	end
	-- tethers, frame and load lines
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			rod(bob, V3(sx * 2.6, 0.9, sz * 2.6), V3(sx * 1.6, 4.6, sz * 1.6), 0.07, M.Fabric, vary(rgb(176, 150, 110), rng), D)
			rod(bob, V3(sx * 1.6, 7.7, sz * 1.6), V3(sx * 0.45, 9.85, sz * 0.45), 0.1, M.Metal, C.iron, D)
			rod(bob, V3(sx * 1.6, 7.7, sz * 1.6), V3(sx * 1.15, 10.7, sz * 1.15), 0.06, M.Fabric, vary(rgb(176, 150, 110), rng), D)
		end
	end
	cyl(bob, 0.5, 1.0, CF(0, 10.0, 0), M.Metal, vary(rgb(150, 150, 156), rng), D)
	local flame = ball(bob, 0.5, V3(0, 10.45, 0), M.Neon, rgb(255, 160, 70), { Transparency = 0.15, decor = true })
	local fire = Instance.new("Fire")
	fire.Size = 2
	fire.Heat = 6
	fire.Color = rgb(255, 150, 60)
	fire.SecondaryColor = rgb(255, 220, 120)
	fire.Parent = flame
	glow(flame, C.lamp, 14, 1.2)
	cyl(bob, 1.8, 3.2, CF(0, 11.5, 0), M.Fabric, vary(rgb(90, 50, 108), rng))
	-- envelope made of gores
	local profile = { { 12.4, 1.8 }, { 14.8, 3.8 }, { 17.4, 5.5 }, { 20.2, 6.5 }, { 23.0, 6.8 }, { 25.8, 6.5 }, { 28.6, 5.5 }, { 31.0, 3.8 }, { 32.8, 1.6 } }
	local plum, cream = rgb(110, 60, 130), C.cream
	local N = 10
	for k = 1, #profile - 1 do
		local y0, r0 = profile[k][1], profile[k][2]
		local y1, r1 = profile[k + 1][1], profile[k + 1][2]
		local width = 2 * math.max(r0, r1) * math.sin(PI / N) * 1.06
		for j = 0, N - 1 do
			local phi = (j + 0.5) / N * 2 * PI
			local p0, p1 = polar(phi, r0, y0), polar(phi, r1, y1)
			local slant = (p1 - p0).Unit
			local tangent = V3(math.cos(phi), 0, math.sin(phi))
			local col = if j % 2 == 0 then plum else cream
			blk(bob, V3(width, (p1 - p0).Magnitude + 0.12, 0.3), CFrame.fromMatrix((p0 + p1) / 2, tangent, slant), M.Fabric, vary(col, rng, 0.01, 0.03, 0.04))
		end
	end
	cyl(bob, 0.25, 13.7, CF(0, 23.0, 0), M.Metal, vary(C.gold, rng), { Reflectance = 0.15, decor = true })
	cyl(bob, 0.5, 3.6, CF(0, 33.0, 0), M.Fabric, vary(plum, rng))
	cyl(bob, 0.2, 1.2, CF(0, 33.35, 0), M.Metal, vary(C.gold, rng), D)
	bob.WorldPivot = CF(0, 18, 0)
end

---------------------------------------------------------------------------
-- Dragon Topiary (Legendary): a sleeping hedge dragon on a marble plinth
-- with gold trim, gold horns and wire, lanterns and gentle smoke puffs.
---------------------------------------------------------------------------
items.deco_dragon_topiary = function(model: Model, size: Vector3, rng: Random)
	local goldProps = { Reflectance = 0.2, decor = true }
	blk(model, V3(15.6, 0.5, 7.6), CF(0, 0.25, 0), M.Marble, vary(C.marble, rng, 0.01, 0.02, 0.03))
	blk(model, V3(15.0, 0.4, 7.0), CF(0, 0.7, 0), M.Marble, vary(rgb(240, 236, 228), rng, 0.01, 0.02, 0.03))
	for _, z in { -3.52, 3.52 } do
		blk(model, V3(15.02, 0.08, 0.04), CF(0, 0.72, z), M.Metal, vary(C.gold, rng), goldProps)
	end
	for _, x in { -7.52, 7.52 } do
		blk(model, V3(0.04, 0.08, 7.02), CF(x, 0.72, 0), M.Metal, vary(C.gold, rng), goldProps)
	end
	blk(model, V3(14.4, 0.1, 6.4), CF(0, 0.95, 0), M.Ground, vary(rgb(84, 66, 50), rng), D)
	local hedge = C.leaf
	local body = {
		{ -2.2, 2.6, 0.8, 3.6 }, { -0.4, 3.0, 0.6, 4.4 }, { 1.6, 3.1, 0.4, 4.4 }, { 3.2, 2.9, 0.2, 3.8 },
		{ 4.5, 3.9, -0.2, 2.8 }, { 5.5, 4.8, -0.8, 2.4 }, { 6.2, 5.4, -1.4, 2.1 },
		{ 6.5, 5.6, -2.1, 2.2 }, { 6.8, 5.2, -3.0, 1.5 }, { 6.9, 4.95, -3.45, 1.1 },
		{ 5.0, 1.6, -2.3, 1.6 }, { 3.6, 1.6, -2.5, 1.6 },
		{ -1.6, 2.2, -1.3, 2.6 }, { -0.6, 1.5, -2.5, 1.5 },
		{ -4.0, 2.3, 1.2, 3.0 }, { -5.6, 2.0, 0.6, 2.5 }, { -6.6, 1.8, -0.6, 2.0 }, { -6.8, 1.6, -2.0, 1.6 }, { -6.0, 1.5, -2.9, 1.3 }, { -4.8, 1.4, -3.2, 1.0 },
	}
	for i, b in body do
		ball(model, b[4], V3(b[1], b[2], b[3]), M.LeafyGrass, vary(hedge, rng, 0.015, 0.06, 0.1), if i <= 4 then nil else D)
	end
	-- leafy texture clumps
	for i = 1, 16 do
		local b = body[rng:NextInteger(1, 10) + if i % 3 == 0 then 10 else 0]
		local dir = V3(rng:NextNumber(-1, 1), rng:NextNumber(0.1, 1), rng:NextNumber(-1, 1)).Unit
		ball(model, rng:NextNumber(0.8, 1.2), V3(b[1], b[2], b[3]) + dir * (b[4] / 2 - 0.2), M.LeafyGrass, vary(C.leafLight, rng, 0.02, 0.08, 0.1), D)
	end
	-- face
	ball(model, 0.7, V3(6.0, 6.3, -2.6), M.LeafyGrass, vary(rgb(52, 88, 40), rng), D)
	ball(model, 0.7, V3(7.0, 6.3, -2.6), M.LeafyGrass, vary(rgb(52, 88, 40), rng), D)
	blk(model, V3(0.5, 0.06, 0.1), CF(6.05, 5.95, -3.05) * ANG(0, 0, rad(-8)), M.SmoothPlastic, rgb(40, 60, 34), D)
	blk(model, V3(0.5, 0.06, 0.1), CF(6.95, 5.95, -3.05) * ANG(0, 0, rad(8)), M.SmoothPlastic, rgb(40, 60, 34), D)
	rod(model, V3(6.1, 6.5, -1.8), V3(5.6, 7.6, -0.9), 0.25, M.Metal, vary(C.gold, rng), goldProps)
	rod(model, V3(6.9, 6.5, -1.8), V3(7.3, 7.6, -0.9), 0.25, M.Metal, vary(C.gold, rng), goldProps)
	local nostril = blk(model, V3(0.3, 0.2, 0.2), CF(6.9, 5.0, -3.9), M.SmoothPlastic, C.foam, { Transparency = 1, decor = true })
	emitter(nostril, {
		texture = SMOKE,
		rate = 2,
		life = { 2, 3 },
		speed = { 0.4, 0.8 },
		spread = 15,
		accel = V3(0, 0.4, 0),
		color = rgb(235, 235, 240),
		size = { 0.3, 1.2 },
		trans = 0.7,
		emission = 0.1,
		influence = 1,
		dir = Enum.NormalId.Front,
	})
	-- golden claws
	for _, paw in { V3(5.0, 1.6, -2.3), V3(3.6, 1.6, -2.5) } do
		for k = -1, 1 do
			ball(model, 0.25, paw + V3(k * 0.4, -0.45, -0.7), M.Metal, vary(C.gold, rng), goldProps)
		end
	end
	-- leafy spade on the tail tip
	local a, b, c, d = V3(-4.4, 1.4, -3.3), V3(-3.7, 1.75, -3.3), V3(-3.0, 1.4, -3.3), V3(-3.7, 1.05, -3.3)
	tri(model, a, b, c, 0.3, M.LeafyGrass, vary(hedge, rng), D)
	tri(model, a, c, d, 0.3, M.LeafyGrass, vary(hedge, rng), D)
	-- spines
	for _, s in { { -4.0, 3.85, 1.2 }, { -2.6, 4.3, 0.8 }, { -1.2, 5.1, 0.6 }, { 0.4, 5.25, 0.5 }, { 2.0, 5.25, 0.4 }, { 3.4, 4.75, 0.2 }, { 4.6, 5.2, -0.2 }, { 5.4, 6.0, -0.8 } } do
		wdg(model, V3(0.25, 0.6, 0.7), CF(s[1], s[2], s[3]) * ANG(0, rad(90), 0), M.LeafyGrass, vary(rgb(50, 86, 38), rng), D)
	end
	-- folded wings with gold wire frames
	for _, side in { -1, 1 } do
		local zr, zt, zt2 = 0.5 + side * 1.3, 0.5 + side * 2.4, 0.5 + side * 2.0
		local root, tip, trail, mid = V3(2.2, 4.8, zr), V3(0.0, 11.0, zt), V3(-3.2, 5.4, zt2), V3(-1.0, 4.6, zr)
		tri(model, root, tip, trail, 0.5, M.LeafyGrass, vary(hedge, rng, 0.015, 0.06, 0.1))
		tri(model, root, trail, mid, 0.5, M.LeafyGrass, vary(hedge, rng, 0.015, 0.06, 0.1), D)
		rod(model, root, tip, 0.12, M.Metal, C.gold, goldProps)
		rod(model, tip, trail, 0.12, M.Metal, C.gold, goldProps)
		rod(model, tip, mid:Lerp(trail, 0.5), 0.1, M.Metal, C.gold, goldProps)
	end
	-- flowers around the plinth
	local flowerCols = { rgb(240, 236, 226), rgb(180, 150, 220) }
	for i = 1, 8 do
		local z = if i % 2 == 0 then -3.0 else 3.0
		local x = -6.5 + (i - 1) * 1.8 + rng:NextNumber(-0.3, 0.3)
		flower(model, V3(x, 1.0, z), 0.4 + rng:NextNumber() * 0.2, flowerCols[i % 2 + 1], rng)
	end
	-- gold lanterns at the front corners
	for _, x in { -6.8, 6.8 } do
		blk(model, V3(0.45, 0.1, 0.45), CF(x, 1.05, -3.0), M.Metal, C.gold, goldProps)
		blk(model, V3(0.34, 0.5, 0.34), CF(x, 1.35, -3.0), M.Glass, rgb(255, 226, 180), { Transparency = 0.35, decor = true })
		blk(model, V3(0.45, 0.1, 0.45), CF(x, 1.65, -3.0), M.Metal, C.gold, goldProps)
		local bulb = ball(model, 0.16, V3(x, 1.35, -3.0), M.Neon, C.lamp, D)
		glow(bulb, C.lamp, 10, 0.8)
	end
end

---------------------------------------------------------------------------
-- Rainbow Arch (Mythic): seven glowing bands on cotton clouds, a ForceField
-- shimmer, sparkles and bobbing motes. Walk underneath it.
---------------------------------------------------------------------------
items.deco_rainbow_arch = function(model: Model, size: Vector3, rng: Random)
	local bandCols = {
		rgb(255, 110, 120),
		rgb(255, 170, 100),
		rgb(255, 230, 120),
		rgb(140, 240, 150),
		rgb(110, 200, 255),
		rgb(140, 140, 255),
		rgb(200, 130, 255),
	}
	local N = 16
	local bandW = 0.6
	local rOuter = 11.3
	local topPart
	for b = 1, 7 do
		local r = rOuter - (b - 0.5) * bandW
		local segLen = 2 * r * math.tan(PI / (2 * N)) * 1.04
		for i = 0, N - 1 do
			local th = (i + 0.5) / N * PI
			local pos = V3(r * math.cos(th), r * math.sin(th), 0)
			local p = blk(model, V3(bandW + 0.02, segLen, 1.0), CF(pos) * ANG(0, 0, th), M.Neon, bandCols[b], { Transparency = 0.12, CanCollide = false, CastShadow = false })
			if b == 4 and i == N / 2 then
				topPart = p
			end
		end
	end
	local rMid = rOuter - 3.5 * bandW
	local segMid = 2 * rMid * math.tan(PI / (2 * N)) * 1.04
	for i = 0, N - 1 do
		local th = (i + 0.5) / N * PI
		blk(model, V3(7 * bandW + 0.2, segMid, 1.2), CF(rMid * math.cos(th), rMid * math.sin(th), 0) * ANG(0, 0, th), M.ForceField, rgb(230, 210, 255), D)
	end
	-- cotton clouds at the feet
	local puffs = { { 0, 0.9, 0, 2.6 }, { -1.4, 0.7, 0.3, 2.0 }, { 1.5, 0.7, -0.2, 2.1 }, { -0.6, 1.7, 0.1, 1.9 }, { 0.8, 1.6, 0.3, 1.7 }, { -2.2, 0.5, -0.4, 1.3 }, { 2.3, 0.5, 0.4, 1.3 } }
	local cloudPart
	for _, cx in { -9.2, 9.2 } do
		for i, p in puffs do
			local part = ball(model, p[4], V3(cx + p[1], p[2], p[3]), M.Fabric, vary(rgb(244, 240, 250), rng, 0.01, 0.02, 0.02))
			if cx > 0 and i == 1 then
				cloudPart = part
			end
		end
	end
	-- sparkle field
	local field = blk(model, V3(22, 11, 1.2), CF(0, 5.8, 0), M.SmoothPlastic, C.pink, { Transparency = 1, decor = true })
	emitter(field, {
		rate = 12,
		life = { 2, 3.5 },
		speed = { 0.2, 0.6 },
		spread = 180,
		color = C.cyan,
		color2 = C.pink,
		size = { 0.3, 0 },
		trans = 0.1,
		emission = 1,
		influence = 0,
	})
	emitter(cloudPart, {
		rate = 6,
		life = { 2, 3 },
		speed = { 0.5, 1.2 },
		spread = 40,
		accel = V3(0, 0.4, 0),
		color = rgb(255, 240, 255),
		color2 = C.violet,
		size = { 0.25, 0 },
		trans = 0.1,
		emission = 1,
		influence = 0,
	})
	glow(topPart, rgb(255, 210, 240), 18, 1)
	glow(cloudPart, rgb(170, 220, 255), 12, 0.8)
	-- bobbing motes
	local motes = animModel(model, "Motes", "FV_Bob", { BobHeight = 0.5, BobPeriod = 3.5 })
	local moteCols = { C.cyan, C.pink, C.violet, rgb(255, 240, 180) }
	for i = 1, 10 do
		local th = rng:NextNumber(0.15, PI - 0.15)
		local r = rng:NextNumber(6.8, 12.0)
		local p = V3(r * math.cos(th), math.max(r * math.sin(th), 1.5), rng:NextNumber(-1.4, 1.4))
		if math.abs(p.X) > 11.5 then
			p = V3(math.sign(p.X) * 11.5, p.Y, p.Z)
		end
		ball(motes, rng:NextNumber(0.25, 0.45), p, M.Neon, moteCols[i % 4 + 1], { Transparency = 0.1, decor = true })
	end
	motes.WorldPivot = CF(0, 6, 0)
end

return { items = items }
