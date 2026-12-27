--!strict
-- The rider's side of riding an animal; the server puts them on it and takes them off
-- (RideService).
--   Riding.start(player, taken)   once; taken(): something else has the controls now
--   Riding.animal() -> Model?     the one you are on
--   Riding.behind() -> Model?     the one you sit on as somebody's passenger
--   Riding.hopOn(model) -> boolean   behind its rider
--   Riding.getOn(model) -> boolean / Riding.getOff()   ask the server, and wait for it; getOff also as a passenger
--
-- Steering: the same keys, thumbstick or gamepad as walking say where to go. An animal can't
-- turn on the spot as a player does, so it swings round at its own rate and goes where its
-- nose points, slower while that is far off. The Humanoid still does the moving.
--
-- The rider sits in the Mount clips (assets/animation/mount_r15.py): the two that fit this back
-- best, mixed, with Mount_Lift and Mount_Bob to go up and down with the animal's own gait. Those play on
-- your own character, and Roblox shows them to everyone; other players' animals aren't at the
-- same point of their stride here as there, so `bobAll` puts every rider in step.
--
-- A passenger only has the clips: the server hangs them behind the rider, sitting.
--
-- Roblox plays a move of the hips HipHeight / 2 times as large as it is in the clip, and a
-- rider's HipHeight is the height of the animal: 17 times on an 8x hippo, which threw the
-- rider into its body and out again. So those two weigh that much less. A clip straight from
-- Studio may not be stretched, so how much it really is comes from the rider's own hips (`stretch`).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local Rules = require(Shared:WaitForChild("Riding"))

local AnimalAnimator = require(script.Parent.AnimalAnimator)
local AnimationLibrary = require(script.Parent.Chase.AnimationLibrary)
local Flight = require(script.Parent.Flight)
local KeepWalking = require(script.Parent.KeepWalking)
local Net = require(script.Parent.Net)

local Riding = {}

local SET_OFF = 0.6 -- seconds from standing to full speed
local PULL_UP = 0.35 -- and back
local SLOWEST_TURN = 1.4 -- radians/s; giants would take ages otherwise
local TURN = 0.8 -- of how fast it turns by itself: a rider sees every jerk
local FADE = 0.25
local BOB_REACH = 150 -- studs from the camera; further off nobody sees it
local BOB_OFF = 0.04 -- of a stride out of step before it is put right
local FAINT = 0.0001 -- never quite nothing: Roblox may drop a track without any weight
local SEEN = 0.1 -- studs the hips have to be moved to measure `stretch` by it
local LEARN = 0.1 -- of what it measures, each frame
local ACTIONS_OFF = { Enum.HumanoidStateType.FallingDown, Enum.HumanoidStateType.Ragdoll, Enum.HumanoidStateType.Climbing, Enum.HumanoidStateType.Seated }

type Tracks = { sit: AnimationTrack?, wider: AnimationTrack?, bob: AnimationTrack?, lift: AnimationTrack? }
type Ride = {
	model: Model,
	character: Model,
	humanoid: Humanoid,
	root: BasePart,
	place: number, -- 0: they steer; from 1 on: the passengers
	align: AlignOrientation?,
	hold: Attachment?,
	yaw: number, -- where its nose points
	pace: number, -- 0 to 1 of full speed
	turn: number, -- radians/s
	stretch: number, -- how many times as large Roblox plays a move of the hips
	tracks: Tracks,
}

local current: Ride? = nil
local mounts: { [Player]: Model } = {} -- what each rider was last seen on
local lastSeats: { [Player]: { model: Model, place: number, size: number, seat: Rules.Seat? } } = {}
local asking = false

-- The animal a player is on, once it has streamed in.
local function riddenBy(player: Player): Model?
	local uid = player:GetAttribute(Rules.RIDING)
	if not uid then
		mounts[player] = nil
		return nil
	end
	local function under(model: Instance): boolean
		return model:GetAttribute(Rules.RIDER) == player.UserId and model:GetAttribute("AnimalUid") == uid
	end
	local folder = workspace:FindFirstChild("FarmAnimals")
	local before = mounts[player]
	if before and before.Parent == folder and under(before) then
		return before
	end
	mounts[player] = nil
	for _, model in if folder then folder:GetChildren() else {} do
		if model:IsA("Model") and under(model) then
			mounts[player] = model
			return model
		end
	end
	return nil
