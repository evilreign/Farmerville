--!strict
-- Screens for the training minigames: the sign-up card, the words that pop up,
-- the race bar, the buttons that are up during every round, and the result card.

local UserInputService = game:GetService("UserInputService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)
local Util = require(script.Parent.Parent.Util)
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Training"):WaitForChild("Config"))

local ResultLayout = require(script.Parent.ResultLayout)

local TrainingUI = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local GREEN = Color3.fromRGB(150, 236, 116)
local RED = Color3.fromRGB(232, 92, 74)
local CENTER = Enum.TextXAlignment.Center

local TEXT = {
	strength = {
		title = "Mechanical bull",
		how = "The bull flings a disc with every buck. Press %s just as it falls into its loop. It's always the opposite way: he bucks left, you press right. Miss and you slide off, hit and you climb back.",
		start = "Climb on",
		icon = "🐂",
		round = "ride",
		keyboard = "W, A, S and D",
		gamepad = "the D-pad",
		touch = "the loop",
	},
	speed = {
		title = "Rooster race",
		how = "One long run against the rooster. Change lane with %s. Jump hurdles and mud, run around anything tall, and grab the golden boosts. A last-moment jump is a burst of speed.",
		start = "Line up",
		icon = "🐓",
		round = "race",
		keyboard = "A and D",
		gamepad = "the D-pad",
		touch = "a swipe or the arrows",
	},
}

local function controlsText(kind: string): string
	local last = UserInputService:GetLastInputType()
	local text = (TEXT :: any)[kind]
	return if last == Enum.UserInputType.Touch then text.touch elseif last == Enum.UserInputType.Gamepad1 then text.gamepad else text.keyboard
end

-- What a flawless round pays this player, worked out as the server does it
-- (TrainingService pay, LevelService.award).
function TrainingUI.roundXp(kind: Config.Kind, tier: number, boost: number): string
	local xp = math.floor(Config.fullXp(kind, tier) * boost + 1e-6)
	return if xp >= 1e7 then Util.compact(xp) else Util.commas(xp)
end

function TrainingUI.gainText(gained: number): string
	-- Rounded down, like the XP bar.
	return string.format("+%d XP", math.max(1, math.floor(gained + 1e-6)))
end

-- Red when off, green when on.
local function autoButton(props: { [string]: any }, on: boolean, onChange: (on: boolean) -> ()): (TextButton, (on: boolean) -> ())
	local styles = Theme.ButtonStyles :: any
	local offStyle = if styles.woodOff then "woodOff" else "danger"
	local onStyle = if styles.woodOn then "woodOn" else "primary"
	local state = on
	local api: any
	local button: TextButton
	local function show(value: boolean)
		state = value
		button.Text = if value then "Auto: on" else "Auto: off"
		api.setStyle(if value then onStyle else offStyle)
	end
	props.text = "Auto: off"
	props.style = offStyle
	props.onClick = function()
		show(not state)
		onChange(state)
	end
	button, api = C.button(props)
	show(on)
	return button, show
end

local function big(props: { [string]: any }): TextLabel
	props.FontFace = props.FontFace or Fonts.headingHeavy
	props.TextXAlignment = CENTER
	props.TextColor3 = props.TextColor3 or Colors.white
	local label = C.label(props)
	Theme.textStroke(label, Colors.ink, 3, 0)
	return label
end

local function card(name: string, height: number): (ScreenGui, Frame)
	local gui, root = C.screen(name, 60)
	local holder = C.frame({ Name = "Card", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.46), Size = UDim2.fromOffset(460, height), Parent = root })
	Theme.shadow(holder, Theme.Radius.large)
	C.freeMouse(holder)
	local body = C.frame({ Name = "Body", Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = holder })
	Theme.frostedPanel(body)
	Theme.padding(body, 22)
	return gui, body
end

-------------------------------------------------------------------------------
-- Sign-up card
-------------------------------------------------------------------------------
export type SignUp = {
	tier: number,
	coins: number,
	boost: number, -- what the player's gear and rebirths multiply the XP by
	maxed: string?, -- what to do about being at the limit (Levels.maxedAdvice)
	auto: boolean,
	onStart: () -> (),
	onUpgrade: () -> (),
	onAuto: (on: boolean) -> (),
	onClose: () -> (),
	onCycle: ((step: number) -> ())?, -- admins: look at another tier
}

