--!strict
-- What shows while you ride the bull: the discs it flings off, which fall into four open loops of
-- rope at the bottom of the screen, how well you're holding on, and the five steps. A disc
-- falls to the loop of the button to press, and fills it just as the buck lands. The loops are
-- what you tap or click.
--
-- The pictures are Ride in Shared/Config/UIArt.luau. Until they are uploaded, plain shapes stand in.

local ContentProvider = game:GetService("ContentProvider")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)
local BullRide = require(Shared.Training.BullRide)

local Art = require(script.Parent.Parent.UI.Art)
local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)
local TrainingUI = require(script.Parent.TrainingUI)

local BullUI = {}

local Colors, Fonts = Theme.Colors, Theme.Fonts
local GREEN, AMBER, RED = Color3.fromRGB(130, 214, 98), Color3.fromRGB(250, 190, 70), Color3.fromRGB(232, 82, 66)
local HOT, HOTTEST = Color3.fromRGB(255, 160, 50), Color3.fromRGB(255, 98, 48) -- a hot streak, and one that pays the most
local SPENT = Color3.fromRGB(120, 116, 112) -- a disc that was missed

local ROPE, RED_FACE, DUST = Color3.fromRGB(233, 200, 140), Color3.fromRGB(210, 58, 40), Color3.fromRGB(214, 184, 140)

-- The buttons as BullRide numbers them: left, right, up, down. place: from the left, 1 to 4.
-- turn: the plain arrow is drawn pointing right.
local BUTTONS = {
	{ name = "Left", place = 1, key = "A", turn = 180 },
	{ name = "Right", place = 4, key = "D", turn = 0 },
	{ name = "Up", place = 3, key = "W", turn = -90 },
	{ name = "Down", place = 2, key = "S", turn = 90 },
}

-- The part of the screen the discs fall through, in its own pixels.
local AREA = Vector2.new(560, 380)
local LOOP_Y, BULL_Y, APART = 310, -25, 132 -- where the loops are, where the bull lets go, and between two loops
local LOOP, DISC = 108, 96
local FLUNG = 0.34 -- of the way is the fling, from the bull out to above the loop; then it falls straight down
local GONE = -0.16 -- how far past its loop a disc is still drawn

-- What it says right above a loop when its disc is judged. Short, so that it stays between its neighbours.
local RATINGS: { [string]: { text: string, color: Color3, size: number } } = {
	perfect = { text = "Perfect!", color = Color3.fromRGB(255, 222, 96), size = 28 },
	good = { text = "Good!", color = Color3.fromRGB(170, 240, 130), size = 26 },
	early = { text = "Early!", color = Color3.fromRGB(255, 170, 150), size = 26 },
	wrong = { text = "Wrong!", color = Color3.fromRGB(255, 170, 150), size = 26 },
	missed = { text = "Missed!", color = Color3.fromRGB(255, 170, 150), size = 26 },
}
local RATING_Y, RATING_SECONDS = LOOP_Y - 76, 0.5

local function placeX(place: number): number
	return AREA.X / 2 + (place - 2.5) * APART
end

-- far: 1 as the bull lets go, 0 in the loop. Returns where a disc is and how large.
local function at(far: number, place: number): (number, number, number)
	local out = math.clamp((1 - far) / FLUNG, 0, 1)
	local eased = 1 - (1 - out) ^ 2
	local y = LOOP_Y + (BULL_Y - LOOP_Y) * far - 34 * math.sin(out * math.pi) -- up a little first
	return AREA.X / 2 + (placeX(place) - AREA.X / 2) * eased, y, 0.35 + 0.65 * eased
end

-- An arrow of three bars, turned the way it should point.
local function arrow(parent: Instance, share: number, turn: number, color: Color3)
	local holder = C.frame({ Name = "Arrow", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(share, share), Rotation = turn, Parent = parent })
	for _, b in { { 0.48, 0.5, 0.76, 0 }, { 0.7, 0.36, 0.5, 45 }, { 0.7, 0.64, 0.5, -45 } } do
		local f = C.frame({
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(b[1], b[2]),
			Size = UDim2.fromScale(b[3], 0.18),
			Rotation = b[4],
			BackgroundTransparency = 0,
			BackgroundColor3 = color,
			Parent = holder,
		})
		Theme.corner(f, 99)
	end
end

