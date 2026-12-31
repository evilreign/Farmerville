--!strict
-- One mechanical bull on this player's screen: joints, clips, eyes and steam.
--
-- The moving parts are welded to twelve small invisible parts joined by Motor6Ds,
-- which the clips in Shared/Clips/Bull.luau move through a normal Animator. That
-- is why a bull can change its look without stopping: only what is welded on changes.
--
--   BullRig.new(pad, tier) -> rig        pad = the middle of its mat, on the ground
--   rig:setLook(tier)                    swaps the model at once
--   rig:change(tier)                     the show for an upgrade; returns at once
--   rig:play(clip, fade?, speed?, weight?) / rig:stop(clip, fade?)
--   rig:snort()                          an angry breath of steam
--   rig:sound(name, volume, pitch?)      one of the bull's own sounds, from its head
--   rig:mount(character) -> release      hat on, bull knows it has a rider
--   rig:saddle(character) -> CFrame      where the rider's root goes this frame
--   rig:heat(bonus)                      flames while the rider is on a hot streak: BullRide's bonus
--   rig:follow(show, pos, onBuck?, onHit?, onMove?, onPlay?)   plays a ride's bucks, moves and spins as they come, and
--                                        snorts before each of its moves
--   BullRig.moveClip("Bull"|"Ride", move) -> name      the clip of one of BullRide's moves
--   rig:moveSpeed(sim, move) -> number      how fast that clip has to go now for its bucks to land on time

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local BullModels = require(Shared.Training.BullModels)
local BullRide = require(Shared.Training.BullRide)
local Config = require(Shared.Training.Config)
local ClipBuilder = require(Shared.Chase.ClipBuilder)
local SoundIds = require(Shared.Chase.SoundIds)
local Hips = require(Shared.Util.Hips)

local AnimationLibrary = require(script.Parent.Parent.Chase.AnimationLibrary)
local SoundMix = require(script.Parent.Parent.SoundMix)
local Motion = require(script.Parent.Motion)
local Streak = require(script.Parent.Streak)

local BullRig = {}
BullRig.__index = BullRig

-- The same joints as JOINTS in assets/blender/bull.py and BULL in assets/animation/bull_rig.py.
local JOINTS = {
	{ "BullTurn", "HumanoidRootPart", Vector3.new(0, 0.5, 0) },
	{ "BullPiston", "BullTurn", Vector3.new(0, 0.5, 0) },
	{ "BullBody", "BullPiston", Vector3.new(0, 2.35, 0) },
	{ "BullTail", "BullBody", Vector3.new(0, 3.95, 2.72) },
	{ "BullHead", "BullBody", Vector3.new(0, 3.95, -2.05) },
	{ "BullJaw", "BullHead", Vector3.new(0, 3.78, -3.35) },
	{ "BullEyeL", "BullHead", Vector3.new(-0.47, 4.62, -3.8) },
	{ "BullEyeR", "BullHead", Vector3.new(0.47, 4.62, -3.8) },
	-- Only some of World 2's bulls have these.
	{ "BullWingL", "BullBody", Vector3.new(-0.95, 4.3, 1.45) },
	{ "BullWingR", "BullBody", Vector3.new(0.95, 4.3, 1.45) },
	{ "BullOrbit", "HumanoidRootPart", Vector3.new(0, 3.6, 0) },
	{ "BullHalo", "BullBody", Vector3.new(0, 6.6, 2.6) },
} :: { { any } }
local SEAT = Vector3.new(0, 4.62, 0.35)
local NOSTRILS = { Vector3.new(-0.27, 3.98, -5), Vector3.new(0.27, 3.98, -5) }
local STACK = Vector3.new(0.88, 6.25, -1) -- the right one; the other is its mirror image

