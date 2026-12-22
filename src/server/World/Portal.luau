-- Portal.luau
-- Builds the world portal and the ticket seller's booth: once on the grass by
-- the market, and once in the hub of every other world that exists.
--
--   Portal.build(world)   called by WorldBuilder, last
--   Portal.ensure()       server start: adds any that an older baked world lacks
--
-- Models come from Blender (assets/blender/portal.py): Portal/Portal_Arch,
-- Stalls/Stall_Tickets and NPCs/NPC_Tickets. Until they are imported, simple
-- part-built stand-ins take their place.
--
-- Output, all in the Folder World.Portal:
--   Portal_<worldId>         tag FV_WorldPortal, attribute WorldId (the world it
--                            stands in). "Gate" is the invisible part with the
--                            ProximityPrompt "PortalPrompt". Sub-models Swirl1..3
--                            and Orbit1..2 are tagged FV_Spin (client Animator).
--   TicketBooth_<worldId>    the booth
--   TicketSeller_<worldId>   Tilly; prompt "TicketPrompt" on HumanoidRootPart
--
-- The client opens the menus from the two prompts (client/UI/WorldUI.luau).

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Ground = require(Shared.Util.Ground)
local Worlds = require(Shared.Config.Worlds)
local TravelService = require(script.Parent.Parent.Services.TravelService)

local Portal = {}

Portal.TAG = "FV_WorldPortal"

local M = Enum.Material
local rgb = Color3.fromRGB
local NAME_FONT = Font.fromEnum(Enum.Font.FredokaOne)

local GLOW = {
	Runes = rgb(110, 214, 255),
	Crystals = rgb(92, 190, 255),
	SwirlBack = rgb(14, 44, 140),
	SwirlArms1 = rgb(28, 104, 226),
	SwirlArms2 = rgb(96, 200, 255),
	SwirlArms3 = rgb(226, 248, 255),
	SwirlCore = rgb(236, 250, 255),
}
-- Degrees per second. Positive turns the arms inwards, towards the core.
local SPIN = { SwirlArms1 = 26, SwirlArms2 = 40, SwirlArms3 = 62 }
local RING_HEIGHT = 9.4 -- the core's height above the ground
local SWIRL_RADIUS = 7.6

-------------------------------------------------------------------------------
-- Helpers
-------------------------------------------------------------------------------

-- Turns a placed model so its front faces cf.LookVector. The front is the side
-- of `body` that `marker` is on, so it doesn't matter how the importer turned it.
local function faceFront(model: Model, cf: CFrame, body: string, marker: string)
	local a, b = model:FindFirstChild(body, true), model:FindFirstChild(marker, true)
	if not (a and b and a:IsA("BasePart") and b:IsA("BasePart")) then
		return
	end
	local offset = cf:VectorToObjectSpace(b.CFrame.Position - a.CFrame.Position)
	if offset.Z > 0 then -- the front is on the far side
		model:PivotTo(cf * CFrame.Angles(0, math.pi, 0) * cf:ToObjectSpace(model:GetPivot()))
	end
end

-- An imported asset standing on cf, or nil if it hasn't been imported.
local function spawnAsset(category: string, assetName: string, cf: CFrame, body: string, marker: string): Model?
	local template = Assets.get(category, assetName)
	if not template then
		return nil
	end
	local model = Assets.spawn(template, cf, nil, nil)
	-- Assets.spawn centres the bounding box, but these stand on their own
	-- middle: put the body part over the spot instead.
	faceFront(model, cf, body, marker)
	local part = model:FindFirstChild(body, true)
	if part and part:IsA("BasePart") then
		local delta = cf.Position - part.CFrame.Position
		model:PivotTo(model:GetPivot() + Vector3.new(delta.X, 0, delta.Z))
		model.PrimaryPart = part
	end
	return model
end

