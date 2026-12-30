-- The scores on the global leaderboards (Services/LeaderboardService.luau, Config/Leaderboards.luau),
-- with the real main script, PlayerData, LevelService and TradeService on two pretend servers.
--   lune run tests/leaderboards/check.luau
local serde = require("@lune/serde")
local process = require("@lune/process")
local World = require("../leaving/server")

local failed = 0
local function check(what: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. what .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- The ordered stores, shared by both servers.
local ordered: { [string]: { [string]: number } } = {}
local sets, broken = 0, false
local function orderedStore(name: string): any
	ordered[name] = ordered[name] or {}
	return {
		SetAsync = function(_, key, value)
			World.task.wait(0.2)
			if broken then
				error("502")
			end
			assert(value % 1 == 0 and value >= 0, "not a whole number")
			sets += 1
			ordered[name][key] = value
		end,
		GetSortedAsync = function(_, ascending, size)
			World.task.wait(0.2)
			if broken then
				error("502")
			end
			assert(not ascending and size <= 100)
			local list = {}
			for key, value in ordered[name] do
				table.insert(list, { key = key, value = value })
			end
			table.sort(list, function(a, b)
				return a.value > b.value
			end)
			return { GetCurrentPage = function()
				return table.move(list, 1, math.min(size, #list), 1, {})
			end }
		end,
	}
end
local ADMIN = 9
local store = World.newStore()
local function part(): any
	local made = { attributes = {} }
	function made:SetAttribute(name, value)
		self.attributes[name] = value
	end
	return made
end
local function newServer(boards: any?): any
	local server
	server = World.newServer(store, nil, nil, function(made, _run)
		made.services.DataStoreService.GetOrderedDataStore = function(_, name)
			return orderedStore(name)
		end
		made.services.HttpService.JSONEncode = function(_, value)
			return serde.encode("json", value)
		end
		made.services.UserService = { GetUserInfosByUserIdsAsync = function(_, ids)
			local out = {}
			for _, id in ids do
				table.insert(out, { Id = id, Username = "Player" .. id, DisplayName = "Farmer " .. id })
			end
			return out
		end }
	end)
	local admins = { isListed = function(player)
		return player.Name == "Player" .. ADMIN
	end }
	server.boards = server.real("LeaderboardService", { ["src/server/Services/AdminList"] = admins })
	server.boards.start(boards)
	return server
end
local function join(server: any, id: number): any
	local player = server.join(id)
	World.run(3)
	server.boards.load(player) -- the main script has the stand-in
	return player
end

local parts = { money = part(), earned = part(), level = part() }
local farm = newServer(parts)
local away = newServer(nil)
local Leaderboards = farm.run("src/shared/Config/Leaderboards")
local Levels = farm.run("src/shared/Config/Levels")
local function saved(id: string, user: number): number?
	return (ordered["FarmervilleBoard_" .. id .. "_v1"] or {})["u_" .. user]
end
local function rows(id: string): any
	return serde.decode("json", parts[id].attributes.Rows or "[]")
end

-- Earning -------------------------------------------------------------------------------
local one = join(farm, 1)
local data = farm.PlayerData.get(one)
check("a new farm has earned nothing", data.earned == 0, data.earned)
check("and isn't on a board", saved("money", 1) == nil and saved("earned", 1) == nil and saved("level", 1) == nil)
farm.run("src/server/Services/LevelService").earnCoins(one, 1000)
check("what they are paid counts as earned", data.coins == 1000 and data.earned == 1000)
data.coins -= 400
World.run(100)
check("the scores are written while they play", saved("money", 1) == 600 and saved("earned", 1) == 1000)
local before = sets
World.run(200)
check("but not again when nothing changed", sets == before, sets - before)
data.coins = 0
World.run(100)
check("spending it all is written too", saved("money", 1) == 0 and saved("earned", 1) == 1000)
data.coins = 50
farm.boards.release(one)
farm.leave(one)
World.run(5)
check("leaving writes the last score", saved("money", 1) == 50)
check("and it is in the save", store.read("u_1").earned == 1000, store.read("u_1").earned)

-- An older save -------------------------------------------------------------------------
local old = store.read("u_1")
old.earned, old.coins, old.session.open = nil, 5000, false
old.upgrades = { lasso = 3, boots = 2 }
store.saved.u_2 = serde.encode("json", old)
local two = join(away, 2)
check("an older save starts with its coins and what its upgrades cost", away.PlayerData.get(two).earned == 5000 + 700 + 3500 + 700, away.PlayerData.get(two).earned)
World.run(1)
check("a server with another world writes scores too", saved("earned", 2) == 9900)

-- Levels --------------------------------------------------------------------------------
local function level(speed: number, strength: number, rebirths: number): number
	return Leaderboards.score("level", { rebirths = rebirths, levels = { speed = { level = speed }, strength = { level = strength } } })
end
check("the level is the best of the two", Leaderboards.level(level(12, 30, 0)) == 30)
check("a rebirth doesn't lower it", Leaderboards.level(level(1, 1, 1)) == Levels.limit(0) and level(1, 1, 1) >= level(50, 50, 0))
check("the other one decides a tie", level(30, 20, 0) > level(12, 30, 0))
check("level 1 isn't worth a place", not Leaderboards.counts("level", level(1, 1, 0)))
check("huge numbers stay whole", Leaderboards.score("money", { coins = 1e30 }) == 2 ^ 53)

-- Reading -------------------------------------------------------------------------------
for id = 20, 34 do
	orderedStore("FarmervilleBoard_money_v1")
	ordered.FarmervilleBoard_money_v1["u_" .. id] = id * 1000
end
ordered.FarmervilleBoard_money_v1["u_" .. ADMIN] = 99999999
local three = join(farm, 21)
farm.PlayerData.get(three).coins = 21000
World.run(200)
local money = rows("money")
check("ten rows, the richest on top", #money == 10 and money[1].userId == 34 and money[1].score == 34000 and money[1].name == "Farmer 34", #money)
check("an admin who was on it is left out", money[1].userId ~= ADMIN)
check("nobody at level 1 is on the level board", #rows("level") == 0)
check("the boards say that they were read", parts.level.attributes.Read == true)
check("a player who isn't in the ten hears their place", three:GetAttribute("BoardRank_money") == 14, three:GetAttribute("BoardRank_money"))

local admin = join(farm, ADMIN)
farm.PlayerData.get(admin).coins = 5
World.run(200)
check("an admin's score is never written", saved("money", ADMIN) == 99999999 and saved("earned", ADMIN) == nil)

-- When the store doesn't answer ------------------------------------------------------------
broken = true
farm.PlayerData.get(three).coins = 77000
World.run(200)
check("the last rows stay up", #rows("money") == 10 and rows("money")[1].userId == 34)
broken = false
World.run(200)
check("and the score is written later", saved("money", 21) == 77000 and rows("money")[1].userId == 21, saved("money", 21))

-- A save that didn't load ----------------------------------------------------------------
store.saved.u_5 = store.saved.u_1
ordered.FarmervilleBoard_money_v1.u_5 = 123
store.fails = function(_, key)
	return if key == "u_5" then "before" else nil
end
local five = farm.join(5)
World.run(40)
farm.boards.load(five)
World.run(200)
check("a farm that couldn't be loaded doesn't overwrite its score", saved("money", 5) == 123, saved("money", 5))

for _, err in World.errors do
	check("no errors", false, err)
end
print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
