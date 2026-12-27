--!strict
-- Points at a button on the screen: a gold rim that beats round it, and a bouncing arrow with a
-- few words. For the tutorial. (Hud.setHint does it for the buttons on the left.)
--   ButtonHint.set(button, text)   button = nil hides it
-- It is over every window, follows the button, and never takes a click itself.
local RunService = game:GetService("RunService")

local C = require(script.Parent.Components)
local HintArrow = require(script.Parent.HintArrow)
local Theme = require(script.Parent.Theme)

local ButtonHint = {}

local Colors = Theme.Colors
local RIM = 6
local ARROW, WORDS = HintArrow.ON_SCREEN, 56 -- how high they are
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

-- The middle of a button on the screen, in pixels. nil: behind the camera.
local function middleOf(object: GuiObject): Vector2?
	local middle = object.AbsolutePosition + object.AbsoluteSize / 2
	local board = object:FindFirstAncestorWhichIsA("BillboardGui")
	if not board then
		return middle
	end
	-- On a board in the world, positions are only true to each other: count from the frame that
	-- fills it, which is where the board is.
	local fills: Instance = object
	while fills.Parent ~= board do
		fills = fills.Parent :: Instance
	end
	local on = board.Adornee
	local camera = workspace.CurrentCamera
	if not camera or not on or not on:IsA("BasePart") then
		return nil
	end
	local at = camera:WorldToScreenPoint(on.Position + board.StudsOffsetWorldSpace)
	local whole = fills :: GuiObject
	return if at.Z > 0 then Vector2.new(at.X, at.Y) + middle - whole.AbsolutePosition - whole.AbsoluteSize / 2 else nil
end

local function step()
	local s = shown :: Shown
	local object = target
	local spot = if object and ButtonHint.isShown(object) then middleOf(object) else nil
	s.root.Visible = spot ~= nil
	if not spot then
		return
	end
	local scale = C.currentScale
	local screen = s.gui.AbsoluteSize / scale
	local size = (object :: GuiObject).AbsoluteSize / scale
	local middle = (spot - s.root.AbsolutePosition) / scale
	local beat = math.sin(os.clock() * 5)
	s.rim.Position = UDim2.fromOffset(middle.X, middle.Y)
	s.rim.Size = UDim2.fromOffset(size.X + 10 + beat * 4, size.Y + 10 + beat * 4)
	s.stroke.Thickness = RIM + beat * 1.5
	-- On the side with more room.
	local above = middle.Y - size.Y / 2 > ARROW + WORDS + 30
	local side = if above then -1 else 1
	local from = middle.Y + side * (size.Y / 2 + 14 + ARROW / 2 + (beat + 1) * 9)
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
	local arrow = HintArrow.new(ARROW, { Name = "Arrow", AnchorPoint = middle, ZIndex = 2, Parent = root })
	local words = C.pill("", Colors.gold, Colors.text, { Name = "Words", textSize = 36, stroke = Colors.goldDark, AnchorPoint = middle, ZIndex = 3, Parent = root })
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
