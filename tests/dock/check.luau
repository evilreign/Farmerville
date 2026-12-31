-- The HUD's dock on touch screens (src/client/UI/DockLayout.luau).
--   lune run tests/dock/check.luau
-- On every screen all the buttons fit in one column, stay big enough to tap, and
-- don't touch the coins or the level bars. The buttons on the right stay clear of the
-- Admin button and the jump button.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local Layout = luau.load(fs.readFile("src/client/UI/DockLayout.luau"))()
local BUTTONS = 4
local LEVELS = 58 * 2 + 7 -- LevelBars.HEIGHT
local failed = 0

-- name, size of the screen, and what the top bar and the safe area take off its height
local SCREENS = {
	{ "iPhone SE (1st)", 568, 320, 58, false },
	{ "small Android", 640, 360, 58, true },
	{ "iPhone SE", 667, 375, 58, true },
	{ "iPhone 14", 844, 390, 79, true },
	{ "wide Android", 915, 412, 58, true },
	{ "iPhone Pro Max", 932, 430, 79, true },
	{ "iPhone 14 upright", 390, 844, 100, true },
	{ "iPad mini", 1024, 768, 58, true },
	{ "iPad Pro", 1366, 1024, 78, true },
}
for _, s in SCREENS do
	local name, x, y, taken, full = s[1], s[2], s[3], s[4], s[5]
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25) -- Components.computeScale
	local height = (y - taken) / ui
	local l = Layout.touch(height, BUTTONS, LEVELS)
	local bottom = l.top + Layout.length(BUTTONS) * l.scale
	local pixels = Layout.BUTTON * l.scale * ui
	local r = Layout.right(true, x / ui, height, ui)
	local half = Layout.BUTTON * r.scale / 2
	local ok = bottom <= height
		and l.top >= Layout.COINS_BOTTOM
		and (if l.beside then l.beside >= Layout.BUTTON * l.scale + 10 else l.top >= 76 + LEVELS)
		and pixels >= (if full then 55 else 46)
		and r.shop - half >= 59.9 -- the Admin button ends at 50
		and r.rebirth - r.shop >= half * 2 + 3 and r.trade - r.rebirth >= half * 2 + 3
		and half * 2 * ui >= (if x < 600 then 32 else 42) -- for a thumb
		and r.emotes - r.trade >= half * 2 + 3
		and (r.emotes + half) * ui <= y - taken - (if math.min(x, y) <= 500 then 90 else 210) + 0.1 -- Roblox's jump button
	print(string.format("%s%s: buttons %.0f px, bottom %.0f of %.0f, levels %s; on the right %.0f px", if ok then "ok    " else "FAIL  ", name, pixels, bottom, height, if l.beside then "beside" else "above", half * 2 * ui))
	if not ok then
		failed += 1
	end
end
-- The tutorial's note, at most NOTE_HEIGHT high, stays off the coins, the level bars, the dock,
-- Rebirth, Shop, Trade and the thumbstick and jump button at the bottom, and wide enough to read.
local NOTE_HEIGHT = 190
local function checkNote(name: string, width: number, height: number, touch: boolean, ui: number)
	local n = Layout.note(touch, width, height, LEVELS)
	local left, right, bottom = n.middle - n.width / 2, n.middle + n.width / 2, n.top + NOTE_HEIGHT
	local l = if touch then Layout.touch(height, BUTTONS, LEVELS) else Layout.computer(height, BUTTONS, LEVELS)
	local levelsRight = Layout.LEFT + (l.beside or 0) + Layout.LEVELS_WIDTH
	local levelsBottom = Layout.COINS_BOTTOM + Layout.COINS_GAP + LEVELS
	local r = Layout.right(touch, width, height, if touch then ui else 1)
	local button = (if touch then Layout.BUTTON else Layout.COMPUTER_BUTTON) * r.scale
	local rightTop = math.min(r.rebirth, r.shop) - button / 2
	local ok = (left > levelsRight or n.top > levelsBottom)
		and left > Layout.LEFT + Layout.BUTTON * l.scale
		and right < width - 8
		and (right < width - Layout.EDGE - button or bottom < rightTop)
		and n.width >= 400
		and bottom < height * 0.55
	print(string.format("%s%s: note from %.0f to %.0f of %.0f, %.0f down", if ok then "ok    " else "FAIL  ", name, left, right, width, n.top))
	if not ok then
		failed += 1
	end
