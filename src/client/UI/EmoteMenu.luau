-- The emotes: a wave and the dances of client Emotes.luau, one card each. The HUD's button, C
-- and D-pad down open it. Picking one closes it, so that you see yourself.
--   EmoteMenu.toggle()
--   EmoteMenu.start(free)   once, for the gamepad; free(): nothing else has the screen
local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local C = require(script.Parent.Components)
local Notifications = require(script.Parent.Notifications)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)
local PadAim = require(script.Parent.Parent.Build.PadAim)
local Emotes = require(script.Parent.Parent.Emotes)

local EmoteMenu = {}

local WINDOW_NAME = "Emotes"
local CARD = Vector2.new(150, 196)
local GAP = 12
local PICTURE = 138
local FRAME = Vector2.new(C.BOARD_EDGE * 2, 88 + 34) -- what the window has round its content
local PAD_ACTION = "FV_Emotes"

local function sizeFor(columns: number): (number, number)
	local rows = math.ceil(#Emotes.LIST / columns)
	return columns * (CARD.X + GAP) - GAP + FRAME.X, rows * (CARD.Y + GAP) - GAP + FRAME.Y
end

local function pick(id: string)
	if Emotes.current() == id then
		Emotes.stop()
		return
	end
	local problem = Emotes.play(id)
	if problem then
		Notifications.show(problem, "error")
	end
end

local function build(win: any)
	local cards = C.frame({ Name = "Cards", Size = UDim2.fromScale(1, 1), Parent = win.content })
	local grid = Instance.new("UIGridLayout")
	grid.CellSize = UDim2.fromOffset(CARD.X, CARD.Y)
	grid.CellPadding = UDim2.fromOffset(GAP, GAP)
	grid.HorizontalAlignment = Enum.HorizontalAlignment.Center
	grid.SortOrder = Enum.SortOrder.LayoutOrder
	grid.Parent = cards
	local first: TextButton? = nil
	for i, emote in Emotes.LIST do
		local on = Emotes.current() == emote.id
		local card = C.button({
			Name = emote.id,
			text = "",
			style = if on then "woodOn" else "wood",
			radius = 14,
			LayoutOrder = i,
			Parent = cards,
			onClick = function()
				win.close()
				pick(emote.id)
			end,
		})
		local at = { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 10), Size = UDim2.fromOffset(PICTURE, PICTURE), ZIndex = 2 }
		if not Art.icon(card, emote.picture, at) then
			C.label({ Name = "Icon", Text = emote.emoji, TextSize = 84, TextXAlignment = Enum.TextXAlignment.Center, TextWrapped = false, Position = UDim2.fromOffset(0, 10), Size = UDim2.new(1, 0, 0, PICTURE), ZIndex = 2, Parent = card })
		end
		C.label({
			Name = "Label",
			Text = if on then "Stop" else emote.name,
			FontFace = Theme.Fonts.western,
			TextSize = 22,
			TextColor3 = Theme.ButtonText,
			TextXAlignment = Enum.TextXAlignment.Center,
			TextWrapped = false,
			AnchorPoint = Vector2.new(0, 1),
			Position = UDim2.new(0, 0, 1, -9),
			Size = UDim2.new(1, 0, 0, 30),
			ZIndex = 2,
			Parent = card,
		})
		first = first or card
	end
	if PadAim.isOn() then
		GuiService.SelectedObject = first
		ContextActionService:BindActionAtPriority(PAD_ACTION, function(_, state: Enum.UserInputState)
			if state == Enum.UserInputState.Begin then
				win.close()
			end
			return Enum.ContextActionResult.Sink
		end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.ButtonB)
		win.maid:give(function()
			ContextActionService:UnbindAction(PAD_ACTION)
			PadAim.letGo() -- so the stick walks again
		end)
	end
end

function EmoteMenu.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
		return
	end
	-- All in one row, or in two on a phone held upright.
	local width, height = sizeFor(#Emotes.LIST)
	if width > Window.room().X then
		width, height = sizeFor(3)
	end
	Window.open({
		name = WINDOW_NAME,
		title = "Emotes",
		subtitle = "Walk or jump to stop",
		icon = UIArt.Emotes.Emotes,
		emoji = "👋",
		signWidth = 330,
		width = width,
		height = height,
		build = build,
	})
end

function EmoteMenu.start(free: () -> boolean)
	UserInputService.InputBegan:Connect(function(input, processed)
		if input.KeyCode == Enum.KeyCode.DPadDown and not processed and not GuiService.SelectedObject and not GuiService.MenuIsOpen and not Window.isOpen() and free() then
			EmoteMenu.toggle()
		end
	end)
end

return EmoteMenu
