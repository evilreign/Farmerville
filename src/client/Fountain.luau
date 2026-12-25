--!strict
-- Makes the market fountain's water flow (owner's request, round 2).
--
-- The old curved water sheets (WaterFall_<k>_<i>) flashed because the whole
-- sheet changed colour and transparency at once. They are hidden now, and the
-- falling water is made of droplets that really move: each tier spills over
-- its lip, falls under gravity along its own arc, and lands in the bowl below
-- with a splash and spreading rings on the surface. The four little jets on
-- the finial spout up and arc into the top bowl.
--
-- Everything is particles placed once, so nothing is updated every frame. The
-- emitters only run while the camera is near, and Roblox thins them on lower
-- graphics settings.
--
-- The positions come from the fountain's design in assets/blender/market.py
-- (P_fountain), in Blender units, scaled by the size of the "Fountain" stone
-- part, so they fit whatever size the fountain was placed at.

local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local Fountain = {}

local TAG = "FV_Fountain" -- Market.FOUNTAIN_TAG on the server
local NEAR = 190 -- studs from the camera
local DROP = "rbxasset://textures/particles/smoke_main.dds" -- soft round dot
local G = 30 -- gravity in Blender units a second squared

-- The design (Blender units, z up from the bottom of the plinth).
local STONE_WIDTH = 20.0 -- the "Fountain" stone part: plinth step 10 across the radius
local STONE_BOTTOM = 0.3 -- ... and it starts on top of the lower step
local BASIN_WATER = 1.95
local LOWER_WATER, LOWER_LIP_R, LOWER_LIP_Z = 5.22, 4.05, 5.3
local UPPER_WATER, UPPER_LIP_R, UPPER_LIP_Z = 7.67, 2.12, 7.7
local JET_R, JET_Z = 0.16, 9.05

type Rig = { model: Model, folder: Folder?, emitters: { ParticleEmitter }, near: boolean, conns: { RBXScriptConnection }, key: string? }
local rigs: { [Model]: Rig } = {}

local WATER = ColorSequence.new(Color3.fromRGB(232, 248, 252), Color3.fromRGB(196, 232, 242))
local FOAM = ColorSequence.new(Color3.fromRGB(246, 253, 255))

local function emitter(parent: Attachment, props: { [string]: any }): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Texture = DROP
	e.Color = WATER
	e.LightEmission = 0.2
	e.LightInfluence = 0.75
	e.Rotation = NumberRange.new(0, 0)
	e.EmissionDirection = Enum.NormalId.Top
	e.Enabled = false
	for k, v in props do
		(e :: any)[k] = v
	end
	e.Parent = parent
	return e
end

