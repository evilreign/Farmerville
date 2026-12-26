--!strict
-- 3D effects of the chase cinematic, western style: hoof dust, dirt and grass
-- clods, foot puffs, dust explosions (bolt, launch, grab, land, fail), wind
-- grit flying past the camera at speed, blowing dust rolling across the
-- standoff, sun-lit dust motes hanging in the air, a tumbleweed (local parts)
-- bouncing between the player and the animal, restrained warm sparks on a
-- Perfect hit, and the dust churned up while the player hangs on.
--
-- Everything lives in one Folder (workspace.ChaseFX). Emitters are created
-- once and reused: bursts move an invisible anchor part and call Emit(n).
-- Particle textures are built-in rbxasset ones. Per-creature look comes from
-- scene.profile.cinematic.dustColor and scene.animalSize.

local Types = require(script.Parent.Parent.Types)
local Util = require(script.Parent.Util)

local World = {}

local TEX = {
	smoke = "rbxasset://textures/particles/smoke_main.dds",
	sparkle = "rbxasset://textures/particles/sparkles_main.dds",
}

local COLORS = {
	ember = Color3.fromRGB(255, 196, 110),
	emberDeep = Color3.fromRGB(240, 120, 40),
	glint = Color3.fromRGB(255, 240, 210),
	dirt = Color3.fromRGB(104, 76, 46),
	grass = Color3.fromRGB(128, 136, 64), -- sun-dried
	sand = Color3.fromRGB(214, 176, 124),
	mote = Color3.fromRGB(255, 222, 168),
	weed = Color3.fromRGB(150, 118, 74),
	weedDark = Color3.fromRGB(104, 78, 46),
}

local TUNING = {
	hoofDustRate = 70, -- particles/s at full chase speed
	hoofClodRate = 16,
	fullSpeed = 26, -- studs/s that counts as "full speed" for rates
	gritRate = 45, -- wind grit streaks/s at full intensity
	gritDistance = 24, -- studs in front of the camera the grit spawns
	moteRate = 14,
	blowRate = 34, -- blowing dust puffs/s at full wind
	churnRate = 40, -- finale dust churn at full progress
	dustLightInfluence = 0.85,
	tumbleweed = { radius = 1.8, seconds = 4.0, delay = 5.2, hops = 4, hopHeight = 1.3, twigs = 34, thick = 0.17 }, -- delay: it crosses between them halfway through the hip shot (Config.INTRO.wide .. bolt, about 7.2 s in), the one shot that shows the gap
}

export type World = {
	folder: Folder,
	setSpeedIntensity: (x: number) -> (),
	setWind: (amount: number) -> (),
	windDirection: () -> Vector3,
	setMotes: (amount: number) -> (),
	tumbleweed: () -> (),
	tumbleweedBehind: (from: Vector3, to: Vector3, seconds: number) -> (),
	setWeedHidden: (on: boolean) -> (),
	bolt: () -> (),
	launch: () -> (),
	footstep: (side: string) -> (),
	hit: (perfect: boolean) -> (),
	dash: () -> (),
	miss: () -> (),
	finaleStart: () -> (),
	grab: () -> (),
	land: () -> (),
	press: (count: number, presses: number) -> (),
	success: () -> (),
	lassoTight: () -> (),
	impact: () -> (),
	fail: () -> (),
	update: (dt: number, phase: Types.Phase, phaseTime: number, camCF: CFrame) -> (),
	destroy: () -> (),
}

type EmitterSpec = {
	texture: string,
	color: ColorSequence,
	size: NumberSequence,
	transparency: NumberSequence,
	lifetime: NumberRange,
	speed: NumberRange,
	spread: Vector2,
	direction: Enum.NormalId?,
	accel: Vector3?,
	drag: number?,
	rotation: NumberRange?,
	rotSpeed: NumberRange?,
	lightEmission: number?,
	lightInfluence: number?,
	brightness: number?,
	squash: NumberSequence?,
	orientation: Enum.ParticleOrientation?,
	zOffset: number?,
}

local function anchorPart(parent: Instance, name: string, size: Vector3): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Transparency = 1
	p.Size = size
	p.Parent = parent
	return p
end

