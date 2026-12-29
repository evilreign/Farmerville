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
local FaceFrames = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Chase"):WaitForChild("FaceFrames"))
local restWorld = require(script.Parent.BoneRest)
local InTheWay = require(script.Parent.InTheWay)

local Cinematic = {}

local UP = Vector3.yAxis
local BIG = 9 -- studs: shots stand further back from an animal longer or taller than this

-- Tuning ------------------------------------------------------------------------

local TUNING = {
	speedFov = 14, -- extra FOV at full chase speed (scaled per shot)
	speedFovRange = { 14, 30 }, -- studs/s mapped to 0..1
	fovEase = 9,
	fovRange = { 4, 110 }, -- 4: the long lens on a small animal's eye
	fwdEase = 4.5, -- how quickly the travel basis turns
	bank = { gain = 0.09, max = math.rad(11), ease = 4 }, -- roll into turns
	collision = { padding = 0.6, minDistance = 0.8, easeOut = 3, easeIn = 30, groundClearance = 4.5, lowClearance = 0.5, grassClearance = 3.2, solidSize = 90, hideSize = 90, blockSize = 400, keepHidden = 1.2, fenceFade = 0.25, grassPitch = { 38, 1.5, 3, 50, 0.6 } }, -- never lower than this above the ground under the camera (grass hides lower shots). Only terrain and parts at least solidSize across (Size.Magnitude: buildings, cliffs) pull the camera in; anything smaller (trees, rocks, fences, props) between the camera and the player or animal is hidden locally instead, up to hideSize. On the lines from the camera to the player and the animal, anything up to blockSize (a big fallen log, a wall) is hidden too, as are other animals, characters and see-through barriers of any size. Low shots (Shot.low) may go down to lowClearance: they hide the props in their view instead. Terrain grass can't be hidden from a script, so over it they stay grassClearance up, above the blades, and look down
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
		aerialDown = 1.0, -- from the aerial walk-off down into the standoff's wide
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
		boltFreeze = { push = 0.6, dist = { 4.2, 2.6 }, back = 0.6, height = 0.5, low = -0.3, fov = { 42, 34 }, dutch = math.rad(14), lookToPlayer = 0.12 }, -- dist/back/height in face sizes
		boltPassby = { ahead = 7, lateral = 4.5, height = 4.6, fov = { 50, 66 } },
		boltRear = { back = 3.4, lateral = 1.8, height = 4.45, fov = 66 },
		launchHeels = { back = 4.6, side = 2.6, height = 4.5, fov = 66 }, -- far enough to the side that the animal shows past the player
		launchFront = { ahead = { 3.6, 6 }, side = 1.5, height = 1.4, fov = 60 },
		heels = { back = 4.4, side = 2.6, height = 4.45, fov = 64 }, -- low heel cam, out to the side so the animal shows past the player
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
		-- Looks down on the walk-off from `el` above the ground (easing from the
		-- first to the second over `time`), from the side, `yaw` swinging round;
		-- everything (the animal, the player now and where they stop) fits inside
		-- `top` of the screen's height and `edge` of its width, letterbox included.
		walkAerial = { fov = 38, el = { math.rad(70), math.rad(55) }, yaw = { math.rad(-16), math.rad(6) }, time = 2.2, top = 0.82, edge = 0.84, lift = 1.06, minDist = 24, reach = 16, weedLane = 2.7, weedR = 1.8, faceCap = 2.2 },
		standoffWide = { fov = 38, frame = 1.05, height = 1.4, pushIn = 0.9, push = 4 },
		-- Both eye close-ups frame the eyes the same way (the pair spans `span`
		-- of the screen's width, centred), so the cut from one to the other
		-- lines up. `push` is the slow push-in over the shot.
		-- The standoff face close-ups frame the whole face (head height and
		-- width, plus `margin`) inside the letterbox strip (`strip` of the
		-- screen's height, Effects' LETTERBOX.eyesStrip), seen `angle` off
		-- straight-on so an animal's side-set eyes show. `pushIn` is the slow
		-- push over `push` seconds.
		eyes = { fov = 40, strip = 0.55, margin = 1.25, playerAngle = math.rad(18), animalAngle = math.rad(35), pushIn = 0.92, push = 1.6, minDist = 1.0, eyeOpen = 0.45, eyePush = 1.1, eyeAngle = math.rad(50), eyeBox = Vector3.new(7, 6, 2), maxPitch = math.rad(30), inGrass = 1.0, grassPitch = math.rad(58) },
		-- eyeOpen/eyePush: the animal's close-up holds the whole face with the eyes wide for eyeOpen s, then pushes in over eyePush s
		-- onto the eye on the camera's side (from eyeAngle off the nose), framing eyeBox eye-radii, as the squint narrows it.
		standoffHip = { back = { 4.4, 3.8 }, side = 2.6, height = -0.6, fov = { 56, 34 }, fit = 1.2, pushIn = 0.94, push = 1.4 },
		heroRise = { time = 2.4, sweep = { math.rad(110), math.rad(140), math.rad(80) }, threeQuarter = 0.9, radius = { 0.75, 1.05 }, height = { 4.25, 5.4 }, lookUp = { 1.6, 0.9 }, fov = { 52, 42 }, roll = math.rad(6) },
		lassoWide = { fit = 0.95, extra = 5, back = 0.25, height = 3.2, time = 1.2, fov = { 50, 44 } },
		-- angle: off the line to the animal, towards the camera's side; above: the loop's top over the eyes
		lassoSwing = { angle = math.rad(62), dist = { 8.5, 7 }, height = 1.6, above = 4.0, fov = 46, time = 1.0 },
		tugShoulder = { back = 5.5, side = 3.2, height = 1.2, fov = { 56, 50 } }, -- height above the player's head
		tugFace = { ahead = 3, side = 3, height = 2.6, fov = { 50, 42 } },
		successCrane = { speed = 0.15, radius = { 0.7, 1.35 }, height = { 4.6, 8 }, fov = { 44, 54 } },
		failWatch = { back = 4.5, side = 2, height = 2.2, time = 1.5, fov = { 50, 32 } },
		failFace = { faceAhead = 1.2, faceUp = 1.0, front = 2.5, dist = { 6.5, 4.8 }, height = 4.6, push = 0.6, fov = { 44, 34 }, roll = math.rad(8) },
	},
}

-- Shot lists per variant.
local INTRO_NOTICE = { "noticeOTS", "noticeProfile" }
local INTRO_BOLT = { "boltPassby", "boltRear" }
-- Only the heel cam: launchFront looks back at the player, so for its whole
-- length (and the blend into the run) the camera faced against the travel.
local INTRO_LAUNCH = { "launchHeels" }
local CHASE_ROTATIONS = {
	{ "heels", "wide", "shoulder", "drone", "charge", "track", "heels", "front" },
	{ "track", "heels", "drone", "shoulder", "wide", "charge", "heels", "front" },
	{ "shoulder", "charge", "heels", "wide", "front", "drone", "track" },
}
local STRUGGLE = { "struggleSide", "struggleFront" }
local TUG = { "tugWide", "tugShoulder", "tugFace" }
local TUG_LIFT = 0.16 -- the tug shots aim this far below the subjects (per stud away) to keep them above the gauge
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
	gaugeTop: number, -- top of the tug gauge in screen units (-1 bottom .. 1 top)
	lowClear: number, -- how low a low shot may go over the ground here (higher over Terrain grass)
	camPos: Vector3,
	progress: number, -- finale presses 0..1
	rt: number, -- real seconds since the shot started
	pEyes: CFrame, -- the player's face: its centre, facing where the face faces (flat)
	aEyes: CFrame, -- the animal's face, the same way
	pFace: Vector3, -- the player's face size (x across, y up, z front to back)
	aFace: Vector3, -- ...and the animal's
	aEyePts: { Vector3 }, -- the animal's eye centres (world, empty if unknown)
	aEyeRadius: number,
	standH: number, -- how tall the player stands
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
type Shot = { phase: Types.Phase, fn: ShotFn, low: boolean? } -- low: may sit near the ground; hides small scenery in its view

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

