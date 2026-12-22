--!strict
-- Shared types for the chase modules (Controller, Cinematic, Effects, QteUI).
-- The Controller owns the timeline and moves the player and the animal; the
-- other modules only react to it. See docs/CHASE.md.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage:WaitForChild("Shared")
local AnimalStats = require(Shared:WaitForChild("Chase"):WaitForChild("AnimalStats"))
local Difficulty = require(Shared:WaitForChild("Chase"):WaitForChild("Difficulty"))

export type Phase = "intro" | "chase" | "finale" | "success" | "fail"

-- Everything the cinematic needs to know about the scene. Positions are read
-- live every frame (the Controller updates them before calling Cinematic:update).
export type Scene = {
	camera: Camera,
	character: Model,
	root: BasePart, -- HumanoidRootPart
	humanoid: Humanoid,
	animal: Model,
	animalSize: Vector3, -- bounding box size of the animal (X width, Y height, Z length)
	profile: AnimalStats.Profile,
	chase: Difficulty.Chase,
	variant: number, -- 1..N, picks the shot variations for this chase (random per chase)
	rng: Random,
	-- Current state, updated by the Controller every frame:
	playerCF: CFrame, -- root CFrame (hip height), facing the direction of travel
	animalCF: CFrame, -- animal pivot (hooves on the ground), facing the direction of travel
	velocity: Vector3, -- shared travel velocity (studs/s) along the path
	gap: number, -- 0..1 (see Difficulty.gap)
	timeScale: number, -- 1 = normal; the Controller slows everything by this
	-- The cinematic may ask for slow motion: target time scale and how fast to ease to it (seconds).
	setTimeScale: (scale: number, easeTime: number) -> (),
}

-- Events the Controller sends to the Cinematic (and its Effects):
--   "notice"                    intro starts: the player spots the animal
--   "bolt"                      the animal turns and bolts
--   "launch"                    the player launches after it
--   "chaseStart"                first prompt about to appear
--   "prompt"   { key: Enum.KeyCode, window: number }
--   "hit"      { quality: "Perfect" | "Good", gap: number }
--   "dash"     { gap: number }       right after "hit" when the hit was Perfect: an anime burst forward
--   "miss"     { gap: number, wrongKey: boolean }
--   "footstep" { side: "L" | "R", who: "player" }      (animation markers)
--   "finaleStart" { window: number, presses: number }   the player dives and grabs on
--   "grab"                      the moment of contact (marker in the dive clip)
--   "land"                      the dive/leap lands on the animal (marker "Land")
--   "press"    { count: number, presses: number }       each good Space press
--   "success"
--   "fail"     { reason: "misses" | "finale" }
--   "impact"                    the player hits the ground in the fail clip (marker "Impact")
--   "cheer"                     the top of the victory pose (marker "Cheer")
export type EventName = string

return {}
