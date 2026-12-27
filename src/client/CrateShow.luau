--!strict
-- A crate opening in the world, for whoever opens it and everybody near. It drops to the ground,
-- bounces, rattles and throws its lid open (the clip Crate_Drop). A wheel of everything that can
-- be inside rises out of it, turns, slows down and stops with the item the server has picked at
-- the top, which then comes to the front. When things happen is in UI/CrateSpin.luau.
--
--   CrateShow.start(player, mayOpen)   once. mayOpen() is false while something else goes on
--   CrateShow.open(crateId)            asks the server to open one of yours
--   CrateShow.mine() -> boolean        yours is opening now
--
-- The item is already yours when the show begins (server CrateService). Your camera goes round to
-- see it all, and is yours again as soon as you walk off.
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local DecorClips = require(script.Parent.DecorClips)
local Net = require(script.Parent.Net)
local PhoneMode = require(script.Parent.PhoneMode)
local State = require(script.Parent.State)
local C = require(script.Parent.UI.Components)
local CrateSpin = require(script.Parent.UI.CrateSpin)
local ItemCard = require(script.Parent.UI.ItemCard)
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
local OTHERS = 2 -- other people's crates at once; no more on a phone that is slow
local SKIP = 6 -- times as fast
local FALL = 13 -- studs, for a crate that has no clip

-- One uploaded file (assets/audio/make_poster_wheel_audio.py).
local TICK, CLUNK = NumberRange.new(0, 0.2), NumberRange.new(0.3, 0.9)

local player: Player = Players.LocalPlayer
local mayOpen: () -> boolean = function()
	return true
end
local rng = Random.new()
local mine, asking = false, false
local others = 0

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
type Shot = { free: () -> (), step: (seconds: number) -> (), leave: () -> () }

-- Stands beside the player, on the side with the better view. Returns its place and what it looks at.
local function placeCamera(camera: Camera, at: CFrame, side: number, ignore: { Instance }): (CFrame, number)
	local aspect = camera.ViewportSize.X / math.max(camera.ViewportSize.Y, 1)
	local distance = CrateSpin.distance(aspect, camera.FieldOfView)
	local look = at.Position + Vector3.new(0, (CrateSpin.TOP + CrateSpin.BOTTOM) / 2, 0)
	local way = (CFrame.Angles(0, math.rad(SIDE * side), 0) * at.LookVector).Unit
	local from = look + way * distance + Vector3.new(0, LIFT, 0)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.IgnoreWater = true
	-- From over the ground: what it looks at can be under it, to leave room for the words.
	local clear = at.Position + Vector3.new(0, 4.5, 0)
	local hit = workspace:Spherecast(clear, 0.6, from - clear, params)
	local far = if hit then math.max(hit.Distance - 0.3, CLOSEST) else (from - clear).Magnitude
	local place = clear + (from - clear).Unit * far
	return CFrame.lookAt(place, look:Lerp(clear, 1 - far / (from - clear).Magnitude)), far
end

local function takeCamera(at: CFrame, ignore: { Instance }): (Shot?, number)
	local camera = workspace.CurrentCamera
	local right, farRight = placeCamera(camera, at, 1, ignore)
	local left, farLeft = placeCamera(camera, at, -1, ignore)
	local side = if farLeft > farRight + 0.5 then -1 else 1
	local goal = if side == 1 then right else left
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not camera or camera.CameraType ~= Enum.CameraType.Custom or not humanoid or not root then
		return nil, side
	end

	local before, stood = camera.CFrame, root.Position
	local start, held = before, true
	local leaving: number? = nil
	camera.CameraType = Enum.CameraType.Scriptable

	-- Where it was, moved along with the player.
	local function back(): CFrame
		return if root.Parent then before + (root.Position - stood) else before
	end
	local function done()
		held = false
		if camera.CameraType == Enum.CameraType.Scriptable then
			camera.CFrame = back()
			camera.CameraType = Enum.CameraType.Custom
		end
	end
	local shot: Shot
	shot = {
		step = function(seconds)
			if not held then
				return
			end
			if player:GetAttribute("InMinigame") or camera.CameraType ~= Enum.CameraType.Scriptable then
				held = false -- something else has it now
				return
			elseif not root.Parent or humanoid.Health <= 0 or not mayOpen() then
				done()
				return
			end
			if not leaving and seconds > FREE_AFTER and (humanoid.MoveDirection.Magnitude > 0.1 or humanoid.Jump) then
				shot.leave()
			end
			if leaving then
				local x = (os.clock() - leaving) / CAMERA_SECONDS
				if x >= 1 then
					done()
				else
					camera.CFrame = start:Lerp(back(), ease(x))
				end
			else
				camera.CFrame = before:Lerp(goal, ease(seconds / CAMERA_SECONDS))
			end
		end,
		leave = function()
			if held and not leaving then
				start, leaving = camera.CFrame, os.clock()
			end
		end,
		free = function()
			if held then
				done()
			end
		end,
	}
	return shot, side
