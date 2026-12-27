-- Collecting what your animals have grown (Shared/Config/Goods.luau).
--   Harvest.start()
--   Harvest.isReady(model) -> boolean
--   Harvest.collect(model) -> boolean   asks the server, then shows what came out
--   Harvest.disc(parent, color) -> Frame   the round bubble, also used by NeedBubbles
--   Harvest.lift() -> number            how far the bubbles have bobbed up right now
--
-- An animal of yours that is ready has a picture of its good bobbing over it
-- and a prompt (E). While you can reach it, a gate next to you hides its own E. What comes out pops up and flies to you. From a big, huge,
-- gigantic, gold or diamond animal the prize wheel (UI/PrizeWheel.luau) turns for it first. Such a good stays in the air a moment, in a column of
-- light, with its name across the screen. So does everything from a gold or
-- diamond animal, in that colour.
local CollectionService = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.UI.Theme)
local C = require(script.Parent.UI.Components)
local AnimalCard = require(script.Parent.UI.AnimalCard)
local Notifications = require(script.Parent.UI.Notifications)
local PrizeWheel = require(script.Parent.UI.PrizeWheel)
local Viewport = require(script.Parent.UI.Viewport)
local Context = require(script.Parent.Context)
local Net = require(script.Parent.Net)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared.AnimalInfo)
local BarnGate = require(Shared.BarnGate)
local Finishes = require(Shared.Config.Finishes)
local Goods = require(Shared.Config.Goods)
local Riding = require(Shared.Riding)
local Good = require(Shared.Models.Good)

local Harvest = {}

local CHECK_SECONDS = 0.4
Harvest.SIGN_SIZE = 3 -- studs
Harvest.SIGN_DISTANCE = 140
local FLY_SECONDS = 0.45

-- How the moment looks for each size and finish: how long it stays up, how many
-- sparks, and how far the camera leans in. With both, the bigger numbers count.
type Moment = { hang: number, sparks: number, zoom: number }
local MOMENTS: { [string]: Moment } = {
	Big = { hang = 1.3, sparks = 40, zoom = 5 },
	Huge = { hang = 1.7, sparks = 80, zoom = 9 },
	Gigantic = { hang = 2.2, sparks = 150, zoom = 14 },
	Gold = { hang = 1.5, sparks = 90, zoom = 6 },
	Diamond = { hang = 2.2, sparks = 160, zoom = 11 },
}
local PLAIN = { hang = 0.35, sparks = 8, zoom = 0 }

type Sign = { gui: BillboardGui, prompt: ProximityPrompt }
local signs: { [Model]: Sign } = {}
local busy: { [Model]: boolean } = {}
local started = false

function Harvest.isReady(model: Model): boolean
	local variant = model:GetAttribute("Variant")
	if type(variant) ~= "string" or model:GetAttribute("Loose") == true or model:GetAttribute("OwnerUserId") ~= Players.LocalPlayer.UserId then
		return false
	end
	local info = AnimalInfo.derive(variant, 1)
	return info.product ~= nil and (tonumber(model:GetAttribute("Grow")) or 0) >= info.growSeconds
end

---------------------------------------------------------------------------
-- The moment something comes out
---------------------------------------------------------------------------
local function glowPart(color: Color3, size: Vector3, at: CFrame, transparency: number): Part
	local part = Instance.new("Part")
	part.Name = "FV_HarvestLight"
	part.Shape = Enum.PartType.Cylinder
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Transparency = transparency
	part.Anchored = true
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	part.CastShadow = false
	part.Size = size
	part.CFrame = at * CFrame.Angles(0, 0, math.rad(90)) -- a cylinder's length is its X axis
	part.Parent = workspace
	return part
end

