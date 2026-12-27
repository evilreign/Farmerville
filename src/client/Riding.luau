--!strict
-- The rider's side of riding an animal; the server puts them on it and takes them off
-- (RideService).
--   Riding.start(player, taken)   once; taken(): something else has the controls now
--   Riding.animal() -> Model?     the one you are on
--   Riding.getOn(model) -> boolean / Riding.getOff()   ask the server, and wait for it
--
-- Steering: the same keys, thumbstick or gamepad as walking say where to go. An animal can't
-- turn on the spot as a player does, so it swings round at its own rate and goes where its
-- nose points, slower while that is far off. The Humanoid still does the moving.
--
-- The rider sits in the Mount clips (assets/animation/mount_r15.py): narrow and wide backs
-- mixed for this one, and Mount_Bob goes up and down with the animal's own gait. Those play on
-- your own character, and Roblox shows them to everyone; other players' animals aren't at the
-- same point of their stride here as there, so `bobAll` puts every rider in step.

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
local NARROW, WIDE = 0.7, 1.5 -- studs, half a back: all Mount_Sit and all Mount_Wide
local FADE = 0.25
local BOB_REACH = 150 -- studs from the camera; further off nobody sees it
local BOB_OFF = 0.04 -- of a stride out of step before it is put right
local ACTIONS_OFF = { Enum.HumanoidStateType.FallingDown, Enum.HumanoidStateType.Ragdoll, Enum.HumanoidStateType.Climbing, Enum.HumanoidStateType.Seated }

type Tracks = { sit: AnimationTrack?, wide: AnimationTrack?, bob: AnimationTrack? }
type Ride = {
	model: Model,
	character: Model,
	humanoid: Humanoid,
	root: BasePart,
	align: AlignOrientation,
	hold: Attachment,
	yaw: number, -- where its nose points
	pace: number, -- 0 to 1 of full speed
	turn: number, -- radians/s
	tracks: Tracks,
}

local current: Ride? = nil
local mounts: { [Player]: Model } = {} -- what each rider was last seen on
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

-- How much of Mount_Wide a back this wide takes.
function Riding.width(half: number): number
	return math.clamp((half - NARROW) / (WIDE - NARROW), 0, 1)
end

-- How the back moves in `gait`, for Mount_Bob: how heavy it weighs, how fast it plays, and
-- where in its one-second loop it is `at` seconds into a gait clip of `length` seconds.
function Riding.bob(seat: Rules.Seat, gait: string?, rate: number, at: number, length: number): (number, number, number)
	local bob = if gait then seat.bob[gait] else nil
	if not bob or length <= 0 then
		return 0, 1, 0
	end
	return math.min(1, bob.studs * seat.scale / Rules.BOB), bob.times * rate / length, (bob.times * at / length + bob.phase) % 1
end

function Riding.animal(): Model?
	return current and current.model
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
	if model and not asking then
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
local function sit(humanoid: Humanoid, half: number): Tracks
	local k = Riding.width(half)
	local tracks: Tracks = { sit = AnimationLibrary.loadClip(humanoid, "Mount_Sit"), wide = AnimationLibrary.loadClip(humanoid, "Mount_Wide"), bob = AnimationLibrary.loadClip(humanoid, "Mount_Bob") }
	if not tracks.sit or not tracks.wide then
		-- Not uploaded yet: the bull rider's seat will do.
		tracks.sit, tracks.wide = tracks.sit or AnimationLibrary.loadClip(humanoid, "Ride_Sit"), nil
		k = 0
	end
	-- Never quite nothing: Roblox may drop a track without any weight.
	if tracks.sit then
		tracks.sit:Play(FADE, math.max(0.001, 1 - k))
	end
	if tracks.wide then
		tracks.wide:Play(FADE, math.max(0.001, k))
	end
	if tracks.bob then
		tracks.bob:Play(FADE, 0.001)
	end
	return tracks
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
		local character, model = player.Character, riddenBy(player)
		local mine = if current and current.character == character then current else nil
		if not character or not model or not camera or (model:GetPivot().Position - camera.CFrame.Position).Magnitude > BOB_REACH then
			continue
		end
		local seat = Rules.seat(model)
		local track = if mine then mine.tracks.bob else bobOf(character)
		if not seat or not track then
			continue
		end
		local gait, stride = AnimalAnimator.playing(model)
		local weight, speed, at = Riding.bob(seat, gait, if stride then stride.Speed else 0, if stride then stride.TimePosition else 0, if stride then stride.Length else 0)
		if mine and math.abs(track.WeightTarget - math.max(0.001, weight)) > 0.01 then
			track:AdjustWeight(math.max(0.001, weight), FADE)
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
	r.align:Destroy()
	r.hold:Destroy()
	for _, track in { r.tracks.sit, r.tracks.wide, r.tracks.bob } :: { any } do
		track:Stop(FADE)
		task.delay(FADE + 0.1, function()
			track:Destroy()
		end)
	end
	if r.humanoid.Parent then
		r.humanoid.AutoRotate = true
		for _, state in ACTIONS_OFF do
			r.humanoid:SetStateEnabled(state, true)
		end
	end
end

local function begin(model: Model, character: Model)
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local root = character:FindFirstChild("HumanoidRootPart")
	local seat = Rules.seat(model)
	if not humanoid or not root or not root:IsA("BasePart") or not seat then
		return
	end
	Flight.setEnabled(false)
	local hold = Instance.new("Attachment")
	hold.Name = "RideHeading"
	hold.Parent = root
	local yaw = yawOf(model:GetPivot())
	local align = Instance.new("AlignOrientation")
	align.Name = "RideHeading"
	align.Mode = Enum.OrientationAlignmentMode.OneAttachment
	align.Attachment0 = hold
	align.RigidityEnabled = true -- steer() has already made it a smooth turn
	align.CFrame = CFrame.Angles(0, yaw, 0)
	align.Parent = root
	humanoid.AutoRotate = false
	for _, state in ACTIONS_OFF do
		humanoid:SetStateEnabled(state, false) -- none of them fits somebody on a horse
	end
	current = {
		model = model,
		character = character,
		humanoid = humanoid,
		root = root,
		align = align,
		hold = hold,
		yaw = yaw,
		pace = 0,
		turn = math.max(SLOWEST_TURN, Animals.turnRate(Animals.sizeOf(model)) * TURN),
		tracks = sit(humanoid, seat.half),
	}
end

function Riding.start(player: Player, taken: () -> boolean)
	local function look()
		local model, character = riddenBy(player), player.Character
		local r = current
		if r and (r.model ~= model or r.character ~= character or not r.root.Parent) then
			finish()
			r = nil
		end
		if not r and model and character then
			begin(model, character)
		end
	end

	-- Right after KeepWalking, which comes right after Roblox's controls: the last one to
	-- say where to go this frame.
	RunService:BindToRenderStep("FV_Riding", Enum.RenderPriority.Input.Value + 2, function(dt)
		look()
		local r = current
		if not r then
			return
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
	end)
end

return Riding
