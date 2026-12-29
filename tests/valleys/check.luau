-- The two valleys where animals live, World 1's and World 2's cave: which zone is where, who
-- gets through the gates, where the animals turn up, and what players hear of a world that is
-- still closed (src/shared/Valleys.luau, OpenZones.luau, server World1Service.luau, Chase/Path.luau).
--   lune run tests/valleys/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local Vector3, CFrame0 = roblox.Vector3, roblox.CFrame
local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

-- Lune's CFrame has no lookAt.
local CFrame = setmetatable({ lookAt = function(at, to)
	local back = (at - to).Unit
	local right = Vector3.yAxis:Cross(back).Unit
	return CFrame0.fromMatrix(at, right, back:Cross(right), back)
end }, { __index = CFrame0 })

local ZONES = luau.load("return " .. string.match(fs.readFile("src/shared/Animals.luau"), "Animals%.ZONES = (%b{})") :: string)()

-------------------------------------------------------------------------------
-- The modules, with fakes for the rest of the game
-------------------------------------------------------------------------------
local function node(path: string): any
	return setmetatable({ path = path, name = string.match(path, "[^/]+$") }, { __index = function(_, key)
		if key == "Parent" then
			return node((string.gsub(path, "/[^/]+$", "")))
		elseif key == "WaitForChild" then
			return function(_, child)
				return node(path .. "/" .. child)
			end
		end
		return node(path .. "/" .. key)
	end })
end

local function signal(): any
	local fns = {}
	return { Connect = function(_, f)
		table.insert(fns, f)
	end, Fire = function(_, ...)
		for _, f in fns do
			f(...)
		end
	end }
end

local clock = 0
local threads: { { thread: thread, at: number } } = {}
local function spawnThread(f: any, ...)
	local thread = coroutine.create(f)
	local ok, wait = coroutine.resume(thread, ...)
	assert(ok, wait)
	if coroutine.status(thread) ~= "dead" then
		table.insert(threads, { thread = thread, at = clock + wait })
	end
end
local function pass(seconds: number)
	local stop = clock + seconds
	while true do
		local nextOne
		for i, t in threads do
			if not nextOne or t.at < threads[nextOne].at then
				nextOne = i
			end
		end
		if not nextOne or threads[nextOne].at > stop then
			break
		end
		local t = table.remove(threads, nextOne) :: any
		clock = math.max(clock, t.at)
		local ok, wait = coroutine.resume(t.thread)
		assert(ok, wait)
		if coroutine.status(t.thread) ~= "dead" then
			t.at = clock + (wait or 0.03)
			table.insert(threads, t)
		end
	end
	clock = stop
end

local tagged: { [string]: { any } } = { W1_Barrier = { { SetAttribute = function() end } }, W2_Barrier = { { SetAttribute = function() end } } }
local admins: { [any]: boolean } = {}
local spawned: { { species: string, at: any } } = {}
local travel, told, tickets = nil :: any, nil :: string?, {}
local fakes: any = {
	Animals = { ZONES = ZONES, list = function()
		return { 1 }
	end, finishOf = function() end, sizeOf = function()
		return 1
	end, pace = function()
		return 5
	end, moveTo = function()
		return 2
	end, enterPortal = function(_, void)
		return void
	end, leavePortal = function() end, currentCFrame = function(model)
		return model:GetPivot()
	end },
	WildOdds = { pick = function(_, zone)
		local list = ZONES[zone]
		return list and { Name = list[1] .. "_A", species = list[1] }
	end },
	AnimalInfo = { rollSize = function()
		return 1
	end },
	AnimalNav = { ground = function(_, _, y)
		return y
	end },
	AnimalHerd = { freeSpot = function() end, near = function()
		return {}
	end, limit = function()
		return math.huge
	end },
	Finishes = { STAY_LONGER = 2 },
	FinishLook = { roll = function() end },
	AdminList = { isAdmin = function(player)
		return admins[player] == true
	end },
	ChaseService = { TAG = "FV_WildAnimal", spawnAt = function(cf, variant)
		table.insert(spawned, { species = string.gsub(variant, "_.*", ""), at = cf.Position })
		return { Parent = 1, GetAttribute = function() end, GetPivot = function()
			return cf
		end, PivotTo = function(_, to)
			cf = to
		end }
	end, roam = function() end, hold = function() end },
	Net = { notify = function(_, text)
		told = text
	end },
	TravelService = { onTravel = function(f)
		travel = f
	end, mayVisit = function(player)
		return admins[player] == true
	end },
}
local players: { any } = {}
local joined = signal()
local services: any = {
	CollectionService = { GetTagged = function(_, tag)
		return tagged[tag] or {}
	end, HasTag = function()
		return true
	end, GetInstanceAddedSignal = signal },
	Players = { GetPlayers = function()
		return players
	end, PlayerAdded = joined, PlayerRemoving = signal() },
	ReplicatedStorage = { WaitForChild = function(_, name)
		return node("src/" .. string.lower(name))
	end },
}

