-- The tutorial's tips that pause a race or a ride: the real Lesson, Tips, Link and
-- TrainingService with a slow network between them, against a small stand-in for Roblox.
--   lune run tests/lessons/check.luau
-- 1. Reading a tip for as long as it stays up breaks no round and changes no score, however slow
--    the network is, and what is pressed meanwhile doesn't count.
-- 2. The server pauses only for a player who is still in the tutorial, a limited number of times,
--    and drops a round that stays paused.
-- 3. Other players' screens hear of the pause.
-- (RaceGame and BullGame with tips: tests/long_race and tests/bull_ride.)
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

local clock = 1000
local sleeping = {}
local fakeTask = {}
function fakeTask.spawn(f, ...)
	local co = if type(f) == "thread" then f else coroutine.create(f)
	local ok, err = coroutine.resume(co, ...)
	assert(ok, err)
	return co
end
function fakeTask.wait(s)
	table.insert(sleeping, { at = clock + (s or 0), co = coroutine.running() })
	return coroutine.yield()
end
function fakeTask.delay(s, f)
	table.insert(sleeping, { at = clock + s, co = coroutine.create(f) })
end
local function pass(dt: number)
	clock += dt
	local due = {}
	for i = #sleeping, 1, -1 do
		if sleeping[i].at <= clock then
			table.insert(due, 1, table.remove(sleeping, i))
		end
	end
	table.sort(due, function(a, b)
		return a.at < b.at
	end)
	for _, s in due do
		fakeTask.spawn(s.co)
	end
end

local function signal()
	local fns = {}
	return { Connect = function(_, f)
		table.insert(fns, f)
		return { Disconnect = function()
			local i = table.find(fns, f)
			if i then
				table.remove(fns, i)
			end
		end }
	end, Fire = function(_, ...)
		for _, f in table.clone(fns) do
			f(...)
		end
	end }
end
local function thing(position)
	local t = { attributes = {}, Position = position }
	function t:SetAttribute(k, v)
		self.attributes[k] = v
	end
	function t:GetAttribute(k)
		return self.attributes[k]
	end
	function t:IsA(class)
		return class == "BasePart"
	end
	return t
end

local input = signal()
local stations = {}
local services: { [string]: any } = {
	UserInputService = { InputBegan = input, TouchEnabled = false, KeyboardEnabled = true, GetLastInputType = function()
		return roblox.Enum.UserInputType.Keyboard
	end },
	CollectionService = { GetTagged = function()
		return stations
	end },
	Players = { PlayerRemoving = signal() },
}
local stubs: { [string]: any }, loaded: { [string]: any } = {}, {}
local function node(path: string)
	return setmetatable({ path = path }, { __index = function(_, key)
		if key == "Parent" then
			return node(string.match(path, "^(.*)/[^/]+$") :: string)
		elseif key == "WaitForChild" or key == "FindFirstChild" then
			return function(_, name)
				return node(path .. "/" .. name)
			end
		end
		return node(path .. "/" .. key)
	end })
end
services.ReplicatedStorage = { WaitForChild = function()
	return node("src/shared")
end }
local function load(path: string)
	if stubs[path] then
		return stubs[path]
	end
	if loaded[path] == nil then
		loaded[path] = luau.load(luau.compile(fs.readFile(path .. ".luau")), {
			debugName = path,
			environment = {
				game = { GetService = function(_, name)
					return services[name] or {}
				end },
				script = node(path),
				require = function(n)
					return load(n.path)
				end,
				workspace = { GetServerTimeNow = function()
					return clock + 5000
				end },
				task = fakeTask,
				os = { clock = function()
					return clock
				end },
				Instance = { new = function()
					return { Fire = function() end, Event = signal() }
				end },
				Vector3 = roblox.Vector3, CFrame = roblox.CFrame, Color3 = roblox.Color3, Enum = roblox.Enum, NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint, NumberRange = roblox.NumberRange, ColorSequence = roblox.ColorSequence, ColorSequenceKeypoint = roblox.ColorSequenceKeypoint, Vector2 = roblox.Vector2, UDim2 = roblox.UDim2, Rect = roblox.Rect, Font = roblox.Font, warn = print,
				Random = { new = function(seed)
					local x = (seed or 7) % 2147483646 + 1
					local function nextOne()
						x = x * 48271 % 2147483647
						return x / 2147483647
					end
					return { NextNumber = function(_, a, b)
						return (a or 0) + nextOne() * ((b or 1) - (a or 0))
					end, NextInteger = function(_, a, b)
						return a + math.floor(nextOne() * (b - a + 1))
					end }
				end },
			},
		})()
	end
	return loaded[path]