local function label(parent: Instance, text: string, y: number, height: number)
	local l = Instance.new("TextLabel")
	l.BackgroundTransparency = 1
	l.Position = UDim2.fromScale(0, y)
	l.Size = UDim2.fromScale(1, height)
	l.FontFace = NAME_FONT
	l.TextScaled = true
	l.Text = text
	l.TextColor3 = rgb(255, 252, 240)
	l.TextStrokeColor3 = rgb(40, 56, 48)
	l.TextStrokeTransparency = 0.25
	l.Parent = parent
end

local function nameTag(part: BasePart, title: string, subtitle: string, height: number, size: number)
	local tag = Instance.new("BillboardGui")
	tag.Name = "NameTag"
	tag.Size = UDim2.new(size, 0, size / 4, 0)
	tag.StudsOffsetWorldSpace = Vector3.new(0, height, 0)
	tag.MaxDistance = 120
	tag.LightInfluence = 0
	label(tag, title, 0, 0.58)
	label(tag, subtitle, 0.6, 0.4)
	tag.Parent = part
end

local function prompt(part: BasePart, name: string, action: string, object: string, reach: number): ProximityPrompt
	local p = Instance.new("ProximityPrompt")
	p.Name = name
	p.ActionText = action
	p.ObjectText = object
	p.MaxActivationDistance = reach
	p.RequiresLineOfSight = false
	p.Parent = part
	return p
end

local function ghost(name: string, size: Vector3, cf: CFrame, parent: Instance): Part
	local p = Build.part({ Name = name, Size = size, CFrame = cf, Transparency = 1, decor = true })
	p.Parent = parent
	return p
end

-- Writes on both wide faces of a board, so it reads right from either side.
local function writeOn(board: BasePart, text: string)
	local s = board.Size
	local faces = if s.Z <= s.X then { Enum.NormalId.Front, Enum.NormalId.Back } else { Enum.NormalId.Left, Enum.NormalId.Right }
	for _, face in faces do
		local gui = Instance.new("SurfaceGui")
		gui.Name = "Text_" .. face.Name
		gui.Face = face
		gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		gui.PixelsPerStud = 40
		gui.LightInfluence = 0.6
		gui.MaxDistance = 140
		local l = Instance.new("TextLabel")
		l.BackgroundTransparency = 1
		l.AnchorPoint = Vector2.new(0.5, 0.5)
		l.Position = UDim2.fromScale(0.5, 0.5)
		l.Size = UDim2.fromScale(0.86, 0.72)
		l.FontFace = NAME_FONT
		l.TextScaled = true
		l.Text = text
		l.TextColor3 = rgb(36, 58, 96)
		l.Parent = gui
		gui.Parent = board
	end
end

local function sequence(points: { { number } }): NumberSequence
	local keys = {}
	for _, p in points do
		table.insert(keys, NumberSequenceKeypoint.new(p[1], p[2]))
	end
	return NumberSequence.new(keys)
end

local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"

local function emitter(part: BasePart, props: { [string]: any })
	local e = Instance.new("ParticleEmitter")
	e.LightEmission = 1
	e.LightInfluence = 0
	e.Rotation = NumberRange.new(0, 360)
	for k, v in props do
		(e :: any)[k] = v
	end
	e.Parent = part
end

-------------------------------------------------------------------------------
-- The portal
-------------------------------------------------------------------------------

