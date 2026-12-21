--!strict
-- Camera director for the wild animal chase. The Controller owns the
-- timeline and moves the player and the animal; every frame it calls
-- cine:update(dt, phase, phaseTime) (after updating the scene) and it calls
-- cine:event(name, data) for each event in Types.luau. This module:
--   * owns the camera (Scriptable) and plays a list of shots per phase,
--     blending between them (smootherstep on a CFrame slerp; hard cuts only on
--     the grab impact),
--   * keeps the camera out of walls and above ground (raycasts),
--   * layers FOV dynamics (speed widening, spring punches), a dolly kick
--     spring, a trauma based Perlin shake and a constant handheld wobble,
--   * asks for slow motion beats through scene.setTimeScale,
--   * forwards every event to Effects (screen, post and world effects).
--
-- Shots are pure functions of the scene (positions read live every frame),
-- the time since the shot started and a small per-shot memory table, so a
-- shot can freeze things like "where the camera stood when the animal
-- bolted". Variants: scene.variant picks the intro / finale / success
-- flavour, scene.rng the chase rotation, so two chases rarely look alike.
-- Sizes come from scene.animalSize, never hard-coded.
--
-- destroy() restores the camera (Custom, old FOV, subject = humanoid) and
-- removes every effect. It is idempotent and safe mid-shot.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Types = require(script.Parent.Types)
local Effects = require(script.Parent.Effects)
local Util = require(script.Parent.Effects.Util)
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Chase"):WaitForChild("Config"))

local Cinematic = {}

local UP = Vector3.yAxis

-- Tuning ------------------------------------------------------------------------

local TUNING = {
	speedFov = 12, -- extra FOV at full chase speed (scaled per shot)
	speedFovRange = { 14, 30 }, -- studs/s mapped to 0..1
	fovEase = 7,
	fovPunch = { freq = 2.6, damp = 0.38 },
	kick = { freq = 2.2, damp = 0.5 },
	fovRange = { 20, 100 },
	fwdEase = 4.5, -- how quickly the travel basis turns
	bank = { gain = 0.05, max = math.rad(6), ease = 3 },
	collision = { padding = 0.6, minDistance = 0.8, easeOut = 3, easeIn = 30, groundClearance = 0.7 },
	shake = {
		decay = 1.35, -- trauma per second
		freq = 17,
		yaw = math.rad(2.4),
		pitch = math.rad(2.2),
		roll = math.rad(3.2),
		pos = 0.32,
	},
	handheld = { freq = 0.55, yaw = math.rad(0.45), pitch = math.rad(0.35), roll = math.rad(0.5), pos = 0.06 },
	finaleDutch = math.rad(4), -- roll swing on a full-buck animal during the struggle
	trauma = {
		notice = 0.12,
		bolt = 0.38,
		launch = 0.5,
		hitGood = 0.22,
		hitPerfect = 0.36,
		miss = 0.6,
		footstep = 0.05,
		grab = 0.85,
		press = 0.1,
		pressBuck = 0.14,
		success = 0.55,
		fail = 0.45,
	},
	-- FOV punches (peak degrees) and dolly kicks along the view (peak studs).
	punch = { bolt = 5, launch = 9, hitGood = 4, hitPerfect = 7, miss = -4, grab = 12, press = 1.2, success = 7, fail = -3 },
	kicks = { launch = 1.4, hitGood = 0.8, hitPerfect = 1.4, miss = -1.6, grab = 1.0, press = 0.25 },
	-- Slow motion beats: { scale, easeIn, hold (real s), easeOut }
	slowMo = {
		bolt = { 0.5, 0.06, 0.38, 0.25 },
		hitPerfect = { 0.3, 0.02, 0.07, 0.1 },
		grab = { 0.25, 0.03, 0.45, 0.35 },
		success = { 0.3, 0.05, 0.65, 0.5 },
		fail = { 0.55, 0.1, 0.35, 0.4 },
	},
	blends = {
		enter = 0.8, -- from the gameplay camera into the first shot
		bolt = 0.2, -- whip pan
		launch = 0.16,
		chaseStart = 0.7,
		chaseSwitch = 0.65,
		miss = 0.5,
		dive = 0.35,
		struggleSwitch = 0.45,
		success = 0.6,
		fail = 0.6,
	},
	chase = {
		minHold = 1.2, -- seconds (scaled) a chase shot holds before a hit may switch it
		maxHold = 4.5, -- switch anyway after this long
		skipChance = 0.3,
		sideFlipChance = 0.35,
		frontMaxGap = 0.6, -- the "looking back" shot only when the animal is this close
		frontMaxUses = 2,
	},
	grabFallback = 0.75, -- seconds into the finale to fake the grab if the event never came
	shots = {
		noticeOTS = { push = 1.15, back = { 5.4, 3.8 }, side = 1.8, height = { 1.2, 0.9 }, fov = { 46, 38 } },
		noticeProfile = { push = 1.15, fov = 34, height = 1.6, frame = 1.15, pushIn = 0.86 },
		boltPassby = { ahead = 7, lateral = 4.5, height = 0.8, fov = { 52, 62 } },
		boltRear = { back = 3.4, lateral = 1.8, height = 0.55, fov = 64 },
		launchHeels = { back = 5.2, side = 1.25, height = 1.0, fov = 64 },
		launchFront = { ahead = { 4.2, 5.6 }, side = 1.6, height = -0.9, fov = 58 },
		heels = { back = 5.8, side = 1.3, height = 1.15, fov = 60 },
		track = { fov = 50, frame = 1.25, min = 9, max = 36, height = 2.4, lead = 1.5 },
		shoulder = { back = 3.8, side = 1.9, height = 1.35, fov = 56 },
		high = { back = 9.5, side = 2.6, height = 6.5, fov = 58 },
		front = { ahead = 6.5, side = 2.8, fov = 52 },
		dive = { lateral = 7.5, height = 1.3, fov = 46 },
		struggleSide = { lateral = 4.4, back = 2.2, height = 0.9, fov = { 40, 33 } },
		struggleFront = { ahead = 4.2, lateral = 3.2, height = 1.0, fov = { 46, 38 } },
		struggleLow = { back = 4.4, side = 2.4, height = 0.55, fov = { 50, 42 } },
		successOrbit = { speed = 0.42, radius = { 0.85, 1.05 }, height = { 1.6, 3.4 }, fov = 50 },
		successCrane = { speed = 0.15, radius = { 0.7, 1.35 }, height = { 0.6, 7 }, fov = { 44, 54 } },
		successHero = { ahead = { 6.5, 5 }, lateral = { 4.5, 3.5 }, height = 0.5, fov = 40 },
		failHold = { back = { 6.5, 8 }, side = 2.2, height = 1.3, fov = { 56, 44 } },
		failGround = { lateral = 5.5, back = 1.5, height = 0.45, fov = 50 },
	},
}

