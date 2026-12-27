--!strict
-- Where the HUD's buttons go. The dock is on the left; Rebirth and Shop are on the
-- right. All sizes are in the HUD's own units (Components.screen).
--   DockLayout.touch(height, count, levelsHeight) -> { top, scale, beside }
--   DockLayout.right(height, count, touch) -> how far down the middle of the right side's buttons is
--
-- On a touch screen the dock always stays in one column. It hangs under
-- the level bars where that leaves room for every button (tablets, a phone held
-- upright). On a phone held sideways it starts right under the coins, with the level
-- bars next to it, and shrinks as far as it has to.
local DockLayout = {}

DockLayout.BUTTON = 84 -- a button on a touch screen, before the dock's scale
DockLayout.COMPUTER_BUTTON = 80
DockLayout.GAP = 12 -- between two buttons
DockLayout.LARGEST = 1.28 -- the dock's scale where there is room for it
DockLayout.COMPUTER_SCALE = 1.2
DockLayout.EDGE = 16 -- from the buttons on the right to the edge of the screen
-- What else belongs at the right edge stays this far from it, to the left of those buttons.
DockLayout.RIGHT_CLEAR = DockLayout.EDGE + DockLayout.BUTTON + 14
DockLayout.LEFT = 16
DockLayout.COINS_BOTTOM = 12 + 56 -- the bottom edge of the coins
DockLayout.COINS_GAP = 8 -- from the coins to what is under them
local LEVELS_GAP = 14 -- from the level bars to the dock, on either side
local BOTTOM = 8 -- kept free under the dock
local SMALLEST = 0.5
local JUMP_TOP = 172 -- on a phone: from the bottom of the screen to clear of Roblox's jump button

export type Layout = {
	top: number, -- of the dock
	scale: number, -- of the dock
	beside: number?, -- how far right the level bars move to stand next to the dock; nil: they are above it
}

function DockLayout.length(count: number): number
	return count * DockLayout.BUTTON + (count - 1) * DockLayout.GAP
end

function DockLayout.touch(height: number, count: number, levelsHeight: number): Layout
	local length, largest = DockLayout.length(count), DockLayout.LARGEST
	local under = DockLayout.COINS_BOTTOM + DockLayout.COINS_GAP
	local below = under + levelsHeight + LEVELS_GAP
	if below + length * largest + BOTTOM <= height then
		return { top = below, scale = largest, beside = nil }
	end
	local scale = math.clamp((height - under - BOTTOM) / length, SMALLEST, largest)
	return { top = under, scale = scale, beside = DockLayout.BUTTON * scale + LEVELS_GAP }
end

-- Halfway down the screen, or a little higher on a phone so low that the last button
-- would reach the jump button.
function DockLayout.right(height: number, count: number, touch: boolean): number
	local middle = height / 2
	return if touch then math.min(middle, height - JUMP_TOP - DockLayout.length(count) / 2) else middle
end

return DockLayout
