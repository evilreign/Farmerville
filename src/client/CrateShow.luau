--!strict
-- A crate opening in the world, for whoever opens it and everybody near. It drops to the ground,
-- bounces, rattles and throws its lid open (the clip Crate_Drop). A wheel of everything that can
-- be inside rises out of it, turns, slows down and stops with the item the server has picked at
-- the top, which then comes to the front. At the end the crate sinks into the ground.
-- When things happen is in UI/CrateSpin.luau.
--
--   CrateShow.start(player, mayOpen)   once. mayOpen() is false while something else goes on
--   CrateShow.open(crateId)            asks the server to open one of yours
--   CrateShow.mine() -> boolean        one of yours is opening now
--   CrateShow.watching() -> boolean    and the camera is on it
--   CrateShow.full() -> boolean        no more of yours at once
--   CrateShow.setBottom(fn)            fn() is how many pixels at the bottom of the screen are taken
--
-- The item is already yours when the show begins (server CrateService). Your camera goes round to
-- see it all, and is yours again as soon as you walk off. What you got is then still told at the
-- bottom of the screen (UI/CrateWords.luau). You can open the next one at any time: the server
-- puts it beside the others, and the camera takes in all that are near.
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local CrateInside = require(script.Parent.CrateInside)
local DecorClips = require(script.Parent.DecorClips)
local Net = require(script.Parent.Net)
local PhoneMode = require(script.Parent.PhoneMode)
local SoundMix = require(script.Parent.SoundMix)
local State = require(script.Parent.State)
local C = require(script.Parent.UI.Components)
local CrateSpin = require(script.Parent.UI.CrateSpin)
local CrateWords = require(script.Parent.UI.CrateWords)
local ItemCard = require(script.Parent.UI.ItemCard)
local Notifications = require(script.Parent.UI.Notifications)
local PrizeSpin = require(script.Parent.UI.PrizeSpin)
local Theme = require(script.Parent.UI.Theme)
local Window = require(script.Parent.UI.Window)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local SoundIds = require(Shared.Chase.SoundIds)
local Catalog = require(Shared.Config.Catalog)
local Rarity = require(Shared.Config.Rarity)
local Models = require(Shared.Models)
local DecorRig = require(Shared.Models.DecorRig)

local CrateShow = {}

local SIDE = 32 -- degrees the camera stands beside you, so that you aren't in the way
local LIFT = 3.4 -- studs over what it looks at
local CLOSEST = 5
local CAMERA_SECONDS = 0.6
local FREE_AFTER = 0.8 -- seconds before walking gives the camera back: you may still be walking when you open it
local FARTHEST = 34 -- studs, for several crates on a narrow screen
local NEAR = 24 -- studs: crates this near each other are in one picture
local MINE, MINE_SLOW = 6, 3 -- your crates at once, and on a phone that is slow
local OTHERS = 4 -- other people's crates at once; none on a phone that is slow
local SKIP = 6 -- times as fast
local FALL = 13 -- studs, for a crate that has no clip

-- One uploaded file (assets/audio/make_poster_wheel_audio.py).
local TICK, CLUNK = NumberRange.new(0, 0.2), NumberRange.new(0.3, 0.9)

local player: Player = Players.LocalPlayer
local mayOpen: () -> boolean = function()
	return true
end
local rng = Random.new()
local asking = false
local others = 0
local bottom: () -> number = function()
	return 76
end

-- Your crates that are open now, the newest last.
type Mine = { crateId: string, at: CFrame, rate: number, spinning: boolean, closing: boolean, leaving: boolean }
local shows: { Mine } = {}

