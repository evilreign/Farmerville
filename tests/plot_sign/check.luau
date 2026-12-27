-- What the plot signs say, and where every letter goes (src/server/World/PlotSign.luau).
--   lune run tests/plot_sign/check.luau
-- Numbers stand on the same line as the letters and are as tall, everything fits on the
-- board, and nothing overlaps. It writes signs.json, which the previews of
-- assets/blender/plot_gate.py are drawn from. The gates themselves, and the swap in the
-- world, are checked in tests/village_props.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local failed = 0
local function check(ok: boolean, what: string)
	print((if ok then "ok    " else "FAIL  ") .. what)
	if not ok then
		failed += 1
	end
end

local letters = luau.load(fs.readFile("src/shared/Config/SignLetters.luau"))()
local shared = { Util = { Assets = "Assets" }, Config = { SignLetters = "SignLetters" } }
local PlotSign = luau.load(fs.readFile("src/server/World/PlotSign.luau"), {
	debugName = "PlotSign",
	injectGlobals = true,
	environment = {
		CFrame = roblox.CFrame, Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, Color3 = roblox.Color3, Enum = roblox.Enum,
		require = function(name)
			return if name == "SignLetters" then letters else {}
		end,
		game = { GetService = function()
			return { Shared = shared }
		end },
	},
})()

local signs = {}
local function put(name, lines)
	local out = {}
	local placed = PlotSign.layout(lines)
	local reach, high = 0, 0
	for i, l in placed do
		reach = math.max(reach, math.abs(l.at.X) + l.size.X / 2)
		high = math.max(high, math.abs(l.at.Y) + l.size.Y / 2)
		out[i] = { l.part, { math.round(l.color.R * 255), math.round(l.color.G * 255), math.round(l.color.B * 255) }, l.at.X, l.at.Y, l.size.X, l.size.Y, l.size.Z }
	end
	signs[name] = out
	return placed, reach, high
end

for id = 1, 6 do
	local placed, reach, high = put("PLOT " .. id, PlotSign.plot(id))
	local word, number = placed[1], placed[#placed]
	local foot = function(l)
		return l.at.Y - l.size.Y / 2
	end
	local top = function(l)
		return l.at.Y + l.size.Y / 2
	end
	check(#placed == 5 and math.abs(foot(word) - foot(number)) < 0.1 and math.abs(top(word) - top(number)) < 0.1,
		string.format("plot %d: the number starts %.2f and ends %.2f studs from where the P does", id, foot(number) - foot(word), top(number) - top(word)))
	check(reach < 6.4 and high < 1.75, string.format("plot %d: %.1f wide and %.1f tall, on a board of 13 by 3.7", id, reach * 2, high * 2))
end
for _, name in { "Alex", "Bo", "Quincy_99", "xX_Dragon_King_Xx", "WWWWWWWWWWWWWWWWWWWW", "12345678901234567890", "iiiiiiiiiiiiiiiiiiii" } do
	local placed, reach, high = put(string.upper(name) .. "'S FARM", PlotSign.farm(name))
	check(#placed == #name + 2 + 4 + 2 and reach < 6.45 and high < 1.8, string.format("%s's farm: every letter is there, %.1f wide and %.1f tall", name, reach * 2, high * 2))
	local overlap = 0
	for i = 2, #name + 2 do
		overlap = math.max(overlap, (placed[i - 1].at.X + placed[i - 1].size.X / 2 - placed[i].at.X + placed[i].size.X / 2) / placed[i].size.Y)
	end
	check(overlap < 0.3, string.format("%s's farm: letters stay out of each other (%.2f)", name, overlap))
end

fs.writeFile("tests/plot_sign/signs.json", serde.encode("json", signs))
if failed > 0 then
	error(failed .. " failed")
end
print("all good")
