--!strict
-- The launch of the rocket to World 3, on this player's screen: the hatch, the walk aboard, the fire
-- and smoke of the engine, the roof that opens, the flight up into the dark, and for those who stay
-- behind the rocket's way back.
--   RocketShow.start(player)
--   RocketShow.riding() -> boolean   this player is the passenger
--
-- What moves are ordinary clips (Shared/Clips/Rocket.luau: Rocket_Launch and Rocket_Doors) on the
-- rigs that the server's World/World2/Rocket.luau built. All the rest goes by the same clock
-- (Shared/RocketTimes.luau). The server says when somebody goes aboard, holds them, and takes them
-- out again (Services/RocketService.luau): the passenger's show ends when their InRocket is gone.
-- Every client shows one launch at a time, and its own player's before anybody else's.
local CollectionService = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local SoundIds = require(Shared.Chase.SoundIds)
local Times = require(Shared.RocketTimes)
local Worlds = require(Shared.Config.Worlds)
local C = require(script.Parent.UI.Components)
local Theme = require(script.Parent.UI.Theme)
local Controls = require(script.Parent.Controls)
local DecorClips = require(script.Parent.DecorClips)
local Flight = require(script.Parent.Flight)
local LevelUp = require(script.Parent.LevelUp)
local Loading = require(script.Parent.Loading)
local Net = require(script.Parent.Net) :: any
local Shots = require(script.Parent.RocketShots)
local SoundMix = require(script.Parent.SoundMix)

local RocketShow = {}

local RIG_TAG, PROMPT_TAG = "FV_RocketRig", "FV_RocketPrompt" -- World/World2/Rocket.luau
local ATTRIBUTE = "InRocket"
local WORLD = 3
local SEE = 700 -- studs: further away there is nothing to show
local STAND, SILL = 2, 10.5 -- the rocket's feet and the sill of its hatch, above the floor
local LANDING, CABIN = 12.5, -0.6 -- in front of the rocket's middle
local CAMERA_IN = 0.7 -- seconds from the player's own view to the first shot
local COVER, UNCOVER = 0.8, 0.7
local FLAMES = { RocketFlameA = 0.5, RocketFlameB = 0.3, RocketFlameC = 0 } -- how much you see through them
local SHAKE = 0.16 -- studs, at most
local WARM = Color3.fromRGB(255, 170, 90)

local player: Player
local hulls: { [Model]: { BasePart } } = {} -- what you bump into on a rocket
local current: { own: boolean, stop: () -> () }? = nil

