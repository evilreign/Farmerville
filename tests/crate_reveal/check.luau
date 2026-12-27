-- The crate reveal fits on small phones, button and all.
--   lune run tests/crate_reveal/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")

-- Only the sizes and CrateReveal.fit are needed, so the rest is left out.
local source = fs.readFile("src/client/UI/CrateReveal.luau")
local from = assert(source:find("local STAGE = ", 1, true))
local to = assert(source:find("local root: Frame", 1, true))
local r = luau.load("local CrateReveal = {}\n" .. source:sub(from, to - 1) .. "\nreturn { fit = CrateReveal.fit, stage = STAGE, above = ABOVE, below = BELOW }")()

local failed = 0
for _, screen in { { 568, 320 }, { 844, 390 }, { 390, 780 }, { 1280, 760 }, { 1920, 1080 } } do
	-- the same scale as Components.computeScale
	local ui = math.clamp(math.min(screen[1] / 1280, screen[2] / 760), 0.55, 1.25)
	local height = screen[2] / ui
	local size, middle = r.fit(height)
	local top = (middle - (r.stage / 2 + r.above) * size) * ui
	local bottom = (middle + (r.stage / 2 + r.below) * size) * ui
	local ok = top >= 0 and bottom <= screen[2] - 21 and size > 0.9
	print(string.format("%s %dx%d: from %.0f to %.0f, size %.2f", if ok then "ok   " else "FAIL ", screen[1], screen[2], top, bottom, size))
	if not ok then
		failed += 1
	end
end
assert(failed == 0, failed .. " failed")
print("all good")
