-- A red "!" over your own troughs that animals can't get to: one with no room round it,
-- or outside any fence. Pointing at the trough, or tapping it, says why (UI/WaterUI.luau).
--   TroughSigns.start()
--
-- The server decides (FarmAnimalService.checkTroughs) and tags them Water.BLOCKED_TAG.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.UI.Theme)
local C = require(script.Parent.UI.Components)
local Context = require(script.Parent.Context)
local Harvest = require(script.Parent.Harvest)
local Placement = require(script.Parent.Build.Placement)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Water = require(Shared.Config.Water)

local TroughSigns = {}

local SIZE = 2.6 -- studs
local shown: { [Instance]: BillboardGui } = {}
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
	shown[model] = gui
end

local function remove(model: Instance)
	local gui = shown[model]
	if gui then
		gui:Destroy()
		shown[model] = nil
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
	RunService.Heartbeat:Connect(function()
		local lift = Harvest.lift()
		for _, gui in shown do
			gui.SizeOffset = Vector2.new(0, lift)
		end
	end)
end

return TroughSigns
