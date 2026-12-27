--!strict
-- Moving pictures of keys, a mouse and a gamepad, drawn with plain frames, for people who have
-- never held them (Tutorial/Basics.luau).
--   KeyPictures.draw(name, parent) -> clear   in the middle of `parent`; clear() takes it away
--     "wasd"                        the four keys, lighting up in turn
--     "key:E", "key:Space"          one key going down
--     "mouse:turn", "mouse:wheel"   the right button held while the mouse moves; the wheel turning
--     "stick:L", "stick:R"          a thumbstick going round
--     "stick:press"                 the right one being pushed in
--     "pad:A"                       a round button
local RunService = game:GetService("RunService")

local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)

local KeyPictures = {}

KeyPictures.HEIGHT = 128

local Colors = Theme.Colors
local KEY, GAP = 58, 6
local MIDDLE = Vector2.new(0.5, 0.5)
local PAD_COLORS: { [string]: Color3 } = {
	A = Color3.fromRGB(96, 178, 74),
	B = Color3.fromRGB(214, 74, 62),
	X = Color3.fromRGB(62, 122, 214),
	Y = Color3.fromRGB(236, 180, 44),
}

type Move = (seconds: number) -> ()

local function box(parent: Instance, name: string, size: Vector2, at: Vector2, color: Color3, radius: number): Frame
	local f = C.frame({
		Name = name,
		AnchorPoint = MIDDLE,
		Position = UDim2.new(0.5, at.X, 0.5, at.Y),
		Size = UDim2.fromOffset(size.X, size.Y),
		BackgroundTransparency = 0,
		BackgroundColor3 = color,
		Parent = parent,
	})
	Theme.corner(f, radius)
	Theme.stroke(f, Colors.ink, 3, 0)
	return f
end

local function letter(parent: Instance, text: string, size: number, color: Color3)
	C.label({ Name = "Letter", Text = text, FontFace = Theme.Fonts.bodyHeavy, TextSize = size, TextColor3 = color, TextWrapped = false, TextXAlignment = Enum.TextXAlignment.Center, Size = UDim2.fromScale(1, 1), Parent = parent })
end

-- A key, and what presses it: gold and a bit lower.
local function key(parent: Instance, text: string, at: Vector2, width: number?): (down: boolean) -> ()
	local size = Vector2.new(width or KEY, KEY)
	local cap = box(parent, "Key" .. text, size, at, Colors.white, 12)
	letter(cap, text, 30, Colors.ink)
	return function(down)
		cap.BackgroundColor3 = if down then Colors.gold else Colors.white
		cap.Position = UDim2.new(0.5, at.X, 0.5, at.Y + if down then 5 else 0)
	end
end

local function wasd(parent: Instance): Move
	local step = KEY + GAP
	local keys = {
		key(parent, "W", Vector2.new(0, -step / 2)),
		key(parent, "A", Vector2.new(-step, step / 2)),
		key(parent, "S", Vector2.new(0, step / 2)),
		key(parent, "D", Vector2.new(step, step / 2)),
	}
	return function(seconds)
		local now = seconds // 0.7 % #keys + 1
		for i, press in keys do
			press(i == now)
		end
	end
end

local function oneKey(parent: Instance, text: string): Move
	local press = key(parent, text, Vector2.zero, math.max(KEY, 26 + #text * 24))
	return function(seconds)
		press(seconds % 1 < 0.45)
	end
end

local function mouse(parent: Instance, turning: boolean): Move
	local size = Vector2.new(76, 116)
	local body = box(parent, "Mouse", size, Vector2.zero, Colors.white, 36)
	for _, side in { -1, 1 } do
		local used = turning and side == 1
		local button = box(body, "Button", Vector2.new(34, 46), Vector2.new(side * 18, -32), if used then Colors.gold else Colors.white, 14)
		button.ZIndex = 2
	end
	local wheel = box(body, "Wheel", Vector2.new(12, 26), Vector2.new(0, -32), if turning then Colors.white else Colors.gold, 6)
	wheel.ZIndex = 3
	return function(seconds)
		local swing = math.sin(seconds * 2.6)
		if turning then
			body.Position = UDim2.new(0.5, swing * 70, 0.5, 0)
		else
			wheel.Position = UDim2.new(0.5, 0, 0.5, -32 + swing * 9)
		end
	end
end

local function stick(parent: Instance, which: string): Move
	local base = box(parent, "Stick", Vector2.new(112, 112), Vector2.zero, Colors.inkSoft, 56)
	local knob = box(base, "Knob", Vector2.new(66, 66), Vector2.zero, Colors.gold, 33)
	letter(knob, if which == "L" then "L" else "R", 30, Colors.ink)
	return function(seconds)
		if which == "press" then
			local size = if seconds % 1 < 0.45 then 52 else 66
			knob.Size = UDim2.fromOffset(size, size)
		elseif which == "R" then
			knob.Position = UDim2.new(0.5, math.sin(seconds * 2.6) * 26, 0.5, 0)
		else
			knob.Position = UDim2.new(0.5, math.cos(seconds * 2.6) * 24, 0.5, math.sin(seconds * 2.6) * 24)
		end
	end
end

local function padButton(parent: Instance, text: string): Move
	local color = PAD_COLORS[text] or Colors.inkSoft
	local button = box(parent, "Pad", Vector2.new(84, 84), Vector2.zero, color, 42)
	letter(button, text, 44, Colors.white)
	return function(seconds)
		local size = if seconds % 1 < 0.45 then 72 else 84
		button.Size = UDim2.fromOffset(size, size)
	end
end

function KeyPictures.draw(name: string, parent: Instance): () -> ()
	local holder = C.frame({ Name = "Picture", Size = UDim2.fromScale(1, 1), Parent = parent })
	local kind, what = string.match(name, "^(%a+):?(.*)$")
	local move: Move
	if kind == "wasd" then
		move = wasd(holder)
	elseif kind == "key" then
		move = oneKey(holder, what :: string)
	elseif kind == "mouse" then
		move = mouse(holder, what == "turn")
	elseif kind == "stick" then
		move = stick(holder, what :: string)
	else
		move = padButton(holder, what :: string)
	end
	local began = os.clock()
	move(0)
	local connection = RunService.RenderStepped:Connect(function()
		move(os.clock() - began)
	end)
	return function()
		connection:Disconnect()
		holder:Destroy()
	end
end

return KeyPictures