local function ease(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

local function overshoot(x: number): number
	x = math.clamp(x, 0, 1) - 1
	return 1 + 2.7 * x ^ 3 + 1.7 * x ^ 2
end

---------------------------------------------------------------------------
-- Sounds and sparks
---------------------------------------------------------------------------
-- A spot in the world that sounds and particles hang on.
local function spotAt(at: Vector3): Attachment
	local spot = Instance.new("Attachment")
	spot.Name = "FV_CrateShow"
	spot.Position = at -- the terrain sits at the origin
	spot.Parent = workspace.Terrain
	return spot
end

local function play(spot: Attachment, id: number, volume: number, speed: number, region: NumberRange?)
	if id == 0 then
		return -- not uploaded yet
	end
	local sound = Instance.new("Sound")
	sound.SoundId = "rbxassetid://" .. id
	sound.Volume = volume
	sound.PlaybackSpeed = speed
	sound.RollOffMinDistance, sound.RollOffMaxDistance = 18, 120
	if region then
		sound.PlaybackRegionsEnabled = true
		sound.PlaybackRegion = region
	end
	SoundMix.effect(sound)
	sound.Parent = spot
	sound:Play()
	Debris:AddItem(sound, 5)
end

local function burst(spot: Attachment, at: Vector3, count: number, props: { [string]: any })
	local emitter: any = Instance.new("ParticleEmitter")
	emitter.Enabled = false
	for key, value in props do
		emitter[key] = value
	end
	local holder = Instance.new("Attachment")
	holder.Name = "FV_CrateBurst"
	holder.Position = at
	holder.Parent = spot.Parent
	emitter.Parent = holder
	emitter:Emit(if PhoneMode.level() > 0 then math.ceil(count / 2) else count)
	Debris:AddItem(holder, 3)
end

local function dust(spot: Attachment, ground: Vector3, strength: number)
	burst(spot, ground + Vector3.new(0, 0.4, 0), math.ceil(26 * strength), {
		Texture = "rbxasset://textures/particles/smoke_main.dds",
		Color = ColorSequence.new(Color3.fromRGB(214, 196, 160)),
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1.2 * strength), NumberSequenceKeypoint.new(1, 3.4 * strength) }),
		Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.45), NumberSequenceKeypoint.new(1, 1) }),
		Lifetime = NumberRange.new(0.5, 0.9),
		Speed = NumberRange.new(9 * strength, 15 * strength),
		SpreadAngle = Vector2.new(180, 6), -- outwards along the ground
		EmissionDirection = Enum.NormalId.Front,
		Drag = 5,
		RotSpeed = NumberRange.new(-60, 60),
		Rotation = NumberRange.new(0, 360),
	})
end

local function sparks(spot: Attachment, at: Vector3, color: Color3, count: number, speed: number)
	burst(spot, at, count, {
		Texture = "rbxasset://textures/particles/sparkles_main.dds",
		Color = ColorSequence.new(color, Color3.new(1, 1, 1)),
		LightEmission = 0.8,
		Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.9), NumberSequenceKeypoint.new(1, 0) }),
		Lifetime = NumberRange.new(0.6, 1.3),
		Speed = NumberRange.new(speed * 0.5, speed),
		SpreadAngle = Vector2.new(180, 180),
		Acceleration = Vector3.new(0, -14, 0),
		Drag = 2,
	})
end

local function neon(color: Color3, size: Vector3, at: CFrame, transparency: number, parent: Instance?): Part
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Cylinder
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Transparency = transparency
	part.Anchored = true
	part.CanCollide, part.CanTouch, part.CanQuery, part.CastShadow = false, false, false, false
	part.Size = size
	part.CFrame = at
	part.Parent = parent
	return part
end

---------------------------------------------------------------------------
-- The items on the wheel
---------------------------------------------------------------------------
type Prize = { model: Model, disc: Part, full: number, scale: number, turn: CFrame, middle: Vector3, color: Color3 }

local function still(model: Model)
	model:RemoveTag(DecorRig.TAG)
	for _, d in model:GetDescendants() do
		if d:IsA("ParticleEmitter") or d:IsA("Light") or d:IsA("Beam") or d:IsA("Sound") then
			d:Destroy()
		elseif d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide, d.CanTouch, d.CanQuery, d.CastShadow = false, false, false, false
		end
	end
end

local function makePrize(itemId: string): Prize?
	local item = Catalog.get(itemId)
	local model = ItemCard.buildPreview(itemId)
	if not item or not model then
		return nil
	end
	still(model)
	local color = Rarity.get(item.rarity or "Common").color
	local box, size = model:GetBoundingBox()
	-- What is flat is tipped up to be seen from the front.
	local flat = size.Y < 0.35 * math.min(size.X, size.Z)
	local prize: Prize = {
		model = model,
		disc = neon(color, Vector3.new(0.08, 2.2, 2.2), CFrame.new(), 0.45, nil),
		full = 1 / math.max(size.X, size.Y, size.Z),
		scale = 1,
		turn = if flat then CFrame.Angles(math.rad(-52), 0, 0) else CFrame.Angles(math.rad(-8), math.rad(-24), 0),
		middle = model:GetPivot():PointToObjectSpace(box.Position),
		color = color,
	}
	return prize