-- Returns the function that closes it.
function TrainingUI.signUp(kind: Config.Kind, o: SignUp): () -> ()
	local text = TEXT[kind]
	local line = Config.LINES[kind]
	local now, after = line.tiers[o.tier], line.tiers[o.tier + 1]
	local gui, body = card("TrainingSignUp", 424)

	C.label({ Text = `{text.icon}  {text.title}`, FontFace = Fonts.headingHeavy, TextSize = 28, Size = UDim2.new(1, -44, 0, 34), Parent = body })
	local close = C.closeButton(body, o.onClose)
	close.AnchorPoint = Vector2.new(1, 0)
	close.Position = UDim2.fromScale(1, 0)
	C.label({
		Text = string.format(text.how, controlsText(kind)),
		TextSize = 17,
		TextColor3 = Colors.textDim,
		TextYAlignment = Enum.TextYAlignment.Top,
		Position = UDim2.fromOffset(0, 42),
		Size = UDim2.new(1, 0, 0, 84),
		Parent = body,
	})

	local function tierRow(y: number, title: string, tier: number): Frame
		local row = C.inset({ Position = UDim2.fromOffset(0, y), Size = UDim2.new(1, 0, 0, 76), Parent = body })
		C.label({ Text = title, FontFace = Fonts.heading, TextSize = 20, Position = UDim2.fromOffset(16, 12), Size = UDim2.new(1, -190, 0, 26), Parent = row })
		C.label({ Text = string.format("Up to %s XP a %s", TrainingUI.roundXp(kind, tier, o.boost), text.round), TextSize = 16, TextColor3 = Colors.textDim, Position = UDim2.fromOffset(16, 40), Size = UDim2.new(1, -190, 0, 22), Parent = row })
		return row
	end
	local mine = tierRow(134, now.name, o.tier)
	C.label({ Text = string.format("Tier %d of %d", o.tier, #line.tiers), TextSize = 16, TextXAlignment = Enum.TextXAlignment.Right, TextColor3 = Colors.textDim, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -16, if o.onCycle then 0.25 else 0.5, 0), Size = UDim2.fromOffset(160, 24), Parent = mine })
	local cycle = o.onCycle
	if cycle then
		for i, step in { -1, 1 } do
			C.button({ text = if step < 0 then "<" else ">", textSize = 22, style = "neutral", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, if i == 1 then -70 else -12, 1, -8), Size = UDim2.fromOffset(52, 36), Parent = mine, onClick = function()
				cycle(step)
			end })
		end
	end
	if after then
		local row = tierRow(218, after.name, o.tier + 1)
		local _, buy = C.button({
			text = string.format("Upgrade\n%s coins", Util.compact(after.cost)),
			textSize = 17,
			style = "gold",
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(1, -10, 0.5, 0),
			Size = UDim2.fromOffset(150, 56),
			Parent = row,
			onClick = o.onUpgrade,
		})
		buy.setEnabled(o.coins >= after.cost)
	end
	C.label({
		Text = if o.maxed then "Maxed out: no XP counts. " .. o.maxed else "",
		TextSize = 15,
		TextXAlignment = CENTER,
		TextColor3 = Colors.coralDeep,
		Position = UDim2.fromOffset(0, 298),
		Size = UDim2.new(1, 0, 0, 22),
		Parent = body,
	})
	autoButton({ textSize = 19, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(0.34, -6, 0, 54), Parent = body }, o.auto, o.onAuto)
	C.button({ Name = "Start", text = text.start, textSize = 22, AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromScale(1, 1), Size = UDim2.new(0.66, -6, 0, 54), Parent = body, onClick = o.onStart })
	return function()
		gui:Destroy()
	end
end

-------------------------------------------------------------------------------
-- During a round: auto on or off, a way out, and each bit of XP as it is earned
-------------------------------------------------------------------------------
export type Overlay = { root: Frame, gained: (text: string) -> (), destroy: () -> () }

-- Calls fn now and whenever the size of the screen changes. corners: Auto and Leave are in the
-- bottom corners, which leaves the middle to the bull's loops; a phone held upright is too
-- narrow for that. height, width: of the screen, in the pixels of `root`.
function TrainingUI.fit(root: Frame, fn: (corners: boolean, height: number, width: number) -> ())
	local function measure()
		local size = root.AbsoluteSize
		if size.X < 1 then
			local camera = workspace.CurrentCamera
			size = if camera then camera.ViewportSize else Vector2.new(1280, 760)
		end
		size /= C.currentScale
		fn(size.X >= 1100, size.Y, size.X)
	end
	root:GetPropertyChangedSignal("AbsoluteSize"):Connect(measure)
	measure()
end

-- Auto and Leave stay up from the first round to the last. In a race they take the middle of
-- the bottom of the screen: 24 to 96 pixels up, 440 wide. LevelBar is right above. On the bull
-- they are in the corners, away from the loops you tap.
function TrainingUI.overlay(kind: Config.Kind, auto: boolean, onAuto: (on: boolean) -> (), onLeave: () -> ()): Overlay
	local gui, root = C.screen("TrainingOverlay", 45)
	C.freeMouse(root)
	local autoToggle = autoButton({ textSize = 30, radius = 18, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(0.5, 30, 1, -24), Size = UDim2.fromOffset(250, 72), Parent = root }, auto, onAuto)
	local leave = C.button({ text = "Leave", textSize = 30, radius = 18, style = "neutral", AnchorPoint = Vector2.new(0, 1), Position = UDim2.new(0.5, 44, 1, -24), Size = UDim2.fromOffset(176, 72), Parent = root, onClick = onLeave })
	if kind == "strength" then
		TrainingUI.fit(root, function(corners)
			autoToggle.Position = if corners then UDim2.new(0, 274, 1, -24) else UDim2.new(0.5, 30, 1, -24)
			leave.Position = if corners then UDim2.new(1, -200, 1, -24) else UDim2.new(0.5, 44, 1, -24)
		end)
	end
	return {
		root = root,
		gained = function(text)
			-- Floats up beside the player.
			local label = big({ Text = text, TextSize = 30, TextColor3 = GREEN, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.63, 0.5), Size = UDim2.fromOffset(260, 40), Parent = root })
			Theme.tween(label, 0.9, { Position = UDim2.fromScale(0.63, 0.4) })
			task.delay(0.55, function()
				if label.Parent then
					Theme.tween(label, 0.35, { TextTransparency = 1 })
					local stroke = label:FindFirstChildOfClass("UIStroke")
					if stroke then
						Theme.tween(stroke, 0.35, { Transparency = 1 })
					end
				end
				task.wait(0.4)
				label:Destroy()
			end)
		end,
		destroy = function()
			gui:Destroy()
		end,
	}
end

-------------------------------------------------------------------------------
-- Countdown and pop-up words
-------------------------------------------------------------------------------
function TrainingUI.pop(root: Frame, text: string, color: Color3?, y: number?, seconds: number?, x: number?)
	local label = big({ Text = text, TextSize = 46, TextColor3 = color or Colors.white, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(x or 0.5, y or 0.34), Size = UDim2.fromOffset(700, 70), ZIndex = 20, Parent = root })
	local scale = Instance.new("UIScale")
	scale.Scale = 0.4
	scale.Parent = label
	Theme.tween(scale, 0.18, { Scale = 1 }, Enum.EasingStyle.Back)
	local stay = seconds or 0.7
	task.delay(stay, function()
		if label.Parent then
			Theme.tween(label, 0.25, { TextTransparency = 1, Position = label.Position - UDim2.fromScale(0, 0.05) })
			local stroke = label:FindFirstChildOfClass("UIStroke")
			if stroke then
				Theme.tween(stroke, 0.25, { Transparency = 1 })
			end
		end
		task.wait(0.3)
		label:Destroy()
	end)
end

-- The camera is about to jump to another place: covers the screen now and clears it again.
function TrainingUI.cut()
	local gui, root = C.screen("TrainingCut", 39, true)
	local cover = C.frame({ Size = UDim2.fromScale(1, 1), BackgroundTransparency = 0, BackgroundColor3 = Colors.ink, Parent = root })
	local tween = TweenService:Create(cover, TweenInfo.new(0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { BackgroundTransparency = 1 })
	tween.Completed:Once(function()
		gui:Destroy()
	end)
	tween:Play()
end

-------------------------------------------------------------------------------
-- Rooster race: the bar
-------------------------------------------------------------------------------
export type RaceBar = {
	root: Frame,
	update: (you: number, rooster: number, left: number) -> (), -- shares of the way, and the studs you have left
	left: TextButton,
	right: TextButton,
	jump: TextButton,
	destroy: () -> (),
}

-- Where the race's touch buttons go on a screen of this size, in the pixels of its root: under
-- the thumbs, at the sides. There they are beside Auto and Leave (440 wide in the middle), or
-- above them and LevelBar (up to 130) where there is no room, as on a phone held upright.
export type PadSpots = { edge: number, up: number, arrow: Vector2, gap: number, jump: Vector2 }

function TrainingUI.padSpots(width: number, height: number): PadSpots
	local side = (width - 440) / 2
	local beside = side >= 280
	local edge = if beside then math.clamp(side - 290, 12, 36) else 20
	local gap = 12
	local room = if beside then side - 10 else width * 0.52 -- for the two arrows
	return {
		edge = edge,
		up = if beside then math.clamp(height * 0.12, 48, 150) else 160,
		arrow = Vector2.new(math.clamp((room - edge - gap) / 2, 115, 150), 160),
		gap = gap,
		jump = Vector2.new(math.clamp(if beside then side - edge - 10 else width * 0.4, 230, 260), 190),
	}
end

function TrainingUI.raceBar(roosterName: string): RaceBar
	local gui, root = C.screen("TrainingRace", 40)
	local bar = C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 60), Size = UDim2.fromOffset(560, 14), BackgroundTransparency = 0.1, BackgroundColor3 = Colors.ink, Parent = root })
	Theme.corner(bar, 7)
	Theme.stroke(bar, Colors.white, 3)
	local leftLabel = big({ Text = "", TextSize = 24, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -20), Size = UDim2.fromOffset(500, 30), Parent = bar })
	C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(4, 24), BackgroundTransparency = 0, BackgroundColor3 = Colors.white, Parent = bar })
	local function token(text: string, color: Color3, z: number): Frame
		local f = C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(38, 38), BackgroundTransparency = 0, BackgroundColor3 = color, ZIndex = z, Parent = bar })
		Theme.corner(f, 999)
		Theme.stroke(f, Colors.white, 3)
		C.label({ Text = text, TextSize = 22, TextXAlignment = CENTER, Size = UDim2.fromScale(1, 1), ZIndex = z, Parent = f })
		return f
	end
	local roosterToken = token("🐓", RED, 4)
	local youToken = token("👟", Colors.sky, 5)
	local place = big({ TextSize = 26, Position = UDim2.new(0, 0, 0, 30), Size = UDim2.new(1, 0, 0, 34), Parent = bar })

	local touch = UserInputService.TouchEnabled
	local function pad(text: string, textSize: number, right: boolean): TextButton
		local b = C.button({ text = text, textSize = textSize, style = "gold", AnchorPoint = Vector2.new(if right then 1 else 0, 1), radius = 34, Parent = root })
		b.Visible = touch
		return b
	end
	local leftPad, rightPad, jumpPad = pad("<", 56, false), pad(">", 56, false), pad("JUMP", 52, true)
	TrainingUI.fit(root, function(_, height, width)
		local spots = TrainingUI.padSpots(width, height)
		local arrow, jump = spots.arrow, spots.jump
		leftPad.Size, rightPad.Size = UDim2.fromOffset(arrow.X, arrow.Y), UDim2.fromOffset(arrow.X, arrow.Y)
		leftPad.Position = UDim2.new(0, spots.edge, 1, -spots.up)
		rightPad.Position = UDim2.new(0, spots.edge + arrow.X + spots.gap, 1, -spots.up)
		jumpPad.Size = UDim2.fromOffset(jump.X, jump.Y)
		jumpPad.Position = UDim2.new(1, -spots.edge, 1, -spots.up)
	end)
	return {
		root = root,
		left = leftPad,
		right = rightPad,
		jump = jumpPad,
		update = function(you, rooster, left)
			youToken.Position = UDim2.fromScale(math.clamp(you, 0, 1), 0.5)
			roosterToken.Position = UDim2.fromScale(math.clamp(rooster, 0, 1), 0.5)
			leftLabel.Text = string.format("%d studs to go", math.max(0, math.ceil(left / 10) * 10))
			place.Text = if you >= rooster then "You're ahead!" else roosterName .. " is ahead"
			place.TextColor3 = if you >= rooster then GREEN else Color3.fromRGB(255, 196, 180)
		end,
		destroy = function()
			gui:Destroy()
		end,
	}
