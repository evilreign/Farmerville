--!strict
-- Screens for the training minigames: the sign-up card, the words that pop up,
-- the race bar, the buttons that are up during every round, and the result card.

local UserInputService = game:GetService("UserInputService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Art = require(script.Parent.Parent.UI.Art)
local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)
local Util = require(script.Parent.Parent.Util)
local Shared = ReplicatedStorage:WaitForChild("Shared")
local BullRide = require(Shared:WaitForChild("Training"):WaitForChild("BullRide"))
local Config = require(Shared:WaitForChild("Training"):WaitForChild("Config"))
local RoosterRace = require(Shared:WaitForChild("Training"):WaitForChild("RoosterRace"))
local UIArt = require(Shared:WaitForChild("Config"):WaitForChild("UIArt"))

local CardLayout = require(script.Parent.CardLayout)
local Faces = require(script.Parent.Faces)
local Streak = require(script.Parent.Streak)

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
		round = "ride",
		keyboard = "W, A, S and D",
		gamepad = "the D-pad",
		touch = "the loop",
	},
	speed = {
		title = "Rooster race",
		how = "One long run against the rooster. Change lane with %s. Jump hurdles and mud, run around anything tall, and grab the golden boosts. Jump or dodge at the last moment for a burst of speed. Don't trip, and a hot streak pays extra XP.",
		start = "Line up",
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

-- The most a round pays this player: a flawless one at the height of a hot streak. Worked out as the server does it
-- (TrainingService pay, LevelService.award).
function TrainingUI.roundXp(kind: Config.Kind, tier: number, boost: number): string
	local streak = if kind == "strength" then 1 + BullRide.MOST else RoosterRace.MAX_SHARE
	local xp = math.floor(Config.fullXp(kind, tier) * boost * streak + 1e-6)
	return if xp >= 1e5 then Util.compact(xp) else Util.commas(xp) -- short: it stands beside the Upgrade button
end

function TrainingUI.gainText(gained: number): string
	-- Rounded down, like the XP bar.
	local xp = math.max(1, math.floor(gained + 1e-6))
	return string.format("+%s XP", if xp >= 1e5 then Util.compact(xp) else Util.commas(xp))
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

local EDGE_SCALE = 0.7 -- of the board's frame

local function paperArt(frame: Frame)
	Theme.paper(frame, 8)
	if Art.back(frame, UIArt.Kit.Paper, 0.3) then
		(frame:FindFirstChildOfClass("UIStroke") :: UIStroke).Enabled = false
	end
end

type Card = { gui: ScreenGui, body: Frame, sign: TextLabel, put: (parts: { [string]: GuiObject }, place: (width: number, height: number, ui: number, touch: boolean) -> CardLayout.Place) -> () }

-- A wooden board with its title on a sign. Everything on it stands where CardLayout says.
local function card(name: string, title: string): Card
	local gui, root = C.screen(name, 60)
	local holder = C.frame({ Name = "Card", AnchorPoint = Vector2.new(0.5, 0.5), Parent = root })
	local scale = Instance.new("UIScale")
	scale.Parent = holder
	Theme.shadow(holder, Theme.Radius.large)
	C.freeMouse(holder)
	local body = C.frame({ Name = "Body", Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = holder })
	if not Art.board(body, EDGE_SCALE) then
		Theme.woodWall(body, Theme.Radius.large)
	end
	local plate = C.frame({ Name = "Sign", ZIndex = 4, Parent = body })
	Theme.shadow(plate, 12, 0.8, 4)
	local wood = C.frame({ Name = "Wood", Size = UDim2.fromScale(1, 1), Parent = plate })
	if not Art.back(wood, UIArt.Kit.Sign, 0.3) then
		Theme.woodSign(wood, 12)
	end
	local sign = C.label({ Name = "Title", Text = title, FontFace = Fonts.western, TextColor3 = Colors.woodText, TextXAlignment = CENTER, Position = UDim2.fromOffset(32, 0), Size = UDim2.new(1, -64, 1, 0), ZIndex = 2, Parent = wood })

	local function stand(part: GuiObject, box: CardLayout.Box)
		part.AnchorPoint = Vector2.zero
		part.Position = UDim2.fromOffset(box.x, box.y)
		part.Size = UDim2.fromOffset(box.width, box.height)
		if box.size and (part:IsA("TextLabel") or part:IsA("TextButton")) then
			part.TextSize = box.size
			local face = part:FindFirstChild("Text") -- a button with a picture has its words on a label
			if face and face:IsA("TextLabel") then
				face.TextSize = box.size
			end
		end
	end
	return {
		gui = gui,
		body = body,
		sign = sign,
		put = function(parts, place)
			local touch = UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled
			TrainingUI.fit(root, function(_, height, width)
				local at = place(width, height, C.currentScale, touch)
				holder.Position = UDim2.fromOffset(at.x, at.y)
				holder.Size = UDim2.fromOffset(at.look.width, at.look.height)
				scale.Scale = at.scale
				stand(plate, at.look.sign)
				sign.TextSize = at.look.sign.size :: number
				for key, part in parts do
					stand(part, at.look.boxes[key])
				end
			end)
		end,
	}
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
	local board = card("TrainingSignUp", text.title)
	local body = board.body
	local parts: { [string]: GuiObject } = {}

	local close = C.closeButton(body, o.onClose, true)
	close.AnchorPoint = Vector2.new(1, 0)
	close.Position = UDim2.new(1, -4, 0, -10)
	close.ZIndex = 5
	local paper = C.frame({ Name = "Paper", Parent = body })
	paperArt(paper)
	parts.Paper = paper
	parts.How = C.label({ Name = "How", Text = string.format(text.how, controlsText(kind)), TextColor3 = Colors.woodText, FontFace = Fonts.bodyBold, ZIndex = 2, Parent = body })

	local function tierRow(name: string, title: string, tier: number, right: number): Frame -- right: kept free there
		local row = C.frame({ Name = name, Parent = body })
		paperArt(row)
		Faces.portrait(row, kind, tier, { Position = UDim2.new(0, 11, 0.5, -27), Size = UDim2.fromOffset(54, 54) })
		-- The longest name, "Thunderplume's Cloud Kingdom", has to shrink to fit beside the button.
		local called = C.label({ Name = "Name", Text = title, FontFace = Fonts.western, TextScaled = true, TextColor3 = Colors.woodText, Position = UDim2.fromOffset(74, 12), Size = UDim2.new(1, -74 - right, 0, 26), Parent = row })
		local largest = Instance.new("UITextSizeConstraint")
		largest.MaxTextSize = 17
		largest.Parent = called
		local gives = C.frame({ Name = "Gives", Position = UDim2.fromOffset(74, 38), Size = UDim2.new(1, -74 - right, 0, 22), Parent = row })
		local list = Instance.new("UIListLayout")
		list.FillDirection = Enum.FillDirection.Horizontal
		list.VerticalAlignment = Enum.VerticalAlignment.Center
		list.SortOrder = Enum.SortOrder.LayoutOrder
		list.Padding = UDim.new(0, 3)
		list.Parent = gives
		C.label({ Name = "Xp", Text = string.format("Up to %s XP a %s", TrainingUI.roundXp(kind, tier, o.boost), text.round), TextSize = 16, TextWrapped = false, AutomaticSize = Enum.AutomaticSize.X, TextColor3 = Colors.woodTextDim, FontFace = Fonts.bodyBold, LayoutOrder = 1, Size = UDim2.new(0, 0, 1, 0), Parent = gives })
		Art.icon(gives, if kind == "speed" then UIArt.Icons.Boot else UIArt.Icons.Dumbbell, { LayoutOrder = 2, Size = UDim2.fromOffset(22, 22) })
		return row
	end
	local mine = tierRow("Mine", now.name, o.tier, 124)
	parts.Mine = mine
	C.label({ Text = string.format("Tier %d of %d", o.tier, #line.tiers), TextSize = 16, FontFace = Fonts.bodyBold, TextXAlignment = Enum.TextXAlignment.Right, TextColor3 = Colors.woodTextDim, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -20, if o.onCycle then 0.25 else 0.5, 0), Size = UDim2.fromOffset(104, 24), Parent = mine })
	local cycle = o.onCycle
	if cycle then
		for i, step in { -1, 1 } do
			C.button({ text = if step < 0 then "<" else ">", textSize = 22, style = "wood", art = true, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, if i == 1 then -74 else -16, 1, -7), Size = UDim2.fromOffset(52, 34), Parent = mine, onClick = function()
				cycle(step)
			end })
		end
	end
	if after then
		local row = tierRow("Next", after.name, o.tier + 1, 138)
		parts.Next = row
		local _, buy = C.button({
			Name = "Upgrade", -- the tutorial points at it (Tutorial/Hands.luau)
			text = string.format("Upgrade\n%s coins", Util.compact(after.cost)),
			textSize = 16,
			style = "gold",
			art = true,
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(1, -14, 0.5, 0),
			Size = UDim2.fromOffset(120, 54),
			Parent = row,
			onClick = o.onUpgrade,
		})
		buy.setEnabled(o.coins >= after.cost)
	end
	local maxed = C.label({
		Name = "Maxed",
		Text = if o.maxed then "Maxed out: no XP counts. " .. o.maxed else "",
		FontFace = Fonts.bodyHeavy,
		TextXAlignment = CENTER,
		TextColor3 = Colors.white,
		BackgroundTransparency = 0,
		BackgroundColor3 = Colors.coralDeep,
		Visible = o.maxed ~= nil,
		Parent = body,
	})
	Theme.corner(maxed, 8)
	parts.Maxed = maxed
	parts.Auto = autoButton({ Name = "Auto", Parent = body }, o.auto, o.onAuto)
	parts.Start = C.button({ Name = "Start", text = text.start, style = "gold", art = true, font = Fonts.western, Parent = body, onClick = o.onStart })
	board.put(parts, CardLayout.signUp)
	return function()
		board.gui:Destroy()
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
function TrainingUI.pop(root: Frame, text: string, color: Color3?, y: number?, seconds: number?, x: number?, size: number?)
	local label = big({ Text = text, TextSize = size or 46, TextColor3 = color or Colors.white, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(x or 0.5, y or 0.34), Size = UDim2.fromOffset(700, 70), ZIndex = 20, Parent = root })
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

-- Small words in the world over what they are about, so that the middle of the screen stays clear.
function TrainingUI.above(parent: Instance, position: Vector3, text: string, color: Color3?, seconds: number?)
	local spot = Instance.new("Part")
	spot.Name = "Words"
	spot.Anchored = true
	spot.CanCollide, spot.CanTouch, spot.CanQuery, spot.CastShadow = false, false, false, false
	spot.Transparency = 1
	spot.Size = Vector3.one * 0.2
	spot.CFrame = CFrame.new(position)
	local gui = Instance.new("BillboardGui")
	gui.Adornee = spot
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.Size = UDim2.fromOffset(260, 30)
	gui.Parent = spot
	local label = big({ Text = text, TextSize = 20, TextColor3 = color or Colors.white, Size = UDim2.fromScale(1, 1), Parent = gui })
	local stroke = label:FindFirstChildOfClass("UIStroke")
	if stroke then
		stroke.Thickness = 2
	end
	spot.Parent = parent
	Theme.tween(gui, 0.8, { StudsOffsetWorldSpace = Vector3.new(0, 1.2, 0) })
	task.delay(seconds or 0.9, function()
		spot:Destroy()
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
	streak: (count: number, bonus: number) -> (), -- things right in a row, and the extra XP they give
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
	local edge = Theme.stroke(bar, Colors.white, 3)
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
	-- Between the streak and its extra XP, so a long name makes it smaller.
	local place = big({ TextScaled = true, Position = UDim2.new(0, 138, 0, 30), Size = UDim2.new(1, -276, 0, 34), Parent = bar })
	local largest = Instance.new("UITextSizeConstraint")
	largest.MaxTextSize = 26
	largest.Parent = place
	local showStreak = Streak.new(bar, UDim2.new(0, 64, 0, 20), UDim2.new(1, -62, 0, 44), 0.76) -- above NO XP! (LevelBar)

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
			leftLabel.Text = string.format("%s to go", Util.length(math.max(0, math.ceil(left / 20) * 20)))
			place.Text = if you >= rooster then "You're ahead!" else roosterName .. " is ahead"
			place.TextColor3 = if you >= rooster then GREEN else Color3.fromRGB(255, 196, 180)
		end,
		streak = function(count, bonus)
			edge.Color = showStreak(count, RoosterRace.HOT, bonus, RoosterRace.MOST) or Colors.white
		end,
		destroy = function()
			gui:Destroy()
		end,
	}
end

-------------------------------------------------------------------------------
-- Result card
-------------------------------------------------------------------------------
-- One of the three stars, in its third of the row. The middle one is a little larger.
local function starAt(row: Frame, i: number, won: boolean)
	local size = if i == 2 then 1 else 0.84
	local third = C.frame({ Name = "Star" .. i, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale((i - 0.5) / 3, if i == 2 then 0.48 else 0.56), Size = UDim2.fromScale(size / 3 * 1.08, size), Parent = row })
	local picture = if won then UIArt.Icons.Star else UIArt.Icons.StarEmpty
	if not Art.icon(third, picture, {}) then
		C.label({ Text = if won then "★" else "☆", TextScaled = true, TextColor3 = Colors.goldDark, TextXAlignment = CENTER, Size = UDim2.fromScale(1, 1), Parent = third })
	end
end

-- reply is the server's answer, with `maxed` as on the sign-up card; title and line come from the game's describe().
function TrainingUI.result(kind: Config.Kind, title: string, line: string, reply: { [string]: any }, onAgain: () -> (), onClose: () -> ()): () -> ()
	local board = card("TrainingResult", title)
	local body = board.body
	local parts: { [string]: GuiObject } = {}
	local paper = C.frame({ Name = "Paper", Parent = body })
	paperArt(paper)
	parts.Paper = paper

	local function words(name: string, text: string, color: Color3, font: Font)
		parts[name] = C.label({ Name = name, Text = text, FontFace = font, TextColor3 = color, TextXAlignment = CENTER, ZIndex = 2, Parent = body })
	end
	local stars = C.frame({ Name = "Stars", ZIndex = 2, Parent = body })
	for i = 1, 3 do
		starAt(stars, i, i <= reply.stars)
	end
	parts.Stars = stars
	words("Line", line, Colors.woodTextDim, Fonts.bodyBold)
	words("Gain", if reply.total > 0 then TrainingUI.gainText(reply.total) elseif reply.maxed then "Maxed out!" else "Nothing earned", if reply.total <= 0 and reply.maxed then Colors.woodBad else Colors.woodGood, Fonts.western)
	words(
		"Note",
		if reply.levelsGained > 0 and reply.maxed
			then "Maxed out! " .. tostring(reply.maxed)
			elseif reply.levelsGained > 0 then string.format("You're now %s level %d.", if kind == "speed" then "Speed" else "Strength", reply.level)
			elseif reply.maxed then "No XP counts. " .. tostring(reply.maxed)
			else "",
		Colors.woodText,
		Fonts.bodyHeavy
	)
	parts.Again = C.button({ Name = "Again", text = "Go again", style = if reply.maxed then "wood" else "gold", art = true, font = Fonts.western, Parent = body, onClick = onAgain })
	parts.Done = C.button({ Name = "Done", text = "Done", style = if reply.maxed then "gold" else "wood", art = true, font = Fonts.western, Parent = body, onClick = onClose })
	board.put(parts, CardLayout.result)
	return function()
		board.gui:Destroy()
	end
end

return TrainingUI
