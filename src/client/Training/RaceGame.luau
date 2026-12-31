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
local PhoneMode = require(script.Parent.Parent.PhoneMode)
local ClearWay = require(script.Parent.ClearWay)
local Input = require(script.Parent.Input)
local Lesson = require(script.Parent.Lesson)
local Link = require(script.Parent.Link)
local Motion = require(script.Parent.Motion)
local RaceCourse = require(script.Parent.RaceCourse)
local RaceLook = require(script.Parent.RaceLook)
local RaceSound = require(script.Parent.RaceSound)
local RaceDanger = require(script.Parent.RaceDanger)
local RaceSurprises = require(script.Parent.RaceSurprises)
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
-- The surprises: a sign with a picture floats over each before you get there (RaceDanger), and
-- what running into it shouts.
local WARN: { [string]: boolean } = { bull = true, tornado = true, hole = true }
local SURPRISE_HITS: { [string]: string } = { bull = "TRAMPLED!", tornado = "WHOOSH!" }
local SIGN_SIDE, SIGN_UP = 11, { bull = 7, tornado = 13, hole = 7 } :: { [string]: number } -- studs from the middle of the track to the bulls' side, and up
local SIGN_GONE = 5 -- studs before the danger
local DEEP, OUT_AGAIN = 5.6, 2.4 -- studs down into a hole, and how high they jump out of it
local SPLASH = Color3.fromRGB(150, 214, 240)
-- Words stay few and small. What goes wrong is said over what it was; the rest over the runner.
local MEDIUM = 32 -- text size on the screen
local OVER: { [string]: number } = { hurdle = 5.5, mud = 5.5, bale = 7.5, roller = 7, bull = 8, tornado = 9 } -- studs up
local OVER_RUNNER = 7.5
local WARN_SECONDS = 2.4 -- before you are there
local SIGN_BEFORE, SIGN_BESIDE = 46, 14.5 -- studs before it, and from the middle of the track
local SPIN_SECONDS, SPIN_TURNS, SPIN_UP = 1.5, 3, 2.6 -- when it gets you: how long, how often round and how many studs up
local BOARDS_FROM, BOARDS_TO = -Bridges.REACH + 8, -3 -- of a bridge, from its middle, where the hole is
local HEAR_TORNADO, HEAR_HERD = 150, 110 -- studs from which each is heard
local HITS: { [string]: string } = { roller = "hurdle", bull = "bale", tornado = "bale" } -- those that share a sound
local KNOCKED = 6 -- studs that what you run into tumbles on
local GATE = "hurdle" -- the bale of a bridge is a wooden gate
local RISE, HIGHEST = 0.03, 0.5 -- how much higher corn sounds for each on the streak, and at most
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
	-- A surprise has its sign.
	type Shown = { model: Model, rope: Model?, gantry: Model?, sign: Model?, herd: RaceSurprises.Herd?, tornado: RaceSurprises.Tornado? }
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
		if it.sign then
			it.sign:Destroy()
		end
	end
	-- How near something at a place on the course is, 0 to 1. What is behind dies away faster.
	local here = 0
	local function closeness(there: number, far: number): number
		local away = there - here
		return math.clamp(1 - (if away < 0 then -away * 3 else away) / far, 0, 1)
	end
	-- A stampede or a tornado, for a race that starts at `line`. The runner is at `s`.
	local function surprise(it: Shown, o: RoosterRace.Obstacle, s: number, line: number, tick: number)
		if it.herd then
			it.herd.place(function(there, offset)
				return at(line + there, offset)
			end, o, tick, 0, LongCourse.HEIGHT)
		elseif it.tornado then
			local across = Layout.laneOffset(RoosterRace.laneOf(o, tier, tick))
			local on, left, out, gone = RaceSurprises.ride(s - line - o.s, o.lane, across)
			local there = line + o.s + on
			-- Beside a bridge it stays down on the ground.
			local down = Bridges.height((start + there) % LongCourse.LOOP) * out
			it.tornado.place(at(there, left) - Vector3.new(0, down, 0), clock, gone, 0, left)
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
			if o.kind == "hole" then -- not there yet
				nextUp += 1
				continue
			elseif o.kind == "bull" or o.kind == "tornado" then
				local herd = if o.kind == "bull" then RaceSurprises.herd(tierIndex, session.folder, PhoneMode.level() > 0) else nil
				local tornado = if o.kind == "tornado" then RaceSurprises.tornado(session.folder, PhoneMode.level() > 0, Motion.isOff(), function(bolt)
					local share = closeness(math.max(here, line + o.s), HEAR_TORNADO) -- it comes along once you are past
					if share > 0 and bolt ~= "Crawl" then -- those that reach the ground have thunder
						sound.play("thunder", 0.35 + 0.65 * share, 0.94 + math.random() * 0.12)
					end
				end) else nil
				local post = at(line + o.s - SIGN_BEFORE, SIGN_BESIDE) * CFrame.new(0, -LongCourse.HEIGHT, 0) * CFrame.Angles(0, math.pi + 0.25, 0)
				local it: Shown = { model = (herd or tornado :: any).model, herd = herd, tornado = tornado, sign = RaceSurprises.sign(o.kind, post, session.folder) }
				surprise(it, o, s, line, 0)
				models[o.index] = it
				nextUp += 1
				continue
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
		here = s
		local loud = { tornado = 0, hooves = 0 }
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
			if o.s < gone and not (it.tornado and s - o.s < RaceSurprises.RIDE_ENDS) then
				drop(it)
				shown[i] = nil
				continue
			end
			local hitAt = knocked[i]
			if it.herd or it.tornado then
				surprise(it, o, s, 0, tick)
				if it.tornado then
					loud.tornado = math.max(loud.tornado, closeness(math.max(s, o.s), HEAR_TORNADO) * math.clamp((RaceSurprises.RIDE_ENDS - (s - o.s)) / 40, 0, 1))
				else
					loud.hooves = math.max(loud.hooves, closeness(o.s, HEAR_HERD))
				end
			elseif o.kind == "corn" then
				local spot = at(o.s, Layout.laneOffset(o.lane))
				model:PivotTo(spot * CFrame.new(0, 1.2 + math.sin(clock * 3 + i) * 0.3, 0) * CFrame.Angles(0, clock * 2.4, 0))
			elseif o.kind == "roller" and (it.rope or not hitAt) then -- what hangs swings on
				roll(it, o, o.s, tick)
			elseif hitAt and o.kind ~= "mud" then
				local t = math.min((clock - hitAt) / 0.5, 1)
				local spot = at(o.s + t * KNOCKED, Layout.laneOffset(if o.kind == "roller" then hitLane[i] or 2 else o.lane))
				model:PivotTo(spot * CFrame.new(0, math.sin(t * math.pi) * 2, 0) * CFrame.Angles(-t * math.pi / 2, math.pi, 0))
			end
		end
		for name, share in loud do
			sound.near(name, share)
		end
	end

	-- Boards of one bridge snap behind them, another one each race, and then a hole opens ahead.
	local boards: { update: (s: number, clock: number) -> (), clear: () -> () }? = nil
	local hole: { update: (clock: number) -> (), clear: () -> (), s: number }? = nil
	local fallFrom = 0 -- how high they were when they fell in
	local lastHeight = 0
	local dangers: { [number]: RaceDanger.Danger } = {}
	local spunAt: number? = nil -- when a tornado got them
	local warned: { [number]: boolean } = {}
	local function pickBridge()
		if boards then
			boards.clear()
		end
		if hole then
			hole.clear()
		end
		for _, danger in dangers do
			danger.destroy()
		end
		table.clear(dangers)
		boards, hole = nil, nil
		local middle: number? = nil
		for _, o in sim.obstacles do
			middle = if o.kind == "hole" then o.s else middle
		end
		if middle then
			local line = start
			boards = RaceSurprises.boards(session.folder, function(s)
				return LongCourse.resting(line + s, 0, 1.5) + Vector3.new(0, courseY, 0)
			end, middle + BOARDS_FROM, middle + BOARDS_TO, function()
				sound.play("crack", 1, 0.92 + math.random() * 0.16)
			end)
		end
	end
	pickBridge()
	-- Shows what is coming, where it comes from.
	local function warnOf(s: number, tick: number)
		for i = sim.nextObstacle, #sim.obstacles do
			local o = sim.obstacles[i]
			if o.s > s + sim.v * WARN_SECONDS then
				break
			elseif WARN[o.kind] and not warned[o.index] then
				warned[o.index] = true
				dangers[o.index] = RaceDanger.new(o.kind, session.folder, PhoneMode.level() > 0)
				if o.kind == "hole" then
					sound.play("warn")
				else
					sound.warn(o.kind)
				end
			end
		end
		for i, danger in dangers do
			local o = sim.obstacles[i]
			if s > o.s - SIGN_GONE then
				danger.destroy()
				dangers[i] = nil
				continue
			end
			-- Bulls: on the side they come from, pointing the way they run. The rest: over its lane.
			local turn: number? = 0
			local across = Layout.laneOffset(RoosterRace.laneOf(o, tier, tick))
			if o.kind == "bull" then
				across, turn = -o.way * SIGN_SIDE, o.way * 90
			elseif o.kind == "hole" and not o.open then
				turn = nil
			end
			danger.place(at(o.s, across).Position + Vector3.new(0, SIGN_UP[o.kind], 0), turn)
		end
	end

	local pace = (AnimationInfo.Chase_Sprint and AnimationInfo.Chase_Sprint.groundSpeed) or 13.5
	local function sprint(fade: number?)
		session:play("Chase_Sprint", fade, math.clamp(sim.v / pace, 0.5, 2.2))
	end

	local function handle(event: RoosterRace.Event)
		local here = session:body().Position - Vector3.new(0, session.feet, 0)
		-- Over where they are halfway through reading it.
		local function say(text: string)
			TrainingUI.above(session.folder, at(sim.s + sim.v * 0.4, Layout.laneOffset(sim.lanePos)).Position + Vector3.new(0, OVER_RUNNER, 0), text, GOOD, 0.6)
		end
		local kind = event.kind
		local o = event.obstacle
		if kind == "jump" then
			-- Others see the same side: the real character plays the same clip.
			local kick = KICKS[math.random(#KICKS)]
			session:play(if session:track(kick) then kick else KICKS[1], 0.06)
			sound.play("jump")
		elseif kind == "land" then
			session:puff(here, 5, 1.4)
			sound.play("land")
			sprint(0.08)
		elseif kind == "corn" and o then
			local it = shown[o.index]
			if it then
				drop(it)
				shown[o.index] = nil
			end
			session:puff(here + Vector3.new(0, 2, 0), 10, 1.5, theme.glow)
			sound.play("corn", 1, 1 + math.min(HIGHEST, sim.streak * RISE))
		elseif kind == "perfect" then
			sound.play("perfect")
			say("Perfect!")
		elseif kind == "close" then
			sound.play("close")
			say("Close call!")
		elseif kind == "crack" and o then
			local line, offset = start, Layout.laneOffset(o.lane)
			local made = RaceSurprises.hole(session.folder, function(s, long)
				return LongCourse.resting(line + s, offset, long) + Vector3.new(0, courseY, 0)
			end, o.s, clock)
			hole = { update = made.update, clear = made.clear, s = o.s }
			sound.play("crack", 1, 0.85)
		elseif kind == "hole" and o then
			fallFrom = lastHeight
			session:overlay("Chase_Stumble")
			sound.play("mud", 1.2, 0.8)
			session:puff(at(sim.s + 2, Layout.laneOffset(o.lane)).Position + Vector3.new(0, 0.5, 0), 26, 3, SPLASH)
			TrainingUI.above(session.folder, at(o.s + RoosterRace.HOLE * 0.7, Layout.laneOffset(o.lane)).Position + Vector3.new(0, OVER_RUNNER, 0), "SPLASH!", BAD, 1)
		elseif kind == "out" then
			session:puff(here, 14, 2, SPLASH)
			sound.play("land")
			sprint(0.08)
		elseif o and (theme.hits[kind] or SURPRISE_HITS[kind]) then
			knocked[o.index] = clock
			hitLane[o.index] = sim.lanePos
			session:overlay("Chase_Stumble")
			sound.play(if o.bridge and kind == "bale" then GATE else HITS[kind] or kind)
			session:puff(here, 16, 2.6, theme.tint)
			-- Jumped at something that can only be run round? Say so.
			local tooTall = sim.jump > 0 and (kind == "bale" or kind == "roller")
			if kind == "tornado" and not Motion.isOff() then
				spunAt = clock
			end
			local hit = (if o.bridge then BRIDGE_HITS[kind] else nil) or theme.hits[kind] or SURPRISE_HITS[kind]
			local over = at(o.s + KNOCKED, Layout.laneOffset(if o.kind == "roller" or SURPRISE_HITS[kind] then sim.lanePos else o.lane)).Position + Vector3.new(0, OVER[kind] or OVER_RUNNER, 0)
			TrainingUI.above(session.folder, over, if tooTall then "Too tall! Go around!" else hit, BAD, if tooTall then 1.2 else 0.9)
		end
	end

	-- The race ---------------------------------------------------------------
	local count = Config.COUNTDOWN + 1
	local behind = 0
	local over, coast = 0, 0
	local prevS, prevLane, prevLaneV, prevRooster = 0, sim.lanePos, sim.laneV, 0
	local trail = 0 -- where the rooster still is from the race before, dying away
	local hurrying = false
	local wasHot = sim.streak >= RoosterRace.HOT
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

	local untaught = 0 -- a row that gets no tip

	-- Auto: over the line and straight on into the next race.
	local function runOn(): boolean
		local won, rooster_ = sim.won, sim.rooster
		if not link.again() then
			return false
		end
		sound.play(if won then "cheer" else "crow")
		TrainingUI.pop(bar.root, if won then "YOU WIN! NEXT RACE!" else theme.rooster .. " wins! NEXT RACE!", if won then GOOD else BAD, 0.24, 1, nil, MEDIUM)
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
		knocked, hitLane, warned, untaught = {}, {}, {}, 0
		pickBridge()
		prevS, prevLane, prevLaneV, prevRooster = sim.s, sim.lanePos, sim.laneV, 0
		hurrying = false
		sound.hurry(false)
		return true
	end

	-- The next row, if there is something new in it and it is close. Corn between two rows can wait.
	-- Nor is there a tip about a row that comes up beside a hole: doing what it says could lead into it.
	local function teach()
		local row = 0
		for i = sim.nextObstacle, #sim.obstacles do
			local o = sim.obstacles[i]
			if o.s > sim.s + sim.v * TIP_SECONDS or (row > 0 and o.row ~= row) then
				return
			end
			row = o.row
			if sim.hole or sim.falling > 0 then
				untaught = row
			end
			if row > 0 and row ~= untaught and TIPS[o.kind] and lesson.offer(TIPS[o.kind]) then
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
				TrainingUI.pop(bar.root, tostring(n), nil, 0.34, 0.5, nil, MEDIUM)
				sound.play("count")
			end
		elseif not sim.done then
			if count > 0 then
				count = 0
				link.clear()
				sound.go()
				TrainingUI.pop(bar.root, "GO!", GOOD, 0.34, 0.5, nil, MEDIUM)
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
				local hot = sim.streak >= RoosterRace.HOT
				if hot and not wasHot then
					sound.play("hot")
				end
				wasHot = hot
				Streak.heat(flames, bonus, hot)
			end
			if not sim.done then
				teach()
			end
			if sim.jump == 0 and not sim.done and not lesson.paused then
				sprint()
			end
			if sim.done then
				sound.play(if sim.won then "cheer" else "crow")
				sound.stop()
				TrainingUI.pop(bar.root, if sim.won then "YOU WIN!" else theme.rooster .. " wins!", if sim.won then GOOD else BAD, 0.24, 1.2, nil, MEDIUM)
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
		local whirl = 0
		if spunAt then
			local t = (clock - spunAt) / SPIN_SECONDS
			whirl = -2 * math.pi * SPIN_TURNS * t * (2 - t) -- slower and slower
			height = math.max(height, SPIN_UP * math.sin(math.pi * math.min(t / 0.8, 1))) -- and down again before the next row
			if t >= 1 then
				spunAt, whirl = nil, 0
			end
		end
		-- Down through the boards, along under them and out again at the far end.
		if sim.falling > 0 then
			local t = math.clamp((RoosterRace.FALL_TICKS - sim.falling - 1 + a) / RoosterRace.FALL_TICKS, 0, 1)
			height = if t < 0.25 then fallFrom - (fallFrom + DEEP) * (t / 0.25) ^ 2
				elseif t < 0.7 then -DEEP
				else -DEEP * (1 - smooth((t - 0.7) / 0.15)) + OUT_AGAIN * math.sin(math.pi * math.clamp((t - 0.76) / 0.24, 0, 1))
		end
		lastHeight = height
		local pose = CFrame.new(0, height, 0) * CFrame.Angles(0, lean + whirl, 0)
		-- Others see them on the oval, where there is no hole to fall into.
		session:stand(real * CFrame.new(0, math.max(height, 0) - height, 0) * pose, if sim.tick > 0 and not sim.done and not lesson.paused then real.LookVector * sim.v else nil)
		session:body().CFrame = spot * pose * CFrame.new(0, session.feet, 0)
		way.follow()
		course.follow(start + s, kept(s))
		if rooster then
			local r = math.min(prevRooster + (sim.rooster - prevRooster) * a, RoosterRace.DISTANCE + 6)
			trail *= math.exp(-2.5 * dt)
			rooster:PivotTo(at(r + trail, Layout.ROOSTER_OFFSET))
		end
		showObstacles(s, sim.tick - 1 + a)
		if boards then
			boards.update(s, clock)
		end
		if hole then
			hole.update(clock)
			if s > hole.s + RoosterRace.HOLE + SHOW_BEHIND + 6 then
				hole.clear()
				hole = nil
			end
		end
		if not sim.done and count == 0 then
			warnOf(s, sim.tick - 1 + a)
		end

		if not hurrying and s > RoosterRace.DISTANCE * HOME_STRETCH then
			hurrying = true
			sound.hurry(true)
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