BullRig.BUCK_HIT = 0.5 -- seconds into a buck clip that it lands
local MOVE_LEAD, MOVE_BEAT = 0.45, 0.5 -- seconds into a move's clip that its first buck lands, and a beat of it (LEAD and BEAT in bull_rig.py)
-- By the way BullRide's bull bucks: LEFT, RIGHT, UP, DOWN. The camera looks the bull in the face, so
-- left on the screen is the bull's own right.
local BUCK_CLIPS = { "Bull_BuckRight", "Bull_BuckLeft", "Bull_BuckUp", "Bull_BuckDown" }
BullRig.WHIP_CLIPS = { "Ride_WhipRight", "Ride_WhipLeft", "Ride_WhipUp", "Ride_WhipDown" }
local SNORT_STEAM = 0.5 -- seconds into Bull_Snort
local CHANGE = { cloud = 1.45, sink = 1.2, swap = 1.96, roar = 3.41 } -- seconds into Bull_Change
BullRig.CHANGE_SECONDS = 4.35
local HEARD = 110 -- studs
local SMALL_MOOS = { "BullMooShort", "BullMooShort2", "BullMooShort3", "BullMooShort4" } -- any of them, but not the same one twice running
local SMALL_MOO = { volume = 0.3, pitch = 1.2 } -- on every buck: soft, and about over by the next one
local STEP_SNORT = 0.5 -- seconds after a step is over
local PUFFS = 0.3 -- of the bucks come with a puff of steam
local rng = Random.new()

-- Which bucks of a ride have been shown so far.
-- playing: the move whose own clip is on, instead of a clip for each of its bucks.
export type Show = { sim: any, buck: number, step: number, move: number, playing: BullRide.Move?, track: AnimationTrack? }

export type Rig = typeof(setmetatable(
	{} :: {
		pad: CFrame,
		tier: number,
		model: Model, -- the joints
		look: Model, -- what you see
		fixed: { [BasePart]: CFrame }, -- the parts that don't move: mat and fence
		carriers: { [string]: BasePart },
		tracks: { [string]: AnimationTrack | false },
		sounds: { [string]: Sound },
		lastMoo: string?,
		nostrils: { ParticleEmitter },
		stacks: { ParticleEmitter },
		cloud: ParticleEmitter,
		sparks: ParticleEmitter,
		flames: { ParticleEmitter },
		hot: number, -- the bonus they show
		eyeLight: PointLight,
		solid: BasePart,
		rider: Model?,
		changing: number, -- counts up; a newer change stops an older one
		busyUntil: number,
	},
	BullRig
))

local function emitter(parent: Instance, texture: string, props: { [string]: any }): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Texture = "rbxasset://textures/particles/" .. texture
	e.Enabled = false
	for k, v in props do
		(e :: any)[k] = v
	end
	e.Parent = parent
	return e
end

local function ghost(name: string, size: Vector3): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Size = size
	part.Transparency = 1
	part.CanCollide, part.CanQuery, part.CanTouch = false, false, false
	part.CastShadow = false
	part.Massless = true
	return part
end

