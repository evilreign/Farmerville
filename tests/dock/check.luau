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
	local half = Layout.BUTTON * Layout.RIGHT_SCALE / 2
	local rebirth = height * Layout.REBIRTH_AT
	local shop = rebirth + Layout.shopOffset(true)
	local ok = bottom <= height
		and l.top >= Layout.COINS_BOTTOM
		and (if l.beside then l.beside >= Layout.BUTTON * l.scale + 10 else l.top >= 76 + LEVELS)
		and pixels >= (if full then 55 else 46)
		and math.min(rebirth, shop) - half >= 60 -- the Admin button ends at 50
		and (math.max(rebirth, shop) + half) * ui < y - taken - (if math.min(x, y) <= 500 then 90 else 210) -- Roblox's jump button
	print(string.format("%s%s: buttons %.0f px, bottom %.0f of %.0f, levels %s", if ok then "ok    " else "FAIL  ", name, pixels, bottom, height, if l.beside then "beside" else "above"))
	if not ok then
		failed += 1
	end
end
-- The tutorial's note, 330 wide and at most NOTE_HEIGHT high on a phone, stays off the level bars,
-- Rebirth, Shop and "Ready!".
local NOTE_WIDTH, NOTE_HEIGHT, LEVELS_WIDTH = 330, 260, 340
for _, s in SCREENS do
	local ui = math.clamp(math.min(s[2] / 1280, s[3] / 760), 0.55, 1.25)
	local width, height = s[2] / ui, (s[3] - s[4]) / ui
	local l = Layout.touch(height, BUTTONS, LEVELS)
	for _, ready in { false, true } do
		local right, top = Layout.note(true, width, height, LEVELS, ready)
		local left, bottom = width - right - NOTE_WIDTH, top + NOTE_HEIGHT
		local levelsRight = Layout.LEFT + (l.beside or 0) + LEVELS_WIDTH
		local levelsBottom = Layout.COINS_BOTTOM + Layout.COINS_GAP + LEVELS
		local tag = Layout.EDGE + (Layout.BUTTON + Layout.READY_GAP + 81) * Layout.RIGHT_SCALE
		local ok = (left >= levelsRight or top >= levelsBottom)
			and left >= Layout.LEFT + Layout.BUTTON * l.scale
			and (not ready or right >= tag or bottom < height * Layout.REBIRTH_AT - 20)
		print(string.format("%s%s: note%s from %.0f to %.0f, %.0f down", if ok then "ok    " else "FAIL  ", s[1], if ready then " beside Ready!" else "", left, width - right, top))
		if not ok then
			failed += 1
		end
	end
end
if failed > 0 then
	error(failed .. " failed")
end
