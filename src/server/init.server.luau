-- Farmerville server entry point.
--   1. Remotes first, so clients can connect straight away.
--   2. Build the world (each step timed and isolated in pcall).
--   3. Spawn pad and the soft Style pass over the world, then services and players.

local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Services = script.Services
local Net = require(Services.Net)

Net.createRemotes()

local Shared = ReplicatedStorage.Shared
local Build = require(Shared.Util.Build)
local WorldLayout = require(Shared.Config.WorldLayout)

local function timed(label: string, fn: () -> ())
	local t0 = os.clock()
	local ok, err = pcall(fn)
	if ok then
		print(string.format("[Farmerville] %s built in %.2fs", label, os.clock() - t0))
	else
		warn(string.format("[Farmerville] %s failed after %.2fs: %s", label, os.clock() - t0, tostring(err)))
	end
	return ok
end

-------------------------------------------------------------------------------
-- World
-------------------------------------------------------------------------------
local worldFolder = script:FindFirstChild("World")
local worldStart = os.clock()
for _, name in { "Atmosphere", "Terrain", "Nature", "Village", "Market" } do
	local module = worldFolder and worldFolder:FindFirstChild(name)
	if module and module:IsA("ModuleScript") then
		timed(name, function()
			local builder = require(module) :: any
			builder.build(Workspace)
		end)
	else
		warn("[Farmerville] World." .. name .. " not found, skipping")
	end
end

-- The spawn: a round light-stone pad on the market lane, its top flush with
-- the lane surface (Y = 0), rimmed with soft rounded stones and a little
-- inlaid sun motif in cream and sage.
timed("Spawn", function()
	local spawnCF = WorldLayout.SPAWN_CFRAME
	local pos = spawnCF.Position
	local look = spawnCF.LookVector
	local facing = Vector3.new(look.X, 0, look.Z)
	if facing.Magnitude < 1e-3 then
		facing = Vector3.new(0, 0, -1)
	end
	local groundY = WorldLayout.GROUND_Y
	local centre = Vector3.new(pos.X, groundY, pos.Z)
	local base = CFrame.lookAt(centre, centre + facing.Unit)

	local STONE_LIGHT = Color3.fromRGB(232, 224, 204)
	local STONE_RIM = Color3.fromRGB(196, 192, 206) -- pale lilac grey
	local SAGE = Color3.fromRGB(150, 186, 130)
	local CREAM = Color3.fromRGB(246, 238, 218)
	local SUN = Color3.fromRGB(246, 206, 120)

	local model = Build.model("SpawnPlaza")
	local PAD_THICK = 0.4
	local spawn = Instance.new("SpawnLocation")
	spawn.Name = "SpawnLocation"
	spawn.Shape = Enum.PartType.Cylinder
	spawn.Size = Vector3.new(PAD_THICK, 12, 12)
	-- Cylinder axis is its X; turn it upright. Top surface exactly at ground level.
	spawn.CFrame = base * CFrame.new(0, -PAD_THICK / 2, 0) * CFrame.Angles(0, 0, math.rad(90))
	spawn.Anchored = true
	spawn.CanTouch = true -- SpawnLocations need touch to work
	spawn.Material = Enum.Material.Limestone
	spawn.Color = STONE_LIGHT
	spawn.TopSurface = Enum.SurfaceType.Smooth
	spawn.BottomSurface = Enum.SurfaceType.Smooth
	spawn.Neutral = true
	spawn.Duration = 0
	spawn.AllowTeamChangeOnTouch = false
	spawn.Enabled = true
	for _, child in spawn:GetChildren() do
		if child:IsA("Decal") then
			child:Destroy()
		end
	end
	spawn.Parent = model

	local rng = Random.new(2024)
	-- Thin inlays sit just above the pad (0.02 studs) so they never flicker.
	local function inlay(name: string, diameter: number, top: number, color: Color3, material: Enum.Material?)
		local thick = 0.04
		return Build.cylinder({
			Name = name,
			Height = thick,
			Diameter = diameter,
			CFrame = base * CFrame.new(0, top - thick / 2, 0),
			Material = material or Enum.Material.SmoothPlastic,
			Color = color,
			decor = true,
			Parent = model,
		})
	end
	inlay("SageRing", 10.4, 0.02, SAGE)
	inlay("StoneField", 9.8, 0.03, STONE_LIGHT, Enum.Material.Limestone)
	inlay("SunRing", 4.2, 0.04, SUN)
	inlay("SunCentre", 3.4, 0.05, CREAM)
	-- Sun rays: small rounded lozenges (a beam with ball ends) around the centre.
	for i = 0, 11 do
		local a = i / 12 * math.pi * 2
		local long = i % 2 == 0
		local r0, r1 = 2.5, if long then 4.2 else 3.5
		local dir = Vector3.new(math.sin(a), 0, math.cos(a))
		local p0 = dir * r0 + Vector3.new(0, 0.045, 0)
		local p1 = dir * r1 + Vector3.new(0, 0.045, 0)
		local w = if long then 0.36 else 0.26
		Build.beam(base * p0, base * p1, { Name = "SunRay", Width = w, Thickness = 0.03, Color = SUN, decor = true, Parent = model })
		Build.cylinder({ Name = "SunRayTip", Height = 0.03, Diameter = w, CFrame = base * CFrame.new(p1), Color = SUN, decor = true, Parent = model })
	end
	-- A ring of rounded rim stones around the pad, resting on the ground.
	local stones = 18
	for i = 1, stones do
		local a = (i + rng:NextNumber(-0.15, 0.15)) / stones * math.pi * 2
		local d = rng:NextNumber(1.5, 1.9)
		local h = 0.22
		Build.cylinder({
			Name = "RimStone",
			Height = h,
			Diameter = d,
			CFrame = base * CFrame.new(math.sin(a) * 6.9, h / 2, math.cos(a) * 6.9),
			Material = Enum.Material.Limestone,
			Color = Build.vary(STONE_RIM, rng, 0.01, 0.03, 0.05),
			Parent = model,
		})
	end
	model.WorldPivot = base
	model.Parent = Workspace
end)

