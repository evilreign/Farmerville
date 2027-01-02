--!strict
-- Farm animals: horses, cows (and bulls), sheep, goats, pigs (and hogs),
-- buffalo, donkeys, llamas, chickens, ducks, turkeys, ostriches, emus,
-- rabbits and frogs; in the jungle tree frogs, toucans, koalas, sloths, lemurs,
-- flamingos, macaques, giant tortoises, crocodiles, hippos, komodo dragons,
-- anacondas, gorillas, jaguars and tigers; and on the savannah iguanas,
-- armadillos, vultures, warthogs, baboons, meerkats, zebras, gazelles, hyenas
-- and king cobras.
--
-- The models are skinned meshes made in Blender (assets/blender/horse.py,
-- cow.py, spec in assets/blender/ANIMAL_SPEC.md) and imported once into
--
--   ReplicatedStorage.Assets.Animals          (Folder)
--     Horse_Bay, Cow_Holstein, ...            (rigged Models, one per colour)
--     Clips                                   (Folder)
--       Horse_Walk, Cow_Flee, ...             (CurveAnimations sortImported
--                                              builds from the clip data in
--                                              src/server/AnimalClipData)
--
-- The animations are ordinary Roblox animations played through an Animator
-- (src/client/AnimalAnimator.luau). sortImported builds them in Studio
-- from the clip data, fitted to however the importer converted the bones,
-- and they can be opened and edited in the Animation Editor. See
-- docs/ANIMALS.md for the import steps and for publishing them before the
-- game goes live.
--
-- How it stays cheap with many animals:
--   * The server never moves an animal every frame. To walk somewhere it sets
--     a few attributes once per leg (from, to, start time, speed, gait) and
--     snaps the model to the end point when the leg is over.
--   * Each client slides the animals near it along that leg and plays their
--     animations locally (src/client/AnimalAnimator.luau). Animals far from
--     the camera are not animated at all.
--   * One mesh, one texture and one AnimationController per animal. No
--     Humanoid, no physics, no collisions.
--
-- Command bar while playing (server side), to see them move:
--   require(game.ReplicatedStorage.Shared.Animals).demo()

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local PenWalk = require(script.Parent.PenWalk)
local AnimalNav = require(script.Parent.AnimalNav)
local AnimalHerd = require(script.Parent.AnimalHerd)
local PathGround = require(script.Parent.PathGround)
local AnimalClipBuilder = require(script.Parent.AnimalClipBuilder)
local FinishLook = require(script.Parent.FinishLook)
local Finishes = require(script.Parent.Config.Finishes)

local Animals = {}

Animals.TAG = "FV_Animal"
Animals.CLIPS = { "Idle", "Walk", "Run", "Graze", "Startle", "Flee", "Struggle", "Exhausted", "Squint", "Blink" }
-- The ones that carry it somewhere.
Animals.GAITS = { Walk = true, Run = true, Flee = true } :: { [string]: boolean }
-- Clips that play once instead of looping.
Animals.ONE_SHOT = { Startle = true, Squint = true, Blink = true } :: { [string]: boolean }

export type Neck = {
	centre: Vector3,
	axis: Vector3,
	radius: number,
	noose: number,
	restCentre: Vector3,
	restAxis: Vector3,
	-- An oval throat noose (the frogs, the crocodile, the cheetah): noose is
	-- its longer half-axis, wide shorter over longer, across when the longer
	-- runs side to side. Fitted round the body where the loop sits, +6%
	-- (Alex, 27 Dec: the round loop hung loose on a huge frog).
	wide: number?,
	across: boolean?,
	-- How much a throat noose turns with the head rather than the neck bone
	-- (0..1, 0.5 when left out). The meerkat stands up with its head bent
	-- forward on an upright neck: following the head half tilted its loop
	-- across the neck (Alex, 27 Dec), so it follows the neck.
	follow: number?,
	-- Where the lasso rests: at the base of the neck, by the shoulders (Alex,
	-- 26 Dec: "too high up on its neck"). Measured by
	-- assets/blender/measure/base.py. restCentre is from `bone`'s rest
	-- position in the model's own axes at size 1; noose is the loop's
	-- half-height and wide its width over its height (a horse's neck is an
	-- upright oval there). Without it the loop sits at the throat (above).
	base: NeckBase?,
}

export type NeckBase = {
	bone: string,
	restCentre: Vector3,
	restAxis: Vector3,
	noose: number, -- the loop's longer half-axis
	wide: number, -- shorter over longer
	across: boolean?, -- true: the longer axis is side to side (else up and down)
	head: Vector3?, -- the head's middle from the Head bone, model axes, size 1: the rope keeps off it
	headRadius: number?,
	land: number?, -- the open loop lands this many nooses up the neck from here (clear of the face)
}

export type Species = {
	-- Ground speed (studs/s) of the Walk, Run and Flee clips at playback speed
	-- 1 and scale 1. The client scales playback by actualSpeed / clipSpeed so
	-- hooves don't slide.
	walkSpeed: number,
	runSpeed: number,
	fleeSpeed: number,
	-- Size multiplier applied when spawning (1 = the size in the .glb). Speeds
	-- above are multiplied by it too (see Animals.speed).
	scale: number,
	-- Extra turn (degrees) if a species ever imports facing the wrong way.
	yawOffset: number,
	-- Built-in stats, the same for every animal of the species: levels, like the
	-- player's own Speed and Strength, with no maximum. A player starts at 1 and
	-- can reach 50, then 100, 175 and 250 after one, two and three rebirths
	-- (Config/Levels.luau). World 1's meadow zones (Animals.ZONES):
	--   Zone 1  1-8, strength 1-7       Frog, Duck, Chicken, Rabbit, Turkey
	--   Zone 2  10-38, strength 10-38   Sheep, Goat, Pig, Llama, Donkey
	--   Zone 3  36-80, strength 40-80   Emu, Cow, Horse, Ostrich, Buffalo (the Buffalo wants a rebirth)
	-- and its jungle zones:
	--   Zone 4  80-116, strength 83-112    TreeFrog, Toucan, Koala, Sloth, Lemur (a rebirth)
	--   Zone 5  103-150, strength 115-150  Flamingo, Macaque, GiantTortoise, Crocodile, Hippo (rebirths 1 and 2)
	--   Zone 6  138-180, strength 152-175  KomodoDragon, Anaconda, Gorilla, Jaguar, Tiger (2 rebirths)
	-- The savannah, for players with 2 or 3 rebirths:
	--   Zone 7  166-210, strength 178-210  Iguana, Armadillo, Vulture, Warthog, Baboon
	--   Zone 8  204-240, strength 213-235  Meerkat, Zebra, Gazelle, Hyena, KingCobra
	--   Zone 9  226-270, strength 239-270  Giraffe, Cheetah, Rhino, Lion, Elephant
	-- World 2:
	--   Zone 1 (Mine Entrance)     270-306, strength 275-310  Skunk, RedFox, BighornSheep, Wolverine, Cougar
	--   Zone 2 (Gem Tunnels)       308-352, strength 315-350  Dodo, Procoptodon, IrishElk, Andrewsarchus, Megatherium
	--   Zone 3 (The Breakthrough)  350-402, strength 355-400  Compsognathus, Protoceratops, Gallimimus, Plateosaurus, Kentrosaurus
	--   Zone 6 (Frozen Vault)      580-625, strength 574-630  Leaellynasaura, DireWolf, WoollyRhino, Yeti, WoollyMammoth
	--   Zone 8 (Lava Fields)       732-778, strength 720-780  FireSalamander, Concavenator, Carnotaurus, Spinosaurus, TRex
	-- The weakest animal of a zone is always stronger than the strongest one of the zone before
	-- (Alex; tests/zone_strength). So World 2's first zone starts above 270 (docs/CHASE.md).
	stats: { speed: number, strength: number },
	-- Published animation ids by clip name, for the live game (docs/ANIMALS.md,
	-- "Publishing"). In Studio the imported clips play without them.
	clipIds: { [string]: string },
	-- Eye centres and radius (studs), for close-ups such as the chase's
	-- squint. left/right are offsets in the Head bone's own frame at rest
	-- (follow the head as it moves). restLeft/restRight are the same points as
	-- offsets from the Head bone's position in the model's frame at rest
	-- (x = right, y = up, -z = forward). Measured from the exported .glb.
	eyes: { left: Vector3, right: Vector3, radius: number, restLeft: Vector3, restRight: Vector3 }?,
	-- Where a lasso noose sits round the neck (the throat latch, just behind
	-- the head), in the .glb; multiply by Animals.modelScale. centre and axis
	-- (unit, pointing toward the head) are in the Head bone's frame at rest;
	-- restCentre/restAxis are the same as offsets from the Head bone's
	-- position in the model's frame (x = right, y = up, -z = forward).
	-- radius encloses the neck's skin (+3%); noose is 10% bigger, so a rope
	-- of that radius sits on the fur. Measured from the exported .glb.
	neck: Neck?,
}

