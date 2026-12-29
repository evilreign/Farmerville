--!strict
-- Light of the Garden Crate's decorations (see init.luau).
local rgb = Color3.fromRGB

-- The golden maple glows a little. It is always afternoon on the farms, where a lamp alone hardly shows: so there is also a
-- faint golden haze behind the crown, which shows round its edge from every side and leaves the leaves clear.
local CROWN = Vector3.new(0, 17.6, 0) -- its middle; it reaches 10 studs to the sides and 8 up
local HAZE = {
	Texture = "rbxasset://textures/particles/smoke_main.dds", -- soft and round
	Color = ColorSequence.new(rgb(255, 206, 84)),
	Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 8), NumberSequenceKeypoint.new(1, 10) }),
	-- Two or so at each spot take turns, so nothing blinks.
	Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.82), NumberSequenceKeypoint.new(1, 1) }),
	Rate = 0.35,
	Lifetime = NumberRange.new(6),
	Speed = NumberRange.new(0),
	Rotation = NumberRange.new(0, 360),
	RotSpeed = NumberRange.new(-6, 6),
	ZOffset = -11, -- behind the leaves, wherever one looks from
	LightEmission = 0.6,
	LightInfluence = 0,
	LockedToPart = true,
}

-- A little denser at the top, where fewer of them lie over each other.
local TOP_HAZE = table.clone(HAZE)
TOP_HAZE.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.76), NumberSequenceKeypoint.new(1, 1) })

local maple: { { [string]: any } } = {
	-- One lamp over the crown for the leaves, one under it for the boughs, the swing and the ground. No shadows.
	{ name = "GoldAbove", on = "Body", at = CROWN + Vector3.new(0, 12, 0), PointLight = { Color = rgb(255, 204, 96), Range = 22, Brightness = 1.4, NightBrightness = 0.6 } },
	{ name = "GoldBelow", on = "Body", at = CROWN - Vector3.new(0, 7, 0), PointLight = { Color = rgb(255, 196, 92), Range = 17, Brightness = 0.9, NightBrightness = 0.45 } },
	{ name = "GoldHaze", on = "Body", at = CROWN + Vector3.new(0, 9, 0), ParticleEmitter = TOP_HAZE },
}
for i = 0, 4 do -- round the top, up where the crown narrows
	local a = (i + 0.5) / 5 * math.pi * 2
	table.insert(maple, { name = "GoldHaze", on = "Body", at = CROWN + Vector3.new(math.cos(a) * 6, 6.5, math.sin(a) * 6), ParticleEmitter = TOP_HAZE } :: any)
end
for i = 0, 5 do -- and round its widest part, just inside the edge
	local a = i / 6 * math.pi * 2
	table.insert(maple, { name = "GoldHaze", on = "Body", at = CROWN + Vector3.new(math.cos(a) * 8, 0, math.sin(a) * 8), ParticleEmitter = HAZE } :: any)
end

return {
	deco_golden_maple = maple,
}
