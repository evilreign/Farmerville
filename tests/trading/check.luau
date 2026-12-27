-- Trades, with the real server code against a pretend data store (tests/leaving/server.luau).
--   lune run tests/trading/check.luau [rounds]
-- Whatever goes wrong in the middle, everything exists exactly once afterwards, and either both
-- players have what they were promised or both have their own things back.
local process = require("@lune/process")
local serde = require("@lune/serde")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local store, server
local function farm(userId: number): string
	local PlayerData = server.PlayerData
	local data = PlayerData.defaultData()
	data.coins = 1000 * userId
	data.barn = { x = 0, z = 20, yaw = 0 }
	data.inventory = { trough_plastic = 3, food_common = 4 }
	data.feedOpen = { food_common = 5 }
	data.goods = { cow_milk = 10, ["cow_milk:Big:Gold"] = userId }
	for i, placed in { false, { x = 0, z = 20, yaw = 0 }, { x = 3, z = 24, yaw = 0 } } :: { any } do
		-- The same uids on every farm: they only have to differ within one.
		table.insert(data.animals, { uid = "cow" .. i, variant = "Cow_Holstein", size = 1.2, finish = if i == 1 then "Gold" else nil, name = string.format("Cow %d of %d", i, userId), water = 90, food = 90, grow = 10, placed = placed or nil })
	end
	return serde.encode("json", PlayerData.serialize(data))
end
local function start(count: number): { any }
	store = World.newStore()
	server = World.newServer(store)
	local players = {}
	for i = 1, count do
		store.saved["u_" .. i] = farm(i)
	end
	for i = 1, count do
		players[i] = server.join(i)
	end
	World.run(12)
	return players
end
local function ask(name: string, player: any, payload: any): any
	local result = nil
	server.ask(name, player, payload, function(r)
		result = r
	end)
	return result
end
local function data(player: any): any
	return server.PlayerData.get(player)
end
local function view(player: any): any
	return (server.trade[player] or {}).view
end
local function open(a: any, b: any)
	ask("AskTrade", a, { userId = b.UserId })
	return ask("AnswerTrade", b, { userId = a.UserId, yes = true })
end
local function offer(player: any, kind: string, id: string, count: number): any
	return ask("OfferTrade", player, { kind = kind, id = id, count = count })
end
local function accept(player: any): any
	return ask("AcceptTrade", player, { version = view(player).version, on = true })
end

-- What somebody has: animals by name, goods and items, with what is on receipts.
local function things(save: any): { [string]: number }
	local out = {}
	local function add(key: string, n: number)
		out[key] = (out[key] or 0) + n
	end
	local function all(animals, goods, items)
		for _, rec in animals do
			add(rec.name, 1)
		end
		for key, n in goods do
			add(key, n)
		end
		for id, n in items do
			add(id, n)
		end
	end
	all(save.animals, save.goods, save.inventory)
	for _, receipt in save.trades or {} do
		add("receipt", 1)
		all(receipt.gave.animals, receipt.gave.goods, receipt.gave.items)
	end
	out.coins = save.coins
	for _, receipt in save.trades or {} do
		out.coins += receipt.gave.coins
	end
	return out
end
local function same(a: any, b: any): string?
	for key, n in a do
		if b[key] ~= n then
			return string.format("%s: %d, now %s", key, n, tostring(b[key]))
		end
	end
	for key in b do
		if a[key] == nil then
			return key .. " is new"
		end
	end
	return nil
end
local function sum(list: { any }): any
	local out = {}
	for _, one in list do
		for key, n in one do
			out[key] = (out[key] or 0) + n
		end
	end
	return out
end
-- Cow 1 and 4 milk of the first against cow 2, a trough and the big gold milk of the second.
local function bothOffer(a: any, b: any)
	offer(a, "animal", "cow1", 1)
	offer(a, "good", "cow_milk", 4)
	offer(b, "animal", "cow2", 1)
	offer(b, "item", "trough_plastic", 1)
	offer(b, "good", "cow_milk:Big:Gold", 2)
	offer(b, "coins", "coins", 700)
end
local function uids(player: any): string?
	local seen = {}
	for _, rec in data(player).animals do
		if seen[rec.uid] then
			return "two with the uid " .. rec.uid
		end
		seen[rec.uid] = true
	end
	return nil