local function ease(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

local function tween(inst: Instance, seconds: number, goal: { [string]: any })
	TweenService:Create(inst, TweenInfo.new(seconds, Enum.EasingStyle.Sine), goal):Play()
end

local function rigs(): (Model?, Model?)
	local rocket, shaft = nil, nil
	for _, model in CollectionService:GetTagged(RIG_TAG) do
		if model:IsA("Model") and model:IsDescendantOf(workspace) then
			if model:FindFirstChild("RocketBody", true) then
				rocket = model
			else
				shaft = model
			end
		end
	end
	return rocket, shaft
end

---------------------------------------------------------------------------
-- Fire, smoke, light and sound
---------------------------------------------------------------------------
local function emitter(parent: Instance, props: { [string]: any }): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Enabled = false
	for name, value in props do
		(e :: any)[name] = value
	end
	e.Parent = parent
	return e
end

local function curve(points: { { number } }): NumberSequence
	local keys = {}
	for i, p in points do
		keys[i] = NumberSequenceKeypoint.new(p[1], p[2])
	end
	return NumberSequence.new(keys)
end

type Engine = { power: (number, number) -> (), smoke: (number) -> (), destroy: () -> () }

-- The engine's fire goes along with the rocket; its smoke rolls out over the court. A particle is a
-- picture that reaches half its size to every side, through thin walls too: so all of these begin
-- further than that below the engine's bell, and none is drawn in front of what hides it (ZOffset).
-- Inside the bell there are only the flames, which are shaped to fit it (world2_rocket.py).
local BELL = 3.7 -- its mouth, above the rocket's feet
local function makeEngine(body: BasePart, court: CFrame): Engine
	local spot = Instance.new("Attachment")
	spot.Name = "RocketFire"
	spot.Parent = body
	spot.WorldCFrame = court * CFrame.new(0, STAND + BELL - 1.7, 0)
	local fire = emitter(spot, {
		Texture = "rbxasset://textures/particles/fire_main.dds",
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 236, 190)),
			ColorSequenceKeypoint.new(0.35, Color3.fromRGB(255, 176, 74)),
			ColorSequenceKeypoint.new(1, Color3.fromRGB(226, 82, 34)),
		}),
		LightEmission = 0.9,
		LightInfluence = 0,
		EmissionDirection = Enum.NormalId.Bottom,
		Lifetime = NumberRange.new(0.3, 0.55),
		SpreadAngle = Vector2.new(9, 9),
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-90, 90),
		Transparency = curve({ { 0, 0.3 }, { 0.6, 0.5 }, { 1, 1 } }),
		LockedToPart = true,
	})
	local trail = emitter(spot, {
		Texture = "rbxasset://textures/particles/smoke_main.dds",
		Color = ColorSequence.new(Color3.fromRGB(255, 214, 170), Color3.fromRGB(214, 200, 188)),
		LightInfluence = 0.6,
		EmissionDirection = Enum.NormalId.Bottom,
		Lifetime = NumberRange.new(1.4, 2.4),
		Speed = NumberRange.new(10, 18),
		SpreadAngle = Vector2.new(14, 14),
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-30, 30),
		Size = curve({ { 0, 3 }, { 1, 15 } }),
		Transparency = curve({ { 0, 1 }, { 0.15, 0.55 }, { 1, 1 } }),
	})
	local light = Instance.new("PointLight")
	light.Color = WARM
	light.Brightness, light.Range = 0, 46
	light.Parent = spot

	local pad = Instance.new("Part")
	pad.Name = "FV_RocketSmoke"
	pad.Size = Vector3.new(9, 0.4, 9)
	pad.CFrame = court * CFrame.new(0, STAND + 0.8, 0)
	pad.Transparency = 1
	pad.Anchored, pad.CanCollide, pad.CanQuery, pad.CanTouch = true, false, false, false
	pad.Parent = workspace
	local clouds = emitter(pad, {
		Texture = "rbxasset://textures/particles/smoke_main.dds",
		Color = ColorSequence.new(Color3.fromRGB(255, 226, 186), Color3.fromRGB(232, 222, 210)),
		LightInfluence = 0.6,
		Lifetime = NumberRange.new(2.2, 3.6),
		Speed = NumberRange.new(16, 28), -- it is past the fire before it shows
		SpreadAngle = Vector2.new(180, 8), -- outwards along the floor
		EmissionDirection = Enum.NormalId.Front,
		Drag = 1.2,
		Acceleration = Vector3.new(0, 1.6, 0),
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-25, 25),
		Size = curve({ { 0, 2.6 }, { 0.3, 6 }, { 1, 13 } }),
		Transparency = curve({ { 0, 1 }, { 0.14, 0.4 }, { 0.6, 0.65 }, { 1, 1 } }),
	})
	-- What of the fire comes back off the floor
	local splash = emitter(pad, {
		Texture = "rbxasset://textures/particles/fire_main.dds",
		Color = ColorSequence.new(Color3.fromRGB(255, 206, 120), Color3.fromRGB(230, 90, 38)),
		LightEmission = 0.9,
		LightInfluence = 0,
		Lifetime = NumberRange.new(0.4, 0.7),
		Speed = NumberRange.new(12, 22),
		SpreadAngle = Vector2.new(180, 14),
		EmissionDirection = Enum.NormalId.Front,
		Drag = 2,
		Acceleration = Vector3.new(0, 7, 0),
		Rotation = NumberRange.new(0, 360),
		RotSpeed = NumberRange.new(-90, 90),
		Size = curve({ { 0, 3 }, { 0.4, 3.8 }, { 1, 0.5 } }),
		Transparency = curve({ { 0, 0.25 }, { 0.6, 0.5 }, { 1, 1 } }),
	})

	return {
		-- 0 is out, 1 is warming up at full, 2 is lifting off.
		power = function(level, seconds)
			fire.Enabled = level > 0
			fire.Rate = 50 + 70 * level
			fire.Speed = NumberRange.new(8 + 14 * level, 14 + 20 * level)
			fire.Size = curve({ { 0, 1.8 + 0.7 * level }, { 0.4, 2.2 + 1.5 * level }, { 1, 0.5 } })
			trail.Enabled = level >= 1.5
			trail.Rate = 60
			tween(light, seconds, { Brightness = 1.6 * level })
		end,
		smoke = function(rate)
			clouds.Enabled = rate > 0
			clouds.Rate = rate
			splash.Enabled = rate > 0
			splash.Rate = math.min(rate * 3, 90)
		end,
		destroy = function()
			fire.Enabled, trail.Enabled, clouds.Enabled, splash.Enabled = false, false, false, false
			tween(light, 0.5, { Brightness = 0 })
			Debris:AddItem(spot, 3)
			Debris:AddItem(pad, 4)
		end,
	}
