--!strict
-- Lights and particles of the Water Crate's ponds (see init.luau; models: assets/blender/water_ponds.py,
-- places and the moments of the bursts: assets/animation/decor_water.py).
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
-- Rainbow koi pond: each koi flashes as it hops, and all seven leap over a rainbow
---------------------------------------------------------------------------
local HUES = {
	rgb(255, 72, 84),
	rgb(255, 146, 44),
	rgb(255, 212, 52),
	rgb(74, 208, 104),
	rgb(56, 176, 250),
	rgb(112, 108, 250),
	rgb(208, 96, 246),
}
local ANGLES = { 0.4, 1.5, 2.7, 3.9, 5, 0.9, 3.3 } -- where each swims at the start
local ALL = ColorSequence.new({ -- a sparkle goes once through the rainbow
	ColorSequenceKeypoint.new(0, HUES[1]),
	ColorSequenceKeypoint.new(0.2, HUES[3]),
	ColorSequenceKeypoint.new(0.4, HUES[4]),
	ColorSequenceKeypoint.new(0.6, HUES[5]),
	ColorSequenceKeypoint.new(0.8, HUES[6]),
	ColorSequenceKeypoint.new(1, HUES[7]),
})
local SURFACE = 1

local rainbow: { Fx } = {
	{ on = "RainPearl", at = V3(0, 2.8, 5), PointLight = { Color = rgb(255, 232, 246), Range = 9, Brightness = 0.6 } },
	spot("Body", V3(0, 1.4, 0), TWINKLE, { -- drifts up from the water now and then
		Rate = 1.4,
		Color = ALL,
		Size = seq(0, 0.32, 0.24, 0),
		Lifetime = NumberRange.new(2.5, 4),
		Speed = NumberRange.new(0.8, 1.8),
		SpreadAngle = Vector2.new(75, 75),
		Acceleration = V3(0, 0.2, 0),
	}),
	spot("RainPearl", V3(0, 2.2, 5.5), TWINKLE, { Rate = 0.6, Color = ALL, Speed = NumberRange.new(0.6, 1.2), SpreadAngle = Vector2.new(60, 60) }),
}
for i, letter in { "A", "B", "C", "D", "E", "F", "G" } do
	local radius = 4.68 - 0.47 * (i - 1)
	local fish = "RainKoi" .. letter
	local at = V3(-radius * math.cos(ANGLES[i]), 0.84, radius * math.sin(ANGLES[i]))
	local own = ColorSequence.new(HUES[i], HUES[i % 7 + 1])
	local splash: Fx = { EmitCount = 14, Speed = NumberRange.new(3.5, 6), Size = seq(0.14, 0.26, 0.1), SpreadAngle = Vector2.new(60, 60) }
	local trail: Fx = {
		EmitCount = 9,
		Color = own,
		Size = seq(0, 0.42, 0.3, 0),
		Lifetime = NumberRange.new(0.8, 1.5),
		Speed = NumberRange.new(1, 3),
		SpreadAngle = Vector2.new(70, 70),
		Acceleration = V3(0, -1.5, 0),
	}
	table.insert(rainbow, spot(fish, at, SPLASH, splash, "RainOut" .. letter))
	table.insert(rainbow, spot(fish, at, TWINKLE, trail, "RainOut" .. letter))
	table.insert(rainbow, spot(fish, at, SPLASH, splash, "RainIn" .. letter))
	table.insert(rainbow, {
		name = "RainGlow" .. letter,
		on = fish,
		at = at + V3(0, 0.4, 0),
		PointLight = { Color = HUES[i], Range = 9, Brightness = 1.4 },
	})
	if i % 3 == 1 then -- three lights are enough for the rainbow
		table.insert(rainbow, {
			name = "RainBow" .. letter,
			on = "Body",
			at = V3(4 - 4 * (i - 1) / 3, 3.6, -0.8),
			PointLight = { Color = HUES[i], Range = 14, Brightness = 1 },
		})
	end
end
for i = 0, 3 do -- stars along the rainbow, behind the leaping fish
	local turn = math.pi * (1 - (0.75 + 0.25 * i) / 1.9)
	table.insert(rainbow, spot("Body", V3(-4.2 * math.cos(turn), 0.84 + 4.2 * math.sin(turn), 0), TWINKLE, {
		EmitCount = 16,
		Color = ALL,
		Size = seq(0, 0.5, 0.36, 0),
		Lifetime = NumberRange.new(1.4, 2.6),
		Speed = NumberRange.new(1, 3.4),
		SpreadAngle = Vector2.new(180, 180),
		Acceleration = V3(0, -0.8, 0),
	}, "RainStars" .. i))
end
for _, at in { V3(-3.79, SURFACE, 2.97), V3(3.79, SURFACE, 2.97), V3(0, SURFACE, 3.78), V3(-0.91, SURFACE, 4), V3(0.91, SURFACE, 4) } do
	table.insert(rainbow, spot("Body", at, SPLASH, { Rate = 9, Size = seq(0.08, 0.14, 0.06), Speed = NumberRange.new(1.4, 2.6) }))
	table.insert(rainbow, spot("Body", at, RIPPLE, { Rate = 1.4, Size = seq(0.2, 1.2) }))
