--!strict
-- The portal's blue swirl over the whole screen, while something behind it loads. Client only.
--   local release = LoadingScreen.hold("Loading your farm...", 0.45)   seconds to cover the screen
--   release()                    it goes when everyone who holds it has let go; twice is fine
--   LoadingScreen.isShown()      true while anyone holds it
--   LoadingScreen.whenClear(fn)  fn() as it goes, or now when it isn't there
--   LoadingScreen.joining        lets go of the one shown while joining (src/first)
--
-- It needs nothing from the client's own modules, because it is there before them.
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")

local UIArt = require(script.Parent:WaitForChild("Config"):WaitForChild("UIArt")) :: any

local LoadingScreen = {}
LoadingScreen.joining = nil :: (() -> ())?

local FADE = 0.6 -- seconds it takes to go
local TURN = 2.7 -- seconds for the swirl to go round once
local FULL = UDim2.fromScale(1.3, 1.3) -- of the width: past the corners of any screen wider than tall

type Screen = { gui: ScreenGui, back: Frame, swirl: ImageLabel, label: TextLabel, edge: UIStroke, turn: Tween }
local screen: Screen? = nil
local holds: { { text: string } } = {}
local waiting: { () -> () } = {}
local shows = 0 -- counts them, so an old one's end doesn't hide a new one

local function tween(what: Instance, seconds: number, goal: { [string]: any }, direction: Enum.EasingDirection)
	TweenService:Create(what, TweenInfo.new(seconds, Enum.EasingStyle.Quad, direction), goal):Play()
end

local function made(): Screen
	if screen then
		return screen
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = "FV_Loading"
	gui.DisplayOrder = 1000
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.ResetOnSpawn = false
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.Enabled = false

	local back = Instance.new("Frame")
	back.Name = "Back"
	back.Size = UDim2.fromScale(1, 1)
	back.BackgroundColor3 = Color3.new(1, 1, 1)
	back.BackgroundTransparency = 1
	back.BorderSizePixel = 0
	back.Active = true -- clicks and taps stop here
	back.ClipsDescendants = true
	back.Parent = gui
	local gradient = Instance.new("UIGradient")
	gradient.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromRGB(190, 232, 255)),
		ColorSequenceKeypoint.new(0.5, Color3.fromRGB(70, 150, 240)),
		ColorSequenceKeypoint.new(1, Color3.fromRGB(190, 232, 255)),
	})
	gradient.Rotation = 35
	gradient.Parent = back

	local swirl = Instance.new("ImageLabel")
	swirl.Name = "Swirl"
	swirl.Image = "rbxassetid://" .. UIArt.Portal.Swirl.id
	swirl.BackgroundTransparency = 1
	swirl.AnchorPoint = Vector2.new(0.5, 0.5)
	swirl.Position = UDim2.fromScale(0.5, 0.5)
	swirl.SizeConstraint = Enum.SizeConstraint.RelativeXX
	swirl.ZIndex = 2
	swirl.Parent = back

	local label = Instance.new("TextLabel")
	label.Name = "Text"
	label.BackgroundTransparency = 1
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	label.Position = UDim2.fromScale(0.5, 0.5)
	label.Size = UDim2.fromScale(0.8, 0.11)
	label.FontFace = Font.new("rbxasset://fonts/families/Merriweather.json", Enum.FontWeight.Bold)
	label.TextScaled = true
	label.TextColor3 = Color3.new(1, 1, 1)
	label.ZIndex = 3
	label.Parent = back
	local edge = Instance.new("UIStroke")
	edge.Color = Color3.fromRGB(24, 62, 120)
	edge.Thickness = 3
	edge.Parent = label

	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	local turn = TweenService:Create(swirl, TweenInfo.new(TURN, Enum.EasingStyle.Linear, Enum.EasingDirection.In, -1), { Rotation = 360 })
	local new: Screen = { gui = gui, back = back, swirl = swirl, label = label, edge = edge, turn = turn }
	screen = new
	return new
end

local function show(seconds: number)
	local s = made()
	shows += 1
	s.gui.Enabled = true
	s.swirl.Rotation = 0
	s.turn:Play()
	if seconds <= 0 then
		s.back.BackgroundTransparency = 0
		s.swirl.ImageTransparency = 0
		s.swirl.Size = FULL
		s.label.TextTransparency = 0
		s.edge.Transparency = 0
		return
	end
	s.swirl.Size = UDim2.fromScale(0, 0)
	s.swirl.ImageTransparency = 0
	s.label.TextTransparency = 1
	s.edge.Transparency = 1
	tween(s.swirl, seconds, { Size = FULL }, Enum.EasingDirection.In)
	tween(s.back, seconds, { BackgroundTransparency = 0 }, Enum.EasingDirection.Out)
	tween(s.label, seconds, { TextTransparency = 0 }, Enum.EasingDirection.In)
	tween(s.edge, seconds, { Transparency = 0 }, Enum.EasingDirection.In)
end

local function hide()
	local s = made()
	local this = shows
	tween(s.swirl, FADE, { ImageTransparency = 1 }, Enum.EasingDirection.Out)
	tween(s.back, FADE, { BackgroundTransparency = 1 }, Enum.EasingDirection.Out)
	tween(s.label, FADE / 2, { TextTransparency = 1 }, Enum.EasingDirection.Out)
	tween(s.edge, FADE / 2, { Transparency = 1 }, Enum.EasingDirection.Out)
	task.delay(FADE, function()
		if shows == this and #holds == 0 then
			s.turn:Cancel()
			s.gui.Enabled = false
		end
	end)
	local now = waiting
	waiting = {}
	for _, fn in now do
		task.spawn(fn)
	end
end

function LoadingScreen.isShown(): boolean
	return #holds > 0
end

function LoadingScreen.whenClear(fn: () -> ())
	if #holds == 0 then
		fn()
	else
		table.insert(waiting, fn)
	end
end

function LoadingScreen.hold(text: string, seconds: number): () -> ()
	local hold = { text = text }
	table.insert(holds, hold)
	if #holds == 1 then
		show(seconds)
	end
	made().label.Text = text
	return function()
		local i = table.find(holds, hold)
		if not i then
			return
		end
		table.remove(holds, i)
		if #holds == 0 then
			hide()
		else
			made().label.Text = holds[#holds].text
		end
	end
end

return LoadingScreen
