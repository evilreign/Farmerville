-- The animals the tutorial shows as a reason to train, with the real numbers of the game.
--   lune run tests/tutorial/goals.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local function node(path: string)
	return setmetatable({ path = path }, { __index = function(_, key)
		if key == "Parent" then
			return node(string.match(path, "^(.*)/[^/]+$") :: string)
		elseif key == "IsA" then
			return function()
				return false
			end
		elseif key == "WaitForChild" or key == "FindFirstChild" then
			return function(_, name)
				return node(path .. "/" .. name)
			end
		end
		return node(path .. "/" .. key)
	end })
end
local loaded: { [string]: any } = { ["src/shared/AnimalNav"] = {} } -- how they walk
local function load(path: string)
	if not loaded[path] then
		local file = if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
		loaded[path] = luau.load(luau.compile(fs.readFile(file)), { debugName = path, environment = {
			game = { GetService = function(_, name)
				return if name == "ReplicatedStorage" then node("src") else setmetatable({}, { __index = function()
					return function()
						return {}
					end
				end })
			end },
			script = node(path),
			require = function(n)
				return load((string.gsub(n.path, "^src/Shared", "src/shared")))
			end,
			Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3, Enum = roblox.Enum,
			ColorSequence = roblox.ColorSequence, NumberSequence = roblox.NumberSequence, NumberRange = roblox.NumberRange,
			RaycastParams = { new = function()
				return {}
			end },
			Random = { new = function()
				return {}
			end },
		} })()
	end
	return loaded[path]
end

local Goals = load("src/client/Tutorial/Goals")
local Animals = load("src/shared/Animals")
local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail then "  (" .. tostring(detail) .. ")" else ""))
	failed += if ok then 0 else 1
end
local function said(row): string
	local out = {}
	for _, goal in row do
		table.insert(out, goal.name .. " " .. goal.line)
	end
	return table.concat(out, ", ")
end

local new = { speed = 1, strength = 1 }
local speed, strength, caught = said(Goals.row("speed", new)), said(Goals.row("strength", new)), said(Goals.row("both", new, "Duck"))
check("a new player's race", speed == "Chicken Speed 3, Horse Speed 62, Cheetah Speed 267", speed)
check("a new player's ride", strength == "Chicken Strength 2, Buffalo Strength 80, Elephant Strength 270", strength)
check("after a duck", caught == "Chicken Zone 1, Horse Zone 3, Elephant Zone 9", caught)

local bad = nil
for level = 1, 300 do
	for _, stat in { "speed", "strength" } do
		local row = Goals.row(stat, { speed = level, strength = level })
		local before = level
		for _, goal in row do
			local takes = Animals.stats(goal.species)[stat]
			if takes <= before and level < 270 and #row > 1 then
				bad = bad or string.format("%s %d: %s", stat, level, said(row))
			end
			before = takes
		end
		if #row < 1 or #row > 3 then
			bad = bad or string.format("%s %d: %d animals", stat, level, #row)
		end
	end
end
check("at every level: one to three, each harder than you and than the last", bad == nil, bad)

local special = Goals.special("Duck_Mallard")
check("what is special", said(special.animals) == "Big Up to 1.5x, Huge Up to 2x, Gigantic Up to 3x, Gold Up to 1.75x", said(special.animals))
local orders = Goals.orders("Duck_Mallard")
check("what one does to an order of 500", said(orders.animals) == "Normal 500 coins, Big 750 coins, Gold 875 coins, Gigantic 1,500 coins", said(orders.animals))
check("in few words", #orders.text <= 34 and #orders.detail <= 44, #orders.detail)
check("in few words too", #special.text <= 34 and #special.detail <= 44, #special.detail)

local long = nil
for _, list in Animals.ZONES do
	for _, species in list do
		local note = Goals.caught(species, new)
		long = long or if #note.text > 34 or #note.detail > 44 then note.text else nil
	end
end
check("few words", long == nil, long)
if failed > 0 then
	error(failed .. " failed")
end
