--!strict
-- Visual effects of the chase cinematic, in a western / action-movie style.
-- Cinematic.luau owns the camera and forwards every Controller event here;
-- this module turns them into:
--   Screen  2.39:1 letterbox (and the narrow "eyes" strip of the standoff
--           close-ups), warm vignette pulses, flashes
--   Film    film grain, flicker and scratches, blowing-dust streaks, heat
--           shimmer, anamorphic lens flares and a flare on the sun
--   Post    sun-bleached sepia grades with crushed shadows, blur pulses, heat
--           haze wobble, sun rays, punch frames, subject depth of field
--   World   dust (hooves, feet, explosions, blowing dust, motes), grit, a
--           tumbleweed, restrained sparks, the finale dust churn
-- Events (fx:event(name, data)), on top of the ones listed in Types.luau:
--   "walkAway" { from, to, seconds } a tumbleweed rolls along behind the player's walk-off
--   "standoffStart"               deep warm grade, wind + blowing dust, heat haze, tumbleweed
--   "standoffEyes" { who }        bars close to a narrow strip (extreme close-up), harder grade
--   "standoffWide"                bars back to the 2.39:1 letterbox
--   "standoffEnd"                 grade eases into the chase grade, wind and haze settle
--   "bulletTime" { duration }     extra grain and a sun-ray swell
-- Every intensity and colour is in the tables below. destroy() removes
-- everything it made and is safe to call more than once or mid-effect.

local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")

local Types = require(script.Parent.Types)
local Config = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Chase"):WaitForChild("Config"))
local Util = require(script.Util)
local Screen = require(script.Screen)
local Film = require(script.Film)
local Post = require(script.Post)
local World = require(script.World)

local Effects = {}

local COLORS = {
	cream = Color3.fromRGB(255, 238, 206),
	sun = Color3.fromRGB(255, 190, 110),
	blood = Color3.fromRGB(120, 24, 10),
	dark = Color3.fromRGB(20, 10, 4),
}

-- Letterbox: the picture is cropped to this aspect ratio (bars at least
-- `minBar` of the screen each so wide screens still get a sliver).
local LETTERBOX = {
	aspect = 2.39,
	minBar = 0.05,
	maxBar = 0.2,
	eyesStrip = 0.55, -- visible strip height for the face close-ups (Cinematic TUNING.shots.eyes.strip)
	eyesSeconds = 0.25,
	wideSeconds = 0.35,
	phaseSeconds = 0.6,
	out = 0.7, -- seconds before the end of success/fail the bars slide away
}

-- Per-phase looks. standoff/eyes are layered on top of the phase while active.
local VIGNETTE = { intro = 0.32, standoff = 0.45, eyes = 0.62, chase = 0.2, chaseGap = 0.2, finale = 0.34, finaleProgress = 0.18, success = 0.2, fail = 0.5 }
local GRAIN = { intro = 0.55, standoff = 0.75, chase = 0.4, finale = 0.5, success = 0.45, fail = 0.7, bulletTime = 0.9 }
local HAZE = { intro = 0.35, standoff = 1, chase = 0, finale = 0, success = 0.3, fail = 0.2 }
local WIND = { intro = 0.25, standoff = 1, chase = 0, finale = 0, success = 0.2, fail = 0.35 }
local MOTES = { intro = 0.6, standoff = 1, chase = 0.15, finale = 0.2, success = 1, fail = 0.4 }
local SUN_FLARE = { intro = 0.35, standoff = 0.5, success = 0.45 } -- soft flare on the sun when it is in shot

local SPEED = { minSpeed = 14, fullSpeed = 28 }

-- Warm flashes fired by events: { flashOpacity, flashSeconds, blur, sunRays, lensFlare }
local PULSES = {
	notice = { 0.06, 0.3, 0, 0.08, 0.35 },
	bolt = { 0, 0, 8, 0.1, 0 },
	launch = { 0.12, 0.22, 6, 0, 0 },
	hitGood = { 0.05, 0.15, 2, 0, 0 },
	hitPerfect = { 0.16, 0.2, 3, 0.08, 0.55 },
	dash = { 0.08, 0.2, 6, 0, 0.4 },
	finaleStart = { 0, 0, 3, 0, 0 },
	grab = { 0.3, 0.35, 9, 0.25, 1 },
	land = { 0.12, 0.25, 5, 0, 0 },
	success = { 0.35, 0.6, 5, 0.35, 1 },
	cheer = { 0.1, 0.3, 0, 0.15, 0.6 },
	lassoTight = { 0.1, 0.25, 0, 0.1, 0.5 },
	impact = { 0, 0, 5, 0, 0 },
	fail = { 0, 0, 4, 0, 0 },
}