end

-- own: it is all round the passenger. Others hear it from the court, less the further they are.
local function play(id: number?, own: boolean, court: CFrame, from: number): () -> ()
	if not id or id == 0 then
		return function() end
	end
	local holder = Instance.new("Part")
	holder.Name = "FV_RocketSound"
	holder.Size = Vector3.one
	holder.CFrame = court * CFrame.new(0, 20, 0)
	holder.Transparency = 1
	holder.Anchored, holder.CanCollide, holder.CanQuery, holder.CanTouch = true, false, false, false
	local sound = Instance.new("Sound")
	sound.SoundId = "rbxassetid://" .. id
	sound.Volume = if own then 0.9 else 0.7
	sound.RollOffMode = Enum.RollOffMode.InverseTapered
	sound.RollOffMinDistance = if own then 1000 else 40
	sound.RollOffMaxDistance = if own then 10000 else 320
	SoundMix.effect(sound)
	sound.Parent = holder
	holder.Parent = workspace
	sound.TimePosition = from
	sound:Play()
	return function()
		tween(sound, 0.6, { Volume = 0 })
		Debris:AddItem(holder, 0.7)
	end
end

---------------------------------------------------------------------------
-- The passenger
---------------------------------------------------------------------------
type Trip = { step: (number) -> (), finish: () -> () }

local function shade(): (Frame, () -> ())
	local gui, root = C.screen("FV_RocketShow", 40, true)
	local black = Instance.new("Frame")
	black.Name = "Dark"
	black.BackgroundColor3 = Color3.new()
	black.BackgroundTransparency = 1
	black.BorderSizePixel = 0
	black.AnchorPoint = Vector2.new(0.5, 0.5)
	black.Position = UDim2.fromScale(0.5, 0.5)
	black.Size = UDim2.fromScale(2, 2)
	black.Parent = root
	return black, function()
		tween(black, UNCOVER, { BackgroundTransparency = 1 })
		Debris:AddItem(gui, UNCOVER + 0.1)
	end
end

local function goAboard(court: CFrame, body: BasePart?, trip: boolean): Trip?
	local camera = workspace.CurrentCamera
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not camera or not character or not humanoid or not root then
		return nil
	end
	Flight.setEnabled(false)
	local before, fov = camera.CFrame, camera.FieldOfView
	local black, uncover = shade()
	local covered = false
	-- Everything goes black. On a real trip its own look comes over that, until World 3 is there.
	local function cover(seconds: number)
		if covered then
			return
		end
		covered = true
		tween(black, seconds, { BackgroundTransparency = 0 })
		if trip then
			task.delay(seconds, function()
				Loading.travel("Flying to " .. (Worlds.get(WORLD) :: Worlds.World).name .. "...", nil, function()
					while player:GetAttribute(ATTRIBUTE) do
						task.wait(0.05)
					end
					return { ok = true }
				end, WORLD)
			end)
		end
	end
	local skipGui, skipRoot = C.screen("FV_RocketSkip", 41)
	C.button({
		Name = "Skip",
		text = "Skip",
		style = "wood",
		art = true,
		font = Theme.Fonts.western,
		textSize = 18,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -76),
		Size = UDim2.fromOffset(110, 46),
		Parent = skipRoot,
		onClick = function()
			skipGui.Enabled = false
			cover(0.4)
			task.delay(0.45, Net.request, "SkipRocket")
		end,
	})
	skipGui.Enabled = false -- the server can't let go of them before the hatch is shut

	local controls = Controls.get()
	if controls then
		controls:Disable()
	end
	LevelUp.hold("rocket", true)
	camera.CameraType = Enum.CameraType.Scriptable

	-- On the landing, in front of the hatch, clear of its leaves. They may have held E from the stair.
	local at = court:PointToObjectSpace(root.Position)
	local feet = root.Size.Y / 2 + (if humanoid.RigType == Enum.HumanoidRigType.R15 then humanoid.HipHeight else 2)
	if math.abs(at.Y - SILL - feet) > 1.5 or math.abs(at.X) > 3 or at.Z > 16 or at.Z < 7 then
		local p = court * Vector3.new(0, SILL + feet + 0.1, LANDING)
		character:PivotTo(CFrame.lookAt(p, p + court.LookVector))
	else
		humanoid:MoveTo(court * Vector3.new(0, SILL, LANDING))
	end
	local walking = false

	return {
		step = function(t)
			if not walking and t >= Times.WALK_IN then
				walking = true
				humanoid:MoveTo(court * Vector3.new(0, SILL, CABIN))
			end
			if t >= Times.DARK then
				cover(COVER)
			end
			skipGui.Enabled = t >= Times.ABOARD and not covered
			if camera.CameraType ~= Enum.CameraType.Scriptable then
				return -- something else has it now
			end
			local base = if body and body.Parent then court:PointToObjectSpace(body.Position).Y - (body:GetAttribute("Middle") :: number) else 0
			local eye, aim, width = Shots.at(t, base + STAND)
			local strength = if t < Times.IGNITE then 0
				elseif t < Times.LIFTOFF then 0.35 * ease((t - Times.IGNITE) / (Times.FULL - Times.IGNITE))
				else 1 - 0.6 * ease((t - Times.LIFTOFF - 1) / 3)
			local s = t * 9
			local off = Vector3.new(math.noise(s, 1.5), math.noise(s, 7.5), math.noise(s, 13.5)) * SHAKE * strength
			local goal = CFrame.lookAt(court * (eye + off), court * (aim + off))
			local come = ease(t / CAMERA_IN)
			camera.CFrame = if come < 1 then before:Lerp(goal, come) else goal
			camera.FieldOfView = fov + (width - fov) * come
		end,
		finish = function()
			skipGui:Destroy()
			LevelUp.hold("rocket", false)
			if controls then
				controls:Enable()
			end
			camera.FieldOfView = fov
			if camera.CameraType == Enum.CameraType.Scriptable then
				camera.CameraType = Enum.CameraType.Custom
				local now = player.Character
				local who = now and now:FindFirstChildOfClass("Humanoid")
				if who then
					camera.CameraSubject = who
				end
			end
			uncover()
		end,
	}