end

-- The server ----------------------------------------------------------------
local Tutorial = load("src/shared/Config/Tutorial")
local data = { upgrades = { race = 1, bull = 1 }, tutorial = Tutorial.at("race") }
stubs["src/server/Services/PlayerData"] = { get = function()
	return data
end }
stubs["src/server/Services/AdminList"] = {}
stubs["src/shared/Riding"] = { RIDING = "Riding" }
local paid = 0
stubs["src/server/Services/LevelService"] = { award = function(_, _, xp)
	paid += xp
	return { gained = xp, level = 1 }
end }
local handlers = {}
stubs["src/server/Services/Net"] = {
	register = function(name, fn)
		handlers[name] = fn
	end,
	fail = function(message)
		return { ok = false, error = message }
	end,
	check = { int = function(v, min, max)
		return if type(v) == "number" and v % 1 == 0 and v >= min and v <= max then v else nil
	end },
}
load("src/server/Services/TrainingService").start()
local racer: any = thing()
local racerAt = roblox.Vector3.zero -- as the server sees them
racer.Character = { FindFirstChild = function()
	return thing(racerAt)
end, FindFirstChildOfClass = function()
	return { Health = 100 }
end }

-- The network ---------------------------------------------------------------
local lag, jitter = 0.05, 0
local lagSeed = 1
local lastArrival = 0
local function delay_(): number
	lagSeed = lagSeed * 48271 % 2147483647
	return lag + jitter * lagSeed / 2147483647
end
local function request(name, payload)
	payload = table.clone(payload)
	-- In order, as Roblox sends them.
	lastArrival = math.max(lastArrival + 0.001, clock + delay_())
	fakeTask.wait(lastArrival - clock)
	local reply = handlers[name](racer, payload)
	fakeTask.wait(delay_())
	return reply
end
local slow: ((payload: any) -> number?)? = nil -- seconds the answer to a pause takes, or math.huge
stubs["src/client/Net"] = { request = function(name, payload)
	local more = if name == "TrainPause" and slow then slow(payload) else nil
	local reply = request(name, payload)
	if more then
		if more == math.huge then
			coroutine.yield() -- for good
		end
		fakeTask.wait(more)
	end
	return reply
end, call = request }

-- The client ----------------------------------------------------------------
local cards = {}
stubs["src/client/UI/TutorialCard"] = { tip = function(words)
	table.insert(cards, words)
	return { ready = function() end, close = function() end }
end }
local counted = {}
stubs["src/client/Training/TrainingUI"] = { pop = function(_, text)
	table.insert(counted, text)
end }
stubs["src/client/Training/Session"] = {}
local Tips = load("src/client/Tutorial/Tips")
local Lesson = load("src/client/Training/Lesson")
local Link = load("src/client/Training/Link")
local Config = load("src/shared/Training/Config")
local Rules = { speed = load("src/shared/Training/RoosterRace"), strength = load("src/shared/Training/BullRide") }

