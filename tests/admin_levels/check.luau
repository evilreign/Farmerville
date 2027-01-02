-- The Admin menu's level editor: the real AdminLevels, LevelService and PlayerData on pretend servers
-- (tests/leaving/server.luau). A player can be here, in another server or offline, and whatever goes
-- wrong, nothing else in their save may change.
--   lune run tests/admin_levels/check.luau
local serde = require("@lune/serde")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local NAMES = { player1 = 1, player2 = 2, player3 = 3, player9 = 9 }
local store: any
local hearing: { any } = {}
local messages, namesDown = true, false
local function newServer(): any
	local server = World.newServer(store)
	server.services.MessagingService = {
		SubscribeAsync = function(_, _, f)
			table.insert(hearing, { server = server, f = f })
		end,
		PublishAsync = function(_, _, data)
			assert(messages, "429")
			for _, one in hearing do
				if not one.server.dead then
					World.task.spawn(one.f, { Data = data })
				end
			end
		end,
	}
	function server.services.Players:GetUserIdFromNameAsync(name)
		World.task.wait(0.1)
		assert(not namesDown, "HTTP 503")
		return NAMES[string.lower(name)] or error("Players:GetUserIdFromNameAsync() failed: Unknown user")
	end
	function server.services.Players:GetNameFromUserIdAsync(id)
		return "Player" .. id
	end
	server.Lists = server.real("AdminList", { ["src/server/Admins"] = { "player1" } })
	server.real("AdminLevels").start()
	server.real("AdminService").start()
	return server
end
local function ask(server: any, who: any, name: string, payload: any, seconds: number?): any
	local result: any = nil
	server.ask(name, who, payload, function(answer)
		result = answer
	end)
	World.run(seconds or 6)
	return result
end
local function admin(server: any): any
	local player = server.join(1)
	World.run(5)
	player:SetAttribute(server.Lists.PERKS_ON, true)
	return player
end
local function without(save: any): string -- everything but the levels and who has it, always in the same order
	local copy = table.clone(save)
	copy.levels, copy.levelEdit, copy.session, copy.savedAt = nil, nil, nil, nil
	local function write(value: any): string
		if type(value) ~= "table" then
			return serde.encode("json", value)
		end
		local parts = {}
		for key, one in value do
			table.insert(parts, tostring(key) .. "=" .. write(one))
		end
		table.sort(parts)
		return "{" .. table.concat(parts, ",") .. "}"
	end
	return write(copy)
end
local function levels(save: any): string
	return save.levels.speed.level .. "/" .. save.levels.strength.level
end
local function now(server: any, player: any): string
	return levels(server.PlayerData.get(player))
end

