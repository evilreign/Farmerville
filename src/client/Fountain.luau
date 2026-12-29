--!strict
-- Makes the water of the market's fountain move (assets/blender/fountain.py, server World/Fountain.luau).
--
-- Every stream is a ribbon of flowing water (a Beam along the arc that falling water really takes, with a picture that
-- runs along it) with drops falling along it, and foam and rings where it lands. Roblox moves all of it by itself, so
-- nothing is updated every frame. It only runs while the camera is near.
--
-- All places are in the model's own studs from the middle of the fountain's foot, so they fit whatever size it is placed at.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local UIArt = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("UIArt"))
local PhoneMode = require(script.Parent.PhoneMode)

local Fountain = {}

local TAG = "FV_Fountain" -- Fountain.TAG on the server
local NEAR, NEAR_PHONE = 220, 120 -- studs from the camera
local DROP = "rbxasset://textures/particles/smoke_main.dds" -- soft round dot
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local G = 30 -- gravity, studs a second squared

local WIDTH = 24.74 -- of the part "Basin" in the model
local BASIN, BIG_BOWL, SMALL_BOWL = 2.45, 9.72, 13.62 -- heights of the still water

-- Streams: `n` round the fountain, the first at `turn` degrees. They start at radius r and height z with a speed and a
-- slope in degrees (inwards when the speed is below 0) and fall to height `to`. w0 and w1 are their widths.
type Stream = { n: number, turn: number, r: number, z: number, speed: number, slope: number, to: number, w0: number, w1: number, foam: number, drops: number }
local STREAMS: { Stream } = {
	{ n = 16, turn = 11.25, r = 5.2, z = 9.86, speed = 2.4, slope = 10, to = BASIN, w0 = 0.6, w1 = 1.25, foam = 1, drops = 14 }, -- the big bowl spills over
	{ n = 16, turn = 11.25, r = 2.86, z = 13.72, speed = 1.8, slope = 10, to = BIG_BOWL, w0 = 0.36, w1 = 0.7, foam = 0.55, drops = 7 }, -- the small one
	{ n = 4, turn = 0, r = 3.75, z = 3.5, speed = 9.5, slope = 38, to = BASIN, w0 = 0.4, w1 = 0.7, foam = 0.9, drops = 14 }, -- the bulls
	{ n = 8, turn = 22.5, r = 9.55, z = 3.15, speed = -9.2, slope = 66, to = BASIN, w0 = 0.26, w1 = 0.6, foam = 0.7, drops = 14 }, -- from the piers
	{ n = 8, turn = 22.5, r = 0.62, z = 14.1, speed = 5.4, slope = 64, to = SMALL_BOWL, w0 = 0.16, w1 = 0.32, foam = 0.35, drops = 8 }, -- under the rooster
}

local WATER = ColorSequence.new(Color3.fromRGB(232, 248, 252), Color3.fromRGB(196, 232, 242))
local FOAM = ColorSequence.new(Color3.fromRGB(246, 253, 255))

type Rig = { model: Model, folder: Folder?, effects: { any }, near: boolean, conns: { RBXScriptConnection }, key: string? }
local rigs: { [Model]: Rig } = {}