local function sparkle(at: Vector3, color: Color3, count: number, reach: number)
	local holder = Instance.new("Attachment")
	holder.Name = "FV_HarvestSparks"
	holder.Position = at -- the terrain sits at the origin
	holder.Parent = workspace.Terrain
	local sparks = Instance.new("ParticleEmitter")
	sparks.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparks.Color = ColorSequence.new(color, Color3.new(1, 1, 1))
	sparks.LightEmission = 0.8
	sparks.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.7 * reach), NumberSequenceKeypoint.new(1, 0) })
	sparks.Lifetime = NumberRange.new(0.5, 1.1)
	sparks.Speed = NumberRange.new(7 * reach, 15 * reach)
	sparks.SpreadAngle = Vector2.new(180, 180)
	sparks.Acceleration = Vector3.new(0, -14, 0)
	sparks.Drag = 2
	sparks.Enabled = false
	sparks.Parent = holder
	sparks:Emit(count)
	Debris:AddItem(holder, 1.6)
end

local function momentFor(class: string?, finish: string?): Moment
	local a = if class then MOMENTS[class] else PLAIN
	local b = if finish then MOMENTS[finish] else PLAIN
	return { hang = math.max(a.hang, b.hang), sparks = math.max(a.sparks, b.sparks), zoom = math.max(a.zoom, b.zoom) }
end

