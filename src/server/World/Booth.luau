-- Booth.luau
-- What the stalls outside the market square share: the ticket booth
-- (Portal.luau) and the upgrade and training shops (UpgradeShops.luau).
--
--   Booth.spawnAsset(category, name, cf, body, marker)  an imported model standing on
--        cf with its front (the side `marker` is on, seen from `body`) at LookVector
--   Booth.partStall(cf, name, style) / Booth.partKeeper(cf, name, outfit)
--        stand-ins until the Blender models are imported
--   Booth.nameTag, prompt, ghost, writeOn, onGround

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Ground = require(Shared.Util.Ground)

local Booth = {}

local M = Enum.Material
local rgb = Color3.fromRGB
local NAME_FONT = Font.fromEnum(Enum.Font.FredokaOne)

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
function Booth.spawnAsset(category: string, assetName: string, cf: CFrame, body: string, marker: string): Model?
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

function Booth.nameTag(part: BasePart, title: string, subtitle: string, height: number, size: number)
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

function Booth.prompt(part: BasePart, name: string, action: string, object: string, reach: number): ProximityPrompt
	local p = Instance.new("ProximityPrompt")
	p.Name = name
	p.ActionText = action
	p.ObjectText = object
	p.MaxActivationDistance = reach
	p.RequiresLineOfSight = false
	p.Parent = part
	return p
end

function Booth.ghost(name: string, size: Vector3, cf: CFrame, parent: Instance): Part
	local p = Build.part({ Name = name, Size = size, CFrame = cf, Transparency = 1, decor = true })
	p.Parent = parent
	return p
end

-- Writes on both wide faces of a board, so it reads right from either side.
function Booth.writeOn(board: BasePart, text: string, color: Color3?)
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
		l.TextColor3 = color or rgb(36, 58, 96)
		l.Parent = gui
		gui.Parent = board
	end
end

-------------------------------------------------------------------------------
-- Stand-ins
-------------------------------------------------------------------------------
export type StallStyle = { width: number, floor: number, main: Color3, stripe: Color3, trim: Color3 }

function Booth.partStall(cf: CFrame, name: string, style: StallStyle): Model
	local model = Build.model(name)
	local w = style.width
	local function block(partName: string, size: Vector3, pos: Vector3, color: Color3, material: Enum.Material?): Part
		return Build.part({ Name = partName, Size = size, CFrame = cf * CFrame.new(pos), Color = color, Material = material or M.Wood, Parent = model })
	end
	model.PrimaryPart = block("Frame", Vector3.new(w, style.floor, 6.4), Vector3.new(0, style.floor / 2, 0), rgb(212, 166, 112))
	block("Counter", Vector3.new(w - 1.2, 2.6, 0.6), Vector3.new(0, 1.75, -2.6), style.main)
	block("CounterTop", Vector3.new(w - 0.4, 0.3, 1.5), Vector3.new(0, 3.1, -2.7), rgb(212, 166, 112))
	block("Back", Vector3.new(w - 1.2, 8, 0.3), Vector3.new(0, 4.4, 2.6), rgb(212, 166, 112))
	for _, x in { -(w / 2 - 0.5), w / 2 - 0.5 } do
		for _, z in { -2.6, 2.6 } do
			Build.cylinder({ Name = "Post", Height = 8.4, Diameter = 0.65, CFrame = cf * CFrame.new(x, 4.6, z), Color = rgb(246, 232, 204), Material = M.Wood, Parent = model })
		end
	end
	local stripe = (w + 0.8) / 8
	for i = 0, 7 do
		block("Awning", Vector3.new(stripe, 0.3, 7.4), Vector3.new((i - 3.5) * stripe, 8.9, 0), if i % 2 == 0 then style.stripe else rgb(240, 238, 228), M.Fabric)
	end
	block("SignRim", Vector3.new(w - 1.9, 2, 0.2), Vector3.new(0, 10, -3.45), style.trim)
	block("Sign", Vector3.new(w - 2.2, 1.7, 0.3), Vector3.new(0, 10, -3.5), rgb(250, 240, 214))
	return model
end

export type Outfit = { shirt: Color3, pants: Color3, skin: Color3 }

function Booth.partKeeper(cf: CFrame, name: string, outfit: Outfit): Model
	local ok, rig = pcall(function()
		local desc = Instance.new("HumanoidDescription")
		desc.HeadColor = outfit.skin
		desc.TorsoColor, desc.LeftArmColor, desc.RightArmColor = outfit.shirt, outfit.shirt, outfit.shirt
		desc.LeftLegColor, desc.RightLegColor = outfit.pants, outfit.pants
		return Players:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15)
	end)
	local root = ok and typeof(rig) == "Instance" and rig:FindFirstChild("HumanoidRootPart")
	if not root then
		local model = Build.model(name)
		model.PrimaryPart = Booth.ghost("HumanoidRootPart", Vector3.new(2, 2, 1), cf * CFrame.new(0, 3, 0), model)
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

-------------------------------------------------------------------------------
-- Ground
-------------------------------------------------------------------------------
-- The spot moved onto the drawn terrain, which can sit a little off its planned
-- height. Nothing here goes through WorldBuilder.snapToGround (FV_NoSnap).
function Booth.onGround(cf: CFrame, radius: number): CFrame
	local y = Ground.footprintY(cf, Vector3.zero, radius)
	if y and math.abs(y - cf.Position.Y) < 4 then
		return cf + Vector3.new(0, y - cf.Position.Y, 0)
	end
	return cf
end

return Booth
