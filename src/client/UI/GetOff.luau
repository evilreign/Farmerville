-- The button for getting off the animal you ride, also as somebody's passenger. On screen only
-- while you are on one. Over it, on an animal with room for more, one that says whether
-- others may hop on behind you.
--   GetOff.start(player)
local ContextActionService = game:GetService("ContextActionService")
local UserInputService = game:GetService("UserInputService")

local AutoTickets = require(script.Parent.AutoTickets)
local C = require(script.Parent.Components)
local NamingScreen = require(script.Parent.NamingScreen)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)
local AnimalPlacer = require(script.Parent.Parent.Build.AnimalPlacer)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Net = require(script.Parent.Parent.Net)
local Riding = require(script.Parent.Parent.Riding)
local Rules = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Riding"))

local GetOff = {}

local ACTION = "FV_GetOff"
local WIDTH, HEIGHT = 190, 48
local FINGER = 40 -- real pixels it is always tall, however small our own scale gets
local GAP = 10 -- above the auto-buy button, and between the two

local function wording(): string
	local last = UserInputService:GetLastInputType()
	if string.sub(last.Name, 1, 7) == "Gamepad" then
		return "Get off  [B]"
	elseif last == Enum.UserInputType.Touch or not UserInputService.KeyboardEnabled then
		return "Get off"
	end
	return "Get off  [X]"
end

function GetOff.start(player: Player)
	local _, root = C.screen("FV_GetOff", 12)
	local button, api = C.button({
		Name = "GetOff",
		text = "Get off",
		style = "wood",
		art = true,
		font = Theme.Fonts.western,
		textSize = 18,
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
		Parent = root,
		onClick = Riding.getOff,
	})
	local others, othersApi = C.button({
		Name = "Passengers",
		text = "Passengers: on",
		style = "wood",
		art = true,
		font = Theme.Fonts.western,
		textSize = 16,
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
		Parent = root,
		onClick = function()
			Net.call("RideAlone", { alone = not player:GetAttribute(Rules.ALONE) })
		end,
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

	local shown = false
	task.spawn(function()
		while true do
			-- Building and placing have their own use for X and B.
			local mine = Riding.animal()
			local on = (mine or Riding.behind()) ~= nil and not (BuildMode.active or AnimalPlacer.active or Window.isOpen() or NamingScreen.isOpen())
			if on then
				local tall = math.ceil(math.max(HEIGHT, FINGER / C.currentScale))
				local bottom = AutoTickets.top(player) + GAP
				button.Size = UDim2.fromOffset(WIDTH, tall)
				button.Position = UDim2.new(0.5, 0, 1, -bottom)
				api.setText(wording())
				others.Size = button.Size
				others.Position = UDim2.new(0.5, 0, 1, -bottom - tall - GAP)
				othersApi.setText(if player:GetAttribute(Rules.ALONE) then "Passengers: off" else "Passengers: on")
			end
			others.Visible = on and mine ~= nil and Rules.guests(mine) > 0
			if on ~= shown then
				shown = on
				button.Visible = on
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
