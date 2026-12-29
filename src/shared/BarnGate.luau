--!strict
-- What the server (BarnGateService) and the clients (BarnGates) agree on about
-- the gates in a barn's doorways and in fences. Barn.luau and FenceMesh.luau build each one as a Model named
-- "BarnGate" with one or two Models named "Leaf": pivot on the hinge, closed,
-- with the attribute OpenAngle (degrees around the pivot's Y axis). The gate's
-- optional attribute Label is what its prompt calls it.
local BarnGate = {
	MODEL_NAME = "BarnGate",
	LEAF_NAME = "Leaf",
	TAG = "FV_BarnGate",
	RIVAL_TAG = "FV_GateRival", -- prompts on E that may be beside a gate (client/GatePrompts.luau)
	LABEL = "Barn gate", -- of one without a Label
	REACH = 9, -- studs from its middle that a prompt opens it
	-- Without the button, studs from its opening to the front of a player or what they ride:
	NEAR = 2, -- it opens
	AWAY = 5, -- and only shuts again when everyone is this far, so it doesn't flap
	AHEAD_SECONDS = 0.15, -- it looks this far ahead, so a fast one doesn't run into it
	LINGER = 1, -- seconds it stays open after that
	SWING_SECONDS = 0.6,
	OPEN_SECONDS = 8, -- after the button; then it closes by itself
	HELD = "Held", -- attribute of a barn's gate: true while a pen is joined to the barn there (FarmPens)
	-- Where things hang when the gate is shut, measured from its base. The server sets
	-- these once, so a client can pose a part at any time, whenever it streams in.
	SHUT = "Shut", -- attribute of every part of a leaf
	HINGE = "Hinge", -- attribute of a leaf
}

-- The part of a gate that never swings and that there is only one of.
function BarnGate.base(gate: Instance): BasePart?
	return (gate:FindFirstChild("Threshold") or gate:FindFirstChild("GateBase")) :: BasePart?
end

-- Studs along the ground from a gate to somebody riding at `at`, whose animal stands at the
-- height `feet`. Endless for a gate on another floor.
local FLOOR = 7
function BarnGate.away(gate: Vector3, at: Vector3, feet: number): number
	if math.abs(gate.Y - feet) > FLOOR then
		return math.huge
	end
	return Vector3.new(gate.X - at.X, 0, gate.Z - at.Z).Magnitude
end

-- Studs along the ground from the opening of a gate to `at`, 0 in it. `half`: half the opening,
-- along the gate and through it. Endless on another floor.
function BarnGate.gap(base: CFrame, half: Vector2, at: Vector3, feet: number): number
	if math.abs(base.Y - feet) > FLOOR then
		return math.huge
	end
	local spot = base:PointToObjectSpace(Vector3.new(at.X, base.Y, at.Z))
	return Vector2.new(math.max(0, math.abs(spot.X) - half.X), math.max(0, math.abs(spot.Z) - half.Y)).Magnitude
end

return BarnGate
