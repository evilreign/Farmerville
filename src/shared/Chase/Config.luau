--!strict
-- Tuning for the wild animal chase (docs/CHASE.md). Server and client both
-- read this, so the server can check what the client reports.

local Config = {}

-- Player stats (Player attributes "Speed" and "Strength", set by the server).
-- A new player's stats. There is no maximum: they can grow as far as the
-- animals' stats do (Difficulty only looks at the ratios).
Config.PLAYER_DEFAULTS = { speed = 1, strength = 1 }
-- An animal whose speed or strength is more than 1 / OUTMATCHED_RATIO (2x)
-- times yours can't be chased at all. Between that and an even match the
-- chase gets steeply harder (Difficulty): almost impossible, not refused.
Config.OUTMATCHED_RATIO = 0.5

-- Trigger: walking within this many studs of a wild animal's pivot (plus
-- half its length) starts the chase.
Config.TRIGGER_DISTANCE = 4.5
-- After a chase ends (caught or escaped) the player can't start another for
-- this long, and an escaped animal ignores that player for ESCAPE_COOLDOWN.
Config.PLAYER_COOLDOWN = 4
Config.ESCAPE_COOLDOWN = 20

-- Intro timeline (seconds from the start of the cinematic): a western
-- standoff, then the draw.
Config.INTRO = {
	notice = 0, -- the standoff starts: wide shot, the whistle
	eyesPlayer = 1.0, -- extreme close-up on the player's squinting eyes
	eyesAnimal = 2.0, -- and on the animal's
	wide = 3.0, -- low over the player's hip; the WANTED poster
	bolt = 4.2, -- the draw: the animal turns and bolts
	launch = 4.9, -- the player launches after it
	length = 5.7, -- the chase (first key) starts here
}

-- Chase phase: one key prompt after another.
Config.PROMPT_GAP = 0.55 -- seconds between one prompt ending and the next
Config.FIRST_PROMPT_DELAY = 0.35

-- Keys a prompt can ask for, easiest pool first. Harder chases draw from
-- more of the list. Gamepad and touch players get the matching button.
Config.KEY_POOLS = {
	{ Enum.KeyCode.W, Enum.KeyCode.A, Enum.KeyCode.S, Enum.KeyCode.D },
	{ Enum.KeyCode.Q, Enum.KeyCode.E },
	{ Enum.KeyCode.F, Enum.KeyCode.R },
}
-- Gamepad button for each key.
Config.GAMEPAD = {
	[Enum.KeyCode.W] = Enum.KeyCode.ButtonY,
	[Enum.KeyCode.A] = Enum.KeyCode.ButtonX,
	[Enum.KeyCode.S] = Enum.KeyCode.ButtonA,
	[Enum.KeyCode.D] = Enum.KeyCode.ButtonB,
	[Enum.KeyCode.Q] = Enum.KeyCode.ButtonL1,
	[Enum.KeyCode.E] = Enum.KeyCode.ButtonR1,
	[Enum.KeyCode.F] = Enum.KeyCode.ButtonL2,
	[Enum.KeyCode.R] = Enum.KeyCode.ButtonR2,
} :: { [Enum.KeyCode]: Enum.KeyCode }

-- A hit in the first PERFECT_FRACTION of the window counts as "Perfect".
Config.PERFECT_FRACTION = 0.45

-- Distance to the animal during the chase, in studs from the player's root to
-- the animal's tail end. gap 0 = CLOSE_GAP, gap 1 = FAR_GAP.
Config.CLOSE_GAP = 2.5
Config.FAR_GAP = 16

-- Finale: press Space PRESSES times inside the timing window.
Config.FINALE_PRESSES = 20
Config.FINALE_KEY = Enum.KeyCode.Space
Config.FINALE_GAMEPAD = Enum.KeyCode.ButtonA
Config.FINALE_LEAD_IN = 1.1 -- the dive / grab before the bar starts

-- Outcome cinematics.
Config.SUCCESS_LENGTH = 5.8 -- the victory pose, then the lasso throw (Chase_Lasso, 2.4 s)
Config.FAIL_LENGTH = 3.0

-- Chase ground speed limits (studs per second).
Config.MIN_CHASE_SPEED = 10 -- small animals (chicken, duck, frog) flee slower than this; their clips speed up to match
Config.MAX_FLEE_CLIP_RATE = 1.8 -- ...but never past this many times their own flee speed (the duck's legs blurred at 2.9x)
Config.MAX_CHASE_SPEED = 28

-- How long the flee path is (studs). Long enough for the slowest chase.
Config.PATH_LENGTH = 520

return Config