function BullRig.new(pad: CFrame, tier: number): Rig
	local model = Instance.new("Model")
	model.Name = "MechanicalBull"
	local root = ghost("HumanoidRootPart", Vector3.one)
	root.Anchored = true
	root.CFrame = pad
	root.Parent = model
	model.PrimaryPart = root
	local carriers: { [string]: BasePart } = { HumanoidRootPart = root }
	local places: { [string]: Vector3 } = { HumanoidRootPart = Vector3.zero }
	for _, joint in JOINTS do
		local name, parent, at = joint[1], joint[2], joint[3]
		local part = ghost(name, Vector3.one * 0.3)
		part.CFrame = pad * CFrame.new(at)
		part.Parent = model
		local motor = Instance.new("Motor6D")
		motor.Name = name
		motor.Part0, motor.Part1 = carriers[parent], part
		motor.C0 = CFrame.new(at - places[parent])
		motor.Parent = part
		carriers[name], places[name] = part, at
	end
	local controller = Instance.new("AnimationController")
	Instance.new("Animator").Parent = controller
	controller.Parent = model

	local headAt = places.BullHead
	local nostrils, stacks = {}, {}
	for _, at in NOSTRILS do
		local a = Instance.new("Attachment")
		a.CFrame = CFrame.lookAt(at - headAt, at - headAt + Vector3.new(at.X * 1.6, -0.45, -1))
		a.Parent = carriers.BullHead
		table.insert(nostrils, emitter(a, "smoke_main.dds", {
			EmissionDirection = Enum.NormalId.Front,
			Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.35), NumberSequenceKeypoint.new(0.4, 1.3), NumberSequenceKeypoint.new(1, 2.4) }),
			Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(0.5, 0.5), NumberSequenceKeypoint.new(1, 1) }),
			Lifetime = NumberRange.new(0.5, 0.95),
			Speed = NumberRange.new(9, 14),
			Drag = 3.5,
			Acceleration = Vector3.new(0, 5, 0),
			SpreadAngle = Vector2.new(9, 9),
			Rotation = NumberRange.new(0, 360),
			RotSpeed = NumberRange.new(-60, 60),
			Rate = 60,
			LightInfluence = 0.7,
		}))
	end
	for _ = 1, 2 do
		local a = Instance.new("Attachment") -- setLook puts it on top of its chimney
		a.Parent = carriers.BullBody
		table.insert(stacks, emitter(a, "smoke_main.dds", {
			Size = NumberSequence.new(0.5, 2),
			Transparency = NumberSequence.new(0.45, 1),
			Lifetime = NumberRange.new(0.9, 1.5),
			Speed = NumberRange.new(4, 6),
			Acceleration = Vector3.new(0, 2, 0),
			SpreadAngle = Vector2.new(8, 8),
			Rotation = NumberRange.new(0, 360),
			Rate = 7,
		}))
	end
	local middle = Instance.new("Attachment")
	middle.Position = Vector3.new(0, 2.6, 0)
	middle.Parent = root
	local cloud = emitter(middle, "smoke_main.dds", {
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 2.5), NumberSequenceKeypoint.new(0.3, 6.5), NumberSequenceKeypoint.new(1, 8.5) }),
		Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.1), NumberSequenceKeypoint.new(0.45, 0.2), NumberSequenceKeypoint.new(1, 1) }),
		Lifetime = NumberRange.new(0.8, 1.4),
		Speed = NumberRange.new(4, 11),
		Drag = 2,
		Acceleration = Vector3.new(0, 2, 0),
		SpreadAngle = Vector2.new(180, 180),
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-50, 50),
		Rate = 70,
		LightInfluence = 0.7,
	})
	local sparks = emitter(middle, "sparkles_main.dds", {
		Size = NumberSequence.new(0.9, 0),
		Lifetime = NumberRange.new(0.5, 1.2),
		Speed = NumberRange.new(14, 30),
		Acceleration = Vector3.new(0, -36, 0),
		SpreadAngle = Vector2.new(80, 80),
		LightEmission = 1,
		Rate = 60,
	})
	-- Low on both flanks and at the back, so that they hide neither the rider nor the face.
	local low = Vector3.new(0, 2.35, 0)
	local flames = Streak.flames(carriers.BullBody, { Vector3.new(-1.05, 2.9, 0.9) - low, Vector3.new(1.05, 2.9, 0.9) - low, Vector3.new(0, 3.4, 2.6) - low })
	local eyes = Instance.new("PointLight")
	eyes.Color = Color3.fromRGB(255, 40, 28)
	eyes.Range, eyes.Brightness, eyes.Shadows = 7, 1.6, false
	local eyesAt = Instance.new("Attachment")
	eyesAt.Position = Vector3.new(0, 4.7, -5) - headAt
	eyesAt.Parent = carriers.BullHead
	eyes.Parent = eyesAt

	-- What you bump into. Off while this player rides.
	local solid = ghost("Solid", Vector3.new(2.6, 5, 7.6))
	solid.Anchored, solid.CanCollide = true, true
	solid.CFrame = pad * CFrame.new(0, 2.6, -0.8)
	solid.Parent = model

	local self = setmetatable({
		pad = pad,
		tier = tier,
		model = model,
		look = Instance.new("Model"),
		fixed = {},
		carriers = carriers,
		tracks = {},
		sounds = {},
		lastMoo = nil :: string?,
		nostrils = nostrils,
		stacks = stacks,
		cloud = cloud,
		sparks = sparks,
		flames = flames,
		hot = 0,
		eyeLight = eyes,
		solid = solid,
		rider = nil :: Model?,
		changing = 0,
		busyUntil = 0,
	}, BullRig) :: any
	self:setLook(tier)
	model.Parent = workspace
	return self
end

-- Where a joint is before any clip moves it.
local function rest(self: Rig, name: string): CFrame
	for _, joint in JOINTS do
		if joint[1] == name then
			return self.pad * CFrame.new(joint[3])
		end
	end
	return self.pad
end

