-- Lighting-theme decorations: lantern post, garden torch, string lights,
-- Victorian lamp post, stone fire pit, paper lantern arch, Crystal Lamp
-- (floating crystal) and the Aurora Beacon (spinning rings, sky beam).
-- Every item really lights: warm PointLights (max 2 per item, no shadows).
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


local FIRE = "rbxasset://textures/particles/fire_main.dds"
local FLAME = rgb(255, 196, 120)

local items = {}

-- A small hanging lantern: iron caps, warm glass, candle flame and a light.
-- Returns the flame part.
local function hangingLantern(parent: Instance, pos: Vector3, rng: Random, s: number): BasePart
	local iron = vary(PAL.iron, rng, 0, 0.02, 0.04)
	cyl(parent, 0.12 * s, 0.6 * s, CF(pos + V3(0, 0.42 * s, 0)), iron, M.Metal, true)
	cyl(parent, 0.2 * s, 0.42 * s, CF(pos + V3(0, 0.56 * s, 0)), iron, M.Metal, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			box(parent, V3(0.06, 0.72, 0.06) * s, CF(pos + V3(sx * 0.22, 0.03, sz * 0.22) * s), iron, M.Metal, true)
		end
	end
	box(parent, V3(0.4, 0.66, 0.4) * s, CF(pos + V3(0, 0.03 * s, 0)), rgb(255, 226, 180), M.Glass, true, { Transparency = 0.45 })
	cyl(parent, 0.12 * s, 0.6 * s, CF(pos - V3(0, 0.36 * s, 0)), iron, M.Metal, true)
	ball(parent, 0.14 * s, pos - V3(0, 0.48 * s, 0), iron, M.Metal, true)
	cyl(parent, 0.25 * s, 0.14 * s, CF(pos - V3(0, 0.15 * s, 0)), PAL.cream, M.SmoothPlastic, true)
	return box(parent, V3(0.1, 0.18, 0.1) * s, CF(pos + V3(0, 0.07 * s, 0)), FLAME, M.Neon, true)
end

-------------------------------------------------------------------------------
-- Common: Lantern Post (2 x 7 x 3)
-------------------------------------------------------------------------------
items.deco_lantern_post = function(model: Model, size: Vector3, rng: Random)
	local pz = 0.8
	cyl(model, 0.3, 1.3, CF(0, 0.15, pz) * ANG(0, rng:NextNumber(0, TAU), 0), vary(PAL.cobble, rng), M.Cobblestone)
	tuft(model, V3(0.55, 0.05, pz - 0.5), rng, 0.7)
	tuft(model, V3(-0.5, 0.05, pz + 0.4), rng, 0.7)
	box(model, V3(0.36, 6.4, 0.36), CF(0, 3.35, pz) * tilt(rng, 1), vary(PAL.timber, rng), M.Wood)
	ball(model, 0.36, V3(0, 6.7, pz), vary(PAL.timber, rng), M.Wood, true)
	box(model, V3(0.26, 0.26, 2.0), CF(0, 6.35, -0.1), vary(PAL.oak, rng), M.Wood, "nc")
	bar(model, V3(0, 5.2, pz), V3(0, 6.25, -0.3), 0.18, 0.18, vary(PAL.oak, rng), M.Wood, true)
	box(model, V3(0.06, 0.3, 0.06), CF(0, 6.08, -0.95), PAL.iron, M.Metal, true)
	local flame = hangingLantern(model, V3(0, 5.3, -0.95), rng, 1)
	light(flame, "Point", 12, 1.5)
end

-------------------------------------------------------------------------------
-- Common: Garden Torch (1 x 5 x 1)
-------------------------------------------------------------------------------
items.deco_torch = function(model: Model, size: Vector3, rng: Random)
	local bamboo = rgb(196, 170, 110)
	for i = 1, 3 do
		local a = i / 3 * TAU
		ball(model, 0.3, V3(math.cos(a) * 0.3, 0.1, math.sin(a) * 0.3), vary(PAL.stone, rng), M.Rock, true)
	end
	for i = 0, 2 do
		cyl(model, 1.3, 0.2, CF(0, 0.65 + i * 1.3, 0) * tilt(rng, 0.6), vary(bamboo, rng, 0.01, 0.05, 0.08), M.Wood, i > 0)
		cyl(model, 0.06, 0.24, CF(0, 1.3 + i * 1.3, 0), vary(bamboo, rng, 0.01, 0.05, -0.1), M.Wood, true)
	end
	cyl(model, 0.5, 0.42, CF(0, 4.2, 0), rgb(120, 92, 60), M.Fabric, true)
	cyl(model, 0.08, 0.46, CF(0, 4.0, 0), rgb(86, 62, 44), M.Fabric, true)
	cyl(model, 0.08, 0.46, CF(0, 4.42, 0), rgb(86, 62, 44), M.Fabric, true)
	cyl(model, 0.15, 0.12, CF(0, 4.5, 0), rgb(40, 34, 30), M.Fabric, true)
	local flame = ball(model, 0.2, V3(0, 4.62, 0), rgb(255, 170, 90), M.Neon, true)
	emitter(flame, {
		texture = FIRE,
		rate = 16,
		life = { 0.35, 0.6 },
		speed = { 1.2, 2 },
		spread = Vector2.new(8, 8),
		size = seq({ { 0, 0.4 }, { 0.6, 0.25 }, { 1, 0.05 } }),
		transparency = seq({ { 0, 0.2 }, { 0.7, 0.5 }, { 1, 1 } }),
		color = ColorSequence.new(rgb(255, 200, 110), rgb(255, 110, 40)),
		lightEmission = 1,
	})
	light(flame, "Point", 10, 1.3)
end

-------------------------------------------------------------------------------
-- Uncommon: String Light Poles (16 x 10 x 1)
-------------------------------------------------------------------------------
items.deco_string_lights = function(model: Model, size: Vector3, rng: Random)
	local paint = vary(rgb(58, 84, 62), rng, 0.01, 0.03, 0.03)
	local copper = rgb(184, 115, 51)
	for _, sx in { -1, 1 } do
		local x = sx * 7.5
		box(model, V3(0.36, 9.4, 0.36), CF(x, 4.9, 0), paint, M.Wood)
		box(model, V3(0.46, 0.12, 0.46), CF(x, 9.66, 0), copper, M.Metal, true)
		ball(model, 0.3, V3(x, 9.85, 0), copper, M.Metal, true)
		box(model, V3(0.5, 0.08, 0.08), CF(x - sx * 0.4, 9.2, 0), PAL.iron, M.Metal, true)
		-- half-barrel planter
		cyl(model, 0.7, 0.95, CF(x, 0.35, 0), vary(PAL.oak, rng), M.WoodPlanks)
		cyl(model, 0.08, 0.99, CF(x, 0.55, 0), PAL.iron, M.Metal, true)
		cyl(model, 0.05, 0.85, CF(x, 0.71, 0), PAL.soil, M.Ground, true)
		for k = -1, 1 do
			local col = if k == 0 then rgb(240, 214, 110) else rgb(222, 108, 132)
			ball(model, 0.3, V3(x - sx * 0.3 + k * 0.05, 0.85, k * 0.22), vary(col, rng), M.Fabric, true)
		end
	end
	-- sagging wire and festoon bulbs
	local sag, top, half = 2.0, 9.2, 7.0
	local function wireY(x: number): number
		return top - sag * (1 - (x / half) ^ 2)
	end
	local segs = 10
	for i = 0, segs - 1 do
		local x0 = -half + i * (2 * half / segs)
		local x1 = x0 + 2 * half / segs
		rod(model, V3(x0, wireY(x0), 0), V3(x1, wireY(x1), 0), 0.05, rgb(40, 40, 42), M.Rubber, true)
	end
	local bulbs = {}
	for i = 0, 10 do
		local x = -6 + i * 1.2
		local y = wireY(x)
		cyl(model, 0.18, 0.12, CF(x, y - 0.12, 0), rgb(40, 40, 42), M.Metal, true)
		bulbs[i] = ball(model, 0.3, V3(x, y - 0.33, 0), rgb(252, 206, 146), M.Neon, true)
	end
	light(bulbs[3], "Point", 12, 1)
	light(bulbs[7], "Point", 12, 1)
end

-------------------------------------------------------------------------------
-- Uncommon: Victorian Lamp Post (3 x 13 x 3)
-------------------------------------------------------------------------------
items.deco_lamp_post = function(model: Model, size: Vector3, rng: Random)
	local iron = PAL.iron
	local copper = rgb(184, 115, 51)
	local ironX = { Reflectance = 0.05 }
	for k = 0, 1 do
		box(model, V3(1.5, 0.5, 1.5), CF(0, 0.25, 0) * ANG(0, k * math.pi / 4, 0), iron, M.Metal, false, ironX)
	end
	cyl(model, 0.15, 1.3, CF(0, 0.57, 0), iron, M.Metal, true)
	cyl(model, 0.6, 1.0, CF(0, 0.95, 0), iron, M.Metal)
	cyl(model, 0.4, 0.75, CF(0, 1.45, 0), iron, M.Metal, true)
	cyl(model, 7.6, 0.42, CF(0, 5.3, 0), iron, M.Metal, false, ironX)
	for _, y in { 2.2, 5.0, 8.8 } do
		cyl(model, 0.12, 0.56, CF(0, y, 0), iron, M.Metal, true)
	end
	-- ladder rest
	box(model, V3(2.2, 0.14, 0.14), CF(0, 9.35, 0), iron, M.Metal, true)
	for _, sx in { -1, 1 } do
		ball(model, 0.22, V3(sx * 1.1, 9.35, 0), copper, M.Metal, true)
	end
	cyl(model, 0.3, 0.7, CF(0, 9.3, 0), iron, M.Metal, true)
	cyl(model, 0.25, 0.9, CF(0, 9.65, 0), iron, M.Metal, true)
	for i = 0, 3 do
		local a = i / 4 * TAU + math.pi / 4
		bar(model, V3(0, 9.45, 0), V3(math.cos(a) * 0.42, 9.85, math.sin(a) * 0.42), 0.06, 0.06, iron, M.Metal, true)
	end
	-- lantern head
	cyl(model, 0.15, 1.0, CF(0, 9.9, 0), iron, M.Metal, true)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			box(model, V3(0.08, 1.4, 0.08), CF(sx * 0.42, 10.68, sz * 0.42), iron, M.Metal, true)
		end
	end
	box(model, V3(0.8, 1.3, 0.8), CF(0, 10.68, 0), rgb(255, 226, 180), M.Glass, true, { Transparency = 0.45, Reflectance = 0.1 })
	cyl(model, 0.2, 0.28, CF(0, 10.2, 0), iron, M.Metal, true)
	local filament = box(model, V3(0.15, 0.5, 0.15), CF(0, 10.6, 0), rgb(255, 210, 150), M.Neon, true)
	cyl(model, 0.2, 1.2, CF(0, 11.48, 0), copper, M.Metal, true)
	cyl(model, 0.25, 0.9, CF(0, 11.7, 0), iron, M.Metal, true)
	cyl(model, 0.25, 0.55, CF(0, 11.95, 0), iron, M.Metal, true)
	cyl(model, 0.4, 0.12, CF(0, 12.28, 0), iron, M.Metal, true)
	ball(model, 0.25, V3(0, 12.55, 0), copper, M.Metal, true)
	light(filament, "Point", 18, 1.8)
	tuft(model, V3(1.0, 0, -0.9), rng, 0.8)
	tuft(model, V3(-1.0, 0, 0.9), rng, 0.8)
end

-------------------------------------------------------------------------------
-- Rare: Stone Fire Pit (7 x 3 x 7)
-------------------------------------------------------------------------------
items.deco_fire_pit = function(model: Model, size: Vector3, rng: Random)
	local granite = rgb(128, 124, 118)
	cyl(model, 0.06, 6.8, CF(0, 0.03, 0), vary(PAL.cobble, rng), M.Pebble, true)
	-- outer ring of stones and a second course
	for i = 0, 13 do
		local a = i / 14 * TAU
		local h = rng:NextNumber(0.7, 0.9)
		box(model, V3(rng:NextNumber(1.0, 1.15), h, 0.8), CF(math.cos(a) * 2.6, h / 2, math.sin(a) * 2.6) * ANG(0, -a + math.pi / 2, 0) * tilt(rng, 4), vary(granite, rng, 0.01, 0.04, 0.08), if i % 3 == 0 then M.Granite else M.Rock)
	end
	for i = 0, 6 do
		local a = (i + 0.5) / 7 * TAU
		box(model, V3(0.85, 0.45, 0.7), CF(math.cos(a) * 2.55, 0.95, math.sin(a) * 2.55) * ANG(0, -a + math.pi / 2, 0) * tilt(rng, 5), vary(granite, rng, 0.01, 0.04, 0.1), M.Rock, true)
	end
	-- ash bed, charcoal and embers
	cyl(model, 0.12, 4.0, CF(0, 0.08, 0), rgb(60, 52, 48), M.Ground, true)
	for i = 1, 4 do
		local a = i / 4 * TAU + 0.3
		box(model, V3(0.35, 0.18, 0.25), CF(math.cos(a) * 1.0, 0.2, math.sin(a) * 1.0) * ANG(0, a, 0), rgb(36, 32, 30), M.Slate, true)
	end
	for i = 1, 5 do
		local a = i / 5 * TAU + 0.8
		ball(model, rng:NextNumber(0.2, 0.3), V3(math.cos(a) * 0.7, 0.2, math.sin(a) * 0.7), rgb(255, 120, 40), M.Neon, true)
	end
	-- teepee of logs and two crossed logs
	local bark = rgb(96, 70, 50)
	for i = 0, 4 do
		local a = i / 5 * TAU + 0.2
		rod(model, V3(math.cos(a) * 1.2, 0.2, math.sin(a) * 1.2), V3(math.cos(a) * 0.15, 1.75, math.sin(a) * 0.15), 0.32, vary(bark, rng), M.Wood, true)
	end
	rod(model, V3(-1.4, 0.32, -0.5), V3(1.3, 0.32, 0.6), 0.4, vary(bark, rng), M.Wood, true)
	rod(model, V3(-1.1, 0.32, 0.9), V3(1.2, 0.32, -0.8), 0.38, vary(bark, rng), M.Wood, true)
	-- iron tripod and brass kettle
	local apex = V3(0, 2.9, 0)
	for i = 0, 2 do
		local a = i / 3 * TAU + 0.5
		rod(model, V3(math.cos(a) * 2.15, 1.15, math.sin(a) * 2.15), apex, 0.1, PAL.iron, M.CorrodedMetal, true)
	end
	rod(model, apex, V3(0, 2.35, 0), 0.05, PAL.iron, M.Metal, true)
	cyl(model, 0.5, 0.7, CF(0, 2.05, 0), PAL.brass, M.Metal, true, { Reflectance = 0.1 })
	cyl(model, 0.08, 0.5, CF(0, 2.34, 0), PAL.brass, M.Metal, true)
	-- the fire
	local fx = anchorPart(model, V3(1, 1, 1), CF(0, 0.9, 0))
	local fire = Instance.new("Fire")
	fire.Size = 4
	fire.Heat = 8
	fire.Color = rgb(255, 150, 60)
	fire.SecondaryColor = rgb(255, 80, 20)
	fire.Parent = fx
	light(fx, "Point", 16, 2, rgb(255, 170, 100))
	for _, pos in { V3(2.9, 0, 1.8), V3(-3.0, 0, -1.4), V3(0.6, 0, 3.1) } do
		tuft(model, pos, rng, 0.9)
	end
end

-------------------------------------------------------------------------------
-- Epic: Paper Lantern Arch (12 x 12 x 4)
-------------------------------------------------------------------------------
items.deco_lantern_arch = function(model: Model, size: Vector3, rng: Random)
	local timber = rgb(74, 52, 40)
	local purple = rgb(96, 58, 128)
	local granite = rgb(112, 114, 122)
	for _, sx in { -1, 1 } do
		local x = sx * 5.0
		box(model, V3(1.2, 0.8, 1.2), CF(x, 0.4, 0), vary(granite, rng), M.Granite)
		box(model, V3(1.3, 0.1, 1.3), CF(x, 0.85, 0), PAL.brass, M.Metal, true)
		box(model, V3(0.55, 9.8, 0.55), CF(x, 5.7, 0), vary(timber, rng), M.Wood)
		for _, y in { 8.1, 9.5 } do
			box(model, V3(0.62, 0.2, 0.62), CF(x, y, 0), purple, M.WoodPlanks, true)
		end
		wedge(model, V3(0.7, 0.55, 0.5), CF(sx * 5.25, 11.675, 0) * ANG(0, rad(sx * 90), 0), vary(timber, rng), M.Wood, true)
	end
	box(model, V3(11.4, 0.45, 0.35), CF(0, 8.8, 0), vary(timber, rng), M.Wood, "nc")
	box(model, V3(11.0, 0.55, 0.7), CF(0, 10.9, 0), vary(timber, rng), M.Wood, "nc")
	box(model, V3(11.6, 0.2, 0.9), CF(0, 11.3, 0), vary(timber, rng, 0, 0.03, -0.1), M.Wood, true)
	box(model, V3(0.9, 1.6, 0.2), CF(0, 9.82, 0), vary(timber, rng), M.Wood, true)
	box(model, V3(0.8, 1.2, 0.04), CF(0, 9.82, -0.12), PAL.gold, M.Metal, true, { Reflectance = 0.15 })
	box(model, V3(0.68, 1.06, 0.04), CF(0, 9.82, -0.15), purple, M.WoodPlanks, true)
	-- stepping stones and flowers at the feet
	for i = -1, 1 do
		box(model, V3(1.6, 0.1, 1.3), CF(i * 1.9 + rng:NextNumber(-0.1, 0.1), 0.05, rng:NextNumber(-0.2, 0.2)) * ANG(0, rad(rng:NextNumber(-10, 10)), 0), vary(PAL.cobble, rng), M.Slate, true)
	end
	for _, sx in { -1, 1 } do
		for k = 1, 3 do
			local p = V3(sx * (5.0 + (k - 2) * 0.8), 0, if k == 2 then -1.0 else -0.8)
			ball(model, 0.55, p + V3(0, 0.25, 0), vary(PAL.leaf, rng), M.LeafyGrass, true)
			ball(model, 0.25, p + V3(0.1, 0.5, -0.1), if k == 2 then rgb(150, 100, 200) else rgb(236, 210, 120), M.Fabric, true)
		end
	end
	-- paper lanterns (gently bobbing)
	local cols = { rgb(200, 60, 48), rgb(240, 220, 180), rgb(236, 160, 70), rgb(130, 80, 170) }
	local bob = motionModel(model, "Lanterns", "FV_Bob", { BobHeight = 0.15, BobPeriod = 3.5 })
	local cores = {}
	for i = -3, 3 do
		local x = i * 1.2
		local drop = 1.6 - 0.8 * (math.abs(x) / 3.6)
		local c = V3(x, 8.58 - drop - 0.6, 0)
		rod(model, V3(x, 8.58, 0), c + V3(0, 0.5, 0), 0.04, rgb(60, 44, 34), M.Fabric, true)
		cyl(bob, 0.12, 0.5, CF(c + V3(0, 0.55, 0)), timber, M.Wood, true)
		ball(bob, 1.1, c, cols[(i + 3) % #cols + 1], M.Fabric, true, { Transparency = 0.15 })
		for _, dy in { -0.25, 0.25 } do
			cyl(bob, 0.04, 1.0, CF(c + V3(0, dy, 0)), timber, M.Wood, true)
		end
		cyl(bob, 0.1, 0.4, CF(c - V3(0, 0.55, 0)), timber, M.Wood, true)
		box(bob, V3(0.06, 0.4, 0.06), CF(c - V3(0, 0.82, 0)), rgb(176, 40, 40), M.Fabric, true)
		cores[i] = ball(bob, 0.45, c, rgb(255, 206, 140), M.Neon, true)
	end
	bob.WorldPivot = CF(0, 7.5, 0)
	light(cores[-2], "Point", 14, 1.2)
	light(cores[2], "Point", 14, 1.2)
	local fx = anchorPart(model, V3(9, 5, 3), CF(0, 4, 0))
	emitter(fx, {
		rate = 5,
		life = { 3, 5 },
		speed = { 0.2, 0.5 },
		size = seq({ { 0, 0 }, { 0.3, 0.15 }, { 0.7, 0.15 }, { 1, 0 } }),
		color = ColorSequence.new(rgb(240, 236, 140)),
		lightEmission = 1,
		volume = true,
	})
end

-------------------------------------------------------------------------------
-- Legendary: Crystal Lamp (4 x 12 x 4)
-------------------------------------------------------------------------------
items.deco_crystal_lamp = function(model: Model, size: Vector3, rng: Random)
	local marble = PAL.marble
	local gold = PAL.gold
	local goldX = { Reflectance = 0.2 }
	local amber = rgb(255, 200, 130)
	-- marble steps with gold trim and corner finials
	box(model, V3(3.4, 0.35, 3.4), CF(0, 0.175, 0), vary(marble, rng, 0, 0.02, 0.03), M.Marble, false, { Reflectance = 0.05 })
	box(model, V3(3.46, 0.08, 3.46), CF(0, 0.36, 0), gold, M.Metal, true, goldX)
	box(model, V3(2.7, 0.35, 2.7), CF(0, 0.575, 0), vary(marble, rng, 0, 0.02, 0.03), M.Marble, false, { Reflectance = 0.05 })
	box(model, V3(2.76, 0.08, 2.76), CF(0, 0.76, 0), gold, M.Metal, true, goldX)
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			cyl(model, 0.3, 0.18, CF(sx * 1.5, 0.55, sz * 1.5), gold, M.Metal, true, goldX)
			ball(model, 0.22, V3(sx * 1.5, 0.78, sz * 1.5), gold, M.Metal, true, goldX)
		end
	end
	-- plinth with gold inlays
	box(model, V3(1.8, 1.2, 1.8), CF(0, 1.4, 0), marble, M.Marble)
	for i = 0, 3 do
		box(model, V3(1.0, 0.7, 0.04), ANG(0, i * math.pi / 2, 0) * CF(0, 1.4, -0.91), gold, M.Metal, true, goldX)
	end
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			ball(model, 0.24, V3(sx * 0.78, 2.05, sz * 0.78), gold, M.Metal, true, goldX)
		end
	end
	-- fluted column with a gold vine
	cyl(model, 3.6, 0.95, CF(0, 3.8, 0), marble, M.Marble)
	for i = 0, 7 do
		local a = i / 8 * TAU
		box(model, V3(0.08, 3.3, 0.08), CF(math.cos(a) * 0.47, 3.8, math.sin(a) * 0.47), vary(marble, rng, 0, 0.02, 0.05), M.Marble, true)
	end
	for _, y in { 2.08, 5.52 } do
		cyl(model, 0.15, 1.1, CF(0, y, 0), gold, M.Metal, true, goldX)
	end
	for i = 1, 8 do
		local a = i * 1.3
		ball(model, 0.16, V3(math.cos(a) * 0.5, 2.1 + i * 0.4, math.sin(a) * 0.5), gold, M.Metal, true, goldX)
	end
	-- capital and glowing bowl
	for k = 0, 1 do
		box(model, V3(1.5, 0.35, 1.5), CF(0, 5.77, 0) * ANG(0, k * math.pi / 4, 0), marble, M.Marble)
	end
	cyl(model, 0.4, 1.4, CF(0, 6.15, 0), gold, M.Metal, true, goldX)
	cyl(model, 0.06, 1.1, CF(0, 6.37, 0), rgb(255, 214, 150), M.Neon, true)
	-- three gold prongs curling up around the crystal
	for i = 0, 2 do
		local a = i / 3 * TAU
		local function pt(r: number, y: number): Vector3
			return V3(math.cos(a) * r, y, math.sin(a) * r)
		end
		local pts = { pt(0.6, 6.3), pt(1.0, 7.3), pt(1.05, 8.3), pt(0.75, 9.1) }
		for k = 1, 3 do
			rod(model, pts[k], pts[k + 1], 0.12, gold, M.Metal, true, goldX)
		end
		ball(model, 0.22, pts[4], gold, M.Metal, true, goldX)
	end
	-- the floating crystal
	local cc = V3(0, 9.6, 0)
	local bob = motionModel(model, "FloatingCrystal", "FV_Bob", { BobHeight = 0.4, BobPeriod = 4 })
	box(bob, V3(0.8, 2.2, 0.8), CF(cc) * ANG(0, rad(45), 0), amber, M.Glass, true, { Transparency = 0.25, Reflectance = 0.3 })
	box(bob, V3(0.56, 0.56, 0.56), CF(cc + V3(0, 1.15, 0)) * ANG(rad(45), 0, rad(45)), amber, M.Glass, true, { Transparency = 0.25, Reflectance = 0.3 })
	box(bob, V3(0.56, 0.56, 0.56), CF(cc - V3(0, 1.15, 0)) * ANG(rad(45), 0, rad(45)), amber, M.Glass, true, { Transparency = 0.25, Reflectance = 0.3 })
	local core = box(bob, V3(0.3, 1.6, 0.3), CF(cc) * ANG(0, rad(45), 0), rgb(255, 222, 170), M.Neon, true)
	light(core, "Point", 18, 2)
	emitter(core, {
		rate = 6,
		life = { 2, 3.5 },
		speed = { 0.3, 0.8 },
		size = seq({ { 0, 0.25 }, { 1, 0 } }),
		color = ColorSequence.new(rgb(255, 226, 160)),
		lightEmission = 1,
	})
	bob.WorldPivot = CF(cc)
	-- orbiting shards
	local shards = motionModel(model, "OrbitShards", "FV_Spin", { SpinAxis = Vector3.yAxis, SpinSpeed = 30 })
	for i = 0, 5 do
		local a = i / 6 * TAU
		local p = cc + V3(math.cos(a) * 1.25, (i % 2) * 0.5 - 0.25, math.sin(a) * 1.25)
		box(shards, V3(0.18, 0.45, 0.18), CF(p) * ANG(rad(20), a, rad(30)), amber, M.Glass, true, { Transparency = 0.2, Reflectance = 0.3 })
	end
	shards.WorldPivot = CF(cc)
	-- a thin golden halo
	local haloPivot = CF(cc) * ANG(rad(15), 0, 0)
	local halo = motionModel(model, "Halo", "FV_Spin", { SpinAxis = Vector3.yAxis, SpinSpeed = -15 })
	local n, hr = 12, 1.6
	for i = 0, n - 1 do
		local a = (i + 0.5) / n * TAU
		box(halo, V3(0.07, 0.07, 2 * hr * math.tan(math.pi / n) + 0.02), haloPivot * CF(math.cos(a) * hr, 0, math.sin(a) * hr) * ANG(0, -a, 0), rgb(255, 214, 140), M.Neon, true)
	end
	halo.WorldPivot = haloPivot
	-- ivy at the base
	for i = 1, 4 do
		local a = i / 4 * TAU + 0.4
		ball(model, 0.32, V3(math.cos(a) * 0.95, 1.0 + (i % 2) * 0.4, math.sin(a) * 0.95), vary(PAL.leaf, rng), M.LeafyGrass, true)
	end
end

-------------------------------------------------------------------------------
-- Mythic: Aurora Beacon (8 x 22 x 8)
-------------------------------------------------------------------------------
items.deco_aurora_beacon = function(model: Model, size: Vector3, rng: Random)
	local basalt = rgb(58, 56, 66)
	local glows = { PAL.cyan, PAL.violet, PAL.pink }
	-- octagonal platform with rune inlays
	for k = 0, 1 do
		box(model, V3(5.6, 0.6, 5.6), CF(0, 0.3, 0) * ANG(0, k * math.pi / 4, 0), vary(basalt, rng), M.Basalt)
		box(model, V3(4.4, 0.5, 4.4), CF(0, 0.85, 0) * ANG(0, k * math.pi / 4 + math.pi / 8, 0), vary(basalt, rng), M.Basalt)
	end
	for i = 0, 7 do
		local a = (i + 0.5) / 8 * TAU
		box(model, V3(1.4, 0.06, 0.12), CF(math.cos(a) * 2.45, 0.62, math.sin(a) * 2.45) * ANG(0, -a + math.pi / 2, 0), glows[(i % 2) + 1], M.Neon, true)
	end
	-- buttresses
	for i = 0, 3 do
		local a = i / 4 * TAU + math.pi / 4
		local d = V3(math.cos(a), 0, math.sin(a))
		local pos = d * 1.55 + V3(0, 2.6, 0)
		wedge(model, V3(0.5, 3.0, 1.2), CFrame.lookAt(pos, pos + d), vary(basalt, rng), M.Basalt)
	end
	-- tapering spire with glowing seams and rune channels
	local levels = 6
	local y = 1.1
	for l = 0, levels - 1 do
		local w = 2.6 - l * 0.3
		local h = 2.3
		box(model, V3(w, h, w), CF(0, y + h / 2, 0) * ANG(0, math.pi / 4, 0), vary(basalt, rng, 0.01, 0.03, 0.05), M.Basalt)
		if l > 0 then
			box(model, V3(w + 0.14, 0.08, w + 0.14), CF(0, y, 0) * ANG(0, math.pi / 4, 0), PAL.violet, M.Neon, true)
		end
		if l < 3 then
			for f = 0, 3 do
				local a = f / 4 * TAU
				local dist = w / 2 + 0.01
				box(model, V3(0.08, 1.6, 0.04), CF(0, y + h / 2, 0) * ANG(0, math.pi / 4 + a, 0) * CF(0, 0, -dist), glows[(f % 3) + 1], M.Neon, true)
			end
		end
		y += h
	end
	-- crystal crown
	local cc = V3(0, y + 1.6, 0)
	for i = 0, 3 do
		local a = i / 4 * TAU
		rod(model, V3(math.cos(a) * 0.75, y, math.sin(a) * 0.75), V3(math.cos(a) * 0.45, y + 1.5, math.sin(a) * 0.45), 0.14, PAL.pink, M.Neon, true)
	end
	box(model, V3(1.0, 3.0, 1.0), CF(cc) * ANG(0, rad(45), 0), PAL.violet, M.Glass, true, { Transparency = 0.25, Reflectance = 0.3 })
	box(model, V3(0.7, 0.7, 0.7), CF(cc + V3(0, 1.6, 0)) * ANG(rad(45), 0, rad(45)), PAL.violet, M.Glass, true, { Transparency = 0.25, Reflectance = 0.3 })
	local core = box(model, V3(0.4, 2.2, 0.4), CF(cc) * ANG(0, rad(45), 0), PAL.pink, M.Neon, true)
	ball(model, 2.6, cc, PAL.cyan, M.ForceField, true, { Transparency = 0.2 })
	light(core, "Point", 20, 2, rgb(220, 150, 255))
	-- the sky beam
	local a0 = Instance.new("Attachment")
	a0.Position = V3(0, 1.2, 0)
	a0.Parent = core
	local a1 = Instance.new("Attachment")
	a1.Position = V3(0, 60, 0)
	a1.Parent = core
	local beam = Instance.new("Beam")
	beam.Attachment0 = a0
	beam.Attachment1 = a1
	beam.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, PAL.pink),
		ColorSequenceKeypoint.new(0.5, PAL.cyan),
		ColorSequenceKeypoint.new(1, PAL.violet),
	})
	beam.Transparency = seq({ { 0, 0.35 }, { 0.6, 0.8 }, { 1, 1 } })
	beam.LightEmission = 1
	beam.LightInfluence = 0
	beam.Width0 = 1.2
	beam.Width1 = 4
	beam.FaceCamera = true
	beam.Segments = 1
	beam.Parent = core
	emitter(core, {
		rate = 10,
		life = { 2, 3 },
		speed = { 0.6, 1.4 },
		size = seq({ { 0, 0.35 }, { 1, 0 } }),
		color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, PAL.pink),
			ColorSequenceKeypoint.new(0.5, PAL.cyan),
			ColorSequenceKeypoint.new(1, PAL.violet),
		}),
		lightEmission = 1,
	})
	local baseGlow = ball(model, 0.4, V3(0, 1.2, -2.2), PAL.cyan, M.Neon, true)
	light(baseGlow, "Point", 14, 1.2, PAL.cyan)
	local fx = anchorPart(model, V3(5, 0.5, 5), CF(0, 1.4, 0))
	emitter(fx, {
		rate = 12,
		life = { 3, 5 },
		speed = { 1, 2 },
		spread = Vector2.new(15, 15),
		size = seq({ { 0, 0.2 }, { 1, 0 } }),
		color = ColorSequence.new(PAL.cyan, PAL.violet),
		lightEmission = 1,
		volume = true,
	})
	-- three counter-rotating rings
	local rings = {
		{ r = 3.2, y = 13.5, tilt = CFrame.identity, col = PAL.cyan, speed = 30, mat = M.Neon },
		{ r = 2.6, y = 16.2, tilt = ANG(rad(20), 0, 0), col = PAL.pink, speed = -45, mat = M.Neon },
		{ r = 2.0, y = 18.6, tilt = ANG(0, 0, rad(-25)), col = PAL.violet, speed = 60, mat = M.Neon },
	}
	for ri, rd in rings do
		local pivot = CF(0, rd.y, 0) * rd.tilt
		local ring = motionModel(model, "Ring" .. ri, "FV_Spin", { SpinAxis = Vector3.yAxis, SpinSpeed = rd.speed })
		local n = 12
		local len = 2 * rd.r * math.tan(math.pi / n) + 0.02
		for i = 0, n - 1 do
			local a = (i + 0.5) / n * TAU
			box(ring, V3(0.14, 0.14, len), pivot * CF(math.cos(a) * rd.r, 0, math.sin(a) * rd.r) * ANG(0, -a, 0), rd.col, rd.mat, true)
		end
		for i = 0, 2 do
			local a = i / 3 * TAU
			ball(ring, 0.4, pivot * CF(math.cos(a) * rd.r, 0, math.sin(a) * rd.r), glows[((i + ri) % 3) + 1], M.Glass, true, { Transparency = 0.2 })
		end
		ring.WorldPivot = pivot
	end
	-- floating rune stones
	local stones = motionModel(model, "RuneStones", "FV_Bob", { BobHeight = 0.5, BobPeriod = 4.5 })
	for i = 0, 3 do
		local a = i / 4 * TAU
		local p = V3(math.cos(a) * 3.1, 8 + (i % 2) * 1.2, math.sin(a) * 3.1)
		local cf = CF(p) * ANG(0, -a, 0) * tilt(rng, 10)
		box(stones, V3(0.6, 1.0, 0.35), cf, vary(basalt, rng), M.Basalt, true)
		box(stones, V3(0.08, 0.6, 0.38), cf, glows[(i % 3) + 1], M.Neon, true)
	end
	stones.WorldPivot = CF(0, 8.6, 0)
	-- glowing flowers at the foot
	for i = 0, 3 do
		local a = i / 4 * TAU + math.pi / 4
		local p = V3(math.cos(a) * 2.6, 0.6, math.sin(a) * 2.6)
		rod(model, p, p + V3(0, 0.6, 0), 0.06, PAL.leaf, M.Grass, true)
		ball(model, 0.3, p + V3(0, 0.7, 0), glows[(i % 3) + 1], M.Neon, true)
	end
end

return { items = items }
