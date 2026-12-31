--!strict
-- The mechanical bull on screen. The rules are Shared/Training/BullRide; this
-- reads the keys, steps them, and shows the rider, the bull and the camera.
--
--   BullGame.run(session, seed, tier, station, link) -> finished?   (yields)
--
-- The rider's root is fixed to the saddle. How far they have slipped is a blend of
-- four clips: Ride_Sit, then Ride_Slip1, 2 and 3 further and further down the side.
--
-- With Auto on, riding one out is the start of the next one: the same bull bucks on. Falling
-- off ends it, Auto or not (Controller).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local BullModels = require(Shared.Training.BullModels)
local BullRide = require(Shared.Training.BullRide)
local BullStyles = require(Shared.Training.BullStyles)
local Config = require(Shared.Training.Config)

local BullLook = require(script.Parent.BullLook)
local BullRig = require(script.Parent.BullRig)
local BullUI = require(script.Parent.BullUI)
local Input = require(script.Parent.Input)
local Lesson = require(script.Parent.Lesson)
local Link = require(script.Parent.Link)
local Motion = require(script.Parent.Motion)
local Session = require(script.Parent.Session)
local TrainingUI = require(script.Parent.TrainingUI)

local BullGame = {}

local COMBO_KNOCK = 0.6 -- a buck of a combo jolts the camera less: they come so fast
local GOOD, GREAT, BAD = Color3.fromRGB(170, 240, 130), Color3.fromRGB(255, 220, 120), Color3.fromRGB(255, 170, 150)
local WARNING = Color3.fromRGB(255, 160, 50) -- the name of a move that is coming
local HOLDS = { "Ride_Sit", "Ride_Slip1", "Ride_Slip2", "Ride_Slip3" }
-- The first disc gets a tip in the tutorial this many ticks before the buck lands: before the
-- bull starts to move, and before a press would count.
local DISC_TIP = 24
local GRIP_TIP = 3 -- ticks after a missed buck that the tip about it comes
local FALL_SECONDS = 0.55 -- from the saddle to the mat: Thud in Ride_Fall
local LANDS = CFrame.new(4.1, 0.46, -1.2) -- on the mat, on the side they slip down
local WIN_OUTRO, FALL_OUTRO = 2.1, 2.5
-- In front of the bull and on the side the rider slips down, so both faces show.
local EYE, AIM = Vector3.new(6, 7.4, -13.5), Vector3.new(0, 4.7, -0.3)
-- During the ride it aims lower, which puts the bull above the loops at the bottom of the screen.
local RIDE_AIM = Vector3.new(0, 3, -0.3)
-- Each buck (LEFT, RIGHT, UP, DOWN) knocks the camera the other way, which makes it
-- look bigger, and a spring brings it back. All the while the camera drifts round the bull's face.
local KNOCKS = { Vector3.new(1, -0.25, 0), Vector3.new(-1, -0.25, 0), Vector3.new(0, -1, 0.5), Vector3.new(0, 1, -0.6) }
local KNOCK, SPRING, DAMPING = 18, 330, 13
local PAN = math.rad(19)

