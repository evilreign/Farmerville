-- Diana's crates: how often each one is there, how many a player can buy, opening them, and saves.
--   lune run tests/crate_stock/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Stands for the services that these checks don't need.
local anything: any
anything = setmetatable({}, {
	__index = function()
		return anything
	end,
	__call = function()
		return anything
	end,
})

-- Modules: a path stands for a ModuleScript, `require` runs the file.
-- A plain generator in place of Roblox's Random.
local Random = {
	new = function(seed: number?)
		local x = ((seed or 1) * 48271 + 11) % 2147483647
		local function step(): number
			x = x * 16807 % 2147483647
			return x / 2147483647
		end
		for _ = 1, 5 do
			step()
		end
		return {
			NextNumber = step,
			NextInteger = function(_, lo: number, hi: number)
				return lo + math.floor(step() * (hi - lo + 1))
			end,
		}
	end,
}
local now = 1_800_000_000
local ticking = 0
local clock = setmetatable({ time = function()
	return now
end, clock = function()
	return ticking
end }, { __index = os })
local actions: { [string]: any } = {}
local providers: { any } = {}
local shown: any = nil
local Net = {
	check = {
		string = function(v)
			return if type(v) == "string" then v else nil
		end,
	},
	fail = function(message)
		return { ok = false, message = message }
	end,
	needCoins = function(n)
		return { ok = false, message = "coins", missing = n }
	end,
	register = function(name, fn)
		actions[name] = fn
	end,
	fireCrate = function(_, info)
		shown = info
	end,
	addStateProvider = function(fn)
		table.insert(providers, fn)
	end,
}

local NOBODY = { GetPlayers = function()
	return {}
end, PlayerRemoving = anything }
local loaded: { [string]: any } = {}
loaded["src/server/Services/Net"] = Net
loaded["src/server/Services/FeedService"] = anything
loaded["src/shared/AnimalNav"] = anything
loaded["src/shared/Models/CrateTool"] = anything
local noSpot, stands, spots = false, nil :: any, 0
loaded["src/server/Services/CrateSpot"] = { find = function(_, taken)
	if noSpot then
		error("no ground")
	end
	stands = taken
	spots += 1
	return roblox.CFrame.new(spots, 0, 0)
end }
local function node(path: string)
	return setmetatable({ path = path }, {
		__index = function(_, key)
			if key == "FindFirstChild" then
				return function() end
			end
			return node(if key == "Parent" then string.match(path, "^(.*)/") :: string else path .. "/" .. key)
		end,
	})
end
local function run(path: string): any
	if loaded[path] == nil then
		loaded[path] = luau.load(fs.readFile(path .. ".luau"), {
			debugName = path,
			injectGlobals = true,
			environment = {
				game = { GetService = function(_, name)
					return if name == "ReplicatedStorage" then { Shared = node("src/shared") } elseif name == "Players" then NOBODY else anything
				end },
				script = node(path),
				require = function(n)
					return run(n.path)
				end,
				Vector3 = roblox.Vector3, Vector2 = roblox.Vector2, CFrame = roblox.CFrame, Color3 = roblox.Color3, Enum = roblox.Enum,
				Random = Random, os = clock, task = anything, RaycastParams = anything, OverlapParams = anything, workspace = anything, Instance = anything,
			},
		})()
	end
	return loaded[path]
end
local Catalog = run("src/shared/Config/Catalog")
local PlayerData = run("src/server/Services/PlayerData")
local ShopService = run("src/server/Services/ShopService")
local CrateService = run("src/server/Services/CrateService")

-- Every crate by its own chance, and the dearer the fewer
local WINDOWS = 20000
local there, most, total = {}, {}, {}
for w = 1, WINDOWS do
	for id, n in ShopService.stockForWindow(w) do
		there[id] = (there[id] or 0) + 1
		most[id] = math.max(most[id] or 0, n)
		total[id] = (total[id] or 0) + n
	end
