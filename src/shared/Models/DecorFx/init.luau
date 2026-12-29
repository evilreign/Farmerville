--!strict
-- The lights and particles of the imported decorations (DecorRig). What moves by itself is a clip;
-- this is only fire, spray, sparkle and glow. One module here per crate:
--
--   return {
--       deco_torch = {
--           { name = "Flame", on = "Body", at = Vector3.new(0, 4.6, 0), PointLight = {...}, ParticleEmitter = {...} },
--       },
--   }
--
-- `on` is a part of the model, `at` a place from the middle of the item on the ground (front at -Z).
-- PointLight, SpotLight and ParticleEmitter take their properties by name.
-- A Beam runs from `at` to `to`, a second place like it.
-- An emitter with EmitCount = n only gives a burst of n when its clip has the marker "Burst <name>".
-- A light in a spot called like a part that glows ("Glow <part>") comes and goes with it.
-- `night` is the Brightness of its light at night (client DayNight.luau).
-- Anything in a spot called "Awake" is on only while somebody stands on the item.
--
--   DecorFx.apply(id, parts)   parts = the model's parts by name, standing at the origin

local DecorFx = {}

export type Fx = { [string]: any }

DecorFx.LIST = {} :: { [string]: { Fx } }
for _, module in script:GetChildren() do
	if module:IsA("ModuleScript") then
		for id, list in (require :: any)(module) do
			DecorFx.LIST[id] = list
		end
	end
end

local CLASSES = { "PointLight", "SpotLight", "ParticleEmitter", "Beam" }

function DecorFx.apply(id: string, parts: { [string]: BasePart })
	for _, fx in DecorFx.LIST[id] or {} do
		local part = parts[fx.on]
		if not part then
			continue
		end
		local spot = Instance.new("Attachment")
		spot.Name = fx.name or "Fx"
		spot.CFrame = part.CFrame:ToObjectSpace(CFrame.new(fx.at) * (fx.turn or CFrame.identity))
		for _, class in CLASSES do
			local props = fx[class]
			if props then
				local inst: any = Instance.new(class :: any)
				for k, v in props do
					if k == "EmitCount" then
						inst:SetAttribute("EmitCount", v)
						inst.Enabled = false
					else
						inst[k] = v
					end
				end
				if spot.Name == "Awake" then
					inst.Enabled = false
				end
				if class == "Beam" then
					local far = Instance.new("Attachment")
					far.Name = spot.Name .. "End"
					far.CFrame = part.CFrame:ToObjectSpace(CFrame.new(fx.to))
					far.Parent = part
					inst.Attachment0, inst.Attachment1 = spot, far
				end
				if inst:IsA("Light") then
					inst.Shadows = false
					if fx.night then
						inst:SetAttribute("NightBrightness", fx.night)
						inst:AddTag("NightLight")
					end
				end
				inst.Parent = spot
			end
		end
		spot.Parent = part
	end
end

return DecorFx
