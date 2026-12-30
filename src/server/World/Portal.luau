-- Portal.luau
-- Builds the world portals: one on the grass by the market, and one in the hub
-- of every other world that exists. World 1 also gets a
-- ticket booth at every zone's gate. The farm world has no seller.
--
--   Portal.build(world)   called by WorldBuilder, last
--   Portal.ensure()       server start: adds any that an older baked world lacks,
--                         and removes the old ticket sellers beside the portals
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
--                            In a world that has to be opened first it has the attribute
--                            Link: the unlock (Worlds.UNLOCKS) a player gets by linking it.
--                            Until then the client shows it dead (client/LinkPortal.luau)
--   TicketBooth_<worldId>_<zone>    the booth
--   TicketSeller_<worldId>_<zone>   Tilly, attributes WorldId and Zone; prompt
--                            "TicketPrompt" on HumanoidRootPart
--
-- The client opens the menus from the two prompts (client/UI/WorldUI.luau).

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local Places = require(Shared.Config.Places)
local Worlds = require(Shared.Config.Worlds)
local Booth = require(script.Parent.Booth)
local TravelService = require(script.Parent.Parent.Services.TravelService)

local Portal = {}

Portal.TAG = "FV_WorldPortal"

local M = Enum.Material
local rgb = Color3.fromRGB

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

local HERE = "You are in "

local function buildPortal(worldId: number, cf: CFrame, parent: Instance, link: string?): Model
	local model = Booth.spawnAsset("Portal", "Portal_Arch", cf, "Stone", "Crystals") or partArch(cf)
	model.Name = "Portal_" .. worldId
	model:SetAttribute("Link", link)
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
	local face = Booth.ghost("SparkFace", Vector3.new(12, 12, 1), core, model)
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
	local halo = Booth.ghost("Halo", Vector3.new(23, 23, 7), core, model)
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
	local mist = Booth.ghost("Mist", Vector3.new(12, 0.5, 8), core * CFrame.new(0, 2.6 - RING_HEIGHT, 0), model)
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
		local lamp = Booth.ghost("Light", Vector3.one, core * CFrame.new(0, -1, z), model)
		Build.light(lamp, "Point", { Color = rgb(96, 180, 255), Range = 20, Brightness = 1.6, Shadows = false })
	end

	local gate = Booth.ghost("Gate", Vector3.new(12, 10, 4), core * CFrame.new(0, 5 - RING_HEIGHT, 0), model)
	Booth.prompt(gate, "PortalPrompt", "Choose a world", "World Portal", 16)
	local world = Worlds.get(worldId) :: Worlds.World
	Booth.nameTag(gate, "World Portal", HERE .. world.name, 18.5, 16)

	model:AddTag(Portal.TAG)
	model.Parent = parent
	return model
end

-------------------------------------------------------------------------------
-- The ticket booth and Tilly
-------------------------------------------------------------------------------
local BOOTH_FLOOR = 0.48
local NAVY = rgb(60, 74, 110)

local function buildSeller(worldId: number, zoneId: number, cf: CFrame, parent: Instance)
	local info = Worlds.TICKET_SELLER
	local booth = Booth.spawnAsset("Stalls", "Stall_Tickets", cf, "Frame", "Sign") or Booth.partStall(cf, "Stall_Tickets", { width = 8.8, floor = BOOTH_FLOOR, main = NAVY, stripe = info.accent, trim = rgb(232, 190, 98) })
	booth.Name = string.format("TicketBooth_%d_%d", worldId, zoneId)
	booth:SetAttribute("FV_Object", true)
	booth:SetAttribute("FV_NoSnap", true)
	local sign = booth:FindFirstChild("Sign", true)
	if sign and sign:IsA("BasePart") then
		Booth.writeOn(sign, string.format("Zone %d Tickets", zoneId))
	end
	local glass = booth:FindFirstChild("Glass", true)
	if glass and glass:IsA("BasePart") then
		Build.light(glass, "Point", { Color = rgb(255, 214, 150), Range = 14, Brightness = 1, Shadows = false })
	end
	booth.Parent = parent

	local floor = cf * CFrame.new(0, BOOTH_FLOOR, 0.2)
	local npc = Booth.spawnAsset("NPCs", "NPC_Tickets", floor, "Body", "Tickets") or Booth.partKeeper(floor, "NPC_Tickets", { shirt = NAVY, pants = NAVY, skin = rgb(196, 144, 108) })
	npc.Name = string.format("TicketSeller_%d_%d", worldId, zoneId)
	npc:SetAttribute("FV_Object", true)
	npc:SetAttribute("FV_NoSnap", true)
	npc:SetAttribute("WorldId", worldId)
	npc:SetAttribute("Zone", zoneId)
	local root = npc:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		root = Booth.ghost("HumanoidRootPart", Vector3.new(2, 2, 1), floor * CFrame.new(0, 3, 0), npc)
	end
	Booth.nameTag(root :: BasePart, info.name, string.format("Zone %d Tickets", zoneId), 3.7, 7)
	Booth.prompt(root :: BasePart, "TicketPrompt", "Buy tickets", string.format("Zone %d Tickets", zoneId), 12)
	npc.Parent = parent
