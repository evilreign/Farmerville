--!strict
-- The lights and particles of the imported decorations (DecorRig). What moves by itself is a clip;
-- this is only fire, spray and glow.
--   DecorFx.apply(id, parts)   parts = the model's parts by name, standing at the origin

local DecorFx = {}

export type Fx = { [string]: any }

-- { on = part name, at = Vector3 from the middle of the item on the ground, ... }
DecorFx.LIST = {} :: { [string]: { Fx } }

function DecorFx.apply(id: string, parts: { [string]: BasePart })
	for _, fx in DecorFx.LIST[id] or {} do
		local part = parts[fx.on]
		if not part then
			continue
		end
		local spot = Instance.new("Attachment")
		spot.Name = fx.name or "Fx"
		spot.CFrame = part.CFrame:ToObjectSpace(CFrame.new(fx.at))
		for class, props in fx do
			if class == "PointLight" or class == "ParticleEmitter" then
				local inst = Instance.new(class :: any)
				for k, v in props do
					(inst :: any)[k] = v
				end
				inst.Parent = spot
			end
		end
		spot.Parent = part
	end
end

return DecorFx
