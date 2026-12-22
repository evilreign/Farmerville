--!strict
-- The stump pull on screen. The rules are Shared/Training/StumpPull; this
-- reads the button, steps them, and draws what they say.
--
--   StumpGame.run(session, seed, tier, pit) -> inputs?, won   (yields; nil = dropped)

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared.Training.Config)
local StumpPull = require(Shared.Training.StumpPull)
local Models = require(Shared.Training.Models)
local Layout = require(Shared.Config.TrainingLayout)
local AnimalNav = require(Shared.AnimalNav)

local Lasso = require(script.Parent.Parent.Chase.Lasso)
local RopeMesh = require(script.Parent.Parent.Chase.RopeMesh)
local Input = require(script.Parent.Input)
local Session = require(script.Parent.Session)
local TrainingUI = require(script.Parent.TrainingUI)

local StumpGame = {}

local BUTTONS = { Enum.KeyCode.Space, Enum.KeyCode.ButtonA, Enum.KeyCode.ButtonR2, Enum.UserInputType.MouseButton1 }
local RING_PERFECT = StumpPull.PERFECT / StumpPull.HEAVE_AT
local OUTRO = 1.9

local function grounded(cf: CFrame): CFrame
	local p = cf.Position
	return cf + Vector3.new(0, AnimalNav.ground(p.X, p.Z, p.Y) - p.Y, 0)
end

local function hideStandingStump(session: Session.Session, index: number)
	for _, model in CollectionService:GetTagged("FV_TrainingStump") do
		if model:GetAttribute("Station") == index then
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") then
					d.LocalTransparencyModifier = 1
					session.maid:give(function()
						d.LocalTransparencyModifier = 0
					end)
				end
			end
		end
	end
end

