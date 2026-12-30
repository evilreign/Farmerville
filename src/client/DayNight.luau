--!strict
-- Day and night above ground: moves the sun and the moon, and colours the light, the air and
-- the clouds to match. By day everything is as default.project.json sets it.
-- In the cave World2Light has the say over light and air. Meanwhile only the clock goes on.
--   DayNight.start()   once
--   DayNight.TAG       a light with this tag has the brightness of its attribute NightBrightness at night
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local DayCycle = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("DayCycle"))
local UIArt = require(ReplicatedStorage.Shared.Config.UIArt)
local PhoneMode = require(script.Parent.PhoneMode)
local World2Light = require(script.Parent.World2Light)

local DayNight = {}

DayNight.TAG = "NightLight" -- set by Shared/Models/DecorFx

-- Seconds between two steps of the sun. Roblox draws all shadows again at each one, and can't move
-- the sun without them. So it only glides while you have it or the moon on your screen, in steps too
-- small to see. The rest of the time only the shadows show that it moves, and those can wait.
local STEP, UNSEEN_STEP = 1 / 30, 1 / 4
local PHONE_STEP, PHONE_UNSEEN_STEP = 1 / 6, 5
local EDGE = 0.25 -- of the screen's height: so close to the edge counts as on it, for the glow round the sun
local LOOK_EVERY = 0.2 -- the colours change too slowly to need more
-- A phone colours one of these at a time, and never in the frame in which the sun moves.
local PHONE_LOOK_EVERY = 0.25
local TURNS = { "Lighting", "Atmosphere", "ColorCorrection", "Clouds" }

local rgb = Color3.fromRGB
type Props = { [string]: any }

-- A bright, blue moonlit night: everything easy to see, on a phone in daylight too. ExposureCompensation
-- and the two ambient colours do the most for that.
local NIGHT: { [string]: Props } = {
	Lighting = {
		Brightness = 2.6,
		ExposureCompensation = 0.75,
		Ambient = rgb(100, 110, 146),
		OutdoorAmbient = rgb(138, 152, 200),
		ColorShift_Top = rgb(150, 176, 255),
	},
	Atmosphere = { Density = 0.25, Color = rgb(118, 138, 188), Decay = rgb(62, 76, 124), Glare = 0, Haze = 0.7 },
	ColorCorrection = { TintColor = rgb(226, 234, 255) },
	Clouds = { Cover = 0.4, Color = rgb(150, 162, 204) },
}
-- Sunrise and sunset, laid over the mix of day and night.
local GLOW: { [string]: Props } = {
	Lighting = { ColorShift_Top = rgb(255, 190, 120) },
	Atmosphere = { Color = rgb(255, 206, 168), Decay = rgb(255, 150, 92), Glare = 0.45, Haze = 1.9 },
	ColorCorrection = { TintColor = rgb(255, 232, 208) },
	Clouds = { Color = rgb(255, 208, 178) },
}
-- What World2Light doesn't set: in the cave it stays as by day, which the cave's look was made with.
local NOT_THE_CAVES = { "ExposureCompensation", "ColorShift_Top" }

local function mix(a: any, b: any, share: number): any
	return if typeof(a) == "Color3" then a:Lerp(b, share) else a + (b - a) * share
end

local function find(name: string): Instance?
	if name == "Lighting" then
		return Lighting
	elseif name == "Clouds" then
		local terrain = workspace:FindFirstChildOfClass("Terrain")
		return terrain and terrain:FindFirstChildOfClass("Clouds")
	end
	return Lighting:FindFirstChild(name)
end

-- Is the sun or the moon on the screen? Behind a tree or a roof counts as well.
local function inSight(): boolean
	local camera = workspace.CurrentCamera
	if not camera then
		return false
	end
	local from, screen = camera.CFrame.Position, camera.ViewportSize
	local edge = screen.Y * EDGE
	for _, way in { Lighting:GetSunDirection(), Lighting:GetMoonDirection() } do
		if way.Y > -0.2 then -- not under the ground
			local at = camera:WorldToViewportPoint(from + way * 1000)
			if at.Z > 0 and at.X > -edge and at.X < screen.X + edge and at.Y > -edge and at.Y < screen.Y + edge then
				return true
			end
		end
	end
	return false
