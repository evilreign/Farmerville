--!strict
-- Written by assets/blender/worn_gear.py. Don't edit by hand.
-- Every boot mesh in FarmPack_Worn: { middle x, y, z, size x, y, z } in studs. The sole
-- is at Y = 0 and the toe points to +Z. They fit a foot of FOOT with a lower leg of LEG on it.
return {
	FOOT = Vector3.new(1, 0.3, 1),
	LEG = Vector3.new(1, 1.2, 1),
	BOOTS = {
		[2] = {
			FootL = { 0, 0.251, 0.095, 1.24, 0.573, 1.49 },
			FootR = { 0, 0.251, 0.095, 1.24, 0.573, 1.49 },
			ShaftL = { 0, 0.833, -0, 1.315, 1.107, 1.315 },
			ShaftR = { 0, 0.833, -0, 1.315, 1.107, 1.315 },
		},
		[3] = {
			FootL = { 0, 0.251, 0.095, 1.24, 0.573, 1.49 },
			FootR = { 0, 0.251, 0.095, 1.24, 0.573, 1.49 },
			ShaftL = { 0, 0.623, -0, 1.315, 0.687, 1.315 },
			ShaftR = { 0, 0.623, -0, 1.315, 0.687, 1.315 },
		},
		[4] = {
			FootL = { 0, 0.251, 0.185, 1.24, 0.573, 1.67 },
			FootR = { 0, 0.251, 0.185, 1.24, 0.573, 1.67 },
			ShaftL = { 0, 0.913, -0, 1.34, 1.265, 1.325 },
			ShaftR = { 0, 0.913, -0, 1.34, 1.265, 1.325 },
		},
		[5] = {
			FootL = { 0, 0.251, -0.025, 1.328, 0.573, 2.09 },
			FootR = { 0, 0.251, -0.025, 1.328, 0.573, 2.09 },
			ShaftL = { 0, 0.913, -0, 1.34, 1.265, 1.325 },
			ShaftR = { 0, 0.913, -0, 1.34, 1.265, 1.325 },
		},
		[6] = {
			FootL = { 0, 0.251, 0.185, 1.24, 0.573, 1.67 },
			FootR = { 0, 0.251, 0.185, 1.24, 0.573, 1.67 },
			ShaftL = { 0.088, 0.875, -0, 1.515, 1.34, 1.325 },
			ShaftR = { -0.088, 0.875, -0, 1.515, 1.34, 1.325 },
		},
	} :: { [number]: { [string]: { number } } },
}
