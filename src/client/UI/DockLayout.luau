--!strict
-- Where the HUD's buttons go. The dock is on the left; Rebirth, Shop, Trade and Emotes
-- are on the right; News and Settings are at the very top. All sizes are in the HUD's own units (Components.screen).
--   DockLayout.touch(height, count, levelsHeight) -> { top, scale, beside }
--   DockLayout.computer(height, count, levelsHeight) -> the same
--   DockLayout.rebirthSignScale(width, height) -> number
--   DockLayout.rebirthSignAt(touch, width, height, ui) -> number
--   DockLayout.right(touch, width, height, ui) -> { scale, rebirth, shop, trade, emotes }
--   DockLayout.strip(width, height) -> { width, height, top, words }
--   DockLayout.corner(touch, width, height, ui) -> { right, bottom }
--   DockLayout.ride(touch, width, height, ui, two) -> { right, tall, getOff, passengers, top }
--   DockLayout.note(touch, width, height, levelsHeight, limit?) -> { middle, top, width }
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
DockLayout.REBIRTH_AT = 0.5 -- its middle, as a share of the height, where there is room around it
DockLayout.RIGHT_SCALE = 1.2 -- of the buttons on the right, at most
DockLayout.EDGE = 16 -- from those to the edge of the screen
-- What else belongs at the right edge stays this far from it, to the left of them.
DockLayout.RIGHT_CLEAR = DockLayout.EDGE + DockLayout.BUTTON * DockLayout.RIGHT_SCALE + 14
DockLayout.SIGN_WIDTH, DockLayout.SIGN_HEIGHT = 280, 100 -- the "Time to rebirth!" sign, left of Rebirth
DockLayout.LEFT = 16
DockLayout.LEVELS_WIDTH = 340 -- of the level bars
local NOTE_WIDTH, NOTE_TOP = 540, 14 -- the tutorial's note, and room for its beating rim
local NOTE_GAP = 20 -- from it to what is beside it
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

-- On a computer: always one column under the level bars. In a low window the buttons get smaller.
function DockLayout.computer(height: number, count: number, levelsHeight: number): Layout
	local top = DockLayout.COINS_BOTTOM + DockLayout.COINS_GAP + levelsHeight + LEVELS_GAP
	local length = count * DockLayout.COMPUTER_BUTTON + (count - 1) * DockLayout.GAP
	return { top = top, scale = math.clamp((height - top - BOTTOM) / length, SMALLEST, DockLayout.COMPUTER_SCALE), beside = nil }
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

export type Right = { scale: number, rebirth: number, shop: number, trade: number, emotes: number }

-- The morning bonus's sign, at most so large.
DockLayout.CORNER_WIDTH, DockLayout.CORNER_HEIGHT = 140, 56
DockLayout.CORNER_BOTTOM = BOTTOM -- on a computer
local CORNER_GAP = 20 -- from it to the buttons: the rims of both are in between

local ADMIN_BOTTOM = 60 -- the Admin button in the corner, with some room
local RIGHT_SMALLEST = 0.7
local RIGHT_GAP = 6 -- between two of them on a screen that is short of room
local RIGHT_COUNT = 4
local RACE_BAR = 126 -- how far down a race's bar and place reach

-- The column on the right: its scale, and how far down the middle of each button is. On a computer
-- it goes down from Rebirth: the list of players is above. On a touch screen Shop is above Rebirth,
-- and all stay between the Admin button and Roblox's jump button, which is so many pixels large.
-- ui: how many pixels one of the HUD's units is (Components.currentScale).
function DockLayout.right(touch: boolean, width: number, height: number, ui: number): Right
	local button = if touch then DockLayout.BUTTON else DockLayout.COMPUTER_BUTTON
	local scale, middle = DockLayout.RIGHT_SCALE, height * DockLayout.REBIRTH_AT
	if not touch then
		local half, step = button * scale / 2, button * scale + DockLayout.GAP
		middle = math.min(middle, height - BOTTOM - half - step * (RIGHT_COUNT - 1))
		return { scale = scale, rebirth = middle, shop = middle + step, trade = middle + step * 2, emotes = middle + step * 3 }
	end
	local jump = (if math.min(width, height) * ui <= 500 then 90 else 210) / ui
	local room = height - jump - ADMIN_BOTTOM
	scale = math.clamp((room - RIGHT_GAP * (RIGHT_COUNT - 1)) / (button * RIGHT_COUNT), RIGHT_SMALLEST, scale)
	local gap = math.clamp((room - button * scale * RIGHT_COUNT) / (RIGHT_COUNT - 1), 0, DockLayout.GAP)
	local step, half = button * scale + gap, button * scale / 2
	middle = math.max(middle + step / 4, ADMIN_BOTTOM + half + step) -- a little lower: clear of the notes above, and of the bull ride below
	middle = math.min(middle, height - jump - half - step * 2)
	return { scale = scale, shop = middle - step, rebirth = middle, trade = middle + step, emotes = middle + step * 2 }
