-- Garden-theme decorations: flower pot, gnome, birdhouse, topiary, rose arch,
-- sundial, Victorian greenhouse, cherry blossom tree and the Eternal Bloom tree.
-- Each builder adds parts to `model` around the origin, base at Y = 0, inside
-- `size`, front facing -Z. See docs/ART_STYLE.md.

local Build = require(script.Parent.Parent.Parent.Parent.Util.Build)

local M = Enum.Material
local rad = math.rad
local V3 = Vector3.new
local CF = CFrame.new
local ANG = CFrame.Angles
local TAU = math.pi * 2

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

local PAL = {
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
	cobble = rgb(132, 124, 112),
	lamp = rgb(255, 196, 128),
	moss = rgb(88, 118, 54),
	soil = rgb(82, 60, 44),
	marble = rgb(232, 228, 220),
	gold = rgb(222, 176, 74),
	whiteIron = rgb(234, 230, 220),
	pink = rgb(255, 140, 200),
	cyan = rgb(110, 230, 255),
	violet = rgb(170, 120, 255),
}

local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"

local function vary(c: Color3, rng: Random, h: number?, s: number?, v: number?): Color3
	return Build.vary(c, rng, h, s, v)
end

local function tilt(rng: Random, deg: number?): CFrame
	local d = deg or 3
	return ANG(rad(rng:NextNumber(-d, d)), rad(rng:NextNumber(-d, d)), rad(rng:NextNumber(-d, d)))
end

-- d: nil/false = solid (collides), true = decor, "nc" = no collision but still
-- clickable and shadow-casting.
local function props(parent: Instance, color: Color3, mat: Enum.Material, d: any, extra: { [string]: any }?)
	local p: { [string]: any } = { Color = color, Material = mat, Parent = parent }
	if d == true then
		p.decor = true
	elseif d == "nc" then
		p.CanCollide = false
	end
	if extra then
		for k, v in extra do
			p[k] = v
		end
	end
	return p
end

local function box(parent, size, cf, color, mat, d, extra)
	local p = props(parent, color, mat, d, extra)
	p.Size = size
	p.CFrame = cf
	return Build.part(p)
end

local function wedge(parent, size, cf, color, mat, d, extra)
	local p = props(parent, color, mat, d, extra)
	p.Size = size
	p.CFrame = cf
	return Build.wedge(p)
end

local function ball(parent, dia, pos, color, mat, d, extra)
	local p = props(parent, color, mat, d, extra)
	p.Diameter = dia
	p.CFrame = if typeof(pos) == "Vector3" then CF(pos) else pos
	return Build.ball(p)
end

local function cyl(parent, h, dia, cf, color, mat, d, extra)
	local p = props(parent, color, mat, d, extra)
	p.Height = h
	p.Diameter = dia
	p.CFrame = cf
	return Build.cylinder(p)
end

local function rod(parent, a, b, dia, color, mat, d, extra)
	return Build.cylinderBetween(a, b, dia, props(parent, color, mat, d, extra))
end

local function bar(parent, a, b, w, t, color, mat, d, up, extra)
	local p = props(parent, color, mat, d, extra)
	p.Width = w
	p.Thickness = t
	return Build.beam(a, b, p, up)
end

-- Isosceles triangle in the local XY plane of cf, base centred on cf, apex up.
local function gable(parent, width, height, thick, cf, color, mat, d, extra)
	wedge(parent, V3(thick, height, width / 2), cf * CF(-width / 4, height / 2, 0) * ANG(0, rad(90), 0), color, mat, d, extra)
	wedge(parent, V3(thick, height, width / 2), cf * CF(width / 4, height / 2, 0) * ANG(0, rad(-90), 0), color, mat, d, extra)
end

-- A tuft of grass blades for ground contact.
local function tuft(parent, pos: Vector3, rng: Random, scale: number?, color: Color3?)
	local s = scale or 1
	for i = 1, 3 do
		local h = (0.45 + rng:NextNumber() * 0.35) * s
		local a = i * 2.1 + rng:NextNumber()
		box(
			parent,
			V3(0.07 * s, h, 0.2 * s),
			CF(pos + V3(0, h / 2, 0)) * ANG(0, a, 0) * ANG(rad(rng:NextNumber(-22, 22)), 0, rad(rng:NextNumber(-22, 22))),
			vary(color or PAL.grass, rng, 0.03, 0.08, 0.12),
			M.Grass,
			true
		)
	end
end

-- Keeps a ball of radius r centred at pos inside the item's size box.
local function fit(pos: Vector3, r: number, size: Vector3): Vector3
	local hx, hz = size.X / 2 - r, size.Z / 2 - r
	return V3(math.clamp(pos.X, -hx, hx), math.clamp(pos.Y, r, size.Y - r), math.clamp(pos.Z, -hz, hz))
end

local function light(part: BasePart, kind: string, range: number, brightness: number, color: Color3?)
	return Build.light(part, kind, {
		Color = color or PAL.lamp,
		Range = range,
		Brightness = brightness,
		Shadows = false,
	})
end

local function seq(points: { { number } }): NumberSequence
	local kps = {}
	for _, pt in points do
		table.insert(kps, NumberSequenceKeypoint.new(pt[1], pt[2]))
	end
	return NumberSequence.new(kps)
end

local function emitter(part: BasePart, o: { [string]: any }): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Texture = o.texture or SPARKLE
	e.Rate = o.rate or 5
	e.Lifetime = NumberRange.new(o.life[1], o.life[2])
	e.Speed = NumberRange.new(o.speed[1], o.speed[2])
	e.SpreadAngle = o.spread or Vector2.new(180, 180)
	e.Size = o.size or NumberSequence.new(0.3)
	e.Transparency = o.transparency or seq({ { 0, 1 }, { 0.2, 0.2 }, { 0.8, 0.4 }, { 1, 1 } })
	e.Color = o.color or ColorSequence.new(PAL.lamp)
	e.LightEmission = o.lightEmission or 0.6
	e.Acceleration = o.accel or Vector3.zero
	e.Drag = o.drag or 0
	e.Rotation = NumberRange.new(0, 360)
	e.RotSpeed = NumberRange.new(-60, 60)
	e.EmissionDirection = o.dir or Enum.NormalId.Top
	if o.volume then
		e.Shape = Enum.ParticleEmitterShape.Box
		e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	end
	e.Parent = part
	return e
end

-- An invisible part to host emitters and lights.
local function anchorPart(parent, size: Vector3, cf: CFrame): Part
	return box(parent, size, cf, PAL.cream, M.SmoothPlastic, true, { Transparency = 1, Name = "FX" })
end

local function motionModel(parent: Instance, name: string, tag: string, attrs: { [string]: any }): Model
	local m = Build.model(name, parent)
	for k, v in attrs do
		m:SetAttribute(k, v)
	end
	m:AddTag(tag)
	return m
