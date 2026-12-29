--!strict
-- Fence sections and gates from the Blender meshes in FarmPack_Fences and FarmPack_FencesW2
-- (assets/blender/fences.py, fences_w2.py). FenceShapes says how big each mesh is and where it goes.
--
--   FenceMesh.build(model, tier, length, height, gate?) -> boolean
--     Fills `model` with one straight section along local X, centred on the origin,
--     base at Y = 0. gate is 1 or -1 for a gate that opens towards local +Z or -Z.
--     False (and nothing built) while the meshes haven't been imported.
--   FenceMesh.gateFrame(model) and FenceMesh.leaf(...) are shared with the part-built
--   gates in Items/Fences.luau.
--
-- The meshes themselves never collide. Plain invisible boxes do, so animals, players
-- and gates behave the same whatever a fence looks like.

local Shared = script.Parent.Parent
local Assets = require(Shared.Util.Assets)
local BarnGate = require(Shared.BarnGate)
local Build = require(Shared.Util.Build)
local Shapes = require(script.Parent.FenceShapes)

local FenceMesh = {}

local rgb = Color3.fromRGB
local OPEN_ANGLE = 95
-- The second post of a section is a hair slimmer. Where two sections meet, their
-- posts then never share a surface, which would flicker.
local SLIM = 0.97
local THICKNESS = { 0.5, 0.5, 1.1, 0.9, 0.95, 0.8, 0.9, 0.95, 0.95 }
local POST_WIDTH = { 0.7, 0.7, 1.1, 1.1, 1.1, 1.0, 1.0, 1.1, 1.1 }

local GLOW = { Glow = rgb(168, 120, 255), GlowCyan = rgb(110, 230, 255), GlowPink = rgb(255, 140, 220), GlowTeal = rgb(70, 255, 214), GlowAmber = rgb(255, 150, 40), GlowFire = rgb(255, 92, 30) }
local GLASS = { Crystal = rgb(206, 190, 255), GemAmber = rgb(255, 146, 40), GemRuby = rgb(255, 52, 44) }

local function clearPicture(part: BasePart)
	for _, child in part:GetChildren() do
		if child:IsA("SurfaceAppearance") then
			child:Destroy()
		end
	end
	if part:IsA("MeshPart") then
		part.TextureID = ""
	end
end

-- Copies one mesh into `parent` with its middle at (x, box.y, box.z), stretched
-- along the section (sx) and, for posts, across it (sz).
local function put(parent: Instance, source: BasePart, box: { number }, x: number, sx: number, sz: number): BasePart
	local part = source:Clone()
	local turn = source.CFrame.Rotation
	local size = turn:VectorToObjectSpace(Vector3.new(box[4] * sx, box[5], box[6] * sz))
	part.Size = Vector3.new(math.abs(size.X), math.abs(size.Y), math.abs(size.Z))
	part.CFrame = CFrame.new(x, box[2], box[3] * sz) * turn
	part.Anchored = true
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	-- LeafLGlowCyan and GlowCyan are lit the same way.
	local kind = string.gsub(part.Name, "^Leaf[LR]", "")
	if GLOW[kind] then
		clearPicture(part)
		part.Material = Enum.Material.Neon
		part.Color = GLOW[kind]
		part.CastShadow = false
	elseif GLASS[kind] then
		clearPicture(part)
		part.Material = Enum.Material.Glass
		part.Color = GLASS[kind]
		part.Transparency = 0.3
		part.Reflectance = 0.15
		part.CastShadow = false
	end
	part:SetAttribute("FV_Styled", true) -- already painted
	part.Parent = parent
	return part
end

-- The meshes of an imported model by name, or nil when it isn't there.
local function meshes(name: string): { [string]: BasePart }?
	local template = Assets.get("Fences", name)
	if not template then
		return nil
	end
	local found = {}
	for part in Shapes.MODELS[name] do
		local mesh = template:FindFirstChild(part, true)
		if not mesh or not mesh:IsA("BasePart") then
			return nil
		end
		found[part] = mesh
	end
	return found
end

-- The length whose shapes need the least stretching.
local function nearest(lengths: { number }, length: number): number
	local best, bestRatio = 1, math.huge
	for i, l in lengths do
		local ratio = math.abs(math.log(length / l))
		if ratio < bestRatio then
			best, bestRatio = i, ratio
		end
	end
	return best
end

local function barrier(parent: Instance, x: number, width: number, height: number, thick: number): Part
	return Build.part({
		Name = "Barrier",
		Size = Vector3.new(width, height, thick),
		CFrame = CFrame.new(x, height / 2, 0),
		Transparency = 1,
		CastShadow = false,
		Parent = parent,
	})
end

