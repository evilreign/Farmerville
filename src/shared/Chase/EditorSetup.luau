--!strict
-- Studio helper to open the player chase clips in the Animation Editor
-- (docs/CHASE.md, "Editing the animations"). Run in the Command Bar in Edit
-- mode (not while playing):
--
--   require(game.ReplicatedStorage.Shared.Chase.EditorSetup).setup()
--       Adds an R15 dummy "ChaseRig" to Workspace and copies every clip into
--       ServerStorage.RBX_ANIMSAVES.ChaseRig, where the Animation Editor
--       lists saved animations for that rig. Select ChaseRig, open the
--       Animation Editor, then "..." > Load and pick a Chase_ clip.
--
--   require(game.ReplicatedStorage.Shared.Chase.EditorSetup).useEdits()
--       Copies your saved edits back over the clips the game plays in Studio
--       (Shared.Chase.Animations), so the next Play test uses them. To keep
--       them, right-click each edited clip there > "Save to File..." and
--       overwrite the file in src/shared/Chase/Animations/ (or Rojo puts the
--       old one back the next time that file changes).

local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")

local EditorSetup = {}

local RIG_NAME = "ChaseRig"

local function animations(): Instance
	return script.Parent:WaitForChild("Animations")
end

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
	for _, kfs in animations():GetChildren() do
		if kfs:IsA("KeyframeSequence") then
			local old = saves:FindFirstChild(kfs.Name)
			if old then
				old:Destroy()
			end
			kfs:Clone().Parent = saves
			n += 1
		end
	end
	local rig = makeRig()
	if rig then
		local link = rig:FindFirstChild("AnimSaves")
		if not link then
			local v = Instance.new("ObjectValue")
			v.Name = "AnimSaves"
			v.Value = saves
			v.Parent = rig
		end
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
	local target = animations()
	local n = 0
	for _, kfs in saves:GetChildren() do
		if kfs:IsA("KeyframeSequence") and string.sub(kfs.Name, 1, 6) == "Chase_" then
			local old = target:FindFirstChild(kfs.Name)
			if old then
				old:Destroy()
			end
			kfs:Clone().Parent = target
			n += 1
		end
	end
	print(string.format("[Farmerville] Copied %d edited clips into Shared.Chase.Animations. Right-click one > Save to File to keep it in the repo.", n))
end

return EditorSetup