-- "BIG!", "GOLD!" or "BIG GOLD!" over the good's name. A new one takes the place
-- of the last, as gold and diamond ones can come in quick succession.
local lastBanner: Instance? = nil
local function banner(good: any, class: string?, finish: string?, color: Color3, hang: number)
	if lastBanner then
		lastBanner:Destroy()
	end
	local gui, root = C.screen("FV_Harvest", 30)
	lastBanner = gui
	local group = Instance.new("CanvasGroup")
	group.Name = "Banner"
	group.BackgroundTransparency = 1
	group.AnchorPoint = Vector2.new(0.5, 0.5)
	group.Position = UDim2.fromScale(0.5, 0.24)
	group.Size = UDim2.fromOffset(760, 180)
	group.Parent = root
	local scale = Instance.new("UIScale")
	scale.Scale = 2.2 -- slams down on to the screen
	scale.Parent = group
	local function words(text: string, size: number, y: number, color: Color3)
		local label = C.label({
			Text = text,
			FontFace = Theme.Fonts.headingHeavy,
			TextSize = size,
			TextColor3 = color,
			TextXAlignment = Enum.TextXAlignment.Center,
			TextWrapped = false,
			Position = UDim2.fromOffset(0, y),
			Size = UDim2.new(1, 0, 0, size + 14),
			Parent = group,
		})
		Theme.textStroke(label, Theme.Colors.ink, 4, 0)
	end
	local title = (if class then class .. " " else "") .. (finish or "")
	local both = class ~= nil and finish ~= nil -- twice as long
	words(string.upper(string.match(title, "^(.-)%s*$") :: string) .. "!", if both then 60 else 84, if both then 16 else 0, Theme.tint(color, 0.35))
	words(good.name, 42, 106, Color3.new(1, 1, 1))
	Theme.tween(scale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
	task.delay(hang + 0.5, function()
		Theme.tween(group, 0.35, { GroupTransparency = 1 })
	end)
	Debris:AddItem(gui, hang + 1)
end

-- The camera leans in and back out. One at a time, so it always ends where it began.
local zooming = false
local function punch(degrees: number, hang: number)
	local camera = workspace.CurrentCamera
	if zooming or degrees <= 0 or not camera or camera.CameraType ~= Enum.CameraType.Custom then
		return
	end
	zooming = true
	local before = camera.FieldOfView
	Theme.tween(camera, 0.22, { FieldOfView = before - degrees }, Enum.EasingStyle.Back)
	task.delay(hang, function()
		Theme.tween(camera, 0.4, { FieldOfView = before }).Completed:Wait()
		zooming = false
	end)
end

local function rootPart(): BasePart?
	local character = Context.player and Context.player.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

-- `from` is the top of the animal's back.
local function show(from: Vector3, key: string)
	local good, class, finishId = Goods.parse(key)
	if not good then
		return
	end
	local finish = Finishes.get(finishId)
	local special = class ~= nil or finish ~= nil
	local moment = momentFor(class, finishId)
	local color = if finish then finish.color elseif class then AnimalCard.CLASS_COLORS[class][1] else good.color
	local model = Good.build(key)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanQuery = false
			d.CanTouch = false
			d.CastShadow = false
		end
	end
	local full = model:GetScale()
	local _, size = model:GetBoundingBox()
	local top = from + Vector3.new(0, 1.2 + size.Y * 0.25, 0)
	model:ScaleTo(full * 0.05)
	model:PivotTo(CFrame.new(from))
	model.Parent = workspace

	sparkle(top, color, moment.sparks, if class then Good.SCALE[class] elseif finish then 1.3 else 0.7)
	if special then
		banner(good, class, finishId, color, moment.hang)
		punch(moment.zoom, moment.hang)
		local width = size.Magnitude * 1.1
		local beam = glowPart(color, Vector3.new(70, width, width), CFrame.new(from + Vector3.new(0, 34, 0)), 0.5)
		Theme.tween(beam, moment.hang + 0.5, { Size = Vector3.new(70, 0.2, 0.2), Transparency = 1 }, Enum.EasingStyle.Quart)
		Debris:AddItem(beam, moment.hang + 0.6)
		local ring = glowPart(color, Vector3.new(0.15, 1, 1), CFrame.new(from), 0.3)
		Theme.tween(ring, 0.7, { Size = Vector3.new(0.05, width * 5, width * 5), Transparency = 1 }, Enum.EasingStyle.Quart)
		Debris:AddItem(ring, 0.8)
	end

	-- Up with a bounce, a slow turn, then over to the player.
	local t, rise = 0, 0.35
	while t < rise + moment.hang + FLY_SECONDS do
		t += RunService.Heartbeat:Wait()
		local up = math.min(t / rise, 1)
		local bounce = 1 + 2.7 * (up - 1) ^ 3 + 1.7 * (up - 1) ^ 2
		local fly = math.clamp((t - rise - moment.hang) / FLY_SECONDS, 0, 1)
		local at = from:Lerp(top, bounce)
		local root = rootPart()
		if fly > 0 and root then
			at = at:Lerp(root.Position, fly * fly)
		end
		model:ScaleTo(math.max(0.05, bounce * (1 - 0.85 * fly * fly)) * full)
		model:PivotTo(CFrame.new(at) * CFrame.Angles(0, t * (if special then 4 else 3), 0))
	end
	model:Destroy()
	local root = rootPart()
	if root then
		sparkle(root.Position, color, 6, 0.5)
	end
	Notifications.show("+1 " .. Goods.label(key), "success")
end

---------------------------------------------------------------------------
-- The sign over an animal that is ready, and asking for its good
---------------------------------------------------------------------------
local function removeSign(model: Model)
	local sign = signs[model]
	if sign then
		signs[model] = nil
		sign.gui:Destroy()
		sign.prompt:Destroy()
	end
end

local function backOf(model: Model): Vector3
	local box, size = model:GetBoundingBox()
	return box.Position + Vector3.new(0, size.Y * 0.4, 0)
end

function Harvest.collect(model: Model): boolean
	if busy[model] then
		return false
	end
	busy[model] = true
	local from = backOf(model)
	local result = Net.call("CollectGood", { uid = model:GetAttribute("AnimalUid") })
	busy[model] = nil
	if not result.ok then
		return false
	end
	removeSign(model)
	task.spawn(function()
		if result.class or result.finish then
			sparkle(from, Color3.new(1, 1, 1), 10, 1)
			PrizeWheel.spin(result.key, result.class, result.finish)
			if model.Parent then
				from = backOf(model) -- it may have walked on meanwhile
			end
		end
		show(from, result.key)
	end)
	return true
end

function Harvest.disc(parent: Instance, color: Color3): Frame
	local disc = C.frame({ Name = "Disc", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 0, BackgroundColor3 = Theme.Colors.card, Parent = parent })
	Theme.corner(disc, 999)
	local rim = C.frame({ Name = "Rim", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.88, 0.88), BackgroundTransparency = 0, BackgroundColor3 = Theme.tint(color, 0.35), Parent = disc })
	Theme.corner(rim, 999)
	return disc
end

function Harvest.lift(): number
	return math.sin(os.clock() * 2.6) * 0.06
end

