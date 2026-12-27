--!strict
-- The tutorial's big gold arrow. It points down; Rotation turns it.
--   HintArrow.new(size, props) -> TextLabel   size: how high it is; props: Parent, Position...
local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)

local HintArrow = {}

HintArrow.ON_SCREEN = 140 -- beside a button
HintArrow.IN_WORLD = 120 -- over a place

local TEXT = 70 -- Roblox draws no letter higher than 100, so the rest comes from a UIScale

-- Of the UIScale in it.
function HintArrow.scaleOf(size: number): number
	return size / TEXT
end

function HintArrow.new(size: number, props: { [string]: any }): TextLabel
	props.Text = "▼"
	props.TextSize = TEXT
	props.TextColor3 = Theme.Colors.gold
	props.TextXAlignment = Enum.TextXAlignment.Center
	props.Size = UDim2.fromOffset(TEXT, TEXT)
	local arrow = C.label(props) :: TextLabel
	Theme.textStroke(arrow, Theme.Colors.woodEdge, 5, 0)
	local scale = Instance.new("UIScale")
	scale.Scale = HintArrow.scaleOf(size)
	scale.Parent = arrow
	return arrow
end

return HintArrow
