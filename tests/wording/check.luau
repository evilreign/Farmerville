-- The words players read.
--   lune run tests/wording/check.luau
-- 1. No text in the game mentions studs: lengths are in feet and space is in square feet
--    (client Util.length, Util.feet and Util.sqFt; a foot is 4 studs).
-- 2. What the shopkeepers say is short enough for the top of their menus.
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Texts only for the Output window in Studio.
local FOR_DEVELOPERS = {
	["src/server/WorldBuilder.luau"] = true, -- the report after a bake
	["src/shared/Animals.luau"] = true, -- the report on imported rigs
}

-- Every string in a script, with its line. Comments are left out.
local function strings(source: string): { { text: string, line: number } }
	local found = {}
	local at, line = 1, 1
	local function skip(to: number)
		line += select(2, string.gsub(string.sub(source, at, to), "\n", ""))
		at = to + 1
	end
	while at <= #source do
		local char = string.sub(source, at, at)
		local comment = string.sub(source, at, at + 1) == "--"
		local equals = string.match(source, "^%[(=*)%[", if comment then at + 2 else at)
		if equals then
			local _, stop = string.find(source, "]" .. equals .. "]", at, true)
			if not comment then
				table.insert(found, { text = string.sub(source, at, stop or #source), line = line })
			end
			skip(stop or #source)
		elseif comment then
			skip((string.find(source, "\n", at, true) or #source + 1) - 1)
		elseif char == '"' or char == "'" or char == "`" then
			local stop = at + 1
			while stop <= #source and string.sub(source, stop, stop) ~= char do
				stop += if string.sub(source, stop, stop) == "\\" then 2 else 1
			end
			table.insert(found, { text = string.sub(source, at + 1, stop - 1), line = line })
			skip(stop)
		else
			skip(at)
		end
	end
	return found
end

-- The word on its own, so not "Studio" and not a name in the code such as "rangeStuds".
local function saysStud(text: string): boolean
	return string.find(string.lower(text), "%f[%w_]studs?%f[^%w_]") ~= nil
end

print("-- the check itself")
local sample = strings('local a = "8-stud piece" -- "5 studs"\n--[[ "a stud" ]]\nlocal b = `{n} studs`\nlocal c = "Studio" .. \'it\\\'s one stud\'')
local lines = {}
for _, s in sample do
	if saysStud(s.text) then
		table.insert(lines, s.line)
	end
end
check("finds the word in texts, not in comments", table.concat(lines, " ") == "1 3 4", table.concat(lines, " "))

print("-- no studs")
local read = 0
local function look(folder: string)
	for _, name in fs.readDir(folder) do
		local path = folder .. "/" .. name
		if fs.isDir(path) then
			look(path)
		elseif string.find(name, "%.luau$") and not FOR_DEVELOPERS[path] then
			for _, s in strings(fs.readFile(path)) do
				read += 1
				if saysStud(s.text) then
					check(string.format("%s:%d", path, s.line), false, s.text)
				end
			end
		end
	end
end
look("src")
check("read every text in the game", read > 5000, read)

print("-- the shopkeepers")
local Shops = luau.load(fs.readFile("src/shared/Config/Shops.luau"), {
	environment = {
		script = { Parent = { Progression = "Progression" } },
		require = function()
			return { BY_REBIRTH = true }
		end,
		Color3 = { fromRGB = function() end },
	} :: any,
})()
for _, shop in Shops do
	check(shop.npcName .. " says something short", #shop.tagline > 0 and #shop.tagline <= 86, #shop.tagline)
end

print(if failed == 0 then "all good" else failed .. " failed")
if failed > 0 then
	error("the wording checks failed")
end
