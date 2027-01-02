--!strict
-- The wild animal chase, client side (docs/CHASE.md). Owns the timeline:
--
--   intro   the western standoff; the animal bolts, the player launches after it
--   chase   a short sprint to close in (no input)
--   throw   the lasso throw on the run (Chase_Lasso), until the noose cinches
--   tug     the tug-of-war on the rope: Space hauls it in, A / D brace when it
--           lunges to a side (Difficulty: strength sets the pull, speed the lunges)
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
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local LoadingScreen = require(Shared:WaitForChild("LoadingScreen"))
local ChaseShared = Shared:WaitForChild("Chase")
local Animals = require(Shared:WaitForChild("Animals"))
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local AnimalNav = require(Shared:WaitForChild("AnimalNav"))
local OpenZones = require(Shared:WaitForChild("OpenZones"))
local Config = require(ChaseShared:WaitForChild("Config"))
local Wary = require(ChaseShared:WaitForChild("Wary"))
local ChaseReach = require(ChaseShared:WaitForChild("ChaseReach"))
local AnimalStats = require(ChaseShared:WaitForChild("AnimalStats"))
local Difficulty = require(ChaseShared:WaitForChild("Difficulty"))
local Path = require(ChaseShared:WaitForChild("Path"))
local AnimationInfo = require(ChaseShared:WaitForChild("AnimationInfo"))

local Net = require(script.Parent.Parent.Net)
local Controls = require(script.Parent.Parent.Controls)
local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)
local Flight = require(script.Parent.Parent.Flight)
local Building = require(script.Parent.Parent.Build.Building)
local MapMode = require(script.Parent.Parent.Build.MapMode)
local Types = require(script.Parent.Types)
local Cinematic = require(script.Parent.Cinematic)
local QteUI = require(script.Parent.QteUI)
local AnimationLibrary = require(script.Parent.AnimationLibrary)
local Lasso = require(script.Parent.Lasso)
local RopeMesh = require(script.Parent.RopeMesh)
local Squint = require(script.Parent.Squint)
local SoundIds = require(ChaseShared:WaitForChild("SoundIds"))
local LeadRopes = require(script.Parent.LeadRopes)
local NamingScreen = require(script.Parent.Parent.UI.NamingScreen)
local CrateShow = require(script.Parent.Parent.CrateShow)
local SoundMix = require(script.Parent.Parent.SoundMix)
local AnimalSounds = require(script.Parent.Parent.AnimalSounds)
local State = require(script.Parent.Parent.State)
local Tips = require(script.Parent.Parent.Tutorial.Tips)

local Controller = {}

local WILD_TAG = "FV_WildAnimal"
local SCAN_INTERVAL = 0.15
local RENDER_NAME = "FV_ChaseStep"
local SHOT_VARIANTS = 3
local MAX_ANIMAL_CLIP_RATE = 2.2 -- small animals scurry fast; above this the legs are a blur
local PLAYER_SPRING = 5.5 -- how quickly the player closes on the gap target (1/s)
local HOLD_AT_END = { "Chase_Notice", "Chase_Dive", "Chase_Leap", "Chase_Victory", "Chase_Victory_B", "Chase_Lasso", "Chase_Fail" }
local MUSIC_VOLUME, JINGLE_VOLUME = 0.45, 0.6
local TUNES = { "ChaseMusic", "ChaseMusic2" } -- they take turns, a chase each
local LAUNCH_BLEND = 0.9 -- seconds for the player to swing onto the path after launching

local player = Players.LocalPlayer
local busy = false
local tunesPlayed = 0
local TUG_BLEND = 0.6 -- seconds for the animal to swing from its flee line into the tug
local TUG_ANGLE = math.rad(50) -- how far off the rope line the animal's body points as it pulls
local LUNGE_ANGLE = math.rad(28) -- how far to the side the rope swings when it lunges
local LUNGE_TIME = 0.55 -- seconds a lunge's bolt lasts (it then settles back)
local hasControls = false -- walking is switched off for a chase, or for the tip before one
local inCinematic = false -- a chase cinematic is on screen
local pendingNames: { any } = {} -- claimed animals to name once it ends
local namingQueued = false

-- Opens the naming screen for each claimed animal in turn, never over a
-- chase cinematic, the loading screen of a teleport or another naming screen.
local function openNextName()
	if namingQueued or #pendingNames == 0 then
		return
	end
	namingQueued = true
	task.spawn(function()
		while #pendingNames > 0 do
			while inCinematic or LoadingScreen.isShown() or NamingScreen.isOpen() do
				task.wait(0.25)
			end
			NamingScreen.open(table.remove(pendingNames, 1))
			while NamingScreen.isOpen() do
				task.wait(0.1)
			end
		end
		namingQueued = false
	end)
end
local localCooldown: { [Model]: number } = {}
local REPLY_TIME = 3 -- seconds: by then the server has said how long this animal is wary of us (Wary)
local started = false

-- The stream of the chased animal to the server (see ChaseService.onSync).
local function syncRemote(): UnreliableRemoteEvent?
	local remotes = ReplicatedStorage:FindFirstChild("Remotes")
	local r = remotes and remotes:FindFirstChild("ChaseSync")
	return if r and r:IsA("UnreliableRemoteEvent") then r else nil
end

local function clamp01(x: number): number
	return math.clamp(x, 0, 1)
end