local DT = 1 / 60
local LESSONS = { speed = { first = "race", ids = { "tall", "jump", "boost" } }, strength = { first = "bull", ids = { "disc", "grip" } } }
-- A round as the games run it. read: seconds before each tip is closed; nil: never.
local function round(kind: string, read: number?, act: ((any, any) -> ())?): any
	local station: any = thing(roblox.Vector3.zero)
	station.attributes.Kind, station.attributes.Station = kind, 1
	table.clear(stations)
	table.insert(stations, station)
	table.clear(cards)
	table.clear(counted)
	paid = 0
	for _ = 1, 120 do
		pass(DT)
	end
	local out: any = { station = station, broken = nil, stood = true }
	local begun
	fakeTask.spawn(function()
		begun = request("TrainBegin", { kind = kind, station = 1 })
	end)
	while not begun do
		pass(DT)
	end
	assert(begun.ok, begun.error)
	Tips.close() -- of a round before that broke off
	local link = Link.new(kind, begun, false)
	link.Broken:Connect(function(message)
		out.broken = message
	end)
	local function none()
		return {}
	end
	local session: any = { maid = { give = function() end }, character = { GetDescendants = none }, folder = { GetDescendants = none } }
	local lesson = Lesson.new(LESSONS[kind].first, session, link, nil, nil, nil)
	local offers = table.clone(LESSONS[kind].ids)
	local time, behind, openFor, started = 0, 0, 0, false
	local real = 0
	while not link.sim.done and not out.broken do
		pass(DT)
		real += DT
		if act then
			act(link, out)
		end
		local was = lesson.paused
		local tick = link.sim.tick
		if was and Tips.isOpen() then
			openFor += DT
			if read and openFor >= read then
				input:Fire({ UserInputType = roblox.Enum.UserInputType.Keyboard, KeyCode = roblox.Enum.KeyCode.Space })
			end
			link.press(1) -- mashing meanwhile
		else
			openFor = 0
		end
		local dt = lesson.pass(DT)
		time += dt
		if not lesson.paused then
			if time < Config.COUNTDOWN then
				if time > 0.5 then
					lesson.offer(LESSONS[kind].first)
				end
			else
				if not started then
					started = true
					link.clear()
				end
				behind += dt
				while behind >= Config.TICK and not link.sim.done do
					behind -= Config.TICK
					link.step()
				end
				if #offers > 0 and link.sim.tick > 60 * (4 - #offers) then
					lesson.offer(table.remove(offers, 1) :: string)
				end
			end
		end
		if was and lesson.paused and link.sim.tick ~= tick then
			out.stood = false
		end
		if real > 900 then
			break
		end
	end
	fakeTask.spawn(function()
		if out.broken then
			link.cancel()
		else
			out.reply = link.finish()
		end
	end)
	for _ = 1, 600 do
		pass(DT)
	end
	out.sim, out.real, out.tips, out.link = link.sim, real, #cards, link
	return out
end

-- 1 ---------------------------------------------------------------------------
for _, kind in { "speed", "strength" } do
	for _, net in { { 0.02, 0 }, { 0.15, 0.2 }, { 0.4, 0.4 } } do
		for _, read in { 0, 8, 100 } do
			lag, jitter = net[1], net[2]
			Tips.begin("race")
			local r = round(kind, read)
			local plain = Rules[kind].new(r.link.sim.seed or 0, 1)
			local name = string.format("%s, %d to %d ms, %d s for each tip: ", kind, net[1] * 1000, (net[1] + net[2]) * 1000, read)
			local wanted = 1 + #LESSONS[kind].ids
			check(name .. "goes through to the end", r.broken == nil and r.reply ~= nil and r.reply.ok == true, r.broken or string.format("%.0f s", r.real))
			check(name .. "the game stood still", r.stood and r.tips == wanted, r.tips .. " tips")
			check(name .. "the server got the same round, and paid it all", r.reply ~= nil and r.reply.ok and r.reply.result.share == r.sim:result().share and math.abs(paid - Config.fullXp(kind, 1) * r.sim.share) < 0.01)
			if kind == "speed" then
				while not plain.done do
					plain:step(nil)
				end
				check(name .. "as if there had been no pause", plain.share == r.sim.share and plain.tick == r.sim.tick)
			end
		end
	end
end
do
	lag, jitter = 0.05, 0
	Tips.begin("race")
	round("speed", 2)
	local texts = table.concat(counted, " ")
	check("3, 2, 1 after every tip but the one before the start", texts == "3 2 1 3 2 1 3 2 1", texts)
	local second = round("speed", 2)
	check("each tip comes once", second.tips == 0)
	Tips.begin("done")
	check("none after the tutorial", round("speed", 2).tips == 0)
	Tips.begin("ticket")
	check("none once that step is done", round("strength", 2).tips == 0)
	Tips.begin("race")
	check("but also before it is their turn", round("strength", 2).tips == 3)
end

