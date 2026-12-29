--!strict
-- The arrows over other players while they train, for everyone who watches.
--
--   WatchArrows.race(root) -> race     over a runner (RaceWatch)
--       race.press(button)             the arrow of a button of RoosterRace pops up, then fades
--   WatchArrows.ride(pad) -> ride      over a bull (BullLook)
--       ride.show(sim, pos, marks)     every frame: the arrows to come drop towards the rider, and
--                                      each one bursts as its buck lands. Under them a star for
--                                      every buck they rode and an X for every one they missed
--   both have destroy()
--
-- The pictures are the discs of the ride's own screen (Ride in Shared/Config/UIArt.luau).
-- They are as large as things in the world, so they shrink with distance.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local UIArt = require(Shared.Config.UIArt)
local BullRide = require(Shared.Training.BullRide)
local RoosterRace = require(Shared.Training.RoosterRace)

local Art = require(script.Parent.Parent.UI.Art)
local C = require(script.Parent.Parent.UI.Components)
local Theme = require(script.Parent.Parent.UI.Theme)

local WatchArrows = {}

WatchArrows.SEE = 130 -- studs from the camera

local RACE_DISCS = { [RoosterRace.LEFT] = "DiscLeft", [RoosterRace.RIGHT] = "DiscRight", [RoosterRace.JUMP] = "DiscUp" }
local RIDE_DISCS = { [BullRide.LEFT] = "DiscLeft", [BullRide.RIGHT] = "DiscRight", [BullRide.UP] = "DiscUp", [BullRide.DOWN] = "DiscDown" }

-- Over a runner, in studs.
local RACE_SIZE, RACE_UP = 3.2, 5.6
local STAYS, FADES = 0.35, 0.25 -- seconds

-- Over a bull, in studs: the board, and how high its middle is above the mat.
local RIDE_SIZE, RIDE_UP = Vector2.new(5, 8.5), 14.6
local TOP, BOTTOM = 0.12, 0.66 -- of its height: where an arrow appears, and where it is as the buck lands
local DISC = 0.33 -- of its height
local BURST = 7 -- ticks
local MARKS, MARK_Y, MARK_SIZE = 5, 0.93, 0.11 -- the last few bucks
local GREEN, RED = Color3.fromRGB(130, 214, 98), Color3.fromRGB(232, 82, 66)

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

local function disc(parent: Instance, name: string, size: number): ImageLabel?
	return Art.icon(parent, (UIArt.Ride :: any)[name], {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(size, size),
		SizeConstraint = Enum.SizeConstraint.RelativeYY,
	})
end

export type Race = { root: BasePart, press: (button: number) -> (), destroy: () -> () }

function WatchArrows.race(root: BasePart): Race
	local gui = board("FV_WatchRace", root, UDim2.fromScale(RACE_SIZE, RACE_SIZE))
	gui.StudsOffsetWorldSpace = Vector3.new(0, RACE_UP, 0)
	local shown: ImageLabel? = nil
	return {
		root = root,
		press = function(button)
			if shown then
				shown:Destroy()
			end
			local label = disc(gui, RACE_DISCS[button], 0.5)
			shown = label
			if not label then
				return
			end
			Theme.tween(label, 0.12, { Size = UDim2.fromScale(1, 1) }, Enum.EasingStyle.Back)
			task.delay(STAYS, function()
				if shown == label then
					Theme.tween(label, FADES, { ImageTransparency = 1 })
				end
			end)
		end,
		destroy = function()
			shown = nil
			gui:Destroy()
		end,
	}
end

export type Ride = { show: (sim: BullRide.Sim, pos: number, marks: string) -> (), destroy: () -> () }

function WatchArrows.ride(pad: CFrame): Ride
	local spot = Instance.new("Attachment")
	spot.Name = "FV_WatchRide"
	spot.WorldPosition = pad.Position + Vector3.new(0, RIDE_UP, 0)
	spot.Parent = Workspace.Terrain
	local gui = board("FV_WatchRide", spot, UDim2.fromScale(RIDE_SIZE.X, RIDE_SIZE.Y))
	local discs: { [number]: ImageLabel } = {} -- by buck

	local dots: { TextLabel } = {}
	for i = 1, MARKS do
		local dot = C.label({
			Name = "Mark",
			Text = "",
			TextScaled = true,
			TextXAlignment = Enum.TextXAlignment.Center,
			TextColor3 = Theme.Colors.white,
			BackgroundTransparency = 0,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5 + (i - (MARKS + 1) / 2) * 0.2, MARK_Y),
			Size = UDim2.fromScale(MARK_SIZE, MARK_SIZE),
			SizeConstraint = Enum.SizeConstraint.RelativeYY,
			Visible = false,
			Parent = gui,
		})
		Theme.corner(dot, 999)
		dots[i] = dot
	end
	local shownMarks = ""

	return {
		show = function(sim, pos, marks)
			local fall = sim.tier.gap * BullRide.FALL
			for i, buck in sim.bucks do
				local left = buck.tick - pos
				local label = discs[i]
				if left > fall or left < -BURST then
					if label then
						label:Destroy()
						discs[i] = nil
					end
					continue
				end
				if not label then
					local new = disc(gui, RIDE_DISCS[buck.press], DISC)
					if not new then
						continue
					end
					label = new
					discs[i] = new
				end
				local far = math.max(left / fall, 0)
				local burst = math.max(-left / BURST, 0)
				-- Small and pale at first, so that the one that is due stands out.
				local size = DISC * (0.55 + 0.45 * (1 - far)) * (1 + 0.45 * burst)
				label.Position = UDim2.fromScale(0.5, BOTTOM + (TOP - BOTTOM) * far)
				label.Size = UDim2.fromScale(size, size)
				label.ImageTransparency = if burst > 0 then burst else 0.45 * far
				label.ZIndex = 100 - i
			end
			if marks ~= shownMarks then
				shownMarks = marks
				local from = math.max(0, #marks - MARKS)
				for i, dot in dots do
					local mark = string.sub(marks, from + i, from + i)
					dot.Visible = mark ~= ""
					dot.Text = if mark == "1" then "★" else "X"
					dot.BackgroundColor3 = if mark == "1" then GREEN else RED
				end
			end
		end,
		destroy = function()
			gui:Destroy()
			spot:Destroy()
		end,
	}
end

return WatchArrows
