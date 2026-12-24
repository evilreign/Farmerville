--!strict
-- The wild animal chase, client side (docs/CHASE.md). Owns the timeline:
--
--   intro   the player spots the animal, it bolts, the player launches after it
--   chase   key prompts one after another: a hit closes the gap, a miss opens it
--   finale  the player dives and grabs on; Space x20 inside the timing window
--   success / fail
--
-- Every frame (render step, just after the default camera) it moves the
-- player along the flee path the server planned, moves the animal ahead of
-- them, then lets the Cinematic place the camera and the effects. The
-- QteUI shows the prompts and reads the keys. The player's motion is the
-- standard AnimationTracks from AnimationLibrary; the animal plays its own
-- Run/Walk/Idle clips through AnimalAnimator.
--
--   Controller.start()     once, from App
--   Controller.isBusy()    a chase, or its result, is on screen
--   Controller.devSpawn()  Studio Command Bar (client): a wild animal right in front of you
--   Controller.devStats(speed, strength)  Studio: change your stats to try other difficulties

local CollectionService = game:GetService("CollectionService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local ChaseShared = Shared:WaitForChild("Chase")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local Config = require(ChaseShared:WaitForChild("Config"))
local AnimalStats = require(ChaseShared:WaitForChild("AnimalStats"))
local Difficulty = require(ChaseShared:WaitForChild("Difficulty"))
local Path = require(ChaseShared:WaitForChild("Path"))
local AnimationInfo = require(ChaseShared:WaitForChild("AnimationInfo"))

local Net = require(script.Parent.Parent.Net)
local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)
local Flight = require(script.Parent.Parent.Flight)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Types = require(script.Parent.Types)
local Cinematic = require(script.Parent.Cinematic)
local QteUI = require(script.Parent.QteUI)
local AnimationLibrary = require(script.Parent.AnimationLibrary)
local Lasso = require(script.Parent.Lasso)
local Squint = require(script.Parent.Squint)
local SoundIds = require(ChaseShared:WaitForChild("SoundIds"))
local LeadRopes = require(script.Parent.LeadRopes)
local NamingScreen = require(script.Parent.Parent.UI.NamingScreen)

local Controller = {}

local WILD_TAG = "FV_WildAnimal"
local SCAN_INTERVAL = 0.15
local RENDER_NAME = "FV_ChaseStep"
local SHOT_VARIANTS = 3
local MAX_ANIMAL_CLIP_RATE = 2.2 -- small animals scurry fast; above this the legs are a blur
local PLAYER_SPRING = 5.5 -- how quickly the player closes on the gap target (1/s)
local HOLD_AT_END = { "Chase_Notice", "Chase_Dive", "Chase_Leap", "Chase_Victory", "Chase_Victory_B", "Chase_Lasso", "Chase_Fail" }
local LAUNCH_BLEND = 0.9 -- seconds for the player to swing onto the path after launching

local player = Players.LocalPlayer
local busy = false
local LASSO_AT = 2.0 -- s into the success phase: the lasso throw starts
local LASSO_STEP_BACK = 3.2 -- studs the player steps out to the side to throw
local inCinematic = false -- a chase cinematic is on screen
local pendingNames: { any } = {} -- claimed animals to name once it ends
local namingQueued = false

-- Opens the naming screen for each claimed animal in turn, never over a
-- chase cinematic or another naming screen.
local function openNextName()
	if namingQueued or #pendingNames == 0 then
		return
	end
	namingQueued = true
	task.spawn(function()
		while #pendingNames > 0 do
			while inCinematic or NamingScreen.isOpen() do
				task.wait(0.25)
			end
			NamingScreen.open(table.remove(pendingNames, 1))
			task.wait(0.25)
		end
		namingQueued = false
	end)
end
local localCooldown: { [Model]: number } = {}
local started = false

local function clamp01(x: number): number
	return math.clamp(x, 0, 1)
end

-- A chase sound (Shared.Chase.SoundIds), if it has been uploaded.
local function playSound(name: string, volume: number, looped: boolean): Sound?
	local id = (SoundIds :: any)[name]
	if type(id) ~= "number" or id == 0 then
		return nil
	end
	local snd = Instance.new("Sound")
	snd.Name = "Chase_" .. name
	snd.SoundId = "rbxassetid://" .. id
	snd.Volume = volume
	snd.Looped = looped
	snd.Parent = game:GetService("SoundService")
	snd:Play()
	if not looped then
		snd.Ended:Once(function()
			snd:Destroy()
		end)
	end
	return snd
end

local function smooth(x: number): number
	x = clamp01(x)
	return x * x * (3 - 2 * x)
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