end

-------------------------------------------------------------------------------
print("-- a trade")
local p = start(3)
local before = { things(data(p[1])), things(data(p[2])) }
local caught = serde.encode("json", data(p[2]).index)
check("asking", ask("AskTrade", p[1], { userId = 2 }).ok and server.trade[p[2]].kind == "ask")
check("not twice", not ask("AskTrade", p[1], { userId = 2 }).ok)
check("yes", ask("AnswerTrade", p[2], { userId = 1, yes = true }).ok and view(p[1]) ~= nil and view(p[2]).partner.userId == 1)
check("a third player can't come in", not ask("AskTrade", p[3], { userId = 1 }).ok)
World.run(4)
check("two empty offers can't be accepted", not accept(p[1]).ok)
check("somebody else's animal", not offer(p[1], "animal", "nobody", 1).ok)
check("more than they have", not offer(p[1], "good", "cow_milk", 11).ok and not offer(p[1], "item", "trough_plastic", 4).ok)
check("less than nothing, or a part", not offer(p[1], "good", "cow_milk", -1).ok)
check("the opened bag stays", not offer(p[1], "item", "food_common", 4).ok and offer(p[1], "item", "food_common", 3).ok and offer(p[1], "item", "food_common", 0).ok)
check("more coins than they have, fewer than none, or a part", not offer(p[1], "coins", "coins", 1001).ok and not offer(p[1], "coins", "coins", -1).ok and not offer(p[1], "coins", "coins", 0.5).ok and not offer(p[1], "coins", "coins", 0 / 0).ok and view(p[1]).mine.coins == 0)
check("other lists can't", not offer(p[1], "animals", "cow1", 1).ok)
bothOffer(p[1], p[2])
check("the other sees it", #view(p[2]).theirs.animals == 1 and view(p[2]).theirs.goods.cow_milk == 4 and view(p[2]).theirs.animals[1].finish == "Gold" and view(p[1]).theirs.coins == 700)
check("too soon to accept", not accept(p[1]).ok)
World.run(3)
accept(p[1])
offer(p[2], "coins", "coins", 699)
check("fewer coins take a yes back", not view(p[1]).accepted and view(p[1]).theirs.coins == 699)
offer(p[2], "coins", "coins", 700)
World.run(3)
local old = view(p[1]).version
check("the first yes", accept(p[1]).ok and view(p[2]).theyAccepted)
offer(p[2], "good", "cow_milk:Big:Gold", 1)
check("a change takes it back", not view(p[1]).accepted and not view(p[2]).theyAccepted)
World.run(3)
check("a yes to an old offer", not ask("AcceptTrade", p[1], { version = old, on = true }).ok)
offer(p[2], "good", "cow_milk:Big:Gold", 2)
World.run(3)
accept(p[1])
check("taking a yes back", ask("AcceptTrade", p[1], { on = false }).ok and not view(p[2]).theyAccepted)
accept(p[2])
check("nothing moves with one yes", same(before[1], things(data(p[1]))) == nil and same(before[2], things(data(p[2]))) == nil)
accept(p[1])
check("both said yes: no way back", not ask("LeaveTrade", p[1], {}).ok and not offer(p[1], "animal", "cow1", 0).ok)
check("on the receipts meanwhile", things(data(p[1])).receipt == 1)
World.run(3)
check("done", server.trade[p[1]].done and server.trade[p[2]].done and #server.trade[p[1]].got.animals == 1, server.trade[p[1]].message)
local expected = { table.clone(before[1]), table.clone(before[2]) }
expected[1]["Cow 1 of 1"], expected[1]["cow_milk"], expected[1]["Cow 2 of 2"], expected[1].trough_plastic, expected[1]["cow_milk:Big:Gold"] = nil, 6, 1, 4, 3
expected[1].coins, expected[2].coins = 1700, 1300
expected[2]["Cow 1 of 1"], expected[2]["cow_milk"], expected[2]["Cow 2 of 2"], expected[2].trough_plastic, expected[2]["cow_milk:Big:Gold"] = 1, 14, nil, 2, nil
for i = 1, 2 do
	local wrong = same(expected[i], things(data(p[i]))) or uids(p[i])
	check("player " .. i .. " has what was agreed", wrong == nil, wrong)
end
check("the animal is in the bag, off the farm", (function()
	for _, rec in data(p[1]).animals do
		if rec.name == "Cow 2 of 2" then
			return rec.placed == nil
		end
	end
	return false
end)())
check("it isn't in the index", serde.encode("json", data(p[2]).index) == caught)
for _, one in p do
	server.leave(one)
end
World.run(5)
for i = 1, 2 do
	local wrong = same(expected[i], things(store.read("u_" .. i)))
	check("player " .. i .. ": saved so", wrong == nil, wrong)
end

-------------------------------------------------------------------------------
print("-- what stops a trade")
p = start(3)
before = { things(data(p[1])), things(data(p[2])) }
ask("AskTrade", p[1], { userId = 2 })
ask("AnswerTrade", p[2], { userId = 1, yes = false })
check("no means no for a while", not ask("AskTrade", p[1], { userId = 2 }).ok)
check("but they may ask themselves", ask("AskTrade", p[2], { userId = 1 }).ok)
World.run(31)
check("a question ends", not ask("AnswerTrade", p[1], { userId = 2, yes = true }).ok and server.trade[p[1]].kind == "askOver")
ask("AskTrade", p[2], { userId = 1 })
World.run(20)
check("asking back opens it", ask("AskTrade", p[1], { userId = 2 }).ok and view(p[1]) ~= nil)
bothOffer(p[1], p[2])
World.run(3)
accept(p[2])
ask("LeaveTrade", p[1], {})
check("leaving it", server.trade[p[2]].kind == "over" and not server.trade[p[2]].done)
open(p[1], p[2])
bothOffer(p[1], p[2])
World.run(3)
accept(p[1])
p[1]:SetAttribute("InMinigame", true)
World.run(1.5)
check("starting a minigame", server.trade[p[2]].kind == "over")
check("busy players can't be asked", not ask("AskTrade", p[2], { userId = 1 }).ok)
p[1]:SetAttribute("InMinigame", nil)
open(p[1], p[2])
offer(p[1], "animal", "cow2", 1)
offer(p[1], "good", "cow_milk", 9)
World.run(3)
accept(p[2])
data(p[1]).goods.cow_milk = 5 -- sold some
check("an offer that isn't there any more", accept(p[1]).ok and view(p[2]).theirs.goods.cow_milk == 5 and not view(p[1]).accepted and not view(p[1]).theyAccepted)
data(p[1]).goods.cow_milk = 10
offer(p[2], "coins", "coins", 1500)
World.run(3)
accept(p[1])
data(p[2]).coins = 1200 -- bought something
check("coins that are spent meanwhile", accept(p[2]).ok and view(p[1]).theirs.coins == 1200 and not view(p[1]).accepted)
data(p[2]).coins = 2000
offer(p[2], "coins", "coins", 0)
ask("LeashAnimal", p[1], { uid = "cow2", on = true })
World.run(1.5)
check("an animal that goes for a walk", #view(p[2]).theirs.animals == 0 and not offer(p[1], "animal", "cow2", 1).ok)
ask("LeashAnimal", p[1], { uid = "cow2", on = false })
data(p[1]).animals[3].placed.loose = true
check("one on the loose", not offer(p[1], "animal", "cow3", 1).ok)
data(p[1]).animals[3].placed.loose = nil
bothOffer(p[1], p[2])
World.run(3)
accept(p[1])
server.leave(p[2])
World.run(5)
check("leaving the game", server.trade[p[1]].kind == "over")
local wrong = same(before[1], things(data(p[1]))) or same(before[2], things(store.read("u_2")))
check("nobody lost or got anything", wrong == nil, wrong)

-------------------------------------------------------------------------------
print("-- things that go wrong in the middle")
-- Trades between random players, while saves are slow or fail, players leave and the server
-- crashes, all at random moments. In the end everybody joins a new server.
local seed = 4711
-- One of the two can't be saved, and then the server goes down.
for i = 1, 2 do
	p = start(2)
	local whole = sum({ things(data(p[1])), things(data(p[2])) })
	open(p[1], p[2])
	bothOffer(p[1], p[2])
	World.run(4)
	store.fails = function(_, key): string?
		return if key == "u_" .. i then "before" else nil
	end
	accept(p[1])
	accept(p[2])
	World.run(8)
	server.dead = true
	store.fails = function(): string?
		return nil
	end
	server = World.newServer(store)
	p = { server.join(1), server.join(2) }
	World.run(60)
	local wrong = same(whole, sum({ things(data(p[1])), things(data(p[2])) })) or uids(p[1]) or uids(p[2])
	check(string.format("player %d can't be saved, then a crash: everything is there once", i), wrong == nil, wrong)
	server.dead = true
end

local function roll(n: number): number
	seed = (seed * 16807) % 2147483647
	return seed % n + 1
end
local ROUNDS = tonumber(process.args[1]) or 250
local bad, done, notDone, crashes, onReceipts = nil, 0, 0, 0, 0
for round = 1, ROUNDS do
	p = start(3)
	local whole = sum({ things(data(p[1])), things(data(p[2])), things(data(p[3])) })
	local trouble = roll(4) -- 1: none, 2: some saves fail, 3: most do, 4: slow
	store.fails = function()
		local n = roll(100)
		local share = if trouble == 2 then 25 elseif trouble == 3 then 70 else 0
		return if n <= share then (if n % 2 == 0 then "before" else "after") else nil
	end
	store.slow = function()
		return if trouble == 4 then roll(40) / 10 else roll(5) / 10
	end
	local gone = {}
	for _ = 1, roll(2) do
		local one = roll(3)
		local a, b = p[one], p[one % 3 + 1]
		if gone[a] or gone[b] then
			break
		end
		open(a, b)
		if not view(a) or not view(b) then
			continue
		end
		for _ = 1, roll(4) do
			local who = if roll(2) == 1 then a else b
			local animals = data(who).animals
			local rec = animals[roll(math.max(#animals, 1))]
			if rec then
				offer(who, "animal", rec.uid, 1)
			end
			offer(who, "good", "cow_milk", roll(6))
			offer(who, "item", "trough_plastic", roll(3) - 1)
			offer(who, "coins", "coins", roll(900))
		end
		World.run(3)
		if view(a) and view(b) then
			accept(a)
			accept(b)
		end
		World.run(roll(30) / 10)
		if roll(3) == 1 then
			local leaver = if roll(2) == 1 then a else b
			gone[leaver] = true
			server.leave(leaver)
			World.run(roll(20) / 10)
		end
	end
	if roll(2) == 1 then
		server.dead = true
		crashes += 1
	else
		World.run(roll(200))
		for _, one in p do
			if not gone[one] then
				server.leave(one)
			end
		end
		World.run(120)
		server.dead = true
	end
	for i = 1, 3 do
		onReceipts += things(store.read("u_" .. i)).receipt or 0
	end
	store.fails = function(): string?
		return nil
	end
	store.slow = function()
		return 0.2
	end
	server = World.newServer(store)
	for i = 1, 3 do
		p[i] = server.join(i)
	end
	World.run(60)
	local has = {}
	for i = 1, 3 do
		has[i] = things(data(p[i]))
		bad = bad or uids(p[i])
	end
	local why = same(whole, sum(has))
	if why and not bad then
		bad = string.format("round %d, trouble %d: %s", round, trouble, why)
	end
	local moved = has[1]["Cow 1 of 1"] ~= 1 or has[2]["Cow 1 of 2"] ~= 1 or has[3]["Cow 1 of 3"] ~= 1 or has[1].cow_milk ~= 10 or has[2].cow_milk ~= 10
	done += if moved then 1 else 0
	notDone += if moved then 0 else 1
	server.dead = true
end
check(string.format("%d rounds: everything is there exactly once", ROUNDS), bad == nil, bad)
print(string.format("      (%d with a trade that went through, %d without, %d crashes, %d receipts left for the next server)", done, notDone, crashes, onReceipts))
check("the rounds were worth it", done > ROUNDS / 10 and notDone > ROUNDS / 10 and onReceipts > ROUNDS / 20)
check("no errors", #World.errors == 0, World.errors[1])

print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
