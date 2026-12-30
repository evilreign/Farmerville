--!strict
-- A small box with what the game costs this device, for admins (Admin menu, page 2).
-- A screenshot of it says why a phone is slow or why its animals glide.
--   PhoneStats.toggle() -> boolean   is it showing now?
local RunService = game:GetService("RunService")
local Stats = game:GetService("Stats")

local Theme = require(script.Parent.Theme)
local C = require(script.Parent.Components)
local DockLayout = require(script.Parent.DockLayout)
local AnimalAnimator = require(script.Parent.Parent.AnimalAnimator)
local PhoneMode = require(script.Parent.Parent.PhoneMode)

local PhoneStats = {}

local EVERY = 1 -- seconds
local gui: ScreenGui? = nil
local connection: RBXScriptConnection? = nil

-- A number from the Stats service, or 0 where this client doesn't have it.
local function stat(name: string): number
	local ok, value = pcall(function()
		return (Stats :: any)[name]
	end)
	return if ok and type(value) == "number" then value else 0
end

local function build(): TextLabel
	local screen, root = C.screen("FV_PhoneStats", 40)
	gui = screen
	local box = C.frame({
		Name = "Box",
		BackgroundColor3 = Color3.new(0, 0, 0),
		BackgroundTransparency = 0.35,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, DockLayout.under + 8),
		Size = UDim2.fromOffset(330, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = root,
	})
	Theme.padding(box, 8, 10, 8, 10)
	return C.label({
		Name = "Numbers",
		Text = "Measuring...",
		TextSize = 15,
		TextColor3 = Color3.new(1, 1, 1),
		Size = UDim2.fromScale(1, 0),
		AutomaticSize = Enum.AutomaticSize.Y,
		Parent = box,
	})
end

function PhoneStats.toggle(): boolean
	if gui then
		gui:Destroy()
		gui = nil
		if connection then
			connection:Disconnect()
			connection = nil
		end
		return false
	end
	local label = build()
	local time, frames, worst = 0, 0, 0
	connection = RunService.Heartbeat:Connect(function(dt: number)
		time += dt
		frames += 1
		worst = math.max(worst, dt)
		if time < EVERY then
			return
		end
		local a = AnimalAnimator.counts()
		label.Text = table.concat({
			string.format("%d frames a second, slowest %d ms, phone level %d", math.round(frames / time), math.round(worst * 1000), PhoneMode.level()),
			string.format("Processor %.1f ms, graphics %.1f ms, game logic %.1f ms", stat("RenderCPUFrameTime"), stat("RenderGPUFrameTime"), stat("HeartbeatTimeMs")),
			string.format("Draw calls %d + %d for shadows", stat("SceneDrawcallCount"), stat("ShadowsDrawcallCount")),
			string.format("Triangles %dk + %dk for shadows", stat("SceneTriangleCount") // 1000, stat("ShadowsTriangleCount") // 1000),
			string.format("Memory %d MB", Stats:GetTotalMemoryUsageMb()),
			string.format("Animals %d, close by %d, walking %d", a.animals, a.active, a.moving),
			string.format("Gliding %d, held back by Roblox %d, clips on their way %d", a.gliding, a.held, a.clips),
		}, "\n")
		time, frames, worst = 0, 0, 0
	end)
	return true
end

return PhoneStats