end

-------------------------------------------------------------------------------
-- Entry points
-------------------------------------------------------------------------------

-- The ticket sellers of a world, one at each zone's gate (World<id>Layout.SELLERS).
local function buildSellers(worldId: number, parent: Instance)
	local module = Shared.Config:FindFirstChild("World" .. worldId .. "Layout")
	for _, seller in if module then (require(module) :: any).SELLERS or {} else {} do
		if not parent:FindFirstChild(string.format("TicketSeller_%d_%d", worldId, seller.zone), true) then
			buildSeller(worldId, seller.zone, Booth.onGround(seller.cframe, 3), parent)
		end
	end
end

local function buildArch(worldId: number, parent: Instance)
	local world, spots = Worlds.get(worldId), TravelService.spots(worldId)
	if spots then
		buildPortal(worldId, Booth.onGround(spots.portal, 6), parent, world and world.unlock)
	end
end

-- A portal from an older bake that isn't what buildArch makes now: World 2 had one in the middle of
-- its hub that always worked, and one to link in its first zone.
local function isOld(portal: Model): boolean
	local worldId = portal:GetAttribute("WorldId")
	local world, spots = Worlds.get(worldId), TravelService.spots(worldId)
	if not (world and world.unlock and spots) then
		return false
	end
	local off = portal:GetPivot().Position - spots.portal.Position
	return portal:GetAttribute("Link") ~= world.unlock or Vector3.new(off.X, 0, off.Z).Magnitude > 6
end

function Portal.build(world: Instance): Folder
	local folder = Build.folder("Portal", world)
	for _, info in Worlds.LIST do
		buildArch(info.id, folder)
		buildSellers(info.id, folder)
	end
	return folder
end

-- Older bakes have one ticket seller beside each portal, also in the farm world.
local function removeOldSellers(folder: Instance)
	for _, info in Worlds.LIST do
		for _, name in { "TicketBooth_" .. info.id, "TicketSeller_" .. info.id } do
			local old = folder:FindFirstChild(name, true)
			if old then
				old:Destroy()
			end
		end
	end
end

-- A baked portal keeps the name its world had when it was baked.
local function renameSign(portal: Instance)
	local world = Worlds.get(portal:GetAttribute("WorldId"))
	local tag = portal:FindFirstChild("NameTag", true)
	for _, label in if world and tag then tag:GetChildren() else {} do
		if label:IsA("TextLabel") and string.sub(label.Text, 1, #HERE) == HERE then
			label.Text = HERE .. (world :: Worlds.World).name
		end
	end
end

function Portal.ensure()
	local have: { [number]: boolean } = {}
	for _, portal in CollectionService:GetTagged(Portal.TAG) do
		if portal:IsDescendantOf(Workspace) then
			if portal:IsA("Model") and isOld(portal) then
				portal:Destroy()
				continue
			end
			have[portal:GetAttribute("WorldId") :: number] = true
			renameSign(portal)
		end
	end
	local world = Workspace:FindFirstChild("World") or Workspace
	local folder = world:FindFirstChild("Portal") or Build.folder("Portal", world)
	removeOldSellers(folder)
	for _, info in Worlds.LIST do
		-- Only where there is ground, so an old bake doesn't get a portal in mid-air.
		-- A world that isn't open yet has one too: it is an admin's way back.
		if Places.holds(info.id) and TravelService.isBuilt(info.id) then
			if not have[info.id] then
				buildArch(info.id, folder)
			end
			buildSellers(info.id, folder)
		end
	end
end

return Portal
