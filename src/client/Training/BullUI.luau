--!strict
-- What shows while you ride the bull: the arrow to press for the coming buck with a ring
-- that closes on it, how well you're holding on, and the five steps.

local UserInputService = game:GetService("UserInputService")

local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)

local BullUI = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local GREEN, AMBER, RED = Color3.fromRGB(130, 214, 98), Color3.fromRGB(250, 190, 70), Color3.fromRGB(232, 82, 66)
local TURN = { 180, 0, -90, 90 } -- the arrow is drawn pointing right
local KEYS = { "A", "D", "W", "S" }
local RING = 96

-- An arrow of three bars, turned the way it should point.
local function arrow(parent: Instance, size: number, color: Color3, z: number): Frame
	local holder = C.frame({ Name = "Arrow", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(size, size), ZIndex = z, Parent = parent })
	local function bar(x: number, y: number, length: number, turn: number)
		local f = C.frame({
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(x, y),
			Size = UDim2.fromScale(length, 0.18),
			Rotation = turn,
			BackgroundTransparency = 0,
			BackgroundColor3 = color,
			ZIndex = z,
			Parent = holder,
		})
		Theme.corner(f, 99)
	end
	bar(0.48, 0.5, 0.76, 0)
	bar(0.7, 0.36, 0.5, 45)
	bar(0.7, 0.64, 0.5, -45)
	return holder
end

local function shout(props: { [string]: any }): TextLabel
	props.FontFace = Fonts.headingHeavy
	props.TextXAlignment = Enum.TextXAlignment.Center
	props.TextColor3 = props.TextColor3 or Colors.white
	local label = C.label(props)
	Theme.textStroke(label, Colors.ink, 3, 0)
	return label
end

export type Hud = {
	root: Frame,
	-- button: the one to press, 1 to 4, or nil for nothing. left: 1 when the arrow appears, 0 as the buck lands.
	prompt: (button: number?, left: number, now: boolean) -> (),
	judged: (good: boolean) -> (),
	grip: (slip: number) -> (),
	steps: (done: number) -> (),
	pads: { TextButton }, -- left, right, up, down
	destroy: () -> (),
}

function BullUI.new(title: string, steps: number): Hud
	local gui, root = C.screen("BullRide", 40)

	-- The grip, along the top, with the steps under it.
	local top = C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 56), Size = UDim2.fromOffset(420, 26), BackgroundTransparency = 0.1, BackgroundColor3 = Colors.ink, Parent = root })
	Theme.corner(top, 13)
	Theme.stroke(top, Colors.white, 3)
	shout({ Text = title, TextSize = 24, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -5), Size = UDim2.fromOffset(500, 30), Parent = top })
	local fill = C.frame({ Position = UDim2.fromOffset(4, 4), Size = UDim2.new(1, -8, 1, -8), BackgroundTransparency = 0, BackgroundColor3 = GREEN, Parent = top })
	Theme.corner(fill, 9)
	shout({ Text = "Grip", TextSize = 18, Size = UDim2.fromScale(1, 1), ZIndex = 4, Parent = top })
	local pips: { Frame } = {}
	for i = 1, steps do
		local pip = C.frame({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, (i - (steps + 1) / 2) * 40, 1, 12),
			Size = UDim2.fromOffset(28, 28),
			BackgroundTransparency = 0.1,
			BackgroundColor3 = Colors.ink,
			Parent = top,
		})
		Theme.corner(pip, 99)
		Theme.stroke(pip, Colors.white, 2.5)
		C.label({ Text = "★", TextSize = 18, TextXAlignment = Enum.TextXAlignment.Center, TextColor3 = Colors.white, Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = pip })
		pips[i] = pip
	end

	-- The coming buck. The Auto and Leave buttons and the level bar are below it, up to 132.
	local target = C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 1, -236), Size = UDim2.fromOffset(RING, RING), BackgroundTransparency = 0.15, BackgroundColor3 = Colors.ink, Visible = false, Parent = root })
	Theme.corner(target, 999)
	local edge = Theme.stroke(target, Colors.white, 5)
	local pointing = arrow(target, 62, Colors.white, 5)
	local closing = C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), Parent = target })
	Theme.corner(closing, 999)
	local closingStroke = Theme.stroke(closing, Colors.gold, 6)
	local key = shout({ Text = "", TextSize = 24, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 8), Size = UDim2.fromOffset(80, 28), Parent = target })

	-- Thumb buttons on touch screens.
	local pads: { TextButton } = {}
	local middle = UDim2.new(1, -150, 1, -240)
	for i, at in { Vector2.new(-84, 0), Vector2.new(84, 0), Vector2.new(0, -84), Vector2.new(0, 84) } do
		local pad = C.button({ text = "", style = "gold", AnchorPoint = Vector2.new(0.5, 0.5), Position = middle + UDim2.fromOffset(at.X, at.Y), Size = UDim2.fromOffset(82, 82), radius = 24, Parent = root })
		arrow(pad, 46, Colors.ink, 6).Rotation = TURN[i]
		pad.Visible = UserInputService.TouchEnabled
		pads[i] = pad
	end

	local flash = 0
	return {
		root = root,
		pads = pads,
		prompt = function(button, left, now)
			if not button then
				if flash == 0 then
					target.Visible = false
				end
				return
			end
			flash = 0
			target.Visible = true
			target.BackgroundColor3 = Colors.ink
			pointing.Rotation = TURN[button]
			local s = 1 + math.max(left, 0) * 1.5
			closing.Visible = true
			closing.Size = UDim2.fromScale(s, s)
			closingStroke.Color = if now then GREEN else Colors.gold
			edge.Color = if now then GREEN else Colors.white
			key.Text = if UserInputService:GetLastInputType() == Enum.UserInputType.Keyboard then KEYS[button] else ""
		end,
		judged = function(good)
			flash += 1
			local this = flash
			target.Visible = true
			target.BackgroundColor3 = if good then GREEN else RED
			edge.Color = Colors.white
			closing.Visible = false
			task.delay(0.22, function()
				if flash == this and target.Parent then
					flash = 0
					target.Visible = false
				end
			end)
		end,
		grip = function(slip)
			local left = math.clamp(1 - slip, 0, 1)
			fill.Size = UDim2.new(left, if left > 0.03 then -8 else 0, 1, -8)
			fill.BackgroundColor3 = if left > 0.6 then GREEN elseif left > 0.33 then AMBER else RED
		end,
		steps = function(done)
			for i, pip in pips do
				pip.BackgroundColor3 = if i <= done then Colors.gold else Colors.ink
			end
		end,
		destroy = function()
			gui:Destroy()
		end,
	}
end

return BullUI
