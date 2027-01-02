-- The window to choose a new piece for the map from (shared/MapPieces.luau), opened by MapMode.
--   MapPieceWindow.open(pad, choose(asset)) -> win      pad: a card is selected, for the gamepad
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)
local Viewport = require(script.Parent.Parent.UI.Viewport)
local Window = require(script.Parent.Parent.UI.Window)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local MapPieces = require(Shared.MapPieces)

local MapPieceWindow = {}

local WIDE, TALL, GAP = 168, 176, 10

function MapPieceWindow.open(pad: boolean, choose: (string) -> ()): any
	local first: GuiObject? = nil
	local win = Window.open({
		name = "MapPieces",
		title = "Add a piece",
		subtitle = "Choose one, then put it where you like",
		signWidth = 300,
		width = 1000,
		height = 640,
		build = function(win: any)
			local scroll = C.scroll({ Name = "Pieces", Size = UDim2.fromScale(1, 1), Parent = win.content })
			Theme.list(scroll, Enum.FillDirection.Vertical, 8)
			Theme.padding(scroll, 4, 12, 8, 4)
			for i, group in MapPieces.GROUPS do
				C.sectionTitle(scroll, group.title, i * 2 - 1)
				local grid = C.frame({ Name = "Group", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = i * 2, Parent = scroll })
				local layout = Instance.new("UIGridLayout")
				layout.CellSize = UDim2.fromOffset(WIDE, TALL)
				layout.CellPadding = UDim2.fromOffset(GAP, GAP)
				layout.SortOrder = Enum.SortOrder.LayoutOrder
				layout.Parent = grid
				for n, piece in group.pieces do
					local card = C.make("TextButton", { Name = piece.asset, Text = "", AutoButtonColor = true, LayoutOrder = n, Parent = grid })
					Theme.paper(card, 10)
					Viewport.create(card, function()
						return MapPieces.build(piece.asset)
					end, { group = win.group, yaw = 205, pitch = 16, sway = 35, Position = UDim2.fromOffset(6, 6), Size = UDim2.new(1, -12, 1, -42) })
					C.label({
						Name = "Title",
						Text = piece.name,
						TextSize = 17,
						TextColor3 = Theme.Colors.ink,
						TextXAlignment = Enum.TextXAlignment.Center,
						Position = UDim2.new(0, 4, 1, -34),
						Size = UDim2.new(1, -8, 0, 28),
						ZIndex = 3,
						Parent = card,
					})
					first = first or card
					win.maid:give(card.Activated:Connect(function()
						win.close()
						choose(piece.asset)
					end))
				end
			end
		end,
	})
	if pad and first then
		GuiService.SelectedObject = first
	end
	return win
end

return MapPieceWindow
