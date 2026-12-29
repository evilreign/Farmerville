-- The "What's new" board: the big changes of the last updates, newest first, each on a poster
-- of its own (Shared/Config/Changelog.luau). The HUD's News button and N open it, and
-- ChangelogGuide.luau does once for every new update.
--   ChangelogMenu.open()
--   ChangelogMenu.toggle()
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Changelog = require(Shared.Config.Changelog)
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)

local ChangelogMenu = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local WINDOW_NAME = "Changelog"
local WIDTH, HEIGHT = 820, 640
local SMALL_SCREEN = 600 -- a lower one than this, in the menu's units, is a phone: larger text
local RIBBON = Vector2.new(96, 34)

-- A red X, in the corner of the board.
local function redX(board: Frame, onClick: () -> ()): TextButton
	(board:FindFirstChild("Close") :: Instance):Destroy() -- the round button that other menus have
	local x = C.make("TextButton", {
		Name = "Close",
		Text = "",
		AutoButtonColor = false,
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(1, -20, 0, 18),
		Size = UDim2.fromOffset(72, 72),
		ZIndex = 6,
		Parent = board,
	})
	C.icon(x, UIArt.Icons.Cross, "❌", 36, 72)
	local scale = Instance.new("UIScale")
	scale.Parent = x
	x.MouseEnter:Connect(function()
		Theme.tween(scale, 0.12, { Scale = 1.1 })
	end)
	x.MouseLeave:Connect(function()
		Theme.tween(scale, 0.15, { Scale = 1 })
	end)
	x.Activated:Connect(onClick)
	return x
end

-- "NEW" on a red ribbon
local function ribbon(parent: Instance, order: number)
	local holder = C.frame({ Name = "New", Size = UDim2.fromOffset(RIBBON.X, RIBBON.Y), LayoutOrder = order, Parent = parent })
	local picture = UIArt.Kit.Ribbon
	if not Art.back(holder, picture, RIBBON.Y / picture.size.Y) then
		Theme.woodSign(holder, 8, "woodOff")
	end
	C.label({ Name = "Text", Text = "NEW", FontFace = Fonts.western, TextSize = 19, TextColor3 = Colors.woodText, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = holder })
end

local function poster(scroll: Instance, update: Changelog.Update, order: number, big: boolean)
	local newest = order == 1
	local card = C.frame({ Name = "Update" .. update.version, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = order, Parent = scroll })
	-- The paper is beside the words, not round them: a list would lay it out as one of its lines.
	if not Art.back(card, UIArt.Kit.Paper, 0.4) then
		Theme.paper(card, 8)
	end
	local body = C.frame({ Name = "Body", Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, Parent = card })
	Theme.padding(body, 20, 32, 22, 32)
	Theme.list(body, Enum.FillDirection.Vertical, if big then 10 else 8)

	local top = C.frame({ Name = "Top", Size = UDim2.new(1, 0, 0, RIBBON.Y), LayoutOrder = 1, Parent = body })
	Theme.list(top, Enum.FillDirection.Horizontal, 12, Enum.HorizontalAlignment.Left, Enum.VerticalAlignment.Center)
	if newest then
		ribbon(top, 1)
	end
	C.label({
		Name = "When",
		Text = string.format("%s  ·  Version %d", update.date, update.version),
		FontFace = Fonts.bodyBold,
		TextSize = if big then 21 else 17,
		TextColor3 = Colors.woodTextDim,
		TextWrapped = false,
		AutomaticSize = Enum.AutomaticSize.X,
		Size = UDim2.fromScale(0, 1),
		LayoutOrder = 2,
		Parent = top,
	})
	C.label({
		Name = "Title",
		Text = update.title,
		FontFace = Fonts.western,
		TextSize = if newest then 34 else 27,
		TextColor3 = Colors.woodText,
		TextYAlignment = Enum.TextYAlignment.Top,
		Size = UDim2.new(1, 0, 0, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = 2,
		Parent = body,
	})
	local size = if big then 24 else 20
	for i, text in update.lines do
		local line = C.frame({ Name = "Line" .. i, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 2 + i, Parent = body })
		local star = C.frame({ Name = "Star", Size = UDim2.fromOffset(30, size * 1.2), Parent = line })
		C.icon(star, UIArt.Icons.Star, "⭐", 13, 28)
		C.label({
			Name = "Text",
			Text = text,
			FontFace = Fonts.bodyBold,
			TextSize = size,
			TextColor3 = Colors.woodText,
			TextYAlignment = Enum.TextYAlignment.Top,
			Position = UDim2.fromOffset(38, 0),
			Size = UDim2.new(1, -38, 0, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			Parent = line,
		})
	end
end

local function build(win: any)
	local board = C.board(win.content, { title = "What's new", icon = UIArt.Icons.News, emoji = "📰", signWidth = 440, onClose = win.close })
	local close = redX(board, win.close)
	local scroll = C.scroll({
		Name = "Updates",
		ScrollBarThickness = 12,
		ScrollBarImageColor3 = Colors.woodEdge,
		ScrollBarImageTransparency = 0.1,
		Position = UDim2.fromOffset(C.BOARD_EDGE, 62),
		Size = UDim2.new(1, -C.BOARD_EDGE * 2, 1, -62 - 32),
		Parent = board,
	})
	Theme.padding(scroll, 2, 14, 4, 2)
	Theme.list(scroll, Enum.FillDirection.Vertical, 12)
	local big = Window.room().Y < SMALL_SCREEN or win.narrow
	for i, update in Changelog.LIST do
		if i > Changelog.SHOWN then
			break
		end
		poster(scroll, update, i, big)
	end
	-- It can come up by itself, so a gamepad has to be able to close it right away.
	if string.find(UserInputService:GetLastInputType().Name, "^Gamepad") then
		GuiService.SelectedObject = close
	end
end

function ChangelogMenu.open()
	Window.open({ name = WINDOW_NAME, bare = true, clear = true, width = WIDTH, height = HEIGHT, build = build })
	if State.current.changelogSeen < Changelog.LATEST then
		State.current.changelogSeen = Changelog.LATEST -- until the server's next state says so too
		task.spawn(Net.request, "ChangelogSeen", {})
	end
end

function ChangelogMenu.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
	else
		ChangelogMenu.open()
	end
end

return ChangelogMenu
