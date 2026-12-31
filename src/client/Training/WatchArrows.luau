--!strict
-- The arrows over other players while they ride a bull, for everyone who watches.
--
--   WatchArrows.ride(pad) -> ride      over a bull (BullLook)
--       ride.show(sim, pos, marks, streak)   every frame. As on the rider's own screen, each arrow falls
--                                      into the loop of its button and fills it as the buck lands.
--                                      It bursts where it was when they pressed, so how far off that
--                                      was shows, and over the loop it says how it went. What was
--                                      missed turns grey and falls on. Under the loops is a
--                                      place for each buck of this step: a star for one they rode,
--                                      an X for a miss. Each stays put until the next step begins.
--                                      A hot streak shows under those, with how many in a row
--       ride.destroy()
--   marks, streak: what the server says of the bucks so far (tellMarks in TrainingService)
--
-- The pictures are the discs and loops of the ride's own screen (Ride in Shared/Config/UIArt.luau).
-- They are as large as things in the world, so they shrink with distance.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)
local BullRide = require(Shared.Training.BullRide)

local Art = require(script.Parent.Parent.UI.Art)
local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)

local WatchArrows = {}

WatchArrows.SEE = 130 -- studs from the camera

-- By button, as BullRide numbers them; place is from the left, as on the rider's screen.
local BUTTONS = {
	[BullRide.LEFT] = { name = "Left", place = 1 },
	[BullRide.RIGHT] = { name = "Right", place = 4 },
	[BullRide.UP] = { name = "Up", place = 3 },
	[BullRide.DOWN] = { name = "Down", place = 2 },
}

-- Over a bull, in studs: the board for the arrows, the line for the hot streak below it, and how
-- high the bottom of that is above the mat, just over the rider's head.
local SIZE, STREAK_HIGH, UP = Vector2.new(10, 9), 1.5, 10.4
local HIGH = SIZE.Y + STREAK_HIGH
-- All of these are parts of the board's height.
local TOP, LOOP_Y = 0.1, 0.7 -- where an arrow appears, and where the loops are
local LOOP, DISC = 0.26, 0.23
local GONE = 14 -- ticks past its loop that a missed one is drawn
local BURST = 0.25 -- seconds
local RATING_Y, RATING_SECONDS = LOOP_Y - 0.2, 0.7
local MARK_Y, MARK_SIZE, MARKS_APART, MARKS_WIDE = 0.94, 0.09, 0.1, 0.94 -- one place for each buck of a step, closer together if it has many
local GREEN, RED = Color3.fromRGB(130, 214, 98), Color3.fromRGB(232, 82, 66)
local HOT = Color3.fromRGB(255, 160, 50)
local SPENT = Color3.fromRGB(120, 116, 112) -- an arrow that was missed

local HIT, BAD = Color3.fromRGB(170, 240, 130), Color3.fromRGB(255, 170, 150)
local RATINGS: { [string]: { text: string, color: Color3, hit: boolean } } = {
	p = { text = "Perfect!", color = Color3.fromRGB(255, 222, 96), hit = true },
	g = { text = "Good!", color = HIT, hit = true },
	e = { text = "Early!", color = BAD, hit = false },
	w = { text = "Wrong!", color = BAD, hit = false },
	m = { text = "Missed!", color = BAD, hit = false },
}