-- Answers that take long, or never come: the round goes on, in order, and ends as it should.
do
	lag, jitter = 0.05, 0
	for _, kind in { "speed", "strength" } do
		local cases = {
			["every answer after 4 seconds"] = function()
				return 4
			end,
			["the first answer never comes"] = function()
				local n = 0
				return function()
					n += 1
					return if n == 1 then math.huge else nil
				end
			end,
			["an answer to go on never comes"] = function()
				local n = 0
				return function(payload)
					n += if payload.on then 0 else 1
					return if not payload.on and n == 2 then math.huge else nil
				end
			end,
			["no answer ever comes"] = function()
				return math.huge
			end,
		}
		for name, make in cases do
			for _, read in { 1, 8 } do
				local first = make()
				slow = if type(first) == "function" then first else function()
					return first
				end
				Tips.begin("race")
				local r = round(kind, read)
				check(string.format("%s, %s, %d s for each tip: through to the end, all of it paid", kind, name, read),
					r.broken == nil and r.stood and r.tips == 1 + #LESSONS[kind].ids and r.reply ~= nil and r.reply.ok and math.abs(paid - Config.fullXp(kind, 1) * r.sim.share) < 0.01,
					r.broken or string.format("%.0f s", r.real))
			end
		end
	end
	slow = nil
	-- Leaving while an answer is still out.
	for _, wait_ in { 4, math.huge } do
		slow = function()
			return wait_
		end
		stations[1].attributes.Kind = "speed"
		local begun
		fakeTask.spawn(function()
			begun = request("TrainBegin", { kind = "speed", station = 1 })
		end)
		for _ = 1, 30 do
			pass(0.1)
		end
		local link = Link.new("speed", begun, false)
		link.pause(true)
		link.pause(false)
		link.cancel()
		for _ = 1, 160 do
			pass(0.1)
		end
		check(string.format("the cancel gets through with answers after %s s", tostring(wait_)), racer.attributes.Race == nil)
	end
	slow = nil
end

-- 2 ---------------------------------------------------------------------------
local function ask(name, payload)
	return handlers[name](racer, payload)
end
local function begin(kind)
	for _ = 1, 10 do
		pass(1)
	end
	stations[1].attributes.Kind = kind
	return ask("TrainBegin", { kind = kind, station = 1 })
end
for _, kind in { "speed", "strength" } do
	local first = begin(kind)
	ask("TrainCancel", { token = first.token })
	local second = ask("TrainBegin", { kind = kind, station = 1 })
	check(kind .. ": the next round can start at once", second.ok and second.token ~= first.token, second.error)
	-- Pressed again before the server has seen them back at the start, or heard that they left.
	racerAt = roblox.Vector3.new(60, 0, 0)
	local third = ask("TrainBegin", { kind = kind, station = 1 })
	check(kind .. ": also before word of leaving gets there", third.ok, third.error)
	ask("TrainCancel", { token = second.token })
	pass(3) -- the countdown
	check(kind .. ": which then leaves the new round alone", ask("TrainStep", { token = third.token, tick = 0, inputs = {} }).ok)
	ask("TrainCancel", { token = third.token })
	local fourth = ask("TrainBegin", { kind = kind, station = 1 })
	check(kind .. ": and from where the last one left them", fourth.ok, fourth.error)
	ask("TrainCancel", { token = fourth.token })
	pass(4)
	check(kind .. ": but later on you have to walk up to it", not ask("TrainBegin", { kind = kind, station = 1 }).ok)
	racerAt = roblox.Vector3.zero
end
do
	data.tutorial = Tutorial.at("done")
	Tips.begin("race")
	local r = round("speed", 1)
	check("a client that thinks it is in the tutorial, but isn't: one short tip, and the round goes on", r.broken == nil and r.tips == 1 and r.reply.ok, r.tips)
	local b = begin("speed")
	check("no pause outside the tutorial", not ask("TrainPause", { token = b.token, tick = 0, on = true }).ok)
	data.tutorial = Tutorial.at("ticket")
	check("nor past its step", not ask("TrainPause", { token = b.token, tick = 0, on = true }).ok)
	data.tutorial = Tutorial.at("race")
	check("nor for another round", not ask("TrainPause", { token = b.token + 1000, tick = 0, on = true }).ok)
	check("nor with nonsense", ask("TrainPause", { token = b.token, tick = 0, on = true }).ok and not ask("TrainPause", { token = b.token, tick = -4, on = false }).ok)
	ask("TrainPause", { token = b.token, tick = 0, on = false })
	local given = 1
	while given < 50 and ask("TrainPause", { token = b.token, tick = 0, on = true }).ok do
		ask("TrainPause", { token = b.token, tick = 0, on = false })
		given += 1
	end
	check("only so many", given == 10, given)
	b = begin("speed")
	pass(3)
	ask("TrainPause", { token = b.token, tick = 0, on = true })
	pass(20)
	check("no steps while it is paused", not ask("TrainStep", { token = b.token, tick = 100, inputs = {} }).ok)
	b = begin("speed")
	ask("TrainPause", { token = b.token, tick = 0, on = true })
	for _ = 1, 165 do
		pass(1)
	end
	check("one that stays paused is still there after 165 seconds", racer.attributes.Race ~= nil)
	for _ = 1, 10 do
		pass(1)
	end
	check("and dropped after 170", racer.attributes.Race == nil and racer.attributes.RacePaused == nil)