end

-- The middle of the item at `at`, its longest side this long.
local function putPrize(prize: Prize, at: CFrame, long: number)
	local scale = prize.full * long
	if math.abs(scale / prize.scale - 1) > 0.02 then
		prize.scale = scale
		prize.model:ScaleTo(scale)
	end
	prize.model:PivotTo(at * prize.turn * CFrame.new(-prize.middle * prize.scale))
end

local function dropPrize(prize: Prize)
	prize.model:Destroy()
	prize.disc:Destroy()
end

---------------------------------------------------------------------------
-- The camera of whoever opens it
---------------------------------------------------------------------------
type View = {
	before: CFrame, -- where the camera was, and the player with it
	stood: Vector3,
	humanoid: Humanoid,
	root: BasePart,
	start: CFrame, -- on its way from here since then, to the goal or back
	since: number,
	goal: CFrame,
	leaving: boolean,
}
local view: View? = nil
local viewSide = 1

-- Stands beside the player, on that side of the crates. Returns its place and how far it could go.
local function placeCamera(camera: Camera, crates: { CFrame }, side: number, ignore: { Instance }): (CFrame, number)
	local middle = Vector3.zero
	for _, at in crates do
		middle += at.Position / #crates
	end
	local front = crates[#crates].LookVector
	if #crates > 1 then
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local toPlayer = if root then Vector3.new(root.Position.X - middle.X, 0, root.Position.Z - middle.Z) else front
		front = if toPlayer.Magnitude > 1 then toPlayer.Unit else front
	end
	local way = (CFrame.Angles(0, math.rad(SIDE * side), 0) * front).Unit
	local across = Vector3.new(-way.Z, 0, way.X)
	-- How far they reach across the picture, up and down, and towards the camera
	local lo, hi, low, high, near = math.huge, -math.huge, math.huge, -math.huge, 0
	for _, at in crates do
		local from = at.Position - middle
		local x = from:Dot(across)
		lo, hi = math.min(lo, x), math.max(hi, x)
		low, high = math.min(low, from.Y), math.max(high, from.Y)
		near = math.max(near, from:Dot(way))
	end
	local ground = middle + across * (lo + hi) / 2 + Vector3.new(0, (low + high) / 2, 0)
	local aspect = camera.ViewportSize.X / math.max(camera.ViewportSize.Y, 1)
	local distance = math.min(CrateSpin.distance(aspect, camera.FieldOfView, (hi - lo) / 2, (high - low) / 2) + near, FARTHEST)
	local look = ground + Vector3.new(0, (CrateSpin.TOP + CrateSpin.BOTTOM) / 2, 0)
	local from = look + way * distance + Vector3.new(0, LIFT, 0)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.IgnoreWater = true
	-- From over the ground: what it looks at can be under it, to leave room for the words.
	local clear = ground + Vector3.new(0, 4.5, 0)
	local hit = workspace:Spherecast(clear, 0.6, from - clear, params)
	local far = if hit then math.max(hit.Distance - 0.3, CLOSEST) else (from - clear).Magnitude
	local place = clear + (from - clear).Unit * far
	return CFrame.lookAt(place, look:Lerp(clear, 1 - far / (from - clear).Magnitude)), far
end

-- Where the camera was, moved along with the player.
local function back(v: View): CFrame
	return if v.root.Parent then v.before + (v.root.Position - v.stood) else v.before
end

local function freeView()
	local v, camera = view, workspace.CurrentCamera
	view = nil
	if v and camera and camera.CameraType == Enum.CameraType.Scriptable then
		camera.CFrame = back(v)
		camera.CameraType = Enum.CameraType.Custom
	end
end

local function leaveView()
	if view and not view.leaving then
		view.start, view.since, view.leaving = workspace.CurrentCamera.CFrame, os.clock(), true
	end
end

-- Takes the camera to the newest of your crates and those round it. Returns where it goes.
local function watch(): CFrame
	local camera = workspace.CurrentCamera
	local newest = shows[#shows]
	local crates = {}
	for _, one in shows do
		if one == newest or not one.leaving and (one.at.Position - newest.at.Position).Magnitude < NEAR then
			table.insert(crates, one.at)
		end
	end
	local character = player.Character
	local ignore: { Instance } = if character then { character } else {}
	local goal, far = placeCamera(camera, crates, viewSide, ignore)
	local other, farOther = placeCamera(camera, crates, -viewSide, ignore)
	-- With the camera there already, only a much better view is worth going to the other side.
	if farOther > far + (if view then 4 else 0.5) then
		goal, viewSide = other, -viewSide
	end

	local v = view
	if v then
		v.start, v.since, v.goal, v.leaving = camera.CFrame, os.clock(), goal, false
		return goal
	end
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if camera.CameraType == Enum.CameraType.Custom and humanoid and root then
		view = { before = camera.CFrame, stood = root.Position, humanoid = humanoid, root = root, start = camera.CFrame, since = os.clock(), goal = goal, leaving = false }
		camera.CameraType = Enum.CameraType.Scriptable
	end
	return goal
end

local function stepView()
	local v, camera = view, workspace.CurrentCamera
	if not v then
		return
	elseif player:GetAttribute("InMinigame") or camera.CameraType ~= Enum.CameraType.Scriptable then
		view = nil -- something else has it now
		return
	elseif not v.root.Parent or v.humanoid.Health <= 0 or not mayOpen() then
		freeView()
		return
	end
	if not v.leaving and os.clock() - v.since > FREE_AFTER and (v.humanoid.MoveDirection.Magnitude > 0.1 or v.humanoid.Jump) then
		leaveView()
	end
	local x = (os.clock() - v.since) / CAMERA_SECONDS
	if v.leaving and x >= 1 then
		freeView()
	else
		camera.CFrame = v.start:Lerp(if v.leaving then back(v) else v.goal, ease(x))
	end
end

---------------------------------------------------------------------------
-- All of yours together
---------------------------------------------------------------------------
local stepping: RBXScriptConnection? = nil

local function looking(): boolean
	return view ~= nil and not view.leaving
end

-- How many of them aren't on their way out.
local function staying(): number
	local n = 0
	for _, one in shows do
		n += if one.leaving then 0 else 1
	end
	return n
end

local function step()
	local ok, problem = (pcall :: any)(stepView)
	if not ok then
		warn("[CrateShow] " .. tostring(problem))
		freeView()
	end
	local spinning = false
	for _, one in shows do
		spinning = spinning or one.spinning
	end
	local newest = shows[#shows]
	if newest and looking() then
		local left = if CrateShow.full() then 0 else State.current.crates[newest.crateId] or 0
		CrateWords.buttons(spinning, left, not spinning)
	else
		CrateWords.buttons(false, 0, false)
		CrateWords.passing(nil)
	end
	local words = CrateWords.step(looking())
	if not words and #shows == 0 and not view and stepping then
		stepping:Disconnect()
		stepping = nil
	end
end

-- What the others read over the crate.
local function sign(at: Vector3, item: Catalog.Item, who: string)
	local gui = player:FindFirstChildOfClass("PlayerGui")
	if not gui then
		return
	end
	local spot = spotAt(at)
	local board = Instance.new("BillboardGui")
	board.Name = "FV_CrateSign"
	board.Adornee = spot
	board.Size = UDim2.fromOffset(280, 64)
	board.MaxDistance = 90
	board.LightInfluence = 0
	board.ResetOnSpawn = false
	board.Parent = gui
	local rarity = Rarity.get(item.rarity or "Common")
	local function line(text: string, size: number, y: number, color: Color3)
		local label = C.label({ Text = text, FontFace = Theme.Fonts.headingHeavy, TextSize = size, TextColor3 = color, TextWrapped = false, TextXAlignment = Enum.TextXAlignment.Center, Position = UDim2.fromOffset(0, y), Size = UDim2.new(1, 0, 0, size + 6), Parent = board })
		Theme.textStroke(label, Theme.Colors.ink, 2, 0)
	end
	line(who .. " got", 15, 4, Color3.new(1, 1, 1))
	line(item.name, 22, 26, Theme.tint(rarity.color, 0.25))
	Debris:AddItem(board, CrateSpin.HOLD + CrateSpin.LEAVE)
	Debris:AddItem(spot, CrateSpin.HOLD + CrateSpin.LEAVE)
end

---------------------------------------------------------------------------
-- The show
---------------------------------------------------------------------------
type Info = { userId: number, crateId: string, itemId: string, at: CFrame }

local function rootOf(userId: number): BasePart?
	local who = Players:GetPlayerByUserId(userId)
	local character = who and who.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

-- For a crate without a clip: how high it is over the ground.
local function fallen(t: number): number
	if t < CrateSpin.LAND then
		return FALL * (1 - (t / CrateSpin.LAND) ^ 2)
	elseif t < CrateSpin.AGAIN then
		local x = (t - CrateSpin.LAND) / (CrateSpin.AGAIN - CrateSpin.LAND)
		return 6 * x * (1 - x)
	end
	return 0
end

local function run(info: Info, me: Mine?, clean: { any })
	local crate = Catalog.CRATES_BY_ID[info.crateId]
	local item = Catalog.get(info.itemId)
	if not crate or not item then
		return
	end
	local rarity = Rarity.get(item.rarity or "Common")
	local ground = info.at.Position
	local spot = spotAt(ground + Vector3.new(0, 3, 0))
	table.insert(clean, spot)

	local model = Models.buildCrate(info.crateId)
	model:RemoveTag(DecorRig.TAG) -- it plays its own clip here
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide, d.CanTouch, d.CanQuery = false, false, false
		end
	end
	table.insert(clean, model)
	local inside = CrateInside.dress(model)

	-- The front of it all looks at the camera.
	local base = info.at * CFrame.Angles(0, math.rad(SIDE), 0)
	if me then
		local from = watch().Position
		base = CFrame.lookAt(ground, Vector3.new(from.X, ground.Y, from.Z))
	end

	model:PivotTo(base + Vector3.new(0, FALL, 0))
	model.Parent = workspace
	DecorClips.play(model, "Crate_Lid_Open") -- open and swaying, once the drop is over
	local track = DecorClips.play(model, "Crate_Drop")
	if track then
		model:PivotTo(base)
	end

	-- Everything that can be in it, one a frame while the crate still falls.
	local ids = {}
	for _, odd in Catalog.crateOdds(crate) do
		table.insert(ids, odd.item.id)
	end
	local order = CrateSpin.order(ids, info.itemId, rng)
	local slots = math.min(#order, CrateSpin.SLOTS)
	local prizes: { [number]: Prize } = {}
	table.insert(clean, function()
		for _, prize in prizes do
			dropPrize(prize)
		end
	end)
	local making = 0
	local function makeNext()
		making += 1
		if making <= #order then
			local prize = makePrize(order[making])
			if prize then
				prizes[making - 1] = prize
			end
		end
	end

	local spin = PrizeSpin.plan(CrateSpin.PACE)
	local chosenAt = CrateSpin.WHEEL + spin.total
	local shownAt = chosenAt + CrateSpin.REVEAL
	local leaveAt = shownAt + CrateSpin.HOLD
	local t, heard, lastTick = 0, math.round(spin.start), 0
	local did: { [string]: boolean } = {}
	-- True once, when it is time for that.
	local function due(name: string, at: number): boolean
		if t < at or did[name] then
			return false
		end
		did[name] = true
		return true
	end

	local rate = 1
	while t < leaveAt + CrateSpin.SINK do
		local dt = math.min(RunService.RenderStepped:Wait(), 0.05)
		makeNext()
		local wanted = if me and t < chosenAt then me.rate else 1
		if wanted ~= rate then
			rate = wanted
			if track then
				track:AdjustSpeed(rate)
			end
		end
		t += dt * rate
		if me and me.closing and t < leaveAt then
			t = leaveAt
		end
		if t >= leaveAt then
			model:PivotTo(base - Vector3.new(0, CrateSpin.sunk(t - leaveAt), 0))
		elseif not track then
			model:PivotTo(base + Vector3.new(0, fallen(t), 0))
		end

		if due("land", CrateSpin.LAND) then
			dust(spot, ground, 1)
			play(spot, SoundIds.PosterWheel, 0.9, 0.7, CLUNK)
		end
		if due("again", CrateSpin.AGAIN) then
			dust(spot, ground, 0.55)
			play(spot, SoundIds.PosterWheel, 0.45, 0.85, CLUNK)
		end
		if due("open", CrateSpin.OPEN) then
			inside.open()
			-- White, so that it gives nothing away.
			sparks(spot, ground + Vector3.new(0, 3.6, 0), Color3.fromRGB(255, 236, 170), 40, 16)
			play(spot, SoundIds.PosterWheel, 0.8, 1.1, CLUNK)
		end

		-- The wheel. After it has stopped, all but the chosen one sink back into the crate.
		if t >= CrateSpin.WHEEL and t < shownAt then
			local left = spin.at(math.min(t - CrateSpin.WHEEL, spin.total))
			local out = overshoot((t - CrateSpin.WHEEL) / CrateSpin.RISE) * (1 - ease((t - chosenAt) / CrateSpin.REVEAL))
			for i = 0, #order - 1 do
				local prize = prizes[i]
				if not prize then
					continue
				end
				-- How far from the top it is: the round that is nearest to it.
				local offset = (i - left + #order / 2) % #order - #order / 2
				local there = math.abs(offset) <= slots / 2
				if i == 0 and t >= chosenAt then
					there = false -- below
				end
				local parent = if there then workspace else nil
				if prize.model.Parent ~= parent then
					prize.model.Parent = parent
					prize.disc.Parent = parent
				end
				if there then
					local x, y, front = CrateSpin.slot(offset, slots, out)
					local at = base * CFrame.new(-x, y, -0.7 * front)
					local long = CrateSpin.ITEM * (1 + (CrateSpin.FRONT - 1) * front)
					putPrize(prize, at, long)
					local wide = long * 1.12
					prize.disc.Size = Vector3.new(0.08, wide, wide)
					prize.disc.CFrame = at * CFrame.new(0, 0, long * 0.5) * CFrame.Angles(0, math.rad(90), 0)
				end
			end
			local at = math.round(left)
			if at ~= heard and t < chosenAt then
				heard = at
				if me and shows[#shows] == me and looking() then
					CrateWords.passing(order[at % #order + 1])
				end
				if os.clock() - lastTick > 0.06 then -- a fast wheel skips some
					lastTick = os.clock()
					local slowed = math.clamp((t - CrateSpin.WHEEL) / CrateSpin.PACE.seconds, 0, 1)
					play(spot, SoundIds.PosterWheel, 0.35 + 0.25 * slowed, 1.25 - 0.35 * slowed, TICK)
				end
			end
		end

		if due("clear", shownAt) then
			for i = 1, #order - 1 do
				if prizes[i] then
					dropPrize(prizes[i])
					prizes[i] = nil
				end
			end
		end

		if prizes[0] and due("home", leaveAt + CrateSpin.LEAVE) then
			dropPrize(prizes[0])
			prizes[0] = nil
		end

		-- The one that was picked
		local won = prizes[0]
		if won and t >= chosenAt then
			local _, top = CrateSpin.slot(0, slots, 1)
			if due("won", chosenAt) then
				won.model.Parent = workspace
				won.disc.Parent = nil
				local middle = base * Vector3.new(0, CrateSpin.WON_AT, -1.2)
				play(spot, SoundIds.PosterWheel, 0.8, 1, CLUNK)
				sparks(spot, middle, rarity.color, 24 + 22 * rarity.order, 14 + 3 * rarity.order)
				local ring = neon(rarity.color, Vector3.new(0.1, 1, 1), CFrame.new(ground + Vector3.new(0, 0.3, 0)) * CFrame.Angles(0, 0, math.rad(90)), 0.3, workspace)
				Theme.tween(ring, 0.8, { Size = Vector3.new(0.05, 22, 22), Transparency = 1 }, Enum.EasingStyle.Quart)
				Debris:AddItem(ring, 0.9)
				if rarity.order >= 3 then
					play(spot, SoundIds.StandoffSting, 0.5, 1)
					local width = 1.5 + rarity.order * 0.6
					local beam = neon(rarity.color, Vector3.new(60, width, width), CFrame.new(ground + Vector3.new(0, 30, 0)) * CFrame.Angles(0, 0, math.rad(90)), 0.55, workspace)
					Theme.tween(beam, CrateSpin.HOLD, { Size = Vector3.new(60, 0.2, 0.2), Transparency = 1 }, Enum.EasingStyle.Quad)
					Debris:AddItem(beam, CrateSpin.HOLD + 0.1)
				end
				if me then
					me.spinning = false
					if shows[#shows] == me then
						CrateWords.passing(nil)
					end
					CrateWords.won(info.itemId, looking() and staying() == 1)
				else
					local who = Players:GetPlayerByUserId(info.userId)
					sign(ground + Vector3.new(0, 10.2, 0), item, if who then who.DisplayName else "Somebody")
				end
			end
			local up = overshoot((t - chosenAt) / CrateSpin.REVEAL)
			local at = (base * CFrame.new(0, top, -0.7)):Lerp(base * CFrame.new(0, CrateSpin.WON_AT, -1.4), up)
			local long = CrateSpin.ITEM * CrateSpin.FRONT + (CrateSpin.WON - CrateSpin.ITEM * CrateSpin.FRONT) * up
			local bob = math.sin((t - chosenAt) * 2.4) * 0.12
			at *= CFrame.new(0, bob, 0) * CFrame.Angles(0, math.max(0, t - shownAt) * 0.9, 0)
			-- Home with whoever opened it
			local away = ease((t - leaveAt) / CrateSpin.LEAVE)
			local root = if away > 0 then rootOf(info.userId) else nil
			if away > 0 then
				at = CFrame.new(at.Position:Lerp(if root then root.Position else at.Position, away)) * at.Rotation
				long *= 1 - 0.9 * away
			end
			putPrize(won, at, long)
		end

		if due("leave", leaveAt) then
			if me then
				me.leaving = true
				if staying() == 0 then
					leaveView()
				end
			end
			inside.close()
			dust(spot, ground, 0.8)
		end
		if due("under", leaveAt + CrateSpin.SINK - CrateSpin.FADE) then
			dust(spot, ground, 0.55)
			-- On an upper floor or a slope some of it can still be seen.
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") and d.Transparency < 1 then
					Theme.tween(d, CrateSpin.FADE, { Transparency = 1 })
				end
			end
		end
	end
end

local function show(info: Info)
	local me: Mine? = nil
	if info.userId == player.UserId then
		me = { crateId = info.crateId, at = info.at, rate = 1, spinning = true, closing = false, leaving = false }
		table.insert(shows, me :: Mine)
		stepping = stepping or RunService.RenderStepped:Connect(step)
	else
		if others >= (if PhoneMode.level() >= 2 then 0 else OTHERS) then
			return
		end
		others += 1
	end
	local clean: { any } = {}
	local ok, problem = (xpcall :: any)(run, debug.traceback, info, me, clean)
	for _, thing in clean do
		if type(thing) == "function" then
			pcall(thing)
		else
			thing:Destroy()
		end
	end
	if not ok then
		warn("[CrateShow] " .. tostring(problem)) -- the item is the player's either way
	end
	if me then
		table.remove(shows, table.find(shows, me))
		if staying() == 0 then
			leaveView()
		end
	else
		others -= 1
	end
end

function CrateShow.mine(): boolean
	return asking or #shows > 0
end

function CrateShow.watching(): boolean
	return asking or looking()
end

function CrateShow.full(): boolean
	return #shows >= (if PhoneMode.level() >= 2 then MINE_SLOW else MINE)
end

function CrateShow.setBottom(fn: () -> number)
	bottom = fn
end

-- The next of the pile, as soon as the last one is out of your arms.
local function holdNext(crateId: string)
	local character = player.Character
	if (State.current.crates[crateId] or 0) > 0 and character and not character:FindFirstChildOfClass("Tool") and mayOpen() then
		Net.request("HoldCrate", { crateId = crateId })
	end
end

function CrateShow.open(crateId: string)
	if asking or not mayOpen() then
		return
	elseif CrateShow.full() then
		Notifications.show("That's as many crates as can be open at once. Wait for one to finish.", "info")
		return
	end
	asking = true
	Window.close()
	local result = Net.call("OpenCrate", { crateId = crateId })
	-- The show comes with an event of its own, just before the answer.
	task.wait()
	asking = false
	if result.ok then
		task.delay(CrateSpin.LAND, holdNext, crateId)
	end
end

function CrateShow.start(who: Player, may: () -> boolean)
	player, mayOpen = who, may
	CrateWords.start({
		skip = function()
			for _, one in shows do
				one.rate = SKIP
			end
		end,
		another = function()
			local newest = shows[#shows]
			if newest then
				CrateShow.open(newest.crateId)
			end
		end,
		done = function()
			for _, one in shows do
				one.closing = true
			end
			CrateWords.clear()
		end,
		bottom = function()
			return bottom()
		end,
	})
	Net.CrateOpened:Connect(function(info)
		if type(info.crateId) == "string" and type(info.itemId) == "string" and typeof(info.at) == "CFrame" then
			task.spawn(show, info)
		end
	end)
end

return CrateShow
