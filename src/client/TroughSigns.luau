-- A red "!" over your own troughs that animals can't get to: one with no room round it,
-- or outside any fence. Close by, the nearest one says why in a few words. Pointing at the
-- sign or the trough, or tapping it, shows the trough's card with what to do (UI/WaterUI.luau).
--   TroughSigns.start()
--   TroughSigns.at(point) -> Model?       the trough whose sign is at that viewport point
--   TroughSigns.setExplained(model?)      its card is up, so the sign needs no words
--
-- The server decides (FarmAnimalService.checkTroughs) and tags them Water.BLOCKED_TAG.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.UI.Theme)
local C = require(script.Parent.UI.Components)
local TroughCard = require(script.Parent.UI.TroughCard)
local Context = require(script.Parent.Context)
local Harvest = require(script.Parent.Harvest)
local Placement = require(script.Parent.Build.Placement)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Water = require(Shared.Config.Water)

local TroughSigns = {}

local SIZE = 2.6 -- studs
local WORDS_REACH = 45 -- studs from the player
local WORDS_INTERVAL = 0.2
type Sign = { gui: BillboardGui, root: BasePart, words: BillboardGui, pill: Frame }
local shown: { [Instance]: Sign } = {}
local explained: Instance? = nil
local started = false

local function isMine(model: Instance): boolean
	local _, plot = Placement.placedModelFrom(model)
	return plot ~= nil and plot:GetAttribute("OwnerUserId") == Players.LocalPlayer.UserId
end

local function add(model: Instance)
	if shown[model] or not model:IsA("Model") or not Context.playerGui or not isMine(model) then
		return
	end
	local root = model.PrimaryPart or model:WaitForChild("Root", 5)
	if not root or not root:IsA("BasePart") or shown[model] or not model:HasTag(Water.BLOCKED_TAG) then
		return
	end
	local gui = Instance.new("BillboardGui")
	gui.Name = "FV_TroughSign"
	gui.Adornee = root
	gui.Size = UDim2.fromScale(SIZE, SIZE)
	gui.StudsOffsetWorldSpace = Vector3.new(0, root.Size.Y / 2 + SIZE * 0.7, 0)
	gui.MaxDistance = Harvest.SIGN_DISTANCE
	gui.AlwaysOnTop = true -- seen through the barn's walls
	gui.LightInfluence = 0
	gui.ResetOnSpawn = false
	local disc = Harvest.disc(gui, Theme.Colors.coral)
	C.label({
		Name = "Mark",
		Text = "!",
		TextScaled = true,
		FontFace = Theme.Fonts.headingHeavy,
		TextColor3 = Theme.Colors.coralDark,
		TextXAlignment = Enum.TextXAlignment.Center,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(0.7, 0.7),
		ZIndex = 3,
		Parent = disc,
	})
	gui.Parent = Context.playerGui

	-- Its bottom edge sits just over the disc. As big on the screen from near and far.
	local words = Instance.new("BillboardGui")
	words.Name = "FV_TroughWords"
	words.Adornee = root
	words.Size = UDim2.fromOffset(400, 60)
	words.SizeOffset = Vector2.new(0, 0.5)
	words.StudsOffsetWorldSpace = gui.StudsOffsetWorldSpace + Vector3.new(0, SIZE * 0.65, 0)
	words.AlwaysOnTop = true
	words.LightInfluence = 0
	words.ResetOnSpawn = false
	words.Enabled = false
	local pill = C.woodPill("", {
		Name = "Words",
		textSize = 17,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -4),
		Parent = words,
	})
	Theme.paintSign(pill, "woodOff")
	local scale = Instance.new("UIScale")
	scale.Scale = math.max(C.currentScale, 0.8)
	scale.Parent = pill
	words.Parent = Context.playerGui
	shown[model] = { gui = gui, root = root, words = words, pill = pill }
end

local function remove(model: Instance)
	local sign = shown[model]
	if sign then
		sign.gui:Destroy()
		sign.words:Destroy()
		shown[model] = nil
	end
end

function TroughSigns.at(point: Vector2): Model?
	local camera = workspace.CurrentCamera
	if not camera then
		return nil
	end
	local focal = camera.ViewportSize.Y / 2 / math.tan(math.rad(camera.FieldOfView / 2)) -- pixels per stud, one stud away
	local best: Model?, nearest = nil, Harvest.SIGN_DISTANCE
	for model, sign in shown do
		local middle = sign.root.Position + sign.gui.StudsOffsetWorldSpace
		local seen = camera:WorldToViewportPoint(middle)
		if seen.Z > 0 and seen.Z < nearest and (Vector2.new(seen.X, seen.Y) - point).Magnitude <= SIZE / 2 * focal / seen.Z then
			best, nearest = model :: Model, seen.Z
		end
	end
	return best
end

-- Words over the nearest sign only: troughs often stand side by side.
local function updateWords()
	local character = Players.LocalPlayer.Character
	local at = if character then character:GetPivot().Position else nil
	local best: Instance?, nearest = nil, WORDS_REACH
	for model, sign in shown do
		local gap = if at then (sign.root.Position - at).Magnitude else math.huge
		if gap < nearest then
			best, nearest = model, gap
		end
	end
	for model, sign in shown do
		local problem = if model == best and model ~= explained then TroughCard.problem(model) else nil
		sign.words.Enabled = problem ~= nil
		if problem then
			(sign.pill:FindFirstChild("Text") :: TextLabel).Text = problem.title
		end
	end
end

function TroughSigns.setExplained(model: Instance?)
	if model ~= explained then
		explained = model
		updateWords()
	end
end

function TroughSigns.start()
	if started then
		return
	end
	started = true
	CollectionService:GetInstanceAddedSignal(Water.BLOCKED_TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(Water.BLOCKED_TAG):Connect(remove)
	for _, model in CollectionService:GetTagged(Water.BLOCKED_TAG) do
		task.spawn(add, model)
	end
	local sinceWords = 0
	RunService.Heartbeat:Connect(function(dt)
		local lift = Harvest.lift()
		for _, sign in shown do
			sign.gui.SizeOffset = Vector2.new(0, lift)
		end
		sinceWords += dt
		if sinceWords >= WORDS_INTERVAL then
			sinceWords = 0
			updateWords()
		end
	end)
end

return TroughSigns