local loaded: { [string]: any } = {}
local function load(at: any): any
	if fakes[at.name] then
		return fakes[at.name]
	end
	if loaded[at.path] == nil then
		loaded[at.path] = luau.load(fs.readFile(at.path .. ".luau"), {
			debugName = at.path,
			environment = {
				script = at,
				require = load,
				Vector3 = Vector3, Vector2 = roblox.Vector2, CFrame = CFrame, Color3 = roblox.Color3, NumberRange = roblox.NumberRange,
				game = { GetService = function(_, name)
					return services[name]
				end },
				Instance = { new = function()
					local event = signal()
					return { Event = event, Fire = function(_, ...)
						event:Fire(...)
					end }
				end },
				Random = { new = function()
					return { NextNumber = function(_, a, b)
						return (a or 0) + math.random() * ((b or 1) - (a or 0))
					end, NextInteger = function(_, a, b)
						return math.random(a, b)
					end }
				end },
				os = { clock = function()
					return clock
				end },
				task = { spawn = spawnThread, wait = coroutine.yield },
				print = function() end,
				warn = function(...)
					check("no warnings", false, table.concat({ ... }, " "))
				end,
			},
		})()
	end
	return loaded[at.path]
end

local OpenZones = load(node("src/shared/OpenZones"))
local Valleys = load(node("src/shared/Valleys"))
local Worlds = load(node("src/shared/Config/Worlds"))
local World1Layout = load(node("src/shared/Config/World1Layout"))
local World2Layout = load(node("src/shared/Config/World2Layout"))

-------------------------------------------------------------------------------
print("-- which zone is where")
local right = true
for i, zone in World1Layout.ZONES do
	right = right and Valleys.zoneAt(World1Layout.toWorld(0, 0, (zone.top + zone.bottom) / 2)) == i
end
for i, zone in World2Layout.ZONES do
	right = right and Valleys.zoneAt(World2Layout.toWorld(0, 0, (zone.top + zone.bottom) / 2)) == 9 + i and zone.global == 9 + i
end
check("1 to 9 in World 1, 10 to 18 in World 2", right)
check("0 in both hubs", Valleys.zoneAt(World1Layout.ARRIVAL_CFRAME.Position) == 0 and Valleys.zoneAt(World2Layout.ARRIVAL_CFRAME.Position) == 0)
check("nothing at the farms", Valleys.at(Vector3.zero) == nil and Valleys.zoneAt(Vector3.zero) == nil)
check("the names", OpenZones.label(3) == "Zone 3" and OpenZones.label(10) == "World 2 Zone 1" and OpenZones.label(12) == "World 2 Zone 3")

