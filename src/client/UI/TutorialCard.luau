-- The tutorial's note at the top of the screen: which step it is and what to do, in a few
-- large words. A gold rim beats round it, and it pops when there is something new to do.
--   TutorialCard.show({ step?, text, detail?, picture?, animals?, choices?, onPick?, button?, onButton?, onClose?, right? })
--       step: "3 of 12"; picture: a name from KeyPictures; animals: for AnimalRow, in its place;
--       choices: for PickRow, in its place too; onPick(id): one of them was pressed;
--       onClose: it has an X; right: how far right it may go, in the units of C.screen
--   TutorialCard.bounds() -> { left, right, bottom }?   of the note, in pixels
--   TutorialCard.hide()
--   TutorialCard.tip({ text, detail?, low? }) -> tip     a note over a minigame, while it waits
--       low: under the bars at the top, for a tip that is about one of them. On a short screen
--       only its text and what to do fit there, above the loops of the bull ride.
--       tip.ready(text)   what to do to go on, at the top right
--       tip.close()
-- The messages at the top of the screen go under it meanwhile (Notifications.setTop).
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local AnimalRow = require(script.Parent.AnimalRow)
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local KeyPictures = require(script.Parent.KeyPictures)
local LevelBars = require(script.Parent.LevelBars)
local Notifications = require(script.Parent.Notifications)
local PickRow = require(script.Parent.PickRow)

local TutorialCard = {}

local Colors = Theme.Colors
local Fonts = Theme.Fonts
local RIM = 5
local CLOSE = 48 -- the X
local TAG_WIDTH = 380 -- a narrower note with an X has no room for the word TUTORIAL
local GAP = 12 -- from the note to the messages under it
-- A tip is under the bars at the top of a minigame and above what comes at you in it. On a
-- phone held sideways there is no room between those, so there it goes over the bars.
local TIP_TOP, TIP_WIDTH = 130, 760
local SHORT, SHORT_TOP = 750, 14 -- lower than this is short

export type Note = { step: string?, text: string, detail: string?, picture: string?, animals: { AnimalRow.Entry }?, choices: { PickRow.Choice }?, onPick: ((id: string) -> ())?, button: string?, onButton: (() -> ())?, onClose: (() -> ())?, right: number? }

type Card = { gui: ScreenGui, note: Frame, close: GuiObject, tag: GuiObject, scale: UIScale, step: TextLabel, text: TextLabel, detail: TextLabel, picture: Frame, buttonFrame: GuiObject, button: any }
local card: Card? = nil
local pressed: () -> () = function() end
local closed: () -> () = function() end
local picked: (id: string) -> () = function() end
local limit: number? = nil
local hasRow = false -- of animals or choices
local said = "" -- the last thing to do, without its numbers: those count down

local drawn: string? = nil -- the picture that is on it
local clearPicture: () -> () = function() end

local function setPicture(c: Card, name: string?, animals: { AnimalRow.Entry }?, choices: { PickRow.Choice }?)
	local key = name
	if animals then
		key = "animals"
		for _, animal in animals do
			key = string.format("%s %s %s", key :: string, animal.species, animal.line)
		end
	elseif choices then
		key = "choices"
		for _, choice in choices do
			key = string.format("%s %s %d", key :: string, choice.id, choice.tier)
		end
	end
	if drawn == key then
		return
	end
	clearPicture()
	c.picture.Size = UDim2.new(1, 0, 0, if animals then AnimalRow.HEIGHT elseif choices then PickRow.HEIGHT else KeyPictures.HEIGHT)
	clearPicture = if animals
		then AnimalRow.draw(animals, c.picture)
		elseif choices then PickRow.draw(choices, function(id)
			picked(id)
		end, c.picture)
		elseif name then KeyPictures.draw(name, c.picture)
		else function() end
	drawn = key
	c.picture.Visible = key ~= nil
end

local function isTouch(): boolean
	return UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
end

