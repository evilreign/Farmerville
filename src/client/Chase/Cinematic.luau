--!strict
-- Camera director for the wild animal chase: action movie / anime camera
-- language. The Controller owns the timeline and moves the player and the
-- animal; every frame it calls cine:update(dt, phase, phaseTime) (after
-- updating the scene, dt in REAL seconds) and it calls cine:event(name, data)
-- for each event in Types.luau. This module:
--   * owns the camera (Scriptable) and plays shots per beat: smash cuts on
--     every hit, whip pans (very short blends + fx:whip), freeze frames and a
--     bullet-time orbit, a ground-skimming speed ramp on Perfect hits,
--   * layers crash / snap zooms (an underdamped FOV spring driven to a target
--     and released, so it overshoots), FOV punches, a dolly kick spring, roll
--     (dutch) kicks, a trauma based Perlin shake, handheld wobble that grows
--     with the gap (desperate when the animal pulls away) and a rodeo shake
--     on the finale that grows with every press,
--   * keeps the camera out of walls and above ground (raycasts),
--   * asks for slow motion through scene.setTimeScale and always releases it
--     (timers in real time; the mash window always starts at timeScale 1),
--   * forwards every event to Effects (plus "bulletTime" { duration }).
--
-- Beat sheet (all tunable in TUNING):
--   notice      blend in from gameplay, crash zoom on the animal
--   bolt        smash cut to a freeze frame (timeScale 0.05, 0.6 s real):
--               slow push-in or dutch hold on the animal's head, then a whip
--               pan into the bolt shot as time snaps back
--   launch      smash cut to the heels / front, FOV kick
--   hit         smash cut to the next angle in the rotation every time
--   dash        ground-skimming cam: speed ramp (near freeze -> fast),
--               heavy FOV kick and a dutch roll as the player bursts away
--   miss        whip pan to a wide angle, shake, zoom out ("uh oh")
--   finaleStart smash cut to the dive, then bullet time: near freeze and a
--               150 degree orbit around player + animal (~0.7 s real)
--   grab        smash cut back to normal speed on a tight two-shot
--   press       rodeo handheld that grows; punch-in on every 5th press;
--               the final press is a slow-mo crash zoom
--   success     hero shot: low angle orbit rising to a 3/4 heroic framing;
--               slow-mo hold + push-in on "cheer"
--   fail        hold as the animal leaves; on "impact" a quick cut + zoom
--               on the player face-planting
--
-- Shots are pure functions of the scene (positions read live every frame),
-- the scaled and real time since the shot started and a small per-shot
-- memory table. Variants: scene.variant picks the flavour, scene.rng the
-- chase rotation. Sizes come from scene.animalSize, never hard-coded.
--
-- destroy() restores the camera (Custom, old FOV, subject = humanoid), the
-- time scale and removes every effect. It is idempotent and safe mid-shot.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Types = require(script.Parent.Types)
local Effects = require(script.Parent.Effects)
local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Chase"):WaitForChild("Config"))
local Animals = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Animals"))

local Cinematic = {}

local UP = Vector3.yAxis
local BIG = 9 -- studs: shots stand further back from an animal longer or taller than this

-- Tuning ------------------------------------------------------------------------

