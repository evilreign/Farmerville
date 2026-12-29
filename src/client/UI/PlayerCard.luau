-- The card of another player: click or tap them for their name, Speed and Strength, and a button
-- to ask them for a trade (docs/TRADING.md). On a gamepad, D-pad up beside them opens it.
--   PlayerCard.start(player, free, opening)   free(): nothing else has the screen or the clicks;
--                                             opening(): put away what else is up for a click
--   PlayerCard.show(other) / PlayerCard.hide()
--   PlayerCard.shown() -> Player?   the one it is open for
--
-- Speed and Strength are attributes of the player, which the server keeps up to date (LevelService).
-- The card goes when they leave, get far away, or something else takes the screen.
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local MorningBonus = require(script.Parent.MorningBonus)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local TradeUI = require(script.Parent.TradeUI)
local Window = require(script.Parent.Window)
local PadAim = require(script.Parent.Parent.Build.PadAim)
local Maid = require(script.Parent.Parent.Maid)
local Util = require(script.Parent.Parent.Util)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)

local PlayerCard = {}
PlayerCard.PROMPT = "PlayerCardPrompt" -- the name of the gamepad's prompt
local Colors = Theme.Colors
local Fonts = Theme.Fonts
local CENTER = Enum.TextXAlignment.Center

local WIDTH = 356
local FACE = 112
local REFRESH = 0.25
-- Studs. Both of you may be running, so it stays longer than an animal's panel does.
local CLOSE_DISTANCE, WALK_OFF = 120, 60
local PROMPT_DISTANCE = 12 -- the gamepad's prompt
local PAD_ACTION = "FV_PlayerCard"

local localPlayer: any = nil
local isFree: () -> boolean = function()
	return true
end
local onOpening: () -> () = function() end
local root: Frame? = nil
local current: { maid: any, other: any }? = nil

function PlayerCard.shown(): any
	return current and current.other
end

function PlayerCard.hide()
	if current then
		local c = current
		current = nil
		c.maid:clean()
	end
end

-- Studs between the two of you, or nil while one has no character.
local function gapTo(other: any): number?
	local mine = localPlayer and localPlayer.Character and localPlayer.Character:FindFirstChild("HumanoidRootPart")
	local theirs = other.Character and other.Character:FindFirstChild("HumanoidRootPart")
	return if mine and theirs then (mine.Position - theirs.Position).Magnitude else nil
end

-- A plank with an icon, the name of a stat and its number.
local function stat(parent: Instance, name: string, picture: any, emoji: string, order: number): TextLabel
	local plank = C.frame({ Name = name, Size = UDim2.new(1, 0, 0, 52), LayoutOrder = order, Parent = parent })
	Theme.woodSign(plank, 12)
	C.icon(plank, picture, emoji, 32, 44)
	C.label({ Name = "Title", Text = name, FontFace = Fonts.western, TextSize = 15, TextColor3 = Colors.woodTextDim, TextWrapped = false, Position = UDim2.fromOffset(64, 4), Size = UDim2.new(1, -72, 0, 18), Parent = plank })
	return C.label({ Name = "Value", Text = "", FontFace = Fonts.numberHeavy, TextSize = 26, TextColor3 = Colors.woodText, TextWrapped = false, Position = UDim2.fromOffset(64, 20), Size = UDim2.new(1, -72, 0, 28), Parent = plank })
end