end

-- How far down the middle of the "Time to rebirth!" sign is: beside Rebirth, but under the bar at the top of a race.
function DockLayout.rebirthSignAt(touch: boolean, width: number, height: number, ui: number): number
	return math.max(DockLayout.right(touch, width, height, ui).rebirth, RACE_BAR + DockLayout.SIGN_HEIGHT * DockLayout.rebirthSignScale(width, height) / 2)
end

-- News and Settings, in the strip beside Roblox's own buttons at the very top of the screen.
-- All of it is in pixels, as that strip is. width, height: of the part of it that is free.
export type Strip = { width: number, height: number, top: number, words: boolean }

DockLayout.STRIP_GAP = 8 -- between the two, and to the edge of the screen
local STRIP_HIGH, STRIP_LOW = 44, 36
local STRIP_WIDE = 126 -- with its name on it
function DockLayout.strip(width: number, height: number): Strip
	local high = math.clamp(height, STRIP_LOW, STRIP_HIGH)
	local words = width >= STRIP_WIDE * 2 + DockLayout.STRIP_GAP * 3
	return { width = if words then STRIP_WIDE else high + 6, height = high, top = math.max(0, (height - high) / 2), words = words }
end

local PHONE_LIFT, TABLET_LIFT = 94, 100 -- pixels: over the jump button; over the numbered bar
local TABLET_JUMP = 178 -- pixels from the right edge to the left of the jump button
local OVER_MIDDLE = 110 -- over the buttons above the numbered bar, which reach far on a narrow screen

export type Corner = { right: number, bottom: number } -- from those edges of the screen to the sign

-- As far into the bottom right corner as there is nothing else: left of the buttons
-- on the right, and on a touch screen above the numbered bar and clear of the jump button.
function DockLayout.corner(touch: boolean, width: number, height: number, ui: number): Corner
	local column = DockLayout.right(touch, width, height, ui)
	local button = if touch then DockLayout.BUTTON else DockLayout.COMPUTER_BUTTON
	local right = DockLayout.EDGE + button * column.scale + CORNER_GAP
	if not touch then
		return { right = right, bottom = DockLayout.CORNER_BOTTOM }
	elseif math.min(width, height) * ui > 500 then
		return { right = math.max(right, TABLET_JUMP / ui), bottom = TABLET_LIFT / ui }
	end
	return { right = right, bottom = PHONE_LIFT / ui + if height > width then OVER_MIDDLE else 0 }
end

-- The buttons while you ride (GetOff.luau): in that same corner, Get off with Passengers under it.
-- All but `tall` are how far something is from the right or the bottom edge.
export type Ride = { right: number, tall: number, getOff: number, passengers: number, top: number }

DockLayout.RIDE_WIDTH = 190
local RIDE_HEIGHT, RIDE_GAP = 48, 10
local FINGER = 40 -- pixels a button is always tall, however small our own units get
local BAR_HALF, BAR_TOP = 297, 74 -- pixels: half of the numbered bar on a computer; its top

function DockLayout.ride(touch: boolean, width: number, height: number, ui: number, two: boolean): Ride
	local corner = DockLayout.corner(touch, width, height, ui)
	local bottom = corner.bottom
	if not touch and width - corner.right - DockLayout.RIDE_WIDTH < width / 2 + BAR_HALF / ui + RIDE_GAP then
		bottom = BAR_TOP / ui + RIDE_GAP -- a narrow window: over the bar
	end
	local tall = math.ceil(math.max(RIDE_HEIGHT, FINGER / ui))
	local getOff = bottom + if two then tall + RIDE_GAP else 0
	return { right = corner.right, tall = tall, getOff = getOff, passengers = bottom, top = getOff + tall }
end

export type Note = { middle: number, top: number, width: number }

-- Where the tutorial's note goes: at the top, in the middle where there is room for that, and
-- else between the level bars and the buttons on the right. On a phone held upright it goes
-- under the level bars, between the dock and the edge: Shop is far below it there.
-- limit: something else is at the right edge, from there on.
function DockLayout.note(touch: boolean, width: number, height: number, levelsHeight: number, limit: number?): Note
	local upright = touch and height > width
	local left, right, top = DockLayout.LEFT, width - DockLayout.RIGHT_CLEAR, NOTE_TOP
	if upright then
		left += DockLayout.BUTTON * DockLayout.LARGEST
		right = width - DockLayout.EDGE
		top = DockLayout.COINS_BOTTOM + DockLayout.COINS_GAP + levelsHeight + LEVELS_GAP
	else
		left += DockLayout.LEVELS_WIDTH + if touch then DockLayout.touch(height, 4, levelsHeight).beside or 0 else 0
	end
	left += NOTE_GAP
	right = math.min(right - (if upright then NOTE_GAP / 2 else 0), limit or math.huge)
	local size = math.min(NOTE_WIDTH, right - left)
	return { middle = math.clamp(width / 2, left + size / 2, right - size / 2), top = top, width = size }
end

return DockLayout