end
-- With animals on it, the note is too tall to end above Shop: it is beside it (TutorialCard).
for _, s in SCREENS do
	local ui = math.clamp(math.min(s[2] / 1280, s[3] / 760), 0.55, 1.25)
	local width, height = s[2] / ui, (s[3] - s[4]) / ui
	local n = Layout.note(true, width, height, LEVELS, width - Layout.RIGHT_CLEAR)
	local ok = n.middle + n.width / 2 <= width - Layout.EDGE - Layout.BUTTON * Layout.RIGHT_SCALE - 9 and n.width >= 370
	print(string.format("%s%s: with animals, %.0f wide", if ok then "ok    " else "FAIL  ", s[1], n.width))
	failed += if ok then 0 else 1
end
for _, s in SCREENS do
	local ui = math.clamp(math.min(s[2] / 1280, s[3] / 760), 0.55, 1.25)
	checkNote(s[1], s[2] / ui, (s[3] - s[4]) / ui, true, ui)
end
for _, s in { { 1280, 720 }, { 1366, 768 }, { 1920, 1080 }, { 2560, 1440 }, { 1024, 768 } } do
	local ui = math.clamp(math.min(s[1] / 1280, s[2] / 760), 0.55, 1.25)
	checkNote(string.format("computer %d x %d", s[1], s[2]), s[1] / ui, (s[2] - 58) / ui, false, ui)
	local r = Layout.right(false, s[1] / ui, (s[2] - 58) / ui, ui)
	print(string.format("      on the right %.0f px, from %.0f to %.0f", Layout.COMPUTER_BUTTON * r.scale * ui, (r.rebirth - Layout.COMPUTER_BUTTON * r.scale / 2) * ui, (r.emotes + Layout.COMPUTER_BUTTON * r.scale / 2) * ui))
	if r.emotes + Layout.COMPUTER_BUTTON * r.scale / 2 > (s[2] - 58) / ui - 7.9 then
		print("FAIL  Emotes is off the screen")
		failed += 1
	end
end
-- The morning bonus's sign in the bottom right corner stays off the buttons on the right, the jump
-- button, the numbered bar and the buttons above that, and its words fit on the screen.
local function checkCorner(name: string, x: number, y: number, touch: boolean)
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25)
	local width, height = x / ui, (y - 58) / ui
	local at, r = Layout.corner(touch, width, height, ui), Layout.right(touch, width, height, ui)
	local small = math.min(x, y) <= 500
	local jumpWide, jumpHigh = if small then 95 else 170, if small then 90 else 210
	local button = (if touch then Layout.BUTTON else Layout.COMPUTER_BUTTON) * r.scale
	local left = width - at.right - Layout.CORNER_WIDTH
	local clearOfBar = if touch then at.bottom * ui >= 80 else left * ui >= x / 2 + (9 * 66 - 6) / 2
	-- the widest button above the bar is 250, and they end 110 above it
	local clearOfMiddle = not touch or left >= width / 2 + 125 or at.bottom >= 74 / ui + 110
	local ok = at.right >= Layout.EDGE + button + 8
		and (not touch or at.right * ui >= jumpWide or at.bottom * ui >= jumpHigh)
		and clearOfBar
		and clearOfMiddle
		and width - at.right - 330 - 28 >= 0
	print(string.format("%s%s: the morning bonus %.0f px from the right, %.0f px up", if ok then "ok    " else "FAIL  ", name, at.right * ui, at.bottom * ui))
	failed += if ok then 0 else 1
end
for _, s in SCREENS do
	checkCorner(s[1], s[2], s[3], true)
end
checkCorner("small phone upright", 320, 568, true)
for _, s in { { 1280, 720 }, { 1366, 768 }, { 1920, 1080 }, { 2560, 1440 }, { 1024, 768 } } do
	checkCorner(string.format("computer %d x %d", s[1], s[2]), s[1], s[2], false)
