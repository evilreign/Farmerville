-- The wagon wheel that turns for what a big, gold or diamond animal gave.
--   PrizeWheel.spin(key, class)   yields until the wheel has stopped on `key`
--     key    what the server already gave ("cow_milk", "cow_milk:Big"; "cow_milk:Gold" from a gold cow)
--     class  the size of the animal it came from ("Big", "Huge", "Gigantic"; nil for an ordinary one)
--
-- It only shows a result, it never decides one. For a big animal half its posters
-- carry the big good and half the plain one, which are the real odds
-- (Goods.SIZED_CHANCE). A gold or diamond animal always gives a gold or diamond
-- good, so there every poster turns to gold as it comes past the star. Without a
-- size to win, the one it stops on turns last.
-- It is a wheel of wanted posters on purpose: Roblox does not allow anything
-- that looks like a slot machine, even a free one (docs/ANIMALS.md).
--
-- How it turns is UI/PrizeSpin.luau. Nothing here takes input, so the player keeps
-- walking. With others waiting a wheel hurries, and the ones that waited are short.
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
local PrizeSpin = require(script.Parent.PrizeSpin)
local PhoneMode = require(script.Parent.Parent.PhoneMode)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local Finishes = require(Shared.Config.Finishes)
local Goods = require(Shared.Config.Goods)
local Good = require(Shared.Models.Good)
local SoundIds = require(Shared.Chase.SoundIds)

local PrizeWheel = {}

local POSTERS = PrizeSpin.POSTERS -- every other one carries the big good
local STEP = math.pi * 2 / POSTERS
local WIDTH, HEIGHT = 540, 387 -- on screen
local AWAY = -HEIGHT - 40

-- These match assets/blender/prize_wheel.py.
local WHEEL_BOTTOM = -0.75
local MOUNT_BOTTOM = -0.1
local POSTER_BOTTOM = -3.1
local POSTER_OUT = 3.5
local PICTURE_HEIGHT = -1.72 -- the middle of the space for the good

-- The camera leans in on the front poster as the wheel slows down.
local WIDE, CLOSE = 21.5, 17.5 -- degrees, up and down
local LOOK_WIDE, LOOK_CLOSE = -0.75, -1.45

-- Bits of paper when you win. A phone gets a third of them.
local CONFETTI = { Big = 14, Huge = 22, Gigantic = 32, Gold = 20, Diamond = 28 } :: { [string]: number }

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

local function posterPiece(class: string?): Model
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
	return model
end

-- The good itself, in front of the paper of the front poster.
-- Good.build faces -Z, the posters +Z.
local function pictureOf(key: string, wide: number): Model
	local picture = Good.build(key)
	picture:PivotTo(CFrame.Angles(0, math.pi, 0))
	local _, size = picture:GetBoundingBox()
	picture:ScaleTo(picture:GetScale() * wide / math.max(size.X, size.Y, size.Z))
	local box, small = picture:GetBoundingBox()
	picture:PivotTo(CFrame.new(Vector3.new(0, PICTURE_HEIGHT, POSTER_OUT + 0.12 + small.Z / 2) - box.Position) * picture:GetPivot())
	picture.Name = "Picture"
	return picture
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
local CREAM = Color3.fromRGB(255, 226, 170)

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

