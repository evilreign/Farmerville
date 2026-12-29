-- The settings menu's list, save and effects (src/shared/Config/Settings.luau).
--   lune run tests/settings/check.luau
-- 1. Odd values never get through, and only what was changed is saved.
-- 2. On the real PlayerData: they are there again on the next visit.
-- 3. The real client/Settings.luau: the save is applied once, a change works at once and is sent once.
-- 4. The cave and the player's setting don't turn each other's shadows back on.
-- How the menu looks: tests/menus/check.luau. Lower graphics: tests/phone/check.luau.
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

print("-- the list")
local Config = luau.load(fs.readFile("src/shared/Config/Settings.luau"))()
local fresh = Config.fresh()
for _, setting in Config.LIST do
	check(setting.id .. ": starts at its start, and says what it does", fresh[setting.id] == setting.start and #setting.name <= 16 and #setting.note > 0 and #setting.note <= 44, #setting.note)
end
check("odd values go back to the start", Config.clean({ music = 0 / 0, sounds = "loud", calm = 1, shadows = {} }).music == 100 and Config.clean({ calm = 1 }).calm == false and Config.clean(5).shadows == true)
check("levels stay from 0 to 100, in steps", Config.clean({ music = 1e9 }).music == 100 and Config.clean({ music = -3 }).music == 0 and Config.clean({ music = 34 }).music == 30)
check("nothing else gets in", Config.clean({ coins = 5 }).coins == nil)
check("only changes are saved", next(Config.toSave(fresh)) == nil and Config.toSave(Config.clean({ shadows = false })).shadows == false)

print("-- the save")
local store = World.newStore()
local function visit(): (any, any)
	local server = World.newServer(store)
	server.real("SettingsService").start()
	local player = server.join(1)
	World.run(5)
	return server, player
end
local function save(server: any, player: any, payload: any): any
	local answer: any
	server.ask("SaveSettings", player, payload, function(result)
		answer = result
	end)
	World.run(1)
	return answer
end
local server, me = visit()
check("a new player has the starting ones", server.PlayerData.get(me).settings.music == 100)
server.PlayerData.get(me).coins = 500
check("not a table: refused", not save(server, me, { settings = 5 }).ok)
check("saved", save(server, me, { settings = { music = 20, calm = true, hack = 1 } }).ok)
server.leave(me)
World.run(10)
server, me = visit()
local got = server.PlayerData.get(me).settings
check("still so on the next visit", got.music == 20 and got.calm == true and got.sounds == 100 and got.hack == nil, got.music)
server.leave(me)
World.run(10)

print("-- on the player's machine")
local did, asked, waiting = {}, {}, {}
local function signal()
	local s = { fns = {} }
	function s:Connect(f)
		table.insert(s.fns, f)
	end
	function s:Fire(...)
		for _, f in s.fns do
			f(...)
		end
	end
	return s
end
local State = { received = false, current = { settings = fresh }, Changed = signal() }
local node: any = setmetatable({}, { __index = function(self, name)
	return if name == "WaitForChild" then function(_, child)
		return if child == "Settings" then "Config" else self
	end elseif name == "Parent" or name == "Training" then self else name
end })
local modules: any = {
	Config = Config,
	Net = { request = function(name, payload)
		table.insert(asked, { name = name, settings = payload.settings })
	end },
	PhoneMode = { setLow = function(on)
		did.low = on
	end },
	Signal = { new = signal },
	SoundMix = { start = function() end, set = function(music, sounds)
		did.music, did.sounds = music, sounds
	end },
	State = State,
	SunShadows = { want = function(on)
		did.shadows = on
	end },
	Motion = { set = function(on)
		did.calm = on
	end },
}
local Settings = luau.load(fs.readFile("src/client/Settings.luau"), {
	environment = {
		script = node,
		game = { GetService = function()
			return node
		end },
		task = { delay = function(_, f)
			table.insert(waiting, f)
		end, wait = function()
			coroutine.yield()
		end },
		require = function(name)
			return assert(modules[name], name)
		end,
	},
})()
local function later()
	local list = waiting
	waiting = {}
	for _, f in list do
		coroutine.wrap(f)()
	end
end
Settings.start()
Settings.set("music", 50) -- before the save is in
check("a change works at once", did.music == 0.5)
State.received = true
State.current.settings = Config.clean({ music = 20, sounds = 70, calm = true, shadows = false, low = true })
State.Changed:Fire()
check("the save is applied, but not over what was changed", did.music == 0.5 and did.sounds == 0.7 and did.calm and did.shadows == false and did.low)
later()
check("and the whole set is sent", #asked == 1 and asked[1].name == "SaveSettings" and asked[1].settings.music == 50 and asked[1].settings.sounds == 70, #asked)
for level = 40, 0, -10 do
	Settings.set("music", level)
end
later()
check("a drag is sent once", #asked == 2 and asked[2].settings.music == 0, #asked)
State.current.settings = Config.fresh()
State.Changed:Fire()
check("later states don't undo it", Settings.get("music") == 0 and Settings.get("shadows") == false)
Settings.set("music", 0)
later()
check("no change, nothing to send", #asked == 2)

print("-- shadows")
local lighting = { GlobalShadows = true }
local Sun = luau.load(fs.readFile("src/client/SunShadows.luau"), { environment = { game = { GetService = function()
	return lighting
end } } })()
Sun.cave(true)
check("none in the cave", not lighting.GlobalShadows)
Sun.want(false)
Sun.cave(false)
check("switched off in there: none outside either", not lighting.GlobalShadows)
Sun.want(true)
check("on again", lighting.GlobalShadows)
for _, path in { "src/client/World2Light.luau", "src/client/DayNight.luau" } do
	check(path .. " leaves them to SunShadows", not string.find(fs.readFile(path), "GlobalShadows", 1, true))
end

if failed > 0 then
	print(failed .. " failed")
	process.exit(1)
end
