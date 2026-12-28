-- RocketService: the rocket to World 3 at the end of World 2 (built by World/World2/Rocket.luau).
-- Holding E at its door flies the player there once World 3 is open and built (Config/Worlds.luau);
-- until then it says "Coming soon".
--   RocketService.start()
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Worlds = require(ReplicatedStorage.Shared.Config.Worlds)
local Rocket = require(script.Parent.Parent.World.World2.Rocket)
local Net = require(script.Parent.Net)
local TravelService = require(script.Parent.TravelService)

local RocketService = {}

local WORLD = 3

local function serve(prompt: any)
	local world = Worlds.get(WORLD) :: Worlds.World
	prompt.ObjectText = "Rocket to " .. world.name
	prompt.ActionText = if TravelService.isReady(WORLD) then "Fly" else "Coming soon"
	prompt.Triggered:Connect(function(player)
		if not TravelService.mayVisit(player, WORLD) then
			Net.notify(player, "The rocket can't take off yet. " .. world.name .. " is coming soon!", "info")
			return
		end
		local ok, message = TravelService.travel(player, WORLD)
		if not ok then
			Net.notify(player, message :: string, "error")
		end
	end)
end

function RocketService.start()
	CollectionService:GetInstanceAddedSignal(Rocket.PROMPT_TAG):Connect(serve)
	for _, prompt in CollectionService:GetTagged(Rocket.PROMPT_TAG) do
		serve(prompt)
	end
end

return RocketService
