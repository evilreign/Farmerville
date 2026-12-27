--!strict
-- Shows where on the screen to put a finger and how to move it, with a big arrow over the
-- spot. For the basics of the tutorial. It never takes a touch itself.
--   FingerHint.set(kind?)
--     "walk"   a finger pushing up in the thumbstick's corner
--     "look"   one sliding from side to side on the right
--     "zoom"   two moving apart and together
--     "menu"   no finger: the arrow points up at Roblox's own button, at the top left
local RunService = game:GetService("RunService")

local C = require(script.Parent.Components)
local HintArrow = require(script.Parent.HintArrow)
local Theme = require(script.Parent.Theme)

local FingerHint = {}

local Colors = Theme.Colors
local RING, TIP = 150, 62
local ROBLOX_BUTTON = 38 -- pixels from the left edge to its middle
-- Of the screen. Right of the buttons on the left, and above the jump button.
local SPOTS: { [string]: UDim2 } = {
	walk = UDim2.fromScale(0.23, 0.76),
	look = UDim2.fromScale(0.68, 0.66),
	zoom = UDim2.fromScale(0.6, 0.66),
}

local shown: { kind: string, gui: ScreenGui, connection: RBXScriptConnection }? = nil

local function round(parent: Instance, name: string, size: number, color: Color3, seeThrough: number): Frame
	local f = C.frame({
		Name = name,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(size, size),
		BackgroundTransparency = seeThrough,
		BackgroundColor3 = color,
		Parent = parent,
	})
	Theme.corner(f, size // 2)
	return f
end

local function fingers(root: Frame, kind: string): (seconds: number) -> ()
	local spot = C.frame({ Name = "Spot", AnchorPoint = Vector2.new(0.5, 0.5), Position = SPOTS[kind], Size = UDim2.fromOffset(RING, RING), Parent = root })
	if kind == "walk" then
		Theme.stroke(round(spot, "Ring", RING, Colors.white, 0.65), Colors.gold, 6, 0)
	end
	local tips = {}
	for i = 1, if kind == "zoom" then 2 else 1 do
		tips[i] = round(spot, "Finger", TIP, Colors.goldBright, 0.05)
		Theme.stroke(tips[i], Colors.woodEdge, 4, 0)
	end
	local arrow = HintArrow.new(HintArrow.ON_SCREEN, { Name = "Arrow", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, 0), Parent = spot })
	return function(seconds)
		-- On a phone held sideways the note is right above these two. The moving finger shows enough.
		arrow.Visible = kind == "walk" or root.AbsoluteSize.Y > root.AbsoluteSize.X
		local swing = math.sin(seconds * 3)
		arrow.Position = UDim2.new(0.5, 0, 0, -8 - math.abs(swing) * 16)
		if kind == "walk" then
			tips[1].Position = UDim2.new(0.5, 0, 0.5, -(swing + 1) * RING / 5)
		elseif kind == "look" then
			tips[1].Position = UDim2.new(0.5, swing * 100, 0.5, 0)
		else
			local apart = 40 + (swing + 1) * 45
			tips[1].Position = UDim2.new(0.5, -apart, 0.5, apart * 0.5)
			tips[2].Position = UDim2.new(0.5, apart, 0.5, -apart * 0.5)
		end
	end
end

local function menuArrow(root: Frame): (seconds: number) -> ()
	local arrow = HintArrow.new(100, { Name = "Arrow", Rotation = 180, AnchorPoint = Vector2.new(0.5, 0), Parent = root })
	return function(seconds)
		arrow.Position = UDim2.fromOffset(ROBLOX_BUTTON / C.currentScale, 4 + math.abs(math.sin(seconds * 3)) * 16)
	end
end

function FingerHint.set(kind: string?)
	if shown and shown.kind == kind then
		return
	end
	if shown then
		shown.connection:Disconnect()
		shown.gui:Destroy()
		shown = nil
	end
	if not kind then
		return
	end
	local gui, root = C.screen("FV_FingerHint", 88)
	local move: (seconds: number) -> ()
	if kind == "menu" then
		move = menuArrow(root)
	else
		move = fingers(root, kind)
	end
	local began = os.clock()
	move(0)
	shown = {
		kind = kind,
		gui = gui,
		connection = RunService.RenderStepped:Connect(function()
			move(os.clock() - began)
		end),
	}
end

return FingerHint
