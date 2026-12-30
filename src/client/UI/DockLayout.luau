--!strict
-- Where the HUD's buttons go. The dock is on the left; Rebirth, News, Shop, Trade, Emotes
-- and Settings are at the top. All sizes are in the HUD's own units (Components.screen).
--   DockLayout.touch(height, count, levelsHeight) -> { top, scale, beside }
--   DockLayout.rebirthSignScale(width, height) -> number
--   DockLayout.row(touch, width, height, ui, levelsHeight, count) -> { scale, at, bottom }
--   DockLayout.under   how far down that row reaches now
--   DockLayout.corner(touch, width, height, ui) -> { right, bottom }
--   DockLayout.note(touch, width, height, levelsHeight, limit?, under?) -> { middle, top, width }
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
DockLayout.EDGE = 16 -- from what is at the right edge to that edge
DockLayout.SIGN_AT = 0.5 -- the middle of the "Time to rebirth!" sign at the right edge, as a share of the height
DockLayout.SIGN_WIDTH, DockLayout.SIGN_HEIGHT = 280, 100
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

-- How large the "Time to rebirth!" sign is on this screen. On a narrow phone held sideways it
-- shrinks to stay out of the middle, where the bull's discs fall.
function DockLayout.rebirthSignScale(width: number, height: number): number
	if height > width then
		return 1
	end
	local middle = MIDDLE * math.clamp(height / 760, 0.93, 1.2) -- as BullUI sizes it
	return math.clamp((width / 2 - DockLayout.EDGE - middle) / DockLayout.SIGN_WIDTH, 0.7, 1)
end

-- The row at the top.
export type Row = {
	scale: number,
	at: { Vector2 }, -- the middle of each button, from the top left corner of the screen
	bottom: number, -- of the lowest button
}

local ROW_TOP = 14 -- the key hints stick out over the buttons
local ROW_GAP = 14 -- from the row to what is beside it
local ADMIN_SIDE, ADMIN_BOTTOM = 16 + 92 + 12, 60 -- the Admin button in the corner, with some room
local PLAYER_LIST = 250 -- pixels: Roblox's list of players in the top right corner of a computer
local SQUEEZED = 0.7 -- smaller than this on a screen held upright, they go in two lines
local LINE = 3 -- buttons in each of those

-- Rebirth, News, Shop, Trade, Emotes and Settings: one row in the middle of the top, right of the
-- level bars and clear of the Admin button and the list of players. On a phone held upright there
-- is no room for that: two lines, between the level bars and the edge, under the Admin button.
-- ui: how many pixels one of the HUD's units is (Components.currentScale).
function DockLayout.row(touch: boolean, width: number, height: number, ui: number, levelsHeight: number, count: number): Row
	local button = if touch then DockLayout.BUTTON else DockLayout.COMPUTER_BUTTON
	local left = DockLayout.LEFT + DockLayout.LEVELS_WIDTH + ROW_GAP + if touch then DockLayout.touch(height, 4, levelsHeight).beside or 0 else 0
	local right = width - if touch then ADMIN_SIDE else PLAYER_LIST / ui
	local function long(buttons: number): number
		return button * buttons + DockLayout.GAP * (buttons - 1)
	end
	local scale, top, columns = math.min(1, (right - left) / long(count)), ROW_TOP, count
	local start = 0
	if touch and height > width and scale < SQUEEZED then
		right = width - DockLayout.EDGE
		scale, top, columns = math.min(1, (right - left) / long(LINE)), ADMIN_BOTTOM, LINE
		start = right - long(LINE) * scale
	else
		local wide = long(count) * scale
		start = math.clamp(width / 2 - wide / 2, left, math.max(left, right - wide))
	end
	local at, step = {}, (button + DockLayout.GAP) * scale
	for i = 0, count - 1 do
		table.insert(at, Vector2.new(start + button * scale / 2 + step * (i % columns), top + button * scale / 2 + step * (i // columns)))
	end
	return { scale = scale, at = at, bottom = at[count].Y + button * scale / 2 }
end

-- How far down that row reaches now; 0 while it is away. The HUD keeps it.
DockLayout.under = 0
DockLayout.UNDER_GAP = 18 -- from the row to what is under it

-- The morning bonus's sign, at most so large.
DockLayout.CORNER_WIDTH, DockLayout.CORNER_HEIGHT = 140, 56
DockLayout.CORNER_BOTTOM = BOTTOM -- on a computer
local PHONE_LIFT, TABLET_LIFT = 94, 100 -- pixels: over the jump button; over the numbered bar
local TABLET_JUMP = 178 -- pixels from the right edge to the left of the jump button
local OVER_MIDDLE = 110 -- over the buttons above the numbered bar, which reach far on a narrow screen

export type Corner = { right: number, bottom: number } -- from those edges of the screen to the sign

-- As far into the bottom right corner as there is nothing else: on a touch screen above the
-- numbered bar and clear of the jump button.
function DockLayout.corner(touch: boolean, width: number, height: number, ui: number): Corner
	if not touch then
		return { right = DockLayout.EDGE, bottom = DockLayout.CORNER_BOTTOM }
	elseif math.min(width, height) * ui > 500 then
		return { right = math.max(DockLayout.EDGE, TABLET_JUMP / ui), bottom = TABLET_LIFT / ui }
	end
	return { right = DockLayout.EDGE, bottom = PHONE_LIFT / ui + if height > width then OVER_MIDDLE else 0 }
end

export type Note = { middle: number, top: number, width: number }

-- Where the tutorial's note goes: under the row at the top, in the middle where there is room for
-- that, and else between the level bars and the edge. On a phone held upright it goes under the
-- level bars too, between the dock and the edge.
-- limit: something else is at the right edge, from there on. under: DockLayout.under, 0 without it.
function DockLayout.note(touch: boolean, width: number, height: number, levelsHeight: number, limit: number?, under: number?): Note
	local upright = touch and height > width
	local left, right, top = DockLayout.LEFT, width - DockLayout.EDGE, NOTE_TOP
	if upright then
		left += DockLayout.BUTTON * DockLayout.LARGEST
		top = DockLayout.COINS_BOTTOM + DockLayout.COINS_GAP + levelsHeight + LEVELS_GAP
	else
		left += DockLayout.LEVELS_WIDTH + if touch then DockLayout.touch(height, 4, levelsHeight).beside or 0 else 0
	end
	if under and under > 0 then
		top = math.max(top, under + DockLayout.UNDER_GAP)
	end
	left += NOTE_GAP
	right = math.min(right - NOTE_GAP / 2, limit or math.huge)
	local size = math.min(NOTE_WIDTH, right - left)
	return { middle = math.clamp(width / 2, left + size / 2, right - size / 2), top = top, width = size }
end

return DockLayout
