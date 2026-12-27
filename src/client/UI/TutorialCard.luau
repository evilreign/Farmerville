-- The tutorial's note at the right edge of the screen: which step and what to do.
--   TutorialCard.show({ step?, title, text, button?, onButton? })   step: "Step 2 of 11"
--   TutorialCard.hide()
local UserInputService = game:GetService("UserInputService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local LevelBars = require(script.Parent.LevelBars)
local State = require(script.Parent.Parent.State)

local TutorialCard = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local WIDTH = 330

export type Note = { step: string?, title: string, text: string, button: string?, onButton: (() -> ())? }

type Card = { gui: ScreenGui, note: Frame, scale: UIScale, step: TextLabel, title: TextLabel, text: TextLabel, buttonFrame: GuiObject, button: any }
local card: Card? = nil
local pressed: () -> () = function() end

local function build(): Card
	-- Under every window and panel, so it never covers a button of theirs.
	local gui, root = C.screen("FV_Tutorial", 8)
	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	local note = C.frame({
		Name = "Note",
		AnchorPoint = if touch then Vector2.new(1, 0) else Vector2.new(1, 0.5),
		Size = UDim2.fromOffset(WIDTH, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = root,
	})
	Theme.paper(note, 12)
	Theme.padding(note, 12, 16, 12, 16)
	Theme.list(note, Enum.FillDirection.Vertical, 6)
	local scale = Instance.new("UIScale")
	scale.Parent = note
	local function line(name: string, order: number, props: { [string]: any }): TextLabel
		props.Name = name
		props.LayoutOrder = order
		props.Text = ""
		props.Size = UDim2.fromScale(1, 0)
		props.AutomaticSize = Enum.AutomaticSize.Y
		props.Parent = note
		return C.label(props)
	end
	local step = line("Step", 1, { FontFace = Fonts.bodyBold, TextSize = 16, TextColor3 = Colors.woodTextDim })
	local title = line("Title", 2, { FontFace = Fonts.western, TextSize = 24, TextColor3 = Colors.woodText })
	local text = line("Text", 3, { TextSize = if touch then 21 else 18, TextColor3 = Colors.woodText })
	local buttonFrame, button = C.button({
		Name = "Button",
		style = "wood",
		textSize = 17,
		Size = UDim2.fromOffset(110, if touch then 48 else 36),
		LayoutOrder = 4,
		Parent = note,
		onClick = function()
			pressed()
		end,
	})
	return { gui = gui, note = note, scale = scale, step = step, title = title, text = text, buttonFrame = buttonFrame, button = button }
end

-- Clear of the buttons around it, and of the "Ready!" beside Rebirth, which comes and goes.
local function arrange(c: Card)
	local size = c.gui.AbsoluteSize / C.currentScale
	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	local right, top = DockLayout.note(touch, size.X, size.Y, LevelBars.HEIGHT, State.current.rebirth.ready)
	c.note.Position = if top then UDim2.new(1, -right, 0, top) else UDim2.new(1, -right, 0.46, 0)
end

function TutorialCard.show(note: Note)
	local c = card or build()
	card = c
	pressed = note.onButton or function() end
	arrange(c)
	c.gui.Enabled = true
	if c.title.Text ~= note.title then
		c.scale.Scale = 1.08 -- a small pop: there is something new to read
		Theme.tween(c.scale, 0.35, { Scale = 1 }, Enum.EasingStyle.Back)
	end
	c.step.Visible = note.step ~= nil
	c.step.Text = note.step or ""
	c.title.Text = note.title
	c.text.Text = note.text
	c.buttonFrame.Visible = note.button ~= nil
	if note.button then
		c.button.setText(note.button)
	end
end

function TutorialCard.hide()
	if card then
		card.gui.Enabled = false
	end
end

return TutorialCard
