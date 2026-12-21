--!strict
-- Visual effects of the chase cinematic. Cinematic.luau owns the camera and
-- forwards every Controller event here; this module turns them into:
--   Screen  letterbox bars, radial speed lines, vignette pulses, flashes
--   Post    colour grade, blur pulses, subject-tracking depth of field and the
--           anime "impact frame" on the grab
--   World   dust, clods, shockwave rings, sparks, wind streaks, hand trails,
--           finale aura, success burst + god-ray, fail dust cloud
-- All intensities and colours are in the tables below; per-creature changes
-- come from scene.profile.cinematic. destroy() removes everything it made and
-- is safe to call more than once or mid-effect.

local Players = game:GetService("Players")

local Types = require(script.Parent.Types)
local Config = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Chase"):WaitForChild("Config"))
local Util = require(script.Util)
local Screen = require(script.Screen)
local Post = require(script.Post)
local World = require(script.World)

local Effects = {}

local COLORS = {
	white = Color3.fromRGB(255, 253, 246),
	gold = Color3.fromRGB(255, 212, 110),
	red = Color3.fromRGB(200, 30, 24),
	dark = Color3.fromRGB(8, 6, 10),
}

-- Letterbox bar height (fraction of the screen, per bar) for each phase.
local LETTERBOX = { intro = 0.11, chase = 0.085, finale = 0.125, success = 0.1, fail = 0.1 }
local LETTERBOX_OUT = 0.7 -- seconds before the end of success/fail the bars slide away

-- Vignette opacity per phase (chase adds tension the further behind you are).
local VIGNETTE = { intro = 0.28, chase = 0.18, chaseGap = 0.22, finale = 0.34, finaleProgress = 0.2, success = 0.12, fail = 0.5 }

local SPEED = {
	minSpeed = 14, -- studs/s where speed lines start
	fullSpeed = 28,
	lineScale = 0.75, -- speed lines at full intensity (bursts add on top)
}