end

-- What a player sits on and where: 0 is the rider's own place.
local function seatedOn(player: Player): (Model?, number)
	local rider = player:GetAttribute(Rules.WITH)
	if not rider then
		return riddenBy(player), 0
	end
	local front = Players:GetPlayerByUserId(rider)
	return if front then riddenBy(front) else nil, (player:GetAttribute(Rules.PLACE) :: number?) or 1
end

local function seatAt(player: Player, model: Model, place: number): Rules.Seat?
	local size, last = Animals.sizeOf(model), lastSeats[player]
	if last and last.model == model and last.place == place and last.size == size then
		return last.seat
	end
	local seat = if place == 0 then Rules.seat(model) else Rules.guestSeat(model, place)
	lastSeats[player] = { model = model, place = place, size = size, seat = seat }
	return seat
end

-- One frame of steering. `want`: where to, on the ground, up to 1 long. Returns the new
-- heading (yaw, 0 = -Z) and pace.
function Riding.steer(yaw: number, pace: number, want: Vector3, turn: number, dt: number): (number, number)
	local much = math.min(1, want.Magnitude)
	local goal = 0
	if much > 0.05 then
		local off = (math.atan2(-want.X, -want.Z) - yaw + math.pi) % (2 * math.pi) - math.pi
		yaw += math.clamp(off, -turn * dt, turn * dt)
		-- Round a sharp corner at a walk, never quite standing still.
		goal = much * math.clamp(math.cos(off), 0.25, 1)
	end
	pace = if goal > pace then math.min(goal, pace + dt / SET_OFF) else math.max(goal, pace - dt / PULL_UP)
	return yaw, pace
end

-- How the back moves in `gait`: how heavy Mount_Bob weighs for it, how fast that plays, and
-- where in its one-second loop it is `at` seconds into a gait clip of `length` seconds; and
-- how heavy Mount_Lift weighs.
function Riding.bob(seat: Rules.Seat, gait: string?, rate: number, at: number, length: number, stretch: number): (number, number, number, number)
	local bob = if gait then seat.bob[gait] else nil
	if not bob or length <= 0 then
		return 0, 1, 0, 0
	end
	local full = Rules.BOB * stretch / seat.scale
	return math.min(1, bob.studs / full), bob.times * rate / length, (bob.times * at / length + bob.phase) % 1, math.min(1, bob.up / full)
end

-- A better `stretch`, from where the hips are now (studs over where they rest) and where the
-- clips would have them without it.
function Riding.learn(stretch: number, hips: number, clips: number): number
	if math.abs(clips) * stretch < SEEN and math.abs(hips) < SEEN or math.abs(clips) < 0.001 then
		return stretch
	end
	local seen = hips / clips
	return if seen > 0.5 and seen < 200 then stretch + (seen - stretch) * LEARN else stretch
end

function Riding.animal(): Model?
	return if current and current.place == 0 then current.model else nil
end

function Riding.behind(): Model?
	return if current and current.place > 0 then current.model else nil
end

function Riding.hopOn(model: Model): boolean
	if asking then
		return false
	end
	asking = true
	local result = Net.call("HopOn", { rider = model:GetAttribute(Rules.RIDER) })
	asking = false
	return result.ok == true
end

function Riding.getOn(model: Model): boolean
	if asking then
		return false
	end
	asking = true
	local result = Net.call("RideAnimal", { uid = model:GetAttribute("AnimalUid"), on = true })
	asking = false
	return result.ok == true
end

function Riding.getOff()
	local model = Riding.animal()
	if Riding.behind() and not asking then
		asking = true
		Net.call("HopOff", {})
		asking = false
	elseif model and not asking then
		asking = true
		Net.call("RideAnimal", { uid = model:GetAttribute("AnimalUid"), on = false })
		asking = false
	end
