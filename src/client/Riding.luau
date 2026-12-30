--!strict
-- The rider's side of riding an animal; the server puts them on it and takes them off
-- (RideService).
--   Riding.start(player, taken)   once; taken(): something else has the controls now
--   Riding.animal() -> Model?     the one you are on
--   Riding.behind() -> Model?     the one you sit on as somebody's passenger
--   Riding.riddenBy(player) -> Model?   the one any player steers, once it has streamed in
--   Riding.hopOn(model) -> boolean   behind its rider
--   Riding.getOn(model) -> boolean / Riding.getOff()   ask the server, and wait for it; getOff also as a passenger
--
-- Steering: the same keys, thumbstick or gamepad as walking say where to go. An animal can't
-- turn on the spot as a player does, so it swings round at its own rate and goes where its
-- nose points, slower while that is far off. The Humanoid still does the moving.
--
-- The rider sits in the Mount clips (assets/animation/mount_r15.py): the two that fit this back
-- best, mixed, and seven more on top (in one of two sizes: Rules.BIG and SMALL) that move them with the animal's back: up and down, sideways,
-- back and forth, and tilting, each a sine measured on the animal's own gait (AnimalSeats).
--
-- Every client plays them for every rider and passenger it sees (`others`). Roblox does show your
-- own clips to everyone, but the animal isn't at the same point of its stride there as here, and
-- each small change of a clip's speed or weight sent along put the rider back out of step for a
-- frame: they flickered and slid about. So the clips here lie over (OVER) the ones that come in, and hide them.
--
-- A passenger only has the clips: the server hangs them behind the rider, sitting.
--
-- Roblox may play a move of the hips HipHeight / 2 times as large as it is in the clip, and a
-- rider's HipHeight is the height of the animal: 17 times on an 8x hippo. It does with some
-- characters and not with others, so how much it really is (`stretch`) is measured on the
-- rider's own hips, all the time, and those clips weigh that much less.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Animals = require(Shared:WaitForChild("Animals"))
local Hips = require(Shared:WaitForChild("Util"):WaitForChild("Hips"))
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
local CLEAR = 1 -- seconds a clip still gets to load after the ride
local STEP_DOWN = 0.6 -- seconds to see to it that a passenger got off
local BOB_REACH = 150 -- studs from the camera; further off nobody sees it
local BOB_OFF = 0.015 -- of a stride out of step before it is put right
local LEAST = 0.001 -- Roblox leaves out a track that weighs less
local FAINT = 0.0001 -- so this is nothing at all, but the track plays on
local FULL, ROOM = 0.9, 0.75 -- what the small clips may weigh together: over FULL it takes the big ones, under ROOM the small ones again
local SEEN = 0.002 -- studs the hips have to be moved to measure `stretch` by it
local SETTLED = 0.6 -- seconds after getting on; until then other clips still fade out
local LEARN = 0.1 -- of what it measures, each frame
local SURE = 0.05 -- studs the clips move the hips, at least, to learn that fast
local NEAR = 1 -- studs over where it stands that still count as on the ground
local TAKE_OFF = 0.3 -- seconds in which a jump is only on its way up, however near the ground is
local RISING = 2 -- studs/s
local STILL, STILL_FOR = 0.5, 0.25 -- neither up nor down (studs/s) for so long (s): it stands on something
local ACTIONS_OFF = { Enum.HumanoidStateType.FallingDown, Enum.HumanoidStateType.Ragdoll, Enum.HumanoidStateType.Climbing, Enum.HumanoidStateType.Seated }

-- The priorities of the clips on other players, over the Action and Action2 of what they send.
local OVER = { sit = Enum.AnimationPriority.Action3, moves = Enum.AnimationPriority.Action4 }

type Tracks = { over: boolean, sit: AnimationTrack?, wider: AnimationTrack?, lift: AnimationTrack?, moves: { [number]: AnimationTrack }, reach: Rules.Reach } -- moves: as in Rules.MOVES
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
	began: number,
	tracks: Tracks,
	jumped: number?, -- when it jumped, until it is down again
	still: number, -- seconds it has gone neither up nor down
	mayJump: boolean,
	states: RBXScriptConnection?,
}

