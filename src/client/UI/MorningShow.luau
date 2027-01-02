--!strict
-- The moment the morning bonus starts: the sun comes up with the early bird in front of it, a
-- rooster crows, stars burst out and big words say what you get. Then the bird flies into its
-- sign in the corner (UI/MorningBonus.luau, which plays this). Never in the way of a click.
--   MorningShow.play(sign, onEnd) -> stop
--       onEnd(landed)   once: true when the bird reached the sign, false when it was cut short
--       stop()          takes it off the screen at once; after the end it does nothing
-- With "Reduce motion" on nothing flies, turns or bounces: it fades in and out.
-- Check: lune run tests/morning_show/check.luau
local Debris = game:GetService("Debris")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local DayCycle = require(Shared.DayCycle)
local RaceSounds = require(Shared.Config.RaceSounds)
local UIArt = require(Shared.Config.UIArt)
local SoundIds = require(Shared.Chase.SoundIds)

local Art = require(script.Parent.Art)
local C = require(script.Parent.Components)
local Theme = require(script.Parent.Theme)
local Motion = require(script.Parent.Parent.Training.Motion)
local PhoneMode = require(script.Parent.Parent.PhoneMode)
local SoundMix = require(script.Parent.Parent.SoundMix)

local MorningShow = {}

MorningShow.TITLE = "EARLY BIRD!"
MorningShow.LINE = string.format("Items come %dx as fast!", DayCycle.MORNING_PACE)

local ORDER = 30 -- as the level-up's banner
local WIDTH = 640
local BIRD, SUN = 170, 400
local HEIGHT_AT = 0.27 -- of the screen: the middle of the sun
local RAYS, RAY_LONG, RAY_WIDE = 12, 210, 26
local STARS = 22
local WORDS_AT, LINE_AT = 0.3, 0.55 -- seconds
local LEAVES_AT, FLIES = 3.4, 0.5
local CALM_FADE = 0.4
local CROW_VOLUME = 0.6

local GOLD, WARM = Color3.fromRGB(255, 214, 84), Color3.fromRGB(255, 190, 90)
local MIDDLE = Vector2.new(0.5, 0.5)

local function crow()
	local id = SoundIds.RaceEffects
	if not id or id == 0 then
		return
	end
	local sound = Instance.new("Sound")
	sound.Name = "MorningCrow"
	sound.SoundId = "rbxassetid://" .. id
	sound.Volume = CROW_VOLUME
	sound.PlaybackRegionsEnabled = true
	sound.PlaybackRegion = NumberRange.new(RaceSounds.crow[1][1], RaceSounds.crow[1][2])
	SoundMix.effect(sound)
	sound.Parent = SoundService
	sound:Play()
	Debris:AddItem(sound, 8)
end

local function scaled(frame: GuiObject, scale: number): UIScale
	return C.make("UIScale", { Scale = scale, Parent = frame })
end

-- Beams of light round the sun, widest in the middle and gone at the tips.
local function rays(parent: Instance): Frame
	local wheel = C.frame({ Name = "Rays", AnchorPoint = MIDDLE, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(RAY_LONG * 2, RAY_LONG * 2), ZIndex = 0, Parent = parent })
	for i = 1, RAYS / 2 do -- each one goes right through the middle
		local ray = C.frame({
			Name = "Ray",
			AnchorPoint = MIDDLE,
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(RAY_LONG * 2, RAY_WIDE),
			Rotation = (i - 1) * 360 / RAYS,
			BackgroundTransparency = 0,
			BackgroundColor3 = GOLD,
			Parent = wheel,
		})
		C.make("UIGradient", {
			Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.25), NumberSequenceKeypoint.new(1, 1) }),
			Parent = ray,
		})
	end
	return wheel
end

local function words(parent: Instance, name: string, text: string, size: number, y: number, color: Color3): TextLabel
	local label = C.label({
		Name = name,
		Text = text,
		FontFace = Theme.Fonts.headingHeavy,
		TextSize = size,
		TextColor3 = color,
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = false,
		AnchorPoint = MIDDLE,
		Position = UDim2.new(0.5, 0, 0.5, y),
		Size = UDim2.fromOffset(WIDTH, size + 14),
		ZIndex = 3,
		Parent = parent,
	})
	Theme.textStroke(label, Theme.Colors.ink, 4, 0)
	return label
end

local function burst(stage: Frame)
	local count = if PhoneMode.level() > 0 then STARS / 2 else STARS
	for i = 1, count do
		local size = math.random(44, 84)
		local star = Art.icon(stage, UIArt.Icons.Star, { Name = "Spark", AnchorPoint = MIDDLE, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(size, size), ZIndex = 0 })
		if not star then
			return -- not uploaded
		end
		local way = (i + math.random() * 0.6) / count * math.pi * 2
		local far = math.random(190, 380)
		local time = 0.9 + math.random() * 0.6
		Theme.tween(star, time, {
			Position = UDim2.new(0.5, math.cos(way) * far, 0.5, math.sin(way) * far * 0.75),
			Size = UDim2.fromOffset(0, 0),
			Rotation = math.random(-240, 240),
		}, Enum.EasingStyle.Quart)
		Debris:AddItem(star, time + 0.1)
	end
