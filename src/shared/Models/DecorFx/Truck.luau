--!strict
-- Smoke and dust of Hank's delivery truck (see init.luau). Off until client/OrderTruck.luau drives it.
local rgb = Color3.fromRGB

local function puff(color: Color3, size: number, rate: number, more: { [string]: any }): { [string]: any }
	local out: { [string]: any } = {
		Enabled = false,
		Texture = "rbxasset://textures/particles/smoke_main.dds",
		Color = ColorSequence.new(color),
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, size * 0.35), NumberSequenceKeypoint.new(1, size) }),
		Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.55), NumberSequenceKeypoint.new(1, 1) }),
		Lifetime = NumberRange.new(0.6, 1.1),
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-40, 40),
		SpreadAngle = Vector2.new(18, 18),
		Rate = rate,
		LightInfluence = 1,
	}
	for k, v in more do
		out[k] = v
	end
	return out
end

local DUST = { Speed = NumberRange.new(1, 2.5), Acceleration = Vector3.new(0, 1, 0) }

return {
	order_truck = {
		-- `turn` makes the attachment's up, where the smoke goes, point backwards
		{ name = "Smoke", on = "TruckBody", at = Vector3.new(-1.55, 1.18, 7.2), turn = CFrame.Angles(math.rad(80), 0, 0), ParticleEmitter = puff(rgb(214, 210, 214), 1.3, 9, { Speed = NumberRange.new(2, 4) }) },
		{ name = "Dust", on = "TruckBody", at = Vector3.new(-2.4, 0.3, 4.8), turn = CFrame.Angles(math.rad(60), 0, 0), ParticleEmitter = puff(rgb(208, 196, 160), 2.4, 10, DUST) },
		{ name = "Dust", on = "TruckBody", at = Vector3.new(2.4, 0.3, 4.8), turn = CFrame.Angles(math.rad(60), 0, 0), ParticleEmitter = puff(rgb(208, 196, 160), 2.4, 10, DUST) },
	},
}
