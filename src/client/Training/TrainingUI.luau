--!strict
-- Screens for the training minigames: the sign-up card, the countdown, the
-- result card, and the two in-game displays (rope gauge and race bar).

local UserInputService = game:GetService("UserInputService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Training"):WaitForChild("Config"))

local TrainingUI = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local BAND = Color3.fromRGB(112, 196, 92)
local BAND_ON = Color3.fromRGB(150, 236, 116)
local RED = Color3.fromRGB(232, 92, 74)
local CENTER = Enum.TextXAlignment.Center

local TEXT = {
	strength = {
		title = "Stump pull",
		how = "Hold %s to haul on the rope, and let go to ease off. Keep the marker in the green band. When a root cracks, press again just as the ring closes.",
		start = "Grab the rope",
		icon = "💪",
	},
	speed = {
		title = "Rooster race",
		how = "Two laps against the rooster. %s to change lane, jump hurdles and mud, dodge the hay and grab the golden corn. A last-moment jump gives you a burst of speed.",
		start = "Line up",
		icon = "👟",
	},
}

local function controlsText(kind: string): string
	local last = UserInputService:GetLastInputType()
	if last == Enum.UserInputType.Touch then
		return if kind == "strength" then "the big button" else "Use the arrow buttons"
	elseif last == Enum.UserInputType.Gamepad1 then
		return if kind == "strength" then "A" else "D-pad left and right"
	end
	return if kind == "strength" then "Space (or the mouse)" else "A and D"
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
	local body = C.frame({ Name = "Body", Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = holder })
	Theme.frostedPanel(body)
	Theme.padding(body, 22)
	return gui, body
end

-------------------------------------------------------------------------------
-- Sign-up card
-------------------------------------------------------------------------------
-- onStart(tier) / onClose(). Returns the function that closes it.
function TrainingUI.signUp(kind: Config.Kind, level: number, limit: number, onStart: (number) -> (), onClose: () -> ()): () -> ()
	local text = TEXT[kind]
	local tiers = Config.tiers(kind)
	local gui, body = card("TrainingSignUp", 372)
	local tier = Config.bestTier(kind, level)

	C.label({ Text = `{text.icon}  {text.title}`, FontFace = Fonts.headingHeavy, TextSize = 28, Size = UDim2.new(1, -44, 0, 34), Parent = body })
	C.closeButton(body, onClose)
	C.label({
		Text = string.format(text.how, controlsText(kind)),
		TextSize = 17,
		TextColor3 = Colors.textDim,
		TextYAlignment = Enum.TextYAlignment.Top,
		Position = UDim2.fromOffset(0, 44),
		Size = UDim2.new(1, 0, 0, 86),
		Parent = body,
	})

	local pick = C.inset({ Position = UDim2.fromOffset(0, 138), Size = UDim2.new(1, 0, 0, 92), Parent = body })
	local nameLabel = C.label({ FontFace = Fonts.heading, TextSize = 22, TextXAlignment = CENTER, Position = UDim2.fromOffset(60, 14), Size = UDim2.new(1, -120, 0, 28), Parent = pick })
	local infoLabel = C.label({ TextSize = 16, TextXAlignment = CENTER, TextColor3 = Colors.textDim, Position = UDim2.fromOffset(60, 46), Size = UDim2.new(1, -120, 0, 24), Parent = pick })
	local note = C.label({ TextSize = 15, TextXAlignment = CENTER, TextColor3 = Colors.coralDeep, Position = UDim2.fromOffset(0, 234), Size = UDim2.new(1, 0, 0, 24), Parent = body })
	local _, startApi = C.button({
		text = text.start,
		textSize = 22,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.fromScale(0.5, 1),
		Size = UDim2.new(1, 0, 0, 56),
		Parent = body,
		onClick = function()
			onStart(tier)
		end,
	})
	local show: () -> ()
	local function step(by: number)
		tier = math.clamp(tier + by, 1, #tiers)
		show()
	end
	local _, back = C.button({ text = "<", textSize = 24, style = "neutral", AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 10, 0.5, 0), Size = UDim2.fromOffset(46, 52), Parent = pick, onClick = function() step(-1) end })
	local _, forward = C.button({ text = ">", textSize = 24, style = "neutral", AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -10, 0.5, 0), Size = UDim2.fromOffset(46, 52), Parent = pick, onClick = function() step(1) end })
	show = function()
		local t = tiers[tier]
		local open = level >= t.level
		nameLabel.Text = t.name
		infoLabel.Text = if open then string.format("Up to %d XP a round", math.floor(Config.PERFECT_XP * t.xp + 0.5)) else string.format("Unlocks at %s level %d", kind, t.level)
		back.setEnabled(tier > 1)
		forward.setEnabled(tier < #tiers)
		startApi.setEnabled(open)
		note.Text = if level >= limit then "You're at your level limit. Rebirth to earn more XP." else ""
	end
	show()
	return function()
		gui:Destroy()
	end
end

-------------------------------------------------------------------------------
-- Countdown and pop-up words
-------------------------------------------------------------------------------
function TrainingUI.pop(root: Frame, text: string, color: Color3?, y: number?, seconds: number?)
	local label = big({ Text = text, TextSize = 46, TextColor3 = color or Colors.white, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, y or 0.34), Size = UDim2.fromOffset(700, 70), ZIndex = 20, Parent = root })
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

