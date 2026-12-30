-- The Credits page: who recorded the sounds in Shared/Config/Credits.luau, a sheet of paper for
-- each. The settings menu has a button for it while there is anybody to credit.
--   CreditsMenu.open(back)   back: what its close button does after it
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Credits = require(Shared.Config.Credits)
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)

local CreditsMenu = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local WIDTH, HEIGHT = 700, 640 -- the settings menu's
local SMALL_SCREEN = 600 -- a lower one than this, in the menu's units, is a phone: larger text

local function line(parent: Instance, name: string, text: string, order: number, font: Font, size: number, color: Color3)
	C.label({
		Name = name,
		Text = text,
		FontFace = font,
		TextSize = size,
		TextColor3 = color,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = order,
		Parent = parent,
	})
end

local function sheet(scroll: Instance, credit: Credits.Credit, order: number, big: boolean)
	local card = C.frame({ Name = "Credit" .. order, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = order, Parent = scroll })
	-- The paper is beside the words, not round them: a list would lay it out as one of its lines.
	if not Art.back(card, UIArt.Kit.Paper, 0.4) then
		Theme.paper(card, 8)
	end
	local body = C.frame({ Name = "Body", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, Parent = card })
	Theme.padding(body, 16, 26, 18, 26)
	Theme.list(body, Enum.FillDirection.Vertical, 4)
	local heading, lines = Credits.words(credit)
	line(body, "Heading", heading, 0, Fonts.western, 25, Colors.woodText)
	for i, text in lines do
		line(body, "Line" .. i, text, i, Fonts.bodyBold, if big then 22 else 18, if i == 1 then Colors.woodText else Colors.woodTextDim)
	end
end

function CreditsMenu.open(back: () -> ())
	Window.open({ name = "Credits", bare = true, clear = true, width = WIDTH, height = HEIGHT, build = function(win: any)
		local board = C.board(win.content, { title = "Sound credits", signWidth = 420, onClose = back })
		local scroll = C.scroll({
			Name = "Credits",
			ScrollBarThickness = 12,
			ScrollBarImageColor3 = Colors.woodEdge,
			ScrollBarImageTransparency = 0.1,
			Position = UDim2.fromOffset(C.BOARD_EDGE, 84),
			Size = UDim2.new(1, -C.BOARD_EDGE * 2, 1, -84 - 32),
			Parent = board,
		})
		Theme.padding(scroll, 2, 14, 4, 2)
		Theme.list(scroll, Enum.FillDirection.Vertical, 10)
		local big = Window.room().Y < SMALL_SCREEN or win.narrow
		for i, credit in Credits.LIST do
			sheet(scroll, credit, i, big)
		end
		if string.find(UserInputService:GetLastInputType().Name, "^Gamepad") then
			GuiService.SelectedObject = board:FindFirstChild("Close") :: GuiObject
		end
	end })
end

return CreditsMenu
