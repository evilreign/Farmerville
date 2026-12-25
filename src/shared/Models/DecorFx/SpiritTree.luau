--!strict
-- Lights and particles of the spirit tree (see init.luau). Its spirits, petals and the light in
-- its cracks are parts of the model that its clip brings up.
local rgb = Color3.fromRGB

local GOLD = ColorSequence.new(rgb(255, 236, 176), rgb(255, 190, 92))
local PINK = ColorSequence.new(rgb(255, 226, 234), rgb(255, 150, 188))

local function motes(extra: { [string]: any }): { [string]: any }
	local out: { [string]: any } = {
		Texture = "rbxasset://textures/particles/sparkles_main.dds",
		Color = GOLD,
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, 0.3), NumberSequenceKeypoint.new(1, 0) }),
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
	-- a glimmer while it sleeps
	{ name = "Asleep", on = "Body", at = Vector3.new(0, 4, -4.5), PointLight = { Color = rgb(255, 196, 110), Range = 10, Brightness = 0.35 } },
	-- these come up with the parts they are named after
	{ name = "GlowRoots", on = "Body", at = Vector3.new(0, 1.2, -5), PointLight = { Color = rgb(255, 196, 100), Range = 14, Brightness = 1.1 } },
	{ name = "SpiritPupils", on = "Body", at = Vector3.new(0, 5.6, -4), PointLight = { Color = rgb(255, 224, 160), Range = 9, Brightness = 0.8 } },
	{ name = "GlowBoughs", on = "Body", at = Vector3.new(0, 10.6, 0), PointLight = { Color = rgb(255, 190, 150), Range = 26, Brightness = 1.4 } },
}
for i = 0, 3 do
	local a = i / 4 * math.pi * 2 + 0.4
	local at = Vector3.new(math.cos(a) * 4.6, 10.5, math.sin(a) * 4.6)
	-- pollen, always
	table.insert(spirit, { name = "Pollen", on = "Body", at = at, ParticleEmitter = motes({ Rate = 1.2, Color = PINK, Acceleration = Vector3.new(0, -0.5, 0) }) } :: any)
	table.insert(spirit, { name = "SpiritWake", on = "Body", at = at, ParticleEmitter = motes({ EmitCount = 12, Color = PINK, Speed = NumberRange.new(2, 5), Acceleration = Vector3.new(0, -1.2, 0) }) } :: any)
	-- sparks out of the ground where the light starts
	table.insert(spirit, { name = "SpiritRoots", on = "Body", at = Vector3.new(at.X * 1.1, 0.5, at.Z * 1.1), ParticleEmitter = motes({ EmitCount = 9, Speed = NumberRange.new(1, 3), Acceleration = Vector3.new(0, 1.8, 0) }) } :: any)
end

return {
	deco_spirit_tree = spirit,
}