-- Speeds come from the Blender generators (printed at the end of each run).
Animals.SPECIES = {
	Horse = {
		walkSpeed = 4.05,
		runSpeed = 19,
		fleeSpeed = 26,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 62, strength = 50 },
		eyes = { left = Vector3.new(-0.504, 0.871, 0.245), right = Vector3.new(0.504, 0.871, 0.245), radius = 0.121, restLeft = Vector3.new(-0.504, -0.476, -0.77), restRight = Vector3.new(0.504, -0.476, -0.77) },
		neck = { centre = Vector3.new(0.0, -0.155, -0.937), axis = Vector3.new(0.0, -0.23, 0.973), radius = 0.843, noose = 0.927, restCentre = Vector3.new(0.0, -0.521, 0.795), restAxis = Vector3.new(0.0, 0.828, -0.561), base = { bone = "Neck", restCentre = Vector3.new(0.000, 1.047, 0.062), restAxis = Vector3.new(0.000, 0.828, -0.561), noose = 1.100, wide = 0.61, head = Vector3.new(0.002, -1.076, -0.936), headRadius = 1.103, land = 0.9 } },
		clipIds = {
			-- Walk = "rbxassetid://1234567890",
		},
	},
	Cow = {
		walkSpeed = 2.0,
		runSpeed = 8.36,
		fleeSpeed = 12.94,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 36, strength = 48 },
		eyes = { left = Vector3.new(-0.462, 0.719, 0.312), right = Vector3.new(0.462, 0.719, 0.312), radius = 0.132, restLeft = Vector3.new(-0.462, 0.208, -0.756), restRight = Vector3.new(0.462, 0.208, -0.756) },
		neck = { centre = Vector3.new(0.0, -0.081, -0.04), axis = Vector3.new(0.0, 0.894, 0.448), radius = 0.644, noose = 0.622, restCentre = Vector3.new(0.0, -0.029, 0.086), restAxis = Vector3.new(0.0, 0.319, -0.948) },
		clipIds = {},
	},
	-- Cow_Bull and Pig_Hog are variants with their own body; they share their
	-- species' rig, clips, speeds and stats.
	Sheep = {
		walkSpeed = 1.2,
		runSpeed = 4.71,
		fleeSpeed = 8.53,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 10, strength = 10 },
		eyes = { left = Vector3.new(-0.181, 0.462, 0.219), right = Vector3.new(0.181, 0.462, 0.219), radius = 0.073, restLeft = Vector3.new(-0.181, 0.1, -0.501), restRight = Vector3.new(0.181, 0.1, -0.501) },
		neck = { centre = Vector3.new(0.0, -0.087, -0.042), axis = Vector3.new(0.0, 0.759, 0.651), radius = 0.549, noose = 0.561, across = true, wide = 0.75, restCentre = Vector3.new(0.0, -0.02, 0.095), restAxis = Vector3.new(0.0, 0.447, -0.894) },
		clipIds = {},
	},
	Goat = {
		walkSpeed = 1.46,
		runSpeed = 5.83,
		fleeSpeed = 9.09,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 18, strength = 13 },
		eyes = { left = Vector3.new(-0.152, 0.266, 0.19), right = Vector3.new(0.152, 0.266, 0.19), radius = 0.055, restLeft = Vector3.new(-0.152, 0.097, -0.312), restRight = Vector3.new(0.152, 0.097, -0.312) },
		neck = { centre = Vector3.new(0.0, -0.033, -0.068), axis = Vector3.new(0.0, 0.368, 0.93), radius = 0.227, noose = 0.218, restCentre = Vector3.new(0.0, -0.054, 0.052), restAxis = Vector3.new(0.0, 0.768, -0.64) },
		clipIds = {},
	},
	Pig = {
		walkSpeed = 1.31,
		runSpeed = 6.25,
		fleeSpeed = 9.3,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 13, strength = 18 },
		eyes = { left = Vector3.new(-0.296, 0.433, 0.432), right = Vector3.new(0.296, 0.433, 0.432), radius = 0.056, restLeft = Vector3.new(-0.296, 0.203, -0.577), restRight = Vector3.new(0.296, 0.203, -0.577) },
		neck = { centre = Vector3.new(0.001, 0.022, -0.057), axis = Vector3.new(0.0, 0.931, 0.365), radius = 0.654, noose = 0.644, restCentre = Vector3.new(0.001, -0.061, 0.004), restAxis = Vector3.new(0.0, -0.071, -0.997) },
		clipIds = {},
	},
	Buffalo = {
		walkSpeed = 2.15,
		runSpeed = 8.79,
		fleeSpeed = 13.82,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 58, strength = 80 },
		eyes = { left = Vector3.new(-0.64, 1.11, 0.647), right = Vector3.new(0.64, 1.11, 0.647), radius = 0.147, restLeft = Vector3.new(-0.64, -0.177, -1.272), restRight = Vector3.new(0.64, -0.177, -1.272) },
		neck = { centre = Vector3.new(0.0, 0.1, -0.092), axis = Vector3.new(0.0, 0.941, 0.338), radius = 1.217, noose = 1.240, wide = 0.80, restCentre = Vector3.new(0.0, -0.134, -0.022), restAxis = Vector3.new(0.0, -0.316, -0.949) },
		clipIds = {},
	},
	Donkey = {
		walkSpeed = 2.8,
		runSpeed = 11.5,
		fleeSpeed = 16,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 28, strength = 38 },
		eyes = { left = Vector3.new(-0.401, 0.725, 0.186), right = Vector3.new(0.401, 0.725, 0.186), radius = 0.087, restLeft = Vector3.new(-0.401, -0.377, -0.647), restRight = Vector3.new(0.401, -0.377, -0.647) },
		neck = { centre = Vector3.new(0.0, -0.071, -0.788), axis = Vector3.new(0.0, -0.177, 0.984), radius = 0.615, noose = 0.676, restCentre = Vector3.new(0.0, -0.512, 0.604), restAxis = Vector3.new(0.0, 0.825, -0.565), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.663, 0.123), restAxis = Vector3.new(0.000, 0.825, -0.565), noose = 0.902, wide = 0.61, head = Vector3.new(-0.000, -0.917, -0.797), headRadius = 0.863, land = 0.5 } },
		clipIds = {},
	},
	Llama = {
		walkSpeed = 3.0,
		runSpeed = 13,
		fleeSpeed = 18,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 32, strength = 25 },
		eyes = { left = Vector3.new(-0.327, 0.479, 0.17), right = Vector3.new(0.327, 0.479, 0.17), radius = 0.094, restLeft = Vector3.new(-0.327, 0.021, -0.508), restRight = Vector3.new(0.327, 0.021, -0.508) },
		neck = { centre = Vector3.new(0.0, 0.066, -0.388), axis = Vector3.new(0.0, -0.026, 1.0), radius = 0.612, noose = 0.673, restCentre = Vector3.new(0.0, -0.39, 0.052), restAxis = Vector3.new(0.0, 0.963, -0.271), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.667, -0.153), restAxis = Vector3.new(0.000, 0.963, -0.271), noose = 0.807, head = Vector3.new(0.010, -0.094, -0.494), headRadius = 0.681, land = 0.7 } },
		clipIds = {},
	},
	Chicken = {
		walkSpeed = 0.68,
		runSpeed = 2.7,
		fleeSpeed = 5.01,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 3, strength = 2 },
		eyes = { left = Vector3.new(-0.104, 0.149, 0.069), right = Vector3.new(0.104, 0.149, 0.069), radius = 0.041, restLeft = Vector3.new(-0.104, 0.109, -0.123), restRight = Vector3.new(0.104, 0.109, -0.123) },
		neck = { centre = Vector3.new(0.0, -0.016, -0.052), axis = Vector3.new(0.0, 0.685, 0.728), radius = 0.112, noose = 0.123, restCentre = Vector3.new(0.0, -0.055, 0.0), restAxis = Vector3.new(0.0, 0.894, -0.447), base = { bone = "Neck", restCentre = Vector3.new(-0.000, 0.267, -0.017), restAxis = Vector3.new(0.000, 0.972, -0.236), noose = 0.207, wide = 0.80, head = Vector3.new(-0.002, 0.116, -0.106), headRadius = 0.159, land = 0.7 } },
		clipIds = {},
	},
	Duck = {
		walkSpeed = 0.5,
		runSpeed = 1.89,
		fleeSpeed = 3.53,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 1, strength = 1 },
		eyes = { left = Vector3.new(-0.108, 0.16, 0.118), right = Vector3.new(0.108, 0.16, 0.118), radius = 0.033, restLeft = Vector3.new(-0.108, 0.167, -0.108), restRight = Vector3.new(0.108, 0.167, -0.108) },
		neck = { centre = Vector3.new(0.0, -0.039, -0.057), axis = Vector3.new(0.0, 0.642, 0.767), radius = 0.092, noose = 0.101, restCentre = Vector3.new(0.0, -0.067, 0.016), restAxis = Vector3.new(0.0, 0.945, -0.327), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.223, -0.031), restAxis = Vector3.new(0.000, 0.988, -0.154), noose = 0.139, head = Vector3.new(-0.003, 0.147, -0.121), headRadius = 0.149, land = 1.5 } },
		clipIds = {},
	},
	Turkey = {
		walkSpeed = 1.0,
		runSpeed = 3.86,
		fleeSpeed = 6.47,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 8, strength = 7 },
		eyes = { left = Vector3.new(-0.104, 0.178, 0.09), right = Vector3.new(0.104, 0.178, 0.09), radius = 0.041, restLeft = Vector3.new(-0.104, 0.142, -0.14), restRight = Vector3.new(0.104, 0.142, -0.14) },
		neck = { centre = Vector3.new(0.0, 0.008, -0.019), axis = Vector3.new(0.0, 0.678, 0.735), radius = 0.14, noose = 0.154, restCentre = Vector3.new(0.0, -0.016, -0.014), restAxis = Vector3.new(0.0, 0.912, -0.41), base = { bone = "Neck2", restCentre = Vector3.new(0.000, 0.015, -0.029), restAxis = Vector3.new(0.000, 0.956, -0.295), noose = 0.152, head = Vector3.new(-0.001, 0.123, -0.147), headRadius = 0.144, land = 1.5 } },
		clipIds = {},
	},
	Ostrich = {
		walkSpeed = 4.2,
		runSpeed = 18,
		fleeSpeed = 25,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 76, strength = 57 },
		eyes = { left = Vector3.new(-0.189, 0.187, 0.204), right = Vector3.new(0.189, 0.187, 0.204), radius = 0.072, restLeft = Vector3.new(-0.189, 0.218, -0.171), restRight = Vector3.new(0.189, 0.218, -0.171) },
		neck = { centre = Vector3.new(0.0, -0.021, -0.155), axis = Vector3.new(0.0, 0.123, 0.992), radius = 0.133, noose = 0.146, restCentre = Vector3.new(0.0, -0.156, 0.009), restAxis = Vector3.new(0.0, 0.999, -0.048), base = { bone = "Neck", restCentre = Vector3.new(-0.000, 0.677, -0.140), restAxis = Vector3.new(0.000, 0.978, -0.208), noose = 0.223, head = Vector3.new(-0.000, 0.162, -0.175), headRadius = 0.242, land = 1.5 } },
		clipIds = {},
	},
	Emu = {
		walkSpeed = 3.0,
		runSpeed = 14,
		fleeSpeed = 20,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 40, strength = 40 },
		eyes = { left = Vector3.new(-0.153, 0.148, 0.161), right = Vector3.new(0.153, 0.148, 0.161), radius = 0.049, restLeft = Vector3.new(-0.153, 0.173, -0.134), restRight = Vector3.new(0.153, 0.173, -0.134) },
		neck = { centre = Vector3.new(0.0, -0.017, -0.145), axis = Vector3.new(0.0, 0.117, 0.993), radius = 0.114, noose = 0.125, restCentre = Vector3.new(0.0, -0.146, 0.005), restAxis = Vector3.new(0.0, 0.999, -0.036), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.394, -0.110), restAxis = Vector3.new(0.000, 0.951, -0.309), noose = 0.235, head = Vector3.new(-0.003, 0.133, -0.124), headRadius = 0.180, land = 1.5 } },
		clipIds = {},
	},
	Rabbit = {
		walkSpeed = 1.4,
		runSpeed = 6.0,
		fleeSpeed = 10,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 5, strength = 4 },
		eyes = { left = Vector3.new(-0.173, 0.281, 0.118), right = Vector3.new(0.173, 0.281, 0.118), radius = 0.068, restLeft = Vector3.new(-0.173, 0.104, -0.286), restRight = Vector3.new(0.173, 0.104, -0.286) },
		neck = { centre = Vector3.new(0, -0.01, -0.16), axis = Vector3.new(0, 0.606, 0.795), radius = 0.283, noose = 0.311, restCentre = Vector3.new(0, -0.16, 0.017), restAxis = Vector3.new(0, 0.765, -0.644) },
		clipIds = {},
	},
	Frog = {
		walkSpeed = 1.0,
		runSpeed = 3.0,
		fleeSpeed = 6.5,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 1, strength = 1 },
		eyes = { left = Vector3.new(-0.247, 0.223, 0.205), right = Vector3.new(0.247, 0.223, 0.205), radius = 0.086, restLeft = Vector3.new(-0.247, 0.232, -0.195), restRight = Vector3.new(0.247, 0.232, -0.195) },
		neck = { centre = Vector3.new(0, -0.123, -0.166), axis = Vector3.new(0, 0.981, 0.192), radius = 0.372, noose = 0.409, restCentre = Vector3.new(0, -0.18, 0.101), restAxis = Vector3.new(0, 0.316, -0.949), wide = 0.70, across = true },
		clipIds = {},
	},
	TreeFrog = {
		walkSpeed = 1.27,
		runSpeed = 3.82,
		fleeSpeed = 8.28,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 84, strength = 83 },
		eyes = { left = Vector3.new(-0.45, 0.254, 0.194), right = Vector3.new(0.45, 0.254, 0.194), radius = 0.182, restLeft = Vector3.new(-0.45, 0.194, -0.254), restRight = Vector3.new(0.45, 0.194, -0.254) },
		neck = { centre = Vector3.new(0, -0.027, -0.101), axis = Vector3.new(0, 0.848, 0.53), radius = 0.421, noose = 0.433, restCentre = Vector3.new(0, -0.101, 0.027), restAxis = Vector3.new(0, 0.53, -0.848), wide = 0.69, across = true },
		clipIds = {},
	},
	Toucan = {
		walkSpeed = 0.65,
		runSpeed = 2.4,
		fleeSpeed = 4.36,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 92, strength = 88 },
		eyes = { left = Vector3.new(-0.226, 0.217, 0.098), right = Vector3.new(0.226, 0.217, 0.098), radius = 0.062, restLeft = Vector3.new(-0.226, 0.174, -0.162), restRight = Vector3.new(0.226, 0.174, -0.162) },
		neck = { centre = Vector3.new(0, -0.041, -0.046), axis = Vector3.new(0, 0.805, 0.594), radius = 0.221, noose = 0.215, restCentre = Vector3.new(0, -0.058, 0.02), restAxis = Vector3.new(0, 0.857, -0.514) },
		clipIds = {},
	},
	Koala = {
		walkSpeed = 1.15,
		runSpeed = 4.6,
		fleeSpeed = 7.4,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 84, strength = 103 },
		eyes = { left = Vector3.new(-0.317, 0.811, 0.243), right = Vector3.new(0.317, 0.811, 0.243), radius = 0.088, restLeft = Vector3.new(-0.317, 0.397, -0.747), restRight = Vector3.new(0.317, 0.397, -0.747) },
		neck = { centre = Vector3.new(0, -0.083, -0.035), axis = Vector3.new(0, 0.802, 0.598), radius = 0.462, noose = 0.450, restCentre = Vector3.new(0, -0.05, 0.075), restAxis = Vector3.new(0, 0.743, -0.669) },
		clipIds = {},
	},
	Sloth = {
		walkSpeed = 0.8,
		runSpeed = 3.6,
		fleeSpeed = 6.4,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 80, strength = 112 },
		eyes = { left = Vector3.new(-0.217, 0.661, 0.114), right = Vector3.new(0.217, 0.661, 0.114), radius = 0.078, restLeft = Vector3.new(-0.217, 0.228, -0.631), restRight = Vector3.new(0.217, 0.228, -0.631) },
		neck = { centre = Vector3.new(0, -0.149, -0.028), axis = Vector3.new(0, 0.942, 0.337), radius = 0.393, noose = 0.378, restCentre = Vector3.new(0, -0.053, 0.141), restAxis = Vector3.new(0, 0.496, -0.868) },
		clipIds = {},
	},
	Lemur = {
		walkSpeed = 1.9,
		runSpeed = 7.6,
		fleeSpeed = 12.5,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 116, strength = 98 },
		eyes = { left = Vector3.new(-0.209, 0.522, 0.126), right = Vector3.new(0.209, 0.522, 0.126), radius = 0.088, restLeft = Vector3.new(-0.209, 0.249, -0.475), restRight = Vector3.new(0.209, 0.249, -0.475) },
		neck = { centre = Vector3.new(0, -0.095, -0.042), axis = Vector3.new(0, 0.749, 0.662), radius = 0.246, noose = 0.243, restCentre = Vector3.new(0, -0.064, 0.082), restAxis = Vector3.new(0, 0.824, -0.567) },
		clipIds = {},
	},
	-- Zone 5, the Lost Lagoon
	Flamingo = {
		walkSpeed = 2.6,
		runSpeed = 12,
		fleeSpeed = 18,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 114, strength = 115 },
		eyes = { left = Vector3.new(-0.127, 0.117, 0.247), right = Vector3.new(0.127, 0.117, 0.247), radius = 0.082, restLeft = Vector3.new(-0.127, 0.188, -0.199), restRight = Vector3.new(0.127, 0.188, -0.199) },
		neck = { centre = Vector3.new(0, 0.076, -0.485), axis = Vector3.new(0, -0.268, 0.963), radius = 0.145, noose = 0.16, restCentre = Vector3.new(0, -0.479, 0.105), restAxis = Vector3.new(0, 0.995, -0.1), base = { bone = "Neck", restCentre = Vector3.new(-0.000, 0.461, -0.324), restAxis = Vector3.new(0.000, 0.940, -0.342), noose = 0.181, head = Vector3.new(-0.001, 0.049, -0.337), headRadius = 0.394, land = 1.5 } },
		clipIds = {},
	},
	Macaque = {
		walkSpeed = 1.9,
		runSpeed = 9.5,
		fleeSpeed = 15,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 122, strength = 122 },
		eyes = { left = Vector3.new(-0.111, 0.534, 0.082), right = Vector3.new(0.111, 0.534, 0.082), radius = 0.078, restLeft = Vector3.new(-0.111, 0.205, -0.5), restRight = Vector3.new(0.111, 0.205, -0.5) },
		neck = { centre = Vector3.new(0, -0.207, -0.096), axis = Vector3.new(0, 0.918, 0.396), radius = 0.527, noose = 0.508, restCentre = Vector3.new(0, -0.142, 0.178), restAxis = Vector3.new(0, 0.6, -0.8) },
		clipIds = {},
	},
	GiantTortoise = {
		walkSpeed = 0.9,
		runSpeed = 3.2,
		fleeSpeed = 7.5,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 103, strength = 142 },
		eyes = { left = Vector3.new(-0.21, 0.426, 0.188), right = Vector3.new(0.21, 0.426, 0.188), radius = 0.1, restLeft = Vector3.new(-0.21, 0.211, -0.415), restRight = Vector3.new(0.21, 0.211, -0.415) },
		neck = { centre = Vector3.new(0, -0.286, -0.416), axis = Vector3.new(0, 0.597, 0.803), radius = 0.321, noose = 0.325, restCentre = Vector3.new(0, -0.431, 0.264), restAxis = Vector3.new(0, 0.834, -0.552) },
		clipIds = {},
	},
	Crocodile = {
		walkSpeed = 1.9,
		runSpeed = 7.5,
		fleeSpeed = 14,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 128, strength = 146 },
		eyes = { left = Vector3.new(-0.595, 0.902, 0.666), right = Vector3.new(0.595, 0.902, 0.666), radius = 0.15, restLeft = Vector3.new(-0.595, 0.636, -0.923), restRight = Vector3.new(0.595, 0.636, -0.923) },
		neck = { centre = Vector3.new(0, -0.448, -0.073), axis = Vector3.new(0, 0.997, 0.082), radius = 1.16, noose = 1.158, restCentre = Vector3.new(0, -0.058, 0.451), restAxis = Vector3.new(0, 0.05, -0.999), wide = 0.83, across = true },
		clipIds = {},
	},
	Hippo = {
		walkSpeed = 2,
		runSpeed = 8,
		fleeSpeed = 13.5,
		scale = 1.35, -- 5.9 studs at the back, 13.8 long: a real hippo beside the rhino (7.2) and the elephant (12)
		yawOffset = 0,
		stats = { speed = 120, strength = 150 },
		eyes = { left = Vector3.new(-0.656, 0.781, 0.956), right = Vector3.new(0.656, 0.781, 0.956), radius = 0.185, restLeft = Vector3.new(-0.656, 0.83, -0.914), restRight = Vector3.new(0.656, 0.83, -0.914) },
		neck = { centre = Vector3.new(0, -0.41, -0.3), axis = Vector3.new(0, 0.989, 0.148), radius = 1.462, noose = 1.404, restCentre = Vector3.new(0, -0.236, 0.45), restAxis = Vector3.new(0, 0, -1) },
		clipIds = {},
	},
	-- Jungle, Zone 6 (assets/blender/zone6_common.py)
	KomodoDragon = {
		walkSpeed = 1.73,
		runSpeed = 6.82,
		fleeSpeed = 11.82,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 138, strength = 152 },
		eyes = { left = Vector3.new(-0.322, 0.519, 0.136), right = Vector3.new(0.322, 0.519, 0.136), radius = 0.07, restLeft = Vector3.new(-0.322, 0.126, -0.521), restRight = Vector3.new(0.322, 0.126, -0.521) },
		neck = { centre = Vector3.new(0, -0.483, -0.286), axis = Vector3.new(0, 0.948, 0.318), radius = 0.535, noose = 0.519, restCentre = Vector3.new(0, -0.277, 0.488), restAxis = Vector3.new(0, 0.301, -0.954) },
		clipIds = {},
	},
	Anaconda = {
		walkSpeed = 2.26,
		runSpeed = 8.19,
		fleeSpeed = 12.77,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 139, strength = 169 },
		eyes = { left = Vector3.new(-0.253, 0.758, 0.111), right = Vector3.new(0.253, 0.758, 0.111), radius = 0.075, restLeft = Vector3.new(-0.253, 0.111, -0.758), restRight = Vector3.new(0.253, 0.111, -0.758) },
		neck = { centre = Vector3.new(-0.004, -0.206, -0.009), axis = Vector3.new(0.016, 0.993, 0.12), radius = 0.296, noose = 0.284, restCentre = Vector3.new(-0.004, -0.009, 0.206), restAxis = Vector3.new(0.016, 0.12, -0.993) },
		clipIds = {},
	},
	Gorilla = {
		walkSpeed = 2.34,
		runSpeed = 8.12,
		fleeSpeed = 12.73,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 152, strength = 175 },
		eyes = { left = Vector3.new(-0.184, 0.624, 0.109), right = Vector3.new(0.184, 0.624, 0.109), radius = 0.072, restLeft = Vector3.new(-0.184, 0.178, -0.608), restRight = Vector3.new(0.184, 0.178, -0.608) },
		neck = { centre = Vector3.new(0, -0.324, 0.031), axis = Vector3.new(0, 0.819, 0.574), radius = 0.854, noose = 0.828, restCentre = Vector3.new(0, -0.005, 0.326), restAxis = Vector3.new(0, 0.661, -0.751) },
		clipIds = {},
	},
	Jaguar = {
		walkSpeed = 2.91,
		runSpeed = 15.31,
		fleeSpeed = 21.79,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 177, strength = 160 },
		eyes = { left = Vector3.new(-0.26, 0.669, 0.063), right = Vector3.new(0.26, 0.669, 0.063), radius = 0.08856, restLeft = Vector3.new(-0.26, 0.063, -0.669), restRight = Vector3.new(0.26, 0.063, -0.669) },
		neck = { centre = Vector3.new(0, -0.414, -0.379), axis = Vector3.new(0, 0.902, 0.431), radius = 0.762, noose = 0.739, restCentre = Vector3.new(0, -0.379, 0.414), restAxis = Vector3.new(0, 0.431, -0.902) },
		clipIds = {},
	},
	Tiger = {
		walkSpeed = 3.55,
		runSpeed = 16.90,
		fleeSpeed = 23.57,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 180, strength = 173 },
		eyes = { left = Vector3.new(-0.245, 0.715, 0.147), right = Vector3.new(0.245, 0.715, 0.147), radius = 0.093808, restLeft = Vector3.new(-0.245, 0.147, -0.715), restRight = Vector3.new(0.245, 0.147, -0.715) },
		neck = { centre = Vector3.new(0, -0.459, -0.388), axis = Vector3.new(0, 0.902, 0.431), radius = 0.899, noose = 0.870, restCentre = Vector3.new(0, -0.388, 0.459), restAxis = Vector3.new(0, 0.431, -0.902) },
		clipIds = {},
	},
	-- Savannah, Zone 7 (assets/blender/zone7_common.py)
	Iguana = {
		walkSpeed = 1.16,
		runSpeed = 3.91,
		fleeSpeed = 7,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 174, strength = 178 },
		eyes = { left = Vector3.new(-0.253, 0.338, 0.178), right = Vector3.new(0.253, 0.338, 0.178), radius = 0.095, restLeft = Vector3.new(-0.253, 0.187, -0.333), restRight = Vector3.new(0.253, 0.187, -0.333) },
		neck = { centre = Vector3.new(0, -0.228, -0.089), axis = Vector3.new(0, 0.879, 0.478), radius = 0.306, noose = 0.337, restCentre = Vector3.new(0, -0.096, 0.226), restAxis = Vector3.new(0, 0.503, -0.865) },
		clipIds = {},
	},
	Armadillo = {
		walkSpeed = 0.89,
		runSpeed = 3.31,
		fleeSpeed = 5.83,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 166, strength = 194 },
		eyes = { left = Vector3.new(-0.211, 0.239, 0.201), right = Vector3.new(0.211, 0.239, 0.201), radius = 0.07, restLeft = Vector3.new(-0.211, 0.102, -0.296), restRight = Vector3.new(0.211, 0.102, -0.296) },
		neck = { centre = Vector3.new(0, -0.036, -0.021), axis = Vector3.new(0, 0.89, 0.455), radius = 0.284, noose = 0.306, restCentre = Vector3.new(0, -0.006, 0.041), restAxis = Vector3.new(0, 0.105, -0.995) },
		clipIds = {},
	},
	Vulture = {
		walkSpeed = 1.08,
		runSpeed = 4.71,
		fleeSpeed = 7.94,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 201, strength = 185 },
		eyes = { left = Vector3.new(-0.155, 0.231, 0.056), right = Vector3.new(0.155, 0.231, 0.056), radius = 0.042, restLeft = Vector3.new(-0.155, 0.102, -0.215), restRight = Vector3.new(0.155, 0.102, -0.215) },
		neck = { centre = Vector3.new(0, -0.033, -0.057), axis = Vector3.new(0, 0.589, 0.808), radius = 0.146, noose = 0.143, restCentre = Vector3.new(0, -0.063, 0.02), restAxis = Vector3.new(0, 0.912, -0.41) },
		clipIds = {},
	},
	Warthog = {
		walkSpeed = 1.61,
		runSpeed = 5.79,
		fleeSpeed = 10.58,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 190, strength = 205 },
		eyes = { left = Vector3.new(-0.361, 0.406, 0.344), right = Vector3.new(0.361, 0.406, 0.344), radius = 0.088, restLeft = Vector3.new(-0.361, 0.233, -0.478), restRight = Vector3.new(0.361, 0.233, -0.478) },
		neck = { centre = Vector3.new(0, -0.236, -0.087), axis = Vector3.new(0, 0.909, 0.417), radius = 0.480, noose = 0.528, restCentre = Vector3.new(0, -0.026, 0.25), restAxis = Vector3.new(0, 0.181, -0.984) },
		clipIds = {},
	},
	Baboon = {
		walkSpeed = 1.85,
		runSpeed = 7.22,
		fleeSpeed = 12.95,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 197, strength = 210 },
		eyes = { left = Vector3.new(-0.162, 0.582, 0.192), right = Vector3.new(0.162, 0.582, 0.192), radius = 0.076, restLeft = Vector3.new(-0.162, 0.177, -0.587), restRight = Vector3.new(0.162, 0.177, -0.587) },
		neck = { centre = Vector3.new(0, -0.155, -0.127), axis = Vector3.new(0, 0.784, 0.621), radius = 0.389, noose = 0.519, restCentre = Vector3.new(0, -0.123, 0.158), restAxis = Vector3.new(0, 0.6, -0.8) },
		clipIds = {},
	},
	-- Savannah, Zone 8 (assets/blender/zone8_common.py)
	Meerkat = {
		walkSpeed = 1.40,
		runSpeed = 6,
		fleeSpeed = 10.47,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 204, strength = 213 },
		eyes = { left = Vector3.new(-0.099, 0.395, 0.154), right = Vector3.new(0.099, 0.395, 0.154), radius = 0.037, restLeft = Vector3.new(-0.099, 0.215, -0.365), restRight = Vector3.new(0.099, 0.215, -0.365) },
		neck = { centre = Vector3.new(0, -0.225, -0.121), axis = Vector3.new(0, 0.721, 0.693), radius = 0.216, noose = 0.210, restCentre = Vector3.new(0, -0.156, 0.202), restAxis = Vector3.new(0, 0.8, -0.6), follow = 0.15 },
		clipIds = {},
	},
	Zebra = {
		walkSpeed = 3.80,
		runSpeed = 18,
		fleeSpeed = 25,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 231, strength = 223 },
		eyes = { left = Vector3.new(-0.378, 0.535, 0.226), right = Vector3.new(0.378, 0.535, 0.226), radius = 0.1, restLeft = Vector3.new(-0.378, -0.255, -0.521), restRight = Vector3.new(0.378, -0.255, -0.521) },
		neck = { centre = Vector3.new(0, 0.258, -1.037), axis = Vector3.new(0, -0.21, 0.978), radius = 0.607, noose = 0.668, restCentre = Vector3.new(0, -0.875, 0.613), restAxis = Vector3.new(0, 0.8, -0.6), base = { bone = "Neck", restCentre = Vector3.new(-0.000, 0.560, -0.183), restAxis = Vector3.new(0.000, 0.845, -0.535), noose = 0.826, wide = 0.65, head = Vector3.new(0.000, -0.425, -0.502), headRadius = 0.797, land = 0.4 } },
		clipIds = {},
	},
	Gazelle = {
		walkSpeed = 3.20,
		runSpeed = 19,
		fleeSpeed = 28,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 237, strength = 218 },
		eyes = { left = Vector3.new(-0.241, 0.275, 0.151), right = Vector3.new(0.241, 0.275, 0.151), radius = 0.076, restLeft = Vector3.new(-0.241, 0.01, -0.313), restRight = Vector3.new(0.241, 0.01, -0.313) },
		neck = { centre = Vector3.new(0, 0.235, -0.778), axis = Vector3.new(0, -0.206, 0.978), radius = 0.299, noose = 0.329, restCentre = Vector3.new(0, -0.8, 0.144), restAxis = Vector3.new(0, 0.966, -0.26), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.601, -0.210), restAxis = Vector3.new(0.000, 0.968, -0.250), noose = 0.336, wide = 0.61, head = Vector3.new(0.000, 0.481, -0.103), headRadius = 0.937, land = 1.1 } },
		clipIds = {},
	},
	Hyena = {
		walkSpeed = 2.60,
		runSpeed = 13,
		fleeSpeed = 19,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 224, strength = 235 },
		eyes = { left = Vector3.new(-0.243, 0.802, 0.251), right = Vector3.new(0.243, 0.802, 0.251), radius = 0.066, restLeft = Vector3.new(-0.243, 0.276, -0.793), restRight = Vector3.new(0.243, 0.276, -0.793) },
		neck = { centre = Vector3.new(0, -0.225, -0.106), axis = Vector3.new(0, 0.839, 0.544), radius = 0.534, noose = 0.515, restCentre = Vector3.new(0, -0.113, 0.221), restAxis = Vector3.new(0, 0.571, -0.821) },
		clipIds = {},
	},
	KingCobra = {
		walkSpeed = 2.62,
		runSpeed = 13.17,
		fleeSpeed = 20.06,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 240, strength = 228 },
		eyes = { left = Vector3.new(-0.298, 0.646, 0.06), right = Vector3.new(0.298, 0.646, 0.06), radius = 0.072, restLeft = Vector3.new(-0.298, 0.06, -0.646), restRight = Vector3.new(0.298, 0.06, -0.646) },
		neck = { centre = Vector3.new(0.002, -0.334, -0.085), axis = Vector3.new(-0.011, 0.855, 0.519), radius = 0.202, noose = 0.197, restCentre = Vector3.new(0.002, -0.085, 0.334), restAxis = Vector3.new(-0.011, 0.519, -0.855) },
		clipIds = {},
	},
	-- Savannah, Zone 9 (assets/blender/zone9_common.py)
	Giraffe = {
		walkSpeed = 3.12,
		runSpeed = 13.23,
		fleeSpeed = 22.96,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 226, strength = 247 },
		eyes = { left = Vector3.new(-0.403, 0.599, 0.363), right = Vector3.new(0.403, 0.599, 0.363), radius = 0.12, restLeft = Vector3.new(-0.403, 0.174, -0.677), restRight = Vector3.new(0.403, 0.174, -0.677) },
		neck = { centre = Vector3.new(0, -0.177, -1.31), axis = Vector3.new(0, 0.109, 0.994), radius = 0.663, noose = 0.731, restCentre = Vector3.new(0, -1.204, 0.546), restAxis = Vector3.new(0, 0.921, -0.39), base = { bone = "Neck", restCentre = Vector3.new(-0.004, 1.415, -0.579), restAxis = Vector3.new(0.000, 0.910, -0.415), noose = 0.985, wide = 0.67, head = Vector3.new(-0.006, 0.341, -0.424), headRadius = 0.924, land = 1.5 } },
		clipIds = {},
	},
	Cheetah = {
		walkSpeed = 3.17,
		runSpeed = 18.46,
		fleeSpeed = 28.05,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 267, strength = 239 },
		eyes = { left = Vector3.new(-0.147, 0.664, 0.164), right = Vector3.new(0.147, 0.664, 0.164), radius = 0.063, restLeft = Vector3.new(-0.147, 0.212, -0.651), restRight = Vector3.new(0.147, 0.212, -0.651) },
		neck = { centre = Vector3.new(0, -0.137, -0.282), axis = Vector3.new(0, 0.682, 0.731), radius = 0.425, noose = 0.418, restCentre = Vector3.new(0, -0.291, 0.116), restAxis = Vector3.new(0, 0.779, -0.627), wide = 0.55 },
		clipIds = {},
	},
	Rhino = {
		walkSpeed = 2.95,
		runSpeed = 10.92,
		fleeSpeed = 21.12,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 239, strength = 264 },
		eyes = { left = Vector3.new(-0.858, 2.302, -0.005), right = Vector3.new(0.858, 2.302, -0.005), radius = 0.234, restLeft = Vector3.new(-0.858, -1.552, -1.7), restRight = Vector3.new(0.858, -1.552, -1.7) },
		neck = { centre = Vector3.new(0, 0.248, -0.499), axis = Vector3.new(0, 0.815, 0.58), radius = 1.7, noose = 1.753, wide = 0.80, restCentre = Vector3.new(0, -0.537, 0.152), restAxis = Vector3.new(0, -0.119, -0.993) },
		clipIds = {},
	},
	Lion = {
		walkSpeed = 3.74,
		runSpeed = 15.85,
		fleeSpeed = 22.84,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 260, strength = 267 },
		eyes = { left = Vector3.new(-0.303, 0.888, 0.219), right = Vector3.new(0.303, 0.888, 0.219), radius = 0.12144, restLeft = Vector3.new(-0.303, 0.26, -0.877), restRight = Vector3.new(0.303, 0.26, -0.877) },
		neck = { centre = Vector3.new(0, -0.474, -0.247), axis = Vector3.new(0, 0.889, 0.457), radius = 1.133, noose = 1.246, restCentre = Vector3.new(0, -0.269, 0.462), restAxis = Vector3.new(0, 0.498, -0.867) },
		clipIds = {},
	},
	Elephant = {
		walkSpeed = 2.7,
		runSpeed = 10.87,
		fleeSpeed = 17.16,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 242, strength = 270 },
		eyes = { left = Vector3.new(-1.115, 2.053, -0.163), right = Vector3.new(1.115, 2.053, -0.163), radius = 0.26, restLeft = Vector3.new(-1.115, 0.057, -2.059), restRight = Vector3.new(1.115, 0.057, -2.059) },
		neck = { centre = Vector3.new(0, -0.533, -0.062), axis = Vector3.new(0, 0.989, 0.145), radius = 1.487, noose = 1.637, restCentre = Vector3.new(0, -0.12, 0.523), restAxis = Vector3.new(0, 0.25, -0.968) },
		clipIds = {},
	},
	-- World 2, zone 1 (Mine Entrance)
	Skunk = {
		walkSpeed = 1.25,
		runSpeed = 4.60,
		fleeSpeed = 7.20,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 290, strength = 295 },
		eyes = { left = Vector3.new(-0.165, 0.445, 0.095), right = Vector3.new(0.165, 0.445, 0.095), radius = 0.05, restLeft = Vector3.new(-0.165, 0.039, -0.453), restRight = Vector3.new(0.165, 0.039, -0.453) },
		neck = { centre = Vector3.new(0, -0.143, -0.04), axis = Vector3.new(0, 0.88, 0.474), radius = 0.353, noose = 0.345, restCentre = Vector3.new(0, -0.022, 0.147), restAxis = Vector3.new(0, 0.361, -0.933) },
		clipIds = {},
	},
	RedFox = {
		walkSpeed = 3.40,
		runSpeed = 10.51,
		fleeSpeed = 14.77,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 318, strength = 304 },
		eyes = { left = Vector3.new(-0.171, 0.407, 0.029), right = Vector3.new(0.171, 0.407, 0.029), radius = 0.0728, restLeft = Vector3.new(-0.171, 0.029, -0.407), restRight = Vector3.new(0.171, 0.029, -0.407) },
		neck = { centre = Vector3.new(0, -0.162, -0.451), axis = Vector3.new(0, 0.751, 0.661), radius = 0.506, noose = 0.490, restCentre = Vector3.new(0, -0.451, 0.162), restAxis = Vector3.new(0, 0.661, -0.751) },
		clipIds = {},
	},
	BighornSheep = {
		walkSpeed = 3.00,
		runSpeed = 15.00,
		fleeSpeed = 21.00,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 312, strength = 313 },
		eyes = { left = Vector3.new(-0.31, 0.473, 0.14), right = Vector3.new(0.31, 0.473, 0.14), radius = 0.094, restLeft = Vector3.new(-0.31, -0.226, -0.438), restRight = Vector3.new(0.31, -0.226, -0.438) },
		neck = { centre = Vector3.new(0, 0.001, -0.743), axis = Vector3.new(0, 0.042, 0.999), radius = 0.636, noose = 0.635, wide = 0.80, restCentre = Vector3.new(0, -0.537, 0.514), restAxis = Vector3.new(0, 0.692, -0.722) },
		clipIds = {},
	},
	Wolverine = {
		walkSpeed = 1.65,
		runSpeed = 7.60,
		fleeSpeed = 11.50,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 300, strength = 322 },
		eyes = { left = Vector3.new(-0.174, 0.508, 0.118), right = Vector3.new(0.174, 0.508, 0.118), radius = 0.052, restLeft = Vector3.new(-0.174, 0.118, -0.508), restRight = Vector3.new(0.174, 0.118, -0.508) },
		neck = { centre = Vector3.new(0, -0.22, -0.123), axis = Vector3.new(0, 0.954, 0.301), radius = 0.529, noose = 0.513, restCentre = Vector3.new(0, -0.123, 0.22), restAxis = Vector3.new(0, 0.301, -0.954) },
		clipIds = {},
	},
	Cougar = {
		walkSpeed = 2.87,
		runSpeed = 15.43,
		fleeSpeed = 22.15,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 325, strength = 332 },
		eyes = { left = Vector3.new(-0.223, 0.813, 0.277), right = Vector3.new(0.223, 0.813, 0.277), radius = 0.1092, restLeft = Vector3.new(-0.223, 0.316, -0.799), restRight = Vector3.new(0.223, 0.316, -0.799) },
		neck = { centre = Vector3.new(0, -0.355, -0.277), axis = Vector3.new(0, 0.89, 0.455), radius = 0.632, noose = 0.612, restCentre = Vector3.new(0, -0.294, 0.341), restAxis = Vector3.new(0, 0.498, -0.867) },
		clipIds = {},
	},
	-- World 2, zone 2 (Gem Tunnels)
	Dodo = {
		walkSpeed = 1.07,
		runSpeed = 4.50,
		fleeSpeed = 7.35,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 338, strength = 340 },
		eyes = { left = Vector3.new(-0.183, 0.304, 0.087), right = Vector3.new(0.183, 0.304, 0.087), radius = 0.052, restLeft = Vector3.new(-0.183, 0.194, -0.25), restRight = Vector3.new(0.183, 0.194, -0.25) },
		neck = { centre = Vector3.new(0, -0.103, -0.314), axis = Vector3.new(0, 0.371, 0.928), radius = 0.191, noose = 0.210, restCentre = Vector3.new(0, -0.33, -0.021), restAxis = Vector3.new(0, 1, 0), base = { bone = "Neck", restCentre = Vector3.new(0.005, 0.291, -0.204), restAxis = Vector3.new(0.000, 0.826, -0.564), noose = 0.248, head = Vector3.new(-0.000, 0.138, -0.262), headRadius = 0.428, land = 0.6 } },
		clipIds = {},
	},
	Procoptodon = {
		walkSpeed = 2.66,
		runSpeed = 9.30,
		fleeSpeed = 16.19,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 372, strength = 351 },
		eyes = { left = Vector3.new(-0.314, 0.814, 0.236), right = Vector3.new(0.314, 0.814, 0.236), radius = 0.122, restLeft = Vector3.new(-0.314, 0.236, -0.814), restRight = Vector3.new(0.314, 0.236, -0.814) },
		neck = { centre = Vector3.new(0, -0.07, -0.696), axis = Vector3.new(0, 0.503, 0.865), radius = 0.799, noose = 0.802, across = true, wide = 0.80, restCentre = Vector3.new(0, -0.696, 0.07), restAxis = Vector3.new(0, 0.865, -0.503) },
		clipIds = {},
	},
	IrishElk = {
		walkSpeed = 4.40,
		runSpeed = 15.00,
		fleeSpeed = 25.00,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 380, strength = 362 },
		eyes = { left = Vector3.new(-0.328, 0.596, 0.177), right = Vector3.new(0.328, 0.596, 0.177), radius = 0.118, restLeft = Vector3.new(-0.328, -0.123, -0.609), restRight = Vector3.new(0.328, -0.123, -0.609) },
		neck = { centre = Vector3.new(0, 0.036, -1.432), axis = Vector3.new(0, 0.12, 0.993), radius = 0.642, noose = 0.706, restCentre = Vector3.new(0, -1.281, 0.64), restAxis = Vector3.new(0, 0.82, -0.572), base = { bone = "Neck", restCentre = Vector3.new(0.008, 1.205, -0.619), restAxis = Vector3.new(0.000, 0.857, -0.514), noose = 1.175, wide = 0.54, head = Vector3.new(0.000, -0.173, -0.656), headRadius = 0.765, land = 0.5 } },
		clipIds = {},
	},
	Andrewsarchus = {
		walkSpeed = 4.33,
		runSpeed = 17.36,
		fleeSpeed = 25.51,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 370, strength = 373 },
		eyes = { left = Vector3.new(-0.815, 1.128, 0.474), right = Vector3.new(0.815, 1.128, 0.474), radius = 0.1254, restLeft = Vector3.new(-0.815, 0.215, -1.204), restRight = Vector3.new(0.815, 0.215, -1.204) },
		neck = { centre = Vector3.new(0, -0.684, -0.452), axis = Vector3.new(0, 0.903, 0.429), radius = 1.562, noose = 1.531, wide = 0.80, restCentre = Vector3.new(0, -0.292, 0.766), restAxis = Vector3.new(0, 0.221, -0.975) },
		clipIds = {},
	},
	Megatherium = {
		walkSpeed = 1.79,
		runSpeed = 4.46,
		fleeSpeed = 8.87,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 345, strength = 385 },
		eyes = { left = Vector3.new(-0.376, 1.164, 0.241), right = Vector3.new(0.376, 1.164, 0.241), radius = 0.088, restLeft = Vector3.new(-0.376, 0.2, -1.172), restRight = Vector3.new(0.376, 0.2, -1.172) },
		neck = { centre = Vector3.new(0, -0.971, -0.762), axis = Vector3.new(0, 0.947, 0.321), radius = 1.340, noose = 1.217, wide = 0.70, restCentre = Vector3.new(0, -0.728, 0.997), restAxis = Vector3.new(0, 0.287, -0.958) },
		clipIds = {},
	},
	-- World 2, zone 3 (The Breakthrough). In no zone list until that map is built, so none come out yet.
	Compsognathus = {
		walkSpeed = 1.87,
		runSpeed = 5.78,
		fleeSpeed = 9.36,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 408, strength = 395 },
		eyes = { left = Vector3.new(-0.076, 0.293, 0.059), right = Vector3.new(0.076, 0.293, 0.059), radius = 0.043, restLeft = Vector3.new(-0.076, 0.032, -0.297), restRight = Vector3.new(0.076, 0.032, -0.297) },
		neck = { centre = Vector3.new(0, -0.179, -0.236), axis = Vector3.new(0, 0.523, 0.852), radius = 0.075, noose = 0.083, restCentre = Vector3.new(0, -0.219, 0.2), restAxis = Vector3.new(0, 0.8, -0.6), base = { bone = "Neck", restCentre = Vector3.new(-0.001, 0.071, -0.157), restAxis = Vector3.new(0.000, 0.557, -0.830), noose = 0.106, wide = 0.79, head = Vector3.new(0.001, -0.041, -0.386), headRadius = 0.176, land = 1.5 } },
		clipIds = {},
	},
	Protoceratops = {
		walkSpeed = 1.47,
		runSpeed = 4.55,
		fleeSpeed = 7.67,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 388, strength = 406 },
		eyes = { left = Vector3.new(-0.376, 0.708, 0.312), right = Vector3.new(0.376, 0.708, 0.312), radius = 0.097, restLeft = Vector3.new(-0.376, 0.066, -0.771), restRight = Vector3.new(0.376, 0.066, -0.771) },
		neck = { centre = Vector3.new(0, -0.04, -0.119), axis = Vector3.new(0, 0.888, 0.461), radius = 0.560, noose = 0.531, restCentre = Vector3.new(0, -0.1, 0.076), restAxis = Vector3.new(0, 0.148, -0.989) },
		clipIds = {},
	},
	Gallimimus = {
		walkSpeed = 5.17,
		runSpeed = 20.22,
		fleeSpeed = 34.13,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 435, strength = 417 },
		eyes = { left = Vector3.new(-0.253, 0.643, 0.183), right = Vector3.new(0.253, 0.643, 0.183), radius = 0.08, restLeft = Vector3.new(-0.253, 0.141, -0.653), restRight = Vector3.new(0.253, 0.141, -0.653) },
		neck = { centre = Vector3.new(0, -0.697, -1.209), axis = Vector3.new(0, 0.288, 0.958), radius = 0.448, noose = 0.493, restCentre = Vector3.new(0, -1.162, 0.773), restAxis = Vector3.new(0, 0.937, -0.349), base = { bone = "Neck2", restCentre = Vector3.new(0.003, 0.108, -0.241), restAxis = Vector3.new(0.000, 0.704, -0.710), noose = 0.637, wide = 0.79, head = Vector3.new(-0.004, -0.064, -0.838), headRadius = 0.442, land = 1.5 } },
		clipIds = {},
	},
	Plateosaurus = {
		walkSpeed = 3.44,
		runSpeed = 9.81,
		fleeSpeed = 16.47,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 405, strength = 428 },
		eyes = { left = Vector3.new(-0.185, 0.86, 0.195), right = Vector3.new(0.185, 0.86, 0.195), radius = 0.088, restLeft = Vector3.new(-0.185, 0.065, -0.879), restRight = Vector3.new(0.185, 0.065, -0.879) },
		neck = { centre = Vector3.new(0, -1.242, -1.647), axis = Vector3.new(0, 0.668, 0.744), radius = 0.477, noose = 0.524, restCentre = Vector3.new(0, -1.444, 1.473), restAxis = Vector3.new(0, 0.636, -0.771), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.053, -0.422), restAxis = Vector3.new(0.000, 0.466, -0.885), noose = 0.793, wide = 0.84, head = Vector3.new(-0.001, -0.206, -1.121), headRadius = 0.399, land = 1.5 } },
		clipIds = {},
	},
	Kentrosaurus = {
		walkSpeed = 1.81,
		runSpeed = 5.38,
		fleeSpeed = 8.80,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 396, strength = 440 },
		eyes = { left = Vector3.new(-0.246, 0.843, 0.244), right = Vector3.new(0.246, 0.843, 0.244), radius = 0.074, restLeft = Vector3.new(-0.246, 0.005, -0.878), restRight = Vector3.new(0.246, 0.005, -0.878) },
		neck = { centre = Vector3.new(0, -0.409, -0.227), axis = Vector3.new(0, 0.923, 0.385), radius = 0.489, noose = 0.542, wide = 0.75, restCentre = Vector3.new(0, -0.107, 0.455), restAxis = Vector3.new(0, 0.119, -0.993) },
		clipIds = {},
	},
	-- World 2, zone 4 (Glowcap Forest)
	Microraptor = {
		walkSpeed = 2.18,
		runSpeed = 6.76,
		fleeSpeed = 11.12,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 472, strength = 450 },
		eyes = { left = Vector3.new(-0.119, 0.251, 0.08), right = Vector3.new(0.119, 0.251, 0.08), radius = 0.067, restLeft = Vector3.new(-0.119, 0.061, -0.256), restRight = Vector3.new(0.119, 0.061, -0.256) },
		neck = { centre = Vector3.new(0, -0.066, -0.165), axis = Vector3.new(0, 0.283, 0.959), radius = 0.137, noose = 0.150, restCentre = Vector3.new(0, -0.16, 0.078), restAxis = Vector3.new(0, 0.936, -0.352), base = { bone = "Neck", restCentre = Vector3.new(-0.000, 0.062, -0.131), restAxis = Vector3.new(0.000, 0.636, -0.772), noose = 0.180, head = Vector3.new(-0.000, -0.024, -0.403), headRadius = 0.209, land = 1.2 } },
		clipIds = {},
	},
	Psittacosaurus = {
		walkSpeed = 1.75,
		runSpeed = 5.55,
		fleeSpeed = 9.43,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 448, strength = 461 },
		eyes = { left = Vector3.new(-0.296, 0.578, 0.279), right = Vector3.new(0.296, 0.578, 0.279), radius = 0.09, restLeft = Vector3.new(-0.296, 0.201, -0.61), restRight = Vector3.new(0.296, 0.201, -0.61) },
		neck = { centre = Vector3.new(0, -0.269, -0.428), axis = Vector3.new(0, 0.557, 0.83), radius = 0.418, noose = 0.460, restCentre = Vector3.new(0, -0.389, 0.322), restAxis = Vector3.new(0, 0.751, -0.661), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.171, -0.308), restAxis = Vector3.new(0.000, 0.691, -0.723), noose = 0.455, head = Vector3.new(0.002, -0.077, -0.664), headRadius = 0.472, land = 1.1 } },
		clipIds = {},
	},
	GlowcapStag = {
		walkSpeed = 4.20,
		runSpeed = 16.00,
		fleeSpeed = 28.00,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 495, strength = 472 },
		eyes = { left = Vector3.new(-0.335, 0.697, 0.145), right = Vector3.new(0.335, 0.697, 0.145), radius = 0.104, restLeft = Vector3.new(-0.335, -0.184, -0.688), restRight = Vector3.new(0.335, -0.184, -0.688) },
		neck = { centre = Vector3.new(0, 0.403, -0.481), axis = Vector3.new(0, -0.032, 0.999), radius = 1.049, noose = 1.153, restCentre = Vector3.new(0, -0.611, -0.144), restAxis = Vector3.new(0, 0.907, -0.42), base = { bone = "Neck", restCentre = Vector3.new(0.002, 1.012, -0.286), restAxis = Vector3.new(0.000, 0.932, -0.361), noose = 1.150, wide = 0.55, head = Vector3.new(-0.000, -0.207, -0.760), headRadius = 0.816, land = 0.3 } },
		clipIds = {},
	},
	Iguanodon = {
		walkSpeed = 2.14,
		runSpeed = 6.43,
		fleeSpeed = 10.15,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 462, strength = 483 },
		eyes = { left = Vector3.new(-0.474, 1.115, 0.713), right = Vector3.new(0.474, 1.115, 0.713), radius = 0.145, restLeft = Vector3.new(-0.474, 0.574, -1.192), restRight = Vector3.new(0.474, 0.574, -1.192) },
		neck = { centre = Vector3.new(0, -0.713, -0.983), axis = Vector3.new(0, 0.589, 0.808), radius = 0.960, noose = 1.057, restCentre = Vector3.new(0, -0.89, 0.825), restAxis = Vector3.new(0, 0.732, -0.682), base = { bone = "Neck", restCentre = Vector3.new(-0.000, 0.393, -0.719), restAxis = Vector3.new(0.000, 0.551, -0.834), noose = 1.051, wide = 0.83, head = Vector3.new(0.002, -0.091, -1.645), headRadius = 1.062, land = 1.2 } },
		clipIds = {},
	},
	Arthropleura = {
		walkSpeed = 2.37,
		runSpeed = 6.33,
		fleeSpeed = 10.20,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 452, strength = 495 },
		eyes = { left = Vector3.new(-0.914, 0.516, 0.052), right = Vector3.new(0.914, 0.516, 0.052), radius = 0.16, restLeft = Vector3.new(-0.914, 0.052, -0.516), restRight = Vector3.new(0.914, 0.052, -0.516) },
		neck = { centre = Vector3.new(0, 0.07, -0.039), axis = Vector3.new(0, 1, 0), radius = 0.776, noose = 0.773, across = true, wide = 0.50, restCentre = Vector3.new(0, -0.039, -0.07), restAxis = Vector3.new(0, 0, -1) },
		clipIds = {},
	},
	-- World 2, zone 5 (Crystal Caverns)
	Carbuncle = {
		walkSpeed = 2.46,
		runSpeed = 7.80,
		fleeSpeed = 11.28,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 545, strength = 508 },
		eyes = { left = Vector3.new(-0.191, 0.41, 0.012), right = Vector3.new(0.191, 0.41, 0.012), radius = 0.088, restLeft = Vector3.new(-0.191, 0.012, -0.41), restRight = Vector3.new(0.191, 0.012, -0.41) },
		neck = { centre = Vector3.new(0, -0.118, -0.336), axis = Vector3.new(0, 0.751, 0.661), radius = 0.346, noose = 0.350, wide = 0.80, restCentre = Vector3.new(0, -0.336, 0.118), restAxis = Vector3.new(0, 0.661, -0.751) },
		clipIds = {},
	},
	Caihong = {
		walkSpeed = 2.30,
		runSpeed = 7.22,
		fleeSpeed = 11.52,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 555, strength = 521 },
		eyes = { left = Vector3.new(-0.121, 0.474, 0.089), right = Vector3.new(0.121, 0.474, 0.089), radius = 0.056, restLeft = Vector3.new(-0.121, 0.063, -0.478), restRight = Vector3.new(0.121, 0.063, -0.478) },
		neck = { centre = Vector3.new(0, -0.336, -0.284), axis = Vector3.new(0, 0.556, 0.831), radius = 0.171, noose = 0.189, restCentre = Vector3.new(0, -0.265, 0.351), restAxis = Vector3.new(0, 0.8, -0.6), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.074, -0.240), restAxis = Vector3.new(0.000, 0.412, -0.911), noose = 0.184, wide = 0.80, head = Vector3.new(0.003, -0.033, -0.599), headRadius = 0.293, land = 1.5 } },
		clipIds = {},
	},
	Pulmonoscorpius = {
		walkSpeed = 2.03,
		runSpeed = 6.52,
		fleeSpeed = 9.09,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 530, strength = 534 },
		eyes = { left = Vector3.new(-0.716, 1.341, 0.143), right = Vector3.new(0.716, 1.341, 0.143), radius = 0.18, restLeft = Vector3.new(-0.716, 0.219, -1.331), restRight = Vector3.new(0.716, 0.219, -1.331) },
		neck = { centre = Vector3.new(0, 0.903, -0.129), axis = Vector3.new(0, 0.985, -0.175), radius = 0.833, noose = 0.807, restCentre = Vector3.new(0, -0.078, -0.909), restAxis = Vector3.new(0, -0.119, -0.993) },
		clipIds = {},
	},
	Ankylosaurus = {
		walkSpeed = 1.30,
		runSpeed = 3.96,
		fleeSpeed = 6.38,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 518, strength = 547 },
		eyes = { left = Vector3.new(-0.871, 1.241, 0.13), right = Vector3.new(0.871, 1.241, 0.13), radius = 0.108, restLeft = Vector3.new(-0.871, -0.126, -1.241), restRight = Vector3.new(0.871, -0.126, -1.241) },
		neck = { centre = Vector3.new(0, -0.81, 0.002), axis = Vector3.new(0, 0.988, 0.156), radius = 1.255, noose = 1.209, across = true, wide = 0.75, restCentre = Vector3.new(0, 0.168, 0.792), restAxis = Vector3.new(0, -0.05, -0.999) },
		clipIds = {},
	},
	Kosmoceratops = {
		walkSpeed = 2.12,
		runSpeed = 6.31,
		fleeSpeed = 11.03,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 535, strength = 560 },
		eyes = { left = Vector3.new(-0.716, 1.649, 0.77), right = Vector3.new(0.716, 1.649, 0.77), radius = 0.158, restLeft = Vector3.new(-0.716, 0.351, -1.786), restRight = Vector3.new(0.716, 0.351, -1.786) },
		neck = { centre = Vector3.new(0, -0.401, -0.254), axis = Vector3.new(0, 0.720, 0.694), radius = 1.180, noose = 1.234, restCentre = Vector3.new(0, -0.15, 0.45), restAxis = Vector3.new(0, 0.5, -0.866) },
		clipIds = {},
	},
	-- World 2, zone 6 (Frozen Vault)
	Leaellynasaura = {
		walkSpeed = 2.55,
		runSpeed = 7.87,
		fleeSpeed = 12.74,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 608, strength = 574 },
		eyes = { left = Vector3.new(-0.151, 0.453, 0.094), right = Vector3.new(0.151, 0.453, 0.094), radius = 0.077, restLeft = Vector3.new(-0.151, 0.051, -0.46), restRight = Vector3.new(0.151, 0.051, -0.46) },
		neck = { centre = Vector3.new(0, -0.116, -0.304), axis = Vector3.new(0, 0.365, 0.931), radius = 0.212, noose = 0.234, restCentre = Vector3.new(0, -0.292, 0.144), restAxis = Vector3.new(0, 0.892, -0.451), base = { bone = "Neck", restCentre = Vector3.new(-0.010, 0.076, -0.187), restAxis = Vector3.new(0.000, 0.731, -0.682), noose = 0.266, head = Vector3.new(0.000, -0.020, -0.346), headRadius = 0.302, land = 0.8 } },
		clipIds = {},
	},
	DireWolf = {
		walkSpeed = 3.20,
		runSpeed = 11.41,
		fleeSpeed = 22.96,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 625, strength = 588 },
		eyes = { left = Vector3.new(-0.252, 0.678, 0.074), right = Vector3.new(0.252, 0.678, 0.074), radius = 0.094116, restLeft = Vector3.new(-0.252, 0.074, -0.678), restRight = Vector3.new(0.252, 0.074, -0.678) },
		neck = { centre = Vector3.new(0, -0.52, -0.534), axis = Vector3.new(0, 0.8, 0.6), radius = 0.919, noose = 0.947, wide = 0.80, restCentre = Vector3.new(0, -0.534, 0.52), restAxis = Vector3.new(0, 0.6, -0.8) },
		clipIds = {},
	},
	WoollyRhino = {
		walkSpeed = 2.43,
		runSpeed = 9.29,
		fleeSpeed = 18.46,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 585, strength = 602 },
		eyes = { left = Vector3.new(-0.745, 1.966, -0.054), right = Vector3.new(0.745, 1.966, -0.054), radius = 0.135, restLeft = Vector3.new(-0.745, -1.253, -1.516), restRight = Vector3.new(0.745, -1.253, -1.516) },
		neck = { centre = Vector3.new(0, 0.155, -0.986), axis = Vector3.new(0, 0.893, 0.449), radius = 2.018, noose = 1.756, wide = 0.70, restCentre = Vector3.new(0, -0.872, 0.484), restAxis = Vector3.new(0, -0.196, -0.981) },
		clipIds = {},
	},
	Yeti = {
		walkSpeed = 3.23,
		runSpeed = 8.86,
		fleeSpeed = 14.17,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 592, strength = 616 },
		eyes = { left = Vector3.new(-0.26, 0.983, 0.257), right = Vector3.new(0.26, 0.983, 0.257), radius = 0.098, restLeft = Vector3.new(-0.26, 0.338, -0.958), restRight = Vector3.new(0.26, 0.338, -0.958) },
		neck = { centre = Vector3.new(0, -0.486, -0.39), axis = Vector3.new(0, 0.62, 0.785), radius = 1.594, noose = 1.418, across = true, wide = 0.80, restCentre = Vector3.new(0, -0.429, 0.452), restAxis = Vector3.new(0, 0.834, -0.552) },
		clipIds = {},
	},
	WoollyMammoth = {
		walkSpeed = 2.22,
		runSpeed = 7.19,
		fleeSpeed = 11.17,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 580, strength = 630 },
		eyes = { left = Vector3.new(-1.075, 1.616, 0.389), right = Vector3.new(1.075, 1.616, 0.389), radius = 0.19, restLeft = Vector3.new(-1.075, 0.586, -1.555), restRight = Vector3.new(1.075, 0.586, -1.555) },
		neck = { centre = Vector3.new(0, -0.533, -0.113), axis = Vector3.new(0, 1, -0.001), radius = 2.634, noose = 3.068, wide = 0.50, restCentre = Vector3.new(0, -0.179, 0.515), restAxis = Vector3.new(0, 0.123, -0.992) },
		clipIds = {},
	},
	-- World 2, zone 7 (Bone Canyon)
	Velociraptor = {
		walkSpeed = 2.84,
		runSpeed = 9.39,
		fleeSpeed = 15.02,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 705, strength = 645 },
		eyes = { left = Vector3.new(-0.212, 0.557, 0.17), right = Vector3.new(0.212, 0.557, 0.17), radius = 0.1, restLeft = Vector3.new(-0.212, 0.079, -0.577), restRight = Vector3.new(0.212, 0.079, -0.577) },
		neck = { centre = Vector3.new(0, 0.015, -0.476), axis = Vector3.new(0, 0.04, 0.999), radius = 0.369, noose = 0.406, restCentre = Vector3.new(0, -0.472, 0.061), restAxis = Vector3.new(0, 0.98, -0.2), base = { bone = "Neck2", restCentre = Vector3.new(0.000, 0.010, -0.056), restAxis = Vector3.new(0.000, 0.901, -0.435), noose = 0.330, wide = 0.84, head = Vector3.new(0.000, -0.243, -0.839), headRadius = 0.557, land = 0.3 } },
		clipIds = {},
	},
	Pteranodon = {
		walkSpeed = 1.33,
		runSpeed = 5.81,
		fleeSpeed = 9.89,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 672, strength = 660 },
		eyes = { left = Vector3.new(-0.218, 0.555, 0.296), right = Vector3.new(0.218, 0.555, 0.296), radius = 0.098, restLeft = Vector3.new(-0.218, 0.17, -0.605), restRight = Vector3.new(0.218, 0.17, -0.605) },
		neck = { centre = Vector3.new(0, -0.324, -0.428), axis = Vector3.new(0, 0.592, 0.806), radius = 0.237, noose = 0.261, restCentre = Vector3.new(0, -0.349, 0.408), restAxis = Vector3.new(0, 0.661, -0.751), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.224, -0.392), restAxis = Vector3.new(0.000, 0.558, -0.830), noose = 0.280, head = Vector3.new(0.000, 0.139, -0.408), headRadius = 0.547, land = 1.5 } },
		clipIds = {},
	},
	Pachycephalosaurus = {
		walkSpeed = 3.43,
		runSpeed = 9.88,
		fleeSpeed = 17.38,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 678, strength = 675 },
		eyes = { left = Vector3.new(-0.38, 0.746, 0.475), right = Vector3.new(0.38, 0.746, 0.475), radius = 0.148, restLeft = Vector3.new(-0.38, 0.005, -0.884), restRight = Vector3.new(0.38, 0.005, -0.884) },
		neck = { centre = Vector3.new(0, -0.297, -0.589), axis = Vector3.new(0, 0.597, 0.802), radius = 0.676, noose = 0.651, restCentre = Vector3.new(0, -0.34, 0.565), restAxis = Vector3.new(0, 0.361, -0.933) },
		clipIds = {},
	},
	Utahraptor = {
		walkSpeed = 3.33,
		runSpeed = 10.61,
		fleeSpeed = 18.76,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 695, strength = 690 },
		eyes = { left = Vector3.new(-0.392, 0.467, 0.278), right = Vector3.new(0.392, 0.467, 0.278), radius = 0.128, restLeft = Vector3.new(-0.392, 0.237, -0.489), restRight = Vector3.new(0.392, 0.237, -0.489) },
		neck = { centre = Vector3.new(0, -0.628, -0.972), axis = Vector3.new(0, 0.528, 0.849), radius = 0.894, noose = 0.864, restCentre = Vector3.new(0, -0.914, 0.71), restAxis = Vector3.new(0, 0.8, -0.6) },
		clipIds = {},
	},
	Stegosaurus = {
		walkSpeed = 1.71,
		runSpeed = 5.20,
		fleeSpeed = 8.17,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 655, strength = 705 },
		eyes = { left = Vector3.new(-0.281, 0.66, 0.307), right = Vector3.new(0.281, 0.66, 0.307), radius = 0.1, restLeft = Vector3.new(-0.281, 0.226, -0.692), restRight = Vector3.new(0.281, 0.226, -0.692) },
		neck = { centre = Vector3.new(0, -0.961, -0.346), axis = Vector3.new(0, 0.856, 0.516), radius = 0.835, noose = 0.824, wide = 0.80, restCentre = Vector3.new(0, -0.229, 0.996), restAxis = Vector3.new(0, 0.41, -0.912) },
		clipIds = {},
	},
	-- World 2, zone 8 (Lava Fields)
	FireSalamander = {
		walkSpeed = 1.23,
		runSpeed = 4.03,
		fleeSpeed = 7.38,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 738, strength = 720 },
		eyes = { left = Vector3.new(-0.68, 1.2, 0.301), right = Vector3.new(0.68, 1.2, 0.301), radius = 0.145, restLeft = Vector3.new(-0.68, 0.333, -1.192), restRight = Vector3.new(0.68, 0.333, -1.192) },
		neck = { centre = Vector3.new(0, -0.151, -0.004), axis = Vector3.new(0, 1, 0.023), radius = 0.670, noose = 0.682, across = true, wide = 0.75, restCentre = Vector3.new(0, -0.008, 0.151), restAxis = Vector3.new(0, 0.05, -0.999) },
		clipIds = {},
	},
	Concavenator = {
		walkSpeed = 4.98,
		runSpeed = 17.81,
		fleeSpeed = 30.14,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 762, strength = 735 },
		eyes = { left = Vector3.new(-0.351, 0.898, 0.379), right = Vector3.new(0.351, 0.898, 0.379), radius = 0.0885, restLeft = Vector3.new(-0.351, 0.367, -0.903), restRight = Vector3.new(0.351, 0.367, -0.903) },
		neck = { centre = Vector3.new(0, -0.596, -0.589), axis = Vector3.new(0, 0.742, 0.67), radius = 0.685, noose = 0.754, restCentre = Vector3.new(0, -0.581, 0.603), restAxis = Vector3.new(0, 0.661, -0.751), base = { bone = "Neck", restCentre = Vector3.new(0.005, 0.144, -0.673), restAxis = Vector3.new(0.000, 0.473, -0.881), noose = 0.877, wide = 0.79, head = Vector3.new(0.009, -0.103, -1.364), headRadius = 0.738, land = 1.3 } },
		clipIds = {},
	},
	Carnotaurus = {
		walkSpeed = 4.47,
		runSpeed = 18.92,
		fleeSpeed = 31.35,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 778, strength = 750 },
		eyes = { left = Vector3.new(-0.515, 1.72, 0.469), right = Vector3.new(0.515, 1.72, 0.469), radius = 0.115, restLeft = Vector3.new(-0.515, 0.514, -1.708), restRight = Vector3.new(0.515, 0.514, -1.708) },
		neck = { centre = Vector3.new(0, -0.914, -0.59), axis = Vector3.new(0, 0.716, 0.699), radius = 1.430, noose = 1.573, restCentre = Vector3.new(0, -0.613, 0.899), restAxis = Vector3.new(0, 0.717, -0.697), base = { bone = "Neck2", restCentre = Vector3.new(0.000, -0.120, -0.095), restAxis = Vector3.new(0.000, 0.444, -0.896), noose = 1.370, wide = 0.78, head = Vector3.new(0.004, -0.062, -1.574), headRadius = 1.157, land = 0.5 } },
		clipIds = {},
	},
	Spinosaurus = {
		walkSpeed = 3.46,
		runSpeed = 9.62,
		fleeSpeed = 16.39,
		scale = 1.15, -- 12.7 studs tall and 32 long
		yawOffset = 0,
		stats = { speed = 732, strength = 765 },
		eyes = { left = Vector3.new(-0.775, 1.255, 0.363), right = Vector3.new(0.775, 1.255, 0.363), radius = 0.12, restLeft = Vector3.new(-0.775, 0.058, -1.305), restRight = Vector3.new(0.775, 0.058, -1.305) },
		neck = { centre = Vector3.new(0, -0.608, -1.398), axis = Vector3.new(0, 0.395, 0.919), radius = 1.474, noose = 1.621, restCentre = Vector3.new(0, -1.216, 0.92), restAxis = Vector3.new(0, 0.8, -0.6), base = { bone = "Neck", restCentre = Vector3.new(0.001, 0.044, -1.243), restAxis = Vector3.new(0.000, 0.535, -0.845), noose = 1.707, head = Vector3.new(-0.003, -0.935, -2.510), headRadius = 1.695, land = 0.8 } },
		clipIds = {},
	},
	TRex = {
		walkSpeed = 3.61,
		runSpeed = 9.47,
		fleeSpeed = 13.36,
		scale = 1.3, -- 12.8 studs tall and 31 long
		yawOffset = 0,
		stats = { speed = 756, strength = 780 },
		eyes = { left = Vector3.new(-1, 1.377, 0.687), right = Vector3.new(1, 1.377, 0.687), radius = 0.145, restLeft = Vector3.new(-1, 0.718, -1.361), restRight = Vector3.new(1, 0.718, -1.361) },
		neck = { centre = Vector3.new(0, -0.701, -0.611), axis = Vector3.new(0, 0.792, 0.61), radius = 1.560, noose = 1.716, restCentre = Vector3.new(0, -0.627, 0.687), restAxis = Vector3.new(0, 0.628, -0.778), base = { bone = "Neck", restCentre = Vector3.new(0.000, 0.051, -0.559), restAxis = Vector3.new(0.000, 0.363, -0.932), noose = 1.656, wide = 0.75, head = Vector3.new(-0.001, -0.239, -2.222), headRadius = 1.607, land = 0.3 } },
		clipIds = {},
	},
	-- World 2, zone 9 (Golden City)
	Griffin = {
		walkSpeed = 3.97,
		runSpeed = 18.54,
		fleeSpeed = 27.37,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 880, strength = 800 },
		eyes = { left = Vector3.new(-0.427, 0.98, 0.253), right = Vector3.new(0.427, 0.98, 0.253), radius = 0.18404, restLeft = Vector3.new(-0.427, 0.44, -0.911), restRight = Vector3.new(0.427, 0.44, -0.911) },
		neck = { centre = Vector3.new(0, -0.509, -0.836), axis = Vector3.new(0, 0.526, 0.851), radius = 1.079, noose = 1.070, wide = 0.70, restCentre = Vector3.new(0, -0.919, 0.335), restAxis = Vector3.new(0, 0.937, -0.349) },
		clipIds = {},
	},
	Tsintaosaurus = {
		walkSpeed = 2.73,
		runSpeed = 7.97,
		fleeSpeed = 12.67,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 832, strength = 820 },
		eyes = { left = Vector3.new(-0.33, 0.869, 0.823), right = Vector3.new(0.33, 0.869, 0.823), radius = 0.132, restLeft = Vector3.new(-0.33, 0.579, -1.047), restRight = Vector3.new(0.33, 0.579, -1.047) },
		neck = { centre = Vector3.new(0, -0.515, -1.541), axis = Vector3.new(0, 0.452, 0.892), radius = 0.720, noose = 0.694, restCentre = Vector3.new(0, -1.363, 0.884), restAxis = Vector3.new(0, 0.751, -0.661), base = { bone = "Neck", restCentre = Vector3.new(0.009, 0.233, -0.646), restAxis = Vector3.new(0.000, 0.516, -0.857), noose = 1.026, wide = 0.76, head = Vector3.new(0.008, 0.208, -1.472), headRadius = 1.212, land = 1.5 } },
		clipIds = {},
	},
	Quetzalcoatlus = {
		walkSpeed = 3.09,
		runSpeed = 10.64,
		fleeSpeed = 16.58,
		scale = 1,
		yawOffset = 0,
		stats = { speed = 858, strength = 840 },
		eyes = { left = Vector3.new(-0.453, 0.66, 1.058), right = Vector3.new(0.453, 0.66, 1.058), radius = 0.138, restLeft = Vector3.new(-0.453, 0.613, -1.086), restRight = Vector3.new(0.453, 0.613, -1.086) },
		neck = { centre = Vector3.new(0, 0.182, -1.867), axis = Vector3.new(0, -0.161, 0.987), radius = 0.655, noose = 0.720, restCentre = Vector3.new(0, -1.726, 0.734), restAxis = Vector3.new(0, 0.944, -0.331), base = { bone = "Neck", restCentre = Vector3.new(-0.001, 1.010, -0.722), restAxis = Vector3.new(0.000, 0.872, -0.489), noose = 0.750, head = Vector3.new(0.000, -0.529, -1.911), headRadius = 1.674, land = 1.5 } },
		clipIds = {},
	},
	Giganotosaurus = {
		walkSpeed = 3.69,
		runSpeed = 10.44,
		fleeSpeed = 19.16,
		scale = 1.6, -- 15.4 studs tall and 42 long, the longest of the meat-eaters
		yawOffset = 0,
		stats = { speed = 868, strength = 860 },
		eyes = { left = Vector3.new(-0.45, 1.622, 0.968), right = Vector3.new(0.45, 1.622, 0.968), radius = 0.124, restLeft = Vector3.new(-0.45, 1.089, -1.543), restRight = Vector3.new(0.45, 1.089, -1.543) },
		neck = { centre = Vector3.new(0, -1.174, -0.322), axis = Vector3.new(0, 0.967, 0.254), radius = 1.546, noose = 1.529, wide = 0.70, restCentre = Vector3.new(0, -0.41, 1.146), restAxis = Vector3.new(0, 0.327, -0.945) },
		clipIds = {},
	},
	Brachiosaurus = {
		walkSpeed = 2.03,
		runSpeed = 5.89,
		fleeSpeed = 9.28,
		scale = 1.6, -- 29 studs tall and 41 long: taller than any barn, so it lives in a pen outside
		yawOffset = 0,
		stats = { speed = 825, strength = 885 },
		eyes = { left = Vector3.new(-0.35, 1.217, 0.446), right = Vector3.new(0.35, 1.217, 0.446), radius = 0.098, restLeft = Vector3.new(-0.35, 0.327, -1.254), restRight = Vector3.new(0.35, 0.327, -1.254) },
		neck = { centre = Vector3.new(0, -3.03, -5.05), axis = Vector3.new(0, 0.29, 0.957), radius = 0.923, noose = 0.923, wide = 0.80, restCentre = Vector3.new(0, -4.732, 3.505), restAxis = Vector3.new(0, 0.924, -0.382), base = { bone = "Neck2", restCentre = Vector3.new(0.000, 0.588, -0.203), restAxis = Vector3.new(0.000, 0.923, -0.384), noose = 1.119, wide = 0.81, head = Vector3.new(-0.001, -0.233, -1.616), headRadius = 0.597, land = 1.5 } },
		clipIds = {},
	},
} :: { [string]: Species }

