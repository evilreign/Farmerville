--!strict
-- Gives everyone the building hammer. It is in the StarterPack, so it is the first thing
-- in a new character's backpack and always gets the hotbar's first slot (key 1).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local StarterPack = game:GetService("StarterPack")

local Hammer = require(ReplicatedStorage.Shared.Models.Hammer)

local HammerService = {}

function HammerService.start()
	local tool = Hammer.build()
	tool.Parent = StarterPack
	-- Anyone whose character was there before the hammer was.
	for _, player in Players:GetPlayers() do
		local backpack = player:FindFirstChildOfClass("Backpack")
		if player.Character and backpack and not backpack:FindFirstChild(tool.Name) then
			tool:Clone().Parent = backpack
		end
	end
end

return HammerService