export type Mark = { how: string, off: number }
-- "7:p1,g-4" -> the marks of bucks 6 and 7
function WatchArrows.read(marks: string): { [number]: Mark }
	local out: { [number]: Mark } = {}
	local count, list = string.match(marks, "^(%d+):(.*)$")
	if count and list then
		local all = string.split(list, ",")
		for i, each in all do
			local how, off = string.match(each, "^(%a)(%-?%d+)$")
			if how and off and RATINGS[how] then
				out[(tonumber(count) :: number) - #all + i] = { how = how, off = tonumber(off) :: number }
			end
		end
	end
	return out
end

local function board(name: string, adornee: Instance, size: UDim2): BillboardGui
	local gui = Instance.new("BillboardGui")
	gui.Name = name
	gui.Adornee = adornee :: any
	gui.Size = size
	gui.MaxDistance = WatchArrows.SEE
	gui.LightInfluence = 0
	gui.ResetOnSpawn = false
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	return gui
end

local function placeX(button: number): number
	return (BUTTONS[button].place - 0.5) / 4
end

local function picture(parent: Instance, name: string, button: number, size: number): ImageLabel?
	return Art.icon(parent, (UIArt.Ride :: any)[name .. BUTTONS[button].name], {
		Name = name,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(placeX(button), LOOP_Y),
		Size = UDim2.fromScale(size, size),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
	})
end

export type Ride = { show: (sim: BullRide.Sim, pos: number, marks: string, streak: number) -> (), destroy: () -> () }

function WatchArrows.ride(pad: CFrame): Ride
	local spot = Instance.new("Attachment")
	spot.Name = "FV_WatchRide"
	spot.WorldPosition = pad.Position + Vector3.new(0, UP + HIGH / 2, 0)
	spot.Parent = Workspace.Terrain
	local gui = board("FV_WatchRide", spot, UDim2.fromScale(SIZE.X, HIGH))
	local stage = C.frame({ Name = "Board", Size = UDim2.fromScale(1, SIZE.Y / HIGH), Parent = gui })
	local row = C.frame({ Name = "Streak", AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.fromScale(1, STREAK_HIGH / HIGH), Visible = false, Parent = gui })
	Art.icon(row, UIArt.Ride.Flame, { Name = "Flame", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.13, 0.5), Size = UDim2.fromScale(1, 1), SizeConstraint = Enum.SizeConstraint.RelativeYY })
	local streakText = C.label({
		Name = "Count",
		Text = "",
		TextScaled = true,
		TextXAlignment = Enum.TextXAlignment.Left,
		FontFace = Theme.Fonts.headingHeavy,
		TextColor3 = HOT,
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.fromScale(0.22, 0.5),
		Size = UDim2.fromScale(0.76, 0.7),
		Parent = row,
	})
	Theme.textStroke(streakText, Theme.Colors.ink, 2, 0)
	local discs: { [number]: ImageLabel } = {} -- by buck
	local told: { [number]: boolean } = {} -- the bucks whose rating has shown
	local first = true
	local ratings: { [number]: TextLabel } = {} -- by button
	for button in BUTTONS do
		picture(stage, "Loop", button, LOOP)
	end

	local dots: { TextLabel } = {}
	-- As many as the step has bucks.
	local function places(count: number)
		if #dots == count then
			return
		end
		for _, dot in dots do
			dot:Destroy()
		end
		table.clear(dots)
		local apart = math.min(MARKS_APART, MARKS_WIDE / count)
		local size = MARK_SIZE * apart / MARKS_APART
		for i = 1, count do
			local dot = C.label({
				Name = "Mark",
				Text = "",
				TextScaled = true,
				TextXAlignment = Enum.TextXAlignment.Center,
				TextColor3 = Theme.Colors.white,
				BackgroundTransparency = 0,
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5 + (i - (count + 1) / 2) * apart, MARK_Y),
				Size = UDim2.fromScale(size, size),
				SizeConstraint = Enum.SizeConstraint.RelativeYY,
				BackgroundColor3 = Theme.Colors.ink,
				Parent = stage,
			})
			Theme.corner(dot, 999)
			dots[i] = dot
		end
	end

	local function rate(button: number, how: string)
		local old = ratings[button]
		if old then
			old:Destroy()
		end
		local label = C.label({
			Name = "Rating",
			Text = RATINGS[how].text,
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Center,
			FontFace = Theme.Fonts.headingHeavy,
			TextColor3 = RATINGS[how].color,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(placeX(button), RATING_Y),
			Size = UDim2.fromScale(0.25, 0.09),
			ZIndex = 200,
			Parent = stage,
		})
		Theme.textStroke(label, Theme.Colors.ink, 2, 0)
		ratings[button] = label
		task.delay(RATING_SECONDS, function()
			if ratings[button] == label then
				ratings[button] = nil
				label:Destroy()
			end
		end)
	end

	-- Only of bucks that have shown, so that a mark never comes before its arrow gets there.
	local function count(sim: BullRide.Sim, judged: { [number]: Mark })
		local last = 0
		for i in judged do
			if told[i] then
				last = math.max(last, i)
			end
		end
		local step = sim.bucks[math.max(last, 1)].step
		local before = sim.stepLast[step - 1] or 0 -- the bucks of the steps before this one
		places(sim.stepLast[step] - before)
		for i, dot in dots do
			local mark = if before + i <= last then judged[before + i] else nil
			local hit = mark ~= nil and RATINGS[mark.how].hit
			dot.Text = if not mark then "" elseif hit then "★" else "X"
			dot.BackgroundColor3 = if not mark then Theme.Colors.ink elseif hit then GREEN else RED
		end
	end

	local shownStreak = 0
	local readFrom, judged = "", {} :: { [number]: Mark }
	return {
		show = function(sim, pos, marks, streak)
			if marks ~= readFrom then
				readFrom, judged = marks, WatchArrows.read(marks)
			end
			if #dots == 0 then
				places(sim.stepLast[1])
			end
			local fall = sim.tier.gap * BullRide.FALL
			local new = false
			for i, buck in sim.bucks do
				local left = buck.tick - pos
				local mark = judged[i]
				-- Word of an early press can be here before the arrow is where it was.
				if mark and not told[i] and -left >= mark.off then
					told[i] = true
					new = true
					local label = discs[i]
					if not first and left > -GONE * 2 then -- not what was over before they came to watch
						rate(buck.press, mark.how)
					end
					if label and RATINGS[mark.how].hit then
						discs[i] = nil
						-- Back to where it was as they pressed, if word of it took longer.
						label.Position = UDim2.fromScale(placeX(buck.press), LOOP_Y + (LOOP_Y - TOP) * mark.off / fall)
						Theme.tween(label, BURST, { Size = UDim2.fromScale(DISC * 1.5, DISC * 1.5), ImageTransparency = 1 })
						task.delay(BURST, function()
							label:Destroy()
						end)
					elseif label then
						label.ImageColor3 = SPENT
					end
				end
				local label = discs[i]
				if left > fall or left < -GONE or (mark and told[i] and RATINGS[mark.how].hit) then
					if label then
						label:Destroy()
						discs[i] = nil
					end
					continue
				end
				if not label then
					local made = picture(stage, "Disc", buck.press, DISC)
					if not made then
						continue
					end
					made.ZIndex = 100 - i
					label = made
					discs[i] = made
				end
				local far = left / fall
				-- Small and pale at first, so that the one that is due stands out.
				local up = math.clamp(far, 0, 1)
				local size = DISC * (1 - 0.4 * up)
				label.Position = UDim2.fromScale(placeX(buck.press), LOOP_Y + (TOP - LOOP_Y) * far)
				label.Size = UDim2.fromScale(size, size)
				label.ImageTransparency = if left < 0 then left / -GONE else 0.4 * up
			end
			first = false
			if new then
				count(sim, judged)
			end
			-- Not before the arrow it counts has got there.
			for i in judged do
				if not told[i] then
					return
				end
			end
			if streak ~= shownStreak then
				shownStreak = streak
				row.Visible = streak >= BullRide.HOT
				streakText.Text = string.format("%d HOT STREAK", streak)
			end
		end,
		destroy = function()
			gui:Destroy()
			spot:Destroy()
		end,
	}
end

return WatchArrows