local function shout(props: { [string]: any }): TextLabel
	props.FontFace = Fonts.headingHeavy
	props.TextXAlignment = Enum.TextXAlignment.Center
	props.TextColor3 = props.TextColor3 or Colors.white
	local label = C.label(props)
	Theme.textStroke(label, Colors.ink, 3, 0)
	return label
end

type Buck = BullRide.Buck

export type Hud = {
	root: Frame,
	-- Puts the discs where they are at `pos`, for the bucks of this ride and, on Auto, of the
	-- `coming` one, which starts at `ends`. rolled: how far it is since the first ride began.
	-- All in ticks at normal speed; pace is how many of them go by in a real one.
	scroll: (pos: number, pace: number, bucks: { Buck }, coming: { Buck }?, ends: number, rolled: number) -> (),
	pressed: (button: number, down: boolean) -> (),
	judged: (button: number, how: string) -> (), -- how: the kind of BullRide's event
	loops: (shown: boolean) -> (),
	grip: (slip: number) -> (),
	steps: (done: number) -> (),
	streak: (count: number, bonus: number) -> (), -- bucks in a row, and the extra XP they give (0.25 is 25%)
	temper: (says: string?) -> (), -- what this bull is like, while the ride counts down
	pads: { TextButton }, -- left, right, up, down
	destroy: () -> (),
}

type Loop = { ring: Frame, scale: UIScale, fill: Frame, down: boolean, lit: boolean, rating: TextLabel? }
type Disc = { frame: Frame, picture: ImageLabel?, ring: Frame, born: number }

local function loopsScale(height: number): number
	return math.clamp(height / 760, 0.93, 1.2)
end

-- How much of the middle of the screen the loops take, on one this high (in units of C.screen).
function BullUI.loopsWidth(height: number): number
	return AREA.X * loopsScale(height)
end