-- The Model a gate's leaves go in. BarnGateService and the client's BarnGates open and
-- shut it like the barn's gates. Pivots hang on parts, so they stay right when the
-- section is moved.
function FenceMesh.gateFrame(model: Model): Model
	local gate = Build.model(BarnGate.MODEL_NAME, model)
	gate:SetAttribute("Label", "Gate")
	local base = Build.part({ Name = "GateBase", Size = Vector3.one * 0.2, CFrame = CFrame.new(0, 0.1, 0), Transparency = 1, decor = true, Parent = gate })
	base.PivotOffset = CFrame.new(0, -0.1, 0)
	gate.PrimaryPart = base
	return gate
end

-- One leaf of a gate, empty but for its barrier. side: -1 the left one, 1 the right one.
function FenceMesh.leaf(gate: Model, tier: number, length: number, height: number, side: number, opens: number): (Model, number, number)
	local hinge = side * (length / 2 - Shapes.HINGE[tier])
	local width = math.max(0.2, math.abs(hinge) - 0.03)
	local leaf = Build.model(BarnGate.LEAF_NAME, gate)
	leaf:SetAttribute("OpenAngle", side * opens * OPEN_ANGLE)
	local box = barrier(leaf, hinge - side * width / 2, width, height, 0.4)
	box.PivotOffset = CFrame.new(side * width / 2, -height / 2, 0)
	leaf.PrimaryPart = box
	return leaf, hinge, width
end

-- Tier 6: the veil that shimmers between the posts.
local function veil(parent: Instance, x: number, width: number, top: number)
	if width < 0.3 then
		return
	end
	local sheet = Build.part({
		Name = "Veil",
		Size = Vector3.new(width, top - 0.5, 0.08),
		CFrame = CFrame.new(x, 0.5 + (top - 0.5) / 2, 0),
		Material = Enum.Material.ForceField,
		Color = rgb(150, 120, 255),
		decor = true,
		Parent = parent,
	})
	local sparkle = Instance.new("ParticleEmitter")
	sparkle.Name = "Starlight"
	sparkle.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparkle.Rate = math.clamp(width * 0.6, 1, 5)
	sparkle.Lifetime = NumberRange.new(1.5, 3)
	sparkle.Speed = NumberRange.new(0.2, 0.6)
	sparkle.SpreadAngle = Vector2.new(180, 180)
	sparkle.LightEmission = 1
	sparkle.LightInfluence = 0
	sparkle.Color = ColorSequence.new(GLOW.GlowCyan, GLOW.GlowPink)
	sparkle.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.18), NumberSequenceKeypoint.new(1, 0) })
	sparkle.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(1, 1) })
	sparkle.Parent = sheet
end

function FenceMesh.build(model: Model, tier: number, length: number, height: number, gate: number?): boolean
	local prefix = "Fence_T" .. tier .. "_"
	local postName = prefix .. "Post"
	local lengths = if gate then Shapes.GATES else Shapes.PANELS
	local index = nearest(lengths, length)
	local fillName = prefix .. (if gate then "Gate" else "Panel") .. index
	local post, fill = meshes(postName), meshes(fillName)
	if not post or not fill then
		return false
	end

	for i, x in { -length / 2, length / 2 } do
		local slim = if i == 2 then SLIM else 1
		for name, source in post do
			local box = Shapes.MODELS[postName][name]
			local part = put(model, source, box, x + box[1] * slim, slim, slim)
			if name == "Glow" and i == 1 then
				-- One soft light per section.
				Build.light(part, "Point", { Color = rgb(186, 156, 255), Brightness = 0.8, Range = 12, Shadows = false })
			end
		end
	end

	local shapes = Shapes.MODELS[fillName]
	if not gate then
		local inset = Shapes.INSET[tier]
		local room = length - 2 * inset
		if room > 0.1 then
			local stretch = room / (lengths[index] - 2 * inset)
			for name, source in fill do
				put(model, source, shapes[name], shapes[name][1] * stretch, stretch, 1)
			end
			if tier == 6 then
				veil(model, 0, room, height - 2.2)
			end
		end
		barrier(model, 0, length + POST_WIDTH[tier], height, THICKNESS[tier])
		return true
	end

	for _, x in { -length / 2, length / 2 } do
		barrier(model, x, POST_WIDTH[tier], height, POST_WIDTH[tier])
	end
	local frame = FenceMesh.gateFrame(model)
	for _, side in { -1, 1 } do
		local leaf, hinge, width = FenceMesh.leaf(frame, tier, length, height, side, gate)
		local madeHinge = side * (lengths[index] / 2 - Shapes.HINGE[tier])
		local stretch = width / (math.abs(madeHinge) - 0.03)
		local prefixLeaf = if side < 0 then "LeafL" else "LeafR"
		for name, source in fill do
			if string.sub(name, 1, 5) == prefixLeaf then
				put(leaf, source, shapes[name], hinge + (shapes[name][1] - madeHinge) * stretch, stretch, 1)
			end
		end
		if tier == 6 then
			veil(leaf, hinge - side * width / 2, width - 0.3, 5.4)
		end
	end
	return true
end

return FenceMesh