-- Give every world part the shared soft finish (docs/ART_STYLE.md). Models
-- already style items, barns and crates; Style marks parts with FV_Styled so
-- re-running is harmless. Terrain and characters are left alone.
timed("Style", function()
	local Style = require(Shared.Util.Style)
	for _, child in Workspace:GetChildren() do
		if child:IsA("Terrain") or child:IsA("Camera") then
			continue
		end
		if child:IsA("Model") and child:FindFirstChildOfClass("Humanoid") then
			continue
		end
		Style.apply(child, 2000)
	end
end)

print(string.format("[Farmerville] world ready in %.2fs", os.clock() - worldStart))

-------------------------------------------------------------------------------
-- Services
-------------------------------------------------------------------------------
local PlayerData = require(Services.PlayerData)
local ShopService = require(Services.ShopService)
local PlotService = require(Services.PlotService)

PlayerData.start()
ShopService.init()
timed("Plots", PlotService.init)
ShopService.start()

-------------------------------------------------------------------------------
-- Players (including anyone who joined while the world was building)
-------------------------------------------------------------------------------
local handled: { [Player]: boolean } = {}

local function onPlayerAdded(player: Player)
	if handled[player] then
		return
	end
	handled[player] = true
	PlayerData.load(player)
	if player.Parent ~= Players then
		-- Left while loading.
		PlayerData.release(player)
		handled[player] = nil
		return
	end
	PlotService.claim(player)
	Net.pushState(player)
end

local function onPlayerRemoving(player: Player)
	PlotService.release(player)
	PlayerData.release(player)
	Net.forget(player)
	handled[player] = nil
end

Players.PlayerAdded:Connect(onPlayerAdded)
Players.PlayerRemoving:Connect(onPlayerRemoving)
for _, player in Players:GetPlayers() do
	task.spawn(onPlayerAdded, player)
end

print("[Farmerville] server ready")