end

---------------------------------------------------------------------------
-- The words of whoever opens it
---------------------------------------------------------------------------
type Words = { passing: (itemId: string) -> (), won: (itemId: string, left: number, again: () -> (), close: () -> ()) -> (), close: () -> () }

local function makeWords(skip: () -> ()): Words
	local gui, root = C.screen("FV_CrateShow", 30)
	local stack = C.frame({ Name = "Stack", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -76), Size = UDim2.fromOffset(620, 190), Parent = root })
	local list = Theme.list(stack, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center)
	list.VerticalAlignment = Enum.VerticalAlignment.Bottom
	local name = C.label({
		Name = "ItemName",
		Text = "",
		FontFace = Theme.Fonts.headingHeavy,
		TextSize = 30,
		TextColor3 = Color3.new(1, 1, 1),
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		Size = UDim2.new(1, 0, 0, 40),
		LayoutOrder = 1,
		Parent = stack,
	})
	local edge = Theme.textStroke(name, Theme.Colors.ink, 3, 0)
	local buttons = C.frame({ Name = "Buttons", Size = UDim2.new(1, 0, 0, 46), LayoutOrder = 3, Parent = stack })
	Theme.list(buttons, Enum.FillDirection.Horizontal, 12, Enum.HorizontalAlignment.Center)
	local function button(text: string, style: string, width: number, onClick: () -> ())
		C.button({ Name = "Button", text = text, style = style, art = true, font = Theme.Fonts.western, textSize = 18, Size = UDim2.fromOffset(width, 46), Parent = buttons, onClick = onClick })
	end
	button("Skip", "wood", 110, skip)

	return {
		passing = function(itemId)
			local item = Catalog.get(itemId)
			if item then
				name.Text = item.name
				name.TextColor3 = Theme.tint(Rarity.get(item.rarity or "Common").color, 0.25)
			end
		end,
		won = function(itemId, left, again, close)
			for _, child in buttons:GetChildren() do
				if child:IsA("GuiObject") then
					child:Destroy()
				end
			end
			local item = Catalog.get(itemId) :: Catalog.Item
			local rarity = Rarity.get(item.rarity or "Common")
			name.Text = item.name
			name.TextColor3 = Color3.new(1, 1, 1)
			if edge and edge:IsA("UIStroke") then
				edge.Color = rarity.darkColor
			end
			name.TextSize = 30
			Theme.tween(name, 0.35, { TextSize = 42 }, Enum.EasingStyle.Back)
			name.Size = UDim2.new(1, 0, 0, 50)
			local pills = C.frame({ Name = "Pills", Size = UDim2.new(1, 0, 0, 30), LayoutOrder = 2, Parent = stack })
			Theme.list(pills, Enum.FillDirection.Horizontal, 10, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
			C.rarityPill(rarity.name, { textSize = 17, LayoutOrder = 1, Parent = pills })
			C.woodPill("Added to your inventory", { Name = "Added", textSize = 16, LayoutOrder = 2, Parent = pills })
			if left > 0 then
				button(string.format("Open another (%d left)", left), "gold", 250, again)
			end
			button("Done", "wood", 110, close)
		end,
		close = function()
			Theme.tween(stack, 0.3, { Position = UDim2.new(0.5, 0, 1, 240) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			Debris:AddItem(gui, 0.35)
		end,
	}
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

local function run(info: Info, isMine: boolean, clean: { any })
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

	local shot: Shot? = nil
	local side = 1
	if isMine then
		shot, side = takeCamera(info.at, { player.Character :: any })
		if shot then
			table.insert(clean, shot.free)
		end
	end
	-- The front of it all looks at the camera.
	local base = info.at * CFrame.Angles(0, math.rad(SIDE * side), 0)

	model:PivotTo(base + Vector3.new(0, FALL, 0))
	model.Parent = workspace
	DecorClips.play(model, "Crate_Lid_Open") -- open and swaying, once the drop is over
	local track = DecorClips.play(model, "Crate_Drop")
	if track then
		model:PivotTo(base)
	end

	local rate = 1
	local words = nil :: Words?
	local closing = false
	local again = false
	if isMine then
		words = makeWords(function()
			rate = SKIP
		end)
		table.insert(clean, (words :: Words).close)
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
	local t, turned, heard, lastTick = 0, 0, math.round(spin.start), 0
	local did: { [string]: boolean } = {}
	-- True once, when it is time for that.
	local function due(name: string, at: number): boolean
		if t < at or did[name] then
			return false
		end
		did[name] = true
		return true
	end

	while t < leaveAt + CrateSpin.LEAVE do
		local dt = math.min(RunService.RenderStepped:Wait(), 0.05)
		makeNext()
		if rate ~= 1 and t >= chosenAt then
			rate = 1
			if track then
				track:AdjustSpeed(1)
			end
		elseif track and rate ~= 1 then
			track:AdjustSpeed(rate)
		end
		t += dt * rate
		turned += dt
		if closing and t < leaveAt then
			t = math.max(t, leaveAt)
		end
		if shot then
			shot.step(turned)
		end
		if not track then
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
				if words then
					words.passing(order[at % #order + 1])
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
				if words then
					local left = State.current.crates[info.crateId] or 0
					words.won(info.itemId, left, function()
						closing, again = true, true
					end, function()
						closing = true
					end)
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
			if shot then
				shot.leave()
			end
			dust(spot, ground + Vector3.new(0, 1, 0), 0.8)
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") and d.Transparency < 1 then
					Theme.tween(d, CrateSpin.LEAVE, { Transparency = 1 })
				end
			end
		end
	end
	-- The camera may still be on its way back.
	local waited = 0
	while shot and waited < CAMERA_SECONDS do
		waited += RunService.RenderStepped:Wait()
		shot.step(turned + waited)
	end
	if isMine and again then
		task.defer(CrateShow.open, info.crateId)
	elseif isMine and (State.current.crates[info.crateId] or 0) > 0 then
		local character = player.Character
		if character and not character:FindFirstChildOfClass("Tool") and mayOpen() then
			task.spawn(Net.request, "HoldCrate", { crateId = info.crateId }) -- the next of the pile
		end
	end
end

local function show(info: Info)
	local isMine = info.userId == player.UserId
	if isMine then
		mine, asking = true, false
	else
		if others >= (if PhoneMode.level() >= 2 then 0 else OTHERS) then
			return
		end
		others += 1
	end
	local clean: { any } = {}
	local ok, problem = (xpcall :: any)(run, debug.traceback, info, isMine, clean)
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
	if isMine then
		mine = false
	else
		others -= 1
	end
end

function CrateShow.mine(): boolean
	return mine or asking
end

function CrateShow.open(crateId: string)
	if CrateShow.mine() or not mayOpen() then
		return
	end
	asking = true
	Window.close()
	Net.call("OpenCrate", { crateId = crateId })
	-- The show comes with an event of its own, just before the answer.
	task.wait()
	asking = false
end

function CrateShow.start(who: Player, may: () -> boolean)
	player, mayOpen = who, may
	Net.CrateOpened:Connect(function(info)
		if type(info.crateId) == "string" and type(info.itemId) == "string" and typeof(info.at) == "CFrame" then
			task.spawn(show, info)
		end
	end)
end

return CrateShow