local current: Ride? = nil
local others: { [Player]: Ride } = {} -- the other players on an animal nearby; nothing of it steers
local mounts: { [Player]: Model } = {} -- what each rider was last seen on
local lastSeats: { [Player]: { model: Model, place: number, size: number, seat: Rules.Seat? } } = {}
local seen: { [Player]: Model } = {} -- who was on an animal last time, and their character
local asking = false
local lastStretch: number? = nil -- of the rides before, as a share of HipHeight / 2 over 1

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

Riding.riddenBy = riddenBy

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

-- How the back moves in `gait`, `at` seconds into its clip of `length` seconds. For each of
-- Rules.MOVES: how heavy it weighs, how fast it plays and where in its one-second loop it
-- is; and how heavy Mount_Lift weighs.
export type Move = { weight: number, speed: number, at: number }
function Riding.moves(seat: Rules.Seat, gait: string?, rate: number, at: number, length: number, stretch: number, reach: Rules.Reach): ({ Move }, number)
	local bob = if gait then seat.bob[gait] else nil
	local moves: { Move } = {}
	if not bob or length <= 0 then
		for i in Rules.MOVES do
			moves[i] = { weight = 0, speed = 1, at = 0 }
		end
		return moves, 0
	end
	local grown = seat.scale / stretch
	for i, move in Rules.MOVES do
		local wave = bob.waves[i]
		local times, much, phase = wave[1], wave[2], wave[3]
		moves[i] = {
			weight = math.min(1, much * (if move.studs then grown / reach.bob else 1 / reach.tilt)),
			speed = times * rate / length,
			at = (times * at / length + phase) % 1,
		}
	end
	return moves, math.min(1, bob.up * grown / reach.bob)
end

-- Which size of clips to take: the small ones unless some gait is too much for them.
function Riding.reach(seat: Rules.Seat, stretch: number, now: Rules.Reach?): Rules.Reach
	local most = 0
	for gait in seat.bob do
		local moves, all = Riding.moves(seat, gait, 1, 0, 1, stretch, Rules.SMALL)
		for _, move in moves do
			all += move.weight
		end
		most = math.max(most, all)
	end
	return if most > (if now == Rules.BIG then ROOM else FULL) then Rules.BIG else Rules.SMALL
end

-- A better `stretch`, from where the hips are now (studs over where they rest) and where the
-- clips would have them without it.
function Riding.learn(stretch: number, hips: number, clips: number): number
	if math.abs(hips) < SEEN or math.abs(clips) < 0.0001 then
		return stretch
	end
	local seen = hips / clips
	-- Trembling looks like a lot of stretch when the clips hardly move them: then only slowly up.
	local trust = LEARN * (if seen > stretch then math.min(1, math.abs(clips) / SURE) else 1)
	return if seen > 0.5 and seen < 200 then stretch + (seen - stretch) * trust else stretch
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
local function load(humanoid: Humanoid, name: string, priority: Enum.AnimationPriority?): AnimationTrack?
	local track = AnimationLibrary.loadClip(humanoid, name)
	if track and priority then
		track.Priority = priority
	end
	return track
end

local function loadMoves(humanoid: Humanoid, tracks: Tracks, reach: Rules.Reach)
	local priority = if tracks.over then OVER.moves else nil
	tracks.reach, tracks.moves = reach, {}
	tracks.lift = load(humanoid, Rules.LIFT .. reach.suffix, priority)
	for i, move in Rules.MOVES do
		tracks.moves[i] = load(humanoid, move.clip .. reach.suffix, priority) :: any
	end
	if tracks.lift then
		tracks.lift:Play(FADE, FAINT)
	end
	for _, track in tracks.moves do
		track:Play(FADE, FAINT)
	end
end

local function drop(track: AnimationTrack?)
	if track then
		track:Stop(FADE)
		task.delay(FADE + 0.1, function()
			track:Destroy()
		end)
	end
end

local function dropMoves(tracks: Tracks)
	drop(tracks.lift)
	for _, track in tracks.moves do
		drop(track)
	end
end

local function sit(humanoid: Humanoid, seat: Rules.Seat, stretch: number, over: boolean): Tracks
	local pose, wider, k = Rules.pose(seat)
	local priority = if over then OVER.sit else nil
	local tracks: Tracks = {
		over = over,
		sit = load(humanoid, pose, priority),
		wider = if wider then load(humanoid, wider, priority) else nil,
		moves = {},
		reach = Rules.SMALL,
	}
	if not tracks.sit then
		-- Not uploaded yet: the bull rider's seat will do.
		tracks.sit, tracks.wider = tracks.wider or load(humanoid, "Ride_Sit", priority), nil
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
	loadMoves(humanoid, tracks, Riding.reach(seat, stretch))
	return tracks
