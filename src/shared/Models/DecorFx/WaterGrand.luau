--!strict
-- Lights and particles of the Water Crate's grand pieces (see init.luau; models: assets/blender/water_grand.py).
-- Falling water is droplets that really fall, along the arcs the see-through streams were modelled with.
local rgb = Color3.fromRGB
local V3 = Vector3.new

local DOT = "rbxasset://textures/particles/smoke_main.dds" -- a soft round dot
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local WATER = ColorSequence.new(rgb(240, 250, 253), rgb(206, 236, 245))
local FOAM = ColorSequence.new(rgb(248, 254, 255))

type Fx = { [string]: any }

local function seq(...: number): NumberSequence
	local values = { ... }
	local keys = {}
	for i, v in values do
		table.insert(keys, NumberSequenceKeypoint.new((i - 1) / (#values - 1), v))
	end
	return NumberSequence.new(keys)
end

local function with(base: Fx, more: Fx?): Fx
	local out = table.clone(base)
	for k, v in more or {} do
		out[k] = v
	end
	return out
end

-- Turns an emitter's Top towards `dir`.
local function towards(dir: Vector3): CFrame
	local up = dir.Unit
	local side = if math.abs(up.Y) > 0.95 then Vector3.xAxis else up:Cross(Vector3.yAxis).Unit
	return CFrame.fromMatrix(Vector3.zero, side, up)
end

-- Streaks thrown along `dir` that fall `drop` studs.
local function falling(at: Vector3, dir: Vector3, speed: number, drop: number, gravity: number, rate: number, size: number): Fx
	local life = math.sqrt(2 * drop / gravity)
	return {
		on = "Body",
		at = at,
		turn = towards(dir),
		ParticleEmitter = {
			Texture = DOT,
			Color = WATER,
			LightEmission = 0.2,
			LightInfluence = 0.75,
			Orientation = Enum.ParticleOrientation.VelocityParallel,
			Size = seq(size, size * 1.15),
			Squash = NumberSequence.new(-1.6), -- negative stretches along the path
			Transparency = seq(0.45, 0.15, 0.2, 0.3, 1),
			Lifetime = NumberRange.new(life * 0.95, life),
			Rate = rate,
			Speed = NumberRange.new(speed * 0.95, speed * 1.1),
			SpreadAngle = Vector2.new(5, 5),
			Acceleration = V3(0, -gravity, 0),
		},
	}
end

local function splash(at: Vector3, strength: number, rate: number, spread: number?): Fx
	return {
		on = "Body",
		at = at,
		ParticleEmitter = {
			Texture = DOT,
			Color = FOAM,
			LightEmission = 0.2,
			LightInfluence = 0.75,
			Size = seq(0.16 * strength, 0.34 * strength),
			Transparency = seq(0.3, 0.5, 1),
			Lifetime = NumberRange.new(0.3, 0.55),
			Rate = rate,
			Speed = NumberRange.new(2.5 * strength, 4.5 * strength),
			SpreadAngle = Vector2.new(spread or 40, spread or 40),
			Acceleration = V3(0, -18, 0),
			Rotation = NumberRange.new(0, 360),
		},
	}
end

local function rings(at: Vector3, size: number, rate: number): Fx
	return {
		on = "Body",
		at = at,
		ParticleEmitter = {
			Texture = DOT,
			Color = FOAM,
			LightInfluence = 0.8,
			Orientation = Enum.ParticleOrientation.VelocityPerpendicular,
			Size = seq(size * 0.2, size),
			Transparency = seq(0.55, 1),
			Lifetime = NumberRange.new(0.9, 1.3),
			Rate = rate,
			Speed = NumberRange.new(0.01, 0.01),
			SpreadAngle = Vector2.zero,
			Rotation = NumberRange.new(0, 360),
		},
	}
end

local function mist(at: Vector3, size: number, rate: number, drift: Vector3?): Fx
	return {
		on = "Body",
		at = at,
		ParticleEmitter = {
			Texture = DOT,
			Color = ColorSequence.new(rgb(228, 242, 250)),
			LightEmission = 0.2,
			LightInfluence = 0.8,
			Size = seq(size * 0.4, size),
			Transparency = seq(1, 0.84, 0.9, 1),
			Lifetime = NumberRange.new(2.5, 4),
			Rate = rate,
			Speed = NumberRange.new(0.4, 1),
			SpreadAngle = Vector2.new(50, 50),
			Acceleration = drift or Vector3.zero,
			Rotation = NumberRange.new(0, 360),
			RotSpeed = NumberRange.new(-20, 20),
		},
	}
end

local function light(on: string, at: Vector3, color: Color3, range: number, brightness: number, name: string?): Fx
	return { name = name, on = on, at = at, PointLight = { Color = color, Range = range, Brightness = brightness } }
end

---------------------------------------------------------------------------
-- Tiered fountain: BOWLS, BASIN and SPEED of water_grand.py. The droplets run just outside the
-- streams, because nothing see-through is drawn behind glass.
---------------------------------------------------------------------------
local fountain: { Fx } = {}
for i = 0, 7 do
	local a = i / 8 * 2 * math.pi
	local out = V3(-math.cos(a), 0, math.sin(a))
	table.insert(fountain, falling(out * 2.7 + V3(0, 4.27, 0), out, 2.0, 3.15, 24, 11, 0.24))
	if i % 2 == 1 then
		local land = out * (2.62 + 1.7 * 0.51)
		table.insert(fountain, rings(land + V3(0, 1.13, 0), 1.3, 1.6))
	end
end
for i = 0, 5 do
	local a = i / 6 * 2 * math.pi
	local out = V3(-math.cos(a), 0, math.sin(a))
	table.insert(fountain, falling(out * 1.8 + V3(0, 6.58, 0), out, 1.65, 2.45, 24, 9, 0.2))
end
table.insert(fountain, splash(V3(0, 9.7, 0), 0.75, 12, 22)) -- from the tip of the pinecone
table.insert(fountain, light("Body", V3(0, 2, 0), rgb(190, 230, 255), 12, 0.6))

---------------------------------------------------------------------------
-- Rock waterfall: FALL_A and FALL_B of water_grand.py
---------------------------------------------------------------------------
local falls: { Fx } = {
	splash(V3(0, 7.85, 1.05), 0.7, 12, 50),
	mist(V3(0, 1.3, -0.9), 4.2, 5),
	mist(V3(0, 8, 0.9), 2, 2),
	rings(V3(0, 0.78, -1.9), 3, 1.5),
	rings(V3(-1.3, 0.78, -1.5), 2.2, 1.2),
	rings(V3(1.3, 0.78, -1.5), 2.2, 1.2),
	light("Body", V3(0, 2, -2.5), rgb(170, 230, 255), 14, 0.7),
}
for _, x in { -0.95, 0, 0.95 } do
	table.insert(falls, splash(V3(x, 0.85, -0.75), 1.15, 12))
	table.insert(falls, falling(V3(x, 7.2, -0.12), V3(0, -0.4, -1), 0.9, 6.4, 24, 9, 0.26))
end

---------------------------------------------------------------------------
-- Moonlit spring. Pollen and Moonrise are the moment the great lotus opens.
---------------------------------------------------------------------------
local MAGIC: Fx = {
	Texture = SPARKLE,
	Color = ColorSequence.new(rgb(150, 236, 255), rgb(255, 176, 230)),
	LightEmission = 1,
	LightInfluence = 0,
	Size = seq(0, 0.26, 0.2, 0),
	Transparency = seq(0.6, 0.1, 0.3, 1),
	Lifetime = NumberRange.new(2.5, 4),
	Speed = NumberRange.new(0.6, 1.4),
	SpreadAngle = Vector2.new(25, 25),
	Acceleration = V3(0, 0.3, 0),
	RotSpeed = NumberRange.new(-60, 60),
}
local STARLIGHT = rgb(196, 214, 255)
local moonwell: { Fx } = {
	light("Body", V3(0, 1.8, 0), rgb(120, 214, 255), 16, 1.2),
	light("MoonwellMoon", V3(0, 5.75, 0), rgb(236, 226, 190), 12, 0.9),
	mist(V3(1.6, 1.4, -1.4), 3, 1.5),
	mist(V3(-1.6, 1.4, 1.4), 3, 1.5),
	{ name = "Pollen", on = "MoonwellHeart", at = V3(0, 1.8, 0), ParticleEmitter = with(MAGIC, { EmitCount = 22, Color = ColorSequence.new(rgb(255, 236, 170), rgb(255, 184, 226)), Speed = NumberRange.new(1.4, 3.2), SpreadAngle = Vector2.new(38, 38) }) },
	{ name = "Moonrise", on = "MoonwellMoon", at = V3(0, 5.75, 0), ParticleEmitter = with(MAGIC, { EmitCount = 26, Color = ColorSequence.new(rgb(255, 246, 206), rgb(190, 214, 255)), Speed = NumberRange.new(1.6, 3), SpreadAngle = Vector2.new(180, 180), Acceleration = V3(0, -0.5, 0) }) },
	light("Body", V3(0, 2.6, 0), STARLIGHT, 16, 1, "MoonwellStarsA"),
	light("Body", V3(0, 4.4, 0), STARLIGHT, 16, 1, "MoonwellStarsB"),
	light("Body", V3(0, 7, 0), STARLIGHT, 18, 1.2, "MoonwellStarsC"),
}
for i = 0, 2 do
	local a = i / 3 * 2 * math.pi + 0.6
	table.insert(moonwell, { on = "Body", at = V3(2.6 * math.cos(a), 1.35, 2.6 * math.sin(a)), ParticleEmitter = with(MAGIC, { Rate = 3.5 }) })
end

---------------------------------------------------------------------------
-- Mill water wheel: the wheel turns forwards, so it drips at the front
---------------------------------------------------------------------------
local X = -1.85 -- the wheel
local drips = falling(V3(X, 7.4, -4.75), V3(0, -1, 0), 1, 5.8, 24, 9, 0.17)
drips.ParticleEmitter.SpreadAngle = Vector2.new(25, 25)
local mill: { Fx } = {
	splash(V3(X, 10.95, -0.1), 0.95, 16, 55),
	drips,
	splash(V3(X - 0.7, 1.4, -1.7), 1, 12, 55),
	splash(V3(X + 0.7, 1.4, -1.7), 1, 12, 55),
	mist(V3(X, 1.7, -2), 2.6, 3),
	rings(V3(X, 1.39, -3.4), 2.4, 1.6),
	rings(V3(X, 1.39, -5.4), 1.8, 1),
	{
		on = "Body",
		at = V3(X, 1.42, -2.2), -- foam carried out of the race
		turn = towards(V3(0, 0, -1)),
		ParticleEmitter = {
			Texture = DOT,
			Color = FOAM,
			LightInfluence = 0.8,
			Size = seq(0.2, 0.5, 0.35),
			Transparency = seq(0.35, 0.55, 1),
			Lifetime = NumberRange.new(2.6, 3.4),
			Rate = 7,
			Speed = NumberRange.new(1.2, 1.5),
			SpreadAngle = Vector2.new(16, 0),
			Rotation = NumberRange.new(0, 360),
		},
	},
	{
		on = "Body",
		at = V3(3.4, 14.4, 4.2), -- the chimney
		ParticleEmitter = {
			Texture = DOT,
			Color = ColorSequence.new(rgb(222, 218, 212)),
			LightInfluence = 0.9,
			Size = seq(0.5, 1.4, 2.4),
			Transparency = seq(1, 0.72, 0.86, 1),
			Lifetime = NumberRange.new(4, 6),
			Rate = 2.5,
			Speed = NumberRange.new(1, 1.5),
			SpreadAngle = Vector2.new(8, 8),
			Acceleration = V3(0.35, 0.15, 0),
			Rotation = NumberRange.new(0, 360),
			RotSpeed = NumberRange.new(-15, 15),
		},
	},
	light("MillLamp", V3(0.85, 3.3, -7.2), rgb(255, 208, 140), 14, 1.3),
	light("Body", V3(2.45, 7.4, -7), rgb(255, 214, 150), 8, 0.6),
}
for _, x in { X - 0.45, X + 0.45 } do
	table.insert(mill, falling(V3(x, 12.05, 0.55), V3(0, -0.2, -1), 2.8, 1.2, 24, 14, 0.24))
end

return {
	deco_tiered_fountain = fountain,
	deco_waterfall = falls,
	deco_moonwell = moonwell,
	deco_water_wheel = mill,
} :: { [string]: { Fx } }