function BullGame.run(session: Session.Session, _seed: number, tier: number, station: number, link: Link.Link): boolean
	local sim = link.sim :: BullRide.Sim
	local rig = BullLook.rig(station)
	local pad = rig.pad
	BullLook.setMine(station)
	local mounted = rig:mount(session.character)
	rig.solid.CanCollide = false
	session.maid:give(function()
		mounted.release()
		BullLook.setMine(nil)
	end)

	local hud = BullUI.new(Config.LINES.strength.tiers[tier].name, BullRide.STEPS, sim.tier.gap * BullRide.FALL, sim.tier.good)
	session.maid:give(hud.destroy)
	local K = Enum.KeyCode
	local bindings: { Input.Binding } = {}
	for button, spec in {
		{ "Left", { K.A, K.Left, K.DPadLeft, K.ButtonX } },
		{ "Right", { K.D, K.Right, K.DPadRight, K.ButtonB } },
		{ "Up", { K.W, K.Up, K.DPadUp, K.ButtonY } },
		{ "Down", { K.S, K.Down, K.DPadDown, K.ButtonA } },
	} :: { { any } } do
		local function press(down: boolean)
			hud.pressed(button, down)
			if down then
				link.press(button)
			end
		end
		table.insert(bindings, { name = spec[1], keys = spec[2], on = press })
		Input.hold(hud.pads[button], press)
	end
	session.maid:give(Input.bind(bindings))

	-- The four holds play all the time; only their weights change.
	local holds: { AnimationTrack } = {}
	for i, name in HOLDS do
		local track = session:track(name)
		if track then
			track:Play(0.3, if i == 1 then 1 else 0.001)
			holds[i] = track
		end
	end
	local function hang(slip: number)
		local at = 1 + math.clamp(slip, 0, 1) * (#HOLDS - 1)
		for i, track in holds do
			track:AdjustWeight(math.max(0.001, 1 - math.abs(at - i)), 0.08)
		end
	end

	local lesson = Lesson.new("bull", session, link, hud.root, nil, rig.model)
	local missedAt: number? = nil -- the `pos` of the first miss, until its tip has come

	local show = BullRig.newShow(sim)
	local clock, behind = 0, 0
	local count = Config.COUNTDOWN + 1
	local over = 0
	local auto = false -- the next ride has taken over from this one
	local rolled = 0 -- how long, at normal speed, were the rides before this one
	local coming: BullRide.Sim? = nil -- on Auto, the ride after this one: its discs are on their way before it starts
	local comingSeed: number? = nil
	local kick = 0 -- camera shake, dying away
	local knock, knockSpeed = Vector3.zero, Vector3.zero
	local pan = 1 -- how much the camera drifts; dies away when the ride is over
	local view = session.camera.CFrame
	local fellFrom: CFrame? = nil
	local landed, hatOff = false, false

	local function whip(buck: BullRide.Buck, speed: number)
		local track = session:track(BullRig.WHIP_CLIPS[buck.way])
		if track then
			-- Hanging off the side there is less of the rider to throw about.
			track:Play(0.06, math.max(0.15, 1 - sim.slip * 1.1) * Motion.now().bull, speed)
			track.TimePosition = 0
		end
	end

	-- The rider's part of a move, as long as it lasts.
	local moving: { move: BullRide.Move, track: AnimationTrack, of: BullRide.Sim }? = nil
	local function throw(move: BullRide.Move, speed: number)
		local track = session:track(BullRig.moveClip("Ride", move))
		if track then
			track:Play(0.08, math.max(0.15, 1 - sim.slip * 1.1) * Motion.now().bull, speed)
			track.TimePosition = 0
			moving = { move = move, track = track, of = sim }
		end
	end

	local function shaken(buck: BullRide.Buck)
		knockSpeed += KNOCKS[buck.way] * KNOCK * Motion.now().knock * (if buck.move then COMBO_KNOCK else 1)
		kick = math.max(kick, 0.6)
	end

	local function announce(move: BullRide.Move)
		TrainingUI.pop(hud.root, BullStyles.MOVES[move.id].says, WARNING, 0.24, 0.8)
	end

	local function handle(event: BullRide.Event)
		local kind = event.kind
		if event.buck then
			hud.judged(event.buck.press, kind)
		end
		if kind == "early" or kind == "wrong" or kind == "missed" then
			kick = math.max(kick, 0.5)
			missedAt = missedAt or (event.buck :: BullRide.Buck).tick
			if sim.slipTo >= 0.7 then
				TrainingUI.pop(hud.root, "HOLD ON!", BAD, 0.24, 0.45)
			end
		elseif kind == "step" then
			hud.steps(event.step or 0)
			if not sim.done then
				TrainingUI.pop(hud.root, string.format("Step %d of %d!", event.step or 0, BullRide.STEPS), GREAT, 0.24, 0.9)
			end
		elseif auto then
			TrainingUI.pop(hud.root, "YOU TAMED IT! AGAIN!", GREAT, 0.24, 0.9)
		elseif kind == "win" then
			TrainingUI.pop(hud.root, "YOU TAMED IT!", GREAT, 0.24, 1.4)
			session:play("Ride_Win", 0.15)
		elseif kind == "fall" then
			rig:sound("BullMooLong", 1)
			fellFrom = session.root.CFrame
			kick = 1
			TrainingUI.pop(hud.root, "BUCKED OFF!", BAD, 0.24, 1.3)
			for _, track in holds do
				track:Stop(0.1)
			end
			if moving then
				moving.track:Stop(0.05)
				moving = nil
			end
			session:play("Ride_Fall", 0.05)
		end
	end

	-- Somebody might ride on while still changing looks: that show is over.
	rig:stop("Bull_Change", 0.2)
	hud.grip(0)
	hud.steps(0)
	hud.streak(0, 0)
	hud.temper(BullStyles.LIST[tier].says)

	local function teach()
		local buck = sim.bucks[sim.at]
		if buck and sim:left(buck) <= DISC_TIP and sim:left(buck) > sim:lead(buck) then
			lesson.offer("disc", buck.press)
		elseif missedAt and sim.pos >= missedAt + sim.tier.good + GRIP_TIP then
			lesson.offer("grip")
			missedAt = nil
		end
	end

	return session:run(function(dt)
		dt = lesson.pass(dt)
		clock += dt
		if lesson.paused then
			-- Everything below draws the same moment again.
		elseif sim.done then
			over += dt
		elseif clock < Config.COUNTDOWN then
			if clock > 0.9 then
				lesson.offer("bull")
			end
			local n = math.ceil(Config.COUNTDOWN - clock)
			if n < count then
				count = n
				TrainingUI.pop(hud.root, tostring(n), nil, 0.34, 0.5)
			end
		else
			if count > 0 then
				count = 0
				hud.temper(nil)
				link.clear()
				TrainingUI.pop(hud.root, "HANG ON!", GOOD, 0.34, 0.6)
			end
			behind += dt
			while behind >= Config.TICK and not sim.done do
				behind -= Config.TICK
				link.step()
				local events = table.clone(sim.events)
				auto = sim.won and link.again()
				for _, event in events do
					handle(event)
				end
				if auto then
					auto = false
					rig:follow(show, sim.pos) -- the steam after its last step
					rolled += sim.stepEnds[BullRide.STEPS]
					sim = link.sim
					show = BullRig.newShow(sim)
					hud.steps(0)
				end
				hud.streak(sim.streak, sim:bonus())
				rig:heat(sim:bonus())
			end
			if not sim.done and not lesson.paused then
				teach()
			end
		end

		-- The bull, and the rider on it ----------------------------------------
		local pos = sim.pos + (if sim.done then 0 else behind / Config.TICK * sim.pace)
		if clock >= Config.COUNTDOWN and not fellFrom then
			rig:follow(show, pos, whip, shaken, announce, throw)
			local now = moving
			if now and now.track.IsPlaying then
				now.track:AdjustSpeed(rig:moveSpeed(now.of, now.move))
			end
		end
		if fellFrom then
			local t = math.min(over / FALL_SECONDS, 1)
			-- Lands facing the camera. The clip ends sitting on the ground it stands on.
			local to = pad * LANDS * CFrame.Angles(0, -0.45, 0) * CFrame.new(0, session.feet, 0)
			local at = fellFrom:Lerp(to, t)
			session.root.CFrame = at + Vector3.new(0, math.sin(t * math.pi) * 1.3, 0)
			if t >= 1 and not landed then
				landed = true
				kick = 0.8
				rig:snort()
				session:puff((pad * LANDS).Position, 26, 3, BullModels.LOOKS[tier].steam)
			end
		else
			session.root.CFrame = rig:saddle(session.character)
			hang(sim.slip)
			if sim.won and not hatOff and over > 0.2 then
				hatOff = true
				mounted.hatOff()
			end
		end
		session.root.AssemblyLinearVelocity = Vector3.zero
		session.root.AssemblyAngularVelocity = Vector3.zero

		-- The discs ---------------------------------------------------------------
		hud.loops(not sim.done)
		if not sim.done then
			local seed = if link.auto then link.nextSeed else nil
			if seed ~= comingSeed then
				comingSeed = seed
				coming = if seed then BullRide.carryOn(sim, seed, tier) else nil
			end
			hud.scroll(pos, sim.pace, sim.bucks, if coming then coming.bucks else nil, sim.stepEnds[BullRide.STEPS], rolled + pos)
		end
		hud.grip(sim.slip)

		-- The camera ---------------------------------------------------------------
		local motion = Motion.now()
		kick *= math.exp(-4 * dt)
		local step = math.min(dt, 1 / 30)
		knockSpeed += (-knock * SPRING - knockSpeed * DAMPING) * step
		knock += knockSpeed * step
		if sim.done then
			pan *= math.exp(-2 * dt)
		end
		local drift = pan * motion.drift
		local close = if sim.done then 0.26 else 0.05 + sim.slip * 0.14
		local aim = if sim.done then AIM else RIDE_AIM
		if fellFrom then
			aim = LANDS.Position + Vector3.new(-0.6, 1.8, 0)
		elseif sim.won then
			aim = Vector3.new(0, 6, 0)
		end
		local around = PAN * drift * (0.7 * math.sin(clock * 0.55) + 0.3 * math.sin(clock * 0.23 + 1))
		local eye = CFrame.Angles(0, around, 0) * EYE:Lerp(if sim.done then aim else AIM, close)
		eye += Vector3.new(0, 0.9 * drift * math.sin(clock * 0.37), 0)
		view = view:Lerp(CFrame.lookAt(pad * eye, pad * aim), 1 - math.exp(-6 * dt))
		-- On top of the smooth view, so that the smoothing doesn't swallow it.
		local shake = motion.knock * ((if clock >= Config.COUNTDOWN and not sim.done then 0.05 + sim.slip * 0.06 else 0) + kick * 0.3)
		local n = clock * 11
		session.camera.CFrame = view
			* CFrame.new(knock * 0.8 + Vector3.new(math.noise(n, 1.5), math.noise(n, 7.5), 0) * shake)
			* CFrame.Angles(math.rad(knock.Y * 3 + math.noise(n, 13.5) * shake * 5), math.rad(-knock.X * 3), math.rad(sim.slip * 5 * motion.tilt - knock.X * 5 + math.noise(n, 21.5) * shake * 6))
		session.camera.Focus = CFrame.new(session.root.Position)
		return over >= (if sim.won then WIN_OUTRO else FALL_OUTRO)
	end)
end

return BullGame
