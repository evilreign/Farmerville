-- Restarting servers: the real RestartService and PlayerData on pretend servers
-- (tests/leaving/server.luau), with stand-ins for Roblox's teleports and messages.
--   lune run tests/restart/check.luau
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local topics: { (any) -> () } = {} -- who hears the messages between servers

-- options: version, private (PrivateServerId), owner, studio. answer(player, options, n) says what
-- happens to a teleport: nil (they go), "refused" (Roblox says so later), "error" or "nothing".
local function newServer(options: any): any
	local server = World.newServer(options.store or World.newStore())
	server.moved, server.calls = {}, 0
	server.answer = function(): string?
		return nil
	end
	server.game.PlaceId, server.game.PlaceVersion = 77, options.version
	server.game.PrivateServerId, server.game.PrivateServerOwnerId = options.private or "", options.owner or 0
	server.attributes = {}
	server.workspace.SetAttribute = function(_, name, value)
		server.attributes[name] = value
	end
	server.services.RunService.IsStudio = function()
		return options.studio == true
	end
	local onRefusal: any
	server.services.TeleportService = {
		TeleportInitFailed = { Connect = function(_, f)
			onRefusal = f
		end },
		TeleportAsync = function(_, place, group, where)
			server.calls += 1
			assert(place == 77 and #group > 0 and #group <= 50, "a bad teleport")
			local n = server.calls
			for _, player in group do
				if server.answer(player, where, n) == "error" then
					error("HTTP 500")
				end
			end
			for _, player in group do
				local how = server.answer(player, where, n)
				World.task.delay(2, function()
					if how == "refused" then
						onRefusal(player, "Failure", "no")
					elseif not how and player.Parent then
						table.insert(server.moved, { player = player, options = where, saved = server.unsaved == nil })
						server.leave(player)
					end
				end)
			end
		end,
	}
	server.services.MessagingService = {
		SubscribeAsync = function(_, _, f)
			table.insert(topics, f)
		end,
		PublishAsync = function(_, _, data)
			if server.mute then
				error("429")
			end
			for _, f in table.clone(topics) do
				World.task.spawn(f, { Data = data })
			end
		end,
	}
	server.Restart = server.real("RestartService")
	return server
end
local function join(server: any, id: number, data: any?): any
	local before = server.join
	local Class = nil
	-- What they bring has to be there when PlayerAdded fires.
	server.bringing = data
	local player = before(id)
	Class = getmetatable(player)
	Class.SetTeleportData = function(self, value)
		self.data = value
	end
	return player
end
-- Every player answers GetJoinData with what `join` was given, from the first moment on.
do
	local any = World.newServer(World.newStore()).join(99)
	local Class = getmetatable(any)
	local datas = setmetatable({}, { __mode = "k" }) :: any
	Class.GetJoinData = function(self)
		datas[self] = datas[self] or { TeleportData = World.bringing }
		return datas[self]
	end
	local plain = join
	join = function(server, id, data)
		World.bringing = data
		local player = plain(server, id, data)
		player:GetJoinData()
		World.bringing = nil
		return player
	end
end

print("-- one server")
local store = World.newStore()
local server = newServer({ version = 5, store = store })
server.Restart.start()
local one, two = join(server, 1), join(server, 2)
World.run(5)
server.PlayerData.get(one).coins = 4321
local answer = server.Restart.ask(false)
check("it starts, 30 seconds from now", answer.ok and answer.seconds == 30 and server.attributes.RestartsAt ~= nil)
check("a second time is refused", server.Restart.ask(true).ok == false)
World.run(28)
check("nobody has gone yet", #server.moved == 0 and server.calls == 0 and one:GetAttribute("MovingOn") == nil)
World.run(3)
check("the screen is covered and the countdown gone", one:GetAttribute("MovingOn") == true and server.attributes.RestartsAt == nil)
World.run(10)
check("both went in one go", #server.moved == 2 and server.calls == 1, server.calls)
local where = server.moved[1].options
check("to a reserved server", type(where.ReservedServerId) == "string" and where.data.count == 2 and where.data.rounds == 1 and where.data.vip == nil)
local saved = store.read("player_1") or select(2, next(store.saved)) and nil
local coins = false
for key in store.saved do
	local data = store.read(key)
	coins = coins or data.coins == 4321 and data.session.open == false
end
check("the farm is saved and free for the next server", coins, saved)
local late = join(server, 3)
World.run(8)
check("somebody who joins the old server is sent on", late.Parent == nil and #server.moved == 3)

print("-- the stopover")
local stop = newServer({ version = 9, private = "abc" })
check("a reserved server is one, others aren't", stop.Restart.isStopover() and not server.Restart.isStopover() and not newServer({ version = 9, private = "x", owner = 5 }).Restart.isStopover())
World.task.spawn(stop.Restart.runStopover)
join(stop, 1, { rounds = 1, count = 2 })
World.run(6)
check("it waits for the others", stop.calls == 0 and stop.attributes.Stopover == true)
join(stop, 2, { rounds = 1, count = 2 })
World.run(8)
where = stop.moved[1] and stop.moved[1].options
check("then they go on together, to any server", #stop.moved == 2 and stop.calls == 1 and where.ReservedServerId == nil and where.VipServerId == nil and where.data.version == 9 and where.data.rounds == 1)
join(stop, 3, { rounds = 1, count = 5 })
World.run(30)
check("but not forever", #stop.moved == 3)
join(stop, 4, { rounds = 1, count = 1, vip = "mine" })
World.run(8)
check("back to the private server they came from", #stop.moved == 4 and stop.moved[4].options.VipServerId == "mine")
stop.answer = function(_, options)
	return if options.VipServerId then "refused" else nil
end
join(stop, 5, { rounds = 1, count = 1, vip = "gone" })
World.run(60)
check("or anywhere if that one is closed", #stop.moved == 5 and stop.moved[5].options.VipServerId == nil)
stop.answer = function()
	return "error"
end
local stuck = join(stop, 6, "nonsense")
World.run(200)
check("nobody is left there", stuck.kicked ~= nil and string.find(stuck.kicked, "farm is saved", 1, true) ~= nil)

print("-- where they arrive")
local old, new = newServer({ version = 5 }), newServer({ version = 9 })
old.Restart.start()
new.Restart.start()
local fine = join(new, 1, { version = 9, rounds = 1 })
local wrong = join(old, 2, { version = 9, rounds = 1 })
local often = join(old, 3, { version = 9, rounds = 3 })
World.run(10)
check("on the new version they stay", fine.Parent ~= nil and new.calls == 0)
check("on an old one they are sent on", wrong.Parent == nil and old.moved[1].options.data.rounds == 2)
check("but not round and round", often.Parent ~= nil and often:GetAttribute("MovingOn") == nil)

print("-- all servers")
table.clear(topics)
local servers = {}
for i, version in { 5, 5, 4, 6 } do
	servers[i] = newServer({ version = version })
	servers[i].Restart.start()
	join(servers[i], i)
end
World.run(5)
servers[1].mute = true
check("no message, no restart", servers[1].Restart.ask(true).ok == false and servers[1].attributes.RestartsAt == nil)
servers[1].mute = false
check("asked", servers[1].Restart.ask(true).ok)
World.run(45)
check("every old server is empty", #servers[1].moved == 1 and #servers[2].moved == 1 and #servers[3].moved == 1)
check("a newer one goes on", #servers[4].moved == 0 and servers[4].attributes.RestartsAt == nil)
check("each to a new server of its own", servers[1].moved[1].options.ReservedServerId ~= servers[2].moved[1].options.ReservedServerId)
join(servers[1], 7)
World.run(5)

print("-- one player, for another of their saves")
do
	local here = newServer({ version = 5 })
	here.Restart.start()
	local goes, stays, stuck = join(here, 1), join(here, 2), join(here, 3)
	World.run(5)
	World.task.spawn(here.Restart.rejoin, goes, "Join again!")
	World.run(5)
	check("they go by themselves, to an empty server that sends them on", #here.moved == 1 and here.moved[1].player == goes and here.moved[1].options.ReservedServerId ~= nil and here.moved[1].options.data.count == 1 and goes.kicked == nil)
	check("the others notice nothing", stays.Parent ~= nil and stays:GetAttribute("MovingOn") == nil)
	here.answer = function()
		return "refused"
	end
	World.task.spawn(here.Restart.rejoin, stuck, "Join again!")
	World.run(120)
	check("somebody Roblox doesn't move has to join again", stuck.kicked == "Join again!")
end

print("-- when it goes wrong")
local bad = newServer({ version = 5 })
bad.Restart.start()
local a, b = join(bad, 1), join(bad, 2)
World.run(5)
bad.answer = function(player)
	return if player == a then "refused" else nil
end
bad.Restart.ask(false)
World.run(120)
check("the one Roblox refuses stays, the other goes", a.Parent ~= nil and b.Parent == nil)
check("and is told, with the screen free", a:GetAttribute("MovingOn") == nil and string.find(bad.told[#bad.told] or "", "stay in this one", 1, true) ~= nil)
local newcomer = join(bad, 3)
World.run(5)
check("the server is open again", newcomer.Parent ~= nil and newcomer:GetAttribute("MovingOn") == nil)
bad.answer = function()
	return nil
end
check("and can be restarted again", bad.Restart.ask(false).ok)
World.run(45)
check("which works now", a.Parent == nil and newcomer.Parent == nil)

local broken = World.newStore()
local unsafe = newServer({ version = 5, store = broken })
unsafe.Restart.start()
local keeper = join(unsafe, 1)
World.run(5)
broken.fails = function()
	return "before"
end
unsafe.PlayerData.markDirty(keeper)
unsafe.Restart.ask(false)
World.run(150)
check("a farm that can't be saved isn't moved", keeper.Parent ~= nil and unsafe.calls == 0 and keeper:GetAttribute("MovingOn") == nil)

local studio = newServer({ version = 0, studio = true })
check("not in Studio", studio.Restart.ask(false).ok == false and not studio.Restart.isStopover())

print("-- the admin's request")
local function asks(admin: boolean): (any, any)
	local host = newServer({ version = 5 })
	local calls = {}
	local Admin = host.real("AdminService", {
		["src/server/Services/AdminList"] = { isAdmin = function()
			return admin
		end, isListed = function()
			return admin
		end },
		["src/server/Services/RestartService"] = { ask = function(everywhere)
			table.insert(calls, everywhere)
			return { ok = true }
		end },
	})
	Admin.start()
	return host, calls
end
for _, admin in { false, true } do
	local host, calls = asks(admin)
	local player = join(host, 1)
	World.run(2)
	local results = {}
	for i, everywhere in { false, true, "yes" } :: { any } do
		host.ask("AdminRestart", player, { everywhere = everywhere }, function(result)
			results[i] = result.ok
		end)
	end
	World.run(1)
	if admin then
		check("an admin: this one or all", results[1] and results[2] and results[3] == false and #calls == 2 and calls[1] == false and calls[2] == true)
	else
		check("nobody else", not results[1] and not results[2] and #calls == 0)
	end
end

check("no errors", #World.errors == 0, World.errors[1])
print(if failed == 0 then "all good" else failed .. " FAILED")
if failed > 0 then
	error("failed", 0)
end
