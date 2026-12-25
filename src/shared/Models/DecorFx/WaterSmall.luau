--!strict
-- Lights and particles of the Water Crate's smaller pieces (see init.luau; models: assets/blender/water_small.py,
-- the moments of the bursts: assets/animation/decor_water_small.py).
local rgb = Color3.fromRGB
local V3 = Vector3.new

local DOT = "rbxasset://textures/particles/smoke_main.dds" -- a soft round dot
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local WATER = ColorSequence.new(rgb(232, 248, 252), rgb(196, 232, 242))
local FOAM = ColorSequence.new(rgb(246, 253, 255))

type Fx = { [string]: any }

local function seq(...: number): NumberSequence
	local values = { ... }
	local keys = {}
	for i, v in values do
		table.insert(keys, NumberSequenceKeypoint.new((i - 1) / (#values - 1), v))
	end
	return NumberSequence.new(keys)
end

local function spot(on: string, at: Vector3, emitter: Fx, more: Fx, name: string?): Fx
	local out = table.clone(emitter)
	for k, v in more do
		out[k] = v
	end
	return { name = name, on = on, at = at, ParticleEmitter = out }
end

-- Drops that fall straight down
local GRAVITY = 30
local DROP: Fx = {
	Texture = DOT,
	Color = WATER,
	LightEmission = 0.2,
	LightInfluence = 0.75,
	Orientation = Enum.ParticleOrientation.VelocityParallel,
	EmissionDirection = Enum.NormalId.Bottom,
	Squash = NumberSequence.new(-1.6), -- negative stretches along the path
	Transparency = seq(0.3, 0.1, 0.15, 0.4),
	Acceleration = V3(0, -GRAVITY, 0),
}

local function falling(on: string, at: Vector3, height: number, size: number, more: Fx, name: string?): Fx
	local speed = 0.5
	local life = (math.sqrt(speed * speed + 2 * GRAVITY * height) - speed) / GRAVITY
	local fx = spot(on, at, DROP, more, name)
	fx.ParticleEmitter.Size = seq(size, size * 1.15)
	fx.ParticleEmitter.Speed = NumberRange.new(speed)
	fx.ParticleEmitter.Lifetime = NumberRange.new(life)
	return fx
end

-- Drops that are thrown up and come down again
local SPLASH: Fx = {
	Texture = DOT,
	Color = FOAM,
	LightEmission = 0.2,
	LightInfluence = 0.75,
	Size = seq(0.1, 0.16, 0.08),
	Transparency = seq(0.2, 0.35, 1),
	Lifetime = NumberRange.new(0.25, 0.45),
	Speed = NumberRange.new(2.5, 4.5),
	SpreadAngle = Vector2.new(35, 35),
	Acceleration = V3(0, -18, 0),
}

-- A ring that widens on the water
local RIPPLE: Fx = {
	Texture = DOT,
	Color = FOAM,
	LightInfluence = 0.8,
	Orientation = Enum.ParticleOrientation.VelocityPerpendicular,
	Size = seq(0.2, 1.1),
	Transparency = seq(0.55, 1),
	Lifetime = NumberRange.new(0.8, 1.2),
	Speed = NumberRange.new(0.01),
	SpreadAngle = Vector2.zero,
	Rotation = NumberRange.new(0, 360),
}

local TWINKLE: Fx = {
	Texture = SPARKLE,
	Color = ColorSequence.new(rgb(255, 240, 170), rgb(255, 200, 80)),
	LightEmission = 1,
	LightInfluence = 0,
	Size = seq(0, 0.3, 0.22, 0),
	Transparency = seq(0.3, 0.1, 0.3, 1),
	Lifetime = NumberRange.new(1.2, 2.2),
	Speed = NumberRange.new(0.8, 1.8),
	SpreadAngle = Vector2.new(18, 18),
	Acceleration = V3(0, 0.6, 0),
	RotSpeed = NumberRange.new(-60, 60),
}

---------------------------------------------------------------------------
-- Bird bath: the robin splashes, everybody drinks, the canary sings
---------------------------------------------------------------------------
local robin = V3(-0.42, 3.24, -0.1)
local bath: { Fx } = {
	spot("Body", robin, SPLASH, { EmitCount = 16, SpreadAngle = Vector2.new(50, 50) }, "BathSplash"),
	spot("Body", robin, RIPPLE, { EmitCount = 1, Size = seq(0.3, 1.3) }, "BathSplash"),
	spot("BathBirdB", V3(0, 3.38, 0.1), SPLASH, {
		EmitCount = 14,
		Size = seq(0.06, 0.1, 0.05),
		Speed = NumberRange.new(1.8, 3.4),
		SpreadAngle = Vector2.new(85, 85),
	}, "BathShake"),
	spot("BathBirdCHead", V3(1, 3.85, 0.1), TWINKLE, {
		EmitCount = 4,
		Size = seq(0, 0.2, 0.16, 0),
		Lifetime = NumberRange.new(0.9, 1.4),
	}, "BathSong"),
}
for name, at in { BathSipA = V3(0.8, 3.22, 0.03), BathSipB = V3(-0.8, 3.22, 0.11), BathSipC = V3(0.1, 3.22, 0.8) } do
	table.insert(bath, spot("Body", at, RIPPLE, { EmitCount = 1, Size = seq(0.1, 0.6) }, name))
	table.insert(bath, spot("Body", at, SPLASH, { EmitCount = 3, Size = seq(0.05, 0.07, 0.04), Speed = NumberRange.new(1.2, 2) }, name))
end

---------------------------------------------------------------------------
-- Hand pump: a gush at each stroke, a drip in between
---------------------------------------------------------------------------
local mouth, tub = V3(0, 2.06, -0.345), V3(0, 1.13, -0.345)
local pump: { Fx } = {
	falling("Body", mouth, 0.93, 0.26, { EmitCount = 6, SpreadAngle = Vector2.new(5, 5) }, "PumpGush"),
	falling("Body", mouth, 0.93, 0.11, { Rate = 0.8 }),
	spot("Body", tub, SPLASH, { EmitCount = 12, SpreadAngle = Vector2.new(45, 45), Size = seq(0.12, 0.24, 0.12) }, "PumpSplash"),
	spot("Body", tub, RIPPLE, { EmitCount = 1, Size = seq(0.4, 1.3) }, "PumpSplash"),
	spot("Body", tub, RIPPLE, { Rate = 0.8, Size = seq(0.1, 0.55) }),
}

---------------------------------------------------------------------------
-- Wishing well: the bucket dips and drips; a coin falls in and a wish rises
---------------------------------------------------------------------------
local WISH = V3(-0.3, 1.45, -0.9)
local well: { Fx } = {
	spot("Body", V3(-0.15, 1.43, -0.4), SPLASH, { EmitCount = 14, Speed = NumberRange.new(3, 5.5), Size = seq(0.14, 0.24, 0.12) }, "WellDip"),
	spot("Body", V3(-0.15, 1.43, -0.4), RIPPLE, { EmitCount = 2, Size = seq(0.4, 2.2) }, "WellDip"),
	falling("WellBucket", V3(0, 2.7, 0), 0.9, 0.13, { EmitCount = 4, SpreadAngle = Vector2.new(22, 22) }, "WellDrip"),
	spot("Body", WISH, TWINKLE, {
		EmitCount = 18,
		Lifetime = NumberRange.new(1.8, 3),
		Speed = NumberRange.new(1.2, 2.6),
		SpreadAngle = Vector2.new(20, 20),
	}, "WellWish"),
	{ on = "Body", at = V3(0, 2, 0), PointLight = { Color = rgb(150, 214, 236), Range = 8, Brightness = 0.5 } },
}

---------------------------------------------------------------------------
-- Rain chain: drops from cup to cup down the front of the chain and into the bowl
---------------------------------------------------------------------------
local rain: { Fx } = {}
local TOP, STEP, FRONT = 7.34, 0.8, -0.58
for i = 0, 6 do
	local on = if i < 4 then "RainChain" else "RainChainLow"
	table.insert(rain, falling(on, V3(0, TOP - STEP * i - 0.1, FRONT), STEP - 0.12, 0.12, { Rate = 2.6 }))
end
local bowl = V3(0, 1.01, FRONT)
table.insert(rain, falling("RainChainLow", V3(0, TOP - STEP * 7 - 0.1, FRONT), 0.64, 0.13, { Rate = 3 }))
table.insert(rain, spot("Body", bowl, SPLASH, { Rate = 7, Size = seq(0.07, 0.1, 0.05), Speed = NumberRange.new(1.5, 2.6) }))
table.insert(rain, spot("Body", bowl, RIPPLE, { Rate = 1.6, Size = seq(0.15, 0.9) }))

return {
	deco_birdbath = bath,
	deco_hand_pump = pump,
	deco_wishing_well = well,
	deco_rain_chain = rain,
} :: { [string]: { Fx } }