local function seq(...: number): NumberSequence
	local values = { ... }
	local keys = {}
	for i, v in values do
		table.insert(keys, NumberSequenceKeypoint.new((i - 1) / (#values - 1), v))
	end
	return NumberSequence.new(keys)
end

-- When, where and how fast a stream lands. Its place is (radius, height).
function Fountain.landing(s: Stream): (number, number, Vector2, Vector2)
	local slope = math.rad(s.slope)
	local out, up = s.speed * math.cos(slope), math.abs(s.speed) * math.sin(slope)
	local time = (up + math.sqrt(up * up + 2 * G * (s.z - s.to))) / G
	return time, s.r + out * time, Vector2.new(out, up), Vector2.new(out, up - G * time)
end

local function clear(r: Rig)
	if r.folder then
		r.folder:Destroy()
		r.folder = nil
	end
	table.clear(r.effects)
end

local function build(r: Rig)
	local basin = r.model:FindFirstChild("Basin", true)
	-- (the old stone fountain has a Basin too, but no Mosaic)
	if not (basin and basin:IsA("BasePart") and r.model:FindFirstChild("Mosaic", true)) then
		clear(r)
		return
	end
	local s = basin.Size.X / WIDTH
	local centre = basin.Position - Vector3.yAxis * basin.Size.Y / 2
	local key = string.format("%.2f %.2f %.2f %.3f", centre.X, centre.Y, centre.Z, s)
	if r.key == key and r.folder and r.folder.Parent then
		return
	end
	clear(r)
	r.key = key

	local folder = Instance.new("Folder")
	folder.Name = "FountainWater"
	local host = Instance.new("Part")
	host.Name = "Host"
	host.Anchored = true
	host.CanCollide, host.CanQuery, host.CanTouch, host.CastShadow = false, false, false, false
	host.Transparency = 1
	host.Size = Vector3.one * 0.2
	host.CFrame = CFrame.new(centre)
	host.Parent = folder

	-- An attachment at `pos` with X along `x`; its Y is as near to `y` as it gets.
	local function attach(pos: Vector3, x: Vector3, y: Vector3): Attachment
		local a = Instance.new("Attachment")
		local side = x:Cross(y).Unit
		a.CFrame = CFrame.fromMatrix(pos * s, x.Unit, side:Cross(x).Unit)
		a.Parent = host
		return a
	end
	local function emitter(on: Attachment, props: { [string]: any })
		local e: any = Instance.new("ParticleEmitter")
		e.Texture, e.Color = DROP, WATER
		e.LightEmission, e.LightInfluence = 0.2, 0.8
		e.EmissionDirection = Enum.NormalId.Top
		for k, v in props do
			e[k] = v
		end
		e.Enabled = false
		e.Parent = on
		table.insert(r.effects, e)
	end

	local picture = UIArt.Water.Stream.id
	local quiet = PhoneMode.level() > 0
	for _, st in STREAMS do
		local time, landR, v0, v1 = Fountain.landing(st)
		-- Without its picture there is no ribbon, and the drops have to do it alone
		local rate = st.drops * (if picture == "" then 2.4 elseif quiet then 0.5 else 1)
		for i = 0, st.n - 1 do
			local ang = math.rad(st.turn + 360 / st.n * i)
			local out = Vector3.new(math.cos(ang), 0, math.sin(ang))
			local dir0, dir1 = out * v0.X + Vector3.yAxis * v0.Y, out * v1.X + Vector3.yAxis * v1.Y
			local across = Vector3.new(-out.Z, 0, out.X)
			local from, to = out * st.r + Vector3.yAxis * st.z, out * landR + Vector3.yAxis * st.to
			if picture ~= "" then
				local beam = Instance.new("Beam")
				beam.Attachment0, beam.Attachment1 = attach(from, dir0, across), attach(to, dir1, across)
				-- a parabola as a cubic curve
				beam.CurveSize0, beam.CurveSize1 = dir0.Magnitude * time / 3 * s, dir1.Magnitude * time / 3 * s
				beam.Width0, beam.Width1 = st.w0 * s, st.w1 * s
				beam.FaceCamera = true
				beam.Segments = if quiet then 8 else 14
				beam.Texture = "rbxassetid://" .. picture
				beam.TextureMode = Enum.TextureMode.Wrap
				beam.TextureLength = 3 * s
				beam.TextureSpeed = 2.4 + (i % 3) * 0.2
				beam.Color = WATER
				beam.Transparency = seq(0.15, 0.05, 0.1, 0.3)
				beam.LightEmission, beam.LightInfluence = 0.15, 0.85
				beam.Enabled = false
				beam.Parent = host
				table.insert(r.effects, beam)
			end
			emitter(attach(from, across, dir0), {
				Name = "Drops",
				Orientation = Enum.ParticleOrientation.VelocityParallel,
				Size = seq(st.w0 * 0.55 * s, st.w1 * 0.4 * s),
				Squash = NumberSequence.new(-1.6), -- negative stretches along the path
				Transparency = seq(0.4, 0.2, 0.25, 0.4, 1),
				Lifetime = NumberRange.new(time * 0.95, time * 1.02),
				Rate = rate,
				Speed = NumberRange.new(dir0.Magnitude * 0.94 * s, dir0.Magnitude * 1.06 * s),
				SpreadAngle = Vector2.new(4, 4),
				Acceleration = Vector3.new(0, -G * s, 0),
			})
			local at = attach(to + Vector3.yAxis * 0.04, across, Vector3.yAxis)
			emitter(at, {
				Name = "Foam",
				Color = FOAM,
				Size = seq(0.3 * s * st.foam, 0.75 * s * st.foam),
				Transparency = seq(0.3, 0.55, 1),
				Lifetime = NumberRange.new(0.3, 0.55),
				Rate = if quiet then 6 else 13,
				Speed = NumberRange.new(1.5 * s * st.foam, 4 * s * st.foam),
				SpreadAngle = Vector2.new(38, 38),
				Acceleration = Vector3.new(0, -G * 0.6 * s, 0),
				Rotation = NumberRange.new(0, 360),
			})
			if st.foam >= 0.5 then
				emitter(at, {
					Name = "Ring",
					Color = FOAM,
					Orientation = Enum.ParticleOrientation.VelocityPerpendicular,
					Size = seq(0.4 * s, 2.4 * s * st.foam),
					Transparency = seq(0.6, 1),
					Lifetime = NumberRange.new(0.9, 1.4),
					Rate = 1.6,
					Speed = NumberRange.new(0.01, 0.01),
					Rotation = NumberRange.new(0, 360),
				})
			end
		end
	end
	if not quiet then
		-- fine spray over the basin, and a glint now and then on the gold
		for i = 0, 3 do
			local out = Vector3.new(math.cos(i * math.pi / 2), 0, math.sin(i * math.pi / 2))
			emitter(attach(out * 6.4 + Vector3.yAxis * 2.8, Vector3.xAxis, Vector3.yAxis), {
				Name = "Mist",
				Color = FOAM,
				Size = seq(1.4 * s, 4 * s),
				Transparency = seq(1, 0.88, 0.93, 1),
				Lifetime = NumberRange.new(2, 3.5),
				Rate = 2.5,
				Speed = NumberRange.new(0.4 * s, 1.1 * s),
				SpreadAngle = Vector2.new(60, 60),
				Rotation = NumberRange.new(0, 360),
			})
		end
		for _, high in { 17.6, 19.4 } do
			emitter(attach(Vector3.yAxis * high, Vector3.xAxis, Vector3.yAxis), {
				Name = "Glint",
				Texture = SPARKLE,
				Color = ColorSequence.new(Color3.fromRGB(255, 232, 150)),
				LightEmission = 1,
				LightInfluence = 0,
				Size = seq(0, 0.7 * s, 0),
				Lifetime = NumberRange.new(0.5, 0.9),
				Rate = 1.5,
				Speed = NumberRange.new(1 * s, 3 * s),
				SpreadAngle = Vector2.new(180, 180),
				Drag = 3,
			})
		end
	end

	folder.Parent = workspace
	r.folder = folder
	for _, e in r.effects do
		e.Enabled = r.near
	end
	r.model:SetAttribute("FountainEffects", #r.effects) -- for checking in a play test
end

local function rig(model: Model)
	if rigs[model] then
		return
	end
	local r: Rig = { model = model, effects = {}, near = false, conns = {} }
	rigs[model] = r
	build(r)
	-- The model streams in piece by piece: look again a moment after parts come in.
	local pending = false
	table.insert(r.conns, model.DescendantAdded:Connect(function(d)
		if not d:IsA("BasePart") or pending then
			return
		end
		pending = true
		task.delay(0.5, function()
			pending = false
			if rigs[model] == r and model.Parent then
				build(r)
			end
		end)
	end))
end

local function unrig(model: Model)
	local r = rigs[model]
	if r then
		for _, c in r.conns do
			c:Disconnect()
		end
		clear(r)
		rigs[model] = nil
	end
end

local function setNear(r: Rig, near: boolean)
	if r.near == near then
		return
	end
	r.near = near
	for _, e in r.effects do
		e.Enabled = near
	end
end

function Fountain.start()
	for _, m in CollectionService:GetTagged(TAG) do
		if m:IsA("Model") then
			rig(m)
		end
	end
	CollectionService:GetInstanceAddedSignal(TAG):Connect(function(m)
		if m:IsA("Model") then
			task.defer(rig, m)
		end
	end)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(function(m)
		unrig(m :: Model)
	end)
	local acc = 1
	RunService.Heartbeat:Connect(function(dt)
		acc += dt
		if acc < 0.5 then
			return
		end
		acc = 0
		local camera = workspace.CurrentCamera
		if not camera then
			return
		end
		local reach = if PhoneMode.level() > 0 then NEAR_PHONE else NEAR
		for model, r in rigs do
			if not model.Parent then
				unrig(model)
			else
				setNear(r, (model:GetPivot().Position - camera.CFrame.Position).Magnitude < reach)
			end
		end
	end)
end

return Fountain
