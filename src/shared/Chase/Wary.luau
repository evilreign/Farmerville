--!strict
-- An animal that got away is wary of the player who chased it: that player has
-- to wait before chasing it again, and nobody else does. The wait is an attribute
-- on the animal, set by the server, so the player's own screen can count it down
-- and leaving and rejoining doesn't clear it.
--   Wary.set(animal, userId, seconds)   server
--   Wary.left(animal, userId) -> number  seconds to go, 0 when it may be chased
local Wary = {}

function Wary.name(userId: number): string
	-- Studio's test players have negative ids, and a name can't hold a minus.
	return "Wary_" .. (if userId < 0 then "N" else "") .. string.format("%d", math.abs(userId))
end

function Wary.left(animal: Instance, userId: number): number
	local untilTime = animal:GetAttribute(Wary.name(userId))
	return if type(untilTime) == "number" then math.max(0, untilTime - workspace:GetServerTimeNow()) else 0
end

function Wary.set(animal: Instance, userId: number, seconds: number)
	local name = Wary.name(userId)
	local untilTime = workspace:GetServerTimeNow() + seconds
	animal:SetAttribute(name, untilTime)
	task.delay(seconds + 0.5, function()
		if animal:GetAttribute(name) == untilTime then
			animal:SetAttribute(name, nil)
		end
	end)
end

return Wary