-- The default PlayerModule's controls, to switch walking off during the chase.
local function controls(): any
	local ok, c = pcall(function()
		local scripts = player:FindFirstChildOfClass("PlayerScripts")
		local module = scripts and scripts:FindFirstChild("PlayerModule")
		if module and module:IsA("ModuleScript") then
			return ((require :: any)(module)):GetControls()
		end
		return nil
	end)
	return if ok then c else nil
end

-------------------------------------------------------------------------------
-- One chase
-------------------------------------------------------------------------------
local function run(animal: Model, info: { [string]: any })
	local character = player.Character :: Model
	local humanoid = character:FindFirstChildOfClass("Humanoid") :: Humanoid
	local root = character:FindFirstChild("HumanoidRootPart") :: BasePart
	local camera = workspace.CurrentCamera
	local token = info.token :: number
	local points = info.points :: { Vector3 }
	local speed = info.speed :: number
	local chase = info.chase :: Difficulty.Chase
	local variantName = info.variant :: string
	local profile = AnimalStats.get(variantName)
	local sampler = Path.sampler(points)
	local rng = Random.new()
	local _, animalSize = animal:GetBoundingBox()
	local animalScale = Animals.sizeOf(animal)
	local halfLen = math.max(animalSize.X, animalSize.Z) / 2
	local hipOffset = (if humanoid.RigType == Enum.HumanoidRigType.R6 then 2 else humanoid.HipHeight) + root.Size.Y / 2

	local function groundY(p: Vector3): number
		return AnimalNav.ground(p.X, p.Z, p.Y)
	end

	-- Character setup: no walking, no auto-turn, no touch thumbstick.
	local ctl = controls()
	if ctl then
		pcall(function()
			ctl:Disable()
		end)
	end
	local oldAutoRotate = humanoid.AutoRotate
	humanoid.AutoRotate = false
	local oldTouch = GuiService.TouchControlsEnabled
	pcall(function()
		GuiService.TouchControlsEnabled = false
	end)

	local tracks = AnimationLibrary.load(humanoid)
	local baseSpeed: { [AnimationTrack]: number } = {}
	local markerConns: { RBXScriptConnection } = {}

	-- Scene shared with the cinematic.
	local startCF = root.CFrame
	local animalStart = animal:GetPivot()
	local scene: Types.Scene
	local targetScale, scaleEase = 1, 0.2
	scene = {
		camera = camera,
		character = character,
		root = root,
		humanoid = humanoid,
		animal = animal,
		animalSize = animalSize,
		profile = profile,
		chase = chase,
		variant = rng:NextInteger(1, SHOT_VARIANTS),
		rng = rng,
		playerCF = startCF,
		animalCF = animalStart,
		velocity = Vector3.zero,
		gap = Difficulty.gap(chase, 0, 0),
		timeScale = 1,
		setTimeScale = function(scale: number, easeTime: number)
			targetScale = math.clamp(scale, 0.05, 1)
			scaleEase = math.max(easeTime, 0.01)
		end,
	}

	local cine = Cinematic.new(scene)
	local okUi, uiOrErr = pcall(QteUI.new, player:WaitForChild("PlayerGui") :: PlayerGui)
	if not okUi then
		-- Nothing else owns the cinematic yet: put the camera / Lighting / FX back.
		pcall(function()
			cine:destroy()
		end)
		error(uiOrErr, 0)
	end
	local ui = uiOrErr :: QteUI.Ui

	-- Animation helpers --------------------------------------------------------
	local function play(name: string, fade: number?, speedMul: number?, timePos: number?): AnimationTrack?
		local t = tracks[name]
		if not t then
			return nil
		end
		baseSpeed[t] = speedMul or 1
		t:Play(fade or 0.15, 1, (speedMul or 1) * scene.timeScale)
		if timePos then
			t.TimePosition = timePos
		end
		return t
	end
	local function stop(name: string, fade: number?)
		local t = tracks[name]
		if t and t.IsPlaying then
			t:Stop(fade or 0.2)
		end
	end
	local function stopAll(fade: number?)
		for _, t in tracks do
			if t.IsPlaying then
				t:Stop(fade or 0.25)
			end
		end
	end
	local function onMarker(clip: string, marker: string, fn: () -> ())
		local t = tracks[clip]
		if t then
			table.insert(markerConns, t:GetMarkerReachedSignal(marker):Connect(fn))
		end
	end
	for clip, ci in AnimationInfo do
		-- One connection per marker name: a clip can list the same marker more
		-- than once (Stumble, Dive), and each connection fires on every one.
		local seen: { [string]: boolean } = {}
		for _, m in ci.markers do
			if (m.name == "FootL" or m.name == "FootR") and not seen[m.name] then
				seen[m.name] = true
				local side = if m.name == "FootL" then "L" else "R"
				onMarker(clip, m.name, function()
					cine:event("footstep", { side = side, who = "player" })
				end)
			end
		end
	end
	local grabbed = false
	for _, clip in { "Chase_Dive", "Chase_Leap" } do
		onMarker(clip, "Grab", function()
			if not grabbed then
				grabbed = true
				cine:event("grab")
			end
		end)
	end
	for _, clip in { "Chase_Dive", "Chase_Leap" } do
		onMarker(clip, "Land", function()
			cine:event("land")
		end)
	end
	onMarker("Chase_Fail", "Impact", function()
		cine:event("impact")
	end)
	onMarker("Chase_Victory", "Cheer", function()
		cine:event("cheer")
	end)
	onMarker("Chase_Victory_B", "Cheer", function()
		cine:event("cheer")
	end)
	-- The lasso: drawn by Lasso, timed by the Chase_Lasso clip's markers.
	local lasso: Lasso.Lasso? = nil
	local lassoStarted = false
	onMarker("Chase_Lasso", "LassoSwing", function()
		if lasso then
			lasso:swing()
			cine:event("lassoSwing")
		end
	end)
	onMarker("Chase_Lasso", "LassoThrow", function()
		if lasso then
			lasso:throw()
			cine:event("lassoThrow")
		end
	end)
	onMarker("Chase_Lasso", "LassoTight", function()
		if lasso then
			lasso:tight()
			cine:event("lassoTight")
		end
	end)

	local sprintSpeed = function(v: number): number
		local gs = (AnimationInfo.Chase_Sprint and AnimationInfo.Chase_Sprint.groundSpeed) or 13.5
		return math.clamp(v / gs, 0.45, 2.2)
	end
	local sprintName = if scene.variant == 2 then "Chase_Sprint_B" else "Chase_Sprint"

	-- Timeline state -----------------------------------------------------------
	local phase: Types.Phase = "intro"
	local phaseTime = 0
	local hits, misses = 0, 0
	local presses, finaleTime = 0, 0
	local animalS = 0 -- distance along the path
	local animalV = 0
	local playerS = -halfLen - Config.FAR_GAP * 0.5
	local playerV = 0
	local launched = false
	local sinceLaunch = 0
	local launchFrom = startCF
	local introFlags: { [string]: boolean } = {}
	local squint: (() -> ())? = nil -- undoes the player's squint
	local squintAnimal: (() -> ())? = nil
	local sounds: { [string]: Sound } = {}
	local side = if rng:NextNumber() < 0.5 then 1 else -1 -- which flank the player grabs
	local done = false
	inCinematic = true
	local promptTimer: thread? = nil
	local reported = false
	local caughtOnServer: boolean? = nil

	local function setPhase(p: Types.Phase)
		phase = p
		phaseTime = 0
	end

	local function report(success: boolean)
		if reported then
			return
		end
		reported = true
		task.spawn(function()
			local r = Net.request("ChaseResult", {
				token = token,
				hits = hits,
				misses = misses,
				presses = presses,
				finaleTime = finaleTime,
				distance = animalS,
			})
			caughtOnServer = r.ok and r.caught == true
			-- The naming screen comes through Net.AnimalClaimed: straight
			-- after the cinematic outside World 1, at the barrier inside it.
			if success and not caughtOnServer then
				warn("[Farmerville] Chase: the server didn't accept the catch:", r.error)
			end
		end)
	end

	local function toOutcome(success: boolean, reason: string?)
		if phase == "success" or phase == "fail" then
			return
		end
		if promptTimer then
			pcall(task.cancel, promptTimer)
			promptTimer = nil
		end
		setPhase(if success then "success" else "fail")
		stop("Chase_Hold", 0.25)
		stop(sprintName, 0.3)
		stop("Chase_Sprint_B", 0.3)
		stop("Chase_Sprint", 0.3)
		if success then
			-- The superhero landing most of the time, the fist pump now and then.
			play(if rng:NextNumber() < 0.7 then "Chase_Victory_B" else "Chase_Victory", 0.2)
			cine:event("success")
		else
			play("Chase_Fail", 0.15)
			cine:event("fail", { reason = reason or "finale" })
		end
		ui:result(success, profile, animalScale)
		report(success)
	end

	local function startFinale()
		setPhase("finale")
		ui:hint(nil)
		local dive = if rng:NextNumber() < 0.5 then "Chase_Dive" else "Chase_Leap"
		stop(sprintName, 0.12)
		play(dive, 0.1)
		cine:event("finaleStart", { window = chase.finaleWindow, presses = chase.finalePresses })
		task.delay(Config.FINALE_LEAD_IN, function()
			if done or phase ~= "finale" then
				return
			end
			if not grabbed then
				grabbed = true
				cine:event("grab")
			end
			stop("Chase_Dive", 0.15)
			stop("Chase_Leap", 0.15)
			play("Chase_Hold", 0.15)
			local t0 = os.clock()
			ui:finale(chase.finalePresses, chase.finaleWindow, function(count: number)
				if done or phase ~= "finale" then
					return
				end
				presses = count
				play("Chase_Tug", 0.04)
				cine:event("press", { count = count, presses = chase.finalePresses })
			end, function(success: boolean, count: number, timeUsed: number)
				presses = count
				finaleTime = if timeUsed > 0 then timeUsed else os.clock() - t0
				toOutcome(success, "finale")
			end)
		end)
	end

	local function nextPrompt()
		if done or phase ~= "chase" then
			return
		end
		if hits >= chase.hitsNeeded then
			startFinale()
			return
		end
		local pool: { Enum.KeyCode } = {}
		for i = 1, chase.keyPools do
			for _, k in Config.KEY_POOLS[i] do
				table.insert(pool, k)
			end
		end
		local key = pool[rng:NextInteger(1, #pool)]
		cine:event("prompt", { key = key, window = chase.promptWindow })
		ui:prompt(key, chase.promptWindow, function(hit: boolean, quality: string?, wrongKey: boolean)
			if done or phase ~= "chase" then
				return
			end
			if hit then
				hits += 1
				scene.gap = Difficulty.gap(chase, hits, misses)
				cine:event("hit", { quality = quality or "Good", gap = scene.gap })
				if quality == "Perfect" and tracks.Chase_Dash then
					play("Chase_Dash", 0.04)
					cine:event("dash", { gap = scene.gap })
				else
					play("Chase_Boost", 0.06)
				end
			else
				misses += 1
				scene.gap = Difficulty.gap(chase, hits, misses)
				play("Chase_Stumble", 0.08)
				cine:event("miss", { gap = scene.gap, wrongKey = wrongKey })
			end
			ui:setProgress(hits, chase.hitsNeeded, misses, chase.missesAllowed, scene.gap)
			if misses > chase.missesAllowed then
				promptTimer = task.delay(0.35, function()
					promptTimer = nil
					toOutcome(false, "misses")
				end)
				return
			end
			promptTimer = task.delay(chase.promptGap or Config.PROMPT_GAP, function()
				promptTimer = nil
				nextPrompt()
			end)
		end)
	end

	-- Clean-up: everything back to normal, however the chase ended.
	local diedConn: RBXScriptConnection? = nil
	local function cleanup()
		if done then
			return
		end
		done = true
		RunService:UnbindFromRenderStep(RENDER_NAME)
		if promptTimer then
			pcall(task.cancel, promptTimer)
		end
		if diedConn then
			diedConn:Disconnect()
		end
		for _, c in markerConns do
			c:Disconnect()
		end
		AnimalAnimator.setOverride(animal, nil)
		if squint then
			squint()
			squint = nil
		end
		if squintAnimal then
			squintAnimal()
			squintAnimal = nil
		end
		for _, snd in sounds do
			snd:Destroy()
		end
		table.clear(sounds)
		if lasso then
			lasso:destroy()
			lasso = nil
		end
		pcall(function()
			cine:destroy()
		end)
		pcall(function()
			ui:destroy()
		end)
		stopAll(0.3)
		for _, t in tracks do
			t:Destroy()
		end
		if humanoid.Parent then
			humanoid.AutoRotate = oldAutoRotate
		end
		if root.Parent then
			local p = root.Position
			local look = flat(root.CFrame.LookVector)
			root.AssemblyLinearVelocity = Vector3.zero
			root.CFrame = CFrame.lookAt(p, p + (if look.Magnitude > 0.01 then look else Vector3.new(0, 0, -1)))
		end
		if ctl then
			pcall(function()
				ctl:Enable()
			end)
		end
		pcall(function()
			GuiService.TouchControlsEnabled = oldTouch
		end)
		if not reported then
			reported = true
			task.spawn(Net.request, "ChaseCancel", { token = token })
		end
		inCinematic = false
		openNextName()
		localCooldown[animal] = os.clock() + Config.ESCAPE_COOLDOWN
		task.delay(Config.PLAYER_COOLDOWN, function()
			busy = false
		end)
	end

	diedConn = humanoid.Died:Connect(function()
		cleanup()
	end)

	-- The animal: its clip and rate each frame (AnimalAnimator poses the bones).
	AnimalAnimator.setOverride(animal, function(_dt: number)
		local ts = scene.timeScale
		if not introFlags.bolt then
			-- Stares the player down in the standoff.
			return "Idle", ts
		end
		if phase == "intro" and phaseTime - Config.INTRO.bolt < 0.35 then
			-- The draw: a rear or head toss as it bolts.
			return "Startle", ts
		end
		if phase == "finale" then
			return "Struggle", ts
		end
		if phase == "success" and animalV < 3 then
			return "Exhausted", ts
		end
		if animalV < 0.5 then
			return "Idle", ts
		end
		local walk = Animals.speed(profile.species, "Walk", animalScale)
		if animalV < walk * 1.6 then
			return "Walk", math.clamp(animalV / walk, 0.3, MAX_ANIMAL_CLIP_RATE) * ts
		end
		local flee = Animals.speed(profile.species, "Flee", animalScale)
		return "Flee", math.clamp(animalV / flee, 0.5, MAX_ANIMAL_CLIP_RATE) * ts
	end)

	-- Frame step ---------------------------------------------------------------
	local lastScale = 1
	-- In the standoff the animal turns to stare the player down; it bolts from there.
	local toPlayer = flat(startCF.Position - animalStart.Position)
	local animalTurn0 = animalStart - animalStart.Position
	local animalYaw0 = if toPlayer.Magnitude > 0.1 then CFrame.lookAt(Vector3.zero, toPlayer.Unit) else animalTurn0
	local function step(dtReal: number)
		if done then
			return
		end
		if not character.Parent or not root.Parent or not animal.Parent then
			cleanup()
			return
		end
		dtReal = math.min(dtReal, 1 / 20)
		-- Slow motion eases toward what the cinematic asked for.
		local k = 1 - math.exp(-dtReal / scaleEase * 3)
		scene.timeScale += (targetScale - scene.timeScale) * k
		if math.abs(scene.timeScale - targetScale) < 0.01 then
			scene.timeScale = targetScale
		end
		ui.timeScale = scene.timeScale
		if math.abs(scene.timeScale - lastScale) > 0.005 then
			lastScale = scene.timeScale
			for t, base in baseSpeed do
				if t.IsPlaying then
					t:AdjustSpeed(base * scene.timeScale)
				end
			end
		end
		-- One-shot clips that should hold their last pose until the next clip
		-- takes over (otherwise the default idle pose pops in between).
		for _, name in HOLD_AT_END do
			local t = tracks[name]
			if t and t.IsPlaying and t.Length > 0 and t.TimePosition >= t.Length - 0.04 and baseSpeed[t] ~= 0 then
				baseSpeed[t] = 0
				t:AdjustSpeed(0)
			end
		end
		local dt = dtReal * scene.timeScale
		phaseTime += dt
		sinceLaunch += dt

		-- Intro cues.
		if phase == "intro" then
			if not introFlags.notice then
				-- The standoff: square up, whistle, eyes, eyes, then the draw.
				introFlags.notice = true
				play("Chase_Standoff", 0.25)
				cine:event("standoffStart")
				local whistle = playSound("StandoffWhistle", 0.9, false)
				if whistle then
					sounds.whistle = whistle
				end
				local windLoop = playSound("Wind", 0.3, true)
				if windLoop then
					sounds.wind = windLoop
				end
			end
			local I = Config.INTRO
			if not introFlags.eyesPlayer and phaseTime >= I.eyesPlayer then
				introFlags.eyesPlayer = true
				cine:event("standoffEyes", { who = "player" })
				squint = Squint.player(character)
			end
			if not introFlags.eyesAnimal and phaseTime >= I.eyesAnimal then
				introFlags.eyesAnimal = true
				cine:event("standoffEyes", { who = "animal" })
				squintAnimal = Squint.animal(animal)
			end
			if not introFlags.wide and phaseTime >= I.wide then
				introFlags.wide = true
				cine:event("standoffWide")
				ui:title(profile, chase, { speed = info.playerSpeed :: number, strength = info.playerStrength :: number })
			end
			if not introFlags.bolt and phaseTime >= Config.INTRO.bolt then
				introFlags.bolt = true
				cine:event("standoffEnd")
				cine:event("bolt")
				playSound("StandoffSting", 1, false)
				if squintAnimal then
					squintAnimal()
					squintAnimal = nil
				end
				local wind = sounds.wind
				if wind then
					sounds.wind = nil
					game:GetService("TweenService"):Create(wind, TweenInfo.new(1.2), { Volume = 0 }):Play()
					task.delay(1.3, function()
						wind:Destroy()
					end)
				end
			end
			if not introFlags.launch and phaseTime >= Config.INTRO.launch then
				introFlags.launch = true
				launched = true
				sinceLaunch = 0
				launchFrom = root.CFrame
				stop("Chase_Standoff", 0.08)
				if squint then
					squint()
					squint = nil
				end
				play("Chase_Launch", 0.08)
				local launchLen = (AnimationInfo.Chase_Launch and AnimationInfo.Chase_Launch.length) or 0.55
				task.delay(launchLen * 0.92, function()
					if not done and (phase == "intro" or phase == "chase") then
						play(sprintName, 0.1, sprintSpeed(speed))
					end
				end)
				cine:event("launch")
			end
			if phaseTime >= Config.INTRO.length then
				setPhase("chase")
				cine:event("chaseStart")
				ui:setProgress(0, chase.hitsNeeded, 0, chase.missesAllowed, scene.gap)
				promptTimer = task.delay(Config.FIRST_PROMPT_DELAY, function()
					promptTimer = nil
					nextPrompt()
				end)
			end
		end

		-- Animal speed for this phase.
		local animalTarget = 0
		if introFlags.bolt then
			animalTarget = speed
		end
		if phase == "finale" then
			animalTarget = speed * 0.22 -- bucking in place, dragging the player along
		elseif phase == "success" then
			animalTarget = 0
		elseif phase == "fail" then
			animalTarget = speed * 1.15
		end
		local accel = if phase == "success" then 1.6 elseif introFlags.bolt and animalV < speed * 0.5 then 3.5 else 2.2
		animalV += (animalTarget - animalV) * (1 - math.exp(-accel * dt))
		animalS += animalV * dt

		-- Where the player wants to be along the path.
		local gapStuds = Config.CLOSE_GAP + (Config.FAR_GAP - Config.CLOSE_GAP) * scene.gap
		local wantS = animalS - halfLen - gapStuds
		local lateral = 0
		if phase == "finale" then
			local a = smooth(phaseTime / (Config.FINALE_LEAD_IN * 0.7))
			wantS = animalS - halfLen * (1 - 0.55 * a) - (1 - a) * Config.CLOSE_GAP
			lateral = side * a * (math.min(animalSize.X, animalSize.Z) * 0.5 + 0.9)
		end
		local backOff = 0 -- 0..1: stepping back from the animal to throw the lasso
		if phase == "success" then
			-- Start the lasso throw once the victory pose has landed.
			if not lassoStarted and phaseTime >= LASSO_AT then
				lassoStarted = true
				if tracks.Chase_Lasso then
					lasso = Lasso.new(character, animal, workspace)
					play("Chase_Lasso", 0.3)
				end
			end
			backOff = if lasso then smooth((phaseTime - LASSO_AT) / 0.45) else 0
			wantS = math.min(playerS + playerV * dt, animalS - halfLen * (0.4 - 0.3 * backOff))
			lateral = side * (math.min(animalSize.X, animalSize.Z) * 0.5 + 1.1 + LASSO_STEP_BACK * backOff)
		end
		if phase == "fail" then
			-- Let go and tumble to a stop.
			playerV = math.max(0, playerV - 22 * dt)
			playerS += playerV * dt
		elseif launched then
			local k2 = 1 - math.exp(-PLAYER_SPRING * dt)
			local newS = playerS + (wantS - playerS) * k2
			-- Never faster than 1.6x the chase speed (keeps a surge believable).
			local maxStep = speed * 1.6 * dt
			newS = math.clamp(newS, playerS - maxStep, playerS + maxStep)
			playerV = (newS - playerS) / math.max(dt, 1e-4)
			playerS = newS
		end
		if math.abs(playerV) > 0.5 and launched then
			local t = tracks[sprintName]
			if t and t.IsPlaying and phase == "chase" then
				baseSpeed[t] = sprintSpeed(math.max(playerV, speed * 0.6))
				t:AdjustSpeed(baseSpeed[t] * scene.timeScale)
			end
		end

		-- Animal pose.
		local apos, adir = sampler:at(animalS)
		local acf: CFrame
		if not introFlags.bolt then
			local face = smooth(phaseTime / 0.8)
			acf = CFrame.new(animalStart.Position) * animalTurn0:Lerp(animalYaw0, face)
		else
			local turn = smooth((phaseTime - Config.INTRO.bolt) / 0.35)
			if phase ~= "intro" then
				turn = 1
			end
			local target = CFrame.lookAt(Vector3.zero, adir)
			local rot = animalYaw0:Lerp(target, turn)
			acf = CFrame.new(apos.X, groundY(apos), apos.Z) * rot
		end
		if phase == "finale" or (phase == "success" and phaseTime < 1) then
			-- The Struggle clip does the bucking; this adds a little whole-body sway.
			local b = 0.35 * profile.cinematic.buck * (if phase == "success" then 1 - phaseTime else 1)
			local t = os.clock()
			acf *= CFrame.Angles(math.sin(t * 8.5) * 0.07 * b, math.sin(t * 3.1) * 0.05 * b, math.sin(t * 6.2) * 0.06 * b)
		end
		animal:PivotTo(acf)

		-- Player pose: on the path behind the animal (blending in from where
		-- they stood when they launched).
		local ppos, pdir = sampler:at(playerS)
		local right = Vector3.new(-pdir.Z, 0, pdir.X)
		ppos += right * lateral
		local pcf: CFrame
		if not launched then
			local toAnimal = flat(acf.Position - startCF.Position)
			local look = if toAnimal.Magnitude > 0.1 then toAnimal.Unit else flat(startCF.LookVector).Unit
			local turnIn = smooth(phaseTime / 0.3)
			pcf = startCF.Rotation:Lerp(CFrame.lookAt(Vector3.zero, look), turnIn) + startCF.Position
		else
			local onPath = CFrame.lookAt(Vector3.new(ppos.X, groundY(ppos) + hipOffset, ppos.Z), Vector3.new(ppos.X, groundY(ppos) + hipOffset, ppos.Z) + pdir)
			local a = smooth(sinceLaunch / LAUNCH_BLEND)
			pcf = launchFrom:Lerp(onPath, a)
		end
		if phase == "finale" or phase == "success" then
			-- Face the animal's flank while hanging on.
			local toA = flat(acf.Position - pcf.Position)
			if toA.Magnitude > 0.2 then
				pcf = CFrame.lookAt(pcf.Position, pcf.Position + pdir:Lerp(toA.Unit, if phase == "success" then 0.8 + 0.2 * backOff else 0.45))
			end
		end
		root.CFrame = pcf
		root.AssemblyLinearVelocity = pdir * (if launched then playerV else 0)

		scene.playerCF = pcf
		scene.animalCF = acf
		scene.velocity = adir * animalV

		-- Ran out of path, or the animal got too far: it gets away.
		if (phase == "chase" or phase == "finale") and animalS > sampler.length - 10 then
			toOutcome(false, "misses")
		end

		if lasso then
			lasso:update(dtReal)
		end
		cine:update(dtReal, phase, phaseTime)

		if (phase == "success" and phaseTime >= Config.SUCCESS_LENGTH) or (phase == "fail" and phaseTime >= Config.FAIL_LENGTH) then
			cleanup()
		end
	end

	RunService:BindToRenderStep(RENDER_NAME, Enum.RenderPriority.Camera.Value + 1, function(dt)
		local ok, err = pcall(step, dt)
		if not ok then
			warn("[Farmerville] Chase stopped by an error:", err)
			cleanup()
		end
	end)
end

-------------------------------------------------------------------------------
-- Trigger
-------------------------------------------------------------------------------
local function canChase(): (Model?, Humanoid?, BasePart?)
	if busy or Flight.isFlying() or BuildMode.active or NamingScreen.isOpen() or player:GetAttribute("InMinigame") then
		return nil, nil, nil
	end
	local char = player.Character
	local humanoid = char and char:FindFirstChildOfClass("Humanoid")
	local root = char and char:FindFirstChild("HumanoidRootPart")
	if not humanoid or humanoid.Health <= 0 or not root or not root:IsA("BasePart") then
		return nil, nil, nil
	end
	if humanoid.SeatPart then
		return nil, nil, nil
	end
	return char, humanoid, root
end

local function tryBegin(animal: Model)
	busy = true
	local result = Net.request("ChaseBegin", { animal = animal })
	if not result.ok then
		if result.outmatched then
			-- Too fast or strong for you: say so once, then leave it be a while.
			(Net.Notify :: any):Fire(tostring(result.error), "error")
			localCooldown[animal] = os.clock() + 20
			busy = false
			return
		end
		warn("[Farmerville] Chase didn't start:", result.error)
		localCooldown[animal] = os.clock() + 3
		busy = false
		return
	end
	-- canChase() says no while busy, so check the character with busy off.
	busy = false
	local char, _, _ = canChase()
	busy = true
	if not char then
		warn("[Farmerville] Chase cancelled: your character can't chase right now (flying, building, seated or no character).")
		task.spawn(Net.request, "ChaseCancel", { token = result.token })
		task.delay(Config.PLAYER_COOLDOWN, function()
			busy = false
		end)
		return
	end
	local ok, err = pcall(run, animal, result)
	if not ok then
		warn("[Farmerville] Chase failed to start:", err)
		task.spawn(Net.request, "ChaseCancel", { token = result.token })
		-- run() may have got part way: give the player their controls and camera back.
		AnimalAnimator.setOverride(animal, nil)
		pcall(function()
			game:GetService("ContextActionService"):UnbindAction("FV_ChaseQTE") -- QteUI's key sink
			local gui = player:FindFirstChildOfClass("PlayerGui")
			for _, name in { "FV_ChaseQTE", "ChaseCinematic" } do
				local leftover = gui and gui:FindFirstChild(name)
				if leftover then
					leftover:Destroy()
				end
			end
			local fx = workspace:FindFirstChild("ChaseFX")
			if fx then
				fx:Destroy()
			end
			local ctl = controls()
			if ctl then
				ctl:Enable()
			end
			GuiService.TouchControlsEnabled = true
			local cam = workspace.CurrentCamera
			cam.CameraType = Enum.CameraType.Custom
			local h = (char :: Model):FindFirstChildOfClass("Humanoid")
			if h then
				h.AutoRotate = true
				cam.CameraSubject = h
			end
		end)
		localCooldown[animal] = os.clock() + Config.ESCAPE_COOLDOWN
		busy = false
	end
end

local function scan()
	-- The admin menu's "no battles" switch.
	if player:GetAttribute("BattlesOff") == true then
		return
	end
	local char, _, root = canChase()
	if not char or not root then
		return
	end
	local now = os.clock()
	for m, untilT in localCooldown do
		if untilT <= now then
			localCooldown[m] = nil -- don't keep destroyed animals around
		end
	end
	local best: Model? = nil
	local bestD = math.huge
	for _, inst in CollectionService:GetTagged(WILD_TAG) do
		if inst:IsA("Model") and inst:IsDescendantOf(workspace) and not inst:GetAttribute("ChasedBy") and not inst:GetAttribute("Caught") then
			-- A runaway from someone else's farm is theirs to catch.
			local ownerId = inst:GetAttribute("OwnerUserId")
			if ownerId and ownerId ~= player.UserId then
				continue
			end
			if (localCooldown[inst] or 0) <= now then
				local pivot = inst:GetPivot().Position
				local d = flat(pivot - root.Position).Magnitude
				if d < 60 and math.abs(pivot.Y - root.Position.Y) < 12 then
					local _, size = inst:GetBoundingBox()
					local reach = Config.TRIGGER_DISTANCE + math.max(size.X, size.Z) / 2
					if d <= reach and d < bestD then
						best, bestD = inst, d
					end
				end
			end
		end
	end
	if best then
		task.spawn(tryBegin, best)
	end
end

function Controller.isBusy(): boolean
	return busy
end

function Controller.start()
	if started then
		return
	end
	started = true
	LeadRopes.start()
	local claimed = Net.AnimalClaimed :: any
	claimed:Connect(function(record)
		table.insert(pendingNames, record)
		openNextName()
	end)
	task.spawn(function()
		while true do
			task.wait(SCAN_INTERVAL)
			local ok, err = pcall(scan)
			if not ok then
				warn("[Farmerville] Chase scan:", err)
			end
		end
	end)
end

-- The Command Bar gets its own fresh copy of these modules, where Net was
-- never started, so the dev helpers call the Request remote directly.
local function devRequest(action: string, payload: { [string]: any }): { [string]: any }
	local remotes = ReplicatedStorage:FindFirstChild("Remotes")
	local request = remotes and remotes:FindFirstChild("Request")
	if not request or not request:IsA("RemoteFunction") then
		return { ok = false, error = "The server hasn't made its remotes yet. Try again in a moment." }
	end
	local ok, result = pcall(function()
		return request:InvokeServer(action, payload)
	end)
	if not ok or type(result) ~= "table" then
		return { ok = false, error = tostring(result) }
	end
	return result
end

-- Studio Command Bar (client side while playing):
--   require(game.Players.LocalPlayer.PlayerScripts.Client.Chase.Controller).devSpawn()
function Controller.devSpawn(variant: string?, size: number?)
	local r = devRequest("ChaseDevSpawn", { variant = variant, size = size })
	if r.ok then
		print("[Farmerville] Chase: a wild animal is waiting in front of you. Walk up to it!")
	else
		warn("[Farmerville] Chase:", r.error)
	end
end

--   ...Controller).devStats(20, 5)   -- fast but weak; try other numbers
function Controller.devStats(speed: number?, strength: number?)
	local r = devRequest("ChaseDevStats", { speed = speed, strength = strength })
	if r.ok then
		print(string.format("[Farmerville] Chase stats now Speed %s, Strength %s", tostring(player:GetAttribute("Speed")), tostring(player:GetAttribute("Strength"))))
	else
		warn("[Farmerville] Chase:", r.error)
	end
end

return Controller
