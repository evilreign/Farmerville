-- An admin's separate saves: the real PlayerData, AdminService and RestartService on pretend servers
-- (tests/leaving/server.luau). Above all, no farm may ever be lost or end up in another's place.
--   lune run tests/saves/check.luau
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local store: any
-- A server with player 1 on it, an admin with their perks on unless `plain`.
local function visit(plain: boolean?): (any, any)
	local server = World.newServer(store)
	server.services.RunService.IsStudio = function()
		return true -- rejoin() then kicks them: tests/restart has the teleports
	end
	server.Lists = server.real("AdminList", { ["src/server/Admins"] = { "player1" } })
	server.Restart = server.real("RestartService")
	server.real("AdminService").start()
	local player = server.join(1)
	World.run(5)
	if not plain then
		player:SetAttribute(server.Lists.PERKS_ON, true)
	end
	return server, player
end
local function ask(server: any, player: any, name: string, payload: any, seconds: number?): any
	local answer: any = nil
	server.ask(name, player, payload, function(result)
		answer = result
	end)
	World.run(seconds or 25)
	return answer
end
local function use(server: any, player: any, slot: any, fresh: any?): any
	return ask(server, player, "AdminUseSave", { slot = slot, fresh = fresh })
end
local function main(): any
	return store.read("u_1")
end
local function coins(server: any, player: any): number
	return server.PlayerData.get(player).coins
end