function BullRig.setLook(self: Rig, tier: number)
	self.look:Destroy()
	self.tier = tier
	table.clear(self.fixed)
	local look = BullModels.bull(tier, self.pad)
	for _, d in look:GetDescendants() do
		if not d:IsA("BasePart") then
			continue
		end
		d.CanCollide, d.CanQuery, d.CanTouch = false, false, false
		local name = "Bull" .. string.gsub(d.Name, "^Glow2?", "") -- GlowHead and Glow2Head go with the head
		local carrier = self.carriers[name]
		if carrier then
			local weld = Instance.new("Weld")
			weld.Part0, weld.Part1 = carrier, d
			weld.C0 = rest(self, name):ToObjectSpace(d.CFrame)
			weld.Parent = d
			d.Massless = true
			d.Anchored = false
		else
			self.fixed[d] = d.CFrame
		end
	end
	look.Parent = self.model
	self.look = look
	local info = BullModels.LOOKS[tier]
	for _, e in self.nostrils do
		e.Color = ColorSequence.new(info.steam)
	end
	local stackAt = (info.stackAt or STACK) - Vector3.new(0, 2.35, 0) -- from BullBody
	for i, e in self.stacks do
		(e.Parent :: Attachment).Position = if i == 1 then stackAt * Vector3.new(-1, 1, 1) else stackAt
		e.Color = ColorSequence.new(info.steam)
		e.Enabled = info.stacks
	end
	self.sparks.Color = ColorSequence.new(Color3.new(1, 1, 1), info.spark)
end

function BullRig.moveTo(self: Rig, pad: CFrame)
	self.solid.CFrame = pad * self.pad:ToObjectSpace(self.solid.CFrame)
	for part, at in self.fixed do
		local to = pad * self.pad:ToObjectSpace(at)
		self.fixed[part] = to
		part.CFrame = to
	end
	self.pad = pad
	self.carriers.HumanoidRootPart.CFrame = pad
end

-------------------------------------------------------------------------------
-- Clips
-------------------------------------------------------------------------------
local animations: { [string]: Animation } = {}

function BullRig.track(self: Rig, name: string): AnimationTrack?
	local have = self.tracks[name]
	if have ~= nil then
		return if have then have :: AnimationTrack else nil
	end
	local track: AnimationTrack? = nil
	local id, info = AnimationLibrary.contentId(name), ClipBuilder.info(name)
	local animator = self.model:FindFirstChildWhichIsA("Animator", true)
	if id and info and animator then
		local animation = animations[name] or Instance.new("Animation")
		animation.AnimationId = id
		animations[name] = animation
		local ok, loaded = pcall(function()
			return animator:LoadAnimation(animation)
		end)
		if ok and loaded then
			loaded.Looped, loaded.Priority = info.loop, info.priority
			track = loaded
		end
	end
	self.tracks[name] = track or false
	return track
end

-- weight: under 1 the clip moves less, and lets what plays below it through.
function BullRig.play(self: Rig, name: string, fade: number?, speed: number?, weight: number?)
	local track = self:track(name)
	if track and not (track.Looped and track.IsPlaying) then
		track:Play(fade or 0.15, weight or 1, speed or 1)
		if not track.Looped then
			track.TimePosition = 0 -- the same buck twice in a row
		end
	end
end

function BullRig.stop(self: Rig, name: string, fade: number?)
	local track = self.tracks[name]
	if track and (track :: AnimationTrack).IsPlaying then
		(track :: AnimationTrack):Stop(fade or 0.25)
	end
end

-- The sounds are uploaded ones (Shared/Chase/SoundIds). A bigger bull has a
-- slightly deeper voice, up to the last of World 1: much further from 1 and it stops sounding like a cow.
local function soundOf(self: Rig, name: string): Sound?
	local have = self.sounds[name]
	if have then
		return have
	end
	local id = SoundIds[name]
	if not id or id == 0 then
		return nil
	end
	local sound = Instance.new("Sound")
	sound.Name = name
	sound.SoundId = "rbxassetid://" .. id
	sound.RollOffMode = Enum.RollOffMode.InverseTapered
	sound.RollOffMinDistance, sound.RollOffMaxDistance = 14, HEARD
	SoundMix.effect(sound)
	sound.Parent = if name == "BullMotor" then self.carriers.BullTurn else self.carriers.BullHead
	self.sounds[name] = sound
	return sound
end

function BullRig.sound(self: Rig, name: string, volume: number, pitch: number?)
	local sound = soundOf(self, name)
	if sound then
		sound.Volume = volume
		sound.PlaybackSpeed = (1.06 - 0.015 * math.min(self.tier, 18)) * (pitch or 1) * rng:NextNumber(0.95, 1.05)
		sound.TimePosition = 0
		sound:Play()
	end
end

