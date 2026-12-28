-- Selling an animal: what it pays, what the server refuses, and which animal the prompt is for.
--   lune run tests/sell_animal/check.luau
-- Runs the real sell() of FarmAnimalService, Orders.animalPrice and SellPrompt.lookedAt.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local CFrame, Vector3 = roblox.CFrame, roblox.Vector3

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local loaded = {}
local function node(path: string): any
	return setmetatable({ path = path }, { __index = function(_, name)
		if name == "Parent" then
			return node((string.gsub(path, "/[^/]+$", "")))
		elseif name == "WaitForChild" or name == "FindFirstChild" then
			return function(_, child)
				return node(path .. "/" .. child)
			end
		end
		return node(path .. "/" .. name)
	end })
end
local function run(source: string, path: string, more: { [string]: any }): any
	local env: any = { script = node(path), require = function(at)
		if not loaded[at.path] then
			loaded[at.path] = run(fs.readFile(at.path .. ".luau"), at.path, {})
		end
		return loaded[at.path]
	end }
	for name, value in roblox do
		env[name] = value
	end
	for name, value in more do
		env[name] = value
	end
	return luau.load(source, { debugName = path, environment = env })()
end
local Orders = run(fs.readFile("src/shared/Config/Orders.luau"), "src/shared/Config/Orders", {})
loaded["src/shared/Config/Orders"] = Orders
local Goods = loaded["src/shared/Config/Goods"]
local Finishes = loaded["src/shared/Config/Finishes"]
local AnimalInfo = run(fs.readFile("src/shared/AnimalInfo.luau"), "src/shared/AnimalInfo", {})

---------------------------------------------------------------------------
print("-- the price")
local worst, which, priced = 0, "", 0
for species in Orders.SPECIES_PRICE do
	local good = Goods.forSpecies(species)
	if not good then -- priced before its item is in the game (World 2)
		continue
	end
	priced += 1
	for _, class in { "", "Big", "Huge", "Gigantic" } do
		for _, finish in { "", "Gold", "Diamond" } do
			local c, f = if class ~= "" then class else nil, if finish ~= "" then finish else nil
			local share = Orders.animalPrice(species, c, f) / Orders.price(Goods.key(good.id, c, f))
			if share > worst then
				worst, which = share, species .. class .. finish
			end
		end
	end
end
check("the animals of World 1 are in it", priced >= 45, priced)
check("never more than about a fifth of one of its own items", worst > 0 and worst < 0.21, which .. " " .. worst)
check("a frog, a big gold cow", Orders.animalPrice("Frog") == 52 and Orders.animalPrice("Cow", "Big", "Gold") == math.floor(2600 * (1.5 + Finishes.times("Gold")) * 0.2 + 0.5), Orders.animalPrice("Cow", "Big", "Gold"))
check("one nobody has priced yet still sells", Orders.animalPrice("Unicorn") > 0)

---------------------------------------------------------------------------
print("-- the server")
local source = fs.readFile("src/server/Services/FarmAnimalService.luau")
local body = string.match(source, "\nlocal function sell%(.-\nend\n") :: string
local data: any, bagged: { any } = nil, {}
local function find(_, uid)
	for i, rec in data.animals do
		if rec.uid == uid then
			return rec, i
		end
	end
	return nil
end
local sell = run(body .. "\nreturn sell", "src/server/Services/FarmAnimalService", {
	AnimalInfo = AnimalInfo,
	Orders = Orders,
	Net = { fail = function(why)
		return { ok = false, error = why }
	end },
	PlayerData = { get = function()
		return data
	end, markDirty = function() end },
	AnimalService = { find = find, remove = function(player, uid)
		local _, i = find(player, uid)
		table.remove(data.animals, i)
	end },
	FarmAnimalService = { toBag = function(_, rec)
		table.insert(bagged, rec)
		rec.placed = nil
	end },
})
local function fresh()
	bagged = {}
	data = { coins = 100, rebirths = 5, animals = {
		{ uid = "a", variant = "Frog_Green", size = 1, name = "Hop", placed = { x = 0, z = 0, yaw = 0 } },
		{ uid = "b", variant = "Cow_Holstein", size = 1.8, finish = "Gold", name = "Bess" },
		{ uid = "c", variant = "Pig_Pink", size = 1, name = "Ham", placed = { x = 0, z = 0, yaw = 0, loose = true } },
	} }
end
fresh()
local r = sell({}, { uid = "a", confirmed = true })
check("one on the farm: gone, taken off the farm, paid without the rebirth bonus", r.ok and r.paid == 52 and data.coins == 152 and #data.animals == 2 and bagged[1].uid == "a", r.paid)
check("not a second time", not sell({}, { uid = "a", confirmed = true }).ok and data.coins == 152)
r = sell({}, { uid = "b", confirmed = true })
check("a big gold one in the bag", r.ok and r.paid == Orders.animalPrice("Cow", "Big", "Gold"), r.paid)
fresh()
for name, payload in { ["without confirming"] = { uid = "a" }, ["one on the loose"] = { uid = "c", confirmed = true }, ["somebody else's"] = { uid = "z", confirmed = true }, ["nonsense"] = { uid = 5, confirmed = true } } do
	r = sell({}, payload)
	check("refuses " .. name, not r.ok and type(r.error) == "string" and data.coins == 100 and #data.animals == 3, r.error)
end

---------------------------------------------------------------------------
print("-- which one the player looks at")
local quiet: any = {}
local SellPrompt = run(fs.readFile("src/client/SellPrompt.luau"), "src/client/SellPrompt", { require = function()
	return quiet
end })
local function animal(at: any, more: { [string]: any }?): any
	return { GetPivot = function()
		return CFrame.new(at)
	end, GetExtentsSize = function()
		return Vector3.new(2, 2, 2)
	end, GetAttribute = function(_, name)
		return more and more[name]
	end }
end
local eye = CFrame.new(0, 6, 12) * CFrame.Angles(math.rad(-18), 0, 0) -- behind the player, who is at the middle (Lune's lookAt looks the wrong way)
local me = Vector3.new(0, 3, 0)
local ahead, side, behind, far = animal(Vector3.new(0, 1, -5)), animal(Vector3.new(3, 1, -6)), animal(Vector3.new(0, 1, 20)), animal(Vector3.new(0, 1, -40))
check("the one in the middle of the view", SellPrompt.lookedAt({ side, ahead, behind, far }, eye, me) == ahead)
check("the one beside it when that is all there is", SellPrompt.lookedAt({ side, far }, eye, me) == side)
check("none behind the camera or far away", SellPrompt.lookedAt({ behind, far }, eye, me) == nil)
check("none on the leash or on the loose", SellPrompt.lookedAt({ animal(Vector3.new(0, 1, -5), { Leashed = true }), animal(Vector3.new(0, 1, -5), { Loose = true }) }, eye, me) == nil)

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