-- Where the tug gauge's top edge sits on screen, from -1 (bottom) to 1 (top).
-- Mirrors QteUI: an 840x196 virtual-pixel gauge 64 px up from the bottom, on
-- a 1280x760 virtual screen scaled by min(x, y) and clamped to 0.5..1.4.
local function gaugeTop(view: Vector2): number
	if view.Y <= 0 then
		return -0.3
	end
	local s = math.clamp(math.min(view.X / 1280, view.Y / 760), 0.5, 1.4)
	return -1 + 2 * (64 + 196) * s / view.Y
end

-- Fits every point on screen inside `bottom`..`top` (screen units, -1..1) and
-- `edge` across, so a shot reads the same with a chicken and a 10x horse. It
-- widens the lens up to `maxFov` first, then backs the camera away from
-- `look` (level, when `level` is set, so a giant doesn't push it into the
-- ground). Returns the position and the field of view.
local function fitPoints(pos: Vector3, look: Vector3, fov: number, aspect: number, points: { Vector3 }, bottom: number, top: number, edge: number, maxFov: number?, level: boolean?): (Vector3, number)
	local maxTan = math.tan(math.rad(math.max(maxFov or fov, fov)) * 0.5)
	local away = pos - look
	if level then
		away = Vector3.new(away.X, 0, away.Z)
	end
	if away.Magnitude < 1e-3 then
		return pos, fov
	end
	local dir = away.Unit
	local asp = math.max(aspect, 0.5)
	-- The half-height tangent the lens needs from `at` (math.huge if a point is behind).
	local function need(at: Vector3): number
		local cf = CFrame.lookAt(at, look)
		local t = 0
		for _, q in points do
			local l = cf:PointToObjectSpace(q)
			local z = -l.Z
			if z < 0.3 then
				return math.huge
			end
			local y = l.Y / z
			t = math.max(t, if y > 0 then y / top else y / bottom, math.abs(l.X) / (z * edge * asp))
		end
		return t
	end
	local at = pos
	for _ = 1, 30 do
		local t = need(at)
		if t <= maxTan then
			return at, math.max(fov, math.deg(2 * math.atan(t)))
		end
		at += dir * math.max(0.4, (at - look).Magnitude * 0.12)
	end
	return at, math.deg(2 * math.atan(maxTan))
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

local S = TUNING.shots
local SHOTS: { [string]: Shot } = {}

-- Standoff -----------------------------------------------------------------------------

-- The player head to toe and the animal's face and back: what a two-shot keeps in frame.
local function twoShotPoints(c: Ctx): { Vector3 }
	local pTop = c.pEyes.Position + UP * (c.pFace.Y * 0.7)
	local aTop = c.aEyes.Position + UP * (c.aFace.Y * 0.7)
	return { pTop, c.feet, aTop, c.aEyes.Position - UP * (c.aFace.Y * 0.6), c.ac + UP * (c.H * 0.45), atY(c.ac, c.feet.Y) }
end

-- Where the chase cams aim at the animal: its middle, but never so high that
-- the player runs off the bottom of the frame (a giant's middle is far above
-- them).
local function chaseAim(c: Ctx, up: number): Vector3
	local y = math.min(c.ac.Y + c.H * up, c.feet.Y + 2 + c.dist * 0.12)
	return atY(c.ac, y)
end

-- Aerial: high over the gap, looking down, as the player walks off to the
-- standoff distance, turns and squares up, a tumbleweed rolling along behind
-- them (Effects). The walk runs across the screen, the animal at one end and
-- where the player stops at the other, framed from the start so the camera
-- doesn't chase them. It cranes slowly down and round as it goes, into the
-- low wide of the standoff. m.to: where the walk ends (the "walkAway" event).
SHOTS.walkAerial = {
	phase = "intro",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.walkAerial
		local toV = m.to
		local to = if typeof(toV) == "Vector3" then atY(toV, c.feet.Y) else c.feet
		local aGround = atY(c.ac, c.feet.Y)
		local dir = frozenDir(m, "dir", flat(to - aGround, flat(c.p - c.ac, c.fwd)))
		local across = UP:Cross(dir) * side(m) -- the standoff wide's side, so it cranes straight down into it
		local function view(el: number, yaw: number): Vector3
			local hor = CFrame.fromAxisAngle(UP, yaw * side(m)):VectorToWorldSpace(across)
			return hor * math.cos(el) + UP * math.sin(el)
		end
		-- How far back it stands, fitted once at the start and the end of the
		-- crane (everything the shot will show is known from the first frame),
		-- so the move is smooth rather than stepping with each refit.
		if type(m.d1) ~= "number" then
			-- The walk (start and end, head to toe) and the tumbleweed's lane
			-- beside it (Effects World.tumbleweedBehind).
			local pts = { c.feet, c.feet + UP * c.standH, to, to + UP * c.standH }
			local lane = dir:Cross(UP)
			for _, at in { c.feet, to } do
				for _, off in { k.weedLane - k.weedR, k.weedLane + k.weedR } do
					table.insert(pts, at + lane * off)
					table.insert(pts, at + lane * off + UP * (k.weedR * 2 + 1.3))
				end
			end
			-- The animal's box as it stands now (the standoff turns it later),
			-- but no further than `reach` from the walk along the ground: a
			-- giant's rump runs off the edge instead of shrinking the player
			-- to a speck (the camera still stays above its back: aboveAnimal).
			-- Its head is framed too, as long as that leaves the player at least
			-- 1 / faceCap of the size they'd be without it.
			local walkMid = c.feet:Lerp(to, 0.5)
			local reach = math.max(k.reach, (to - c.feet).Magnitude * 1.3)
			local halfL, halfW = c.L * 0.5, c.W * 0.5
			local aF = flat(c.aLook, dir)
			local aR = aF:Cross(UP)
			for _, y in { 0, c.H } do
				for _, f in { halfL, -halfL } do
					for _, r in { halfW, -halfW } do
						local q = aGround + aF * f + aR * r
						local off = Vector3.new(q.X - walkMid.X, 0, q.Z - walkMid.Z)
						if off.Magnitude > reach then
							q = walkMid + off.Unit * reach
						end
						table.insert(pts, atY(q, c.feet.Y + math.min(y, k.reach)))
					end
				end
			end
			-- Aimed at the middle of it all (along the walk, across it, and low).
			local lo, hi = pts[1], pts[1]
			for _, q in pts do
				lo, hi = lo:Min(q), hi:Max(q)
			end
			local mid = (lo + hi) * 0.5
			m.look = Vector3.new(mid.X, c.feet.Y + math.min(c.H * 0.3, c.standH * 0.5), mid.Z)
			local look: Vector3 = m.look
			-- The letterbox hides the top and bottom (less on a screen wider than 2.39:1).
			local bars = math.clamp((1 - c.aspect / 2.39) * 0.5, 0.05, 0.2)
			local high = (1 - 2 * bars) * k.top
			local tanY = math.tan(math.rad(k.fov) * 0.5)
			local tanX = tanY * math.max(c.aspect, 0.5) * k.edge
			-- The nearest distance along this view at which every point is on screen.
			local face = { c.aEyes.Position + UP * c.aFace.Y, c.aEyes.Position + c.aEyes.LookVector * c.aFace.Z }
			local function fit(el: number, yaw: number, extra: { Vector3 }?): number
				local v = view(el, yaw)
				local function fits(d: number): boolean
					local cf = CFrame.lookAt(look + v * d, look)
					for _, list in { pts, extra or {} } do
						for _, q in list do
							local l = cf:PointToObjectSpace(q)
							local z = -l.Z
							if z < 0.5 or math.abs(l.Y) > z * tanY * high or math.abs(l.X) > z * tanX then
								return false
							end
						end
					end
					return true
				end
				local lo, hi = 1, 8
				while not fits(hi) and hi < 4000 do
					lo, hi = hi, hi * 2
				end
				for _ = 1, 24 do
					local mid = (lo + hi) * 0.5
					if fits(mid) then
						hi = mid
					else
						lo = mid
					end
				end
				-- Never lower than over the animal's back (a giant's).
				local aboveAnimal = (c.feet.Y + c.H * 1.15 + 2 - look.Y) / math.sin(el)
				return math.max(hi, k.minDist, aboveAnimal)
			end
			local function fitHead(el: number, yaw: number): number
				return math.min(fit(el, yaw, face), fit(el, yaw) * k.faceCap)
			end
			m.d1 = fitHead(k.el[1], k.yaw[1]) * k.lift
			m.d2 = fitHead(k.el[2], k.yaw[2])
		end
		local look: Vector3 = m.look
		local k01 = smoothstep(t / k.time)
		local d = lerp(m.d1, m.d2, k01)
		local pos = look + view(lerp(k.el[1], k.el[2], k01), lerp(k.yaw[1], k.yaw[2], k01)) * d
		local fov = k.fov
		return out(pos, look, fov, look, look, 0, 0.3, math.max(8, (pos - look).Magnitude * 0.5))
	end,
}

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
		local look = c.mid + UP * (c.H * 0.25)
		local fov
		pos, fov = fitPoints(pos, look, k.fov, c.aspect, twoShotPoints(c), -0.85, 0.85, 0.9, 50, true)
		return out(pos, look, fov, c.mid, c.mid, 0, 0.5, math.max(6, d * 0.4))
	end,
}

