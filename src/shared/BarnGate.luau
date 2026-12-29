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
	SWING_SECONDS = 0.6,
	OPEN_SECONDS = 8, -- then it closes by itself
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

return BarnGate
