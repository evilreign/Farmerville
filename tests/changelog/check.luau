-- The changelog (docs in src/shared/Config/Changelog.luau).
--   lune run tests/changelog/check.luau
-- 1. The entries are in order, short enough to read, and say nothing about admin things.
-- 2. On the real PlayerData: who gets the pop-up, and that it comes once for each update.
-- 3. It waits until nothing else is going on.
-- How the menu looks: tests/menus/check.luau.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local World = require("../leaving/server")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

print("-- the entries")
local Changelog = luau.load(fs.readFile("src/shared/Config/Changelog.luau"))()
local last = math.huge
for _, update in Changelog.LIST do
	local name = "version " .. update.version
	check(name .. " is older than the one above it", update.version < last)
	last = update.version
	check(name .. " has a date and a short title", #update.date > 0 and #update.title > 0 and #update.title <= 34, update.title)
	check(name .. " has two to ten lines", #update.lines >= 2 and #update.lines <= 10, #update.lines)
	for _, line in update.lines do
		check(name .. ": short, and for players: " .. line, #line <= 90 and not string.find(string.lower(line), "admin"), #line)
	end
end

print("-- who has seen it")
local store = World.newStore()
local function visit(): (any, any)
	local server = World.newServer(store)
	server.real("ChangelogService").start()
	local player = server.join(1)
	World.run(5)
	return server, player
end
local function leave(server: any, player: any)
	server.leave(player)
	World.run(10)
end
local server, me = visit()
check("a new player has nothing to catch up on", server.PlayerData.get(me).changelogSeen == Changelog.LATEST)
server.PlayerData.get(me).coins = 500 -- no longer new
server.PlayerData.get(me).changelogSeen = Changelog.LATEST - 1
leave(server, me)
server, me = visit()
check("one from before this update does", server.PlayerData.get(me).changelogSeen == Changelog.LATEST - 1)
local answer: any
server.ask("ChangelogSeen", me, {}, function(result)
	answer = result
end)
World.run(1)
check("opening it counts", answer and answer.ok and server.PlayerData.get(me).changelogSeen == Changelog.LATEST)
leave(server, me)
server, me = visit()
check("and is still so on the next visit", server.PlayerData.get(me).changelogSeen == Changelog.LATEST)
leave(server, me)
local saved = store.read("u_1")
saved.changelogSeen = nil
local raw = server.PlayerData.sanitize(saved)
check("a save from before there was a changelog gets it", raw.changelogSeen == 0, raw.changelogSeen)

print("-- when it pops up")
local busy = { loading = true, tutorial = false, window = false }
local opened, wait = 0, nil
local State = { received = false, current = { changelogSeen = 0 } }
local function no()
	return false
end
local modules: { [string]: any } = {
	Changelog = Changelog,
	LoadingScreen = { isShown = function()
		return busy.loading
	end },
	BuildMode = { active = false },
	MapMode = { active = false },
	AnimalPlacer = { active = false },
	Controller = { isBusy = no, isActive = no },
	CrateShow = { watching = no },
	RocketShow = { riding = no },
	State = State,
	Guide = { isRunning = function()
		return busy.tutorial
	end },
	ChangelogMenu = { open = function()
		opened += 1
		State.current.changelogSeen = Changelog.LATEST
	end },
	NamingScreen = { isOpen = no },
	Window = { isOpen = function()
		return busy.window
	end },
}
local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, child)
		if child == "FindFirstChild" or child == "WaitForChild" then
			return function(_, wanted)
				return node(wanted)
			end
		end
		return node(child)
	end })
end
local function start()
	local guide = luau.load(fs.readFile("src/client/ChangelogGuide.luau"), { environment = {
		script = node("script"),
		game = { GetService = function()
			return node("ReplicatedStorage")
		end },
		require = function(at)
			return modules[at.name] or error("no " .. at.name)
		end,
		task = { spawn = function(f)
			wait = coroutine.create(f)
			coroutine.resume(wait)
		end, wait = coroutine.yield },
	} })()
	guide.start()
end
local function pass(seconds: number)
	for _ = 1, seconds * 4 do
		if coroutine.status(wait) == "suspended" then
			local ok, why = coroutine.resume(wait, 0.25)
			assert(ok, why)
		end
	end
end
start()
pass(5)
check("not before the server has said what they have seen", opened == 0)
State.received = true
pass(5)
check("not behind the loading screen", opened == 0)
busy.loading, busy.tutorial = false, true
pass(5)
check("not in the tutorial", opened == 0)
busy.tutorial, busy.window = false, true
pass(5)
check("not over another menu", opened == 0)
busy.window = false
pass(3)
check("then it comes", opened == 1)
pass(20)
check("once", opened == 1)
start()
pass(5)
check("and not when it has been seen", opened == 1)

print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
