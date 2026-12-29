--!strict
-- Shows the way in the world: a marker over the place to go to, seen through walls,
-- and an arrow on the ground in front of the player that turns towards it.
--   Pointer.set(at, label)   at = nil hides both
--
-- Four parts and one BillboardGui, so it costs a phone next to nothing.
local RunService = game:GetService("RunService")

local Context = require(script.Parent.Parent.Context)
local C = require(script.Parent.Parent.UI.Components)
local HintArrow = require(script.Parent.Parent.UI.HintArrow)
local Theme = require(script.Parent.Parent.UI.Theme)
local Util = require(script.Parent.Parent.Util)

local Pointer = {}

local AHEAD = 8.5 -- studs from the player to the middle of the arrow
local HEAD_LENGTH, HEAD_HALF, SHAFT_LENGTH, SHAFT_WIDTH, THICK = 3.6, 3, 3.8, 2, 0.2
local NEAR = 16 -- studs from the place where the arrow has done its job
local FOLLOW = 8 -- how quickly the marker catches up with an animal that walks

type Shown = { gui: BillboardGui, text: TextLabel, spot: Attachment, arrow: Model, connection: RBXScriptConnection }
local shown: Shown? = nil
local target = Vector3.zero
local label = ""

local function piece(className: string, size: Vector3, cf: CFrame, parent: Instance)
	local part = Instance.new(className) :: BasePart
	part.Name = className
	part.Size = size
	part.CFrame = cf
	part.Anchored = true
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	part.CastShadow = false
	part.Material = Enum.Material.Neon
	part.Color = Theme.Colors.gold
	part.Transparency = 0.05
	part.Parent = parent
end

-- Flat on the ground, pointing along its LookVector.
local function buildArrow(): Model
	local model = Instance.new("Model")
	model.Name = "FV_TutorialArrow"
	piece("Part", Vector3.new(SHAFT_WIDTH, THICK, SHAFT_LENGTH), CFrame.new(0, 0, SHAFT_LENGTH / 2), model)
	-- A wedge lying on its side is half of the head: its high edge is the back.
	for _, side in { 1, -1 } do
		local up = Vector3.new(side, 0, 0)
		local back = Vector3.new(0, 0, 1)
		local middle = Vector3.new(side * HEAD_HALF / 2, 0, -HEAD_LENGTH / 2)
		piece("WedgePart", Vector3.new(THICK, HEAD_HALF, HEAD_LENGTH), CFrame.fromMatrix(middle, up:Cross(back), up, back), model)
	end
	model.WorldPivot = CFrame.identity
	return model
end

local function rootPart(): BasePart?
	local character = Context.player and Context.player.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function step(dt: number)
	local s = shown :: Shown
	s.spot.WorldPosition = s.spot.WorldPosition:Lerp(target, math.min(1, dt * FOLLOW))
	s.gui.SizeOffset = Vector2.new(0, 0.5 + math.sin(os.clock() * 4) * 0.08)
	local root = rootPart()
	if not root then
		s.arrow.Parent = nil
		return
	end
	local way = (target - root.Position) * Vector3.new(1, 0, 1)
	local distance = way.Magnitude
	local far = distance > NEAR
	s.text.Text = if far then string.format("%s  ·  %s", label, Util.length(math.round(distance / 4) * 4)) else label
	if not far then
		s.arrow.Parent = nil
		return
	end
	local forward = way.Unit
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { root.Parent :: Instance }
	params.RespectCanCollide = true
	local over = root.Position + forward * AHEAD
	local hit = workspace:Raycast(over, Vector3.new(0, -12, 0), params)
	local at = if hit then hit.Position else over - Vector3.new(0, 2.8, 0)
	-- It lies on a slope as it does on flat ground, or its front would be in the hill.
	local up = if hit and hit.Normal.Y > 0.7 then hit.Normal else Vector3.yAxis
	local along = (forward - up * forward:Dot(up)).Unit
	at += up * 0.3 + along * math.sin(os.clock() * 4) * 0.8
	s.arrow:PivotTo(CFrame.lookAt(at, at + along, up))
	s.arrow.Parent = workspace
end

local function show(): Shown
	local spot = Instance.new("Attachment")
	spot.Name = "FV_TutorialSpot"
	spot.Parent = workspace.Terrain
	spot.WorldPosition = target

	local gui = Instance.new("BillboardGui")
	gui.Name = "FV_TutorialMarker"
	gui.Adornee = spot
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.ResetOnSpawn = false
	gui.Size = UDim2.fromOffset(560, 190)
	local root = C.frame({ Name = "Root", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromScale(0.5, 1), Size = UDim2.fromScale(1, 1), Parent = gui })
	local scale = Instance.new("UIScale")
	scale.Scale = math.max(C.currentScale, 0.7) -- still readable on a phone
	scale.Parent = root
	local pill = C.woodPill("", { Name = "Label", textSize = 32, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, 14 - HintArrow.IN_WORLD), Parent = root })
	HintArrow.new(HintArrow.IN_WORLD, { Name = "Tip", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromScale(0.5, 1), Parent = root })
	gui.Parent = Context.playerGui
	return {
		gui = gui,
		text = pill:FindFirstChild("Text") :: TextLabel,
		spot = spot,
		arrow = buildArrow(),
		connection = RunService.RenderStepped:Connect(step),
	}
end

function Pointer.set(at: Vector3?, text: string?)
	if not at then
		if shown then
			shown.connection:Disconnect()
			shown.gui:Destroy()
			shown.spot:Destroy()
			shown.arrow:Destroy()
			shown = nil
		end
		return
	end
	local jumped = (at - target).Magnitude > 30 -- somewhere else, not an animal walking
	target = at
	label = text or ""
	if not shown then
		shown = show()
	elseif jumped then
		shown.spot.WorldPosition = at
	end
end

return Pointer
