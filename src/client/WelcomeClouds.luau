--!strict
-- "Welcome to Farmerville", written in the sky in clouds.
--
-- The words are three pictures of real fog, made by assets/blender/welcome_clouds.py. They
-- hang on one invisible sheet at a real place in the sky, past the edge of the map: they shift,
-- grow and turn as you walk, and drift slowly by themselves. Nobody can get behind the sheet,
-- because the invisible wall round the village (WorldLayout.BOUNDARY_RADIUS) is in front of it,
-- so the words never read backwards.
--
-- Each player has them behind their own farm, straight ahead on arriving there, or, without a
-- farm, straight ahead of the spawn. World 1 is too far away to see them.
--
--   WelcomeClouds.start()   once
local ContentProvider = game:GetService("ContentProvider")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Config = ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config")
local UIArt = require(Config:WaitForChild("UIArt"))
local WorldLayout = require(Config:WaitForChild("WorldLayout"))
local State = require(script.Parent.State)

local WelcomeClouds = {}

local RADIUS = 950 -- studs from the market. Has to stay well outside WorldLayout.BOUNDARY_RADIUS
local WIDTH = 0.88 -- times the distance from where you arrive: about 47 degrees of the view
local HEIGHT = math.rad(21) -- how far above the horizon the middle is from there
local SEEN_FROM = 2500 -- studs; the far side of the village is 1,750 away, World 1 more than 3,000
-- The wind: studs to each side, and seconds there and back.
local DRIFT, DRIFT_TIME = 45, 100
local LIFT, LIFT_TIME = 7, 37
local SLIDE, SLIDE_TIME = 0.008, 61 -- "Welcome to" slides over "Farmerville", as a part of the width
local FADE = 4 -- seconds to form

-- Printed by welcome_clouds.py: the middle (y up, from the middle of the sign) and size of each picture.
local SIZE = Vector2.new(551.0, 184.8)
local LAYERS: { [string]: { at: Vector2, size: Vector2 } } = {
	Welcome = { at = Vector2.new(0.5, 45.8), size = Vector2.new(464.9, 93.1) },
	Farme = { at = Vector2.new(-147.0, -41.3), size = Vector2.new(257.1, 102.1) },
	Rville = { at = Vector2.new(120.4, -34.5), size = Vector2.new(310.2, 112.7) },
}

local started = false

local function buildSheet(): (Part, { [string]: ImageLabel })
	local sheet = Instance.new("Part")
	sheet.Name = "WelcomeClouds"
	sheet.Transparency = 1
	sheet.Anchored = true
	sheet.CanCollide = false
	sheet.CanTouch = false
	sheet.CanQuery = false
	sheet.CastShadow = false

	local gui = Instance.new("SurfaceGui")
	gui.Face = Enum.NormalId.Front
	gui.SizingMode = Enum.SurfaceGuiSizingMode.FixedSize
	gui.CanvasSize = SIZE * 2
	gui.LightInfluence = 0 -- the sunlight is already in the pictures
	gui.MaxDistance = SEEN_FROM
	gui.Active = false
	gui.Parent = sheet

	local labels = {}
	for name, layer in LAYERS do
		local label = Instance.new("ImageLabel")
		label.Name = name
		label.BackgroundTransparency = 1
		label.AnchorPoint = Vector2.new(0.5, 0.5)
		label.Position = UDim2.fromScale(0.5 + layer.at.X / SIZE.X, 0.5 - layer.at.Y / SIZE.Y)
		label.Size = UDim2.fromScale(layer.size.X / SIZE.X, layer.size.Y / SIZE.Y)
		label.Image = "rbxassetid://" .. UIArt.Sky[name].id
		label.ImageTransparency = 1
		label.Active = false
		label.Parent = gui
		labels[name] = label
	end
	return sheet, labels
end

-- Where the middle of the words hangs, facing the place the player arrives at, and how wide they are.
local function place(): (CFrame, number)
	local plot = State.current.plotId and WorldLayout.PLOTS[State.current.plotId]
	-- At home you stand at the gate and look into the farm; the plot itself looks out of the gate.
	local from = if plot then plot.front else WorldLayout.SPAWN_CFRAME.Position
	local look = if plot then -plot.cframe.LookVector else WorldLayout.SPAWN_CFRAME.LookVector
	from = Vector3.new(from.X, WorldLayout.GROUND_Y, from.Z)
	-- Straight on from there until RADIUS studs from the market.
	local along = from:Dot(look)
	local distance = math.sqrt(along * along + RADIUS * RADIUS - from:Dot(from)) - along
	local at = from + look * distance
	return CFrame.lookAt(at, from) + Vector3.new(0, distance * math.tan(HEIGHT), 0), distance * WIDTH
end

function WelcomeClouds.start()
	if started then
		return
	end
	for name in LAYERS do
		if UIArt.Sky[name].id == "" then
			return -- not uploaded yet
		end
	end
	started = true

	task.spawn(function()
		while not State.received do
			task.wait(0.5)
		end
		local sheet, labels = buildSheet()
		local home: CFrame
		local function hang()
			local width
			home, width = place()
			sheet.Size = Vector3.new(width, width * SIZE.Y / SIZE.X, 0.05)
		end
		hang()
		State.Changed:Connect(function(new, old)
			if new.plotId ~= old.plotId then
				hang()
			end
		end)

		local top = labels.Welcome
		local topAt = top.Position
		local began = os.clock()
		local function wave(period: number): number
			return math.sin((os.clock() - began) / period * math.pi * 2)
		end
		RunService.RenderStepped:Connect(function()
			sheet.CFrame = home * CFrame.new(DRIFT * wave(DRIFT_TIME), LIFT * wave(LIFT_TIME), 0)
			top.Position = topAt + UDim2.fromScale(SLIDE * wave(SLIDE_TIME), 0)
		end)
		sheet.CFrame = home
		sheet.Parent = Workspace

		local pictures = {}
		for _, label in labels do
			table.insert(pictures, label)
		end
		ContentProvider:PreloadAsync(pictures)
		for _, label in labels do
			TweenService:Create(label, TweenInfo.new(FADE, Enum.EasingStyle.Sine, Enum.EasingDirection.Out), { ImageTransparency = 0 }):Play()
		end
	end)
end

return WelcomeClouds