end

---------------------------------------------------------------------------
-- Koi pond: the bamboo fills, tips and pours
---------------------------------------------------------------------------
local pour = V3(2.63, 0.8, -1.55)
local koi: { Fx } = {
	falling("Body", V3(2.8, 1.84, -1.45), 0.2, 0.09, { Rate = 9 }),
	falling("KoiSpout", V3(2.46, 1.56, -1.55), 0.85, 0.24, { EmitCount = 12, SpreadAngle = Vector2.new(12, 12) }, "KoiPour"),
	spot("Body", pour, SPLASH, { EmitCount = 9, SpreadAngle = Vector2.new(45, 45) }, "KoiPour"),
	spot("Body", pour, RIPPLE, { EmitCount = 1, Size = seq(0.3, 1.8) }, "KoiPour"),
	{ on = "Body", at = V3(5.15, 1.26, 1.7), PointLight = { Color = rgb(255, 206, 120), Range = 9, Brightness = 0.8 } },
}
for _, at in { V3(-3.2, 0.74, 1.4), V3(0.4, 0.74, -1.6), V3(-1.8, 0.74, -2.2) } do -- a koi comes up for a look
	table.insert(koi, spot("Body", at, RIPPLE, { Rate = 0.22, Size = seq(0.15, 1.2), Lifetime = NumberRange.new(1.4, 1.8) }))
end

---------------------------------------------------------------------------
-- Frog pond: landings, dives, and the king's croak
---------------------------------------------------------------------------
local POND = 0.57
local frogs: { Fx } = {
	spot("FrogKing", V3(2.75, 2.75, 2.5), TWINKLE, { EmitCount = 2, Size = seq(0, 0.2, 0.15, 0), Lifetime = NumberRange.new(0.8, 1.3) }, "FrogCroak"),
	spot("Body", V3(0, 1, 0), TWINKLE, { -- fireflies
		Rate = 0.7,
		Texture = DOT,
		Color = ColorSequence.new(rgb(236, 255, 150)),
		Size = seq(0.1, 0.13, 0.1),
		Transparency = seq(1, 0.1, 0.7, 0.1, 0.7, 1),
		Lifetime = NumberRange.new(4, 6),
		Speed = NumberRange.new(0.5, 1),
		SpreadAngle = Vector2.new(80, 80),
		Acceleration = V3(0, -0.05, 0),
	}),
}
for name, at in { FrogDiveB = V3(-0.75, POND, 1.9), FrogDiveC = V3(-2.9, POND, -1.35), FrogOutB = V3(3.3, POND, -1.2), FrogOutC = V3(-3.6, POND, 0.55) } do
	local dive = string.find(name, "Dive") ~= nil
	table.insert(frogs, spot("Body", at, SPLASH, {
		EmitCount = if dive then 22 else 12,
		Speed = if dive then NumberRange.new(3.5, 6.5) else NumberRange.new(2.5, 4.5),
		Size = seq(0.13, 0.24, 0.1),
	}, name))
	table.insert(frogs, spot("Body", at, RIPPLE, { EmitCount = 2, Size = seq(0.3, if dive then 2.6 else 1.6) }, name))
end
local WIDE = { FrogPadA = 1.05, FrogPadB = 0.9, FrogPadC = 0.82, FrogPadD = 0.74 }
for name, at in { FrogPadA = V3(1.9, POND, -1.75), FrogPadB = V3(-1.15, POND, -2.3), FrogPadC = V3(-2.7, POND, 0.35), FrogPadD = V3(0.2, POND, 0.75) } do -- the pad rocks and sends out a ring
	table.insert(frogs, spot("Body", at, RIPPLE, { EmitCount = 1, Size = seq(WIDE[name] * 2, WIDE[name] * 3.6) }, name))
end

---------------------------------------------------------------------------
-- Small pond: rings behind the duck, and a splash when she dips
---------------------------------------------------------------------------
local ducks: { Fx } = {
	spot("DuckMum", V3(1.82, 0.44, -2.31), RIPPLE, { Rate = 1.6, Size = seq(0.5, 1.7), Transparency = seq(0.75, 1) }),
	spot("DuckMum", V3(0.57, 0.44, -2.31), SPLASH, { EmitCount = 9, Size = seq(0.08, 0.13, 0.06), Speed = NumberRange.new(1.8, 3.2) }, "DuckDip"),
	spot("DuckMum", V3(0.57, 0.44, -2.31), RIPPLE, { EmitCount = 1, Size = seq(0.2, 1.3) }, "DuckDip"),
}

return {
	deco_rainbow_koi = rainbow,
	deco_koi_pond = koi,
	deco_frog_pond = frogs,
	land_pond = ducks,
} :: { [string]: { Fx } }
