-- The HUD's dock on touch screens (src/client/UI/DockLayout.luau).
--   lune run tests/dock/check.luau
-- On every screen all the buttons fit in one column, stay big enough to tap, and
-- don't touch the coins or the level bars. The buttons at the top stay clear of those, the
-- Admin button and the list of players.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local Layout = luau.load(fs.readFile("src/client/UI/DockLayout.luau"), { environment = setmetatable({ Vector2 = { new = function(x, y)
	return { X = x, Y = y }
end } }, { __index = getfenv() }) })()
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
-- The six at the top: on the screen, off each other, the level bars and what is in the corner.
local function rowFits(r, half: number, levelsRight: number, width: number, corner: (number, number) -> boolean): boolean
	for i, a in r.at do
		if a.X - half < levelsRight + 8 or a.X + half > width - 8 or a.Y - half < 8 or a.Y + half > r.bottom + 0.1 or not corner(a.X + half, a.Y - half) then
			return false
		end
		for j, b in r.at do
			if j > i and math.max(math.abs(a.X - b.X), math.abs(a.Y - b.Y)) < half * 2 + 5 then
				return false
			end
		end
	end
	return #r.at == 6
end
for _, s in SCREENS do
	local name, x, y, taken, full = s[1], s[2], s[3], s[4], s[5]
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25) -- Components.computeScale
	local height = (y - taken) / ui
	local l = Layout.touch(height, BUTTONS, LEVELS)
	local bottom = l.top + Layout.length(BUTTONS) * l.scale
	local pixels = Layout.BUTTON * l.scale * ui
	local width = x / ui
	local r = Layout.row(true, width, height, ui, LEVELS, 6)
	local half = Layout.BUTTON * r.scale / 2
	local levelsRight = Layout.LEFT + (l.beside or 0) + Layout.LEVELS_WIDTH
	local ok = bottom <= height
		and l.top >= Layout.COINS_BOTTOM
		and (if l.beside then l.beside >= Layout.BUTTON * l.scale + 10 else l.top >= 76 + LEVELS)
		and pixels >= (if full then 55 else 46)
		and half * 2 * ui >= (if x < 600 and y < 600 then 34 else 42) -- for a thumb
		and rowFits(r, half, levelsRight, width, function(right: number, top: number): boolean
			return right <= width - 112 or top >= 54 -- the Admin button
		end)
	print(string.format("%s%s: buttons %.0f px, bottom %.0f of %.0f, levels %s; at the top %.0f px, down to %.0f", if ok then "ok    " else "FAIL  ", name, pixels, bottom, height, if l.beside then "beside" else "above", half * 2 * ui, r.bottom))
	if not ok then
		failed += 1
	end
end
-- The tutorial's note, at most NOTE_HEIGHT high, stays off the coins, the level bars, the dock,
-- the row at the top and the thumbstick and jump button at the bottom, and wide enough to read.
local NOTE_HEIGHT = 190
local function checkNote(name: string, width: number, height: number, touch: boolean, ui: number)
	local r = Layout.row(touch, width, height, ui, LEVELS, 6)
	local n = Layout.note(touch, width, height, LEVELS, nil, r.bottom)
	local left, right, bottom = n.middle - n.width / 2, n.middle + n.width / 2, n.top + NOTE_HEIGHT
	local l = if touch then Layout.touch(height, BUTTONS, LEVELS) else { scale = Layout.COMPUTER_SCALE, beside = nil, top = 213 }
	local levelsRight = Layout.LEFT + (l.beside or 0) + Layout.LEVELS_WIDTH
	local levelsBottom = Layout.COINS_BOTTOM + Layout.COINS_GAP + LEVELS
	local ok = (left > levelsRight or n.top > levelsBottom)
		and left > Layout.LEFT + Layout.BUTTON * l.scale
		and right < width - 8
		and n.top >= r.bottom + 14 -- the row, and the rim that beats
		and n.width >= 400
		and bottom < height * 0.61
	print(string.format("%s%s: note from %.0f to %.0f of %.0f, %.0f down", if ok then "ok    " else "FAIL  ", name, left, right, width, n.top))
	if not ok then
		failed += 1
	end
end
for _, s in SCREENS do
	local ui = math.clamp(math.min(s[2] / 1280, s[3] / 760), 0.55, 1.25)
	checkNote(s[1], s[2] / ui, (s[3] - s[4]) / ui, true, ui)
end
for _, s in { { 1280, 720 }, { 1366, 768 }, { 1920, 1080 }, { 2560, 1440 }, { 1024, 768 } } do
	local ui = math.clamp(math.min(s[1] / 1280, s[2] / 760), 0.55, 1.25)
	checkNote(string.format("computer %d x %d", s[1], s[2]), s[1] / ui, (s[2] - 58) / ui, false, ui)
	local width = s[1] / ui
	local r = Layout.row(false, width, (s[2] - 58) / ui, ui, LEVELS, 6)
	local half = Layout.COMPUTER_BUTTON * r.scale / 2
	local ok = half * 2 * ui >= 60 and rowFits(r, half, Layout.LEFT + Layout.LEVELS_WIDTH, width, function(right: number): boolean
		return right <= width - 250 / ui + 0.1 -- Roblox's list of players
	end)
	print(string.format("%sat the top %.0f px, from %.0f to %.0f", if ok then "ok    " else "FAIL  ", half * 2 * ui, (r.at[1].X - half) * ui, (r.at[6].X + half) * ui))
	failed += if ok then 0 else 1
end
-- The morning bonus's sign in the bottom right corner stays off the jump
-- button, the numbered bar and the buttons above that, and its words fit on the screen.
local function checkCorner(name: string, x: number, y: number, touch: boolean)
	local ui = math.clamp(math.min(x / 1280, y / 760), 0.55, 1.25)
	local width, height = x / ui, (y - 58) / ui
	local at = Layout.corner(touch, width, height, ui)
	local small = math.min(x, y) <= 500
	local jumpWide, jumpHigh = if small then 95 else 170, if small then 90 else 210
	local left = width - at.right - Layout.CORNER_WIDTH
	local clearOfBar = if touch then at.bottom * ui >= 80 else left * ui >= x / 2 + (9 * 66 - 6) / 2
	-- the widest button above the bar is 250, and they end 110 above it
	local clearOfMiddle = not touch or left >= width / 2 + 125 or at.bottom >= 74 / ui + 110
	local ok = at.right >= Layout.EDGE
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
if failed > 0 then
	error(failed .. " failed")
end
