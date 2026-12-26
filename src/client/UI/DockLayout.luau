--!strict
-- Where the HUD's dock and level bars go on a touch screen, so that the buttons
-- always stay in one column. All sizes are in the HUD's own units (Components.screen).
--   DockLayout.touch(height, count, levelsHeight) -> { top, scale, beside }
--
-- The dock hangs under the level bars where that leaves room for every button
-- (tablets, a phone held upright). On a phone held sideways it starts right under the
-- coins, with the level bars next to it, and shrinks only if that still is too tall.
local DockLayout = {}

DockLayout.BUTTON = 84 -- a button on a touch screen
DockLayout.GAP = 12 -- between two buttons
DockLayout.LEFT = 16
DockLayout.COINS_BOTTOM = 12 + 56 -- the bottom edge of the coins
DockLayout.COINS_GAP = 8 -- from the coins to what is under them
local LEVELS_GAP = 14 -- from the level bars to the dock, on either side
local BOTTOM = 8 -- kept free under the dock
local SMALLEST = 0.5

export type Layout = {
	top: number, -- of the dock
	scale: number, -- of the dock
	beside: number?, -- how far right the level bars move to stand next to the dock; nil: they are above it
}

function DockLayout.length(count: number): number
	return count * DockLayout.BUTTON + (count - 1) * DockLayout.GAP
end

function DockLayout.touch(height: number, count: number, levelsHeight: number): Layout
	local length = DockLayout.length(count)
	local under = DockLayout.COINS_BOTTOM + DockLayout.COINS_GAP
	local below = under + levelsHeight + LEVELS_GAP
	if below + length + BOTTOM <= height then
		return { top = below, scale = 1, beside = nil }
	end
	local scale = math.clamp((height - under - BOTTOM) / length, SMALLEST, 1)
	return { top = under, scale = scale, beside = DockLayout.BUTTON * scale + LEVELS_GAP }
end

return DockLayout
