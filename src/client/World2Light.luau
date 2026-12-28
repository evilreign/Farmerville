--!strict
-- Light and air in World 2, the cave. Under rock there is no sky, so while this player's
-- camera is in the cave their own Lighting changes: an even light without sun shadows (the
-- rock overhead would leave everything black), and haze in the colour of the zone. It
-- fades from zone to zone, and goes back to the farm's daylight outside.
--   World2Light.start()
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Layout = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("World2Layout"))

local World2Light = {}

local FADE = 120 -- studs on each side of a gate
local LOOK_EVERY = 0.1

type Look = { ambient: Color3, haze: Color3, density: number, tint: Color3 }

-- What the server's zone modules asked for (World2.writeLooks).
local function readLooks(): { Look }?
	local world = workspace:FindFirstChild("World")
	local cave = world and world:FindFirstChild("World2")
	local marks = cave and cave:FindFirstChild("Looks")
	if not marks then
		return nil
	end
	local looks = {}
	for i in Layout.ZONES do
		local mark = marks:FindFirstChild("Zone" .. i)
		if not (mark and mark:GetAttribute("Tint")) then
			return nil
		end
		looks[i] = {
			ambient = mark:GetAttribute("Ambient") :: Color3,
			haze = mark:GetAttribute("Haze") :: Color3,
			density = mark:GetAttribute("Density") :: number,
			tint = mark:GetAttribute("Tint") :: Color3,
		}
	end
	return looks
end

local function mix(a: Look, b: Look, along: number): Look
	local t = along * along * (3 - 2 * along) -- begins and ends softly
	return {
		ambient = a.ambient:Lerp(b.ambient, t),
		haze = a.haze:Lerp(b.haze, t),
		density = a.density + (b.density - a.density) * t,
		tint = a.tint:Lerp(b.tint, t),
	}
end

local function lookAt(looks: { Look }, z: number): Look
	local zone = Layout.zoneOfZ(z)
	local here = looks[zone.id]
	local before, after = looks[zone.id - 1], looks[zone.id + 1]
	if before and zone.top - z < FADE then
		return mix(before, here, 0.5 + 0.5 * math.max(zone.top - z, 0) / FADE)
	elseif after and z - zone.bottom < FADE then
		return mix(after, here, 0.5 + 0.5 * math.max(z - zone.bottom, 0) / FADE)
	end
	return here
end

function World2Light.start()
	local saved: { { inst: Instance, props: { [string]: any } } }? = nil
	local looks: { Look }? = nil

	local function set(inst: Instance?, props: { [string]: any })
		if inst then
			for name, value in props do
				(inst :: any)[name] = value
			end
		end
	end
	local function keep(inst: Instance?, names: { string })
		if inst and saved then
			local props = {}
			for _, name in names do
				props[name] = (inst :: any)[name]
			end
			table.insert(saved, { inst = inst, props = props })
		end
	end

	local since = 0
	RunService.Heartbeat:Connect(function(dt: number)
		since += dt
		if since < LOOK_EVERY then
			return
		end
		since = 0
		local camera = workspace.CurrentCamera
		local inside = camera ~= nil and Layout.contains(camera.CFrame.Position)
		if not inside then
			if saved then
				for _, entry in saved do
					set(entry.inst, entry.props)
				end
				saved = nil
			end
			return
		end
		looks = looks or readLooks()
		if not looks then
			return
		end
		local air = Lighting:FindFirstChildOfClass("Atmosphere")
		local color = Lighting:FindFirstChild("ColorCorrection")
		local rays = Lighting:FindFirstChild("SunRays")
		if not saved then
			saved = {}
			keep(Lighting, { "Ambient", "OutdoorAmbient", "Brightness", "GlobalShadows", "EnvironmentDiffuseScale", "EnvironmentSpecularScale" })
			keep(air, { "Density", "Color", "Decay", "Haze", "Glare" })
			keep(color, { "TintColor" })
			keep(rays, { "Intensity" })
			set(Lighting, { Brightness = 1.1, GlobalShadows = false, EnvironmentDiffuseScale = 0.25, EnvironmentSpecularScale = 0.25 })
			set(rays, { Intensity = 0 })
		end
		local look = lookAt(looks, Layout.toLocal((camera :: Camera).CFrame.Position).Z)
		set(Lighting, { Ambient = look.ambient, OutdoorAmbient = look.ambient })
		set(air, { Density = look.density, Color = look.haze, Decay = look.haze, Haze = 0, Glare = 0 })
		set(color, { TintColor = look.tint })
	end)
end

return World2Light