function StumpGame.run(session: Session.Session, seed: number, tierIndex: number, index: number): ({ number }?, boolean)
	local tier = Config.STUMPS[tierIndex]
	local pit = Layout.PITS[index]
	local stumpAt, standAt = grounded(pit.stump), grounded(pit.stand)
	local scale = tier.scale
	hideStandingStump(session, index)
	local stump = Models.spawn(string.gsub(tier.model, "W1_Train_", ""), stumpAt, scale, session.folder)
	for _, d in stump:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide = false
		end
	end
	local fromStump = stumpAt:ToObjectSpace(stump:GetPivot())
	local soil = tier.soil * scale

	-- The rope, from both hands to a noose round the trunk.
	local rope = RopeMesh.rope(session.folder)
	local noose = RopeMesh.loop(session.folder)
	session.maid:give(function()
		rope:destroy()
		noose:destroy()
	end)
	local handAt = Lasso.handOf(session.character)

	local gauge = TrainingUI.gauge(StumpPull.ROOTS, tier.name)
	session.maid:give(gauge.destroy)
	local held = false
	local tapped = false -- pressed since the last step, so a tap inside one slow frame still counts
	local function press(down: boolean)
		held = down
		tapped = tapped or down
	end
	session.maid:give(Input.bind({ { name = "Pull", keys = BUTTONS, on = press } }))
	Input.hold(gauge.button, press)

	local sim = StumpPull.new(seed, tierIndex)
	local inputs: { number } = {}
	local simHeld = false
	local clock, behind = 0, 0
	local count = Config.COUNTDOWN + 1
	local over = 0 -- seconds since the round ended
	local lift, tilt, back = 0, 0, 0
	local snapped = false
	local wasHeaving = false
	-- Your quality as soon as you press, for the word on screen.
	local judged = false

	session:play("Train_Brace", 0.25)
	-- From behind the player's shoulder, off to the side, so the gauge has the right half.
	-- (the end pit is seen from its other side, or trees outside the yard get in the way).
	local side = standAt.RightVector * (if index == #Layout.PITS then -1 else 1)
	local middle = standAt.Position:Lerp(stumpAt.Position, 0.45)
	local eye = standAt.Position - standAt.LookVector * 9 - side * 13 + Vector3.new(0, 8.5, 0)
	local view = CFrame.lookAt(eye, middle + Vector3.new(0, 2.6, 0)) * CFrame.Angles(0, -math.rad(8), 0)
	local rng = Random.new()

	local function draw(dt: number)
		-- How far out of the ground: a third per root, plus a strain on the rope.
		local strain = if sim.done then 0 elseif simHeld then sim.tension else sim.tension * 0.5
		local goalLift = sim.progress * soil * 0.45 + strain * 0.12
		if sim.won then
			-- Out it comes, and lands on its side just short of the player.
			local t = math.min(over / 0.7, 1)
			lift = soil * 0.45 * (1 - t) + (soil + tier.radius * scale * 1.1) * t + math.sin(t * math.pi) * 3
			tilt = 14 + t * 68
			back = t * 3
		else
			lift += (goalLift - lift) * (1 - math.exp(-10 * dt))
			tilt += ((sim.root * 3.5 + strain * 4) - tilt) * (1 - math.exp(-8 * dt))
		end
		local shake = if strain > 0.35 and not sim.done then (strain - 0.35) * 0.08 else 0
		local jitter = Vector3.new(rng:NextNumber(-shake, shake), 0, rng:NextNumber(-shake, shake))
		-- pose is the bottom of the roots. The stump's LookVector points at the
		-- player, so tipping about X leans it their way.
		local pose = stumpAt * CFrame.new(0, lift - soil, back) * CFrame.Angles(-math.rad(tilt), 0, 0) + jitter
		stump:PivotTo(pose * fromStump)

		local neck = pose:PointToWorldSpace(Vector3.new(0, soil + tier.height * scale * 0.62, 0))
		local hand = handAt() or standAt.Position + Vector3.new(0, 3, 0)
		if snapped then
			noose:setVisible(false)
			rope:setPath(RopeMesh.sag(hand, hand + standAt.LookVector * 3 - Vector3.new(0, 2.6, 0), 0.6, 8))
		else
			local tail = noose:place(neck, pose.UpVector, hand, tier.radius * scale * 1.08)
			rope:setPath(RopeMesh.sag(hand, tail, (1 - strain) * 1.3 + 0.05, 12))
		end
	end

	local function onStep()
		if sim.heaveTick == 1 and not wasHeaving then
			wasHeaving = true
			judged = false
			session:puff(stumpAt.Position, 14, 3)
			TrainingUI.pop(gauge.root, "CRACK!", Color3.fromRGB(255, 214, 120), 0.24, 0.5)
		end
		if sim.heaveTick > 0 and sim.heaveQuality and not judged then
			judged = true
			local q = sim.heaveQuality
			session:play("Train_Heave", 0.06)
			if q >= 1 then
				TrainingUI.pop(gauge.root, "PERFECT HEAVE!", Color3.fromRGB(170, 240, 130), 0.34, 0.7)
				session:puff(stumpAt.Position, 26, 4)
			elseif q > 0 then
				TrainingUI.pop(gauge.root, "Good heave!", nil, 0.34, 0.6)
			else
				TrainingUI.pop(gauge.root, "Mistimed!", Color3.fromRGB(255, 170, 150), 0.34, 0.6)
			end
		end
		if sim.heaveTick == 0 and wasHeaving then
			wasHeaving = false
			if not judged and not sim.done then
				TrainingUI.pop(gauge.root, "Too slow!", Color3.fromRGB(255, 170, 150), 0.34, 0.6)
			end
		end
		if sim.done then
			if sim.won then
				session:play("Train_Topple", 0.1)
				session:puff(stumpAt.Position, 50, 7)
				TrainingUI.pop(gauge.root, "IT'S OUT!", Color3.fromRGB(255, 214, 120), 0.3, 1.1)
			else
				snapped = sim.wear >= 1
				session:play(if snapped then "Train_Topple" else "Train_Tired", 0.1)
				TrainingUI.pop(gauge.root, if snapped then "SNAP!" else "Out of puff!", Color3.fromRGB(255, 170, 150), 0.3, 1.1)
			end
		end
	end

	local ok = session:run(function(dt)
		clock += dt
		session:stand(standAt)
		if sim.done then
			over += dt
		elseif clock < Config.COUNTDOWN then
			local n = math.ceil(Config.COUNTDOWN - clock)
			if n < count then
				count = n
				TrainingUI.pop(gauge.root, tostring(n), nil, 0.34, 0.5)
			end
		else
			if count > 0 then
				count = 0
				tapped = false
				TrainingUI.pop(gauge.root, "PULL!", Color3.fromRGB(170, 240, 130), 0.34, 0.5)
			end
			behind += dt
			while behind >= Config.TICK and not sim.done do
				behind -= Config.TICK
				local want = held or tapped
				tapped = false
				if want ~= simHeld then
					simHeld = want
					table.insert(inputs, sim.tick + 1)
				end
				sim:step(simHeld)
				onStep()
			end
			if not sim.done and sim.heaveTick == 0 then
				session:play(if simHeld then "Train_Haul" else "Train_Brace", 0.15, 0.8 + sim.tension * 0.6)
			end
		end
		gauge.update(sim.tension, sim.band, tier.zone, sim.inBand, sim.fraying)
		gauge.progress(sim.progress, sim.wear)
		if sim.heaveTick > 0 and not judged then
			local left = (StumpPull.HEAVE_AT - sim.heaveTick - behind / Config.TICK) / StumpPull.HEAVE_AT
			gauge.ring(left, math.abs(left) <= RING_PERFECT)
		else
			gauge.ring(nil, false)
		end
		draw(dt)
		local shake = if sim.fraying and not sim.done then 0.12 else 0
		session:look(view * CFrame.new(rng:NextNumber(-shake, shake), rng:NextNumber(-shake, shake), -sim.tension * 1.2), dt, 5)
		return over >= OUTRO
	end)
	return if ok then inputs else nil, sim.won
end

return StumpGame
