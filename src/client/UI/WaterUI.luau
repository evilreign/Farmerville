-- Water and feed on screen: the card of the trough you point at (TroughCard.luau), a pill with
-- what is left in the bucket or feed bag in hand, and which well and trough
-- prompts this player gets: all their own, and the one to help with at others' water troughs.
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

local HOVER_INTERVAL = 0.05
local LINGER = 0.25 -- seconds the card stays when the pointer slips off the trough
local LAYERS = 6 -- fences in front of a trough that the pointer looks past
local TAP_SECONDS = 6
local PAD_REACH = 40 -- studs, with a gamepad
local HELP_INTERVAL = 0.25
local PROMPT = Vector2.new(270, 84) -- pixels: about as big as Roblox draws a prompt with a long name

local function amount(value: any, capacity: any, word: string): string
	return string.format("%s / %s %s", Util.commas(math.floor((tonumber(value) or 0) + 0.5)), Util.commas(tonumber(capacity) or 0), word)
end

-- Past the fences: a trough stands in a pen, and the pointer goes over its rails all the time.
local function troughAt(point: Vector2): Model?
	local ray = Placement.screenRay(point, true)
	local past: { Instance } = {}
	for _ = 1, if ray then LAYERS else 0 do
		local result = Placement.raycast(ray :: Ray, "select", past)
		local model = result and Placement.placedModelFrom(result.Instance)
		if not model then
			return nil
		elseif model:GetAttribute("WaterCapacity") or model:GetAttribute("FeedCapacity") then
			return model
		elseif not Placement.isFence(model) then
			return nil
		end
		table.insert(past, model)
	end
	return nil
end

