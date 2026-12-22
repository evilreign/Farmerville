--!strict
-- Visual effects of the chase cinematic. Cinematic.luau owns the camera and
-- forwards every Controller event here; this module turns them into:
--   Screen  letterbox bars, radial speed lines, vignette pulses, flashes
--   Post    colour grade, blur pulses, subject-tracking depth of field and the
--           anime "impact frame" on the grab
--   World   dust, clods, shockwave rings, sparks, wind streaks, hand trails,
--           finale aura, success burst + god-ray, fail dust cloud
--   Comic   (world) ink outlines on the character and the animal, impact-frame
--           silhouettes, "Spider-Verse" focus tint, 3D onomatopoeia words,
--           neon afterimages
--   Panel   (screen) radial ink / zoom lines, slash streaks, the comic panel
--           freeze-frame with halftone + caption, chromatic aberration
-- Cinematic forwards every Controller event to fx:event (including "dash",
-- "land", "impact" and "cheer"), so nothing else needs calling.
-- All intensities and colours are in the tables below; per-creature changes
-- come from scene.profile.cinematic. destroy() removes everything it made and
-- is safe to call more than once or mid-effect.

local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")

local Types = require(script.Parent.Types)
local Config = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Chase"):WaitForChild("Config"))
local Util = require(script.Util)
local Screen = require(script.Screen)
local Post = require(script.Post)
local World = require(script.World)
local Comic = require(script.Comic)
local Panel = require(script.Panel)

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

-- Comic / anime layer --------------------------------------------------------
local COMIC = {
	inkByDay = true, -- black manga speed lines in daylight, white at night
	dayHours = { 6.5, 17.8 }, -- Lighting.ClockTime range that counts as day
	panelOnBolt = true,
	panelOnGrab = true,
	panelGrabScale = 0.55, -- hold time of the grab panel relative to the bolt one
	pressWordEvery = 4, -- an impact word every N good presses
	-- { seconds, strength } of the world-drains / subjects-pop focus.
	focus = { bolt = { 0.75, 1 }, grab = { 0.6, 0.9 }, success = { 0.95, 1 }, cheer = { 0.45, 0.6 } },
	-- Impact frames: one Post mode per rendered frame (see Post.impactModes).
	impactFrames = {
		perfect = { "ink" },
		grab = { "ink", "dark", "ink" },
		land = { "dark", "ink" },
		impact = { "ink" },
	},
	inkFade = 0.2,
	impactTail = { grab = 0.4, land = 0.25, perfect = 0.12, impact = 0.2 }, -- white flash after the frames -- seconds the radial ink lines take to fade after the last impact frame
	aberration = { perfect = 2, dash = 2, grab = 3, land = 2, impact = 2, success = 2, bolt = 2 },
	ghosts = { launch = { 3, 0.05 }, dash = { 4, 0.045 } },
	diveTrailInterval = 0.06,
	dash = { lines = 1.4, linesSeconds = 0.5, blur = 5 },
}