export type Fx = {
	event: (self: Fx, name: string, data: { [string]: any }?) -> (),
	update: (self: Fx, dt: number, phase: Types.Phase, phaseTime: number, camCF: CFrame) -> (),
	setFocus: (self: Fx, distance: number, radius: number, far: number, near: number) -> (),
	whip: (self: Fx, strength: number) -> (),
	folder: (self: Fx) -> Instance?,
	destroy: (self: Fx) -> (),
}

function Effects.new(scene: Types.Scene): Fx
	local player = Players.LocalPlayer
	local playerGui = if player then player:FindFirstChildOfClass("PlayerGui") else nil

	local tasks = Util.tasks()
	local camera = scene.camera
	local screen = Screen.new(playerGui, camera)
	local film = Film.new(screen.gui, camera, scene.rng)
	local post = Post.new(camera)
	local world = World.new(scene, tasks)
	local size = scene.animalSize

	local alive = true
	local phase: Types.Phase = "intro"
	local finaleProgress = 0
	local standoff = false
	local eyes = false
	local bulletLeft = 0
	local lastCam = camera.CFrame
	local sunVisible = false
	local sunScreen: Vector2? = nil
	local sunCheck = 0

	local sunParams = RaycastParams.new()
	sunParams.FilterType = Enum.RaycastFilterType.Exclude
	sunParams.IgnoreWater = true
	sunParams.FilterDescendantsInstances = { world.folder, scene.character, scene.animal }

	local function animalCenter(): Vector3
		return scene.animalCF.Position + Vector3.new(0, size.Y * 0.5, 0)
	end
	local function contact(): Vector3
		return scene.playerCF.Position:Lerp(animalCenter(), 0.45)
	end
	local function toScreen(p: Vector3): Vector2?
		local v, onScreen = camera:WorldToViewportPoint(p)
		if not onScreen or v.Z <= 0 then
			return nil
		end
		return Vector2.new(v.X, v.Y)
	end
	-- Where a lens flare sits: on the sun when it's in shot, else just above `at`.
	local function flarePoint(at: Vector3?): Vector2?
		if sunVisible and sunScreen then
			return sunScreen
		end
		if at then
			return toScreen(at + Vector3.new(0, 1.5, 0))
		end
		return nil
	end

	local function letterbox(): number
		local view = camera.ViewportSize
		local w, h = math.max(view.X, 1), math.max(view.Y, 1)
		return math.clamp((1 - (w / LETTERBOX.aspect) / h) * 0.5, LETTERBOX.minBar, LETTERBOX.maxBar)
	end

	local function pulse(p: { number }, at: Vector3?)
		if p[1] > 0 then
			screen.flash(COLORS.cream, p[1], p[2])
		end
		if p[3] > 0 then
			post.blur(p[3])
		end
		if p[4] > 0 then
			post.sunRays(p[4])
		end
		if p[5] > 0 then
			film.flare(flarePoint(at), p[5], 0.35 + 0.4 * p[5])
		end
	end

	local function setEyes(on: boolean)
		if eyes == on then
			return
		end
		eyes = on
		post.setEyes(on)
		world.setWeedHidden(on)
	end

	local function endStandoff()
		standoff = false
		setEyes(false)
	end

	post.setGrade("intro")

	local self = {} :: Fx

	function self:event(name: string, data: { [string]: any }?)
		if not alive then
			return
		end
		local d: { [string]: any } = data or {}
		local ok, err = pcall(function()
			if name == "notice" then
				post.setGrade("intro")
				pulse(PULSES.notice, animalCenter())
				screen.pulseVignette(COLORS.dark, 0.2, 0.6)
			elseif name == "walkAway" then
				-- The aerial walk-off: a tumbleweed rolls along behind the player.
				local from, to, seconds = d.from, d.to, tonumber(d.seconds)
				if typeof(from) == "Vector3" and typeof(to) == "Vector3" and seconds and seconds > 0.3 then
					world.tumbleweedBehind(from, to, seconds)
				end
			elseif name == "standoffStart" then
				standoff = true
				post.setGrade("standoff")
				world.tumbleweed()
				screen.pulseVignette(COLORS.dark, 0.25, 0.8)
			elseif name == "standoffEyes" then
				standoff = true
				setEyes(true)
				-- A hard cut in: a beat of extra contrast and a dark edge.
				post.pulse(0.18, -0.1, -0.03, 0.4)
				screen.pulseVignette(COLORS.dark, 0.3, 0.5)
			elseif name == "standoffWide" then
				setEyes(false)
			elseif name == "standoffEnd" then
				endStandoff()
				post.setGrade("chase")
			elseif name == "bolt" then
				endStandoff()
				world.bolt()
				pulse(PULSES.bolt)
				post.pulse(0.15, -0.05, 0, 0.35)
			elseif name == "launch" then
				endStandoff()
				world.launch()
				pulse(PULSES.launch)
				post.setGrade("chase")
			elseif name == "chaseStart" then
				endStandoff()
				post.setGrade("chase")
			elseif name == "hit" then
				local perfect = d.quality == "Perfect"
				world.hit(perfect)
				if perfect then
					pulse(PULSES.hitPerfect, scene.playerCF.Position)
					post.pulse(0.15, 0.05, 0.03, 0.3)
				else
					pulse(PULSES.hitGood)
					post.pulse(0.08, 0.04, 0.01, 0.2)
				end
			elseif name == "dash" then
				world.dash()
				pulse(PULSES.dash, scene.playerCF.Position)
			elseif name == "miss" then
				world.miss()
				screen.pulseVignette(COLORS.blood, 0.55, 0.65)
				post.pulse(0.1, -0.4, -0.04, 0.5)
				post.blur(4)
			elseif name == "footstep" then
				if d.who == nil or d.who == "player" then
					world.footstep(if d.side == "L" then "L" else "R")
				end
			elseif name == "finaleStart" then
				endStandoff()
				world.finaleStart()
				post.setGrade("finale")
				pulse(PULSES.finaleStart)
				finaleProgress = 0
			elseif name == "grab" then
				world.grab()
				pulse(PULSES.grab, contact())
				post.punch({ "bright" })
				screen.pulseVignette(COLORS.dark, 0.3, 0.5)
			elseif name == "land" then
				world.land()
				pulse(PULSES.land)
				post.punch({ "bright" })
			elseif name == "press" then
				local count = tonumber(d.count) or 0
				local presses = tonumber(d.presses) or Config.FINALE_PRESSES
				finaleProgress = Util.clamp01(count / math.max(presses, 1))
				world.press(count, presses)
				screen.flash(COLORS.sun, 0.02 + 0.05 * finaleProgress, 0.12)
				if count % 5 == 0 then
					post.pulse(0.1 + 0.1 * finaleProgress, 0.05, 0.02, 0.25)
					screen.pulseVignette(COLORS.sun, 0.12, 0.3)
				end
			elseif name == "tugStart" then
				-- The tug-of-war on the rope: the finale's look.
				endStandoff()
				post.setGrade("finale")
				pulse(PULSES.finaleStart)
				finaleProgress = Util.clamp01(1 - (tonumber(d.x) or 0.5))
			elseif name == "heave" then
				finaleProgress = Util.clamp01(1 - (tonumber(d.x) or 0.5))
				screen.flash(COLORS.sun, 0.02 + 0.04 * finaleProgress, 0.1)
				local count = tonumber(d.count) or 0
				if count % 5 == 0 then
					post.pulse(0.1 + 0.1 * finaleProgress, 0.05, 0.02, 0.25)
				end
			elseif name == "braced" then
				screen.pulseVignette(COLORS.sun, 0.15, 0.3)
			elseif name == "slip" then
				screen.pulseVignette(COLORS.blood, 0.45, 0.55)
				post.pulse(0.1, -0.3, -0.04, 0.4)
				post.blur(3)
			elseif name == "bulletTime" then
				bulletLeft = math.max(bulletLeft, tonumber(d.duration) or 0.8)
				post.sunRays(0.15)
			elseif name == "success" then
				world.success()
				post.setGrade("success")
				pulse(PULSES.success, contact())
				post.pulse(0.2, 0.1, 0.05, 0.6)
			elseif name == "cheer" then
				pulse(PULSES.cheer, scene.playerCF.Position + Vector3.new(0, 3, 0))
			elseif name == "lassoThrow" then
				post.blur(3)
			elseif name == "lassoTight" then
				world.lassoTight()
				pulse(PULSES.lassoTight, animalCenter())
			elseif name == "impact" then
				world.impact()
				pulse(PULSES.impact)
				post.punch({ "dark" })
			elseif name == "fail" then
				world.fail()
				post.setGrade("fail")
				pulse(PULSES.fail)
				screen.pulseVignette(COLORS.dark, 0.45, 0.9)
				post.pulse(0.1, -0.3, -0.05, 0.8)
			end
		end)
		if not ok then
			warn("[Farmerville] chase fx event " .. name .. ": " .. tostring(err))
		end
	end

	function self:whip(strength: number)
		if not alive then
			return
		end
		post.blur(6 + 8 * strength)
	end

	function self:setFocus(distance: number, radius: number, far: number, near: number)
		if alive then
			post.setFocus(distance, radius, far, near)
		end
	end

	function self:folder(): Instance?
		return if alive then world.folder else nil
	end

	function self:update(dt: number, newPhase: Types.Phase, phaseTime: number, camCF: CFrame)
		if not alive then
			return
		end
		-- The sprint and the throw look like the chase, the tug like the finale.
		if newPhase == "throw" then
			newPhase = "chase"
		elseif newPhase == "tug" then
			newPhase = "finale"
		end
		if newPhase ~= phase and (newPhase == "chase" or newPhase == "finale" or newPhase == "success" or newPhase == "fail") then
			endStandoff() -- the camera may skip standoffEnd; never leave the strip closed
		end
		phase = newPhase
		local ts = scene.timeScale
		bulletLeft = math.max(0, bulletLeft - dt)

		-- Speed intensity: ground speed, boosted when close to the animal.
		local v = scene.velocity
		local speed = Vector3.new(v.X, 0, v.Z).Magnitude
		local speedK = Util.clamp01((speed - SPEED.minSpeed) / (SPEED.fullSpeed - SPEED.minSpeed))
		local intensity = 0
		if phase == "chase" then
			intensity = speedK * (0.55 + 0.45 * (1 - scene.gap))
		elseif phase == "finale" then
			intensity = speedK * (0.7 + 0.3 * finaleProgress)
		end
		intensity *= math.clamp(ts, 0.3, 1)
		world.setSpeedIntensity(intensity)

		-- Which look applies: standoff overrides the intro values.
		local key: string = if standoff and phase == "intro" then "standoff" else phase
		local ending = (phase == "success" and phaseTime > Config.SUCCESS_LENGTH - LETTERBOX.out)
			or (phase == "fail" and phaseTime > Config.FAIL_LENGTH - LETTERBOX.out)

		-- Letterbox.
		if ending then
			screen.setBars(0, LETTERBOX.out * 0.8)
		elseif eyes then
			screen.setBars((1 - LETTERBOX.eyesStrip) * 0.5, LETTERBOX.eyesSeconds)
		else
			screen.setBars(letterbox(), if screen.barFraction() > 0.3 then LETTERBOX.wideSeconds else LETTERBOX.phaseSeconds)
		end

		-- Vignette.
		local vig = VIGNETTE.intro
		if eyes then
			vig = VIGNETTE.eyes
		elseif key == "standoff" then
			vig = VIGNETTE.standoff
		elseif phase == "chase" then
			vig = VIGNETTE.chase + VIGNETTE.chaseGap * scene.gap
		elseif phase == "finale" then
			vig = VIGNETTE.finale + VIGNETTE.finaleProgress * finaleProgress
		elseif phase == "success" then
			vig = VIGNETTE.success
		elseif phase == "fail" then
			vig = VIGNETTE.fail
		end

		-- Film, haze, wind, motes.
		local grain = GRAIN[key] or 0.4
		if bulletLeft > 0 then
			grain = math.max(grain, GRAIN.bulletTime)
		end
		local haze = HAZE[key] or 0
		local wind = WIND[key] or 0
		local motes = MOTES[key] or 0
		if ending then
			vig, grain, haze, wind = 0, 0, 0, 0
			post.setGrade("none")
		end
		screen.setVignette(vig)
		film.setGrain(grain)
		film.setHaze(haze)
		post.setHaze(haze)
		world.setWind(wind)
		world.setMotes(motes)
		local windSide = world.windDirection():Dot(camCF.RightVector)
		film.setWind(wind * math.clamp(math.abs(windSide) * 1.4, 0.35, 1), windSide)

		-- Sun flare: only when the sun is in shot and nothing blocks it.
		sunCheck -= dt
		local camMoved = (camCF.Position - lastCam.Position).Magnitude > 4 or camCF.LookVector:Dot(lastCam.LookVector) < 0.95
		lastCam = camCF
		if sunCheck <= 0 or camMoved then
			sunCheck = 0.15
			local dir = Lighting:GetSunDirection()
			sunVisible = false
			sunScreen = nil
			if dir.Y > 0.02 then
				local p = toScreen(camCF.Position + dir * 500)
				if p then
					local hit = workspace:Raycast(camCF.Position, dir * 600, sunParams)
					if not hit then
						sunVisible = true
						sunScreen = p
					end
				end
			end
		elseif sunVisible then
			sunScreen = toScreen(camCF.Position + Lighting:GetSunDirection() * 500)
			sunVisible = sunScreen ~= nil
		end
		local sunK = SUN_FLARE[key] or 0
		film.setSun(if sunVisible and not ending then sunScreen else nil, sunK)

		Util.stepTasks(tasks, dt, ts)
		screen.update(dt)
		film.update(dt)
		post.update(dt, ts)
		world.update(dt, phase, phaseTime, camCF)
	end

	function self:destroy()
		if not alive then
			return
		end
		alive = false
		Util.clearTasks(tasks)
		local fns: { () -> () } = { world.destroy, post.destroy, film.destroy, screen.destroy }
		for _, fn in fns do
			local ok, err = pcall(fn)
			if not ok then
				warn("[Farmerville] chase fx cleanup: " .. tostring(err))
			end
		end
	end

	return self
end

return Effects
