--!strict
-- 3D effects of the chase cinematic: hoof dust, dirt and grass clods, foot
-- puffs, ground shockwave rings, hit sparks / light streaks, wind streaks
-- flying past the camera, hand trails, the finale aura and the success /
-- fail payoffs (star burst, confetti, god-ray beam, dust cloud).
--
-- Everything lives in one Folder (workspace.ChaseFX) except the hand trail
-- attachments, which sit in the character's hands and are tracked for
-- cleanup. Emitters are created once and reused: bursts move an invisible
-- anchor part and call Emit(n). Particle textures are built-in rbxasset ones.
-- Per-creature look comes from scene.profile.cinematic (dustColor, buck) and
-- scene.animalSize (dust volume and particle sizes scale with the animal).

local Types = require(script.Parent.Parent.Types)
local Util = require(script.Parent.Util)

local World = {}

local TEX = {
	smoke = "rbxasset://textures/particles/smoke_main.dds",
	sparkle = "rbxasset://textures/particles/sparkles_main.dds",
	fire = "rbxasset://textures/particles/fire_main.dds",
}

local COLORS = {
	white = Color3.fromRGB(255, 253, 244),
	gold = Color3.fromRGB(255, 205, 92),
	goldDeep = Color3.fromRGB(255, 160, 40),
	dirt = Color3.fromRGB(104, 78, 50),
	grass = Color3.fromRGB(104, 150, 62),
	confetti = {
		Color3.fromRGB(255, 205, 92),
		Color3.fromRGB(255, 128, 150),
		Color3.fromRGB(110, 210, 200),
		Color3.fromRGB(250, 250, 255),
	},
}

local TUNING = {
	hoofDustRate = 70, -- particles/s at full chase speed
	hoofClodRate = 16,
	fullSpeed = 26, -- studs/s that counts as "full speed" for rates
	ringSegments = 18,
	windRate = 55, -- streaks/s at full intensity
	windDistance = 26, -- studs in front of the camera the streaks spawn
	trailThreshold = 0.3, -- speed intensity that turns the hand trails on
	auraLightRange = { 6, 16 },
	auraLightBrightness = { 0.4, 3 },
	godRayHeight = 70,
	maxRings = 6,
	-- Comic look: dust is flat-shaded, puffy and squash-wobbles; sparks are big stars.
	dustLightInfluence = 0.5,
	dustSquash = { { 0, 0.25 }, { 0.3, -0.2 }, { 0.65, 0.12 }, { 1, 0 } },
	sparkSize = 1.8, -- multiplier on spark sizes
	starPops = { hit = 3, perfect = 6, grab = 10, press = 1, success = 14 },
}

