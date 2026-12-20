-- Farmerville server entry point.
--   1. Remotes first, so clients can connect straight away.
--   2. Build the world (each step timed and isolated in pcall).
--   3. Spawn pad, then services and players.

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
for _, name in { "Atmosphere", "Terrain", "Nature", "Village", "Pavilion" } do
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

-- The spawn: a round stone paving piece inlaid with a brass compass rose,
-- flush with the plaza.
timed("Spawn", function()
	local spawnCF = WorldLayout.SPAWN_CFRAME
	local pos = spawnCF.Position
	local look = spawnCF.LookVector
	local facing = Vector3.new(look.X, 0, look.Z)
	if facing.Magnitude < 1e-3 then
		facing = Vector3.new(0, 0, -1)
	end
	local base = CFrame.lookAt(Vector3.new(pos.X, WorldLayout.GROUND_Y, pos.Z), Vector3.new(pos.X, WorldLayout.GROUND_Y, pos.Z) + facing.Unit)
	local upright = CFrame.Angles(0, 0, math.rad(90)) -- cylinder axis X -> up

	local model = Build.model("SpawnPlaza")
	local spawn = Instance.new("SpawnLocation")
	spawn.Name = "SpawnLocation"
	spawn.Shape = Enum.PartType.Cylinder
	spawn.Size = Vector3.new(0.5, 16, 16)
	spawn.CFrame = base * CFrame.new(0, -0.19, 0) * upright -- top 0.06 above ground
	spawn.Anchored = true
	spawn.CanTouch = true -- SpawnLocations need touch to work
	spawn.Material = Enum.Material.Granite
	spawn.Color = Color3.fromRGB(150, 144, 132)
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
	local function disc(name: string, diameter: number, top: number, thickness: number, material: Enum.Material, color: Color3)
		return Build.cylinder({
			Name = name,
			Height = thickness,
			Diameter = diameter,
			CFrame = base * CFrame.new(0, top - thickness / 2, 0),
			Material = material,
			Color = color,
			decor = true,
			Parent = model,
		})
	end
	disc("BrassRing", 13.2, 0.1, 0.1, Enum.Material.Metal, Color3.fromRGB(212, 168, 78))
	disc("InnerSlate", 12.4, 0.12, 0.1, Enum.Material.Slate, Color3.fromRGB(74, 80, 88))
	disc("InnerRing", 6.0, 0.14, 0.04, Enum.Material.Metal, Color3.fromRGB(196, 152, 70))
	disc("InnerStone", 5.6, 0.155, 0.04, Enum.Material.Marble, Color3.fromRGB(226, 218, 200))

	-- Compass points: each is two flat right-triangle wedges (light + dark
	-- halves) meeting along the point's spine.
	local light = Color3.fromRGB(236, 226, 204)
	local dark = Color3.fromRGB(176, 136, 66)
	local function point(angle: number, length: number, width: number, top: number)
		local dir = Vector3.new(math.sin(angle), 0, -math.cos(angle))
		local perp = Vector3.new(dir.Z, 0, -dir.X)
		for side, sgn in { 1, -1 } do
			local vY = perp * sgn
			local vZ = -dir
			local vX = vY:Cross(vZ)
			local thickness = 0.06
			local vertex = Vector3.new(0, top - thickness / 2, 0)
			local centre = vertex + vY * (width / 2) - vZ * (length / 2)
			local cf = base * CFrame.fromMatrix(centre, vX, vY, vZ)
			Build.wedge({
				Name = "CompassPoint",
				Size = Vector3.new(thickness, width, length),
				CFrame = cf,
				Material = if side == 1 then Enum.Material.Marble else Enum.Material.Metal,
				Color = if side == 1 then light else dark,
				decor = true,
				Parent = model,
			})
		end
	end
	for i = 0, 3 do
		point(i * math.pi / 2, 6.0, 1.1, 0.2)
	end
	for i = 0, 3 do
		point(math.pi / 4 + i * math.pi / 2, 3.8, 0.8, 0.19)
	end
	disc("Boss", 0.9, 0.24, 0.08, Enum.Material.Metal, Color3.fromRGB(212, 168, 78))
	-- North marker: a small brass bead at the tip of the north point.
	Build.ball({
		Name = "NorthBead",
		Diameter = 0.35,
		CFrame = CFrame.new(pos.X, WorldLayout.GROUND_Y + 0.14, pos.Z - 6.4),
		Material = Enum.Material.Metal,
		Color = Color3.fromRGB(212, 168, 78),
		decor = true,
		Parent = model,
	})
	-- Border of cut stones around the disc.
	local stones = 20
	for i = 1, stones do
		local a = (i / stones) * math.pi * 2
		Build.part({
			Name = "BorderStone",
			Size = Vector3.new(2.6, 0.3, 1.3),
			CFrame = base * CFrame.Angles(0, a, 0) * CFrame.new(0, -0.08, -8.6) * CFrame.Angles(0, math.rad(rng:NextNumber(-2, 2)), 0),
			Material = Enum.Material.Cobblestone,
			Color = Build.vary(Color3.fromRGB(132, 124, 112), rng, 0.01, 0.04, 0.07),
			Parent = model,
		})
	end
	model.WorldPivot = base
	model.Parent = Workspace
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