end

local function yawOf(cf: CFrame): number
	return math.atan2(-cf.LookVector.X, -cf.LookVector.Z)
end

-------------------------------------------------------------------------------
-- The rider's clips
-------------------------------------------------------------------------------
local function sit(humanoid: Humanoid, seat: Rules.Seat): Tracks
	local pose, wider, k = Rules.pose(seat)
	local tracks: Tracks = {
		sit = AnimationLibrary.loadClip(humanoid, pose),
		wider = if wider then AnimationLibrary.loadClip(humanoid, wider) else nil,
		bob = AnimationLibrary.loadClip(humanoid, "Mount_Bob"),
		lift = AnimationLibrary.loadClip(humanoid, "Mount_Lift"),
	}
	if not tracks.sit then
		-- Not uploaded yet: the bull rider's seat will do.
		tracks.sit, tracks.wider = tracks.wider or AnimationLibrary.loadClip(humanoid, "Ride_Sit"), nil
	end
	if not tracks.wider then
		k = 0
	end
	if tracks.sit then
		tracks.sit:Play(FADE, math.max(FAINT, 1 - k))
	end
	if tracks.wider then
		tracks.wider:Play(FADE, math.max(FAINT, k))
	end
	for _, track in { bob = tracks.bob, lift = tracks.lift } :: { [string]: any } do
		track:Play(FADE, FAINT)
	end
	return tracks
end

-- How far the clips have moved the hips up from where they rest.
local function hipsUp(r: Ride): number?
	local lower = r.character:FindFirstChild("LowerTorso")
	local joint = lower and lower:FindFirstChild("Root")
	if lower and lower:IsA("BasePart") and joint and joint:IsA("Motor6D") then
		return (r.root.CFrame * joint.C0):ToObjectSpace(lower.CFrame * joint.C1).Y
	end
	return nil
end

local function measureStretch(r: Ride)
	local bob, lift, hips = r.tracks.bob, r.tracks.lift, hipsUp(r)
	if bob and lift and hips and bob.Length > 0 then
		local wave = math.sin(2 * math.pi * bob.TimePosition / bob.Length)
		-- Near the middle of its swing the smallest delay would say anything.
		if math.abs(wave) > 0.7 then
			r.stretch = Riding.learn(r.stretch, hips, Rules.BOB * (bob.WeightCurrent * wave + lift.WeightCurrent))
		end
	end
end

local function weigh(track: AnimationTrack?, weight: number)
	weight = math.max(FAINT, weight)
	if track and math.abs(track.WeightTarget - weight) > 0.03 * weight then
		track:AdjustWeight(weight, FADE)
	end
end

-- Another player's Mount_Bob, as it came in from them.
local function bobOf(character: Model): AnimationTrack?
	local id = AnimationLibrary.contentId("Mount_Bob")
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local animator = humanoid and humanoid:FindFirstChildOfClass("Animator")
	for _, track in if id and animator then animator:GetPlayingAnimationTracks() else {} do
		if track.Animation and track.Animation.AnimationId == id then
			return track
		end
	end
	return nil
end

local function bobAll()
	local camera = workspace.CurrentCamera
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local model, place = seatedOn(player)
		local mine = if current and current.character == character then current else nil
		if not character or not model or not camera or (model:GetPivot().Position - camera.CFrame.Position).Magnitude > BOB_REACH then
			continue
		end
		local seat = seatAt(player, model, place)
		local track = if mine then mine.tracks.bob else bobOf(character)
		if not seat or not track then
			continue
		end
		local gait, stride = AnimalAnimator.playing(model)
		if mine then
			measureStretch(mine)
		end
		local weight, speed, at, up =
			Riding.bob(seat, gait, if stride then stride.Speed else 0, if stride then stride.TimePosition else 0, if stride then stride.Length else 0, if mine then mine.stretch else 1)
		if mine then
			weigh(track, weight)
			weigh(mine.tracks.lift, up)
		end
		if math.abs(track.Speed - speed) > 0.02 then
			track:AdjustSpeed(speed)
		end
		local length = track.Length
		if weight > 0 and length > 0 then
			local off = (at - track.TimePosition / length + 0.5) % 1 - 0.5
			if math.abs(off) > BOB_OFF then
				track.TimePosition = at * length
			end
		end
	end