-- A chase sound (Shared.Chase.SoundIds), if it has been uploaded. It loads from here on;
-- playSound also starts it.
local function makeSound(name: string, volume: number, looped: boolean): Sound?
	local id = (SoundIds :: any)[name]
	if type(id) ~= "number" or id == 0 then
		return nil
	end
	local snd = Instance.new("Sound")
	snd.Name = "Chase_" .. name
	snd.SoundId = "rbxassetid://" .. id
	snd.Volume = volume
	snd.Looped = looped
	SoundMix.effect(snd)
	snd.Parent = game:GetService("SoundService")
	if not looped then
		snd.Ended:Once(function()
			snd:Destroy()
		end)
	end
	return snd
end

local function playSound(name: string, volume: number, looped: boolean): Sound?
	local snd = makeSound(name, volume, looped)
	if snd then
		snd:Play()
	end
	return snd
end

-- Turns a sound down to nothing in that many seconds, and then it's gone.
local function fadeAway(snd: Sound, seconds: number)
	TweenService:Create(snd, TweenInfo.new(seconds), { Volume = 0 }):Play()
	task.delay(seconds + 0.1, function()
		snd:Destroy()
	end)
end

local function smooth(x: number): number
	x = clamp01(x)
	return x * x * (3 - 2 * x)
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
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
	local profile = AnimalStats.get(variantName, Animals.finishOf(animal))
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
	local ctl = Controls.get()
	if ctl then
		pcall(function()
			hasControls = true
			ctl:Disable()
		end)
	end
	humanoid:UnequipTools() -- a bucket or a bag of feed is in the way of the clips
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
		gap = 0.75,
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

	-- Paces apart, seen from the air: the player walks off to the standoff
	-- distance (at least STANDOFF_WALK_MIN studs, so the shot always has a
	-- walk), turns to face the animal and holds a beat, while the camera looks
	-- down on the gap from high above and a tumbleweed rolls along behind
	-- them (Cinematic walkAerial, Effects "walkAway"). The animal stays where
	-- it is. The cinematic then blends down into the standoff's wide shot.
	do
		local ap = animal:GetPivot().Position
		local function apart(): Vector3
			return Vector3.new(root.Position.X - ap.X, 0, root.Position.Z - ap.Z)
		end
		local function frame()
			local dt = task.wait()
			scene.playerCF = root.CFrame
			scene.animalCF = animal:GetPivot()
			cine:update(dt, "intro", 0)
		end
		local want = Config.STANDOFF_GAP + halfLen
		local away = apart()
		local dir = if away.Magnitude > 0.1 then away.Unit else flat(-root.CFrame.LookVector)
		local goal = math.max(want, away.Magnitude + Config.STANDOFF_WALK_MIN)
		local target = Vector3.new(ap.X, root.Position.Y, ap.Z) + dir * goal
		local walkTime = math.min((goal - away.Magnitude) / Config.STANDOFF_WALK_SPEED, Config.STANDOFF_WALK_MAX)
		cine:event("walkAway", {
			from = root.Position,
			to = target,
			seconds = walkTime + 0.15 + Config.STANDOFF_TURN + Config.STANDOFF_HOLD,
		})
		-- At a walk, whatever their Speed. The walk is driven here, like the
		-- rest of the chase moves the player (root CFrame each frame, with
		-- the velocity, so it replicates to everyone watching), and the
		-- avatar's own walk clip plays: Humanoid:MoveTo left real players
		-- standing still (Alex, 27 Dec), whatever stopped it.
		local walkTrack: AnimationTrack? = nil
		pcall(function()
			local animate = character:FindFirstChild("Animate")
			local walkValue = animate and animate:FindFirstChild("walk")
			local anim = walkValue and walkValue:FindFirstChildWhichIsA("Animation")
			local animator = humanoid:FindFirstChildOfClass("Animator")
			if anim and animator then
				local tr = animator:LoadAnimation(anim)
				tr.Looped = true
				tr.Priority = Enum.AnimationPriority.Movement
				-- The R15 walk is made for 8 studs a second at its own speed (Animate's normalizedWalkSpeed).
				tr:Play(0.2, 1, Config.STANDOFF_WALK_SPEED / 8)
				walkTrack = tr
			end
		end)
		local walkFrom = root.Position
		local look = CFrame.lookAt(Vector3.zero, dir)
		local t0 = os.clock()
		local walked = 0
		local need = goal - away.Magnitude
		while walked < need and os.clock() - t0 < Config.STANDOFF_WALK_MAX + 0.5 do
			if not character.Parent or not root.Parent or humanoid.Health <= 0 or not animal.Parent then
				break
			end
			walked = math.min(need, (os.clock() - t0) * Config.STANDOFF_WALK_SPEED)
			local flatPos = walkFrom + dir * walked
			local pos = Vector3.new(flatPos.X, groundY(flatPos) + hipOffset, flatPos.Z)
			root.CFrame = CFrame.new(pos) * look
			root.AssemblyLinearVelocity = dir * Config.STANDOFF_WALK_SPEED
			frame()
		end
		if root.Parent then
			root.AssemblyLinearVelocity = Vector3.zero
		end
		local wt = walkTrack
		if wt then
			wt:Stop(0.25)
			task.delay(0.5, function()
				wt:Destroy()
			end)
		end
		t0 = os.clock()
		while os.clock() - t0 < 0.15 and root.Parent do -- the last step settles before the turn
			frame()
		end
		-- Turn round to face it.
		local toA = -apart()
		if toA.Magnitude > 0.1 and root.Parent then
			local from = root.CFrame
			local face = CFrame.lookAt(from.Position, from.Position + toA.Unit)
			t0 = os.clock()
			while os.clock() - t0 < Config.STANDOFF_TURN and root.Parent do
				local k = (os.clock() - t0) / Config.STANDOFF_TURN
				root.CFrame = from:Lerp(CFrame.new(root.Position) * (face - face.Position), k * k * (3 - 2 * k))
				frame()
			end
			if root.Parent then
				root.CFrame = CFrame.new(root.Position) * (face - face.Position)
			end
		end
		t0 = os.clock()
		while os.clock() - t0 < Config.STANDOFF_HOLD and root.Parent do
			frame()
		end
		if root.Parent then
			startCF = root.CFrame
			scene.playerCF = startCF
		end
	end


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
	local lassoState: string? = nil -- for watchers (ChaseSync): swing, throw, tight
	onMarker("Chase_Lasso", "LassoSwing", function()
		if lasso then
			lassoState = "swing"
			lasso:swing()
			cine:event("lassoSwing")
		end
	end)
	onMarker("Chase_Lasso", "LassoThrow", function()
		if lasso then
			lassoState = "throw"
			lasso:throw()
			cine:event("lassoThrow")
		end
	end)
	local onTight: (() -> ())? = nil -- set below: starts the tug
	onMarker("Chase_Lasso", "LassoTight", function()
		if lasso then
			lassoState = "tight"
			lasso:tight()
			cine:event("lassoTight")
		end
		local f = onTight
		if f then
			f()
		end
	end)

	local sprintSpeed = function(v: number): number
		local gs = (AnimationInfo.Chase_Sprint and AnimationInfo.Chase_Sprint.groundSpeed) or 13.5
		-- Giants' chases run up to sqrt(size) faster: let the legs keep up.
		return math.clamp(v / gs, 0.45, 2.2 * math.max(1, math.sqrt(animalScale) * 0.8))
	end
	local sprintName = if scene.variant == 2 then "Chase_Sprint_B" else "Chase_Sprint"

	-- Timeline state -----------------------------------------------------------
	local phase: Types.Phase = "intro"
	local phaseTime = 0
	-- The tug (Difficulty.tugX): counts the server replays.
	local tugT = 0 -- real seconds of tug
	local tugX = chase.tugStart
	local presses, slipped, braced = 0, 0, 0
	local lungesStarted = 0
	local lungeDir = 0 -- -1 left, 1 right, 0 none open
	local lungeT = math.huge -- seconds since the last lunge started
	local pullSide = 1 -- which side of the rope line the animal pulls toward
	local ropeLen = 0 -- eased rope length (studs)
	local heaveKick = 0 -- 0..1, a short tug toward the player on each haul
	local slipKick = 0 -- 0..1, the jerk when a lunge isn't braced
	local tugFromAnimal: CFrame? = nil -- where the animal was when the noose cinched
	local throwAt = 0
	local animalS = 0 -- distance along the path
	local animalV = 0
	local SYNC_EVERY = 0.12
	local syncT, syncPos = 0, animalStart.Position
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
	AnimalSounds.chase(animal)
	-- The tune of the chase, from the bolt to the outcome, and the jingle of a catch. Made
	-- now, so that both have loaded by the time they are heard.
	local music = makeSound(TUNES[tunesPlayed % #TUNES + 1], MUSIC_VOLUME, true)
	if music then
		SoundMix.music(music)
	end
	local jingle = makeSound("CatchJingle", JINGLE_VOLUME, false)
	local function stopMusic(seconds: number)
		local playing = music
		music = nil
		if playing then
			fadeAway(playing, seconds)
		end
	end
	local promptTimer: thread? = nil
	local reported = false
	local caughtOnServer: boolean? = nil
	-- Whether the server put the catch on the lasso (a lead rope follows);
	-- nil until its answer arrives.
	local serverLed: boolean? = nil
	local handedOver = false -- the chase rope went to LeadRopes at cleanup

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
				presses = presses,
				slipped = slipped,
				braced = braced,
				tugTime = tugT,
				distance = animalS,
			})
			caughtOnServer = r.ok and r.caught == true
			serverLed = caughtOnServer and r.led == true
			if handedOver and not serverLed then
				LeadRopes.drop(animal) -- no lead rope is coming
			end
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
		local wasTug = phase == "tug"
		ui:leave(nil) -- nothing to leave once it's decided
		setPhase(if success then "success" else "fail")
		for _, name in { "Chase_Hold", sprintName, "Chase_Sprint_B", "Chase_Sprint", "Chase_Lasso", "Chase_Brace", "Chase_Heave", "Chase_Slip" } do
			stop(name, 0.25)
		end
		if wasTug then
			ui:tugEnd(success)
		end
		if success then
			-- Reeled in: the fist pump, rope still in hand.
			play("Chase_Victory", 0.2)
			cine:event("success")
			AnimalSounds.cue("caught")
			stopMusic(0.15)
			if jingle then
				jingle:Play() -- it rings out over the end of the scene
				jingle = nil
			end
		else
			-- The noose slips off (or never cinched).
			lassoState = nil
			if lasso then
				lasso:destroy()
				lasso = nil
			end
			play("Chase_Fail", 0.15)
			cine:event("fail", { reason = reason or "loose" })
			AnimalSounds.cue("away")
			stopMusic(1.2)
		end
		ui:result(success, profile, animalScale)
		report(success)
	end

	-- Rope length for a knot position (studs, hand to the animal's neck).
	local ropeScale = math.sqrt(math.max(animalScale, 0.2))
	local function ropeAt(x: number): number
		return (Config.TUG_ROPE_MIN + (Config.TUG_ROPE_MAX - Config.TUG_ROPE_MIN) * clamp01(x)) * ropeScale + halfLen
	end

	-- One haul on the clip. Mashing (5-14 a second) restarted it before its
	-- Haul peak (0.16 s), so the player only twitched forward: let it play
	-- nearly to its end (0.34 of 0.40 s) first, and never stomp a Slip stumble (same priority,
	-- the two would blend into mush).
	local function playHeave()
		local sl = tracks.Chase_Slip
		if sl and sl.IsPlaying and sl.TimePosition < 0.5 then
			return
		end
		local h = tracks.Chase_Heave
		if h and h.IsPlaying and h.TimePosition < 0.34 then
			return
		end
		play("Chase_Heave", 0.05)
	end

	-- The noose cinches: the tug-of-war starts.
	local function startTug()
		if done or phase ~= "throw" then
			return
		end
		tugFromAnimal = scene.animalCF
		ui:hint(nil)
		setPhase("tug")
		tugT = 0
		ropeLen = math.max(ropeAt(tugX), (flat(scene.animalCF.Position - scene.playerCF.Position)).Magnitude)
		pullSide = side
		scene.setTimeScale(1, 0.1)
		stop("Chase_Lasso", 0.25)
		stop(sprintName, 0.2)
		play("Chase_Brace", 0.25)
		cine:event("tugStart", { x = tugX })
		ui:tugStart({
			timeLimit = chase.timeLimit,
			onHeave = function()
				if done or phase ~= "tug" then
					return
				end
				-- Presses faster than the counted rate don't count (the server
				-- replays the knot from the count, allowing tugT * rate + 2).
				if presses >= tugT * chase.maxPressRate + 1 then
					return
				end
				presses += 1
				heaveKick = 1
				playHeave()
				cine:event("heave", { x = tugX, count = presses })
			end,
		})
	end
	onTight = startTug

	-- The sprint is over: throw the lasso on the run.
	local function startThrow()
		if done or phase ~= "chase" then
			return
		end
		setPhase("throw")
		throwAt = 0
		-- The tug starts as the noose cinches: say what to press first.
		ui:mashSoon()
		lasso = Lasso.new(character, animal, workspace, RopeMesh.tierOf(player))
		LeadRopes.hold(animal) -- this chase draws the only rope on it
		if tracks.Chase_Lasso then
			play("Chase_Lasso", 0.2, 1, Config.THROW_FROM)
		else
			-- No clip (R6): the rope on its own.
			local l = lasso
			l:swing()
			cine:event("lassoSwing")
			task.delay(0.9, function()
				if lasso == l and not done then
					l:throw()
					cine:event("lassoThrow")
				end
			end)
			task.delay(1.35, function()
				if lasso == l and not done then
					l:tight()
					cine:event("lassoTight")
					startTug()
				end
			end)
		end
	end

	-- It lunges to one side: brace (that side's key) or it rips rope out.
	local function startLunge()
		local dir = if rng:NextNumber() < 0.5 then -1 else 1
		lungeDir = dir
		lungeT = 0
		pullSide = dir
		cine:event("lunge", { dir = dir, window = chase.braceWindow })
		AnimalSounds.cue("pull")
		ui:tugBrace(if dir < 0 then "left" else "right", chase.braceWindow, function(hit: boolean)
			if done or phase ~= "tug" then
				return
			end
			lungeDir = 0
			if hit then
				braced += 1
				playHeave()
				cine:event("braced", { dir = dir })
			else
				slipped += 1
				slipKick = 1
				stop("Chase_Heave", 0.06)
				play("Chase_Slip", 0.04)
				cine:event("slip", { dir = dir })
				AnimalSounds.cue("slip")
			end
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
		-- The camera first: nothing below may leave it Scriptable (each step
		-- is guarded, so one failure can't skip the rest).
		pcall(function()
			cine:destroy()
		end)
		pcall(function()
			local cam = workspace.CurrentCamera
			if cam.CameraType ~= Enum.CameraType.Custom then
				cam.CameraType = Enum.CameraType.Custom
			end
			if humanoid.Parent then
				cam.CameraSubject = humanoid
			end
		end)
		pcall(AnimalAnimator.setOverride, animal, nil)
		pcall(AnimalSounds.chase, nil)
		-- Every way out comes through here: make sure the player is shown,
		-- whatever the cinematic did to their parts (and to a hat or tool
		-- picked up mid-chase, which it never knew about).
		pcall(function()
			for _, d in character:GetDescendants() do
				if d:IsA("BasePart") or d:IsA("Decal") then
					d.LocalTransparencyModifier = 0
				end
			end
		end)
		pcall(function()
			if squint then
				squint()
			end
		end)
		squint = nil
		pcall(function()
			if squintAnimal then
				squintAnimal()
			end
		end)
		squintAnimal = nil
		stopMusic(0.5) -- left, or cut short
		if jingle then
			jingle:Destroy() -- nothing was caught
			jingle = nil
		end
		for _, snd in sounds do
			pcall(snd.Destroy, snd)
		end
		table.clear(sounds)
		-- One rope at every moment: after a catch that goes on the lasso, the
		-- chase rope stays until the lead rope arrives (LeadRopes.handover).
		local l = lasso
		lasso = nil
		if l and phase == "success" and serverLed ~= false then
			handedOver = true
			LeadRopes.handover(animal, l)
		else
			if l then
				pcall(function()
					l:destroy()
				end)
			end
			LeadRopes.drop(animal)
		end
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
				hasControls = false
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
		localCooldown[animal] = os.clock() + REPLY_TIME
		task.delay(Config.PLAYER_COOLDOWN, function()
			busy = false
		end)
	end

	diedConn = humanoid.Died:Connect(function()
		cleanup()
	end)

	-- The red LEAVE button (QteUI): give up at any point before the outcome.
	-- cleanup() hands the camera and controls back at once and tells the
	-- server (ChaseCancel), which lets the animal go as an escape: it runs on
	-- from where everyone saw it, drops the rope for watchers, and stays wary
	-- of this player for ESCAPE_COOLDOWN.
	ui:leave(function()
		if done or phase == "success" or phase == "fail" then
			return
		end
		cleanup()
		pcall(function()
			local tripZone = player:GetAttribute("TripZone")
			local ticket = type(tripZone) == "number" and tripZone > 0
			local notify: any = Net.Notify
			notify:Fire(if ticket then "You let it go. Your ticket still counts." else "You let it go.", "info")
		end)
	end)

	-- The animal: its clip and rate each frame (AnimalAnimator poses the bones).
	-- Download the clips the chase will want while the standoff plays.
	pcall(AnimalAnimator.preload, animal, { "Startle", "Flee", "Walk", "Struggle", "Exhausted", "Squint" })
	local animalClip = "Idle" -- what the override last played, for watchers
	local function animalPose(): (string, number)
		local ts = scene.timeScale
		if not introFlags.bolt then
			-- Stares the player down in the standoff. From its close-up it
			-- holds still (Idle paused), so its head doesn't turn or dip away
			-- from the camera while it squints.
			return "Idle", if introFlags.eyesAnimal then 0 else ts
		end
		if phase == "intro" and phaseTime - Config.INTRO.bolt < 0.35 then
			-- The draw: a rear or head toss as it bolts.
			return "Startle", ts
		end
		if phase == "tug" then
			-- Bolts on a lunge, bucks against the rope the rest of the time.
			if lungeT < LUNGE_TIME then
				return "Flee", 0.8 * ts
			end
			return "Struggle", ts
		end
		if phase == "success" then
			return "Exhausted", ts
		end
		if animalV < 0.5 then
			return "Idle", ts
		end
		-- Clip rate from ground speed. Giants' strides are size times longer
		-- but they only run sqrt(size) times faster, so their legs cycle
		-- slower: let the rate go well under 1 for them.
		local minRate = math.clamp(0.5 / math.sqrt(math.max(animalScale, 1)), 0.15, 0.5)
		local walk = Animals.speed(profile.species, "Walk", animalScale)
		if animalV < walk * 1.6 then
			return "Walk", math.clamp(animalV / walk, minRate * 0.6, MAX_ANIMAL_CLIP_RATE) * ts
		end
		local flee = Animals.speed(profile.species, "Flee", animalScale)
		return "Flee", math.clamp(animalV / flee, minRate, MAX_ANIMAL_CLIP_RATE) * ts
	end
	AnimalAnimator.setOverride(animal, function(_dt: number)
		local clip, rate = animalPose()
		animalClip = clip
		return clip, rate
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
				-- The standoff: square up, whistle, the animal's eyes, the player's, then the draw.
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
				-- It holds still from here (animalPose). Not wherever Idle happens to be:
				-- a hippo caught in its yawn stood there with its mouth wide open. Every
				-- Idle starts with the mouth shut, and the cut to the close-up hides the jump.
				local idle = AnimalAnimator.track(animal, "Idle")
				if idle and idle.Length > 0 then
					idle.TimePosition = 0
				end
				cine:event("standoffEyes", { who = "animal" })
				-- Stays up until the wide shot, whichever close-up comes first.
				ui:odds({ variant = variantName, size = animalScale, finish = Animals.finishOf(animal) })
				squintAnimal = Squint.animal(animal)
			end
			if not introFlags.wide and phaseTime >= I.wide then
				introFlags.wide = true
				cine:event("standoffWide")
				ui:odds(nil) -- its bar goes away, and the poster comes
				ui:title(profile, chase, { speed = info.playerSpeed :: number, strength = info.playerStrength :: number })
			end
			if not introFlags.bolt and phaseTime >= Config.INTRO.bolt then
				introFlags.bolt = true
				cine:event("standoffEnd")
				cine:event("bolt")
				AnimalSounds.cue("bolt")
				playSound("StandoffSting", 1, false)
				if music then
					music:Play()
					tunesPlayed += 1
				end
				if squintAnimal then
					squintAnimal()
					squintAnimal = nil
				end
				local wind = sounds.wind
				if wind then
					sounds.wind = nil
					fadeAway(wind, 1.2)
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
				ui:hint("Close in... get your rope ready!")
			end
		end

		-- Chase: the sprint closes in, then the throw.
		if phase == "chase" then
			-- How close the sprint gets shows how you match up: a much faster
			-- player ends up at its heels, a barely faster one hangs back
			-- (everyone watching sees the same gap).
			local edge = clamp01((chase.speedEdge - Config.GAP_RATIO[1]) / (Config.GAP_RATIO[2] - Config.GAP_RATIO[1]))
			local endGap = Config.GAP_END[1] + (Config.GAP_END[2] - Config.GAP_END[1]) * edge
			scene.gap = 0.75 + (endGap - 0.75) * smooth(phaseTime / Config.CHASE_RUN)
			if phaseTime >= Config.CHASE_RUN then
				startThrow()
			end
		elseif phase == "throw" then
			throwAt += dt
			-- Safety net: the tight marker never came.
			if throwAt > 2.6 then
				if lasso then
					lasso:tight()
				end
				startTug()
			end
		end

		-- The tug: the knot, the lunges, the end.
		if phase == "tug" then
			tugT += dtReal
			lungeT += dtReal
			if Difficulty.lungesBy(chase, tugT) > lungesStarted then
				lungesStarted += 1
				startLunge()
			end
			tugX = Difficulty.tugX(chase, tugT, presses, slipped, braced)
			scene.gap = clamp01(tugX)
			local lunging = lungeDir ~= 0
			local tension = clamp01(0.3 + 0.45 * tugX + (if lunging then 0.35 else 0) + 0.3 * slipKick)
			-- Every braced lunge buys a little more time (Config.BRACE_BONUS).
			local limit = Difficulty.timeLimitFor(chase, braced)
			ui:tugUpdate(clamp01(tugX), tension, math.max(0, limit - tugT))
			if tugX <= 0 then
				toOutcome(true)
			elseif tugX >= 1 then
				toOutcome(false, "loose")
			elseif tugT >= limit then
				toOutcome(false, "tired")
			end
		end
		heaveKick = math.max(0, heaveKick - dtReal * 6)
		slipKick = math.max(0, slipKick - dtReal * 3)

		-- Animal speed for this phase.
		local animalTarget = 0
		if introFlags.bolt then
			animalTarget = speed
		end
		if phase == "throw" then
			animalTarget = speed * 0.45 -- the noose is coming: it checks its stride
		elseif phase == "tug" then
			-- Drags the player along: harder the looser the rope, and on a lunge.
			animalTarget = speed * (0.06 + 0.12 * clamp01(tugX) + (if lungeT < LUNGE_TIME then 0.12 else 0) + 0.25 * slipKick)
		elseif phase == "success" then
			animalTarget = 0
		elseif phase == "fail" then
			animalTarget = speed * 1.15
		end
		local accel = if phase == "success" then 2.5 elseif phase == "tug" then 4 elseif introFlags.bolt and animalV < speed * 0.5 then 3.5 else 2.2
		animalV += (animalTarget - animalV) * (1 - math.exp(-accel * dt))

		local lateral = 0
		if phase == "tug" or phase == "success" then
			-- The player is dragged along the path; the animal is a rope's
			-- length ahead (placed below), so the path follows the player.
			if phase == "tug" then
				playerV = animalV
				playerS += playerV * dt
			else
				playerV = math.max(0, playerV - 12 * dt)
				playerS += playerV * dt
			end
			local wantRope = ropeAt(clamp01(tugX)) - 0.6 * heaveKick
			ropeLen += (wantRope - ropeLen) * (1 - math.exp(-(if slipKick > 0.5 then 14 else 6) * dtReal))
			animalS = playerS + ropeLen
		else
			animalS += animalV * dt
			-- Where the player wants to be along the path.
			local gapStuds = Config.CLOSE_GAP + (Config.FAR_GAP - Config.CLOSE_GAP) * scene.gap
			local wantS = animalS - halfLen - gapStuds
			if phase == "throw" then
				wantS = animalS - ropeAt(chase.tugStart)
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
		end
		if math.abs(playerV) > 0.5 and launched then
			local t = tracks[sprintName]
			if t and t.IsPlaying and (phase == "chase" or phase == "throw") then
				baseSpeed[t] = sprintSpeed(math.max(playerV, speed * 0.6))
				t:AdjustSpeed(baseSpeed[t] * scene.timeScale)
			end
		end

		-- The direction of the path along the animal's body, not at one point:
		-- a giant swings round a bend instead of snapping round its middle.
		local function bodyDir(at: number): Vector3
			local back = sampler:at(at - halfLen * 0.8)
			local front = sampler:at(at + halfLen * 0.8)
			local d = flat(front - back)
			if d.Magnitude > 0.05 then
				return d.Unit
			end
			local _, dir = sampler:at(at)
			return dir
		end

		-- Player pose: on the path (blending in from where they stood when
		-- they launched).
		local ppos, pdir = sampler:at(playerS)
		local right = Vector3.new(-pdir.Z, 0, pdir.X)
		ppos += right * lateral
		local pcf: CFrame
		if not launched then
			local toAnimal = flat(scene.animalCF.Position - startCF.Position)
			local look = if toAnimal.Magnitude > 0.1 then toAnimal.Unit else flat(startCF.LookVector).Unit
			local turnIn = smooth(phaseTime / 0.3)
			pcf = startCF.Rotation:Lerp(CFrame.lookAt(Vector3.zero, look), turnIn) + startCF.Position
		else
			local onPath = CFrame.lookAt(Vector3.new(ppos.X, groundY(ppos) + hipOffset, ppos.Z), Vector3.new(ppos.X, groundY(ppos) + hipOffset, ppos.Z) + pdir)
			local a = smooth(sinceLaunch / LAUNCH_BLEND)
			pcf = launchFrom:Lerp(onPath, a)
		end

		-- Animal pose.
		local apos, adir = sampler:at(animalS)
		local acf: CFrame
		if not introFlags.bolt then
			local face = smooth(phaseTime / 0.8)
			acf = CFrame.new(animalStart.Position) * animalTurn0:Lerp(animalYaw0, face)
		elseif phase == "tug" or phase == "success" then
			-- A rope's length ahead of the player, pulling off to one side
			-- (its body angled away from the rope, so the rope runs to its neck
			-- past its flank, not through its rump). A lunge swings the rope
			-- out to that side.
			local lunge = if lungeT < LUNGE_TIME then math.sin(math.pi * lungeT / LUNGE_TIME) else 0
			local swing = pullSide * (LUNGE_ANGLE * (0.35 + 0.65 * lunge) + 0.12 * slipKick)
			local ropeDir = CFrame.fromAxisAngle(Vector3.yAxis, -swing):VectorToWorldSpace(pdir)
			local bodyYaw = CFrame.fromAxisAngle(Vector3.yAxis, -pullSide * (TUG_ANGLE + 0.3 * lunge))
			local facing = bodyYaw:VectorToWorldSpace(ropeDir)
			local neckAhead = halfLen * 0.75
			local neck = pcf.Position + ropeDir * (ropeLen - halfLen + neckAhead * 0.3)
			local centre = neck - facing * neckAhead
			local tugCF = CFrame.new(centre.X, groundY(centre), centre.Z) * CFrame.lookAt(Vector3.zero, facing)
			if phase == "tug" then
				local b = smooth(phaseTime / TUG_BLEND)
				local from = tugFromAnimal or tugCF
				acf = from:Lerp(tugCF, b)
				-- Bucking against the rope (the Struggle clip does the legs).
				local bk = 0.3 * profile.cinematic.buck
				local t = os.clock()
				acf *= CFrame.Angles(math.sin(t * 8.5) * 0.06 * bk, 0, math.sin(t * 6.2) * 0.05 * bk)
				if b >= 1 then
					tugFromAnimal = nil
				end
			else
				acf = scene.animalCF:Lerp(tugCF, 1 - math.exp(-4 * dtReal))
			end
		else
			local turn = smooth((phaseTime - Config.INTRO.bolt) / 0.35)
			if phase ~= "intro" then
				turn = 1
			end
			local target = CFrame.lookAt(Vector3.zero, bodyDir(animalS))
			local rot = animalYaw0:Lerp(target, turn)
			acf = CFrame.new(apos.X, groundY(apos), apos.Z) * rot
		end
		animal:PivotTo(acf)

		if phase == "throw" or phase == "tug" or phase == "success" then
			-- Face the animal while throwing and hauling.
			local toA = flat(acf.Position - pcf.Position)
			if toA.Magnitude > 0.2 then
				local w = if phase == "throw" then smooth(throwAt / 0.5) * 0.6 else 1
				pcf = CFrame.lookAt(pcf.Position, pcf.Position + pdir:Lerp(toA.Unit, w))
			end
		end
		root.CFrame = pcf
		root.AssemblyLinearVelocity = pdir * (if launched then playerV else 0)

		-- Everyone else sees the animal where this client has it (the
		-- server's animal follows), so the gap they see is the real one.
		syncT += dtReal
		-- From the standoff on: on a slow device the intro runs behind the
		-- server's clock, and the server must know this client has the animal.
		if syncT >= SYNC_EVERY then
			local moved = (acf.Position - syncPos).Magnitude / syncT
			syncT = 0
			syncPos = acf.Position
			local remote = syncRemote()
			if remote then
				remote:FireServer({
					token = token,
					pos = acf.Position,
					look = acf.LookVector,
					speed = if phase == "chase" or phase == "throw" or phase == "fail" then math.max(animalV, moved) else moved,
					clip = animalClip,
					s = animalS,
					lasso = lassoState or "none",
				})
			end
		end

		scene.playerCF = pcf
		scene.animalCF = acf
		scene.velocity = adir * animalV

		-- Ran out of path: it gets away.
		if (phase == "chase" or phase == "throw" or phase == "tug") and animalS > sampler.length - 10 then
			toOutcome(false, "loose")
		end

		if lasso then
			lasso:update(dt)
		end
		cine:update(dtReal, phase, phaseTime)

		if (phase == "success" and phaseTime >= Config.SUCCESS_LENGTH) or (phase == "fail" and phaseTime >= Config.FAIL_LENGTH) then
			local lost = phase == "fail"
			cleanup()
			local tripZone = player:GetAttribute("TripZone")
			if lost and type(tripZone) == "number" and tripZone > 0 then
				-- Players leave after a loss, thinking the ticket is gone.
				(Net.Notify :: any):Fire("It got away, but your ticket still counts. Go after another one!", "info")
			end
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
	if busy or Flight.isFlying() or NamingScreen.isOpen() or CrateShow.mine() or player:GetAttribute("InMinigame") then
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
	-- The server and everyone near see a chase run, so it can't pause. In the tutorial the
	-- tip comes before the first one.
	if Tips.wants("catch") then
		local ctl = Controls.get()
		if ctl then
			hasControls = true
			ctl:Disable()
		end
		Tips.wait("catch")
		if ctl then
			ctl:Enable()
			hasControls = false
		end
	end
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
		localCooldown[animal] = os.clock() + (tonumber(result.wait) or 3)
		busy = false
		return
	end
	Building.stop()
	-- canChase() says no while busy, so check the character with busy off.
	busy = false
	local char, _, _ = canChase()
	busy = true
	if not char then
		warn("[Farmerville] Chase cancelled: your character can't chase right now (flying, seated or no character).")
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
			local ctl = Controls.get()
			if ctl then
				ctl:Enable()
				hasControls = false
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
		localCooldown[animal] = os.clock() + REPLY_TIME
		busy = false
	end
end

-- On the way to a better zone the trip is worth more than what lives here, so
-- brushing past an animal of an earlier zone doesn't start a chase. It gets a
-- prompt instead, for a player who does want it.
local zoneOfSpecies: { [string]: number } = {}
for zone, list in Animals.ZONES do
	for _, species in list do
		zoneOfSpecies[species] = zone
	end
end
local ASK_EXTRA = 3 -- studs the prompt reaches past where a chase would start

-- Studs from this animal's body where walking up to it starts a chase: closer
-- the more you outclass it (Difficulty.triggerDistance), as ChaseService sees it.
local function triggerDistanceFor(animal: Model): number
	local variant = (animal:GetAttribute("Variant") :: string?) or animal.Name
	local stats = Animals.stats(variant)
	local as = (animal:GetAttribute("AnimalSpeed") :: number?) or stats.speed
	local at = (animal:GetAttribute("AnimalStrength") :: number?) or stats.strength
	local levels = State.current.levels
	local ps = (player:GetAttribute("Speed") :: number?) or levels.speed.level
	local pt = (player:GetAttribute("Strength") :: number?) or levels.strength.level
	if State.current.isAdmin and player:GetAttribute("MatchAnimalStats") == true then
		ps, pt = as, at
	end
	return Difficulty.triggerDistance(ps, pt, as, at)
end

local function variantOf(animal: Model): string
	return (animal:GetAttribute("Variant") :: string?) or animal.Name
end

local function mustAsk(animal: Model): boolean
	local trip = player:GetAttribute("TripZone")
	if type(trip) ~= "number" or animal:GetAttribute("OwnerUserId") then
		return false -- no trip, or a runaway of your own
	end
	local variant = variantOf(animal)
	return (zoneOfSpecies[Animals.speciesOf(variant)] or trip) < trip
end

local ask: { animal: Model, prompt: ProximityPrompt }? = nil

-- Shows the prompt on this animal, or none.
local function askAbout(animal: Model?, reach: number?)
	if ask and ask.animal == animal and ask.prompt.Parent then
		return
	end
	if ask then
		ask.prompt:Destroy()
		ask = nil
	end
	local part = animal and (animal.PrimaryPart or animal:FindFirstChildWhichIsA("BasePart", true))
	if not animal or not part then
		return
	end
	local variant = (animal:GetAttribute("Variant") :: string?) or animal.Name
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "ChasePrompt"
	prompt.ObjectText = string.format("You have a ticket up to Zone %d", (select(2, OpenZones.worldOf(player:GetAttribute("TripZone") :: number))))
	local finish = Animals.finishOf(animal)
	prompt.ActionText = "Chase " .. (if finish then AnimalInfo.label(variant, nil, finish) else AnimalInfo.speciesName(Animals.speciesOf(variant)))
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.RequiresLineOfSight = false
	prompt.MaxActivationDistance = reach or Config.TRIGGER_DISTANCE
	prompt.Triggered:Connect(function()
		askAbout(nil)
		if canChase() then
			tryBegin(animal)
		end
	end)
	prompt.Parent = part
	ask = { animal = animal, prompt = prompt }
end

-- On a visit without tickets (TicketService.visit) an animal is only for looking at. Says so when
-- they come up to one, now and then.
local VISIT_HINT_EVERY = 25 -- seconds
local nextVisitHint = 0

local function scan()
	local char, _, root = canChase()
	-- BattlesOff is the admin menu's "no battles" switch. Nor while an admin moves the map.
	if not char or not root or player:GetAttribute("BattlesOff") == true or MapMode.active then
		askAbout(nil)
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
	local toAsk: Model? = nil
	local toAskD, toAskReach = math.huge, 0
	for _, inst in CollectionService:GetTagged(WILD_TAG) do
		if inst:IsA("Model") and inst:IsDescendantOf(workspace) and not inst:GetAttribute("ChasedBy") and not inst:GetAttribute("Caught") then
			-- A runaway from someone else's farm is theirs to catch.
			local ownerId = inst:GetAttribute("OwnerUserId")
			if ownerId and ownerId ~= player.UserId then
				continue
			end
			if (localCooldown[inst] or 0) <= now and Wary.left(inst, player.UserId) <= 0 then
				local pivot = inst:GetPivot().Position
				local d = flat(pivot - root.Position).Magnitude
				if d < 60 * math.max(1, Animals.sizeOf(inst)) and math.abs(pivot.Y - root.Position.Y) < 12 then
					local _, size = inst:GetBoundingBox()
					local trigger = triggerDistanceFor(inst)
					local reach = trigger + math.max(size.X, size.Z) / 2
					local asks = mustAsk(inst)
					local near = d <= (if asks then reach + ASK_EXTRA else reach)
					if near then
						local look = flat(inst:GetPivot().LookVector)
						look = if look.Magnitude > 1e-3 then look.Unit else Vector3.zAxis
						local off = root.Position - pivot
						near = ChaseReach.inside(Vector2.new(off.X, off.Z), Vector2.new(look.X, look.Z), AnimalNav.body(inst), if asks then trigger + ASK_EXTRA else trigger)
					end
					if asks then
						if near and d < toAskD then
							toAsk, toAskD, toAskReach = inst, d, reach + ASK_EXTRA
						end
					elseif near and d < bestD then
						best, bestD = inst, d
					end
				end
			end
		end
	end
	-- One animal at a time: nothing to ask while leading one back.
	askAbout(if best or player:GetAttribute("LeadingAnimal") then nil else toAsk, toAskReach)
	if best and player:GetAttribute("NoCatch") and not best:GetAttribute("OwnerUserId") then
		if now >= nextVisitHint then
			nextVisitHint = now + VISIT_HINT_EVERY
			local notify: any = Net.Notify
			notify:Fire("You came through the mine without tickets, so you can't catch here. Start at the first gate to catch animals.", "info")
		end
	elseif best then
		task.spawn(tryBegin, best)
	end
end

-- You are letting this animal go: walking near it doesn't start a chase until the
-- server has said how long it is wary of you.
function Controller.leaveBe(animal: Model)
	localCooldown[animal] = os.clock() + REPLY_TIME
end

function Controller.isBusy(): boolean
	return busy
end

-- Walking is switched off: the keys are the chase's.
function Controller.hasControls(): boolean
	return hasControls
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
function Controller.devSpawn(variant: string?, size: number?, finish: string?)
	local r = devRequest("ChaseDevSpawn", { variant = variant, size = size, finish = finish })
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