-- Shot lists per variant.
local INTRO_NOTICE = { "noticeOTS", "noticeProfile" }
local INTRO_BOLT = { "boltPassby", "boltRear" }
local INTRO_LAUNCH = { "launchHeels", "launchFront" }
local CHASE_ROTATIONS = {
	{ "heels", "track", "shoulder", "high", "heels", "track", "front" },
	{ "track", "heels", "high", "shoulder", "track", "heels", "front" },
	{ "shoulder", "track", "heels", "front", "high", "track" },
}
local STRUGGLE = { "struggleSide", "struggleFront" }
local SUCCESS = { "successOrbit", "successCrane", "successHero" }
local FAIL = { "failHold", "failGround" }

-- Types ---------------------------------------------------------------------------

export type Cine = {
	update: (self: Cine, dt: number, phase: Types.Phase, phaseTime: number) -> (),
	event: (self: Cine, name: string, data: { [string]: any }?) -> (),
	destroy: (self: Cine) -> (),
}

type Ctx = {
	p: Vector3, -- player root
	feet: Vector3, -- ground under the player
	a: Vector3, -- animal pivot (hooves)
	ac: Vector3, -- animal body centre
	aLook: Vector3,
	fwd: Vector3, -- smoothed travel direction (flat)
	right: Vector3,
	mid: Vector3,
	H: number,
	L: number,
	W: number,
	dist: number, -- player root to animal centre
	speed: number,
	gap: number,
	aspect: number,
	camPos: Vector3,
	progress: number, -- finale presses 0..1
}

type Out = {
	pos: Vector3,
	look: Vector3,
	fov: number,
	focus: Vector3,
	anchor: Vector3, -- collision rays go from here to the camera
	speedFov: number,
	dofFar: number,
	dofRadius: number,
}

type Mem = { [string]: any }
type ShotFn = (c: Ctx, t: number, m: Mem) -> Out
type Shot = { phase: Types.Phase, fn: ShotFn }

type Blended = {
	cf: CFrame,
	fov: number,
	focus: Vector3,
	anchor: Vector3,
	speedFov: number,
	dofFar: number,
	dofRadius: number,
}

-- Shot helpers ----------------------------------------------------------------------

local lerp = Util.lerp

local function out(pos: Vector3, look: Vector3, fov: number, focus: Vector3, anchor: Vector3, speedFov: number?, dofFar: number?, dofRadius: number?): Out
	return {
		pos = pos,
		look = look,
		fov = fov,
		focus = focus,
		anchor = anchor,
		speedFov = speedFov or 0,
		dofFar = dofFar or 0.25,
		dofRadius = dofRadius or 8,
	}
end

local function atY(v: Vector3, y: number): Vector3
	return Vector3.new(v.X, y, v.Z)
end

local function frozenDir(m: Mem, key: string, value: Vector3): Vector3
	local v = m[key]
	if typeof(v) == "Vector3" then
		return v
	end
	m[key] = value
	return value
end

local function side(m: Mem): number
	return if m.side == -1 then -1 else 1
end

local function orbitStart(m: Mem, c: Ctx, centre: Vector3): number
	if type(m.ang) ~= "number" then
		local off = c.camPos - centre
		m.ang = math.atan2(off.Z, off.X)
	end
	return m.ang
