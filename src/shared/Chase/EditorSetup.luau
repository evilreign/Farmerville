--!strict
-- Studio helper to open the player chase clips in the Animation Editor
-- (docs/CHASE.md, "Editing the animations"). Run in the Command Bar in Edit
-- mode (not while playing):
--
--   require(game.ReplicatedStorage.Shared.Chase.EditorSetup).setup()
--       Adds an R15 dummy "ChaseRig" to Workspace and puts every clip in
--       ServerStorage.RBX_ANIMSAVES.ChaseRig, where the Animation Editor
--       lists saved animations for that rig. Select ChaseRig, open the
--       Animation Editor, then "..." > Load and pick a Chase_ clip.
--       (Running it again resets the clips there to the generated versions.)
--
--   require(game.ReplicatedStorage.Shared.Chase.EditorSetup).useEdits()
--       Copies your saved edits to ReplicatedStorage.ChaseAnimationEdits.
--       In Studio the game plays those instead of the generated clips. That
--       folder isn't managed by Rojo, so it stays when you save the place.
--       Remove a clip from it to go back to the generated version.
--
-- To publish (needed for a live game): right-click each clip in
-- ServerStorage.RBX_ANIMSAVES.ChaseRig > Save to Roblox, and put the ids in
-- src/shared/Chase/AnimationIds.luau.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local ClipBuilder = require(script.Parent:WaitForChild("ClipBuilder"))

local EditorSetup = {}

local RIG_NAME = "ChaseRig"
local EDITS = "ChaseAnimationEdits"

local function savesFolder(): Folder
	local root = ServerStorage:FindFirstChild("RBX_ANIMSAVES")
	if not root then
		root = Instance.new("Folder")
		;(root :: Instance).Name = "RBX_ANIMSAVES"
		;(root :: Instance).Parent = ServerStorage
	end
	local f = (root :: Instance):FindFirstChild(RIG_NAME)
	if not f then
		f = Instance.new("Folder")
		;(f :: Instance).Name = RIG_NAME
		;(f :: Instance).Parent = root
	end
	return f :: Folder
end

local function makeRig(): Model?
	local existing = workspace:FindFirstChild(RIG_NAME)
	if existing and existing:IsA("Model") then
		return existing
	end
	local ok, rig = pcall(function()
		local desc = Instance.new("HumanoidDescription")
		local p = Players :: any
		local okAsync, m = pcall(function()
			return p:CreateHumanoidModelFromDescriptionAsync(desc, Enum.HumanoidRigType.R15)
		end)
		if okAsync and m then
			return m
		end
		return p:CreateHumanoidModelFromDescription(desc, Enum.HumanoidRigType.R15)
	end)
	if not ok or not rig then
		warn("[Farmerville] Couldn't make the dummy (" .. tostring(rig) .. "). Use Avatar > Rig Builder > Block Rig (R15), name it ChaseRig, and run setup() again.")
		return nil
	end
	rig.Name = RIG_NAME
	rig:PivotTo(CFrame.new(0, 6, 140))
	local root = rig:FindFirstChild("HumanoidRootPart")
	if root and root:IsA("BasePart") then
		root.Anchored = true
	end
	rig.Parent = workspace
	return rig
end

function EditorSetup.setup()
	local saves = savesFolder()
	local n = 0
	for _, name in ClipBuilder.names() do
		local kfs = ClipBuilder.build(name)
		if kfs then
			local old = saves:FindFirstChild(name)
			if old then
				old:Destroy()
			end
			kfs.Parent = saves
			n += 1
		end
	end
	local rig = makeRig()
	if rig and not rig:FindFirstChild("AnimSaves") then
		local v = Instance.new("ObjectValue")
		v.Name = "AnimSaves"
		v.Value = saves
		v.Parent = rig
	end
	print(string.format(
		"[Farmerville] %d chase clips ready in ServerStorage.RBX_ANIMSAVES.%s. Select %s in Workspace, open the Animation Editor, then ... > Load.",
		n,
		RIG_NAME,
		RIG_NAME
	))
end

function EditorSetup.useEdits()
	local saves = savesFolder()
	local target = ReplicatedStorage:FindFirstChild(EDITS)
	if not target then
		target = Instance.new("Folder")
		;(target :: Instance).Name = EDITS
		;(target :: Instance).Parent = ReplicatedStorage
	end
	local n = 0
	for _, kfs in saves:GetChildren() do
		if kfs:IsA("KeyframeSequence") and string.sub(kfs.Name, 1, 6) == "Chase_" then
			local old = (target :: Instance):FindFirstChild(kfs.Name)
			if old then
				old:Destroy()
			end
			kfs:Clone().Parent = target
			n += 1
		end
	end
	print(string.format("[Farmerville] Copied %d clips into ReplicatedStorage.%s; Play now uses them. Save the place to keep them.", n, EDITS))
end

return EditorSetup