-- What a trough covers on the screen. By the size in the config: what is in it moves.
local function boxOf(model: Model, camera: Camera): TroughCard.Box
	local id = tostring(model:GetAttribute("ItemId"))
	local info = Water.TROUGHS_BY_ID[id] or Feed.TROUGHS_BY_ID[id]
	local size = if info then info.size else Vector3.one
	local pivot, screen = model:GetPivot(), camera.ViewportSize
	local low, high = screen, Vector2.zero
	for x = -0.5, 0.5 do
		for z = -0.5, 0.5 do
			for y = 0, 1 do
				local seen = camera:WorldToViewportPoint(pivot * (size * Vector3.new(x, y, z)))
				if seen.Z <= 0 then
					return { low = Vector2.zero, high = screen } -- right at the camera
				end
				local at = Vector2.new(math.clamp(seen.X, 0, screen.X), math.clamp(seen.Y, 0, screen.Y))
				low, high = low:Min(at), high:Max(at)
			end
		end
	end
	return { low = low, high = high }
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

	local keeper = TroughCard.keeper()

	-- It stands at the trough, not at the pointer, and follows it every frame.
	local current: Model? = nil
	local function place(dt: number)
		local camera = workspace.CurrentCamera
		if camera and current and card.holder.Visible then
			card.moveTo(keeper.step(boxOf(current, camera), card.size(), camera.ViewportSize, promptBoxes(), dt))
		end
	end
	-- Its height follows its text, a moment after that changes.
	card.holder:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		place(0)
	end)
	RunService:BindToRenderStep("FV_TroughCard", Enum.RenderPriority.Camera.Value + 1, place)

	local function show(model: Model?)
		TroughSigns.setExplained(model)
		local new = model ~= current
		current = model
		if not model then
			card.holder.Visible = false
			return
		end
		local plot = State.plotModel()
		card.show(model, plot ~= nil and model:IsDescendantOf(plot))
		if new then
			keeper.reset()
			place(0)
		end
	end

	-- While something is being placed, the view has to stay free.
	local function isPlacing(): boolean
		local building = BuildMode.getSession()
		return AnimalPlacer.active or (building ~= nil and (building.mode ~= "select" or PadAim.isOn()))
	end

	-- What is pointed at. The second value: nothing may show now, so don't linger either.
	local tapped: Model?, tapUntil = nil, 0
	local function wanted(): (Model?, boolean)
		local camera = workspace.CurrentCamera
		if not camera or Window.isOpen() or AnimalPanel.shown() or PlayerCard.shown() or isPlacing() then
			tapUntil = 0
			return nil, true
		end
		if os.clock() < tapUntil then
			return tapped, false
		end
		if PadAim.isOn() then
			-- A gamepad has no pointer: the trough in the middle of the view, close by.
			local middle = camera.ViewportSize / 2
			local model = TroughSigns.at(middle) or troughAt(middle)
			return if model and gapTo(player, model) <= PAD_REACH then model else nil, false
		end
		if not UserInputService.MouseEnabled then
			return nil, true
		end
		local mouse = UserInputService:GetMouseLocation()
		return TroughSigns.at(mouse) or troughAt(mouse), false
	end

	local acc, lost = 0, 0
	RunService.Heartbeat:Connect(function(dt)
		acc += dt
		if acc < HOVER_INTERVAL then
			return
		end
		local model, now = wanted()
		lost = if model then 0 else lost + acc
		acc = 0
		if not model and not now and lost < LINGER then
			model = current
		end
		show(if model and model:IsDescendantOf(workspace) then model else nil)
	end)
	-- No hovering on a touch screen: a tap shows the card for a moment.
	TouchTap.connect(function()
		return not Window.isOpen()
	end, function(point)
		tapped = TroughSigns.at(point) or troughAt(point)
		lost = LINGER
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

-- A prompt to help with shows while there is room in the trough, and its ring takes as long as
-- the water in this player's bucket needs. An empty bucket only comes out. The server leaves all that alone.
local function setHelp(player: Player, prompt: ProximityPrompt)
	local model = prompt:FindFirstAncestorWhichIsA("Model")
	local inBucket = tonumber(player:GetAttribute("BucketWater")) or 0
	local room = if model then (tonumber(model:GetAttribute("WaterCapacity")) or 0) - (tonumber(model:GetAttribute("Water")) or 0) else 0
	local shows = room > 0 and (model :: Model):GetAttribute("TroughActive") == true
	if shows then
		prompt.ActionText = Water.pourText(inBucket)
		prompt.HoldDuration = Water.pourSeconds(Water.BUCKETS[State.current.upgrades.bucket], inBucket, room)
	end
	prompt.Enabled = shows
end

-- Wells and food troughs only answer to their owner, and a water trough has one prompt for its
-- owner and one for everyone else. The server never changes a prompt's reach, so setting it to
-- 0 here hides it for good.
local function sortPrompts(player: Player)
	local helps: { [ProximityPrompt]: boolean } = {}
	local function check(prompt: Instance)
		if not prompt:IsA("ProximityPrompt") then
			return
		end
		local mine, forHelpers = prompt:GetAttribute("OwnerUserId") == player.UserId, prompt:GetAttribute(Water.HELPS) == true
		if mine == forHelpers then
			prompt.MaxActivationDistance = 0
		elseif forHelpers then
			helps[prompt] = true
			setHelp(player, prompt)
		end
	end
	CollectionService:GetInstanceAddedSignal(Water.PROMPT_TAG):Connect(check)
	CollectionService:GetInstanceRemovedSignal(Water.PROMPT_TAG):Connect(function(prompt)
		helps[prompt] = nil
	end)
	-- Changing a prompt breaks off its hold, so nothing changes during one.
	local held: ProximityPrompt? = nil
	ProximityPromptService.PromptButtonHoldBegan:Connect(function(prompt)
		held = prompt
	end)
	ProximityPromptService.PromptButtonHoldEnded:Connect(function()
		held = nil
	end)
	local since = 0
	RunService.Heartbeat:Connect(function(dt)
		since += dt
		if since < HELP_INTERVAL then
			return
		end
		since = 0
		for prompt in helps do
			if prompt ~= held then
				setHelp(player, prompt)
			end
		end
	end)
	for _, prompt in CollectionService:GetTagged(Water.PROMPT_TAG) do
		check(prompt)
	end
end

function WaterUI.start(player: Player)
	startCard(player)
	startHandPill(player)
	sortPrompts(player)
end

return WaterUI