end
local byPrice = table.clone(Catalog.CRATES)
table.sort(byPrice, function(a, b)
	return a.price < b.price
end)
for i, crate in byPrice do
	local share = (there[crate.id] or 0) / WINDOWS * 100
	check(crate.name .. " is there as often as it says", math.abs(share - crate.stockChance) < 1.5, string.format("%.1f%%, up to %d", share, most[crate.id]))
	check(crate.name .. " never more than its most", most[crate.id] == crate.stockMax)
	local before = byPrice[i - 1]
	check(crate.name .. " no commoner than a cheaper one", not before or (crate.stockChance < before.stockChance and crate.stockMax <= before.stockMax))
end
check("3 of the least rare, 1 of the rarest", byPrice[1].stockMax == 3 and byPrice[#byPrice].stockMax == 1)
local again = ShopService.stockForWindow(77)
for id, n in ShopService.stockForWindow(77) do
	check("the same on every server: " .. id, again[id] == n)
end

-- Buying
local data = PlayerData.defaultData()
data.coins = 1e12
local other = PlayerData.defaultData()
local players = { [1] = data, [2] = other }
PlayerData.get = function(player)
	return players[if type(player) == "table" then player.id else player]
end
PlayerData.markDirty = function() end
-- Somebody who stands there, or who is dead.
local function person(id: number, health: number)
	local attributes = {}
	local humanoid = { Health = health, EquipTool = function() end }
	local character = {
		FindFirstChildOfClass = function(_, class)
			return if class == "Humanoid" then humanoid else nil
		end,
		FindFirstChild = function(_, name)
			return if name == "HumanoidRootPart" then { Position = roblox.Vector3.zero } else nil
		end,
		GetChildren = function()
			return {}
		end,
	}
	return {
		id = id,
		UserId = id,
		Character = character,
		FindFirstChildOfClass = function() end, -- no backpack
		GetAttribute = function(_, name)
			return attributes[name]
		end,
		SetAttribute = function(_, name, value)
			attributes[name] = value
		end,
	}
end
local one, two = person(1, 100), person(2, 100)
ShopService.init()
CrateService.start()
local function stock(player): any
	local state = {}
	for _, fn in providers do
		fn(player, state)
	end
	return state.crateShop
end
local crate, soldOut = nil, nil
while not (crate and soldOut) do
	now += Catalog.ROTATION_SECONDS
	crate, soldOut = nil, nil
	for _, c in Catalog.CRATES do
		local n = stock(1).stock[c.id]
		if n and n > 1 then
			crate = c
		elseif not n then
			soldOut = c
		end
	end
end
local first = stock(1)
local n = first.stock[crate.id]
check("the next restock is ahead", first.endsAt > now and first.endsAt - now <= Catalog.ROTATION_SECONDS)
local coins = data.coins
check("a crate that isn't there", not actions.BuyCrate(one, { crateId = soldOut.id }).ok and data.coins == coins)
for i = 1, n do
	check("crate " .. i .. " of " .. n, actions.BuyCrate(one, { crateId = crate.id }).ok == true)
end
check("then it is sold out", not actions.BuyCrate(one, { crateId = crate.id }).ok and stock(1).stock[crate.id] == nil)
check("paid for those only", data.coins == coins - n * crate.price)
check("others still have theirs", stock(2).stock[crate.id] == n)
check("no coins, nothing taken", not actions.BuyCrate(two, { crateId = crate.id }).ok and stock(2).stock[crate.id] == n)

local found = 0
for id in data.inventory do
	found += if Catalog.isCrateItem(Catalog.get(id)) then 1 else 0
end
check("they wait to be opened", data.crates[crate.id] == n and found == 0)

-- Opening
data = PlayerData.sanitize(PlayerData.serialize(data))
players[1] = data
check("a save keeps unopened crates", data.crates[crate.id] == n)
check("a crate you don't have", not actions.OpenCrate(two, { crateId = crate.id }).ok and not actions.OpenCrate(one, { crateId = soldOut.id }).ok and not actions.OpenCrate(one, { crateId = "crate_x" }).ok)
check("not while dead", not actions.OpenCrate(person(1, 0), { crateId = crate.id }).ok and data.crates[crate.id] == n)
local busy = person(1, 100)
busy:SetAttribute("InMinigame", true)
check("not in a minigame", not actions.OpenCrate(busy, { crateId = crate.id }).ok and data.crates[crate.id] == n)
for i = 1, n do
	local had = table.clone(data.inventory)
	local result = actions.OpenCrate(one, { crateId = crate.id })
	local got = 0
	for id, count in data.inventory do
		got += count - (had[id] or 0)
	end
	check("opening gives one of one item", result.ok and got == 1 and data.inventory[result.itemId] == (had[result.itemId] or 0) + 1, result.itemId)
	check("and shows that one", shown.itemId == result.itemId and shown.crateId == crate.id and shown.userId == 1)
end
check("then they are gone", data.crates[crate.id] == nil and not actions.OpenCrate(one, { crateId = crate.id }).ok)

-- Several at once
data.crates[crate.id], data.crates[soldOut.id] = 4, 1
ticking += 100
local function total(): (number, number)
	local unopened, items = 0, 0
	for _, count in data.crates do
		unopened += count
	end
	for _, count in data.inventory do
		items += count
	end
	return unopened, items
end
local closed, had = total()
noSpot = true
check("a crate with nowhere to go stays yours", not pcall(actions.OpenCrate, one, { crateId = crate.id }))
noSpot = false
local stillClosed, stillHad = total()
check("and gives nothing", stillClosed == closed and stillHad == had)
for i = 1, 3 do
	check("open crate " .. i .. " while the others stand there", actions.OpenCrate(one, { crateId = crate.id }).ok and #stands == i - 1)
end
check("and another kind", actions.OpenCrate(one, { crateId = soldOut.id }).ok and #stands == 3)
data.crates[crate.id] += 1
players[2].crates[crate.id] = 1
check("other players keep clear of them too", actions.OpenCrate(two, { crateId = crate.id }).ok and #stands == 4)
-- Gone in the middle of all the shows: what is saved has every item, and no opened crate.
local left = PlayerData.sanitize(PlayerData.serialize(data))
local items = 0
for _, count in left.inventory do
	items += count
end
check("leaving midway loses and doubles nothing", items == had + 4 and left.crates[crate.id] == 2 and left.crates[soldOut.id] == nil, items - had)
check("the last two", actions.OpenCrate(one, { crateId = crate.id }).ok and actions.OpenCrate(one, { crateId = crate.id }).ok)
check("and not one more", not actions.OpenCrate(one, { crateId = crate.id }).ok and select(2, total()) == had + 6)
ticking += CrateService.STANDS
data.crates[crate.id] = 1
check("afterwards the place is free again", actions.OpenCrate(one, { crateId = crate.id }).ok and #stands == 0)

local odd = PlayerData.serialize(PlayerData.defaultData())
odd.crates = { crate_path = 2.7, crate_x = 5, crate_garden = -1, crate_water = 0 / 0 }
local kept = PlayerData.sanitize(odd).crates
check("a save with odd crates", kept.crate_path == 2 and kept.crate_x == nil and kept.crate_garden == nil and kept.crate_water == nil)
odd.crates = nil
check("a save from before there were any", next(PlayerData.sanitize(odd).crates) == nil)

data = PlayerData.sanitize(PlayerData.serialize(data))
players[1] = data
check("leaving doesn't fill it up", stock(1).stock[crate.id] == nil)
now += Catalog.ROTATION_SECONDS
local fresh, all = stock(1).stock, ShopService.stockForWindow(ShopService.windowAt(now))
local same = true
for _, c in Catalog.CRATES do
	same = same and fresh[c.id] == all[c.id]
end
check("the next restock does", same)
local old = PlayerData.serialize(PlayerData.defaultData())
old.crateBuys = nil
check("a save from before", PlayerData.sanitize(old).crateBuys.window == 0)
old.crateBuys = { window = 0 / 0, bought = 5 }
check("a broken one", PlayerData.sanitize(old).crateBuys.window == 0)

if failed > 0 then
	error(failed .. " checks failed")
end
print("all good")