print("-- in this server")
store = World.newStore()
local here = newServer()
local me = admin(here)
local friend = here.join(2)
World.run(5)
local mine, theirs = here.PlayerData.get(me), here.PlayerData.get(friend)
me:SetAttribute(here.Lists.PERKS_ON, nil)
check("not with the perks off", ask(here, me, "AdminSetLevels", { userId = 1, speed = 5, strength = 5 }).error == "Admins only." and ask(here, me, "AdminFindLevels", { userId = 1 }).error == "Admins only.")
me:SetAttribute(here.Lists.PERKS_ON, true)
check("nor by somebody else", ask(here, friend, "AdminSetLevels", { userId = 2, speed = 5, strength = 5 }).error == "Admins only." and now(here, friend) == "1/1")
mine.levels.strength = { level = 20, xp = 33 }
local result = ask(here, me, "AdminSetLevels", { userId = 1, speed = 42, strength = 20 })
check("yours", result.ok and result.where == "here" and now(here, me) == "42/20" and me:GetAttribute("Speed") == 42, result.error)
check("XP stays where the level does", mine.levels.strength.xp == 33 and mine.levels.speed.xp == 0)
check("saved right away", levels(store.read("u_1")) == "42/20")
check("down again", ask(here, me, "AdminSetLevels", { userId = 1, speed = 1, strength = 1 }).ok and now(here, me) == "1/1")
theirs.rebirths = 6
result = ask(here, me, "AdminFindLevels", { name = " @PLAYER2 " })
check("finds somebody by name", result.ok and result.userId == 2 and result.limit == 575 and result.rebirths == 6 and result.where == "here", result.error)
table.clear(here.told)
result = ask(here, me, "AdminSetLevels", { userId = 2, speed = 500, strength = 500 })
check("somebody else's, and they hear of it", result.ok and now(here, friend) == "500/500" and friend:GetAttribute("Strength") == 500 and #here.told == 1, #here.told)
theirs.rebirths = 5
theirs.levels = here.run("src/shared/Config/Levels").fresh()
result = ask(here, me, "AdminSetLevels", { userId = 2, speed = 500, strength = 1 })
check("refused over the limit of their rebirths", not result.ok and string.find(result.error, "450", 1, true) ~= nil and now(here, friend) == "1/1", result.error)
for name, payload in { ["nobody"] = { speed = 1, strength = 1 }, ["level 0"] = { userId = 2, speed = 0, strength = 1 }, ["half"] = { userId = 2, speed = 1.5, strength = 1 }, ["one missing"] = { userId = 2, speed = 3 }, ["endless"] = { userId = 2, speed = math.huge, strength = 1 }, ["nan"] = { userId = 2, speed = 0 / 0, strength = 1 }, ["words"] = { userId = 2, speed = "5", strength = 1 } } :: { [string]: any } do
	check("refused: " .. name, not ask(here, me, "AdminSetLevels", payload).ok and now(here, friend) == "1/1")
end

print("-- who isn't there")
check("no such name", string.find(ask(here, me, "AdminFindLevels", { name = "nobody_at_all" }).error, "Nobody on Roblox", 1, true) ~= nil)
check("not a name", string.find(ask(here, me, "AdminFindLevels", { name = "a b" }).error, "username", 1, true) ~= nil)
namesDown = true
check("Roblox doesn't answer", string.find(ask(here, me, "AdminFindLevels", { name = "player9" }).error, "Try again", 1, true) ~= nil)
namesDown = false
result = ask(here, me, "AdminFindLevels", { name = "player9" })
check("never played", string.find(result.error, "haven't played", 1, true) ~= nil, result.error)
check("and no save is made for them", not ask(here, me, "AdminSetLevels", { userId = 9, speed = 2, strength = 2 }).ok and store.read("u_9") == nil)

print("-- offline")
theirs.coins, theirs.rebirths = 7777, 6
theirs.levels = { speed = { level = 575, xp = 0 }, strength = { level = 560, xp = 9 }, scale = theirs.levels.scale }
here.leave(friend)
World.run(20)
local before = store.read("u_2")
result = ask(here, me, "AdminFindLevels", { name = "player2" })
check("found", result.ok and result.where == "away" and result.speed == 575 and result.strength == 560 and result.limit == 575, result.error)
check("looking changes nothing", without(store.read("u_2")) == without(before) and levels(store.read("u_2")) == "575/560")
result = ask(here, me, "AdminSetLevels", { userId = 2, speed = 576, strength = 1 })
check("refused over the limit", not result.ok and levels(store.read("u_2")) == "575/560", result.error)
result = ask(here, me, "AdminSetLevels", { userId = 2, speed = 500, strength = 500 })
local after = store.read("u_2")
check("changed in the save", result.ok and result.where == "away" and levels(after) == "500/500" and after.levelEdit == nil, result.error)
check("and nothing else in it", without(after) == without(before) and after.savedAt == before.savedAt and after.session.open == false)
store.fails = function(n)
	return if n % 2 == 1 then "before" else nil
end
check("tries again when the store fails", ask(here, me, "AdminSetLevels", { userId = 2, speed = 499, strength = 500 }, 15).ok and levels(store.read("u_2")) == "499/500")
store.fails = function()
	return "before"
end
result = ask(here, me, "AdminSetLevels", { userId = 2, speed = 3, strength = 3 }, 20)
check("says so when it can't be reached", not result.ok and levels(store.read("u_2")) == "499/500", result.error)
store.fails = function()
	return nil
end
friend = here.join(2)
World.run(5)
check("they have it when they join", now(here, friend) == "499/500" and here.PlayerData.get(friend).coins == 7777)
here.leave(friend)
World.run(20)

print("-- in another server")
local there = newServer()
friend = there.join(2)
World.run(5)
theirs = there.PlayerData.get(friend)
theirs.coins = 8888 -- not saved yet
result = ask(here, me, "AdminFindLevels", { name = "player2" })
check("found", result.ok and result.where == "elsewhere", result.where)
table.clear(there.told)
result = ask(here, me, "AdminSetLevels", { userId = 2, speed = 300, strength = 310 })
check("changes there in a moment", result.ok and result.where == "elsewhere" and now(there, friend) == "300/310" and friend:GetAttribute("Speed") == 300, now(there, friend))
check("they hear of it once", #there.told == 1, #there.told)
after = store.read("u_2")
check("saved, with what they did meanwhile", levels(after) == "300/310" and after.levelEdit == nil and after.coins == 8888, after.coins)

messages = false
result = ask(here, me, "AdminSetLevels", { userId = 2, speed = 200, strength = 210 })
check("no message arrives: it waits in their save", result.ok and now(there, friend) == "300/310" and store.read("u_2").levelEdit ~= nil)
result = ask(here, me, "AdminFindLevels", { userId = 2 })
check("and is what the menu shows", result.speed == 200 and result.strength == 210)
theirs.rebirths = 0 -- as if the limit were lower by then
there.leave(friend)
World.run(20)
after = store.read("u_2")
check("it comes with the last save, never over their limit", levels(after) == "50/50" and after.levelEdit == nil and after.session.open == false, levels(after))
messages = true

print("-- when things go wrong")
friend = there.join(2)
World.run(5)
theirs = there.PlayerData.get(friend)
theirs.rebirths, theirs.coins = 6, 9999
messages = false
ask(here, me, "AdminSetLevels", { userId = 2, speed = 40, strength = 41 })
local once = true
store.fails = function(_, key) -- written, but the server hears that it failed
	if key == "u_2" and once then
		once = false
		return "after"
	end
	return nil
end
World.task.spawn(there.PlayerData.save, friend)
World.run(10)
check("a save that only seemed to fail doesn't lose it", now(there, friend) == "40/41" and levels(store.read("u_2")) == "40/41", levels(store.read("u_2")))
World.run(130)
check("nor the save after it", levels(store.read("u_2")) == "40/41" and store.read("u_2").coins == 9999)
ask(here, me, "AdminSetLevels", { userId = 2, speed = 500, strength = 500 })
there.dead = true
World.run(5)
check("their server crashes: it still waits", store.read("u_2").levelEdit ~= nil and levels(store.read("u_2")) == "40/41")
local third = newServer()
friend = third.join(2)
World.run(60)
check("and is there when they join again", third.PlayerData.get(friend) ~= nil and now(third, friend) == "500/500" and friend:GetAttribute("Speed") == 500, third.PlayerData.get(friend) and now(third, friend))
check("gone from the save", store.read("u_2").levelEdit == nil and levels(store.read("u_2")) == "500/500")
messages = true

print("-- while they join")
third.leave(friend)
World.run(20)
for i = 0, 12 do
	local speed = 100 + i
	local done = false
	here.ask("AdminSetLevels", me, { userId = 2, speed = speed, strength = 100 }, function(answer)
		done = answer.ok
	end)
	World.run(i * 0.05)
	friend = third.join(2)
	World.run(15)
	local got = now(third, friend)
	third.leave(friend)
	World.run(20)
	check(string.format("%.2f seconds apart", i * 0.05), done and got == speed .. "/100" and levels(store.read("u_2")) == speed .. "/100", got)
end

print("-- an older save")
before = store.read("u_2")
before.levels, before.rebirths = { speed = { level = 8, xp = 0 }, strength = { level = 8, xp = 0 } }, 0
before.session = nil
store.saved.u_3 = serde.encode("json", before)
result = ask(here, me, "AdminSetLevels", { userId = 3, speed = 45, strength = 44 })
friend = third.join(3)
World.run(30)
check("its levels aren't converted again", result.ok and now(third, friend) == "45/44", now(third, friend))

check("no errors", #World.errors == 0, World.errors[1])
print(if failed == 0 then "All good." else failed .. " FAILED")
require("@lune/process").exit(if failed == 0 then 0 else 1)