-- Words (a random one from each list). Per-species extras below.
local WORDS: { [string]: { string } } = {
	notice = { "!?" },
	bolt = { "!!" },
	launch = { "WHOOSH!", "FWOOSH!" },
	dash = { "ZOOM!", "ZWOOM!", "VROOM!" },
	miss = { "OOF!", "WHOOPS!" },
	grab = { "GRAB!", "GOTCHA!" },
	land = { "THUD!", "WHUMP!" },
	press = { "BAM!", "POW!", "WHAM!", "KRAK!", "THWACK!", "BOOM!", "SMASH!" },
	success = { "YEEHAW!" },
	cheer = { "WOO-HOO!", "YAHOO!" },
	lassoThrow = { "FWIP!", "WHIRR!" },
	lassoTight = { "YOINK!", "LASSOED!", "GOT 'EM!" },
	fail = { "...whiff" },
	impact = { "WHAM!", "SPLAT!" },
}
local SPECIES_WORDS: { [string]: { [string]: { string } } } = {
	Horse = { bolt = { "NEIGH!", "HYEEE!" } },
	Cow = { bolt = { "MOO!", "MOOO!" } },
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
	local comic = Comic.new(scene, world.folder, tasks)
	local panel = Panel.new(playerGui, scene.camera, scene.rng)
	local rng = scene.rng
	local size = scene.animalSize
	local species = scene.profile.species
	local pressWord = 0
	local impactQueue: { string } = {}
	local impactTail = 0 -- white flash after the last impact frame (0 = none pending)
	local impactRunning = false
	local impactFocus: () -> Vector3 = function()
		return scene.playerCF.Position
	end
	local grabbedFx = false

	-- Anchor points (read live, so words can follow the action).
	local function groundOffset(): number
		local h = scene.humanoid
		local legs = if h.RigType == Enum.HumanoidRigType.R6 then 2 else h.HipHeight
		return legs + scene.root.Size.Y * 0.5
	end
	local function playerGround(): Vector3
		return scene.playerCF.Position - Vector3.new(0, groundOffset(), 0)
	end
	local function playerHead(): Vector3
		return scene.playerCF.Position + Vector3.new(0, 3.2, 0)
	end
	local function playerChest(): Vector3
		return scene.playerCF.Position + Vector3.new(0, 0.8, 0)
	end
	local function animalCenter(): Vector3
		return scene.animalCF.Position + Vector3.new(0, size.Y * 0.5, 0)
	end
	local function animalHead(): Vector3
		return (scene.animalCF * CFrame.new(0, size.Y * 1.05, -size.Z * 0.4)).Position
	end
	local function contact(): Vector3
		return scene.playerCF.Position:Lerp(animalCenter(), 0.45)
	end
	local function screenOf(at: () -> Vector3): () -> Vector2?
		return function(): Vector2?
			local ok, p = pcall(at)
			if not ok then
				return nil
			end
			local v = scene.camera:WorldToViewportPoint(p)
			if v.Z <= 0 then
				return nil
			end
			return Vector2.new(v.X, v.Y)
		end
	end
	local function wordFor(kind: string): string
		local sp = SPECIES_WORDS[species]
		local list = (sp and sp[kind]) or WORDS[kind] or { "!" }
		return list[rng:NextInteger(1, #list)]
	end
	local function isDay(): boolean
		local t = Lighting.ClockTime
		return t >= COMIC.dayHours[1] and t <= COMIC.dayHours[2]
	end
	local function inkColor(): Color3
		return if isDay() then Panel.INK else Panel.PAPER
	end
	-- Anime impact frame: queued Post modes + matching subject silhouettes and
	-- radial ink lines on `focus`, one per rendered frame.
	local function impactFrame(kind: string, focus: () -> Vector3)
		local modes = COMIC.impactFrames[kind]
		if not modes then
			return
		end
		post.impactSequence(modes)
		for _, m in modes do
			if #impactQueue < 8 then
				table.insert(impactQueue, m)
			end
		end
		impactFocus = focus
		impactTail = math.max(impactTail, COMIC.impactTail[kind] or 0)
	end
	local function aberration(kind: string, strength: number?)
		local frames = COMIC.aberration[kind]
		if frames then
			panel.aberration(frames, strength)
		end
	end
	local function focusBeat(kind: string)
		local f = COMIC.focus[kind]
		if f then
			post.focus(f[1], f[2])
			comic.focus(f[1], f[2])
		end
	end
	local function captionFor(): (string, string?)
		local cin = scene.profile.cinematic
		local name = string.upper(cin.displayName or "Wild Animal")
		local first = string.sub(name, 1, 1)
		local article = if string.find("AEIOU", first, 1, true) then "AN " else "A "
		local tag = cin.tagline
		return article .. name .. " APPEARS!", if type(tag) == "string" and tag ~= "" then tag else nil
	end
	screen.setInk(if COMIC.inkByDay and isDay() then 1 else 0)

	local alive = true
	local phase: Types.Phase = "intro"
	local finaleProgress = 0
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
				comic.word(wordFor("notice"), "notice", animalHead, true)
			elseif name == "bolt" then
				world.bolt()
				pulse(PULSES.bolt)
				post.pulse(0.2, 0.05, 0, 0.35)
				if COMIC.panelOnBolt then
					local cap, sub = captionFor()
					panel.comic(cap, sub, 1)
				end
				focusBeat("bolt")
				comic.pulse(2)
				aberration("bolt")
				comic.word(wordFor("bolt"), "animal", animalHead, true)
			elseif name == "launch" then
				world.launch()
				pulse(PULSES.launch)
				post.setGrade("chase")
				local g = COMIC.ghosts.launch
				comic.ghosts(g[1], g[2])
				panel.inkLines("zoom", inkColor(), nil, 0, 0.35, 0.6)
				local at = playerGround() + Vector3.new(0, 2, 0)
				comic.word(wordFor("launch"), "whoosh", function()
					return at
				end, false)
			elseif name == "chaseStart" then
				post.setGrade("chase")
			elseif name == "hit" then
				local perfect = d.quality == "Perfect"
				world.hit(perfect)
				if perfect then
					pulse(PULSES.hitPerfect, COLORS.gold)
					post.pulse(0.25, 0.2, 0.05, 0.3)
					impactFrame("perfect", playerChest)
					aberration("perfect", 0.8)
				else
					pulse(PULSES.hitGood)
					post.pulse(0.12, 0.1, 0.02, 0.2)
					comic.pulse(1)
				end
			elseif name == "dash" then
				local D = COMIC.dash
				screen.burstLines(D.lines, D.linesSeconds, COLORS.gold)
				post.blur(D.blur)
				panel.inkLines("zoom", inkColor(), screenOf(animalCenter), 0, 0.4, 1)
				panel.slash(COLORS.white)
				local g = COMIC.ghosts.dash
				comic.ghosts(g[1], g[2])
				aberration("dash", 0.7)
				comic.word(wordFor("dash"), "zoom", playerHead, true)
			elseif name == "miss" then
				world.miss()
				comic.word(wordFor("miss"), "miss", playerHead, true)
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
				grabbedFx = false
				comic.setTrail(true, COMIC.diveTrailInterval)
			elseif name == "grab" then
				world.grab()
				pulse(PULSES.grab)
				comic.setTrail(false)
				if not grabbedFx then
					grabbedFx = true
					impactFrame("grab", contact)
					if COMIC.panelOnGrab then
						panel.comic(nil, nil, COMIC.panelGrabScale)
					end
					focusBeat("grab")
					aberration("grab")
					comic.word(wordFor("grab"), "grab", contact, true)
				end
			elseif name == "land" then
				comic.setTrail(false)
				impactFrame("land", contact)
				aberration("land")
				comic.pulse(2)
				comic.word(wordFor("land"), "impact", contact, true, 0.9)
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
					comic.pulse(1)
				end
				if COMIC.pressWordEvery > 0 and count > 0 and count % COMIC.pressWordEvery == 0 then
					pressWord += 1
					local list = WORDS.press
					local text = list[(pressWord - 1) % #list + 1]
					local off = Vector3.new(rng:NextNumber(-1.5, 1.5), rng:NextNumber(0.5, 2.5), rng:NextNumber(-1.5, 1.5))
					comic.word(text, "press", function()
						return contact() + off
					end, true, 0.8 + 0.5 * finaleProgress)
				end
			elseif name == "success" then
				world.success()
				post.setGrade("success")
				pulse(PULSES.success, COLORS.gold)
				post.pulse(0.3, 0.3, 0.08, 0.6)
				comic.setTrail(false)
				focusBeat("success")
				comic.pulse(2)
				aberration("success")
				comic.word(wordFor("success"), "success", function()
					return scene.playerCF.Position:Lerp(animalCenter(), 0.5) + Vector3.new(0, 3, 0)
				end, true)
			elseif name == "cheer" then
				focusBeat("cheer")
				comic.pulse(1)
				screen.flash(COLORS.gold, 0.18, 0.3)
				comic.word(wordFor("cheer"), "cheer", playerHead, true)
			elseif name == "lassoThrow" then
				comic.pulse(1)
				comic.word(wordFor("lassoThrow"), "whoosh", playerHead, true)
			elseif name == "lassoTight" then
				focusBeat("cheer")
				comic.pulse(2)
				screen.flash(COLORS.gold, 0.15, 0.25)
				comic.word(wordFor("lassoTight"), "grab", animalHead, true)
			elseif name == "impact" then
				impactFrame("impact", playerGround)
				aberration("impact", 0.8)
				comic.pulse(2)
				comic.word(wordFor("impact"), "impact", playerGround, false, 0.85)
			elseif name == "fail" then
				world.fail()
				comic.setTrail(false)
				comic.word(wordFor("fail"), "sad", playerHead, true)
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

		-- Anime impact frames: one mode per rendered frame. "ink" = paper-white
		-- world, black subjects, black ink lines; "dark" = the inverse.
		if #impactQueue > 0 then
			local mode = table.remove(impactQueue, 1) :: string
			local dark = mode == "dark"
			comic.silhouette(if dark then "light" else "dark")
			panel.inkLines("impact", if dark then Panel.PAPER else Panel.INK, screenOf(impactFocus), 1, COMIC.inkFade, 1)
			impactRunning = true
		elseif impactRunning then
			impactRunning = false
			comic.silhouette(nil)
			if impactTail > 0 then
				screen.flash(COLORS.white, impactTail, 0.3)
			end
			impactTail = 0
		end

		-- Manga speed-line ink follows the time of day; white on the sad fail.
		screen.setInk(if COMIC.inkByDay and isDay() and phase ~= "fail" then 1 else 0)

		Util.stepTasks(tasks, dt, ts)
		screen.update(dt)
		post.update(dt, ts)
		world.update(dt, phase, phaseTime, camCF)
		comic.update(dt)
		panel.update(dt)
	end

	function self:destroy()
		if not alive then
			return
		end
		alive = false
		Util.clearTasks(tasks)
		local fns: { () -> () } = { comic.destroy, panel.destroy, world.destroy, post.destroy, screen.destroy }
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
