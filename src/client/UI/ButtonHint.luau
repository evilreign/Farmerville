--!strict
-- Points at a button on the screen: a gold rim that beats round it, and a bouncing arrow with a
-- few words. For the tutorial. (Hud.setHint does it for the buttons on the left.)
--   ButtonHint.set(button, text, note?)   button = nil hides it
--       note() -> { left, right, bottom } in pixels: a note at the top to stay clear of
--   ButtonHint.place(top, bottom, height, clear) -> side, size   where the arrow goes: -1 above
--       the button, 1 under it; and how big, 1 or less. clear: how far down the note reaches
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
local NEEDS = ARROW + WORDS + 30 -- from the button to the far end of the words
local SMALLEST = 0.55

export type Note = { left: number, right: number, bottom: number }

type Shown = { gui: ScreenGui, root: Frame, rim: Frame, stroke: UIStroke, arrow: TextLabel, arrowScale: UIScale, words: Frame, wordsScale: UIScale, text: TextLabel, connection: RBXScriptConnection }
local shown: Shown? = nil
local target: GuiObject? = nil
local noteOf: (() -> Note?)? = nil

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

function ButtonHint.place(top: number, bottom: number, height: number, clear: number): (number, number)
	local above, under = top - clear, height - bottom
	if above > NEEDS then
		return -1, 1
	elseif under > NEEDS or clear == 0 then
		return 1, 1
	end
	-- Room for neither: the roomier side, and smaller.
	return if above >= under then -1 else 1, math.clamp(math.max(above, under) / NEEDS, SMALLEST, 1)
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
	local half = s.words.AbsoluteSize.X / scale / 2 + EDGE
	local x = math.clamp(middle.X, math.min(half, screen.X / 2), math.max(screen.X - half, screen.X / 2))
	local clear = 0
	local note = noteOf and noteOf()
	if note then
		local left, right = (note.left - s.root.AbsolutePosition.X) / scale, (note.right - s.root.AbsolutePosition.X) / scale
		local reach = math.max(half, ARROW / 2)
		if x + reach > left and x - reach < right then
			clear = (note.bottom - s.root.AbsolutePosition.Y) / scale
		end
	end
	local side, big = ButtonHint.place(middle.Y - size.Y / 2, middle.Y + size.Y / 2, screen.Y, clear)
	local from = middle.Y + side * (size.Y / 2 + (14 + ARROW / 2 + (beat + 1) * 9) * big)
	s.arrowScale.Scale = HintArrow.scaleOf(ARROW) * big
	s.wordsScale.Scale = big
	s.arrow.Rotation = if side < 0 then 0 else 180
	s.arrow.Position = UDim2.fromOffset(middle.X, from)
	s.words.Position = UDim2.fromOffset(x, from + side * (ARROW / 2 + WORDS / 2 - 4) * big)
end

local function build(): Shown
	local gui, root = C.screen("FV_ButtonHint", 90, true)
	local middle = Vector2.new(0.5, 0.5)
	local rim = C.frame({ Name = "Rim", AnchorPoint = middle, Parent = root })
	Theme.corner(rim, 14)
	local arrow = HintArrow.new(ARROW, { Name = "Arrow", AnchorPoint = middle, ZIndex = 2, Parent = root })
	local words = C.pill("", Colors.gold, Colors.text, { Name = "Words", textSize = 36, stroke = Colors.goldDark, AnchorPoint = middle, ZIndex = 3, Parent = root })
	local wordsScale = Instance.new("UIScale")
	wordsScale.Parent = words
	return {
		gui = gui,
		root = root,
		rim = rim,
		stroke = Theme.stroke(rim, Colors.goldBright, RIM, 0),
		arrow = arrow,
		arrowScale = arrow:FindFirstChildOfClass("UIScale") :: UIScale,
		words = words,
		wordsScale = wordsScale,
		text = words:FindFirstChild("Text") :: TextLabel,
		connection = RunService.RenderStepped:Connect(step),
	}
end

function ButtonHint.set(button: GuiObject?, text: string?, note: (() -> Note?)?)
	target = button
	noteOf = note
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