end

---------------------------------------------------------------------------
-- The show
---------------------------------------------------------------------------
local function hidePassenger(character: Model, on: boolean)
	for _, d in character:GetDescendants() do
		if d:IsA("BasePart") then
			d.LocalTransparencyModifier = if on then 1 else 0
		end
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.DisplayDistanceType = if on then Enum.HumanoidDisplayDistanceType.None else Enum.HumanoidDisplayDistanceType.Viewer
	end
end

-- Nobody sees the passenger while the rocket is away, whosever launch is on this screen.
local function hideWhileAway(passenger: Player)
	local character = passenger.Character
	if not character then
		return
	end
	local start = os.clock()
	task.wait(1) -- the attribute may come a moment after the news
	while passenger.Parent and passenger:GetAttribute(ATTRIBUTE) and character.Parent and os.clock() - start < Times.LAST do
		if os.clock() - start > Times.ABOARD then
			hidePassenger(character, true)
		end
		RunService.RenderStepped:Wait() -- Roblox's camera shows your own again every frame
	end
	if character.Parent then
		hidePassenger(character, false)
	end
end

local function show(own: boolean, trip: boolean)
	local rocket, shaft = rigs()
	local base = rocket and rocket:FindFirstChild("HumanoidRootPart") :: BasePart?
	local body = rocket and rocket:FindFirstChild("RocketBody", true) :: BasePart?
	if not rocket or not base or not body then
		return -- not here, or not imported: the server goes on without it
	end
	local court = base.CFrame * CFrame.new(0, -STAND, 0)
	local camera = workspace.CurrentCamera
	if not own and (not camera or (camera.CFrame.Position - court.Position).Magnitude > SEE) then
		return
	end
	if not body:GetAttribute("Middle") then
		body:SetAttribute("Middle", court:PointToObjectSpace(body.Position).Y)
	end

	local tracks = {}
	for _, one in { { model = rocket, clip = "Rocket_Launch" }, { model = shaft, clip = "Rocket_Doors" } } :: { any } do
		local track = one.model and DecorClips.play(one.model, one.clip, 0)
		if track then
			table.insert(tracks, track)
		end
	end
	local solid = hulls[rocket] or {}
	if not hulls[rocket] then
		for _, d in rocket:GetDescendants() do
			if d:IsA("BasePart") and d.CanCollide then
				table.insert(solid, d)
			end
		end
		hulls[rocket] = solid
	end
	local function collide(on: boolean)
		for _, part in solid do
			part.CanCollide = on
		end
	end
	local prompts = CollectionService:GetTagged(PROMPT_TAG)
	local function offer(on: boolean)
		for _, prompt in prompts do
			(prompt :: ProximityPrompt).Enabled = on
		end
	end
	-- The fire grows from the core outwards, and dies down the other way. Without its clip a flame
	-- would hang in the cabin, so then there is none.
	local function flame(name: string, on: boolean, seconds: number)
		local part = rocket:FindFirstChild(name, true)
		if part and (not on or #tracks > 0) then
			tween(part, seconds, { Transparency = if on then FLAMES[name] else 1 })
		end
	end
	local function flamesOut(seconds: number)
		for name in FLAMES do
			flame(name, false, seconds)
		end
	end

	local engine = makeEngine(body, court)
	local quiet = play(SoundIds.RocketLaunch, own, court, 0)
	local passenger = if own then goAboard(court, body, trip) else nil
	collide(false) -- the leaves of the hatch swing, and a passenger walks through the hull's frame
	if own then
		offer(false)
	end

	local DUE: { { any } } = {
		{ Times.IGNITE, function()
			flame("RocketFlameC", true, 0.2)
			engine.power(0.4, 0.6)
			engine.smoke(12)
		end },
		{ Times.IGNITE + 0.7, function()
			flame("RocketFlameB", true, 0.6)
		end },
		{ Times.IGNITE + 1.7, function()
			flame("RocketFlameA", true, 0.9)
			engine.power(0.7, 1.5)
			engine.smoke(22)
		end },
		{ Times.FULL, function()
			engine.power(1, 1)
			engine.smoke(32)
		end },
		{ Times.LIFTOFF, function()
			offer(false)
			engine.power(2, 0.4)
			engine.smoke(100)
		end },
		{ Times.LIFTOFF + 1.6, function()
			engine.smoke(0)
		end },
		{ Times.GONE, function()
			engine.power(0, 0.5)
		end },
		{ Times.BACK, function()
			quiet()
			quiet = play(SoundIds.RocketReturn, own, court, 0)
			engine.power(1.2, 0.5)
		end },
		{ Times.LANDED - 1.2, function()
			flame("RocketFlameA", false, 1)
		end },
		{ Times.LANDED - 0.6, function()
			engine.smoke(26)
			engine.power(0.8, 1)
		end },
		{ Times.LANDED, function()
			engine.smoke(0)
			engine.power(0, 0.8)
			flamesOut(0.4)
		end },
	}
	local start, nextDue = os.clock(), 1
	local running: RBXScriptConnection? = nil
	local this: any
	local function stop()
		if current ~= this then
			return
		end
		current = nil;
		(running :: RBXScriptConnection):Disconnect()
		for _, track in tracks do
			track:Stop(0)
			track:Destroy()
		end
		flamesOut(0)
		engine.destroy()
		quiet()
		offer(true)
		if passenger then
			passenger.finish()
		end
		-- Whoever stands where the hull is walks out first.
		task.spawn(function()
			while current == nil do
				local character = player.Character
				local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
				local at = if root then court:PointToObjectSpace(root.Position) else nil
				if not at or Vector2.new(at.X, at.Z).Magnitude > 7.5 or at.Y > 70 then
					collide(true)
					return
				end
				task.wait(0.2)
			end
			collide(true)
		end)
	end
	this = { own = own, stop = stop }
	current = this
	running = RunService.RenderStepped:Connect(function()
		local t = os.clock() - start
		while DUE[nextDue] and t >= DUE[nextDue][1] do
			DUE[nextDue][2]()
			nextDue += 1
		end
		if passenger then
			passenger.step(t)
			-- The attribute may come a moment after the news of the launch.
			if (t > 1 and not player:GetAttribute(ATTRIBUTE)) or t > Times.LAST then
				stop()
			end
		elseif t >= Times.LAST or not rocket.Parent then
			stop()
		end
	end)
end

function RocketShow.riding(): boolean
	return player ~= nil and player:GetAttribute(ATTRIBUTE) == true
end

function RocketShow.start(localPlayer: Player)
	player = localPlayer
	Net.RocketLaunch:Connect(function(info: any)
		local passenger = Players:GetPlayerByUserId(tonumber(info.userId) or 0)
		if not passenger then
			return
		end
		task.spawn(hideWhileAway, passenger)
		local own = passenger == player
		if current then
			if not own then
				return
			end
			current.stop()
		end
		show(own, info.trip == true)
	end)
end

return RocketShow