local function makeEmitter(parent: Instance, name: string, spec: EmitterSpec): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Name = name
	e.Texture = spec.texture
	e.Color = spec.color
	e.Size = spec.size
	e.Transparency = spec.transparency
	e.Lifetime = spec.lifetime
	e.Speed = spec.speed
	e.SpreadAngle = spec.spread
	e.EmissionDirection = spec.direction or Enum.NormalId.Top
	e.Acceleration = spec.accel or Vector3.zero
	e.Drag = spec.drag or 0
	e.Rotation = spec.rotation or NumberRange.new(0, 360)
	e.RotSpeed = spec.rotSpeed or NumberRange.new(0)
	e.LightEmission = spec.lightEmission or 0
	e.LightInfluence = spec.lightInfluence or 1
	e.Brightness = spec.brightness or 1
	if spec.squash then
		e.Squash = spec.squash
	end
	e.Orientation = spec.orientation or Enum.ParticleOrientation.FacingCamera
	e.ZOffset = spec.zOffset or 0
	e.Rate = 0
	e.Enabled = true -- Rate 0 = silent; bursts use Emit()
	e.Parent = parent
	return e
end

local function attachment(parent: Instance, name: string, cf: CFrame): Attachment
	local a = Instance.new("Attachment")
	a.Name = name
	a.CFrame = cf
	a.Parent = parent
	return a
end

local function groundOffset(scene: Types.Scene): number
	local h = scene.humanoid
	local legs = if h.RigType == Enum.HumanoidRigType.R6 then 2 else h.HipHeight
	return legs + scene.root.Size.Y * 0.5
end