end

local function measureStretch(r: Ride)
	local bob, again, lift, hips = r.tracks.moves[1], r.tracks.moves[2], r.tracks.lift, Hips.up(r.character)
	if not bob or not again or not lift or not hips or bob.Length <= 0 or again.Length <= 0 then
		return
	end
	local wave = math.sin(2 * math.pi * bob.TimePosition / bob.Length)
	-- Near the middle of its swing the smallest delay would say anything.
	if math.abs(wave) > 0.7 and os.clock() - r.began > SETTLED then
		local wave2 = math.sin(2 * math.pi * again.TimePosition / again.Length)
		local function heavy(track: AnimationTrack): number
			return if track.WeightCurrent < LEAST then 0 else track.WeightCurrent
		end
		r.stretch = Riding.learn(r.stretch, hips, r.tracks.reach.bob * (heavy(bob) * wave + heavy(again) * wave2 + heavy(lift)))
		r.stretch = math.clamp(r.stretch, 0.8, math.max(1, r.humanoid.HipHeight / 2) * 1.3)
		if r == current then
			lastStretch = (r.stretch - 1) / math.max(0.01, r.humanoid.HipHeight / 2 - 1)
		end
	end
end

-- The nearest to `weight` that Roblox plays as it is.
function Riding.playable(weight: number): number
	return if weight < LEAST / 2 then FAINT else math.max(LEAST * 1.1, weight)
end

local function weigh(track: AnimationTrack?, weight: number)
	weight = Riding.playable(weight)
	if track and math.abs(track.WeightTarget - weight) > 0.03 * weight then
		track:AdjustWeight(weight, FADE)
	end
end

-- What to start from on the first ride: 1 for HipHeight / 2, 0 for no stretch. Seen in a
-- playtest: characters with the newer joints aren't stretched.
local function first(character: Model): number
	local lower = character:FindFirstChild("LowerTorso")
	local joint = lower and lower:FindFirstChild("Root")
	return if joint and joint:IsA("AnimationConstraint") then 0 else 1
end

-- Whether it is one of the clips of this file, in either size.
local function ours(track: AnimationTrack): boolean
	local id = track.Animation and track.Animation.AnimationId
	if not id then
		return false
	end
	for _, name in Rules.SEATS do
		if id == AnimationLibrary.contentId(name) then
			return true
		end
	end
	for _, reach in { Rules.SMALL, Rules.BIG } do
		if id == AnimationLibrary.contentId(Rules.LIFT .. reach.suffix) then
			return true
		end
		for _, move in Rules.MOVES do
			if id == AnimationLibrary.contentId(move.clip .. reach.suffix) then
				return true
			end
		end
	end
	return false
end

-- Those of ours that have not loaded; what else plays on a character stays, like Roblox's own face.
function Riding.failed(tracks: { AnimationTrack }): { AnimationTrack }
	local failed: { AnimationTrack } = {}
	for _, track in tracks do
		if track.Length <= 0 and ours(track) then
			table.insert(failed, track)
		end
	end
	return failed
end

-- After a ride: a clip of ours that couldn't be loaded doesn't stop with the others. They
-- would pile up until Roblox plays no more on that character (64 tracks).
local function clearFailed(character: Model)
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local animator = humanoid and humanoid:FindFirstChildOfClass("Animator")
	local failed = Riding.failed(if animator then animator:GetPlayingAnimationTracks() else {})
	task.delay(CLEAR, function()
		for _, track in failed do
			if track.Length <= 0 then -- not one that was only just loading
				track:Stop(0)
				track:Destroy()
			end
		end
	end)
end

