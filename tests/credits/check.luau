-- The sound credits (src/shared/Config/Credits.luau).
--   lune run tests/credits/check.luau
-- 1. Every entry is complete, has a license we may use, and shows no web address.
-- 2. Every recording that SOURCES.md marks "CC BY" has an entry, found by its number on the site.
-- How the page looks: tests/menus/check.luau.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function address(text: string): boolean
	text = string.lower(text)
	if string.find(text, "://", 1, true) or string.find(text, "www.", 1, true) then
		return true
	end
	for ending in string.gmatch(text, "%w%.(%a+)") do
		if table.find({ "com", "org", "net", "io", "gg", "html" }, ending) then
			return true
		end
	end
	return false
end
check("an address is seen", address("https://a.b/c") and address("see inaturalist.org") and address("WavJunction.com"))
check("and other words aren't", not address("CC BY 4.0. Cut short, by J.Smith"))

-- The numbers of the recordings in SOURCES.md that need credit: the last one in each row's link.
local function needed(text: string): { string }
	local numbers = {}
	for row in string.gmatch(text, "[^\r\n]+") do
		if string.sub(row, 1, 1) == "|" and string.find(row, "CC BY", 1, true) then
			local any = false
			for link in string.gmatch(row, "https?://[^%s|)]+") do
				local number = string.match(link, "(%d+)%D*$")
				if number and not string.find(link, "creativecommons", 1, true) then
					table.insert(numbers, number)
					any = true
				end
			end
			if not any then
				table.insert(numbers, "a link in: " .. row)
			end
		end
	end
	return numbers
end
local sample = needed("| `a` | by X: https://freesound.org/people/X9/sounds/12/ | cow |\n| `b` | by Y: https://www.inaturalist.org/observations/34 (CC BY 4.0, needs credit) | koala |")
check("the rows that need credit are found", #sample == 1 and sample[1] == "34", table.concat(sample, " "))

local Credits = luau.load(fs.readFile("src/shared/Config/Credits.luau"))()
local all = ""
for i, credit in Credits.LIST do
	local name = i .. " " .. tostring(credit.use)
	local full = true
	for _, key in { "use", "author", "source", "changes" } do
		full = full and type(credit[key]) == "string" and #credit[key] > 0
	end
	check(name .. ": complete", full)
	check(name .. ": a license we may use", Credits.LICENSES[credit.license] ~= nil, credit.license)
	if full and Credits.LICENSES[credit.license] then
		local heading, lines = Credits.words(credit)
		check(name .. ": no web address", not address(heading .. " " .. table.concat(lines, " ")))
		all ..= " " .. credit.source .. " "
	end
end
for _, number in needed(fs.readFile("assets/audio/recordings/SOURCES.md")) do
	check("credited: " .. number, string.find(all, "%f[%d]" .. number .. "%f[%D]") ~= nil)
end

print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