-- Stand-in arch from parts, used until Portal_Arch is imported. It has the
-- same part names, so everything after this works the same on both.
local function partArch(cf: CFrame): Model
	local model = Build.model("Portal_Arch")
	local core = cf * CFrame.new(0, RING_HEIGHT, 0)
	local rng = Random.new(5)
	local stone = Build.part({ Name = "Stone", Size = Vector3.new(16, 0.8, 8), CFrame = cf * CFrame.new(0, 0.4, 0), Material = M.Limestone, Color = rgb(158, 156, 182), Parent = model })
	Build.part({ Name = "Step", Size = Vector3.new(13, 1.8, 5), CFrame = cf * CFrame.new(0, 0.9, 0), Material = M.Limestone, Color = rgb(150, 148, 176), Parent = model })
	-- (x runs to the viewer's right, as in the Blender model)
	local function polar(r: number, a: number, z: number): CFrame
		return core * CFrame.new(-math.cos(a) * r, math.sin(a) * r, z) * CFrame.Angles(0, 0, math.pi / 2 - a)
	end
	for i = 0, 17 do
		local a = math.pi / 2 + i / 18 * math.pi * 2
		if math.sin(a) > -0.93 then
			Build.part({
				Name = "RingStone",
				Size = Vector3.new(3.2, 2.5, if i % 2 == 0 then 3.3 else 2.9),
				CFrame = polar(8.8, a, 0),
				Material = M.Limestone,
				Color = Build.vary(rgb(150, 150, 176), rng, 0.01, 0.03, 0.05),
				Parent = model,
			})
			if math.sin(a) > -0.7 then
				for _, z in { -1.72, 1.72 } do
					Build.part({ Name = "Runes", Size = Vector3.new(0.3, 1.1, 0.1), CFrame = polar(8.9, a, z), decor = true, Parent = model })
				end
			end
		end
	end
	local function disc(name: string, diameter: number, thick: number)
		Build.part({ Name = name, Shape = Enum.PartType.Cylinder, Size = Vector3.new(thick, diameter, diameter), CFrame = core * CFrame.Angles(0, math.pi / 2, 0), noShadow = true, Parent = model })
	end
	disc("SwirlBack", SWIRL_RADIUS * 2, 0.16)
	disc("SwirlCore", 1.9, 0.9)
	for layer, spec in { { arms = 6, width = 1.3, thick = 0.4, turn = 0 }, { arms = 6, width = 0.55, thick = 0.6, turn = 0.14 }, { arms = 4, width = 0.2, thick = 0.8, turn = 0.22 } } do
		for arm = 1, spec.arms do
			local last: Vector3? = nil
			for i = 0, 12 do
				local t = i / 12
				local a = spec.turn + arm / spec.arms * math.pi * 2 + t * 4.2
				local p = polar(0.7 * (7 / 0.7) ^ t, a, 0).Position
				if last then
					local mid = (last + p) / 2
					local along = (p - last)
					local width = spec.width * (0.3 + 0.7 * t) * math.sin(math.pi * math.min(1, t * 0.9 + 0.1)) ^ 0.7
					Build.part({
						Name = "SwirlArms" .. layer,
						Size = Vector3.new(width, along.Magnitude * 1.08, spec.thick),
						CFrame = CFrame.fromMatrix(mid, along.Unit:Cross(-core.LookVector), along.Unit),
						decor = true,
						Parent = model,
					})
				end
				last = p
			end
		end
	end
	model.PrimaryPart = stone
	return model
end

local function buildPortal(worldId: number, cf: CFrame, parent: Instance): Model
	local model = spawnAsset("Portal", "Portal_Arch", cf, "Stone", "Crystals") or partArch(cf)
	model.Name = "Portal_" .. worldId
	model:SetAttribute("FV_Object", true)
	model:SetAttribute("WorldId", worldId)
	model:SetAttribute("FV_NoSnap", true) -- its effect parts reach below the ground
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic

	local corePart = model:FindFirstChild("SwirlCore", true) :: BasePart?
	local core = CFrame.new((if corePart then corePart.CFrame.Position else cf.Position + Vector3.new(0, RING_HEIGHT, 0))) * cf.Rotation

	-- Glowing parts, and one spinning sub-model for each layer of the swirl.
	-- Sub-models face the front, so turning about -Z is anticlockwise there.
	local function spinner(name: string, speed: number): Model
		local sub = Instance.new("Model")
		sub.Name = name
		sub.WorldPivot = core
		sub:SetAttribute("SpinAxis", Vector3.new(0, 0, -1))
		sub:SetAttribute("SpinSpeed", speed)
		sub:AddTag("FV_Spin")
		return sub
	end
	local layers: { [string]: Model } = {}
	for _, d in model:GetDescendants() do
		if not d:IsA("BasePart") then
			continue
		end
		local color = GLOW[d.Name]
		if color then
			d.Material = M.Neon
			d.Color = color
			d.CastShadow = false
			d.CanCollide = d.Name == "SwirlBack" -- the one solid sheet across the ring
			d:SetAttribute("FV_Styled", true)
			for _, picture in d:GetChildren() do
				if picture:IsA("SurfaceAppearance") then
					picture:Destroy()
				end
			end
		end
		if SPIN[d.Name] then
			local layer = layers[d.Name]
			if not layer then
				layer = spinner((string.gsub(d.Name, "Arms", "")), SPIN[d.Name])
				layers[d.Name] = layer
			end
			d.Parent = layer
		elseif d.Name == "Vines" then
			d.CanCollide = false
		end
	end
	for _, layer in layers do
		layer.Parent = model
	end

	-- Motes with trails that circle just in front of the swirl on each side.
	for i, side in { -1, 1 } do
		local orbit = spinner("Orbit" .. i, 95 + i * 20)
		for k = 0, 1 do
			local mote = Build.part({
				Name = "Mote",
				Shape = Enum.PartType.Ball,
				Size = Vector3.one * 0.35,
				CFrame = core * CFrame.Angles(0, 0, k * math.pi + i) * CFrame.new(5 + k * 1.5, 0, side * 1.1),
				Material = M.Neon,
				Color = rgb(214, 244, 255),
				decor = true,
			})
			mote:SetAttribute("FV_Styled", true)
			local a0, a1 = Instance.new("Attachment"), Instance.new("Attachment")
			a0.Position, a1.Position = Vector3.new(0, 0.16, 0), Vector3.new(0, -0.16, 0)
			a0.Parent, a1.Parent = mote, mote
			local trail = Instance.new("Trail")
			trail.Attachment0, trail.Attachment1 = a0, a1
			trail.Lifetime = 0.7
			trail.FaceCamera = true
			trail.LightEmission = 1
			trail.Color = ColorSequence.new(rgb(200, 240, 255), rgb(60, 140, 255))
			trail.Transparency = sequence({ { 0, 0.1 }, { 1, 1 } })
			trail.WidthScale = sequence({ { 0, 1 }, { 1, 0 } })
			trail.Parent = mote
			mote.Parent = orbit
		end
		orbit.Parent = model
	end

	-- Particles: sparks drifting out of both faces, a glow drawn in from all
	-- around, and low mist rolling over the steps.
	local face = ghost("SparkFace", Vector3.new(12, 12, 1), core, model)
	for _, direction in { Enum.NormalId.Front, Enum.NormalId.Back } do
		emitter(face, {
			Name = "Sparks" .. direction.Name,
			Texture = SPARKLE,
			EmissionDirection = direction,
			Color = ColorSequence.new(rgb(226, 248, 255), rgb(70, 150, 255)),
			Size = sequence({ { 0, 0 }, { 0.2, 0.55 }, { 1, 0 } }),
			Transparency = sequence({ { 0, 0.1 }, { 0.7, 0.3 }, { 1, 1 } }),
			Lifetime = NumberRange.new(1.4, 2.6),
			Speed = NumberRange.new(2, 5),
			SpreadAngle = Vector2.new(25, 25),
			RotSpeed = NumberRange.new(-90, 90),
			Acceleration = Vector3.new(0, 0.8, 0),
			Drag = 0.8,
			Rate = 11,
		})
	end
	local halo = ghost("Halo", Vector3.new(23, 23, 7), core, model)
	emitter(halo, {
		Name = "DrawnIn",
		Texture = SPARKLE,
		Shape = Enum.ParticleEmitterShape.Sphere,
		ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface,
		ShapeInOut = Enum.ParticleEmitterShapeInOut.Inward,
		Color = ColorSequence.new(rgb(120, 210, 255)),
		Size = sequence({ { 0, 0.1 }, { 0.5, 0.4 }, { 1, 0 } }),
		Transparency = sequence({ { 0, 1 }, { 0.3, 0.2 }, { 1, 0.8 } }),
		Lifetime = NumberRange.new(1.2, 1.8),
		Speed = NumberRange.new(4, 6),
		Rate = 14,
	})
	local mist = ghost("Mist", Vector3.new(12, 0.5, 8), core * CFrame.new(0, 2.6 - RING_HEIGHT, 0), model)
	emitter(mist, {
		Name = "Mist",
		Texture = SMOKE,
		LightEmission = 0.6,
		Color = ColorSequence.new(rgb(150, 206, 255)),
		Size = sequence({ { 0, 1.5 }, { 1, 4.5 } }),
		Transparency = sequence({ { 0, 1 }, { 0.35, 0.86 }, { 1, 1 } }),
		Lifetime = NumberRange.new(2.5, 4),
		Speed = NumberRange.new(0.4, 1),
		RotSpeed = NumberRange.new(-15, 15),
		Rate = 5,
	})

	for _, z in { -3, 3 } do -- blue light spilling out of both faces
		local lamp = ghost("Light", Vector3.one, core * CFrame.new(0, -1, z), model)
		Build.light(lamp, "Point", { Color = rgb(96, 180, 255), Range = 20, Brightness = 1.6, Shadows = false })
	end

	local gate = ghost("Gate", Vector3.new(12, 10, 4), core * CFrame.new(0, 5 - RING_HEIGHT, 0), model)
	prompt(gate, "PortalPrompt", "Choose a world", "World Portal", 16)
	local world = Worlds.get(worldId) :: Worlds.World
	nameTag(gate, "World Portal", "You are in " .. world.name, 18.5, 16)

	model:AddTag(Portal.TAG)
	model.Parent = parent
	return model
end

-------------------------------------------------------------------------------
-- The ticket booth and Tilly
-------------------------------------------------------------------------------
local BOOTH_FLOOR = 0.48

local function partBooth(cf: CFrame): Model
	local model = Build.model("Stall_Tickets")
	local navy, blue, gold = rgb(60, 74, 110), Worlds.TICKET_SELLER.accent, rgb(232, 190, 98)
	local function block(name: string, size: Vector3, pos: Vector3, color: Color3, material: Enum.Material?): Part
		return Build.part({ Name = name, Size = size, CFrame = cf * CFrame.new(pos), Color = color, Material = material or M.Wood, Parent = model })
	end
	model.PrimaryPart = block("Frame", Vector3.new(8.8, BOOTH_FLOOR, 6.4), Vector3.new(0, BOOTH_FLOOR / 2, 0), rgb(212, 166, 112))
	block("Counter", Vector3.new(7.6, 2.6, 0.6), Vector3.new(0, 1.75, -2.6), navy)
	block("CounterTop", Vector3.new(8.4, 0.3, 1.5), Vector3.new(0, 3.1, -2.7), rgb(212, 166, 112))
	block("Back", Vector3.new(7.6, 8, 0.3), Vector3.new(0, 4.4, 2.6), rgb(212, 166, 112))
	for _, x in { -3.9, 3.9 } do
		for _, z in { -2.6, 2.6 } do
			Build.cylinder({ Name = "Post", Height = 8.4, Diameter = 0.65, CFrame = cf * CFrame.new(x, 4.6, z), Color = rgb(246, 232, 204), Material = M.Wood, Parent = model })
		end
	end
	for i = 0, 7 do
		block("Awning", Vector3.new(1.2, 0.3, 7.4), Vector3.new(-4.2 + i * 1.2, 8.9, 0), if i % 2 == 0 then blue else rgb(240, 238, 228), M.Fabric)
	end
	block("SignRim", Vector3.new(6.9, 2, 0.2), Vector3.new(0, 10, -3.45), gold)
	block("Sign", Vector3.new(6.6, 1.7, 0.3), Vector3.new(0, 10, -3.5), rgb(250, 240, 214))
	return model
end

local function partSeller(cf: CFrame): Model
	local ok, rig = pcall(function()
		local navy, skin = rgb(60, 74, 110), rgb(196, 144, 108)
		local desc = Instance.new("HumanoidDescription")
		desc.HeadColor = skin
		desc.TorsoColor, desc.LeftArmColor, desc.RightArmColor = navy, navy, navy
		desc.LeftLegColor, desc.RightLegColor = navy, navy
		return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15)
	end)
	local root = ok and typeof(rig) == "Instance" and rig:FindFirstChild("HumanoidRootPart")
	if not root then
		local model = Build.model("NPC_Tickets")
		model.PrimaryPart = ghost("HumanoidRootPart", Vector3.new(2, 2, 1), cf * CFrame.new(0, 3, 0), model)
		return model
	end
	root.Anchored = true
	local humanoid = rig:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
		humanoid.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
	end
	rig:PivotTo(cf * CFrame.new(0, Ground.feetToPivot(rig), 0))
	return rig
