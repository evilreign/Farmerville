--!strict
-- Lights and particles of the storm cage, the crystal lamp and the aurora beacon (see init.luau).
local rgb = Color3.fromRGB
local V3 = Vector3.new
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local WARM = rgb(255, 196, 128)

local function seq(...: { number }): NumberSequence
	local out = {}
	for _, p in { ... } do
		table.insert(out, NumberSequenceKeypoint.new(p[1], p[2]))
	end
	return NumberSequence.new(out)
end

local function range(a: number, b: number): NumberRange
	return NumberRange.new(a, b)
end

-- Sparks that shrink and fade as they fly.
local function sparks(extra: { [string]: any }): { [string]: any }
	local out: { [string]: any } = {
		Texture = SPARKLE,
		Size = seq({ 0, 0.3 }, { 1, 0 }),
		Transparency = seq({ 0, 0.1 }, { 0.7, 0.3 }, { 1, 1 }),
		Lifetime = range(0.6, 1.4),
		SpreadAngle = Vector2.new(180, 180),
		LightEmission = 1,
	}
	for k, v in extra do
		out[k] = v
	end
	return out
end

local storm: { { [string]: any } } = {
	{ on = "Body", at = V3(0, 7, 0), PointLight = { Color = rgb(150, 160, 255), Range = 12, Brightness = 0.5 } },
	{ on = "Farm", at = V3(0, 4, -1.4), PointLight = { Color = WARM, Range = 6, Brightness = 0.8 } },
	-- the lights that swell and fade with the bolts
	{ name = "StormBolt1", on = "Body", at = V3(1.7, 5.4, -1.2), PointLight = { Color = rgb(190, 214, 255), Range = 12, Brightness = 1.4 } },
	{ name = "StormBolt2", on = "Body", at = V3(-2.4, 6.6, -0.7), PointLight = { Color = rgb(190, 214, 255), Range = 12, Brightness = 1.4 } },
	{ name = "StormBolt3", on = "Body", at = V3(-1, 5.4, 1.3), PointLight = { Color = rgb(190, 214, 255), Range = 12, Brightness = 1.4 } },
	{ name = "StormVeins", on = "Body", at = V3(0, 8.7, 0), PointLight = { Color = rgb(186, 176, 255), Range = 14, Brightness = 1.2 } },
	{ name = "StormOrbs", on = "Body", at = V3(0, 3.2, 0), PointLight = { Color = rgb(170, 206, 255), Range = 14, Brightness = 1.2 } },
	{ name = "StormBig", on = "Body", at = V3(0, 6.4, 0), PointLight = { Color = rgb(214, 224, 255), Range = 26, Brightness = 2.6 } },
	-- where the big bolt lands
	{
		name = "Strike",
		on = "Body",
		at = V3(-0.1, 5.05, 0.25),
		ParticleEmitter = sparks({ EmitCount = 26, Color = ColorSequence.new(rgb(236, 242, 255), rgb(255, 206, 120)), Speed = range(2, 5), Acceleration = V3(0, -9, 0), Lifetime = range(0.4, 0.9) }),
	},
}
-- the rainbow's glitter
for i = 0, 4 do
	local a = math.pi * (i + 0.5) / 5
	table.insert(storm, {
		name = "Rainbow",
		on = "Body",
		at = V3(2 * math.cos(a), 2.75 + 2 * math.sin(a), 1.05),
		ParticleEmitter = sparks({ EmitCount = 5, Color = ColorSequence.new(rgb(255, 250, 220)), Speed = range(0.3, 1), Size = seq({ 0, 0 }, { 0.3, 0.26 }, { 1, 0 }) }),
	})
end
-- rain, falling as far as the little farm
for i = 0, 6 do
	local a = i / 6 * 2 * math.pi
	local r = if i == 6 then 0 else 1.35
	table.insert(storm, {
		on = "Body",
		at = V3(r * math.cos(a), 7.3, r * math.sin(a)),
		ParticleEmitter = {
			Texture = SPARKLE,
			Color = ColorSequence.new(rgb(176, 206, 240)),
			Size = NumberSequence.new(0.14),
			Squash = NumberSequence.new(2),
			Transparency = seq({ 0, 1 }, { 0.15, 0.35 }, { 0.9, 0.45 }, { 1, 1 }),
			Orientation = Enum.ParticleOrientation.VelocityParallel,
			EmissionDirection = Enum.NormalId.Bottom,
			SpreadAngle = Vector2.new(12, 12),
			Speed = range(7, 8.5),
			Lifetime = range(0.48, 0.52),
			Rate = 9,
			LightEmission = 0.4,
		},
	})
end

local AURORA = ColorSequence.new({
	ColorSequenceKeypoint.new(0, rgb(110, 255, 180)),
	ColorSequenceKeypoint.new(0.5, rgb(110, 230, 255)),
	ColorSequenceKeypoint.new(1, rgb(190, 130, 255)),
})

return {
	deco_storm_cage = storm,
	deco_crystal_lamp = {
		{ on = "Body", at = V3(0, 9.4, 0), PointLight = { Color = WARM, Range = 18, Brightness = 2 } },
		{
			on = "Body",
			at = V3(0, 9.4, 0),
			ParticleEmitter = sparks({ Rate = 5, Color = ColorSequence.new(rgb(255, 226, 160)), Speed = range(0.3, 0.9), Lifetime = range(2, 3.5), Size = seq({ 0, 0 }, { 0.2, 0.22 }, { 1, 0 }) }),
		},
		{ name = "Shine", on = "Body", at = V3(0, 9.4, 0), ParticleEmitter = sparks({ EmitCount = 30, Color = ColorSequence.new(rgb(255, 240, 190), rgb(255, 180, 80)), Speed = range(2, 4.5), Drag = 2 }) },
	},
	deco_aurora_beacon = {
		{ on = "Body", at = V3(0, 17.3, 0), PointLight = { Color = rgb(200, 170, 255), Range = 20, Brightness = 2 } },
		{ on = "Body", at = V3(0, 3, -3), PointLight = { Color = rgb(110, 240, 210), Range = 14, Brightness = 1.2 } },
		-- the light it sends into the sky
		{
			on = "Body",
			at = V3(0, 18.6, 0),
			to = V3(0, 78, 0),
			Beam = { Color = AURORA, Transparency = seq({ 0, 0.35 }, { 0.6, 0.8 }, { 1, 1 }), LightEmission = 1, LightInfluence = 0, Width0 = 1.2, Width1 = 4, FaceCamera = true, Segments = 1 },
		},
		{ on = "Body", at = V3(0, 17.3, 0), ParticleEmitter = sparks({ Rate = 8, Color = AURORA, Speed = range(0.6, 1.4), Lifetime = range(2, 3) }) },
		{ on = "Body", at = V3(0, 1.4, 0), ParticleEmitter = sparks({ Rate = 8, Color = AURORA, Speed = range(1, 2), Lifetime = range(3, 5), SpreadAngle = Vector2.new(50, 50), Size = seq({ 0, 0.2 }, { 1, 0 }) }) },
		{ name = "Flare", on = "Body", at = V3(0, 17.3, 0), ParticleEmitter = sparks({ EmitCount = 45, Color = AURORA, Speed = range(4, 8), Drag = 1.5, Acceleration = V3(0, -2, 0), Lifetime = range(1.4, 2.6), Size = seq({ 0, 0.5 }, { 1, 0 }) }) },
	},
}
