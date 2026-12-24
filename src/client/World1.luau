--!strict
-- World 1 on the client:
--   * opens the zone barriers for this player when they may pass (they hold a
--     ticket that covers it, or are already inside), and says so when they may not;
--   * warns them near the way out if they are leaving without an animal, and
--     reminds them where to take the one on their lasso;
--   * blinks the eyes in the animal tunnels.
-- The server has the last word on who gets through (World1Service).
--   World1.start(player)
local CollectionService = game:GetService("CollectionService")

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Layout = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("World1Layout"))
local Worlds = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Worlds"))
local Notifications = require(script.Parent.UI.Notifications)

local World1 = {}

local OPEN, SHUT = 0.88, 0.74 -- how see-through the barrier is
local HINT_EVERY = 6
local WARN_WITHIN = 34 -- studs from the way out
local WARN_AGAIN = 50 -- after going back in at least this far, or...
local WARN_EVERY = 20 -- ...after this many seconds
local REMIND_EVERY = 45 -- seconds between reminders while leading an animal

local function mayPass(player: Player, barrier: Instance): boolean
	if not barrier:GetAttribute("NeedsTicket") then
		return true
	end
	local zone = barrier:GetAttribute("Zone") :: number
	local here = player:GetAttribute("World1Zone")
	if type(here) == "number" and here >= zone then
		return true
	end
	local tickets = player:GetAttribute("TicketsZone" .. zone)
	return type(tickets) == "number" and tickets > 0
end

local function runBarrier(player: Player)
	local shutAt: { [Instance]: number? } = {}
	local nextHint = 0
	while true do
		task.wait(0.1)
		for _, barrier in CollectionService:GetTagged("W1_Barrier") do
			if not barrier:IsA("BasePart") then
				continue
			end
			local open = mayPass(player, barrier)
			if open then
				shutAt[barrier] = nil
			elseif not barrier.CanCollide then
				-- Spending the ticket and entering the zone arrive one after the
				-- other: wait a moment before closing on someone walking through.
				local at = shutAt[barrier] or os.clock() + 0.4
				shutAt[barrier] = at
				open = os.clock() < at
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
						local id = barrier:GetAttribute("Zone") :: number
						local zone = Worlds.zone(1, id)
						local text = if zone and not zone.open then "Zone %d isn't open yet." else "You need a Zone %d ticket to go in."
						Notifications.show(string.format(text, id), "info")
					end
				end
			end
		end
	end
end

-- On the way out of the first zone: leaving ends the trip, and the ticket with it.
local function runLeaving(player: Player)
	local warned, warnedAt = false, 0
	local before: number? = nil -- studs from the way out at the last look
	local remindAt: number? = nil
	while true do
		task.wait(0.2)
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart")
		local zone = player:GetAttribute("World1Zone")
		if not (root and root:IsA("BasePart") and type(zone) == "number" and zone > 0) then
			warned, before, remindAt = false, nil, nil
			continue
		end
		local now = os.clock()
		local out = Layout.BARRIER_Z - Layout.toLocal(root.Position).Z
		local animal = player:GetAttribute("LeadingAnimal")
		if animal then
			-- The first message comes from the server as the lasso goes on.
			remindAt = remindAt or now + REMIND_EVERY
			if now > (remindAt :: number) then
				remindAt = now + REMIND_EVERY
				Notifications.show(string.format("Take your %s back to the Meadow Gate to claim it!", tostring(animal)), "info")
			end
		else
			remindAt = nil
			if out > WARN_AGAIN or now - warnedAt > WARN_EVERY then
				warned = false
			end
			local leaving = before ~= nil and out < (before :: number) - 0.4
			if not warned and leaving and out < WARN_WITHIN then
				warned, warnedAt = true, now
				Notifications.show("You haven't caught an animal yet! If you leave now, your ticket is wasted.", "error")
			end
		end
		before = out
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
	task.spawn(runLeaving, player)
	task.spawn(runEyes)
end

return World1