end

local S = TUNING.shots
local SHOTS: { [string]: Shot } = {}

-- Intro ------------------------------------------------------------------------------

SHOTS.noticeOTS = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.noticeOTS
		local e = Util.smootherstep(t / k.push)
		local toA = frozenDir(m, "toA", Util.flat(c.ac - c.p, c.fwd))
		local r = toA:Cross(UP)
		local pos = c.p - toA * lerp(k.back[1], k.back[2], e) + r * (k.side * side(m)) + UP * lerp(k.height[1], k.height[2], e)
		return out(pos, c.ac + UP * (c.H * 0.05), lerp(k.fov[1], k.fov[2], e), c.ac, c.p, 0, 0.45, math.max(3, c.H * 0.6))
	end,
}

SHOTS.noticeProfile = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.noticeProfile
		local e = Util.smootherstep(t / k.push)
		local toA = frozenDir(m, "toA", Util.flat(c.ac - c.p, c.fwd))
		local r = toA:Cross(UP)
		local span = c.dist + c.L * 0.5 + 2
		local d = math.clamp(Util.frameDistance(span, k.fov, c.aspect) * k.frame, 7, 30) * lerp(1, k.pushIn, e)
		local pos = atY(c.mid + r * side(m) * d, c.feet.Y + k.height)
		-- Rack focus from the player to the animal.
		return out(pos, c.mid + UP * 0.3, k.fov, c.p:Lerp(c.ac, e), c.mid, 0, 0.5, 4)
	end,
}

SHOTS.boltPassby = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.boltPassby
		local pos = m.pos
		if typeof(pos) ~= "Vector3" then
			-- A fixed low camera ahead of the animal and to the side: it
			-- thunders past and the camera whips to follow it.
			local dir = Util.flat(c.ac - c.p, c.fwd)
			local r = dir:Cross(UP)
			pos = atY(c.a + dir * (c.L * 0.5 + k.ahead) + r * side(m) * (c.W * 0.5 + k.lateral), c.a.Y + k.height)
			m.pos = pos
		end
		local p = pos :: Vector3
		local fov = lerp(k.fov[1], k.fov[2], Util.smoothstep(t / 0.6))
		return out(p, c.ac + UP * (c.H * 0.1), fov, c.ac, c.ac, 0, 0.35, c.L * 0.6 + 2)
	end,
}

SHOTS.boltRear = {
	phase = "intro",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.boltRear
		local dir = frozenDir(m, "dir", Util.flat(c.ac - c.p, c.fwd))
		local r = dir:Cross(UP)
		local pos = atY(c.a - dir * (c.L * 0.5 + k.back) + r * side(m) * k.lateral, c.a.Y + k.height)
		return out(pos, c.ac + dir * 6 + UP * 0.2, k.fov, c.ac, c.ac, 0.3, 0.3, c.L)
	end,
}

SHOTS.launchHeels = {
	phase = "intro",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.launchHeels
		local pos = c.feet - c.fwd * k.back + c.right * side(m) * k.side + UP * k.height
		return out(pos, c.ac + UP * 0.2, k.fov, c.ac, c.p, 1, 0.25, c.dist * 0.6 + 3)
	end,
}

SHOTS.launchFront = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.launchFront
		local e = Util.smoothstep(t / 0.8)
		local pos = c.p + c.fwd * lerp(k.ahead[1], k.ahead[2], e) + c.right * side(m) * k.side + UP * k.height
		return out(pos, c.p + UP * 0.4, k.fov, c.p, c.p, 0.4, 0.4, 3)
	end,
}

-- Chase ------------------------------------------------------------------------------

SHOTS.heels = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.heels
		local pos = c.feet - c.fwd * k.back + c.right * side(m) * k.side + UP * k.height
		local look = c.ac + UP * (c.H * 0.1) + c.fwd * 2
		return out(pos, look, k.fov, c.ac, c.p, 1, 0.25, math.clamp(c.dist * 0.6 + 3, 5, 25))
	end,
}

SHOTS.track = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.track
		local span = c.dist + c.L * 0.5 + 3
		local d = math.clamp(Util.frameDistance(span, k.fov, c.aspect) * k.frame, k.min, k.max)
		local pos = atY(c.mid + c.right * side(m) * d + c.fwd * k.lead, c.feet.Y + k.height)
		return out(pos, c.mid + c.fwd * 1.2 + UP * 0.2, k.fov, c.mid, c.mid, 0.5, 0.3, math.clamp(span * 0.6, 5, 40))
	end,
}

SHOTS.shoulder = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.shoulder
		local pos = c.p - c.fwd * k.back + c.right * side(m) * k.side + UP * k.height
		return out(pos, c.ac + UP * (c.H * 0.05), k.fov, c.ac, c.p, 0.8, 0.3, math.clamp(c.dist * 0.5 + 3, 4, 20))
	end,
}

SHOTS.high = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.high
		local pos = c.p - c.fwd * k.back + UP * k.height + c.right * side(m) * k.side
		return out(pos, c.ac + c.fwd * 3, k.fov, c.mid, c.p + UP, 0.7, 0.2, math.clamp(c.dist + 6, 8, 40))
	end,
}

