--!strict
-- A path of a farm shows only once its pictures are loaded. Without this it is a flat colour for a
-- moment when you join. Each kind has to load once.
local CollectionService = game:GetService("CollectionService")
local ContentProvider = game:GetService("ContentProvider")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local PathSurface = require(Shared.Models.PathSurface)

local PathReady = {}

local LIMIT = 10 -- seconds: then it shows anyway

local ready: { [string]: boolean } = {}
local waiting: { [string]: { [Model]: RBXScriptConnection } } = {}

local function veil(inst: Instance, amount: number)
	if inst:IsA("BasePart") or inst:IsA("Decal") then -- a Texture is a Decal
		(inst :: any).LocalTransparencyModifier = amount
	end
end

local function show(kind: string)
	if ready[kind] then
		return
	end
	ready[kind] = true
	for model, connection in waiting[kind] do
		connection:Disconnect()
		for _, d in model:GetDescendants() do
			veil(d, 0)
		end
	end
	waiting[kind] = nil
end

local function add(model: Instance)
	local kind = model:GetAttribute(PathSurface.KIND)
	if not model:IsA("Model") or type(kind) ~= "string" or ready[kind] then
		return
	end
	local first = waiting[kind] == nil
	waiting[kind] = waiting[kind] or {}
	if waiting[kind][model] then
		return
	end
	waiting[kind][model] = model.DescendantAdded:Connect(function(d)
		veil(d, 1)
	end)
	for _, d in model:GetDescendants() do
		veil(d, 1)
	end
	if first then
		task.delay(LIMIT, show, kind)
		task.spawn(function()
			-- Its picture, and the meshes and pictures of its model if it moves.
			pcall(ContentProvider.PreloadAsync, ContentProvider, { model })
			show(kind)
		end)
	end
end

function PathReady.start()
	CollectionService:GetInstanceAddedSignal(PathSurface.TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(PathSurface.TAG):Connect(function(model)
		local kind = model:GetAttribute(PathSurface.KIND)
		local list = if type(kind) == "string" then waiting[kind] else nil
		if list and list[model :: Model] then
			list[model :: Model]:Disconnect()
			list[model :: Model] = nil
		end
	end)
	for _, model in CollectionService:GetTagged(PathSurface.TAG) do
		add(model)
	end
end

return PathReady
