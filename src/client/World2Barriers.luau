--!strict
-- The zone barriers of World 2. It has no tickets yet, so they are open for everyone once the
-- world is (Config/Worlds), and until then only for an admin with their perks on, who can walk
-- through the whole cave. Only on their own screen.
--   World2Barriers.start(player)
local CollectionService = game:GetService("CollectionService")

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Worlds = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Worlds"))

local World2Barriers = {}

local TAG = "W2_Barrier"
local PERKS_ON = "AdminPerksOn" -- set by the server, for admins only (AdminService)
local OPEN, SHUT = 0.93, 0.82 -- how see-through they are

function World2Barriers.start(player: Player)
	local world = Worlds.get(2)
	local function update(barrier: Instance)
		if barrier:IsA("BasePart") then
			local open = player:GetAttribute(PERKS_ON) == true or (world ~= nil and world.open)
			barrier.CanCollide = not open
			barrier.Transparency = if open then OPEN else SHUT
		end
	end
	local function updateAll()
		for _, barrier in CollectionService:GetTagged(TAG) do
			update(barrier)
		end
	end
	-- The far ones only stream in on the way there.
	CollectionService:GetInstanceAddedSignal(TAG):Connect(update)
	player:GetAttributeChangedSignal(PERKS_ON):Connect(updateAll)
	updateAll()
end

return World2Barriers