-------------------------------------------------------------------------------
print("-- what players hear of")
local cave = Worlds.get(2)
local wasOpen = cave.open
cave.open = false
check("closed: only World 1's zones", #OpenZones.of(ZONES) == 9)
cave.open = true
check("open: World 2's zones too", #OpenZones.of(ZONES) == #ZONES and #ZONES == 18)
cave.open = false

local sold = true
for zone, list in ZONES do
	local world, own = OpenZones.worldOf(zone)
	sold = sold and OpenZones.number(world, own) == zone and (Worlds.zone(world, own) :: any).open == (#list > 0)
end
check("a zone sells tickets once it has animals: `open` in Worlds.luau for each with a row in Animals.ZONES", sold)

-------------------------------------------------------------------------------
print("-- who gets through the gates")
local function person(): any
	local attributes: any = {}
	local root: any = { Position = Vector3.zero, IsA = function()
		return true
	end }
	local humanoid = { Health = 100 }
	local character
	character = {
		FindFirstChild = function()
			return root
		end,
		FindFirstChildOfClass = function()
			return humanoid
		end,
		GetPivot = function()
			return CFrame0.new(root.Position)
		end,
		PivotTo = function(_, cf)
			root.Position = cf.Position
		end,
	}
	return { Character = character, root = root, humanoid = humanoid, SetAttribute = function(_, name, value)
		attributes[name] = value
	end, GetAttribute = function(_, name)
		return attributes[name]
	end }
end
local function walk(who: any, layout: any, from: number, to: number)
	for z = from, to, if to < from then -3 else 3 do
		who.root.Position = layout.toWorld(0, 3, z)
		pass(0.1)
	end
end

local Service = load(node("src/server/Services/World1Service"))
local events: { string } = {}
Service.LeftZone.Event:Connect(function(_, zone, how)
	table.insert(events, "left " .. zone .. " " .. how)
end)
Service.EnteredZone.Event:Connect(function(_, zone)
	table.insert(events, "entered " .. zone)
end)
local function since(): string
	local text = table.concat(events, ", ")
	table.clear(events)
	return text
end
Service.setTicketGate(function(_, zone)
	table.insert(tickets, zone)
	return true, nil
end)
local alex, guest = person(), person()
players = { alex, guest }
admins[alex] = true
cave.open = true
Service.start()
cave.open = false
local early = 0
for _, s in spawned do
	early += if Valleys.zoneAt(s.at) :: number > 9 then 1 else 0
end
check("World 1 has its animals at once, World 2 none until somebody comes, also when it is open", #spawned == 81 and early == 0, #spawned)

walk(alex, World2Layout, 14, -120)
check("an admin walks into the closed World 2, on its own ticket", since() == "entered 10" and #tickets == 1 and tickets[1] == 10 and alex:GetAttribute("World1Zone") == 10)
check("the lasso knows which gate", Valleys.of(alex).gate == "Mine Gate" and Valleys.hasTickets(Valleys.of(alex)))
walk(alex, World2Layout, -120, -460)
check("and into the next zone", since() == "entered 11")
walk(alex, World2Layout, -460, 0)
check("back out through the Mine Gate, which claims an animal", since() == "entered 10, left 10 barrier" and alex:GetAttribute("World1Zone") == 0)

table.clear(tickets)
walk(guest, World2Layout, 14, -60)
check("a guest is turned back at a closed gate", since() == "" and guest.root.Position.Z > -46 and told == "This zone isn't open yet." and #tickets == 0, told)
cave.open = true
walk(guest, World2Layout, 14, -60)
check("once it is open they need its ticket", since() == "entered 10" and #tickets == 1 and tickets[1] == 10)
cave.open = false
walk(guest, World2Layout, -60, 0)
since()
table.clear(tickets)
walk(guest, World1Layout, 14, -80)
check("World 1 still asks for its ticket", since() == "entered 1" and #tickets == 1 and tickets[1] == 1 and guest:GetAttribute("ValleyWorld") == 1)
walk(guest, World1Layout, -80, 0)
check("and its gate still claims", since() == "left 1 barrier")

walk(alex, World2Layout, 14, -120)
since()
travel(alex, 2, 0)
alex.root.Position = Vector3.zero
pass(0.2)
check("teleporting home isn't the gate", since() == "left 10 other" and alex:GetAttribute("ValleyWorld") == nil)
alex.root.Position = World2Layout.toWorld(0, 3, -120)
pass(0.2)
check("an old position right after that doesn't count", since() == "")

-------------------------------------------------------------------------------
print("-- where World 2's animals turn up")
walk(alex, World2Layout, 14, -900)
pass(3)
local where: { [number]: number } = {}
local lost, offFloor = 0, 0
for _, s in spawned do
	local zone = Valleys.zoneAt(s.at) :: number
	if zone > 9 then
		where[zone] = (where[zone] or 0) + 1
		lost += if ZONES[zone] and table.find(ZONES[zone], s.species) then 0 else 1
		local p = World2Layout.toLocal(s.at)
		local fine = World2Layout.zoneDistance(p.X, p.Z, zone - 9) < 0
		for _, t in World2Layout.TUNNELS do
			fine = fine or (t.hidden - s.at).Magnitude < 0.1
		end
		offFloor += if fine then 0 else 1
	end
end
check("nine or more in each of the first three zones", (where[10] or 0) >= 9 and (where[11] or 0) >= 9 and (where[12] or 0) >= 9, string.format("%d, %d, %d", where[10] or 0, where[11] or 0, where[12] or 0))
check("each in its own zone, none in the empty zones", lost == 0 and where[13] == nil)
local front = true
for _, t in World2Layout.TUNNELS do
	front = front and Valleys.zoneAt(t.front) == 9 + t.zone and World2Layout.floorDistance(World2Layout.toLocal(t.front).X, t.z) < 0
end
check("every tunnel lets out onto its own zone's floor", front)
check("all on the floor, or in a tunnel on the way out", offFloor == 0, offFloor)

-------------------------------------------------------------------------------
print("-- a chase in the cave")
fakes.AnimalNav = { PADDING = 0.7, around = function()
	return {}
end, walls = function()
	return {}
end, ground = function()
	return 2
end, isWater = function()
	return false
end }
fakes.PenWalk = { open = function(_, _, _, want)
	return want
end }
fakes.Config = { PATH_LENGTH = 220 }
local Path = load(node("src/shared/Chase/Path"))
local function kept(layout: any, zone: number, count: number): number
	local worst = -math.huge
	local line = layout.ZONES[zone]
	for seed = 1, count do
		math.randomseed(seed)
		local start = layout.toWorld(math.random(-34, 34), 2, math.random(line.bottom + 62, line.top - 85))
		local toward = start + Vector3.new(math.random(-10, 10), 0, if seed % 2 == 0 then 10 else -10)
		for _, p in Path.plan(start, toward, 0.5, seed, { side = 2, spine = 2, height = 5 }, 400) do
			local at = layout.toLocal(p)
			worst = math.max(worst, layout.zoneDistance(at.X, at.Z, zone))
		end
	end
	return worst
end
for zone = 1, 3 do
	local worst = kept(World2Layout, zone, 60)
	check("World 2 zone " .. zone .. ": 60 chases stay in the zone, off its walls and gates", worst < 0, string.format("%.1f", worst))
end
check("as in World 1", kept(World1Layout, 2, 60) < 0)

cave.open = wasOpen
if failed > 0 then
	error(failed .. " failed")
end
print("all good")