end

-- Everything in `stage` to this transparency; at once without a time.
local function fade(stage: Instance, to: number, time: number?)
	for _, inst in stage:GetDescendants() do
		local prop = if inst:IsA("TextLabel") then "TextTransparency" elseif inst:IsA("ImageLabel") then "ImageTransparency" elseif inst:IsA("UIStroke") then "Transparency" else nil
		if not prop then
			continue
		elseif time then
			Theme.tween(inst, time, { [prop] = to })
		else
			(inst :: any)[prop] = to
		end
	end
end

function MorningShow.play(sign: GuiObject, onEnd: (landed: boolean) -> ()): () -> ()
	local gui, root = C.screen("FV_MorningShow", ORDER)
	local stage = C.frame({ Name = "Stage", AnchorPoint = MIDDLE, Position = UDim2.fromScale(0.5, HEIGHT_AT), Size = UDim2.fromOffset(SUN, SUN), Parent = root })
	local over = false
	local function finish(landed: boolean)
		if over then
			return
		end
		over = true
		gui:Destroy()
		onEnd(landed)
	end
	local function later(seconds: number, f: () -> ())
		task.delay(seconds, function()
			if not over then
				f()
			end
		end)
	end

	local calm = Motion.isOff()
	local light = if calm then nil else rays(stage)
	Art.icon(stage, UIArt.Sky.Sun, { Name = "Sun", AnchorPoint = MIDDLE, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(SUN, SUN), ImageColor3 = WARM, ZIndex = 1 })
	local bird = C.frame({ Name = "Bird", AnchorPoint = MIDDLE, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(BIRD, BIRD), ZIndex = 2, Parent = stage })
	C.icon(bird, UIArt.Icons.EarlyBird, "🐦", BIRD / 2, BIRD)
	local title = words(stage, "Title", MorningShow.TITLE, 72, BIRD / 2 + 50, GOLD)
	local line = words(stage, "Line", MorningShow.LINE, 38, BIRD / 2 + 112, Color3.new(1, 1, 1))
	crow()

	if calm then
		fade(stage, 1)
		fade(stage, 0, CALM_FADE)
		later(LEAVES_AT, function()
			fade(stage, 1, CALM_FADE)
		end)
		later(LEAVES_AT + CALM_FADE, function()
			finish(true)
		end)
		return function()
			finish(false)
		end
	end

	-- The sun comes up, and the words slam in under it.
	local size = scaled(stage, 0.15)
	stage.Position = UDim2.fromScale(0.5, HEIGHT_AT + 0.3)
	Theme.tween(stage, 0.55, { Position = UDim2.fromScale(0.5, HEIGHT_AT) }, Enum.EasingStyle.Back)
	Theme.tween(size, 0.55, { Scale = 1 }, Enum.EasingStyle.Back)
	Theme.tween(light :: Frame, LEAVES_AT + FLIES, { Rotation = 110 }, Enum.EasingStyle.Linear)
	bird.Rotation = -25
	Theme.tween(bird, 1.1, { Rotation = 0 }, Enum.EasingStyle.Elastic)
	title.Visible, line.Visible = false, false
	later(WORDS_AT, function()
		title.Visible = true
		Theme.tween(scaled(title, 2.2), 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
		burst(stage)
	end)
	later(LINE_AT, function()
		line.Visible = true
		Theme.tween(scaled(line, 0.2), 0.35, { Scale = 1 }, Enum.EasingStyle.Back)
	end)
	-- Two more hops on the sun, with the beak in the air.
	for _, at in { 1.5, 2.3 } do
		later(at, function()
			Theme.tween(bird, 0.16, { Position = UDim2.new(0.5, 0, 0.5, -26), Rotation = -9 })
		end)
		later(at + 0.16, function()
			Theme.tween(bird, 0.4, { Position = UDim2.fromScale(0.5, 0.5), Rotation = 0 }, Enum.EasingStyle.Bounce)
		end)
	end
	later(LEAVES_AT, function()
		title.Visible, line.Visible = false, false
		local to = (sign.AbsolutePosition + sign.AbsoluteSize / 2 - root.AbsolutePosition) / C.currentScale
		Theme.tween(stage, FLIES, { Position = UDim2.fromOffset(to.X, to.Y) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		Theme.tween(size, FLIES, { Scale = 0.25 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	end)
	later(LEAVES_AT + FLIES, function()
		finish(true)
	end)
	return function()
		finish(false)
	end
end

return MorningShow