-- The rooster race's fantasy birds (RaceChicken_Moss, ...) are imported like animals
-- and play the clips of the species named here, but they aren't animals of the game:
-- Animals.list() leaves them out, so they never turn up in the wild.
Animals.RACERS = { RaceChicken = "Chicken" } :: { [string]: string }

-- Variants whose body has a skeleton of its own play clips of their own, kept like a species'
-- (src/server/AnimalClipData/PigHog, PigHog_Walk in Clips). Everything else is their species'.
Animals.OWN_CLIPS = { Pig_Hog = "PigHog" } :: { [string]: string }
local ownClipIds: { [string]: { [string]: string } } = {}

-- Whose clips an animal plays, from its variant's name ("Pig_Hog", "Pig_Hog_Gold").
function Animals.clipsOf(variant: string, species: string): string
	return Animals.OWN_CLIPS[string.match(variant, "^[^_]+_[^_]+") or variant] or species
end

-- Uploaded clip ids, written by tools/upload_animal_clips.ps1 (docs/ANIMALS.md,
-- Publishing). They win over the clips built in Studio, so the live game plays
-- them; ids typed into a species' clipIds above win over both.
do
	local idsModule = script.Parent:FindFirstChild("AnimalClipIds")
	if idsModule and idsModule:IsA("ModuleScript") then
		local ok, ids = pcall(require, idsModule)
		if ok and type(ids) == "table" then
			for species, clips in ids :: { [string]: { [string]: string } } do
				local spec = Animals.SPECIES[species]
				if not spec then
					ownClipIds[species] = clips
				else
					for clip, id in clips do
						if spec.clipIds[clip] == nil then
							spec.clipIds[clip] = id
						end
					end
				end
			end
		end
	end