SHOTS.front = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.front
		local pos = atY(c.a + c.fwd * (c.L * 0.5 + k.ahead) - c.right * side(m) * k.side, c.a.Y + c.H * 0.45 + 0.5)
		local look = c.p:Lerp(c.ac, 0.45) + UP * 0.3
		return out(pos, look, k.fov, c.ac, c.ac, 0.4, 0.3, c.dist * 0.5 + c.L * 0.5 + 2)
	end,
}

-- Finale ------------------------------------------------------------------------------

SHOTS.dive = {
	phase = "finale",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.dive
		local pos = atY(c.mid + c.right * side(m) * (c.W * 0.5 + k.lateral) - c.fwd * 0.5, c.feet.Y + k.height)
		return out(pos, c.mid + c.fwd * 0.8 + UP * 0.3, k.fov, c.mid, c.mid, 0.3, 0.4, 6)
	end,
}

-- Which side of the animal the player hangs on (camera goes on that side).
local function playerSide(m: Mem, c: Ctx): number
	if type(m.s) ~= "number" then
		local d = (c.p - c.a):Dot(c.right)
		m.s = if math.abs(d) < 0.3 then side(m) elseif d > 0 then 1 else -1
	end
	return m.s
end

SHOTS.struggleSide = {
	phase = "finale",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.struggleSide
		local s = playerSide(m, c)
		local pos = c.p + c.right * s * (k.lateral + c.W * 0.3) - c.fwd * k.back + UP * k.height
		local fov = lerp(k.fov[1], k.fov[2], c.progress)
		return out(pos, c.p:Lerp(c.ac, 0.4) + UP * 0.5, fov, c.p, c.p, 0, 0.55, 3.5)
	end,
}

SHOTS.struggleFront = {
	phase = "finale",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.struggleFront
		local s = playerSide(m, c)
		local pos = atY(c.a + c.fwd * (c.L * 0.5 + k.ahead) + c.right * s * (c.W * 0.5 + k.lateral), c.a.Y + c.H * 0.2 + k.height)
		local fov = lerp(k.fov[1], k.fov[2], c.progress)
		local focus = c.p:Lerp(c.ac, 0.5)
		return out(pos, focus + UP * 0.4, fov, focus, c.ac, 0, 0.5, c.L * 0.5 + 2)
	end,
}

SHOTS.struggleLow = {
	phase = "finale",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.struggleLow
		local s = playerSide(m, c)
		local pos = atY(c.p - c.fwd * k.back + c.right * s * k.side, c.feet.Y + k.height)
		local fov = lerp(k.fov[1], k.fov[2], c.progress)
		return out(pos, c.p + c.fwd * 2 + UP * 1.3, fov, c.p, c.p, 0, 0.5, 4)
	end,
}

-- Success ------------------------------------------------------------------------------

local function successCentre(c: Ctx): (Vector3, number)
	local centre = c.p:Lerp(c.ac, 0.5)
	return centre, math.max(c.L, c.H) * 1.1 + 6
end

SHOTS.successOrbit = {
	phase = "success",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.successOrbit
		local centre, R = successCentre(c)
		local ang = orbitStart(m, c, centre) + side(m) * t * k.speed
		local e = Util.easeOutCubic(t / Config.SUCCESS_LENGTH)
		local horiz = Vector3.new(math.cos(ang), 0, math.sin(ang)) * R * lerp(k.radius[1], k.radius[2], e)
		local pos = atY(centre + horiz, c.feet.Y + lerp(k.height[1], k.height[2], e))
		return out(pos, centre + UP * 0.3, k.fov, centre, centre, 0, 0.4, R * 0.5)
	end,
}

SHOTS.successCrane = {
	phase = "success",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.successCrane
		local centre, R = successCentre(c)
		local ang = orbitStart(m, c, centre) - side(m) * t * k.speed
		local e = Util.smootherstep(t / Config.SUCCESS_LENGTH)
		local horiz = Vector3.new(math.cos(ang), 0, math.sin(ang)) * R * lerp(k.radius[1], k.radius[2], e)
		local pos = atY(centre + horiz, c.feet.Y + lerp(k.height[1], k.height[2], e))
		return out(pos, centre + UP * lerp(0.8, 0, e), lerp(k.fov[1], k.fov[2], e), centre, centre, 0, 0.35, R * 0.6)
	end,
}

SHOTS.successHero = {
	phase = "success",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.successHero
		local centre = successCentre(c)
		local dir = frozenDir(m, "dir", c.aLook)
		local r = dir:Cross(UP)
		local e = Util.smootherstep(t / Config.SUCCESS_LENGTH)
		local pos = atY(
			c.a + dir * (c.L * 0.5 + lerp(k.ahead[1], k.ahead[2], e)) + r * side(m) * lerp(k.lateral[1], k.lateral[2], e),
			c.a.Y + k.height
		)
		return out(pos, centre + UP * lerp(0.8, 1.2, e), k.fov, centre, centre, 0, 0.45, c.L * 0.6 + 2)
	end,
}

