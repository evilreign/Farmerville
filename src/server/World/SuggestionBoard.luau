-- SuggestionBoard.luau
-- The notice board in front of the market fountain where players leave
-- suggestions (Services/SuggestionService.luau, client UI/SuggestionUI.luau).
--
--   SuggestionBoard.ensure()   server start: puts it up, also in a baked world
--
-- The board is Props/Prop_NoticeBoard from Blender (assets/blender/market.py), or
-- a part-built stand-in if that isn't imported. Its prompt carries the attribute
-- SuggestionBoard = true.

local Workspace = game:GetService("Workspace")

local Shared = game:GetService("ReplicatedStorage").Shared
local Build = require(Shared.Util.Build)
local WorldLayout = require(Shared.Config.WorldLayout)
local Booth = require(script.Parent.Booth)

local SuggestionBoard = {}

local NAME = "SuggestionBoard"
-- On the brick floor between the fountain (radius 10.5) and the lamps at the mouth of
-- the south walkway (radius 22), facing the players who walk in. The benches stand
-- further round, so there is room to pass on both sides.
local SPOT = WorldLayout.MARKET_CENTER + Vector3.new(0, WorldLayout.GROUND_Y + 0.15, 15.5)
local WOOD = Color3.fromRGB(164, 112, 70)
local CORK = Color3.fromRGB(212, 166, 112)
local PAPER = Color3.fromRGB(246, 232, 204)

local function partBoard(cf: CFrame): Model
	local model = Build.model(NAME)
	for _, x in { -2.2, 2.2 } do
		Build.cylinder({ Name = "Post", Height = 6, Diameter = 0.4, CFrame = cf * CFrame.new(x, 3, 0), Color = WOOD, Material = Enum.Material.Wood, Parent = model })
	end
	model.PrimaryPart = Build.part({ Name = "Board", Size = Vector3.new(4.2, 2.8, 0.3), CFrame = cf * CFrame.new(0, 4.2, 0), Color = CORK, Material = Enum.Material.Wood, Parent = model })
	for i = 0, 3 do
		Build.part({ Name = "Notes", Size = Vector3.new(1.4, 1, 0.08), CFrame = cf * CFrame.new((i % 2 - 0.5) * 2, 3.6 + i // 2 * 1.2, -0.2), Color = PAPER, Parent = model, decor = true })
	end
	return model
end

function SuggestionBoard.ensure()
	local world = Workspace:FindFirstChild("World") or Workspace
	if world:FindFirstChild(NAME) then
		return
	end
	local cf = CFrame.lookAt(SPOT, SPOT + Vector3.zAxis)
	local board = Booth.spawnAsset("Props", "Prop_NoticeBoard", cf, "Board", "Notes") or partBoard(cf)
	board.Name = NAME
	board:SetAttribute("FV_Object", true)
	board:SetAttribute("FV_NoSnap", true)
	local reader = Booth.ghost("Reader", Vector3.new(4, 3, 1), cf * CFrame.new(0, 4, -0.8), board)
	Booth.nameTag(reader, "Suggestions", "Leave us a note", 3.7, 7)
	Booth.prompt(reader, "SuggestionPrompt", "Open", "Suggestion board", 10):SetAttribute("SuggestionBoard", true)
	board.Parent = world
end

return SuggestionBoard
