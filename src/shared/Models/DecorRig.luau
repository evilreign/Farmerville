--!strict
-- Puts an imported decoration or crate together: assets/Decor/FarmPack_*.glb, models called
-- Item_<catalog id>, with Config/DecorRigs.luau saying how the moving ones are joined (docs/CRATES.md).
--
--   DecorRig.build(model, template, id)   fills `model`, base at Y = 0, front at -Z
--
-- What moves hangs on Motor6Ds under an anchored HumanoidRootPart, beside an AnimationController,
-- so its clip is an ordinary one: client/DecorClips.luau plays it in the world and UI/Viewport in
-- the shop. The tag FV_Clips marks a model that has a clip.

local DecorRigs = require(script.Parent.Parent.Config.DecorRigs)
local DecorFx = require(script.Parent.DecorFx)

local DecorRig = {}

DecorRig.TAG = "FV_Clips"
DecorRig.SEAT_TAG = "FV_SwingSeat" -- server/Services/SwingService.luau
local TOP = "HumanoidRootPart"
local SEAT = Vector3.new(3, 0.2, 1.2) -- studs that somebody sits on; it isn't seen
local LOW = 1 -- items lower than this are ground: no shadow, and nothing on them to trip over

-- Parts without a texture get their material by name: the first of these their name begins with.
local PLAIN = {
	{ "WaterSkim", Enum.Material.Glass, 0.85 }, -- only a shine over painted water
	{ "Water", Enum.Material.Glass, 0.45 },
	{ "Glass", Enum.Material.Glass, 0.6 },
	{ "Gem", Enum.Material.Glass, 0.2 },
	{ "Veil", Enum.Material.Neon, 0.6 }, -- see-through curtains of light
	{ "", Enum.Material.Neon, 0 },
} :: { { any } }

local function dress(part: BasePart, color: Color3)
	for _, look in PLAIN do
		if string.sub(part.Name, 1, #look[1]) == look[1] then
			part.Material = look[2]
			part.Transparency = look[3]
			part.Color = color
			part.CastShadow = false
			-- Its colour is what the model was made with, so Util/Style leaves it alone.
			part:SetAttribute("FV_Styled", true)
			return
		end
	end
end

function DecorRig.has(id: string): boolean
	return DecorRigs[id] ~= nil
end

function DecorRig.idle(id: string): string?
	local rig = DecorRigs[id]
	return if rig then rig.idle else nil
end

function DecorRig.build(model: Model, template: Instance, id: string)
	local rig = DecorRigs[id]
	local copy = template:Clone()
	assert(copy:IsA("Model"), template.Name .. " is not a model")
	-- As big as it was made, whatever unit the file was imported in.
	local _, size = copy:GetBoundingBox()
	local scale = if rig and size.Y > 0 then rig.height / size.Y else 1
	if math.abs(scale - 1) > 0.02 then
		copy:ScaleTo(copy:GetScale() * scale)
	end
	-- Sorted assets have their front at +Z and their pivot on the ground (Assets.splitPacks).
	-- A path reaches a little into the ground.
	copy:PivotTo(CFrame.new(0, -(rig and rig.sink or 0), 0) * CFrame.Angles(0, math.pi, 0))

	local low = size.Y * scale <= LOW
	local parts: { [string]: BasePart } = {}
	for _, d in copy:GetDescendants() do
		if d:IsA("BasePart") then
			parts[d.Name] = d
			d.Anchored = true
			d.CanTouch = false
			d.CastShadow = not low
			local color = rig and rig.plain and rig.plain[d.Name]
			if color then
				dress(d, color)
				d.CanCollide = false
			elseif d.Name == "Canopy" or d.Name == "Leaves" then
				d.CanCollide = false -- leaves, high up or soft
			end
		end
	end
	for _, part in parts do
		part.Parent = model
	end
	copy:Destroy()

	if rig and rig.joints then
		local root = Instance.new("Part")
		root.Name = TOP
		root.Size = Vector3.one * 0.2
		root.CFrame = CFrame.new(0, 0.1, 0)
		root.Transparency = 1
		root.Anchored, root.CanCollide, root.CanQuery, root.CanTouch, root.CastShadow = true, false, false, false, false
		root.Parent = model
		parts[TOP] = root
		local function loosen(part: BasePart)
			part.Anchored, part.CanCollide, part.CanQuery, part.Massless = false, false, false, true
		end
		for _, joint in rig.joints do
			local part, up = parts[joint[1]], parts[joint[2]]
			if not (part and up) then
				warn("[Models] " .. id .. " was imported without " .. joint[1] .. "; import its pack again")
				continue
			end
			local at = CFrame.new(joint[3])
			local motor = Instance.new("Motor6D")
			motor.Name = joint[1]
			motor.Part0, motor.Part1 = up, part
			motor.C0 = up.CFrame:ToObjectSpace(at)
			motor.C1 = part.CFrame:ToObjectSpace(at)
			motor.Parent = part
			loosen(part)
		end
		for _, pair in rig.welds or {} do
			local part, up = parts[pair[1]], parts[pair[2]]
			if part and up then
				local weld = Instance.new("Weld")
				weld.Part0, weld.Part1 = up, part
				weld.C0 = up.CFrame:ToObjectSpace(part.CFrame)
				weld.Parent = part
				loosen(part)
			end
		end
		local swing = rig.seat and parts[rig.seat[1]]
		if rig.seat and swing then
			local joint = swing:FindFirstChildOfClass("Motor6D") :: Motor6D
			local seat = Instance.new("Seat")
			seat.Name = "SwingSeat"
			seat.Size = SEAT
			seat.Transparency = 1
			local at = CFrame.new(rig.seat[2] - Vector3.new(0, SEAT.Y / 2, 0))
			seat.CFrame = swing.CFrame * joint.C1 * at
			local weld = Instance.new("Weld")
			weld.Part0, weld.Part1 = swing, seat
			weld.C0 = joint.C1 * at
			weld.Parent = seat
			loosen(seat)
			seat.CastShadow, seat.CanTouch = false, false -- nobody is caught by walking into it
			seat.Parent = model
			seat:AddTag(DecorRig.SEAT_TAG)
		end
		local controller = Instance.new("AnimationController")
		Instance.new("Animator").Parent = controller
		controller.Parent = model
		model:SetAttribute("Idle", rig.idle)
		model:SetAttribute("Rig", id)
		model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
		model:AddTag(DecorRig.TAG)
	end
	-- What waits for a marker is gone from the start, also where no clip plays.
	for _, name in if rig and rig.hides then rig.hides else {} do
		local part = parts[name]
		if part then
			part:SetAttribute("Lit", part.Transparency)
			part.Transparency = 1
			part.CanCollide = false
		end
	end
	-- An import glows as strongly as its picture says until it is told otherwise.
	for name, heat in if rig and rig.heats then rig.heats else {} do
		local look = parts[name] and parts[name]:FindFirstChildOfClass("SurfaceAppearance")
		if look then
			look.EmissiveTint, look.EmissiveStrength = heat.tint, heat.cold
		end
	end
	DecorFx.apply(id, parts)
	model:SetAttribute("AssetName", template.Name)
end

return DecorRig
