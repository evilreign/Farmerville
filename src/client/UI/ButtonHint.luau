--!strict
-- Points at a button on the screen: a gold rim that beats round it, and a bouncing arrow with a
-- few words. For the tutorial. (Hud.setHint does it for the buttons on the left.)
--   ButtonHint.set(button, text)   button = nil hides it
-- It is over every window, follows the button, and never takes a click itself.
local RunService = game:GetService("RunService")

local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)

local ButtonHint = {}

local Colors = Theme.Colors
local RIM = 6
local ARROW, WORDS = 60, 46 -- how high they are
local EDGE = 12

type Shown = { gui: ScreenGui, root: Frame, rim: Frame, stroke: UIStroke, arrow: TextLabel, words: Frame, text: TextLabel, connection: RBXScriptConnection }
local shown: Shown? = nil
local target: GuiObject? = nil

-- Whether the player can see it: nothing it is in is hidden.
function ButtonHint.isShown(object: Instance): boolean
	local at: Instance? = object
	while at do
		if at:IsA("GuiObject") and not at.Visible then
			return false
		elseif at:IsA("LayerCollector") then
			return at.Enabled
		end
		at = at.Parent
	end
	return false
end

local function step()
	local s = shown :: Shown
	local object = target
	local on = object ~= nil and ButtonHint.isShown(object)
	s.root.Visible = on
	if not on then
		return
	end
	local scale = C.currentScale
	local screen = s.gui.AbsoluteSize / scale
	local size = (object :: GuiObject).AbsoluteSize / scale
	local middle = ((object :: GuiObject).AbsolutePosition - s.root.AbsolutePosition) / scale + size / 2
	local beat = math.sin(os.clock() * 5)
	s.rim.Position = UDim2.fromOffset(middle.X, middle.Y)
	s.rim.Size = UDim2.fromOffset(size.X + 10 + beat * 4, size.Y + 10 + beat * 4)
	s.stroke.Thickness = RIM + beat * 1.5
	-- On the side with more room.
	local above = middle.Y - size.Y / 2 > ARROW + WORDS + 30
	local side = if above then -1 else 1
	local from = middle.Y + side * (size.Y / 2 + 14 + ARROW / 2 + (beat + 1) * 5)
	s.arrow.Rotation = if above then 0 else 180
	s.arrow.Position = UDim2.fromOffset(middle.X, from)
	local half = s.words.AbsoluteSize.X / scale / 2 + EDGE
	s.words.Position = UDim2.fromOffset(math.clamp(middle.X, math.min(half, screen.X / 2), math.max(screen.X - half, screen.X / 2)), from + side * (ARROW / 2 + WORDS / 2 - 4))
end

local function build(): Shown
	local gui, root = C.screen("FV_ButtonHint", 90, true)
	local middle = Vector2.new(0.5, 0.5)
	local rim = C.frame({ Name = "Rim", AnchorPoint = middle, Parent = root })
	Theme.corner(rim, 14)
	local arrow = C.label({
		Name = "Arrow",
		Text = "▼",
		TextSize = ARROW,
		TextColor3 = Colors.gold,
		TextXAlignment = Enum.TextXAlignment.Center,
		AnchorPoint = middle,
		Size = UDim2.fromOffset(ARROW, ARROW),
		ZIndex = 2,
		Parent = root,
	})
	Theme.textStroke(arrow, Colors.woodEdge, 3, 0)
	local words = C.pill("", Colors.gold, Colors.text, { Name = "Words", textSize = 28, stroke = Colors.goldDark, AnchorPoint = middle, ZIndex = 3, Parent = root })
	return {
		gui = gui,
		root = root,
		rim = rim,
		stroke = Theme.stroke(rim, Colors.goldBright, RIM, 0),
		arrow = arrow,
		words = words,
		text = words:FindFirstChild("Text") :: TextLabel,
		connection = RunService.RenderStepped:Connect(step),
	}
end

function ButtonHint.set(button: GuiObject?, text: string?)
	target = button
	if not button then
		if shown then
			shown.connection:Disconnect()
			shown.gui:Destroy()
			shown = nil
		end
		return
	end
	local s = shown or build()
	shown = s
	s.text.Text = text or ""
	step()
end

return ButtonHint
