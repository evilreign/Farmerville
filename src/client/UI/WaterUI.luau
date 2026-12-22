-- Water on screen: a tooltip on troughs, a pill with the bucket's water, and
-- hiding well and trough prompts that belong to someone else.
--   WaterUI.start(localPlayer)
--   WaterUI.troughText(model) -> (string, boolean)   the text, and whether it works
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)
local Placement = require(script.Parent.Parent.Build.Placement)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Water = require(Shared.Config.Water)

local WaterUI = {}
local Colors = Theme.Colors

local HOVER_INTERVAL = 0.1
local TAP_SECONDS = 3

local function amount(value: any, capacity: any): string
	return string.format("%s / %s water", Util.commas(math.floor((tonumber(value) or 0) + 0.5)), Util.commas(tonumber(capacity) or 0))
end

function WaterUI.troughText(model: Instance): (string, boolean)
	if model:GetAttribute("TroughActive") ~= true then
		return Water.INACTIVE_MESSAGE, false
	end
	return amount(model:GetAttribute("Water"), model:GetAttribute("WaterCapacity")), true
end

local function troughAt(position: Vector2, isViewportPoint: boolean): Model?
	local ray = Placement.screenRay(position, isViewportPoint)
	local result = ray and Placement.raycast(ray, "select", nil)
	local model = result and Placement.placedModelFrom(result.Instance)
	return if model and model:GetAttribute("WaterCapacity") then model else nil
end

local function setPill(pill: Frame, text: string, bg: Color3, fg: Color3, border: Color3)
	local label = pill:FindFirstChild("Text") :: TextLabel
	label.Text = text
	label.TextColor3 = fg
	pill.BackgroundColor3 = bg
	local stroke = pill:FindFirstChildOfClass("UIStroke")
	if stroke then
		stroke.Color = border
	end
end

local function startTooltip()
	local _, root = C.screen("FV_WaterTip", 28, true)
	local tip = C.pill("", Colors.skySoft, Colors.skyDeep, { Name = "TroughTip", textSize = 16, stroke = Colors.sky, AnchorPoint = Vector2.new(0.5, 1), Parent = root })
	tip.Visible = false

	local function show(model: Model?, position: Vector2)
		if not model then
			tip.Visible = false
			return
		end
		local text, works = WaterUI.troughText(model)
		if works then
			setPill(tip, text, Colors.skySoft, Colors.skyDeep, Colors.sky)
		else
			setPill(tip, text, Colors.coralSoft, Colors.coralDeep, Colors.coral)
		end
		local p = position / C.currentScale
		tip.Position = UDim2.fromOffset(p.X, p.Y - 16)
		tip.Visible = true
	end

	local tapUntil = 0
	local acc = 0
	RunService.Heartbeat:Connect(function(dt)
		acc += dt
		if acc < HOVER_INTERVAL then
			return
		end
		acc = 0
		if os.clock() < tapUntil then
			return
		end
		if not UserInputService.MouseEnabled or Window.isOpen() then
			tip.Visible = false
			return
		end
		local mouse = UserInputService:GetMouseLocation()
		show(troughAt(mouse, true), mouse)
	end)
	-- No hovering on a touch screen: a tap shows the same text for a moment.
	UserInputService.TouchTapInWorld:Connect(function(position, processedByUI)
		if processedByUI then
			return
		end
		local model = troughAt(position, false)
		tapUntil = if model then os.clock() + TAP_SECONDS else 0
		show(model, position + Placement.guiInset())
	end)
end

local function startBucketPill(player: Player)
	local _, root = C.screen("FV_Bucket", 12)
	local pill = C.pill("", Colors.skySoft, Colors.skyDeep, {
		Name = "BucketPill",
		textSize = 18,
		stroke = Colors.sky,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -84), -- above the hotbar
		Parent = root,
	})
	local function update()
		local capacity = tonumber(player:GetAttribute("BucketCapacity")) or 0
		pill.Visible = capacity > 0
		setPill(pill, "Bucket: " .. amount(player:GetAttribute("BucketWater"), capacity), Colors.skySoft, Colors.skyDeep, Colors.sky)
	end
	player:GetAttributeChangedSignal("BucketWater"):Connect(update)
	player:GetAttributeChangedSignal("BucketCapacity"):Connect(update)
	update()
end

-- Wells and troughs only answer to their owner. The server never changes a
-- prompt's reach, so setting it to 0 here hides it for good.
local function hideOthersPrompts(player: Player)
	local function check(prompt: Instance)
		if prompt:IsA("ProximityPrompt") and prompt:GetAttribute("OwnerUserId") ~= player.UserId then
			prompt.MaxActivationDistance = 0
		end
	end
	CollectionService:GetInstanceAddedSignal(Water.PROMPT_TAG):Connect(check)
	for _, prompt in CollectionService:GetTagged(Water.PROMPT_TAG) do
		check(prompt)
	end
end

function WaterUI.start(player: Player)
	startTooltip()
	startBucketPill(player)
	hideOthersPrompts(player)
end

return WaterUI