end

-------------------------------------------------------------------------------
-- Result card
-------------------------------------------------------------------------------
-- reply is the server's answer, with `maxed` as on the sign-up card; title and line come from the game's describe().
function TrainingUI.result(kind: Config.Kind, title: string, line: string, reply: { [string]: any }, onAgain: () -> (), onClose: () -> ()): () -> ()
	local gui, body = card("TrainingResult", 344)
	local holder = body.Parent :: Frame
	local root = holder.Parent :: Frame
	local scale = Instance.new("UIScale")
	scale.Parent = holder
	local inside = body:FindFirstChildOfClass("UIPadding") :: UIPadding

	local function words(name: string, text: string, color: Color3?, font: Font?): TextLabel
		return C.label({ Name = name, Text = text, TextSize = 17, FontFace = font, TextColor3 = color, TextXAlignment = CENTER, Parent = body })
	end
	local top = words("Title", title, nil, Fonts.headingHeavy)
	local stars = words("Stars", string.rep("★", reply.stars) .. string.rep("☆", 3 - reply.stars), Colors.gold)
	local how = words("Line", line, Colors.textDim)
	local gain = words("Gain", if reply.total > 0 then TrainingUI.gainText(reply.total) elseif reply.maxed then "Maxed out!" else "Nothing earned", Colors.leafDeep, Fonts.headingHeavy)
	local note = words(
		"Note",
		if reply.levelsGained > 0
			then string.format("You're now %s level %d.", if kind == "speed" then "Speed" else "Strength", reply.level)
			elseif reply.maxed then "No XP counts. " .. tostring(reply.maxed)
			else "",
		nil,
		Fonts.bodyBold
	)
	local again = C.button({ text = "Go again", textSize = 20, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(0.5, -6, 0, 54), Parent = body, onClick = onAgain })
	local done = C.button({ Name = "Done", text = "Done", textSize = 20, style = "neutral", AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromScale(1, 1), Size = UDim2.new(0.5, -6, 0, 54), Parent = body, onClick = onClose })

	local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
	TrainingUI.fit(root, function(_, height, width)
		local place = ResultLayout.place(width, height, C.currentScale, touch)
		local look = place.look
		holder.Position = UDim2.fromOffset(place.x, place.y)
		holder.Size = UDim2.fromOffset(look.width, look.height)
		scale.Scale = place.scale
		local edge = UDim.new(0, look.padding)
		inside.PaddingLeft, inside.PaddingRight, inside.PaddingTop, inside.PaddingBottom = edge, edge, edge, edge
		for label, slot in { [top] = look.title, [stars] = look.stars, [how] = look.line, [gain] = look.gain, [note] = look.note } do
			label.Position = UDim2.fromOffset(0, slot.y)
			label.Size = UDim2.new(1, 0, 0, slot.height)
			label.TextSize = slot.size
		end
		top.TextXAlignment = if look.inline then Enum.TextXAlignment.Left else CENTER
		stars.TextXAlignment = if look.inline then Enum.TextXAlignment.Right else CENTER
		again.Size = UDim2.new(0.5, -6, 0, look.button)
		done.Size = UDim2.new(0.5, -6, 0, look.button)
	end)
	return function()
		gui:Destroy()
	end
end

return TrainingUI