local function machine(self: Rig, on: boolean)
	local sound = soundOf(self, "BullMotor")
	if not sound then
		return
	end
	sound.Looped = true
	if on then
		sound.Volume, sound.PlaybackSpeed = 0, 0.7
		sound:Play()
	end
	-- The motor winds up, and down again.
	local tween = TweenService:Create(sound, TweenInfo.new(if on then 1.2 else 0.8), { Volume = if on then 0.22 else 0, PlaybackSpeed = if on then 1.05 else 0.6 })
	tween.Completed:Once(function(state)
		if not on and state == Enum.PlaybackState.Completed then
			sound:Stop()
		end
	end)
	tween:Play()
end

function BullRig.steam(self: Rig, count: number)
	for _, e in self.nostrils do
		e:Emit(count)
	end
end

-- bonus: what the streak is worth (BullRide.bonus). The flames start with a hot streak and grow with it.
function BullRig.heat(self: Rig, bonus: number)
	if bonus == self.hot then
		return
	end
	self.hot = bonus
	Streak.heat(self.flames, bonus, bonus >= BullRide.HOT * BullRide.FASTER - 1e-6)
end

function BullRig.snort(self: Rig)
	self:play("Bull_Snort", 0.12)
	local mine = self.model
	-- Two breaths, one hard on the other. The sound has both in it.
	task.delay(SNORT_STEAM, function()
		if mine.Parent then
			self:sound("BullSnort", 0.7)
		end
	end)
	for i, count in { 16, 10 } do
		task.delay(SNORT_STEAM + (i - 1) * 0.32, function()
			if mine.Parent then
				self:steam(count)
			end
		end)
	end
end

-------------------------------------------------------------------------------
-- A new look
-------------------------------------------------------------------------------
-- How far down the fence has to go to be out of sight.
local function fenceHeight(self: Rig): number
	local top = 4.5
	for part, at in self.fixed do
		top = math.max(top, at.Y - self.pad.Y + part.Size.Y / 2 + 0.2)
	end
	return top
end

-- Slides the mat's fence and trim down into the ground (or back up out of it).
local function slide(self: Rig, from: number, to: number, seconds: number, style: Enum.EasingStyle, direction: Enum.EasingDirection)
	for part, at in self.fixed do
		if part.Name ~= "Pad" then
			part.CFrame = at - Vector3.new(0, from, 0)
			TweenService:Create(part, TweenInfo.new(seconds, style, direction), { CFrame = at - Vector3.new(0, to, 0) }):Play()
		end
	end
end

