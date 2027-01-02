--!strict
-- Lights and particles of the Path Crate (see init.luau).
local rgb = Color3.fromRGB

local EMBERS = {
	Texture = "rbxasset://textures/particles/sparkles_main.dds",
	Color = ColorSequence.new(rgb(255, 165, 60), rgb(255, 84, 14)),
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
	-- on while the scales are up (client/DecorClips.luau)
	{ name = "Lit", on = "Ember", at = Vector3.new(0, 1.8, 0), PointLight = { Color = rgb(255, 110, 20), Range = 16, Brightness = 5, Enabled = false } },
}
for _, x in { -2.2, 0, 2.2 } do
	-- the wave of the surprise, from the back to the front
	for i, z in { 3, 0, -3 } do
		table.insert(dragon, { name = "Wave" .. i, on = "Ember", at = Vector3.new(x, 0.2, z), ParticleEmitter = embers({ EmitCount = 7, Speed = NumberRange.new(4, 8) }) } :: any)
	end
end

return {
	path_dragon = dragon,
}
