-- Messages from an admin to everybody: the real AnnounceService on three pretend servers
-- (tests/leaving/server.luau), and when the client shows one (UI/Announcement).
--   lune run tests/announce/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local serde = require("@lune/serde")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local topics: { (any) -> () } = {}
local published, down, blocks, filterDown = 0, false, nil :: string?, false
local function newServer(studio: boolean?): any
	local server = World.newServer(World.newStore())
	server.services.RunService.IsStudio = function()
		return studio == true
	end
	server.services.HttpService.JSONEncode = function(_, value)
		return serde.encode("json", value)
	end
	server.services.TextService = { FilterStringAsync = function(_, text, userId)
		World.task.wait(0.1)
		assert(not filterDown, "filter is down")
		local here = false
		for _, player in server.services.Players:GetPlayers() do
			here = here or player.UserId == userId
		end
		assert(here, "the writer must be in this server")
		return { GetNonChatStringForBroadcastAsync = function()
			return if blocks then (string.gsub(text, blocks, "####")) else text
		end }
	end }
	server.services.MessagingService = {
		SubscribeAsync = function(_, _, f)
			table.insert(topics, f)
		end,
		PublishAsync = function(_, _, data)
			assert(not down, "429")
			assert(#serde.encode("json", data) <= 1024, "too big")
			published += 1
			for _, f in table.clone(topics) do
				World.task.spawn(f, { Data = data })
			end
		end,
	}
	server.seen = {}
	server.run("src/server/Services/Net").fireAnnouncement = function(player, info)
		table.insert(server.seen, { player = player, from = info.from, text = info.text })
	end
	server.real("SuggestionService")
	server.Announce = server.real("AnnounceService")
	server.Announce.start()
	return server
end
local here, there, studio = newServer(), newServer(), newServer(true)
local admin = here.join(1)
here.join(2)
there.join(3)
local tester = studio.join(4)
World.run(3)

local function ask(server: any, player: any, text: any, everywhere: any): any
	for _, one in { here, there, studio } do
		table.clear(one.seen)
	end
	published = 0
	local answer: any = nil
	World.task.spawn(function()
		answer = server.Announce.ask(player, text, everywhere)
	end)
	World.run(3)
	return answer
end

print("-- the server")
local result = ask(here, admin, "  Hello\neverybody!  ", false)
check("this server: everyone once, tidied up", result.ok and #here.seen == 2 and here.seen[1].text == "Hello everybody!" and here.seen[1].from == admin.DisplayName and here.seen[1].player ~= here.seen[2].player, result.error)
check("and nobody anywhere else", #there.seen == 0 and published == 0)
result = ask(here, admin, "Update in 5 minutes", true)
check("all servers: here once too", result.ok and #here.seen == 2, #here.seen)
check("and there", #there.seen == 1 and there.seen[1].text == "Update in 5 minutes" and there.seen[1].from == admin.DisplayName and published == 1, #there.seen)
result = ask(studio, tester, "Hi", false)
check("Studio: its own server", result.ok and #studio.seen == 1, result.error)

local function refused(name: string, server: any, player: any, text: any, everywhere: any, words: string)
	local answer = ask(server, player, text, everywhere)
	check("refused: " .. name, answer and not answer.ok and string.find(answer.error, words, 1, true) ~= nil and #here.seen + #there.seen + #studio.seen == 0, answer and answer.error)
end
refused("nothing typed", here, admin, " \n ", false, "1 to 200")
refused("not text", here, admin, 5, false, "1 to 200")
refused("201 characters", here, admin, string.rep("a", 201), false, "1 to 200")
refused("not said where", here, admin, "Hi", nil, "Bad request")
refused("all servers from Studio", studio, tester, "Hi", true, "Studio")
result = ask(here, admin, string.rep("😀", 200), true)
check("200 emojis fit between servers", result.ok and #there.seen == 1, result.error)
local encode = here.services.HttpService.JSONEncode
here.services.HttpService.JSONEncode = function() -- in case Roblox writes some letters longer
	return string.rep("x", 1001)
end
refused("longer than fits between servers", here, admin, "Hi", true, "too long")
here.services.HttpService.JSONEncode = encode
blocks = "badword"
refused("the filter blocks a part, here", here, admin, "a badword", false, "text filter")
refused("the filter blocks a part, everywhere", here, admin, "a badword", true, "text filter")
blocks, filterDown = nil, true
refused("the filter can't be asked", here, admin, "Hi", true, "couldn't check")
filterDown, down = false, true
refused("the other servers can't be reached", here, admin, "Hi", true, "nothing was sent")
down = false
for _, f in topics do
	f({ Data = "nonsense" })
	f({ Data = { id = "1", from = "x" } })
end
check("something else on the line does nothing", #here.seen + #there.seen == 0)

print("-- the screen")
local now = 0
local sleeping: { { at: number, thread: thread } } = {}
local function resume(thread: thread, ...: any)
	local ok, err = coroutine.resume(thread, ...)
	assert(ok, err)
end
local function advance(seconds: number)
	local stop = now + seconds
	while now < stop do
		now += 0.05
		for i = #sleeping, 1, -1 do
			if sleeping[i].at <= now then
				resume(table.remove(sleeping, i).thread)
			end
		end
	end
end
local boards: { any }, small: { string }, busy, loading = {}, {}, false, false
local onMessage: any
local modules: { [string]: any } = {
	LoadingScreen = { isShown = function()
		return loading
	end },
	Components = { PANEL_SIGN = 18, frame = function()
		local frame: any = {}
		function frame.Destroy()
			table.remove(boards, table.find(boards, frame))
		end
		return frame
	end, panel = function(opts)
		opts.Parent.sign, opts.Parent.close = opts.sign, opts.onClose
		return nil, opts.Parent
	end, label = function(opts)
		opts.Parent.text = opts.Text
	end },
	Notifications = { place = function(frame)
		table.insert(boards, frame)
	end, pin = function(text)
		table.insert(small, text)
		return { remove = function()
			table.remove(small, table.find(small, text))
		end }
	end },
	Theme = { padding = function() end, Fonts = {}, Colors = {} },
	Net = { Announcement = { Connect = function(_, f)
		onMessage = f
	end } },
}
local names: any
names = setmetatable({}, { __index = function(_, key)
	return if modules[key] then key else names
end })
local Announcement = luau.load(fs.readFile("src/client/UI/Announcement.luau"), { debugName = "Announcement", environment = {
	script = names,
	game = { GetService = function()
		return names
	end },
	require = function(name)
		return modules[name]
	end,
	Enum = require("@lune/roblox").Enum,
	UDim2 = require("@lune/roblox").UDim2,
	os = { clock = function()
		return now
	end },
	task = { spawn = function(f)
		resume(coroutine.create(f))
	end, wait = function(seconds)
		table.insert(sleeping, { at = now + seconds, thread = coroutine.running() })
		return coroutine.yield()
	end },
} })()
Announcement.start(function()
	return busy
end)
local function say(text: string)
	onMessage({ from = "Alex", text = text })
end

say("Hello")
check("comes up right away", #boards == 1 and boards[1].text == "Hello" and boards[1].sign == "Message from Alex")
advance(7)
check("stays long enough to read", #boards == 1)
advance(3)
check("and goes by itself", #boards == 0)
say("One")
say("Two")
advance(4)
check("one at a time", #boards == 1 and boards[1].text == "One")
advance(2)
check("the next one after a few seconds", #boards == 1 and boards[1].text == "Two")
boards[1].close()
advance(0.5)
check("the X closes it", #boards == 0)
busy = true
say("Later")
advance(30)
check("not during a chase", #boards == 0 and #small == 0)
busy = false
advance(0.5)
check("but after it", #boards == 1 and boards[1].text == "Later")
busy = true
advance(0.5)
check("a chase that starts takes the screen", #boards == 0)
say("Races without end")
advance(85)
check("a long race: it waits", #small == 0)
advance(6)
check("and then comes up small", #small == 1 and small[1] == "Alex: Races without end" and #boards == 0, small[1])
advance(12)
check("and goes again", #small == 0)
busy, loading = false, true
say("Welcome")
advance(5)
check("not behind the loading screen", #boards == 0)
loading = false
advance(0.5)
check("but after that", #boards == 1)
advance(20)
check("nothing is left", #boards == 0 and #sleeping == 0)

check("no errors", #World.errors == 0, World.errors[1])
print(if failed == 0 then "All good." else failed .. " FAILED")
require("@lune/process").exit(if failed == 0 then 0 else 1)
