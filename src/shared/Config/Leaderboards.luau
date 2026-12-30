--!strict
-- The global leaderboards beside the spawn (docs/LEADERBOARDS.md): what they count, and how
-- a score is written. One score per player and board, a whole number, the biggest on top.
local Levels = require(script.Parent.Levels)

local Leaderboards = {}

export type Id = "money" | "earned" | "level"
export type Board = {
	id: Id,
	asset: string, -- in Assets.Props, from assets/blender/leaderboards.py
	store: string, -- an OrderedDataStore, shared by every server and every world
}
export type Row = { userId: number, name: string, score: number }

-- From left to right, for who stands in front of them.
Leaderboards.LIST = {
	{ id = "money", asset = "Prop_BoardMoney", store = "FarmervilleBoard_money_v1" },
	{ id = "earned", asset = "Prop_BoardEarned", store = "FarmervilleBoard_earned_v1" },
	{ id = "level", asset = "Prop_BoardLevel", store = "FarmervilleBoard_level_v1" },
} :: { Board }

Leaderboards.ROWS = 10 -- on a board, as leaderboards.py has room for
Leaderboards.RANKED = 100 -- further down players don't hear their place: it is all one read gives
Leaderboards.READ_SECONDS = 60
Leaderboards.WRITE_SECONDS = 90
Leaderboards.ADMINS = false -- admins can give themselves coins and levels, so they aren't on the boards

Leaderboards.TAG = "FV_Leaderboard" -- the part the client writes on. Attributes: Board (an id), Rows (JSON of { Row }), Read (true once they are known)
Leaderboards.RANK = "BoardRank_" -- and the board's id: an attribute of the player, their place when it is one of the RANKED

local MOST = 2 ^ 53 -- whole numbers are exact up to here
local STEP = 10000

local function whole(n: any): number
	return if type(n) == "number" and n == n then math.clamp(math.floor(n), 0, MOST) else 0
end

-- `data` is a player's saved data (server PlayerData). The level is the highest one they ever had
-- in Speed or Strength. A rebirth sets both back to 1 and takes both at the limit, so that limit counts from then on.
-- Of two players with the same one, the one with the better other stat is on top.
function Leaderboards.score(id: Id, data: any): number
	if id == "money" then
		return whole(data.coins)
	elseif id == "earned" then
		return whole(data.earned)
	end
	local before = if data.rebirths > 0 then Levels.limit(data.rebirths - 1) else 1
	local speed, strength = math.max(data.levels.speed.level, before), math.max(data.levels.strength.level, before)
	return whole(math.max(speed, strength)) * STEP + math.min(whole(math.min(speed, strength)), STEP - 1)
end

function Leaderboards.level(score: number): number
	return score // STEP
end

-- Worth a place: not somebody without a coin, or still at level 1.
function Leaderboards.counts(id: Id, score: number): boolean
	return if id == "level" then Leaderboards.level(score) > 1 else score > 0
end

return Leaderboards