local TUNING = {
	speedFov = 14, -- extra FOV at full chase speed (scaled per shot)
	speedFovRange = { 14, 30 }, -- studs/s mapped to 0..1
	fovEase = 9,
	fovRange = { 12, 110 },
	fwdEase = 4.5, -- how quickly the travel basis turns
	bank = { gain = 0.09, max = math.rad(11), ease = 4 }, -- roll into turns
	collision = { padding = 0.6, minDistance = 0.8, easeOut = 3, easeIn = 30, groundClearance = 4.5 }, -- never lower than this above the ground under the camera (grass hides lower shots)
	springs = {
		punch = { freq = 2.6, damp = 0.38 }, -- FOV punches (degrees, kicked)
		zoom = { freq = 3.4, damp = 0.42 }, -- crash / snap zooms (degrees, target driven, overshoots)
		kick = { freq = 2.2, damp = 0.5 }, -- dolly along the view (studs)
		dutch = { freq = 1.5, damp = 0.4 }, -- roll kicks (radians)
	},
	shake = {
		decay = 1.4, -- trauma per second
		freq = 17,
		yaw = math.rad(2.6),
		pitch = math.rad(2.4),
		roll = math.rad(3.6),
		pos = 0.36,
	},
	handheld = { freq = 0.6, yaw = math.rad(0.5), pitch = math.rad(0.4), roll = math.rad(0.55), pos = 0.07 },
	handheldGap = { 0.5, 2.8 }, -- chase handheld multiplier: animal close .. animal pulling away
	-- Rodeo shake on the struggle: amplitude = (base + grow * progress) * (0.5 + 0.5 * buck)
	rodeo = { base = 0.6, grow = 2.2, freq = 3.2, yaw = math.rad(1.6), pitch = math.rad(2.2), roll = math.rad(6), pos = 0.32 },
	trauma = {
		notice = 0.15,
		noticeZoom = 0.25,
		bolt = 0.3,
		boltWhip = 0.45,
		launch = 0.55,
		hitGood = 0.25,
		hitPerfect = 0.35,
		dash = 0.55,
		miss = 0.7,
		footstep = 0.06,
		bullet = 0.2,
		grab = 0.9,
		land = 0.45,
		press = 0.08,
		pressBuck = 0.16,
		pressFive = 0.3,
		finalPress = 0.7,
		success = 0.4,
		cheer = 0.3,
		fail = 0.4,
		impact = 0.75,
	},
	-- FOV punches (peak degrees, + = wider) and dolly kicks along the view (peak studs).
	punch = { boltWhip = 9, launch = 11, hitGood = 5, hitPerfect = 7, dash = 18, miss = 6, grab = 10, land = 4, press = 1.2, success = 6, fail = -3 },
	kicks = { launch = 1.6, hitGood = 0.9, hitPerfect = 1.3, dash = 2.2, miss = -2, grab = 1.2, land = 0.6, press = 0.25, impact = 0.8 },
	-- Crash / snap zooms: { FOV delta (negative = tighter), hold (real s) }.
	zooms = {
		notice = { -14, 0.6 },
		bolt = { -10, 0.55 },
		dash = { -9, 0.14 },
		grab = { -12, 0.22 },
		pressFive = { -7, 0.12 },
		finalPress = { -20, 0.55 },
		miss = { 16, 0.4 },
		impact = { -16, 0.9 },
		cheer = { -8, 0.7 },
	},
	noticeZoomDelay = 0.45, -- real s after "notice"
	-- Roll (dutch) kicks, peak radians.
	dutch = { boltWhip = math.rad(8), launch = math.rad(4), hit = math.rad(4), dash = math.rad(10), miss = math.rad(8), grab = math.rad(9), land = math.rad(4), pressFive = math.rad(6), impact = math.rad(7) },
	-- Slow motion beats: { scale, easeIn, hold (real s), easeOut }
	slowMo = {
		boltFreeze = { 0.05, 0.05, 0.6, 0.12 },
		dash = { 0.12, 0.02, 0.16, 0.05 }, -- the speed ramp: near stop, then slam back to full speed
		bullet = { 0.05, 0.06, 0.7, 0.04 }, -- hold is clamped so it ends before the mash window
		finalPress = { 0.15, 0.03, 0.45, 0.3 },
		success = { 0.4, 0.15, 0.4, 0.4 },
		cheer = { 0.3, 0.08, 0.6, 0.5 },
		fail = { 0.6, 0.1, 0.3, 0.3 },
		impact = { 0.2, 0.02, 0.3, 0.3 },
	},
	bullet = {
		delay = 0.12, -- real s after finaleStart (the player has left the ground)
		margin = 0.06, -- the bullet time ends this long before the mash guard
		minLength = 0.25, -- skip bullet time if less real time than this is left
	},
	mashGuard = 0.2, -- slow motion is forced off this long (real s) before the mash window
	grabFallback = 0.15, -- real s after FINALE_LEAD_IN: fake the grab if the event never came
	finalPressHold = 0.45, -- real s the final press crash zoom holds before the hero shot
	failImpactFallback = 1.3, -- scaled s into the fail phase: cut to the face-plant anyway
	blends = {
		enter = 0.8, -- from the gameplay camera into the first shot
		boltWhip = 0.16, -- whip pan out of the freeze frame
		chaseStart = 0.45,
		chaseSwitch = 0.5, -- timed switches without a hit
		miss = 0.14, -- whip pan
		bullet = 0.1,
		struggleSwitch = 0.3,
		success = 0.35,
		fail = 0.35,
	},
	chase = {
		minCutGap = 0.3, -- real s: never smash cut twice faster than this
		maxHold = 3.6, -- switch anyway after this long (scaled s)
		holds = { skim = 1.25, charge = 2.8, drone = 2.6 }, -- per-shot max holds
		skipChance = 0.3,
		sideFlipChance = 0.4,
		frontMaxGap = 0.6, -- the "looking back" shot only when the animal is this close
		frontMaxUses = 2,
		chargeMaxUses = 2,
	},
	shots = {
		noticeOTS = { push = 1.15, back = { 5.4, 3.8 }, side = 1.8, height = { 2.4, 2.0 }, fov = { 46, 38 } },
		noticeProfile = { push = 1.15, fov = 34, height = 5.6, frame = 1.15, pushIn = 0.86 },
		boltFreeze = { push = 0.6, dist = { 5, 2.8 }, back = 1.2, height = 1.4, low = -0.6, fov = { 42, 34 }, dutch = math.rad(14), lookToPlayer = 0.18 },
		boltPassby = { ahead = 7, lateral = 4.5, height = 4.6, fov = { 50, 66 } },
		boltRear = { back = 3.4, lateral = 1.8, height = 4.45, fov = 66 },
		launchHeels = { back = 4.6, side = 1.1, height = 4.5, fov = 66 },
		launchFront = { ahead = { 3.6, 6 }, side = 1.5, height = 1.4, fov = 60 },
		heels = { back = 4.4, side = 1.05, height = 4.45, fov = 64 }, -- low heel cam
		track = { fov = 50, frame = 1.25, min = 9, max = 36, height = 6.2, lead = 1.5 },
		wide = { fov = 38, frame = 2.8, min = 26, max = 75, height = 5.4, lead = 4 }, -- extreme wide side tracking
		shoulder = { back = 3.6, side = 1.9, height = 2.4, fov = 58 },
		drone = { height = 17, perDist = 0.5, maxHeight = 45, back = 5, side = 2.5, spin = 0.14, fov = 55 },
		charge = { ahead = 14, perSpeed = 0.6, lateral = 2.4, height = 4.8, fov = 46 },
		front = { ahead = 6.5, side = 2.8, fov = 54 },
		skim = { back = { 2.2, 6.5 }, side = 1.2, height = 4.35, ramp = 0.16, pull = 0.7, fov = { 60, 78 }, lookAhead = 8, lookUp = 1, roll = math.rad(7) },
		dive = { lateral = 7, height = 5.1, fov = 48 },
		bullet = { radius = 5, radiusMul = 0.8, sweep = math.rad(150), height = { 5, 6.2 }, fov = { 44, 36 }, roll = math.rad(6) },
		struggleSide = { lateral = 3.6, back = 1.8, height = 2.0, fov = { 40, 30 } },
		struggleFront = { ahead = 3.8, lateral = 2.8, height = 4.8, fov = { 46, 36 } },
		struggleLow = { back = 3.8, side = 2.2, height = 4.45, fov = { 48, 38 } },
		standoffWide = { fov = 38, frame = 1.05, height = 1.4, pushIn = 0.9, push = 4 },
		-- Both eye close-ups frame the eyes the same way (the pair spans `span`
		-- of the screen's width, centred), so the cut from one to the other
		-- lines up. `push` is the slow push-in over the shot.
		eyes = { fov = 22, span = 0.34, pushIn = 0.9, push = 1.6, minDist = 1.2 },
		standoffHip = { back = { 4.4, 3.8 }, side = 1.9, height = 0.1, fov = { 46, 40 }, push = 1.4 },
		heroRise = { time = 2.4, sweep = { math.rad(110), math.rad(140), math.rad(80) }, threeQuarter = 0.9, radius = { 0.75, 1.05 }, height = { 4.25, 5.4 }, lookUp = { 1.6, 0.9 }, fov = { 52, 42 }, roll = math.rad(6) },
		lassoWide = { fit = 0.95, extra = 5, back = 0.25, height = 3.2, time = 1.2, fov = { 50, 44 } },
		tugShoulder = { back = 4.2, side = 2.2, height = 3.4, fov = { 56, 50 } },
		tugFace = { ahead = 3, side = 3, height = 2.6, fov = { 50, 42 } },
		successCrane = { speed = 0.15, radius = { 0.7, 1.35 }, height = { 4.6, 8 }, fov = { 44, 54 } },
		failWatch = { back = 4.5, side = 2, height = 2.2, time = 1.5, fov = { 50, 32 } },
		failFace = { faceAhead = 1.2, faceUp = 1.0, front = 2.5, dist = { 6.5, 4.8 }, height = 4.6, push = 0.6, fov = { 44, 34 }, roll = math.rad(8) },
	},
}

-- Shot lists per variant.
local INTRO_NOTICE = { "noticeOTS", "noticeProfile" }
local INTRO_BOLT = { "boltPassby", "boltRear" }
local INTRO_LAUNCH = { "launchHeels", "launchFront" }
local CHASE_ROTATIONS = {
	{ "heels", "wide", "shoulder", "drone", "charge", "track", "heels", "front" },
	{ "track", "heels", "drone", "shoulder", "wide", "charge", "heels", "front" },
	{ "shoulder", "charge", "heels", "wide", "front", "drone", "track" },
}
local STRUGGLE = { "struggleSide", "struggleFront" }
local TUG = { "tugWide", "tugShoulder", "tugFace" }
local TUG_HOLD = 2.8 -- seconds before the tug cuts to another angle anyway

-- Math helpers (local so this module does not depend on Effects internals) -------

local function clamp01(x: number): number
	return if x < 0 then 0 elseif x > 1 then 1 else x
end

local function smoothstep(x: number): number
	x = clamp01(x)
	return x * x * (3 - 2 * x)
end

local function smootherstep(x: number): number
	x = clamp01(x)
	return x * x * x * (x * (x * 6 - 15) + 10)
end

local function easeOutCubic(x: number): number
	local i = 1 - clamp01(x)
	return 1 - i * i * i
end

local function lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end

local function damp(a: number, b: number, rate: number, dt: number): number
	return a + (b - a) * (1 - math.exp(-rate * dt))
end

local function dampV(a: Vector3, b: Vector3, rate: number, dt: number): Vector3
	return a:Lerp(b, 1 - math.exp(-rate * dt))
end

local function finite(x: number): boolean
	return x == x and x ~= math.huge and x ~= -math.huge
end

local function finiteV(v: Vector3): boolean
	return finite(v.X) and finite(v.Y) and finite(v.Z)
end

-- Horizontal unit vector (fallback if the input is (near) vertical / zero).
local function flat(v: Vector3, fallback: Vector3?): Vector3
	local f = Vector3.new(v.X, 0, v.Z)
	if f.Magnitude < 1e-4 or not finiteV(f) then
		return fallback or Vector3.new(0, 0, -1)
	end
	return f.Unit
end

-- Distance at which a span of `span` studs fills the screen width.
local function frameDistance(span: number, fovDeg: number, aspect: number): number
	local halfTan = math.tan(math.rad(fovDeg) * 0.5) * math.max(aspect, 0.5)
	return (span * 0.5) / math.max(halfTan, 0.05)
end

-- Distance at which something `height` studs tall fills the screen's height,
-- with room to spare: tall animals need more than their length asks for.
local function heightDistance(height: number, fovDeg: number): number
	return height * 0.65 / math.tan(math.rad(fovDeg) * 0.5)
end

-- CFrame.lookAt that never produces NaN (identical points, vertical views).
local function safeLookAt(pos: Vector3, target: Vector3, fallbackDir: Vector3): CFrame
	local d = target - pos
	if d.Magnitude < 1e-3 or not finiteV(d) then
		d = fallbackDir
	end
	local u = d.Unit
	if math.abs(u.Y) > 0.995 then
		return CFrame.lookAt(pos, pos + u, flat(fallbackDir, Vector3.new(0, 0, -1)))
	end
	return CFrame.lookAt(pos, pos + u)
end

type Spring = { value: number, velocity: number, target: number, freq: number, damp: number }

local function spring(spec: { freq: number, damp: number }): Spring
	return { value = 0, velocity = 0, target = 0, freq = spec.freq, damp = spec.damp }
end

local function stepSpring(s: Spring, dt: number)
	local steps = math.max(1, math.ceil(dt / (1 / 240)))
	local h = dt / steps
	local w = s.freq * math.pi * 2
	for _ = 1, steps do
		local acc = w * w * (s.target - s.value) - 2 * s.damp * w * s.velocity
		s.velocity += acc * h
		s.value += s.velocity * h
	end
	if not finite(s.value) or not finite(s.velocity) then
		s.value, s.velocity = s.target, 0
	end
end

-- Kicks a spring so its first overshoot peaks at about `peak`.
local function kick(s: Spring, peak: number)
	local z = math.clamp(s.damp, 0.01, 0.99)
	local w = s.freq * math.pi * 2
	local wd = math.sqrt(1 - z * z)
	local f = math.exp(-z / wd * math.atan2(wd, z))
	s.velocity += peak * w / f
end

type Timer = { left: number, fn: () -> () }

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
	rt: number, -- real seconds since the shot started
	pEyes: CFrame, -- player's eye line, facing where the head faces
	aEyes: CFrame, -- animal's eye line (estimated), facing where it faces
	pEyeGap: number, -- studs between the player's eyes
	aEyeGap: number, -- ...and the animal's
	big: number, -- 1 for an animal up to about a horse's size, more for bigger ones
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
	roll: number, -- dutch angle (radians)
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
	roll: number,
}

