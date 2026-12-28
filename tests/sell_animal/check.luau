-- Selling animals at Hank's: what it pays and what the server refuses. The screen is in tests/menus.
--   lune run tests/sell_animal/check.luau
-- Runs the real sellAnimals() of OrderService, keptBy() of FarmAnimalService and Orders.animalPrice.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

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
local data: any, bagged: { string }, near, attributes = nil, {}, true, {}
local farms: any = {}
local player: any = { GetAttribute = function(_, name)
	return attributes[name]
end }
local function find(_, uid)
	for i, rec in data.animals do
		if rec.uid == uid then
			return rec, i
		end
	end
	return nil
end
local function fail(why)
	return { ok = false, error = why }
end
local farm = fs.readFile("src/server/Services/FarmAnimalService.luau")
local FarmAnimalService: any = run("local FarmAnimalService = {}\n" .. (string.match(farm, "\nfunction FarmAnimalService%.keptBy%(.-\nend\n") :: string) .. "\nreturn FarmAnimalService", "farm", { farms = farms })
function FarmAnimalService.toBag(_, rec)
	table.insert(bagged, rec.uid)
	rec.placed = nil
end
local source = fs.readFile("src/server/Services/OrderService.luau")
local sell = run((string.match(source, "\nlocal function sellAnimals%(.-\nend\n") :: string) .. "\nreturn sellAnimals", "orders", {
	AnimalInfo = AnimalInfo,
	Orders = Orders,
	Trading = { ATTRIBUTE = "Trading" },
	FarmAnimalService = FarmAnimalService,
	Net = { fail = fail },
	atTrader = function()
		if near then
			return data, nil
		end
		return nil, fail("Go to Hank first.")
	end,
	PlayerData = { markDirty = function() end },
	AnimalService = { find = find, remove = function(who, uid)
		local _, i = find(who, uid)
		table.remove(data.animals, i)
	end },
})
local function fresh()
	bagged, near, attributes = {}, true, {}
	data = { coins = 100, rebirths = 5, animals = {
		{ uid = "a", variant = "Frog_Green", size = 1, name = "Hop", placed = { x = 0, z = 0, yaw = 0 } },
		{ uid = "b", variant = "Cow_Holstein", size = 1.8, finish = "Gold", name = "Bess" },
		{ uid = "c", variant = "Pig_Pink", size = 1, name = "Ham", placed = { x = 0, z = 0, yaw = 0, loose = true } },
		{ uid = "d", variant = "Duck_White", size = 1, name = "Walker", placed = { x = 0, z = 0, yaw = 0 } },
	} }
	farms[player] = { d = { leash = {} } }
end
fresh()
local cow = Orders.animalPrice("Cow", "Big", "Gold")
local r = sell(player, { uids = { "a", "b" }, confirmed = true })
check("two at once: gone, off the farm, paid without the rebirth bonus", r.ok and r.count == 2 and r.paid == 52 + cow and data.coins == 152 + cow and #data.animals == 2, r.paid)
check("only the one on the farm is taken off it", table.concat(bagged, " ") == "a")
check("not a second time", not sell(player, { uids = { "a" }, confirmed = true }).ok and data.coins == 152 + cow)
local function refuses(name: string, payload: any, before: (() -> ())?)
	fresh()
	if before then
		before()
	end
	r = sell(player, payload)
	check("refuses " .. name, not r.ok and type(r.error) == "string" and data.coins == 100 and #data.animals == 4 and #bagged == 0, r.error)
end
refuses("without confirming", { uids = { "a" } })
refuses("all when one is on the loose", { uids = { "a", "c" }, confirmed = true })
refuses("all when one is on a walk or ridden", { uids = { "a", "d" }, confirmed = true })
refuses("the same one twice", { uids = { "a", "a" }, confirmed = true })
refuses("somebody else's", { uids = { "a", "z" }, confirmed = true })
refuses("none", { uids = {}, confirmed = true })
refuses("nonsense", { uids = "a", confirmed = true })
refuses("more nonsense", { uids = { 5, {} }, confirmed = true })
refuses("away from Hank", { uids = { "a" }, confirmed = true }, function()
	near = false
end)
refuses("during a trade", { uids = { "a" }, confirmed = true }, function()
	attributes.Trading = true
end)

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