-- fall: ticks a disc takes from the bull to its loop. good: ticks either side of the buck that count.
function BullUI.new(title: string, steps: number, fall: number, good: number): Hud
	local gui, root = C.screen("BullRide", 40)

	-- The grip, along the top, with the steps under it.
	local top = C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 56), Size = UDim2.fromOffset(420, 26), BackgroundTransparency = 0.1, BackgroundColor3 = Colors.ink, Parent = root })
	Theme.corner(top, 13)
	local edge = Theme.stroke(top, Colors.white, 3)
	shout({ Text = title, TextSize = 24, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -5), Size = UDim2.fromOffset(500, 30), Parent = top })
	local fill = C.frame({ Position = UDim2.fromOffset(4, 4), Size = UDim2.new(1, -8, 1, -8), BackgroundTransparency = 0, BackgroundColor3 = GREEN, Parent = top })
	Theme.corner(fill, 9)
	shout({ Text = "Grip", TextSize = 18, Size = UDim2.fromScale(1, 1), ZIndex = 4, Parent = top })
	local pips: { Frame } = {}
	for i = 1, steps do
		local pip = C.frame({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, (i - (steps + 1) / 2) * 40, 1, 12),
			Size = UDim2.fromOffset(28, 28),
			BackgroundTransparency = 0.1,
			BackgroundColor3 = Colors.ink,
			Parent = top,
		})
		Theme.corner(pip, 99)
		Theme.stroke(pip, Colors.white, 2.5)
		C.label({ Text = "★", TextSize = 18, TextXAlignment = Enum.TextXAlignment.Center, TextColor3 = Colors.white, Size = UDim2.fromScale(1, 1), ZIndex = 3, Parent = pip })
		pips[i] = pip
	end

	-- Left of the steps: how many bucks in a row, with a flame beside it once that is a hot streak.
	-- It keeps clear of the steps and fits the narrowest phone. Right of them: the extra XP.
	local function jumpy(label: TextLabel): UIScale
		local scale = Instance.new("UIScale")
		scale.Parent = label
		return scale
	end
	local temper = shout({ Name = "Temper", Text = "", TextSize = 28, TextColor3 = HOT, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.46), Size = UDim2.new(1, -40, 0, 72), Visible = false, ZIndex = 20, Parent = root })
	local besides = steps * 20 + 8
	local row = C.frame({ Name = "Streak", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(0.5, -besides, 1, 7), Size = UDim2.fromOffset(178, 62), Parent = top })
	local flame = Art.icon(row, UIArt.Ride.Flame, { Name = "Flame", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(23, 30), Size = UDim2.fromOffset(56, 56), Visible = false })
	local number = shout({ Name = "Count", Text = "0", TextSize = 42, TextWrapped = false, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(112, 21), Size = UDim2.fromOffset(132, 40), ZIndex = 2, Parent = row })
	local caption = shout({ Name = "Caption", Text = "IN A ROW", TextSize = 17, TextWrapped = false, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(112, 51), Size = UDim2.fromOffset(132, 18), Parent = row })
	local extra = shout({ Name = "ExtraXp", Text = "", TextSize = 22, TextWrapped = false, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, besides + 76, 1, 26), Size = UDim2.fromOffset(150, 44), Visible = false, Parent = top })
	local numberScale, extraScale = jumpy(number), jumpy(extra)
	local shownStreak = 0

	-- Everything that falls and what it falls into, right above the level bar.
	local area = C.frame({ Name = "Loops", AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(AREA.X, AREA.Y), Visible = false, Parent = root })
	local areaScale = Instance.new("UIScale")
	areaScale.Parent = area
	TrainingUI.fit(root, function(corners, height)
		area.Position = UDim2.new(0.5, 0, 1, if corners then -48 else -140)
		areaScale.Scale = loopsScale(height)
	end)

	-- The loops, each with a tall patch to tap.
	local loops: { Loop } = {}
	local pads: { TextButton } = {}
	local keys: { TextLabel } = {}
	for i, b in BUTTONS do
		local x = placeX(b.place)
		local ring = C.frame({ Name = "Loop" .. b.name, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(x, LOOP_Y), Size = UDim2.fromOffset(LOOP, LOOP), ZIndex = 3, Parent = area })
		local scale = Instance.new("UIScale")
		scale.Parent = ring
		local inside = C.frame({ Name = "Fill", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.78, 0.78), BackgroundTransparency = 0.45, BackgroundColor3 = Colors.ink, ZIndex = 0, Parent = ring })
		Theme.corner(inside, 999)
		if not Art.icon(ring, (UIArt.Ride :: any)["Loop" .. b.name], {}) then
			Theme.stroke(inside, ROPE, 9)
			arrow(ring, 0.42, b.turn, ROPE)
		end
		loops[i] = { ring = ring, scale = scale, fill = inside, down = false, lit = false, rating = nil }
		keys[i] = shout({ Name = "Key", Text = b.key, TextSize = 22, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(x, LOOP_Y + 60), Size = UDim2.fromOffset(40, 26), ZIndex = 6, Parent = area })
		local pad = Instance.new("TextButton")
		pad.Name = "Pad" .. b.name
		pad.Text = ""
		pad.AutoButtonColor = false
		pad.Selectable = false
		pad.BackgroundTransparency = 1
		pad.AnchorPoint = Vector2.new(0.5, 0.5)
		pad.Position = UDim2.fromOffset(x, LOOP_Y - 15)
		pad.Size = UDim2.fromOffset(APART, 180)
		pad.ZIndex = 8
		pad.Parent = area
		pads[i] = pad
	end
	local function showKeys(last: Enum.UserInputType)
		local typed = last == Enum.UserInputType.Keyboard or last == Enum.UserInputType.MouseMovement or last == Enum.UserInputType.MouseButton1
		for _, key in keys do
			key.Visible = typed
		end
	end
	showKeys(UserInputService:GetLastInputType())
	local watching = UserInputService.LastInputTypeChanged:Connect(showKeys)

	-- The discs: one for each buck in sight. Ones that are done wait to be used again.
	local discs: { [Buck]: Disc } = {}
	local spare: { { Disc } } = { {}, {}, {}, {} }
	local function newDisc(button: number): Disc
		local b = BUTTONS[button]
		local frame = C.frame({ Name = "Disc" .. b.name, AnchorPoint = Vector2.new(0.5, 0.5), Parent = area })
		local face = Art.icon(frame, (UIArt.Ride :: any)["Disc" .. b.name], {})
		if not face then
			frame.BackgroundTransparency = 0
			Theme.corner(frame, 999)
			Theme.stroke(frame, Colors.gold, 6)
			arrow(frame, 0.55, b.turn, Colors.white)
		end
		-- Glows round a disc that is part of a combo.
		local ring = C.frame({ Name = "Combo", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.96, 0.96), Visible = false, Parent = frame })
		Theme.corner(ring, 999)
		Theme.stroke(ring, HOT, 6)
		return { frame = frame, picture = face, ring = ring, born = 0 }
	end
	local function drop(buck: Buck, disc: Disc)
		disc.frame.Visible = false
		discs[buck] = nil
		table.insert(spare[buck.press], disc)
	end
	local function place(buck: Buck, left: number, pace: number, rolled: number)
		local far = left / fall
		local disc = discs[buck]
		if far > 1 or far < GONE or (buck.quality or 0) > 0 then
			if disc then
				drop(buck, disc)
			end
			return
		end
		local spent = buck.quality ~= nil
		if not disc then
			disc = table.remove(spare[buck.press]) or newDisc(buck.press)
			disc.born = rolled
			disc.frame.Visible = true
			disc.ring.Visible = buck.move ~= nil
			discs[buck] = disc
		end
		if spent then
			disc.ring.Visible = false
		end
		if disc.picture then
			disc.picture.ImageColor3 = if spent then SPENT else Colors.white
		else
			disc.frame.BackgroundColor3 = if spent then SPENT else RED_FACE
		end
		local x, y, size = at(far, BUTTONS[buck.press].place)
		-- Grows in when it appears, and a missed one shrinks away below the loops.
		local grown = math.clamp((rolled - disc.born) / 5 + 0.2, 0, 1)
		local leaving = if spent then math.clamp((far - GONE) / 0.08, 0, 1) else 1
		local wide = DISC * size * grown * leaving
		disc.frame.Position = UDim2.fromOffset(x, y)
		disc.frame.Size = UDim2.fromOffset(wide, wide)
		-- It tumbles off the bull, and is upright well before its arrow matters.
		disc.frame.Rotation = if far > 1 - FLUNG then (x - AREA.X / 2) * 0.9 * (1 - (1 - far) / FLUNG) else 0
		-- Over the ratings, except one that is done with: that goes behind its own.
		-- In a combo the next disc is right behind: the lower one is in front.
		disc.frame.ZIndex = if spent then 2 elseif far > 0.5 then 4 elseif far > 0.2 then 5 else 6
		if not spent and math.abs(left) <= good * pace then
			loops[buck.press].lit = true
		end
	end

	-- Dust flies from a loop when its disc is caught.
	local function dust(loop: Loop)
		for i = 1, 7 do
			local angle = math.rad(i * 360 / 7 + 12)
			local puff = C.frame({ Name = "Dust", AnchorPoint = Vector2.new(0.5, 0.5), Position = loop.ring.Position, Size = UDim2.fromOffset(34, 34), BackgroundTransparency = 0.2, BackgroundColor3 = DUST, ZIndex = 2, Parent = area })
			Theme.corner(puff, 999)
			Theme.tween(puff, 0.4, { Position = loop.ring.Position + UDim2.fromOffset(math.cos(angle) * 84, math.sin(angle) * 60 - 8), Size = UDim2.fromOffset(58, 58), BackgroundTransparency = 1 })
			task.delay(0.42, function()
				puff:Destroy()
			end)
		end
	end

	local function rate(button: number, how: string)
		local rating, loop = RATINGS[how], loops[button]
		if loop.rating then
			loop.rating:Destroy()
		end
		local x = placeX(BUTTONS[button].place)
		local label = shout({ Name = "Rating", Text = rating.text, TextSize = rating.size, TextColor3 = rating.color, TextWrapped = false, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(x, RATING_Y), Size = UDim2.fromOffset(APART, 34), ZIndex = 3, Parent = area })
		loop.rating = label
		local scale = Instance.new("UIScale")
		scale.Scale = 0.5
		scale.Parent = label
		Theme.tween(scale, 0.12, { Scale = 1 }, Enum.EasingStyle.Back)
		Theme.tween(label, RATING_SECONDS, { Position = UDim2.fromOffset(x, RATING_Y - 12) })
		task.delay(RATING_SECONDS, function()
			if loop.rating == label then
				loop.rating = nil
				label:Destroy()
			end
		end)
	end

	-- So that the first disc isn't still loading when it should be seen.
	task.spawn(function()
		local ids: { string } = {}
		for _, art in UIArt.Ride do
			if art.id ~= "" then
				table.insert(ids, "rbxassetid://" .. art.id)
			end
		end
		pcall(function()
			ContentProvider:PreloadAsync(ids :: any)
		end)
	end)

	return {
		root = root,
		pads = pads,
		temper = function(says)
			temper.Text = says or ""
			temper.Visible = says ~= nil
		end,
		scroll = function(pos, pace, bucks, coming, ends, rolled)
			for _, loop in loops do
				loop.lit = false
			end
			local seen: { [Buck]: boolean } = {}
			for _, buck in bucks do
				seen[buck] = true
				place(buck, buck.tick - pos, pace, rolled)
			end
			if coming then
				for _, buck in coming do
					seen[buck] = true
					place(buck, ends + buck.tick - pos, pace, rolled)
				end
			end
			for buck, disc in discs do
				if not seen[buck] then
					drop(buck, disc) -- of a ride that is over
				end
			end
			for _, loop in loops do
				loop.fill.BackgroundColor3 = if loop.down then Colors.white elseif loop.lit then Colors.gold else Colors.ink
				loop.fill.BackgroundTransparency = if loop.down then 0.45 elseif loop.lit then 0.2 else 0.45
			end
		end,
		-- The rope pulls tight round what it caught.
		pressed = function(button, down)
			local loop = loops[button]
			loop.down = down
			Theme.tween(loop.scale, 0.07, { Scale = if down then 0.86 else 1 })
		end,
		judged = function(button, how)
			local loop = loops[button]
			rate(button, how)
			if how == "perfect" or how == "good" then
				dust(loop)
				if how == "perfect" then
					-- A gold ring spreads from the loop as well.
					local ring = C.frame({ Name = "Shine", AnchorPoint = Vector2.new(0.5, 0.5), Position = loop.ring.Position, Size = UDim2.fromOffset(LOOP, LOOP), ZIndex = 2, Parent = area })
					Theme.corner(ring, 999)
					local stroke = Theme.stroke(ring, Colors.goldBright, 8)
					Theme.tween(ring, 0.3, { Size = UDim2.fromOffset(LOOP * 1.35, LOOP * 1.35) })
					Theme.tween(stroke, 0.3, { Transparency = 1 })
					task.delay(0.32, function()
						ring:Destroy()
					end)
				end
				return
			end
			-- A red ring round the loop that was missed.
			local ring = C.frame({ Name = "Missed", AnchorPoint = Vector2.new(0.5, 0.5), Position = loop.ring.Position, Size = UDim2.fromOffset(LOOP, LOOP), BackgroundTransparency = 0.5, BackgroundColor3 = RED, ZIndex = 6, Parent = area })
			Theme.corner(ring, 999)
			local stroke = Theme.stroke(ring, RED, 6)
			Theme.tween(ring, 0.35, { BackgroundTransparency = 1 })
			Theme.tween(stroke, 0.35, { Transparency = 1 })
			task.delay(0.37, function()
				ring:Destroy()
			end)
		end,
		loops = function(shown)
			area.Visible = shown
		end,
		grip = function(slip)
			local left = math.clamp(1 - slip, 0, 1)
			fill.Size = UDim2.new(left, if left > 0.03 then -8 else 0, 1, -8)
			fill.BackgroundColor3 = if left > 0.6 then GREEN elseif left > 0.33 then AMBER else RED
		end,
		steps = function(done)
			for i, pip in pips do
				pip.BackgroundColor3 = if i <= done then Colors.gold else Colors.ink
			end
		end,
		streak = function(count, bonus)
			if count == shownStreak then
				return
			end
			shownStreak = count
			local isHot = count >= BullRide.HOT
			local color = if bonus >= BullRide.MOST then HOTTEST else HOT
			number.Text = tostring(count)
			caption.Text = if isHot then "HOT STREAK" else "IN A ROW"
			caption.TextColor3 = if isHot then color else Colors.white
			if flame then
				flame.Visible = isHot
			end
			extra.Visible = bonus > 0
			extra.Text = string.format("+%d%% XP", math.round(bonus * 100))
			extra.TextColor3 = if isHot then color else Colors.white
			edge.Color = if isHot then color else Colors.white
			-- Both jump with every buck.
			if count > 0 then
				for _, scale in { numberScale, extraScale } do
					scale.Scale = if count == BullRide.HOT then 1.5 else 1.25
					Theme.tween(scale, 0.2, { Scale = 1 })
				end
			end
		end,
		destroy = function()
			watching:Disconnect()
			gui:Destroy()
		end,
	}
end

return BullUI
