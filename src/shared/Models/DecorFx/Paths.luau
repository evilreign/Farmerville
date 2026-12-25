--!strict
-- Lights and particles of the Path Crate (see init.luau).
local rgb = Color3.fromRGB

local EMBERS = {
	Texture = "rbxasset://textures/particles/sparkles_main.dds",
	Color = ColorSequence.new(rgb(255, 214, 120), rgb(255, 92, 24)),
	Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.12), NumberSequenceKeypoint.new(0.3, 0.3), NumberSequenceKeypoint.new(1, 0) }),
	Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 1) }),
	Lifetime = NumberRange.new(0.8, 1.8),
	Speed = NumberRange.new(1.5, 4),
	Acceleration = Vector3.new(0, 2, 0),
	SpreadAngle = Vector2.new(35, 35),
	LightEmission = 1,
}

local function embers(extra: { [string]: any }): { [string]: any }
	local out = table.clone(EMBERS) :: { [string]: any }
	for k, v in extra do
		out[k] = v
	end
	return out
end

local dragon = {
	{ name = "Awake", on = "Ember", at = Vector3.new(0, 1, 0), PointLight = { Color = rgb(255, 120, 40), Range = 14, Brightness = 1.6 } },
}
for _, x in { -2.2, 0, 2.2 } do
	table.insert(dragon, { name = "Awake", on = "Ember", at = Vector3.new(x, 0.2, x * 0.6), ParticleEmitter = embers({ Rate = 7 }) } :: any)
	-- the wave of the surprise, from the back to the front
	for i, z in { 3, 0, -3 } do
		table.insert(dragon, { name = "Wave" .. i, on = "Ember", at = Vector3.new(x, 0.2, z), ParticleEmitter = embers({ EmitCount = 7, Speed = NumberRange.new(4, 8) }) } :: any)
	end
end

return {
	path_dragon = dragon,
}
