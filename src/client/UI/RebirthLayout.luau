--!strict
-- Where everything in the rebirth menu goes, for the room there is (RebirthMenu.luau).
--   RebirthLayout.of(width, height) -> Look     width, height: the largest the window can be
--
-- wide: computers and tablets. low: a phone on its side, with the message beside the button.
-- tall: a phone upright, with everything in one column.
local Progression = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared").Config.Progression)

local RebirthLayout = {}

export type Box = { x: number, y: number, w: number, h: number }
export type Look = {
	name: string,
	width: number, -- of the window
	height: number,
	scale: number, -- of what is in it: the boxes are measured before this
	poster: Box,
	posterTitle: number, -- how far down its title is
	rowTop: number,
	rowStep: number,
	rowHeight: number,
	lost: Box,
	kept: Box,
	listTop: number,
	listLines: number, -- from the title of a list to its lines
	speed: Box,
	strength: Box,
	barText: number,
	barTrack: number,
	barThick: number,
	status: Box,
	statusPaper: boolean, -- on a paper of its own, off the seams of the planks
	statusAsking: number, -- how wide while there are two buttons
	buttons: Box,
	buttonsAt: Enum.HorizontalAlignment,
	buttonHeight: number,
	cancelWidth: number,
	goWidth: number,
}

local EDGE = 38 -- Components.BOARD_EDGE
local WIDTH, HEIGHT = 920, 590
local ENOUGH = 576 -- the wide one has this much to spare
local LOW_HEIGHT = 436 -- the least the low one needs
local TALL_WIDTH, TALL_HEIGHT = 600, 840
local TALL_LARGEST = 1.25

local function box(x: number, y: number, w: number, h: number): Box
	return { x = x, y = y, w = w, h = h }
end

-- Without a row for the farm, the other three share its room.
local function rows(step: number): number
	return if Progression.BY_REBIRTH then step else math.floor(step * 4 / 3)
end

local function wide(height: number): Look
	local top, cards, poster = 84, 268, 500
	local right = EDGE + poster + 14
	local rightWidth = WIDTH - EDGE - right
	local half = WIDTH / 2 - EDGE - 7
	return {
		name = "wide",
		width = WIDTH,
		height = height,
		scale = 1,
		poster = box(EDGE, top, poster, cards),
		posterTitle = 9,
		rowTop = 46,
		rowStep = rows(54),
		rowHeight = rows(54) - 8,
		lost = box(right, top, rightWidth, 100),
		kept = box(right, top + 112, rightWidth, cards - 112),
		listTop = 9,
		listLines = 29,
		speed = box(EDGE, top + cards + 12, half, 66),
		strength = box(WIDTH / 2 + 7, top + cards + 12, half, 66),
		barText = 7,
		barTrack = 37,
		barThick = 16,
		status = box(EDGE, height - 128, WIDTH - EDGE * 2, 30),
		statusPaper = false,
		statusAsking = WIDTH - EDGE * 2,
		buttonsAt = Enum.HorizontalAlignment.Center,
		buttons = box(0, height - 96, WIDTH, 62),
		buttonHeight = 58,
		cancelWidth = 190,
		goWidth = 320,
	}
end

local function low(room: number): Look
	local scale = math.min(1, room / LOW_HEIGHT)
	local height = room / scale
	local spare = height - LOW_HEIGHT
	local top, poster = 80, 500
	local cards = 218 + math.min(spare, 50)
	local step = rows(44 + math.min(spare, 50) // 5)
	local lost = 82 + math.min(spare, 50) // 3
	local right = EDGE + poster + 14
	local rightWidth = WIDTH - EDGE - right
	local half = WIDTH / 2 - EDGE - 7
	local buttonTop = height - 80
	local barTop = (top + cards + buttonTop - 48) / 2 -- midway between the cards and the button
	local buttons = 440
	return {
		name = "low",
		width = WIDTH * scale,
		height = room,
		scale = scale,
		poster = box(EDGE, top, poster, cards),
		posterTitle = 3,
		rowTop = 37,
		rowStep = step,
		rowHeight = step - 4,
		lost = box(right, top, rightWidth, lost),
		kept = box(right, top + lost + 8, rightWidth, cards - lost - 8),
		listTop = 5,
		listLines = 26,
		speed = box(EDGE, barTop, half, 48),
		strength = box(WIDTH / 2 + 7, barTop, half, 48),
		barText = 2,
		barTrack = 28,
		barThick = 12,
		status = box(EDGE, buttonTop, WIDTH - EDGE * 2 - 274 - 14, 50),
		statusPaper = true,
		statusAsking = WIDTH - EDGE * 2 - buttons - 10,
		buttonsAt = Enum.HorizontalAlignment.Right,
		buttons = box(WIDTH - EDGE - buttons, buttonTop, buttons, 50),
		buttonHeight = 50,
		cancelWidth = 150,
		goWidth = 274,
	}
end

local function tall(width: number, room: number): Look
	local scale = math.min(width / TALL_WIDTH, room / TALL_HEIGHT, TALL_LARGEST)
	local full = TALL_WIDTH - EDGE * 2
	return {
		name = "tall",
		width = TALL_WIDTH * scale,
		height = TALL_HEIGHT * scale,
		scale = scale,
		poster = box(EDGE, 84, full, 254),
		posterTitle = 7,
		rowTop = 43,
		rowStep = rows(50),
		rowHeight = rows(50) - 6,
		lost = box(EDGE, 348, full, 86),
		kept = box(EDGE, 442, full, 132),
		listTop = 7,
		listLines = 27,
		speed = box(EDGE, 584, full, 58),
		strength = box(EDGE, 648, full, 58),
		barText = 4,
		barTrack = 33,
		barThick = 14,
		status = box(EDGE, 710, full, 30),
		statusPaper = false,
		statusAsking = full,
		buttonsAt = Enum.HorizontalAlignment.Center,
		buttons = box(0, 744, TALL_WIDTH, 62),
		buttonHeight = 58,
		cancelWidth = 190,
		goWidth = 300,
	}
end

function RebirthLayout.of(width: number, height: number): Look
	if width < WIDTH * 0.9 and height > width then
		return tall(width, height)
	elseif height >= ENOUGH then
		return wide(math.min(height, HEIGHT))
	end
	return low(height)
end

return RebirthLayout
