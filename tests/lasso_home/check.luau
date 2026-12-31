-- An animal on the lasso is never lost: every way out but the gate brings it home
-- (src/server/Services/LeadService.luau, and bringIn in FarmAnimalService.luau).
--   lune run tests/lasso_home/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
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
local function anything(): any
	return setmetatable({}, { __index = function()
		return anything()
	end, __call = function()
		return anything()
	end })
end
local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, key)
		if key == "WaitForChild" then
			return function(_, child)
				return node(child)
			end
		elseif key == "FindFirstChild" then
			return function(_, child)
				local found = node(child)
				rawset(found, "IsA", function()
					return true
				end)
				return found
			end
		end
		return node(key)
	end })
end

-------------------------------------------------------------------------------
-- LeadService
-------------------------------------------------------------------------------
local bag, named, told, removed, loosened, later = {}, {}, nil, {}, {}, {}
local dataLoaded, barn, closing = true, "fits", {}
local leftZone, travel, added, tagGone = signal(), nil, signal(), signal()
local registered: any = {}
local modules: any = {
	Animals = { TAG = "FV_Animal", finishOf = function(a)
		return a:GetAttribute("Finish")
	end, currentCFrame = function()
		return { X = 0, Y = 0, Z = 0, Rotation = 0 }
	end, setState = function() end },
	AnimalInfo = { withClass = function(name, size)
		return (if size >= 1.75 then "big " else "") .. name
	end },
	AnimalNav = { ground = function()
		return 0
	end },
	AnimalStats = { get = function(variant)
		return { cinematic = { displayName = variant } }
	end },
	AnimalService = { released = {}, capture = function(_, variant, size, finish)
		if not dataLoaded then
			return nil
		end
		local rec = { uid = tostring(#bag + 1), variant = variant, size = size, finish = finish }
		table.insert(bag, rec)
		return rec
	end },
	Net = { register = function(name, f)
		registered[name] = f
	end, notify = function(_, text)
		told = text
	end, fireClaimed = function(_, rec)
		table.insert(named, rec)
	end, pushState = function() end, fail = function(e)
		return { ok = false, error = e }
	end },
	PlayerData = { get = function()
		return {}
	end, onClosing = function(f)
		table.insert(closing, f)
	end },
	World1Service = { LeftZone = { Event = leftZone } },
	TravelService = { onTravel = function(f)
		travel = f
	end },
}
local environment: any = {
	script = node("script"),
	require = function(at)
		return modules[at.name] or anything()
	end,
	typeof = typeof,
	warn = function() end,
	Vector3 = { new = function()
		return 0
	end },
	task = { delay = function(_, f)
		table.insert(later, f)
	end, wait = function()
		coroutine.yield()
	end },
	game = { GetService = function(_, name)
		if name == "Players" then
			return { GetPlayers = function()
				return {}
			end, PlayerAdded = added, PlayerRemoving = signal() }
		elseif name == "CollectionService" then
			return { AddTag = function() end, RemoveTag = function() end, GetInstanceRemovedSignal = function()
				return tagGone
			end }
		end
		return node(name)
	end },
}
local LeadService = luau.load(fs.readFile("src/server/Services/LeadService.luau"), { debugName = "LeadService", environment = environment })()
LeadService.start({
	setLoose = function(a)
		table.insert(loosened, a)
	end,
	remove = function(a)
		table.insert(removed, a)
		a.Parent = nil
		tagGone:Fire(a) -- as the real one does
	end,
	wary = function() end,
})
LeadService.setHome(function(_, rec)
	if barn == "breaks" then
		error("no barn")
	end
	rec.placed = barn == "fits" or nil
	return barn == "fits"
end)

local function thing(): any
	local attributes = {}
	return { Parent = true, GetAttribute = function(_, k)
		return attributes[k]
	end, SetAttribute = function(_, k, v)
		attributes[k] = v
	end, PivotTo = function() end }
end
-- Catches a cow, runs `out`, and says how many went into the bag or barn, or loose.
local player, animal
local function trip(out: () -> ())
	player, animal = thing(), thing()
	player.UserId, player.CharacterRemoving = 1, signal()
	added:Fire(player)
	bag, named, told, removed, loosened, later = {}, {}, nil, {}, {}, {}
	animal:SetAttribute("Finish", "gold")
	LeadService.lead(player, animal, "Cow", 2, 3)
	out()
end
local function home(name: string)
	local rec = bag[1]
	check(name, #bag == 1 and #named == 1 and named[1] == rec and #removed == 1 and #loosened == 0 and not LeadService.isLeading(player) and player:GetAttribute("LeadingAnimal") == nil and rec.size == 2 and rec.finish == "gold", told)
end

local function teleport()
	travel(player)
end
trip(teleport)
home("a teleport brings it home")
check("into the barn", bag[1].placed == true and told == "Your big Cow went home! It's in your barn.")
trip(function()
	leftZone:Fire(player, 1, "other")
end)
home("leaving the zone any other way")
trip(function()
	player.CharacterRemoving:Fire()
end)
home("dying or respawning")
trip(function()
	LeadService.bringHome(player)
end)
home("leaving the game")
trip(function()
	closing[1]()
end)
home("the server closing")
trip(function()
	animal.Parent = nil
	tagGone:Fire(animal)
end)
check("its model destroyed: still theirs", #bag == 1 and #loosened == 0)
trip(function()
	teleport()
	leftZone:Fire(player, 1, "other")
	player.CharacterRemoving:Fire()
	LeadService.bringHome(player)
	leftZone:Fire(player, 1, "barrier")
	closing[1]()
end)
home("everything at once: one animal")
trip(function()
	leftZone:Fire(player, 1, "barrier")
	teleport()
end)
home("the gate and then a teleport: one animal")
check("the gate still puts it in the bag", bag[1].placed == nil)
trip(function()
	teleport()
	later[1]()
end)
home("before the lasso was on: it doesn't come back")
for _, how in { "full", "breaks" } do
	barn = how
	trip(teleport)
	home("the barn " .. (if how == "full" then "is full" else "has an error") .. ": into the bag")
	check("and says so", string.find(told, "didn't fit in your barn, so it's in your inventory", 1, true) ~= nil)
end
barn, dataLoaded = "fits", false
trip(teleport)
check("no data to save it in: loose, not gone", #bag == 0 and #loosened == 1 and #removed == 0, told)
dataLoaded = true
trip(function()
	later[1] = coroutine.create(later[1])
	coroutine.resume(later[1])
	registered.LetGoAnimal(player)
end)
check("letting it go is still letting it go", #bag == 0 and #loosened == 1, told)
LeadService.bringHome(player)
check("nothing on the lasso: nothing happens", #bag == 0)

-------------------------------------------------------------------------------
-- bringIn: where in the barn
-------------------------------------------------------------------------------
local source = fs.readFile("src/server/Services/FarmAnimalService.luau")
local from = string.find(source, "type Newcomer", 1, true) :: number
local to = string.find(source, "-- After a change on the farm: a pen that was joined", 1, true) :: number
local farm: any, room, plot, model = {}, true, {}, true
local V = {}
V.__index = function(v, k)
	return if k == "Magnitude" then math.sqrt(v.X ^ 2 + v.Y ^ 2) else nil
end
local function vec(x, y): any
	return setmetatable({ X = x, Y = y }, V)
end
V.__add = function(a, b)
	return vec(a.X + b.X, a.Y + b.Y)
end
V.__sub = function(a, b)
	return vec(a.X - b.X, a.Y - b.Y)
end
V.__mul = function(a, k)
	return vec(a.X * k, a.Y * k)
end
V.__div = function(a, k)
	return vec(a.X / k, a.Y / k)
end
local random = Random and Random.new() or { NextNumber = function(_, a, b)
	return a + math.random() * (b - a)
end }
local bringIn = luau.load(string.sub(source, from, to - 1) .. "\nreturn bringIn", {
	debugName = "bringIn",
	environment = {
		rng = random,
		Vector2 = { new = vec },
		AnimalNav = { PADDING = 0 },
		plotOf = function()
			return plot
		end,
		farms = setmetatable({}, { __index = function()
			return farm
		end }),
		barnOf = function()
			return { at = 0, tier = 0 }
		end,
		bodyOf = function()
			return { side = 2, spine = 3 }
		end,
		homeOf = function(a)
			return a.p, 0, false
		end,
		refusalAt = function()
			return if room then nil else { error = "full" }
		end,
		BarnPen = { edges = function()
			return 0
		end, centre = function()
			return vec(0, 0)
		end, contains = function(_, _, x, y)
			return math.abs(x) < 20 and math.abs(y) < 20
		end },
		PenWalk = { bodyDistance = function(_, q)
			return 20 - math.max(math.abs(q.X), math.abs(q.Y)) - 3
		end },
		PlotService = { penAt = function() end },
		PlayerData = { markDirty = function() end },
		FarmAnimalService = { checkTroughs = function() end },
		putOut = function(_, _, rec)
			return if model then { rec = rec } else nil
		end,
		setPenned = function() end,
		live = function() end,
		seeNear = function() end,
		task = { spawn = function() end },
	},
})()
local clear, worst = 0, 0
for _ = 1, 300 do
	farm = { { alive = true, p = vec(0, 0), side = 2, spine = 3 } }
	local rec: any = {}
	assert(bringIn(player, rec))
	worst = math.max(worst, math.abs(rec.placed.x), math.abs(rec.placed.z))
	clear += if vec(rec.placed.x, rec.placed.z).Magnitude > 7 then 1 else 0
end
check("always inside the barn", worst <= 15, worst)
check("beside the animal that is there, not in it", clear >= 290, clear .. " of 300")
local rec: any = {}
room = false
check("no room: not placed", not bringIn(player, rec) and rec.placed == nil)
room, model = true, false
check("no model: not placed", not bringIn(player, rec) and rec.placed == nil)
model, plot = true, nil :: any
check("no farm: not placed", not bringIn(player, rec) and rec.placed == nil)
plot, rec.placed = {}, { x = 1 }
check("already out: left alone", not bringIn(player, rec) and rec.placed.x == 1)

if failed > 0 then
	error(failed .. " failed")
end