function BullRig.change(self: Rig, tier: number)
	self.changing += 1
	local mine = self.changing
	local function at(seconds: number, fn: () -> ())
		task.delay(seconds, function()
			if self.changing == mine and self.model.Parent then
				fn()
			end
		end)
	end
	self.busyUntil = os.clock() + BullRig.CHANGE_SECONDS
	self:play("Bull_Change", 0.1)
	at(0.15, function()
		self:sound("BullSnort", 0.6)
	end)
	for i = 0, 5 do
		at(0.15 + i * 0.22, function()
			self:steam(6)
			self.sparks:Emit(5)
		end)
	end
	at(CHANGE.sink, function()
		slide(self, 0, fenceHeight(self), 0.65, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	end)
	at(CHANGE.cloud, function()
		self.cloud.Color = ColorSequence.new(BullModels.LOOKS[tier].steam)
		self.cloud:Emit(40)
		self.cloud.Enabled = true
	end)
	-- Not through at(): the look has to change even if something cuts the show short.
	task.delay(CHANGE.swap, function()
		if self.changing ~= mine then
			return
		end
		self:setLook(tier)
		slide(self, fenceHeight(self), 0, 0.75, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
		self.sparks:Emit(40)
		self.cloud:Emit(20)
		self.cloud.Enabled = false
	end)
	at(CHANGE.roar, function()
		self:sound("BullMooLong", 1, 0.92)
		self:steam(30)
		self.sparks:Emit(60)
		local light = self.eyeLight
		light.Brightness, light.Range = 8, 16
		TweenService:Create(light, TweenInfo.new(0.9), { Brightness = 1.6, Range = 7 }):Play()
	end)
	at(CHANGE.roar + 0.25, function()
		self:steam(20)
	end)
end

-------------------------------------------------------------------------------
-- Rider
-------------------------------------------------------------------------------
function BullRig.saddle(self: Rig, character: Model): CFrame
	local body = self.carriers.BullBody
	return body.CFrame * CFrame.new(SEAT - Vector3.new(0, 2.35, 0)) * CFrame.new(0, Hips.sitting(character), 0)
end

-- A cowboy hat, in place of any hat they have on. Returns it with the weld that
-- holds it, and the function that takes it off again.
local function hatOn(character: Model): (Weld?, () -> ())
	local head = character:FindFirstChild("Head")
	if not (head and head:IsA("BasePart")) then
		return nil, function() end
	end
	local undo: { () -> () } = {}
	for _, accessory in character:GetChildren() do
		if accessory:IsA("Accessory") and (accessory.AccessoryType == Enum.AccessoryType.Hat or accessory:FindFirstChild("HatAttachment", true)) then
			for _, d in accessory:GetDescendants() do
				if d:IsA("BasePart") then
					d.LocalTransparencyModifier = 1
					table.insert(undo, function()
						d.LocalTransparencyModifier = 0
					end)
				end
			end
		end
	end
	local width = math.clamp(math.max(head.Size.X, head.Size.Z), 0.9, 2.4)
	local hat = BullModels.spawn("Hat", CFrame.identity, width / 1.2)
	hat.Name = "RidingHat"
	local weld: Weld? = nil
	for _, d in hat:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide, d.CanQuery, d.CanTouch, d.Massless = false, false, false, true
			local w = Instance.new("Weld")
			if weld then
				w.Part0 = (weld :: Weld).Part1
				w.C0 = ((weld :: Weld).Part1 :: BasePart).CFrame:ToObjectSpace(d.CFrame)
			else
				w.Part0 = head
				w.C0 = CFrame.new(0, head.Size.Y * 0.25, 0) * d.CFrame
				weld = w
			end
			w.Part1 = d
			w.Parent = d
		end
	end
	for _, d in hat:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = false
		end
	end
	hat.Parent = character
	return weld, function()
		hat:Destroy()
		for _, fn in undo do
			fn()
		end
	end
end

-- From the head into the right hand, just as it is held now.
local function hatToHand(character: Model, weld: Weld)
	local hand = character:FindFirstChild("RightHand")
	local hat = weld.Part1
	if hand and hand:IsA("BasePart") and hat then
		weld.C0 = hand.CFrame:ToObjectSpace(hat.CFrame)
		weld.Part0 = hand
	end
end

export type Mounted = { release: () -> (), hatOff: () -> () }

function BullRig.mount(self: Rig, character: Model): Mounted
	self.rider = character
	self:play("Bull_Ride", 0.4, 1, Motion.now().bull)
	machine(self, true)
	for _, name in SMALL_MOOS do
		soundOf(self, name) -- so that they have loaded by the first buck
	end
	local weld, takeOff = hatOn(character)
	local gone = false
	return {
		hatOff = function()
			if weld and not gone then
				hatToHand(character, weld)
			end
		end,
		release = function()
			if gone then
				return
			end
			gone = true
			takeOff()
			if self.rider == character then
				self.rider = nil
				self.solid.CanCollide = true
				self:heat(0)
				self:stop("Bull_Ride", 0.6)
				machine(self, false)
			end
		end,
	}
end

-- One that has loaded: a moo Roblox hasn't approved, or can't fetch, never does, and the
-- others play in its place.
local function smallMoo(self: Rig): string
	local choice: { string } = {}
	for _, name in SMALL_MOOS do
		local sound = soundOf(self, name)
		if name ~= self.lastMoo and sound and sound.IsLoaded then
			table.insert(choice, name)
		end
	end
	if #choice > 0 then -- or there is only the one
		self.lastMoo = choice[rng:NextInteger(1, #choice)]
	end
	return self.lastMoo or SMALL_MOOS[1]
end

function BullRig.moveClip(whose: string, move: BullRide.Move): string
	return whose .. "_Move_" .. string.upper(string.sub(move.id, 1, 1)) .. string.sub(move.id, 2) .. (if move.mirrored then "_M" else "")
end

function BullRig.moveSpeed(_self: Rig, sim: any, move: BullRide.Move): number
	return MOVE_BEAT / (move.beat * Config.TICK / sim.pace)
end

-- Spins turn the rider right round, so not for who has motion turned off: they get the single bucks.
local TURNS = { spin = true, twister = true }

-- Starts a move's own clip in time for its first buck. Without one (not uploaded yet) each buck plays its own.
local function startMove(self: Rig, show: Show, pos: number, onPlay: ((move: BullRide.Move, speed: number) -> ())?)
	local sim = show.sim
	local buck = sim.bucks[show.buck]
	local move: BullRide.Move? = if buck and buck.move then sim.moves[buck.move] else nil
	if not move or show.playing == move or move.first ~= show.buck or (TURNS[move.id] and not Motion.now().spin) then
		return
	end
	local speed = self:moveSpeed(sim, move)
	if pos < buck.tick - MOVE_LEAD / speed * sim.pace / Config.TICK or pos >= buck.tick then
		return
	end
	local name = BullRig.moveClip("Bull", move)
	local track = self:track(name)
	if not track then
		return
	end
	show.playing, show.track = move, track
	self:play(name, 0.08, speed, if TURNS[move.id] then 1 else Motion.now().bull) -- part of a full turn would end up somewhere else
	if onPlay then
		onPlay(move, speed)
	end
end

-- Every buck's clip starts early enough to land on its tick, and a step ends with
-- a spin and a blast of steam. onBuck(buck, speed) is for the rider's clip, onHit(buck) for the
-- moment it lands, onMove(move) for when a move is announced, onPlay(move, speed)
-- for the rider's clip of it. pos and the bucks are in ticks at normal speed; sim.pace is how fast they go by.
function BullRig.follow(self: Rig, show: Show, pos: number, onBuck: ((buck: BullRide.Buck, speed: number) -> ())?, onHit: ((buck: BullRide.Buck) -> ())?, onMove: ((move: BullRide.Move) -> ())?, onPlay: ((move: BullRide.Move, speed: number) -> ())?)
	local sim = show.sim
	local second = sim.pace / Config.TICK -- how far a second goes
	local move = sim.moves[show.move]
	if move and pos >= move.warn then
		show.move += 1
		if pos < sim.bucks[move.first].tick then
			self:play("Bull_Warn", 0.08, sim.pace)
			self:sound("BullSnort", 0.9, 1.15)
			self:steam(14)
			if onMove then
				onMove(move)
			end
		end
	end
	local on, track = show.playing, show.track
	if on and track and track.IsPlaying then
		track:AdjustSpeed(self:moveSpeed(sim, on)) -- the bull gets faster with each buck, and slower with a mistake
	end
	while true do
		startMove(self, show, pos, onPlay)
		local buck = sim.bucks[show.buck]
		if not buck then
			break
		end
		local before = sim.bucks[show.buck - 1]
		local gap = if before and before.step == buck.step then (buck.tick - before.tick) / second else 2
		local speed = math.clamp(1.12 / gap, 1, 2) -- quick bucks need a quicker clip
		local starts = buck.tick - BullRig.BUCK_HIT / speed * second
		if pos < starts then
			break
		end
		local at = show.buck
		show.buck += 1
		-- Joining late: skip what is already over.
		if pos < buck.tick then
			if not buck.move or sim.moves[buck.move] ~= show.playing then
				self:play(BUCK_CLIPS[buck.way], 0.06, speed, Motion.now().bull)
				if onBuck then
					onBuck(buck, speed)
				end
			end
			local rider = self.rider
			task.delay((buck.tick - pos) / second, function()
				if self.rider ~= rider or not self.model.Parent then
					return -- bucked off meanwhile
				end
				if not buck.move or sim.moves[buck.move].first == at then -- one for a whole combo
					self:sound(smallMoo(self), SMALL_MOO.volume, SMALL_MOO.pitch)
				end
				if rng:NextNumber() < PUFFS then
					self:steam(8)
				end
				if onHit then
					onHit(buck)
				end
			end)
		end
	end
	local ends = sim.stepEnds[show.step]
	if ends and pos >= ends then
		show.step += 1
		if pos < ends + 15 then
			if show.step <= BullRide.STEPS and Motion.now().spin then
				self:play("Bull_Spin", 0.1, sim.pace)
			end
			-- Well after the last buck, so that the snort doesn't seem to answer the button.
			local mine = self.model
			task.delay(STEP_SNORT, function()
				if mine.Parent then
					self:sound("BullSnort", 0.8)
					self:steam(18)
				end
			end)
			task.delay(STEP_SNORT + 0.32, function()
				if mine.Parent then
					self:steam(12)
				end
			end)
		end
	end
end

function BullRig.newShow(sim: any): Show
	return { sim = sim, buck = 1, step = 1, move = 1, playing = nil, track = nil }
end

return BullRig