print("-- there and back")
store = World.newStore()
local server, me = visit()
local start = coins(server, me)
server.PlayerData.get(me).coins = 98765
server.PlayerData.get(me).rebirths = 3
local list = ask(server, me, "AdminListSaves", {})
check("five saves, the first is played", list.ok and #list.saves == 5 and list.current == 1 and list.saves[1].coins == 98765 and list.saves[1].rebirths == 3 and not list.saves[2].used)
local result = use(server, me, 2)
check("save 2 opens, and they have to join again", result.ok and me.kicked ~= nil and string.find(me.kicked, "Save 2", 1, true) ~= nil, result.error)
check("the farm of save 1 is parked", store.read("u_1_s1").coins == 98765 and store.read("u_1_s1").rebirths == 3)
check("free for the next server", main().session.open == false and main().slot == 2)
server, me = visit()
check("save 2 is a brand new player", coins(server, me) == start and server.PlayerData.get(me).rebirths == 0 and server.PlayerData.get(me).tutorial.step ~= "done")
server.PlayerData.get(me).coins = 222
list = ask(server, me, "AdminListSaves", {})
check("the list says so", list.current == 2 and list.saves[2].coins == 222 and list.saves[1].coins == 98765)
World.run(3600 * 5)
result = use(server, me, 1)
check("back to save 1", result.ok, result.error)
check("no time has passed on it", 1800000000 + World.now() - main().savedAt < 60, main().savedAt)
server, me = visit()
check("it is as it was", coins(server, me) == 98765 and server.PlayerData.get(me).rebirths == 3 and main().slot == 1)
server.PlayerData.get(me).coins = 100000
check("and save 2 again", use(server, me, 2).ok)
server, me = visit()
check("as it was too", coins(server, me) == 222)
check("with the newer save 1 parked", store.read("u_1_s1").coins == 100000)
server.leave(me)
World.run(10)
server, me = visit(true)
check("a normal visit stays in save 2", coins(server, me) == 222 and main().slot == 2)

print("-- starting over")
me:SetAttribute(server.Lists.PERKS_ON, true)
result = use(server, me, 2, true)
check("the one they play", result.ok and main().slot == 2, result.error)
server, me = visit()
check("is new", coins(server, me) == start and main().slot == 2)
check("save 1 wasn't touched", store.read("u_1_s1").coins == 100000)
check("back to 1", use(server, me, 1).ok)
server, me = visit()
result = use(server, me, 1, true)
check("save 1 never", not result.ok and me.kicked == nil and coins(server, me) == 100000)
check("another one", use(server, me, 2, true).ok and store.read("u_1_s1").coins == 100000)
server, me = visit()
check("is new too", coins(server, me) == start)

print("-- refused")
for name, payload in { ["none"] = {}, ["0"] = { slot = 0 }, ["6"] = { slot = 6 }, ["half"] = { slot = 1.5 }, ["words"] = { slot = "1" }, ["bad fresh"] = { slot = 3, fresh = "yes" }, ["the same one"] = { slot = 2 } } :: { [string]: any } do
	result = ask(server, me, "AdminUseSave", payload)
	check("refused: " .. name, not result.ok and me.kicked == nil and me:GetAttribute("MovingOn") == nil)
end
me:SetAttribute("Trading", true)
check("refused: in a trade", not use(server, me, 1).ok)
me:SetAttribute("Trading", nil)
me:SetAttribute("InMinigame", true)
check("refused: in training", not use(server, me, 1).ok)
me:SetAttribute("InMinigame", nil)
server.PlayerData.get(me).trades.x = { gave = { animals = {}, goods = {}, items = {}, coins = 5 }, got = { animals = {}, goods = {}, items = {}, coins = 0 }, with = "B" }
check("refused: a trade isn't settled", not use(server, me, 1).ok and me.kicked == nil)
server.PlayerData.get(me).trades.x = nil
me:SetAttribute(server.Lists.PERKS_ON, nil)
check("refused: perks off", use(server, me, 1).error == "Admins only.")
local other = server.join(2)
World.run(5)
other:SetAttribute(server.Lists.PERKS_ON, true)
check("refused: everybody else", use(server, other, 2).error == "Admins only." and ask(server, other, "AdminListSaves", {}).error == "Admins only.")
check("other players' saves have nothing new in them", store.read("u_2").slot == nil)

print("-- while it changes")
me:SetAttribute(server.Lists.PERKS_ON, true)
server.PlayerData.get(me).coins = 777
local answers = {}
for _ = 1, 2 do
	server.ask("AdminUseSave", me, { slot = 1 }, function(one)
		table.insert(answers, one)
	end)
end
check("the screen is covered, and nobody can trade with them", me:GetAttribute("MovingOn") == true and server.PlayerData.isLeaving(me))
World.run(0.5)
server.leave(me)
World.run(30)
check("asked twice and left in the middle: it happens once", #answers == 2 and answers[1].ok ~= answers[2].ok)
check("both farms are safe", main().slot == 1 and main().coins == 100000 and store.read("u_1_s2").coins == 777 and main().session.open == false)

-- Every call to the data store fails in turn, or was written but says that it failed. Then every
-- moment for a crash. Whatever happens: both farms are still there.
print("-- when it goes wrong")
local function both(name: string)
	local now = main()
	local one = if now.slot == 1 or now.slot == nil then now else store.read("u_1_s1")
	local two = if now.slot == 2 then now else store.read("u_1_s2")
	return check(name, one ~= nil and two ~= nil and one.coins == 1111 and two.coins == 2222, string.format("playing %s, %s and %s", tostring(now.slot), tostring(one and one.coins), tostring(two and two.coins)))
end
local function prepare(): (any, any)
	store = World.newStore()
	local s, p = visit()
	s.PlayerData.get(p).coins = 1111
	use(s, p, 2)
	s, p = visit()
	s.PlayerData.get(p).coins = 2222
	return s, p
end
for _, how in { "before", "after" } do
	for nth = 1, 6 do
		for _, times in { 1, 100 } do
			local s, p = prepare()
			local first = store.calls + nth
			store.fails = function(n)
				return if n >= first and n < first + times then how else nil
			end
			local answer: any = use(s, p, 1)
			store.fails = function() end
			local name = string.format("call %d fails %s, %d times", nth, how, times)
			check(name .. ": it says how it went", answer ~= nil and answer.ok == (p.kicked ~= nil) and (answer.ok or p:GetAttribute("MovingOn") == nil))
			if not p.kicked then
				check(name .. ": they play on in save 2", s.PlayerData.get(p).coins == 2222 and not s.PlayerData.isLeaving(p))
				s.leave(p)
			end
			World.run(30)
			both(name .. ": both farms are safe")
		end
	end
end
for tenth = 0, 16 do
	local s, p = prepare()
	World.task.spawn(s.PlayerData.save, p)
	World.run(5)
	s.ask("AdminUseSave", p, { slot = 1 })
	World.run(tenth / 10)
	s.dead = true
	World.run(60)
	both(string.format("a crash after %.1f seconds: both farms are safe", tenth / 10))
	s, p = visit()
	World.run(40) -- it first waits for the one that crashed
	check("... and the one that opens is the right one", coins(s, p) == (if main().slot == 1 then 1111 else 2222), coins(s, p))
end

print("-- a server from before there were saves")
local s, p = prepare()
s.leave(p)
World.run(10)
local old = main()
old.slot = nil -- it doesn't know about them
World.task.spawn(function()
	store:UpdateAsync("u_1", function()
		return old
	end)
end)
World.run(1)
s, p = visit()
check("still knows which one it was", ask(s, p, "AdminListSaves", {}).current == 2)
check("and goes back to 1", use(s, p, 1).ok)
both("both farms are safe")

check("no errors", #World.errors == 0, World.errors[1])
print(if failed == 0 then "All good." else failed .. " FAILED")
require("@lune/process").exit(if failed == 0 then 0 else 1)
