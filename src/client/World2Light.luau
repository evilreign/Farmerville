--!strict
-- Light and air in World 2, the cave. Under rock there is no sky, so while this player's
-- camera is in the cave their own Lighting changes: an even light without sun shadows (the
-- rock overhead would leave everything black), and haze in the colour of the zone. It
-- fades from zone to zone, and goes back to the light of the farm outside (DayNight.luau). A dark shell round the
-- whole cave hides the sky where the rock hasn't come in or isn't drawn yet.
--   World2Light.start()
--   World2Light.isOn() -> boolean   is the cave's light on now?
--   World2Light.Left                a signal: the light from outside was just put back
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Layout = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("World2Layout"))

local Signal = require(script.Parent.Signal)
local SunShadows = require(script.Parent.SunShadows)

local World2Light = {}

World2Light.Left = Signal.new()
local on = false

function World2Light.isOn(): boolean
	return on
end

local FADE = 120 -- studs on each side of a gate
-- Longer ones, by the zone behind the gate: studs before it, studs after it.
local FADES: { [number]: { before: number, after: number } } = {
	[2] = { before = 200, after = 180 },
	[3] = { before = 150, after = 250 }, -- halfway in the hole of the Breakthrough's wall, 62 studs in
}
local LOOK_EVERY = 0.1
local SHELL_GAP, SHELL_TOP, SHELL_BOTTOM = 12, 230, -40 -- studs outside the rock; highest and lowest point
local SHELL_SHADE = 0.4 -- of the haze's colour
local LONGEST = 2000 -- Roblox makes no part longer than 2048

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
	local function across(from: Look, to: Look, gate: number, top: number): Look?
		local fade = FADES[gate] or { before = FADE, after = FADE }
		local along = (top + fade.before - z) / (fade.before + fade.after)
		return if along > 0 and along < 1 then mix(from, to, along) else nil
	end
	if before then
		local look = across(before, here, zone.id, zone.top)
		if look then
			return look
		end
	end
	if after then
		local look = across(here, after, zone.id + 1, zone.bottom)
		if look then
			return look
		end
	end
	return here
end

local function buildShell(): Folder
	local folder = Instance.new("Folder")
	folder.Name = "CaveShell"
	local out = Layout.EDGE_WIDTH + SHELL_GAP
	local x = Layout.VALLEY_HALF_WIDTH + out
	local z0, z1 = Layout.VALLEY_END_Z - out, Layout.HUB_RADIUS + out
	local function wall(from: Vector3, to: Vector3)
		local part = Instance.new("Part")
		part.Anchored = true
		part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
		part.Material = Enum.Material.SmoothPlastic
		part.Color = Color3.fromRGB(52, 46, 50)
		part.Size = to - from + Vector3.one
		part.CFrame = CFrame.new(Layout.toWorld(0, 0, 0) + (from + to) / 2)
		part.Parent = folder
	end
	for _, z in { z0, z1 } do
		wall(Vector3.new(-x, SHELL_BOTTOM, z), Vector3.new(x, SHELL_TOP, z))
	end
	local pieces = math.ceil((z1 - z0) / LONGEST)
	for i = 1, pieces do
		local a, b = z0 + (z1 - z0) * (i - 1) / pieces, z0 + (z1 - z0) * i / pieces
		for _, side in { -x, x } do
			wall(Vector3.new(side, SHELL_BOTTOM, a), Vector3.new(side, SHELL_TOP, b))
		end
		for _, y in { SHELL_BOTTOM, SHELL_TOP } do
			wall(Vector3.new(-x, y, a), Vector3.new(x, y, b))
		end
	end
	return folder
end

function World2Light.start()
	local shell: Folder? = nil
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
		if inside then
			-- Before anything else: this can't wait for what the server sends.
			shell = shell or buildShell();
			(shell :: Folder).Parent = workspace
		elseif shell then
			shell.Parent = nil
		end
		if not inside then
			if saved then
				for _, entry in saved do
					set(entry.inst, entry.props)
				end
				saved = nil
				on = false
				SunShadows.cave(false)
				World2Light.Left:Fire()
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
			on = true
			SunShadows.cave(true)
			keep(Lighting, { "Ambient", "OutdoorAmbient", "Brightness", "EnvironmentDiffuseScale", "EnvironmentSpecularScale" })
			keep(air, { "Density", "Color", "Decay", "Haze", "Glare" })
			keep(color, { "TintColor" })
			keep(rays, { "Intensity" })
			set(Lighting, { Brightness = 1.1, EnvironmentDiffuseScale = 0.25, EnvironmentSpecularScale = 0.25 })
			set(rays, { Intensity = 0 })
		end
		local look = lookAt(looks, Layout.toLocal((camera :: Camera).CFrame.Position).Z)
		set(Lighting, { Ambient = look.ambient, OutdoorAmbient = look.ambient })
		for _, part in (shell :: Folder):GetChildren() do
			(part :: BasePart).Color = Color3.new():Lerp(look.haze, SHELL_SHADE)
		end
		set(air, { Density = look.density, Color = look.haze, Decay = look.haze, Haze = 0, Glare = 0 })
		set(color, { TintColor = look.tint })
	end)
end

return World2Light