export type World = {
	folder: Folder,
	setSpeedIntensity: (x: number) -> (),
	bolt: () -> (),
	launch: () -> (),
	footstep: (side: string) -> (),
	hit: (perfect: boolean) -> (),
	miss: () -> (),
	finaleStart: () -> (),
	grab: () -> (),
	press: (count: number, presses: number) -> (),
	success: () -> (),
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

	local bag = Util.bag()
	local profile = scene.profile.cinematic
	local size = scene.animalSize
	local animalH = math.max(size.Y, 1)
	local animalL = math.max(size.Z, 1)
	local animalW = math.max(size.X, 0.5)
	local dustScale = math.clamp(animalH / 5, 0.5, 1.8)
	local dust = profile.dustColor
	local dustDark = dust:Lerp(COLORS.dirt, 0.35)
	local emitters: { ParticleEmitter } = {}

	local function emitter(parent: Instance, name: string, spec: EmitterSpec): ParticleEmitter
		local e = makeEmitter(parent, name, spec)
		table.insert(emitters, e)
		return e
	end

	-- Hooves ------------------------------------------------------------------
	local hoofPart = anchorPart(folder, "Hooves", Vector3.new(animalW * 0.8, 0.3, animalL * 0.6))
	local hoofDust = emitter(hoofPart, "Dust", {
		texture = TEX.smoke,
		color = Util.colorSeq(dust, dustDark),
		size = Util.numSeq({ { 0, 1.1 * dustScale }, { 0.3, 2.8 * dustScale }, { 1, 4.2 * dustScale } }),
		transparency = Util.numSeq({ { 0, 0.6 }, { 0.1, 0.18 }, { 0.65, 0.4 }, { 1, 1 } }),
		squash = Util.numSeq(TUNING.dustSquash),
		lifetime = NumberRange.new(0.9, 1.8),
		speed = NumberRange.new(2, 6),
		spread = Vector2.new(45, 25),
		direction = Enum.NormalId.Back,
		accel = Vector3.new(0, 1.6, 0),
		drag = 2.4,
		rotSpeed = NumberRange.new(-40, 40),
		lightInfluence = TUNING.dustLightInfluence,
	})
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
	local footDust = emitter(footPart, "Puff", {
		texture = TEX.smoke,
		color = Util.colorSeq(dust, dustDark),
		size = Util.numSeq({ { 0, 0.7 }, { 0.4, 1.9 }, { 1, 2.6 } }),
		transparency = Util.numSeq({ { 0, 0.25 }, { 0.5, 0.45 }, { 1, 1 } }),
		squash = Util.numSeq(TUNING.dustSquash),
		lightInfluence = TUNING.dustLightInfluence,
		lifetime = NumberRange.new(0.5, 0.9),
		speed = NumberRange.new(1.5, 4),
		spread = Vector2.new(70, 70),
		accel = Vector3.new(0, 1, 0),
		drag = 3,
		rotSpeed = NumberRange.new(-60, 60),
	})
	local footClods = emitter(attachment(footPart, "Kick", CFrame.Angles(math.rad(40), 0, 0)), "Clods", clodSpec(COLORS.dirt, 0.2))

	-- Bursts (bolt / launch / miss / fail) ---------------------------------------
	local burstPart = anchorPart(folder, "Burst", Vector3.new(1, 0.2, 1))
	local ringEmitters: { ParticleEmitter } = {}
	local RING_DIRS = 12
	for i = 1, RING_DIRS do
		local a = attachment(burstPart, "Ring" .. i, CFrame.Angles(0, (i / RING_DIRS) * math.pi * 2, 0) * CFrame.Angles(math.rad(6), 0, 0)) -- Front tilted slightly up
		table.insert(
			ringEmitters,
			emitter(a, "Ring", {
				texture = TEX.smoke,
				color = Util.colorSeq(dust, dustDark),
				size = Util.numSeq({ { 0, 1.1 * dustScale }, { 0.4, 3 * dustScale }, { 1, 4 * dustScale } }),
				transparency = Util.numSeq({ { 0, 0.2 }, { 0.5, 0.42 }, { 1, 1 } }),
				squash = Util.numSeq(TUNING.dustSquash),
				lightInfluence = TUNING.dustLightInfluence,
				lifetime = NumberRange.new(0.6, 1.2),
				speed = NumberRange.new(14, 22),
				spread = Vector2.new(14, 6),
				direction = Enum.NormalId.Front,
				drag = 4.5,
				accel = Vector3.new(0, 2, 0),
				rotSpeed = NumberRange.new(-50, 50),
			})
		)
	end
	local burstCloud = emitter(burstPart, "Cloud", {
		texture = TEX.smoke,
		color = Util.colorSeq(dust, dustDark),
		size = Util.numSeq({ { 0, 2 * dustScale }, { 0.35, 5 * dustScale }, { 1, 7 * dustScale } }),
		transparency = Util.numSeq({ { 0, 0.4 }, { 0.12, 0.15 }, { 0.7, 0.45 }, { 1, 1 } }),
		squash = Util.numSeq(TUNING.dustSquash),
		lightInfluence = TUNING.dustLightInfluence,
		lifetime = NumberRange.new(1.2, 2.2),
		speed = NumberRange.new(3, 8),
		spread = Vector2.new(80, 80),
		drag = 2.5,
		accel = Vector3.new(0, 1.2, 0),
		rotSpeed = NumberRange.new(-30, 30),
	})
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

	-- Light (hits, grab, presses) ----------------------------------------------------
	local lightPart = anchorPart(folder, "Light", Vector3.new(1, 1, 1))
	local function sparkSpec(color: Color3): EmitterSpec
		return {
			texture = TEX.sparkle,
			color = Util.colorSeq(Color3.new(1, 1, 1), color),
			size = Util.numSeq({ { 0, 0.7 * TUNING.sparkSize }, { 0.3, 0.5 * TUNING.sparkSize }, { 1, 0 } }),
			transparency = Util.numSeq({ { 0, 0 }, { 0.7, 0.2 }, { 1, 1 } }),
			lifetime = NumberRange.new(0.35, 0.75),
			speed = NumberRange.new(14, 30),
			spread = Vector2.new(180, 180),
			drag = 6,
			accel = Vector3.new(0, -6, 0),
			lightEmission = 1,
			lightInfluence = 0,
			brightness = 2.5,
			rotSpeed = NumberRange.new(-180, 180),
			zOffset = 1,
		}
	end
	local function streakSpec(color: Color3): EmitterSpec
		return {
			texture = TEX.sparkle,
			color = Util.colorSeq(Color3.new(1, 1, 1), color),
			size = Util.numSeq({ { 0, 0.35 * TUNING.sparkSize }, { 1, 0 } }),
			transparency = Util.numSeq({ { 0, 0 }, { 1, 1 } }),
			lifetime = NumberRange.new(0.18, 0.32),
			speed = NumberRange.new(30, 55),
			spread = Vector2.new(180, 180),
			drag = 5,
			lightEmission = 1,
			lightInfluence = 0,
			brightness = 3,
			squash = NumberSequence.new(2.6),
			orientation = Enum.ParticleOrientation.VelocityParallel,
			rotation = NumberRange.new(0),
			zOffset = 1,
		}
	end
	local sparkWhite = emitter(lightPart, "SparkWhite", sparkSpec(COLORS.white))
	local sparkGold = emitter(lightPart, "SparkGold", sparkSpec(COLORS.gold))
	local streakWhite = emitter(lightPart, "StreakWhite", streakSpec(COLORS.white))
	local streakGold = emitter(lightPart, "StreakGold", streakSpec(COLORS.goldDeep))
	-- Big four-point twinkles that pop in place (anime "kira" stars).
	local starPop = emitter(lightPart, "StarPop", {
		texture = TEX.sparkle,
		color = Util.colorSeq(Color3.new(1, 1, 1), COLORS.gold),
		size = Util.numSeq({ { 0, 0 }, { 0.15, 3.4 }, { 0.45, 2.2 }, { 1, 0 } }),
		transparency = Util.numSeq({ { 0, 0 }, { 0.6, 0.1 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.25, 0.45),
		speed = NumberRange.new(2, 9),
		spread = Vector2.new(180, 180),
		drag = 8,
		lightEmission = 1,
		lightInfluence = 0,
		brightness = 4,
		rotation = NumberRange.new(-20, 20),
		rotSpeed = NumberRange.new(-60, 60),
		zOffset = 2,
	})
	local flashLight = Instance.new("PointLight")
	flashLight.Brightness = 0
	flashLight.Range = 14
	flashLight.Color = COLORS.gold
	flashLight.Shadows = false
	flashLight.Parent = lightPart

	-- Wind streaks flying past the camera ----------------------------------------------
	local windPart = anchorPart(folder, "Wind", Vector3.new(30, 16, 4))
	local wind = emitter(windPart, "Streaks", {
		texture = TEX.sparkle,
		color = Util.colorSeq(Color3.fromRGB(255, 255, 255)),
		size = Util.numSeq({ { 0, 0.12 }, { 1, 0.08 } }),
		transparency = Util.numSeq({ { 0, 1 }, { 0.25, 0.55 }, { 0.75, 0.6 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.4, 0.6),
		speed = NumberRange.new(60, 80),
		spread = Vector2.new(2, 2),
		direction = Enum.NormalId.Back, -- toward the camera
		lightEmission = 0.6,
		lightInfluence = 0.3,
		squash = NumberSequence.new(2.9),
		orientation = Enum.ParticleOrientation.VelocityParallel,
		rotation = NumberRange.new(0),
	})
	wind.Shape = Enum.ParticleEmitterShape.Box
	wind.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume

	-- Finale aura -----------------------------------------------------------------
	local auraPart = anchorPart(folder, "Aura", Vector3.new(animalW + 2, 1, animalL * 0.7))
	local auraRise = emitter(auraPart, "Rise", {
		texture = TEX.sparkle,
		color = Util.colorSeq(COLORS.white, COLORS.gold),
		size = Util.numSeq({ { 0, 0 }, { 0.2, 0.45 }, { 1, 0 } }),
		transparency = Util.numSeq({ { 0, 0.2 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.6, 1.1),
		speed = NumberRange.new(3, 7),
		spread = Vector2.new(25, 25),
		accel = Vector3.new(0, 6, 0),
		drag = 1,
		lightEmission = 1,
		lightInfluence = 0,
		brightness = 2,
		rotSpeed = NumberRange.new(-120, 120),
	})
	auraRise.Shape = Enum.ParticleEmitterShape.Box
	auraRise.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	local auraGlow = emitter(auraPart, "Glow", {
		texture = TEX.fire,
		color = Util.colorSeq(COLORS.gold, COLORS.goldDeep),
		size = Util.numSeq({ { 0, 1.2 }, { 0.5, 2.2 }, { 1, 0.5 } }),
		transparency = Util.numSeq({ { 0, 1 }, { 0.3, 0.82 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.5, 0.9),
		speed = NumberRange.new(1, 3),
		spread = Vector2.new(40, 40),
		accel = Vector3.new(0, 4, 0),
		lightEmission = 1,
		lightInfluence = 0,
		rotSpeed = NumberRange.new(-90, 90),
	})
	auraGlow.Shape = Enum.ParticleEmitterShape.Box
	local auraLight = Instance.new("PointLight")
	auraLight.Brightness = 0
	auraLight.Range = TUNING.auraLightRange[1]
	auraLight.Color = COLORS.gold
	auraLight.Shadows = false
	auraLight.Parent = auraPart

	-- Success payoff ----------------------------------------------------------------
	local payoffPart = anchorPart(folder, "Payoff", Vector3.new(1, 1, 1))
	local stars = emitter(payoffPart, "Stars", {
		texture = TEX.sparkle,
		color = Util.colorSeq(COLORS.white, COLORS.gold),
		size = Util.numSeq({ { 0, 1.4 }, { 0.5, 0.9 }, { 1, 0 } }),
		transparency = Util.numSeq({ { 0, 0 }, { 0.8, 0.2 }, { 1, 1 } }),
		lifetime = NumberRange.new(0.9, 1.8),
		speed = NumberRange.new(16, 30),
		spread = Vector2.new(180, 180),
		drag = 3,
		accel = Vector3.new(0, -4, 0),
		lightEmission = 1,
		lightInfluence = 0,
		brightness = 3,
		rotSpeed = NumberRange.new(-200, 200),
	})
	local confetti: { ParticleEmitter } = {}
	for i, c in COLORS.confetti do
		table.insert(
			confetti,
			emitter(payoffPart, "Confetti" .. i, {
				texture = TEX.sparkle,
				color = Util.colorSeq(c),
				size = Util.numSeq({ { 0, 0.45 }, { 1, 0.3 } }),
				transparency = Util.numSeq({ { 0, 0 }, { 0.85, 0 }, { 1, 1 } }),
				lifetime = NumberRange.new(1.8, 3),
				speed = NumberRange.new(22, 36),
				spread = Vector2.new(48, 48),
				drag = 1.6,
				accel = Vector3.new(0, -20, 0),
				lightEmission = 0.3,
				lightInfluence = 0.6,
				rotSpeed = NumberRange.new(-420, 420),
				squash = NumberSequence.new(-0.8),
			})
		)
	end

	-- God-ray beam (success) --------------------------------------------------------
	local rayPart = anchorPart(folder, "GodRay", Vector3.new(1, 1, 1))
	local ray0 = attachment(rayPart, "A0", CFrame.new())
	local ray1 = attachment(rayPart, "A1", CFrame.new(0, TUNING.godRayHeight, 0))
	local beam = Instance.new("Beam")
	beam.Attachment0 = ray0
	beam.Attachment1 = ray1
	beam.FaceCamera = true
	beam.LightEmission = 1
	beam.LightInfluence = 0
	beam.Segments = 1
	beam.Color = Util.colorSeq(COLORS.white, COLORS.gold)
	beam.Width0 = 0
	beam.Width1 = 0
	beam.Transparency = NumberSequence.new(1)
	beam.Enabled = false
	beam.Parent = rayPart

	-- Hand trails ---------------------------------------------------------------------
	local trails: { Trail } = {}
	for _, name in { "LeftHand", "RightHand", "Left Arm", "Right Arm" } do
		local hand = scene.character:FindFirstChild(name)
		if hand and hand:IsA("BasePart") then
			local tip = if name == "Left Arm" or name == "Right Arm" then -hand.Size.Y * 0.4 else 0
			local a0 = Util.give(bag, attachment(hand, "ChaseTrail0", CFrame.new(0, tip + 0.18, 0)))
			local a1 = Util.give(bag, attachment(hand, "ChaseTrail1", CFrame.new(0, tip - 0.18, 0)))
			local t = Instance.new("Trail")
			t.Attachment0 = a0
			t.Attachment1 = a1
			t.Lifetime = 0.2
			t.MinLength = 0.05
			t.FaceCamera = true
			t.LightEmission = 0.6
			t.LightInfluence = 0.2
			t.Color = Util.colorSeq(COLORS.white)
			t.Transparency = Util.numSeq({ { 0, 0.45 }, { 1, 1 } })
			t.WidthScale = Util.numSeq({ { 0, 1 }, { 1, 0 } })
			t.Enabled = false
			t.Parent = folder
			table.insert(trails, t)
		end
	end

	-- Helpers ----------------------------------------------------------------------------
	local alive = true
	local speedIntensity = 0
	local auraLevel, auraTarget = 0, 0
	local auraOn = false
	local rings = 0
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

	local function burstAt(cf: CFrame, ring: number, cloud: number, clods: number)
		burstPart.CFrame = cf
		for _, e in ringEmitters do
			e:Emit(ring)
		end
		burstCloud:Emit(cloud)
		burstClods:Emit(clods)
		burstGrass:Emit(math.ceil(clods * 0.6))
	end

	-- A flat ring of thin segments expanding along the ground (or any plane).
	local function shockwave(cf: CFrame, radius: number, duration: number, color: Color3, neon: boolean, thickness: number)
		if rings >= TUNING.maxRings or not alive then
			return
		end
		rings += 1
		local segs: { Part } = {}
		local n = TUNING.ringSegments
		for i = 1, n do
			local p = Instance.new("Part")
			p.Name = "Shock"
			p.Anchored = true
			p.CanCollide = false
			p.CanQuery = false
			p.CanTouch = false
			p.CastShadow = false
			p.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
			p.Color = color
			p.Transparency = 1
			p.Size = Vector3.new(0.2, 0.1, 0.2)
			p.Parent = folder
			segs[i] = p
		end
		Util.addTask(tasks, duration, true, function(a: number)
			local e = Util.easeOutExpo(a)
			local r = 0.6 + (radius - 0.6) * e
			local segLen = (2 * math.pi * r) / n * 1.08
			local th = thickness * (1 - 0.6 * a)
			for i, p in segs do
				local ang = (i / n) * math.pi * 2
				p.Size = Vector3.new(segLen, th * 0.4, th)
				p.CFrame = cf * CFrame.Angles(0, ang, 0) * CFrame.new(0, 0, -r)
				p.Transparency = Util.lerp(if neon then 0.15 else 0.35, 1, Util.smoothstep(a))
			end
		end, function()
			rings -= 1
			for _, p in segs do
				p:Destroy()
			end
		end)
	end

	-- A translucent force-field bubble that pops outward.
	local function bubble(pos: Vector3, from: number, to: number, duration: number, color: Color3)
		if not alive then
			return
		end
		local b = Instance.new("Part")
		b.Name = "Bubble"
		b.Shape = Enum.PartType.Ball
		b.Anchored = true
		b.CanCollide = false
		b.CanQuery = false
		b.CanTouch = false
		b.CastShadow = false
		b.Material = Enum.Material.ForceField
		b.Color = color
		b.Size = Vector3.one * from
		b.CFrame = CFrame.new(pos)
		b.Parent = folder
		Util.addTask(tasks, duration, true, function(a: number)
			local e = Util.easeOutCubic(a)
			b.Size = Vector3.one * Util.lerp(from, to, e)
			b.CFrame = CFrame.new(pos)
			b.Transparency = Util.lerp(0, 1, Util.smoothstep(a))
		end, function()
			b:Destroy()
		end)
	end

	local function lightPulse(light: PointLight, brightness: number, range: number, duration: number)
		Util.addTask(tasks, duration, true, function(a: number)
			light.Range = range
			light.Brightness = math.max(light.Brightness * 0.5, brightness * (1 - Util.easeOutCubic(a)))
		end, function()
			light.Brightness = 0
		end)
	end

	local function sparksAt(pos: Vector3, gold: boolean, sparks: number, streaks: number, stars: number?)
		lightPart.CFrame = CFrame.new(pos)
		if stars and stars > 0 then
			starPop:Emit(stars)
		end
		if gold then
			sparkGold:Emit(sparks)
			streakGold:Emit(streaks)
			sparkWhite:Emit(math.ceil(sparks * 0.4))
		else
			sparkWhite:Emit(sparks)
			streakWhite:Emit(streaks)
		end
	end

	-- API -----------------------------------------------------------------------------------
	local self = {} :: World
	self.folder = folder

	function self.setSpeedIntensity(x: number)
		speedIntensity = x
	end

	function self.bolt()
		local a = scene.animalCF.Position
		burstAt(travelCF(a + Vector3.new(0, 0.2, 0)), 5, 14, 18)
		shockwave(CFrame.new(a + Vector3.new(0, 0.12, 0)), animalL * 1.4 + 4, 0.55, dust, false, 0.7)
	end

	function self.launch()
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)), 4, 10, 14)
		shockwave(CFrame.new(g + Vector3.new(0, 0.1, 0)), 9, 0.45, dust, false, 0.55)
		shockwave(CFrame.new(g + Vector3.new(0, 0.15, 0)), 5, 0.3, COLORS.white, true, 0.25)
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
		local chest = scene.playerCF.Position + Vector3.new(0, 0.6, 0)
		sparksAt(chest, perfect, if perfect then 30 else 16, if perfect then 20 else 10, if perfect then TUNING.starPops.perfect else TUNING.starPops.hit)
		bubble(chest, 1, if perfect then 11 else 7, if perfect then 0.4 else 0.3, if perfect then COLORS.gold else COLORS.white)
		local g = playerGround()
		footPart.CFrame = travelCF(g + Vector3.new(0, 0.1, 0))
		footDust:Emit(8)
		footClods:Emit(4)
		lightPulse(flashLight, if perfect then 5 else 2.5, 14, 0.35)
		if perfect then
			shockwave(travelCF(chest) * CFrame.Angles(math.rad(90), 0, 0), 6, 0.32, COLORS.gold, true, 0.22)
		end
	end

	function self.miss()
		local g = playerGround()
		local cf = travelCF(g + Vector3.new(0, 0.2, 0)) * CFrame.new(0, 0, -1)
		burstPart.CFrame = cf
		burstCloud:Emit(8)
		burstClods:Emit(16)
		burstGrass:Emit(8)
		for i, e in ringEmitters do
			if i % 2 == 0 then
				e:Emit(2)
			end
		end
	end

	function self.finaleStart()
		auraOn = true
		auraTarget = 0.15
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)), 3, 8, 10)
	end

	function self.grab()
		local c = contactPoint()
		sparksAt(c, true, 44, 30, TUNING.starPops.grab)
		sparksAt(c, false, 20, 16)
		bubble(c, 1.5, 16, 0.5, COLORS.white)
		shockwave(travelCF(c) * CFrame.Angles(math.rad(90), 0, 0), 10, 0.45, COLORS.white, true, 0.3)
		shockwave(CFrame.new(scene.animalCF.Position + Vector3.new(0, 0.12, 0)), animalL + 8, 0.6, dust, false, 0.8)
		burstAt(travelCF(scene.animalCF.Position + Vector3.new(0, 0.2, 0)), 4, 12, 16)
		lightPulse(flashLight, 7, 18, 0.5)
		auraTarget = 0.3
	end

	function self.press(count: number, presses: number)
		local prog = Util.clamp01(count / math.max(presses, 1))
		auraTarget = 0.3 + 0.7 * prog
		local c = contactPoint()
		sparksAt(c + Vector3.new(0, 0.4, 0), prog > 0.5, 4 + math.floor(prog * 8), 3 + math.floor(prog * 6), TUNING.starPops.press)
		if count % 5 == 0 then
			shockwave(travelCF(c) * CFrame.Angles(math.rad(90), 0, 0), 5 + prog * 6, 0.35, COLORS.gold, true, 0.18)
			lightPulse(flashLight, 3 + prog * 3, 12, 0.3)
		end
	end

	function self.success()
		auraTarget = 0
		local center = scene.playerCF.Position:Lerp(animalCenter(), 0.5)
		payoffPart.CFrame = CFrame.new(center + Vector3.new(0, 0.5, 0))
		stars:Emit(70)
		for _, e in confetti do
			e:Emit(22)
		end
		sparksAt(center, true, 50, 40, TUNING.starPops.success)
		bubble(center, 2, 22, 0.7, COLORS.gold)
		local ground = Vector3.new(center.X, scene.animalCF.Position.Y + 0.12, center.Z)
		shockwave(CFrame.new(ground), animalL * 2 + 10, 0.8, COLORS.gold, true, 0.4)
		shockwave(CFrame.new(ground), animalL * 1.5 + 6, 0.6, dust, false, 0.8)
		burstAt(CFrame.new(ground + Vector3.new(0, 0.1, 0)), 4, 10, 10)
		lightPulse(flashLight, 8, 24, 1.2)

		rayPart.CFrame = CFrame.new(ground)
		beam.Enabled = true
		local width = math.max(animalL, 4) * 1.2
		Util.addTask(tasks, 3.2, true, function(a: number)
			local inA = Util.easeOutCubic(a / 0.12)
			local out = 1 - Util.smoothstep((a - 0.45) / 0.55)
			local k = inA * out
			beam.Width0 = width * (0.6 + 0.4 * inA)
			beam.Width1 = width * (2.2 + 0.6 * a)
			beam.Transparency = Util.numSeq({ { 0, 1 - 0.55 * k }, { 0.25, 1 - 0.4 * k }, { 1, 1 } })
		end, function()
			beam.Enabled = false
		end)
	end

	function self.fail()
		auraTarget = 0
		auraOn = false
		local g = playerGround()
		burstAt(travelCF(g + Vector3.new(0, 0.2, 0)), 5, 22, 14)
		shockwave(CFrame.new(g + Vector3.new(0, 0.1, 0)), 7, 0.6, dust, false, 0.6)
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
		hoofGrass.Rate = TUNING.hoofClodRate * 0.6 * hoofK

		-- Wind streaks in front of the camera at speed.
		local windK = if phase == "chase" or phase == "finale" then speedIntensity else 0
		windPart.CFrame = camCF * CFrame.new(0, 0, -TUNING.windDistance)
		wind.Rate = TUNING.windRate * windK

		local trailOn = (phase == "chase" or phase == "finale") and speedIntensity > TUNING.trailThreshold
		for _, t in trails do
			if t.Enabled ~= trailOn then
				t.Enabled = trailOn
			end
		end

		-- Aura grows with the finale presses.
		auraLevel = Util.damp(auraLevel, if auraOn then auraTarget else 0, 6, dt)
		auraPart.CFrame = CFrame.new(scene.playerCF.Position:Lerp(animalCenter(), 0.5)) * (animalCF - animalCF.Position)
		auraRise.Rate = 60 * auraLevel
		auraGlow.Rate = 26 * auraLevel
		local lr, lb = TUNING.auraLightRange, TUNING.auraLightBrightness
		auraLight.Range = Util.lerp(lr[1], lr[2], auraLevel)
		auraLight.Brightness = if auraLevel > 0.01 then Util.lerp(lb[1], lb[2], auraLevel) else 0
		if phase == "success" or phase == "fail" then
			auraOn = false
		end
	end

	function self.destroy()
		if not alive then
			return
		end
		alive = false
		for _, t in trails do
			t.Enabled = false
		end
		Util.clean(bag)
		folder:Destroy()
		table.clear(emitters)
	end

	return self
end

return World
