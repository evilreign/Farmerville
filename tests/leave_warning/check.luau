-- When leaving asks first, and when it doesn't (src/client/UI/LeaveWarning.luau, and Reset
-- Character in src/client/World1.luau).
--   lune run tests/leave_warning/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local attributes, watching, busy = {} :: any, {} :: any, false
local asked: any, closed, shown = nil, 0, nil
local humanoid = { Health = 100 }
local player = {
	Character = { FindFirstChildOfClass = function()
		return humanoid
	end },
	GetAttribute = function(_, name)
		return attributes[name]
	end,
	GetAttributeChangedSignal = function(_, name)
		return { Connect = function(_, f)
			watching[name] = f
		end }
	end,
}
local onReset, core, coreReady, step
local function anything(): any
	return setmetatable({}, { __index = function()
		return anything()
	end, __call = function()
		return anything()
	end })
end
local modules: any = {
	AreYouSure = { ask = function(question)
		asked = question
		return { close = function()
			closed += 1
		end, maid = { give = function() end } }
	end },
	Notifications = { show = function(text)
		shown = text
	end },
	Controller = { isBusy = function()
		return busy
	end },
	Context = { player = player },
	OpenZones = { label = function(zone)
		return "zone " .. zone
	end },
	-- World 1 has tickets, World 2 doesn't yet.
	Valleys = { of = function(who)
		local zone = who:GetAttribute("World1Zone")
		return if zone then { world = if zone > 9 then 2 else 1, before = if zone > 9 then 9 else 0, gate = if zone > 9 then "Mine Gate" else "Meadow Gate" } else nil
	end, hasTickets = function(valley)
		return valley.world == 1
	end },
}
local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, key)
		if key == "WaitForChild" then
			return function(_, child)
				return node(child)
			end
		end
		return node(key)
	end })
end
local function run(path: string): any
	return luau.load(fs.readFile(path), {
		debugName = path,
		environment = {
			script = node("script"),
			require = function(at)
				return modules[at.name] or anything()
			end,
			game = { GetService = function(_, name)
				if name == "StarterGui" then
					return { SetCore = function(_, _, value)
						assert(coreReady, "not registered yet")
						core = value
					end }
				end
				return if name == "ReplicatedStorage" then node(name) else { GetTagged = function()
					return {}
				end, GetInstanceAddedSignal = function()
					return { Connect = function() end }
				end, GetInstanceRemovedSignal = function()
					return { Connect = function() end }
				end, RenderStepped = { Connect = function() end }, Heartbeat = { Connect = function() end } }
			end },
			Instance = { new = function()
				return { Event = { Connect = function(_, f)
					onReset = f
				end } }
			end },
			Random = { new = function()
				return { NextNumber = function()
					return 1
				end }
			end },
			task = { wait = function()
				coroutine.yield()
			end, spawn = function(f, ...)
				local thread = coroutine.create(f)
				local ok, err = coroutine.resume(thread, ...)
				assert(ok, err)
				step = step or {}
				table.insert(step, thread)
			end },
		},
	})()
end

local LeaveWarning = run("src/client/UI/LeaveWarning.luau")
modules.LeaveWarning = LeaveWarning
local function leave(zone: number?, animal: string?): (boolean, any)
	attributes.World1Zone, attributes.LeadingAnimal = zone, animal
	asked, shown = nil, nil
	local left = false
	LeaveWarning.check(function()
		left = true
	end)
	return left, asked
end

for _, zone in { -1, 0 } do
	local left, question = leave(if zone < 0 then nil else zone)
	check(if zone < 0 then "outside World 1: straight away" else "in the hub: straight away", left and question == nil)
end
local left, question = leave(1)
check("in Zone 1: asks, about one ticket", not left and question.warning == "If you leave now, your ticket is wasted.", question.last)
left, question = leave(3)
check("in Zone 3: asks, about all of them", not left and question.warning == "If you leave now, your tickets are wasted.", question.last)
check("Stay is the green button", question.noIsGreen == true)
check("Leave anyway is the red button", question.yesIsRed == true)
local gone = false
LeaveWarning.check(function()
	gone = true
end)
check("Stay does nothing", asked.no == nil and not gone)
asked.yes()
check("Leave anyway leaves", gone)
closed = 0
watching.World1Zone()
watching.LeadingAnimal()
check("the question closes when it no longer fits", closed == 2)
left, question = leave(2, "Cow")
check("with an animal: the question about the animal", not left and question.warning == "Your Cow is yours! It goes home to your farm." and question.last == "Your tickets are used up.", question.last)
left, question = leave(10)
check("in World 2, which has no tickets: straight away", left and question == nil)
left, question = leave(10, "Skunk")
check("with an animal there: asks, and says nothing of tickets", not left and question.last == "" and string.find(question.detail, "Mine Gate") ~= nil, question.detail)
busy = true
left, question = leave(2)
check("in a chase: finish it first", not left and question == nil and shown == "Finish the chase first!")
busy = false

local World1 = run("src/client/World1.luau")
attributes = { World1Zone = 0 }
World1.start(player)
local reset = step[#step]
for _, thread in step do -- the loop that listens to Reset Character is the one that sets it
	coreReady, core, attributes.World1Zone = true, nil, 1
	coroutine.resume(thread)
	if core ~= nil then
		reset = thread
		break
	end
end
check("in a zone: Reset Character is ours", type(core) == "table")
asked = nil
onReset()
check("reset asks first", asked ~= nil and humanoid.Health == 100)
asked.yes()
check("and then resets", humanoid.Health == 0)
humanoid.Health, busy = 100, true
onReset()
check("in a chase it resets at once", humanoid.Health == 0)
attributes.World1Zone = 0
coreReady = false
coroutine.resume(reset)
check("a menu that isn't ready doesn't break it", type(core) == "table" and coroutine.status(reset) == "suspended")
coreReady = true
coroutine.resume(reset)
check("back in the hub: Roblox's own again", core == true)

if failed > 0 then
	error(failed .. " failed")
end
