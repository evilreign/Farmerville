--!strict
-- The rooster race on screen. The rules are Shared/Training/RoosterRace; this
-- reads the keys, steps them, and moves the player, the rooster and the camera.
-- The obstacles exist only on the racer's own screen, so any number of players
-- can race at once.
--
-- So does the course they run on, which goes round the whole of Farmerville (RaceCourse).
-- Their real character goes round the oval meanwhile, just as far and in the same lane, and
-- that is what everyone else sees. On the racer's screen a copy of it runs the long way round.
--
--   RaceGame.run(session, seed, tier, station, link) -> finished?   (yields)

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared.Animals)
local AnimalNav = require(Shared.AnimalNav)
local Bridges = require(Shared.Training.Bridges)
local Config = require(Shared.Training.Config)
local LongCourse = require(Shared.Training.LongCourse)
local Themes = require(Shared.Training.RaceThemes)
local RoosterRace = require(Shared.Training.RoosterRace)
local Ground = require(Shared.Util.Ground)
local Models = require(Shared.Training.Models)
local Layout = require(Shared.Config.TrainingLayout)
local AnimationInfo = require(Shared.Chase.AnimationInfo)

local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)
local ClearWay = require(script.Parent.ClearWay)
local Input = require(script.Parent.Input)
local Lesson = require(script.Parent.Lesson)
local Link = require(script.Parent.Link)
local Motion = require(script.Parent.Motion)
local RaceCourse = require(script.Parent.RaceCourse)
local RaceLook = require(script.Parent.RaceLook)
local RaceSound = require(script.Parent.RaceSound)
local Session = require(script.Parent.Session)
local Streak = require(script.Parent.Streak)
local TrainingUI = require(script.Parent.TrainingUI)

local RaceGame = {}

local SHOW_AHEAD = 260 -- studs of track with obstacles on it
local HOME_STRETCH = 2 / 3 -- the music hurries from this far into the race
local SHOW_BEHIND = 14
local JUMP_HEIGHT = 4.6
local OUTRO = 1.8
local LEAN, MAX_LEAN = 0.05, 0.5 -- radians for each lane a second they go across, and at most
local KICKS = { "Train_Hurdle", "Train_Hurdle_R" } -- a jump kicks out to the left or the right
local MODEL = { hurdle = "Hurdle", bale = "Bale", mud = "Mud", corn = "Boost", roller = "Roller" }
-- How many studs of the way each takes up on the ground.
local LONG: { [string]: number } = { mud = 6.2, bale = 3.4, hurdle = 1.8 }
-- The same three, as they are on a bridge.
local ON_BRIDGE: { [string]: string } = { hurdle = "BridgeBoards", bale = "BridgeGate" }
local BRIDGE_HITS: { [string]: string } = { hurdle = "SPROING!", bale = "GATE'S SHUT!" }
local ROLLER_RADIUS = 1.9
-- The first of each of these gets a tip in the tutorial, this long before you reach it.
local TIPS = { bale = "tall", hurdle = "jump", corn = "boost", roller = "roller" }
local TIP_SECONDS = 0.95
local WEIGHT = Bridges.ROPE - 0.5 + ROLLER_RADIUS -- from the hook to the middle of what swings: the claw reaches over it
local GOOD, BAD = Color3.fromRGB(170, 240, 130), Color3.fromRGB(255, 170, 150)

-- Asks for the farms and houses along a race, in case this device has let go of them.
local STREAM_EVERY = 230
local function streamIn(from: number)
	task.spawn(function()
		for s = STREAM_EVERY / 2, LongCourse.LENGTH, STREAM_EVERY do
			pcall(function()
				Players.LocalPlayer:RequestStreamAroundAsync(LongCourse.at(from + s).Position, 5)
			end)
		end
	end)
end

local function smooth(t: number): number
	t = math.clamp(t, 0, 1)
	return t * t * (3 - 2 * t)
end