local function build(name: string, order: number): Card
	local gui, root = C.screen(name, order)
	local touch = isTouch()
	local note = C.frame({
		Name = "Note",
		AnchorPoint = Vector2.new(0.5, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = root,
	})
	Theme.paper(note, 18)
	Theme.padding(note, 12, 18, 14, 14)
	Theme.list(note, Enum.FillDirection.Vertical, 6, Enum.HorizontalAlignment.Center)
	local rim = note:FindFirstChildOfClass("UIStroke") :: UIStroke
	rim.Color = Colors.gold
	rim.Thickness = RIM
	TweenService:Create(rim, TweenInfo.new(0.7, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { Thickness = RIM + 4, Color = Colors.goldBright }):Play()
	local scale = Instance.new("UIScale")
	scale.Parent = note

	local header = C.frame({ Name = "Header", Size = UDim2.new(1, 0, 0, 38), LayoutOrder = 1, Parent = note })
	local tag = C.pill("TUTORIAL", Colors.gold, Colors.text, { Name = "Tutorial", textSize = 26, stroke = Colors.goldDark, Parent = header })
	local step = C.label({
		Name = "Step",
		Text = "",
		FontFace = Fonts.bodyHeavy,
		TextSize = 26,
		TextColor3 = Colors.woodText,
		TextXAlignment = Enum.TextXAlignment.Right,
		Size = UDim2.fromScale(1, 1),
		Parent = header,
	})
	local close = C.closeButton(header, function()
		closed()
	end)
	close.AnchorPoint = Vector2.new(1, 0.5)
	close.Position = UDim2.new(1, 6, 0.5, 0)
	close.Size = UDim2.fromOffset(CLOSE, CLOSE)
	close.Visible = false
	local function line(name: string, order: number, font: Font, size: number, color: Color3): TextLabel
		return C.label({
			Name = name,
			LayoutOrder = order,
			Text = "",
			FontFace = font,
			TextSize = size,
			TextColor3 = color,
			TextXAlignment = Enum.TextXAlignment.Center,
			Size = UDim2.fromScale(1, 0),
			AutomaticSize = Enum.AutomaticSize.Y,
			Parent = note,
		})
	end
	local text = line("Text", 2, Fonts.western, if touch then 40 else 36, Colors.woodText)
	local picture = C.frame({ Name = "Pictures", Size = UDim2.new(1, 0, 0, KeyPictures.HEIGHT), LayoutOrder = 3, Visible = false, Parent = note })
	local detail = line("Detail", 4, Fonts.bodyBold, if touch then 28 else 22, Colors.woodTextDim)
	local buttonFrame, button = C.button({
		Name = "Button",
		style = "wood",
		textSize = 22,
		Size = UDim2.fromOffset(150, if touch then 60 else 44),
		LayoutOrder = 5,
		Parent = note,
		onClick = function()
			pressed()
		end,
	})
	return { gui = gui, note = note, close = close, tag = tag, scale = scale, step = step, text = text, detail = detail, picture = picture, buttonFrame = buttonFrame, button = button }
end

local function arrange(c: Card)
	local size = c.gui.AbsoluteSize / C.currentScale
	-- With a row of pictures it reaches down to Rebirth and Shop on a phone held upright: beside them, then.
	local right = if hasRow then math.min(limit or math.huge, size.X - DockLayout.RIGHT_CLEAR) else limit
	local place = DockLayout.note(isTouch(), size.X, size.Y, LevelBars.HEIGHT, right)
	c.note.Position = UDim2.fromOffset(place.middle, place.top)
	c.note.Size = UDim2.fromOffset(place.width, 0)
	c.tag.Visible = not c.close.Visible or place.width >= TAG_WIDTH
	-- Lower down, on a phone held upright, there is room for messages above it.
	Notifications.setTop(if place.top < 100 then place.top + c.note.AbsoluteSize.Y / C.currentScale / c.scale.Scale + GAP else nil)
end

function TutorialCard.show(note: Note)
	-- Under every window and panel, so it never covers a button of theirs.
	local c = card or build("FV_Tutorial", 8)
	card = c
	pressed = note.onButton or function() end
	closed = note.onClose or function() end
	limit = note.right
	picked = note.onPick or function() end
	hasRow = note.animals ~= nil or note.choices ~= nil
	c.close.Visible = note.onClose ~= nil
	c.step.Size = UDim2.new(1, if note.onClose then -CLOSE - 4 else 0, 1, 0)
	c.gui.Enabled = true
	local saying = (note.step or "") .. string.gsub(note.text, "%d+", "")
	if said ~= saying then
		said = saying
		c.scale.Scale = 1.2
		Theme.tween(c.scale, 0.5, { Scale = 1 }, Enum.EasingStyle.Back)
	end
	c.step.Text = note.step or ""
	c.text.Text = note.text
	c.detail.Visible = note.detail ~= nil
	c.detail.Text = note.detail or ""
	setPicture(c, note.picture, note.animals, note.choices)
	c.buttonFrame.Visible = note.button ~= nil
	if note.button then
		c.button.setText(note.button)
	end
	arrange(c)
end

function TutorialCard.bounds(): { left: number, right: number, bottom: number }?
	if not card or not card.gui.Enabled then
		return nil
	end
	local from, size = card.note.AbsolutePosition, card.note.AbsoluteSize
	local rim = (RIM + 4) * C.currentScale
	return { left = from.X - rim, right = from.X + size.X + rim, bottom = from.Y + size.Y + rim }
end

function TutorialCard.hide()
	if card and card.gui.Enabled then
		card.gui.Enabled = false
		setPicture(card, nil)
		Notifications.setTop(nil)
	end
end

export type Tip = { ready: (text: string) -> (), close: () -> () }

function TutorialCard.tip(note: { text: string, detail: string?, low: boolean? }): Tip
	local c = build("FV_TutorialTip", 46) -- over the minigames' own screens
	c.text.Text = note.text
	c.detail.Text = note.detail or ""
	c.detail.Visible = note.detail ~= nil
	c.buttonFrame.Visible = false
	local short = c.gui.AbsoluteSize.Y / C.currentScale < SHORT
	c.note.Position = UDim2.new(0.5, 0, 0, if short and not note.low then SHORT_TOP else TIP_TOP)
	c.note.Size = UDim2.fromOffset(math.min(TIP_WIDTH, c.gui.AbsoluteSize.X / C.currentScale - 32), 0)
	local brief = short and note.low == true
	if brief then
		(c.step.Parent :: Frame).Visible = false
		c.detail.Text, c.detail.Visible = "", true
	end
	c.scale.Scale = 0.7
	Theme.tween(c.scale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
	return {
		ready = function(text)
			(if brief then c.detail else c.step).Text = text
		end,
		close = function()
			c.gui:Destroy()
		end,
	}
end

return TutorialCard