-- Fail -------------------------------------------------------------------------------------

SHOTS.failHold = {
	phase = "fail",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.failHold
		local dir = frozenDir(m, "dir", c.fwd)
		local r = dir:Cross(UP)
		local e = Util.smootherstep(t / Config.FAIL_LENGTH)
		local pos = c.p - dir * lerp(k.back[1], k.back[2], e) + r * side(m) * k.side + UP * k.height
		local look = c.p + dir * lerp(2, 6, e) + UP * 0.2
		return out(pos, look, lerp(k.fov[1], k.fov[2], e), c.p, c.p, 0, 0.45, 4)
	end,
}

SHOTS.failGround = {
	phase = "fail",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.failGround
		local dir = frozenDir(m, "dir", c.fwd)
		local r = dir:Cross(UP)
		local pos = atY(c.p + r * side(m) * k.lateral - dir * k.back, c.feet.Y + k.height)
		return out(pos, c.p + dir * 8 - UP * 0.6, k.fov, c.p, c.p, 0, 0.5, 4)
	end,
}

-- Cinematic --------------------------------------------------------------------------------

local function groundOffset(scene: Types.Scene): number
	local h = scene.humanoid
	local legs = if h.RigType == Enum.HumanoidRigType.R6 then 2 else h.HipHeight
	return legs + scene.root.Size.Y * 0.5
end

