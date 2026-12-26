-- The wagon wheel that shows whether a big animal gave a good of its own size.
--   PrizeWheel.spin(key, class)   yields until the wheel has stopped on `key`
--     key    what the server already gave ("cow_milk", "cow_milk:Big"; "cow_milk:Gold" from a gold cow)
--     class  the size of the animal it came from ("Big", "Huge", "Gigantic")
--
-- A gold or diamond animal always gives a gold or diamond good, so then all the
-- posters show one.
--
-- It only shows a result, it never decides one. Half its posters carry the big
-- good and half the plain one, which are the real odds (Goods.SIZED_CHANCE).
-- It is a wheel of wanted posters on purpose: Roblox does not allow anything
-- that looks like a slot machine, even a free one (docs/ANIMALS.md).
--
-- Nothing here takes input, so the player keeps walking. Collecting from several
-- animals makes the next wheels quicker, and one that has others waiting hurries.
--
-- The pieces are Blender meshes (assets/blender/prize_wheel.py), with simple
-- stand-ins until they are imported. Height 0 is the middle of the wheel's rim.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Debris = game:GetService("Debris")
local SoundService = game:GetService("SoundService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local AnimalCard = require(script.Parent.AnimalCard)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Goods = require(Shared.Config.Goods)
local Good = require(Shared.Models.Good)
local SoundIds = require(Shared.Chase.SoundIds)

local PrizeWheel = {}

local POSTERS = 8 -- every other one carries the big good
local STEP = math.pi * 2 / POSTERS
local WIDTH, HEIGHT = 540, 387 -- on screen
local AWAY = -HEIGHT - 40

-- These match assets/blender/prize_wheel.py.
local WHEEL_BOTTOM = -0.75
local MOUNT_BOTTOM = -0.1
local POSTER_BOTTOM = -3.1
local POSTER_OUT = 3.5
local PICTURE_HEIGHT = -1.72 -- the middle of the space for the good

local SPINS: { [string]: { seconds: number, turns: number } } = {
	Big = { seconds = 1.6, turns = 1.5 },
	Huge = { seconds = 2.1, turns = 2.25 },
	Gigantic = { seconds = 2.7, turns = 3 },
}
local QUICK = { seconds = 0.8, turns = 0.75 }
local QUICK_WITHIN = 8 -- seconds since the last wheel
local HURRY = 2.5 -- how much faster it runs with others waiting

-- One uploaded file holds the three sounds (assets/audio/make_poster_wheel_audio.py).
local REGIONS = {
	tick = NumberRange.new(0, 0.2),
	stop = NumberRange.new(0.3, 0.9),
	loss = NumberRange.new(1, 2.4),
}

local function play(id: number, volume: number, speed: number, region: NumberRange?)
	if id == 0 then
		return -- not uploaded yet
	end
	local sound = Instance.new("Sound")
	sound.Name = "PrizeWheel"
	sound.SoundId = "rbxassetid://" .. id
	sound.Volume = volume
	sound.PlaybackSpeed = speed
	if region then
		sound.PlaybackRegionsEnabled = true
		sound.PlaybackRegion = region
	end
	sound.Parent = SoundService
	sound:Play()
	Debris:AddItem(sound, 5)
end

---------------------------------------------------------------------------
-- The pieces, each standing where it belongs with the wheel at rest
---------------------------------------------------------------------------
local WOOD, IRON, GOLD = Color3.fromRGB(150, 96, 56), Color3.fromRGB(66, 66, 76), Color3.fromRGB(246, 196, 80)

local function mesh(name: string, at: CFrame): Model?
	local asset = Assets.get("Goods", "Prize_" .. name)
	return if asset then Assets.spawn(asset, at, 1, nil) else nil
end

local function wheelPiece(): Model
	local made = mesh("Wheel", CFrame.new(0, WHEEL_BOTTOM, 0))
	if made then
		return made
	end
	local model = Build.model("Wheel")
	for i = 0, 15 do
		local turn = CFrame.Angles(0, i * math.pi / 8, 0)
		Build.part({ Name = "Rim", Size = Vector3.new(1.36, 0.3, 0.3), CFrame = turn * CFrame.new(0, 0, 3.2), Color = IRON, Parent = model })
		if i < 8 then
			Build.part({ Name = "Spoke", Size = Vector3.new(0.2, 0.2, 6.2), CFrame = turn, Color = WOOD, Parent = model })
		end
	end
	return model
end

local function mountPiece(): Model
	local made = mesh("Mount", CFrame.new(0, MOUNT_BOTTOM, 0))
	if made then
		return made
	end
	local model = Build.model("Mount")
	Build.part({ Name = "Pole", Size = Vector3.new(0.34, 5, 0.34), CFrame = CFrame.new(0, 2.9, 0), Color = WOOD, Parent = model })
	Build.part({ Name = "Beam", Size = Vector3.new(0.34, 0.34, 7.7), CFrame = CFrame.new(0, 1.1, 0), Color = WOOD, Parent = model })
	for i = 0, 2 do
		Build.part({ Name = "Star", Size = Vector3.new(0.9, 0.9, 0.1), CFrame = CFrame.new(0, 0.72, 4) * CFrame.Angles(0, 0, i * math.pi / 6), Color = GOLD, Parent = model })
	end
	return model
end

local function posterPiece(good: any, class: string?, finish: string?): Model
	local model = mesh("Poster" .. (class or "Plain"), CFrame.new(0, POSTER_BOTTOM, POSTER_OUT))
	if not model then
		local sheet = Build.model("Poster")
		Build.part({ Name = "Sheet", Size = Vector3.new(2.2, 2.85, 0.05), CFrame = CFrame.new(0, -1.68, POSTER_OUT), Color = Color3.fromRGB(236, 212, 164), Parent = sheet })
		if class then
			Build.part({ Name = "Band", Size = Vector3.new(2.1, 0.66, 0.1), CFrame = CFrame.new(0, -0.7, POSTER_OUT), Color = AnimalCard.CLASS_COLORS[class][1], Parent = sheet })
		end
		model = sheet
	end
	assert(model)
	-- The good itself, in front of the paper. Good.build faces -Z, the posters +Z.
	local picture = Good.build(Goods.key(good.id, nil, finish))
	picture:PivotTo(CFrame.Angles(0, math.pi, 0))
	local _, size = picture:GetBoundingBox()
	local scale = (if class then 1.4 else 1.05) / math.max(size.X, size.Y, size.Z)
	picture:ScaleTo(picture:GetScale() * scale)
	local box, small = picture:GetBoundingBox()
	picture:PivotTo(CFrame.new(Vector3.new(0, PICTURE_HEIGHT, POSTER_OUT + 0.12 + small.Z / 2) - box.Position) * picture:GetPivot())
	picture.Name = "Picture"
	picture.Parent = model
	return model
end

-- Turns about `pivot` from now on, whatever the mesh was imported with.
local function hingeAt(model: Model, pivot: CFrame)
	model.PrimaryPart = nil
	model.WorldPivot = pivot
end

---------------------------------------------------------------------------
-- One wheel
---------------------------------------------------------------------------
local HANG = CFrame.new(0, 0, POSTER_OUT)

local function run(key: string, class: string, spin: { seconds: number, turns: number }, hurried: () -> boolean)
	local good, won, finish = Goods.parse(key)
	if not good then
		return
	end
	local gui, root = C.screen("FV_PrizeWheel", 29, true)
	local view = Instance.new("ViewportFrame")
	view.Name = "Wheel"
	view.BackgroundTransparency = 1
	view.AnchorPoint = Vector2.new(0.5, 0)
	view.Position = UDim2.new(0.5, 0, 0, AWAY)
	view.Size = UDim2.fromOffset(WIDTH, HEIGHT)
	view.Ambient = Color3.fromRGB(168, 170, 178)
	view.LightColor = Color3.fromRGB(255, 246, 228)
	view.LightDirection = Vector3.new(0.45, -0.8, -0.7)
	local camera = Instance.new("Camera")
	camera.FieldOfView = 21.5 -- up and down
	camera.CFrame = CFrame.lookAt(Vector3.new(0, 3.2, 20.5), Vector3.new(0, -0.75, 0))
	camera.Parent = view
	view.CurrentCamera = camera

	local wheel, mount = wheelPiece(), mountPiece()
	hingeAt(wheel, CFrame.identity)
	hingeAt(mount, CFrame.identity)
	wheel.Parent = view
	mount.Parent = view
	local posters: { Model } = {}
	for i = 0, POSTERS - 1 do
		local poster = posterPiece(good, if i % 2 == 0 then class else nil, finish)
		hingeAt(poster, HANG)
		poster.Parent = view
		posters[i] = poster
	end

	-- It stops with poster `chosen` at the front, after about `turns` turns.
	local chosen = math.random(0, POSTERS / 2 - 1) * 2 + (if won then 0 else 1)
	local start = chosen * STEP + spin.turns * math.pi * 2 + math.random() * STEP
	local angle, lean, leanSpeed, kick = start, 0, 0, 0
	local function pose(dt: number, speed: number)
		-- The posters swing out as it turns, and rock when it stops.
		leanSpeed += ((math.min(speed * 0.05, 0.5) - lean) * 90 - leanSpeed * 7) * dt
		lean += leanSpeed * dt
		kick *= math.exp(-16 * dt)
		wheel:PivotTo(CFrame.Angles(0, -angle, 0))
		mount:PivotTo(CFrame.new(0, kick, 0))
		for i, poster in posters do
			poster:PivotTo(CFrame.Angles(0, i * STEP - angle, 0) * HANG * CFrame.Angles(-lean, 0, 0))
		end
	end
	pose(0, 0)
	if finish then
		AnimalCard.finishBadge(finish, { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 1, 2), textSize = 20, Parent = view })
	end
	view.Parent = root
	Theme.tween(view, 0.3, { Position = UDim2.fromScale(0.5, 0) }, Enum.EasingStyle.Back)

	local t, passed, lastTick = 0, math.round(angle / STEP), 0
	local heard = passed
	while t < spin.seconds do
		local dt = math.min(RunService.RenderStepped:Wait(), 0.05)
		local before = angle
		t = math.min(t + dt * (if hurried() then HURRY else 1), spin.seconds)
		local left = 1 - t / spin.seconds
		angle = chosen * STEP + (start - chosen * STEP) * left ^ 3
		pose(dt, (before - angle) / dt)
		local at = math.round(angle / STEP)
		if at ~= passed then
			passed = at
			kick = 0.12
		end
		if at ~= heard and os.clock() - lastTick > 0.06 then -- a fast wheel skips some
			heard, lastTick = at, os.clock()
			play(SoundIds.PosterWheel, 0.35, 1.25 - 0.35 * t / spin.seconds, REGIONS.tick)
		end
	end
	kick = 0.2
	play(SoundIds.PosterWheel, 0.6, 1, REGIONS.stop)

	-- The answer. It plays out by itself while the good comes out of the animal.
	task.spawn(function()
		if won then
			play(SoundIds.StandoffSting, 0.5, 1)
		else
			play(SoundIds.PosterWheel, 0.45, 1, REGIONS.loss)
			local note = C.woodPill(if finish then "Not a big one this time" else "Maybe next time", {
				Name = "Note",
				AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.new(0.5, 0, 0, if finish then HEIGHT + 38 else HEIGHT - 4),
				textSize = 20,
				Parent = root,
			})
			note.ZIndex = 3
		end
		local front = posters[chosen]
		local flash = 0
		local hold = if won then 0.45 else 0.75
		while flash < hold do
			local dt = math.min(RunService.RenderStepped:Wait(), 0.05)
			flash += dt * (if hurried() then HURRY else 1)
			pose(dt, 0)
			local f = math.min(flash / hold, 1)
			if won then -- the poster leaps off the wheel at you
				front:PivotTo(CFrame.new(0, 0.9 * f, POSTER_OUT + 6 * f * f) * CFrame.Angles(0, 0, 0.12 * math.sin(f * 18) * (1 - f)))
			else -- it comes loose and drops
				local fall = math.max(0, f - 0.25) / 0.75
				front:PivotTo(CFrame.new(0.4 * fall, -5 * fall * fall, POSTER_OUT + 0.6 * fall) * CFrame.Angles(-lean, 0, -0.5 * fall))
			end
		end
		Theme.tween(view, 0.3, { Position = UDim2.new(0.5, 0, 0, AWAY) }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
		Debris:AddItem(gui, 0.35)
	end)
	task.wait(if won then 0.4 else 0.15)
end

---------------------------------------------------------------------------
-- One at a time
---------------------------------------------------------------------------
local turning = false
local waiting = 0
local lastEnd = -math.huge

local function hurried(): boolean
	return waiting > 0
end

function PrizeWheel.spin(key: string, class: string)
	waiting += 1
	while turning do
		task.wait()
	end
	waiting -= 1
	turning = true
	local spin = if hurried() or os.clock() - lastEnd < QUICK_WITHIN then QUICK else SPINS[class] or QUICK
	local ok, problem = pcall(run, key, class, spin, hurried)
	if not ok then
		warn("[PrizeWheel] " .. tostring(problem)) -- the good is the player's either way
	end
	lastEnd = os.clock()
	turning = false
end

return PrizeWheel
