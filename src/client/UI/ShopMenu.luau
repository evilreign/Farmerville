-- The shop behind the HUD's Shop button (or P). There is nothing in it yet, so it only
-- says so. The stalls in the market have their own menus (ShopWindow).
--   ShopMenu.toggle()
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Window = require(script.Parent.Window)

local UIArt = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("UIArt"))

local ShopMenu = {}
local Colors = Theme.Colors
local CENTER = Enum.TextXAlignment.Center
local WINDOW_NAME = "Shop"

local function build(win: any)
	local board = C.board(win.content, { title = "Shop", icon = UIArt.Icons.Shop, emoji = "🛒", onClose = win.close })
	local note = C.frame({ Name = "Note", Position = UDim2.fromOffset(44, 96), Size = UDim2.new(1, -88, 1, -140), Parent = board })
	Theme.paper(note, 10)
	C.label({
		Name = "Title",
		Text = "Coming soon!",
		FontFace = Theme.Fonts.western,
		TextSize = 36,
		TextColor3 = Colors.woodText,
		TextXAlignment = CENTER,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.fromScale(0, 0.52),
		Size = UDim2.new(1, 0, 0, 46),
		Parent = note,
	})
	C.label({
		Name = "Text",
		Text = "The shelves are still empty. Check back later.",
		TextSize = 20,
		TextColor3 = Colors.woodTextDim,
		TextXAlignment = CENTER,
		Position = UDim2.new(0, 16, 0.52, 4),
		Size = UDim2.new(1, -32, 0, 28),
		Parent = note,
	})
end

function ShopMenu.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
	else
		Window.open({ name = WINDOW_NAME, bare = true, clear = true, width = 620, height = 340, build = build })
	end
end

return ShopMenu