-- How far from a face's centre the camera stands for the whole face to fit
-- the letterbox strip with a margin, seen `angle` off straight-on.
local function faceDistance(face: Vector3, angle: number, aspect: number): number
	local k = S.eyes
	local t = math.tan(math.rad(k.fov) / 2)
	local across = face.X * math.cos(angle) + face.Z * math.sin(angle)
	local depth = face.Z * math.cos(angle) + face.X * math.sin(angle)
	local byHeight = face.Y * k.margin / (k.strip * 2 * t)
	local byWidth = across * k.margin / (2 * t * math.max(aspect, 0.5))
	return math.max(k.minDist, math.max(byHeight, byWidth) + depth * 0.25)
end

-- `groundY` is the ground under the face's owner. These are low shots: the
-- camera may go down to lowClearance over the ground (grass and props in the
-- view are hidden), so even a frog is seen at eye level. Below that it rises
-- here, staying as far from the face and looking down at it.
local function faceShot(face: CFrame, size: Vector3, angle: number, side: number, t: number, c: Ctx, groundY: number, dofRadius: number): Out
	local k = S.eyes
	local dir = CFrame.fromAxisAngle(UP, side * angle):VectorToWorldSpace(face.LookVector)
	local d = faceDistance(size, angle, c.aspect) * lerp(1, k.pushIn, smoothstep(t / k.push))
	local centre = face.Position
	local pos = centre + dir * d
	local minY = groundY + c.lowClear + 0.05
	if pos.Y < minY then
		-- Lifted (a chicken's eye is far below the lowest the camera may go
		-- over grass): back off along the same line until it looks down no
		-- steeper than maxPitch, and zoom in below, rather than staring
		-- straight down on its head from close by.
		local up = minY - centre.Y
		-- A face down in the grass (a frog's) is seen from higher, over the
		-- blades rather than through them.
		local pitch = if centre.Y - groundY < k.inGrass then k.grassPitch else k.maxPitch
		local across = math.max(math.sqrt(math.max(d * d - up * up, 0)), up / math.tan(pitch))
		pos = Vector3.new(centre.X, minY, centre.Z) + flat(dir, c.fwd) * across
	end
	-- Lifted further away: zoom in so the face still fills the strip.
	local fov = k.fov
	local far = (pos - centre).Magnitude
	if far > d * 1.05 then
		-- Seen from above, the face's depth shows too: fit its biggest side.
		local need = math.max(size.X, size.Y, size.Z) * k.margin * 1.15
		fov = math.clamp(math.deg(2 * math.atan(need / (2 * k.strip * far))), 4, k.fov)
	end
	return out(pos, centre, fov, centre, centre, 0, 0.2, dofRadius)
end

-- Close-up of the player's face (the screen closes to a strip).
SHOTS.eyesPlayer = {
	phase = "intro",
	low = true,
	fn = function(c: Ctx, t: number, m: Mem): Out
		return faceShot(c.pEyes, c.pFace, S.eyes.playerAngle, side(m), t, c, c.feet.Y, math.max(c.pFace.Y, 0.5))
	end,
}

-- And the animal's, staring back (from the other side, as a reverse shot).
-- The eyes start wide on the whole face, then it pushes in onto one eye as
-- the squint narrows it (Squint.animal starts after S.eyes.eyeOpen), so the
-- lids fill the screen.
SHOTS.eyesAnimal = {
	phase = "intro",
	low = true,
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.eyes
		local sd = -side(m)
		if #c.aEyePts < 2 or c.aEyeRadius <= 0 then
			return faceShot(c.aEyes, c.aFace, k.animalAngle, sd, t, c, c.a.Y, math.max(c.aFace.Y, 0.5))
		end
		local u = smoothstep((t - k.eyeOpen) / k.eyePush)
		local angle = lerp(k.animalAngle, k.eyeAngle, u)
		local e1, e2 = c.aEyePts[1], c.aEyePts[2]
		-- Where the head itself faces (across its eye line), so a head that
		-- turns doesn't leave the camera looking at its cheek or its brow.
		local across = Vector3.new(e1.X - e2.X, 0, e1.Z - e2.Z)
		local headFwd = c.aEyes.LookVector
		if across.Magnitude > 1e-3 then
			local f = UP:Cross(across.Unit)
			headFwd = if f:Dot(c.aEyes.LookVector) < 0 then -f else f
		end
		local dir = CFrame.fromAxisAngle(UP, sd * angle):VectorToWorldSpace(headFwd)
		local near = if (e1 - e2):Dot(dir) > 0 then e1 else e2
		local centre = c.aEyes.Position:Lerp(near, u)
		local box = c.aFace:Lerp(k.eyeBox * c.aEyeRadius, u)
		local face = CFrame.lookAt(centre, centre + headFwd)
		return faceShot(face, box, angle, sd, t, c, c.a.Y, math.max(box.Y, 0.3))
	end,
}

-- Low over the player's hip (the rope hand twitching), the animal ahead. The
-- lens fits the player's head and the animal's face, whatever their sizes,
-- and the camera stands far enough out to the side to see past the player.
SHOTS.standoffHip = {
	phase = "intro",
	low = true,
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.standoffHip
		local toA = frozenDir(m, "toA", flat(c.ac - c.p, c.fwd))
		local r = toA:Cross(UP)
		local e = smoothstep(t / k.push)
		local base = c.p - toA * lerp(k.back[1], k.back[2], e) + r * (k.side + c.W * 0.15) + UP * k.height
		local pTop = c.pEyes.Position + UP * (c.pFace.Y * 0.6)
		local aFace = c.aEyes.Position
		local aTop = aFace + UP * (c.aFace.Y * 0.6)
		local look = pTop:Lerp(aFace, 0.5)
		-- Widest angle from the look line to any of the points that must show.
		local function needAt(pos: Vector3): number
			local fwd = (look - pos).Unit
			local need = 0
			for _, q in { pTop, aTop, aFace - UP * (c.aFace.Y * 0.6), c.feet } do
				local v = q - pos
				if v.Magnitude > 0.1 then
					need = math.max(need, math.deg(math.acos(math.clamp(v.Unit:Dot(fwd), -1, 1))))
				end
			end
			return need * 2 * k.fit
		end
		-- A giant doesn't fit the lens: back away (and out) until it does.
		local pos = base
		local need = needAt(pos)
		local away = flat(base - look, -toA) -- level: a giant's face mustn't drive the camera into the ground
		for _ = 1, 12 do
			if need <= k.fov[1] then
				break
			end
			pos += away * math.max(2, (pos - look).Magnitude * 0.25)
			need = needAt(pos)
		end
		local fov = math.clamp(need, k.fov[2], k.fov[1]) * lerp(1, k.pushIn, e)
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
		-- The head as it turns to run, sized by the measured face so the shot
		-- holds a chicken's head and a giant horse's alike.
		local head = c.aEyes.Position
		local f = math.max(c.aFace.X, c.aFace.Y, c.aFace.Z, 0.4)
		local e = if dutchStyle then 0.35 * smoothstep(c.rt / k.push) else smootherstep(c.rt / k.push)
		local pos = head + r * s * f * lerp(k.dist[1], k.dist[2], e) - dir * f * k.back + UP * f * (if dutchStyle then -k.low else k.height)
		local look = head:Lerp(c.p, k.lookToPlayer)
		local fov = lerp(k.fov[1], k.fov[2], e)
		local hf = c.aFace * 0.7
		pos, fov = fitPoints(pos, look, fov, c.aspect, { head + UP * hf.Y, head - UP * hf.Y, head + c.aEyes.LookVector * hf.Z, head - c.aEyes.LookVector * hf.Z }, -0.8, 0.8, 0.85)
		local roll = s * k.dutch * (if dutchStyle then 1 else 0.3)
		return out(pos, look, fov, head, c.ac, 0, 0.55, 2.5 * f, roll)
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
		return out(pos, chaseAim(c, 0) + UP * 0.2, k.fov, c.ac, c.p, 1, 0.25, c.dist * 0.6 + 3)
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
		local look = chaseAim(c, 0.1) + c.fwd * 2
		return out(pos, look, k.fov, c.ac, c.p, 1, 0.25, math.clamp(c.dist * 0.6 + 3, 5, 25))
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
		return out(pos, chaseAim(c, 0.05), k.fov, c.ac, c.p, 0.8, 0.3, math.clamp(c.dist * 0.5 + 3, 4, 20))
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
		local R = R0 * lerp(k.radius[1], k.radius[2], e)
		local pos = atY(centre + ring(ang) * R, c.feet.Y + lerp(k.height[1], k.height[2], e) + c.H * 0.15)
		local look = centre + UP * (lerp(k.lookUp[1], k.lookUp[2], e) + c.H * 0.2)
		local fov
		pos, fov = fitPoints(pos, look, lerp(k.fov[1], k.fov[2], e), c.aspect, twoShotPoints(c), -0.85, 0.85, 0.9, 60, true)
		return out(pos, look, fov, centre, centre, 0, 0.45, R * 0.5, s * k.roll * (1 - e))
	end,
}

-- The swing: close on the player from low in front and to the side, the
-- coil hand, the arm and the loop circling over the head filling the frame
-- (the wide shot left the player a sixth of the picture). Cuts to lassoWide
-- on the release, so the flight is seen whole.
SHOTS.lassoSwing = {
	phase = "throw",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.lassoSwing
		local toA = flat(c.ac - c.p, c.fwd)
		if type(m.sside) ~= "number" then
			local across = toA:Cross(UP)
			m.sside = if (c.camPos - c.p):Dot(across) >= 0 then 1 else -1
		end
		local s = m.sside :: number
		local dir = CFrame.fromAxisAngle(UP, -s * k.angle):VectorToWorldSpace(toA)
		local head = c.pEyes.Position
		local top = head + UP * k.above
		local waist = c.p - UP * 0.4
		local look = waist:Lerp(top, 0.55)
		local e = smootherstep(math.min(t / k.time, 1))
		local pos = atY(c.p + dir * lerp(k.dist[1], k.dist[2], e), c.feet.Y + k.height)
		local fov
		pos, fov = fitPoints(pos, look, k.fov, c.aspect, { top, waist, head, c.p + dir:Cross(UP) * 1.5 }, -0.9, 0.9, 0.9, 62, false)
		return out(pos, look, fov, head, head, 0, 0.35, 3)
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
		local fov
		pos, fov = fitPoints(pos, look, lerp(k.fov[1], k.fov[2], e), c.aspect, twoShotPoints(c), -0.85, 0.85, 0.9, 56, true)
		return out(pos, look, fov, mid, mid, 0, 0.4, R * 0.6)
	end,
}

-- The tug-of-war. Every shot keeps the player, the rope and the animal in
-- frame so what you press is what you see: the rope shortening on a haul, the
-- animal bolting to the side on a lunge.

-- A giant towers over the player (this many times their height or more):
-- framing all of it would leave the player a speck, so the tug shots keep the
-- player big and let the giant run out of the top of the frame.
local GIANT = 2.2

local function isGiant(c: Ctx): boolean
	-- The standing height, not where the head is now: the tug pose bobs, and
	-- an elephant sat right on the limit, so the shot flicked between its two
	-- framings (10 to 30 studs apart) several times a second.
	return c.H > c.standH * GIANT
end

-- What every tug shot keeps clear of the tug gauge: the player's head and
-- chest, the animal's face and back (a giant's legs and belly).
local function tugPoints(c: Ctx, withFace: boolean?): { Vector3 }
	local chest = c.pEyes.Position - UP * (c.pFace.Y * 1.6)
	local pTop = c.pEyes.Position + UP * (c.pFace.Y * 0.6)
	if isGiant(c) and not withFace then
		local legs = c.p:Lerp(c.ac, 0.6)
		return { pTop, chest, atY(legs, c.feet.Y + 0.5), atY(legs, c.feet.Y + 6) }
	end
	return { pTop, chest, c.aEyes.Position + UP * (c.aFace.Y * 0.6), c.aEyes.Position - UP * (c.aFace.Y * 0.6), c.ac + UP * (c.H * 0.4) }