end
-- The buttons while you ride: right of the middle and of what is over the numbered bar, off the
-- column on the right and the jump button, with room above them for the morning bonus.
local function checkRide(name: string, x: number, y: number, taken: number, touch: boolean)
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25)
	local width, height = x / ui, (y - taken) / ui
	local small = math.min(x, y) <= 500
	local jumpWide, jumpHigh = if small then 95 else 170, if small then 90 else 210
	for _, two in { true, false } do
		local at, r = Layout.ride(touch, width, height, ui, two), Layout.right(touch, width, height, ui)
		local button = (if touch then Layout.BUTTON else Layout.COMPUTER_BUTTON) * r.scale
		local left = width - at.right - Layout.RIDE_WIDTH
		local low = if two then at.passengers else at.getOff
		local ok = at.right >= Layout.EDGE + button + 8
			and at.tall * ui >= 40
			and (not two or at.getOff >= at.passengers + at.tall + 8) -- Passengers is the lower one
			and (not touch or at.right * ui >= jumpWide or low * ui >= jumpHigh)
			and (low * ui >= 74 or left * ui >= x / 2 + 297)
			and (left >= width / 2 + 125 or low >= 74 / ui + 110)
			and at.top + 8 + Layout.CORNER_HEIGHT <= height
		print(string.format("%s%s, riding%s: %.0f to %.0f px from the right, %.0f to %.0f px up of %d", if ok then "ok    " else "FAIL  ", name, if two then " with room" else "", at.right * ui, (at.right + Layout.RIDE_WIDTH) * ui, low * ui, at.top * ui, y - taken))
		failed += if ok then 0 else 1
	end
end
for _, s in SCREENS do
	checkRide(s[1], s[2], s[3], s[4], true)
end
checkRide("iPad 9", 1080, 810, 58, true)
checkRide("iPad 9 upright", 810, 1080, 58, true)
checkRide("small phone upright", 320, 568, 58, true)
for _, s in { { 1280, 720 }, { 1366, 768 }, { 1920, 1080 }, { 3840, 2160 }, { 1024, 768 }, { 800, 600 } } do
	checkRide(string.format("computer or console %d x %d", s[1], s[2]), s[1], s[2], 58, false)
end
-- On a computer the dock is one column that ends on the screen, in a low window too.
for _, s in { { 1280, 720 }, { 1920, 1080 }, { 1024, 768 }, { 1280, 480 }, { 1000, 400 }, { 800, 600 }, { 816, 339 } } do
	local ui = math.clamp(math.min(s[1] / 1280, s[2] / 760), 0.55, 1.25)
	local height = (s[2] - 58) / ui
	local l = Layout.computer(height, BUTTONS, LEVELS)
	local bottom = l.top + (Layout.COMPUTER_BUTTON * BUTTONS + Layout.GAP * (BUTTONS - 1)) * l.scale
	local r = Layout.right(false, s[1] / ui, height, ui)
	local ok = bottom <= height and l.scale <= 1.2 and r.rebirth < r.shop and r.shop < r.trade and r.trade < r.emotes and r.emotes + Layout.COMPUTER_BUTTON * r.scale / 2 <= height
	print(string.format("%scomputer %d x %d: the dock's buttons %.0f px, down to %.0f of %.0f", if ok then "ok    " else "FAIL  ", s[1], s[2], Layout.COMPUTER_BUTTON * l.scale * ui, bottom, height))
	failed += if ok then 0 else 1
end
-- News and Settings fit in the strip at the very top: name, the free width and height of it in pixels.
for _, s in { { "computer", 1100, 48, true }, { "no strip", 1900, 0, true }, { "iPhone 14", 600, 48, true }, { "iPhone SE (1st)", 400, 46, true }, { "iPhone 14 upright", 214, 46, false }, { "small phone upright", 144, 46, false } } do
	local l = Layout.strip(s[2], s[3])
	local ok = l.words == s[4] and l.width * 2 + Layout.STRIP_GAP * 3 <= s[2] and l.height >= 36 and l.width >= 40 and l.top >= 0 and (s[3] < 36 or l.top + l.height <= s[3])
	print(string.format("%s%s: at the very top %.0f by %.0f px, %.0f down", if ok then "ok    " else "FAIL  ", s[1], l.width, l.height, l.top))
	failed += if ok then 0 else 1
end
if failed > 0 then
	error(failed .. " failed")
end
