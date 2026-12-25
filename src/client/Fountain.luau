--!strict
-- Makes the market fountain's water flow (owner's request), cheaply:
--   * each tier's falling curtains are cut into bands (WaterFall_<k>_<i>,
--     top to bottom, made in assets/blender/market.py); a lighter band runs
--     down them, which reads as running water
--   * a ring of small splashes where each tier lands
--   * the still water slowly shimmers
-- All of it runs only while the camera is near the fountain, at 20 updates
-- a second, and touches a few dozen properties.

local CollectionService = game:GetService("CollectionService")
local RunService = game:GetService("RunService")

local Fountain = {}

local TAG = "FV_Fountain" -- Market.FOUNTAIN_TAG on the server
local NEAR = 170 -- studs from the camera
local STEP = 1 / 20
local FLOW = 1.2 -- bands a second running down a stream
local BASE, SWING = 0.42, 0.36 -- transparency of a fall: middle and how far it moves (0.06 to 0.78)
local SPLASH_TEXTURE = "rbxasset://textures/particles/smoke_main.dds"

type Stream = { tier: number, parts: { BasePart }, emitters: { ParticleEmitter }, color: Color3 }
type Rig = { model: Model, streams: { Stream }, still: { BasePart }, stillColor: { [BasePart]: Color3 }, near: boolean, conns: { RBXScriptConnection } }
local rigs: { [Model]: Rig } = {}

-- Droplets thrown up round the bottom band of a tier: the emitter sits on
-- that band and uses its outline (a ring of curtains), so they come up all
-- the way round.
local function splash(band: BasePart): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Name = "Splash"
	e.Texture = SPLASH_TEXTURE
	e.Shape = Enum.ParticleEmitterShape.Cylinder
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface
	e.ShapeInOut = Enum.ParticleEmitterShapeInOut.Outward
	e.Color = ColorSequence.new(Color3.fromRGB(226, 246, 250), Color3.fromRGB(176, 226, 236))
	e.LightEmission = 0.35
	e.LightInfluence = 0.6
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.4), NumberSequenceKeypoint.new(1, 1.1) })
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(1, 1) })
	e.Lifetime = NumberRange.new(0.4, 0.75)
	e.Rate = math.clamp(band.Size.X * 2.4, 8, 32)
	e.Speed = NumberRange.new(2, 4)
	e.SpreadAngle = Vector2.new(30, 30)
	e.EmissionDirection = Enum.NormalId.Top
	e.Acceleration = Vector3.new(0, -16, 0)
	e.Drag = 1
	e.Rotation = NumberRange.new(0, 360)
	e.RotSpeed = NumberRange.new(-40, 40)
	e.Enabled = false
	e.Parent = band
	return e
end

-- Parts can reach this computer after the tagged model does (the model
-- streams in piece by piece), so the rig is rebuilt whenever water parts
-- arrive or leave, a moment after the last one.
local function build(model: Model)
	local old = rigs[model]
	if old then
		for _, s in old.streams do
			for _, e in s.emitters do
				e:Destroy()
			end
		end
	end
	local byStream: { [number]: { { i: number, part: BasePart } } } = {}
	local still: { BasePart } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			local k, i = string.match(d.Name, "^WaterFall_(%d+)_(%d+)$")
			if k and i then
				local list = byStream[tonumber(k) :: number] or {}
				byStream[tonumber(k) :: number] = list
				table.insert(list, { i = tonumber(i) :: number, part = d })
			elseif d.Name == "Water" then
				table.insert(still, d)
			end
		end
	end
	local streams: { Stream } = {}
	for k, list in byStream do
		table.sort(list, function(a, b)
			return a.i < b.i
		end)
		local parts = {}
		for _, e in list do
			table.insert(parts, e.part)
		end
		local emitters = { splash(parts[#parts]) }
		table.insert(streams, { tier = k, parts = parts, emitters = emitters, color = parts[1].Color })
	end
	local stillColor = {}
	for _, p in still do
		stillColor[p] = if old and old.stillColor[p] then old.stillColor[p] else p.Color
	end
	local r: Rig = { model = model, streams = streams, still = still, stillColor = stillColor, near = false, conns = if old then old.conns else {} }
	rigs[model] = r
	-- For checking in a play test: how many tiers were found on this computer.
	model:SetAttribute("FountainTiers", #streams)
end

local function isWater(d: Instance): boolean
	return d:IsA("BasePart") and (d.Name == "Water" or string.match(d.Name, "^WaterFall_%d+_%d+$") ~= nil)
end

local function rig(model: Model)
	if rigs[model] then
		return
	end
	build(model)
	local r = rigs[model] :: Rig
	local pending = false
	local function soon(d: Instance)
		if not isWater(d) or pending then
			return
		end
		pending = true
		task.delay(0.5, function()
			pending = false
			if rigs[model] and model.Parent then
				build(model)
			end
		end)
	end
	table.insert(r.conns, model.DescendantAdded:Connect(soon))
	table.insert(r.conns, model.DescendantRemoving:Connect(soon))
end

local function unrig(model: Model)
	local r = rigs[model]
	if r then
		for _, c in r.conns do
			c:Disconnect()
		end
		rigs[model] = nil
	end
end

local function setNear(r: Rig, near: boolean)
	if r.near == near then
		return
	end
	r.near = near
	for _, s in r.streams do
		for _, e in s.emitters do
			e.Enabled = near
		end
		if not near then
			for _, p in s.parts do
				p.Transparency = BASE
				p.Color = s.color
			end
		end
	end
end

local FOAM = Color3.fromRGB(240, 252, 255)

local function animate(r: Rig, t: number)
	for _, s in r.streams do
		local n = #s.parts
		for i, p in s.parts do
			-- A bright, nearly opaque band of foam running down the curtain;
			-- each tier a little out of step.
			local wave = math.sin((t * FLOW - i / n * 1.6 + s.tier * 0.37) * 2 * math.pi)
			local crest = math.max(wave, 0) ^ 2
			p.Transparency = BASE + SWING * wave
			p.Color = s.color:Lerp(FOAM, 0.75 * crest)
		end
	end
	local glint = 0.5 + 0.5 * math.sin(t * 1.3)
	for _, p in r.still do
		local c = r.stillColor[p]
		p.Color = c:Lerp(FOAM, 0.25 * glint)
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
	local acc, checkAcc = 0, 1
	RunService.Heartbeat:Connect(function(dt)
		acc += dt
		checkAcc += dt
		if acc < STEP then
			return
		end
		acc = 0
		local camera = workspace.CurrentCamera
		local check = checkAcc >= 0.5
		if check then
			checkAcc = 0
		end
		local t = os.clock()
		for model, r in rigs do
			if not model.Parent then
				unrig(model)
			else
				if check and camera then
					setNear(r, (model:GetPivot().Position - camera.CFrame.Position).Magnitude < NEAR)
				end
				if r.near then
					animate(r, t)
				end
			end
		end
	end)
end

return Fountain