-------------------------------------------------------------------------------
-- Stump pull: the gauge
-------------------------------------------------------------------------------
export type Gauge = {
	root: Frame,
	update: (tension: number, band: number, half: number, inBand: boolean, fraying: boolean) -> (),
	progress: (progress: number, wear: number) -> (),
	ring: (left: number?, perfect: boolean) -> (), -- seconds-ish left as 0..1, nil hides it
	button: TextButton,
	destroy: () -> (),
}

function TrainingUI.gauge(roots: number, title: string): Gauge
	local gui, root = C.screen("TrainingGauge", 40)
	local H = 380
	local frame = C.frame({ AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0.5, 190, 0.5, 0), Size = UDim2.fromOffset(58, H), BackgroundTransparency = 0.1, BackgroundColor3 = Colors.ink, Parent = root })
	Theme.corner(frame, 16)
	Theme.stroke(frame, Colors.white, 3)
	local bandFrame = C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.new(1, -10, 0.3, 0), BackgroundTransparency = 0, BackgroundColor3 = BAND, Parent = frame })
	Theme.corner(bandFrame, 10)
	local marker = C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.new(1, 22, 0, 10), BackgroundTransparency = 0, BackgroundColor3 = Colors.white, ZIndex = 3, Parent = frame })
	Theme.corner(marker, 5)
	Theme.stroke(marker, Colors.ink, 2)
	big({ Text = "Rope", TextSize = 20, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -8), Size = UDim2.fromOffset(100, 26), Parent = frame })

	local top = C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 46), Size = UDim2.fromOffset(520, 30), BackgroundTransparency = 0.1, BackgroundColor3 = Colors.ink, Parent = root })
	Theme.corner(top, 15)
	Theme.stroke(top, Colors.white, 3)
	big({ Text = title, TextSize = 24, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -6), Size = UDim2.fromOffset(500, 30), Parent = top })
	local fill = C.frame({ Position = UDim2.fromOffset(4, 4), Size = UDim2.new(0, 0, 1, -8), BackgroundTransparency = 0, BackgroundColor3 = Colors.gold, Parent = top })
	Theme.corner(fill, 11)
	for i = 1, roots - 1 do
		C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.fromScale(i / roots, 0), Size = UDim2.new(0, 4, 1, 0), BackgroundTransparency = 0, BackgroundColor3 = Colors.white, ZIndex = 3, Parent = top })
	end
	local rope = C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 10), Size = UDim2.fromOffset(300, 14), BackgroundTransparency = 0.2, BackgroundColor3 = Colors.ink, Visible = false, Parent = top })
	Theme.corner(rope, 7)
	local ropeFill = C.frame({ Size = UDim2.fromScale(0, 1), BackgroundTransparency = 0, BackgroundColor3 = RED, Parent = rope })
	Theme.corner(ropeFill, 7)
	local ropeText = big({ Text = "The rope is fraying!", TextSize = 18, Position = UDim2.new(0, 0, 1, 2), Size = UDim2.new(1, 0, 0, 24), TextColor3 = Color3.fromRGB(255, 196, 180), Parent = rope })

	-- The heave ring: closes onto the target.
	local target = C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(110, 110), Visible = false, Parent = root })
	Theme.corner(target, 999)
	Theme.stroke(target, Colors.white, 7)
	local closing = C.frame({ AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), Parent = target })
	Theme.corner(closing, 999)
	local closingStroke = Theme.stroke(closing, Colors.gold, 6)
	big({ Text = "HEAVE!", TextSize = 26, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(160, 40), Parent = target })

	-- The whole lower half works as the button on touch screens.
	local touch = UserInputService.TouchEnabled
	local button = C.button({ text = "PULL", textSize = 30, style = "gold", AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -40, 1, -50), Size = UDim2.fromOffset(170, 130), radius = 40, Parent = root })
	button.Visible = touch

	return {
		root = root,
		button = button,
		update = function(tension, band, half, inBand, fraying)
			bandFrame.Position = UDim2.fromScale(0.5, 1 - band)
			bandFrame.Size = UDim2.new(1, -10, half * 2, 0)
			bandFrame.BackgroundColor3 = if inBand then BAND_ON else BAND
			marker.Position = UDim2.fromScale(0.5, 1 - tension)
			marker.BackgroundColor3 = if fraying then RED else Colors.white
		end,
		progress = function(progress, wear)
			fill.Size = UDim2.new(progress, if progress > 0.02 then -8 else 0, 1, -8)
			rope.Visible = wear > 0.02
			ropeFill.Size = UDim2.fromScale(wear, 1)
			ropeText.Visible = wear > 0.35
		end,
		ring = function(left, perfect)
			target.Visible = left ~= nil
			if left then
				local s = 1 + math.max(left, 0) * 2.2
				closing.Size = UDim2.fromScale(s, s)
				closingStroke.Color = if perfect then BAND_ON else Colors.gold
			end
		end,
		destroy = function()
			gui:Destroy()
		end,
	}
