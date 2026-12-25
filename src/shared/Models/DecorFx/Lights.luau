--!strict
-- Lights and particles of the lanterns, lamps and fires of the Lights Crate (see init.luau).
local rgb = Color3.fromRGB

local LAMP = rgb(255, 196, 128)
local FIRE = rgb(255, 160, 84)

local function seq(...: { number }): NumberSequence
	local points = {}
	for _, p in { ... } do
		table.insert(points, NumberSequenceKeypoint.new(p[1], p[2]))
	end
	return NumberSequence.new(points)
end

local function light(range: number, brightness: number, color: Color3?): { [string]: any }
	return { Color = color or LAMP, Range = range, Brightness = brightness }
end

-- Sparks on their way up from a fire.
local function sparks(extra: { [string]: any }): { [string]: any }
	local out: { [string]: any } = {
		Texture = "rbxasset://textures/particles/sparkles_main.dds",
		Color = ColorSequence.new(rgb(255, 222, 130), rgb(255, 98, 28)),
		Size = seq({ 0, 0.1 }, { 0.25, 0.2 }, { 1, 0 }),
		Transparency = seq({ 0, 0.1 }, { 0.7, 0.4 }, { 1, 1 }),
		Lifetime = NumberRange.new(0.9, 1.8),
		Speed = NumberRange.new(1.5, 3),
		Acceleration = Vector3.new(0, 1.5, 0),
		SpreadAngle = Vector2.new(20, 20),
		LightEmission = 1,
	}
	for k, v in extra do
		out[k] = v
	end
	return out
end

local STEAM = {
	Texture = "rbxasset://textures/particles/smoke_main.dds",
	Color = ColorSequence.new(rgb(255, 255, 255)),
	Size = seq({ 0, 0.1 }, { 1, 0.7 }),
	Transparency = seq({ 0, 1 }, { 0.2, 0.75 }, { 1, 1 }),
	Rate = 3,
	Lifetime = NumberRange.new(1, 1.6),
	Speed = NumberRange.new(0.5, 0.9),
	Acceleration = Vector3.new(0, 0.6, 0),
	SpreadAngle = Vector2.new(12, 12),
	RotSpeed = NumberRange.new(-30, 30),
	Rotation = NumberRange.new(0, 360),
	LightEmission = 0.3,
}

return {
	deco_lantern_post = {
		{ on = "GlowPost", at = Vector3.new(0, 5.1, -0.83), PointLight = light(12, 1.5) },
	},
	deco_torch = {
		{ on = "FlameTorchA", at = Vector3.new(0, 4.6, 0), PointLight = light(10, 1.3, FIRE), ParticleEmitter = sparks({ Rate = 5 }) },
	},
	deco_string_lights = {
		{ on = "GlowBulbs", at = Vector3.new(-3.7, 7.2, 0), PointLight = light(12, 1) },
		{ on = "GlowBulbs", at = Vector3.new(3.7, 7.2, 0), PointLight = light(12, 1) },
	},
	deco_lamp_post = {
		{ on = "GlowLamp", at = Vector3.new(0, 10.7, 0), PointLight = light(18, 1.8) },
	},
	deco_fire_pit = {
		{ on = "Body", at = Vector3.new(0, 1.3, 0), PointLight = light(16, 2, FIRE), ParticleEmitter = sparks({ Rate = 8, Speed = NumberRange.new(2, 4) }) },
		-- a log pops
		{ name = "Pop", on = "Body", at = Vector3.new(0, 0.8, 0), ParticleEmitter = sparks({ EmitCount = 16, Speed = NumberRange.new(4, 7), SpreadAngle = Vector2.new(35, 35) }) },
		{ on = "FireKettle", at = Vector3.new(-0.54, 2.15, 0), ParticleEmitter = STEAM },
	},
	deco_lantern_arch = {
		{ on = "GlowPaperC", at = Vector3.new(-2.3, 6.9, 0), PointLight = light(14, 1.2) },
		{ on = "GlowPaperC", at = Vector3.new(2.3, 6.9, 0), PointLight = light(14, 1.2) },
	},
}
