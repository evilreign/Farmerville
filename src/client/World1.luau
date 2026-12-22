--!strict
-- World 1 on the client:
--   * opens the Zone barrier for this player when they may pass (they hold a
--     ticket for it, or are already inside), and says so when they may not;
--   * blinks the eyes in the animal tunnels.
-- The server has the last word on who gets through (World1Service).
--   World1.start(player)
local CollectionService = game:GetService("CollectionService")

local Notifications = require(script.Parent.UI.Notifications)

local World1 = {}

local OPEN, SHUT = 0.88, 0.74 -- how see-through the barrier is
local HINT_EVERY = 6

local function mayPass(player: Player, barrier: Instance): boolean
	if not barrier:GetAttribute("NeedsTicket") then
		return true
	end
	local zone = barrier:GetAttribute("Zone") :: number
	if player:GetAttribute("World1Zone") == zone then
		return true
	end
	local tickets = player:GetAttribute("TicketsZone" .. zone)
	return type(tickets) == "number" and tickets > 0
end

local function runBarrier(player: Player)
	local shutAt: number? = nil
	local nextHint = 0
	while true do
		task.wait(0.1)
		for _, barrier in CollectionService:GetTagged("W1_Barrier") do
			if not barrier:IsA("BasePart") then
				continue
			end
			local open = mayPass(player, barrier)
			if open then
				shutAt = nil
			elseif not barrier.CanCollide then
				-- Spending the ticket and entering the zone arrive one after the
				-- other: wait a moment before closing on someone walking through.
				shutAt = shutAt or os.clock() + 0.4
				open = os.clock() < (shutAt :: number)
			end
			if barrier.CanCollide == open then
				barrier.CanCollide = not open
			end
			barrier.Transparency = if open then OPEN else SHUT
			if not open and os.clock() > nextHint then
				local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
				if root and root:IsA("BasePart") then
					local p = barrier.CFrame:PointToObjectSpace(root.Position)
					if math.abs(p.Z) < 4 and math.abs(p.X) < barrier.Size.X / 2 then
						nextHint = os.clock() + HINT_EVERY
						Notifications.show(string.format("You need a Zone %d ticket to go in.", barrier:GetAttribute("Zone") :: number), "info")
					end
				end
			end
		end
	end
end

local function setEyes(eyes: Instance, shown: boolean)
	for _, part in eyes:GetChildren() do
		if part:IsA("BasePart") then
			part.Transparency = if shown then 0.1 else 1
		end
	end
end

local function runEyes()
	local rng = Random.new()
	while true do
		task.wait(rng:NextNumber(0.6, 1.8))
		local all = CollectionService:GetTagged("W1_Eyes")
		if #all > 0 then
			local eyes = all[rng:NextInteger(1, #all)]
			task.spawn(function()
				for _ = 1, rng:NextInteger(1, 3) do
					setEyes(eyes, true)
					task.wait(rng:NextNumber(0.8, 2.4))
					setEyes(eyes, false)
					task.wait(0.14)
				end
			end)
		end
	end
end

function World1.start(player: Player)
	task.spawn(runBarrier, player)
	task.spawn(runEyes)
end

return World1