-- Somebody on an animal, with the clips on them. `over`: on another player.
local function mount(player: Player, model: Model, character: Model, place: number, over: boolean): Ride?
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local root = character:FindFirstChild("HumanoidRootPart")
	local seat = seatAt(player, model, place)
	if not humanoid or (over and not humanoid:FindFirstChildOfClass("Animator")) or not root or not root:IsA("BasePart") or not seat then
		return nil
	end
	local much = if over then first(character) else lastStretch or first(character)
	local stretch = math.max(1, 1 + much * (humanoid.HipHeight / 2 - 1))
	return {
		model = model,
		character = character,
		humanoid = humanoid,
		root = root,
		place = place,
		yaw = yawOf(model:GetPivot()),
		pace = 0,
		turn = math.max(SLOWEST_TURN, Animals.turnRate(Animals.sizeOf(model)) * TURN),
		stretch = stretch,
		began = os.clock(),
		tracks = sit(humanoid, seat, stretch, over),
		still = 0,
		mayJump = true,
	}
end

local function dropAll(tracks: Tracks)
	drop(tracks.sit)
	drop(tracks.wider)
	dropMoves(tracks)
end

-- What else another player does up there, like holding a feed bag, stays over the seat.
local function raise(r: Ride)
	local animator = r.humanoid:FindFirstChildOfClass("Animator")
	for _, track in if animator then animator:GetPlayingAnimationTracks() else {} do
		if track.Priority == OVER.sit and not ours(track) then
			track.Priority = OVER.moves
		end
	end
end

-- The clips of one rider or passenger, in step with the back under them.
local function bob(r: Ride, seat: Rules.Seat)
	measureStretch(r)
	local reach = Riding.reach(seat, r.stretch, r.tracks.reach)
	if reach ~= r.tracks.reach then
		dropMoves(r.tracks)
		loadMoves(r.humanoid, r.tracks, reach)
		r.began = os.clock() -- the old ones still fade out
	end
	local gait, stride = AnimalAnimator.playing(r.model)
	if gait and gait == Rules.STILL[tostring(r.model:GetAttribute("Species"))] then
		gait = "Idle"
	end
	local moves, up = Riding.moves(seat, gait, if stride then stride.Speed else 0, if stride then stride.TimePosition else 0, if stride then stride.Length else 0, r.stretch, reach)
	weigh(r.tracks.lift, up)
	for i, track in r.tracks.moves do
		local move = moves[i]
		weigh(track, move.weight)
		if math.abs(track.Speed - move.speed) > 0.01 * math.abs(move.speed) then
			track:AdjustSpeed(move.speed)
		end
		local length = track.Length
		if move.weight > 0 and length > 0 then
			local off = (move.at - track.TimePosition / length + 0.5) % 1 - 0.5
			if math.abs(off) > BOB_OFF then
				track.TimePosition = move.at * length
			end
		end
	end
end

local function bobAll()
	local camera = workspace.CurrentCamera
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local model, place = seatedOn(player)
		if model then
			seen[player] = character
		elseif seen[player] then
			clearFailed(seen[player])
			seen[player] = nil
		end
		local near = character ~= nil and model ~= nil and camera ~= nil and (model:GetPivot().Position - camera.CFrame.Position).Magnitude <= BOB_REACH
		local r = if player == Players.LocalPlayer then current else others[player]
		if player ~= Players.LocalPlayer then
			if r and (not near or r.model ~= model or r.character ~= character or r.place ~= place) then
				dropAll(r.tracks)
				clearFailed(r.character)
				others[player], r = nil, nil
			end
			if not r and near then
				r = mount(player, model :: Model, character :: Model, place, true)
				others[player] = r :: any
			end
			if r then
				raise(r)
			end
		elseif r and r.character ~= character then
			r = nil
		end
		local seat = if r and near then seatAt(player, model :: Model, place) else nil
		if r and seat then
			bob(r, seat)
		end
	end
end

-------------------------------------------------------------------------------
-- Getting on and off
-------------------------------------------------------------------------------
-- The server puts a passenger who gets off beside the animal, but until their body is their
-- own again it may be back where it was a moment later. So their own client does it as well.
local function stepDown(character: Model, root: BasePart, spot: CFrame)
	local from, began = root.Position, os.clock()
	local conn: RBXScriptConnection
	conn = RunService.Heartbeat:Connect(function()
		if os.clock() - began > STEP_DOWN or not root.Parent then
			conn:Disconnect()
		elseif Riding.still(from, root.Position, spot.Position) then
			character:PivotTo(spot)
			root.AssemblyLinearVelocity = Vector3.zero
		end
	end)
end