end

-- Which zone each species lives in, weakest first. Counted on through the worlds: 10 to 18 are
-- World 2's (OpenZones.luau, which also says which ones players can get to yet).
Animals.ZONES = {
	{ "Frog", "Duck", "Chicken", "Rabbit", "Turkey" },
	{ "Sheep", "Goat", "Pig", "Llama", "Donkey" },
	{ "Emu", "Cow", "Horse", "Ostrich", "Buffalo" },
	{ "TreeFrog", "Toucan", "Koala", "Sloth", "Lemur" },
	{ "Flamingo", "Macaque", "GiantTortoise", "Crocodile", "Hippo" },
	{ "KomodoDragon", "Anaconda", "Gorilla", "Jaguar", "Tiger" },
	{ "Iguana", "Armadillo", "Vulture", "Warthog", "Baboon" }, -- savannah
	{ "Meerkat", "Zebra", "Gazelle", "Hyena", "KingCobra" },
	{ "Giraffe", "Cheetah", "Rhino", "Lion", "Elephant" },
	{ "Skunk", "RedFox", "BighornSheep", "Wolverine", "Cougar" }, -- World 2: Mine Entrance
	{ "Dodo", "Procoptodon", "IrishElk", "Andrewsarchus", "Megatherium" }, -- Gem Tunnels
	{ "Compsognathus", "Protoceratops", "Gallimimus", "Plateosaurus", "Kentrosaurus" }, -- The Breakthrough
	-- An empty zone has no animals yet.
	{ "Microraptor", "Psittacosaurus", "GlowcapStag", "Iguanodon", "Arthropleura" }, -- Glowcap Forest
	-- Zone 14, Crystal Caverns
	{ "Carbuncle", "Caihong", "Pulmonoscorpius", "Ankylosaurus", "Kosmoceratops" },
	{ "Leaellynasaura", "DireWolf", "WoollyRhino", "Yeti", "WoollyMammoth" }, -- Zone 15, Frozen Vault
	-- Zone 16, Bone Canyon
	{ "Velociraptor", "Pteranodon", "Pachycephalosaurus", "Utahraptor", "Stegosaurus" },
	-- Zone 17, Lava Fields
	{ "FireSalamander", "Concavenator", "Carnotaurus", "Spinosaurus", "TRex" },
	-- Zone 18, Golden City
	{ "Griffin", "Tsintaosaurus", "Quetzalcoatlus", "Giganotosaurus", "Brachiosaurus" },
} :: { { string } }

