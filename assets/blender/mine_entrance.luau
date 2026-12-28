-- The model fields of World 2's Mine Entrance animals, as their scripts print them, for Animals.SPECIES in src/shared/Animals.luau
-- once World 2 opens. Until then finishes.py reads the eyes from here. Speeds are in studs per second.
return {
	Skunk = {
		walkSpeed = 1.25,
		runSpeed = 4.60,
		fleeSpeed = 7.20,
		eyes = { left = Vector3.new(-0.165, 0.445, 0.095), right = Vector3.new(0.165, 0.445, 0.095), radius = 0.05, restLeft = Vector3.new(-0.165, 0.039, -0.453), restRight = Vector3.new(0.165, 0.039, -0.453) },
		neck = { centre = Vector3.new(0, -0.143, -0.04), axis = Vector3.new(0, 0.88, 0.474), radius = 0.353, noose = 0.389, restCentre = Vector3.new(0, -0.022, 0.147), restAxis = Vector3.new(0, 0.361, -0.933) },
	},
	RedFox = {
		walkSpeed = 3.40,
		runSpeed = 10.51,
		fleeSpeed = 14.77,
		eyes = { left = Vector3.new(-0.171, 0.407, 0.029), right = Vector3.new(0.171, 0.407, 0.029), radius = 0.0728, restLeft = Vector3.new(-0.171, 0.029, -0.407), restRight = Vector3.new(0.171, 0.029, -0.407) },
		neck = { centre = Vector3.new(0, -0.162, -0.451), axis = Vector3.new(0, 0.751, 0.661), radius = 0.506, noose = 0.557, restCentre = Vector3.new(0, -0.451, 0.162), restAxis = Vector3.new(0, 0.661, -0.751) },
	},
	BighornSheep = {
		walkSpeed = 3.00,
		runSpeed = 15.00,
		fleeSpeed = 21.00,
		eyes = { left = Vector3.new(-0.31, 0.473, 0.14), right = Vector3.new(0.31, 0.473, 0.14), radius = 0.094, restLeft = Vector3.new(-0.31, -0.226, -0.438), restRight = Vector3.new(0.31, -0.226, -0.438) },
		neck = { centre = Vector3.new(0, 0.001, -0.743), axis = Vector3.new(0, 0.042, 0.999), radius = 0.636, noose = 0.700, restCentre = Vector3.new(0, -0.537, 0.514), restAxis = Vector3.new(0, 0.692, -0.722) },
	},
	Cougar = {
		walkSpeed = 2.87,
		runSpeed = 15.43,
		fleeSpeed = 22.15,
		eyes = { left = Vector3.new(-0.223, 0.813, 0.277), right = Vector3.new(0.223, 0.813, 0.277), radius = 0.1092, restLeft = Vector3.new(-0.223, 0.316, -0.799), restRight = Vector3.new(0.223, 0.316, -0.799) },
		neck = { centre = Vector3.new(0, -0.355, -0.277), axis = Vector3.new(0, 0.89, 0.455), radius = 0.632, noose = 0.695, restCentre = Vector3.new(0, -0.294, 0.341), restAxis = Vector3.new(0, 0.498, -0.867) },
	},
	Wolverine = {
		walkSpeed = 1.65,
		runSpeed = 7.60,
		fleeSpeed = 11.50,
		eyes = { left = Vector3.new(-0.174, 0.508, 0.118), right = Vector3.new(0.174, 0.508, 0.118), radius = 0.052, restLeft = Vector3.new(-0.174, 0.118, -0.508), restRight = Vector3.new(0.174, 0.118, -0.508) },
		neck = { centre = Vector3.new(0, -0.22, -0.123), axis = Vector3.new(0, 0.954, 0.301), radius = 0.529, noose = 0.582, restCentre = Vector3.new(0, -0.123, 0.22), restAxis = Vector3.new(0, 0.301, -0.954) },
	},
}
