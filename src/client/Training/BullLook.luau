--!strict
-- The three mechanical bulls in the yard, on this player's screen only: everyone
-- sees them in the look of the tier they own themselves.
--
--   BullLook.apply(tier, animate)   returns at once; the change takes about 4 seconds
--   BullLook.rig(station) -> rig    the bull at a sign-up spot (BullRig)
--   BullLook.setMine(station?)      the one this player is riding; BullGame runs it
--
-- It also keeps the bulls alive when nobody rides (looking about, steaming), and
-- when somebody else does, makes the bull buck under them: the server puts the
-- ride's seed and start time on the station part, and the same rules
-- (Shared/Training/BullRide) say when it bucks. How fast it goes is there too (RidePace),
-- and how each buck went (RideMarks), which shows with the rider's arrows over them (WatchArrows).

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local AnimalNav = require(Shared.AnimalNav)
local BullRide = require(Shared.Training.BullRide)
local Config = require(Shared.Training.Config)
local Layout = require(Shared.Config.TrainingLayout)

local AnimationLibrary = require(script.Parent.Parent.Chase.AnimationLibrary)
local BullRig = require(script.Parent.BullRig)
local Session = require(script.Parent.Session)
local WatchArrows = require(script.Parent.WatchArrows)

local BullLook = {}

local AWAKE = 220 -- studs from the camera; further away they stand still
local SEE = 60 -- closer than this to the yard you get the camera shot of a change
-- Seconds that somebody else's ride is shown behind what the server last said, so that how a press
-- went has mostly got here by the time its arrow is in the loop.
local LAG = 0.2
local SETTLE = 6 -- how fast a jump in where the ride should be dies away
local SNORT_EVERY = NumberRange.new(5, 11)

local player = Players.LocalPlayer
local rng = Random.new()

type Guest = { userId: number, began: number, seed: number, show: BullRig.Show, character: Model?, mounted: BullRig.Mounted?, arrows: WatchArrows.Ride?, fell: boolean, nextLook: number, pos: number?, told: number, pace: number, slide: number }

local rigs: { BullRig.Rig } = {}
local guests: { [number]: Guest } = {}
local awake: { [number]: boolean } = {}
local nextSnort: { [number]: number } = {}
local mine: number? = nil
local shownTier = 0
local shot = 0

local function grounded(cf: CFrame): CFrame
	return cf + Vector3.new(0, AnimalNav.ground(cf.X, cf.Z, 0) - cf.Y, 0)
end

local function station(index: number): BasePart?
	for _, part in CollectionService:GetTagged("FV_TrainingStation") do
		if part:IsA("BasePart") and part:GetAttribute("Kind") == "strength" and part:GetAttribute("Station") == index then
			return part
		end
	end
	return nil
end

function BullLook.rig(index: number): BullRig.Rig
	return rigs[index]
end

function BullLook.setMine(index: number?)
	mine = index
end

-------------------------------------------------------------------------------
-- Somebody else riding
-------------------------------------------------------------------------------
local function dropArrows(guest: Guest)
	if guest.arrows then
		guest.arrows.destroy()
		guest.arrows = nil
	end
end

local function drop(index: number)
	local guest = guests[index]
	guests[index] = nil
	if guest then
		dropArrows(guest)
	end
	if guest and guest.mounted then
		guest.mounted.release()
	end
end

-- Their own screen plays the fall and moves them; let go of them when it does.
local function hasFallen(character: Model): boolean
	local animator = character:FindFirstChildWhichIsA("Animator", true)
	local id = AnimationLibrary.contentId("Ride_Fall")
	if animator and id then
		for _, track in animator:GetPlayingAnimationTracks() do
			if track.Animation and track.Animation.AnimationId == id then
				return true
			end
		end
	end
	return false
end

local function follow(index: number, rig: BullRig.Rig, dt: number)
	local part = station(index)
	local userId = part and part:GetAttribute("Rider")
	local began = part and part:GetAttribute("RideBegan")
	local guest = guests[index]
	if type(userId) ~= "number" or type(began) ~= "number" or userId == player.UserId or mine == index then
		if guest then
			drop(index)
		end
		return
	end
	local seed = (part :: BasePart):GetAttribute("RideSeed")
	if guest and guest.userId == userId and guest.seed == seed then
		guest.began = began -- later than it was, if they paused
	end
	if not guest or guest.userId ~= userId or guest.began ~= began then
		if guest then
			drop(index)
		end
		local tier = (part :: BasePart):GetAttribute("RideTier")
		local again = (part :: BasePart):GetAttribute("RideAgain") == true -- straight on from their last one
		if type(seed) ~= "number" or type(tier) ~= "number" or not BullRide.TIERS[tier] then
			return
		end
		local new: Guest = { userId = userId, began = began, seed = seed, show = BullRig.newShow(BullRide.new(seed, tier, again)), character = nil, mounted = nil, arrows = nil, fell = false, nextLook = 0, pos = nil, told = began, pace = 1, slide = 0 }
		guest = new
		guests[index] = new
	end
	local them = Players:GetPlayerByUserId(userId)
	local character = them and them.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not character or not root or not root:IsA("BasePart") then
		drop(index)
		return
	end
	if guest.fell then
		return
	end
	if not guest.mounted then
		guest.character = character
		guest.mounted = rig:mount(character)
	end
	if os.clock() >= guest.nextLook then
		guest.nextLook = os.clock() + 0.1
		if hasFallen(character) then
			guest.fell = true
			dropArrows(guest)
			rig:heat(0)
			rig:stop("Bull_Ride", 0.6)
			return
		end
	end
	local now = math.min(Workspace:GetServerTimeNow() - LAG, tonumber((part :: BasePart):GetAttribute("RidePaused")) or math.huge)
	local pace = tonumber((part :: BasePart):GetAttribute("RidePace")) or 1
	guest.show.sim.pace = pace
	rig:heat(pace - 1)
	-- Word of another speed or of a delay moves it a little: the arrows glide there.
	local due = (now - began - Config.COUNTDOWN) / Config.TICK * pace
	local before = guest.pos
	if before and (guest.told ~= began or guest.pace ~= pace) then
		guest.slide = before + dt / Config.TICK * guest.pace - due
	end
	guest.told, guest.pace = began, pace
	guest.slide *= math.exp(-SETTLE * dt)
	local pos = due + guest.slide
	guest.pos = pos
	rig:follow(guest.show, pos)
	root.CFrame = rig:saddle(character)

	-- Not while you ride yourself: you have your own to look at.
	local camera = Workspace.CurrentCamera
	if mine or not camera or (camera.CFrame.Position - rig.pad.Position).Magnitude > WatchArrows.SEE then
		dropArrows(guest)
		return
	end
	local arrows = guest.arrows
	if not arrows then
		arrows = WatchArrows.ride(rig.pad)
		guest.arrows = arrows
	end
	local marks = (part :: BasePart):GetAttribute("RideMarks")
	;(arrows :: WatchArrows.Ride).show(guest.show.sim, pos, if type(marks) == "string" then marks else "", tonumber((part :: BasePart):GetAttribute("RideStreak")) or 0)
