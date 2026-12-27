--!strict
-- Where a rider sits on each animal, measured on the models by assets/blender/measure/seat.py
-- (run it again when a body or a clip changes). Studs at size 1, from the middle of
-- its footprint on the ground, -Z ahead; Shared/Riding.luau scales them.
--
--   height, z   the top of its back
--   half        half its width there, down to where a rider's feet are
--   bob         how the back goes up and down in each gait: `studs` either way, `times` a loop
--               of the clip, from `phase` (0 to 1) on
--
-- A colour with a body of its own has its own seat. An animal that isn't here can't be
-- ridden: the snakes, which have no back to sit on.

export type Bob = { studs: number, times: number, phase: number }
export type Seat = { height: number, z: number, half: number, bob: { [string]: Bob } }

return {
	Armadillo = { height = 1.64, z = -0.42, half = 0.75, bob = { Walk = { studs = 0.02, times = 2, phase = 0.13 }, Run = { studs = 0.09, times = 1, phase = 0.92 }, Flee = { studs = 0.12, times = 1, phase = 0.92 } } },
	Baboon = { height = 2.52, z = 0.22, half = 0.69, bob = { Walk = { studs = 0.03, times = 2, phase = 0.10 }, Run = { studs = 0.12, times = 1, phase = 0.93 }, Flee = { studs = 0.15, times = 1, phase = 0.93 } } },
	Buffalo = { height = 5.38, z = 0.72, half = 1.36, bob = { Walk = { studs = 0.06, times = 2, phase = 0.91 }, Run = { studs = 0.35, times = 1, phase = 0.26 }, Flee = { studs = 0.22, times = 1, phase = 0.01 } } },
	Cheetah = { height = 2.91, z = -0.84, half = 0.34, bob = { Walk = { studs = 0.01, times = 2, phase = 0.25 }, Run = { studs = 0.17, times = 1, phase = 0.34 }, Flee = { studs = 0.21, times = 1, phase = 0.34 } } },
	Chicken = { height = 1.21, z = -0.05, half = 0.39, bob = { Walk = { studs = 0.04, times = 2, phase = 0.68 }, Run = { studs = 0.04, times = 2, phase = 0.85 }, Flee = { studs = 0.06, times = 2, phase = 0.81 } } },
	Cow = { height = 3.92, z = 0.66, half = 1.19, bob = { Walk = { studs = 0.04, times = 2, phase = 0.90 }, Run = { studs = 0.25, times = 1, phase = 0.27 }, Flee = { studs = 0.11, times = 1, phase = 0.06 } } },
	Cow_Bull = { height = 4.26, z = 0.71, half = 1.26, bob = { Walk = { studs = 0.05, times = 2, phase = 0.92 }, Run = { studs = 0.29, times = 1, phase = 0.27 }, Flee = { studs = 0.14, times = 1, phase = 1.00 } } },
	Crocodile = { height = 2.82, z = -0.93, half = 2.23, bob = { Walk = { studs = 0.05, times = 2, phase = 0.13 }, Run = { studs = 0.10, times = 2, phase = 0.04 }, Flee = { studs = 0.08, times = 1, phase = 0.95 } } },
	Donkey = { height = 4.01, z = 0.26, half = 0.73, bob = { Walk = { studs = 0.02, times = 2, phase = 1.00 }, Run = { studs = 0.29, times = 1, phase = 0.32 }, Flee = { studs = 0.39, times = 1, phase = 0.33 } } },
	Duck = { height = 0.83, z = -0.01, half = 0.40, bob = { Walk = { studs = 0.00, times = 2, phase = 0.10 }, Run = { studs = 0.02, times = 2, phase = 0.89 }, Flee = { studs = 0.03, times = 2, phase = 0.83 } } },
	Elephant = { height = 10.54, z = 2.67, half = 2.54, bob = { Walk = { studs = 0.02, times = 2, phase = 0.93 }, Run = { studs = 0.07, times = 2, phase = 0.13 }, Flee = { studs = 0.09, times = 2, phase = 0.12 } } },
	Emu = { height = 3.45, z = -0.04, half = 0.78, bob = { Walk = { studs = 0.06, times = 2, phase = 0.65 }, Run = { studs = 0.11, times = 2, phase = 0.57 }, Flee = { studs = 0.19, times = 2, phase = 0.65 } } },
	Flamingo = { height = 3.46, z = -0.04, half = 0.65, bob = { Walk = { studs = 0.06, times = 2, phase = 0.64 }, Run = { studs = 0.12, times = 2, phase = 0.57 }, Flee = { studs = 0.17, times = 2, phase = 0.64 } } },
	Frog = { height = 0.87, z = 0.14, half = 0.63, bob = { Walk = { studs = 0.17, times = 1, phase = 0.66 }, Run = { studs = 0.26, times = 1, phase = 0.69 }, Flee = { studs = 0.33, times = 1, phase = 0.72 } } },
	Gazelle = { height = 3.24, z = -0.01, half = 0.46, bob = { Walk = { studs = 0.03, times = 2, phase = 0.20 }, Run = { studs = 0.16, times = 2, phase = 0.57 }, Flee = { studs = 0.19, times = 2, phase = 0.58 } } },
	GiantTortoise = { height = 3.59, z = 0.33, half = 1.52, bob = { Walk = { studs = 0.05, times = 2, phase = 0.08 }, Run = { studs = 0.04, times = 2, phase = 0.73 }, Flee = { studs = 0.03, times = 2, phase = 0.56 } } },
	Giraffe = { height = 8.00, z = 1.09, half = 1.06, bob = { Walk = { studs = 0.07, times = 2, phase = 0.17 }, Run = { studs = 0.15, times = 1, phase = 0.76 }, Flee = { studs = 0.18, times = 1, phase = 0.76 } } },
	Goat = { height = 2.17, z = 0.41, half = 0.54, bob = { Walk = { studs = 0.03, times = 2, phase = 0.90 }, Run = { studs = 0.15, times = 1, phase = 0.27 }, Flee = { studs = 0.07, times = 1, phase = 0.14 } } },
	Gorilla = { height = 3.71, z = 0.37, half = 1.70, bob = { Walk = { studs = 0.07, times = 2, phase = 0.24 }, Run = { studs = 0.52, times = 1, phase = 0.91 }, Flee = { studs = 0.66, times = 1, phase = 0.92 } } },
	Hippo = { height = 4.20, z = 1.12, half = 1.80, bob = { Walk = { studs = 0.04, times = 2, phase = 0.85 }, Run = { studs = 0.11, times = 2, phase = 0.32 }, Flee = { studs = 0.09, times = 1, phase = 0.16 } } },
	Horse = { height = 5.81, z = 0.09, half = 0.91, bob = { Walk = { studs = 0.05, times = 2, phase = 0.18 }, Run = { studs = 0.38, times = 1, phase = 0.33 }, Flee = { studs = 0.53, times = 1, phase = 0.34 } } },
	Hyena = { height = 3.51, z = 0.61, half = 0.68, bob = { Walk = { studs = 0.03, times = 1, phase = 0.15 }, Run = { studs = 0.17, times = 1, phase = 0.86 }, Flee = { studs = 0.25, times = 1, phase = 0.88 } } },
	Iguana = { height = 1.07, z = -0.68, half = 1.19, bob = { Walk = { studs = 0.07, times = 2, phase = 0.63 }, Run = { studs = 0.07, times = 2, phase = 0.60 }, Flee = { studs = 0.06, times = 2, phase = 0.62 } } },
	Jaguar = { height = 3.28, z = -0.36, half = 0.57, bob = { Walk = { studs = 0.01, times = 2, phase = 0.89 }, Run = { studs = 0.19, times = 1, phase = 0.30 }, Flee = { studs = 0.23, times = 1, phase = 0.30 } } },
	Koala = { height = 1.62, z = 0.28, half = 0.73, bob = { Walk = { studs = 0.02, times = 2, phase = 0.08 }, Run = { studs = 0.11, times = 1, phase = 0.94 }, Flee = { studs = 0.18, times = 1, phase = 0.97 } } },
	KomodoDragon = { height = 1.75, z = -0.92, half = 1.43, bob = { Walk = { studs = 0.03, times = 2, phase = 0.67 }, Run = { studs = 0.06, times = 2, phase = 0.66 }, Flee = { studs = 0.07, times = 2, phase = 0.67 } } },
	Lemur = { height = 1.86, z = -0.05, half = 0.46, bob = { Walk = { studs = 0.03, times = 2, phase = 0.08 }, Run = { studs = 0.15, times = 1, phase = 0.92 }, Flee = { studs = 0.24, times = 1, phase = 0.93 } } },
	Lion = { height = 4.25, z = -0.76, half = 1.25, bob = { Walk = { studs = 0.01, times = 2, phase = 0.29 }, Run = { studs = 0.17, times = 1, phase = 0.35 }, Flee = { studs = 0.21, times = 1, phase = 0.35 } } },
	Lion_Lioness = { height = 4.23, z = -0.74, half = 0.88, bob = { Walk = { studs = 0.01, times = 2, phase = 0.29 }, Run = { studs = 0.17, times = 1, phase = 0.34 }, Flee = { studs = 0.22, times = 1, phase = 0.35 } } },
	Llama = { height = 4.65, z = -0.49, half = 1.12, bob = { Walk = { studs = 0.01, times = 2, phase = 0.58 }, Run = { studs = 0.16, times = 1, phase = 0.36 }, Flee = { studs = 0.30, times = 1, phase = 0.37 } } },
	Macaque = { height = 2.77, z = 0.19, half = 0.69, bob = { Walk = { studs = 0.03, times = 2, phase = 0.85 }, Run = { studs = 0.16, times = 1, phase = 0.91 }, Flee = { studs = 0.22, times = 1, phase = 0.92 } } },
	Meerkat = { height = 1.25, z = -0.08, half = 0.33, bob = { Walk = { studs = 0.03, times = 2, phase = 0.10 }, Run = { studs = 0.08, times = 1, phase = 0.98 }, Flee = { studs = 0.10, times = 1, phase = 0.98 } } },
	Ostrich = { height = 4.41, z = -0.42, half = 0.98, bob = { Walk = { studs = 0.06, times = 2, phase = 0.64 }, Run = { studs = 0.15, times = 2, phase = 0.57 }, Flee = { studs = 0.24, times = 2, phase = 0.64 } } },
	Pig = { height = 2.58, z = -0.04, half = 0.82, bob = { Walk = { studs = 0.03, times = 2, phase = 0.90 }, Run = { studs = 0.14, times = 1, phase = 0.26 }, Flee = { studs = 0.08, times = 1, phase = 0.09 } } },
	Pig_Hog = { height = 3.02, z = 0.22, half = 0.89, bob = { Walk = { studs = 0.04, times = 2, phase = 0.91 }, Run = { studs = 0.17, times = 1, phase = 0.26 }, Flee = { studs = 0.10, times = 1, phase = 0.03 } } },
	Rabbit = { height = 1.29, z = 0.01, half = 0.44, bob = { Walk = { studs = 0.04, times = 1, phase = 0.74 }, Run = { studs = 0.17, times = 1, phase = 0.81 }, Flee = { studs = 0.22, times = 1, phase = 0.84 } } },
	Rhino = { height = 6.41, z = 1.49, half = 1.93, bob = { Walk = { studs = 0.05, times = 2, phase = 0.10 }, Run = { studs = 0.22, times = 2, phase = 0.31 }, Flee = { studs = 0.07, times = 1, phase = 0.78 } } },
	Sheep = { height = 2.87, z = 0.33, half = 1.09, bob = { Walk = { studs = 0.02, times = 2, phase = 0.87 }, Run = { studs = 0.14, times = 1, phase = 0.26 }, Flee = { studs = 0.07, times = 1, phase = 0.17 } } },
	Sloth = { height = 1.51, z = 0.19, half = 1.08, bob = { Walk = { studs = 0.03, times = 2, phase = 0.09 }, Run = { studs = 0.04, times = 2, phase = 0.09 }, Flee = { studs = 0.14, times = 1, phase = 0.95 } } },
	Tiger = { height = 3.68, z = -0.65, half = 0.74, bob = { Walk = { studs = 0.00, times = 1, phase = 0.81 }, Run = { studs = 0.19, times = 1, phase = 0.30 }, Flee = { studs = 0.22, times = 1, phase = 0.30 } } },
	Toucan = { height = 1.22, z = 0.22, half = 0.44, bob = { Walk = { studs = 0.02, times = 2, phase = 0.17 }, Run = { studs = 0.03, times = 2, phase = 0.07 }, Flee = { studs = 0.04, times = 2, phase = 0.86 } } },
	TreeFrog = { height = 1.06, z = 0.21, half = 0.76, bob = { Walk = { studs = 0.22, times = 1, phase = 0.67 }, Run = { studs = 0.31, times = 1, phase = 0.71 }, Flee = { studs = 0.38, times = 1, phase = 0.75 } } },
	Turkey = { height = 1.92, z = -0.02, half = 0.64, bob = { Walk = { studs = 0.02, times = 2, phase = 0.09 }, Run = { studs = 0.07, times = 2, phase = 0.85 }, Flee = { studs = 0.10, times = 2, phase = 0.81 } } },
	Vulture = { height = 2.21, z = 0.02, half = 0.68, bob = { Walk = { studs = 0.03, times = 2, phase = 0.11 }, Run = { studs = 0.07, times = 2, phase = 0.87 }, Flee = { studs = 0.10, times = 2, phase = 0.82 } } },
	Warthog = { height = 2.59, z = 0.62, half = 0.59, bob = { Walk = { studs = 0.03, times = 2, phase = 0.09 }, Run = { studs = 0.18, times = 1, phase = 0.91 }, Flee = { studs = 0.21, times = 1, phase = 0.91 } } },
	Zebra = { height = 4.37, z = -0.22, half = 0.88, bob = { Walk = { studs = 0.04, times = 2, phase = 0.15 }, Run = { studs = 0.32, times = 1, phase = 0.35 }, Flee = { studs = 0.43, times = 1, phase = 0.35 } } },
} :: { [string]: Seat }