-- Shot helpers ----------------------------------------------------------------------

local function out(pos: Vector3, look: Vector3, fov: number, focus: Vector3, anchor: Vector3, speedFov: number?, dofFar: number?, dofRadius: number?, roll: number?): Out
	return {
		pos = pos,
		look = look,
		fov = fov,
		focus = focus,
		anchor = anchor,
		speedFov = speedFov or 0,
		dofFar = dofFar or 0.25,
		dofRadius = dofRadius or 8,
		roll = roll or 0,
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
		m.ang = if Vector3.new(off.X, 0, off.Z).Magnitude > 1e-3 then math.atan2(off.Z, off.X) else math.atan2(-c.fwd.Z, -c.fwd.X)
	end
	return m.ang
end

local function ring(ang: number): Vector3
	return Vector3.new(math.cos(ang), 0, math.sin(ang))
end

-- For a camera close behind the player: tilts (and widens) a shot just enough
-- to keep both the player and the top of the animal in frame. Nothing changes
-- while they fit, so only tall and giant animals are affected.
local FRAME_MARGIN = math.rad(3)
local FRAME_WIDEST = math.rad(84)
local function bothInFrame(c: Ctx, pos: Vector3, look: Vector3, fov: number): (Vector3, number)
	local y = math.max(pos.Y, c.feet.Y + TUNING.collision.groundClearance) -- where it ends up (resolveCollision)
	local function pitchTo(at: Vector3): number
		return math.atan2(at.Y - y, math.max(Vector3.new(at.X - pos.X, 0, at.Z - pos.Z).Magnitude, 0.1))
	end
	-- The top over its feet, or over its front when that is nearer.
	local crown = c.a + UP * (c.H * 0.92)
	local top = math.max(pitchTo(crown), pitchTo(crown + c.aLook * (c.L * 0.35)))
	local low = pitchTo(c.p + UP * 0.5)
	local half = math.rad(fov) / 2 - FRAME_MARGIN
	if (top - low) / 2 > half then
		half = math.min((top - low) / 2, FRAME_WIDEST / 2 - FRAME_MARGIN)
		fov = math.max(fov, math.deg(half + FRAME_MARGIN) * 2)
	end
	local now = pitchTo(look)
	local want = if top - half >= low + half then (top + low) / 2 else math.clamp(now, top - half, low + half)
	if want == now then
		return look, fov
	end
	local reach = Vector3.new(look.X - pos.X, 0, look.Z - pos.Z)
	return atY(pos + reach, y + reach.Magnitude * math.tan(want)), fov
end

local S = TUNING.shots
local SHOTS: { [string]: Shot } = {}

-- Standoff -----------------------------------------------------------------------------

-- Wide, low side-on two-shot: player and animal at opposite edges, the
-- ground and sky between them. Creeps in slowly.
SHOTS.standoffWide = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.standoffWide
		local toA = frozenDir(m, "toA", flat(c.ac - c.p, c.fwd))
		local r = toA:Cross(UP)
		local span = c.dist + c.L * 0.5 + 3
		local d = math.clamp(frameDistance(span, k.fov, c.aspect) * k.frame, 9, 40 * c.big)
		d = math.max(d, heightDistance(c.H, k.fov)) * lerp(1, k.pushIn, smoothstep(t / k.push))
		local pos = atY(c.mid + r * side(m) * d, c.feet.Y + k.height)
		return out(pos, c.mid + UP * (c.H * 0.25), k.fov, c.mid, c.mid, 0, 0.5, 6)
	end,
}

-- How far back to stand for a pair of eyes `gap` studs apart to span
-- S.eyes.span of the screen's width.
local function eyeDistance(gap: number, aspect: number): number
	local k = S.eyes
	local halfW = math.tan(math.rad(k.fov) / 2) * math.max(aspect, 0.5)
	return math.max(k.minDist, gap / (k.span * 2 * halfW))
end

-- Extreme close-up of the player's eyes (the screen closes to a strip).
SHOTS.eyesPlayer = {
	phase = "intro",
	fn = function(c: Ctx, t: number, _m: Mem): Out
		local k = S.eyes
		local eyes = c.pEyes
		local d = eyeDistance(c.pEyeGap, c.aspect) * lerp(1, k.pushIn, smoothstep(t / k.push))
		local pos = eyes.Position + eyes.LookVector * d
		return out(pos, eyes.Position, k.fov, eyes.Position, eyes.Position, 0, 0.2, 0.4)
	end,
}

-- And the animal's, staring back.
SHOTS.eyesAnimal = {
	phase = "intro",
	fn = function(c: Ctx, t: number, _m: Mem): Out
		local k = S.eyes
		local eyes = c.aEyes
		local d = eyeDistance(c.aEyeGap, c.aspect) * lerp(1, k.pushIn, smoothstep(t / k.push))
		local pos = eyes.Position + eyes.LookVector * d
		return out(pos, eyes.Position, k.fov, eyes.Position, eyes.Position, 0, 0.2, 0.6)
	end,
}

-- Low over the player's hip (the rope hand twitching), the animal ahead.
SHOTS.standoffHip = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.standoffHip
		local toA = frozenDir(m, "toA", flat(c.ac - c.p, c.fwd))
		local r = toA:Cross(UP)
		local e = smoothstep(t / k.push)
		local pos = c.p + (r * k.side - toA * lerp(k.back[1], k.back[2], e)) * c.big + UP * k.height
		local look, fov = bothInFrame(c, pos, c.ac + UP * (c.H * 0.1), lerp(k.fov[1], k.fov[2], e))
		return out(pos, look, fov, c.ac, c.p, 0, 0.45, math.max(3, c.dist))
	end,
}

-- Intro ------------------------------------------------------------------------------

SHOTS.noticeOTS = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.noticeOTS
		local e = smootherstep(t / k.push)
		local toA = frozenDir(m, "toA", flat(c.ac - c.p, c.fwd))
		local r = toA:Cross(UP)
		local pos = c.p - toA * lerp(k.back[1], k.back[2], e) + r * (k.side * side(m)) + UP * lerp(k.height[1], k.height[2], e)
		return out(pos, c.ac + UP * (c.H * 0.05), lerp(k.fov[1], k.fov[2], e), c.ac, c.p, 0, 0.45, math.max(3, c.H * 0.6))
	end,
}

SHOTS.noticeProfile = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.noticeProfile
		local e = smootherstep(t / k.push)
		local toA = frozenDir(m, "toA", flat(c.ac - c.p, c.fwd))
		local r = toA:Cross(UP)
		local span = c.dist + c.L * 0.5 + 2
		local d = math.clamp(frameDistance(span, k.fov, c.aspect) * k.frame, 7, 30) * lerp(1, k.pushIn, e)
		local pos = atY(c.mid + r * side(m) * d, c.feet.Y + k.height)
		-- Rack focus from the player to the animal.
		return out(pos, c.mid + UP * 0.3, k.fov, c.p:Lerp(c.ac, e), c.mid, 0, 0.5, 4)
	end,
}

-- Freeze frame on the bolt: close on the animal's head (real-time push-in, or
-- a hard dutch hold on style 2), the player soft in the background.
SHOTS.boltFreeze = {
	phase = "intro",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.boltFreeze
		local dir = frozenDir(m, "dir", flat(c.ac - c.p, c.fwd))
		local r = dir:Cross(UP)
		local s = side(m)
		local dutchStyle = m.style == 2
		local head = c.aEyes.Position
		local e = if dutchStyle then 0.35 * smoothstep(c.rt / k.push) else smootherstep(c.rt / k.push)
		local pos = head + r * s * (c.W * 0.5 + lerp(k.dist[1], k.dist[2], e) * c.big) - dir * k.back * c.big + UP * (if dutchStyle then -k.low else k.height) * c.big
		-- A little towards the player, but never so far that the head leaves the frame.
		local aside = (c.p - head) * k.lookToPlayer
		local most = (pos - head).Magnitude * 0.25
		if aside.Magnitude > most then
			aside = aside.Unit * most
		end
		local look = head + aside
		local roll = s * k.dutch * (if dutchStyle then 1 else 0.3)
		return out(pos, look, lerp(k.fov[1], k.fov[2], e), head, c.ac, 0, 0.55, 2.5, roll)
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
			local dir = flat(c.ac - c.p, c.fwd)
			local r = dir:Cross(UP)
			pos = atY(c.a + dir * (c.L * 0.5 + k.ahead) + r * side(m) * (c.W * 0.5 + k.lateral), c.a.Y + k.height)
			m.pos = pos
		end
		local p = pos :: Vector3
		local fov = lerp(k.fov[1], k.fov[2], smoothstep(t / 0.6))
		return out(p, c.ac + UP * (c.H * 0.1), fov, c.ac, c.ac, 0, 0.35, c.L * 0.6 + 2)
	end,
}