end

-- Side-on two-shot (the lasso shot, held into the tug).
SHOTS.tugWide = {
	phase = "tug",
	fn = function(c: Ctx, t: number, m: Mem): Out
		local o = SHOTS.lassoWide.fn(c, t + S.lassoWide.time, m)
		if isGiant(c) then
			-- Close in on the player's side, low, looking up at the giant.
			local axis = flat(c.ac - c.p, c.fwd)
			local across = axis:Cross(UP)
			local sd = if (o.pos - c.p):Dot(across) >= 0 then 1 else -1
			o.pos = atY(c.p + across * sd * 12 - axis * 2, c.feet.Y + 2.5)
			o.look = c.pEyes.Position:Lerp(c.aEyes.Position, 0.5)
			o.fov = 60
		end
		-- Aim lower, so the player and the animal sit above the tug gauge.
		o.look -= UP * ((o.pos - o.look).Magnitude * TUG_LIFT)
		-- The giant's face too (the tug opens on this shot: not just its legs).
		o.pos, o.fov = fitPoints(o.pos, o.look, o.fov, c.aspect, tugPoints(c, true), c.gaugeTop + 0.04, 0.9, 0.92, 70, true)
		return o
	end,
}

-- High over the player's shoulder, down the rope to the animal: the player
-- to one side of the frame, the animal past them.
SHOTS.tugShoulder = {
	phase = "tug",
	low = true, -- a giant's version sits at the player's hip
	fn = function(c: Ctx, t: number, m: Mem): Out
		local k = S.tugShoulder
		local axis = flat(c.ac - c.p, c.fwd)
		local across = axis:Cross(UP)
		local s = side(m)
		local headY = c.pEyes.Position.Y + c.pFace.Y
		local pos = atY(c.p - axis * k.back + across * s * k.side, headY + k.height)
		local look = c.p:Lerp(c.ac, 0.7) + UP * math.min(c.H * 0.2, 2)
		look -= UP * ((pos - look).Magnitude * TUG_LIFT)
		if isGiant(c) then
			-- Low behind the player, looking up the rope at the giant.
			-- Low behind the player, looking up the rope: the player big, the
			-- giant towering out of the top (tugWide shows all of it).
			local playerH = c.pEyes.Position.Y + c.pFace.Y * 0.6 - c.feet.Y
			pos = atY(pos, c.feet.Y + playerH * 0.45)
			look = atY(c.p + axis * 8, c.feet.Y + playerH * 0.75)
		end
		local e = smootherstep(math.min(t / 1.2, 1))
		local fov = lerp(k.fov[1], k.fov[2], e)
		pos, fov = fitPoints(pos, look, fov, c.aspect, tugPoints(c), c.gaugeTop + 0.04, 0.9, 0.92, 70, true)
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
		look -= UP * ((pos - look).Magnitude * TUG_LIFT)
		local e = smootherstep(math.min(t / 1.5, 1))
		local fov = lerp(k.fov[1], k.fov[2], e)
		pos, fov = fitPoints(pos, look, fov, c.aspect, tugPoints(c), c.gaugeTop + 0.04, 0.9, 0.92, 70, true)
		return out(pos, look, fov, c.p, c.ac, 0, 0.35, math.clamp(c.dist * 0.6 + 3, 4, 30))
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
	local lungeHold = 0 -- real s: no timed tug cut while a brace prompt is up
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
	-- The animal's face: measured from the model (FaceFrames, generated by
	-- assets/animation/chase_faces.py), in the Head bone's frame at size 1.
	local animalScale = Animals.modelScale(scene.animal)
	local faceData: FaceFrames.Face? = nil
	do
		local animalVariant = scene.animal:GetAttribute("Variant")
		local species = scene.animal:GetAttribute("Species")
		faceData = (if type(animalVariant) == "string" then FaceFrames[animalVariant] else nil)
			or FaceFrames[scene.animal.Name]
		if not faceData and type(species) == "string" then
			-- Any variant of the species.
			for name, f in FaceFrames do
				if Animals.speciesOf(name) == species then
					faceData = f
					break
				end
			end
		end
	end
	-- The face centre in the Head bone's frame, from the rest-pose offset (in
	-- the model's axes), so it holds whichever way the importer turned the bone.
	-- restWorld: the bind pose (Bone.WorldCFrame carries the parents' animation).
	local faceLocal = Vector3.zero
	if faceData and animalHead then
		local rest = restWorld(animalHead)
		faceLocal = rest:PointToObjectSpace(rest.Position + scene.animal:GetPivot():VectorToWorldSpace(faceData.rest * animalScale))
	end
	-- The eyes in the Head bone's frame (Animals eyes: rest offsets in the
	-- model's axes at size 1), for the squint push-in.
	local eyeLocal: { Vector3 } = {}
	local eyeRadius = 0
	do
		local animalVariant = scene.animal:GetAttribute("Variant")
		local name = if type(animalVariant) == "string" then animalVariant else scene.animal.Name
		local species = scene.animal:GetAttribute("Species")
		local specs: any = (Animals :: any).SPECIES
		local spec = specs and specs[if type(species) == "string" then species else Animals.speciesOf(name)]
		local eyes = spec and spec.eyes
		if eyes and animalHead then
			local rest = restWorld(animalHead)
			local pivot = scene.animal:GetPivot()
			local offs: { Vector3 } = { eyes.restLeft, eyes.restRight }
			for i, off in offs do
				eyeLocal[i] = rest:PointToObjectSpace(rest.Position + pivot:VectorToWorldSpace(off * animalScale))
			end
			eyeRadius = eyes.radius * animalScale
		end
	end
	local animalFace = if faceData
		then faceData.size * animalScale
		else Vector3.new(math.min(size.X, size.Z) * 0.35, size.Y * 0.3, math.min(size.X, size.Z) * 0.4)
	-- The player's head with its hats and hair (a dynamic head is about 1.2
	-- studs; hair is often far bigger), as a box in the head's own frame.
	-- Framed with extra room below for the chin.
	local playerFace = Vector3.new(1.2, 1.2, 1.2)
	local playerFaceOffset = Vector3.zero
	if headPart and headPart:IsA("BasePart") then
		local h = (headPart :: BasePart).CFrame
		local hs = (headPart :: BasePart).Size
		local lo: Vector3, hi: Vector3 = -hs / 2, hs / 2
		for _, acc in scene.character:GetChildren() do
			local handle = if acc:IsA("Accessory") then acc:FindFirstChild("Handle") else nil
			if handle and handle:IsA("BasePart") and (handle.Position - h.Position).Magnitude < 3 then
				local cf, sz = handle.CFrame, handle.Size / 2
				for _, sx in { -1, 1 } do
					for _, sy in { -1, 1 } do
						for _, sz2 in { -1, 1 } do
							local q = h:PointToObjectSpace(cf:PointToWorldSpace(Vector3.new(sx * sz.X, sy * sz.Y, sz2 * sz.Z)))
							lo, hi = lo:Min(q) :: Vector3, hi:Max(q) :: Vector3
						end
					end
				end
			end
		end
		-- Hair can hang far behind and to the sides: keep the box near the face.
		lo = lo:Max(Vector3.new(-hs.X, -hs.Y, -hs.Z) * 0.75) :: Vector3
		hi = hi:Min(Vector3.new(hs.X, hs.Y * 1.2, hs.Z) * 0.75 + Vector3.new(0, hs.Y * 0.3, 0)) :: Vector3
		-- Room for the chin: the box reaches a fifth of the head lower.
		lo -= Vector3.new(0, hs.Y * 0.2, 0)
		playerFace = hi - lo
		playerFaceOffset = (hi + lo) / 2
	end
	local function playerEyes(): CFrame
		local toAnimal = flat(scene.animalCF.Position - scene.playerCF.Position, scene.playerCF.LookVector)
		if headPart and headPart:IsA("BasePart") then
			-- The head as the standoff clip holds it, with its hair and hat.
			local h = (headPart :: BasePart).CFrame
			local face = flat(h.LookVector, toAnimal)
			local at = h:PointToWorldSpace(playerFaceOffset)
			return CFrame.lookAt(at, at + face)
		end
		local at = scene.playerCF.Position + UP * 2.4
		return CFrame.lookAt(at, at + toAnimal)
	end
	local function animalEyePoints(): { Vector3 }
		local pts = {}
		if animalHead then
			local h = animalHead.TransformedWorldCFrame
			for i, l in eyeLocal do
				pts[i] = h:PointToWorldSpace(l)
			end
		end
		return pts
	end
	local function animalEyes(): CFrame
		local face = flat(scene.playerCF.Position - scene.animalCF.Position, scene.animalCF.LookVector)
		local look = flat(scene.animalCF.LookVector, face)
		local H = math.max(size.Y, 1)
		local at: Vector3
		if animalHead and faceData then
			-- Follows the head as the Idle clip moves it.
			at = animalHead.TransformedWorldCFrame:PointToWorldSpace(faceLocal)
		elseif animalHead then
			-- The Head bone sits at the throat latch: the face is ahead and above.
			at = animalHead.TransformedWorldCFrame.Position + look * (H * 0.1) + UP * (H * 0.03)
		else
			at = scene.animalCF.Position + look * (math.max(size.Z, 1) * 0.45) + UP * (H * 0.8)
		end
		return CFrame.lookAt(at, at + look)
	end

	-- Terrain grass (Decoration) can't be hidden from a script: over it, low
	-- shots stay above the blades. Checked under the player and the animal
	-- every half second.
	local lowClearT, lowClearV = -1, TUNING.collision.lowClearance
	local function lowClear(p: Vector3, a: Vector3): number
		local now = os.clock()
		if now - lowClearT < 0.5 then
			return lowClearV
		end
		lowClearT = now
		local terrain = workspace.Terrain
		local grassy = false
		if terrain.Decoration then
			for _, at in { p, a } do
				local hit = workspace:Raycast(at + Vector3.new(0, 4, 0), Vector3.new(0, -40, 0), params)
				if hit and hit.Instance == terrain and (hit.Material == Enum.Material.Grass or hit.Material == Enum.Material.LeafyGrass) then
					grassy = true
				end
			end
		end
		lowClearV = if grassy then TUNING.collision.grassClearance else TUNING.collision.lowClearance
		return lowClearV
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
		if fwd:Dot(desired) < 0 then
			-- Turned more than a right angle (the run starting away from where
			-- the player faced): snap round. A lerp from near-opposite crawls
			-- for half a second, with every shot built on it facing backwards.
			fwd = desired
		end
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
			pFace = playerFace,
			aFace = animalFace,
			aEyePts = animalEyePoints(),
			aEyeRadius = eyeRadius,
			standH = groundOffset(scene) + scene.root.Size.Y,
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
			gaugeTop = gaugeTop(view),
			lowClear = lowClear(p, a),
			camPos = camPos,
			progress = progress,
			rt = activeRT,
		}
	end

	-- Scenery between the camera and the subjects (trees, rocks, fences,
	-- props) is hidden locally for as long as it's in the way, rather than
	-- pulling the camera in front of it (which threw the framing). Each frame
	-- collects what should be hidden; the rest comes back.
	local hidden: { [BasePart]: number } = {}
	local hideNow: { [BasePart]: boolean } = {}
	local overlap = OverlapParams.new()
	overlap.FilterType = Enum.RaycastFilterType.Exclude
	overlap.FilterDescendantsInstances = filter
	-- Other animals and characters (a giant horse's body is a huge part) and
	-- see-through parts (a zone gate's barrier) never stop the camera, and
	-- are hidden whatever their size, except people (isPerson). Cached per part.
	local alwaysHide: { [BasePart]: boolean } = {}
	local function isAlwaysHide(part: BasePart): boolean
		local v = alwaysHide[part]
		if v == nil then
			v = part.Transparency >= 0.3
			local model = part:FindFirstAncestorOfClass("Model")
			while not v and model do
				v = model:GetAttribute("Species") ~= nil or model:FindFirstChildOfClass("Humanoid") ~= nil
				model = model:FindFirstAncestorOfClass("Model")
			end
			alwaysHide[part] = v
		end
		return v
	end
	local function canHide(part: BasePart, limit: number?): boolean
		if part:IsA("Terrain") or part.Transparency >= 1 then
			return false
		end
		return part.Size.Magnitude < (limit or TUNING.collision.hideSize) or isAlwaysHide(part)
	end
	-- People (other players, Tilly at the gate and other NPCs: a model with a
	-- Humanoid or a HumanoidRootPart that isn't an animal) are never hidden: Tilly vanished at the start
	-- of every chase from the gate (Alex, 27 Dec). The camera still passes
	-- through them rather than stopping at them.
	local person: { [BasePart]: boolean } = {}
	local function isPerson(part: BasePart): boolean
		local v = person[part]
		if v == nil then
			v = false
			local model = part:FindFirstAncestorOfClass("Model")
			local animal = false
			while model do
				if model:GetAttribute("Species") ~= nil then
					animal = true
				end
				-- Tilly is a mesh model with a HumanoidRootPart (Portal), not a Humanoid.
				if model:FindFirstChildOfClass("Humanoid") or model:FindFirstChild("HumanoidRootPart") then
					v = true
				end
				model = model:FindFirstAncestorOfClass("Model")
			end
			v = v and not animal
			person[part] = v
		end
		return v
	end
	-- Landmarks (the zone gates, the arches across the trail, the portals)
	-- are never hidden: a savannah arch vanished at the end of a chase
	-- (Alex, 27 Dec). Their solid parts stop the camera instead; their
	-- see-through parts (a gate's barrier) are still passed through.
	local landmark: { [BasePart]: boolean } = {}
	local function isLandmark(part: BasePart): boolean
		local v = landmark[part]
		if v == nil then
			v = false
			if part.Transparency < 0.3 then
				local at: Instance? = part.Parent
				while at and at ~= workspace do
					local name = at.Name
					if
						(at:IsA("Model") and (string.find(name, "Arch$") or string.find(name, "^Portal") or string.find(name, "Gate")))
						or (at:IsA("Folder") and name == "Gate")
					then
						v = true
						break
					end
					at = at.Parent
				end
			end
			landmark[part] = v
		end
		return v
	end
	-- Fences have a rule of their own (hideFences): the boxes and balls used
	-- for props took out panels beside and behind the player that covered
	-- nothing, in plain sight (Alex, 29 Dec).
	local fence: { [BasePart]: boolean } = {}
	local function isFence(part: BasePart): boolean
		local v = fence[part]
		if v == nil then
			v = false
			local model = part:FindFirstAncestorOfClass("Model")
			while model and not v do
				v = model:GetAttribute("FenceLength") ~= nil
				model = model:FindFirstAncestorOfClass("Model")
			end
			fence[part] = v
		end
		return v
	end
	local function markHidden(part: BasePart)
		if not isPerson(part) and not isLandmark(part) and not isFence(part) then
			hideNow[part] = true
		end
	end
	-- Parts the box and ray queries can't see (CanQuery off: World 1's
	-- bushes, flowers and grass clumps), listed once, and the ones near the
	-- camera every half second; tested by hand against the same view boxes
	-- and sight lines.
	local blind: { BasePart } = {}
	local fences: { BasePart } = {}
	do
		local skip: { [Instance]: boolean } = {}
		for _, f in filter do
			skip[f] = true
			for _, d in f:GetDescendants() do
				skip[d] = true
			end
		end
		for _, d in workspace:GetDescendants() do
			if d:IsA("BasePart") and d.Transparency < 1 and not skip[d] and isFence(d) then
				table.insert(fences, d)
			elseif d:IsA("BasePart") and not d.CanQuery and not skip[d] and not d:IsA("Terrain") and d.Transparency < 1 and d.Size.Magnitude < TUNING.collision.hideSize then
				table.insert(blind, d)
			end
		end
	end
	local nearBlind: { BasePart } = {}
	local nearBlindT = -1
	local function blindNear(at: Vector3): { BasePart }
		local now = os.clock()
		if now - nearBlindT >= 0.5 then
			nearBlindT = now
			table.clear(nearBlind)
			for _, part in blind do
				if part.Parent and (part.Position - at).Magnitude < 90 then
					table.insert(nearBlind, part)
				end
			end
		end
		return nearBlind
	end
	local function isFloor(part: BasePart): boolean
		return part.Size.Y <= 0.5 and math.min(part.Size.X, part.Size.Z) >= 3 and math.abs(part.CFrame.UpVector.Y) > 0.9
	end
	-- In a view box (a part's reach counts, so a clump at the edge goes too).
	local function blindInBox(at: Vector3, box: CFrame, size: Vector3, lineBottom: number)
		local half = size * 0.5
		for _, part in blindNear(at) do
			local l = box:PointToObjectSpace(part.Position)
			local r = part.Size.Magnitude * 0.35
			if
				math.abs(l.X) <= half.X + r
				and math.abs(l.Y) <= half.Y + r
				and math.abs(l.Z) <= half.Z + r
				and not isFloor(part)
				and part.Position.Y + part.Size.Y * 0.5 > lineBottom
			then
				markHidden(part)
			end
		end
	end
	-- On a sight line from `from` to `to`.
	local function blindOnLine(from: Vector3, to: Vector3)
		local d = to - from
		local len2 = d:Dot(d)
		if len2 < 1e-4 then
			return
		end
		for _, part in blindNear(from) do
			local t = (part.Position - from):Dot(d) / len2
			if t > 0 and t < 1 then
				local r = math.max(part.Size.X, part.Size.Y, part.Size.Z) * 0.6
				if (from + d * t - part.Position).Magnitude < r and not isFloor(part) then
					markHidden(part)
				end
			end
		end
	end
	-- Props in the view between the camera and `to`. The box covers what the
	-- lens sees at the subject, not just the line of sight.
	local function hideScenery(from: Vector3, to: Vector3, fovDeg: number, aspect: number)
		local d = to - from
		local len = d.Magnitude
		if len < 0.1 then
			return
		end
		local tanY = math.tan(math.rad(fovDeg) * 0.5)
		local tall = math.clamp(2 * len * tanY, 1.5, 24)
		local width = math.clamp(tall * math.max(aspect, 1), 1.5, 40)
		-- Stop short of the subject: what stands behind it is background.
		local reach = math.max(len - 1, 0.1)
		local box = CFrame.lookAt(from + d.Unit * (reach * 0.5), to)
		local ok, parts = pcall(function()
			return workspace:GetPartBoundsInBox(box, Vector3.new(width, tall, reach), overlap)
		end)
		if not ok then
			return
		end
		-- Not the ground: anything whose top stays below the lower part of
		-- the subject (and the camera) is left alone.
		local lineBottom = math.min(from.Y, to.Y - tall * 0.3) - 0.05
		blindInBox(from, box, Vector3.new(width, tall, reach), lineBottom)
		for _, part in parts :: { BasePart } do
			-- Flat slabs (paths, floors) are ground, not obstacles; a thin leaf
			-- or a tilted plank isn't a slab.
			if canHide(part) and not (part.Size.Y <= 0.5 and math.min(part.Size.X, part.Size.Z) >= 3 and math.abs(part.CFrame.UpVector.Y) > 0.9) and part.Position.Y + part.Size.Y * 0.5 > lineBottom then
				markHidden(part)
			end
		end
	end
	-- A part stays hidden for keepHidden s after it was last in the way, so
	-- one on the edge of the view doesn't flicker on and off.
	local lastWanted: { [BasePart]: number } = {}
	local function applyHidden(force: boolean?)
		local now = os.clock()
		for part in hideNow do
			lastWanted[part] = now
		end
		for part, was in hidden do
			if not hideNow[part] and (force or now - (lastWanted[part] or 0) > TUNING.collision.keepHidden or not part.Parent) then
				lastWanted[part] = nil
				-- Also when it's out of the world for now: streaming can bring the
				-- same part back later, and it mustn't come back invisible.
				pcall(function()
					part.LocalTransparencyModifier = was
				end)
				hidden[part] = nil
			end
		end
		for part in hideNow do
			if hidden[part] == nil then
				hidden[part] = part.LocalTransparencyModifier
				part.LocalTransparencyModifier = 1
			end
		end
		table.clear(hideNow)
	end
	-- Fences: hidden only while they really cover the player or the animal
	-- (InTheWay). On a hard cut (`cut`) they change with the picture, so
	-- nobody sees it; in the middle of a shot they fade.
	local fenceShown: { [BasePart]: { was: number, gone: number, wanted: number } } = {}
	local function hideFences(from: Vector3, look: Vector3, targets: { Vector3 }, dt: number, cut: boolean)
		local k = TUNING.collision
		local now = os.clock()
		for _, part in fences do
			local e = fenceShown[part]
			if (part.Position - from).Magnitude < 90 and InTheWay.covers(part.CFrame, part.Size, from, look, targets) then
				if not e then
					e = { was = part.LocalTransparencyModifier, gone = 0, wanted = now }
					fenceShown[part] = e
				end
				e.wanted = now
			end
			if e then
				local goal = if e.wanted == now or (not cut and now - e.wanted < k.keepHidden) then 1 else 0
				local step = if cut then 1 else dt / k.fenceFade
				e.gone = if goal > e.gone then math.min(goal, e.gone + step) else math.max(goal, e.gone - step)
				part.LocalTransparencyModifier = lerp(e.was, 1, e.gone)
				if e.gone <= 0 then
					fenceShown[part] = nil
				end
			end
		end
	end
	-- Would a fence have to go for this view?
	local function fenceCovers(from: Vector3, look: Vector3, targets: { Vector3 }): boolean
		for _, part in fences do
			if (part.Position - from).Magnitude < 90 and InTheWay.covers(part.CFrame, part.Size, from, look, targets) then
				return true
			end
		end
		return false
	end
	local function showScenery()
		table.clear(hideNow)
		applyHidden(true)
		for part, e in fenceShown do
			pcall(function()
				part.LocalTransparencyModifier = e.was
			end)
		end
		table.clear(fenceShown)
	end

	-- Collision rays see every part (collidable or not) except what we hide.
	local rayParams = RaycastParams.new()
	rayParams.FilterType = Enum.RaycastFilterType.Exclude
	rayParams.IgnoreWater = true
	-- A thin, wide part lying flat: a path, a floor, a plot's base.
	local function isSlab(part: BasePart): boolean
		return part.Size.Y <= 1.2 and math.min(part.Size.X, part.Size.Z) >= 3
	end
	-- First solid hit from `from` along `dir`: small parts on the way are
	-- marked hidden and the ray goes on through them. Small invisible parts
	-- (a fence's Barrier, a placed item's Root box, trigger zones) are passed
	-- through too: nothing to hide, and the camera mustn't stop at them. A
	-- slab hit from above is the floor the camera would dip under: solid.
	-- `limit` (default solidSize): how big a part may be and still be passed through.
	local function solidHit(from: Vector3, dir: Vector3, limit: number?): RaycastResult?
		local most = limit or TUNING.collision.solidSize
		local skip: { Instance } = table.clone(filter)
		for _ = 1, 16 do
			rayParams.FilterDescendantsInstances = skip
			local hit = workspace:Raycast(from, dir, rayParams)
			if not hit then
				return nil
			end
			local part = hit.Instance
			if
				part:IsA("BasePart")
				and not part:IsA("Terrain")
				and not isLandmark(part)
				and (part.Size.Magnitude < most or isAlwaysHide(part))
				and not (hit.Normal.Y > 0.7 and isSlab(part) and part.Transparency < 1)
			then
				if canHide(part, most) then
					markHidden(part)
				end
				table.insert(skip, part)
			else
				return hit
			end
		end
		return nil
	end

	-- The ground under `at`: Terrain, or a slab (a floor, a path) or big solid
	-- part no higher than the camera itself. Props are skipped (the camera
	-- mustn't stand on a hidden tree's canopy, a fence or a shed), and so is a
	-- roof above it (an eave it is beside isn't its floor).
	local groundParams = RaycastParams.new()
	groundParams.FilterType = Enum.RaycastFilterType.Exclude
	groundParams.IgnoreWater = true
	groundParams.RespectCanCollide = true
	local function groundBelow(at: Vector3): RaycastResult?
		local skip: { Instance } = table.clone(filter)
		for _ = 1, 8 do
			groundParams.FilterDescendantsInstances = skip
			local hit = workspace:Raycast(at + Vector3.new(0, 20, 0), Vector3.new(0, -60, 0), groundParams)
			if not hit then
				return nil
			end
			local part = hit.Instance
			if not part:IsA("BasePart") or part:IsA("Terrain") then
				return hit
			end
			local bp = part :: BasePart
			if bp.Transparency < 1 and (isSlab(bp) or bp.Size.Magnitude >= TUNING.collision.solidSize) and hit.Position.Y <= at.Y + 1.5 then
				return hit
			end
			table.insert(skip, part)
		end
		return nil
	end

	local function resolveCollision(anchor: Vector3, pos: Vector3, dt: number, clearance: number): Vector3
		local k = TUNING.collision
		-- Up over a hill under the shot first, rather than being pulled in
		-- through its slope towards the subject.
		local under = groundBelow(pos)
		if under and pos.Y < under.Position.Y + clearance then
			pos = Vector3.new(pos.X, under.Position.Y + clearance, pos.Z)
		end
		local dir = pos - anchor
		local len = dir.Magnitude
		local frac = 1
		if len > 0.05 then
			local hit = solidHit(anchor, dir)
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
		local down = groundBelow(result)
		if down and result.Y < down.Position.Y + clearance and down.Position.Y < result.Y + 8 then
			result = Vector3.new(result.X, down.Position.Y + clearance, result.Z)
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
			if name == "walkAway" then
				setShot("walkAerial", 0) -- a hard cut up into the air
				activeMem.to = d.to
			elseif name == "standoffStart" then
				setShot("standoffWide", if activeName == "walkAerial" then B.aerialDown else B.enter)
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
				if activeName ~= "lassoSwing" then
					setShot("lassoSwing", B.success)
				end
			elseif name == "lassoThrow" then
				-- The release: out to the two-shot to see it fly.
				setShot("lassoWide", 0)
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
				-- Behind the rope (tugShoulder), so the side it bolts to is the
				-- side of the screen the prompt is on (tugWide is side-on and
				-- tugFace mirrored). Already there: hold it, no hard cut each lunge.
				if activeName ~= "tugShoulder" then
					setShot("tugShoulder", 0, tonumber(d.dir) or currentSide)
				end
				lungeHold = (tonumber(d.window) or 0.8) + 0.6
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
		lungeHold -= dt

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
		elseif phase == "tug" and activeRT > TUG_HOLD and lungeHold <= 0 then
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
		-- In the tug (and its end), a blend to an angle far round the player
		-- would swing the camera past their head: cut instead.
		if pv and blendT == 0 and (phase == "tug" or phase == "fail") and pv.cf.LookVector:Dot(cfNew.LookVector) < 0.5 then
			pv = nil
			prev = nil
			blendT = 1
			snap = true
			sinceCut = 0
		end
		-- From the air down to a wide seen through a fence (a chase in a pen):
		-- cut, so the fence is gone with the new picture instead of fading out
		-- on the way down.
		if pv and blendT == 0 and activeName == "standoffWide" and fenceCovers(o.pos, cfNew.LookVector, { c.p, c.pEyes.Position, c.ac, c.aEyes.Position }) then
			pv = nil
			prev = nil
			blendT = 1
			snap = true
			sinceCut = 0
		end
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
		local wanted = pos
		local low = active ~= nil and active.low == true
		-- A small animal in Terrain grass (which can't be hidden) is lost in
		-- the blades from a shallow angle: after the intro, look down on it
		-- from at least grassPitch (less for bigger animals, none from 3 studs).
		local gp = TUNING.collision.grassPitch
		if curPhase ~= "intro" and c.lowClear >= TUNING.collision.grassClearance and c.H < gp[3] then
			-- gp: { pitch, up to this height, none from this height, tiny pitch, tiny height }
			local k = clamp01((gp[3] - c.H) / (gp[3] - gp[2]))
			local tiny = clamp01((gp[2] - c.H) / (gp[2] - gp[5]))
			local flatDist = Vector3.new(pos.X - c.ac.X, 0, pos.Z - c.ac.Z).Magnitude
			local needY = c.ac.Y + flatDist * math.tan(math.rad(lerp(gp[1], gp[4], tiny)) * k)
			if pos.Y < needY then
				pos = Vector3.new(pos.X, needY, pos.Z)
			end
		end
		pos = resolveCollision(b.anchor, pos, dt, if low then c.lowClear else TUNING.collision.groundClearance)
		-- Every shot: nothing small between the camera and the player or the
		-- animal (whichever the shot frames), hidden while it's in the way.
		hideScenery(pos, b.focus, fov, c.aspect)
		if (b.anchor - b.focus).Magnitude > 1 then
			hideScenery(pos, b.anchor, fov, c.aspect)
		end
		-- And the animal itself, whatever the shot centres on (grass clumps
		-- and flowers in front of a duck in the tug).
		if (c.ac - b.focus).Magnitude > 1 and (c.ac - b.anchor).Magnitude > 1 then
			hideScenery(pos, c.ac, fov, c.aspect)
		end
		-- The bodies and the faces: a log across the animal's head counts too.
		-- Several points on the animal (its back, both ends) and along the
		-- rope, not only the middle: a big leafy plant can cover a rump.
		local along = c.aLook * (math.max(size.Z, size.X) * 0.38)
		local targets = {
			c.p,
			c.ac,
			c.aEyes.Position,
			c.pEyes.Position,
			c.ac + UP * (c.H * 0.4),
			c.ac + along,
			c.ac - along,
		}
		if curPhase == "tug" or curPhase == "throw" or curPhase == "success" then
			local hand = c.p + UP * 1.2
			table.insert(targets, hand:Lerp(c.aEyes.Position, 0.33))
			table.insert(targets, hand:Lerp(c.aEyes.Position, 0.66))
		end
		for _, target in targets do
			solidHit(pos, target - pos, TUNING.collision.blockSize)
			blindOnLine(pos, target)
		end
		applyHidden()
		-- From high above, the player shows over a fence even right beside it.
		hideFences(pos, b.cf.LookVector, if activeName == "walkAerial" then {} else targets, dt, snap)
		snap = false
		-- Lifted off the ground (resolveCollision keeps it groundClearance up):
		-- keep looking at what the shot looked at, not over its head.
		if pos.Y - wanted.Y > 0.2 then
			local aimDist = math.max((b.focus - wanted).Magnitude, 1)
			local aim = wanted + b.cf.LookVector * aimDist
			if (aim - pos).Magnitude > 0.5 then
				rot = CFrame.lookAt(pos, aim) - pos
			end
		end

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

		-- In the animal's close-up the player would stand between the camera
		-- and the animal (the camera is just behind them): hide them for it.
		local playerShown = if activeName == "eyesAnimal" then 1 else 0
		for _, part in bodyParts do
			if part.LocalTransparencyModifier ~= playerShown then
				part.LocalTransparencyModifier = playerShown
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
		pcall(showScenery)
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
		-- Show the player again: the animal's close-up (eyesAnimal) hides
		-- them, and a chase left during it (the LEAVE button in the standoff)
		-- kept them invisible on their own screen until the next respawn.
		for _, part in bodyParts do
			pcall(function()
				part.LocalTransparencyModifier = 0
			end)
		end
		table.clear(bodyParts)
	end

	return self
end

return Cinematic
