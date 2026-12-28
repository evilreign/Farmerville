-- Water and feed on screen: a tooltip on troughs, a pill with what is left in the bucket or
-- feed bag in hand, and hiding well and trough prompts that belong to someone else.
--   WaterUI.start(localPlayer)
--   WaterUI.troughText(model) -> (string, boolean)   the text, and whether it works
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local C = require(script.Parent.Components)
local HotbarShown = require(script.Parent.HotbarShown)
local Bubble = require(script.Parent.Bubble)
local Window = require(script.Parent.Window)
local Placement = require(script.Parent.Parent.Build.Placement)
local State = require(script.Parent.Parent.State)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Feed = require(Shared.Config.Feed)
local Water = require(Shared.Config.Water)

local WaterUI = {}

local HOVER_INTERVAL = 0.1
local TAP_SECONDS = 3

local function amount(value: any, capacity: any, word: string): string
	return string.format("%s / %s %s", Util.commas(math.floor((tonumber(value) or 0) + 0.5)), Util.commas(tonumber(capacity) or 0), word)
end

function WaterUI.troughText(model: Instance): (string, boolean)
	if model:GetAttribute("TroughActive") ~= true then
		return Water.INACTIVE_MESSAGE, false
	end
	local names = model:GetAttribute("CantReach")
	if type(names) == "string" and names ~= "" then
		return names .. " can't reach this trough.\nGive it more room, away from walls and the stairs.", false
	end
	local feedCapacity = model:GetAttribute("FeedCapacity")
	if feedCapacity then
		local text = amount(model:GetAttribute("Feed"), feedCapacity, "feed")
		local mix = tostring(model:GetAttribute("FeedMix") or "")
		return if mix == "" then text else text .. "\n" .. mix, true
	end
	return amount(model:GetAttribute("Water"), model:GetAttribute("WaterCapacity"), "water"), true
end

local function troughAt(position: Vector2, isViewportPoint: boolean): Model?
	local ray = Placement.screenRay(position, isViewportPoint)
	local result = ray and Placement.raycast(ray, "select", nil)
	local model = result and Placement.placedModelFrom(result.Instance)
	return if model and (model:GetAttribute("WaterCapacity") or model:GetAttribute("FeedCapacity")) then model else nil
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
		local plot = State.plotModel()
		if not works and not (plot and model:IsDescendantOf(plot)) then
			tip.frame.Visible = false -- what is wrong with a trough is for its owner
			return
		end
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

-- Shows only while the bucket or a bag of feed is in the player's hand.
local function startHandPill(player: Player)
	local _, root = C.screen("FV_Bucket", 12)
	local pill = C.woodPill("", {
		Name = "BucketPill",
		textSize = 18,
		AnchorPoint = Vector2.new(0.5, 1),
		Parent = root,
	})
	local text = pill:FindFirstChild("Text") :: TextLabel
	local function handText(): string?
		local tool = player.Character and player.Character:FindFirstChildOfClass("Tool")
		if not tool then
			return nil
		end
		local capacity = tonumber(player:GetAttribute("BucketCapacity")) or 0
		if tool:GetAttribute("FV_Bucket") and capacity > 0 then
			return "Bucket: " .. amount(player:GetAttribute("BucketWater"), capacity, "water")
		end
		local bag = Feed.BAGS_BY_ID[tool:GetAttribute("FV_FeedBag") :: any]
		return if bag then bag.name .. ": " .. amount(player:GetAttribute("FeedLeft"), bag.units, "feed") else nil
	end
	local function update()
		local now = handText()
		pill.Visible = now ~= nil
		text.Text = now or ""
		pill.Position = UDim2.new(0.5, 0, 1, -math.max(84, HotbarShown.HEIGHT / C.currentScale + 4)) -- above the numbered bar
	end
	for _, name in { "BucketWater", "BucketCapacity", "FeedBag", "FeedLeft" } do
		player:GetAttributeChangedSignal(name):Connect(update)
	end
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
	startHandPill(player)
	hideOthersPrompts(player)
end

return WaterUI
