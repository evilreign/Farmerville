-- The time of day (src/shared/DayCycle.luau, src/client/DayNight.luau, and the light in the cave).
--   lune run tests/day_cycle/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end
local function near(a: number, b: number): boolean
	return math.abs(a - b) < 1e-3
end

local serverTime = 0
local clouds = { Cover = 0.5, Color = roblox.Color3.fromRGB(255, 250, 242) }
local terrain = { FindFirstChildOfClass = function()
	return clouds
end }
local workspace: any = {
	GetServerTimeNow = function()
		return serverTime
	end,
	FindFirstChildOfClass = function()
		return terrain
	end,
}
local DayCycle = luau.load(fs.readFile("src/shared/DayCycle.luau"), { environment = { workspace = workspace } })()

print("-- the numbers")
check("the day lasts 30 minutes, the night 10", DayCycle.DAY == 1800 and DayCycle.NIGHT == 600)
check("sunrise, noon, sunset, midnight", near(DayCycle.clock(0), 6) and near(DayCycle.clock(900), 12) and near(DayCycle.clock(1800), 18) and near(DayCycle.clock(2100), 0))
check("the sun never jumps", (function()
	for s = 0, DayCycle.LENGTH do
		local step = (DayCycle.clock(s + 1) - DayCycle.clock(s)) % 24
		if step <= 0 or step > 0.05 then
			return false
		end
	end
	return true
end)())
local night, glow = DayCycle.sky(12)
check("noon is all day", night == 0 and glow == 0)
night, glow = DayCycle.sky(0)
check("midnight is all night", night == 1 and glow == 0)
night, glow = DayCycle.sky(18)
check("sunset glows", glow > 0.8 and night > 0.3 and night < 1, glow)

print("-- the morning bonus")
check("three minutes from sunrise, twice as fast", DayCycle.pace(0) == 2 and DayCycle.pace(179.9) == 2 and DayCycle.pace(180) == 1 and DayCycle.pace(2399) == 1 and DayCycle.morningLeft(12) == 168)
check("nothing left to grow takes no time", DayCycle.growTime(0, 0) == 0 and DayCycle.growTime(-5, 0) == 0)
check("all in the morning", near(DayCycle.growTime(80, 0), 40))
check("partly in the morning", near(DayCycle.growTime(480, 0), 300))
check("into the next morning", near(DayCycle.growTime(180, 2300), 140))
check("how much grows is that the other way around", (function()
	for _, start in { 0, 90, 179, 180, 1500, 2380 } do
		if not near(DayCycle.grown(DayCycle.growTime(1410, start), start), 1410) then
			return false
		end
	end
	return DayCycle.grown(0, 90) == 0
end)())
check("as long as growing second by second", (function()
	for _, start in { 0, 90, 179, 180, 1500, 2380 } do
		local grown, seconds = 0, 0
		while grown < 1410 do
			grown += DayCycle.pace(start + seconds)
			seconds += 1
		end
		if math.abs(seconds - DayCycle.growTime(1410, start)) > 1 then
			return false
		end
	end
	return true
end)())

print("-- on the screen")
local rgb = roblox.Color3.fromRGB
local air = { Density = 0.28, Color = rgb(206, 222, 238), Decay = rgb(176, 190, 214), Glare = 0.15, Haze = 1.35 }
local sky: any = { SunAngularSize = 12, MoonAngularSize = 9 }
local color = { TintColor = rgb(255, 250, 240) }
local lighting: any = {
	Brightness = 2.6,
	ExposureCompensation = 0.15,
	Ambient = rgb(96, 100, 112),
	OutdoorAmbient = rgb(150, 158, 176),
	ColorShift_Top = rgb(255, 240, 214),
}
function lighting.FindFirstChild(_, name)
	return ({ Atmosphere = air, ColorCorrection = color } :: any)[name]
end
-- The sun straight ahead of the camera or behind it, and the moon the other way.
local ahead = false
local camera = { CFrame = { Position = roblox.Vector3.zero }, ViewportSize = { X = 800, Y = 400 }, WorldToViewportPoint = function(_, p)
	return { X = 400, Y = 200, Z = p.Z }
end }
workspace.CurrentCamera = camera
function lighting.GetSunDirection()
	return roblox.Vector3.new(0, 0.1, if ahead then 1 else -1)
end
function lighting.GetMoonDirection()
	return roblox.Vector3.new(0, -1, 1)
end
function lighting.FindFirstChildOfClass()
	return sky
end
local lamp: any = { Brightness = 1.4, attributes = { NightBrightness = 0.6 } }
function lamp.IsA()
	return true
end
function lamp.GetAttribute(self, name)
	return self.attributes[name]
end
function lamp.SetAttribute(self, name, value)
	self.attributes[name] = value