SHOTS.boltRear = {
	phase = "intro",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.boltRear
		local dir = frozenDir(m, "dir", flat(c.ac - c.p, c.fwd))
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
		local e = smoothstep(t / 0.8)
		local pos = c.p + c.fwd * lerp(k.ahead[1], k.ahead[2], e) + c.right * side(m) * k.side + UP * k.height
		return out(pos, c.p + UP * 0.4, k.fov, c.p, c.p, 0.4, 0.4, 3)
	end,
}

-- Chase ------------------------------------------------------------------------------

-- Low heel cam: skims the ground behind the player, animal ahead.
SHOTS.heels = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.heels
		local pos = c.feet - c.fwd * k.back + c.right * side(m) * k.side + UP * k.height
		local look, fov = bothInFrame(c, pos, c.ac + UP * (c.H * 0.1) + c.fwd * 2, k.fov)
		return out(pos, look, fov, c.ac, c.p, 1, 0.25, math.clamp(c.dist * 0.6 + 3, 5, 25))
	end,
}

local function sideTrack(k: { fov: number, frame: number, min: number, max: number, height: number, lead: number }, c: Ctx, m: Mem): Out
	local span = c.dist + c.L * 0.5 + 3
	local d = math.clamp(frameDistance(span, k.fov, c.aspect) * k.frame, k.min, k.max * c.big)
	d = math.max(d, heightDistance(c.H, k.fov))
	local pos = atY(c.mid + c.right * side(m) * d + c.fwd * k.lead, c.feet.Y + k.height)
	local look = c.mid + c.fwd * 1.2 + UP * 0.2
	return out(pos, atY(look, math.max(look.Y, c.a.Y + c.H * 0.45)), k.fov, c.mid, c.mid, 0.5, 0.3, math.clamp(span * 0.6, 5, 40))
end

SHOTS.track = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		return sideTrack(S.track, c, m)
	end,
}

-- Extreme wide, low, side-on: the whole chase reads as a silhouette race.
SHOTS.wide = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		return sideTrack(S.wide, c, m)
	end,
}

SHOTS.shoulder = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.shoulder
		local pos = c.p - c.fwd * k.back + c.right * side(m) * k.side + UP * k.height
		local look, fov = bothInFrame(c, pos, c.ac + UP * (c.H * 0.05), k.fov)
		return out(pos, look, fov, c.ac, c.p, 0.8, 0.3, math.clamp(c.dist * 0.5 + 3, 4, 20))
	end,
}

-- Overhead "drone": high above, slowly rotating, looking almost straight down.
SHOTS.drone = {
	phase = "chase",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.drone
		local h = math.min(k.height + c.dist * k.perDist, k.maxHeight)
		-- Above the animal's back by enough to see all of it and the player.
		local whole = (c.dist + c.L) * 0.42 / math.tan(math.rad(k.fov) / 2)
		h = math.max(h, c.a.Y + c.H + whole - c.mid.Y)
		local off = -c.fwd * k.back + c.right * side(m) * k.side
		off = CFrame.Angles(0, side(m) * t * k.spin, 0):VectorToWorldSpace(off)
		local pos = c.mid + off + UP * h
		return out(pos, c.mid + c.fwd * 2, k.fov, c.mid, c.mid + UP * 2, 0.4, 0.2, math.clamp(c.dist + 6, 8, 40))
	end,
}

-- Fixed camera planted ahead on the path: the animal charges straight at it
-- and thunders past. Marks itself done once the animal is past.
SHOTS.charge = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.charge
		local pos = m.pos
		if typeof(pos) ~= "Vector3" then
			pos = atY(c.a + c.fwd * (c.L * 0.5 + k.ahead + c.speed * k.perSpeed) + c.right * side(m) * (c.W * 0.5 + k.lateral), c.a.Y + k.height)
			m.pos = pos
		end
		local p = pos :: Vector3
		if (p - c.a):Dot(c.fwd) < -c.L * 0.4 then
			m.done = true
		end
		local look = c.ac:Lerp(c.p, 0.25) + UP * 0.3
		return out(p, look, k.fov, c.ac, c.ac, 0.3, 0.35, c.L + 3)
	end,
}

-- Ahead of the animal, looking back at it and the player behind.
SHOTS.front = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.front
		local pos = atY(c.a + c.fwd * (c.L * 0.5 + k.ahead * c.big) - c.right * side(m) * k.side * c.big, c.a.Y + c.H * 0.45 + 0.5)
		local look = c.p:Lerp(c.ac, 0.45) + UP * 0.3
		return out(pos, look, k.fov, c.ac, c.ac, 0.4, 0.3, c.dist * 0.5 + c.L * 0.5 + 2)
	end,
}

