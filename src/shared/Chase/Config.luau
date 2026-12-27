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
-- Weak animals let you walk closer before they bolt (Alex, 26 Dec: "you have
-- to walk closer to them"). Once your weaker stat is more than
-- TRIGGER_OUTLEVEL_FROM times the animal's, the distance shrinks gradually
-- (log scale) to TRIGGER_DISTANCE_MIN at TRIGGER_OUTLEVEL_FULL times.
Config.TRIGGER_DISTANCE_MIN = 1.5
Config.TRIGGER_OUTLEVEL_FROM = 1.25
Config.TRIGGER_OUTLEVEL_FULL = 4
-- Snakes let you come closer still: this much of the distance above, and measured from
-- the body itself rather than in a circle as wide as it is long (SnakeReach).
Config.SNAKE_TRIGGER = 2 / 3
-- After a chase ends (caught or escaped) the player can't start another for
-- this long. An animal that got away can't be chased by that player for
-- ESCAPE_COOLDOWN, counted from the moment it got away (FAIL_LENGTH of it is
-- the last scene). Anyone else can chase it at once (Wary).
Config.PLAYER_COOLDOWN = 2.5
Config.ESCAPE_COOLDOWN = 15

-- Intro timeline (seconds from the start of the cinematic): a western
-- standoff, then the draw.
Config.INTRO = {
	notice = 0, -- the standoff starts: wide shot, the whistle
	-- The animal's eyes first, then the player's (Alex, 27 Dec).
	eyesAnimal = 1.0, -- close-up on the animal's face (3.2 s: eyes wide, then the push-in onto one eye as it squints, and a hold)
	eyesPlayer = 4.2, -- then on the player's as they squint back (2.4 s, so the squint reads)
	wide = 6.6, -- low over the player's hip; the WANTED poster
	bolt = 7.8, -- the draw: the animal turns and bolts
	launch = 8.5, -- the player launches after it
	length = 9.3, -- the chase (the sprint) starts here
}

-- The sprint after the draw: the player closes in with no input, then throws
-- the lasso on the run (the Chase_Lasso clip from THROW_FROM seconds in, so
-- the swing starts at once), and the tug-of-war starts when it cinches.
Config.CHASE_RUN = 2.4
Config.THROW_FROM = 0.25
-- Rope length in the tug, studs from the player's hand to the animal's tail
-- end: knot x 0 = TUG_ROPE_MIN, x 1 = TUG_ROPE_MAX (times the animal's size,
-- square-rooted, so giants have room).
Config.TUG_ROPE_MIN = 3.5
Config.TUG_ROPE_MAX = 15
-- The tug's controls (QteUI binds them): Space hauls, A / D brace.
-- The quickest a client may get from ChaseBegin to the tug: the server's
-- check adds the reported tug time.
Config.THROW_MIN_TIME = 1.0

-- Old key prompts (QteUI:prompt still draws them; the chase no longer uses them).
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
-- Each lunge braced in time (the right A / D) winds the tug's clock back by
-- BRACE_BONUS seconds, up to BRACE_BONUS_MAX in one tug. It only helps a
-- player who is already out-hauling the pull; the knot itself is unchanged.
Config.BRACE_BONUS = 0.75
Config.BRACE_BONUS_MAX = 3
-- The standoff: before it starts, the player walks off to at least
-- STANDOFF_GAP studs from the animal's body (its half-length is added), and
-- always at least STANDOFF_WALK_MIN studs, for at most STANDOFF_WALK_MAX
-- seconds, turns to face it and holds STANDOFF_HOLD seconds: the aerial shot.
Config.STANDOFF_GAP = 9
Config.STANDOFF_WALK_MIN = 5
Config.STANDOFF_HOLD = 0.7
Config.STANDOFF_WALK_MAX = 3.5
Config.STANDOFF_WALK_SPEED = 8 -- studs a second: a walk (the default run is 16, a fast player's up to 36)
Config.STANDOFF_TURN = 0.4 -- seconds to turn round and face it
Config.CLOSE_GAP = 1.5
Config.FAR_GAP = 10
-- Where the sprint ends (gap) by speed ratio: GAP_END[1] at GAP_RATIO[1] or
-- slower, GAP_END[2] at GAP_RATIO[2] or faster (about 7.5 to 1.9 studs).
Config.GAP_RATIO = { 0.8, 1.8 }
Config.GAP_END = { 0.7, 0.05 }

-- Finale: press Space PRESSES times inside the timing window.
Config.FINALE_PRESSES = 20
Config.FINALE_KEY = Enum.KeyCode.Space
Config.FINALE_GAMEPAD = Enum.KeyCode.ButtonA
Config.FINALE_LEAD_IN = 1.1 -- the dive / grab before the bar starts

-- Outcome cinematics.
Config.SUCCESS_LENGTH = 4.2 -- reeled in: the victory pose with the rope still on
Config.FAIL_LENGTH = 3.0

-- Chase ground speed limits (studs per second).
Config.MIN_CHASE_SPEED = 10 -- small animals (chicken, duck, frog) flee slower than this; their clips speed up to match
Config.MAX_FLEE_CLIP_RATE = 1.8 -- ...but never past this many times their own flee speed (the duck's legs blurred at 2.9x)
Config.MAX_CHASE_SPEED = 28

-- How long the flee path is (studs). Long enough for the slowest chase.
Config.PATH_LENGTH = 520

return Config