end

-------------------------------------------------------------------------------
-- Every frame
-------------------------------------------------------------------------------
local function update(dt: number)
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	local now = os.clock()
	for index, rig in rigs do
		local near = (camera.CFrame.Position - rig.pad.Position).Magnitude < AWAKE
		if near ~= awake[index] then
			awake[index] = near
			for _, name in { "Bull_Idle", "Bull_Eyes", "Bull_Wings", "Bull_Orbit" } do
				if near then
					rig:play(name, 0.3)
				else
					rig:stop(name)
				end
			end
		end
		if not near then
			if guests[index] then
				drop(index)
			end
			continue
		end
		follow(index, rig, dt)
		if now >= (nextSnort[index] or 0) then
			if nextSnort[index] and now > rig.busyUntil and not rig.rider then
				rig:snort()
			end
			nextSnort[index] = now + rng:NextNumber(SNORT_EVERY.Min, SNORT_EVERY.Max)
		end
	end
end

-- The ground may only have streamed in after the bulls were built.
local function settle()
	while true do
		task.wait(4)
		local camera = Workspace.CurrentCamera
		for index, rig in rigs do
			if camera and not rig.rider and os.clock() > rig.busyUntil and (camera.CFrame.Position - rig.pad.Position).Magnitude < AWAKE * 2 then
				local pad = grounded(Layout.BULLS[index].pad)
				if math.abs(pad.Y - rig.pad.Y) > 0.05 then
					rig:moveTo(pad)
				end
			end
		end
	end
end

-------------------------------------------------------------------------------
-- The look
-------------------------------------------------------------------------------
-- A slow swing round the nearest bull while it changes.
local function filmChange()
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local camera = Workspace.CurrentCamera
	if not camera or not root or not root:IsA("BasePart") or camera.CameraType == Enum.CameraType.Scriptable then
		return
	end
	local best: BullRig.Rig? = nil
	local bestAway = SEE
	for _, rig in rigs do
		local away = (rig.pad.Position - (root :: BasePart).Position).Magnitude
		if away < bestAway then
			best, bestAway = rig, away
		end
	end
	if not best then
		return
	end
	local pad = (best :: BullRig.Rig).pad
	shot += 1
	local this = shot
	camera.CameraType = Enum.CameraType.Scriptable
	local clock = 0
	local connection: RBXScriptConnection
	connection = RunService.RenderStepped:Connect(function(dt)
		clock += dt
		if Session.active > 0 or shot ~= this then
			connection:Disconnect() -- a ride has the camera now, and gives it back itself
			return
		end
		if clock >= BullRig.CHANGE_SECONDS then
			connection:Disconnect()
			camera.CameraType = Enum.CameraType.Custom
			return
		end
		local t = clock / BullRig.CHANGE_SECONDS
		local angle = math.rad(42 - 58 * t)
		local reach = 15.5 - 3.5 * t
		local eye = pad * Vector3.new(math.sin(angle) * reach, 6.6 - 2.4 * t, -math.cos(angle) * reach)
		local goal = CFrame.lookAt(eye, pad * Vector3.new(0, 4, -0.8))
		camera.CFrame = camera.CFrame:Lerp(goal, 1 - math.exp(-7 * dt))
		camera.Focus = CFrame.new(pad.Position)
	end)
end

function BullLook.apply(tier: number, animate: boolean)
	if #rigs == 0 then
		for index, bull in Layout.BULLS do
			rigs[index] = BullRig.new(grounded(bull.pad), tier)
		end
		RunService:BindToRenderStep("FV_Bulls", Enum.RenderPriority.Character.Value + 1, update)
		task.spawn(settle)
	elseif tier ~= shownTier then
		for _, rig in rigs do
			if animate then
				rig:change(tier)
			else
				rig:setLook(tier)
			end
		end
		if animate then
			filmChange()
		end
	end
	shownTier = tier
end

return BullLook