function RaceGame.run(session: Session.Session, seed: number, tierIndex: number, _station: number, link: Link.Link): boolean
	local theme = Themes[tierIndex]
	local sim = link.sim :: RoosterRace.Sim
	local tier = sim.tier
	local bar = TrainingUI.raceBar(theme.rooster)
	session.maid:give(bar.destroy)
	local sound = RaceSound.new()
	session.maid:give(sound.stop)

	-- On the oval, for everyone else.
	local groundY = AnimalNav.ground(Layout.trackAt(0).Position.X, Layout.trackAt(0).Position.Z, 0)
	local function outside(s: number, offset: number): CFrame
		return Layout.trackAt(s, offset) + Vector3.new(0, groundY, 0)
	end
	-- Round Farmerville, for the racer.
	local start = LongCourse.startOf(seed) -- a race is half the way round
	-- The village is flat: what the terrain is at the start, it is all the way.
	local first = LongCourse.at(start).Position
	local courseY = Ground.terrainY(first.X, first.Z) or groundY
	local function at(s: number, offset: number?): CFrame
		return LongCourse.at(start + s, offset) + Vector3.new(0, courseY, 0)
	end
	if not session:standIn() then
		error("the character can't be copied")
	end
	streamIn(start)
	local way = ClearWay.start()
	session.maid:give(way.stop)
	-- The course passes the oval, where they would see themselves run.
	local own: ClearWay.Was = {}
	ClearWay.hide(session.character, own)
	session.maid:give(function()
		ClearWay.restore(own)
	end)
	local course = RaceCourse.new(tierIndex, session.folder, start, courseY)
	local showAhead = math.min(SHOW_AHEAD, course.ahead - 20) -- never beyond the track that is up
	TrainingUI.cut()
	session.maid:give(TrainingUI.cut)
	-- They still hear what is round their real character, their own feet included.
	SoundService:SetListener(Enum.ListenerType.ObjectPosition, session.root)
	session.maid:give(function()
		SoundService:SetListener(Enum.ListenerType.Camera)
	end)

	local lesson = Lesson.new("race", session, link, bar.root, sound.pause)

	-- At the heels, where they hide nothing of what is ahead.
	local flames = Streak.flames(session:body(), Streak.heels(session.feet))

	-- The rooster ------------------------------------------------------------
	RaceLook.showBird(false)
	session.maid:give(function()
		RaceLook.showBird(true)
	end)
	local rooster = RaceLook.buildBird(tierIndex)
	if rooster then
		local model = rooster :: Model
		model.Name = "RaceRooster"
		model:PivotTo(at(0, Layout.ROOSTER_OFFSET))
		model.Parent = session.folder
		model:AddTag(Animals.TAG)
		local natural = Animals.speed("Chicken", "Flee", theme.size)
		AnimalAnimator.setOverride(model, function()
			if (sim.tick == 0 and not sim.rolling) or sim.done or sim.rooster >= RoosterRace.DISTANCE then
				return "Idle", 1
			end
			return "Flee", if lesson.paused then 0 else math.min(tier.speed / natural, RoosterRace.MAX_LEG_RATE)
		end)
		session.maid:give(function()
			AnimalAnimator.setOverride(model, nil)
		end)
	end

	-- Input ------------------------------------------------------------------
	local function on(action: number): (boolean) -> ()
		return function(down)
			if down then
				link.press(action)
			end
		end
	end
	local K = Enum.KeyCode
	session.maid:give(Input.bind({
		{ name = "Left", keys = { K.A, K.Left, K.DPadLeft }, on = on(RoosterRace.LEFT) },
		{ name = "Right", keys = { K.D, K.Right, K.DPadRight }, on = on(RoosterRace.RIGHT) },
		{ name = "Jump", keys = { K.Space, K.W, K.Up, K.ButtonA }, on = on(RoosterRace.JUMP) },
	}))
	Input.hold(bar.left, on(RoosterRace.LEFT))
	Input.hold(bar.right, on(RoosterRace.RIGHT))
	Input.hold(bar.jump, on(RoosterRace.JUMP))
	local ways = { left = RoosterRace.LEFT, right = RoosterRace.RIGHT, up = RoosterRace.JUMP }
	session.maid:give(Input.swipe(function(way)
		if ways[way] then
			link.press(ways[way])
		end
	end))

	-- Obstacles --------------------------------------------------------------
	-- What hangs from above has its rope and the gantry it hangs from with it.
	type Shown = { model: Model, rope: Model?, gantry: Model? }
	local shown: { [number]: Shown } = {}
	local nextShown = 1
	local knocked: { [number]: number } = {} -- index -> when it was hit
	local hitLane: { [number]: number } = {}
	-- Auto: the next race's obstacles, up before this one is over.
	local coming: { seed: number, obstacles: { RoosterRace.Obstacle }, shown: { [number]: Shown }, nextShown: number }? = nil
	local clock = 0
	local function drop(it: Shown)
		it.model:Destroy()
		if it.rope and it.gantry then
			it.rope:Destroy()
			it.gantry:Destroy()
		end
	end
	-- Where a roller is at a step. `s` is where it crosses.
	local function roll(it: Shown, o: RoosterRace.Obstacle, s: number, tick: number)
		local middle = Layout.laneOffset(2)
		local across = Layout.laneOffset(RoosterRace.laneOf(o, tier, tick))
		-- It faces you, so its right is the outside: it turns the way it goes.
		local back = CFrame.Angles(0, math.pi, 0)
		if it.rope then
			local hook = at(s, middle) * back * CFrame.new(0, Bridges.HOOK, 0) * CFrame.Angles(0, 0, math.asin((across - middle) / WEIGHT))
			it.rope:PivotTo(hook * CFrame.new(0, -Bridges.ROPE, 0))
			it.model:PivotTo(hook * CFrame.new(0, -WEIGHT - ROLLER_RADIUS, 0))
		else
			it.model:PivotTo(at(s, across) * back * CFrame.new(0, ROLLER_RADIUS, 0) * CFrame.Angles(0, 0, -across / ROLLER_RADIUS) * CFrame.new(0, -ROLLER_RADIUS, 0))
		end
	end
	-- `line` is where their race starts: 0, or the finish line for the next one's.
	local function raise(obstacles: { RoosterRace.Obstacle }, models: { [number]: Shown }, from: number, s: number, line: number): number
		local nextUp = from
		while true do
			local o = obstacles[nextUp]
			if not o or line + o.s > s + showAhead then
				break
			end
			local cf = at(line + o.s, Layout.laneOffset(o.lane)) * CFrame.Angles(0, math.pi, 0)
			local special = if o.bridge then ON_BRIDGE[o.kind] else nil
			local model = (if special then Models.race(tierIndex, special, cf, session.folder) else nil) or Models.race(tierIndex, MODEL[o.kind], cf, session.folder)
			if model then
				local it: Shown = { model = model }
				local long = LONG[o.kind]
				if long then
					-- It tips with the ramp of a bridge, round its foot: a model is put down
					-- upright, or it would end up beside its place and partly under the boards.
					local rest = (LongCourse.resting(start + line + o.s, Layout.laneOffset(o.lane), long) + Vector3.new(0, courseY, 0)) * CFrame.Angles(0, math.pi, 0)
					model:PivotTo(rest * cf:ToObjectSpace(model:GetPivot()))
				end
				if o.swings then
					it.rope = Models.race(tierIndex, "BridgeSwing", cf, session.folder)
					it.gantry = it.rope and Models.race(tierIndex, "BridgeGantry", at(line + o.s) * CFrame.Angles(0, math.pi, 0), session.folder)
				end
				if o.kind == "roller" then
					roll(it, o, line + o.s, 0)
				end
				models[o.index] = it
			end
			nextUp += 1
		end
		return nextUp
	end
	local function dropComing()
		if coming then
			for _, it in coming.shown do
				drop(it)
			end
			coming = nil
		end
	end
	-- Over the line the camera turns round and looks back down the track. So towards the end of
	-- a race what you pass stays up, as far as you see ahead.
	local function kept(s: number): number
		return if sim.done then course.ahead else math.max(0, s - RoosterRace.DISTANCE + course.ahead)
	end
	local function showObstacles(s: number, tick: number)
		local gone = s - SHOW_BEHIND - kept(s)
		nextShown = raise(sim.obstacles, shown, nextShown, s, 0)
		local following = link.nextSeed
		if link.auto and following and s + showAhead > RoosterRace.DISTANCE then
			if not coming or coming.seed ~= following then
				dropComing()
				coming = { seed = following, obstacles = RoosterRace.course(following, tierIndex), shown = {}, nextShown = 1 }
			end
			local c = coming :: any
			c.nextShown = raise(c.obstacles, c.shown, c.nextShown, s, RoosterRace.DISTANCE)
		elseif coming then
			dropComing()
		end
		for i, it in shown do
			local o, model = sim.obstacles[i], it.model
			if o.s < gone then
				drop(it)
				shown[i] = nil
				continue
			end
			local hitAt = knocked[i]
			if o.kind == "corn" then
				local spot = at(o.s, Layout.laneOffset(o.lane))
				model:PivotTo(spot * CFrame.new(0, 1.2 + math.sin(clock * 3 + i) * 0.3, 0) * CFrame.Angles(0, clock * 2.4, 0))
			elseif o.kind == "roller" and (it.rope or not hitAt) then -- what hangs swings on
				roll(it, o, o.s, tick)
			elseif hitAt and o.kind ~= "mud" then
				local t = math.min((clock - hitAt) / 0.5, 1)
				local spot = at(o.s + t * 6, Layout.laneOffset(if o.kind == "roller" then hitLane[i] or 2 else o.lane))
				model:PivotTo(spot * CFrame.new(0, math.sin(t * math.pi) * 2, 0) * CFrame.Angles(-t * math.pi / 2, math.pi, 0))
			end
		end
	end

	local pace = (AnimationInfo.Chase_Sprint and AnimationInfo.Chase_Sprint.groundSpeed) or 13.5
	local function sprint(fade: number?)
		session:play("Chase_Sprint", fade, math.clamp(sim.v / pace, 0.5, 2.2))
	end

	local function handle(event: RoosterRace.Event)
		local here = session:body().Position - Vector3.new(0, session.feet, 0)
		local kind = event.kind
		local o = event.obstacle
		if kind == "jump" then
			-- Others see the same side: the real character plays the same clip.
			local kick = KICKS[math.random(#KICKS)]
			session:play(if session:track(kick) then kick else KICKS[1], 0.06)
		elseif kind == "land" then
			session:puff(here, 5, 1.4)
			sprint(0.08)
		elseif kind == "corn" and o then
			local it = shown[o.index]
			if it then
				drop(it)
				shown[o.index] = nil
			end
			session:puff(here + Vector3.new(0, 2, 0), 10, 1.5, theme.glow)
			TrainingUI.pop(bar.root, theme.boost, Color3.fromRGB(255, 220, 120), 0.3, 0.5)
		elseif kind == "perfect" then
			TrainingUI.pop(bar.root, "PERFECT JUMP!", GOOD, 0.3, 0.5)
		elseif kind == "close" then
			TrainingUI.pop(bar.root, "CLOSE CALL!", GOOD, 0.3, 0.5)
		elseif o and theme.hits[kind] then
			knocked[o.index] = clock
			hitLane[o.index] = sim.lanePos
			session:overlay("Chase_Stumble")
			session:puff(here, 16, 2.6, theme.tint)
			-- Jumped at something that can only be run round? Say so.
			local tooTall = sim.jump > 0 and (kind == "bale" or kind == "roller")
			local hit = (if o.bridge then BRIDGE_HITS[kind] else nil) or theme.hits[kind]
			TrainingUI.pop(bar.root, if tooTall then "TOO TALL! GO AROUND!" else hit, BAD, 0.3, if tooTall then 0.9 else 0.5)
		end
	end

	-- The race ---------------------------------------------------------------
	local count = Config.COUNTDOWN + 1
	local behind = 0
	local over, coast = 0, 0
	local prevS, prevLane, prevLaneV, prevRooster = 0, sim.lanePos, sim.laneV, 0
	local trail = 0 -- where the rooster still is from the race before, dying away
	local hurrying = false
	local fov = session.camera.FieldOfView
	session:play("Train_Set", 0.3)
	for _, kick in KICKS do
		session:track(kick) -- so that it has downloaded by the first jump
	end
	showObstacles(0, 0)
	-- The camera starts high up, with the whole way ahead in view, and comes down behind you.
	local calm = Motion.isOff()
	local high = Vector3.new(0, if calm then 9.5 else 34, 0)
	session.camera.CFrame = CFrame.lookAt(at(if calm then -15 else -48, 0).Position + high, at(if calm then 16 else 90, 0).Position)

	-- Auto: over the line and straight on into the next race.
	local function runOn(): boolean
		local won, rooster_ = sim.won, sim.rooster
		if not link.again() then
			return false
		end
		TrainingUI.pop(bar.root, if won then "YOU WIN! NEXT RACE!" else theme.rooster .. " wins! NEXT RACE!", if won then GOOD else BAD, 0.3, 1)
		trail += rooster_ - RoosterRace.DISTANCE
		for _, it in shown do
			drop(it)
		end
		sim = link.sim
		shown, nextShown = {}, 1
		if coming and coming.seed == sim.seed then
			shown, nextShown = coming.shown, coming.nextShown
			coming = nil
		end
		dropComing()
		-- The finish line is where the next race starts: from here on, `s` counts from it.
		-- (The server's seeds take turns at the two halves: RoosterRace.half.)
		start += LongCourse.LENGTH
		streamIn(start)
		knocked, hitLane = {}, {}
		prevS, prevLane, prevLaneV, prevRooster = sim.s, sim.lanePos, sim.laneV, 0
		hurrying = false
		sound.hurry(false)
		return true
	end

	-- The next row, if there is something new in it and it is close. Corn between two rows can wait.
	local function teach()
		local row = 0
		for i = sim.nextObstacle, #sim.obstacles do
			local o = sim.obstacles[i]
			if o.s > sim.s + sim.v * TIP_SECONDS or (row > 0 and o.row ~= row) then
				return
			end
			row = o.row
			if row > 0 and TIPS[o.kind] and lesson.offer(TIPS[o.kind]) then
				return
			end
		end
	end

	local ok = session:run(function(dt)
		dt = lesson.pass(dt)
		clock += dt
		if lesson.paused then
			-- Everything below draws the same moment again.
		elseif clock < Config.COUNTDOWN then
			if clock > 0.5 then
				lesson.offer("race")
			end
			local n = math.ceil(Config.COUNTDOWN - clock)
			if n < count then
				count = n
				TrainingUI.pop(bar.root, tostring(n), nil, 0.34, 0.5)
			end
		elseif not sim.done then
			if count > 0 then
				count = 0
				link.clear()
				sound.go()
				TrainingUI.pop(bar.root, "GO!", GOOD, 0.34, 0.5)
				sprint(0.1)
			end
			behind += dt
			while behind >= Config.TICK and not sim.done do
				behind -= Config.TICK
				prevS, prevLane, prevLaneV, prevRooster = sim.s, sim.lanePos, sim.laneV, sim.rooster
				link.step()
				for _, event in table.clone(sim.events) do
					handle(event)
				end
				if sim.done then
					runOn()
				end
				local bonus = sim:bonus()
				bar.streak(sim.streak, bonus)
				Streak.heat(flames, bonus, sim.streak >= RoosterRace.HOT)
			end
			if not sim.done then
				teach()
			end
			if sim.jump == 0 and not sim.done and not lesson.paused then
				sprint()
			end
			if sim.done then
				sound.stop()
				TrainingUI.pop(bar.root, if sim.won then "YOU WIN!" else theme.rooster .. " wins!", if sim.won then GOOD else BAD, 0.3, 1.2)
				session:play(if sim.won then "Chase_Victory" else "Train_Tired", 0.25)
			end
		else
			over += dt
			coast += sim.v * math.max(0, 1 - over / 0.8) * dt
		end

		-- Between two steps, draw part of the way.
		local a = if sim.done then 1 else math.clamp(behind / Config.TICK, 0, 1)
		local s = prevS + (sim.s - prevS) * a + coast
		local lane = prevLane + (sim.lanePos - prevLane) * a
		local height = 0
		if sim.jump > 0 and not sim.done then
			local t = math.clamp((sim.jump - 1 + a) / RoosterRace.JUMP_TICKS, 0, 1)
			height = 4 * JUMP_HEIGHT * t * (1 - t)
		end
		local spot, real = at(s, Layout.laneOffset(lane)), outside(s, Layout.laneOffset(lane))
		-- Turned the way they go, as far as they go across.
		local across = prevLaneV + (sim.laneV - prevLaneV) * a
		local lean = if sim.done then 0 else math.clamp(across * LEAN, -MAX_LEAN, MAX_LEAN)
		local pose = CFrame.new(0, height, 0) * CFrame.Angles(0, lean, 0)
		session:stand(real * pose, if sim.tick > 0 and not sim.done and not lesson.paused then real.LookVector * sim.v else nil)
		session:body().CFrame = spot * pose * CFrame.new(0, session.feet, 0)
		way.follow()
		course.follow(start + s, kept(s))
		if rooster then
			local r = math.min(prevRooster + (sim.rooster - prevRooster) * a, RoosterRace.DISTANCE + 6)
			trail *= math.exp(-2.5 * dt)
			rooster:PivotTo(at(r + trail, Layout.ROOSTER_OFFSET))
		end
		showObstacles(s, sim.tick - 1 + a)

		if not hurrying and s > RoosterRace.DISTANCE * HOME_STRETCH then
			hurrying = true
			sound.hurry(true)
			TrainingUI.pop(bar.root, "HOME STRETCH!", nil, 0.24, 0.8)
		end
		bar.update(s / RoosterRace.DISTANCE, sim.rooster / RoosterRace.DISTANCE, RoosterRace.DISTANCE - s)

		-- Behind and above, looking down the track. Wider when you're flying.
		local swing = smooth((clock - 0.8) / 1.6)
		local from = at(s - 15, Layout.laneOffset(2) + (lane - 2) * 2.6)
		local ahead = at(s + 16, Layout.laneOffset(2) + (lane - 2) * 2.2)
		-- Over a bridge it rises and falls more slowly than you do.
		local behindY, aheadY = from.Position.Y, ahead.Position.Y
		local eye = Vector3.new(0, (behindY + 2 * spot.Position.Y + aheadY) / 4 - behindY + 9.5, 0)
		local target = Vector3.new(0, (spot.Position.Y + aheadY) / 2 - aheadY + 1.5, 0)
		local view = CFrame.lookAt(from.Position + eye, ahead.Position + target)
		if sim.done then
			view = CFrame.lookAt(at(s + 11, 5).Position + Vector3.new(0, 4.5, 0), spot.Position + Vector3.new(0, 3, 0))
		end
		session:look(view, dt, if sim.done then 3.5 else 3 + swing * 11)
		local wide = fov + (if sim.boost > 0 then 14 elseif sim.tick > 0 and not sim.done then 6 else 0)
		session.camera.FieldOfView += (wide - session.camera.FieldOfView) * (1 - math.exp(-6 * dt))
		return over >= OUTRO
	end)
	return ok
end

return RaceGame