-- Pulses fired by events: { flashOpacity, flashSeconds, linesBurst, linesSeconds, blur }
local PULSES = {
	notice = { 0.1, 0.25, 0.55, 0.45, 0 },
	bolt = { 0, 0, 0.8, 0.4, 10 },
	launch = { 0.25, 0.22, 1.0, 0.55, 6 },
	hitGood = { 0.12, 0.15, 0.6, 0.35, 2 },
	hitPerfect = { 0.35, 0.2, 1.0, 0.45, 4 },
	finaleStart = { 0, 0, 0.7, 0.4, 3 },
	grab = { 0, 0, 1.3, 0.65, 9 },
	success = { 0.55, 0.55, 1.2, 0.9, 6 },
	fail = { 0, 0, 0, 0, 5 },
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
	local screen = Screen.new(playerGui, scene.camera, scene.rng)
	local post = Post.new(scene.camera)
	local world = World.new(scene, tasks)

	local alive = true
	local phase: Types.Phase = "intro"
	local finaleProgress = 0
	local impactStep = 0 -- >0 while the grab's impact frame sequence runs
	post.setGrade("intro")

	local function pulse(p: { number }, color: Color3?)
		if p[1] > 0 then
			screen.flash(color or COLORS.white, p[1], p[2])
		end
		if p[3] > 0 then
			screen.burstLines(p[3], p[4], color)
		end
		if p[5] > 0 then
			post.blur(p[5])
		end
	end

	local self = {} :: Fx

	function self:event(name: string, data: { [string]: any }?)
		if not alive then
			return
		end
		local d: { [string]: any } = data or {}
		local ok, err = pcall(function()
			if name == "notice" then
				post.setGrade("intro")
				pulse(PULSES.notice)
			elseif name == "bolt" then
				world.bolt()
				pulse(PULSES.bolt)
				post.pulse(0.2, 0.05, 0, 0.35)
			elseif name == "launch" then
				world.launch()
				pulse(PULSES.launch)
				post.setGrade("chase")
			elseif name == "chaseStart" then
				post.setGrade("chase")
			elseif name == "hit" then
				local perfect = d.quality == "Perfect"
				world.hit(perfect)
				if perfect then
					pulse(PULSES.hitPerfect, COLORS.gold)
					post.pulse(0.25, 0.2, 0.05, 0.3)
				else
					pulse(PULSES.hitGood)
					post.pulse(0.12, 0.1, 0.02, 0.2)
				end
			elseif name == "miss" then
				world.miss()
				screen.pulseVignette(COLORS.red, 0.62, 0.65)
				post.pulse(0.1, -0.45, -0.04, 0.5)
				post.blur(4)
			elseif name == "footstep" then
				if d.who == nil or d.who == "player" then
					world.footstep(if d.side == "L" then "L" else "R")
				end
			elseif name == "finaleStart" then
				world.finaleStart()
				post.setGrade("finale")
				pulse(PULSES.finaleStart)
				finaleProgress = 0
			elseif name == "grab" then
				world.grab()
				pulse(PULSES.grab)
				impactStep = 1
			elseif name == "press" then
				local count = tonumber(d.count) or 0
				local presses = tonumber(d.presses) or Config.FINALE_PRESSES
				finaleProgress = Util.clamp01(count / math.max(presses, 1))
				world.press(count, presses)
				screen.flash(COLORS.gold, 0.04 + 0.1 * finaleProgress, 0.12)
				screen.burstLines(0.3 + 0.5 * finaleProgress, 0.25, COLORS.gold)
				if count % 5 == 0 then
					post.pulse(0.15 + 0.15 * finaleProgress, 0.1, 0.03, 0.25)
					screen.pulseVignette(COLORS.gold, 0.18, 0.3)
				end
			elseif name == "success" then
				world.success()
				post.setGrade("success")
				pulse(PULSES.success, COLORS.gold)
				post.pulse(0.3, 0.3, 0.08, 0.6)
			elseif name == "fail" then
				world.fail()
				post.setGrade("fail")
				pulse(PULSES.fail)
				screen.pulseVignette(COLORS.dark, 0.45, 0.9)
				post.pulse(0.1, -0.4, -0.05, 0.8)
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
		screen.burstLines(0.5 * strength, 0.3)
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
		phase = newPhase
		local ts = scene.timeScale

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
		screen.setSpeedLines(intensity * SPEED.lineScale)

		-- Letterbox + vignette per phase.
		local bars = LETTERBOX[phase] or 0
		if phase == "success" and phaseTime > Config.SUCCESS_LENGTH - LETTERBOX_OUT then
			bars = 0
		elseif phase == "fail" and phaseTime > Config.FAIL_LENGTH - LETTERBOX_OUT then
			bars = 0
		end
		screen.setLetterbox(bars)
		local vig = VIGNETTE.intro
		if phase == "chase" then
			vig = VIGNETTE.chase + VIGNETTE.chaseGap * scene.gap
		elseif phase == "finale" then
			vig = VIGNETTE.finale + VIGNETTE.finaleProgress * finaleProgress
		elseif phase == "success" then
			vig = VIGNETTE.success
		elseif phase == "fail" then
			vig = VIGNETTE.fail
		end
		if bars == 0 and (phase == "success" or phase == "fail") then
			vig = 0
			post.setGrade("none")
		end
		screen.setVignette(vig)

		-- Impact frame (grab): white frame, two black & white frames, fade.
		if impactStep > 0 then
			if impactStep == 1 then
				screen.setFlashNow(COLORS.white, 0.92)
			elseif impactStep == 2 then
				screen.setFlashNow(COLORS.white, 0)
				post.impactFrames(2)
			elseif impactStep == 4 then
				screen.flash(COLORS.white, 0.4, 0.3)
				impactStep = -1
			end
			impactStep += 1
		end

		Util.stepTasks(tasks, dt, ts)
		screen.update(dt)
		post.update(dt, ts)
		world.update(dt, phase, phaseTime, camCF)
	end

	function self:destroy()
		if not alive then
			return
		end
		alive = false
		Util.clearTasks(tasks)
		local fns: { () -> () } = { world.destroy, post.destroy, screen.destroy }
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