-- Variants with their own body have their own neck.
Animals.VARIANT_NECKS = {
	Cow_Bull = { centre = Vector3.new(0.0, -0.069, -0.036), axis = Vector3.new(0.0, 0.894, 0.448), radius = 0.767, noose = 0.844, restCentre = Vector3.new(0.0, -0.026, 0.073), restAxis = Vector3.new(0.0, 0.319, -0.948) },
	Pig_Hog = { centre = Vector3.new(0.0, -0.013, -0.031), axis = Vector3.new(0.0, 0.931, 0.365), radius = 0.767, noose = 0.844, restCentre = Vector3.new(0.0, -0.022, 0.025), restAxis = Vector3.new(0.0, -0.071, -0.997) },
	Lion_Lioness = { centre = Vector3.new(0, -0.429, -0.334), axis = Vector3.new(0, 0.889, 0.457), radius = 0.768, noose = 0.844, restCentre = Vector3.new(0, -0.354, 0.413), restAxis = Vector3.new(0, 0.498, -0.867) },
} :: { [string]: Neck }

-- The noose data for a variant ("Cow_Bull") or species ("Horse"), at size 1.
function Animals.neck(nameOrSpecies: string): Neck?
	local own = Animals.VARIANT_NECKS[nameOrSpecies]
	if own then
		return own
	end
	local spec = Animals.SPECIES[Animals.speciesOf(nameOrSpecies)]
	return spec and spec.neck
