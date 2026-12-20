-- Rustic-theme decorations: hay bales, oak barrel, milk churns, wheelbarrow,
-- wagon wheel display, hay wagon, scarecrow, farm windmill (turning sails),
-- mill water wheel (turning wheel, flowing flume) and the Golden Harvest Carriage.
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


local HAY = rgb(214, 178, 96)

-- A spoked wheel in the local YZ plane of cf (axle along cf's X axis).
-- o: segs, spokes, rimColor, rimMat, rimT, tire, tireColor, spokeColor,
--    spokeMat, hubColor, hubMat, hubD, capColor, capMat, d (collision flag)
local function wheel(parent: Instance, cf: CFrame, dia: number, width: number, rng: Random, o: { [string]: any })
	local segs = o.segs or 10
	local spokes = o.spokes or 8
	local r = dia / 2
	local tireT = if o.tire then math.max(0.08, dia * 0.035) else 0
	local rimT = o.rimT or math.max(0.16, dia * 0.07)
	local rimR = r - tireT - rimT / 2
	local rimLen = 2 * (rimR + rimT / 2) * math.tan(math.pi / segs) + 0.02
	local tireLen = 2 * r * math.tan(math.pi / segs) + 0.02
	for i = 0, segs - 1 do
		local a = i / segs * TAU
		box(parent, V3(width, rimT, rimLen), cf * ANG(a, 0, 0) * CF(0, rimR, 0), vary(o.rimColor, rng, 0.01, 0.04, 0.06), o.rimMat or M.Wood, o.d, o.rimExtra)
		if o.tire then
			box(parent, V3(width * 1.08, tireT, tireLen), cf * ANG(a, 0, 0) * CF(0, r - tireT / 2, 0), o.tireColor or PAL.iron, o.tireMat or M.Metal, true)
		end
	end
	local hubD = o.hubD or math.max(0.4, dia * 0.22)
	local spokeLen = rimR - rimT / 2 - hubD * 0.4 + 0.04
	local spokeT = o.spokeT or math.max(0.1, dia * 0.04)
	for i = 0, spokes - 1 do
		local a = (i + 0.5) / spokes * TAU
		box(parent, V3(width * 0.5, spokeLen, spokeT), cf * ANG(a, 0, 0) * CF(0, hubD * 0.4 + spokeLen / 2, 0), vary(o.spokeColor or o.rimColor, rng, 0.01, 0.04, 0.06), o.spokeMat or M.Wood, true, o.spokeExtra)
	end
	cyl(parent, width * 1.5, hubD, cf * ANG(0, 0, rad(90)), o.hubColor or PAL.timber, o.hubMat or M.Wood, o.d, o.hubExtra)
	cyl(parent, width * 1.5 + 0.1, hubD * 0.5, cf * ANG(0, 0, rad(90)), o.capColor or PAL.iron, o.capMat or M.Metal, true)
end

local items = {}

-------------------------------------------------------------------------------
-- Common: Hay Bale Stack (6 x 4 x 4)
-------------------------------------------------------------------------------
items.deco_hay_bale = function(model: Model, size: Vector3, rng: Random)
	local function bale(cf: CFrame)
		local col = vary(HAY, rng, 0.01, 0.06, 0.06)
		box(model, V3(2.8, 1.4, 1.7), cf, col, M.Grass)
		for _, s in { -1, 1 } do
			box(model, V3(0.06, 1.3, 1.6), cf * CF(s * 1.41, 0, 0), vary(col, rng, 0.01, 0.05, 0.12), M.Grass, true)
			box(model, V3(0.08, 1.44, 1.74), cf * CF(s * 0.7, 0, 0), rgb(122, 94, 62), M.Fabric, true)
		end
	end
	bale(CF(-1.45, 0.7, -0.9) * ANG(0, rad(rng:NextNumber(-2, 2)), 0))
	bale(CF(1.45, 0.7, -0.95) * ANG(0, rad(rng:NextNumber(-2, 2)), 0))
	bale(CF(0.1, 0.7, 0.95) * ANG(0, rad(3), 0))
	bale(CF(-0.6, 2.1, -0.75) * ANG(0, rad(6), 0))
	bale(CF(0.7, 2.1, 0.9) * ANG(0, rad(-4), 0))
	-- loose straw on the ground and on top
	for i = 1, 7 do
		local pos = if i <= 5
			then V3(rng:NextNumber(-2.8, 2.8), 0.02, rng:NextNumber(-1.95, -1.75) * (if i % 2 == 0 then -1 else 1))
			else V3(rng:NextNumber(-1.5, 1.5), 2.82, rng:NextNumber(-1.2, 1.2))
		box(model, V3(0.05, 0.03, 0.6), CF(pos) * ANG(0, rng:NextNumber(0, TAU), 0), vary(HAY, rng, 0.02, 0.1, 0.15), M.Grass, true)
	end
	-- a pitchfork leaning on the stack
	local a, b = V3(2.3, 0.02, -1.95), V3(1.85, 3.1, -1.82)
	rod(model, a, b, 0.1, vary(PAL.oak, rng), M.Wood, true)
	box(model, V3(0.5, 0.06, 0.06), CF(b + V3(0, 0.03, 0)), PAL.iron, M.Metal, true)
	for k = -1, 1 do
		rod(model, b + V3(k * 0.22, 0.03, 0), b + V3(k * 0.22 - 0.05, 0.62, 0), 0.05, PAL.iron, M.Metal, true)
	end
end

-------------------------------------------------------------------------------
-- Common: Oak Barrel (3 x 4 x 3)
-------------------------------------------------------------------------------
items.deco_barrel = function(model: Model, size: Vector3, rng: Random)
	local oak = rgb(128, 88, 56)
	local profile = { { 0.6, 2.3, 0.3 }, { 0.4, 2.48, 0.8 }, { 1.6, 2.6, 1.8 }, { 0.4, 2.48, 2.8 }, { 0.6, 2.3, 3.3 } }
	for _, pr in profile do
		cyl(model, pr[1], pr[2], CF(0, pr[3], 0) * ANG(0, rng:NextNumber(0, TAU), 0), vary(oak, rng, 0.01, 0.04, 0.05), M.WoodPlanks)
	end
	-- stave highlights around the belly
	for i = 0, 7 do
		local a = i / 8 * TAU + 0.2
		box(model, V3(0.05, 1.5, 0.5), CF(math.cos(a) * 1.29, 1.8, math.sin(a) * 1.29) * ANG(0, -a + math.pi / 2, 0), vary(oak, rng, 0.01, 0.06, 0.12), M.WoodPlanks, true)
	end
	-- iron hoops
	for _, hp in { { 2.38, 0.3 }, { 2.66, 1.15 }, { 2.66, 2.45 }, { 2.38, 3.3 } } do
		cyl(model, 0.16, hp[1], CF(0, hp[2], 0), vary(PAL.iron, rng, 0, 0.02, 0.05), M.CorrodedMetal, true)
	end
	-- lid
	cyl(model, 0.06, 2.1, CF(0, 3.62, 0), vary(PAL.timber, rng), M.WoodPlanks, true)
	box(model, V3(1.9, 0.03, 0.5), CF(0, 3.66, 0), vary(oak, rng), M.WoodPlanks, true)
	for _, z in { -0.55, 0.55 } do
		box(model, V3(1.55, 0.03, 0.5), CF(0, 3.66, z), vary(oak, rng), M.WoodPlanks, true)
	end
	cyl(model, 0.1, 0.3, CF(0.55, 3.68, 0.25), PAL.timber, M.Wood, true)
	-- brass spigot
	rod(model, V3(0, 0.95, -1.15), V3(0, 0.95, -1.5), 0.16, PAL.brass, M.Metal, true)
	box(model, V3(0.08, 0.22, 0.08), CF(0, 1.08, -1.42), PAL.brass, M.Metal, true)
	-- tin cup on top
	cyl(model, 0.34, 0.34, CF(-0.45, 3.85, 0.3), rgb(168, 170, 172), M.Metal, true)
	box(model, V3(0.05, 0.2, 0.14), CF(-0.65, 3.85, 0.3), rgb(168, 170, 172), M.Metal, true)
	tuft(model, V3(1.2, 0, -0.7), rng, 0.7)
	tuft(model, V3(-1.15, 0, 0.8), rng, 0.7)
	tuft(model, V3(0.3, 0, 1.3), rng, 0.6)
end

-------------------------------------------------------------------------------
-- Common: Milk Churns (4 x 3 x 3)
-------------------------------------------------------------------------------
items.deco_milk_cans = function(model: Model, size: Vector3, rng: Random)
	local steel = rgb(178, 180, 184)
	for _, x in { -1.45, 1.45 } do
		box(model, V3(0.3, 0.15, 2.8), CF(x, 0.075, 0), vary(PAL.timber, rng), M.Wood)
	end
	for _, z in { -0.95, 0, 0.95 } do
		box(model, V3(3.8, 0.12, 0.85), CF(0, 0.21, z) * ANG(0, rad(rng:NextNumber(-1, 1)), 0), vary(PAL.oak, rng, 0.01, 0.05, 0.1), M.WoodPlanks)
	end
	local function churn(pos: Vector3, s: number, rot: CFrame, band: Color3?)
		local base = CF(pos) * rot
		local col = vary(steel, rng, 0, 0.02, 0.04)
		cyl(model, 1.5 * s, 1.05 * s, base * CF(0, 0.75 * s, 0), col, M.Metal, false, { Reflectance = 0.08 })
		cyl(model, 0.12 * s, 1.12 * s, base * CF(0, 0.08 * s, 0), vary(col, rng, 0, 0, 0.08), M.Metal, true)
		cyl(model, 0.14 * s, 1.1 * s, base * CF(0, 1.15 * s, 0), band or vary(col, rng, 0, 0, 0.08), if band then M.SmoothPlastic else M.Metal, true)
		cyl(model, 0.25 * s, 0.85 * s, base * CF(0, 1.62 * s, 0), col, M.Metal, true)
		cyl(model, 0.45 * s, 0.58 * s, base * CF(0, 1.95 * s, 0), col, M.Metal, true)
		cyl(model, 0.12 * s, 0.74 * s, base * CF(0, 2.2 * s, 0), vary(col, rng, 0, 0, 0.08), M.Metal, true)
		ball(model, 0.18 * s, base * CF(0, 2.3 * s, 0), col, M.Metal, true)
		for _, sx in { -1, 1 } do
			box(model, V3(0.08, 0.35, 0.3) * s, base * CF(sx * 0.5 * s, 1.55 * s, 0), PAL.iron, M.Metal, true)
		end
	end
	churn(V3(-0.95, 0.27, -0.25), 1, ANG(0, 0.3, 0), rgb(150, 44, 40))
	churn(V3(0.45, 0.27, 0.45), 1, ANG(0, 1.4, 0), nil)
	churn(V3(1.35, 0.27, -0.75), 0.72, ANG(0, 2.2, 0), rgb(56, 92, 140))
end

-------------------------------------------------------------------------------
-- Uncommon: Wheelbarrow (3 x 3 x 6)
-------------------------------------------------------------------------------
items.deco_wheelbarrow = function(model: Model, size: Vector3, rng: Random)
	local green = vary(rgb(78, 112, 74), rng, 0.01, 0.03, 0.03)
	wheel(model, CF(0, 0.7, -2.3), 1.4, 0.3, rng, { segs = 8, spokes = 6, tire = true, rimColor = PAL.oak, d = "nc", hubColor = rgb(150, 60, 44) })
	-- handles, grips and legs
	for _, s in { -1, 1 } do
		local a, b = V3(s * 0.25, 0.7, -2.3), V3(s * 0.95, 1.3, 2.9)
		bar(model, a, b, 0.16, 0.16, vary(PAL.oak, rng), M.Wood, "nc")
		rod(model, a:Lerp(b, 0.88), b, 0.2, rgb(70, 50, 36), M.Leather, true)
		bar(model, V3(s * 0.8, 1.05, 1.1), V3(s * 0.85, 0.05, 1.3), 0.14, 0.14, vary(PAL.oak, rng), M.Wood, true)
	end
	-- painted tray
	box(model, V3(1.7, 0.12, 2.6), CF(0, 1.15, -0.3), green, M.WoodPlanks)
	box(model, V3(0.12, 0.8, 2.8), CF(1.0, 1.55, -0.3) * ANG(0, 0, rad(-15)), green, M.WoodPlanks)
	box(model, V3(0.12, 0.8, 2.8), CF(-1.0, 1.55, -0.3) * ANG(0, 0, rad(15)), green, M.WoodPlanks)
	box(model, V3(2.0, 0.9, 0.12), CF(0, 1.55, -1.75) * ANG(rad(-35), 0, 0), green, M.WoodPlanks)
	box(model, V3(2.0, 0.7, 0.12), CF(0, 1.5, 1.08) * ANG(rad(15), 0, 0), green, M.WoodPlanks)
	for _, s in { -1, 1 } do
		box(model, V3(0.16, 0.1, 2.9), CF(s * 1.11, 1.95, -0.3) * ANG(0, 0, rad(-s * 15)), PAL.oak, M.Wood, true)
	end
	-- soil load with seedlings and a trowel
	box(model, V3(1.8, 0.4, 2.4), CF(0, 1.5, -0.3), rgb(78, 58, 42), M.Ground, true)
	for i = 1, 3 do
		ball(model, rng:NextNumber(0.8, 1.0), V3(rng:NextNumber(-0.4, 0.4), 1.62, -1.1 + i * 0.55), vary(rgb(84, 62, 44), rng), M.Ground, true)
	end
	for i = 1, 3 do
		local p = V3(-0.5 + i * 0.3, 2.05, -0.9 + i * 0.4)
		rod(model, p, p + V3(0, 0.35, 0), 0.05, PAL.leafLight, M.Grass, true)
		ball(model, 0.28, p + V3(0, 0.42, 0), vary(PAL.leafLight, rng), M.LeafyGrass, true)
	end
	box(model, V3(0.22, 0.04, 0.35), CF(0.45, 2.05, 0.3) * ANG(rad(60), 0, 0), rgb(150, 152, 156), M.Metal, true)
	rod(model, V3(0.45, 2.2, 0.38), V3(0.45, 2.5, 0.55), 0.09, PAL.oak, M.Wood, true)
	tuft(model, V3(-0.9, 0, -2.4), rng, 0.7)
	tuft(model, V3(0.9, 0, 1.6), rng, 0.7)
end

-------------------------------------------------------------------------------
-- Uncommon: Wagon Wheel Display (5 x 6 x 3)
-------------------------------------------------------------------------------
items.deco_wagon_wheel = function(model: Model, size: Vector3, rng: Random)
	local copper = rgb(184, 115, 51)
	local weathered = rgb(152, 124, 96)
	box(model, V3(0.5, 5.4, 0.5), CF(1.4, 2.7, 1.0) * tilt(rng, 2), vary(weathered, rng), M.Wood)
	box(model, V3(0.62, 0.14, 0.62), CF(1.4, 5.45, 1.0), vary(PAL.timber, rng), M.Wood, true)
	for _, y in { 1.2, 4.6 } do
		box(model, V3(0.54, 0.1, 0.54), CF(1.4, y, 1.0), copper, M.Metal, true)
	end
	for i = 1, 2 do
		ball(model, 0.5, V3(1.4 + (i - 1.5) * 0.7, 0.15, 1.2), vary(PAL.stone, rng), M.Rock, true)
	end
	-- iron horseshoe for luck
	box(model, V3(0.07, 0.4, 0.07), CF(1.25, 4.1, 0.73), PAL.iron, M.CorrodedMetal, true)
	box(model, V3(0.07, 0.4, 0.07), CF(1.55, 4.1, 0.73), PAL.iron, M.CorrodedMetal, true)
	box(model, V3(0.37, 0.07, 0.07), CF(1.4, 3.92, 0.73), PAL.iron, M.CorrodedMetal, true)
	-- the big wheel leans back against the post, a smaller one in front
	wheel(model, CF(-0.5, 2.08, 0.35) * ANG(rad(10), 0, 0) * ANG(0, rad(90), 0), 4.2, 0.3, rng, {
		segs = 10,
		spokes = 8,
		tire = true,
		rimColor = rgb(136, 100, 70),
		hubColor = rgb(150, 60, 44),
		d = "nc",
	})
	wheel(model, CF(0.55, 1.47, -0.6) * ANG(rad(14), 0, 0) * ANG(0, rad(90), 0), 3.0, 0.25, rng, {
		segs = 8,
		spokes = 6,
		rimColor = rgb(120, 92, 66),
		hubColor = rgb(70, 92, 70),
		d = "nc",
	})
	tuft(model, V3(-1.9, 0, -0.9), rng, 0.8)
end

-------------------------------------------------------------------------------
-- Rare: Hay Wagon (8 x 7 x 14)
-------------------------------------------------------------------------------
items.deco_hay_wagon = function(model: Model, size: Vector3, rng: Random)
	local wood = rgb(118, 84, 58)
	local red = rgb(142, 52, 40)
	for _, sx in { -1, 1 } do
		wheel(model, CF(sx * 3.45, 1.6, 3.6), 3.2, 0.35, rng, { segs = 8, spokes = 6, rimColor = PAL.oak, hubColor = red, d = "nc" })
		wheel(model, CF(sx * 3.45, 1.3, -2.8), 2.6, 0.35, rng, { segs = 8, spokes = 6, rimColor = PAL.oak, hubColor = red, d = "nc" })
	end
	rod(model, V3(-3.4, 1.6, 3.6), V3(3.4, 1.6, 3.6), 0.3, PAL.iron, M.Metal, true)
	rod(model, V3(-3.4, 1.3, -2.8), V3(3.4, 1.3, -2.8), 0.3, PAL.iron, M.Metal, true)
	box(model, V3(6.0, 0.4, 0.5), CF(0, 2.1, 3.6), vary(PAL.timber, rng), M.Wood)
	box(model, V3(6.0, 0.6, 0.5), CF(0, 1.95, -2.8), vary(PAL.timber, rng), M.Wood)
	-- bed, sides, stakes
	box(model, V3(5.6, 0.25, 10), CF(0, 2.45, 0.4), vary(wood, rng), M.WoodPlanks)
	for _, sx in { -1, 1 } do
		box(model, V3(0.15, 0.5, 10), CF(sx * 2.85, 2.95, 0.4), vary(red, rng, 0.01, 0.04, 0.05), M.WoodPlanks)
		box(model, V3(0.15, 0.5, 10), CF(sx * 2.85, 3.6, 0.4), vary(red, rng, 0.01, 0.04, 0.05), M.WoodPlanks)
		for _, z in { -3.4, 0.9, 5.0 } do
			box(model, V3(0.22, 1.7, 0.22), CF(sx * 2.97, 3.25, z) * tilt(rng, 1.5), vary(PAL.timber, rng), M.Wood, true)
		end
	end
	box(model, V3(5.6, 1.0, 0.15), CF(0, 3.1, -4.6), vary(red, rng), M.WoodPlanks)
	box(model, V3(5.6, 1.0, 0.15), CF(0, 3.1, 5.4), vary(red, rng), M.WoodPlanks)
	-- tongue and singletree
	bar(model, V3(0, 1.6, -3.4), V3(0, 0.25, -6.8), 0.25, 0.25, vary(PAL.oak, rng), M.Wood, "nc")
	box(model, V3(2.0, 0.15, 0.15), CF(0, 0.5, -6.3), vary(PAL.timber, rng), M.Wood, true)
	-- hay load
	box(model, V3(5.4, 1.6, 9.6), CF(0, 3.4, 0.4), vary(HAY, rng), M.Grass)
	box(model, V3(4.8, 1.3, 8.2), CF(0.1, 4.75, 0.3) * ANG(0, rad(2), 0), vary(HAY, rng), M.Grass)
	box(model, V3(3.6, 0.9, 6.0), CF(-0.1, 5.6, 0.5) * ANG(0, rad(-3), 0), vary(HAY, rng), M.Grass, "nc")
	for i = 1, 4 do
		local sx = if i % 2 == 0 then -1 else 1
		local d = rng:NextNumber(1.2, 1.7)
		ball(model, d, V3(sx * rng:NextNumber(1.6, 2.4), rng:NextNumber(4.2, 5.0), -3.6 + i * 1.8), vary(HAY, rng, 0.01, 0.08, 0.1), M.Grass, true)
	end
end

-------------------------------------------------------------------------------
-- Rare: Scarecrow (5 x 9 x 2)
-------------------------------------------------------------------------------
items.deco_scarecrow = function(model: Model, size: Vector3, rng: Random)
	local plaid = vary(rgb(150, 58, 46), rng, 0.01, 0.04, 0.04)
	local denim = vary(rgb(62, 86, 124), rng, 0.01, 0.04, 0.04)
	local burlap = rgb(196, 168, 120)
	local felt = rgb(72, 58, 48)
	box(model, V3(0.35, 8.2, 0.35), CF(0, 4.1, 0.3), vary(PAL.timber, rng), M.Wood)
	box(model, V3(4.6, 0.3, 0.3), CF(0, 6.2, 0.3), vary(PAL.timber, rng), M.Wood, "nc")
	cyl(model, 0.2, 1.7, CF(0, 0.1, 0.2), rgb(92, 70, 50), M.Ground, true)
	for i = 1, 3 do
		local a = i / 3 * TAU
		ball(model, 0.4, V3(math.cos(a) * 0.75, 0.15, 0.2 + math.sin(a) * 0.55), vary(PAL.stone, rng), M.Rock, true)
	end
	tuft(model, V3(-0.6, 0.1, -0.3), rng, 0.7, HAY)
	tuft(model, V3(0.5, 0.1, 0.6), rng, 0.7, HAY)
	tuft(model, V3(-1.6, 0, -0.5), rng, 0.8)
	-- shirt with plaid lines
	box(model, V3(1.6, 1.9, 0.8), CF(0, 5.65, -0.15), plaid, M.Fabric, "nc")
	for k = -1, 1 do
		box(model, V3(1.62, 0.07, 0.82), CF(0, 5.65 + k * 0.6, -0.15), rgb(90, 36, 30), M.Fabric, true)
	end
	for _, x in { -0.4, 0.4 } do
		box(model, V3(0.07, 1.92, 0.82), CF(x, 5.65, -0.15), rgb(214, 190, 120), M.Fabric, true)
	end
	-- overalls
	box(model, V3(1.1, 0.9, 0.06), CF(0, 5.2, -0.57), denim, M.Fabric, true)
	for _, sx in { -1, 1 } do
		box(model, V3(0.18, 1.0, 0.06), CF(sx * 0.42, 6.05, -0.57), denim, M.Fabric, true)
		ball(model, 0.14, V3(sx * 0.42, 5.62, -0.61), PAL.brass, M.Metal, true)
	end
	box(model, V3(1.65, 1.0, 0.85), CF(0, 4.25, -0.15), denim, M.Fabric, "nc")
	for _, sx in { -1, 1 } do
		box(model, V3(0.6, 1.7, 0.6), CF(sx * 0.42, 2.9, -0.15) * ANG(0, 0, rad(sx * 3)), denim, M.Fabric, true)
		box(model, V3(0.66, 0.2, 0.66), CF(sx * 0.44, 2.1, -0.15), vary(denim, rng, 0, 0.05, 0.12), M.Fabric, true)
		for k = -1, 1 do
			box(model, V3(0.06, 0.6, 0.06), CF(sx * 0.44 + k * 0.15, 1.75, -0.15 + k * 0.1) * ANG(rad(k * 15), 0, rad(k * 12)), vary(HAY, rng), M.Grass, true)
		end
	end
	box(model, V3(0.34, 0.34, 0.04), CF(0.44, 3.05, -0.46), plaid, M.Fabric, true)
	-- sleeves and straw hands
	for _, sx in { -1, 1 } do
		box(model, V3(1.4, 0.6, 0.6), CF(sx * 1.5, 6.2, -0.1), plaid, M.Fabric, true)
		box(model, V3(0.1, 0.64, 0.64), CF(sx * 2.15, 6.2, -0.1), rgb(90, 36, 30), M.Fabric, true)
		for k = -1, 1 do
			box(model, V3(0.35, 0.06, 0.06), CF(sx * 2.35, 6.2 + k * 0.14, -0.1 + k * 0.08) * ANG(0, rad(k * 15), rad(k * 10)), vary(HAY, rng), M.Grass, true)
		end
	end
	-- bow tie
	box(model, V3(0.5, 0.22, 0.08), CF(0, 6.5, -0.6), rgb(212, 170, 64), M.Fabric, true)
	box(model, V3(0.12, 0.14, 0.1), CF(0, 6.5, -0.62), rgb(170, 130, 44), M.Fabric, true)
	-- burlap head with stitched face
	cyl(model, 0.14, 0.7, CF(0, 6.62, -0.1), rgb(150, 120, 80), M.Fabric, true)
	ball(model, 1.45, V3(0, 7.25, -0.1), burlap, M.Fabric, "nc")
	for _, sx in { -1, 1 } do
		cyl(model, 0.05, 0.2, CF(sx * 0.25, 7.42, -0.78) * ANG(rad(90), 0, 0), rgb(34, 30, 30), M.SmoothPlastic, true)
	end
	for k = -2, 1 do
		local x = k * 0.14 + 0.07
		box(model, V3(0.12, 0.03, 0.03), CF(x, 6.98 + math.abs(x) * 0.35, -0.75), rgb(60, 44, 32), M.Fabric, true)
	end
	wedge(model, V3(0.12, 0.12, 0.25), CF(0, 7.2, -0.86), rgb(214, 120, 52), M.Plaster, true)
	for i = 1, 6 do
		local a = math.pi + (i - 0.5) / 6 * math.pi
		box(model, V3(0.05, 0.4, 0.05), CF(math.cos(a) * 0.72, 7.6, -0.1 - math.sin(a) * 0.35) * ANG(0, 0, a + math.pi / 2) * ANG(rad(20), 0, 0), vary(HAY, rng), M.Grass, true)
	end
	-- felt hat with feather
	cyl(model, 0.08, 1.9, CF(0, 7.86, -0.1), felt, M.Fabric, true)
	cyl(model, 0.75, 1.15, CF(0, 8.25, -0.1) * ANG(rad(-4), 0, rad(3)), felt, M.Fabric, true)
	cyl(model, 0.16, 1.18, CF(0, 7.98, -0.1), rgb(120, 40, 44), M.Fabric, true)
	box(model, V3(0.05, 0.6, 0.12), CF(0.55, 8.3, -0.1) * ANG(0, 0, rad(-25)), rgb(80, 112, 96), M.Fabric, true)
	-- a crow perched on the arm
	local crow = rgb(40, 38, 44)
	ball(model, 0.45, V3(-1.9, 6.72, -0.1), crow, M.Fabric, true)
	ball(model, 0.28, V3(-1.72, 6.97, -0.22), crow, M.Fabric, true)
	wedge(model, V3(0.06, 0.06, 0.18), CF(-1.66, 6.95, -0.42) * ANG(0, 0, 0), rgb(200, 160, 60), M.SmoothPlastic, true)
	box(model, V3(0.14, 0.04, 0.38), CF(-2.08, 6.78, 0.12) * ANG(rad(-20), 0, 0), crow, M.Fabric, true)
	-- harvest pumpkin
	local orange = rgb(214, 120, 40)
	ball(model, 0.9, V3(0.95, 0.42, -0.4), orange, M.Plaster, true)
	ball(model, 0.75, V3(0.7, 0.36, -0.45), vary(orange, rng), M.Plaster, true)
	ball(model, 0.75, V3(1.2, 0.36, -0.35), vary(orange, rng), M.Plaster, true)
	cyl(model, 0.25, 0.12, CF(0.95, 0.9, -0.4) * ANG(0, 0, rad(12)), rgb(92, 112, 52), M.Wood, true)
end

-------------------------------------------------------------------------------
-- Epic: Farm Windmill (12 x 26 x 12)
-------------------------------------------------------------------------------
items.deco_windmill = function(model: Model, size: Vector3, rng: Random)
	local purple = rgb(92, 62, 120)
	local lime = rgb(210, 202, 184)
	cyl(model, 0.6, 9.0, CF(0, 0.3, 0), vary(PAL.cobble, rng), M.Cobblestone)
	box(model, V3(2.4, 0.3, 1.0), CF(0, 0.15, -4.75), lime, M.Limestone)
	-- tapered stone tower with dressed bands
	local function radiusAt(y: number): number
		return 4.0 - (y - 0.6) / 16 * 0.9
	end
	for i = 0, 4 do
		local y0 = 0.6 + i * 3.2
		local d = (radiusAt(y0) + radiusAt(y0 + 3.2)) -- average diameter
		local col = vary(PAL.stone, rng, 0.01, 0.03, 0.04)
		if i == 0 then
			col = vary(rgb(128, 122, 112), rng, 0.01, 0.03, 0.03)
		end
		cyl(model, 3.2, d, CF(0, y0 + 1.6, 0) * ANG(0, rng:NextNumber(0, TAU), 0), col, M.Cobblestone)
		if i > 0 then
			cyl(model, 0.25, radiusAt(y0) * 2 + 0.2, CF(0, y0, 0), lime, M.Limestone, true)
		end
	end
	for i = 1, 4 do
		local a = i / 4 * TAU + 0.6
		ball(model, rng:NextNumber(0.6, 0.9), V3(math.cos(a) * 3.95, 0.75, math.sin(a) * 3.95), vary(PAL.moss, rng), M.Grass, true)
	end
	-- arched purple door
	local dz = -radiusAt(1.9) + 0.05
	box(model, V3(1.8, 2.6, 0.3), CF(0, 1.9, dz), purple, M.WoodPlanks, "nc")
	cyl(model, 0.3, 1.8, CF(0, 3.2, dz) * ANG(rad(90), 0, 0), purple, M.WoodPlanks, true)
	for _, sx in { -1, 1 } do
		box(model, V3(0.35, 3.0, 0.5), CF(sx * 1.07, 2.1, dz), vary(lime, rng), M.Limestone, true)
	end
	box(model, V3(0.5, 0.55, 0.5), CF(0, 4.25, dz), lime, M.Limestone, true)
	for _, y in { 1.4, 2.6 } do
		box(model, V3(1.7, 0.1, 0.06), CF(0, y, dz - 0.17), PAL.iron, M.Metal, true)
	end
	ball(model, 0.18, V3(0.55, 2.0, dz - 0.2), PAL.brass, M.Metal, true)
	-- windows with open shutters
	local windows = { { -math.pi / 2, 7.5 }, { -math.pi / 2 + 0.9, 11.2 }, { -math.pi / 2 - 1.0, 4.6 } }
	for _, w in windows do
		local a, y = w[1], w[2]
		local r = radiusAt(y)
		local cf = CF(math.cos(a) * r, y, math.sin(a) * r) * ANG(0, -a - math.pi / 2, 0)
		box(model, V3(1.15, 1.45, 0.25), cf, lime, M.Limestone, true)
		box(model, V3(0.85, 1.15, 0.2), cf * CF(0, 0, -0.06), rgb(64, 54, 44), M.Glass, true, { Reflectance = 0.1 })
		for _, s in { -1, 1 } do
			box(model, V3(0.45, 1.15, 0.08), cf * CF(s * 0.82, 0, -0.18), purple, M.WoodPlanks, true)
		end
	end
	-- timber gallery
	cyl(model, 0.25, 9.0, CF(0, 10.0, 0), vary(PAL.oak, rng), M.WoodPlanks)
	local n = 10
	for i = 0, n - 1 do
		local a = i / n * TAU
		box(model, V3(0.15, 1.1, 0.15), CF(math.cos(a) * 4.35, 10.65, math.sin(a) * 4.35), PAL.timber, M.Wood, true)
		local a2 = (i + 0.5) / n * TAU
		box(model, V3(0.12, 0.12, 2 * 4.35 * math.tan(math.pi / n) + 0.05), CF(math.cos(a2) * 4.35, 11.2, math.sin(a2) * 4.35) * ANG(0, -a2, 0), vary(PAL.oak, rng), M.Wood, true)
	end
	-- shingled cap and finial
	cyl(model, 0.4, 7.0, CF(0, 16.8, 0), PAL.timber, M.Wood)
	local capLayers = { { 6.8, 1.2, 17.6 }, { 5.8, 1.2, 18.8 }, { 4.6, 1.2, 20.0 }, { 3.2, 1.0, 21.1 }, { 1.8, 0.8, 22.0 } }
	for _, l in capLayers do
		cyl(model, l[2], l[1], CF(0, l[3], 0) * ANG(0, rng:NextNumber(0, TAU), 0), vary(PAL.shingle, rng, 0.01, 0.04, 0.06), M.RoofShingles)
	end
	cyl(model, 1.2, 0.2, CF(0, 23.0, 0), PAL.brass, M.Metal, true)
	ball(model, 0.5, V3(0, 23.7, 0), PAL.brass, M.Metal, true, { Reflectance = 0.2 })
	-- windshaft
	local hub = V3(0, 19.0, -4.4)
	rod(model, V3(0, 19.0, -2.2), V3(0, 19.0, -4.0), 0.6, PAL.iron, M.Metal, true)
	-- turning lattice sails
	local sails = motionModel(model, "Sails", "FV_Spin", { SpinAxis = Vector3.zAxis, SpinSpeed = 24 })
	cyl(sails, 0.8, 1.0, CF(hub) * ANG(rad(90), 0, 0), PAL.timber, M.Wood, "nc")
	ball(sails, 0.6, hub + V3(0, 0, -0.45), PAL.brass, M.Metal, true)
	local canvas = rgb(232, 220, 196)
	for k = 0, 3 do
		local phi = k * math.pi / 2 + math.pi / 4
		local u = V3(math.cos(phi), math.sin(phi), 0)
		local v = V3(-math.sin(phi), math.cos(phi), 0)
		bar(sails, hub + u * 0.4, hub + u * 5.8, 0.3, 0.3, vary(PAL.timber, rng), M.Wood, "nc", Vector3.zAxis)
		bar(sails, hub + u * 1.4 + v * 1.55, hub + u * 5.7 + v * 1.55, 0.12, 0.12, vary(PAL.oak, rng), M.Wood, true, Vector3.zAxis)
		for j = 0, 7 do
			local r = 1.5 + j * 0.58
			bar(sails, hub + u * r - v * 0.35, hub + u * r + v * 1.55, 0.1, 0.1, vary(PAL.oak, rng), M.Wood, true, Vector3.zAxis)
		end
		local w = if k % 2 == 0 then 1.25 else 0.6
		local center = hub + u * 3.35 + v * (0.2 + w / 2) + V3(0, 0, -0.12)
		box(sails, V3(3.7, w, 0.05), CFrame.fromMatrix(center, u, v), vary(canvas, rng, 0.01, 0.03, 0.04), M.Fabric, "nc")
	end
	sails.WorldPivot = CF(hub)
	-- fantail at the back keeps the sails into the wind
	local fanHub = V3(0, 18.2, 4.7)
	for _, sx in { -1, 1 } do
		bar(model, V3(sx * 0.5, 17.2, 2.9), fanHub, 0.15, 0.15, PAL.timber, M.Wood, true)
	end
	local fan = motionModel(model, "Fantail", "FV_Spin", { SpinAxis = Vector3.xAxis, SpinSpeed = 60 })
	cyl(fan, 0.3, 0.35, CF(fanHub) * ANG(0, 0, rad(90)), PAL.timber, M.Wood, true)
	for i = 0, 5 do
		local a = i / 6 * TAU
		box(fan, V3(0.06, 0.85, 0.32), CF(fanHub) * ANG(a, 0, 0) * CF(0, 0.55, 0) * ANG(0, rad(25), 0), vary(canvas, rng), M.WoodPlanks, true)
	end
	fan.WorldPivot = CF(fanHub)
	-- flour sacks by the door
	for i = 1, 3 do
		local p = V3(-1.9 - (i % 2) * 0.6, 0.6 + 0.45 + (if i == 3 then 0.75 else 0), -4.1 + (i % 2) * 0.3)
		ball(model, 0.9, p, vary(rgb(220, 206, 176), rng), M.Fabric, true)
		box(model, V3(0.3, 0.3, 0.3), CF(p + V3(0, 0.5, 0)), rgb(200, 186, 150), M.Fabric, true)
	end
	tuft(model, V3(2.4, 0.6, -3.8), rng, 0.9)
	tuft(model, V3(-3.6, 0.6, 1.5), rng, 0.9)
end

-------------------------------------------------------------------------------
-- Legendary: Mill Water Wheel (10 x 16 x 16)
-------------------------------------------------------------------------------
items.deco_water_wheel = function(model: Model, size: Vector3, rng: Random)
	local wx, wy, R = -1.8, 5.8, 5.0
	local wet = rgb(100, 96, 90)
	local lime = rgb(212, 204, 186)
	local water = { Transparency = 0.35, Reflectance = 0.15, CastShadow = false }
	local waterCol = rgb(78, 128, 140)
	-- millrace channel
	box(model, V3(4.0, 0.4, 16), CF(wx, 0.2, 0), vary(wet, rng), M.Cobblestone)
	for _, z in { -6, -2, 2, 6 } do
		box(model, V3(1.0, 2.2, 4.0), CF(-4.3, 1.1, z) * ANG(0, rad(rng:NextNumber(-1, 1)), 0), vary(PAL.stone, rng, 0.01, 0.03, 0.06), M.Cobblestone)
	end
	for _, z in { -4, 4 } do
		box(model, V3(1.2, 0.25, 8), CF(-4.3, 2.32, z), vary(lime, rng), M.Limestone, true)
	end
	for _, sz in { -1, 1 } do
		box(model, V3(1.0, 2.2, 1.5), CF(0.7, 1.1, sz * 7.25), vary(PAL.stone, rng), M.Cobblestone)
	end
	box(model, V3(3.8, 0.8, 16), CF(wx, 0.8, 0), waterCol, M.Glass, true, water)
	local foam = {}
	for i = 1, 3 do
		foam[i] = ball(model, 0.7, V3(wx + (i - 2) * 0.7, 1.2, -1.8 - i * 0.3), rgb(214, 230, 232), M.Glass, true, { Transparency = 0.35 })
	end
	-- the turning wheel
	local spin = motionModel(model, "WaterWheel", "FV_Spin", { SpinAxis = Vector3.xAxis, SpinSpeed = -18 })
	local pivot = CF(wx, wy, 0)
	for _, dx in { -1.0, 1.0 } do
		wheel(spin, pivot * CF(dx, 0, 0), R * 2, 0.3, rng, {
			segs = 12,
			spokes = 8,
			rimColor = PAL.oak,
			rimT = 0.4,
			hubD = 1.4,
			hubColor = PAL.timber,
			capColor = PAL.gold,
			d = "nc",
		})
	end
	for i = 0, 11 do
		local a = (i + 0.5) / 12 * TAU
		box(spin, V3(2.2, 0.9, 0.12), pivot * ANG(a, 0, 0) * CF(0, R - 0.5, 0), vary(PAL.oak, rng, 0.01, 0.05, 0.1), M.WoodPlanks, true)
	end
	cyl(spin, 2.4, 0.9, pivot * ANG(0, 0, rad(90)), PAL.gold, M.Metal, true, { Reflectance = 0.2 })
	spin.WorldPivot = pivot
	-- axle and timber bearing frame
	rod(model, V3(-4.4, wy, 0), V3(0.4, wy, 0), 0.45, PAL.iron, M.Metal, "nc")
	box(model, V3(0.5, wy - 2.45, 0.5), CF(-4.3, (2.45 + wy) / 2, 0), vary(PAL.timber, rng), M.Wood)
	box(model, V3(0.8, 0.6, 0.8), CF(-4.3, wy, 0), vary(PAL.timber, rng), M.Wood, true)
	for _, sz in { -1, 1 } do
		bar(model, V3(-4.3, 2.45, sz * 1.3), V3(-4.3, wy - 0.4, sz * 0.2), 0.25, 0.25, vary(PAL.timber, rng), M.Wood, true)
	end
	-- the mill house
	for c = 0, 2 do
		for k = -1, 1 do
			local col = vary(if c == 0 then rgb(122, 116, 106) else PAL.stone, rng, 0.01, 0.03, 0.05)
			local blk = box(model, V3(4.4, 1.4, 4.33), CF(2.6, 0.7 + c * 1.4, k * 4.333) * ANG(0, rad(rng:NextNumber(-0.5, 0.5)), 0), col, M.Cobblestone)
			blk.Name = "MillWall"
		end
	end
	box(model, V3(4.2, 4.6, 12.8), CF(2.6, 6.5, 0), vary(PAL.cream, rng, 0, 0.02, 0.03), M.Plaster)
	-- timber framing (front gable face and wheel side)
	for _, x in { 0.65, 4.55 } do
		box(model, V3(0.3, 4.6, 0.15), CF(x, 6.5, -6.45), vary(PAL.timber, rng), M.Wood, true)
	end
	box(model, V3(4.2, 0.3, 0.15), CF(2.6, 6.4, -6.45), vary(PAL.timber, rng), M.Wood, true)
	bar(model, V3(0.75, 4.3, -6.46), V3(2.0, 6.3, -6.46), 0.22, 0.12, vary(PAL.timber, rng), M.Wood, true)
	bar(model, V3(4.45, 4.3, -6.46), V3(3.2, 6.3, -6.46), 0.22, 0.12, vary(PAL.timber, rng), M.Wood, true)
	for _, z in { -6.3, -2.1, 2.1, 6.3 } do
		box(model, V3(0.15, 4.6, 0.3), CF(0.45, 6.5, z), vary(PAL.timber, rng), M.Wood, true)
	end
	box(model, V3(0.15, 0.3, 12.8), CF(0.45, 6.6, 0), vary(PAL.timber, rng), M.Wood, true)
	-- gable and slate roof
	gable(model, 4.2, 2.6, 12.8, CF(2.6, 8.8, 0), vary(PAL.cream, rng, 0, 0.02, 0.03), M.Plaster)
	local ridge = V3(2.6, 11.55, 0)
	local theta = math.atan2(2.6, 2.1)
	for _, s in { -1, 1 } do
		local eave = V3(2.6 + s * 2.38, 8.8 - 0.28 * math.tan(theta) + 0.15, 0)
		local normal = V3(s * math.sin(theta), math.cos(theta), 0)
		bar(model, eave, ridge, 13.6, 0.25, vary(PAL.slate, rng), M.Slate, false, normal)
		for k = 1, 3 do
			local t = k / 4
			local p0 = eave:Lerp(ridge, t - 0.1) + normal * 0.16
			local p1 = eave:Lerp(ridge, t + 0.06) + normal * 0.16
			bar(model, p0, p1, 13.65, 0.06, vary(PAL.slate, rng, 0.01, 0.04, 0.1), M.Slate, true, normal)
		end
	end
	box(model, V3(0.4, 0.4, 13.8), CF(ridge + V3(0, 0.1, 0)) * ANG(0, 0, rad(45)), vary(PAL.slate, rng, 0, 0.02, -0.1), M.Slate, true)
	box(model, V3(1.0, 3.2, 1.0), CF(3.8, 12.0, 4.5), vary(rgb(150, 84, 62), rng), M.Brick)
	local chimneyCap = box(model, V3(1.2, 0.2, 1.2), CF(3.8, 13.7, 4.5), lime, M.Limestone, true)
	emitter(chimneyCap, {
		texture = "rbxasset://textures/particles/smoke_main.dds",
		rate = 3,
		life = { 4, 6 },
		speed = { 1, 1.6 },
		spread = Vector2.new(10, 10),
		size = seq({ { 0, 0.6 }, { 1, 2.6 } }),
		transparency = seq({ { 0, 1 }, { 0.15, 0.75 }, { 1, 1 } }),
		color = ColorSequence.new(rgb(210, 206, 200)),
		lightEmission = 0,
		accel = V3(0.4, 0.2, 0),
	})
	-- window, door, lantern, plaque
	box(model, V3(1.4, 1.4, 0.15), CF(2.6, 7.2, -6.47), vary(PAL.oak, rng), M.Wood, true)
	box(model, V3(1.1, 1.1, 0.12), CF(2.6, 7.2, -6.5), rgb(255, 214, 160), M.Glass, true, { Transparency = 0.25 })
	box(model, V3(1.6, 2.6, 0.2), CF(2.6, 1.3, -6.55), vary(PAL.oak, rng), M.WoodPlanks, "nc")
	box(model, V3(2.1, 0.35, 0.3), CF(2.6, 2.75, -6.55), lime, M.Limestone, true)
	ball(model, 0.16, V3(3.15, 1.3, -6.7), PAL.gold, M.Metal, true)
	bar(model, V3(1.15, 3.9, -6.5), V3(1.15, 3.9, -7.05), 0.08, 0.08, PAL.iron, M.Metal, true)
	cyl(model, 0.12, 0.5, CF(1.15, 3.7, -7.05), PAL.gold, M.Metal, true)
	local core = box(model, V3(0.35, 0.5, 0.35), CF(1.15, 3.35, -7.05), rgb(255, 210, 150), M.Neon, true)
	cyl(model, 0.1, 0.45, CF(1.15, 3.05, -7.05), PAL.gold, M.Metal, true)
	light(core, "Point", 14, 1.4)
	box(model, V3(1.2, 0.5, 0.06), CF(2.6, 4.75, -6.52), PAL.gold, M.Metal, true, { Reflectance = 0.25 })
	-- marble millstone resting on the wall
	cyl(model, 0.4, 1.7, CF(-4.3, 2.65, 6.0), PAL.marble, M.Marble, true)
	cyl(model, 0.42, 0.35, CF(-4.3, 2.65, 6.0), PAL.timber, M.Wood, true)
	-- wooden flume on a trestle, pouring onto the wheel
	box(model, V3(1.4, 0.15, 7.4), CF(wx, 11.4, 4.3), vary(PAL.oak, rng), M.WoodPlanks, "nc")
	for _, s in { -1, 1 } do
		box(model, V3(0.12, 0.6, 7.4), CF(wx + s * 0.7, 11.75, 4.3), vary(PAL.oak, rng), M.WoodPlanks, true)
		box(model, V3(0.35, 11.0, 0.35), CF(wx + s * 0.8, 5.9, 7.3), vary(PAL.timber, rng), M.Wood)
	end
	box(model, V3(2.0, 0.3, 0.4), CF(wx, 11.2, 7.3), vary(PAL.timber, rng), M.Wood, true)
	bar(model, V3(wx - 0.8, 2.0, 7.3), V3(wx + 0.8, 9.0, 7.3), 0.18, 0.18, PAL.timber, M.Wood, true, Vector3.zAxis)
	bar(model, V3(wx + 0.8, 2.0, 7.3), V3(wx - 0.8, 9.0, 7.3), 0.18, 0.18, PAL.timber, M.Wood, true, Vector3.zAxis)
	bar(model, V3(0.4, 9.0, 2.0), V3(wx + 0.7, 11.3, 2.0), 0.2, 0.2, PAL.timber, M.Wood, true)
	box(model, V3(1.15, 0.35, 7.4), CF(wx, 11.62, 4.3), waterCol, M.Glass, true, water)
	box(model, V3(1.0, 1.0, 0.08), CF(wx, 10.95, 0.55) * ANG(rad(12), 0, 0), rgb(150, 196, 206), M.Glass, true, { Transparency = 0.45, Reflectance = 0.2 })
	local fall = box(model, V3(0.8, 0.7, 0.08), CF(wx, 10.2, 0.35) * ANG(rad(6), 0, 0), rgb(160, 204, 214), M.Glass, true, { Transparency = 0.55, Reflectance = 0.2 })
	emitter(fall, {
		rate = 12,
		life = { 0.5, 0.9 },
		speed = { 1.5, 3 },
		spread = Vector2.new(25, 25),
		size = seq({ { 0, 0.18 }, { 1, 0.08 } }),
		color = ColorSequence.new(rgb(210, 236, 244)),
		lightEmission = 0.3,
		accel = V3(0, -25, 0),
		dir = Enum.NormalId.Bottom,
	})
	emitter(foam[2], {
		texture = "rbxasset://textures/particles/smoke_main.dds",
		rate = 4,
		life = { 1.5, 2.5 },
		speed = { 0.3, 0.6 },
		size = seq({ { 0, 0.8 }, { 1, 2 } }),
		transparency = seq({ { 0, 1 }, { 0.3, 0.8 }, { 1, 1 } }),
		color = ColorSequence.new(rgb(236, 244, 246)),
		lightEmission = 0.2,
	})
end

-------------------------------------------------------------------------------
-- Mythic: Golden Harvest Carriage (10 x 12 x 18)
-------------------------------------------------------------------------------
items.deco_golden_carriage = function(model: Model, size: Vector3, rng: Random)
	local gold = rgb(226, 180, 72)
	local goldX = { Reflectance = 0.25 }
	local deep = rgb(92, 52, 40)
	local velvet = rgb(108, 62, 150)
	local wheat = rgb(222, 186, 90)
	local glows = { PAL.pink, PAL.cyan, PAL.violet }
	-- gilded wheels with glowing hubs
	for _, sx in { -1, 1 } do
		wheel(model, CF(sx * 4.3, 2.3, 4.8), 4.6, 0.4, rng, {
			segs = 12,
			spokes = 8,
			rimColor = gold,
			rimMat = M.Metal,
			rimExtra = goldX,
			spokeColor = deep,
			hubColor = gold,
			hubMat = M.Metal,
			capColor = PAL.cyan,
			capMat = M.Neon,
			d = "nc",
		})
		wheel(model, CF(sx * 4.3, 1.8, -4.2), 3.6, 0.4, rng, {
			segs = 10,
			spokes = 8,
			rimColor = gold,
			rimMat = M.Metal,
			rimExtra = goldX,
			spokeColor = deep,
			hubColor = gold,
			hubMat = M.Metal,
			capColor = PAL.violet,
			capMat = M.Neon,
			d = "nc",
		})
	end
	rod(model, V3(-4.2, 2.3, 4.8), V3(4.2, 2.3, 4.8), 0.3, PAL.iron, M.Metal, true)
	rod(model, V3(-4.2, 1.8, -4.2), V3(4.2, 1.8, -4.2), 0.3, PAL.iron, M.Metal, true)
	-- chassis and leaf springs
	box(model, V3(0.4, 0.35, 10.4), CF(0, 2.6, 0.3), PAL.timber, M.Wood, true)
	for _, z in { -4.2, 4.8 } do
		for _, sx in { -1, 1 } do
			box(model, V3(0.3, 0.14, 1.6), CF(sx * 2.4, 2.95 + (if z > 0 then 0.25 else 0), z) * ANG(rad(sx * 6), 0, 0), PAL.iron, M.Metal, true)
		end
	end
	-- body
	box(model, V3(6.4, 0.3, 10.6), CF(0, 3.4, 0.3), deep, M.WoodPlanks)
	for _, sx in { -1, 1 } do
		box(model, V3(0.25, 1.4, 10.6), CF(sx * 3.2, 4.25, 0.3), deep, M.WoodPlanks, false, { Reflectance = 0.05 })
		box(model, V3(0.2, 1.1, 10.8), CF(sx * 3.45, 5.4, 0.3) * ANG(0, 0, rad(-sx * 18)), vary(deep, rng, 0, 0.03, 0.05), M.WoodPlanks)
		box(model, V3(0.18, 0.14, 10.9), CF(sx * 3.62, 5.95, 0.3), gold, M.Metal, true, goldX)
		box(model, V3(0.1, 0.16, 10.7), CF(sx * 3.33, 3.55, 0.3), gold, M.Metal, true, goldX)
		for k = -1, 1 do
			cyl(model, 0.06, 0.9, CF(sx * 3.34, 4.3, 0.3 + k * 3.3) * ANG(0, 0, rad(90)), gold, M.Metal, true, goldX)
		end
		cyl(model, 0.1, 0.4, CF(sx * 3.37, 4.3, 0.3) * ANG(0, 0, rad(90)), PAL.violet, M.Neon, true)
	end
	box(model, V3(6.4, 1.6, 0.25), CF(0, 4.3, -5.0), deep, M.WoodPlanks)
	box(model, V3(6.4, 1.8, 0.25), CF(0, 4.4, 5.6), deep, M.WoodPlanks)
	box(model, V3(6.5, 0.14, 0.3), CF(0, 5.12, -5.0), gold, M.Metal, true, goldX)
	box(model, V3(6.5, 0.14, 0.3), CF(0, 5.32, 5.6), gold, M.Metal, true, goldX)
	for _, sx in { -1, 1 } do
		for _, z in { -5.0, 5.6 } do
			cyl(model, 2.6, 0.32, CF(sx * 3.3, 4.6, z), gold, M.Metal, true, goldX)
			ball(model, 0.5, V3(sx * 3.3, 6.1, z), gold, M.Metal, true, goldX)
		end
	end
	-- driver's bench with velvet cushion
	box(model, V3(5.0, 0.3, 1.4), CF(0, 5.6, -5.9), deep, M.WoodPlanks)
	box(model, V3(4.6, 0.25, 1.2), CF(0, 5.88, -5.9), velvet, M.Fabric, true)
	box(model, V3(5.0, 1.0, 0.2), CF(0, 6.3, -5.25), deep, M.WoodPlanks, true)
	box(model, V3(5.0, 0.15, 1.4), CF(0, 4.2, -6.75) * ANG(rad(-25), 0, 0), deep, M.WoodPlanks, true)
	for _, sx in { -1, 1 } do
		box(model, V3(0.2, 1.1, 0.2), CF(sx * 2.2, 4.95, -5.6), gold, M.Metal, true, goldX)
	end
	-- crystal lanterns
	for i, sx in { -1, 1 } do
		local lp = V3(sx * 2.8, 6.9, -6.6)
		rod(model, V3(sx * 2.4, 5.7, -6.2), lp - V3(0, 0.45, 0), 0.12, gold, M.Metal, true)
		cyl(model, 0.14, 0.6, CF(lp + V3(0, 0.5, 0)), gold, M.Metal, true, goldX)
		box(model, V3(0.5, 0.7, 0.5), CF(lp), if i == 1 then PAL.violet else PAL.cyan, M.Glass, true, { Transparency = 0.35 })
		local core = ball(model, 0.3, lp, if i == 1 then PAL.pink else PAL.cyan, M.Neon, true)
		cyl(model, 0.12, 0.6, CF(lp - V3(0, 0.42, 0)), gold, M.Metal, true, goldX)
		light(core, "Point", 14, 1.2, if i == 1 then PAL.pink else PAL.cyan)
	end
	-- tongue
	bar(model, V3(0, 2.4, -5.6), V3(0, 0.6, -8.6), 0.3, 0.3, deep, M.Wood, "nc")
	box(model, V3(2.2, 0.16, 0.16), CF(0, 0.8, -8.3), gold, M.Metal, true, goldX)
	-- overflowing golden wheat
	box(model, V3(6.0, 1.4, 10.2), CF(0, 4.25, 0.3), vary(wheat, rng), M.Grass)
	box(model, V3(5.4, 1.0, 9.0), CF(0.1, 5.4, 0.3) * ANG(0, rad(2), 0), vary(wheat, rng), M.Grass)
	box(model, V3(4.0, 0.8, 6.5), CF(-0.1, 6.2, 0.4) * ANG(0, rad(-3), 0), vary(wheat, rng), M.Grass, "nc")
	local sheaves = { V3(-1.4, 0, -2.2), V3(1.3, 0, -1.0), V3(-0.9, 0, 1.4), V3(1.5, 0, 2.6), V3(0, 0, 3.8) }
	for _, sp in sheaves do
		local base = CF(sp.X, 6.6, sp.Z) * tilt(rng, 8)
		cyl(model, 1.8, 0.7, base * CF(0, 0.6, 0), vary(rgb(206, 170, 80), rng), M.Grass, true)
		cyl(model, 0.15, 0.74, base * CF(0, 0.9, 0), gold, M.Metal, true, goldX)
		ball(model, 1.05, base * CF(0, 1.75, 0), vary(rgb(238, 204, 110), rng), M.Grass, true)
		ball(model, 0.7, base * CF(0.3, 2.05, 0.1), vary(rgb(244, 214, 124), rng), M.Grass, true)
	end
	for _ = 1, 8 do
		local sp = sheaves[rng:NextInteger(1, #sheaves)]
		ball(model, 0.18, V3(sp.X + rng:NextNumber(-0.5, 0.5), rng:NextNumber(8.0, 8.8), sp.Z + rng:NextNumber(-0.5, 0.5)), rgb(255, 226, 150), M.Neon, true)
	end
	local fx = anchorPart(model, V3(5.5, 1, 9), CF(0, 7.4, 0.3))
	emitter(fx, {
		rate = 8,
		life = { 2.5, 4 },
		speed = { 0.4, 1 },
		size = seq({ { 0, 0.05 }, { 0.5, 0.25 }, { 1, 0 } }),
		color = ColorSequence.new(rgb(255, 222, 140), rgb(255, 170, 220)),
		lightEmission = 1,
		accel = V3(0, 0.6, 0),
		volume = true,
	})
	-- floating harvest crystal
	local cc = V3(0, 9.9, 0.3)
	local bob = motionModel(model, "HarvestCrystal", "FV_Bob", { BobHeight = 0.5, BobPeriod = 4 })
	box(bob, V3(0.9, 1.8, 0.9), CF(cc) * ANG(0, rad(45), 0), PAL.violet, M.Glass, true, { Transparency = 0.2, Reflectance = 0.25 })
	box(bob, V3(0.4, 1.0, 0.4), CF(cc + V3(0.6, -0.3, 0)) * ANG(0, rad(30), rad(-25)), PAL.pink, M.Glass, true, { Transparency = 0.2 })
	box(bob, V3(0.4, 1.0, 0.4), CF(cc + V3(-0.6, -0.3, 0.1)) * ANG(0, rad(60), rad(25)), PAL.cyan, M.Glass, true, { Transparency = 0.2 })
	local crystalCore = box(bob, V3(0.35, 1.1, 0.35), CF(cc) * ANG(0, rad(45), 0), rgb(255, 236, 190), M.Neon, true)
	ball(bob, 2.3, cc, PAL.violet, M.ForceField, true, { Transparency = 0.3 })
	emitter(crystalCore, {
		rate = 10,
		life = { 1.5, 2.5 },
		speed = { 0.5, 1.2 },
		size = seq({ { 0, 0.3 }, { 1, 0 } }),
		color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, PAL.pink),
			ColorSequenceKeypoint.new(0.5, PAL.cyan),
			ColorSequenceKeypoint.new(1, PAL.violet),
		}),
		lightEmission = 1,
	})
	bob.WorldPivot = CF(cc)
	-- orbiting motes
	local ring = motionModel(model, "MoteRing", "FV_Spin", { SpinAxis = Vector3.yAxis, SpinSpeed = 40 })
	local ry = 9.2
	for i = 0, 7 do
		local a = i / 8 * TAU
		ball(ring, 0.22, V3(math.cos(a) * 1.9, ry + math.sin(a * 3) * 0.2, 0.3 + math.sin(a) * 1.9), glows[(i % 3) + 1], M.Neon, true)
	end
	ring.WorldPivot = CF(0, ry, 0.3)
end

return { items = items }
