--!strict
-- Where the HUD's buttons go. The dock is on the left; Rebirth and Shop are on the
-- right. All sizes are in the HUD's own units (Components.screen).
--   DockLayout.touch(height, count, levelsHeight) -> { top, scale, beside }
--   DockLayout.rebirthSignScale(width, height) -> number
--   DockLayout.shopOffset(touch) -> number
--   DockLayout.note(touch, width, height, levelsHeight, ready) -> (right, top?)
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
DockLayout.REBIRTH_AT = 0.5 -- its middle, as a share of the height: between the Admin button and the jump button
DockLayout.RIGHT_SCALE = 1.2 -- of Rebirth and Shop
DockLayout.EDGE = 16 -- from Rebirth and Shop to the edge of the screen
-- What else belongs at the right edge stays this far from it, to the left of Rebirth and Shop.
DockLayout.RIGHT_CLEAR = DockLayout.EDGE + DockLayout.BUTTON * DockLayout.RIGHT_SCALE + 14
DockLayout.READY_GAP = 8 -- between Rebirth and its "Ready!", in the button's own units
local READY_WIDTH = 84 -- of that at its largest, in the same units
DockLayout.SIGN_WIDTH, DockLayout.SIGN_HEIGHT = 280, 100 -- the "Time to rebirth!" sign, left of Rebirth
DockLayout.LEFT = 16
DockLayout.COINS_BOTTOM = 12 + 56 -- the bottom edge of the coins
DockLayout.COINS_GAP = 8 -- from the coins to what is under them
local LEVELS_GAP = 14 -- from the level bars to the dock, on either side
local BOTTOM = 8 -- kept free under the dock
local SMALLEST = 0.5
local MIDDLE = 248 -- half of what the bull ride needs in the middle, on a screen 760 high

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

-- How large the "Time to rebirth!" sign is on this screen. On a narrow phone held sideways it
-- shrinks to stay out of the middle, where the bull's discs fall.
function DockLayout.rebirthSignScale(width: number, height: number): number
	if height > width then
		return 1
	end
	local middle = MIDDLE * math.clamp(height / 760, 0.93, 1.2) -- as BullUI sizes it
	return math.clamp((width / 2 - DockLayout.RIGHT_CLEAR - middle) / DockLayout.SIGN_WIDTH, 0.7, 1)
end

-- How far Shop's middle is below Rebirth's. On a touch screen it is above it: the jump
-- button is below. On a computer the list of players is above.
function DockLayout.shopOffset(touch: boolean): number
	local button = if touch then DockLayout.BUTTON else DockLayout.COMPUTER_BUTTON
	return (button * DockLayout.RIGHT_SCALE + DockLayout.GAP) * (if touch then -1 else 1)
end

-- Where the tutorial's note goes: how far its right edge is from the screen's, always left of
-- Rebirth and Shop, and of "Ready!" when that is there; and how far down its top is, nil for
-- halfway down. Phones: up high, clear of the jump button. On one held upright it goes under
-- the level bars, which is above Shop. Computers: clear of the list of players.
function DockLayout.note(touch: boolean, width: number, height: number, levelsHeight: number, ready: boolean): (number, number?)
	if touch and height > width then
		return DockLayout.RIGHT_CLEAR, DockLayout.COINS_BOTTOM + DockLayout.COINS_GAP + levelsHeight + LEVELS_GAP
	end
	local right = DockLayout.RIGHT_CLEAR + if ready then (DockLayout.READY_GAP + READY_WIDTH) * DockLayout.RIGHT_SCALE else 0
	return right, if touch then 60 else nil
end

return DockLayout
