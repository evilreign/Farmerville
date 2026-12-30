-- The settings menu: a sheet of paper for each setting in Shared/Config/Settings.luau, with
-- a bar to turn up and down or a switch, and under them a button to the sound credits, if there
-- are any. The HUD's Settings button and L open it.
--   SettingsMenu.toggle()
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Config.Settings)
local Credits = require(Shared.Config.Credits)
local UIArt = require(Shared.Config.UIArt)

local Art = require(script.Parent.Art)
local C = require(script.Parent.Components)
local CreditsMenu = require(script.Parent.CreditsMenu)
local Theme = require(script.Parent.Theme)
local Window = require(script.Parent.Window)
local Settings = require(script.Parent.Parent.Settings)

local SettingsMenu = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local WINDOW_NAME = "Settings"
local WIDTH, HEIGHT = 700, 640
local ROW = 92
local CONTROL = 270 -- how wide the bar with its buttons is
local BUTTON = 54

-- Minus, a bar that can also be pressed or dragged, and plus.
local function level(win: any, row: Frame, setting: Config.Setting, scroll: ScrollingFrame)
	local holder = C.frame({ Name = "Control", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -20, 0.5, 0), Size = UDim2.fromOffset(CONTROL, BUTTON), Parent = row })
	local function step(name: string, text: string, side: number, by: number)
		C.button({
			Name = name,
			text = text,
			style = "wood",
			art = true,
			textSize = 34,
			AnchorPoint = Vector2.new(side, 0),
			Position = UDim2.fromScale(side, 0),
			Size = UDim2.fromOffset(BUTTON, BUTTON),
			Parent = holder,
			onClick = function()
				Settings.set(setting.id, Settings.get(setting.id) + by * Config.STEP)
			end,
		})
	end
	step("Less", "-", 0, -1)
	step("More", "+", 1, 1)
	local bar = C.make("TextButton", {
		Name = "Bar",
		Text = "",
		AutoButtonColor = false,
		Selectable = false, -- a gamepad has the two buttons
		BackgroundColor3 = Colors.woodEdge,
		BorderSizePixel = 0,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, -BUTTON * 2 - 20, 0, 36),
		Parent = holder,
	})
	Theme.corner(bar, 10)
	local fill = C.frame({ Name = "Fill", BackgroundColor3 = Colors.gold, BackgroundTransparency = 0, Position = UDim2.fromOffset(4, 4), Parent = bar })
	Theme.corner(fill, 7)
	local text = C.label({ Name = "Value", FontFace = Fonts.numberHeavy, TextSize = 20, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.fromScale(1, 1), ZIndex = 2, Text = "", Parent = bar })

	local function show()
		local value = Settings.get(setting.id)
		fill.Visible = value > 0
		fill.Size = UDim2.new(value / 100, -8 * value / 100, 1, -8)
		text.Text = if value > 0 then value .. "%" else "Off"
		text.TextColor3 = if value >= 50 then Colors.woodText else Color3.new(1, 1, 1) -- on the gold, or on the dark wood
	end
	show()
	win.maid:give(Settings.Changed:Connect(function(id)
		if id == setting.id then
			show()
		end
	end))

	local held: InputObject? = nil
	local function follow(input: InputObject)
		local across = (input.Position.X - bar.AbsolutePosition.X) / math.max(bar.AbsoluteSize.X, 1)
		Settings.set(setting.id, math.clamp(across, 0, 1) * 100)
	end
	bar.InputBegan:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			held = input
			scroll.ScrollingEnabled = false
			follow(input)
		end
	end)
	win.maid:give(UserInputService.InputChanged:Connect(function(input: InputObject)
		-- A finger keeps its own InputObject; the mouse has another one for moving.
		if held and (input == held or (held.UserInputType == Enum.UserInputType.MouseButton1 and input.UserInputType == Enum.UserInputType.MouseMovement)) then
			follow(input)
		end
	end))
	win.maid:give(UserInputService.InputEnded:Connect(function(input: InputObject)
		if held and (input == held or input.UserInputType == held.UserInputType) then
			held = nil
			scroll.ScrollingEnabled = true
		end
	end))
end

local function switch(win: any, row: Frame, setting: Config.Setting)
	local _, api = C.button({
		Name = "Control",
		text = "",
		style = "wood",
		textSize = 24,
		font = Fonts.western,
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -20, 0.5, 0),
		Size = UDim2.fromOffset(130, BUTTON),
		Parent = row,
		onClick = function()
			Settings.set(setting.id, not Settings.get(setting.id))
		end,
	})
	local function show()
		local on = Settings.get(setting.id)
		api.setText(if on then "On" else "Off")
		api.setStyle(if on then "woodOn" else "wood")
	end
	show()
	win.maid:give(Settings.Changed:Connect(function(id)
		if id == setting.id then
			show()
		end
	end))
end

local function build(win: any)
	local board = C.board(win.content, { title = "Settings", icon = UIArt.Icons.Settings, emoji = "⚙️", signWidth = 400, onClose = win.close })
	local scroll = C.scroll({
		Name = "Settings",
		ScrollBarThickness = 12,
		ScrollBarImageColor3 = Colors.woodEdge,
		ScrollBarImageTransparency = 0.1,
		Position = UDim2.fromOffset(C.BOARD_EDGE, 84),
		Size = UDim2.new(1, -C.BOARD_EDGE * 2, 1, -84 - 32),
		Parent = board,
	})
	Theme.padding(scroll, 2, 14, 4, 2)
	Theme.list(scroll, Enum.FillDirection.Vertical, 10)
	for i, setting in Config.LIST do
		local row = C.frame({ Name = setting.id, Size = UDim2.new(1, 0, 0, ROW), LayoutOrder = i, Parent = scroll })
		if not Art.back(row, UIArt.Kit.Paper, 0.4) then
			Theme.paper(row, 8)
		end
		local control = if setting.kind == "level" then CONTROL else 130
		C.label({ Name = "Name", Text = setting.name, FontFace = Fonts.western, TextSize = 26, TextColor3 = Colors.woodText, TextWrapped = false, Position = UDim2.fromOffset(24, 12), Size = UDim2.new(1, -control - 60, 0, 30), Parent = row })
		C.label({ Name = "Note", Text = setting.note, FontFace = Fonts.bodyBold, TextSize = 18, TextColor3 = Colors.woodTextDim, TextYAlignment = Enum.TextYAlignment.Top, Position = UDim2.fromOffset(24, 43), Size = UDim2.new(1, -control - 60, 0, 42), Parent = row })
		if setting.kind == "level" then
			level(win, row, setting, scroll)
		else
			switch(win, row, setting)
		end
	end
	if #Credits.LIST > 0 then
		local foot = C.frame({ Name = "Foot", Size = UDim2.new(1, 0, 0, 48), LayoutOrder = #Config.LIST + 1, Parent = scroll })
		C.button({
			Name = "Credits",
			text = "Sound credits",
			style = "wood",
			font = Fonts.western,
			textSize = 19,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(200, 42),
			Parent = foot,
			onClick = function()
				CreditsMenu.open(SettingsMenu.toggle) -- closing it comes back here
			end,
		})
	end
	if string.find(UserInputService:GetLastInputType().Name, "^Gamepad") then
		GuiService.SelectedObject = scroll:FindFirstChild("Less", true)
	end
end

function SettingsMenu.toggle()
	if Window.current and Window.current.name == WINDOW_NAME then
		Window.close()
	else
		Window.open({ name = WINDOW_NAME, bare = true, clear = true, width = WIDTH, height = HEIGHT, build = build })
	end
end

return SettingsMenu