-- Perfect hit "dash": ground-skimming camera right behind the player's heels.
-- During the ramp freeze it hugs them, then the player bursts away from it.
SHOTS.skim = {
	phase = "chase",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.skim
		local e = easeOutCubic((c.rt - k.ramp) / k.pull)
		local pos = atY(c.p - c.fwd * lerp(k.back[1], k.back[2], e) + c.right * side(m) * k.side, c.feet.Y + k.height)
		local look = c.p + c.fwd * k.lookAhead + UP * k.lookUp
		return out(pos, look, lerp(k.fov[1], k.fov[2], e), c.p, c.p, 1.2, 0.3, 6, side(m) * k.roll * (1 - 0.6 * e))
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

-- Bullet time: a fast orbit (real time) around the airborne player + animal.
SHOTS.bullet = {
	phase = "finale",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.bullet
		local centre = c.p:Lerp(c.ac, 0.5)
		local R = math.max(c.L, c.H) * k.radiusMul + k.radius
		local len = if type(m.len) == "number" then math.max(m.len, 0.1) else 0.7
		local e = smootherstep(c.rt / len)
		local ang = orbitStart(m, c, centre) + side(m) * k.sweep * e
		local pos = atY(centre + ring(ang) * R, c.feet.Y + lerp(k.height[1], k.height[2], e))
		return out(pos, centre + UP * 0.3, lerp(k.fov[1], k.fov[2], e), centre, centre, 0, 0.6, 3, side(m) * k.roll * math.sin(e * math.pi))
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

-- Hero shot: starts on the ground looking up, orbits and rises into a low
-- 3/4 front framing of the player and the caught animal (real time).
SHOTS.heroRise = {
	phase = "success",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.heroRise
		local centre = c.p:Lerp(c.ac, 0.45)
		local R0 = math.max(c.L, c.H) * 0.9 + 4
		local dir = frozenDir(m, "dir", c.aLook)
		-- On the flank the player stands at, or a big body hides them.
		if type(m.hside) ~= "number" then
			local across = (c.p - c.ac):Dot(dir:Cross(UP))
			m.hside = if math.abs(across) < 1 then side(m) elseif across > 0 then 1 else -1
		end
		local s = m.hside :: number
		local q = flat(dir + dir:Cross(UP) * s * k.threeQuarter, dir)
		local endAng = math.atan2(q.Z, q.X)
		local sweep = if type(m.sweep) == "number" then m.sweep else k.sweep[1]
		local e = easeOutCubic(c.rt / k.time)
		local ang = endAng - s * sweep * (1 - e)
		local fov = lerp(k.fov[1], k.fov[2], e)
		local R = math.max(R0 * lerp(k.radius[1], k.radius[2], e), heightDistance(c.H, fov))
		local pos = atY(centre + ring(ang) * R, c.feet.Y + lerp(k.height[1], k.height[2], e))
		local look = centre + UP * lerp(k.lookUp[1], k.lookUp[2], e)
		look = atY(look, math.max(look.Y, c.a.Y + c.H * 0.45))
		return out(pos, look, fov, centre, centre, 0, 0.45, R * 0.5, s * k.roll * (1 - e))
	end,
}

-- The lasso: a side-on two-shot from a little above, wide enough for the
-- player, the rope and the whole animal. It takes the side the camera is on.
SHOTS.lassoWide = {
	phase = "throw",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.lassoWide
		local mid = c.p:Lerp(c.ac, 0.5)
		local axis = flat(c.ac - c.p, c.fwd)
		local across = axis:Cross(UP)
		if type(m.lside) ~= "number" then
			m.lside = if (c.camPos - mid):Dot(across) >= 0 then 1 else -1
		end
		local s = m.lside :: number
		local span = (c.ac - c.p).Magnitude + c.L * 0.5 + c.H
		local R = span * k.fit + k.extra
		local e = smootherstep(math.min(t / k.time, 1))
		local pos = atY(mid + across * s * R * lerp(1.12, 1, e) - axis * R * k.back, c.feet.Y + k.height + c.H * 0.4)
		local look = mid + UP * (c.H * 0.35)
		return out(pos, look, lerp(k.fov[1], k.fov[2], e), mid, mid, 0, 0.4, R * 0.6)
	end,
}

-- The tug-of-war. Every shot keeps the player, the rope and the animal in
-- frame so what you press is what you see: the rope shortening on a haul, the
-- animal bolting to the side on a lunge.

-- Side-on two-shot (the lasso shot, held into the tug).
SHOTS.tugWide = {
	phase = "tug",
	fn = function(c: Ctx, t: number, m: Mem): Out
		return SHOTS.lassoWide.fn(c, t + S.lassoWide.time, m)
	end,
}

-- Low over the player's shoulder, down the rope to the animal.
SHOTS.tugShoulder = {
	phase = "tug",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.tugShoulder
		local axis = flat(c.ac - c.p, c.fwd)
		local across = axis:Cross(UP)
		local s = side(m)
		local pos = atY(c.p + (across * s * k.side - axis * k.back) * c.big, c.feet.Y + k.height)
		local look = c.p:Lerp(c.ac, 0.62) + UP * (c.H * 0.25)
		local e = smootherstep(math.min(t / 1.2, 1))
		local fov = lerp(k.fov[1], k.fov[2], e)
		look, fov = bothInFrame(c, pos, look, fov)
		return out(pos, look, fov, c.ac, c.p, 0, 0.3, math.clamp(c.dist * 0.6 + 3, 4, 30), s * math.rad(4))
	end,
}

-- From beside the animal, looking back up the rope at the player hauling.
SHOTS.tugFace = {
	phase = "tug",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.tugFace
		local axis = flat(c.ac - c.p, c.fwd)
		local across = axis:Cross(UP)
		local s = side(m)
		local R = c.L * 0.5 + c.W * 0.5
		local pos = atY(c.ac + axis * (R * 0.3 + k.ahead) + across * s * (R * 0.6 + k.side), c.feet.Y + k.height + c.H * 0.3)
		local look = c.p:Lerp(c.ac, 0.3) + UP * 1
		local e = smootherstep(math.min(t / 1.5, 1))
		return out(pos, look, lerp(k.fov[1], k.fov[2], e), c.p, c.ac, 0, 0.35, math.clamp(c.dist * 0.6 + 3, 4, 30))
	end,
}

SHOTS.successCrane = {
	phase = "success",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.successCrane
		local centre = c.p:Lerp(c.ac, 0.5)
		local R = math.max(c.L, c.H) * 1.1 + 6
		local ang = orbitStart(m, c, centre) - side(m) * t * k.speed
		local e = smootherstep(t / Config.SUCCESS_LENGTH)
		local pos = atY(centre + ring(ang) * R * lerp(k.radius[1], k.radius[2], e), c.feet.Y + lerp(k.height[1], k.height[2], e))
		return out(pos, centre + UP * lerp(0.8, 0, e), lerp(k.fov[1], k.fov[2], e), centre, centre, 0, 0.35, R * 0.6)
	end,
}

-- Fail -------------------------------------------------------------------------------------

-- The camera stays planted while the animal leaves; the lens follows it out.
SHOTS.failWatch = {
	phase = "fail",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.failWatch
		local dir = frozenDir(m, "dir", c.fwd)
		local r = dir:Cross(UP)
		local pos = m.pos
		if typeof(pos) ~= "Vector3" then
			pos = c.p - dir * k.back + r * side(m) * k.side + UP * k.height
			m.pos = pos
		end
		local e = smootherstep(t / k.time)
		local look = c.p:Lerp(c.ac, lerp(0.35, 0.8, e)) + UP * 0.3
		return out(pos :: Vector3, look, lerp(k.fov[1], k.fov[2], e), c.ac, c.p, 0, 0.45, 6)
	end,
}

-- Comic face-plant: low, in front of where the head lands.
SHOTS.failFace = {
	phase = "fail",
	fn = function(c: Ctx, _t: number, m: Mem): Out
		local k = S.failFace
		local dir = frozenDir(m, "dir", c.fwd)
		local r = dir:Cross(UP)
		local s = side(m)
		local face = atY(c.p + dir * k.faceAhead, c.feet.Y + k.faceUp)
		local e = smootherstep(c.rt / k.push)
		local pos = atY(face + dir * k.front + r * s * lerp(k.dist[1], k.dist[2], e), c.feet.Y + k.height)
		return out(pos, face, lerp(k.fov[1], k.fov[2], e), face, c.p, 0, 0.6, 2.5, s * k.roll)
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

	-- Forward an event to Effects (generic hook; guarded so a missing or
	-- failing handler never breaks the camera).
	local function fxEvent(name: string, data: { [string]: any }?)
		local f = fx :: any
		if f and f.event then
			local ok, err = pcall(f.event, f, name, data)
			if not ok then
				warn("[Farmerville] chase fx event " .. name .. ": " .. tostring(err))
			end
		end
	end

	-- Raycasts ignore the character, the animal and our own effects.
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.IgnoreWater = true
	params.RespectCanCollide = true
	local filter: { Instance } = { scene.character, scene.animal }
	local okFolder, fxFolder = pcall(function()
		return fx:folder()
	end)
	if okFolder and fxFolder then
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
	local timers: { Timer } = {}
	local function after(seconds: number, fn: () -> ())
		table.insert(timers, { left = seconds, fn = fn })
	end

	-- Per-chase choices.
	local baseSide = if rng:NextNumber() < 0.5 then -1 else 1
	local currentSide = baseSide
	local chaseRotation = pick(CHASE_ROTATIONS, rng:NextInteger(1, #CHASE_ROTATIONS))
	local chaseIndex = 0
	local frontUses, chargeUses = 0, 0
	local grabbed = false
	local struggleStage = 0
	local tugIndex = 1
	local progress = 0
	local requestedScale = 1
	local slowToken = 0
	local zoomToken = 0
	local curPhase: Types.Phase = "intro"
	local finaleReal = 0 -- real seconds into the finale
	local finalPressed = false
	local sinceFinalPress = math.huge
	local lockT = 0 -- real s: keep the current shot even if the phase changed
	local sinceCut = math.huge -- real s since the last smash cut
	local bulletActive = false

	-- Camera state.
	local fwd = flat(scene.animalCF.Position - scene.playerCF.Position, flat(scene.playerCF.LookVector))
	local bank = 0
	local trauma = 0
	local noiseT = rng:NextNumber(0, 100)
	local fovSmooth = startFov
	local fovPunch = spring(TUNING.springs.punch)
	local zoom = spring(TUNING.springs.zoom)
	local dolly = spring(TUNING.springs.kick)
	local dutch = spring(TUNING.springs.dutch)
	local collideFrac = 1
	local snap = false
	local camPos = startCF.Position
	local lastCF = startCF

	-- Shot state.
	local activeName = ""
	local active: Shot? = nil
	local activeT = 0 -- scaled
	local activeRT = 0 -- real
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
		roll = 0,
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
				roll = last.roll,
			}
			blendT, blendLen = 0, blend
		else
			-- Smash cut.
			prev = nil
			blendT, blendLen = 1, 1
			snap = true
			sinceCut = 0
		end
		active = shot
		activeName = name
		activeT = 0
		activeRT = 0
		activeMem = { side = shotSide or currentSide }
	end

	local function setScale(scale: number, ease: number)
		requestedScale = scale
		scene.setTimeScale(scale, ease)
	end

	-- Slow motion beat; the release always runs (real-time timer) unless a
	-- newer beat took over, and destroy() resets to 1 regardless.
	local function slowMo(spec: { number }, onRelease: (() -> ())?)
		-- Never slow down the mash window.
		if curPhase == "finale" and grabbed and not finalPressed then
			return
		end
		slowToken += 1
		local token = slowToken
		setScale(spec[1], spec[2])
		after(spec[3], function()
			if token == slowToken and not dead then
				setScale(1, spec[4])
				if onRelease then
					onRelease()
				end
			end
		end)
	end

	local function releaseSlowMo(ease: number)
		slowToken += 1
		if requestedScale < 1 then
			setScale(1, ease)
		end
	end

	-- Crash / snap zoom: drive the zoom spring to a FOV delta, release later.
	local function crashZoom(spec: { number })
		zoomToken += 1
		local token = zoomToken
		zoom.target = spec[1]
		after(spec[2], function()
			if token == zoomToken then
				zoom.target = 0
			end
		end)
	end

	local function dutchKick(angle: number)
		kick(dutch, angle * (if rng:NextNumber() < 0.5 then -1 else 1))
	end

	local function nextChaseShot(blend: number)
		local ck = TUNING.chase
		for _ = 1, #chaseRotation + 1 do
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
			if name == "charge" and chargeUses >= ck.chargeMaxUses then
				continue
			end
			if name == "front" then
				frontUses += 1
			elseif name == "charge" then
				chargeUses += 1
			end
			if rng:NextNumber() < ck.sideFlipChance then
				currentSide = -currentSide
			end
			setShot(name, blend)
			return
		end
		setShot(if activeName == "heels" then "wide" else "heels", blend)
	end

	local function doGrab()
		if grabbed then
			return
		end
		grabbed = true
		struggleStage = 1
		-- Smash cut back to full speed on the impact (the mash window starts now).
		bulletActive = false
		releaseSlowMo(0.03)
		setShot(pick(STRUGGLE, variant), 0)
		addTrauma(TUNING.trauma.grab)
		kick(fovPunch, TUNING.punch.grab)
		kick(dolly, TUNING.kicks.grab)
		crashZoom(TUNING.zooms.grab)
		dutchKick(TUNING.dutch.grab)
		fxEvent("grab", nil)
	end

	local function startBulletTime()
		if dead or grabbed or curPhase ~= "finale" then
			return
		end
		local b = TUNING.bullet
		local spec = TUNING.slowMo.bullet
		local len = math.min(spec[3], Config.FINALE_LEAD_IN - TUNING.mashGuard - b.margin - finaleReal)
		if len < b.minLength then
			return
		end
		bulletActive = true
		setShot("bullet", TUNING.blends.bullet, baseSide)
		activeMem.len = len
		addTrauma(TUNING.trauma.bullet)
		slowMo({ spec[1], spec[2], len, spec[4] }, function()
			bulletActive = false
		end)
		fxEvent("bulletTime", { duration = len })
	end

	local function startHero()
		if dead then
			return
		end
		local sweeps = S.heroRise.sweep
		setShot("heroRise", TUNING.blends.success, baseSide)
		activeMem.sweep = pick(sweeps, variant)
		kick(fovPunch, TUNING.punch.success)
		slowMo(TUNING.slowMo.success)
	end

	-- Default shot for a phase (if the Controller's event didn't set one).
	local function defaultShot(phase: Types.Phase)
		if phase == "intro" then
			setShot(pick(INTRO_NOTICE, variant), TUNING.blends.enter)
		elseif phase == "chase" then
			nextChaseShot(TUNING.blends.chaseStart)
		elseif phase == "throw" then
			setShot("lassoWide", TUNING.blends.success)
		elseif phase == "tug" then
			setShot("tugWide", TUNING.blends.success)
		elseif phase == "finale" then
			if grabbed then
				setShot(pick(STRUGGLE, variant), TUNING.blends.struggleSwitch)
			else
				setShot("dive", 0, baseSide)
			end
		elseif phase == "success" then
			setShot("heroRise", TUNING.blends.success, baseSide)
			activeMem.sweep = pick(S.heroRise.sweep, variant)
		elseif phase == "fail" then
			setShot("failWatch", TUNING.blends.fail)
		end
	end

	-- Start blending from the gameplay camera right away.
	setShot(pick(INTRO_NOTICE, variant), TUNING.blends.enter)

	-- Eye lines for the standoff close-ups.
	local headPart = scene.character:FindFirstChild("Head")
	local animalHead: Bone? = nil
	for _, d in scene.animal:GetDescendants() do
		if d:IsA("Bone") and d.Name == "Head" then
			animalHead = d
			break
		end
	end
	local animalEyeData: any = nil
	do
		local species = scene.animal:GetAttribute("Species")
		local spec = if type(species) == "string" then (Animals.SPECIES :: any)[species] else nil
		local e = spec and spec.eyes
		if e and typeof(e.restLeft) == "Vector3" and typeof(e.restRight) == "Vector3" then
			animalEyeData = e
		end
	end
	-- R15 heads are about 1.2 wide with the eyes about 0.36 apart, a
	-- little above the middle and on the front face.
	local playerEyeGap = if headPart and headPart:IsA("BasePart") then math.max((headPart :: BasePart).Size.X * 0.3, 0.2) else 0.36
	local animalEyeGap = 0.6 * math.max(size.Y, 1) * 0.15
	if animalEyeData then
		animalEyeGap = math.max(((animalEyeData.right :: Vector3) - (animalEyeData.left :: Vector3)).Magnitude * Animals.sizeOf(scene.animal), 0.05)
	end
	local function playerEyes(): CFrame
		local toAnimal = flat(scene.animalCF.Position - scene.playerCF.Position, scene.playerCF.LookVector)
		if headPart and headPart:IsA("BasePart") then
			-- The eyes as the head holds them (the standoff clip tilts it).
			local h = (headPart :: BasePart).CFrame
			local hs = (headPart :: BasePart).Size
			local face = flat(h.LookVector, toAnimal)
			local at = h.Position + h.UpVector * (hs.Y * 0.1) + h.LookVector * (hs.Z * 0.45)
			return CFrame.lookAt(at, at + face)
		end
		local at = scene.playerCF.Position + UP * 2.4
		return CFrame.lookAt(at, at + toAnimal)
	end
	local function animalEyes(): CFrame
		local face = flat(scene.playerCF.Position - scene.animalCF.Position, scene.animalCF.LookVector)
		local look = flat(scene.animalCF.LookVector, face)
		local H = math.max(size.Y, 1)
		local at: Vector3
		local eyes = animalEyeData
		if animalHead and eyes then
			-- Measured eye points (Animals.SPECIES.<S>.eyes): left/right are in
			-- the Head bone's own frame at size 1, so they follow the head as
			-- the Idle clip moves it.
			local mid = ((eyes.left :: Vector3) + (eyes.right :: Vector3)) * 0.5 * Animals.sizeOf(scene.animal)
			at = animalHead.TransformedWorldCFrame:PointToWorldSpace(mid)
		elseif animalHead then
			-- The Head bone sits at the throat latch: the eyes are ahead and above.
			at = animalHead.TransformedWorldCFrame.Position + look * (H * 0.12) + UP * (H * 0.07)
		else
			at = scene.animalCF.Position + look * (math.max(size.Z, 1) * 0.45) + UP * (H * 0.85)
		end
		return CFrame.lookAt(at, at + face)
	end

	local function buildCtx(dt: number): Ctx
		local p = scene.playerCF.Position
		local feet = p - Vector3.new(0, groundOffset(scene), 0)
		local a = scene.animalCF.Position
		local H = math.max(size.Y, 1)
		local ac = a + UP * (H * 0.5)
		local v = scene.velocity
		local speed = Vector3.new(v.X, 0, v.Z).Magnitude
		if not finite(speed) then
			speed = 0
		end
		local desired = if speed > 3 then flat(v, fwd) else flat(a - p, fwd)
		local before = fwd
		fwd = flat(dampV(fwd, desired, TUNING.fwdEase, dt), desired)
		-- Bank into turns.
		if dt > 0 then
			local yaw = math.atan2(before:Cross(fwd).Y, before:Dot(fwd)) / dt
			local b = TUNING.bank
			if finite(yaw) then
				bank = damp(bank, math.clamp(yaw * b.gain, -b.max, b.max), b.ease, dt)
			end
		end
		local view = camera.ViewportSize
		return {
			pEyes = playerEyes(),
			aEyes = animalEyes(),
			pEyeGap = playerEyeGap,
			aEyeGap = animalEyeGap,
			big = math.max(1, math.max(size.Z, H) / BIG),
			p = p,
			feet = feet,
			a = a,
			ac = ac,
			aLook = flat(scene.animalCF.LookVector, fwd),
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
			rt = activeRT,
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
		elseif frac < collideFrac then
			collideFrac = damp(collideFrac, frac, k.easeIn, dt)
			collideFrac = math.min(collideFrac, frac + 0.15) -- never lag far inside a wall
		else
			collideFrac = damp(collideFrac, frac, k.easeOut, dt)
		end
		local result = if len > 0.05 then anchor + dir * collideFrac else pos
		-- Keep above the ground right under the camera.
		-- Cast from well above so it still finds the ground when the shot dipped into it.
		local down = workspace:Raycast(result + Vector3.new(0, 20, 0), Vector3.new(0, -60, 0), params)
		if down and result.Y < down.Position.Y + k.groundClearance and down.Position.Y < result.Y + 8 then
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
		local forward = true
		local ok, err = pcall(function()
			local T, P, K, B, Z, D, SM = TUNING.trauma, TUNING.punch, TUNING.kicks, TUNING.blends, TUNING.zooms, TUNING.dutch, TUNING.slowMo
			if name == "standoffStart" then
				setShot("standoffWide", B.enter)
				addTrauma(T.notice * 0.3)
			elseif name == "standoffEyes" then
				-- Hard cuts, like the films.
				setShot(if d.who == "animal" then "eyesAnimal" else "eyesPlayer", 0)
			elseif name == "standoffWide" then
				setShot("standoffHip", 0)
			elseif name == "notice" then
				if not active or active.phase ~= "intro" then
					setShot(pick(INTRO_NOTICE, variant), B.enter)
				end
				addTrauma(T.notice)
				after(TUNING.noticeZoomDelay, function()
					if curPhase == "intro" and (activeName == "noticeOTS" or activeName == "noticeProfile") then
						crashZoom(Z.notice)
						addTrauma(T.noticeZoom)
					end
				end)
			elseif name == "bolt" then
				-- Smash into a freeze frame, then whip pan out as time snaps back.
				setShot("boltFreeze", 0)
				activeMem.style = if variant == 2 then 2 else 1
				crashZoom(Z.bolt)
				addTrauma(T.bolt)
				slowMo(SM.boltFreeze, function()
					if curPhase == "intro" and activeName == "boltFreeze" then
						setShot(pick(INTRO_BOLT, variant + rng:NextInteger(0, 1)), B.boltWhip)
						fx:whip(1)
						addTrauma(T.boltWhip)
						kick(fovPunch, P.boltWhip)
						dutchKick(D.boltWhip)
					end
				end)
			elseif name == "launch" then
				if activeName == "boltFreeze" then
					releaseSlowMo(0.05)
				end
				setShot(pick(INTRO_LAUNCH, rng:NextInteger(1, #INTRO_LAUNCH)), 0)
				fx:whip(0.6)
				addTrauma(T.launch)
				kick(fovPunch, P.launch)
				kick(dolly, K.launch)
				dutchKick(D.launch)
			elseif name == "chaseStart" then
				chaseIndex = 0
				setShot(chaseRotation[1], B.chaseStart)
				chaseIndex = 1
			elseif name == "hit" then
				local perfect = d.quality == "Perfect"
				addTrauma(if perfect then T.hitPerfect else T.hitGood)
				kick(fovPunch, if perfect then P.hitPerfect else P.hitGood)
				kick(dolly, if perfect then K.hitPerfect else K.hitGood)
				dutchKick(D.hit)
				-- Smash cut to a new angle on every hit.
				if curPhase == "chase" and sinceCut >= TUNING.chase.minCutGap then
					nextChaseShot(0)
				end
			elseif name == "dash" then
				-- Speed ramp: near stop on the ground-skimming cam, then slam to
				-- full speed with a heavy FOV kick and a dutch roll.
				if curPhase == "chase" then
					setShot("skim", 0)
				end
				crashZoom(Z.dash)
				addTrauma(T.dash * 0.4)
				slowMo(SM.dash, function()
					kick(fovPunch, P.dash)
					kick(dolly, K.dash)
					dutchKick(D.dash)
					addTrauma(T.dash)
				end)
			elseif name == "miss" then
				addTrauma(T.miss)
				kick(fovPunch, P.miss)
				kick(dolly, K.miss)
				dutchKick(D.miss)
				crashZoom(Z.miss)
				fx:whip(0.8)
				-- Whip pan to a wide angle that shows the gap opening.
				if curPhase == "chase" then
					currentSide = -currentSide
					setShot(if activeName ~= "wide" then "wide" else "track", B.miss)
				end
			elseif name == "footstep" then
				if activeName == "heels" or activeName == "skim" or activeName == "launchHeels" or activeName == "launchFront" then
					addTrauma(T.footstep)
				end
			elseif name == "finaleStart" then
				grabbed = false
				finalPressed = false
				progress = 0
				finaleReal = 0
				curPhase = "finale"
				setShot("dive", 0, baseSide)
				after(TUNING.bullet.delay, startBulletTime)
			elseif name == "grab" then
				doGrab()
				forward = false -- doGrab forwarded it already
			elseif name == "land" then
				addTrauma(T.land)
				kick(fovPunch, P.land)
				kick(dolly, K.land)
				dutchKick(D.land)
			elseif name == "press" then
				local count = tonumber(d.count) or 0
				local presses = tonumber(d.presses) or Config.FINALE_PRESSES
				presses = math.max(presses, 1)
				progress = clamp01(count / presses)
				local buck = scene.profile.cinematic.buck
				addTrauma(T.press + T.pressBuck * buck * progress)
				kick(fovPunch, P.press)
				kick(dolly, K.press)
				if count >= presses then
					-- Final press: slow-mo crash zoom.
					finalPressed = true
					sinceFinalPress = 0
					crashZoom(Z.finalPress)
					addTrauma(T.finalPress)
					slowMo(SM.finalPress)
				elseif count > 0 and count % 5 == 0 then
					crashZoom(Z.pressFive)
					addTrauma(T.pressFive)
					kick(dutch, D.pressFive * (if (count // 5) % 2 == 0 then 1 else -1))
				end
				if count < presses then
					if struggleStage == 1 and progress >= 0.5 then
						struggleStage = 2
						setShot(pick(STRUGGLE, variant + 1), 0)
					elseif struggleStage == 2 and progress >= 0.8 then
						struggleStage = 3
						setShot("struggleLow", 0)
					end
				end
			elseif name == "success" then
				curPhase = "success"
				addTrauma(T.success)
				if sinceFinalPress < 0.3 then
					-- Let the final press crash zoom land before the hero shot.
					lockT = TUNING.finalPressHold
					after(TUNING.finalPressHold, startHero)
				else
					startHero()
				end
			elseif name == "cheer" then
				addTrauma(T.cheer)
				crashZoom(Z.cheer)
				slowMo(SM.cheer)
			elseif name == "lassoSwing" then
				if activeName ~= "lassoWide" then
					setShot("lassoWide", B.success)
				end
			elseif name == "lassoThrow" then
				addTrauma(T.cheer * 0.5)
				kick(fovPunch, P.fail * 0.5)
			elseif name == "lassoTight" then
				addTrauma(T.cheer)
				crashZoom(Z.cheer)
			elseif name == "tugStart" then
				curPhase = "tug"
				tugIndex = 1
				setShot("tugWide", B.success)
				addTrauma(T.cheer)
			elseif name == "heave" then
				addTrauma(T.press)
				kick(fovPunch, P.press)
				kick(dolly, K.press)
			elseif name == "lunge" then
				-- Cut to an angle that shows it bolting to that side.
				-- Only angles from behind the rope, so the side it bolts to is
				-- the side of the screen the prompt is on.
				setShot(if activeName == "tugShoulder" then "tugWide" else "tugShoulder", 0, tonumber(d.dir) or currentSide)
				addTrauma(T.miss)
				kick(fovPunch, P.miss)
				dutchKick(D.miss)
			elseif name == "braced" then
				addTrauma(T.hitGood)
				kick(dolly, K.hitGood)
			elseif name == "slip" then
				addTrauma(T.miss + T.hitPerfect)
				crashZoom(Z.miss)
				kick(dolly, K.miss)
				dutchKick(D.miss)
				fx:whip(0.6)
			elseif name == "fail" then
				curPhase = "fail"
				setShot("failWatch", B.fail)
				addTrauma(T.fail)
				kick(fovPunch, P.fail)
				slowMo(SM.fail)
			elseif name == "impact" then
				if activeName ~= "failFace" then
					setShot("failFace", 0)
				end
				addTrauma(T.impact)
				kick(dolly, K.impact)
				crashZoom(Z.impact)
				dutchKick(D.impact)
				slowMo(SM.impact)
			end
		end)
		if not ok then
			warn("[Farmerville] chase cinematic event " .. name .. ": " .. tostring(err))
		end
		if forward then
			fxEvent(name, data)
		end
	end

	function self:update(rawDt: number, phase: Types.Phase, phaseTime: number)
		if dead then
			return
		end
		local dt = math.clamp(if finite(rawDt) then rawDt else 0, 0, 0.1)
		local ts = math.max(scene.timeScale, 0)
		local sdt = dt * ts
		curPhase = phase

		-- Timers (real time). Callbacks may add timers, so swap the list first.
		if #timers > 0 then
			local list = timers
			timers = {}
			for _, timer in list do
				timer.left -= dt
				if timer.left <= 0 then
					local ok, err = pcall(timer.fn)
					if not ok then
						warn("[Farmerville] chase cinematic timer: " .. tostring(err))
					end
				else
					table.insert(timers, timer)
				end
			end
		end
		if dead then
			return
		end

		-- phaseTime is in slowed time; the mash window opens FINALE_LEAD_IN real seconds in.
		finaleReal = if phase == "finale" then finaleReal + dt else 0
		sinceFinalPress += dt
		sinceCut += dt

		-- Never leave slow motion running into the mash window.
		if phase == "finale" and not finalPressed and finaleReal >= Config.FINALE_LEAD_IN - TUNING.mashGuard and requestedScale < 1 then
			bulletActive = false
			releaseSlowMo(0.1)
		end
		if phase == "finale" and not grabbed and finaleReal > Config.FINALE_LEAD_IN + TUNING.grabFallback then
			doGrab()
		end

		-- Make sure the shot belongs to this phase (a missed event can't strand it).
		if lockT > 0 then
			lockT -= dt
		elseif not active or active.phase ~= phase then
			defaultShot(phase)
		elseif phase == "chase" then
			local hold = (TUNING.chase.holds :: { [string]: number })[activeName] or TUNING.chase.maxHold
			if activeMem.done then
				nextChaseShot(0)
			elseif activeT > hold then
				nextChaseShot(TUNING.blends.chaseSwitch)
			end
		elseif phase == "tug" and activeRT > TUG_HOLD then
			tugIndex += 1
			setShot(pick(TUG, tugIndex), TUNING.blends.struggleSwitch)
		elseif phase == "fail" and activeName == "failWatch" and activeT > TUNING.failImpactFallback then
			setShot("failFace", 0)
			crashZoom(TUNING.zooms.impact)
		end

		local c = buildCtx(dt)
		local root = c.p
		lastRoot = root

		local shot = active :: Shot
		activeT += sdt
		activeRT += dt
		c.rt = activeRT
		local o = shot.fn(c, activeT, activeMem)
		local fallbackDir = c.fwd
		local cfNew = safeLookAt(o.pos, o.look, fallbackDir)
		local b: Blended = {
			cf = cfNew,
			fov = o.fov,
			focus = o.focus,
			anchor = o.anchor,
			speedFov = o.speedFov,
			dofFar = o.dofFar,
			dofRadius = o.dofRadius,
			roll = o.roll,
		}

		-- Blend from the frozen previous framing.
		local pv = prev
		if pv and blendT < 1 then
			blendT = math.min(1, blendT + dt * (0.5 + 0.5 * math.min(ts, 1)) / blendLen)
			local a = smootherstep(blendT)
			local fromCF = pv.cf + root
			b = {
				cf = fromCF:Lerp(cfNew, a),
				fov = lerp(pv.fov, o.fov, a),
				focus = (pv.focus + root):Lerp(o.focus, a),
				anchor = (pv.anchor + root):Lerp(o.anchor, a),
				speedFov = lerp(pv.speedFov, o.speedFov, a),
				dofFar = lerp(pv.dofFar, o.dofFar, a),
				dofRadius = lerp(pv.dofRadius, o.dofRadius, a),
				roll = lerp(pv.roll, o.roll, a),
			}
			if blendT >= 1 then
				prev = nil
			end
		end
		last = b

		-- FOV: shot + speed + punch + crash zoom.
		local sr = TUNING.speedFovRange
		local speedK = clamp01((c.speed - sr[1]) / (sr[2] - sr[1]))
		local speedPhase = if phase == "chase" or phase == "finale" or phase == "intro" then 1 else 0.3
		local fovTarget = b.fov + TUNING.speedFov * speedK * b.speedFov * speedPhase
		fovSmooth = if snap then fovTarget else damp(fovSmooth, fovTarget, TUNING.fovEase, dt)
		stepSpring(fovPunch, dt)
		stepSpring(zoom, dt)
		stepSpring(dolly, dt)
		stepSpring(dutch, dt)
		local fov = math.clamp(fovSmooth + fovPunch.value + zoom.value, TUNING.fovRange[1], TUNING.fovRange[2])
		if not finite(fov) then
			fovSmooth = startFov
			fov = startFov
		end

		-- Position: kick along the view, then keep out of walls / ground.
		local rot = b.cf - b.cf.Position
		local pos = b.cf.Position + b.cf.LookVector * dolly.value
		pos = resolveCollision(b.anchor, pos, dt)
		snap = false

		-- Shake (trauma^2 Perlin) + handheld wobble + banking + dutch + rodeo.
		trauma = math.max(0, trauma - TUNING.shake.decay * dt)
		noiseT += dt * (0.4 + 0.6 * math.min(ts, 1))
		local sh, hh = TUNING.shake, TUNING.handheld
		local s = trauma * trauma
		local handAmp = 1
		if phase == "chase" then
			local hg = TUNING.handheldGap
			handAmp = lerp(hg[1], hg[2], clamp01(c.gap)) * (0.7 + 0.5 * speedK)
		elseif bulletActive then
			handAmp = 0.2
		end
		local function n(seed: number, f: number): number
			return math.noise(seed, noiseT * f, 0.37) * 2
		end
		local yaw = sh.yaw * s * n(1.1, sh.freq) + hh.yaw * handAmp * n(11.3, hh.freq)
		local pitch = sh.pitch * s * n(2.2, sh.freq) + hh.pitch * handAmp * n(12.7, hh.freq)
		local roll = sh.roll * s * n(3.3, sh.freq) + hh.roll * handAmp * n(13.1, hh.freq) + b.roll + dutch.value
		if phase == "chase" or phase == "finale" or phase == "intro" then
			roll += bank
		end
		local posShake = Vector3.new(n(4.4, sh.freq), n(5.5, sh.freq), 0) * (sh.pos * s)
			+ Vector3.new(n(14.2, hh.freq), n(15.9, hh.freq), 0) * (hh.pos * handAmp)
		if grabbed and (phase == "finale" or (phase == "success" and lockT > 0)) then
			-- Rodeo: violent handheld that grows with every press.
			local rk = TUNING.rodeo
			local amp = (rk.base + rk.grow * progress) * (0.5 + 0.5 * scene.profile.cinematic.buck)
			yaw += rk.yaw * amp * n(21.7, rk.freq)
			pitch += rk.pitch * amp * n(22.3, rk.freq)
			roll += rk.roll * amp * n(23.9, rk.freq * 0.8)
			posShake += Vector3.new(n(24.1, rk.freq), n(25.3, rk.freq), 0) * (rk.pos * amp)
		end

		local finalCF = CFrame.new(pos) * rot * CFrame.new(posShake) * CFrame.Angles(pitch, yaw, roll)
		if not finiteV(finalCF.Position) or not finiteV(finalCF.LookVector) then
			finalCF = lastCF
		else
			lastCF = finalCF
			camPos = pos
		end
		camera.CameraType = Enum.CameraType.Scriptable
		camera.CFrame = finalCF
		camera.FieldOfView = fov
		camera.Focus = CFrame.new(b.focus)

		for _, part in bodyParts do
			if part.LocalTransparencyModifier ~= 0 then
				part.LocalTransparencyModifier = 0
			end
		end

		local okFx, errFx = pcall(function()
			fx:setFocus((b.focus - finalCF.Position).Magnitude, b.dofRadius, b.dofFar, 0)
			fx:update(dt, phase, phaseTime, finalCF)
		end)
		if not okFx then
			warn("[Farmerville] chase fx update: " .. tostring(errFx))
		end
	end

	function self:destroy()
		if dead then
			return
		end
		dead = true
		table.clear(timers)
		pcall(function()
			fx:destroy()
		end)
		pcall(function()
			slowToken += 1
			requestedScale = 1
			scene.setTimeScale(1, 0)
		end)
		pcall(function()
			-- Hand back from a normal over-the-shoulder framing, so the player
			-- camera doesn't inherit a low or steep cinematic angle (it keeps
			-- the pitch it is handed) and end up staring at the ground.
			local r = scene.root
			if r and r.Parent then
				local back = flat(r.CFrame.LookVector, Vector3.new(0, 0, -1))
				local head = r.Position + UP * 1.5
				camera.CFrame = CFrame.lookAt(head - back * 12 + UP * 4.5, head)
				camera.Focus = CFrame.new(head)
			end
			camera.CameraType = Enum.CameraType.Custom
			camera.FieldOfView = startFov
			camera.CameraSubject = scene.humanoid
		end)
		table.clear(bodyParts)
	end

	return self
end

return Cinematic
