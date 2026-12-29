--!strict
-- Where the HUD's buttons go. The dock is on the left; Rebirth, News, Shop, Trade, Emotes
-- and Settings are on the right. All sizes are in the HUD's own units (Components.screen).
--   DockLayout.touch(height, count, levelsHeight) -> { top, scale, beside }
--   DockLayout.rebirthSignScale(width, height) -> number
--   DockLayout.right(touch, width, height, ui) -> { scale, rebirth, news, shop, trade, emotes, emotesIn, settings, settingsIn }
--   DockLayout.corner(touch, width, height, ui) -> { right, bottom }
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

-- How large the "Time to rebirth!" sign is on this screen. On a narrow phone held sideways it
-- shrinks to stay out of the middle, where the bull's discs fall.
function DockLayout.rebirthSignScale(width: number, height: number): number
	if height > width then
		return 1
	end
	local middle = MIDDLE * math.clamp(height / 760, 0.93, 1.2) -- as BullUI sizes it
	return math.clamp((width / 2 - DockLayout.RIGHT_CLEAR - middle) / DockLayout.SIGN_WIDTH, 0.7, 1)
end

-- emotesIn: how far left of the column Emotes is; 0: in it.
-- settings, settingsIn: the same for Settings, which is left of Emotes. On a computer with a narrow
-- window it is a row higher, left of Trade: the morning bonus's sign needs the room beside Emotes.
-- (There they may touch the "Time to rebirth!" sign, but that is only up in a minigame, and they aren't then.)
export type Right = { scale: number, rebirth: number, news: number, shop: number, trade: number, emotes: number, emotesIn: number, settings: number, settingsIn: number }

-- The morning bonus's sign, at most so large.
DockLayout.CORNER_WIDTH, DockLayout.CORNER_HEIGHT = 140, 56
DockLayout.CORNER_BOTTOM = BOTTOM -- on a computer
local CORNER_GAP = 20 -- from it to the buttons: the rims of both are in between
local CORNER_WORDS = 360 -- how wide its words can get
local HALF_BAR = 300 -- pixels: half of the numbered bar on a computer

local ADMIN_BOTTOM = 60 -- the Admin button in the corner, with some room
local RIGHT_SMALLEST = 0.7
local RIGHT_GAP = 6 -- between two of them on a screen that is short of room
local THUMB = 42 -- pixels: no smaller than this for the sake of a fifth button in the column

-- The column on the right: its scale, and how far down the middle of each button is. News is
-- always right above Shop. On a computer the column goes down from Rebirth: the list of players
-- is above. On a touch screen Rebirth is under Shop, and all stay between the Admin button
-- and Roblox's jump button, which is so many pixels large. Emotes is the last one; on a phone too
-- low for five it stands left of Trade. ui: how many pixels one of the HUD's units is
-- (Components.currentScale).
function DockLayout.right(touch: boolean, width: number, height: number, ui: number): Right
	local button = if touch then DockLayout.BUTTON else DockLayout.COMPUTER_BUTTON
	local scale, middle = DockLayout.RIGHT_SCALE, height * DockLayout.REBIRTH_AT
	if not touch then
		-- The top stays where four large ones would start, clear of the list of players.
		local large = button * scale
		local top = math.min(middle - large / 2, height - BOTTOM - large * 4 - DockLayout.GAP * 3)
		scale = math.min(scale, (height - BOTTOM - top - DockLayout.GAP * 4) / (button * 5))
		local step = button * scale + DockLayout.GAP
		middle = top + button * scale / 2
		local sign = DockLayout.EDGE + step + button * scale + CORNER_GAP + DockLayout.CORNER_WIDTH
		local narrow = width - sign < width / 2 + HALF_BAR / ui
		return {
			scale = scale,
			rebirth = middle,
			news = middle + step,
			shop = middle + step * 2,
			trade = middle + step * 3,
			emotes = middle + step * 4,
			emotesIn = 0,
			settings = middle + step * (if narrow then 3 else 4),
			settingsIn = step,
		}
	end
	local jump = (if math.min(width, height) * ui <= 500 then 90 else 210) / ui
	local room = height - jump - ADMIN_BOTTOM
	local function largest(count: number): number
		return (room - RIGHT_GAP * (count - 1)) / (button * count)
	end
	local count = if largest(5) * button * ui >= THUMB then 5 else 4
	scale = math.clamp(largest(count), RIGHT_SMALLEST, scale)
	local gap = math.clamp((room - button * scale * count) / (count - 1), 0, DockLayout.GAP)
	local step, half = button * scale + gap, button * scale / 2
	middle = math.max(middle + step / 4, ADMIN_BOTTOM + half + step * 2) -- a little lower: clear of the notes above, and of the bull ride below
	middle = math.min(middle, height - jump - half - step * (count - 3))
	local beside = count == 4
	local last = middle + step * (if beside then 1 else 2)
	return {
		scale = scale,
		rebirth = middle,
		news = middle - step * 2,
		shop = middle - step,
		trade = middle + step,
		emotes = last,
		emotesIn = if beside then step else 0,
		settings = last,
		settingsIn = if beside then step * 2 else step,
	}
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
	local function leftOf(inwards: number): number
		return DockLayout.EDGE + inwards + button * column.scale + CORNER_GAP
	end
	local right = leftOf(if column.settings == column.emotes then column.settingsIn else column.emotesIn)
	if not touch then
		return { right = right, bottom = DockLayout.CORNER_BOTTOM }
	elseif math.min(width, height) * ui > 500 then
		return { right = math.max(right, TABLET_JUMP / ui), bottom = TABLET_LIFT / ui }
	end
	local bottom = PHONE_LIFT / ui + if height > width then OVER_MIDDLE else 0
	if right + CORNER_WORDS > width then -- too narrow for that: over Settings
		return { right = leftOf(column.emotesIn), bottom = math.max(bottom, height - column.settings + button * column.scale / 2 + 8) }
	end
	return { right = right, bottom = bottom }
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