end

-------------------------------------------------------------------------------
-- Rooster race: the bar
-------------------------------------------------------------------------------
export type RaceBar = {
	root: Frame,
	update: (you: number, rooster: number, lap: number, laps: number) -> (),
	left: TextButton,
	right: TextButton,
	jump: TextButton,
	destroy: () -> (),
}

function TrainingUI.raceBar(roosterName: string): RaceBar
	local gui, root = C.screen("TrainingRace", 40)
	local bar = C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 60), Size = UDim2.fromOffset(560, 14), BackgroundTransparency = 0.1, BackgroundColor3 = Colors.ink, Parent = root })
	Theme.corner(bar, 7)
	Theme.stroke(bar, Colors.white, 3)
	local lapLabel = big({ Text = "Lap 1 of 2", TextSize = 24, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -20), Size = UDim2.fromOffset(500, 30), Parent = bar })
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
	local function pad(text: string, anchor: Vector2, position: UDim2, size: number): TextButton
		local b = C.button({ text = text, textSize = 34, style = "gold", AnchorPoint = anchor, Position = position, Size = UDim2.fromOffset(size, 110), radius = 34, Parent = root })
		b.Visible = touch
		return b
	end
	return {
		root = root,
		left = pad("<", Vector2.new(0, 1), UDim2.new(0, 36, 1, -46), 110),
		right = pad(">", Vector2.new(0, 1), UDim2.new(0, 164, 1, -46), 110),
		jump = pad("JUMP", Vector2.new(1, 1), UDim2.new(1, -36, 1, -46), 170),
		update = function(you, rooster, lap, laps)
			youToken.Position = UDim2.fromScale(math.clamp(you, 0, 1), 0.5)
			roosterToken.Position = UDim2.fromScale(math.clamp(rooster, 0, 1), 0.5)
			lapLabel.Text = string.format("Lap %d of %d", lap, laps)
			place.Text = if you >= rooster then "You're ahead!" else roosterName .. " is ahead"
			place.TextColor3 = if you >= rooster then BAND_ON else Color3.fromRGB(255, 196, 180)
		end,
		destroy = function()
			gui:Destroy()
		end,
	}
