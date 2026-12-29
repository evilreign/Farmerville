--!strict
-- What the two training minigames share (docs/TRAINING.md): the mechanical bull
-- (strength) and the rooster race (speed). Server and client both read this.
--
-- Each game has a line in Config/Upgrades.luau. Its tier is bought with coins and
-- is the one you play; the tier's value is the XP of a flawless round.

local Upgrades = require(script.Parent.Parent.Config.Upgrades)

local Config = {}

export type Kind = "strength" | "speed"

-- Both games run in fixed steps, so the server can play a round along exactly.
Config.TICK = 1 / 30

-- Player attribute the server sets while a round is on. The level-up
-- animation waits for it, and wild animals and shops can check it.
Config.BUSY_ATTRIBUTE = "InMinigame"

-- The server refuses steps that arrive sooner than they can have been played, or
-- much later (someone running it in slow motion).
Config.EARLY_SLACK = 0.5
Config.LATE_SLACK = 15
Config.JITTER = 2 -- how late word of a finished round may be without cutting into the next one on auto
Config.ROUND_LIMIT = 100 -- a round nobody finished is dropped after this long
Config.COUNTDOWN = 3 -- seconds of 3, 2, 1 before a round
Config.REACH = 26 -- how far from the station's prompt a round can start

Config.LINES = {
	speed = Upgrades.BY_ID.race,
	strength = Upgrades.BY_ID.bull,
} :: { [Kind]: Upgrades.Line }

-- What a round came to. `share` is how much of the full XP it earned, 0 to 1, without the
-- extra a streak on the bull pays.
export type Result = { won: boolean, share: number, ticks: number, detail: { [string]: number } }

function Config.fullXp(kind: Kind, tier: number): number
	return Config.LINES[kind].tiers[tier].value
end

function Config.stars(result: Result): number
	if not result.won then
		return 0
	end
	return if result.share >= 0.85 then 3 elseif result.share >= 0.6 then 2 else 1
end

return Config
