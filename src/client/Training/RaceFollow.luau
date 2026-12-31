--!strict
-- What another player does in their race, worked out from how their character moves on the
-- oval. The racer's screen sends nothing about it to the others.
--
--   RaceFollow.new(seed, tier, before?) -> follow     before: on Auto, the race that ran into this one
--   RaceFollow.step(follow, position, tick, now)      every frame
--
--   follow.s        how far into the race they are
--   follow.course   the obstacles, and by index which were hit and which corn was taken
--
-- Only for show. The server works out the real race by itself (TrainingService).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Layout = require(Shared.Config.TrainingLayout)
local RoosterRace = require(Shared.Training.RoosterRace)

local RaceFollow = {}

local LEAVES, LANDS = 0.7, 0.35 -- studs over the ground
local LOST = 1 -- seconds without seeing them after which the lap is worked out anew

export type Follow = {
	seed: number,
	tier: number,
	rolling: boolean,
	course: { RoosterRace.Obstacle },
	hit: { [number]: boolean },
	taken: { [number]: boolean },
	next: number, -- the first obstacle they haven't got to
	s: number,
	floor: number?, -- how high they are when they run
	flying: boolean,
	safe: number, -- the tick until which nothing trips them
	seen: number?, -- when they were last stepped
}

function RaceFollow.new(seed: number, tier: number, before: Follow?): Follow
	local follow: Follow = {
		seed = seed,
		tier = tier,
		rolling = before ~= nil,
		course = RoosterRace.course(seed, tier),
		hit = {},
		taken = {},
		next = 1,
		s = 0,
		floor = nil,
		flying = false,
		safe = 0,
		seen = nil,
	}
	if before then
		follow.s = before.s - RoosterRace.DISTANCE
		follow.floor, follow.flying, follow.seen = before.floor, before.flying, before.seen
	end
	return follow
end

-- The place on the oval is the same every lap: the lap is the one that puts them nearest to `near`.
local function unwrap(along: number, near: number): number
	return along + math.round((near - along) / Layout.TRACK_LENGTH) * Layout.TRACK_LENGTH
end

local function meet(self: Follow, o: RoosterRace.Obstacle, lane: number, tick: number)
	if o.kind == "hole" then
		return -- there is no bridge on the oval
	end
	local tier = RoosterRace.TIERS[self.tier]
	if math.abs(lane - RoosterRace.laneOf(o, tier, tick, lane)) >= RoosterRace.reach(o) then
		return
	end
	if o.kind == "corn" then
		self.taken[o.index] = true
	elseif not ((o.kind == "hurdle" or o.kind == "mud") and self.flying) and tick >= self.safe then
		self.hit[o.index] = true
		self.safe = tick + RoosterRace.SAFE_TICKS
	end
end

function RaceFollow.step(self: Follow, position: Vector3, tick: number, now: number)
	local along = Layout.trackDistance(position.X, position.Z)
	local lane = math.clamp(2 + (Layout.trackOffset(position.X, position.Z) - Layout.laneOffset(2)) / Layout.LANE_WIDTH, 1, 3)
	if tick <= 0 and not self.rolling then
		-- On their way to the start line, or waiting at it.
		self.s, self.floor, self.flying, self.seen = unwrap(along, 0), position.Y, false, now
		return
	end

	local floor = self.floor or position.Y
	if self.seen and now - self.seen < LOST then
		self.s = unwrap(along, self.s)
	else
		-- Seen for the first time: they are never far from the rooster.
		self.s = unwrap(along, RoosterRace.roosterAt(self.tier, tick, self.rolling))
		while self.course[self.next] and self.course[self.next].s <= self.s do
			self.next += 1
		end
	end
	self.seen = now

	floor = math.min(floor, position.Y)
	self.floor = floor
	local height = position.Y - floor
	if self.flying then
		self.flying = height > LANDS
	elseif height > LEAVES then
		self.flying = true
	end

	while true do
		local o = self.course[self.next]
		if not o or o.s > self.s then
			break
		end
		self.next += 1
		meet(self, o, lane, tick)
	end
end

return RaceFollow