end

-------------------------------------------------------------------------------
-- Result card
-------------------------------------------------------------------------------
-- result is the server's answer. onAgain() / onClose().
function TrainingUI.result(kind: Config.Kind, tierName: string, result: { [string]: any }, onAgain: () -> (), onClose: () -> ()): () -> ()
	local gui, body = card("TrainingResult", 344)
	local title: string
	if kind == "strength" then
		title = if result.won then "Pulled it out!" elseif result.detail.wear >= 1 then "The rope snapped" else "It wouldn't budge"
	else
		title = if result.won then "You beat " .. tierName .. "!" else tierName .. " wins this one"
	end
	C.label({ Text = title, FontFace = Fonts.headingHeavy, TextSize = 28, TextXAlignment = CENTER, Size = UDim2.new(1, 0, 0, 36), Parent = body })
	local stars = C.label({ Text = "", TextSize = 46, TextXAlignment = CENTER, TextColor3 = Colors.gold, Position = UDim2.fromOffset(0, 42), Size = UDim2.new(1, 0, 0, 52), Parent = body })
	stars.Text = string.rep("★", result.stars) .. string.rep("☆", 3 - result.stars)
	local d = result.detail
	local line: string
	if kind == "strength" then
		line = string.format("In the green %d%% of the time", math.floor(d.steady * 100 + 0.5))
	else
		line = string.format("%s, %d of %d corn, %d perfect %s", if d.hits == 0 then "No tumbles" elseif d.hits == 1 then "1 tumble" else d.hits .. " tumbles", d.corn, d.cornTotal, d.perfects, if d.perfects == 1 then "jump" else "jumps")
	end
	C.label({ Text = line, TextSize = 17, TextXAlignment = CENTER, TextColor3 = Colors.textDim, Position = UDim2.fromOffset(0, 98), Size = UDim2.new(1, 0, 0, 26), Parent = body })
	local xp = C.label({ FontFace = Fonts.headingHeavy, TextSize = 34, TextXAlignment = CENTER, TextColor3 = Colors.leafDeep, Position = UDim2.fromOffset(0, 134), Size = UDim2.new(1, 0, 0, 44), Parent = body })
	xp.Text = if result.gained > 0 then string.format("+%d %s XP", result.gained, kind) else "No XP"
	local note = if result.levelsGained > 0
		then string.format("Level up! You're now %s level %d.", kind, result.level)
		elseif result.atLimit then "You're at your level limit. Rebirth to earn more XP."
		else ""
	C.label({ Text = note, TextSize = 17, FontFace = Fonts.bodyBold, TextXAlignment = CENTER, Position = UDim2.fromOffset(0, 184), Size = UDim2.new(1, 0, 0, 26), Parent = body })
	C.button({ text = "Go again", textSize = 20, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(0.5, -6, 0, 54), Parent = body, onClick = onAgain })
	C.button({ text = "Done", textSize = 20, style = "neutral", AnchorPoint = Vector2.new(1, 1), Position = UDim2.fromScale(1, 1), Size = UDim2.new(0.5, -6, 0, 54), Parent = body, onClick = onClose })
	return function()
		gui:Destroy()
	end
end

return TrainingUI
