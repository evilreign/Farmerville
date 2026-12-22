-- The inside of a leather bag, behind the inventory: a canvas lining with soft
-- folds, a leather rim and a line of stitches.
--   BagBackground.create(parent)   fills the parent
--
-- It is drawn from frames, so there is no picture to import. The folds come
-- from a Blender render, stored as brightness numbers in BagLining.
local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local BagLining = require(script.Parent.BagLining)

local BagBackground = {}

local DARK = Color3.fromRGB(38, 22, 12)
local LIGHT = Color3.fromRGB(118, 78, 48)
local RIM_TOP = Color3.fromRGB(168, 108, 64)
local RIM_BOTTOM = Color3.fromRGB(112, 68, 38)
local EDGE = Color3.fromRGB(48, 27, 14)
local THREAD = Color3.fromRGB(240, 208, 146)

local RIM = 30 -- width of the leather rim
local WEAVE = 5 -- distance between canvas threads
local STITCH = Vector2.new(13, 3)

-- Colour steps in one gradient. Roblox allows 20 points, so 19 steps.
local STEPS = 19

local function solid(parent: Instance, name: string, color: Color3, props: { [string]: any }): Frame
	props.Name = name
	props.BackgroundColor3 = color
	props.BackgroundTransparency = props.BackgroundTransparency or 0
	props.Parent = parent
	return C.frame(props)
end

-- The shaded cloth: rows of gradients side by side.
local function folds(parent: Frame)
	local rows = #BagLining
	local pieces = (#BagLining[1] / 2 - 1) / STEPS
	for y, row in BagLining do
		for piece = 0, pieces - 1 do
			local points = {}
			for i = 0, STEPS do
				local at = (piece * STEPS + i) * 2 + 1
				local light = tonumber(string.sub(row, at, at + 1), 16) :: number / 255
				table.insert(points, ColorSequenceKeypoint.new(i / STEPS, DARK:Lerp(LIGHT, light)))
			end
			-- one pixel of overlap, so no gaps show between the pieces
			local strip = solid(parent, "Fold", Color3.new(1, 1, 1), {
				Position = UDim2.fromScale(piece / pieces, (y - 1) / rows),
				Size = UDim2.new(1 / pieces, 1, 1 / rows, 1),
			})
			local gradient = Instance.new("UIGradient")
			gradient.Color = ColorSequence.new(points)
			gradient.Parent = strip
		end
	end
end

-- Canvas threads: light ones across, dark ones down.
local function weave(parent: Frame, size: Vector2)
	for y = 0, size.Y, WEAVE do
		solid(parent, "Thread", LIGHT, { BackgroundTransparency = 0.84, Position = UDim2.fromOffset(0, y), Size = UDim2.new(1, 0, 0, 2), ZIndex = 2 })
	end
	for x = 0, size.X, WEAVE do
		solid(parent, "Thread", DARK, { BackgroundTransparency = 0.8, Position = UDim2.fromOffset(x, 0), Size = UDim2.new(0, 2, 1, 0), ZIndex = 2 })
	end
end

-- A dashed line along each side of the rim. Placed by scale so it fits any size.
local function stitches(parent: Frame)
	local function dash(position: UDim2, rotation: number)
		-- a dark hole under a slightly raised thread
		for i, color in { EDGE, THREAD } do
			local f = solid(parent, "Stitch", color, {
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = position + UDim2.fromOffset(0, if i == 1 then 2 else 0),
				Size = UDim2.fromOffset(STITCH.X, STITCH.Y),
				Rotation = rotation,
				ZIndex = 3,
			})
			Theme.corner(f, 999)
		end
	end
	local middle = RIM / 2
	local function side(count: number, vertical: boolean)
		for i = 0, count do
			local t = i / count
			local inward = middle + 10 - (middle + 10) * 2 * t
			for _, far in { 0, 1 } do
				local across = if far == 0 then middle else -middle
				if vertical then
					dash(UDim2.new(far, across, t, inward), 84)
				else
					dash(UDim2.new(t, inward, far, across), -6)
				end
			end
		end
	end
	side(46, false)
	side(28, true)
end

function BagBackground.create(parent: Frame)
	local rim = solid(parent, "Bag", Color3.new(1, 1, 1), { Size = UDim2.fromScale(1, 1) })
	Theme.corner(rim, Theme.Radius.large)
	Theme.gradientSeq(rim, { { 0, RIM_TOP }, { 0.05, RIM_BOTTOM:Lerp(RIM_TOP, 0.5) }, { 0.94, RIM_BOTTOM:Lerp(RIM_TOP, 0.25) }, { 1, RIM_BOTTOM } })
	local lining = solid(rim, "Lining", DARK, {
		Position = UDim2.fromOffset(RIM, RIM),
		Size = UDim2.new(1, -RIM * 2, 1, -RIM * 2),
		ClipsDescendants = true,
	})
	folds(lining)
	-- the largest window is 1000 x 640; smaller ones clip the rest
	weave(lining, Vector2.new(1000, 640))
	-- rolled edge where the leather meets the lining
	local edge = C.frame({ Name = "Edge", Position = lining.Position, Size = lining.Size, ZIndex = 2, Parent = rim })
	Theme.corner(edge, 6)
	Theme.stroke(edge, EDGE, 5)
	stitches(rim)
end

return BagBackground
