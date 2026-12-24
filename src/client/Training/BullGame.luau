--!strict
-- The mechanical bull on screen. The rules are Shared/Training/BullRide; this
-- reads the keys, steps them, and shows the rider, the bull and the camera.
--
--   BullGame.run(session, seed, tier, station, link) -> finished?   (yields)
--
-- The rider's root is fixed to the saddle. How far they have slipped is a blend of
-- four clips: Ride_Sit, then Ride_Slip1, 2 and 3 further and further down the side.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local BullModels = require(Shared.Training.BullModels)
local BullRide = require(Shared.Training.BullRide)
local Config = require(Shared.Training.Config)

local BullLook = require(script.Parent.BullLook)
local BullRig = require(script.Parent.BullRig)
local BullUI = require(script.Parent.BullUI)
local Input = require(script.Parent.Input)
local Link = require(script.Parent.Link)
local Session = require(script.Parent.Session)
local TrainingUI = require(script.Parent.TrainingUI)

local BullGame = {}

local GOOD, GREAT, BAD = Color3.fromRGB(170, 240, 130), Color3.fromRGB(255, 220, 120), Color3.fromRGB(255, 170, 150)
local HOLDS = { "Ride_Sit", "Ride_Slip1", "Ride_Slip2", "Ride_Slip3" }
local FALL_SECONDS = 0.55 -- from the saddle to the mat: Thud in Ride_Fall
local LANDS = CFrame.new(4.1, 0.46, -1.2) -- on the mat, on the side they slip down
local WIN_OUTRO, FALL_OUTRO = 2.1, 2.5
-- In front of the bull and on the side the rider slips down, so both faces show.
local EYE, AIM = Vector3.new(6, 7.4, -13.5), Vector3.new(0, 4.7, -0.3)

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

	local hud = BullUI.new(Config.LINES.strength.tiers[tier].name, BullRide.STEPS)
	session.maid:give(hud.destroy)
	local K = Enum.KeyCode
	local bindings: { Input.Binding } = {}
	for way, spec in {
		{ "Left", { K.A, K.Left, K.DPadLeft, K.ButtonX } },
		{ "Right", { K.D, K.Right, K.DPadRight, K.ButtonB } },
		{ "Forward", { K.W, K.Up, K.DPadUp, K.ButtonY } },
		{ "Back", { K.S, K.Down, K.DPadDown, K.ButtonA } },
	} :: { { any } } do
		local function press(down: boolean)
			if down then
				link.press(way)
			end
		end
		table.insert(bindings, { name = spec[1], keys = spec[2], on = press })
		Input.hold(hud.pads[way], press)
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

	local show = BullRig.newShow(sim)
	local rng = Random.new()
	local clock, behind = 0, 0
	local count = Config.COUNTDOWN + 1
	local over = 0
	local kick = 0 -- camera shake, dying away
	local fellFrom: CFrame? = nil
	local landed, hatOff = false, false

	local function whip(buck: BullRide.Buck, speed: number)
		local track = session:track(BullRig.WHIP_CLIPS[buck.way])
		if track then
			-- Hanging off the side there is less of the rider to throw about.
			track:Play(0.06, math.max(0.15, 1 - sim.slip * 1.1), speed)
			track.TimePosition = 0
		end
	end

	local function handle(event: BullRide.Event)
		local kind = event.kind
		if kind == "perfect" then
			hud.judged(true)
			TrainingUI.pop(hud.root, "YEE-HAW!", GREAT, 0.27, 0.45)
		elseif kind == "good" then
			hud.judged(true)
			TrainingUI.pop(hud.root, if sim.slip > 0.4 then "Climbing back!" else "Nice!", GOOD, 0.27, 0.4)
		elseif kind == "early" or kind == "wrong" or kind == "missed" then
			hud.judged(false)
			kick = math.max(kick, 0.5)
			TrainingUI.pop(hud.root, if sim.slipTo >= 0.7 then "HOLD ON!" elseif kind == "early" then "Too soon!" elseif kind == "wrong" then "Wrong way!" else "Slipping!", BAD, 0.27, 0.45)
		elseif kind == "step" then
			hud.steps(event.step or 0)
			if not sim.done then
				TrainingUI.pop(hud.root, string.format("Step %d of %d!", event.step or 0, BullRide.STEPS), GREAT, 0.2, 0.9)
			end
		elseif kind == "win" then
			TrainingUI.pop(hud.root, "YOU TAMED IT!", GREAT, 0.24, 1.4)
			session:play("Ride_Win", 0.15)
		elseif kind == "fall" then
			fellFrom = session.root.CFrame
			kick = 1
			TrainingUI.pop(hud.root, "BUCKED OFF!", BAD, 0.24, 1.3)
			for _, track in holds do
				track:Stop(0.1)
			end
			session:play("Ride_Fall", 0.05)
		end
	end

	-- Somebody might ride on while still changing looks: that show is over.
	rig:stop("Bull_Change", 0.2)
	hud.grip(0)
	hud.steps(0)

	return session:run(function(dt)
		clock += dt
		if sim.done then
			over += dt
		elseif clock < Config.COUNTDOWN then
			local n = math.ceil(Config.COUNTDOWN - clock)
			if n < count then
				count = n
				TrainingUI.pop(hud.root, tostring(n), nil, 0.34, 0.5)
			end
		else
			if count > 0 then
				count = 0
				link.clear()
				TrainingUI.pop(hud.root, "HANG ON!", GOOD, 0.34, 0.6)
			end
			behind += dt
			while behind >= Config.TICK and not sim.done do
				behind -= Config.TICK
				link.step()
				for _, event in table.clone(sim.events) do
					handle(event)
				end
			end
		end

		-- The bull, and the rider on it ----------------------------------------
		local tick = sim.tick + (if sim.done then 0 else behind / Config.TICK)
		if clock >= Config.COUNTDOWN and not fellFrom then
			local coming = show.buck
			rig:follow(show, tick, whip)
			if show.buck > coming then
				kick = math.max(kick, 0.35)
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

		-- The arrow --------------------------------------------------------------
		local buck = sim.bucks[sim.at]
		if buck and not sim.done and tick >= buck.tick - buck.lead then
			local left = (buck.tick - tick) / buck.lead
			hud.prompt(buck.way, left, math.abs(buck.tick - tick) <= sim.tier.good)
		else
			hud.prompt(nil, 0, false)
		end
		hud.grip(sim.slip)

		-- The camera ---------------------------------------------------------------
		kick *= math.exp(-5 * dt)
		local shake = kick * 0.28
		local close = if sim.done then 0.26 else 0.05 + sim.slip * 0.14
		local aim = AIM
		if fellFrom then
			aim = LANDS.Position + Vector3.new(-0.6, 1.8, 0)
		elseif sim.won then
			aim = Vector3.new(0, 6, 0)
		end
		local eye = EYE:Lerp(aim, close)
		local view = CFrame.lookAt(pad * eye, pad * aim) * CFrame.Angles(rng:NextNumber(-shake, shake) * 0.08, rng:NextNumber(-shake, shake) * 0.08, math.rad(sim.slip * 5))
		session:look(view * CFrame.new(rng:NextNumber(-shake, shake), rng:NextNumber(-shake, shake), 0), dt, 6)
		return over >= (if sim.won then WIN_OUTRO else FALL_OUTRO)
	end)
end

return BullGame
