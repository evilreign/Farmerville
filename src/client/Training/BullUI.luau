--!strict
-- What shows while you ride the bull: a board with four lanes that runs away from you, circles
-- that slide down it into the open buttons at its near end, how well you're holding on, and
-- the five steps. A circle is in the lane of the button to press, and fills that button just as
-- the buck lands. The open buttons are what you tap or click.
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
local SPENT = Color3.fromRGB(120, 116, 112) -- a circle that was missed

-- The buttons as BullRide numbers them: left, right, up, down. lane: from the left, 1 to 4.
-- turn: the plain arrow is drawn pointing right.
local BUTTONS = {
	{ name = "Left", lane = 1, key = "A", turn = 180, color = Color3.fromRGB(94, 200, 88) },
	{ name = "Right", lane = 4, key = "D", turn = 0, color = Color3.fromRGB(84, 164, 240) },
	{ name = "Up", lane = 3, key = "W", turn = -90, color = Color3.fromRGB(255, 208, 64) },
	{ name = "Down", lane = 2, key = "S", turn = 90, color = Color3.fromRGB(255, 88, 70) },
}

-- The board, in its own pixels. lane_board() in assets/blender/ui_kit.py has the same numbers.
local BOARD = Vector2.new(560, 380)
local LINE_Y, FAR_Y, FAR_SCALE, LANE = 310, 30, 0.42, 112
local RING, NOTE = 104, 98
local VANISH = (FAR_Y - LINE_Y * FAR_SCALE) / (1 - FAR_SCALE)
local BARS, BAR_EVERY = 6, 23 -- faint lines that slide along with the circles; ticks between them
local GONE = -0.16 -- how far past its button a circle is still drawn

-- far: 0 at the buttons, 1 where circles appear. Returns the height on the board and how large things are there.
local function at(far: number): (number, number)
	local size = 1 / (1 + (1 / FAR_SCALE - 1) * far)
	return VANISH + (LINE_Y - VANISH) * size, size
end

local function laneX(lane: number, size: number): number
	return BOARD.X / 2 + (lane - 2.5) * LANE * size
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

local function line(parent: Instance, from: Vector2, to: Vector2, thick: number, color: Color3, transparency: number)
	local d = to - from
	C.frame({
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromOffset((from.X + to.X) / 2, (from.Y + to.Y) / 2),
		Size = UDim2.fromOffset(d.Magnitude, thick),
		Rotation = math.deg(math.atan2(d.Y, d.X)),
		BackgroundTransparency = transparency,
		BackgroundColor3 = color,
		Parent = parent,
	})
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
	-- Puts the circles where they are at `tick`, for the bucks of this ride and, on Auto, of the
	-- `coming` one, which starts at `ends`. rolled: ticks since the first ride began.
	scroll: (tick: number, bucks: { Buck }, coming: { Buck }?, ends: number, rolled: number) -> (),
	pressed: (button: number, down: boolean) -> (),
	judged: (button: number, good: boolean) -> (),
	streak: (count: number) -> (),
	board: (shown: boolean) -> (),
	grip: (slip: number) -> (),
	steps: (done: number) -> (),
	pads: { TextButton }, -- left, right, up, down
	destroy: () -> (),
}

type Open = { ring: Frame, scale: UIScale, fill: Frame, down: boolean, lit: number, color: Color3 }
type Note = { frame: Frame, picture: ImageLabel?, spent: boolean, born: number }

