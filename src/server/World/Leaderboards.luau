-- Leaderboards.luau
-- The three global leaderboards behind the spawn, facing the market: barn fronts with the most
-- money, the most money earned and the highest level (docs/LEADERBOARDS.md).
--
--   Leaderboards.ensure(world?) -> { [board id]: part }   server start: puts them up, also in a
--        baked world, and returns the parts to write on (Services/LeaderboardService.luau)
--
-- The models are assets/Props/FarmPack_Leaderboards.glb (assets/blender/leaderboards.py). Until
-- that is imported there are no boards. What is written on them is drawn by each client
-- (client/UI/BoardText.luau), on the invisible part Text just in front of the wood.

local Workspace = game:GetService("Workspace")

local Shared = game:GetService("ReplicatedStorage").Shared
local Assets = require(Shared.Util.Assets)
local Config = require(Shared.Config.Leaderboards)
local WorldLayout = require(Shared.Config.WorldLayout)
local Booth = require(script.Parent.Booth)

local Leaderboards = {}

local NAME = "Leaderboards"
local GLOW = Color3.fromRGB(255, 222, 140)
local LIFT = 0.14 -- the words float this far in front of the wood, clear of the ribbons

-- Plants and village props where the boards stand and in front of them. Part of a bake (WorldBuilder.swapProps);
-- what stands there after that was put there by hand, and stays.
function Leaderboards.makeRoom(world: Instance)
	if world:GetAttribute("MapBase") then
		return
	end
	for _, name in { "Nature", "Village" } do
		local container = world:FindFirstChild(name)
		local doomed = {}
		for _, d in if container then container:GetDescendants() else {} do
			local parent = d.Parent
			if (d:IsA("Model") or d:IsA("BasePart")) and parent and parent:IsA("Folder") then
				local p = (d :: any):GetPivot().Position
				local at = WorldLayout.LEADERBOARDS_CFRAME:PointToObjectSpace(Vector3.new(p.X, 0, p.Z))
				local room = if parent.Name == "Trees" or d:GetAttribute("AssetCategory") == "Trees" then 9 else 0
				if math.abs(at.X) < WorldLayout.LEADERBOARDS_HALF.X + room and at.Z > -WorldLayout.LEADERBOARDS_HALF.Y - room and at.Z < 4 + room then
					table.insert(doomed, d)
				end
			end
		end
		for _, d in doomed do
			d:Destroy()
		end
	end
end

local function put(board: Config.Board, cf: CFrame, parent: Instance): BasePart?
	-- The ribbons are on the front of the cream board, so they show which way it looks.
	local model = Booth.spawnAsset("Props", board.asset, Booth.onGround(cf, 2), "Board", "Rosettes")
	if not model then
		return nil
	end
	model.Name = "Board_" .. board.id
	model:SetAttribute("FV_Object", true)
	model:SetAttribute("FV_NoSnap", true)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") then
			d:SetAttribute("FV_Styled", true) -- painted already
			d.CanCollide = d.Name == "Frame"
			d.CanQuery = d.Name == "Frame"
			d.CastShadow = d.Name == "Frame" or d.Name == "Crest"
			if d.Name == "Glow" then
				d.Material = Enum.Material.Neon
				d.Color = GLOW
			end
		end
	end
	local wood = model:FindFirstChild("Board", true) :: BasePart
	local size = wood.Size
	local wide, thick = math.max(size.X, size.Z), math.min(size.X, size.Z)
	local at = CFrame.new(wood.CFrame.Position) * cf.Rotation
	local text = Booth.ghost("Text", Vector3.new(wide, size.Y, 0.05), at * CFrame.new(0, 0, -thick / 2 - LIFT), model)
	-- The lanterns light the board at night.
	local lamp = Instance.new("PointLight")
	lamp.Color = Color3.fromRGB(255, 214, 150)
	lamp.Range = 14
	lamp.Brightness = 0
	lamp.Shadows = false
	lamp:SetAttribute("DayBrightness", 0)
	lamp:SetAttribute("NightBrightness", 1.1)
	lamp:AddTag("NightLight") -- client/DayNight.luau
	lamp.Parent = Booth.ghost("Lamp", Vector3.new(0.2, 0.2, 0.2), at * CFrame.new(0, 1.5, -4), model)
	text:SetAttribute("Board", board.id)
	text:AddTag(Config.TAG)
	model.Parent = parent
	return text
end

function Leaderboards.ensure(world: Instance?): { [string]: BasePart }
	local root = world or Workspace:FindFirstChild("World") or Workspace
	local old = root:FindFirstChild(NAME)
	if old then
		old:Destroy() -- saved with the place: the words and the spots are made anew
	end
	local parts: { [string]: BasePart } = {}
	for _, board in Config.LIST do
		if not Assets.get("Props", board.asset) then
			return parts
		end
	end
	Leaderboards.makeRoom(root)
	local folder = Instance.new("Folder")
	folder.Name = NAME
	for i, board in Config.LIST do
		parts[board.id] = put(board, WorldLayout.leaderboard(i), folder) :: BasePart
	end
	folder.Parent = root
	return parts
end

return Leaderboards