end

-------------------------------------------------------------------------------
-- Getting on and off
-------------------------------------------------------------------------------
local function finish()
	local r = current
	if not r then
		return
	end
	current = nil
	if r.align then
		r.align:Destroy()
	end
	if r.hold then
		r.hold:Destroy()
	end
	for _, track in r.tracks :: { [string]: any } do
		track:Stop(FADE)
		task.delay(FADE + 0.1, function()
			track:Destroy()
		end)
	end
	if r.place == 0 and r.humanoid.Parent then
		r.humanoid.AutoRotate = true
		for _, state in ACTIONS_OFF do
			r.humanoid:SetStateEnabled(state, true)
		end
	end
end

local function begin(player: Player, model: Model, character: Model, place: number)
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local root = character:FindFirstChild("HumanoidRootPart")
	local seat = seatAt(player, model, place)
	if not humanoid or not root or not root:IsA("BasePart") or not seat then
		return
	end
	Flight.setEnabled(false)
	local ride: Ride = {
		model = model,
		character = character,
		humanoid = humanoid,
		root = root,
		place = place,
		yaw = yawOf(model:GetPivot()),
		pace = 0,
		turn = math.max(SLOWEST_TURN, Animals.turnRate(Animals.sizeOf(model)) * TURN),
		stretch = math.max(1, humanoid.HipHeight / 2),
		tracks = sit(humanoid, seat),
	}
	current = ride
	if place > 0 then
		return
	end
	local hold = Instance.new("Attachment")
	hold.Name = "RideHeading"
	hold.Parent = root
	local align = Instance.new("AlignOrientation")
	align.Name = "RideHeading"
	align.Mode = Enum.OrientationAlignmentMode.OneAttachment
	align.Attachment0 = hold
	align.RigidityEnabled = true -- steer() has already made it a smooth turn
	align.CFrame = CFrame.Angles(0, ride.yaw, 0)
	align.Parent = root
	ride.align, ride.hold = align, hold
	humanoid.AutoRotate = false
	for _, state in ACTIONS_OFF do
		humanoid:SetStateEnabled(state, false) -- none of them fits somebody on a horse
	end
end

function Riding.start(player: Player, taken: () -> boolean)
	local function look()
		local character = player.Character
		local model, place = seatedOn(player)
		local r = current
		if r and (r.model ~= model or r.character ~= character or r.place ~= place or not r.root.Parent) then
			finish()
			r = nil
		end
		if not r and model and character then
			begin(player, model, character, place)
		end
	end

	-- Right after KeepWalking, which comes right after Roblox's controls: the last one to
	-- say where to go this frame.
	RunService:BindToRenderStep("FV_Riding", Enum.RenderPriority.Input.Value + 2, function(dt)
		look()
		local r = current
		if not r or not r.align then
			return -- on foot, or somebody else steers
		end
		local camera = workspace.CurrentCamera
		local move = if taken() or not camera then Vector3.zero else KeepWalking.vector()
		local want = Vector3.zero
		if move.Magnitude > 0.05 and camera then
			want = CFrame.Angles(0, yawOf(camera.CFrame), 0):VectorToWorldSpace(Vector3.new(move.X, 0, move.Z))
		end
		r.yaw, r.pace = Riding.steer(r.yaw, r.pace, want, r.turn, dt)
		local heading = CFrame.Angles(0, r.yaw, 0)
		r.align.CFrame = heading
		player:Move(heading.LookVector * r.pace, false)
	end)
	RunService.Heartbeat:Connect(bobAll)
	Players.PlayerRemoving:Connect(function(who)
		mounts[who] = nil
		lastSeats[who] = nil
	end)
end

return Riding
