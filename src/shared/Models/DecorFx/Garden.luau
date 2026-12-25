--!strict
-- Lights and particles of the Garden Crate (see init.luau).
local rgb = Color3.fromRGB

local function motes(extra: { [string]: any }): { [string]: any }
	local out: { [string]: any } = {
		Texture = "rbxasset://textures/particles/sparkles_main.dds",
		Color = ColorSequence.new(rgb(214, 255, 244), rgb(96, 236, 214)),
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, 0.32), NumberSequenceKeypoint.new(1, 0) }),
		Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(0.7, 0.4), NumberSequenceKeypoint.new(1, 1) }),
		Lifetime = NumberRange.new(2.5, 4.5),
		Speed = NumberRange.new(0.3, 1),
		SpreadAngle = Vector2.new(180, 180),
		Drag = 0.4,
		LightEmission = 1,
	}
	for k, v in extra do
		out[k] = v
	end
	return out
end

local spirit: { { [string]: any } } = {
	{ name = "Crown", on = "Body", at = Vector3.new(0, 10, 0), PointLight = { Color = rgb(120, 240, 220), Range = 24, Brightness = 0.9 } },
	{ name = "Face", on = "Body", at = Vector3.new(0, 5.4, -5), PointLight = { Color = rgb(170, 255, 236), Range = 9, Brightness = 0.7 } },
}
for i = 0, 4 do
	local a = i / 5 * math.pi * 2 + 0.4
	local at = Vector3.new(math.cos(a) * 5, 9.5, math.sin(a) * 5)
	table.insert(spirit, { name = "Dust", on = "Body", at = at, ParticleEmitter = motes({ Rate = 1.6, Acceleration = Vector3.new(0, -0.6, 0) }) } :: any)
	table.insert(spirit, { name = "SpiritWake", on = "Body", at = at, ParticleEmitter = motes({ EmitCount = 14, Speed = NumberRange.new(2, 5), Acceleration = Vector3.new(0, -1.2, 0) }) } :: any)
	-- a ring of light out of the roots
	table.insert(spirit, { name = "SpiritDance", on = "Body", at = Vector3.new(at.X, 0.6, at.Z), ParticleEmitter = motes({ EmitCount = 9, Speed = NumberRange.new(1, 3), Acceleration = Vector3.new(0, 1.8, 0) }) } :: any)
end

return {
	deco_spirit_tree = spirit,
}
