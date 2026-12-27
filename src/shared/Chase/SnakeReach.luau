--!strict
-- How close to a wild snake a chase starts. Every other animal has a circle around its
-- middle, as wide as its body is long. A snake is mostly length, so that circle started a
-- chase far off to its side: 12 studs from an ordinary anaconda. Its zone follows its body
-- instead, nose to tail, and is never larger than the circle.
--   SnakeReach.is("KingCobra") -> true
--   SnakeReach.inside(offset, look, body, trigger) -> boolean
--     offset: the player from the snake's middle, look: where it faces, both flat
--     body: AnimalNav.body(animal), trigger: Difficulty.triggerDistance
local Config = require(script.Parent.Config)
local AnimalNav = require(script.Parent.Parent.AnimalNav)

local SnakeReach = {}

local SNAKES: { [string]: boolean } = { Anaconda = true, KingCobra = true }

function SnakeReach.is(species: string): boolean
	return SNAKES[species] == true
end

function SnakeReach.inside(offset: Vector2, look: Vector2, body: { side: number, spine: number }, trigger: number): boolean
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
	return (offset - look * along).Magnitude <= half + trigger * Config.SNAKE_TRIGGER
end

return SnakeReach
