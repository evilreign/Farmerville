--!strict
-- Loads the saddle of every animal here before somebody gets on it. Without this the mesh is only
-- asked for once they sit on it, and pops up a second later. Each kind has to load once.
--
--   SaddleReady.start()   once
local ContentProvider = game:GetService("ContentProvider")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Saddles = require(Shared:WaitForChild("Saddles"))

local SaddleReady = {}

local AT_ONCE = 4
local TRIES = 3

local asked: { [Instance]: boolean } = {}
local mine: { MeshPart }, others: { MeshPart } = {}, {} -- still to load: your own animals' first
local working = 0

local function load(part: MeshPart)
	for try = 1, TRIES do
		local failed = false
		local ok = pcall(ContentProvider.PreloadAsync, ContentProvider, { part }, function(_: any, status: any)
			if status ~= Enum.AssetFetchStatus.Success then
				failed = true
			end
		end)
		if ok and not failed then
			return
		end
		task.wait(try)
	end
end

local function work()
	working += 1
	while true do
		local part = table.remove(mine, 1) or table.remove(others, 1)
		if not part then
			break
		end
		load(part)
	end
	working -= 1
end

local function add(model: Instance)
	if not model:IsA("Model") then
		return
	end
	local part = Saddles.template(tostring(model:GetAttribute("Variant") or model.Name))
	if not part or asked[part] then
		return
	end
	asked[part] = true
	table.insert(if model:GetAttribute("OwnerUserId") == Players.LocalPlayer.UserId then mine else others, part)
	if working < AT_ONCE then
		task.spawn(work)
	end
end

function SaddleReady.start()
	task.spawn(function()
		local folder = workspace:WaitForChild("FarmAnimals")
		folder.ChildAdded:Connect(function(model)
			task.defer(add, model)
		end)
		-- Your own go first.
		local here = folder:GetChildren()
		for _, own in { true, false } do
			for _, model in here do
				if (model:GetAttribute("OwnerUserId") == Players.LocalPlayer.UserId) == own then
					add(model)
				end
			end
		end
	end)
end

return SaddleReady
