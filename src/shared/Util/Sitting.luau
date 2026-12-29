--!strict
-- Getting players out of seats that hang from something anchored, such as the golden maple's swing.
--   Sitting.standUp(humanoid)   at once. Call it before moving a character: while they sit, they are one piece with
--                               the seat and all it hangs from, and Sit = false only lets go a moment later
--   Sitting.clear(model)        whoever sits on it, before it is moved or taken away

local Sitting = {}

local function letGo(seat: Instance)
	for _, joint in seat:GetChildren() do
		if joint:IsA("Weld") and joint.Name == "SeatWeld" then
			joint:Destroy()
		end
	end
end

function Sitting.standUp(humanoid: Humanoid)
	local seat = humanoid.SeatPart
	if seat then
		letGo(seat)
	end
	humanoid.Sit = false
end

function Sitting.clear(model: Instance)
	for _, seat in model:GetDescendants() do
		local who = seat:IsA("Seat") and seat.Occupant
		if who then
			Sitting.standUp(who)
		end
	end
end

return Sitting
