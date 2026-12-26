--!strict
-- What the server (BarnGateService) and the clients (BarnGates) agree on about
-- the gates in a barn's doorways and in fences. Barn.luau and FenceMesh.luau build each one as a Model named
-- "BarnGate" with one or two Models named "Leaf": pivot on the hinge, closed,
-- with the attribute OpenAngle (degrees around the pivot's Y axis). The gate's
-- optional attribute Label is what its prompt calls it.
return {
	MODEL_NAME = "BarnGate",
	LEAF_NAME = "Leaf",
	TAG = "FV_BarnGate",
	SWING_SECONDS = 0.6,
	OPEN_SECONDS = 8, -- then it closes by itself
	HELD = "Held", -- attribute of a barn's gate: true while a pen is joined to the barn there (FarmPens)
}
