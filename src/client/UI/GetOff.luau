-- The button for getting off the animal you ride, also as somebody's passenger. On screen only
-- while you are on one. Under it, on an animal with room for more, one that says whether
-- others may hop on behind you. Both are in the bottom right corner (DockLayout.ride), out of
-- the way of the animal. The panel of an animal or a player goes there too, and hides them.
--   GetOff.start(player)
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local AnimalPanel = require(script.Parent.AnimalPanel)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local MorningBonus = require(script.Parent.MorningBonus)
local NamingScreen = require(script.Parent.NamingScreen)
local PlayerCard = require(script.Parent.PlayerCard)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)
local AnimalPlacer = require(script.Parent.Parent.Build.AnimalPlacer)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local MapMode = require(script.Parent.Parent.Build.MapMode)
local Net = require(script.Parent.Parent.Net)
local Riding = require(script.Parent.Parent.Riding)
local Rules = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Riding"))

local GetOff = {}

local ACTION, ACTION_OTHERS = "FV_GetOff", "FV_Passengers"

local function onPad(): boolean
	return string.sub(UserInputService:GetLastInputType().Name, 1, 7) == "Gamepad"
end

local function wording(): string
	local last = UserInputService:GetLastInputType()
	if onPad() then
		return "Get off  [B]"
	elseif last == Enum.UserInputType.Touch or not UserInputService.KeyboardEnabled then
		return "Get off"
	end
	return "Get off  [X]"
end

function GetOff.start(player: Player)
	local gui, root = C.screen("FV_GetOff", 12)
	local button, api = C.button({
		Name = "GetOff",
		text = "Get off",
		style = "wood",
		art = true,
		font = Theme.Fonts.western,
		textSize = 18,
		AnchorPoint = Vector2.new(1, 1),
		Size = UDim2.fromOffset(DockLayout.RIDE_WIDTH, 48),
		Parent = root,
		onClick = Riding.getOff,
	})
	local function switchOthers()
		Net.call("RideAlone", { alone = not player:GetAttribute(Rules.ALONE) })
	end
	local others, othersApi = C.button({
		Name = "Passengers",
		text = "Passengers: on",
		style = "wood",
		art = true,
		font = Theme.Fonts.western,
		textSize = 16,
		AnchorPoint = Vector2.new(1, 1),
		Size = UDim2.fromOffset(DockLayout.RIDE_WIDTH, 48),
		Parent = root,
		onClick = switchOthers,
	})
	others.Visible = false
	others.Selectable = false
	button.Visible = false
	button.Selectable = false -- a gamepad has its own button for it, and may not get stuck on this one

	local function onKey(_: string, state: Enum.UserInputState): Enum.ContextActionResult
		if UserInputService:GetFocusedTextBox() then
			return Enum.ContextActionResult.Pass
		end
		if state == Enum.UserInputState.Begin then
			task.spawn(Riding.getOff)
		end
		return Enum.ContextActionResult.Sink
	end

	-- D-pad left on a gamepad. While the D-pad goes through the buttons of a menu it is for that.
	local function onOthers(_: string, state: Enum.UserInputState): Enum.ContextActionResult
		if GuiService.SelectedObject or UserInputService:GetFocusedTextBox() then
			return Enum.ContextActionResult.Pass
		end
		if state == Enum.UserInputState.Begin then
			task.spawn(switchOthers)
		end
		return Enum.ContextActionResult.Sink
	end

	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled -- as the HUD does
	local shown, othersShown = false, false
	task.spawn(function()
		while true do
			-- Building and placing have their own use for X and B.
			local mine = Riding.animal()
			local on = (mine or Riding.behind()) ~= nil and not (BuildMode.active or AnimalPlacer.active or MapMode.active or Window.isOpen() or NamingScreen.isOpen())
			local two = mine ~= nil and Rules.guests(mine) > 0
			local seen = on and not AnimalPanel.shown() and not PlayerCard.shown()
			local screen = gui.AbsoluteSize / C.currentScale
			local at = DockLayout.ride(touch, screen.X, screen.Y, C.currentScale, two)
			MorningBonus.standOn(if seen then at.top else nil)
			if seen then
				button.Size = UDim2.fromOffset(DockLayout.RIDE_WIDTH, at.tall)
				button.Position = UDim2.new(1, -at.right, 1, -at.getOff)
				api.setText(wording())
				others.Size = button.Size
				others.Position = UDim2.new(1, -at.right, 1, -at.passengers)
				othersApi.setText((if player:GetAttribute(Rules.ALONE) then "Passengers: off" else "Passengers: on") .. (if onPad() then "\n[D-pad left]" else ""))
			end
			button.Visible = seen
			others.Visible = seen and two
			if others.Visible ~= othersShown then
				othersShown = others.Visible
				if othersShown then
					ContextActionService:BindActionAtPriority(ACTION_OTHERS, onOthers, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.DPadLeft)
				else
					ContextActionService:UnbindAction(ACTION_OTHERS)
				end
			end
			if on ~= shown then
				shown = on
				if on then
					ContextActionService:BindActionAtPriority(ACTION, onKey, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.X, Enum.KeyCode.ButtonB)
				else
					ContextActionService:UnbindAction(ACTION)
				end
			end
			task.wait(0.1)
		end
	end)
end

return GetOff