-- Whether somebody at `at` is still where they came from, and not at the spot they go to.
function Riding.still(from: Vector3, at: Vector3, spot: Vector3): boolean
	local flat = Vector3.new(1, 0, 1)
	return ((at - from) * flat).Magnitude < ((at - spot) * flat).Magnitude
end

local function finish()
	local r = current
	if not r then
		return
	end
	current = nil
	local spot = Players.LocalPlayer:GetAttribute(Rules.SPOT)
	if r.place > 0 and spot and r.root.Parent then
		stepDown(r.character, r.root, spot :: CFrame)
	end
	if r.align then
		r.align:Destroy()
	end
	if r.hold then
		r.hold:Destroy()
	end
	if r.states then
		r.states:Disconnect()
	end
	if not r.mayJump and r.humanoid.Parent then
		r.humanoid:SetStateEnabled(Enum.HumanoidStateType.Jumping, true)
	end
	dropAll(r.tracks)
	if r.place == 0 and r.humanoid.Parent then
		r.humanoid.AutoRotate = true
		for _, state in ACTIONS_OFF do
			r.humanoid:SetStateEnabled(state, true)
		end
	end
end

local function begin(player: Player, model: Model, character: Model, place: number)
	local ride = mount(player, model, character, place, false)
	if not ride then
		return
	end
	local humanoid, root = ride.humanoid, ride.root
	Flight.setEnabled(false)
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
	ride.states = humanoid.StateChanged:Connect(function(_, state)
		if state == Enum.HumanoidStateType.Jumping then
			ride.jumped = os.clock()
		end
	end)
	for _, state in ACTIONS_OFF do
		humanoid:SetStateEnabled(state, false) -- none of them fits somebody on a horse
	end
end

-- Whether it stands on the ground. `jumpedFor`: seconds since it jumped, nil once it was down
-- again; `gap`: studs over where it stands, nil: nothing under it; `rise`: studs/s upwards.
function Riding.isDown(jumpedFor: number?, gap: number?, rise: number, still: number): boolean
	if still > STILL_FOR then
		return true -- on an edge, with nothing right under its middle
	end
	return gap ~= nil and gap < NEAR and (jumpedFor == nil or jumpedFor > TAKE_OFF or rise < RISING)
end

local function gapUnder(r: Ride): number?
	local ignore: { Instance } = { workspace:FindFirstChild("FarmAnimals") :: any }
	for _, other in Players:GetPlayers() do
		if other.Character then
			table.insert(ignore, other.Character)
		end
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true
	params.IgnoreWater = true
	local stands = r.humanoid.HipHeight + r.root.Size.Y / 2
	local hit = workspace:Raycast(r.root.Position, Vector3.new(0, -(stands + NEAR), 0), params)
	return if hit then r.root.Position.Y - hit.Position.Y - stands else nil
end

-- One jump at a time. Roblox takes a Humanoid for standing when there is ground within reach of
-- its HipHeight, and a rider's is as high as the animal: they could jump again in mid-air.
-- This comes after Roblox's controls, so it goes for keys, the touch button and gamepads.
local function oneJump(r: Ride, dt: number)
	local rise = r.root.AssemblyLinearVelocity.Y
	r.still = if math.abs(rise) < STILL then r.still + dt else 0
	local down = Riding.isDown(if r.jumped then os.clock() - r.jumped else nil, gapUnder(r), rise, r.still)
	if down then
		r.jumped = nil
	else
		r.humanoid.Jump = false
	end
	-- Also for a jump that Roblox makes by itself (over a step, on phones). Not while the one
	-- jump it may make has yet to push it off.
	if down ~= r.mayJump and (down or r.humanoid:GetState() ~= Enum.HumanoidStateType.Jumping) then
		r.mayJump = down
		r.humanoid:SetStateEnabled(Enum.HumanoidStateType.Jumping, down)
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
		oneJump(r, dt)
	end)
	player:GetAttributeChangedSignal(Rules.FACING):Connect(function()
		local facing = player:GetAttribute(Rules.FACING) :: Vector2?
		if current and current.place == 0 and facing then
			current.yaw, current.pace = facing.X, 0
		end
	end)
	RunService.Heartbeat:Connect(bobAll)
	Players.PlayerRemoving:Connect(function(who)
		mounts[who] = nil
		seen[who] = nil
		lastSeats[who] = nil
		others[who] = nil
	end)
end

return Riding