end

-- Built-in speed and strength of a species ("Horse") or variant ("Horse_Bay").
-- Every animal of a species has the same numbers.
function Animals.stats(nameOrSpecies: string): { speed: number, strength: number }
	local spec = Animals.SPECIES[Animals.speciesOf(nameOrSpecies)]
	return if spec then spec.stats else { speed = 10, strength = 10 }
end

-- Size of one animal (the "Size" attribute, 1 = the smallest). Wild animals
-- roll theirs with AnimalInfo.rollSize.
function Animals.sizeOf(model: Model): number
	return (model:GetAttribute("Size") :: number?) or 1
end

-- How much bigger the model stands than its .glb: its size times its species'
-- own scale. For everything measured on the .glb: neck, eyes, FaceFrames.
function Animals.modelScale(model: Model): number
	local spec = Animals.SPECIES[model:GetAttribute("Species") :: string]
	return Animals.sizeOf(model) * (if spec then spec.scale else 1)
end

-- The ground speed at which a gait's clip matches the ground when it plays at
-- its normal rate: longer legs cover more ground per stride. Divide an animal's
-- speed by this to get the clip's rate. For how fast an animal goes: Animals.pace.
function Animals.speed(species: string, gait: string, size: number?): number
	local spec = Animals.SPECIES[species] or Animals.SPECIES.Horse
	local v = if gait == "Flee" then spec.fleeSpeed elseif gait == "Run" then spec.runSpeed else spec.walkSpeed
	return v * spec.scale * (size or 1)
end

-- How fast an animal of this size walks, runs or flees when it is left to
-- itself. Speed grows with the square root of the size, as it does in nature:
-- a 9x horse walks 3 times as fast as a small one, with slow, heavy steps.
-- (Growing with the size itself, big ones crossed their whole leg in the time
-- it takes to reach the players' screens, so they jumped from spot to spot.)
function Animals.pace(species: string, gait: string, size: number?): number
	return Animals.speed(species, gait, size) / math.sqrt(math.max(size or 1, 0.01))
end

-- How quickly it swings round to a new heading.
Animals.turnRate = PenWalk.turnRate

-- The gait whose clip suits going at `v` studs/s best, and its rate. `now` is
-- the clip that is playing: it only changes for one that is clearly better.
Animals.MAX_CLIP_RATE = 3 -- faster than this, legs only flicker
function Animals.gaitAt(species: string, v: number, size: number, now: string?): (string, number)
	local best, rate, bestOff = "Walk", 1, math.huge
	for gait in Animals.GAITS do
		local r = math.max(v, 0.01) / Animals.speed(species, gait, size)
		local off = math.abs(math.log(r)) - (if gait == now then 0.2 else 0)
		if off < bestOff then
			best, rate, bestOff = gait, r, off
		end
	end
	return best, math.min(rate, Animals.MAX_CLIP_RATE)
end

-- "Horse_Bay" -> "Horse"
function Animals.speciesOf(name: string): string
	return (string.match(name, "^([^_]+)")) or name
end

function Animals.folder(): Folder?
	local root = ReplicatedStorage:FindFirstChild("Assets")
	local f = root and root:FindFirstChild("Animals")
	return if f and f:IsA("Folder") then f else nil
end

-- All imported variants, optionally of one species.
function Animals.list(species: string?): { Model }
	local out = {}
	local f = Animals.folder()
	if f then
		for _, m in f:GetChildren() do
			local own = Animals.speciesOf(m.Name)
			-- A cut diamond body (Horse_Diamond) is no colour of its own.
			local special = Finishes.clean(string.match(m.Name, "_([^_]+)$"))
			if m:IsA("Model") and not special and (if species == nil then not Animals.RACERS[own] else own == species) then
				table.insert(out, m)
			end
		end
	end
	return out
end

-- Where a clip comes from: a published id ("rbxassetid://..."), or the
-- imported animation instance in Assets.Animals.Clips, or nil.
-- In Studio a clip built from the newest clip data (sortImported) wins over
-- an uploaded id, so a changed walk can be seen before it is uploaded again;
-- the live game always plays the uploaded ids.
function Animals.clipSource(species: string, clip: string): (string | Instance)?
	local spec = Animals.SPECIES[species]
	local f = Animals.folder()
	local clips = f and f:FindFirstChild("Clips")
	local inst = clips and clips:FindFirstChild(species .. "_" .. clip)
	if inst and RunService:IsStudio() and not inst:IsA("Animation") then
		return inst
	end
	if spec and spec.clipIds[clip] then
		return spec.clipIds[clip]
	elseif ownClipIds[species] and ownClipIds[species][clip] then
		return ownClipIds[species][clip]
	end
	if inst and inst:IsA("Animation") then
		return if inst.AnimationId ~= "" then inst.AnimationId else nil
	end
	return inst
end

-- Bones of a model parent-first, with each bone's rest CFrame in the space
-- of the part the bones hang from (Transforms ignored).
local function restBones(model: Model): (BasePart?, { [string]: CFrame })
	local rest: { [string]: CFrame } = {}
	local part: BasePart? = nil
	local function walk(b: Bone, parentCf: CFrame)
		local cf = parentCf * b.CFrame
		rest[b.Name] = cf
		for _, c in b:GetChildren() do
			if c:IsA("Bone") then
				walk(c, cf)
			end
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") and d.Parent and d.Parent:IsA("BasePart") and (part == nil or d.Parent == part) then
			part = d.Parent :: BasePart
			walk(d, CFrame.identity)
		end
	end
	return part, rest
end

-- Ground centre under what you can see of a model: its lowest point and the
-- middle of its footprint, counting only visible parts. Studio's importer can
-- leave an invisible block below the hooves that would otherwise count.
local function visibleGround(model: Model): Vector3
	local lo = Vector3.new(math.huge, math.huge, math.huge)
	local hi = -lo
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") and d.Transparency < 1 then
			local h = d.Size / 2
			for _, c in { Vector3.new(-1, -1, -1), Vector3.new(-1, -1, 1), Vector3.new(-1, 1, -1), Vector3.new(-1, 1, 1), Vector3.new(1, -1, -1), Vector3.new(1, -1, 1), Vector3.new(1, 1, -1), Vector3.new(1, 1, 1) } do
				local w = d.CFrame:PointToWorldSpace(h * c)
				lo = lo:Min(w)
				hi = hi:Max(w)
			end
		end
	end
	if lo.Y == math.huge then
		local bbCf, bbSize = model:GetBoundingBox()
		return Vector3.new(bbCf.Position.X, bbCf.Position.Y - bbSize.Y / 2, bbCf.Position.Z)
	end
	return Vector3.new((lo.X + hi.X) / 2, lo.Y, (lo.Z + hi.Z) / 2)
end

-- Clones a variant at `size` (default 1) with its pivot at the hooves, facing
-- where its head is. Not tagged or parented, so nothing animates it: use it
-- for previews, and Animals.spawn for animals in the world.
function Animals.build(variant: string | Model, size: number?, finish: string?): Model?
	local template: Model? = nil
	if typeof(variant) == "Instance" then
		template = variant
	else
		local f = Animals.folder()
		local found = f and f:FindFirstChild(variant :: string)
		template = if found and found:IsA("Model") then found else nil
	end
	if not template then
		warn("[Farmerville] Animal not imported: " .. tostring(variant) .. " (see docs/ANIMALS.md)")
		return nil
	end
	local variantName = template.Name
	template = FinishLook.template(Animals.folder(), variantName, finish) or template
	local model = (template :: Model):Clone()
	model.Name = variantName
	local species = Animals.speciesOf(variantName)
	species = Animals.RACERS[species] or species
	local spec = Animals.SPECIES[species]
	for _, d in model:GetDescendants() do
		if d:IsA("Humanoid") then
			d:Destroy() -- far more expensive than an AnimationController
		elseif d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide = false
			d.CanTouch = false
			d.CanQuery = true -- keep clicks/raycasts working for later (feeding, riding)
		end
	end
	if not model.PrimaryPart then
		model.PrimaryPart = model:FindFirstChildWhichIsA("BasePart", true)
	end
	local controller = model:FindFirstChildOfClass("AnimationController")
	if not controller then
		controller = Instance.new("AnimationController")
		;(controller :: Instance).Parent = model
	end
	if not (controller :: Instance):FindFirstChildOfClass("Animator") then
		Instance.new("Animator").Parent = controller
	end
	local scale = (if spec then spec.scale else 1) * (size or 1)
	if scale ~= 1 then
		model:ScaleTo(model:GetScale() * scale)
	end
	-- Normalise the pivot to the hooves (ground centre of the bounding box),
	-- facing where the head is. Studio may turn or mirror an imported rig, so
	-- the facing comes from the bones rather than the file's axes.
	local pivot = model:GetPivot()
	local ground = visibleGround(model)
	local forward: Vector3? = nil
	local part, rest = restBones(model)
	local headCf, hipsCf = rest["Head"], rest["Hips"]
	if part and headCf and hipsCf then
		local d = part.CFrame:VectorToWorldSpace(headCf.Position - hipsCf.Position)
		d = Vector3.new(d.X, 0, d.Z)
		if d.Magnitude > 0.1 then
			forward = d.Unit
		end
	end
	local base = if forward then CFrame.lookAt(ground, ground + forward) else CFrame.new(ground) * (pivot - pivot.Position)
	local yaw = if spec then spec.yawOffset else 0
	local wanted = base * CFrame.Angles(0, math.rad(yaw), 0)
	-- A Model with a PrimaryPart ignores WorldPivot and pivots on the
	-- PrimaryPart's own pivot (its centre, turned however the importer left
	-- it), which sank the animals into the ground and walked them backwards.
	-- Set the PrimaryPart's PivotOffset so the model's pivot is the hooves.
	local primary = model.PrimaryPart
	if primary then
		primary.PivotOffset = primary.CFrame:ToObjectSpace(wanted)
	else
		model.WorldPivot = wanted
	end
	-- Streams in and out as a whole. Otherwise the model reaches a client long
	-- before its mesh and bones do (World 1 is 5000 studs away), and a clip
	-- started on the empty model may never move the bones: the animal glides.
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model:SetAttribute("Species", species)
	-- Speed and strength are per species (Animals.stats); only size varies.
	model:SetAttribute("Size", size or 1)
	model:SetAttribute("Finish", finish) -- "Gold", "Diamond" or nil (Config/Finishes.luau)
	FinishLook.animal(model, variantName, finish)
	return model
