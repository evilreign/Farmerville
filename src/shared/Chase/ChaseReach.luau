--!strict
-- How close to a wild animal a chase starts. The zone follows its body, nose to tail: a circle
-- as wide as the animal is long would start a chase far off to its side.
--   ChaseReach.inReach(distance, body) -> boolean   would its head or tail hit a player there as it turns?
--   ChaseReach.inside(offset, look, body, trigger) -> boolean
--     offset: the player from the animal's middle, look: where it faces, both flat
--     body: AnimalNav.body(animal), trigger: Difficulty.triggerDistance
local Config = require(script.Parent.Config)
local AnimalNav = require(script.Parent.Parent.AnimalNav)

local ChaseReach = {}

local PLAYER = 1.5 -- half a player's width, and a little

function ChaseReach.inReach(distance: number, body: { side: number, spine: number }): boolean
	return distance < body.side - AnimalNav.PADDING + body.spine + PLAYER
end

function ChaseReach.inside(offset: Vector2, look: Vector2, body: { side: number, spine: number }, trigger: number): boolean
	local half = body.side - AnimalNav.PADDING
	local long = half + body.spine
	local d = offset.Magnitude
	if d > long + trigger then
		return false
	end
	-- The player walks off to STANDOFF_GAP from its nose before the staredown, and only gets
	-- so far. Closer to the middle of a giant than that, its head would end up on top of them.
	if d <= long + Config.STANDOFF_GAP - Config.STANDOFF_WALK_SPEED * Config.STANDOFF_WALK_MAX then
		return true
	end
	local along = math.clamp(offset:Dot(look), -body.spine, body.spine)
	return (offset - look * along).Magnitude <= half + trigger
end

return ChaseReach