function World.new(scene: Types.Scene, tasks: Util.Tasks): World
	local folder = Instance.new("Folder")
	folder.Name = "ChaseFX"
	folder.Parent = workspace

	local profile = scene.profile.cinematic
	local size = scene.animalSize
	local animalH = math.max(size.Y, 1)
	local animalL = math.max(size.Z, 1)
	local animalW = math.max(size.X, 0.5)
	local dustScale = math.clamp(animalH / 5, 0.5, 1.8)
	local dust = profile.dustColor:Lerp(COLORS.sand, 0.3)
	local dustDark = dust:Lerp(COLORS.dirt, 0.4)
	local emitters: { ParticleEmitter } = {}
	local rng = scene.rng

	local function emitter(parent: Instance, name: string, spec: EmitterSpec): ParticleEmitter
		local e = makeEmitter(parent, name, spec)
		table.insert(emitters, e)
		return e
	end

	local function dustSpec(sz: { number }, life: NumberRange, speed: NumberRange, spread: Vector2): EmitterSpec
		return {
			texture = TEX.smoke,
			color = Util.colorSeq(dust, dustDark),
			size = Util.numSeq({ { 0, sz[1] }, { 0.35, sz[2] }, { 1, sz[3] } }),
			transparency = Util.numSeq({ { 0, 0.55 }, { 0.12, 0.22 }, { 0.7, 0.5 }, { 1, 1 } }),
			lightInfluence = TUNING.dustLightInfluence,
			lifetime = life,
			speed = speed,
			spread = spread,
			drag = 2.5,
			accel = Vector3.new(0, 1.2, 0),
			rotSpeed = NumberRange.new(-25, 25),
		}
	end

	-- Hooves ------------------------------------------------------------------
	local hoofPart = anchorPart(folder, "Hooves", Vector3.new(animalW * 0.8, 0.3, animalL * 0.6))
	local hoofDust = emitter(hoofPart, "Dust", (function()
		local s = dustSpec({ 1.1 * dustScale, 2.8 * dustScale, 4.4 * dustScale }, NumberRange.new(1, 2), NumberRange.new(2, 6), Vector2.new(45, 25))
		s.direction = Enum.NormalId.Back
		s.accel = Vector3.new(0, 1.4, 0)
		s.drag = 2.4
		return s
	end)())
	hoofDust.Shape = Enum.ParticleEmitterShape.Box
	hoofDust.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume

	local clodAtt = attachment(hoofPart, "Clods", CFrame.Angles(math.rad(42), 0, 0)) -- Top tilted backward
	local function clodSpec(color: Color3, sz: number): EmitterSpec
		return {
			texture = TEX.smoke,
			color = Util.colorSeq(color),
			size = Util.numSeq({ { 0, sz }, { 1, sz * 0.6 } }),
			transparency = Util.numSeq({ { 0, 0 }, { 0.8, 0 }, { 1, 1 } }),
			lifetime = NumberRange.new(0.45, 0.8),
			speed = NumberRange.new(9, 17),
			spread = Vector2.new(30, 35),
			accel = Vector3.new(0, -60, 0),
			drag = 0.6,
			rotSpeed = NumberRange.new(-300, 300),
			lightInfluence = 1,
		}
	end
	local hoofClods = emitter(clodAtt, "Dirt", clodSpec(COLORS.dirt, 0.32 * dustScale))
	local hoofGrass = emitter(clodAtt, "Grass", clodSpec(COLORS.grass, 0.22 * dustScale))

	-- Player feet -------------------------------------------------------------
	local footPart = anchorPart(folder, "Feet", Vector3.new(0.6, 0.2, 0.6))
	local footDust = emitter(footPart, "Puff", (function()
		local s = dustSpec({ 0.7, 1.9, 2.7 }, NumberRange.new(0.5, 0.95), NumberRange.new(1.5, 4), Vector2.new(70, 70))
		s.drag = 3
		return s
	end)())
	local footClods = emitter(attachment(footPart, "Kick", CFrame.Angles(math.rad(40), 0, 0)), "Clods", clodSpec(COLORS.dirt, 0.2))

	-- Dust explosions ------------------------------------------------------------
	local burstPart = anchorPart(folder, "Burst", Vector3.new(1, 0.2, 1))
	local ringEmitters: { ParticleEmitter } = {}
	local RING_DIRS = 12
	for i = 1, RING_DIRS do
		local a = attachment(burstPart, "Ring" .. i, CFrame.Angles(0, (i / RING_DIRS) * math.pi * 2, 0) * CFrame.Angles(math.rad(5), 0, 0))
		local s = dustSpec({ 1.1 * dustScale, 3.2 * dustScale, 4.6 * dustScale }, NumberRange.new(0.7, 1.4), NumberRange.new(14, 24), Vector2.new(14, 6))
		s.direction = Enum.NormalId.Front
		s.drag = 4.5
		s.accel = Vector3.new(0, 1.5, 0)
		table.insert(ringEmitters, emitter(a, "Ring", s))
	end
	local burstCloud = emitter(burstPart, "Cloud", (function()
		local s = dustSpec({ 2 * dustScale, 5.5 * dustScale, 8 * dustScale }, NumberRange.new(1.4, 2.6), NumberRange.new(3, 9), Vector2.new(80, 80))
		s.accel = Vector3.new(0, 1, 0)
		return s
	end)())
	-- Tall plume that shoots up on the big hits (grab, land).
	local burstPlume = emitter(burstPart, "Plume", (function()
		local s = dustSpec({ 1.5 * dustScale, 4 * dustScale, 6.5 * dustScale }, NumberRange.new(1, 1.8), NumberRange.new(10, 18), Vector2.new(22, 22))
		s.drag = 3.5
		s.accel = Vector3.new(0, -1, 0)
		return s
	end)())
	local burstClodAtt = attachment(burstPart, "Clods", CFrame.new())
	local burstClods = emitter(burstClodAtt, "Clods", (function()
		local s = clodSpec(COLORS.dirt, 0.34 * dustScale)
		s.spread = Vector2.new(55, 55)
		s.speed = NumberRange.new(12, 22)
		return s
	end)())
	local burstGrass = emitter(burstClodAtt, "Grass", (function()
		local s = clodSpec(COLORS.grass, 0.24 * dustScale)
		s.spread = Vector2.new(60, 60)
		s.speed = NumberRange.new(10, 20)
		return s
	end)())

	-- Sparks / glints (restrained, warm) ------------------------------------------
	local lightPart = anchorPart(folder, "Light", Vector3.new(1, 1, 1))
	local sparks = emitter(lightPart, "Sparks", {
		texture = TEX.sparkle,
		color = Util.colorSeq(COLORS.ember, COLORS.emberDeep),
		size = Util.numSeq({ { 0, 0.22 }, { 1, 0 } }),
		transparency = Util.numSeq({ { 0, 0 }, { 0.8, 0.3 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.25, 0.55),
		speed = NumberRange.new(16, 30),
		spread = Vector2.new(70, 70),
		drag = 4,
		accel = Vector3.new(0, -30, 0),
		lightEmission = 1,
		lightInfluence = 0,
		brightness = 2,
		squash = NumberSequence.new(2.2),
		orientation = Enum.ParticleOrientation.VelocityParallel,
		rotation = NumberRange.new(0),
		zOffset = 1,
	})
	local glint = emitter(lightPart, "Glint", {
		texture = TEX.sparkle,
		color = Util.colorSeq(COLORS.glint, COLORS.ember),
		size = Util.numSeq({ { 0, 0 }, { 0.2, 1.6 }, { 1, 0 } }),
		transparency = Util.numSeq({ { 0, 0 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.2, 0.35),
		speed = NumberRange.new(0, 1),
		spread = Vector2.new(180, 180),
		lightEmission = 1,
		lightInfluence = 0,
		brightness = 3,
		rotation = NumberRange.new(-10, 10),
		zOffset = 2,
	})
	local flashLight = Instance.new("PointLight")
	flashLight.Brightness = 0
	flashLight.Range = 14
	flashLight.Color = COLORS.ember
	flashLight.Shadows = false
	flashLight.Parent = lightPart

	-- Wind grit flying past the camera at speed ------------------------------------
	local gritPart = anchorPart(folder, "Grit", Vector3.new(30, 16, 4))
	local grit = emitter(gritPart, "Streaks", {
		texture = TEX.sparkle,
		color = Util.colorSeq(COLORS.sand),
		size = Util.numSeq({ { 0, 0.1 }, { 1, 0.06 } }),
		transparency = Util.numSeq({ { 0, 1 }, { 0.25, 0.65 }, { 0.75, 0.7 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.4, 0.6),
		speed = NumberRange.new(55, 75),
		spread = Vector2.new(3, 3),
		direction = Enum.NormalId.Back, -- toward the camera
		lightEmission = 0.2,
		lightInfluence = 0.7,
		squash = NumberSequence.new(2.6),
		orientation = Enum.ParticleOrientation.VelocityParallel,
		rotation = NumberRange.new(0),
	})
	grit.Shape = Enum.ParticleEmitterShape.Box
	grit.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume

	-- Sun-lit dust motes hanging in front of the camera ------------------------------
	local motePart = anchorPart(folder, "Motes", Vector3.new(26, 14, 18))
	local motes = emitter(motePart, "Motes", {
		texture = TEX.sparkle,
		color = Util.colorSeq(COLORS.mote),
		size = Util.numSeq({ { 0, 0 }, { 0.2, 0.09 }, { 0.8, 0.07 }, { 1, 0 } }),
		transparency = Util.numSeq({ { 0, 1 }, { 0.25, 0.35 }, { 0.75, 0.45 }, { 1, 1 } }),
		lifetime = NumberRange.new(3, 5),
		speed = NumberRange.new(0.2, 0.8),
		spread = Vector2.new(180, 180),
		accel = Vector3.new(0, 0.15, 0),
		lightEmission = 0.6,
		lightInfluence = 0.4,
		brightness = 1.6,
	})
	motes.Shape = Enum.ParticleEmitterShape.Box
	motes.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume

	-- Blowing dust rolling across the ground (standoff wind) --------------------------
	local blowPart = anchorPart(folder, "Blow", Vector3.new(4, 2.5, 34))
	local blow = emitter(blowPart, "Dust", {
		texture = TEX.smoke,
		color = Util.colorSeq(COLORS.sand, dust),
		size = Util.numSeq({ { 0, 1.5 }, { 0.5, 3.5 }, { 1, 5 } }),
		transparency = Util.numSeq({ { 0, 1 }, { 0.2, 0.72 }, { 0.7, 0.8 }, { 1, 1 } }),
		lifetime = NumberRange.new(2.2, 3.4),
		speed = NumberRange.new(11, 17),
		spread = Vector2.new(6, 10),
		direction = Enum.NormalId.Right, -- the part's RightVector is the wind
		drag = 0.3,
		accel = Vector3.new(0, 0.4, 0),
		rotSpeed = NumberRange.new(-20, 20),
		lightInfluence = TUNING.dustLightInfluence,
	})
	blow.Shape = Enum.ParticleEmitterShape.Box
	blow.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume

	-- Finale: dust churned up around the struggle -------------------------------------
	local churnPart = anchorPart(folder, "Churn", Vector3.new(animalW + 3, 0.5, animalL * 0.9))
	local churn = emitter(churnPart, "Dust", (function()
		local s = dustSpec({ 1.2 * dustScale, 3 * dustScale, 4.5 * dustScale }, NumberRange.new(0.8, 1.6), NumberRange.new(3, 7), Vector2.new(60, 60))
		return s
	end)())
	churn.Shape = Enum.ParticleEmitterShape.Box
	churn.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume

	-- Helpers ----------------------------------------------------------------------------
	local alive = true
	local speedIntensity = 0
	local windAmount, windK = 0, 0
	local moteAmount, moteK = 0, 0
	local churnLevel, churnTarget = 0, 0
	local churnOn = false
	local lastTimeScale = -1
	local lastAnimalPos: Vector3? = nil
	local animalSpeed = 0

	local function playerGround(): Vector3
		return scene.playerCF.Position - Vector3.new(0, groundOffset(scene), 0)
	end
	local function animalCenter(): Vector3
		return scene.animalCF.Position + Vector3.new(0, animalH * 0.5, 0)
	end
	local function travelCF(at: Vector3): CFrame
		local dir = Util.flat(scene.velocity, Util.flat(scene.animalCF.LookVector))
		return CFrame.lookAt(at, at + dir)
	end
	local function contactPoint(): Vector3
		return scene.playerCF.Position:Lerp(animalCenter(), 0.45)
	end

	-- Wind blows across the line between the player and the animal (picked once).
	local windDir: Vector3
	do
		local across = Util.flat(scene.animalCF.Position - scene.playerCF.Position, Util.flat(scene.playerCF.LookVector))
		local side = across:Cross(Vector3.yAxis)
		windDir = if rng:NextNumber() < 0.5 then side else -side
	end

	local rayParams = RaycastParams.new()
	rayParams.FilterType = Enum.RaycastFilterType.Exclude
	rayParams.IgnoreWater = false
	rayParams.FilterDescendantsInstances = { folder, scene.character, scene.animal }
	local function groundAt(p: Vector3, fallbackY: number): number
		local hit = workspace:Raycast(p + Vector3.new(0, 12, 0), Vector3.new(0, -40, 0), rayParams)
		return if hit then hit.Position.Y else fallbackY
	end

	local function burstAt(cf: CFrame, ring: number, cloud: number, clods: number, plume: number?)
		burstPart.CFrame = cf
		for _, e in ringEmitters do
			e:Emit(ring)
		end
		burstCloud:Emit(cloud)
		burstClods:Emit(clods)
		burstGrass:Emit(math.ceil(clods * 0.5))
		if plume and plume > 0 then
			burstPlume:Emit(plume)
		end
	end

	local function lightPulse(brightness: number, range: number, duration: number)
		Util.addTask(tasks, duration, true, function(a: number)
			flashLight.Range = range
			flashLight.Brightness = math.max(flashLight.Brightness * 0.5, brightness * (1 - Util.easeOutCubic(a)))
		end, function()
			flashLight.Brightness = 0
		end)
	end

	local function sparksAt(pos: Vector3, count: number, glints: number)
		lightPart.CFrame = CFrame.lookAt(pos, pos + Vector3.yAxis)
		if count > 0 then
			sparks:Emit(count)
		end
		if glints > 0 then
			glint:Emit(glints)
		end
	end

	-- Tumbleweed ------------------------------------------------------------------------------
	local weedBusy = false
	local weedHidden = false -- during the face close-ups: it mustn't roll through them
	-- Rolls from `from` to `to` (ground level, roughly) over `seconds`; by
	-- default across the gap between the player and the animal, with the wind.
	local function rollWeed(fromAt: Vector3?, toAt: Vector3?, seconds: number?)
		if not alive then
			weedBusy = false
			return
		end
		local T = TUNING.tumbleweed
		local r = T.radius
		local twigs: { BasePart } = {}
		local offsets: { CFrame } = {}
		local function twig(cf: CFrame, len: number, thick: number, color: Color3)
			local p = Instance.new("Part")
			p.Name = "Tumbleweed"
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
			p.CastShadow = true
			p.Material = Enum.Material.Wood
			p.Color = color
			p.Size = Vector3.new(thick, thick, len)
			p.Parent = folder
			table.insert(twigs, p)
			table.insert(offsets, cf)
		end
		-- Loose great-circle hoops of short twigs + a few spokes through the core.
		for ring = 1, 4 do
			local tilt = CFrame.Angles(rng:NextNumber(0, math.pi), rng:NextNumber(0, math.pi), rng:NextNumber(0, math.pi))
			local n = 9
			local rr = r * rng:NextNumber(0.75, 1)
			for i = 1, n do
				local a = (i / n) * math.pi * 2
				local seg = 2 * math.pi * rr / n * 1.15
				twig(tilt * CFrame.Angles(0, a, 0) * CFrame.new(rr, 0, 0), seg, T.thick, if (i + ring) % 3 == 0 then COLORS.weedDark else COLORS.weed)
			end
		end
		for _ = 1, T.twigs do
			local cf = CFrame.Angles(rng:NextNumber(0, math.pi * 2), rng:NextNumber(0, math.pi * 2), 0)
			twig(cf, r * rng:NextNumber(1.2, 1.9), T.thick * 0.8, if rng:NextNumber() < 0.5 then COLORS.weedDark else COLORS.weed)
		end
		local weedDust = anchorPart(folder, "WeedDust", Vector3.new(1, 0.2, 1))
		local puff = makeEmitter(weedDust, "Puff", dustSpec({ 0.6, 1.6, 2.4 }, NumberRange.new(0.6, 1.1), NumberRange.new(1, 3), Vector2.new(70, 70)))

		local pg = playerGround()
		local ap = scene.animalCF.Position
		local from: Vector3, to: Vector3
		if fromAt and toAt then
			from, to = fromAt, toAt
		else
			-- Nearer the animal than the player, so the player's body doesn't hide it.
			local mid = pg:Lerp(ap, 0.68)
			local span = math.clamp((ap - pg).Magnitude * 0.6 + 10, 14, 28)
			from = mid - windDir * span
			to = mid + windDir * span
		end
		local rollDir = Util.flat(to - from, windDir)
		local axis = Vector3.yAxis:Cross(rollDir)
		local rollAngle = 0
		local lastPos = from
		local lastHop = 0
		local baseY = if fromAt then fromAt.Y else (pg.Y + ap.Y) * 0.5
		local hops = if seconds then math.max(2, math.floor(T.hops * seconds / T.seconds + 0.5)) else T.hops
		Util.addTask(tasks, seconds or T.seconds, true, function(a: number)
			local flat = from:Lerp(to, a)
			local ground = groundAt(flat, baseY)
			local hopPhase = a * hops
			local hop = math.abs(math.sin(hopPhase * math.pi)) * T.hopHeight * (1 - 0.4 * a)
			local pos = Vector3.new(flat.X, ground + r * 0.9 + hop, flat.Z)
			rollAngle += (pos - lastPos).Magnitude / r
			lastPos = pos
			local root = CFrame.new(pos) * CFrame.fromAxisAngle(axis, rollAngle)
			local fadeK = math.min(Util.clamp01(a / 0.1), Util.clamp01((1 - a) / 0.1))
			for i, p in twigs do
				p.CFrame = root * offsets[i]
				p.Transparency = if weedHidden then 1 else 1 - fadeK
			end
			local hopIndex = math.floor(hopPhase)
			if hopIndex ~= lastHop then
				lastHop = hopIndex
				weedDust.CFrame = CFrame.new(Vector3.new(flat.X, ground + 0.1, flat.Z))
				puff:Emit(6)
			end
		end, function()
			for _, p in twigs do
				p:Destroy()
			end
			weedDust:Destroy()
			weedBusy = false
		end)
	end
	local function tumbleweed()
		if weedBusy or not alive then
			return
		end
		weedBusy = true
		task.delay(TUNING.tumbleweed.delay, function()
			rollWeed()
		end)
	end

	-- API -----------------------------------------------------------------------------------
	local self = {} :: World
	self.folder = folder

	function self.setSpeedIntensity(x: number)
		speedIntensity = x
	end
	function self.setWind(amount: number)
		windAmount = math.max(amount, 0)
	end
	function self.windDirection(): Vector3
		return windDir
	end
	function self.setMotes(amount: number)
		moteAmount = math.max(amount, 0)
	end
	self.tumbleweed = tumbleweed
	-- The walk-off: the player's root walks from `from` to `to` in about
	-- `seconds` (with the turn and the hold). The weed rolls the same way
	-- behind them, from where they start to short of where they stop, slower
	-- than they walk, off to one side so they don't hide it from above.
	function self.tumbleweedBehind(from: Vector3, to: Vector3, seconds: number)
		if weedBusy or not alive then
			return
		end
		weedBusy = true
		local dir = Util.flat(to - from, Vector3.zAxis)
		local side = dir:Cross(Vector3.yAxis)
		local down = Vector3.new(0, groundOffset(scene), 0)
		local lane = TUNING.tumbleweed.radius * 1.5 -- Cinematic walkAerial frames this lane (weedLane)
		rollWeed(from - down + side * lane, to - down - dir * 2.5 + side * lane, seconds + 0.4)
	end
	function self.setWeedHidden(on: boolean)
		weedHidden = on
	end

	function self.bolt()
		local a = scene.animalCF.Position
		burstAt(travelCF(a + Vector3.new(0, 0.2, 0)), 5, 16, 18)
	end

	function self.launch()
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)), 4, 12, 14)
	end

	function self.footstep(side: string)
		local cf = travelCF(playerGround() + Vector3.new(0, 0.1, 0))
		cf *= CFrame.new(if side == "L" then -0.45 else 0.45, 0, 0.3)
		footPart.CFrame = cf
		footDust:Emit(3 + math.floor(speedIntensity * 4))
		if speedIntensity > 0.4 then
			footClods:Emit(2)
		end
	end

	function self.hit(perfect: boolean)
		local g = playerGround()
		footPart.CFrame = travelCF(g + Vector3.new(0, 0.1, 0))
		footDust:Emit(if perfect then 12 else 7)
		footClods:Emit(if perfect then 6 else 3)
		if perfect then
			local chest = scene.playerCF.Position + Vector3.new(0, 0.6, 0)
			sparksAt(chest, 10, 1)
			lightPulse(2.5, 12, 0.3)
		end
	end

	function self.dash()
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)) * CFrame.new(0, 0, 1), 2, 6, 10)
	end

	function self.miss()
		local g = playerGround()
		local cf = travelCF(g + Vector3.new(0, 0.2, 0)) * CFrame.new(0, 0, -1)
		burstPart.CFrame = cf
		burstCloud:Emit(9)
		burstClods:Emit(16)
		burstGrass:Emit(6)
		for i, e in ringEmitters do
			if i % 2 == 0 then
				e:Emit(2)
			end
		end
	end

	function self.finaleStart()
		churnOn = true
		churnTarget = 0.2
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)), 3, 8, 10)
	end

	function self.grab()
		local c = contactPoint()
		local ground = Vector3.new(c.X, scene.animalCF.Position.Y + 0.2, c.Z)
		burstAt(travelCF(ground), 6, 22, 22, 14)
		sparksAt(c, 8, 1)
		lightPulse(4, 16, 0.45)
		churnTarget = 0.4
	end

	function self.land()
		local c = contactPoint()
		local ground = Vector3.new(c.X, scene.animalCF.Position.Y + 0.2, c.Z)
		burstAt(travelCF(ground), 4, 14, 16, 8)
	end

	function self.press(count: number, presses: number)
		local prog = Util.clamp01(count / math.max(presses, 1))
		churnTarget = 0.35 + 0.65 * prog
		if count % 5 == 0 then
			local a = scene.animalCF.Position
			burstPart.CFrame = travelCF(a + Vector3.new(0, 0.2, 0))
			for i, e in ringEmitters do
				if i % 3 == 0 then
					e:Emit(2)
				end
			end
			burstCloud:Emit(4)
			if prog > 0.5 then
				sparksAt(contactPoint(), 4, 0)
			end
		end
	end

	function self.success()
		churnTarget = 0
		local center = scene.playerCF.Position:Lerp(animalCenter(), 0.5)
		local ground = Vector3.new(center.X, scene.animalCF.Position.Y + 0.15, center.Z)
		burstAt(CFrame.new(ground), 6, 20, 14, 10)
		sparksAt(center + Vector3.new(0, 1, 0), 0, 2)
		lightPulse(3, 20, 1)
		moteAmount = 1
	end

	function self.lassoTight()
		local a = scene.animalCF.Position
		burstAt(travelCF(a + Vector3.new(0, 0.2, 0)), 2, 6, 6)
	end

	function self.impact()
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)), 5, 16, 16, 8)
	end

	function self.fail()
		churnTarget = 0
		churnOn = false
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)), 5, 22, 14)
	end

	function self.update(dt: number, phase: Types.Phase, _phaseTime: number, camCF: CFrame)
		if not alive then
			return
		end
		local ts = scene.timeScale
		if math.abs(ts - lastTimeScale) > 1e-3 then
			lastTimeScale = ts
			local pts = math.clamp(ts, 0, 1)
			for _, e in emitters do
				e.TimeScale = pts
			end
		end

		-- The animal's own ground speed (from its movement, in scaled time), so
		-- the dust is right even when the player has stopped (fail).
		local animalCF = scene.animalCF
		local pos = animalCF.Position
		local sdt = dt * math.max(ts, 0.05)
		if lastAnimalPos and sdt > 0 then
			local d = Vector3.new(pos.X - lastAnimalPos.X, 0, pos.Z - lastAnimalPos.Z).Magnitude
			if d < 20 then
				animalSpeed = Util.damp(animalSpeed, d / sdt, 10, dt)
			end
		end
		lastAnimalPos = pos

		-- Hoof dust follows the animal (its pivot is at hoof level).
		hoofPart.CFrame = animalCF * CFrame.new(0, 0.15, animalL * 0.12)
		local hoofK = math.clamp((animalSpeed - 3) / TUNING.fullSpeed, 0, 1.3)
		hoofDust.Rate = TUNING.hoofDustRate * hoofK * dustScale
		hoofClods.Rate = TUNING.hoofClodRate * hoofK
		hoofGrass.Rate = TUNING.hoofClodRate * 0.5 * hoofK

		-- Grit flying at the camera at speed.
		local gritK = if phase == "chase" or phase == "finale" then speedIntensity else 0
		gritPart.CFrame = camCF * CFrame.new(0, 0, -TUNING.gritDistance)
		grit.Rate = TUNING.gritRate * gritK

		-- Motes hang in front of the camera.
		moteK = Util.damp(moteK, moteAmount, 2, dt)
		motePart.CFrame = camCF * CFrame.new(0, 0, -12)
		motes.Rate = TUNING.moteRate * moteK

		-- Blowing dust: upwind of the pair, rolling across between them.
		windK = Util.damp(windK, windAmount, 2, dt)
		local mid = playerGround():Lerp(pos, 0.5)
		local upwind = mid - windDir * 18 + Vector3.new(0, 1, 0)
		blowPart.CFrame = CFrame.fromMatrix(upwind, windDir, Vector3.yAxis)
		blow.Rate = TUNING.blowRate * windK

		-- Dust churn grows with the finale presses.
		churnLevel = Util.damp(churnLevel, if churnOn then churnTarget else 0, 6, dt)
		churnPart.CFrame = CFrame.new(scene.playerCF.Position:Lerp(animalCenter(), 0.5) - Vector3.new(0, animalH * 0.45, 0))
			* (animalCF - animalCF.Position)
		churn.Rate = TUNING.churnRate * churnLevel
		if phase == "success" or phase == "fail" then
			churnOn = false
		end
	end

	function self.destroy()
		if not alive then
			return
		end
		alive = false
		folder:Destroy()
		table.clear(emitters)
	end

	return self
end

return World
