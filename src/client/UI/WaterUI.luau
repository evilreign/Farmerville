-- Water and feed on screen: the card of the trough you point at (TroughCard.luau), a pill with
-- what is left in the bucket or feed bag in hand, and hiding well and trough prompts that
-- belong to someone else.
--   WaterUI.start(localPlayer)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local CollectionService = game:GetService("CollectionService")
local ProximityPromptService = game:GetService("ProximityPromptService")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local AnimalPanel = require(script.Parent.AnimalPanel)
local C = require(script.Parent.Components)
local HotbarShown = require(script.Parent.HotbarShown)
local PlayerCard = require(script.Parent.PlayerCard)
local TroughCard = require(script.Parent.TroughCard)
local Window = require(script.Parent.Window)
local AnimalPlacer = require(script.Parent.Parent.Build.AnimalPlacer)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local PadAim = require(script.Parent.Parent.Build.PadAim)
local Placement = require(script.Parent.Parent.Build.Placement)
local State = require(script.Parent.Parent.State)
local TouchTap = require(script.Parent.Parent.TouchTap)
local TroughSigns = require(script.Parent.Parent.TroughSigns)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Feed = require(Shared.Config.Feed)
local Water = require(Shared.Config.Water)

local WaterUI = {}

local HOVER_INTERVAL = 0.1
local TAP_SECONDS = 6
local PAD_REACH = 40 -- studs, with a gamepad
local PROMPT = Vector2.new(270, 84) -- pixels: about as big as Roblox draws a prompt with a long name

local function amount(value: any, capacity: any, word: string): string
	return string.format("%s / %s %s", Util.commas(math.floor((tonumber(value) or 0) + 0.5)), Util.commas(tonumber(capacity) or 0), word)
end

local function troughAt(point: Vector2): Model?
	local ray = Placement.screenRay(point, true)
	local result = ray and Placement.raycast(ray, "select", nil)
	local model = result and Placement.placedModelFrom(result.Instance)
	return if model and (model:GetAttribute("WaterCapacity") or model:GetAttribute("FeedCapacity")) then model else nil
end

-- What Roblox's prompts (E, Sell) cover on the screen.
local prompts: { [ProximityPrompt]: boolean } = {}
local function promptBoxes(): { TroughCard.Box }
	local boxes = {}
	local camera = workspace.CurrentCamera
	for prompt in prompts do
		local part = prompt.Parent
		if not camera or not part or not part:IsDescendantOf(workspace) then
			prompts[prompt] = nil
			continue
		end
		local at = if part:IsA("Attachment") then part.WorldPosition elseif part:IsA("PVInstance") then part:GetPivot().Position else nil
		local seen = at and camera:WorldToViewportPoint(at)
		if seen and seen.Z > 0 then
			local middle = Vector2.new(seen.X, seen.Y) + prompt.UIOffset
			table.insert(boxes, { low = middle - PROMPT / 2, high = middle + PROMPT / 2 })
		end
	end
	return boxes
end

-- How far a trough is from the player.
local function gapTo(player: Player, model: Model): number
	local character = player.Character
	return if character then (character:GetPivot().Position - model:GetPivot().Position).Magnitude else math.huge
end

local function startCard(player: Player)
	local _, root = C.screen("FV_TroughCard", 28, true)
	local card = TroughCard.create(root)

	local at = Vector2.zero -- the point that the card is about
	local function place()
		local camera = workspace.CurrentCamera
		if camera and card.holder.Visible then
			card.moveTo(TroughCard.spot(at, card.size(), camera.ViewportSize, promptBoxes()))
		end
	end
	-- Its height follows its text, a moment after that changes.
	card.holder:GetPropertyChangedSignal("AbsoluteSize"):Connect(place)

	local function show(model: Model?, point: Vector2)
		if model and not model:IsDescendantOf(workspace) then
			model = nil
		end
		TroughSigns.setExplained(model)
		if not model then
			card.holder.Visible = false
			return
		end
		local plot = State.plotModel()
		card.show(model, plot ~= nil and model:IsDescendantOf(plot))
		at = point
		place()
	end

	-- While something is being placed, the view has to stay free.
	local function isPlacing(): boolean
		local building = BuildMode.getSession()
		return AnimalPlacer.active or (building ~= nil and (building.mode ~= "select" or PadAim.isOn()))
	end

	-- What the card is for now, and the point of the screen that it stands at.
	local tapped: Model?, tappedAt, tapUntil = nil, Vector2.zero, 0
	local function wanted(): (Model?, Vector2)
		local camera = workspace.CurrentCamera
		if not camera or Window.isOpen() or AnimalPanel.shown() or PlayerCard.shown() or isPlacing() then
			tapUntil = 0
			return nil, Vector2.zero
		end
		if os.clock() < tapUntil then
			return tapped, tappedAt
		end
		if PadAim.isOn() then
			-- A gamepad has no pointer: the trough in the middle of the view, close by.
			local middle = camera.ViewportSize / 2
			local model = TroughSigns.at(middle) or troughAt(middle)
			if model and gapTo(player, model) <= PAD_REACH then
				local pivot = model:GetPivot().Position
				local top = camera:WorldToViewportPoint(pivot + Vector3.new(0, model:GetExtentsSize().Y, 0))
				return model, Vector2.new(top.X, top.Y)
			end
			return nil, middle
		end
		if not UserInputService.MouseEnabled then
			return nil, Vector2.zero
		end
		local mouse = UserInputService:GetMouseLocation()
		return TroughSigns.at(mouse) or troughAt(mouse), mouse
	end

	local acc = 0
	RunService.Heartbeat:Connect(function(dt)
		acc += dt
		if acc < HOVER_INTERVAL then
			return
		end
		acc = 0
		show(wanted())
	end)
	-- No hovering on a touch screen: a tap shows the card for a moment.
	TouchTap.connect(function()
		return not Window.isOpen()
	end, function(point)
		tapped, tappedAt = TroughSigns.at(point) or troughAt(point), point
		tapUntil = if tapped then os.clock() + TAP_SECONDS else 0
	end)
	ProximityPromptService.PromptShown:Connect(function(prompt)
		prompts[prompt] = true
	end)
	ProximityPromptService.PromptHidden:Connect(function(prompt)
		prompts[prompt] = nil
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
	startCard(player)
	startHandPill(player)
	hideOthersPrompts(player)
end

return WaterUI