end

local items = {}

-------------------------------------------------------------------------------
-- Common: Terracotta Flower Pot (3 x 3 x 3)
-------------------------------------------------------------------------------
items.deco_flowerpot = function(model: Model, size: Vector3, rng: Random)
	local terra = PAL.terracotta
	cyl(model, 0.12, 2.5, CF(0, 0.06, 0), vary(rgb(160, 84, 56), rng), M.Concrete, true)
	cyl(model, 0.35, 1.7, CF(0, 0.29, 0), vary(terra, rng, 0.01, 0.04, 0.05), M.Concrete)
	cyl(model, 0.5, 1.95, CF(0, 0.7, 0), vary(terra, rng, 0.01, 0.04, 0.05), M.Concrete)
	cyl(model, 0.5, 2.15, CF(0, 1.15, 0), vary(terra, rng, 0.01, 0.04, 0.05), M.Concrete)
	-- glazed band and rolled rim
	cyl(model, 0.14, 2.2, CF(0, 0.98, 0), rgb(58, 96, 120), M.SmoothPlastic, true, { Reflectance = 0.06 })
	cyl(model, 0.06, 2.42, CF(0, 1.38, 0), vary(rgb(150, 76, 50), rng), M.Concrete, true)
	cyl(model, 0.36, 2.5, CF(0, 1.58, 0), vary(terra, rng, 0.01, 0.04, 0.05), M.Concrete)
	cyl(model, 0.1, 2.24, CF(0, 1.74, 0), PAL.soil, M.Ground, true)
	-- geranium foliage
	for i = 1, 6 do
		local a = i / 6 * TAU + rng:NextNumber(-0.3, 0.3)
		local r = 0.55
		ball(model, rng:NextNumber(0.8, 1.0), V3(math.cos(a) * r, 2.0 + rng:NextNumber(0, 0.2), math.sin(a) * r), vary(PAL.leaf, rng), M.LeafyGrass, true)
	end
	ball(model, 1.1, V3(0, 2.25, 0), vary(PAL.leafLight, rng), M.LeafyGrass, true)
	-- red flower clusters
	local reds = { rgb(196, 46, 52), rgb(214, 66, 70), rgb(232, 98, 110) }
	for c = 1, 5 do
		local a = c / 5 * TAU + rng:NextNumber(-0.4, 0.4)
		local r = rng:NextNumber(0.3, 0.7)
		local base = V3(math.cos(a) * r, rng:NextNumber(2.45, 2.6), math.sin(a) * r)
		local col = reds[rng:NextInteger(1, #reds)]
		for _ = 1, 3 do
			local off = V3(rng:NextNumber(-0.15, 0.15), rng:NextNumber(0, 0.14), rng:NextNumber(-0.15, 0.15))
			ball(model, rng:NextNumber(0.26, 0.34), base + off, vary(col, rng, 0.01, 0.05, 0.08), M.Fabric, true)
		end
	end
	-- trailing leaves over the rim
	for i = 1, 3 do
		local a = i / 3 * TAU + 0.6
		ball(model, 0.45, V3(math.cos(a) * 1.15, 1.62, math.sin(a) * 1.15), vary(PAL.leafLight, rng), M.LeafyGrass, true)
	end
end

-------------------------------------------------------------------------------
-- Common: Garden Gnome (2 x 3 x 2)
-------------------------------------------------------------------------------
items.deco_gnome = function(model: Model, size: Vector3, rng: Random)
	local skin = rgb(232, 184, 150)
	local blue = vary(rgb(52, 92, 150), rng, 0.01, 0.04, 0.04)
	local red = vary(rgb(184, 44, 40), rng, 0.01, 0.04, 0.04)
	cyl(model, 0.3, 1.8, CF(0, 0.15, 0) * ANG(0, rng:NextNumber(0, 3), 0), vary(PAL.stone, rng), M.Rock)
	ball(model, 0.5, V3(0.55, 0.22, 0.35), vary(PAL.moss, rng), M.Grass, true)
	ball(model, 0.4, V3(-0.6, 0.2, 0.2), vary(PAL.moss, rng), M.Grass, true)
	tuft(model, V3(0.7, 0.1, -0.45), rng, 0.6)
	tuft(model, V3(-0.65, 0.1, -0.4), rng, 0.6)
	-- boots and trousers
	for _, s in { -1, 1 } do
		box(model, V3(0.34, 0.24, 0.5), CF(s * 0.21, 0.42, -0.08), rgb(70, 48, 34), M.Leather, true)
	end
	cyl(model, 0.3, 0.72, CF(0, 0.66, 0), rgb(98, 72, 48), M.Fabric)
	-- tunic, flare and belt
	cyl(model, 0.12, 1.0, CF(0, 0.78, 0), blue, M.Plaster, true)
	cyl(model, 0.72, 0.92, CF(0, 1.12, 0), blue, M.Plaster)
	cyl(model, 0.12, 0.96, CF(0, 0.98, 0), rgb(60, 42, 30), M.Leather, true)
	box(model, V3(0.2, 0.16, 0.06), CF(0, 0.98, -0.48), PAL.brass, M.Metal, true)
	-- arms and hands
	for _, s in { -1, 1 } do
		rod(model, V3(s * 0.43, 1.38, 0), V3(s * 0.38, 1.0, -0.28), 0.24, blue, M.Plaster, true)
		ball(model, 0.22, V3(s * 0.36, 0.94, -0.34), skin, M.Plaster, true)
	end
	-- head, beard, nose, eyes
	ball(model, 0.62, V3(0, 1.66, 0), skin, M.Plaster)
	ball(model, 0.58, V3(0, 1.46, -0.12), PAL.cream, M.Plaster, true)
	ball(model, 0.4, V3(0, 1.24, -0.18), PAL.cream, M.Plaster, true)
	ball(model, 0.24, V3(0, 1.08, -0.22), PAL.cream, M.Plaster, true)
	ball(model, 0.19, V3(0, 1.62, -0.31), rgb(226, 148, 128), M.Plaster, true)
	for _, s in { -1, 1 } do
		box(model, V3(0.07, 0.08, 0.04), CF(s * 0.11, 1.72, -0.28), rgb(34, 28, 28), M.SmoothPlastic, true)
		box(model, V3(0.14, 0.05, 0.05), CF(s * 0.12, 1.8, -0.27) * ANG(0, 0, rad(s * -12)), PAL.cream, M.Plaster, true)
	end
	-- tall red cap, leaning forward
	local layers = { { 0.7, 0.14, 1.9 }, { 0.58, 0.18, 2.04 }, { 0.46, 0.18, 2.2 }, { 0.34, 0.18, 2.36 }, { 0.22, 0.18, 2.52 } }
	for i, l in layers do
		cyl(model, l[2], l[1], CF(0, l[3], -0.025 * i), red, M.Plaster, i > 1)
	end
	ball(model, 0.16, V3(0, 2.66, -0.16), red, M.Plaster, true)
end

-------------------------------------------------------------------------------
-- Uncommon: Painted Birdhouse (3 x 8 x 3)
-------------------------------------------------------------------------------
items.deco_birdhouse = function(model: Model, size: Vector3, rng: Random)
	local green = vary(rgb(108, 148, 112), rng, 0.01, 0.04, 0.04)
	local roofCol = rgb(150, 64, 48)
	cyl(model, 0.3, 1.3, CF(0, 0.15, 0), vary(PAL.stone, rng), M.Cobblestone)
	for i = 1, 3 do
		local a = i / 3 * TAU + 0.4
		ball(model, rng:NextNumber(0.4, 0.55), V3(math.cos(a) * 0.85, 0.15, math.sin(a) * 0.85), vary(PAL.stone, rng), M.Rock, true)
	end
	tuft(model, V3(-0.9, 0, -0.6), rng, 0.8)
	tuft(model, V3(0.8, 0, 0.7), rng, 0.8)
	-- post and braces
	box(model, V3(0.42, 5.0, 0.42), CF(0, 2.7, 0) * ANG(0, rad(rng:NextNumber(-3, 3)), 0), vary(PAL.oak, rng), M.Wood)
	bar(model, V3(0, 4.3, 0), V3(-0.85, 5.18, 0), 0.16, 0.16, vary(PAL.timber, rng), M.Wood, true)
	bar(model, V3(0, 4.3, 0), V3(0.85, 5.18, 0), 0.16, 0.16, vary(PAL.timber, rng), M.Wood, true)
	box(model, V3(2.4, 0.18, 2.4), CF(0, 5.29, 0), vary(PAL.oak, rng), M.WoodPlanks)
	-- house body with cream trim
	box(model, V3(1.8, 1.6, 1.6), CF(0, 6.18, 0), green, M.WoodPlanks)
	box(model, V3(1.9, 0.12, 1.7), CF(0, 5.44, 0), PAL.cream, M.WoodPlanks, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			box(model, V3(0.14, 1.62, 0.14), CF(sx * 0.9, 6.18, sz * 0.8), PAL.cream, M.Wood, true)
		end
	end
	gable(model, 1.8, 0.75, 1.6, CF(0, 6.98, 0), green, M.WoodPlanks)
	-- roof
	local theta = math.atan2(0.75, 0.9)
	for _, s in { -1, 1 } do
		local panel = CF(s * 0.55, 7.35, 0) * ANG(0, 0, -s * theta)
		box(model, V3(1.55, 0.12, 2.1), panel, vary(roofCol, rng), M.RoofShingles)
		for k = -1, 1 do
			box(model, V3(0.46, 0.05, 2.16), panel * CF(k * 0.5, 0.08, 0), vary(roofCol, rng, 0.01, 0.06, 0.1), M.RoofShingles, true)
		end
	end
	cyl(model, 2.2, 0.2, CF(0, 7.76, 0) * ANG(rad(90), 0, 0), vary(PAL.timber, rng), M.Wood, true)
	-- entrance, perch and a little bluebird
	cyl(model, 0.04, 0.58, CF(0, 6.35, -0.81) * ANG(rad(90), 0, 0), PAL.cream, M.Wood, true)
	cyl(model, 0.06, 0.45, CF(0, 6.35, -0.83) * ANG(rad(90), 0, 0), rgb(40, 32, 28), M.SmoothPlastic, true)
	rod(model, V3(0, 5.95, -0.8), V3(0, 5.95, -1.2), 0.08, PAL.oak, M.Wood, true)
	ball(model, 0.26, V3(0.02, 6.1, -1.08), rgb(72, 112, 172), M.Fabric, true)
	ball(model, 0.17, V3(0.02, 6.27, -1.14), rgb(72, 112, 172), M.Fabric, true)
	ball(model, 0.16, V3(0.02, 6.06, -1.15), rgb(214, 126, 74), M.Fabric, true)
	-- side windows with flower boxes
	for _, s in { -1, 1 } do
		box(model, V3(0.05, 0.42, 0.42), CF(s * 0.91, 6.38, 0), PAL.cream, M.Wood, true)
		box(model, V3(0.06, 0.3, 0.3), CF(s * 0.92, 6.38, 0), rgb(48, 44, 40), M.Glass, true)
		box(model, V3(0.22, 0.16, 0.62), CF(s * 1.0, 6.04, 0), vary(PAL.terracotta, rng), M.WoodPlanks, true)
		for k = -1, 1 do
			ball(model, 0.18, V3(s * 1.0, 6.18, k * 0.2), if k == 0 then rgb(240, 220, 120) else rgb(214, 92, 120), M.Fabric, true)
		end
	end
	-- chimney
	box(model, V3(0.24, 0.42, 0.24), CF(0.45, 7.72, 0.45), vary(rgb(150, 84, 62), rng), M.Brick, true)
	box(model, V3(0.3, 0.06, 0.3), CF(0.45, 7.95, 0.45), PAL.stone, M.Concrete, true)
	-- ivy climbing the post
	for i = 1, 6 do
		local a = i * 1.7
		ball(model, rng:NextNumber(0.26, 0.36), V3(math.cos(a) * 0.24, 0.6 + i * 0.6, math.sin(a) * 0.24), vary(PAL.leaf, rng), M.LeafyGrass, true)
	end
end

-------------------------------------------------------------------------------
-- Uncommon: Topiary Spiral (4 x 9 x 4)
-------------------------------------------------------------------------------
items.deco_topiary = function(model: Model, size: Vector3, rng: Random)
	local paint = vary(rgb(70, 98, 74), rng, 0.01, 0.03, 0.03)
	local copper = rgb(184, 115, 51)
	box(model, V3(2.7, 0.15, 2.7), CF(0, 0.075, 0), PAL.timber, M.Wood)
	box(model, V3(2.5, 1.4, 2.5), CF(0, 0.85, 0), paint, M.WoodPlanks)
	box(model, V3(2.76, 0.14, 2.76), CF(0, 1.6, 0), PAL.cream, M.Wood, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			box(model, V3(0.3, 1.62, 0.3), CF(sx * 1.25, 0.86, sz * 1.25), PAL.cream, M.Wood, true)
			ball(model, 0.3, V3(sx * 1.25, 1.82, sz * 1.25), copper, M.Metal, true)
		end
	end
	-- raised panels
	for i = 0, 3 do
		local a = i * math.pi / 2
		box(model, V3(1.8, 0.9, 0.05), ANG(0, a, 0) * CF(0, 0.85, -1.27), vary(paint, rng, 0, 0.02, 0.06), M.WoodPlanks, true)
	end
	box(model, V3(2.3, 0.08, 2.3), CF(0, 1.62, 0), PAL.soil, M.Ground, true)
	rod(model, V3(0, 1.6, 0), V3(0, 8.3, 0), 0.24, PAL.timber, M.Wood, true)
	-- the spiral
	local n = 24
	for i = 1, n do
		local t = (i - 1) / (n - 1)
		local y = 2.4 + t * 5.4
		local r = 0.8 * (1 - t) + 0.2
		local d = 1.4 * (1 - t) + 0.55
		local a = t * TAU * 3
		ball(model, d, CF(math.cos(a) * r, y, math.sin(a) * r) * tilt(rng, 10), vary(PAL.leaf, rng, 0.02, 0.06, 0.1), M.LeafyGrass, "nc")
	end
	ball(model, 0.62, V3(0, 8.3, 0), vary(PAL.leafLight, rng), M.LeafyGrass, "nc")
	for i = 1, 3 do
		local a = i * 2.1
		ball(model, 0.35, V3(math.cos(a) * 0.8, 1.66, math.sin(a) * 0.8), vary(PAL.moss, rng), M.Grass, true)
	end
end

-------------------------------------------------------------------------------
-- Rare: Rose Arbor Arch (8 x 11 x 4)
-------------------------------------------------------------------------------
items.deco_rose_arch = function(model: Model, size: Vector3, rng: Random)
	local white = rgb(236, 232, 222)
	local granite = rgb(112, 114, 122)
	local R, postH = 3.0, 7.2
	-- flagstones through the arch
	for _, x in { -1.4, 0.1, 1.5 } do
		box(model, V3(1.2 + rng:NextNumber(0, 0.3), 0.1, 1.9 + rng:NextNumber(0, 0.4)), CF(x + rng:NextNumber(-0.1, 0.1), 0.05, rng:NextNumber(-0.15, 0.15)) * ANG(0, rad(rng:NextNumber(-8, 8)), 0), vary(PAL.cobble, rng), M.Slate, true)
	end
	-- polished granite plinths and posts
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			box(model, V3(0.9, 0.6, 0.9), CF(sx * R, 0.3, sz * 1.2), vary(granite, rng, 0, 0.02, 0.04), M.Granite, false, { Reflectance = 0.06 })
			box(model, V3(1.0, 0.1, 1.0), CF(sx * R, 0.65, sz * 1.2), PAL.brass, M.Metal, true)
			box(model, V3(0.32, postH - 0.7, 0.32), CF(sx * R, (0.7 + postH) / 2, sz * 1.2), white, M.Wood)
		end
		-- side lattice
		for k = 1, 4 do
			box(model, V3(0.12, 0.12, 2.4), CF(sx * R, 1.0 + k * 1.25, 0), white, M.Wood, true)
		end
		bar(model, V3(sx * R, 1.2, -1.15), V3(sx * R, 6.6, 1.15), 0.1, 0.1, white, M.Wood, true)
		bar(model, V3(sx * R, 1.2, 1.15), V3(sx * R, 6.6, -1.15), 0.1, 0.1, white, M.Wood, true)
	end
	-- twin arches and crossbars
	local segs = 7
	for _, z in { -1.2, 1.2 } do
		for k = 0, segs - 1 do
			local t0, t1 = k / segs * math.pi, (k + 1) / segs * math.pi
			local p0 = V3(R * math.cos(t0), postH + R * math.sin(t0), z)
			local p1 = V3(R * math.cos(t1), postH + R * math.sin(t1), z)
			bar(model, p0, p1, 0.3, 0.3, white, M.Wood, "nc", Vector3.zAxis)
		end
	end
	for j = 0, 6 do
		local t = j / 6 * math.pi
		local x, y = R * math.cos(t), postH + R * math.sin(t)
		box(model, V3(0.16, 0.16, 2.7), CF(x, y + 0.2, 0), white, M.Wood, true)
	end
	box(model, V3(0.9, 0.45, 0.08), CF(0, postH + R - 0.55, -1.38), PAL.brass, M.Metal, true, { Reflectance = 0.1 })
	-- climbing foliage and roses
	local roseCols = { rgb(196, 40, 60), rgb(222, 92, 122), rgb(240, 206, 206), rgb(176, 30, 50) }
	for _ = 1, 22 do
		local pos, out
		if rng:NextNumber() < 0.4 then
			local sx = if rng:NextNumber() < 0.5 then -1 else 1
			local sz = if rng:NextNumber() < 0.5 then -1 else 1
			pos = V3(sx * R + rng:NextNumber(-0.2, 0.2), rng:NextNumber(1.0, postH), sz * 1.2 + rng:NextNumber(-0.3, 0.3))
			out = V3(sx, 0, 0)
		else
			local t = rng:NextNumber(0.1, 0.9) * math.pi
			pos = V3(R * math.cos(t), postH + R * math.sin(t), rng:NextNumber(-1.35, 1.35))
			out = V3(math.cos(t), math.sin(t), 0)
		end
		local d = rng:NextNumber(0.55, 0.8)
		pos = fit(pos + out * 0.1, d / 2, size)
		ball(model, d, pos, vary(PAL.leaf, rng, 0.02, 0.06, 0.12), M.LeafyGrass, true)
		if rng:NextNumber() < 0.65 then
			local rp = fit(pos + out * 0.3 + V3(0, 0.1, rng:NextNumber(-0.2, 0.2)), 0.18, size)
			ball(model, rng:NextNumber(0.28, 0.36), rp, vary(roseCols[rng:NextInteger(1, #roseCols)], rng, 0.01, 0.05, 0.06), M.Fabric, true)
		end
	end
end

-------------------------------------------------------------------------------
-- Rare: Bronze Sundial (4 x 6 x 4)
-------------------------------------------------------------------------------
items.deco_sundial = function(model: Model, size: Vector3, rng: Random)
	local granite = rgb(128, 126, 122)
	local lime = rgb(206, 198, 180)
	local bronze = rgb(150, 104, 62)
	local verdigris = rgb(92, 140, 118)
	for i = 1, 4 do
		local a = i / 4 * TAU + 0.4
		box(model, V3(0.9, 0.08, 0.7), CF(math.cos(a) * 1.55, 0.04, math.sin(a) * 1.55) * ANG(0, -a + rng:NextNumber(-0.2, 0.2), 0), vary(PAL.cobble, rng), M.Slate, true)
	end
	-- octagonal steps
	for _, step in { { 2.6, 0.35, 0.175 }, { 2.0, 0.3, 0.5 } } do
		for k = 0, 1 do
			box(model, V3(step[1], step[2], step[1]), CF(0, step[3], 0) * ANG(0, k * math.pi / 4, 0), vary(granite, rng, 0, 0.02, 0.04), M.Granite, false, { Reflectance = 0.05 })
		end
	end
	-- fluted column
	cyl(model, 3.9, 1.1, CF(0, 2.6, 0), lime, M.Limestone)
	for i = 0, 7 do
		local a = i / 8 * TAU
		box(model, V3(0.1, 3.6, 0.1), CF(math.cos(a) * 0.55, 2.6, math.sin(a) * 0.55) * ANG(0, -a, 0), vary(lime, rng, 0, 0.02, 0.05), M.Limestone, true)
	end
	cyl(model, 0.12, 1.3, CF(0, 0.72, 0), lime, M.Limestone, true)
	cyl(model, 0.12, 1.3, CF(0, 4.5, 0), lime, M.Limestone, true)
	for k = 0, 1 do
		box(model, V3(1.7, 0.25, 1.7), CF(0, 4.675, 0) * ANG(0, k * math.pi / 4, 0), vary(granite, rng, 0, 0.02, 0.04), M.Granite, false, { Reflectance = 0.05 })
	end
	-- dial plate
	cyl(model, 0.14, 2.0, CF(0, 4.86, 0), vary(bronze, rng, 0, 0.03, 0.03), M.Metal, false, { Reflectance = 0.08 })
	cyl(model, 0.12, 1.86, CF(0, 4.88, 0), bronze, M.Metal, true)
	cyl(model, 0.02, 1.5, CF(0, 4.94, 0), verdigris, M.CorrodedMetal, true)
	for i = 0, 11 do
		local a = i / 12 * TAU
		box(model, V3(0.06, 0.03, 0.22), CF(math.cos(a) * 0.82, 4.95, math.sin(a) * 0.82) * ANG(0, -a + math.pi / 2, 0), PAL.brass, M.Metal, true)
	end
	wedge(model, V3(0.08, 0.7, 0.9), CF(0, 5.29, 0.05), bronze, M.Metal, true, { Reflectance = 0.1 })
	ball(model, 0.16, V3(0, 5.62, 0.5), PAL.brass, M.Metal, true)
	cyl(model, 0.06, 0.22, CF(0, 4.97, 0), PAL.brass, M.Metal, true)
	-- moss and ivy at the foot
	for i = 1, 5 do
		local a = i / 5 * TAU + rng:NextNumber(0, 0.5)
		ball(model, rng:NextNumber(0.3, 0.45), V3(math.cos(a) * 1.25, 0.36, math.sin(a) * 1.25), vary(PAL.moss, rng), M.Grass, true)
	end
	tuft(model, V3(1.6, 0, 0.3), rng, 0.8)
	tuft(model, V3(-1.5, 0, -0.9), rng, 0.8)
end

-------------------------------------------------------------------------------
-- Epic: Victorian Greenhouse (14 x 13.5 x 10)
-------------------------------------------------------------------------------
items.deco_greenhouse = function(model: Model, size: Vector3, rng: Random)
	local white = PAL.whiteIron
	local brick = rgb(150, 84, 62)
	local lime = rgb(214, 206, 188)
	local fx, fz = 6.25, 4.25 -- frame lines
	local plinthH, eaveY, ridgeY = 1.4, 8.9, 12.2
	local doorX, doorY, railY = 2.25, 6.95, 5.4 -- half the doorway, the bar over it, the rail round the walls
	local sideW, sideX = fx - doorX, (fx + doorX) / 2 -- the walls beside the door
	local glassProps = { Transparency = 0.6, Reflectance = 0.08, CastShadow = false }
	local glassCol = rgb(206, 228, 222)

	-- floor and brick path
	box(model, V3(13, 0.2, 9), CF(0, 0.1, 0), vary(PAL.slate, rng), M.Slate)
	box(model, V3(1.8, 0.04, 8), CF(0, 0.22, 0), vary(brick, rng), M.Brick, true)
	-- brick plinth walls with limestone coping
	local walls = {
		{ V3(13, plinthH, 0.5), V3(0, 0, fz) },
		{ V3(0.5, plinthH, 8), V3(-fx, 0, 0) },
		{ V3(0.5, plinthH, 8), V3(fx, 0, 0) },
		{ V3(sideW, plinthH, 0.5), V3(-sideX, 0, -fz) },
		{ V3(sideW, plinthH, 0.5), V3(sideX, 0, -fz) },
	}
	for _, w in walls do
		box(model, w[1], CF(w[2] + V3(0, plinthH / 2, 0)), vary(brick, rng, 0.01, 0.04, 0.05), M.Brick)
		box(model, V3(w[1].X + 0.12, 0.15, w[1].Z + 0.12), CF(w[2] + V3(0, plinthH + 0.075, 0)), lime, M.Limestone, true)
	end
	-- glass walls
	local gy0 = plinthH + 0.15
	local gh = eaveY - gy0
	local gy = gy0 + gh / 2
	box(model, V3(12.5, gh, 0.1), CF(0, gy, fz), glassCol, M.Glass, false, glassProps)
	box(model, V3(0.1, gh, 8.5), CF(-fx, gy, 0), glassCol, M.Glass, false, glassProps)
	box(model, V3(0.1, gh, 8.5), CF(fx, gy, 0), glassCol, M.Glass, false, glassProps)
	box(model, V3(sideW, gh, 0.1), CF(-sideX, gy, -fz), glassCol, M.Glass, false, glassProps)
	box(model, V3(sideW, gh, 0.1), CF(sideX, gy, -fz), glassCol, M.Glass, false, glassProps)
	-- stained glass over the door (Epic violet)
	box(model, V3(2 * doorX, eaveY - doorY, 0.1), CF(0, (eaveY + doorY) / 2, -fz), rgb(150, 110, 196), M.Glass, false, { Transparency = 0.4, Reflectance = 0.06 })
	-- white iron posts
	local postH = eaveY - plinthH
	local postY = plinthH + postH / 2
	for i = 0, 6 do
		local x = -fx + i * (2 * fx / 6)
		box(model, V3(0.22, postH, 0.22), CF(x, postY, fz), white, M.Metal, "nc")
	end
	for _, x in { -fx, -4.2, -doorX, doorX, 4.2, fx } do
		box(model, V3(0.22, postH, 0.22), CF(x, postY, -fz), white, M.Metal, "nc")
	end
	for _, sx in { -1, 1 } do
		for _, z in { -1.45, 1.45 } do
			box(model, V3(0.22, postH, 0.22), CF(sx * fx, postY, z), white, M.Metal, "nc")
		end
	end
	-- transoms
	box(model, V3(12.5, 0.14, 0.16), CF(0, railY, fz), white, M.Metal, true)
	box(model, V3(0.16, 0.14, 8.5), CF(-fx, railY, 0), white, M.Metal, true)
	box(model, V3(0.16, 0.14, 8.5), CF(fx, railY, 0), white, M.Metal, true)
	for _, sx in { -1, 1 } do
		box(model, V3(sideW, 0.14, 0.16), CF(sx * sideX, railY, -fz), white, M.Metal, true)
	end
	box(model, V3(2 * doorX, 0.2, 0.2), CF(0, doorY, -fz), white, M.Metal, true)
	-- top plates
	box(model, V3(12.8, 0.25, 0.32), CF(0, eaveY, fz), white, M.Metal, "nc")
	box(model, V3(12.8, 0.25, 0.32), CF(0, eaveY, -fz), white, M.Metal, "nc")
	box(model, V3(0.32, 0.25, 8.8), CF(-fx, eaveY, 0), white, M.Metal, "nc")
	box(model, V3(0.32, 0.25, 8.8), CF(fx, eaveY, 0), white, M.Metal, "nc")
	-- glass roof
	local e = eaveY + 0.12
	local rise, run = ridgeY - e, fz
	local theta = math.atan2(rise, run)
	local L = math.sqrt(rise * rise + run * run)
	box(model, V3(12.5, 0.1, L), CF(0, (e + ridgeY) / 2, -run / 2) * ANG(-theta, 0, 0), glassCol, M.Glass, false, glassProps)
	box(model, V3(12.5, 0.1, L), CF(0, (e + ridgeY) / 2, run / 2) * ANG(theta, 0, 0), glassCol, M.Glass, false, glassProps)
	for i = 0, 6 do
		local x = -fx + i * (2 * fx / 6)
		for _, sz in { -1, 1 } do
			bar(model, V3(x, e, sz * fz), V3(x, ridgeY, 0), 0.16, 0.2, white, M.Metal, true)
		end
	end
	box(model, V3(12.9, 0.3, 0.3), CF(0, ridgeY + 0.05, 0), white, M.Metal, "nc")
	-- cresting and finials
	for i = 0, 6 do
		local x = -5.4 + i * 1.8
		box(model, V3(0.08, 0.45, 0.08), CF(x, ridgeY + 0.42, 0), PAL.iron, M.Metal, true)
	end
	for _, sx in { -1, 1 } do
		cyl(model, 0.6, 0.14, CF(sx * 6.3, ridgeY + 0.5, 0), white, M.Metal, true)
		ball(model, 0.42, V3(sx * 6.3, ridgeY + 0.95, 0), rgb(112, 64, 150), M.Metal, true, { Reflectance = 0.15 })
	end
	-- gable glass and centre posts
	for _, sx in { -1, 1 } do
		gable(model, 8.5, rise, 0.1, CF(sx * fx, e, 0) * ANG(0, rad(90), 0), glassCol, M.Glass, false, glassProps)
		box(model, V3(0.2, rise, 0.2), CF(sx * fx, e + rise / 2, 0), white, M.Metal, true)
	end
	-- glazed doors, open inward
	for _, s in { -1, 1 } do
		local hinge = CF(s * doorX, 0.25, -fz) * ANG(0, rad(s * 88), 0)
		local function leaf(cf)
			return hinge * CF(-s * 1.05, 0, 0) * cf
		end
		box(model, V3(2.1, 0.9, 0.08), leaf(CF(0, 0.45, 0)), white, M.Metal, "nc")
		box(model, V3(2.1, 0.12, 0.08), leaf(CF(0, 6.4, 0)), white, M.Metal, true)
		box(model, V3(0.1, 6.4, 0.08), leaf(CF(-s * 1.0, 3.2, 0)), white, M.Metal, true)
		box(model, V3(1.9, 5.4, 0.05), leaf(CF(0, 3.6, 0)), glassCol, M.Glass, true, glassProps)
		ball(model, 0.12, leaf(CF(-s * 0.9, 2.8, -0.08)), PAL.brass, M.Metal, true)
	end
	box(model, V3(2 * doorX + 0.2, 0.25, 0.7), CF(0, 0.125, -4.65), lime, M.Limestone)
	-- potting benches
	box(model, V3(10, 0.15, 1.4), CF(0, 2.6, 3.3), vary(PAL.oak, rng), M.WoodPlanks)
	box(model, V3(10, 0.1, 1.2), CF(0, 0.95, 3.3), vary(PAL.oak, rng), M.WoodPlanks, true)
	for _, x in { -4.8, 4.8 } do
		for _, z in { 2.75, 3.85 } do
			box(model, V3(0.15, 2.35, 0.15), CF(x, 1.4, z), PAL.timber, M.Wood, true)
		end
	end
	box(model, V3(1.4, 0.15, 4.2), CF(-5.3, 2.6, -0.4), vary(PAL.oak, rng), M.WoodPlanks)
	box(model, V3(0.15, 2.35, 0.15), CF(-5.3, 1.4, -2.3), PAL.timber, M.Wood, true)
	-- pots and plants
	local flowers = { rgb(142, 84, 176), rgb(226, 120, 160), rgb(244, 214, 120), rgb(214, 70, 70) }
	local spots = { V3(-3.8, 0, 3.3), V3(-1.9, 0, 3.3), V3(0, 0, 3.3), V3(1.9, 0, 3.3), V3(3.8, 0, 3.3), V3(-5.3, 0, -1.6), V3(-5.3, 0, 0.6) }
	for i, sp in spots do
		local h = rng:NextNumber(0.5, 0.7)
		cyl(model, h, 0.7, CF(sp.X, 2.675 + h / 2, sp.Z), vary(PAL.terracotta, rng), M.Concrete, true)
		ball(model, rng:NextNumber(0.75, 1.0), V3(sp.X, 2.7 + h + 0.3, sp.Z), vary(PAL.leaf, rng), M.LeafyGrass, true)
		if i % 2 == 1 then
			ball(model, 0.42, V3(sp.X + 0.15, 2.7 + h + 0.65, sp.Z - 0.1), vary(flowers[rng:NextInteger(1, #flowers)], rng), M.Fabric, true)
		else
			ball(model, 0.6, V3(sp.X - 0.2, 2.7 + h + 0.5, sp.Z + 0.1), vary(PAL.leafLight, rng), M.LeafyGrass, true)
		end
	end
	-- big potted fern in the front corner
	cyl(model, 1.2, 1.4, CF(4.8, 0.8, -2.8), vary(PAL.terracotta, rng), M.Concrete)
	for i = 1, 4 do
		local a = i / 4 * TAU
		ball(model, 1.1, V3(4.8 + math.cos(a) * 0.45, 1.9 + (i % 2) * 0.3, -2.8 + math.sin(a) * 0.45), vary(PAL.leafLight, rng), M.LeafyGrass, true)
	end
	-- hanging basket
	rod(model, V3(1.5, ridgeY - 0.1, 0), V3(1.5, 9.8, 0), 0.05, PAL.iron, M.Metal, true)
	ball(model, 0.9, V3(1.5, 9.4, 0), rgb(120, 88, 58), M.Fabric, true)
	ball(model, 0.8, V3(1.5, 8.95, 0.1), vary(PAL.leaf, rng), M.LeafyGrass, true)
	-- copper watering can
	local copper = rgb(184, 115, 51)
	cyl(model, 0.7, 0.6, CF(-1.6, 0.55, -2.4), copper, M.Metal, true)
	rod(model, V3(-1.4, 0.4, -2.4), V3(-0.95, 0.9, -2.4), 0.1, copper, M.Metal, true)
	-- shrubs at the front corners
	for _, sx in { -1, 1 } do
		ball(model, 1.3, V3(sx * 6.3, 0.55, -4.6), vary(PAL.leaf, rng), M.LeafyGrass, true)
	end
end

-------------------------------------------------------------------------------
-- Blossom trees (Legendary cherry, Mythic Eternal Bloom)
-------------------------------------------------------------------------------
local function blossomTree(model: Model, size: Vector3, rng: Random, mythic: boolean)
	local s = size.Y / 20
	local bark = if mythic then rgb(150, 136, 172) else rgb(86, 58, 50)
	local trunkMat = M.Wood
	local pinks = if mythic
		then { rgb(255, 176, 220), rgb(222, 168, 255), rgb(176, 226, 255), rgb(255, 200, 236) }
		else { rgb(255, 183, 197), rgb(246, 160, 182), rgb(252, 206, 216), rgb(236, 140, 166) }

	-- base ring
	if mythic then
		cyl(model, 0.12, 7.2 * s, CF(0, 0.06, 0), PAL.cyan, M.ForceField, true, { Transparency = 0.2 })
		for i = 0, 9 do
			local a = i / 10 * TAU
			local st = box(model, V3(1.3, 0.7, 0.9) * s, CF(math.cos(a) * 3.9 * s, 0.35 * s, math.sin(a) * 3.9 * s) * ANG(0, -a, 0) * tilt(rng, 5), vary(rgb(62, 58, 76), rng), M.Basalt)
			st.Name = "RingStone"
			box(model, V3(0.9, 0.06, 0.12) * s, CF(math.cos(a) * 3.9 * s, 0.71 * s, math.sin(a) * 3.9 * s) * ANG(0, -a, 0), if i % 2 == 0 then PAL.cyan else PAL.violet, M.Neon, true)
		end
	else
		for i = 0, 7 do
			local a = i / 8 * TAU
			local seg = CF(math.cos(a) * 2.6 * s, 0, math.sin(a) * 2.6 * s) * ANG(0, -a + math.pi / 2, 0)
			box(model, V3(2.2, 0.8, 0.6) * s, seg * CF(0, 0.4 * s, 0), vary(PAL.marble, rng, 0, 0.02, 0.03), M.Marble, false, { Reflectance = 0.05 })
			box(model, V3(2.25, 0.08, 0.66) * s, seg * CF(0, 0.84 * s, 0), PAL.gold, M.Metal, true, { Reflectance = 0.15 })
		end
		box(model, V3(1.0, 0.4, 0.06) * s, CF(0, 0.45 * s, -2.95 * s), PAL.gold, M.Metal, true, { Reflectance = 0.2 })
	end
	cyl(model, 0.4 * s, 4.8 * s, CF(0, 0.2 * s, 0), PAL.soil, M.Ground, true)
	for i = 1, 4 do
		local a = i / 4 * TAU + 0.5
		ball(model, 0.8 * s, V3(math.cos(a) * 1.7 * s, 0.35 * s, math.sin(a) * 1.7 * s), vary(PAL.moss, rng), M.Grass, true)
	end
	-- root flare
	for i = 1, 5 do
		local a = i / 5 * TAU + rng:NextNumber(-0.2, 0.2)
		rod(model, V3(0, 1.4 * s, 0), V3(math.cos(a) * 1.7 * s, 0.25 * s, math.sin(a) * 1.7 * s), 0.6 * s, vary(bark, rng), trunkMat, true)
	end
	-- gnarled trunk
	local p = {
		V3(0, 0, 0),
		V3(0.35, 3.2, 0.2) * s,
		V3(-0.25, 6.2, 0.1) * s,
		V3(0.2, 8.4, -0.2) * s,
	}
	local dias = { 1.7 * s, 1.4 * s, 1.1 * s }
	for i = 1, 3 do
		rod(model, p[i], p[i + 1], dias[i], vary(bark, rng, 0.01, 0.03, 0.05), trunkMat)
		if i > 1 then
			ball(model, dias[i] * 1.02, p[i], vary(bark, rng, 0.01, 0.03, 0.05), trunkMat, true)
		end
	end
	-- branches and canopy clusters
	local clusters = {}
	local nb = 6
	for i = 1, nb do
		local a = i / nb * TAU + rng:NextNumber(-0.25, 0.25)
		local start = if i % 2 == 0 then p[3] else p[4]
		local r = rng:NextNumber(3.8, 5.0) * s
		local e1 = V3(math.cos(a) * r, rng:NextNumber(10.5, 12.5) * s, math.sin(a) * r)
		rod(model, start, e1, 0.55 * s, vary(bark, rng), trunkMat, "nc")
		local e2 = e1 + V3(math.cos(a + 0.3) * 1.4, 1.4, math.sin(a + 0.3) * 1.4) * s
		rod(model, e1, e2, 0.32 * s, vary(bark, rng), trunkMat, true)
		table.insert(clusters, e2)
	end
	table.insert(clusters, V3(0, 15.2 * s, 0))
	local canopyBalls = {}
	for ci, c in clusters do
		local count = if ci == #clusters then 5 else 6
		for _ = 1, count do
			local d = rng:NextNumber(3.0, 5.0) * s
			local off = V3(rng:NextNumber(-1.8, 1.8), rng:NextNumber(-1.0, 1.4), rng:NextNumber(-1.8, 1.8)) * s
			local pos = fit(c + off, d / 2, size)
			local col = vary(pinks[rng:NextInteger(1, #pinks)], rng, 0.01, 0.05, 0.05)
			local inner = rng:NextNumber() < 0.35
			ball(model, d, pos, if inner then vary(col, rng, 0, 0.05, 0.1) else col, if inner then M.Grass else M.LeafyGrass, "nc")
			table.insert(canopyBalls, { pos = pos, d = d })
		end
	end
	-- surface highlights (small paler blossom tufts)
	for _ = 1, 10 do
		local cb = canopyBalls[rng:NextInteger(1, #canopyBalls)]
		local dir = V3(rng:NextNumber(-1, 1), rng:NextNumber(-0.2, 1), rng:NextNumber(-1, 1)).Unit
		local pos = fit(cb.pos + dir * cb.d * 0.45, 0.45 * s, size)
		ball(model, 0.9 * s, pos, if mythic then PAL.pink else rgb(255, 232, 238), if mythic then M.Neon else M.LeafyGrass, true)
	end
	-- fallen petals on the grass (or floating glowing petals for the Mythic)
	for _ = 1, 12 do
		local a = rng:NextNumber(0, TAU)
		local r = rng:NextNumber(3.2, 7.4) * s
		local pos = fit(V3(math.cos(a) * r, 0.02, math.sin(a) * r), 0.45 * s, size)
		cyl(model, 0.04, rng:NextNumber(0.5, 0.9) * s, CF(pos.X, 0.02, pos.Z), vary(pinks[rng:NextInteger(1, #pinks)], rng), M.Fabric, true)
	end

	local fx = anchorPart(model, V3(14, 1, 14) * s, CF(0, 12.5 * s, 0))
	if not mythic then
		-- golden lanterns hanging from two branches
		for k = 1, 2 do
			local c = clusters[k * 3 - 1]
			local top = V3(c.X * 0.75, (c.Y - 2.2 * s), c.Z * 0.75)
			local lp = fit(top - V3(0, 1.4 * s, 0), 0.4 * s, size)
			rod(model, top, lp + V3(0, 0.35 * s, 0), 0.06, PAL.iron, M.Metal, true)
			cyl(model, 0.12 * s, 0.6 * s, CF(lp + V3(0, 0.36 * s, 0)), PAL.gold, M.Metal, true)
			local core = ball(model, 0.5 * s, lp, rgb(255, 210, 150), M.Neon, true)
			cyl(model, 0.1 * s, 0.5 * s, CF(lp - V3(0, 0.3 * s, 0)), PAL.gold, M.Metal, true)
			light(core, "Point", 12, 1.2)
		end
		emitter(fx, {
			rate = 8,
			life = { 6, 9 },
			speed = { 0.3, 0.8 },
			size = seq({ { 0, 0.22 }, { 1, 0.16 } }),
			color = ColorSequence.new(rgb(255, 190, 206), rgb(255, 226, 234)),
			lightEmission = 0.15,
			accel = V3(0.35, -0.9, 0.2),
			drag = 0.4,
			volume = true,
			dir = Enum.NormalId.Bottom,
		})
	else
		-- crystal shards in the roots and trunk
		local crystalCols = { PAL.cyan, PAL.violet, PAL.pink }
		for i = 1, 8 do
			local a = i / 8 * TAU + rng:NextNumber(-0.2, 0.2)
			local r = if i % 2 == 0 then 1.2 * s else 2.2 * s
			local h = rng:NextNumber(0.9, 1.8) * s
			local base = V3(math.cos(a) * r, h * 0.35, math.sin(a) * r)
			local cf = CF(base) * ANG(rad(rng:NextNumber(-25, 25)), a, rad(rng:NextNumber(-25, 25)))
			box(model, V3(0.35, h, 0.35) * V3(s, 1, s), cf * ANG(0, rad(45), 0), crystalCols[(i % 3) + 1], M.Glass, true, { Transparency = 0.25, Reflectance = 0.2 })
			if i % 2 == 0 then
				box(model, V3(0.14 * s, h * 0.7, 0.14 * s), cf, crystalCols[(i % 3) + 1], M.Neon, true)
			end
		end
		for i = 1, 3 do
			local pt = p[2]:Lerp(p[4], i / 4)
			box(model, V3(0.3, 1.0, 0.3) * s, CF(pt + V3(0.45 * s, 0, 0)) * ANG(0, i * 2, rad(20)), PAL.cyan, M.Glass, true, { Transparency = 0.2, Reflectance = 0.2 })
		end
		-- soft glass glow shells in the canopy
		for k = 1, 4 do
			local cb = canopyBalls[k * 6]
			ball(model, cb.d * 0.9, fit(cb.pos + V3(0, 0.6 * s, 0), cb.d * 0.45, size), crystalCols[(k % 3) + 1], M.Glass, true, { Transparency = 0.65 })
		end
		local pinkCore = ball(model, 0.6 * s, V3(0, 13 * s, 0), PAL.pink, M.Neon, true)
		light(pinkCore, "Point", 20, 1.2, PAL.pink)
		local cyanCore = ball(model, 0.5 * s, V3(0, 1.0 * s, -1.4 * s), PAL.cyan, M.Neon, true)
		light(cyanCore, "Point", 14, 1.0, PAL.cyan)
		emitter(fx, {
			rate = 10,
			life = { 4, 7 },
			speed = { 0.2, 0.6 },
			size = seq({ { 0, 0.1 }, { 0.5, 0.35 }, { 1, 0 } }),
			color = ColorSequence.new(PAL.pink, PAL.cyan),
			lightEmission = 1,
			accel = V3(0, 0.35, 0),
			volume = true,
		})
		emitter(fx, {
			rate = 6,
			life = { 6, 9 },
			speed = { 0.2, 0.5 },
			size = seq({ { 0, 0.25 }, { 1, 0.18 } }),
			color = ColorSequence.new(rgb(255, 196, 236), rgb(214, 180, 255)),
			lightEmission = 0.7,
			accel = V3(0.2, 0.25, 0.1),
			drag = 0.5,
			volume = true,
		})
		-- orbiting ring of glowing petals around the trunk
		local orbit = motionModel(model, "PetalOrbit", "FV_Spin", { SpinAxis = Vector3.yAxis, SpinSpeed = 18 })
		local oy = 5.6 * s
		for i = 0, 7 do
			local a = i / 8 * TAU
			local pos = V3(math.cos(a) * 3.2 * s, oy + math.sin(a * 2) * 0.4 * s, math.sin(a) * 3.2 * s)
			ball(orbit, 0.45 * s, pos, crystalCols[(i % 3) + 1], M.Neon, true)
			ball(orbit, 0.8 * s, pos, crystalCols[(i % 3) + 1], M.Glass, true, { Transparency = 0.6 })
		end
		orbit.WorldPivot = CF(0, oy, 0)
		-- floating blossom orbs above the crown
		local bob = motionModel(model, "FloatingBlooms", "FV_Bob", { BobHeight = 0.6, BobPeriod = 5 })
		for i = 1, 5 do
			local a = i / 5 * TAU + 0.3
			local pos = V3(math.cos(a) * 3.0 * s, size.Y - 2.4 + (i % 2) * 0.5, math.sin(a) * 3.0 * s)
			ball(bob, 1.0 * s, pos, pinks[(i % #pinks) + 1], M.LeafyGrass, true)
			ball(bob, 0.4 * s, pos + V3(0, 0.45 * s, 0), crystalCols[(i % 3) + 1], M.Neon, true)
		end
		bob.WorldPivot = CF(0, size.Y - 2.2, 0)
	end
end

-------------------------------------------------------------------------------
-- Epic/Legendary/Mythic entries
-------------------------------------------------------------------------------
items.deco_cherry_tree = function(model: Model, size: Vector3, rng: Random)
	blossomTree(model, size, rng, false)
end

items.deco_eternal_bloom = function(model: Model, size: Vector3, rng: Random)
	blossomTree(model, size, rng, true)
end

return { items = items }