local function addSign(model: Model, part: BasePart)
	local good = Goods.forSpecies(AnimalInfo.speciesOf(model:GetAttribute("Variant") :: string))
	local gui = Context.playerGui
	if not good or not gui then
		return
	end
	local finish = Finishes.get(model:GetAttribute("Finish"))
	local key = good.id -- what it gives for sure: the wheel decides the size and finish
	local _, size = model:GetBoundingBox()
	local board = Instance.new("BillboardGui")
	board.Name = "FV_ReadySign"
	board.Adornee = part
	board.Size = UDim2.fromScale(Harvest.SIGN_SIZE, Harvest.SIGN_SIZE)
	board.StudsOffsetWorldSpace = Vector3.new(0, size.Y / 2 + Harvest.SIGN_SIZE * 0.6, 0)
	board.MaxDistance = Harvest.SIGN_DISTANCE
	board.LightInfluence = 0
	board.ResetOnSpawn = false
	board.Parent = gui
	local disc = Harvest.disc(board, if finish then finish.color else good.color)
	Viewport.create(disc, function()
		return Good.build(key)
	end, { group = "harvest", spin = false, yaw = 24, pitch = 14, zoom = 1.15, ZIndex = 3 })

	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "HarvestPrompt"
	prompt.ObjectText = tostring(model:GetAttribute("AnimalName") or "")
	prompt.ActionText = "Collect " .. Goods.label(key)
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = 7 + size.Magnitude / 2
	prompt.Triggered:Connect(function()
		Harvest.collect(model)
	end)
	prompt.Parent = part
	signs[model] = { gui = board, prompt = prompt }
end

-- Two prompts on E near each other: Roblox shows the nearest one, so by a barn
-- door the gate would open instead. Collecting goes first, and the gate's prompt
-- is back as soon as nothing here is ready. Only on this client: the gate itself
-- is the same for everyone.
local hiddenGates: { [ProximityPrompt]: boolean } = {}
local function yieldGates()
	local root = rootPart()
	local canCollect = false
	for model, sign in signs do
		local part = sign.prompt.Parent
		if root and not busy[model] and part and part:IsA("BasePart") then
			-- Half a stud less, so the gate never hides before this one shows.
			canCollect = canCollect or (part.Position - root.Position).Magnitude < sign.prompt.MaxActivationDistance - 0.5
		end
	end
	if canCollect then
		for _, gate in CollectionService:GetTagged(BarnGate.TAG) do
			local prompt = gate:FindFirstChildWhichIsA("ProximityPrompt", true)
			if prompt and prompt.Enabled then
				prompt.Enabled = false
				hiddenGates[prompt] = true
			end
		end
	else
		for prompt in hiddenGates do
			local gate = prompt:FindFirstAncestor(BarnGate.MODEL_NAME)
			prompt.Enabled = not (gate and gate:GetAttribute(BarnGate.HELD))
		end
		table.clear(hiddenGates)
	end
end

-- Its rider sits where the sign would be. The animal's panel still collects.
local function wantsSign(model: Model): boolean
	return Harvest.isReady(model) and not model:GetAttribute(Riding.RIDER)
end

local function check()
	local folder = workspace:FindFirstChild("FarmAnimals")
	for model in signs do
		if model.Parent ~= folder or not wantsSign(model) then
			removeSign(model)
		end
	end
	if not folder then
		return
	end
	for _, model in folder:GetChildren() do
		if model:IsA("Model") and not signs[model] and not busy[model] and wantsSign(model) then
			local part = model.PrimaryPart or model:FindFirstChildWhichIsA("BasePart", true)
			if part then
				addSign(model, part)
			end
		end
	end
end

function Harvest.start()
	if started then
		return
	end
	started = true
	task.spawn(function()
		while true do
			check()
			for _ = 1, 4 do
				yieldGates()
				task.wait(CHECK_SECONDS / 4)
			end
		end
	end)
	RunService.Heartbeat:Connect(function()
		local lift = Harvest.lift()
		for _, sign in signs do
			sign.gui.SizeOffset = Vector2.new(0, lift)
		end
	end)
end

return Harvest
