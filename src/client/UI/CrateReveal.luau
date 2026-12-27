-- The crate opening reveal: the crate shakes, bursts in rarity-coloured light,
-- then the won decoration spins into view with its name and rarity.
--   CrateReveal.play({ crateId, itemId, rarity, count })   (queued if one is already showing)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local Viewport = require(script.Parent.Viewport)
local ItemCard = require(script.Parent.ItemCard)
local Maid = require(script.Parent.Parent.Maid)

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Rarity = require(Shared.Config.Rarity)
local Catalog = require(Shared.Config.Catalog)
local Models = require(Shared.Models)

local CrateReveal = {}
local Colors = Theme.Colors
local Fonts = Theme.Fonts

-- The stage, with the title above it and the name, rarity and button below it.
local STAGE = 360
local ABOVE, BELOW = 46, 144
-- Kept free at the screen's edges; a phone's home bar is at the bottom.
local TOP, BOTTOM = 16, 40

-- How big the stage is and where its middle goes on a screen this tall. In the
-- middle at full size where there is room, higher up and smaller where there isn't.
function CrateReveal.fit(height: number): (number, number)
	local size = math.min(1, (height - TOP - BOTTOM) / (ABOVE + STAGE + BELOW))
	return size, math.min(height / 2 + 4, height - BOTTOM - (STAGE / 2 + BELOW) * size)
end

local root: Frame? = nil
local queue: { any } = {}
local playing = false

local function ensureScreen(): Frame
	if not root then
		local _, r = C.screen("FV_CrateReveal", 40, true)
		root = r
	end
	return root :: Frame
end

