-- Water on screen: a tooltip on troughs, a pill with the water of the bucket in hand, and
-- hiding well and trough prompts that belong to someone else.
--   WaterUI.start(localPlayer)
--   WaterUI.troughText(model) -> (string, boolean)   the text, and whether it works
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local C = require(script.Parent.Components)
local Bubble = require(script.Parent.Bubble)
local Window = require(script.Parent.Window)
local Placement = require(script.Parent.Parent.Build.Placement)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Water = require(Shared.Config.Water)

local WaterUI = {}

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

local function startTooltip()
	local _, root = C.screen("FV_WaterTip", 28, true)
	local tip = Bubble.create({ Name = "TroughTip", textSize = 16, align = Enum.TextXAlignment.Center, AnchorPoint = Vector2.new(0.5, 1), Visible = false, Parent = root })

	local function show(model: Model?, position: Vector2)
		if not model then
			tip.frame.Visible = false
			return
		end
		local text, works = WaterUI.troughText(model)
		tip.setText(text)
		tip.setKind(if works then "info" else "error")
		local p = position / C.currentScale
		tip.frame.Position = UDim2.fromOffset(p.X, p.Y - 16)
		tip.frame.Visible = true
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
			tip.frame.Visible = false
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

-- Shows only while the bucket is in the player's hand.
local function startBucketPill(player: Player)
	local _, root = C.screen("FV_Bucket", 12)
	local pill = C.woodPill("", {
		Name = "BucketPill",
		textSize = 18,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -84), -- above the hotbar
		Parent = root,
	})
	local text = pill:FindFirstChild("Text") :: TextLabel
	local function inHand(): boolean
		local tool = player.Character and player.Character:FindFirstChildOfClass("Tool")
		return tool ~= nil and tool:GetAttribute("FV_Bucket") ~= nil
	end
	local function update()
		local capacity = tonumber(player:GetAttribute("BucketCapacity")) or 0
		pill.Visible = capacity > 0 and inHand()
		text.Text = "Bucket: " .. amount(player:GetAttribute("BucketWater"), capacity)
	end
	player:GetAttributeChangedSignal("BucketWater"):Connect(update)
	player:GetAttributeChangedSignal("BucketCapacity"):Connect(update)
	-- An equipped tool is a child of the character.
	local function watch(character: Model)
		character.ChildAdded:Connect(update)
		character.ChildRemoved:Connect(update)
		update()
	end
	player.CharacterAdded:Connect(watch)
	if player.Character then
		watch(player.Character)
	end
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