end

-- 3 ---------------------------------------------------------------------------
do
	local b = begin("speed")
	local began = racer.attributes.RaceBegan
	check("watchers know the course", racer.attributes.RaceSeed == b.seed)
	pass(4)
	ask("TrainPause", { token = b.token, tick = 30, on = true })
	local at = racer.attributes.RacePaused
	pass(20)
	ask("TrainPause", { token = b.token, tick = 30, on = false })
	check("watchers see a race stop, and go on where it was", at ~= nil and racer.attributes.RacePaused == nil and math.abs(racer.attributes.RaceBegan - began - 20) < 0.01)
	ask("TrainStep", { token = b.token, tick = 40, inputs = {}, auto = true })
	check("and on Auto the next one", racer.attributes.RaceNext == b.next.seed)
	ask("TrainStep", { token = b.token, tick = 50, inputs = {}, auto = false })
	check("but not without it", racer.attributes.RaceNext == nil)
	b = begin("strength")
	local station = stations[1]
	began = station.attributes.RideBegan
	local seed = station.attributes.RideSeed
	pass(5)
	ask("TrainPause", { token = b.token, tick = 60, on = true })
	at = station.attributes.RidePaused
	pass(20)
	ask("TrainPause", { token = b.token, tick = 60, on = false })
	check("the same for a ride", at ~= nil and station.attributes.RidePaused == nil and math.abs(station.attributes.RideBegan - began - 20) < 0.01 and station.attributes.RideSeed == seed)
	-- Three bucks ridden in a row: watchers are told that the bull goes faster, from where it is.
	b = begin("strength")
	check("watchers see a ride begin at normal speed", station.attributes.RidePace == 1)
	began = station.attributes.RideBegan
	local mine = Rules.strength.new(b.seed, b.tier)
	local inputs = {}
	while mine.streak < 3 do
		local buck = mine.bucks[mine.at]
		local input = if mine:left(buck) <= 1 then buck.press else nil
		mine:step(input)
		if input then
			table.insert(inputs, mine.tick)
			table.insert(inputs, input)
		end
	end
	pass(3 + mine.tick / 30)
	check("the server rides along", ask("TrainStep", { token = b.token, tick = mine.tick, inputs = inputs }).ok)
	local pace = station.attributes.RidePace
	local pos = (began + 3 + mine.tick / 30 - station.attributes.RideBegan - 3) * 30 * pace
	check("and how each buck went", string.match(station.attributes.RideMarks, "^3:%a%-?%d+,%a%-?%d+,%a%-?%d+$") ~= nil and not string.find(station.attributes.RideMarks, "[ewm]"), station.attributes.RideMarks)
	check("watchers see it speed up, from where it is", math.abs(pace - 1.15) < 1e-9 and math.abs(pos - mine.pos) < 1.5, `{pace}, {pos} and {mine.pos}`)
	-- A rider whose word comes in late: what watchers see waits for it.
	b = begin("strength")
	began = station.attributes.RideBegan
	pass(3 + 40 / 30 + 0.3)
	ask("TrainStep", { token = b.token, tick = 40, inputs = {} })
	check("watchers see a ride as late as word of it comes", math.abs(station.attributes.RideBegan - began - 0.3) < 0.01, station.attributes.RideBegan - began)
end

print(if failed == 0 then "All good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
