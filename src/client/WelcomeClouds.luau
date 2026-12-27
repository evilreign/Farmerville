--!strict
-- "Welcome to Farmerville", written in the sky in clouds.
--
-- The words are three pictures of real fog, made by assets/blender/welcome_clouds.py. They
-- hang on one invisible sheet that keeps its distance from the camera, so they look as far
-- away as the other clouds: walking doesn't bring them closer, and they always read the
-- right way round. Trees and houses still pass in front of them.
--
-- Each player sees them in the direction they face when they arrive at their own farm, or,
-- without a farm, when they spawn facing the market. World 1 has its own sky without them.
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

local DISTANCE = 420 -- studs from the camera: near enough that the haze doesn't swallow them
local WIDTH = 370 -- studs, about 48 degrees of the view
local HEIGHT = math.rad(21) -- how far above the horizon the middle is
local SWAY, SWAY_TIME = math.rad(1.5), 90 -- they drift this far to each side, and back, in this many seconds
local FADE = 4 -- seconds to form
local FARMS_REACH = 1500 -- studs from the market; farther out is another world

-- Printed by welcome_clouds.py: the middle (y up, from the middle of the sign) and size of each picture.
local SIZE = Vector2.new(551.0, 184.8)
local LAYERS: { [string]: { at: Vector2, size: Vector2 } } = {
	Welcome = { at = Vector2.new(0.5, 45.8), size = Vector2.new(464.9, 93.1) },
	Farme = { at = Vector2.new(-147.0, -41.3), size = Vector2.new(257.1, 102.1) },
	Rville = { at = Vector2.new(120.4, -34.5), size = Vector2.new(310.2, 112.7) },
}

local started = false

local function buildSheet(): (Part, { ImageLabel })
	local sheet = Instance.new("Part")
	sheet.Name = "WelcomeClouds"
	sheet.Size = Vector3.new(WIDTH, WIDTH * SIZE.Y / SIZE.X, 0.05)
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
	gui.MaxDistance = DISTANCE * 4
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
		table.insert(labels, label)
	end
	return sheet, labels
end

-- The level direction the player looks in when they arrive.
local function arrivalLook(): Vector3
	local plot = State.current.plotId and WorldLayout.PLOTS[State.current.plotId]
	-- At home you stand at the gate and look into the farm; the plot itself looks out of the gate.
	return if plot then -plot.cframe.LookVector else WorldLayout.SPAWN_CFRAME.LookVector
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
		ContentProvider:PreloadAsync(labels)

		local look = arrivalLook()
		State.Changed:Connect(function(new, old)
			if new.plotId ~= old.plotId then
				look = arrivalLook()
			end
		end)

		RunService:BindToRenderStep("FV_WelcomeClouds", Enum.RenderPriority.Camera.Value + 3, function()
			local camera = Workspace.CurrentCamera
			local from = camera and camera.CFrame.Position
			if not from or Vector2.new(from.X, from.Z).Magnitude > FARMS_REACH then
				sheet.Parent = nil
				return
			end
			local yaw = math.atan2(-look.X, -look.Z) + SWAY * math.sin(os.clock() / SWAY_TIME * math.pi * 2)
			-- Out along the look and up, then turned round so that the front faces the camera.
			sheet.CFrame = CFrame.new(from) * CFrame.Angles(0, yaw, 0) * CFrame.Angles(HEIGHT, 0, 0) * CFrame.new(0, 0, -DISTANCE) * CFrame.Angles(0, math.pi, 0)
			sheet.Parent = Workspace
		end)
		for _, label in labels do
			TweenService:Create(label, TweenInfo.new(FADE, Enum.EasingStyle.Sine, Enum.EasingDirection.Out), { ImageTransparency = 0 }):Play()
		end
	end)
end

return WelcomeClouds