-- A ring of light and bits of paper, from the middle of the front poster.
local function celebrate(parent: Instance, color: Color3, count: number)
	local at = UDim2.new(0.5, 0, 0, HEIGHT * 0.6)
	local ring = C.frame({ Name = "Ring", AnchorPoint = Vector2.new(0.5, 0.5), Position = at, Size = UDim2.fromOffset(60, 60), Parent = parent })
	Theme.corner(ring, 999)
	local line = Theme.stroke(ring, Theme.tint(color, 0.3), 10, 0)
	Theme.tween(ring, 0.6, { Size = UDim2.fromOffset(760, 760) }, Enum.EasingStyle.Quart)
	Theme.tween(line, 0.6, { Transparency = 1, Thickness = 2 })
	Debris:AddItem(ring, 0.65)
	if PhoneMode.level() > 0 then
		count = math.ceil(count / 3)
	end
	for i = 1, count do
		local paper = C.frame({
			Name = "Paper",
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = at,
			Size = UDim2.fromOffset(math.random(10, 18), math.random(8, 12)),
			Rotation = math.random(0, 360),
			BackgroundTransparency = 0,
			BackgroundColor3 = if i % 3 == 0 then CREAM elseif i % 3 == 1 then color else Theme.tint(color, 0.4),
			ZIndex = 4,
			Parent = parent,
		})
		local way = (i + math.random() * 0.8) / count * math.pi * 2
		local far = math.random(190, 400)
		local seconds = 0.9 + math.random() * 0.5
		-- Out fast, and sinking as it fades.
		Theme.tween(paper, seconds, {
			Position = at + UDim2.fromOffset(math.cos(way) * far, math.sin(way) * far * 0.6 + 90),
			Rotation = paper.Rotation + math.random(-300, 300),
		}, Enum.EasingStyle.Quart)
		Theme.tween(paper, seconds, { BackgroundTransparency = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		Debris:AddItem(paper, seconds + 0.05)
	end
end

local function run(key: string, class: string?, pace: PrizeSpin.Pace, rate: () -> number)
	local good, size, finishId = Goods.parse(key)
	if not good then
		return
	end
	local finish = Finishes.get(finishId)
	local won = size ~= nil or class == nil -- nothing to lose without a size
	local color = if class then AnimalCard.CLASS_COLORS[class][1] elseif finish then finish.color else CREAM
	local gui, root = C.screen("FV_PrizeWheel", 29, true)
	local stage = C.frame({ Name = "Stage", AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, AWAY), Size = UDim2.fromOffset(WIDTH, HEIGHT) })
	-- A light behind the wheel, in the colour of the poster in front.
	local glow = C.glow(stage, color, { Position = UDim2.fromScale(0.5, 0.58) })
	local rings = {}
	for _, d in glow:GetChildren() do
		if d:IsA("Frame") then
			table.insert(rings, d)
		end
	end
	local view = Instance.new("ViewportFrame")
	view.Name = "Wheel"
	view.BackgroundTransparency = 1
	view.Size = UDim2.fromScale(1, 1)
	view.ZIndex = 2
	view.Ambient = Color3.fromRGB(168, 170, 178)
	view.LightColor = Color3.fromRGB(255, 246, 228)
	view.LightDirection = Vector3.new(0.45, -0.8, -0.7)
	local camera = Instance.new("Camera")
	local function lookIn(close: number)
		camera.FieldOfView = WIDE + (CLOSE - WIDE) * close
		camera.CFrame = CFrame.lookAt(Vector3.new(0, 3.2, 20.5), Vector3.new(0, LOOK_WIDE + (LOOK_CLOSE - LOOK_WIDE) * close, 0))
	end
	lookIn(0)
	camera.Parent = view
	view.CurrentCamera = camera

	local wheel, mount = wheelPiece(), mountPiece()
	hingeAt(wheel, CFrame.identity)
	hingeAt(mount, CFrame.identity)
	wheel.Parent = view
	mount.Parent = view

	-- With a size to win, the even posters carry it.
	local chosen = if class then math.random(0, POSTERS / 2 - 1) * 2 + (if won then 0 else 1) else math.random(0, POSTERS - 1)
	-- Made once each: { ordinary, gold or diamond }.
	local function pair(plain: number, shiny: number): { Model? }
		return { pictureOf(Goods.key(good.id), plain), if finish then pictureOf(Goods.key(good.id, nil, finishId), shiny) else nil }
	end
	local small = pair(1.05, 1.2)
	local large = if class then pair(1.4, 1.45) else small
	local posters: { Model } = {}
	local pictures: { Model } = {}
	local shines: { [number]: boolean } = {}
	for i = 0, POSTERS - 1 do
		local big = class ~= nil and i % 2 == 0
		local poster = posterPiece(if big then class else nil)
		local picture = ((if big then large else small)[1] :: Model):Clone()
		picture.Parent = poster
		hingeAt(poster, HANG)
		poster.Parent = view
		posters[i] = poster
		pictures[i] = picture
	end
	local function shine(i: number)
		local shiny = (if i % 2 == 0 then large else small)[2]
		if not shiny or shines[i] then
			return
		end
		shines[i] = true
		pictures[i]:Destroy()
		local picture = shiny:Clone()
		picture:PivotTo(posters[i]:GetPivot() * HANG:Inverse() * picture:GetPivot())
		picture.Parent = posters[i]
		pictures[i] = picture
	end

	local spin = PrizeSpin.plan(pace)
	local left, lean, leanSpeed, kick, pulse = spin.start, 0, 0, 0, 0
	local function pose(dt: number, speed: number)
		-- The posters swing out as it turns, and rock when it stops.
		leanSpeed += ((math.min(speed * 0.05, 0.5) - lean) * 90 - leanSpeed * 7) * dt
		lean += leanSpeed * dt
		kick *= math.exp(-16 * dt)
		pulse *= math.exp(-7 * dt)
		local angle = (chosen + left) * STEP
		wheel:PivotTo(CFrame.Angles(0, -angle, 0))
		mount:PivotTo(CFrame.new(0, kick, 0))
		for i, poster in posters do
			poster:PivotTo(CFrame.Angles(0, i * STEP - angle, 0) * HANG * CFrame.Angles(-lean, 0, 0))
		end
		glow.Size = UDim2.fromScale(0.95 + 0.3 * pulse, 0.95 + 0.3 * pulse)
	end
	local function light(front: number)
		local c = if class and (chosen + front) % 2 == 0 then color elseif finish then finish.color else CREAM
		for _, ring in rings do
			ring.BackgroundColor3 = c
		end
	end
	-- Those that won't come past again shine from the start.
	local lap = if class then POSTERS else 0
	local function shineUpTo(reached: number)
		for k = if class then 0 else 1, POSTERS - 1 do
			if reached <= k + lap then
				local i = (chosen + k) % POSTERS
				if finish and not shines[i] then
					shine(i)
					pulse = 1
					play(SoundIds.PosterWheel, 0.25, 2.1, REGIONS.tick)
				end
			end
		end
	end
	if finish then
		for k = 0, POSTERS - 1 do
			if k + lap > spin.start then
				shine((chosen + k) % POSTERS)
			end
		end
	end
	pose(0, 0)
	light(math.round(left))

	-- What it is about: "GOLD", "HUGE?"
	local signs = C.frame({ Name = "Signs", Position = UDim2.new(0, 0, 1, 2), Size = UDim2.new(1, 0, 0, 34), ZIndex = 3, Parent = stage })
	Theme.list(signs, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center)
	if finishId then
		AnimalCard.finishBadge(finishId, { textSize = 20, ZIndex = 3, LayoutOrder = 1, Parent = signs })
	end
	local question: Frame? = nil
	if class then
		local colors = AnimalCard.CLASS_COLORS[class]
		question = C.pill(string.upper(class) .. "?", colors[1], colors[2], { Name = "Question", textSize = 20, ZIndex = 3, LayoutOrder = 2, Parent = signs })
	end
	view.Parent = stage
	stage.Parent = root
	Theme.tween(stage, 0.3, { Position = UDim2.fromScale(0.5, 0) }, Enum.EasingStyle.Back)

	local t, passed, lastTick = 0, math.round(left), 0
	local heard, beats = passed, 0
	while t < spin.total do
		local dt = math.min(RunService.RenderStepped:Wait(), 0.05)
		local before = left
		t = math.min(t + dt * rate(), spin.total)
		local part
		left, part = spin.at(t)
		pose(dt, math.abs(before - left) * STEP / dt)
		lookIn(smooth((t / pace.seconds - 0.4) / 0.6))
		shineUpTo(left)
		if part == "hang" then
			-- On the peg: it creaks to and fro, and the light can't make up its mind.
			local beat = math.floor((t - pace.seconds) / 0.15)
			if beat >= beats then
				beats = beat + 1
				pulse = 0.6
				kick = 0.05
				light(beats % 2)
				play(SoundIds.PosterWheel, 0.18, 0.7, REGIONS.tick)
			end
		else
			local at = math.round(left)
			if at ~= passed then
				passed = at
				kick = 0.12
				pulse = math.max(pulse, 0.5)
				light(at)
			end
			if at ~= heard and os.clock() - lastTick > 0.06 then -- a fast wheel skips some
				heard, lastTick = at, os.clock()
				local slowed = math.min(t / pace.seconds, 1)
				play(SoundIds.PosterWheel, 0.3 + 0.25 * slowed, 1.25 - 0.35 * slowed, REGIONS.tick)
			end
		end
	end
	kick = 0.2
	pulse = 1
	light(0)
	shine(chosen)
	play(SoundIds.PosterWheel, 0.6, 1, REGIONS.stop)
	if question then
		question:Destroy()
	end

	-- The answer. It plays out by itself while the good comes out of the animal.
	task.spawn(function()
		if won then
			play(SoundIds.StandoffSting, 0.5, 1)
			celebrate(root, color, math.max(CONFETTI[size or ""] or 0, CONFETTI[finishId or ""] or 0))
			if class and finish then
				celebrate(root, finish.color, 0) -- a second ring
			end
		else
			play(SoundIds.PosterWheel, 0.45, 1, REGIONS.loss)
			local note = C.woodPill(if finish then finish.name .. ", but not " .. string.lower(class :: string) .. " this time" else "Maybe next time", {
				Name = "Note",
				AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.new(0.5, 0, 0, if finish then HEIGHT + 38 else HEIGHT + 2),
				textSize = 20,
				Parent = root,
			})
			note.ZIndex = 3
		end
		local front = posters[chosen]
		local flash = 0
		local hold = if won then 0.6 else 0.75
		while flash < hold do
			local dt = math.min(RunService.RenderStepped:Wait(), 0.05)
			flash += dt * rate()
			pose(dt, 0)
			local f = math.min(flash / hold, 1)
			lookIn(1 - smooth(f * 1.6))
			if won then -- the poster leaps off the wheel at you
				front:PivotTo(CFrame.new(0, 2.4 * f * f, POSTER_OUT + 6 * f * f) * CFrame.Angles(0, 0, 0.12 * math.sin(f * 18) * (1 - f)))
			else -- it comes loose and drops
				local fall = math.max(0, f - 0.25) / 0.75
				front:PivotTo(CFrame.new(0.4 * fall, -5 * fall * fall, POSTER_OUT + 0.6 * fall) * CFrame.Angles(-lean, 0, -0.5 * fall))
			end
		end
		Theme.tween(stage, 0.3, { Position = UDim2.new(0.5, 0, 0, AWAY) }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
		-- The paper is still falling.
		Debris:AddItem(stage, 0.35)
		Debris:AddItem(gui, if won then 1 else 0.35)
	end)
	task.wait(if won then 0.5 else 0.15)
end

---------------------------------------------------------------------------
-- One at a time
---------------------------------------------------------------------------
local turning = false
local waiting = 0

-- How fast time goes for the wheel: nobody should have to watch a long row of them.
local function rate(): number
	return if waiting == 0 then 1 elseif waiting < 3 then 2.5 else 4
end

function PrizeWheel.spin(key: string, class: string?)
	local waited = turning
	waiting += 1
	while turning do
		task.wait()
	end
	waiting -= 1
	turning = true
	local _, _, finish = Goods.parse(key)
	local pace = if waited or waiting > 0 then PrizeSpin.QUICK else PrizeSpin.pace(class, finish)
	local ok, problem = pcall(run, key, class, pace, rate)
	if not ok then
		warn("[PrizeWheel] " .. tostring(problem)) -- the good is the player's either way
	end
	turning = false
end

return PrizeWheel
