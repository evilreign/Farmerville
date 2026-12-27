--!strict
-- Where the card with the result of a round goes, and how it is laid out. All sizes are in the
-- units of C.screen; ui is C.currentScale, which makes those small on a phone.
--   ResultLayout.place(width, height, ui, touch) -> Place
--
-- On a phone the card is as large as fits between the dock and Rebirth and above the level bar.
-- Held sideways that is low and wide, so the stars go beside the title; held upright it is
-- narrow, so the words get more lines.
local DockLayout = require(script.Parent.Parent.UI.DockLayout)
local LevelBars = require(script.Parent.Parent.UI.LevelBars)

local ResultLayout = {}

ResultLayout.BAR_UP = 12 -- the level bar's bottom edge while the card is up
local UNDER = ResultLayout.BAR_UP + 28 + 8 -- kept free for it
local EDGE = 8
local READABLE = 0.85 -- the least a unit of the card is in pixels, where there is room
local JUMP = 101 -- pixels from the right edge to the left one of a phone's jump button

export type Slot = { y: number, height: number, size: number } -- from the top of the card's inside, and the text's size
export type Look = { width: number, height: number, padding: number, button: number, inline: boolean, title: Slot, stars: Slot, line: Slot, gain: Slot, note: Slot }
export type Place = { x: number, y: number, scale: number, look: Look } -- x, y: its middle

local NORMAL: Look = {
	width = 460,
	height = 344,
	padding = 22,
	button = 54,
	inline = false,
	title = { y = 0, height = 36, size = 28 },
	stars = { y = 42, height = 52, size = 46 },
	line = { y = 98, height = 26, size = 17 },
	gain = { y = 134, height = 44, size = 34 },
	note = { y = 180, height = 44, size = 17 },
}
local LOW: Look = {
	width = 500,
	height = 250,
	padding = 18,
	button = 52,
	inline = true,
	title = { y = 0, height = 34, size = 25 },
	stars = { y = 0, height = 34, size = 32 },
	line = { y = 36, height = 24, size = 18 },
	gain = { y = 62, height = 40, size = 32 },
	note = { y = 104, height = 48, size = 19 },
}
local NARROW: Look = {
	width = 250,
	height = 392,
	padding = 18,
	button = 52,
	inline = false,
	title = { y = 0, height = 64, size = 25 },
	stars = { y = 64, height = 52, size = 44 },
	line = { y = 120, height = 44, size = 17 },
	gain = { y = 168, height = 40, size = 26 },
	note = { y = 210, height = 88, size = 17 },
}

function ResultLayout.place(width: number, height: number, ui: number, touch: boolean): Place
	local dock = if touch then DockLayout.BUTTON * DockLayout.touch(height, 4, LevelBars.HEIGHT).scale else DockLayout.COMPUTER_BUTTON * DockLayout.COMPUTER_SCALE
	local left, right = DockLayout.LEFT + dock + EDGE, width - DockLayout.RIGHT_CLEAR
	local room = height - EDGE - UNDER
	local scale = math.max(1, READABLE / ui)

	local look = NORMAL
	if (right - left) < NORMAL.width * scale and height > width then
		look = NARROW
	elseif NORMAL.height * scale > room then
		look = LOW
		if touch then
			right = math.min(right, width - JUMP / ui)
			-- In the middle, so the same on both sides.
			left = math.max(left, width - right)
		end
	end
	scale = math.min(scale, (right - left) / look.width, room / look.height)
	local halfWide, halfHigh = look.width * scale / 2, look.height * scale / 2
	return {
		x = math.clamp(width / 2, left + halfWide, math.max(left + halfWide, right - halfWide)),
		y = math.clamp(height * 0.46, EDGE + halfHigh, height - UNDER - halfHigh + 0.01),
		scale = scale,
		look = look,
	}
end

return ResultLayout