local function pick<T>(list: { T }, n: number): T
	return list[((n - 1) % #list) + 1]
end

function Cinematic.new(scene: Types.Scene): Cine
	local camera = scene.camera
	local rng = scene.rng
	local variant = math.max(1, math.floor(scene.variant or 1))

	local startFov = camera.FieldOfView
	local startCF = camera.CFrame
	camera.CameraType = Enum.CameraType.Scriptable

	local fx = Effects.new(scene)

	-- Raycasts ignore the character, the animal and our own effects.
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = true
	params.RespectCanCollide = true
	local filter: { Instance } = { scene.character, scene.animal }
	local fxFolder = fx:folder()
	if fxFolder then
		table.insert(filter, fxFolder)
	end
	params.FilterDescendantsInstances = filter

	-- The default camera hides the character in first person; keep it visible.
	local bodyParts: { BasePart } = {}
	for _, d in scene.character:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(bodyParts, d)
		end
	end

	local size = scene.animalSize
	local dead = false
	local timers = Util.timers()

	-- Per-chase choices.
	local baseSide = if rng:NextNumber() < 0.5 then -1 else 1
	local currentSide = baseSide
	local chaseRotation = pick(CHASE_ROTATIONS, rng:NextInteger(1, #CHASE_ROTATIONS))
	local chaseIndex = 0
	local frontUses = 0
	local grabbed = false
	local struggleStage = 0
	local progress = 0
	local requestedScale = 1
	local slowToken = 0
	local finaleReal = 0 -- real seconds into the finale

	-- Camera state.
	local fwd = Util.flat(scene.animalCF.Position - scene.playerCF.Position, Util.flat(scene.playerCF.LookVector))
	local bank = 0
	local trauma = 0
	local noiseT = rng:NextNumber(0, 100)
	local fovSmooth = startFov
	local fovPunch = Util.spring(0, TUNING.fovPunch.freq, TUNING.fovPunch.damp)
	local kick = Util.spring(0, TUNING.kick.freq, TUNING.kick.damp)
	local collideFrac = 1
	local snap = false
	local camPos = startCF.Position

	-- Shot state.
	local activeName = ""
	local active: Shot? = nil
	local activeT = 0
	local activeMem: Mem = {}
	local prev: Blended? = nil -- frozen relative to the player root
	local blendT, blendLen = 1, 1
	local last: Blended = {
		cf = startCF,
		fov = startFov,
		focus = startCF.Position + startCF.LookVector * 20,
		anchor = scene.playerCF.Position,
		speedFov = 0,
		dofFar = 0,
		dofRadius = 30,
	}
	local lastRoot = scene.playerCF.Position

	local function addTrauma(x: number)
		trauma = math.min(1, trauma + x)
	end

	local function setShot(name: string, blend: number, shotSide: number?)
		local shot = SHOTS[name]
		if not shot then
			return
		end
		-- Freeze where the camera is now (relative to the player) and blend from it.
		local root = lastRoot
		if blend > 0 then
			prev = {
				cf = last.cf - root,
				fov = last.fov,
				focus = last.focus - root,
				anchor = last.anchor - root,
				speedFov = last.speedFov,
				dofFar = last.dofFar,
				dofRadius = last.dofRadius,
			}
			blendT, blendLen = 0, blend
		else
			prev = nil
			blendT, blendLen = 1, 1
			snap = true
		end
		active = shot
		activeName = name
		activeT = 0
		activeMem = { side = shotSide or currentSide }
	end

	local function slowMo(spec: { number })
		slowToken += 1
		local token = slowToken
		requestedScale = spec[1]
		scene.setTimeScale(spec[1], spec[2])
		Util.after(timers, spec[3], function()
			if token == slowToken and not dead then
				requestedScale = 1
				scene.setTimeScale(1, spec[4])
			end
		end)
	end

	local function nextChaseShot(blend: number)
		local ck = TUNING.chase
		for _ = 1, #chaseRotation do
			chaseIndex += 1
			if rng:NextNumber() < ck.skipChance then
				chaseIndex += 1
			end
			local name = pick(chaseRotation, chaseIndex)
			if name == activeName then
				continue
			end
			if name == "front" and (scene.gap > ck.frontMaxGap or frontUses >= ck.frontMaxUses) then
				continue
			end
			if name == "front" then
				frontUses += 1
			end
			if rng:NextNumber() < ck.sideFlipChance then
				currentSide = -currentSide
			end
			setShot(name, blend)
			return
		end
		setShot(if activeName == "heels" then "track" else "heels", blend)
	end

	local function doGrab()
		if grabbed then
			return
		end
		grabbed = true
		struggleStage = 1
		-- Deliberate hard cut on the impact.
		setShot(pick(STRUGGLE, variant), 0)
		addTrauma(TUNING.trauma.grab)
		Util.kick(fovPunch, TUNING.punch.grab)
		Util.kick(kick, TUNING.kicks.grab)
		slowMo(TUNING.slowMo.grab)
		fx:event("grab", nil)
	end

	-- Default shot for a phase (if the Controller's event didn't set one).
	local function defaultShot(phase: Types.Phase)
		if phase == "intro" then
			setShot(pick(INTRO_NOTICE, variant), TUNING.blends.enter)
		elseif phase == "chase" then
			nextChaseShot(TUNING.blends.chaseStart)
		elseif phase == "finale" then
			if grabbed then
				setShot(pick(STRUGGLE, variant), TUNING.blends.struggleSwitch)
			else
				setShot("dive", TUNING.blends.dive, baseSide)
			end
		elseif phase == "success" then
			setShot(pick(SUCCESS, variant), TUNING.blends.success)
		elseif phase == "fail" then
			setShot(pick(FAIL, rng:NextInteger(1, #FAIL)), TUNING.blends.fail)
		end
	end

	-- Start blending from the gameplay camera right away.
	setShot(pick(INTRO_NOTICE, variant), TUNING.blends.enter)

	local function buildCtx(dt: number): Ctx
		local p = scene.playerCF.Position
		local feet = p - Vector3.new(0, groundOffset(scene), 0)
		local a = scene.animalCF.Position
		local H = math.max(size.Y, 1)
		local ac = a + UP * (H * 0.5)
		local v = scene.velocity
		local speed = Vector3.new(v.X, 0, v.Z).Magnitude
		local desired = if speed > 3 then Util.flat(v, fwd) else Util.flat(a - p, fwd)
		local before = fwd
		fwd = Util.flat(Util.dampV(fwd, desired, TUNING.fwdEase, dt), desired)
		-- Bank into turns.
		if dt > 0 then
			local yaw = math.atan2(before:Cross(fwd).Y, before:Dot(fwd)) / dt
			local b = TUNING.bank
			bank = Util.damp(bank, math.clamp(yaw * b.gain, -b.max, b.max), b.ease, dt)
		end
		local view = camera.ViewportSize
		return {
			p = p,
			feet = feet,
			a = a,
			ac = ac,
			aLook = Util.flat(scene.animalCF.LookVector, fwd),
			fwd = fwd,
			right = fwd:Cross(UP),
			mid = p:Lerp(ac, 0.5),
			H = H,
			L = math.max(size.Z, 1),
			W = math.max(size.X, 0.5),
			dist = (ac - p).Magnitude,
			speed = speed,
			gap = scene.gap,
			aspect = if view.Y > 0 then view.X / view.Y else 16 / 9,
			camPos = camPos,
			progress = progress,
		}
	end

	local function resolveCollision(anchor: Vector3, pos: Vector3, dt: number): Vector3
		local k = TUNING.collision
		local dir = pos - anchor
		local len = dir.Magnitude
		local frac = 1
		if len > 0.05 then
			local hit = workspace:Raycast(anchor, dir, params)
			if hit then
				frac = math.clamp((hit.Distance - k.padding) / len, math.min(k.minDistance / len, 1), 1)
			end
		end
		if snap then
			collideFrac = frac
			snap = false
		elseif frac < collideFrac then
			collideFrac = Util.damp(collideFrac, frac, k.easeIn, dt)
			collideFrac = math.min(collideFrac, frac + 0.15) -- never lag far inside a wall
		else
			collideFrac = Util.damp(collideFrac, frac, k.easeOut, dt)
		end
		local result = if len > 0.05 then anchor + dir * collideFrac else pos
		-- Keep above the ground right under the camera.
		local down = workspace:Raycast(result + Vector3.new(0, 1.5, 0), Vector3.new(0, -4, 0), params)
		if down and result.Y < down.Position.Y + k.groundClearance then
			result = Vector3.new(result.X, down.Position.Y + k.groundClearance, result.Z)
		end
		return result
	end

	local self = {} :: Cine

	function self:event(name: string, data: { [string]: any }?)
		if dead then
			return
		end
		local d: { [string]: any } = data or {}
		local ok, err = pcall(function()
			local T, P, K, B = TUNING.trauma, TUNING.punch, TUNING.kicks, TUNING.blends
			if name == "notice" then
				if not active or active.phase ~= "intro" then
					setShot(pick(INTRO_NOTICE, variant), B.enter)
				end
				addTrauma(T.notice)
			elseif name == "bolt" then
				setShot(pick(INTRO_BOLT, variant + rng:NextInteger(0, 1)), B.bolt)
				fx:whip(1)
				addTrauma(T.bolt)
				Util.kick(fovPunch, P.bolt)
				slowMo(TUNING.slowMo.bolt)
			elseif name == "launch" then
				setShot(pick(INTRO_LAUNCH, rng:NextInteger(1, #INTRO_LAUNCH)), B.launch)
				fx:whip(0.6)
				addTrauma(T.launch)
				Util.kick(fovPunch, P.launch)
				Util.kick(kick, K.launch)
			elseif name == "chaseStart" then
				chaseIndex = 0
				setShot(chaseRotation[1], B.chaseStart)
				chaseIndex = 1
			elseif name == "hit" then
				local perfect = d.quality == "Perfect"
				addTrauma(if perfect then T.hitPerfect else T.hitGood)
				Util.kick(fovPunch, if perfect then P.hitPerfect else P.hitGood)
				Util.kick(kick, if perfect then K.hitPerfect else K.hitGood)
				if perfect then
					slowMo(TUNING.slowMo.hitPerfect)
				end
				if active and active.phase == "chase" and activeT > TUNING.chase.minHold then
					nextChaseShot(B.chaseSwitch)
				end
			elseif name == "miss" then
				addTrauma(T.miss)
				Util.kick(fovPunch, P.miss)
				Util.kick(kick, K.miss)
				-- The side view reads the stumble and the gap opening best.
				if activeName ~= "track" then
					setShot("track", B.miss)
				elseif activeT > TUNING.chase.minHold then
					setShot("high", B.miss)
				end
			elseif name == "footstep" then
				if activeName == "heels" or activeName == "launchHeels" or activeName == "launchFront" then
					addTrauma(T.footstep)
				end
			elseif name == "finaleStart" then
				grabbed = false
				progress = 0
				setShot("dive", B.dive, baseSide)
			elseif name == "grab" then
				doGrab()
				return -- doGrab forwarded it already
			elseif name == "press" then
				local count = tonumber(d.count) or 0
				local presses = tonumber(d.presses) or Config.FINALE_PRESSES
				progress = Util.clamp01(count / math.max(presses, 1))
				local buck = scene.profile.cinematic.buck
				addTrauma(T.press + T.pressBuck * buck * progress)
				Util.kick(fovPunch, P.press)
				Util.kick(kick, K.press)
				if struggleStage == 1 and progress >= 0.5 then
					struggleStage = 2
					setShot(pick(STRUGGLE, variant + 1), B.struggleSwitch)
				elseif struggleStage == 2 and progress >= 0.85 then
					struggleStage = 3
					setShot("struggleLow", B.struggleSwitch)
				end
			elseif name == "success" then
				setShot(pick(SUCCESS, variant), B.success)
				addTrauma(T.success)
				Util.kick(fovPunch, P.success)
				slowMo(TUNING.slowMo.success)
			elseif name == "fail" then
				setShot(pick(FAIL, rng:NextInteger(1, #FAIL)), B.fail)
				addTrauma(T.fail)
				Util.kick(fovPunch, P.fail)
				slowMo(TUNING.slowMo.fail)
			end
			fx:event(name, data)
		end)
		if not ok then
			warn("[Farmerville] chase cinematic event " .. name .. ": " .. tostring(err))
		end
	end

	function self:update(rawDt: number, phase: Types.Phase, phaseTime: number)
		if dead then
			return
		end
		local dt = math.clamp(rawDt, 0, 0.1)
		local ts = math.max(scene.timeScale, 0)
		local sdt = dt * ts
		Util.stepTimers(timers, dt)
		-- phaseTime is in slowed time; the mash window opens FINALE_LEAD_IN real seconds in.
		finaleReal = if phase == "finale" then finaleReal + dt else 0

		-- Never leave slow motion running into the mash window.
		if phase == "finale" and finaleReal >= Config.FINALE_LEAD_IN - 0.2 and requestedScale < 1 then
			slowToken += 1
			requestedScale = 1
			scene.setTimeScale(1, 0.15)
		end
		if phase == "finale" and not grabbed and phaseTime > TUNING.grabFallback then
			doGrab()
		end

		-- Make sure the shot belongs to this phase (a missed event can't strand it).
		if not active or active.phase ~= phase then
			defaultShot(phase)
		elseif phase == "chase" and activeT > TUNING.chase.maxHold then
			nextChaseShot(TUNING.blends.chaseSwitch)
		end

		local c = buildCtx(dt)
		local root = c.p
		lastRoot = root

		local shot = active :: Shot
		activeT += sdt
		local o = shot.fn(c, activeT, activeMem)
		local cfNew = CFrame.lookAt(o.pos, o.look)
		local b: Blended = {
			cf = cfNew,
			fov = o.fov,
			focus = o.focus,
			anchor = o.anchor,
			speedFov = o.speedFov,
			dofFar = o.dofFar,
			dofRadius = o.dofRadius,
		}

		-- Blend from the frozen previous framing.
		local pv = prev
		if pv and blendT < 1 then
			blendT = math.min(1, blendT + dt * (0.5 + 0.5 * math.min(ts, 1)) / blendLen)
			local a = Util.smootherstep(blendT)
			local fromCF = pv.cf + root
			b = {
				cf = fromCF:Lerp(cfNew, a),
				fov = lerp(pv.fov, o.fov, a),
				focus = (pv.focus + root):Lerp(o.focus, a),
				anchor = (pv.anchor + root):Lerp(o.anchor, a),
				speedFov = lerp(pv.speedFov, o.speedFov, a),
				dofFar = lerp(pv.dofFar, o.dofFar, a),
				dofRadius = lerp(pv.dofRadius, o.dofRadius, a),
			}
			if blendT >= 1 then
				prev = nil
			end
		end
		last = b

		-- FOV: shot + speed + punch spring.
		local sr = TUNING.speedFovRange
		local speedK = Util.clamp01((c.speed - sr[1]) / (sr[2] - sr[1]))
		local speedPhase = if phase == "chase" or phase == "finale" or phase == "intro" then 1 else 0.3
		local fovTarget = b.fov + TUNING.speedFov * speedK * b.speedFov * speedPhase
		fovSmooth = if snap then fovTarget else Util.damp(fovSmooth, fovTarget, TUNING.fovEase, dt)
		Util.stepSpring(fovPunch, dt)
		Util.stepSpring(kick, dt)
		local fov = math.clamp(fovSmooth + fovPunch.value, TUNING.fovRange[1], TUNING.fovRange[2])

		-- Position: kick along the view, then keep out of walls / ground.
		local rot = b.cf - b.cf.Position
		local pos = b.cf.Position + b.cf.LookVector * kick.value
		pos = resolveCollision(b.anchor, pos, dt)

		-- Shake (trauma^2 Perlin) + handheld wobble + banking + finale dutch.
		trauma = math.max(0, trauma - TUNING.shake.decay * dt)
		noiseT += dt * (0.4 + 0.6 * math.min(ts, 1))
		local sh, hh = TUNING.shake, TUNING.handheld
		local s = trauma * trauma
		local handAmp = 1
		if phase == "finale" and grabbed then
			handAmp = 1 + 2.5 * scene.profile.cinematic.buck * (0.4 + 0.6 * progress)
		elseif phase == "chase" then
			handAmp = 1 + speedK
		end
		local function n(seed: number, f: number): number
			return math.noise(seed, noiseT * f, 0.37) * 2
		end
		local yaw = sh.yaw * s * n(1.1, sh.freq) + hh.yaw * handAmp * n(11.3, hh.freq)
		local pitch = sh.pitch * s * n(2.2, sh.freq) + hh.pitch * handAmp * n(12.7, hh.freq)
		local roll = sh.roll * s * n(3.3, sh.freq) + hh.roll * handAmp * n(13.1, hh.freq)
		if phase == "chase" or phase == "finale" then
			roll += bank
		end
		if phase == "finale" and grabbed then
			local buck = scene.profile.cinematic.buck
			roll += TUNING.finaleDutch * buck * (0.4 + 0.6 * progress) * math.sin(noiseT * 2.3)
		end
		local posShake = Vector3.new(n(4.4, sh.freq), n(5.5, sh.freq), 0) * (sh.pos * s)
			+ Vector3.new(n(14.2, hh.freq), n(15.9, hh.freq), 0) * (hh.pos * handAmp)

		local finalCF = CFrame.new(pos) * rot * CFrame.new(posShake) * CFrame.Angles(pitch, yaw, roll)
		camera.CameraType = Enum.CameraType.Scriptable
		camera.CFrame = finalCF
		camera.FieldOfView = fov
		camera.Focus = CFrame.new(b.focus)
		camPos = pos

		for _, part in bodyParts do
			if part.LocalTransparencyModifier ~= 0 then
				part.LocalTransparencyModifier = 0
			end
		end

		fx:setFocus((b.focus - pos).Magnitude, b.dofRadius, b.dofFar, 0)
		fx:update(dt, phase, phaseTime, finalCF)
	end

	function self:destroy()
		if dead then
			return
		end
		dead = true
		timers.list = {}
		pcall(function()
			fx:destroy()
		end)
		pcall(function()
			if requestedScale < 1 then
				scene.setTimeScale(1, 0)
			end
		end)
		pcall(function()
			camera.CameraType = Enum.CameraType.Custom
			camera.FieldOfView = startFov
			camera.CameraSubject = scene.humanoid
		end)
		table.clear(bodyParts)
	end

	return self
end

return Cinematic