end

-- "Gold", "Diamond" or nil.
function Animals.finishOf(model: Model): string?
	return Finishes.clean(model:GetAttribute("Finish"))
end

-- Builds a variant at `size` (default 1) and stands it on the ground at
-- `cframe` (its hooves at cframe.Y, facing cframe.LookVector).
function Animals.spawn(variant: string | Model, cframe: CFrame, parent: Instance?, size: number?, finish: string?): Model?
	local model = Animals.build(variant, size, finish)
	if not model then
		return nil
	end
	model:PivotTo(cframe)
	model:SetAttribute("AnimalState", "Idle")
	CollectionService:AddTag(model, Animals.TAG)
	model.Parent = parent or workspace
	return model
end

-- Server: set what the animal does while standing still: "Idle", "Graze",
-- "Exhausted", "Struggle" (loops) or "Startle" (plays once, then idles).
function Animals.setState(model: Model, state: string)
	model:SetAttribute("MoveStart", nil)
	model:SetAttribute("AnimalState", state)
end

local function flatYaw(from: Vector3, to: Vector3): CFrame
	local d = Vector3.new(to.X - from.X, 0, to.Z - from.Z)
	if d.Magnitude < 1e-3 then
		return CFrame.new()
	end
	return CFrame.lookAt(Vector3.zero, d)
end
Animals.flatYaw = flatYaw

-- Server: walk or run in a straight line to `target` (its height is worked out
-- here). The animal turns to face it, the clients animate the leg, and the
-- server snaps the model to the target when it arrives. Returns the travel
-- time in seconds. `speed` defaults to the animal's natural speed for `gait`.
function Animals.moveTo(model: Model, target: Vector3, gait: "Walk" | "Run" | "Flee", speed: number?, backwards: boolean?): number
	local v = speed or Animals.pace(model:GetAttribute("Species") :: string, gait, Animals.sizeOf(model))
	local from = model:GetPivot().Position
	target = Vector3.new(target.X, AnimalNav.ground(target.X, target.Z, target.Y), target.Z)
	local dist = (Vector3.new(target.X, 0, target.Z) - Vector3.new(from.X, 0, from.Z)).Magnitude
	local duration = dist / math.max(v, 0.01)
	local yaw = if backwards then flatYaw(target, from) else flatYaw(from, target)
	local before, start = model:GetPivot().LookVector, workspace:GetServerTimeNow()
	model:PivotTo(CFrame.new(from) * yaw)
	AnimalHerd.setOff(model, math.atan2(before.Z, before.X), math.atan2(yaw.LookVector.Z, yaw.LookVector.X), start)
	model:SetAttribute("MoveFrom", from)
	model:SetAttribute("MoveTo", target)
	model:SetAttribute("MoveSpeed", v)
	model:SetAttribute("MoveBack", if backwards then true else nil)
	model:SetAttribute("MoveStart", start)
	model:SetAttribute("AnimalState", gait)
	local token = (model:GetAttribute("MoveToken") :: number? or 0) + 1
	model:SetAttribute("MoveToken", token)
	task.delay(duration, function()
		if model.Parent and model:GetAttribute("MoveToken") == token then
			model:PivotTo(CFrame.new(target) * yaw)
			Animals.setState(model, "Idle")
		end
	end)
	return duration
end

-- Where along a leg an animal is now, on the ground under it, and how far
-- through the leg (0 to 1). Server and clients both use this.
-- Finding the ground takes a few raycasts. For one that is asked about every
-- frame, `heights` (an empty table for each new leg) remembers it every `step`
-- studs along the leg, and the height in between is worked out from those.
function Animals.along(from: Vector3, to: Vector3, speed: number, start: number, heights: { [number]: number }?, step: number?): (Vector3, number)
	local length = Vector3.new(to.X - from.X, 0, to.Z - from.Z).Magnitude
	local dur = length / math.max(speed, 0.01)
	local alpha = if dur > 0 then math.clamp((workspace:GetServerTimeNow() - start) / dur, 0, 1) else 1
	local p = from:Lerp(to, alpha)
	if heights and step and length > 0 then
		local function height(i: number): number
			local y = heights[i]
			if not y then
				local q = from:Lerp(to, math.min(i * step / length, 1))
				y = AnimalNav.ground(q.X, q.Z, q.Y)
				heights[i] = y
			end
			return y
		end
		local i = math.floor(alpha * length / step)
		local a, b = i * step, math.min((i + 1) * step, length)
		local t = if b > a then math.clamp((alpha * length - a) / (b - a), 0, 1) else 0
		return Vector3.new(p.X, height(i) + (height(i + 1) - height(i)) * t, p.Z), alpha
	end
	return Vector3.new(p.X, AnimalNav.ground(p.X, p.Z, p.Y), p.Z), alpha
end

-- Where an animal really is right now. While it walks, the server's own pivot
-- stays at the start of the leg (clients slide the model along in between).
function Animals.currentCFrame(model: Model): CFrame
	local start = model:GetAttribute("MoveStart")
	local from = model:GetAttribute("MoveFrom")
	local to = model:GetAttribute("MoveTo")
	local v = model:GetAttribute("MoveSpeed")
	if type(start) == "number" and typeof(from) == "Vector3" and typeof(to) == "Vector3" and type(v) == "number" then
		local yaw = if model:GetAttribute("MoveBack") then flatYaw(to, from) else flatYaw(from, to)
		return CFrame.new((Animals.along(from, to, v, start))) * yaw
	end
	return model:GetPivot()
end

-- Server: stops a walking animal where it is, standing.
function Animals.halt(model: Model)
	local here = Animals.currentCFrame(model)
	model:SetAttribute("MoveToken", ((model:GetAttribute("MoveToken") :: number?) or 0) + 1)
	Animals.setState(model, "Idle")
	model:PivotTo(here)
end

-- Server: a calm wander inside a circle (radius in studs), around everything
-- in the way (AnimalNav) and clear of other animals (AnimalHerd). Mostly grazing and walking, with the odd run. One
-- task per animal that sleeps between legs, so it costs nothing per frame.
-- Returns a function that stops the wander.
local LONGEST_LEG = 45
-- Looking for a way takes a moment, and more so in a crowd. All of the animals that wander share
-- so much of the server's time, as a part of each second. They get their turn in the order in which
-- they came. One that had to wait too long minds the others less, which is also much quicker to work
-- out: so a crowd on a busy server walks through each other sooner, but nobody is left standing.
local THINK_SHARE, THINK_BURST = 0.25, 0.004 -- the most at once, in seconds
local HURRY = 1 -- seconds of waiting
local credit, creditAt = THINK_BURST, os.clock()
local first, last = 1, 0 -- of the line
local line: { [number]: thread } = {}
local serving = false

local function serve()
	while first <= last do
		task.wait()
		local now = os.clock()
		credit = math.min(THINK_BURST, credit + (now - creditAt) * THINK_SHARE)
		creditAt = now
		while credit > 0 and first <= last do
			local co = line[first]
			line[first] = nil
			first += 1
			task.spawn(co) -- it looks for its way in here, and takes that off `credit`
		end
	end
	serving = false
end

-- Waits for its turn. Returns how long that took, in seconds.
local function myTurn(): number
	local came = os.clock()
	credit = math.min(THINK_BURST, credit + (came - creditAt) * THINK_SHARE)
	creditAt = came
	if credit > 0 and first > last then
		return 0
	end
	last += 1
	line[last] = coroutine.running()
	if not serving then
		serving = true
		task.spawn(serve)
	end
	coroutine.yield()
	return os.clock() - came
end
local PATH_PACE = 1.5 -- speed over a path, of the normal walk
local PATH_STUCK = 3 -- times in a row without room before it minds paths no longer
-- `pathsNear` finds the paths it keeps off (Trails.near). It never stops on one and only goes
-- over one to get back to its circle; one that is on a path walks off at once.
function Animals.wander(model: Model, centre: Vector3, radius: number, pathsNear: ((p: Vector2, radius: number) -> PathGround.Ground?)?): () -> ()
	local rng = Random.new()
	local running = true
	local body = AnimalNav.body(model)
	local middle = Vector2.new(centre.X, centre.Z)
	local stuck = 0
	local rested = false
	local shape: PathGround.Body = { side = body.side - AnimalNav.PADDING, spine = body.spine }

	-- The paths about, and whether it stands on one.
	local function pathsAt(): (PathGround.Ground?, boolean)
		local pivot = model:GetPivot()
		local here, look = Vector2.new(pivot.X, pivot.Z), pivot.LookVector
		local paths = if pathsNear and stuck < PATH_STUCK then pathsNear(here, LONGEST_LEG + body.side + body.spine * 2) else nil
		return paths, paths ~= nil and PathGround.on(paths, here, math.atan2(look.Z, look.X), shape)
	end

	local function company(): { AnimalHerd.Other }
		return AnimalHerd.near(model, LONGEST_LEG)
	end

	-- Walks or runs somewhere in the circle. False when there is no room.
	local function stroll(gait: "Walk" | "Run", waited: number): boolean
		local began = os.clock()
		local others = company()
		-- One that stands in another gets out of there soon, whatever it takes.
		local ease = if waited > HURRY then AnimalHerd.PUSH + stuck * 2 elseif AnimalHerd.crowded(model, others) then stuck * 4 else stuck
		local speed = Animals.pace(model:GetAttribute("Species") :: string, gait, Animals.sizeOf(model))
		local pivot = model:GetPivot()
		local here = Vector2.new(pivot.X, pivot.Z)
		local look = pivot.LookVector
		local paths, onPath = pathsAt()
		local cross = false -- is its circle on the other side of a path?
		if paths then
			local way = middle - here
			-- Not when the middle is on the path itself: then either side will do.
			cross = PathGround.on(paths, here + way / 2, math.atan2(way.Y, way.X), { side = 0, spine = way.Magnitude / 2 })
				and not PathGround.on(paths, middle, 0, { side = 0, spine = 0 })
			if onPath or cross then
				gait = "Walk"
				speed = Animals.pace(model:GetAttribute("Species") :: string, gait, Animals.sizeOf(model)) * PATH_PACE
			end
		end
		local tries = 0
		-- How far it can go that way without stopping on a path.
		local function clearOfPaths(h: number, t: number, most: number): number
			if not paths then
				return t
			end
			local studs, cut = PathGround.leg(paths, here, h, t, most, shape, cross)
			-- At first only ways that don't lead to a path at all, or they would all end up along its edge.
			return if not studs or (cut and tries <= 6 and not onPath and not cross) then 0 else studs
		end
		local outlines = AnimalNav.around(here.X, here.Y, LONGEST_LEG + body.side + body.spine * 2, body.height)
		local heading, travel = PenWalk.leg(AnimalNav.walls(outlines, here), here, {
			facing = math.atan2(look.Z, look.X),
			side = body.side,
			spine = body.spine,
			speed = speed,
			turnRate = Animals.turnRate(Animals.sizeOf(model)),
			pick = function(try): (number, number)
				tries = try
				if onPath or cross then
					-- Off it, or over it, whichever way it can.
					local d = middle - here
					local h = if cross and try <= 6 then math.atan2(d.Y, d.X) + rng:NextNumber(-0.6, 0.6) else rng:NextNumber(0, math.pi * 2)
					return h, math.max(clearOfPaths(h, rng:NextNumber(8, 18), LONGEST_LEG), 4)
				end
				if try > 6 then
					-- Something is between it and its circle: round it, any way that is open.
					return rng:NextNumber(0, math.pi * 2), rng:NextNumber(8, 18)
				end
				local a = rng:NextNumber(0, math.pi * 2)
				local d = middle + Vector2.new(math.cos(a), math.sin(a)) * radius * math.sqrt(rng:NextNumber()) - here
				return math.atan2(d.Y, d.X), math.min(d.Magnitude, LONGEST_LEG)
			end,
			least = 4,
			margin = AnimalNav.PADDING,
			stuck = stuck,
			limit = function(h, t)
				-- The cheap looks first: in a crowd most ways end at another animal, and the
				-- ground takes a lot of rays.
				t = clearOfPaths(h, t, t)
				if paths and t < 4 then
					return 0
				end
				local free = AnimalHerd.limit(model, others, h, t, speed, ease)
				if free <= 0 then
					return 0
				end
				local ground = AnimalNav.footing(here, Vector2.new(math.cos(h), math.sin(h)), free)
				if ground < free then
					-- Up to the water's edge, if it can stand there.
					t = clearOfPaths(h, ground, ground)
					if t <= 0 or (paths and t < 4) then
						return 0
					end
					free = AnimalHerd.limit(model, others, h, t, speed, ease)
				end
				if not paths or free >= t - 0.01 then
					return free
				end
				local studs = PathGround.leg(paths, here, h, free, free, shape, cross) or 0
				-- A shorter walk is in others' way at another place.
				return if studs < 4 then 0 elseif studs < free - 0.01 then AnimalHerd.limit(model, others, h, studs, speed, ease) else free
			end,
		})
		credit -= os.clock() - began
		if not heading then
			stuck += 1
			return false
		end
		stuck = 0
		local to = here + Vector2.new(math.cos(heading), math.sin(heading)) * travel
		task.wait(Animals.moveTo(model, Vector3.new(to.X, pivot.Y, to.Y), gait, speed) + 0.05)
		return true
	end

	task.spawn(function()
		task.wait(rng:NextNumber(0, 3))
		while running and model.Parent do
			-- Mostly walking about: a short graze now and then, brief idles,
			-- and the odd run. Never two rests in a row.
			local waited = myTurn()
			if not (running and model.Parent) then
				break
			end
			local roll = rng:NextNumber()
			if roll < 0.3 and not rested and not AnimalHerd.crowded(model, company()) and not select(2, pathsAt()) then
				rested = true
				Animals.setState(model, if roll < 0.12 then "Graze" else "Idle")
				task.wait(if roll < 0.12 then rng:NextNumber(3, 6) else rng:NextNumber(1.5, 4))
			elseif stroll(if roll > 0.9 then "Run" else "Walk", waited) then
				rested = false
			elseif stuck <= PenWalk.STUCK then
				Animals.setState(model, "Idle") -- no way open: look again in a moment
				task.wait(1)
			else
				Animals.setState(model, "Graze") -- boxed in
				task.wait(rng:NextNumber(3, 6))
			end
		end
	end)
	return function()
		running = false
	end
end