-- An attachment at `pos` whose up axis (the emitters' Top) points along `dir`.
local function attach(host: BasePart, pos: Vector3, dir: Vector3): Attachment
	local up = dir.Unit
	local side = if math.abs(up.Y) > 0.95 then Vector3.xAxis else up:Cross(Vector3.yAxis).Unit
	local a = Instance.new("Attachment")
	a.WorldCFrame = CFrame.fromMatrix(pos, side, up)
	a.Parent = host
	return a
end

local function clear(r: Rig)
	if r.folder then
		r.folder:Destroy()
		r.folder = nil
	end
	table.clear(r.emitters)
end

-- Hides the old curved sheets on this computer.
local function hideSheets(model: Model)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and string.match(d.Name, "^WaterFall_%d+_%d+$") then
			d.LocalTransparencyModifier = 1
			d.Transparency = 1
		end
	end
end

local function build(r: Rig)
	local model = r.model
	hideSheets(model)
	local stone: BasePart? = nil
	for _, d in model:GetDescendants() do
		if d.Name == "Fountain" and d:IsA("BasePart") then
			stone = d
			break
		end
	end
	if not stone then
		clear(r)
		return
	end
	local s = stone.Size.X / STONE_WIDTH
	local base = stone.Position.Y - stone.Size.Y / 2 - STONE_BOTTOM * s
	local centre = Vector3.new(stone.Position.X, base, stone.Position.Z)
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
	host.CanCollide = false
	host.CanQuery = false
	host.CanTouch = false
	host.CastShadow = false
	host.Transparency = 1
	host.Size = Vector3.one * 0.2
	host.CFrame = CFrame.new(centre)
	host.Parent = folder

	local g = G * s
	local function at(r_: number, z: number, ang: number): Vector3
		return centre + Vector3.new(math.cos(ang) * r_ * s, z * s, math.sin(ang) * r_ * s)
	end
	local function outward(ang: number): Vector3
		return Vector3.new(math.cos(ang), 0, math.sin(ang))
	end
	local function fallTime(dz: number, vy: number): number
		-- time to fall dz (Blender units) when starting up at vy
		return (vy + math.sqrt(vy * vy + 2 * G * dz)) / G
	end

	-- A tier spilling over a lip all the way round: a curtain of streaks that
	-- stretch along their path as they fall.
	local function curtain(lipR: number, lipZ: number, waterZ: number, n: number, speed: number, rate: number, size: number)
		local life = fallTime(lipZ - waterZ, 0)
		for i = 0, n - 1 do
			local ang = (i + 0.5) / n * 2 * math.pi
			local a = attach(host, at(lipR, lipZ, ang), outward(ang) - Vector3.yAxis * 0.25)
			table.insert(r.emitters, emitter(a, {
				Name = "Fall",
				Orientation = Enum.ParticleOrientation.VelocityParallel,
				Size = NumberSequence.new(size * s, size * 1.15 * s),
				Squash = NumberSequence.new(-1.6), -- negative stretches along the path
				Transparency = NumberSequence.new({
					NumberSequenceKeypoint.new(0, 0.35),
					NumberSequenceKeypoint.new(0.15, 0.12),
					NumberSequenceKeypoint.new(0.7, 0.22),
					NumberSequenceKeypoint.new(0.92, 0.7),
					NumberSequenceKeypoint.new(1, 1),
				}),
				Lifetime = NumberRange.new(life * 0.97, life * 1.02),
				Rate = rate,
				Speed = NumberRange.new(speed * 0.85 * s, speed * 1.1 * s),
				SpreadAngle = Vector2.new(5, 5),
				Acceleration = Vector3.new(0, -g, 0),
			}))
		end
		return lipR + speed * life
	end

	-- Droplets thrown up and rings spreading where a tier lands. `phase`
	-- (in steps of 1/n of a turn) lines the spots up under the streams.
	local function landing(r_: number, waterZ: number, n: number, strength: number, phase: number)
		for i = 0, n - 1 do
			local ang = (i + phase) / n * 2 * math.pi
			local a = attach(host, at(r_, waterZ + 0.04, ang), Vector3.yAxis)
			table.insert(r.emitters, emitter(a, {
				Name = "Splash",
				Color = FOAM,
				Orientation = Enum.ParticleOrientation.FacingCamera,
				Size = NumberSequence.new(0.22 * s * strength, 0.5 * s * strength),
				Transparency = NumberSequence.new(0.35, 1),
				Lifetime = NumberRange.new(0.25, 0.45),
				Rate = 10 * strength,
				Speed = NumberRange.new(1.2 * s * strength, 2.6 * s * strength),
				SpreadAngle = Vector2.new(35, 35),
				Acceleration = Vector3.new(0, -g * 0.8, 0),
				Drag = 1,
				Rotation = NumberRange.new(0, 360),
			}))
			table.insert(r.emitters, emitter(a, {
				Name = "Ripple",
				Color = FOAM,
				Orientation = Enum.ParticleOrientation.VelocityPerpendicular,
				Size = NumberSequence.new(0.25 * s, 1.5 * s * strength),
				Transparency = NumberSequence.new({
					NumberSequenceKeypoint.new(0, 0.55),
					NumberSequenceKeypoint.new(1, 1),
				}),
				Lifetime = NumberRange.new(0.8, 1.2),
				Rate = 1.6 * strength,
				Speed = NumberRange.new(0.01, 0.01),
				SpreadAngle = Vector2.new(0, 0),
				Rotation = NumberRange.new(0, 360),
			}))
		end
	end

	-- Tier 1: the lower bowl spills into the basin.
	local land1 = curtain(LOWER_LIP_R, LOWER_LIP_Z, BASIN_WATER, 30, 2.6, 26, 0.34)
	landing(land1, BASIN_WATER, 15, 1.0, 0.25) -- under every other one of the 30 streams
	-- Tier 2: the upper bowl spills into the lower bowl.
	local land2 = curtain(UPPER_LIP_R, UPPER_LIP_Z, LOWER_WATER, 18, 1.8, 22, 0.26)
	landing(land2, LOWER_WATER, 9, 0.7, 0.25) -- every other one of the 18
	-- Tier 3: four jets from the finial arc up and into the upper bowl.
	do
		local speed, elev = 4.6, math.rad(58)
		local vx, vy = speed * math.cos(elev), speed * math.sin(elev)
		local life = fallTime(JET_Z - UPPER_WATER, vy)
		for j = 0, 3 do
			local ang = j * math.pi / 2 + math.pi / 4
			local dir = outward(ang) * math.cos(elev) + Vector3.yAxis * math.sin(elev)
			local a = attach(host, at(JET_R, JET_Z, ang), dir)
			table.insert(r.emitters, emitter(a, {
				Name = "Jet",
				Orientation = Enum.ParticleOrientation.VelocityParallel,
				Size = NumberSequence.new(0.2 * s, 0.24 * s),
				Squash = NumberSequence.new(-1.4),
				Transparency = NumberSequence.new({
					NumberSequenceKeypoint.new(0, 0.2),
					NumberSequenceKeypoint.new(0.7, 0.25),
					NumberSequenceKeypoint.new(0.92, 0.7),
					NumberSequenceKeypoint.new(1, 1),
				}),
				Lifetime = NumberRange.new(life * 0.97, life * 1.02),
				Rate = 34,
				Speed = NumberRange.new(speed * 0.97 * s, speed * 1.03 * s),
				SpreadAngle = Vector2.new(2, 2),
				Acceleration = Vector3.new(0, -g, 0),
			}))
		end
		landing(JET_R + vx * life, UPPER_WATER, 4, 0.45, 0.5) -- under each jet
	end

	folder.Parent = workspace
	r.folder = folder
	for _, e in r.emitters do
		e.Enabled = r.near
	end
	-- For checking in a play test.
	model:SetAttribute("FountainEmitters", #r.emitters)
end

local function rig(model: Model)
	if rigs[model] then
		return
	end
	local r: Rig = { model = model, emitters = {}, near = false, conns = {} }
	rigs[model] = r
	build(r)
	-- The model streams in piece by piece: build again (and hide any sheet
	-- that just arrived) a moment after parts come in.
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
	for _, e in r.emitters do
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
		for model, r in rigs do
			if not model.Parent then
				unrig(model)
			else
				setNear(r, (model:GetPivot().Position - camera.CFrame.Position).Magnitude < NEAR)
			end
		end
	end)
end

return Fountain