end
local phoneLevel = 0
local cave = { on = false, left = nil :: any }
local beat: any
local services: any = {
	Lighting = lighting,
	ReplicatedStorage = { Shared = { Config = { UIArt = "UIArt" } }, WaitForChild = function()
		return { WaitForChild = function()
			return "DayCycle"
		end }
	end },
	RunService = { Heartbeat = { Connect = function(_, f)
		beat = f
	end } },
	CollectionService = {
		GetTagged = function()
			return { lamp }
		end,
		GetInstanceAddedSignal = function()
			return { Connect = function() end }
		end,
	},
}
local modules: any = {
	DayCycle = DayCycle,
	UIArt = { Sky = { Sun = { id = "11" }, Moon = { id = "" } } },
	PhoneMode = { level = function()
		return phoneLevel
	end },
	World2Light = {
		isOn = function()
			return cave.on
		end,
		Left = { Connect = function(_, f)
			cave.left = f
		end },
	},
}
luau.load(fs.readFile("src/client/DayNight.luau"), {
	environment = {
		workspace = workspace,
		Color3 = roblox.Color3,
		typeof = function(v)
			return if type(v) == "userdata" then "Color3" else type(v)
		end,
		script = { Parent = { PhoneMode = "PhoneMode", World2Light = "World2Light" } },
		game = { GetService = function(_, name)
			return services[name]
		end },
		require = function(name)
			return modules[name]
		end,
	},
})().start()

check("a picture that is uploaded hangs in the sky, one that is not leaves Roblox's own", sky.SunTextureId == "rbxassetid://11" and sky.MoonTextureId == nil and sky.MoonAngularSize == 9)

local function at(seconds: number)
	serverTime = 1e9 - 1e9 % DayCycle.LENGTH + seconds
	beat(1)
end
at(900)
check("noon looks as it always did", lighting.ClockTime == 12 and lighting.Brightness == 2.6 and air.Haze == 1.35 and clouds.Cover == 0.5 and lamp.Brightness == 1.4)
at(2100)
check("midnight is dark and blue, and the golden lamp is softer", lighting.ClockTime == 0 and lighting.OutdoorAmbient.B > lighting.OutdoorAmbient.R and air.Haze == 0.7 and near(lamp.Brightness, 0.6))
cave.on = true
lighting.Brightness, air.Haze = 1.1, 0
at(2110)
check("the cave keeps its own light", lighting.Brightness == 1.1 and air.Haze == 0 and near(lighting.ExposureCompensation, 0.15))
cave.on = false
lighting.Brightness = 2.6 -- what the cave puts back
cave.left()
check("and outside it is night again at once", near(lighting.ExposureCompensation, 0.75) and lighting.OutdoorAmbient.B > lighting.OutdoorAmbient.R)
at(DayCycle.LENGTH + 900)
check("the next noon is the same as the first", lighting.Brightness == 2.6 and air.Haze == 1.35 and near(lamp.Brightness, 1.4))

phoneLevel = 1
at(DayCycle.LENGTH + 900) -- a second later on the same clock: no step of the sun yet
local steps, both, most, clock = 0, 0, 0, lighting.ClockTime
local function looks(): { any }
	return { lighting.OutdoorAmbient, air.Haze, color.TintColor, clouds.Cover }
end
local before = looks()
for i = 1, 60 * 60 do -- a minute round sunset, at 60 frames a second
	serverTime = 1e9 - 1e9 % DayCycle.LENGTH + DayCycle.LENGTH + 1760 + i / 60
	beat(1 / 60)
	local moved, changed, now = lighting.ClockTime ~= clock, 0, looks()
	for n, value in now do
		changed += if value ~= before[n] then 1 else 0
	end
	if i > 60 then
		steps += if moved then 1 else 0
		both += if moved and changed > 0 then 1 else 0
		most = math.max(most, changed)
	end
	clock, before = lighting.ClockTime, now
end
check("on a phone the shadows move every 5 seconds while the sun is out of sight", steps >= 11 and steps <= 12)
check("and the colours go one at a time, never along with the sun", both == 0 and most == 1)
local function count(seconds: number): (number, number)
	local n, largest, last = 0, 0, lighting.ClockTime
	for i = 1, seconds * 60 do
		serverTime += 1 / 60
		beat(1 / 60)
		if lighting.ClockTime ~= last then
			n += 1
			largest = if i > 60 then math.max(largest, (lighting.ClockTime - last) % 24 * 15) else largest
			last = lighting.ClockTime
		end
	end
	return n / seconds, largest
end
at(DayCycle.LENGTH * 2 + 600)
ahead = true
local often, degrees = count(20)
check("it glides on a phone while you look at it", often > 4 and often < 7 and degrees < 0.1, `{often} a second, {degrees} degrees`)
phoneLevel = 0
often = count(20)
check("and on a computer", often > 25, often)
ahead = false
often = count(20)
check("where it takes far fewer steps out of sight too", often > 3 and often < 5, often)
phoneLevel = 1
for _ = 1, 8 do
	at(DayCycle.LENGTH * 2 + 2100)
end
check("it ends up as dark as on a computer", lighting.ClockTime == 0 and near(lighting.ExposureCompensation, 0.75) and air.Haze == 0.7 and near(clouds.Cover, 0.4) and near(lamp.Brightness, 0.6))

if failed > 0 then
	print(failed .. " failed")
	process.exit(1)
end