local function playOne(info: { [string]: any })
	local screen = ensureScreen()
	local maid = Maid.new()
	local item = Catalog.get(info.itemId)
	local crate = Catalog.CRATES_BY_ID[info.crateId]
	local rarityInfo = Rarity.get(info.rarity or (item and item.rarity) or "Common")
	local color = rarityInfo.color
	local order = rarityInfo.order
	local done = false

	local overlay = maid:give(C.make("TextButton", {
		Name = "Reveal",
		Text = "",
		Modal = true, -- frees the mouse in first person
		AutoButtonColor = false,
		BackgroundColor3 = Colors.dim,
		BackgroundTransparency = 1,
		BorderSizePixel = 0,
		Size = UDim2.fromScale(1, 1),
		ZIndex = 1,
		Parent = screen,
	}))
	Theme.tween(overlay, 0.3, { BackgroundTransparency = 0.18 })

	local stage = C.frame({
		Name = "Stage",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 0.5, 4),
		Size = UDim2.fromOffset(STAGE, STAGE),
		ZIndex = 2,
		Parent = overlay,
	})
	local stageScale = Instance.new("UIScale")
	stageScale.Parent = stage
	local function fit()
		local height = screen.AbsoluteSize.Y / C.currentScale
		if done or height <= 1 then
			return
		end
		local size, middle = CrateReveal.fit(height)
		stageScale.Scale = size
		stage.Position = UDim2.new(0.5, 0, 0, middle)
	end
	maid:give(screen:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit))
	fit()

	local title = C.label({
		Name = "Title",
		Text = "Opening " .. (if crate then crate.name else "Crate") .. "...",
		FontFace = Fonts.headingHeavy,
		TextSize = 30,
		TextColor3 = Colors.white,
		TextStrokeColor3 = Colors.dim,
		TextStrokeTransparency = 0.3,
		TextXAlignment = Enum.TextXAlignment.Center,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 0, -6),
		Size = UDim2.new(1, 200, 0, 40),
		ZIndex = 6,
		Parent = stage,
	})

	-- light rays behind everything (hidden until the burst)
	local rays = C.frame({
		Name = "Rays",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(0, 0),
		ZIndex = 2,
		Parent = stage,
	})
	local rayCount = 10 + order * 2
	for i = 1, rayCount do
		local ray = C.frame({
			Name = "Ray" .. i,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(i % 2 == 0 and 26 or 14, 1100),
			Rotation = (i - 1) * (180 / rayCount),
			BackgroundTransparency = 0,
			BackgroundColor3 = color,
			ZIndex = 2,
			Parent = rays,
		})
		local g = Instance.new("UIGradient")
		g.Rotation = 90
		g.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.35, 0.75),
			NumberSequenceKeypoint.new(0.5, 0.35),
			NumberSequenceKeypoint.new(0.65, 0.75),
			NumberSequenceKeypoint.new(1, 1),
		})
		g.Parent = ray
	end
	rays.Visible = false

	-- the crate, with a pulsing gold glow
	local glow = C.glow(stage, Colors.white, { Size = UDim2.fromScale(0.8, 0.8), ZIndex = 3 })
	local crateHolder = C.frame({
		Name = "CrateHolder",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(270, 270),
		ZIndex = 4,
		Parent = stage,
	})
	local group = "reveal" .. tostring(os.clock())
	Viewport.setGroupActive(group, true)
	maid:give(function()
		Viewport.cancelGroup(group)
	end)
	local crateModel = Models.buildCrate(info.crateId)
	local rigged = crateModel:FindFirstChildOfClass("AnimationController") ~= nil -- its clip does the shaking
	Viewport.createNow(crateHolder, function()
		return crateModel
	end, { clip = "Crate_Open", group = group, spin = false, yaw = 28, pitch = 22, zoom = 0.9, ZIndex = 4 })

	-- shake with rising intensity
	local t0 = os.clock()
	local SHAKE = 1.5 -- the lid of Crate_Open flies up just before
	local phase = "shake"
	local burst: Frame? = nil
	local flash: Frame? = nil
	maid:give(RunService.RenderStepped:Connect(function(dt)
		local t = os.clock() - t0
		if phase == "shake" then
			local k = math.clamp(t / SHAKE, 0, 1)
			local amp = if rigged then k * k * 4 else 2 + k * k * 12
			crateHolder.Position = UDim2.new(0.5, math.random(-100, 100) / 100 * amp, 0.5, math.random(-100, 100) / 100 * amp * 0.6)
			if not rigged then
				crateHolder.Rotation = math.sin(t * (18 + k * 30)) * (2 + k * 7)
			end
			local pulse = 0.8 + 0.08 * math.sin(t * 10) + k * 0.25
			glow.Size = UDim2.fromScale(pulse, pulse)
		else
			rays.Rotation = (rays.Rotation + dt * 14) % 360
		end
	end))

	task.wait(SHAKE)
	if done then
		return
	end
	phase = "reveal"
	crateHolder.Visible = false
	glow:Destroy()

	-- burst: an expanding ring of light and a screen flash
	local b = C.frame({
		Name = "Burst",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(40, 40),
		BackgroundTransparency = 0.05,
		BackgroundColor3 = Theme.shade(color, 0.35),
		ZIndex = 5,
		Parent = stage,
	})
	Theme.corner(b, 999)
	Theme.stroke(b, color, 6, 0)
	burst = b
	Theme.tween(b, 0.6, { Size = UDim2.fromOffset(900, 900), BackgroundTransparency = 1 }, Enum.EasingStyle.Quart)
	local bStroke = b:FindFirstChildOfClass("UIStroke")
	if bStroke then
		Theme.tween(bStroke, 0.6, { Transparency = 1 })
	end
	local f = C.frame({
		Name = "Flash",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 0.25,
		BackgroundColor3 = Theme.shade(color, 0.5),
		ZIndex = 7,
		Parent = overlay,
	})
	flash = f
	Theme.tween(f, 0.55, { BackgroundTransparency = 1 })
	task.delay(0.65, function()
		if burst then
			burst:Destroy()
		end
		if flash then
			flash:Destroy()
		end
	end)

	rays.Visible = true
	rays.Size = UDim2.fromOffset(0, 0)
	for _, ray in rays:GetChildren() do
		if ray:IsA("Frame") then
			ray.Size = UDim2.fromOffset(ray.Size.X.Offset, 0)
			Theme.tween(ray, 0.7, { Size = UDim2.fromOffset(ray.Size.X.Offset, 1100) }, Enum.EasingStyle.Quart)
		end
	end
	C.glow(stage, color, { Size = UDim2.fromScale(0.95, 0.95), ZIndex = 3 })

	-- the item
	local itemHolder = C.frame({
		Name = "ItemHolder",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(300, 300),
		ZIndex = 4,
		Parent = stage,
	})
	local itemScale = Instance.new("UIScale")
	itemScale.Scale = 0.2
	itemScale.Parent = itemHolder
	if item then
		Viewport.createNow(itemHolder, function()
			return ItemCard.buildPreview(item.id)
		end, { group = group, spin = true, speed = 40, ZIndex = 4 })
	end
	Theme.tween(itemScale, 0.55, { Scale = 1 }, Enum.EasingStyle.Back)

	-- sparkles for the rarer finds
	if order >= 3 then
		for i = 1, 8 + order * 4 do
			local star = C.frame({
				Name = "Star",
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(0.5, 0.5),
				Size = UDim2.fromOffset(10, 10),
				Rotation = 45,
				BackgroundTransparency = 0,
				BackgroundColor3 = if i % 3 == 0 then Colors.white else Theme.shade(color, 0.3),
				ZIndex = 6,
				Parent = stage,
			})
			local angle = math.random() * math.pi * 2
			local dist = 150 + math.random() * 220
			Theme.tween(star, 1.2 + math.random() * 0.6, {
				Position = UDim2.new(0.5, math.cos(angle) * dist, 0.5, math.sin(angle) * dist),
				BackgroundTransparency = 1,
				Rotation = 45 + math.random(-180, 180),
				Size = UDim2.fromOffset(4, 4),
			}, Enum.EasingStyle.Quart)
			task.delay(2, function()
				star:Destroy()
			end)
		end
	end

	title.Text = if order >= 5 then "Incredible find!" elseif order >= 4 then "Amazing!" elseif order >= 3 then "Nice find!" else "You found..."
	-- bright rarity colour on the dark backdrop, with a soft outline
	title.TextColor3 = Theme.shade(color, 0.25)

	local info2 = C.frame({
		Name = "Info",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 1, 4),
		Size = UDim2.fromOffset(620, 150),
		ZIndex = 6,
		Parent = stage,
	})
	Theme.list(info2, Enum.FillDirection.Vertical, 8, Enum.HorizontalAlignment.Center)
	local nameLabel = C.label({
		Name = "ItemName",
		Text = (if item then item.name else tostring(info.itemId)) .. (if type(info.count) == "number" and info.count > 1 then "  x" .. info.count else ""),
		FontFace = Fonts.headingHeavy,
		TextSize = 38,
		TextColor3 = Colors.white,
		TextStrokeColor3 = rarityInfo.darkColor,
		TextStrokeTransparency = 0,
		TextXAlignment = Enum.TextXAlignment.Center,
		Size = UDim2.new(1, 0, 0, 44),
		TextTransparency = 1,
		TextWrapped = false,
		LayoutOrder = 1,
		ZIndex = 6,
		Parent = info2,
	})
	Theme.tween(nameLabel, 0.4, { TextTransparency = 0 })
	C.rarityPill(rarityInfo.name, { textSize = 16, LayoutOrder = 2, ZIndex = 6, Parent = info2 })
	local finish
	C.button({
		Name = "Collect",
		text = "Added to inventory",
		style = "gold",
		art = true,
		font = Fonts.western,
		Size = UDim2.fromOffset(240, 48),
		textSize = 19,
		LayoutOrder = 3,
		ZIndex = 6,
		Parent = info2,
		onClick = function()
			finish()
		end,
	})

	local finished = Instance.new("BindableEvent")
	maid:give(finished)
	finish = function()
		if done then
			return
		end
		done = true
		Theme.tween(overlay, 0.25, { BackgroundTransparency = 1 })
		Theme.tween(stageScale, 0.25, { Scale = stageScale.Scale * 0.85 })
		task.delay(0.26, function()
			finished:Fire()
			maid:clean()
		end)
	end
	-- tapping the backdrop after the reveal also closes it
	maid:give(overlay.Activated:Connect(function()
		finish()
	end))
	finished.Event:Wait()
end

-- A purchase gets both a BuyCrate result and a CrateOpened event. The event
-- drives the reveal; the result is only used if the event never arrives.
local lastServerEvent = 0

function CrateReveal.fromServer(info: { [string]: any })
	lastServerEvent = os.clock()
	CrateReveal.play(info)
end

function CrateReveal.fromResult(requestStarted: number, info: { [string]: any })
	task.delay(1.5, function()
		if lastServerEvent < requestStarted then
			CrateReveal.play(info)
		end
	end)
end

function CrateReveal.play(info: { [string]: any })
	if type(info) ~= "table" or type(info.itemId) ~= "string" then
		return
	end
	table.insert(queue, info)
	if playing then
		return
	end
	playing = true
	task.spawn(function()
		while #queue > 0 do
			local nextInfo = table.remove(queue, 1)
			local ok, err = xpcall(playOne, debug.traceback, nextInfo)
			if not ok then
				warn("[CrateReveal] error:", err)
			end
		end
		playing = false
	end)
end

return CrateReveal