end

local SUN_SIZE, MOON_SIZE = 24, 18 -- degrees across, with the glow round them

local function hangSunAndMoon()
	local sky = Lighting:FindFirstChildOfClass("Sky")
	if not sky then
		return
	end
	local sun, moon = UIArt.Sky.Sun.id, UIArt.Sky.Moon.id
	if sun ~= "" then
		sky.SunTextureId, sky.SunAngularSize = "rbxassetid://" .. sun, SUN_SIZE
	end
	if moon ~= "" then
		sky.MoonTextureId, sky.MoonAngularSize = "rbxassetid://" .. moon, MOON_SIZE
	end
end

local started = false

function DayNight.start()
	if started then
		return
	end
	started = true
	hangSunAndMoon()

	local day: { [string]: Props } = {} -- as it was before the first change
	local night, glow = 0, 0

	local function applyLook(only: string?)
		local cave = World2Light.isOn()
		for name, dark in NIGHT do
			if only and name ~= only then
				continue
			end
			local inst: any = find(name)
			if not inst then
				continue
			end
			local bright = day[name]
			if not bright then
				if cave then
					continue -- these are the cave's now
				end
				bright = {}
				for prop in dark do
					bright[prop] = inst[prop]
				end
				day[name] = bright
			end
			if cave then
				if name == "Lighting" then
					for _, prop in NOT_THE_CAVES do
						inst[prop] = bright[prop]
					end
				end
				continue
			end
			for prop, value in dark do
				local now = mix(bright[prop], value, night)
				local warm = GLOW[name][prop]
				inst[prop] = if warm ~= nil then mix(now, warm, glow) else now
			end
		end
	end

	local function applyLight(light: Instance)
		local dark = light:GetAttribute("NightBrightness")
		if not (light:IsA("Light") and type(dark) == "number") then
			return
		end
		local bright = light:GetAttribute("DayBrightness")
		if type(bright) ~= "number" then
			bright = light.Brightness
			light:SetAttribute("DayBrightness", bright)
		end
		light.Brightness = mix(bright, dark, night)
	end

	local lightsAt = -1
	-- only: nil for everything at once
	local function look(clock: number, only: string?)
		night, glow = DayCycle.sky(clock)
		applyLook(only)
		if math.abs(night - lightsAt) > 0.02 or (night ~= lightsAt and (night == 0 or night == 1)) then
			lightsAt = night
			for _, light in CollectionService:GetTagged(DayNight.TAG) do
				applyLight(light)
			end
		end
	end

	-- On the way out the cave puts back the light from when you went in.
	World2Light.Left:Connect(function()
		applyLook()
	end)
	CollectionService:GetInstanceAddedSignal(DayNight.TAG):Connect(applyLight)

	local sinceStep, sinceLook, turn = math.huge, math.huge, 0
	RunService.Heartbeat:Connect(function(dt: number)
		sinceStep += dt
		sinceLook += dt
		local phone = PhoneMode.level() > 0
		-- Long enough for a step that is only taken when you see it, or for any?
		if sinceStep >= (if phone then PHONE_UNSEEN_STEP else UNSEEN_STEP) or (sinceStep >= (if phone then PHONE_STEP else STEP) and inSight()) then
			sinceStep = 0
			Lighting.ClockTime = DayCycle.clock(DayCycle.now())
			if phone then
				return
			end
		end
		if sinceLook < (if phone then PHONE_LOOK_EVERY else LOOK_EVERY) then
			return
		end
		-- The first time everything, or it would start with a mix of day and night.
		local only = if phone and sinceLook < math.huge then TURNS[turn % #TURNS + 1] else nil
		sinceLook = 0
		turn += 1
		look(DayCycle.clock(DayCycle.now()), only)
	end)
end

return DayNight