end

local function buildSeller(worldId: number, cf: CFrame, parent: Instance)
	local info = Worlds.TICKET_SELLER
	local booth = spawnAsset("Stalls", "Stall_Tickets", cf, "Frame", "Sign") or partBooth(cf)
	booth.Name = "TicketBooth_" .. worldId
	booth:SetAttribute("FV_Object", true)
	booth:SetAttribute("FV_NoSnap", true)
	local sign = booth:FindFirstChild("Sign", true)
	if sign and sign:IsA("BasePart") then
		writeOn(sign, "Tickets")
	end
	local glass = booth:FindFirstChild("Glass", true)
	if glass and glass:IsA("BasePart") then
		Build.light(glass, "Point", { Color = rgb(255, 214, 150), Range = 14, Brightness = 1, Shadows = false })
	end
	booth.Parent = parent

	local floor = cf * CFrame.new(0, BOOTH_FLOOR, 0.2)
	local npc = spawnAsset("NPCs", "NPC_Tickets", floor, "Body", "Tickets") or partSeller(floor)
	npc.Name = "TicketSeller_" .. worldId
	npc:SetAttribute("FV_Object", true)
	npc:SetAttribute("FV_NoSnap", true)
	npc:SetAttribute("WorldId", worldId)
	local root = npc:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		root = ghost("HumanoidRootPart", Vector3.new(2, 2, 1), floor * CFrame.new(0, 3, 0), npc)
	end
	nameTag(root :: BasePart, info.name, info.title, 3.7, 7)
	prompt(root :: BasePart, "TicketPrompt", "Buy tickets", info.title, 12)
	npc.Parent = parent
