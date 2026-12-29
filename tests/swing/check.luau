-- The golden maple's swing: that it moves like a pendulum, and that getting on and off works.
--   lune run tests/swing/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function run(path: string, environment: any?): any
	local env = environment or {}
	env.Vector3, env.Color3, env.CFrame, env.Enum = roblox.Vector3, roblox.Color3, roblox.CFrame, roblox.Enum
	return luau.load(fs.readFile(path), { debugName = path, injectGlobals = true, environment = env })()
end

-- The clip
local keys = run("src/shared/Clips/Decor.luau").clips.Garden_Maple_Idle.keys
local at, linear = {}, true
for _, key in keys do
	local pose = key.poses.MapleSwing
	if pose then
		table.insert(at, { t = key.t, x = pose[1] })
		linear = linear and pose[7] == 0
	end
end
local high, off, last = 0, 0, at[#at]
local period = 10 / 3
for _, k in at do
	high = math.max(high, math.abs(k.x))
	off = math.max(off, math.abs(k.x - 10 * math.sin(2 * math.pi * k.t / period)))
end
check("it swings 10 degrees to each side", math.abs(high - 10) < 0.01, high)
check("as a sine: fast at the bottom, no stop at the top", linear and off < 0.05, off)
check("it goes round without a jump", at[1].x == 0 and last.x == 0 and math.abs(last.t / period - math.round(last.t / period)) < 1e-6)

local rig = run("src/shared/Config/DecorRigs.luau").deco_golden_maple
local rope = -rig.seat[2].Y
local real = 2 * math.pi * math.sqrt(rope * 0.28 / 9.81)
check("its time fits the length of its ropes", math.abs(period - real) < 0.15, string.format("%.2f s, a real one %.2f s", period, real))

-- Getting out of it, with pretend seats
local Sitting = run("src/shared/Util/Sitting.luau")
local function pretendSeat()
	local seat: any = { joints = {} }
	local function joint(name: string)
		local one: any = { Name = name }
		function one:IsA(class)
			return class == "Weld"
		end
		function one:Destroy()
			table.remove(seat.joints, table.find(seat.joints, one) :: number)
		end
		table.insert(seat.joints, one)
	end
	joint("Weld") -- what holds the seat on the swing
	joint("SeatWeld")
	function seat:GetChildren()
		return table.clone(seat.joints)
	end
	function seat:IsA(class)
		return class == "Seat"
	end
	return seat
end
local seat = pretendSeat()
local who: any = { SeatPart = seat, Sit = true }
Sitting.standUp(who)
check("standing up lets go of the seat at once, and the seat stays on the swing", who.Sit == false and #seat.joints == 1 and seat.joints[1].Name == "Weld")
seat = pretendSeat()
who = { SeatPart = seat, Sit = true }
seat.Occupant = who
Sitting.clear({ GetDescendants = function()
	return { seat }
end })
check("a tree that is moved lets go of whoever sits there", who.Sit == false and #seat.joints == 1)
local fine = pcall(Sitting.standUp, { Sit = true })
check("somebody without a seat can stand up too", fine)

-- Who may sit: the real SwingService
local busy, rides, guest = {}, {}, {}
local modules: any = {
	BarnGate = { RIVAL_TAG = "rival" },
	DecorRig = { SEAT_TAG = "seat" },
	Config = { BUSY_ATTRIBUTE = "InMinigame" },
	RideService = {
		animalOf = function(p)
			return rides[p]
		end,
		isGuest = function(p)
			return guest[p] == true
		end,
	},
}
local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, key)
		return node(key)
	end })
end
local Service = run("src/server/Services/SwingService.luau", {
	script = node("script"),
	game = { GetService = function(_, name)
		return node(name)
	end },
	require = function(what)
		return modules[what.name]
	end,
	os = os,
})
local function player(change: { [string]: any }?): any
	local humanoid: any = { Health = 100, Sit = false, PlatformStand = false }
	for k, v in change or {} do
		humanoid[k] = v
	end
	local p: any = { humanoid = humanoid }
	p.Character = { FindFirstChildOfClass = function()
		return humanoid
	end }
	function p:GetAttribute()
		return busy[p]
	end
	return p
end
local function sits(p: any, occupant: any?): boolean
	local sat = nil
	Service.sit(p, { Occupant = occupant, Sit = function(_, humanoid)
		sat = humanoid
	end } :: any)
	return sat == p.humanoid
end
check("a player can sit", sits(player()))
check("not where somebody sits", not sits(player(), {}))
check("not while flying, dead or sitting", not sits(player({ PlatformStand = true })) and not sits(player({ Health = 0 })) and not sits(player({ Sit = true })))
local a, b, c = player(), player(), player()
busy[a], rides[b], guest[c] = true, {}, true
check("not during a minigame, riding, or behind a rider", not sits(a) and not sits(b) and not sits(c))

-- Its gold light: the real settings, on pretend instances
local fx = run("src/shared/Models/DecorFx/Garden.luau", {
	NumberSequence = roblox.NumberSequence, NumberSequenceKeypoint = roblox.NumberSequenceKeypoint, NumberRange = roblox.NumberRange, ColorSequence = roblox.ColorSequence,
}).deco_golden_maple
local lamps, wrong = 0, nil
for _, one in fx do
	for _, class in { "PointLight", "ParticleEmitter" } do
		if one[class] then
			lamps += if class == "PointLight" then 1 else 0
			local inst: any = roblox.Instance.new(class :: any)
			for name, value in one[class] do
				local fine2, why = pcall(function()
					inst[name] = value
				end)
				wrong = wrong or (if fine2 then nil else name .. ": " .. tostring(why))
			end
		end
	end
	wrong = wrong or (if one.on == "Body" then nil else "on " .. tostring(one.on))
end
check("the gold light has only real settings, and two lamps at most", wrong == nil and lamps == 2, wrong)

if failed > 0 then
	error(failed .. " failed")
end
