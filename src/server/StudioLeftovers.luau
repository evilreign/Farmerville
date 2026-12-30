--!strict
-- What the place file holds for Studio only, taken out as a live server starts, before players
-- get it: ReplicatedStorage goes to every one of them on every join, and so on each trip to
-- another world (docs/PLACES.md). In Studio nothing is touched, so clips stay there to edit.
--   StudioLeftovers.clear() -> how many instances went
-- - Assets.Animals.Clips: the animals' clips as Studio plays them. The live game plays the uploaded
--   ones (Animals.clipSource), so only a clip without an id stays.
-- - InitialPoses in the animal models: the importer's own notes for importing clips.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local StudioLeftovers = {}

function StudioLeftovers.clear(): number
	local assets = ReplicatedStorage:FindFirstChild("Assets")
	local animals = assets and assets:FindFirstChild("Animals")
	if RunService:IsStudio() or not animals then
		return 0
	end
	local Animals = require(ReplicatedStorage.Shared.Animals) :: any
	local gone = 0
	local function remove(inst: Instance)
		gone += 1 + #inst:GetDescendants()
		inst:Destroy()
	end
	local clips = animals:FindFirstChild("Clips")
	for _, clip in if clips then clips:GetChildren() else {} do
		local species, name = string.match(clip.Name, "^(.+)_([^_]+)$")
		if species and type(Animals.clipSource(species, name)) == "string" then
			remove(clip)
		end
	end
	for _, model in animals:GetChildren() do
		local poses = if model:IsA("Model") then model:FindFirstChild("InitialPoses", true) else nil
		if poses then
			remove(poses)
		end
	end
	return gone
end

return StudioLeftovers