-- Server: walks an animal all the way to `goal`, around everything in the
-- way, other animals included, and stands it there. Returns a function that stops the trip (the leg
-- it is on still ends, unless Animals.halt cuts it short).
function Animals.travel(model: Model, goal: Vector3, gait: "Walk" | "Run"): () -> ()
	local rng = Random.new()
	local running = true
	local body = AnimalNav.body(model)
	local speed = Animals.pace(model:GetAttribute("Species") :: string, gait, Animals.sizeOf(model))
	local to = Vector2.new(goal.X, goal.Z)
	local stuck = 0
	local lean = if rng:NextNumber() < 0.5 then -1 else 1 -- the side it passes things on
	task.spawn(function()
		while running and model.Parent do
			local pivot = model:GetPivot()
			local here = Vector2.new(pivot.X, pivot.Z)
			local look = pivot.LookVector
			local left = to - here
			if left.Magnitude < 1 then
				break
			end
			local straight = math.atan2(left.Y, left.X)
			local outlines = AnimalNav.around(here.X, here.Y, LONGEST_LEG + body.side + body.spine * 2, body.height)
			local others = AnimalHerd.near(model, LONGEST_LEG)
			local side = lean
			local heading, travel = PenWalk.leg(AnimalNav.walls(outlines, here), here, {
				facing = math.atan2(look.Z, look.X),
				side = body.side,
				spine = body.spine,
				speed = speed,
				turnRate = Animals.turnRate(Animals.sizeOf(model)),
				pick = function(try): (number, number)
					if try == 1 then
						return straight, math.min(left.Magnitude, LONGEST_LEG)
					end
					-- Something is there: past it, on the same side as last time if possible.
					side = if try % 2 == 0 then lean else -lean
					local off = math.rad(12 * (try // 2) * (1 + math.min(stuck, 3) * 0.4)) + rng:NextNumber(0, 0.15)
					return straight + side * off, math.min(left.Magnitude, rng:NextNumber(10, 18))
				end,
				least = 3,
				margin = AnimalNav.PADDING,
				stuck = stuck,
				limit = function(h, t)
					return AnimalHerd.limit(model, others, h, AnimalNav.footing(here, Vector2.new(math.cos(h), math.sin(h)), t), speed, stuck)
				end,
			})
			if heading then
				stuck = 0
				lean = side
				local at = here + Vector2.new(math.cos(heading), math.sin(heading)) * travel
				task.wait(Animals.moveTo(model, Vector3.new(at.X, pivot.Y, at.Y), gait, speed))
			else
				stuck += 1
				lean = -lean
				Animals.setState(model, "Idle")
				task.wait(1)
			end
		end
	end)
	return function()
		running = false
	end
end

-- Server: an animal is about to come out of a tunnel or go into one. `void` is
-- the middle of the black opening on the ground and `inward` points out of
-- it. Returns where the animal stands when none of it can be seen. One that is
-- too big for the opening would stick out around it, so clients fade it out
-- as it goes in, and in as it comes out (AnimalAnimator).
Animals.PORTAL_WIDTH = 11
Animals.PORTAL_HEIGHT = 12
Animals.PORTAL_DEPTH = 24 -- behind the opening the ground is level this far, about
function Animals.enterPortal(model: Model, void: Vector3, inward: Vector3): Vector3
	local body = AnimalNav.body(model)
	local half = body.side + body.spine
	if body.side * 2 <= Animals.PORTAL_WIDTH and body.height <= Animals.PORTAL_HEIGHT and half * 2 <= Animals.PORTAL_DEPTH then
		return void - inward * (half + 1)
	end
	model:SetAttribute("PortalReach", half)
	model:SetAttribute("PortalFacing", inward)
	model:SetAttribute("PortalAt", void)
	return void
end

-- Server: it is out in the open.
function Animals.leavePortal(model: Model)
	model:SetAttribute("PortalAt", nil)
	model:SetAttribute("PortalFacing", nil)
	model:SetAttribute("PortalReach", nil)
end

-- Command bar (while playing): spawns every imported variant in a ring near
-- you (or `position`) and lets them wander, to check the rig, the clips and
-- the speeds. Works from the server or the client side of the Command Bar
-- (from the client the animals exist only on your screen). Returns the models.
function Animals.demo(position: Vector3?): { Model }
	local variants = Animals.list()
	if #variants == 0 then
		warn(
			"[Farmerville] Animal demo: no animals in ReplicatedStorage.Assets.Animals. "
				.. "Import the .glb files from assets/Animals, run require(game.ServerScriptService.Server.Fresh).sortImported() in Edit mode, save, then Play."
		)
		return {}
	end
	local Players = game:GetService("Players")
	local player = if RunService:IsClient() then Players.LocalPlayer else Players:GetPlayers()[1]
	local centre = position
	if not centre then
		local char = player and player.Character
		local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
		centre = if root then root.Position + root.CFrame.LookVector * 45 - Vector3.new(0, 3, 0) else Vector3.new(0, 0, 0)
	end
	local c = centre :: Vector3
	local folder = workspace:FindFirstChild("AnimalDemo") or Instance.new("Folder")
	folder.Name = "AnimalDemo"
	folder.Parent = workspace
	local out = {}
	for i, t in variants do
		local a = (i / #variants) * math.pi * 2
		local x, z = c.X + math.cos(a) * 20, c.Z + math.sin(a) * 20
		local m = Animals.spawn(t, CFrame.new(x, AnimalNav.ground(x, z, c.Y), z) * CFrame.Angles(0, -a, 0), folder)
		if m then
			Animals.wander(m, c, 60)
			table.insert(out, m)
		end
	end
	print(string.format(
		"[Farmerville] Animal demo (%s): %d animals in Workspace.AnimalDemo near %s",
		if RunService:IsServer() then "server" else "client",
		#out,
		tostring(Vector3.new(math.round(c.X), math.round(c.Y), math.round(c.Z)))
	))
	return out
end

-- Animation objects Studio may produce when it imports a .glb with animation.
local function isAnimationObject(d: Instance): boolean
	return d:IsA("KeyframeSequence") or d:IsA("CurveAnimation") or d:IsA("AnimationClip") or (d:IsA("Animation") and d.AnimationId ~= "")
end

local function clipName(name: string): (string?, string?)
	local species, clip = string.match(name, "^([^_]+)_(.+)$")
	if species and clip and Animals.SPECIES[species] and table.find(Animals.CLIPS, clip) then
		return species, clip
	end
	return nil, nil
end

-- A combined file (assets/Animals/Combined/Horse.glb) imports as one model
-- holding every colour as its own MeshPart on one skeleton. This makes one
-- Model per colour from it, each keeping a single MeshPart. The bones stay
-- with the kept part (moved onto it if they hung from another).
local function splitCombined(model: Model): { Model }
	local parts: { MeshPart } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("MeshPart") and string.find(d.Name, "_") and Animals.speciesOf(d.Name) == model.Name then
			table.insert(parts, d)
		end
	end
	local out: { Model } = {}
	for _, keep in parts do
		local copy = model:Clone()
		local kept: MeshPart? = nil
		for _, d in copy:GetDescendants() do
			if d:IsA("MeshPart") and d.Name == keep.Name then
				kept = d
				break
			end
		end
		assert(kept, "combined copy lost its part")
		for _, d in copy:GetDescendants() do
			if d ~= kept and d:IsA("MeshPart") and string.find(d.Name, "_") and Animals.speciesOf(d.Name) == model.Name then
				-- Bones on a part about to go: keep them in place on the kept one.
				for _, c in d:GetChildren() do
					if c:IsA("Bone") then
						c.CFrame = kept.CFrame:Inverse() * d.CFrame * c.CFrame
						c.Parent = kept
					end
				end
				d:Destroy()
			end
		end
		-- Studio adds an invisible block at the hooves to hold the skeleton.
		-- It isn't part of the animal (it lifted them off the ground), so the
		-- bones move onto the mesh and the block goes.
		for _, d in copy:GetDescendants() do
			if d:IsA("BasePart") and d ~= kept and not d:IsA("MeshPart") then
				for _, c in d:GetChildren() do
					if c:IsA("Bone") then
						c.CFrame = kept.CFrame:Inverse() * d.CFrame * c.CFrame
						c.Parent = kept
					end
				end
				d:Destroy()
			end
		end
		copy.Name = keep.Name
		copy.PrimaryPart = kept
		table.insert(out, copy)
	end
	return out
end

-- Clips built from the clip data in the repo
-- (ServerScriptService.Server.AnimalClipData, from
-- assets/blender/clips_to_data.py), fitted to `model`'s imported bones and
-- saved in `clips` as ordinary CurveAnimations. Returns how many it built.
local function buildClips(species: string, model: Model, clips: Instance, report: { string }): number
	local sss = game:GetService("ServerScriptService")
	local server = sss:FindFirstChild("Server")
	local data = server and server:FindFirstChild("AnimalClipData")
	local own = data and data:FindFirstChild(species)
	if not own then
		return 0
	end
	local boneByName: { [string]: Instance } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Bone") then
			boneByName[d.Name] = d
		end
	end
	local built = 0
	for _, clip in Animals.CLIPS do
		local text = own:FindFirstChild(clip)
		if not (text and text:IsA("StringValue")) then
			continue
		end
		local ok, anim, fit = pcall(AnimalClipBuilder.build, text.Value, species .. "_" .. clip, boneByName)
		if not ok then
			table.insert(report, species .. "_" .. clip .. ": " .. tostring(anim))
			continue
		end
		if #fit.missing > 0 or fit.error > 0.05 then
			table.insert(report, string.format("%s_%s: bones don't match the data (off by %.3f studs, missing %s)", species, clip, fit.error, table.concat(fit.missing, ", ")))
			anim:Destroy()
			continue
		end
		local old = clips:FindFirstChild(anim.Name)
		if old then
			old:Destroy()
		end
		anim.Parent = clips
		built += 1
	end
	return built
end

-- Species whose fur is strips of fine hair (assets/blender/rough_animal.py).
Animals.HAIRY = { Rabbit = true } :: { [string]: boolean }

-- Command bar (Edit mode) after importing (docs/ANIMALS.md):
--   * moves the Horse_*/Cow_* variant models from Workspace into
--     ReplicatedStorage.Assets.Animals (a lone MeshPart is wrapped in a Model);
--   * for every imported clip model (Horse_Walk, Cow_Flee, ...) finds the
--     animation Studio imported with it, inside the model or saved under
--     ServerStorage.RBX_ANIMSAVES, puts a copy in Assets.Animals.Clips named
--     after the clip, and deletes the clip model (only its animation is used);
--   * removes the duplicate animations inside the variant models;
--   * splits a combined model (Horse, from assets/Animals/Combined/Horse.glb)
--     into one Model per colour;
--   * builds every species' clips from the clip data in the repo
--     (AnimalClipBuilder), so clip files need no importing.
-- Prints what it found and what is still missing. Returns the variants moved.
function Animals.sortImported(): number
	-- Fine hair is strips with a see-through picture. Studio's import leaves
	-- them solid, and only Studio itself may change that.
	local function hair(model: Instance, species: string)
		if not Animals.HAIRY[species] then
			return
		end
		for _, d in model:GetDescendants() do
			if d:IsA("SurfaceAppearance") then
				local ok = pcall(function()
					(d :: any).AlphaMode = Enum.AlphaMode.Transparency
				end)
				if not ok then
					warn("[Farmerville] " .. model.Name .. ": set AlphaMode of its SurfaceAppearance to Transparency, or its fur shows as solid strips.")
				end
			end
		end
	end
	local function folderIn(parent: Instance, name: string): Instance
		local f = parent:FindFirstChild(name)
		if not f then
			f = Instance.new("Folder")
			;(f :: Instance).Name = name
			;(f :: Instance).Parent = parent
		end
		return f :: Instance
	end
	local root = folderIn(ReplicatedStorage, "Assets")
	local f = folderIn(root, "Animals")
	local clips = folderIn(f, "Clips")
	local saves = game:GetService("ServerStorage"):FindFirstChild("RBX_ANIMSAVES")

	local moved, bones = 0, 0
	local found: { string } = {}
	local noAnim: { string } = {}
	for _, child in workspace:GetChildren() do
		local kind = Animals.speciesOf(child.Name)
		if not ((child:IsA("Model") or child:IsA("MeshPart")) and (Animals.SPECIES[kind] or Animals.RACERS[kind])) then
			continue
		end
		local species, clip = clipName(child.Name)
		if species and clip then
			-- A clip file: keep only its animation.
			local anim: Instance? = nil
			for _, d in child:GetDescendants() do
				if isAnimationObject(d) then
					anim = d
					break
				elseif d:IsA("ObjectValue") then
					local v = d.Value
					if v and isAnimationObject(v) then
						anim = v -- AnimSaves keeps a reference to the saved clip
						break
					end
				end
			end
			if not anim and saves then
				local own = saves:FindFirstChild(child.Name)
				for _, d in (if own then own:GetDescendants() else {}) do
					if isAnimationObject(d) then
						anim = d
						break
					end
				end
			end
			if anim then
				local old = clips:FindFirstChild(child.Name)
				if old then
					old:Destroy()
				end
				local copy = (anim :: Instance):Clone()
				copy.Name = child.Name
				copy.Parent = clips
				table.insert(found, child.Name .. " (" .. copy.ClassName .. ")")
				child:Destroy()
			else
				local classes = {}
				for _, d in child:GetDescendants() do
					if not d:IsA("BasePart") and not d:IsA("Bone") and not table.find(classes, d.ClassName) then
						table.insert(classes, d.ClassName)
					end
				end
				table.insert(noAnim, child.Name .. " [contains: " .. table.concat(classes, ", ") .. "]")
			end
			continue
		end
		if child:IsA("Model") and child.Name == kind and Animals.SPECIES[kind] then
			-- A combined file: one Model per colour.
			local variants = splitCombined(child)
			for _, v in variants do
				local old = f:FindFirstChild(v.Name)
				if old then
					old:Destroy()
				end
				for _, d in v:GetDescendants() do
					if d:IsA("Bone") then
						bones += 1
					elseif isAnimationObject(d) then
						d:Destroy()
					end
				end
				hair(v, kind)
				v.Parent = f
				moved += 1
			end
			if #variants > 0 then
				child:Destroy()
				continue
			end
			warn("[Farmerville] " .. child.Name .. " has no colour parts named like " .. child.Name .. "_<Colour>; treating it as one animal. Run Animals.dumpRig(\"" .. child.Name .. "\") and paste the Output.")
		end
		local model: Model
		if child:IsA("Model") then
			model = child
		else
			model = Instance.new("Model")
			model.Name = child.Name
			child.Parent = model
			model.PrimaryPart = child :: BasePart
		end
		local old = f:FindFirstChild(model.Name)
		if old and old ~= model then
			old:Destroy()
		end
		for _, d in model:GetDescendants() do
			if d:IsA("Bone") then
				bones += 1
			elseif isAnimationObject(d) then
				-- Variant files carry every clip too. The game plays the one
				-- shared copy in Clips, so drop these duplicates instead of
				-- sending them to every player.
				d:Destroy()
			end
		end
		hair(model, kind)
		model.Parent = f
		moved += 1
	end

	local leftovers = 0
	for _, child in workspace:GetChildren() do
		if (child.Name == "Armature" or child.Name == "Scene") and child:IsA("Model") then
			leftovers += 1
		end
	end
	if leftovers > 0 then
		warn(string.format("[Farmerville] %d model(s) named 'Scene' or 'Armature' in Workspace may be animals that lost their name on import. Look at them before you delete anything: rename each to its file name (like Horse_Bay) and run this again, or import its file again.", leftovers))
	end

	print(string.format(
		"[Farmerville] Animals: moved %d models into ReplicatedStorage.Assets.Animals (%d bones)%s",
		moved,
		bones,
		if moved > 0 and bones == 0 then " - NO BONES, re-import with the rig kept" else ""
	))
	if #found > 0 then
		print("[Farmerville] Animal clips imported: " .. table.concat(found, ", "))
	end
	if #noAnim > 0 then
		warn("[Farmerville] No animation found in: " .. table.concat(noAnim, "; ") .. ". Re-import those files with animation import on (docs/ANIMALS.md).")
	end
	local built, problems = 0, {}
	for species in Animals.SPECIES do
		-- Fit to a colour of the species' own body (not the bull or hog).
		local rig: Model? = nil
		for _, m in Animals.list(species) do
			if not Animals.VARIANT_NECKS[m.Name] then
				rig = m
				break
			end
		end
		if rig then
			built += buildClips(species, rig, clips, problems)
		end
	end
	for variant, own in Animals.OWN_CLIPS do
		local rig = f:FindFirstChild(variant)
		if rig and rig:IsA("Model") then
			built += buildClips(own, rig, clips, problems)
		end
	end
	if built > 0 then
		print(string.format("[Farmerville] Built %d animal clips from the clip data.", built))
	end
	if #problems > 0 then
		warn("[Farmerville] Clips not built: " .. table.concat(problems, "; "))
	end
	local missing = {}
	for species in Animals.SPECIES do
		if #Animals.list(species) > 0 then
			for _, clip in Animals.CLIPS do
				if not Animals.clipSource(species, clip) then
					table.insert(missing, species .. "_" .. clip)
				end
			end
		end
	end
	if #missing > 0 then
		warn("[Farmerville] Animal clips still missing: " .. table.concat(missing, ", "))
	else
		print("[Farmerville] All animal clips are ready.")
	end
	return moved
end

-- Command bar: prints how an imported animal came in (parts, bones with their
-- rest CFrames, animations), to diagnose an import. Looks in Workspace, then
-- in Assets.Animals.
function Animals.dumpRig(name: string)
	local m = workspace:FindFirstChild(name)
	local f = Animals.folder()
	if not m and f then
		m = f:FindFirstChild(name)
	end
	if not m then
		warn("[Farmerville] dumpRig: no " .. name .. " in Workspace or Assets.Animals")
		return
	end
	local lines = { "[Farmerville] Rig " .. m:GetFullName() .. " (" .. m.ClassName .. ")" }
	local function fmt(cf: CFrame): string
		local x, y, z = cf:ToOrientation()
		return string.format("pos (%.3f, %.3f, %.3f) rot (%.1f, %.1f, %.1f)", cf.X, cf.Y, cf.Z, math.deg(x), math.deg(y), math.deg(z))
	end
	for _, d in m:GetDescendants() do
		local depth = 0
		local p = d.Parent
		while p and p ~= m do
			depth += 1
			p = p.Parent
		end
		local pad = string.rep("  ", depth)
		if d:IsA("Bone") then
			table.insert(lines, pad .. "Bone " .. d.Name .. " " .. fmt(d.CFrame))
		elseif d:IsA("BasePart") then
			table.insert(lines, pad .. d.ClassName .. " " .. d.Name .. " " .. fmt(d.CFrame) .. string.format(" size (%.2f, %.2f, %.2f)", d.Size.X, d.Size.Y, d.Size.Z))
		elseif not d:IsA("FloatCurve") and not d:IsA("Folder") then
			table.insert(lines, pad .. d.ClassName .. " " .. d.Name)
		end
	end
	print(table.concat(lines, "\n"))
end

return Animals
