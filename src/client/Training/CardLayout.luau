--!strict
-- Where the cards of the training minigames go, and how they are laid out. All sizes are in the
-- units of C.screen; ui is C.currentScale, which makes those small on a phone.
--   CardLayout.result(width, height, ui, touch) -> Place   the result of a round
--   CardLayout.signUp(width, height, ui, touch) -> Place   the card before one
--
-- On a phone a card is as large as fits. The result stays between the dock and Rebirth and above
-- the level bar: low and wide when the phone is held sideways, narrow with more lines for the
-- words when it is held upright. The card before a round may go over the dock.
local DockLayout = require(script.Parent.Parent.UI.DockLayout)
local LevelBars = require(script.Parent.Parent.UI.LevelBars)

local CardLayout = {}

CardLayout.BAR_UP = 12 -- the level bar's bottom edge while the result is up
local UNDER = CardLayout.BAR_UP + 28 + 8 -- kept free for it
local EDGE = 8
local READABLE = 0.85 -- the least a unit of a card is in pixels, where there is room
local JUMP = 101 -- pixels from the right edge to the left one of a phone's jump button

export type Box = { x: number, y: number, width: number, height: number, size: number? } -- size: of the text
export type Look = { width: number, height: number, sign: Box, boxes: { [string]: Box } } -- from the board's top left; the sign sticks out above
export type Place = { x: number, y: number, scale: number, look: Look } -- x, y: the board's middle

local function box(x: number, y: number, width: number, height: number, size: number?): Box
	return { x = x, y = y, width = width, height = height, size = size }
end

local RESULT: Look = {
	width = 460,
	height = 344,
	sign = box(20, -24, 420, 62, 25),
	boxes = {
		Paper = box(24, 46, 412, 212),
		Stars = box(140, 58, 180, 56),
		Line = box(40, 118, 380, 26, 17),
		Gain = box(40, 146, 380, 44, 34),
		Note = box(40, 192, 380, 52, 17),
		Again = box(24, 268, 201, 52, 22),
		Done = box(235, 268, 201, 52, 22),
	},
}
local RESULT_LOW: Look = {
	width = 500,
	height = 242,
	sign = box(40, -18, 420, 46, 23),
	boxes = {
		Paper = box(20, 32, 460, 142),
		Stars = box(50, 40, 144, 44),
		Gain = box(210, 40, 240, 44, 32),
		Line = box(34, 86, 432, 24, 18),
		Note = box(34, 112, 432, 52, 18.5),
		Again = box(20, 179, 225, 46, 21),
		Done = box(255, 179, 225, 46, 21),
	},
}
local RESULT_NARROW: Look = {
	width = 250,
	height = 404,
	sign = box(6, -24, 238, 76, 20),
	boxes = {
		Paper = box(17, 58, 216, 270),
		Stars = box(53, 70, 144, 46),
		Line = box(29, 118, 192, 64, 17),
		Gain = box(29, 184, 192, 38, 28),
		Note = box(29, 224, 192, 92, 17),
		Again = box(17, 336, 104, 48, 18),
		Done = box(129, 336, 104, 48, 18),
	},
}

local SIGN_UP: Look = {
	width = 480,
	height = 430,
	sign = box(60, -24, 360, 62, 28),
	boxes = {
		Paper = box(24, 46, 432, 106),
		How = box(42, 54, 396, 90, 16),
		Mine = box(24, 158, 432, 72),
		Next = box(24, 236, 432, 72),
		Maxed = box(28, 312, 424, 40, 15),
		Auto = box(24, 357, 140, 52, 19),
		Start = box(174, 357, 282, 52, 24),
	},
}
local SIGN_UP_LOW: Look = {
	width = 800,
	height = 300,
	sign = box(210, -24, 380, 62, 28),
	boxes = {
		Paper = box(22, 46, 340, 150),
		How = box(38, 54, 308, 134, 16),
		Mine = box(370, 46, 408, 72),
		Next = box(370, 124, 408, 72),
		Maxed = box(90, 199, 620, 24, 16),
		Auto = box(120, 226, 170, 52, 20),
		Start = box(300, 226, 380, 52, 24),
	},
}

-- How large it can be there, with its sign, and its middle: as near to x and y as fits.
local function scaleIn(look: Look, width: number, height: number, ui: number): number
	return math.min(math.max(1, READABLE / ui), width / look.width, height / (look.height - look.sign.y))
end

local function put(look: Look, scale: number, x: number, y: number, left: number, top: number, right: number, bottom: number): Place
	local halfWide, halfHigh = look.width * scale / 2, look.height * scale / 2
	local above = -look.sign.y * scale
	return {
		x = math.clamp(x, left + halfWide, math.max(left + halfWide, right - halfWide)),
		y = math.clamp(y, top + above + halfHigh, math.max(top + above + halfHigh, bottom - halfHigh)),
		scale = scale,
		look = look,
	}
end

function CardLayout.result(width: number, height: number, ui: number, touch: boolean): Place
	local dock = if touch then DockLayout.BUTTON * DockLayout.touch(height, 4, LevelBars.HEIGHT).scale else DockLayout.COMPUTER_BUTTON * DockLayout.COMPUTER_SCALE
	local left, right = DockLayout.LEFT + dock + EDGE, width - DockLayout.RIGHT_CLEAR
	local room = height - EDGE - UNDER
	local wanted = math.max(1, READABLE / ui)

	local look = RESULT
	if right - left < RESULT.width * wanted and height > width then
		look = RESULT_NARROW
	elseif (RESULT.height - RESULT.sign.y) * wanted > room then
		look = RESULT_LOW
		if touch then
			right = math.min(right, width - JUMP / ui)
			left = math.max(left, width - right) -- in the middle, so the same on both sides
		end
	end
	return put(look, scaleIn(look, right - left, room, ui), width / 2, height * 0.47, left, EDGE, right, height - UNDER)
end

function CardLayout.signUp(width: number, height: number, ui: number, touch: boolean): Place
	local wide, high = width - 2 * EDGE, height - 2 * EDGE
	local look, scale = SIGN_UP, scaleIn(SIGN_UP, wide, high, ui)
	local lowScale = scaleIn(SIGN_UP_LOW, wide, high, ui)
	if lowScale > scale then
		look, scale = SIGN_UP_LOW, lowScale
	end
	-- Held upright it goes to the bottom, under the tutorial's note.
	local y = if touch and height > width then height else height * 0.47
	return put(look, scale, width / 2, y, EDGE, EDGE, width - EDGE, height - EDGE)
end

return CardLayout