end

-------------------------------------------------------------------------------
-- Entry points
-------------------------------------------------------------------------------

-- The spot moved onto the drawn terrain, which can sit a little off its planned
-- height. Nothing here goes through WorldBuilder.snapToGround (FV_NoSnap).
local function onGround(cf: CFrame, radius: number): CFrame
	local y = Ground.footprintY(cf, Vector3.zero, radius)
	if y and math.abs(y - cf.Position.Y) < 4 then
		return cf + Vector3.new(0, y - cf.Position.Y, 0)
	end
	return cf
end

local function buildFor(worldId: number, parent: Instance)
	local spots = TravelService.spots(worldId)
	if spots then
		buildPortal(worldId, onGround(spots.portal, 6), parent)
		buildSeller(worldId, onGround(spots.seller, 3), parent)
	end
end

function Portal.build(world: Instance): Folder
	local folder = Build.folder("Portal", world)
	for _, info in Worlds.LIST do
		buildFor(info.id, folder)
	end
	return folder
end

function Portal.ensure()
	local have: { [number]: boolean } = {}
	for _, portal in CollectionService:GetTagged(Portal.TAG) do
		if portal:IsDescendantOf(Workspace) then
			have[portal:GetAttribute("WorldId") :: number] = true
		end
	end
	for _, info in Worlds.LIST do
		-- Only where there is ground, so an old bake doesn't get a portal in mid-air.
		if not have[info.id] and TravelService.isReady(info.id) then
			local world = Workspace:FindFirstChild("World") or Workspace
			buildFor(info.id, world:FindFirstChild("Portal") or Build.folder("Portal", world))
		end
	end
end

return Portal