function PlayerCard.show(other: any)
	if current and current.other == other then
		return
	end
	PlayerCard.hide()
	onOpening()
	if not root then
		local _, r = C.screen("FV_PlayerCard", 15)
		root = r
	end
	local maid = Maid.new()
	current = { maid = maid, other = other }

	-- In the place of the panel of an animal (AnimalPanel): only one of the two is ever up.
	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	local holder, body = C.panel({
		Name = "PlayerCard",
		AnchorPoint = if touch then Vector2.new(1, 0.5) else Vector2.new(1, 1),
		Position = if touch then UDim2.new(1, -DockLayout.RIGHT_CLEAR, 0.42, 0) else UDim2.new(1, -DockLayout.RIGHT_CLEAR, 1, -16),
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		style = "board",
		sign = other.DisplayName,
		onClose = PlayerCard.hide,
		Parent = root,
	})
	maid:give(holder)
	if not touch then
		maid:give(MorningBonus.keepAbove(holder, 16))
	end
	C.freeMouse(holder)
	Theme.list(body, Enum.FillDirection.Vertical, 8)
	C.label({ Name = "Account", Text = "@" .. other.Name, FontFace = Fonts.bodyBold, TextSize = 17, TextColor3 = Colors.woodTextDim, TextXAlignment = CENTER, TextWrapped = false, TextTruncate = Enum.TextTruncate.AtEnd, Size = UDim2.new(1, 0, 0, 20), LayoutOrder = 1, Parent = body })

	local middle = C.frame({ Name = "Middle", Size = UDim2.new(1, 0, 0, FACE), LayoutOrder = 2, Parent = body })
	local frame = C.frame({ Name = "FaceFrame", Size = UDim2.fromOffset(FACE, FACE), Parent = middle })
	Theme.woodSign(frame, 16)
	local face = C.make("ImageLabel", { Name = "Face", Image = string.format("rbxthumb://type=AvatarHeadShot&id=%d&w=150&h=150", other.UserId), BackgroundColor3 = Colors.paperInset, BorderSizePixel = 0, Position = UDim2.fromOffset(8, 8), Size = UDim2.new(1, -16, 1, -16), Parent = frame })
	Theme.corner(face, 10)
	Theme.stroke(face, Colors.woodEdge, 2, 0)
	local stats = C.frame({ Name = "Stats", Position = UDim2.fromOffset(FACE + 10, 0), Size = UDim2.new(1, -FACE - 10, 1, 0), Parent = middle })
	Theme.list(stats, Enum.FillDirection.Vertical, 8)
	local speed = stat(stats, "Speed", UIArt.Icons.Boot, "👟", 1)
	local strength = stat(stats, "Strength", UIArt.Icons.Dumbbell, "💪", 2)

	local refresh: () -> ()
	local sending = false
	local pad = PadAim.isOn()
	local trade, tradeApi = C.button({
		Name = "Trade",
		text = "",
		style = "gold",
		art = true,
		font = Fonts.western,
		textSize = 22,
		Size = UDim2.new(1, 0, 0, 56),
		LayoutOrder = 3,
		Parent = body,
		onClick = function()
			if sending then
				return
			end
			sending = true
			refresh()
			local asked = TradeUI.ask(other)
			sending = false
			if current and current.maid == maid then
				refresh()
				if pad and asked then
					PadAim.letGo() -- so they can walk while they wait
				end
			end
		end,
	})
	C.icon(trade, UIArt.Icons.Trade, "🤝", 40, 46)

	local outline = Instance.new("Highlight")
	outline.FillTransparency = 1
	outline.OutlineColor = Color3.fromRGB(255, 236, 170)
	outline.DepthMode = Enum.HighlightDepthMode.Occluded
	outline.Parent = root
	maid:give(outline)

	function refresh()
		if outline.Adornee ~= other.Character then -- a new one after a respawn
			outline.Adornee = other.Character
		end
		for name, label in { Speed = speed, Strength = strength } do
			local level = other:GetAttribute(name)
			label.Text = if type(level) == "number" then Util.short(level) else "..." -- their farm is loading
		end
		local text, on = TradeUI.askState(other)
		tradeApi.setText(if sending then "Asking..." else text)
		tradeApi.setEnabled(on and not sending)
	end
	refresh()

	if pad then
		if tradeApi.enabled then
			GuiService.SelectedObject = trade
		end
		ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState)
			if state == Enum.UserInputState.Begin then
				PlayerCard.hide()
			end
			return Enum.ContextActionResult.Sink
		end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonB)
		maid:give(function()
			ContextActionService:UnbindAction(PAD_ACTION)
			if GuiService.SelectedObject == trade then
				PadAim.letGo()
			end
		end)
	end

	local nearest = math.huge
	task.spawn(function()
		while current and current.maid == maid do
			local gap = gapTo(other)
			nearest = math.min(nearest, gap or math.huge)
			if not isFree() or Window.isOpen() or (gap and gap > math.max(CLOSE_DISTANCE, nearest + WALK_OFF)) then
				PlayerCard.hide()
				return
			end
			refresh()
			task.wait(REFRESH)
		end
	end)
end

-- A gamepad can't point at anybody, so it gets a prompt on whoever stands closest.
local function closest(): any
	local best, bestGap = nil, PROMPT_DISTANCE
	for _, other: any in Players:GetPlayers() do
		local gap = if other ~= localPlayer then gapTo(other) else nil
		if gap and gap < bestGap then
			best, bestGap = other, gap
		end
	end
	return best
end

local function watchPad()
	local prompt: ProximityPrompt? = nil
	local target: any = nil
	while true do
		local other = if PadAim.isOn() and not current and isFree() and not Window.isOpen() then closest() else nil
		local part = other and other.Character:FindFirstChild("HumanoidRootPart")
		if prompt and prompt.Parent ~= part then
			prompt:Destroy()
			prompt = nil
		end
		target = other
		if part and not prompt then
			local new = Instance.new("ProximityPrompt")
			new.Name = PlayerCard.PROMPT
			new.GamepadKeyCode = Enum.KeyCode.DPadUp
			new.KeyboardKeyCode = Enum.KeyCode.KeypadEnter -- it has to have one; it is never up for a keyboard
			new.ActionText = "View"
			new.ObjectText = other.DisplayName
			new.RequiresLineOfSight = false
			new.MaxActivationDistance = PROMPT_DISTANCE + 2
			new.Triggered:Connect(function()
				if target and isFree() then
					PlayerCard.show(target)
				end
			end)
			new.Parent = part
			prompt = new
		end
		task.wait(0.2)
	end
end

function PlayerCard.start(player: any, free: () -> boolean, opening: () -> ())
	localPlayer, isFree, onOpening = player, free, opening
	Players.PlayerRemoving:Connect(function(other)
		if current and current.other == other then
			PlayerCard.hide()
		end
	end)
	task.spawn(watchPad)
end

return PlayerCard