-- fall: ticks a circle takes down the board. good: ticks either side of the buck that count.
function BullUI.new(title: string, steps: number, fall: number, good: number): Hud
	local gui, root = C.screen("BullRide", 40)

	-- The grip, along the top, with the steps under it.
	local top = C.frame({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 56), Size = UDim2.fromOffset(420, 26), BackgroundTransparency = 0.1, BackgroundColor3 = Colors.ink, Parent = root })
	Theme.corner(top, 13)
	Theme.stroke(top, Colors.white, 3)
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

	-- The board. Its near end is right above the level bar.
	local board = C.frame({ Name = "Board", AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(BOARD.X, BOARD.Y), Visible = false, Parent = root })
	local boardScale = Instance.new("UIScale")
	boardScale.Parent = board
	TrainingUI.fit(root, function(corners, height)
		board.Position = UDim2.new(0.5, 0, 1, if corners then -48 else -140)
		boardScale.Scale = math.clamp(height / 760, 0.93, 1.2)
	end)
	local picture = Art.icon(board, UIArt.Ride.Board, { ZIndex = 1 })
	if picture then
		-- The far end fades into the view.
		local fade = Instance.new("UIGradient")
		fade.Rotation = 90
		fade.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.16, 0.2), NumberSequenceKeypoint.new(1, 0.05) })
		fade.Parent = picture
	else
		local far, farSize = at(1)
		local near, nearSize = at(-0.08)
		for edge = 0, 4 do
			local outer = edge == 0 or edge == 4
			line(board, Vector2.new(laneX(edge + 0.5, farSize), far), Vector2.new(laneX(edge + 0.5, nearSize), near), if outer then 6 else 3, if outer then Colors.gold else Colors.white, if outer then 0 else 0.45)
		end
	end
	local bars: { Frame } = {}
	for i = 1, BARS do
		bars[i] = C.frame({ Name = "Bar", AnchorPoint = Vector2.new(0.5, 0.5), BackgroundTransparency = 0.78, BackgroundColor3 = Colors.white, ZIndex = 2, Parent = board })
	end

	-- The open buttons, each with a tall patch to tap.
	local opens: { Open } = {}
	local pads: { TextButton } = {}
	local keys: { TextLabel } = {}
	for i, b in BUTTONS do
		local ring = C.frame({ Name = "Open" .. b.name, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(laneX(b.lane, 1), LINE_Y), Size = UDim2.fromOffset(RING, RING), ZIndex = 3, Parent = board })
		local scale = Instance.new("UIScale")
		scale.Parent = ring
		local inside = C.frame({ Name = "Fill", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.8, 0.8), BackgroundTransparency = 0.35, BackgroundColor3 = Colors.ink, ZIndex = 0, Parent = ring })
		Theme.corner(inside, 999)
		if not Art.icon(ring, (UIArt.Ride :: any)["Open" .. b.name], {}) then
			Theme.stroke(inside, b.color, 9)
			arrow(ring, 0.42, b.turn, b.color)
		end
		opens[i] = { ring = ring, scale = scale, fill = inside, down = false, lit = 0, color = b.color }
		keys[i] = shout({ Name = "Key", Text = b.key, TextSize = 22, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(laneX(b.lane, 1), LINE_Y + 58), Size = UDim2.fromOffset(40, 26), ZIndex = 6, Parent = board })
		-- The outer two reach a bit further out.
		local out = if b.lane == 1 then -1 elseif b.lane == 4 then 1 else 0
		local pad = Instance.new("TextButton")
		pad.Name = "Pad" .. b.name
		pad.Text = ""
		pad.AutoButtonColor = false
		pad.Selectable = false
		pad.BackgroundTransparency = 1
		pad.AnchorPoint = Vector2.new(0.5, 0.5)
		pad.Position = UDim2.fromOffset(laneX(b.lane, 1) + out * 20, LINE_Y - 15)
		pad.Size = UDim2.fromOffset(LANE + math.abs(out) * 40, 180)
		pad.ZIndex = 8
		pad.Parent = board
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

	local inARow = shout({ Name = "Streak", Text = "", TextSize = 30, TextColor3 = Colors.goldBright, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(BOARD.X - 10, 130), Size = UDim2.fromOffset(150, 74), ZIndex = 6, Visible = false, Parent = board })
	local rowScale = Instance.new("UIScale")
	rowScale.Parent = inARow

	-- The circles: one for each buck in sight. Ones that are done wait to be used again.
	local notes: { [Buck]: Note } = {}
	local spare: { { Note } } = { {}, {}, {}, {} }
	local function newNote(button: number): Note
		local b = BUTTONS[button]
		local frame = C.frame({ Name = "Note" .. b.name, AnchorPoint = Vector2.new(0.5, 0.5), Parent = board })
		local face = Art.icon(frame, (UIArt.Ride :: any)["Note" .. b.name], {})
		if not face then
			frame.BackgroundTransparency = 0
			Theme.corner(frame, 999)
			Theme.stroke(frame, Colors.white, 5)
			arrow(frame, 0.55, b.turn, Colors.white)
		end
		return { frame = frame, picture = face, spent = false, born = 0 }
	end
	local function drop(buck: Buck, note: Note)
		note.frame.Visible = false
		notes[buck] = nil
		table.insert(spare[buck.press], note)
	end
	local function place(buck: Buck, left: number, rolled: number)
		local far = left / fall
		local note = notes[buck]
		if far > 1 or far < GONE or (buck.quality or 0) > 0 then
			if note then
				drop(buck, note)
			end
			return
		end
		local spent = buck.quality ~= nil
		if not note then
			note = table.remove(spare[buck.press]) or newNote(buck.press)
			note.born = rolled
			note.frame.Visible = true
			notes[buck] = note
		end
		local color = BUTTONS[buck.press].color
		note.spent = spent
		if note.picture then
			note.picture.ImageColor3 = if spent then SPENT else Colors.white
		else
			note.frame.BackgroundColor3 = if spent then SPENT else color
		end
		local y, size = at(far)
		-- Grows in when it appears, and a missed one shrinks away over the near end.
		local grown = math.clamp((rolled - note.born) / 5 + 0.2, 0, 1)
		local leaving = if spent then math.clamp((far - GONE) / 0.08, 0, 1) else 1
		local wide = NOTE * size * grown * leaving
		note.frame.Position = UDim2.fromOffset(laneX(BUTTONS[buck.press].lane, size), y)
		note.frame.Size = UDim2.fromOffset(wide, wide)
		note.frame.ZIndex = if far > 0.5 then 4 else 5
		if not spent and math.abs(left) <= good then
			opens[buck.press].lit = 1
		end
	end

	-- A ring that spreads from an open button when its circle is caught.
	local function burst(open: Open)
		local ring = C.frame({ Name = "Burst", AnchorPoint = Vector2.new(0.5, 0.5), Position = open.ring.Position, Size = UDim2.fromOffset(RING, RING), BackgroundTransparency = 0.35, BackgroundColor3 = open.color, ZIndex = 6, Parent = board })
		Theme.corner(ring, 999)
		local stroke = Theme.stroke(ring, Colors.white, 7)
		Theme.tween(ring, 0.28, { Size = UDim2.fromOffset(RING * 1.7, RING * 1.7), BackgroundTransparency = 1 })
		Theme.tween(stroke, 0.28, { Transparency = 1, Thickness = 1 })
		task.delay(0.3, function()
			ring:Destroy()
		end)
	end

	-- So that the first circle isn't still loading when it should be seen.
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

	local shownStreak = 0
	return {
		root = root,
		pads = pads,
		scroll = function(tick, bucks, coming, ends, rolled)
			for _, open in opens do
				open.lit = 0
			end
			local seen: { [Buck]: boolean } = {}
			for _, buck in bucks do
				seen[buck] = true
				place(buck, buck.tick - tick, rolled)
			end
			if coming then
				for _, buck in coming do
					seen[buck] = true
					place(buck, ends + buck.tick - tick, rolled)
				end
			end
			for buck, note in notes do
				if not seen[buck] then
					drop(buck, note) -- of a ride that is over
				end
			end
			for i, bar in bars do
				local far = (i * BAR_EVERY - rolled % BAR_EVERY) / fall
				bar.Visible = far <= 1
				if bar.Visible then
					local y, size = at(far)
					bar.Position = UDim2.fromOffset(BOARD.X / 2, y)
					bar.Size = UDim2.fromOffset(4 * LANE * size, math.max(1, 5 * size))
				end
			end
			for _, open in opens do
				open.fill.BackgroundColor3 = if open.down then Colors.white elseif open.lit > 0 then open.color else Colors.ink
				open.fill.BackgroundTransparency = if open.down then 0.45 elseif open.lit > 0 then 0.25 else 0.35
			end
		end,
		pressed = function(button, down)
			local open = opens[button]
			open.down = down
			Theme.tween(open.scale, 0.07, { Scale = if down then 0.88 else 1 })
		end,
		judged = function(button, well)
			local open = opens[button]
			if well then
				burst(open)
				return
			end
			-- A red ring round the button that was missed.
			local ring = C.frame({ Name = "Missed", AnchorPoint = Vector2.new(0.5, 0.5), Position = open.ring.Position, Size = UDim2.fromOffset(RING, RING), BackgroundTransparency = 0.5, BackgroundColor3 = RED, ZIndex = 6, Parent = board })
			Theme.corner(ring, 999)
			local stroke = Theme.stroke(ring, RED, 6)
			Theme.tween(ring, 0.35, { BackgroundTransparency = 1 })
			Theme.tween(stroke, 0.35, { Transparency = 1 })
			task.delay(0.37, function()
				ring:Destroy()
			end)
		end,
		streak = function(count)
			inARow.Visible = count >= 3
			inARow.Text = string.format("%d\nin a row!", count)
			if count > shownStreak and count >= 3 then
				rowScale.Scale = 1.25
				Theme.tween(rowScale, 0.18, { Scale = 1 })
			end
			shownStreak = count
		end,
		board = function(shown)
			board.Visible = shown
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
		destroy = function()
			watching:Disconnect()
			gui:Destroy()
		end,
	}
end

return BullUI
